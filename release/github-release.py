#!/usr/bin/env python3
"""Publish the validated tag's changelog; fail closed on API errors."""

import json
import logging
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
from urllib.parse import quote

DIRECTORY = Path(__file__).resolve().parent
TAGGING = runpy.run_path(str(DIRECTORY / 'create-tag.py'))
VALIDATION = runpy.run_path(str(DIRECTORY / 'validate-release.py'))
DEFAULT_POLICY = '.github/release-policy.json'
APIError = TAGGING['APIError']
GitHub = TAGGING['GitHub']


def release_notes(changelog, tag, tag_prefix):
    version = tag[len(tag_prefix):] if tag.startswith(tag_prefix) else ''
    if not re.fullmatch(r'(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)', version):
        raise ValueError(f'Expected a stable {tag_prefix}X.Y.Z tag')
    return VALIDATION['changelog_section'](changelog, version)


def verify_release(release, tag):
    if (release['tag_name'] != tag or release['draft'] is not False or
            release['prerelease'] is not False or not release['published_at']):
        raise ValueError('Existing release is not the expected published stable release')


def publish(api, tag, commit, notes):
    if not re.fullmatch(r'[0-9a-f]{40}', commit) or commit == '0' * 40:
        raise ValueError('Expected the exact tag commit SHA')
    path = '/releases/tags/' + quote(tag, safe='')
    try:
        release = api.request('GET', path)
    except APIError as error:
        if error.status != 404:
            raise
    else:
        verify_release(release, tag)
        return 'existing'
    try:
        release = api.request('POST', '/releases', {
            'tag_name': tag, 'target_commitish': commit, 'name': tag, 'body': notes,
            'draft': False, 'prerelease': False, 'make_latest': 'legacy',
        })
    except APIError as error:
        if error.status != 422:
            raise
        # A concurrent successful publisher is the only acceptable collision.
        release = api.request('GET', path)
        verify_release(release, tag)
        return 'existing'
    verify_release(release, tag)
    return 'created'


def tag_context(tag):
    git = VALIDATION['git']
    commit = git('rev-parse', 'HEAD').strip()
    if git('rev-parse', f'refs/tags/{tag}^{{commit}}').strip() != commit:
        raise ValueError('Checkout does not match the dereferenced tag')
    git('merge-base', '--is-ancestor', commit, 'refs/remotes/origin/main')
    policy = VALIDATION['policy_at'](commit, os.environ.get('RELEASE_POLICY_PATH', DEFAULT_POLICY))
    version = VALIDATION['check_current'](commit, policy)
    if tag != policy['tag_prefix'] + version or not policy['outputs']['github_release']:
        raise ValueError('Tag or GitHub Release output differs from the policy')
    changelog = VALIDATION['read_file'](commit, policy['changelog'])
    notes = release_notes(changelog, tag, policy['tag_prefix'])
    return commit, policy, notes


def verify_npm(manifest_path, tag, policy):
    manifest = json.loads(Path(manifest_path).read_text(encoding='utf-8'))
    names = sorted(package['name'] for package in manifest['packages'])
    if names != sorted(policy['outputs']['packages']):
        raise ValueError('npm manifest packages differ from the release policy packages')
    if policy['tag_prefix'] + manifest['version'] != tag:
        raise ValueError('npm manifest version differs from the release tag')
    subprocess.run(['node', str(DIRECTORY / 'npm-publication.cjs'), 'verify', manifest_path], check=True)


def main():
    arguments = sys.argv[1:]
    npm_manifest = None
    if len(arguments) == 3 and arguments[:2] == ['publish', '--npm-manifest']:
        npm_manifest = arguments[2]
    elif not (arguments == ['publish'] or (len(arguments) == 2 and arguments[0] == 'notes')):
        raise ValueError('Usage: github-release.py publish [--npm-manifest PATH] | notes OUTPUT_PATH')
    # release-tag.yml publishes right after tagging on a branch push, so it names the tag explicitly.
    tag = os.environ.get('RELEASE_TAG') or os.environ['GITHUB_REF_NAME']
    commit, policy, notes = tag_context(tag)
    if arguments[0] == 'notes':
        Path(sys.argv[2]).write_text(notes + '\n', encoding='utf-8')
        return
    if npm_manifest is None and policy['outputs']['packages']:
        raise ValueError('Standalone publisher requires a GitHub-only release policy, or --npm-manifest')
    if npm_manifest is not None and not policy['outputs']['packages']:
        raise ValueError('--npm-manifest requires a release policy listing packages')
    api = GitHub(os.environ['GITHUB_REPOSITORY'], os.environ['GH_TOKEN'], os.environ['GITHUB_API_URL'])
    if TAGGING['existing_commit'](api, tag) != commit:
        raise ValueError('Remote tag does not match the validated commit')
    if npm_manifest is not None:
        verify_npm(npm_manifest, tag, policy)
    logging.info('%s release %s', publish(api, tag, commit, notes), tag)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as error:
        logging.error('Release publication failed: %s', error)
        sys.exit(1)
