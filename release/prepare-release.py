#!/usr/bin/env python3
"""Commit the next release (version bump and changelog section) generated from the titles of the PRs merged since the
latest release tag, for repositories that release without release-please.

Runs at the root of the caller's checkout with HEAD on the branch to release (develop or a hotfix branch). The first-parent
history from the tag maps each commit to its PR, whichever way it was merged: a squash commit ends in `(#N)`, a merge
commit reads `Merge pull request #N`. Back-merges of already tagged commits are skipped; a commit without a PR (a hotfix
commit) contributes its own subject. Prints {"version", "tag", "previous", "previous_tag", "notes"} as JSON.
"""

import argparse
import datetime
import json
import logging
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tomllib

VALIDATION = runpy.run_path(str(Path(__file__).resolve().with_name('validate-release.py')))
git = VALIDATION['git']
SEMVER = VALIDATION['SEMVER']

CONVENTIONAL = re.compile(
    r'(?P<type>feat|fix|perf|refactor|docs|revert|ci|test|chore|build|style)'
    r'(?:\((?P<scope>[^()]+)\))?(?P<breaking>!)?: (?P<subject>\S.*)\Z'
)
SECTIONS = (('Added', {'feat'}), ('Fixed', {'fix'}), ('Changed', {'perf', 'refactor', 'docs', 'revert'}))
MERGE_PR = re.compile(r'Merge pull request #(\d+) ')
SQUASH_PR = re.compile(r' \(#(\d+)\)\Z')
# This repository's own links, in the generator's /pull/ form or the older /issues/ form.
OWN_LINK = re.compile(r'https://github\.com/([\w.-]+/[\w.-]+)/(?:pull|issues)/(\d+)')
SQUASH_REF = re.compile(r'\(#(\d+(?:, ?#\d+)*)\)')
RELEASE_COMMIT = re.compile(r'chore\(release\)!?: ')
VERSION_HEADING = re.compile(r'## \[?\d+\.\d+\.\d+\b')
UNRELEASED_HEADING = re.compile(r'## \[?unreleased\b', re.IGNORECASE)


def fetch_pull_request(repository, number):
    result = subprocess.run(['gh', 'api', f'repos/{repository}/pulls/{number}'],
                            capture_output=True, text=True, check=False)
    if result.returncode:
        raise ValueError(f'cannot read pull request #{number}: {result.stderr.strip()}')
    return json.loads(result.stdout)


def parse_version(version):
    return tuple(map(int, version.split('.')))


def latest_tag(prefix):
    versions = [tag[len(prefix):] for tag in git('tag', '--list', f'{prefix}*').split()]
    versions = [version for version in versions if SEMVER.fullmatch(version)]
    if not versions:
        raise ValueError(f'no {prefix}X.Y.Z release tag found')
    return prefix + max(versions, key=parse_version)


def is_ancestor(commit, other):
    return subprocess.run(['git', 'merge-base', '--is-ancestor', commit, other], check=False).returncode == 0


def released_numbers(changelog, repository):
    # Links to other repositories and "PR #N" in prose are not this repository's PRs.
    own = {int(number) for name, number in OWN_LINK.findall(changelog) if name.lower() == repository.lower()}
    squashed = {int(number) for group in SQUASH_REF.findall(changelog) for number in re.findall(r'\d+', group)}
    return own | squashed


def collect(tag, repository, changelog, fetch):
    """Return the release's changes as (title, link) pairs, oldest first."""
    released = released_numbers(changelog, repository)
    changes, numbers = [], set()
    for line in git('rev-list', '--first-parent', '--reverse', '--parents', f'{tag}..HEAD').splitlines():
        commit, *parents = line.split()
        if len(parents) > 1 and is_ancestor(parents[1], tag):
            continue
        subject = git('show', '-s', '--format=%s', commit).strip()
        match = MERGE_PR.match(subject) or SQUASH_PR.search(subject)
        if match:
            number = int(match.group(1))
            if number in released or number in numbers:
                continue
            pull = fetch(repository, number)
            if not pull.get('merged_at'):
                raise ValueError(f'pull request #{number} referenced by {commit[:7]} is not merged')
            numbers.add(number)
            # Release and back-merge PRs carry no change of their own.
            if RELEASE_COMMIT.match(pull['title'].strip()):
                continue
            changes.append((pull['title'].strip(), f'[#{number}](https://github.com/{repository}/pull/{number})', number))
        elif not RELEASE_COMMIT.match(subject):
            changes.append((subject, f'[{commit[:7]}](https://github.com/{repository}/commit/{commit})', None))
    return changes


def next_version(previous, entries):
    major, minor, patch = parse_version(previous)
    if any(entry['breaking'] for entry in entries) and major:
        return f'{major + 1}.0.0'
    if any(entry['breaking'] or entry['type'] == 'feat' for entry in entries):
        return f'{major}.{minor + 1}.0'
    return f'{major}.{minor}.{patch + 1}'


def render(entries):
    def line(entry):
        scope = f"**{entry['scope']}:** " if entry['scope'] else ''
        return f"- {scope}{entry['subject']} ({entry['link']})"

    groups = [('Breaking changes', [entry for entry in entries if entry['breaking']])]
    rest = [entry for entry in entries if not entry['breaking']]
    groups += [(name, [entry for entry in rest if entry['type'] in types]) for name, types in SECTIONS]
    if not any(items for _, items in groups):
        groups = [('Maintenance', entries)]
    return '\n\n'.join(f'### {name}\n\n' + '\n'.join(map(line, items)) for name, items in groups if items)


def insert_section(changelog, section):
    lines = changelog.splitlines(keepends=True)
    headings = VALIDATION['changelog_headings']([line.rstrip('\r\n') for line in lines])
    if any(UNRELEASED_HEADING.match(text) for _, text in headings):
        raise ValueError('the changelog still has an [Unreleased] section: release it by hand or remove it first')
    index = next((index for index, text in headings if VERSION_HEADING.match(text)), None)
    if index is None:
        return changelog.rstrip('\n') + '\n\n' + section + '\n'
    return ''.join(lines[:index]) + section + '\n\n' + ''.join(lines[index:])


def write_version(source, previous, version):
    path = Path(VALIDATION['repository_path'](source['path']))
    text = path.read_text()
    if source['format'] == 'text':
        updated = text.replace(previous, version, 1) if text.strip() == previous else None
    else:
        key = re.escape(source['key'].split('.')[-1])
        pattern = (rf'("{key}"\s*:\s*"){re.escape(previous)}(")' if source['format'] == 'json'
                   else rf'(?m)(^[ \t]*["\']?{key}["\']?[ \t]*=[ \t]*["\']){re.escape(previous)}(["\'])')
        updated, count = re.subn(pattern, rf'\g<1>{version}\g<2>', text)
        if count != 1:
            updated = None
    if updated is None:
        raise ValueError(f"cannot find exactly one version {previous} to replace in {source['path']}")
    obj = updated.strip() if source['format'] == 'text' else (
        json.loads(updated) if source['format'] == 'json' else tomllib.loads(updated))
    for part in source['key'].split('.') if source['format'] != 'text' else ():
        obj = obj.get(part) if isinstance(obj, dict) else None
    if obj != version:
        raise ValueError(f"replacing {previous} in {source['path']} did not set the version key")
    path.write_text(updated)


def prepare(policy_path, repository, date, fetch=fetch_pull_request):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository):
        raise ValueError('repository must be owner/name')
    policy = VALIDATION['policy_at']('HEAD', policy_path)
    tag = latest_tag(policy['tag_prefix'])
    previous = tag[len(policy['tag_prefix']):]
    if not is_ancestor(tag, 'HEAD'):
        raise ValueError(f'{tag} is not an ancestor of HEAD: back-merge it first')
    if VALIDATION['check_current']('HEAD', policy) != previous:
        raise ValueError(f'the version at HEAD is not {previous}, the latest tag')
    changelog_path = Path(VALIDATION['repository_path'](policy['changelog']))
    changelog = changelog_path.read_text()
    entries, invalid = [], []
    for title, link, number in collect(tag, repository, changelog, fetch):
        match = CONVENTIONAL.match(title)
        if match:
            entries.append({**match.groupdict(), 'breaking': bool(match['breaking']), 'link': link})
        else:
            invalid.append(f'  {"#" + str(number) if number else link}: {title}')
    if invalid:
        raise ValueError('rename these pull requests (or reword these commits) with a conventional title, then rerun:\n'
                         + '\n'.join(invalid))
    if not entries:
        raise ValueError(f'nothing to release since {tag}')
    version = next_version(previous, entries)
    notes = render(entries)
    changelog_path.write_text(insert_section(changelog, f'## [{version}] - {date}\n\n{notes}'))
    for source in [policy['version'], *policy['mirrors']]:
        write_version(source, previous, version)
    new_tag = policy['tag_prefix'] + version
    paths = sorted({policy['changelog'], policy['version']['path'], *(m['path'] for m in policy['mirrors'])})
    git('add', '--', *paths)
    git('commit', '-q', '-m', f'chore(release): {new_tag}', '--', *paths)
    if VALIDATION['check_current']('HEAD', policy) != version:
        raise ValueError('the release commit does not validate')
    return {'version': version, 'tag': new_tag, 'previous': previous, 'previous_tag': tag, 'notes': notes}


def main(arguments):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('policy')
    parser.add_argument('repository')
    parser.add_argument('--date', default=datetime.datetime.now(datetime.UTC).date().isoformat())
    args = parser.parse_args(arguments)
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', args.date):
        raise ValueError('date must be YYYY-MM-DD')
    sys.stdout.write(json.dumps(prepare(args.policy, args.repository, args.date)) + '\n')


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    try:
        main(sys.argv[1:])
    except (ValueError, KeyError, TypeError, OSError) as error:
        logging.error('release preparation failed: %s', error)
        sys.exit(1)
