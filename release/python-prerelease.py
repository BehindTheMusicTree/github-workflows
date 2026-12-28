#!/usr/bin/env python3
"""Stage a validated development version in the disposable build checkout."""

import argparse
import logging
import os
from pathlib import Path
import runpy
import sys

import tomlkit
from tomlkit.exceptions import TOMLKitError


def stage_version(package, version, directory):
    root = Path(__file__).resolve().parent
    artifact = runpy.run_path(str(root / 'python-artifact.py'))
    validation = runpy.run_path(str(root / 'validate-release.py'))
    name = artifact['canonical_name'](package)
    artifact['validate_version'](version, prerelease=True)
    pyproject = artifact['package_directory'](directory, validation) / 'pyproject.toml'
    if pyproject.is_symlink() or not pyproject.is_file():
        raise ValueError('Package must have a regular pyproject.toml')
    document = tomlkit.parse(pyproject.read_text(encoding='utf-8'))
    project = document.get('project', {})
    if not isinstance(project, dict) or artifact['canonical_name'](project.get('name')) != name:
        raise ValueError('Project name differs from the intended package')
    if 'version' in project.get('dynamic', []) or project.get('version') != version.split('.dev')[0]:
        raise ValueError('A static project.version matching the prerelease base is required')
    project['version'] = version
    pyproject.write_text(tomlkit.dumps(document), encoding='utf-8')
    return version


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package')
    parser.add_argument('version')
    parser.add_argument('directory')
    args = parser.parse_args()
    output = Path(os.environ['GITHUB_OUTPUT'])
    version = stage_version(args.package, args.version, args.directory)
    with output.open('a', encoding='utf-8') as stream:
        stream.write(f'version={version}\n')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, TOMLKitError) as error:
        logging.error('Python prerelease preparation failed: %s', error)
        sys.exit(1)
