"""Observe one Buddy Actions run. No deployment or rerun permissions needed."""

import argparse
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from http.client import HTTPException
import json
import os
import random
import re
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPO = "Drakosfire/DungeonMindBuddy"
BACKOFF = (2, 5, 10, 20)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read_run(run):
    token = os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    request = Request(f"https://api.github.com/repos/{REPO}/actions/runs/{run}", headers=headers)
    with build_opener(NoRedirect).open(request, timeout=12) as response:
        return json.load(response)


def retry_after(headers):
    delay = headers.get("Retry-After")
    if delay:
        if delay.isdecimal():
            return int(delay)
        return max(0, parsedate_to_datetime(delay).timestamp() - time.time())
    if headers.get("X-RateLimit-Remaining") == "0":
        return max(0, int(headers["X-RateLimit-Reset"]) - time.time())
    return 0


def watch(run, *, read=read_run, sleep=time.sleep, clock=time.monotonic, timeout=1200):
    deadline = clock() + timeout
    last, observed, failures = "unobserved", None, 0
    print(f"https://github.com/{REPO}/actions/runs/{run}", flush=True)
    while clock() < deadline:
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            data = read(run)
        except (OSError, HTTPException, ValueError) as exc:
            status = exc.code if isinstance(exc, HTTPError) else 0
            headers = exc.headers if isinstance(exc, HTTPError) else {}
            request_id = headers.get("X-GitHub-Request-Id", "-")
            if not re.fullmatch(r"[a-zA-Z0-9:-]{1,100}", request_id):
                request_id = "-"
            age = "unknown" if observed is None else f"{clock() - observed:.0f}s"
            print(f"{stamp} api.github.com/actions/runs/{run} HTTP={status} "
                  f"error={type(exc).__name__} request={request_id} last={last} age={age}", flush=True)
            try:
                minimum = retry_after(headers)
            except (TypeError, ValueError, OverflowError, KeyError):
                break
            if failures == len(BACKOFF) or not (
                status in (0, 408, 429) or 500 <= status < 600 or (
                    status == 403 and ("Retry-After" in headers or headers.get("X-RateLimit-Remaining") == "0")
                )
            ):
                break
            delay = max(minimum, BACKOFF[failures] + random.random())
            failures += 1
        else:
            if not isinstance(data, dict) or data.get("id") != run:
                break
            state, attempt = data.get("status"), data.get("run_attempt")
            if not isinstance(attempt, int) or not isinstance(state, str) or not re.fullmatch("[a-z_]+", state):
                break
            last = f"attempt={attempt} status={state}"
            observed = clock()
            failures = 0
            if state == "completed":
                result = data.get("conclusion")
                if not isinstance(result, str) or not re.fullmatch("[a-z_]+", result):
                    break
                print(f"{stamp} {last} conclusion={result}", flush=True)
                return 0 if result == "success" else 1
            print(f"{stamp} {last}", flush=True)
            delay = 15
        if clock() + delay >= deadline:
            break
        sleep(delay)
    print(f"Run {run} outcome unknown. Last observation: {last}. Recheck this run before any action.")
    return 2


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=int)
    args = parser.parse_args()
    if args.run <= 0:
        parser.error("expected a positive run ID")
    raise SystemExit(watch(args.run))
