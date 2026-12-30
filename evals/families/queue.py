"""Schedule already admitted, independent conversation groups."""

from collections import deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass
from threading import Lock
from time import monotonic_ns


@dataclass(frozen=True)
class Measurement:
    result: object
    start_ns: int
    end_ns: int


def run_groups(keys, *, execute, grade, workers: int, readers: int):
    """Return capture and review measurements in declared order.

    A key identifies an entire independent trajectory. Callbacks own admission,
    isolated processes, retained evidence and cleanup. Raise on invalid evidence.
    A negative product verdict is a result, not a worker error.
    """
    if isinstance(keys, (str, bytes)):
        raise ValueError("Pass a collection of conversation keys")
    order = tuple(keys)
    if not order or any(not isinstance(k, str) or not k.strip() for k in order):
        raise ValueError("Expected conversation keys")
    if len(set(order)) != len(order):
        raise ValueError("Repeated conversation key")
    if any(type(n) is not int or n < 1 for n in (workers, readers)):
        raise ValueError("Expected positive worker and reader counts")

    lock = Lock()
    failure = None

    def measure(callback, *args):
        nonlocal failure
        # Admission happens here, even if a prior task failed while this
        # callback was waiting for a free thread in the other pool.
        with lock:
            if failure is not None:
                raise failure
            start = monotonic_ns()
        try:
            value = callback(*args)
        except BaseException as exc:
            with lock:
                if failure is None:
                    failure = exc
            raise
        return Measurement(value, start, monotonic_ns())

    pending = deque(order)
    ready = deque()
    captures, reviews, running = {}, {}, {}
    with (
        ThreadPoolExecutor(max_workers=workers) as browser,
        ThreadPoolExecutor(max_workers=readers) as reviewer,
    ):
        while pending or ready or running:
            # Only submit into free slots. On an exception both pools drain
            # already admitted tasks without picking up another group.
            active = sum(is_capture for _, is_capture in running.values())
            for _ in range(min(readers - (len(running) - active), len(ready))):
                key = ready.popleft()
                job = reviewer.submit(measure, grade, key, captures[key].result)
                running[job] = key, False
            for _ in range(min(workers - active, len(pending))):
                key = pending.popleft()
                job = browser.submit(measure, execute, key)
                running[job] = key, True
            finished, _ = wait(running, return_when=FIRST_COMPLETED)
            for job in finished:
                key, is_capture = running.pop(job)
                if is_capture:
                    captures[key] = job.result()
                    ready.append(key)
                else:
                    reviews[key] = job.result()
    return {k: (captures[k], reviews[k]) for k in order}
