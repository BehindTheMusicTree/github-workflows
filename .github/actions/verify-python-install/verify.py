#!/usr/bin/env python3
"""Install an exact package version from public PyPI within a bounded time."""

import argparse
from contextlib import suppress
import logging
import os
from pathlib import Path
import runpy
import shutil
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
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            raise


def verify_installable(package, version, directory, *, run=run_pip, clock=time.monotonic, sleep=time.sleep):
    name = ARTIFACT['canonical_name'](package)
    ARTIFACT['validate_version'](version, prerelease='.dev' in version)
    requirement = f'{name}=={version}'
    wait_seconds = ARTIFACT['DEFAULT_WAIT_SECONDS']
    deadline = clock() + wait_seconds
    while clock() < deadline:
        target = tempfile.mkdtemp(prefix='pypi-install-', dir=directory)
        installed = False
        try:
            remaining = deadline - clock()
            if remaining <= 0:
                break
            command = [sys.executable, '-m', 'pip', '--isolated', '--no-input', 'install',
                       '--index-url', ARTIFACT['registry_url']('pypi') + '/simple', '--no-cache-dir',
                       '--ignore-installed', '--target', target, requirement]
            installed = run(command, timeout=remaining) == 0
            if installed:
                return Path(target)
        except subprocess.TimeoutExpired:
            break
        finally:
            if not installed:
                shutil.rmtree(target)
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
    with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as output:
        target = verify_installable(args.package, args.version, os.environ['RUNNER_TEMP'])
        output.write(f'install-path={target}\n')


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    try:
        main()
    except (ValueError, KeyError, OSError) as error:
        logging.error('%s', error)
        sys.exit(1)
