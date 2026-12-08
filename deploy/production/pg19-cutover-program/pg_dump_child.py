"""Exec a single pg_dump that dies if its supervising Linux parent dies."""

import ctypes
import os
import signal
import sys


def main():
    if len(sys.argv) < 3 or not sys.argv[1].isdigit() or sys.argv[2] != 'pg_dump':
        raise SystemExit('invalid supervised backup child')
    parent = int(sys.argv[1])
    libc = ctypes.CDLL(None, use_errno=True)
    # PR_SET_PDEATHSIG is Linux-specific. Fail closed if unavailable.
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), 'could not bind backup to its parent')
    if os.getppid() != parent:
        raise SystemExit('backup supervisor is no longer the parent')
    os.execvp('pg_dump', sys.argv[2:])


if __name__ == '__main__':
    main()
