"""Private exception evidence; safe class/stage metadata is the only trace projection."""
from contextlib import ExitStack, nullcontext
from hashlib import sha256
import json
import os
import re
import stat
import traceback
from uuid import uuid4

from apps.live_control_server.config import artifact_data_root


def _name(exc):
    name = type(exc).__name__
    return name if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,127}', name) else 'Exception'


def store_failure(exc, *, stage, turn_id, attempt, owner=None):
    from .conversation_erasure import register_private_evidence

    identity = uuid4()
    chain = []
    current = exc
    seen = set()
    while current is not None and id(current) not in seen and len(chain) < 8:
        seen.add(id(current))
        chain.append(_name(current))
        current = current.__cause__ or (None if current.__suppress_context__ else current.__context__)
    # TracebackException omits frame locals. Clamp message-rich tracebacks; record truncation.
    text = ''.join(traceback.TracebackException.from_exception(exc, capture_locals=False).format())
    truncated = len(text) > 64000
    payload = json.dumps({'schema': 'dmb_build_failure_diagnostic_v1', 'diagnostic_id': str(identity),
        'turn_id': str(turn_id), 'attempt': attempt, 'stage': stage, 'exception_types': chain,
        'traceback': text[-64000:], 'truncated': truncated}, ensure_ascii=False).encode()
    registration = register_private_evidence(owner, kind="failure", evidence_id=identity) if owner else nullcontext()
    with registration:
        descriptors = []
        try:
            directory = os.open(artifact_data_root(), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            descriptors.append(directory)
            for name in ('out', 'agent_failure_evidence'):
                try:
                    os.mkdir(name, mode=0o700, dir_fd=directory)
                except FileExistsError:
                    pass
                directory = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
                descriptors.append(directory)
            info = os.fstat(directory)
            if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
                raise ValueError('failure_evidence_directory_not_private')
            filename = str(identity) + '.json'
            fd = os.open(filename, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
            try:
                with os.fdopen(fd, 'wb') as stream:
                    stream.write(payload)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.fsync(directory)
            except BaseException:
                os.unlink(filename, dir_fd=directory)
                raise
        finally:
            for fd in reversed(descriptors):
                os.close(fd)
    return {'diagnostic_id': identity, 'diagnostic_sha256': sha256(payload).hexdigest(),
        'exception_type': chain[0], 'cause_type': chain[-1], 'stage': stage}


def failure_code(exc):
    """Only an exact host-owned failure gets an explanatory public code."""
    from .build_jev_writer import WriterCapacityError, WriterAccountingError
    from application_state.build_proposal.types import BuildComposeTargetMismatch
    if type(exc) is ValueError and str(exc) == _MISSING_SOURCE_RECORD and any(
        frame.f_code.co_name == 'pending_native_owner' and frame.f_code.co_filename.endswith('/build_pending_native.py')
        for frame, _ in traceback.walk_tb(exc.__traceback__)
    ):
        return 'build_source_preparation_missing'
    if type(exc) is BuildComposeTargetMismatch and str(exc) == "build_compose_target_unavailable":
        return "build_compose_target_unavailable"
    current = exc
    seen = set()
    while current is not None and id(current) not in seen and len(seen) < 8:
        seen.add(id(current))
        if type(current) is WriterAccountingError:
            return current.code
        if type(current) is WriterCapacityError and current.code in {"build_writer_request_over_budget", "build_writer_context_over_budget"}:
            return current.code
        if type(current) is ValueError and str(current) == "World passage lacks its host-provided source name":
            return "build_source_name_missing"
        current = current.__cause__ or (None if current.__suppress_context__ else current.__context__)
    return "build_execution_exception"


_MISSING_SOURCE_RECORD = 'Pending observation has no admitted native source settlement'


def trace_stop_reason(trace):
    """Classify one known historical failure without exposing private traceback text."""
    if trace.terminal_status not in {'failed', 'interrupted'}:
        return None
    failure = next((event for event in reversed(trace.observations)
                    if event.kind == 'failure' and event.phase != 'trace_capture'), None)
    if failure is None:
        return None
    if failure.code == 'build_source_preparation_missing':
        return 'source_preparation_missing'
    if (failure.code, failure.stage, failure.exception_type) != (
        'build_execution_exception', 'controller_validation', 'ValueError',
    ) or failure.diagnostic_id is None:
        return None

    try:
        with ExitStack() as stack:
            flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            directory = os.open(artifact_data_root(), flags)
            stack.callback(os.close, directory)
            for name in ('out', 'agent_failure_evidence'):
                directory = os.open(name, flags, dir_fd=directory)
                stack.callback(os.close, directory)
            info = os.fstat(directory)
            if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
                return None
            fd = os.open(f'{failure.diagnostic_id}.json', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                         dir_fd=directory)
            with os.fdopen(fd, 'rb') as stream:
                info = os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600:
                    return None
                payload = stream.read(512 * 1024)
        if sha256(payload).hexdigest() != failure.diagnostic_sha256:
            return None
        record = json.loads(payload)
    except (OSError, ValueError):
        return None

    if not isinstance(record, dict) or any(record.get(key) != value for key, value in {
        'schema': 'dmb_build_failure_diagnostic_v1', 'diagnostic_id': str(failure.diagnostic_id),
        'turn_id': str(trace.turn_id), 'attempt': trace.attempt, 'stage': failure.stage,
    }.items()):
        return None
    frames = record.get('traceback')
    if (isinstance(frames, str) and frames.rstrip().endswith(f'\nValueError: {_MISSING_SOURCE_RECORD}')
            and re.search(r'/build_pending_native\.py", line \d+, in pending_native_owner\n', frames)):
        return 'source_preparation_missing'
    return None
