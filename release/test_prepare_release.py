import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('prepare-release.py')
spec = importlib.util.spec_from_file_location('prepare_release', SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

REPO = 'org/repo'
POLICY = '.github/release-policy.json'
DATE = '2026-12-09'
CHANGELOG = '# Changelog\n\n## [{0}] - 2026-11-01\n\n### Added\n\n- first\n'


class PrepareReleaseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        previous = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(os.chdir, previous)
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'user.email', 'test@example.com')
        self.pulls = {}

    def git(self, *args):
        return subprocess.check_output(['git', *args], text=True).strip()

    def write(self, path, text):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text)

    def baseline(self, version='1.2.0', source=None, files=None, changelog=None):
        source = source or {'path': 'VERSION', 'format': 'text'}
        self.write(POLICY, json.dumps({
            'release_branch': 'main', 'version': source, 'mirrors': [], 'tag_prefix': 'v',
            'changelog': 'CHANGELOG.md', 'outputs': {'github_release': False, 'packages': []}}))
        for path, text in (files or {'VERSION': f'{version}\n'}).items():
            self.write(path, text)
        self.write('CHANGELOG.md', changelog if changelog is not None else CHANGELOG.format(version))
        self.git('add', '-A')
        self.git('commit', '-qm', f'chore(release): v{version}')
        self.git('tag', f'v{version}')
        self.git('checkout', '-qb', 'develop')

    def squash(self, number, title, api_title=None):
        self.git('commit', '-qm', f'{title} (#{number})', '--allow-empty')
        self.pulls[number] = api_title or title

    def merge(self, number, title, branch=None):
        branch = branch or f'feature/{number}'
        self.git('checkout', '-qb', branch)
        self.git('commit', '-qm', 'wip: internal commit', '--allow-empty')
        self.git('checkout', '-q', 'develop')
        self.git('merge', '-q', '--no-ff', '-m', f'Merge pull request #{number} from org/{branch}', branch)
        self.pulls[number] = title

    def hotfix_release(self, number):
        # A tagged hotfix on main, back-merged into develop: its merge commit's second parent is the tag.
        self.git('checkout', '-q', 'main')
        self.write('VERSION', '1.2.1\n')
        self.write('CHANGELOG.md', CHANGELOG.format('1.2.0').replace('## [1.2.0]', '## [1.2.1] - 2026-11-02\n\n### Fixed\n\n- hot\n\n## [1.2.0]'))
        self.git('commit', '-qam', 'fix: hot (#99)')
        self.git('tag', 'v1.2.1')
        self.git('checkout', '-q', 'develop')
        self.git('merge', '-q', '--no-ff', '-m', f'Merge pull request #{number} from org/release/back-merge-v1.2.1', 'v1.2.1')

    def fetch(self, repository, number):
        self.assertEqual(repository, REPO)
        return {'title': self.pulls[number], 'merged_at': '2026-12-01T00:00:00Z'}

    def prepare(self):
        return module.prepare(POLICY, REPO, DATE, fetch=self.fetch)

    def test_reference_example(self):
        self.baseline()
        self.squash(10, 'feat(deck): add hand view')
        self.merge(11, 'fix: clamp score')
        self.hotfix_release(12)
        self.squash(13, 'ci: cache deps')
        self.squash(14, 'fix!: drop v1 route')
        result = self.prepare()
        notes = ('### Breaking changes\n\n- drop v1 route ([#14](https://github.com/org/repo/pull/14))\n\n'
                 '### Added\n\n- **deck:** add hand view ([#10](https://github.com/org/repo/pull/10))\n\n'
                 '### Fixed\n\n- clamp score ([#11](https://github.com/org/repo/pull/11))')
        self.assertEqual(result, {'version': '2.0.0', 'tag': 'v2.0.0', 'previous': '1.2.1',
                                  'previous_tag': 'v1.2.1', 'notes': notes})
        self.assertEqual(Path('VERSION').read_text(), '2.0.0\n')
        self.assertTrue(Path('CHANGELOG.md').read_text().startswith(
            f'# Changelog\n\n## [2.0.0] - {DATE}\n\n{notes}\n\n## [1.2.1] - 2026-11-02\n'))
        self.assertEqual(self.git('log', '-1', '--format=%s'), 'chore(release): v2.0.0')
        self.assertEqual(self.git('status', '--porcelain'), '')
        self.assertNotIn(12, self.pulls)

    def test_untagged_back_merge_is_read_as_a_chore_pr(self):
        self.baseline()
        self.squash(5, 'fix: one')
        self.git('checkout', '-q', 'main')
        self.git('commit', '-qm', 'chore: untagged on main (#6)', '--allow-empty')
        self.git('checkout', '-q', 'develop')
        self.git('merge', '-q', '--no-ff', '-m', 'Merge pull request #7 from org/main', 'main')
        self.pulls[7] = 'chore(release): back-merge main into develop after #6'
        self.assertEqual(self.prepare()['notes'], '### Fixed\n\n- one ([#5](https://github.com/org/repo/pull/5))')

    def test_bump_rules(self):
        cases = (('1.2.0', ['fix: a', 'docs: b'], '1.2.1'), ('1.2.0', ['feat: a', 'fix: b'], '1.3.0'),
                 ('1.2.0', ['refactor(x)!: a'], '2.0.0'), ('0.4.0', ['feat!: a'], '0.5.0'),
                 ('0.4.3', ['feat: a'], '0.5.0'), ('0.4.3', ['perf: a'], '0.4.4'))
        for previous, titles, expected in cases:
            with self.subTest(previous=previous, titles=titles):
                entries = [module.CONVENTIONAL.match(t).groupdict() for t in titles]
                entries = [{**e, 'breaking': bool(e['breaking'])} for e in entries]
                self.assertEqual(module.next_version(previous, entries), expected)

    def test_maintenance_only_release(self):
        self.baseline()
        self.squash(5, 'ci: a')
        self.squash(6, 'chore(deps): b')
        self.squash(7, 'chore(release): back-merge v1.2.0')
        result = self.prepare()
        self.assertEqual(result['version'], '1.2.1')
        self.assertEqual(result['notes'], '### Maintenance\n\n- a ([#5](https://github.com/org/repo/pull/5))\n'
                         '- **deps:** b ([#6](https://github.com/org/repo/pull/6))')

    def test_maintenance_is_dropped_next_to_user_facing_changes(self):
        self.baseline()
        self.squash(5, 'ci: a')
        self.squash(6, 'fix: b')
        self.assertEqual(self.prepare()['notes'], '### Fixed\n\n- b ([#6](https://github.com/org/repo/pull/6))')

    def test_pr_title_wins_over_the_commit_subject(self):
        self.baseline()
        self.squash(5, 'wip', api_title='feat(api): real title')
        self.assertIn('- **api:** real title', self.prepare()['notes'])

    def test_non_conventional_titles_are_listed_together(self):
        self.baseline()
        self.squash(5, 'feature(url): read params')
        self.merge(6, 'Fix things')
        self.squash(7, 'fix: fine')
        with self.assertRaises(ValueError) as caught:
            self.prepare()
        self.assertIn('#5: feature(url): read params', str(caught.exception))
        self.assertIn('#6: Fix things', str(caught.exception))
        self.assertEqual(Path('VERSION').read_text(), '1.2.0\n')

    def test_hotfix_commits_without_a_pr_use_their_subject(self):
        self.baseline()
        self.git('checkout', '-q', '-b', 'hotfix/x', 'main')
        self.git('commit', '-qm', 'fix(auth): refresh token', '--allow-empty')
        sha = self.git('rev-parse', 'HEAD')
        result = self.prepare()
        self.assertEqual(result['notes'],
                         f'### Fixed\n\n- **auth:** refresh token ([{sha[:7]}](https://github.com/org/repo/commit/{sha}))')
        self.assertEqual(result['version'], '1.2.1')

    def test_prs_already_in_the_changelog_are_skipped(self):
        changelog = CHANGELOG.format('1.2.0') + '- old ([#5](https://github.com/org/repo/pull/5))\n'
        self.baseline(changelog=changelog)
        self.squash(5, 'feat: released by a squashed release')
        self.squash(6, 'fix: new')
        result = self.prepare()
        self.assertEqual((result['version'], '#5' in result['notes']), ('1.2.1', False))

    def test_links_to_other_repositories_do_not_mark_a_pr_as_released(self):
        changelog = (CHANGELOG.format('1.2.0') + '- dep ([other#45](https://github.com/org/lib/pull/45))\n'
                     '- dep ([#7](https://github.com/org/lib/pull/7))\n- mirror (PR #61)\n'
                     '- old ([#9](https://github.com/org/repo/issues/9))\n- old (#5, #6)\n- old (#12)\n')
        self.baseline(changelog=changelog)
        self.squash(45, 'fix: same number as upstream')
        self.squash(7, 'fix: same number as upstream')
        self.squash(61, 'fix: mirrored upstream as PR #61')
        self.squash(9, 'fix: already released through an issues link')
        self.squash(5, 'fix: released in a squash list')
        self.squash(6, 'fix: released in a squash list')
        self.squash(12, 'fix: released in a squash')
        notes = self.prepare()['notes']
        self.assertIn('[#45](https://github.com/org/repo/pull/45)', notes)
        self.assertIn('[#7](https://github.com/org/repo/pull/7)', notes)
        self.assertIn('[#61]', notes)
        self.assertNotIn('#9', notes)
        self.assertNotIn('pull/5)', notes)
        self.assertNotIn('pull/6)', notes)
        self.assertNotIn('pull/12)', notes)

    def test_unreleased_section_is_refused(self):
        self.baseline(changelog='# Changelog\n\n## [Unreleased]\n\n- x\n\n' + CHANGELOG.format('1.2.0')[13:])
        self.squash(5, 'fix: a')
        with self.assertRaisesRegex(ValueError, r'\[Unreleased\]'):
            self.prepare()

    def test_unreleased_inside_a_code_block_is_ignored_and_toc_is_kept_first(self):
        changelog = ('# Changelog\n\n## Table of Contents\n\n```\n## [Unreleased]\n```\n\n'
                     + CHANGELOG.format('1.2.0')[13:])
        self.baseline(changelog=changelog)
        self.squash(5, 'fix: a')
        self.prepare()
        text = Path('CHANGELOG.md').read_text()
        self.assertLess(text.index('## Table of Contents'), text.index('## [1.2.1]'))
        self.assertLess(text.index('## [1.2.1]'), text.index('## [1.2.0]'))

    def test_tag_must_be_an_ancestor(self):
        self.baseline()
        self.git('checkout', '-q', 'main')
        self.git('commit', '-qm', 'chore(release): v1.3.0', '--allow-empty')
        self.git('tag', 'v1.3.0')
        self.git('checkout', '-q', 'develop')
        self.squash(5, 'fix: a')
        with self.assertRaisesRegex(ValueError, 'v1.3.0 is not an ancestor'):
            self.prepare()

    def test_latest_tag_uses_semver_order(self):
        self.baseline(version='1.9.0')
        self.git('checkout', '-q', 'main')
        self.git('tag', 'v1.10.0-beta')
        self.git('tag', 'v1.10.0')
        self.git('tag', 'v1.2.0')
        self.assertEqual(module.latest_tag('v'), 'v1.10.0')

    def test_nothing_to_release(self):
        self.baseline()
        with self.assertRaisesRegex(ValueError, 'nothing to release'):
            self.prepare()

    def test_unmerged_pull_request_is_refused(self):
        self.baseline()
        self.squash(5, 'fix: a')
        with self.assertRaisesRegex(ValueError, 'not merged'):
            module.prepare(POLICY, REPO, DATE, fetch=lambda repository, number: {'title': 'fix: a', 'merged_at': None})

    def test_json_version_keeps_formatting(self):
        package = '{\n  "name": "app",\n  "version": "3.22.1",\n  "dependencies": {\n    "x": "3.22.1"\n  }\n}\n'
        self.baseline(version='3.22.1', source={'path': 'package.json', 'format': 'json', 'key': 'version'},
                      files={'package.json': package})
        self.squash(5, 'feat: a')
        self.prepare()
        self.assertEqual(Path('package.json').read_text(), package.replace('"version": "3.22.1"', '"version": "3.23.0"'))

    def test_toml_nested_key(self):
        pyproject = '[project]\nname = "api"\nversion = "18.0.1"\n\n[tool.other]\nname = "x"\n'
        self.baseline(version='18.0.1', source={'path': 'pyproject.toml', 'format': 'toml', 'key': 'project.version'},
                      files={'pyproject.toml': pyproject})
        self.squash(5, 'fix: a')
        self.prepare()
        self.assertEqual(Path('pyproject.toml').read_text(), pyproject.replace('18.0.1', '18.0.2'))

    def test_ambiguous_toml_version_fails(self):
        pyproject = '[project]\nversion = "18.0.1"\n\n[tool.x]\nversion = "18.0.1"\n'
        self.baseline(version='18.0.1', source={'path': 'pyproject.toml', 'format': 'toml', 'key': 'project.version'},
                      files={'pyproject.toml': pyproject})
        self.squash(5, 'fix: a')
        with self.assertRaisesRegex(ValueError, 'exactly one version'):
            self.prepare()

    def test_version_must_match_the_latest_tag(self):
        self.baseline()
        self.write('VERSION', '1.2.5\n')
        self.git('commit', '-qam', 'chore: drift')
        with self.assertRaises(ValueError):
            self.prepare()

    def test_cli_with_a_fake_gh(self):
        self.baseline()
        self.squash(5, 'feat: a')
        bin_dir = self.root / 'bin'
        self.write(bin_dir / 'gh', '#!/bin/sh\necho \'{"title": "feat: a", "merged_at": "2026-12-01T00:00:00Z"}\'\n')
        (bin_dir / 'gh').chmod(0o755)
        env = {**os.environ, 'PATH': f'{bin_dir}{os.pathsep}{os.environ["PATH"]}'}
        result = subprocess.run([sys.executable, str(SCRIPT), POLICY, REPO, '--date', DATE],
                                capture_output=True, text=True, check=False, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['tag'], 'v1.3.0')
        failed = subprocess.run([sys.executable, str(SCRIPT), POLICY, REPO, '--date', 'today'],
                                capture_output=True, text=True, check=False, env=env)
        self.assertEqual((failed.returncode, failed.stdout), (1, ''))
        self.assertIn('release preparation failed: ', failed.stderr)


if __name__ == '__main__':
    unittest.main()
