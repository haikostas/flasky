#!/usr/bin/env python3
"""Assert the container has the requested limits and remains below memory cap."""
import json
import re
import subprocess
import sys

EXPECTED_MEMORY = 512 * 1024 * 1024
EXPECTED_NANO_CPUS = 1_000_000_000


def docker(*args):
    return subprocess.check_output(['docker'] + list(args), text=True).strip()


def to_bytes(value):
    match = re.fullmatch(r'([0-9.]+)\s*([KMGT]?I?B)', value.strip(), re.IGNORECASE)
    if not match:
        raise ValueError('unrecognized Docker memory value: {}'.format(value))
    number, unit = match.groups()
    factors = {'B': 1, 'KB': 1000, 'MB': 1000 ** 2, 'GB': 1000 ** 3,
               'KIB': 1024, 'MIB': 1024 ** 2, 'GIB': 1024 ** 3,
               'TB': 1000 ** 4, 'TIB': 1024 ** 4}
    return int(float(number) * factors[unit.upper()])


def main(container):
    state = json.loads(docker('inspect', container))[0]
    host = state['HostConfig']
    user = state['Config']['User']
    assert host['Memory'] == EXPECTED_MEMORY, host['Memory']
    assert host['NanoCpus'] == EXPECTED_NANO_CPUS, host['NanoCpus']
    assert host['ReadonlyRootfs'] is True, host['ReadonlyRootfs']
    assert user not in ('', '0', 'root', '0:0'), user
    usage = docker('stats', '--no-stream', '--format', '{{.MemUsage}}', container)
    current, limit = [part.strip() for part in usage.split('/', 1)]
    current_bytes = to_bytes(current)
    limit_bytes = to_bytes(limit)
    assert current_bytes < EXPECTED_MEMORY, usage
    assert limit_bytes == EXPECTED_MEMORY, usage
    print('PASS: user={}, memory={}, cpu=1, read-only=true, current_memory={}'.format(
        user, EXPECTED_MEMORY, current))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print('usage: check_runtime.py CONTAINER', file=sys.stderr)
        sys.exit(2)
    try:
        main(sys.argv[1])
    except (AssertionError, KeyError, ValueError, subprocess.CalledProcessError) as error:
        print('FAIL: runtime constraint check: {}'.format(error), file=sys.stderr)
        sys.exit(1)
