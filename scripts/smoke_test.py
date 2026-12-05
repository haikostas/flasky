#!/usr/bin/env python3
"""Wait for Flasky and validate its HTTP behavior, not just its status code."""
import argparse
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

EXPECTED_CONTENT = b"Hello, Stranger!"


def validate_response(status, content_type, body):
    if status != 200:
        raise AssertionError("expected HTTP 200, got {}".format(status))
    if not content_type.lower().startswith("text/html"):
        raise AssertionError("expected text/html, got {}".format(content_type))
    if EXPECTED_CONTENT not in body:
        raise AssertionError("home page did not contain {!r}".format(EXPECTED_CONTENT))


def check_url(url):
    with urlopen(url, timeout=2) as response:
        validate_response(response.status, response.headers.get("Content-Type", ""),
                          response.read())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000/")
    parser.add_argument("--deadline", type=float, default=30)
    parser.add_argument("--self-test", action="store_true",
                        help="prove a false HTTP 200 response is rejected")
    args = parser.parse_args()

    if args.self_test:
        try:
            validate_response(200, "application/json", b'{"message":"wrong page"}')
        except AssertionError:
            print("PASS: rejected incorrect HTTP 200 response")
            return 0
        print("FAIL: accepted incorrect HTTP 200 response", file=sys.stderr)
        return 1

    started = time.monotonic()
    deadline = started + args.deadline
    last_error = None
    while time.monotonic() < deadline:
        try:
            check_url(args.url)
            print("PASS: ready and validated {} in {:.2f}s".format(
                args.url, time.monotonic() - started))
            return 0
        except (URLError, TimeoutError, AssertionError, OSError) as exc:
            last_error = exc
            time.sleep(0.25)
    print("FAIL: readiness deadline {:.1f}s exceeded: {}".format(
        args.deadline, last_error), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
