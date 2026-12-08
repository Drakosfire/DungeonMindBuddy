"""Private line protocol for the PG19 cutover's bounded lock holder.

The parent sends connection information over stdin, never through argv. This
worker is not a standalone production cutover or an admission controller.
"""

import json
import ctypes
import os
import re
import signal
import sys
import traceback

from application_state.authority import _fingerprint_snapshot
from lock_holder import FenceError, LockHolder, SourceIdentity


def send(value):
    print(json.dumps(value, separators=(',', ':')), flush=True)


def main():
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        raise SystemExit('invalid holder supervisor identity')
    parent = int(sys.argv[1])
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), 'could not bind holder to its parent')
    if os.getppid() != parent:
        raise SystemExit('holder supervisor is no longer the parent')
    guard = None
    stage = 'configuration'
    try:
        config = json.loads(sys.stdin.readline())
        if type(config) is not dict or set(config) != {'dsn', 'identity', 'backup_application'}:
            raise ValueError('invalid holder configuration')
        identity = SourceIdentity(**config['identity'])
        stage = 'acquire'
        guard = LockHolder(config['dsn'], identity, config['backup_application'])
        snapshot = guard.acquire()
        stage = 'fingerprint'
        fingerprint = _fingerprint_snapshot(guard.holder).to_json()
        guard.check(allow_backup=False)
        send({'type': 'ready', 'snapshot': snapshot, 'fingerprint': fingerprint})
        stage = 'heartbeat'
        for line in sys.stdin:
            request = json.loads(line)
            if request == {'op': 'close'}:
                return
            if (type(request) is not dict or set(request) != {'op', 'nonce'}
                    or request['op'] != 'check' or type(request['nonce']) is not str
                    or not re.fullmatch(r'[0-9a-f]{32}', request['nonce'])):
                raise ValueError('invalid heartbeat request')
            backup_sessions = guard.check()
            send({'type': 'ok', 'nonce': request['nonce'], 'backup_sessions': backup_sessions})
    except BaseException as error:
        # Exception messages may include connection material. Preserve type,
        # SQLSTATE and traceback locations without serializing their values.
        print(json.dumps({'stage': stage, 'error_type': type(error).__name__,
                          'sqlstate': getattr(error, 'sqlstate', None),
                          'detail': str(error) if isinstance(error, FenceError) else None,
                          'traceback': traceback.format_list(traceback.extract_tb(error.__traceback__))}),
              file=sys.stderr, flush=True)
        raise SystemExit(1)
    finally:
        if guard is not None:
            guard.close()


if __name__ == '__main__':
    main()
