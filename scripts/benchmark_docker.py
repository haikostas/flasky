#!/usr/bin/env python3
"""Compare source-copy and wheel-install images under identical limits."""
import json
import re
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

ROOT = __import__('os').path.dirname(__import__('os').path.dirname(__file__))
CANDIDATES = [
    ('source-copy', 'Dockerfile.source', 'flasky-candidate-a'),
    ('wheel-install', 'Dockerfile', 'flasky-candidate-b'),
]


def run(command, **kwargs):
    kwargs.setdefault('check', True)
    return subprocess.run(command, text=True, **kwargs)


def ready(url):
    try:
        with urlopen(url, timeout=1) as response:
            body = response.read()
            return (response.status == 200 and
                    response.headers.get('Content-Type', '').startswith('text/html') and
                    b'Hello, Stranger!' in body)
    except (URLError, OSError):
        return False


def memory_bytes(container):
    result = run(['docker', 'stats', '--no-stream', '--format', '{{.MemUsage}}', container],
                 stdout=subprocess.PIPE)
    value = result.stdout.split('/')[0].strip()
    match = re.fullmatch(r'([0-9.]+)([KMG]i?B)', value)
    if not match:
        return 0
    amount = float(match.group(1))
    unit = match.group(2).upper().replace('IB', 'B')
    scale = {'KB': 1000, 'MB': 1000 ** 2, 'GB': 1000 ** 3,
             'KIB': 1024, 'MIB': 1024 ** 2, 'GIB': 1024 ** 3}[unit]
    return int(amount * scale)


def fmt_mib(value):
    return '{:.1f} MiB'.format(value / (1024 ** 2))


def main():
    measurements = []
    for index, (name, dockerfile, tag) in enumerate(CANDIDATES):
        iidfile = '/tmp/{}-image-id'.format(tag)
        build_start = time.monotonic()
        run(['docker', 'build', '--no-cache', '--iidfile', iidfile, '--tag', tag,
             '--file', dockerfile, '.'], cwd=ROOT)
        build_seconds = time.monotonic() - build_start
        image_id = open(iidfile).read().strip()
        size_bytes = int(run(['docker', 'image', 'inspect', '--format', '{{.Size}}', image_id],
                             stdout=subprocess.PIPE).stdout.strip())

        port = 8100 + index
        container = tag + '-benchmark'
        run(['docker', 'rm', '--force', container], stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, check=False)
        run(['docker', 'run', '--detach', '--name', container,
             '--publish', '127.0.0.1:{}:5000'.format(port), '--memory=512m', '--cpus=1',
             '--read-only', '--tmpfs', '/tmp:rw,noexec,nosuid,size=64m', image_id],
            stdout=subprocess.DEVNULL)

        started = time.monotonic()
        deadline = started + 30
        peak_memory = 0
        while time.monotonic() < deadline:
            peak_memory = max(peak_memory, memory_bytes(container))
            if ready('http://127.0.0.1:{}/'.format(port)):
                startup_seconds = time.monotonic() - started
                break
            time.sleep(0.25)
        else:
            logs = subprocess.run(['docker', 'logs', container], text=True,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout
            subprocess.run(['docker', 'rm', '--force', container], check=False)
            raise RuntimeError('{} failed readiness in 30s:\n{}'.format(name, logs))

        for _ in range(4):
            peak_memory = max(peak_memory, memory_bytes(container))
            time.sleep(0.25)
        inspect = run(['docker', 'inspect', '--format',
                       '{{.Config.User}}|{{.HostConfig.Memory}}|{{.HostConfig.NanoCpus}}|{{.HostConfig.ReadonlyRootfs}}',
                       container], stdout=subprocess.PIPE).stdout.strip()
        subprocess.run(['docker', 'rm', '--force', container], check=False,
                       stdout=subprocess.DEVNULL)
        measurements.append({
            'candidate': name,
            'image_size_mib': round(size_bytes / (1024 ** 2), 1),
            'build_seconds': round(build_seconds, 2),
            'startup_seconds': round(startup_seconds, 2),
            'peak_sampled_memory_mib': round(peak_memory / (1024 ** 2), 1),
            'runtime_constraints': inspect,
        })

    print(json.dumps(measurements, indent=2))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('benchmark failed: {}'.format(error), file=sys.stderr)
        sys.exit(1)
