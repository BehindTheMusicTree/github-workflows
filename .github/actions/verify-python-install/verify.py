#!/usr/bin/env python3
"""Install an exact package version from public PyPI within a bounded time."""

import argparse
import logging
import os
from pathlib import Path
import runpy
import signal
import subprocess
import sys
import tempfile
import time

ARTIFACT = runpy.run_path(str(Path(__file__).resolve().parents[3] / 'release/python-artifact.py'))
RETRY_DELAY = 30


def run_pip(command, *, timeout):
    # pip can launch build subprocesses for sdists. Kill the process group on timeout.
    with subprocess.Popen(command, start_new_session=True, env={**os.environ, 'PIP_CONFIG_FILE': os.devnull}) as process:
        try:
            return process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            raise


def verify_installable(package, version, *, run=run_pip, clock=time.monotonic, sleep=time.sleep):
    name = ARTIFACT['canonical_name'](package)
    ARTIFACT['validate_version'](version, prerelease='.dev' in version)
    requirement = f'{name}=={version}'
    wait_seconds = ARTIFACT['DEFAULT_WAIT_SECONDS']
    deadline = clock() + wait_seconds
    while clock() < deadline:
        with tempfile.TemporaryDirectory(prefix='pypi-install-') as target:
            remaining = deadline - clock()
            if remaining <= 0:
                break
            command = [sys.executable, '-m', 'pip', '--isolated', '--no-input', 'install',
                       '--index-url', ARTIFACT['registry_url']('pypi') + '/simple', '--no-cache-dir',
                       '--ignore-installed', '--target', target, requirement]
            try:
                if run(command, timeout=remaining) == 0:
                    return
            except subprocess.TimeoutExpired:
                break
        delay = min(RETRY_DELAY, deadline - clock())
        if delay > 0:
            logging.info('Could not install %s; retrying in %gs', requirement, delay)
            sleep(delay)
    raise ValueError(f'{requirement} is still not installable from PyPI after {wait_seconds}s')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package')
    parser.add_argument('version')
    args = parser.parse_args()
    verify_installable(args.package, args.version)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    try:
        main()
    except (ValueError, OSError) as error:
        logging.error('%s', error)
        sys.exit(1)
