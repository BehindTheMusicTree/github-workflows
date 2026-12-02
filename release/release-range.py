#!/usr/bin/env python3
"""Print the `BEFORE AFTER` pair validate-release.py checks, for a main push or a recovery dispatch.

A dispatch replays the push of one release commit for which GitHub created no run.
"""

import logging
from pathlib import Path
import re
import runpy
import sys

VALIDATION = runpy.run_path(str(Path(__file__).resolve().with_name('validate-release.py')))
git = VALIDATION['git']
MAIN = 'refs/remotes/origin/main'


def dispatch_range(commit):
    if not re.fullmatch(r'[0-9a-f]{40}', commit) or commit == '0' * 40:
        raise ValueError('release-commit must be a full commit SHA')
    if git('cat-file', '-t', commit).strip() != 'commit':
        raise ValueError('release-commit must be a full commit SHA')
    fields = git('rev-list', '--parents', '-n', '1', commit).split()
    if len(fields) != 2:
        raise ValueError('release commit must have exactly one parent')
    # With squash merges every first-parent commit of main was the head of one push.
    if commit not in git('rev-list', '--first-parent', MAIN).split():
        raise ValueError('release commit is not on the first-parent history of main')
    return fields[1], commit


def main(arguments):
    match arguments:
        case ['push', before, after]:
            sys.stdout.write(f'{before} {after}\n')
        case ['dispatch', commit]:
            sys.stdout.write(' '.join(dispatch_range(commit)) + '\n')
        case _:
            raise ValueError('usage: release-range.py push BEFORE AFTER | dispatch COMMIT')


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    try:
        main(sys.argv[1:])
    except (ValueError, OSError) as error:
        logging.error('release range failed: %s', error)
        sys.exit(1)
