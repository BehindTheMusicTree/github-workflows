import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('publish_release', ROOT / 'release/github-release.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
TAG = 'v2.3.0'
COMMIT = 'a' * 40
RELEASE = {'tag_name': TAG, 'draft': False, 'prerelease': False, 'published_at': '2026-11-05'}


class FakeAPI:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    def request(self, method, path, data=None):
        self.calls.append((method, path, data))
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response


class PublishReleaseTests(unittest.TestCase):
    def test_tag_context_requires_tag_commit_main_policy_and_mirrors(self):
        policy = {'tag_prefix': 'v', 'changelog': 'CHANGELOG.md',
                  'outputs': {'github_release': True, 'packages': []}}
        calls = []
        def git(*args):
            calls.append(args)
            if args[0] == 'rev-parse':
                return COMMIT + '\n'
            return ''
        validation = {'git': git, 'policy_at': lambda *args: policy,
                      'check_current': lambda *args: '2.3.0',
                      'read_file': lambda *args: '## [2.3.0] - 2026-11-04\n\n- Notes\n'}
        with patch.dict(module.VALIDATION, validation), patch.dict('os.environ', {'RELEASE_POLICY_PATH': '.github/release-policy.json'}):
            self.assertEqual(module.tag_context(TAG), (COMMIT, policy, '- Notes'))
            self.assertIn(('merge-base', '--is-ancestor', COMMIT, 'refs/remotes/origin/main'), calls)
            with self.assertRaises(ValueError):
                module.tag_context('v2.4.0')
            with patch.dict(module.VALIDATION, {'check_current': lambda *args: (_ for _ in ()).throw(ValueError('mirror mismatch'))}):
                with self.assertRaises(ValueError):
                    module.tag_context(TAG)
            with patch.dict(module.VALIDATION, {'git': lambda *args: COMMIT if args == ('rev-parse', 'HEAD') else 'b' * 40}):
                with self.assertRaises(ValueError):
                    module.tag_context(TAG)

    def test_tag_context_reads_the_configured_policy_path(self):
        paths = []
        def policy_at(commit, path):
            paths.append(path)
            return {'tag_prefix': 'graph-v', 'changelog': 'CHANGELOG.md',
                    'outputs': {'github_release': True, 'packages': []}}
        validation = {'git': lambda *args: COMMIT + '\n' if args[0] == 'rev-parse' else '',
                      'policy_at': policy_at, 'check_current': lambda *args: '0.2.0',
                      'read_file': lambda *args: '## [0.2.0]\n\n- Notes\n'}
        with patch.dict(module.VALIDATION, validation), \
                patch.dict('os.environ', {'RELEASE_POLICY_PATH': '.github/graph-policy.json'}):
            self.assertEqual(module.tag_context('graph-v0.2.0')[2], '- Notes')
        self.assertEqual(paths, ['.github/graph-policy.json'])

    def test_changelog(self):
        text = '## [Unreleased]\n\n- Next\n\n## [2.3.0] - 2026-11-04\n\n### Added\n- Feature\n\n## [2.2.0]\n- Old\n'
        self.assertEqual(module.release_notes(text, TAG, 'v'), '### Added\n- Feature')
        for text in ('', '## [2.3.0]\n### Added\n', '## [2.3.0]\nA\n## [2.3.0]\nB'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                module.release_notes(text, TAG, 'v')
        with self.assertRaises(ValueError):
            module.release_notes('## [2.3.0]\nA', 'v2.3.0-rc.1', 'v')

    def test_prefixed_tag_and_release_please_heading(self):
        text = '## [0.2.0](https://github.com/o/r/compare/graph-v0.1.0...graph-v0.2.0) (2026-11-19)\n\n### Features\n* graph\n\n## [0.1.0]\n- Old\n'
        self.assertEqual(module.release_notes(text, 'graph-v0.2.0', 'graph-v'), '### Features\n* graph')
        for tag in ('v0.2.0', 'graph-v0.2', 'graph-v0.2.0-rc.1'):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                module.release_notes(text, tag, 'graph-v')

    def test_fenced_headings_preserve_complete_release_notes(self):
        for fence in ('```md', '~~~markdown', '````md'):
            close = fence.split('m')[0]
            notes = '- Example syntax:\n\n' + fence + '\n## Example\n## [2.3.0]\n' + close + '\n\n- Other fix.'
            text = '```md\n## [2.3.0]\n- Example version\n```\n\n## [2.3.0]\n\n' + notes + '\n\n## [2.2.0]\n- Old'
            with self.subTest(fence=fence):
                self.assertEqual(module.release_notes(text, TAG, 'v'), notes)

    def test_create_then_retry_without_duplicate(self):
        api = FakeAPI([module.APIError(404), RELEASE])
        self.assertEqual(module.publish(api, TAG, COMMIT, 'Notes'), 'created')
        self.assertEqual(api.calls[1], ('POST', '/releases', {
            'tag_name': TAG, 'target_commitish': COMMIT, 'name': TAG, 'body': 'Notes',
            'draft': False, 'prerelease': False, 'make_latest': 'legacy',
        }))
        api = FakeAPI([RELEASE])
        self.assertEqual(module.publish(api, TAG, COMMIT, 'Notes'), 'existing')
        self.assertEqual(len(api.calls), 1)

    def test_api_errors_never_mean_absence(self):
        for error in (module.APIError(401), module.APIError(403), module.APIError(429), module.APIError(500), OSError('network')):
            api = FakeAPI([error])
            with self.subTest(error=error), self.assertRaises((ValueError, OSError)):
                module.publish(api, TAG, COMMIT, 'Notes')
            self.assertEqual(len(api.calls), 1)

    def test_reject_unpublished_or_wrong_release(self):
        for change in ({'tag_name': 'v2.4.0'}, {'draft': True}, {'prerelease': True}, {'published_at': None}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                module.publish(FakeAPI([{**RELEASE, **change}]), TAG, COMMIT, 'Notes')

    def test_race_requires_a_published_release_and_creation_errors_fail(self):
        api = FakeAPI([module.APIError(404), module.APIError(422), RELEASE])
        self.assertEqual(module.publish(api, TAG, COMMIT, 'Notes'), 'existing')
        for status in (403, 500):
            with self.subTest(status=status), self.assertRaises(module.APIError):
                module.publish(FakeAPI([module.APIError(404), module.APIError(status)]), TAG, COMMIT, 'Notes')
        with self.assertRaises(module.APIError):
            module.publish(FakeAPI([module.APIError(404), module.APIError(422), module.APIError(404)]), TAG, COMMIT, 'Notes')

    def test_main_publishes_the_explicit_release_tag_over_the_branch_ref(self):
        policy = {'outputs': {'packages': []}}
        seen = []
        def context(tag):
            seen.append(tag)
            return COMMIT, policy, 'Notes'
        env = {'RELEASE_TAG': TAG, 'GITHUB_REF_NAME': 'main', 'GITHUB_REPOSITORY': 'o/r',
               'GH_TOKEN': 't', 'GITHUB_API_URL': 'https://api.github.com'}
        with patch.object(module, 'tag_context', context), patch.object(module, 'GitHub'), \
                patch.dict(module.TAGGING, {'existing_commit': lambda api, tag: COMMIT}), \
                patch.object(module, 'publish', return_value='created'), \
                patch.dict('os.environ', env), patch('sys.argv', ['github-release.py', 'publish']):
            module.main()
        self.assertEqual(seen, [TAG])


class NpmGatedReleaseTests(unittest.TestCase):
    """main() with the real npm-publication.cjs, a stubbed registry and a recorded GitHub API."""

    PACKAGES = ['@org/first', '@org/second']

    def run_main(self, registry, manifest_names=None, argv=None, packages=None):
        api = FakeAPI([module.APIError(404), RELEASE])
        policy = {'tag_prefix': 'v', 'outputs': {'packages': self.PACKAGES if packages is None else packages}}
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory, 'npm-manifest.json')
            manifest.write_text(json.dumps({'version': '2.3.0', 'packages': [
                {'name': name, 'file': f'p{index}.tgz', 'integrity': 'sha512-good'}
                for index, name in enumerate(manifest_names or self.PACKAGES)]}))
            stub = Path(directory, 'stub.cjs')
            # A virtual clock makes every pause instantaneous.
            stub.write_text(f'''let now = 0;
Date.now = () => now;
global.setTimeout = (resolve, ms) => {{ now += ms; setImmediate(resolve); }};
AbortSignal.timeout = () => undefined;
global.fetch = async url => {{
  const name = decodeURIComponent(url.split('/')[3]);
  const integrity = ({json.dumps(registry)})[name];
  if (!integrity) return {{ status: 404, ok: false }};
  return {{ status: 200, ok: true, json: async () => ({{ name, version: '2.3.0', dist: {{ integrity }} }}) }};
}};
''')
            env = {'RELEASE_TAG': TAG, 'GITHUB_REPOSITORY': 'o/r', 'GH_TOKEN': 't',
                   'GITHUB_API_URL': 'https://api.github.com', 'NODE_OPTIONS': f'--require={stub}'}
            arguments = ['publish', '--npm-manifest', str(manifest)] if argv is None else argv
            with patch.object(module, 'tag_context', lambda tag: (COMMIT, policy, 'Notes')), \
                    patch.object(module, 'GitHub', lambda *args: api), \
                    patch.dict(module.TAGGING, {'existing_commit': lambda api, tag: COMMIT}), \
                    patch.dict('os.environ', env), patch('sys.argv', ['github-release.py', *arguments]):
                try:
                    module.main()
                except Exception as error:
                    return api, error
        return api, None

    def test_creates_the_release_when_every_package_matches(self):
        api, error = self.run_main({name: 'sha512-good' for name in self.PACKAGES})
        self.assertIsNone(error)
        self.assertEqual([call[0] for call in api.calls], ['GET', 'POST'])

    def test_no_release_when_a_package_is_missing_or_differs(self):
        for registry in ({'@org/first': 'sha512-good'},
                         {'@org/first': 'sha512-good', '@org/second': 'sha512-other'}):
            with self.subTest(registry=registry):
                api, error = self.run_main(registry)
                self.assertIsInstance(error, module.subprocess.CalledProcessError)
                self.assertEqual(api.calls, [])

    def test_manifest_must_list_exactly_the_policy_packages(self):
        registry = {name: 'sha512-good' for name in self.PACKAGES}
        for names in (['@org/first'], ['@org/first', '@org/other']):
            with self.subTest(names=names):
                api, error = self.run_main(registry, manifest_names=names)
                self.assertIsInstance(error, ValueError)
                self.assertEqual(api.calls, [])

    def test_package_policy_requires_the_option_and_the_option_requires_packages(self):
        api, error = self.run_main({}, argv=['publish'])
        self.assertIsInstance(error, ValueError)
        api_without, error_without = self.run_main({}, packages=[])
        self.assertIsInstance(error_without, ValueError)
        self.assertEqual(api.calls + api_without.calls, [])


if __name__ == '__main__':
    unittest.main()
