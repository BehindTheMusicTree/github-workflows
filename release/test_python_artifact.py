import hashlib
import importlib.util
import io
from http.client import IncompleteRead
import json
import os
import shutil
import ssl
import subprocess
import sys
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError, URLError
import zipfile

spec = importlib.util.spec_from_file_location('python_artifact', Path(__file__).with_name('python-artifact.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class PythonArtifactTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.dist = self.root / 'dist'
        self.dist.mkdir()
        self.wheel = self.dist / 'example_pkg-1.2.3-py3-none-any.whl'
        self.sdist = self.dist / 'example_pkg-1.2.3.tar.gz'
        self.write_archives()
        self.manifest = module.distributions('Example.Pkg', '1.2.3', self.dist)
        (self.dist / 'manifest.json').write_text(json.dumps(self.manifest))

    def write_archives(self, name='example-pkg', version='1.2.3', tar_format=tarfile.PAX_FORMAT, extra=(),
                       filename_version='1.2.3'):
        if filename_version != '1.2.3':
            self.wheel.unlink(missing_ok=True)
            self.sdist.unlink(missing_ok=True)
            self.wheel = self.dist / f'example_pkg-{filename_version}-py3-none-any.whl'
            self.sdist = self.dist / f'example_pkg-{filename_version}.tar.gz'
        metadata = f'Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n'.encode()
        with zipfile.ZipFile(self.wheel, 'w') as archive:
            archive.writestr(f'example_pkg-{filename_version}.dist-info/METADATA', metadata)
        with tarfile.open(self.sdist, 'w:gz', format=tar_format) as archive:
            member = tarfile.TarInfo(f'example_pkg-{filename_version}/PKG-INFO')
            member.size = len(metadata)
            archive.addfile(member, io.BytesIO(metadata))
            for path in extra:
                archive.addfile(tarfile.TarInfo(path))

    def page(self, manifest_files=None, **changes):
        data = {'meta': {'api-version': '1.1'}, 'name': 'example-pkg', 'files': [
            {'filename': filename, 'hashes': {'sha256': digest}, 'yanked': False}
            for filename, digest in (self.manifest['files'] if manifest_files is None else manifest_files).items()]}
        data.update(changes)
        return data

    def response(self, manifest_files=None, **changes):
        data = self.page(manifest_files, **changes)
        def opener(request, timeout):
            self.assertEqual(request.full_url, 'https://pypi.org/simple/example-pkg/')
            self.assertEqual(request.get_header('Accept'), 'application/vnd.pypi.simple.v1+json')
            self.assertEqual(timeout, 30)
            return io.BytesIO(json.dumps(data).encode())
        return opener

    def sequence(self, *outcomes):
        """Opener returning (or raising) each outcome in turn; `calls` counts the reads."""
        calls = []
        def opener(request, timeout):
            calls.append(request.full_url)
            outcome = outcomes[min(len(calls), len(outcomes)) - 1]
            if isinstance(outcome, Exception):
                raise outcome
            return io.BytesIO(json.dumps(outcome).encode())
        opener.calls = calls
        return opener

    def attempt_verify(self, opener, wait_seconds=660):
        now = [0.0]
        sleeps = []
        def sleep(seconds):
            sleeps.append(seconds)
            now[0] += seconds
        try:
            module.verify('example-pkg', '1.2.3', self.dist, opener, 'pypi', wait_seconds, sleep, lambda: now[0])
        except Exception as error:
            return sleeps, error
        return sleeps, None

    @staticmethod
    def failing(error):
        def opener(*args, **kwargs):
            raise error
        return opener

    def prepare(self, opener):
        return module.prepare('example-pkg', '1.2.3', self.dist, self.root / 'pending', opener)

    def test_testpypi_uses_its_own_api_url(self):
        urls = []
        def opener(request, timeout):
            urls.append(request.full_url)
            raise HTTPError(request.full_url, 404, 'missing', {}, None)
        self.assertEqual(module.registry_files('example-pkg', '1.2.3', opener, 'testpypi'), {})
        self.assertEqual(urls, ['https://test.pypi.org/simple/example-pkg/'])

    def test_unknown_registry_fails_before_any_lookup(self):
        for registry in ['', 'PyPI', 'https://evil.example', 'test']:
            with self.subTest(registry=registry), self.assertRaisesRegex(ValueError, 'Unknown registry'):
                module.prepare('example-pkg', '1.2.3', self.dist, self.root / 'pending',
                               self.failing(AssertionError('must not query')), registry)
            self.assertFalse((self.root / 'pending').exists())
        with self.assertRaisesRegex(ValueError, 'Unknown registry'):
            module.registry_files('example-pkg', '1.2.3', self.failing(AssertionError('must not query')), 'nope')

    def test_manifest_checks_both_formats_and_hashes(self):
        self.assertEqual(self.manifest['package'], 'example-pkg')
        self.assertEqual(self.manifest['files'], {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (self.wheel, self.sdist)})

    def test_only_404_means_absent_and_stages_both_files(self):
        self.assertTrue(self.prepare(self.failing(HTTPError('url', 404, 'missing', {}, None))))
        self.assertEqual({path.name for path in (self.root / 'pending').iterdir()}, set(self.manifest['files']))

    def test_identical_retry_needs_no_upload(self):
        self.assertFalse(self.prepare(self.response()))
        self.assertEqual(list((self.root / 'pending').iterdir()), [])

    def test_partial_retry_stages_only_missing_file(self):
        self.assertTrue(self.prepare(self.response({self.wheel.name: self.manifest['files'][self.wheel.name]})))
        staged = list((self.root / 'pending').iterdir())
        self.assertEqual([path.name for path in staged], [self.sdist.name])
        self.assertEqual(staged[0].read_bytes(), self.sdist.read_bytes())

    def test_mismatched_hash_or_filename_never_stages_anything(self):
        for files in ({self.wheel.name: '0' * 64}, {'example_pkg-1.2.3-py2-none-any.whl': '0' * 64}):
            with self.subTest(files=files), self.assertRaises(ValueError):
                self.prepare(self.response(files))
            self.assertFalse((self.root / 'pending').exists())

    def test_registry_errors_are_not_absence(self):
        for error in [HTTPError('url', code, 'failure', {}, None) for code in (401, 403, 429, 500)] + [URLError('offline')]:
            with self.subTest(error=error), self.assertRaises(OSError):
                self.prepare(self.failing(error))
            self.assertFalse((self.root / 'pending').exists())

    def test_malformed_responses_fail_closed(self):
        valid_file = {'filename': self.wheel.name, 'hashes': {'sha256': '0' * 64}, 'yanked': False}
        for changes in ({'name': 'other'}, {'meta': {'api-version': '2.0'}}, {'meta': {}}, {'meta': {'api-version': 1}},
                        {'files': None}, {'files': [{}]}, {'files': [valid_file, valid_file]},
                        {'files': [{**valid_file, 'yanked': True}]},
                        {'files': [{**valid_file, 'yanked': 'reason'}]},
                        {'files': [{**valid_file, 'hashes': {'sha256': 'invalid'}}]},
                        {'files': [{**valid_file, 'hashes': {}}]}):
            with self.subTest(changes=changes), self.assertRaises((ValueError, TypeError, KeyError)):
                self.prepare(self.response(**changes))
            self.assertFalse((self.root / 'pending').exists())
        with self.assertRaises(ValueError):
            self.prepare(lambda *args, **kwargs: io.BytesIO(b'not JSON'))

    def test_other_versions_and_other_files_are_ignored(self):
        files = self.page()['files'] + [
            {'filename': 'example_pkg-1.2.2-py3-none-any.whl', 'hashes': {'sha256': '1' * 64}, 'yanked': True},
            {'filename': 'example-pkg-1.2.4.tar.gz', 'hashes': {'sha256': '2' * 64}, 'yanked': False},
            {'filename': 'example_pkg-1.2.3.zip', 'hashes': {'sha256': '3' * 64}, 'yanked': False}]
        self.assertFalse(self.prepare(self.response(files=files)))

    def test_file_of_this_version_outside_the_manifest_fails(self):
        files = self.page()['files'] + [
            {'filename': 'example_pkg-1.2.3-py2-none-any.whl', 'hashes': {'sha256': '1' * 64}, 'yanked': False}]
        with self.assertRaisesRegex(ValueError, 'differs'):
            self.prepare(self.response(files=files))

    def test_verify_succeeds_on_first_read_without_sleeping(self):
        opener = self.sequence(self.page())
        self.assertEqual(self.attempt_verify(opener), ([], None))
        self.assertEqual(len(opener.calls), 1)

    def test_verify_waits_for_the_index_to_catch_up(self):
        wheel_only = {self.wheel.name: self.manifest['files'][self.wheel.name]}
        opener = self.sequence(HTTPError('url', 404, 'missing', {}, None), self.page(wheel_only), self.page())
        sleeps, error = self.attempt_verify(opener)
        self.assertIsNone(error)
        self.assertEqual(sleeps, [5, 10])
        self.assertEqual(len(opener.calls), 3)

    def test_verify_gives_up_at_the_deadline(self):
        opener = self.sequence(self.page({}))
        sleeps, error = self.attempt_verify(opener)
        self.assertIsInstance(error, ValueError)
        self.assertIn('does not yet contain every intended distribution', str(error))
        self.assertEqual(sleeps[:4], [5, 10, 20, 30])
        self.assertEqual(sum(sleeps), 660)
        self.assertEqual(len(opener.calls), len(sleeps) + 1)

    def test_verify_with_zero_wait_reads_once(self):
        opener = self.sequence(self.page({}))
        sleeps, error = self.attempt_verify(opener, 0)
        self.assertIsInstance(error, ValueError)
        self.assertEqual((sleeps, len(opener.calls)), ([], 1))

    def test_verify_retries_transient_registry_errors(self):
        for error in [HTTPError('url', code, 'failure', {}, None) for code in (429, 500, 503)] + [
                URLError('offline'), TimeoutError('slow'), ConnectionResetError('reset'),
                ssl.SSLError('handshake'), IncompleteRead(b'{')]:
            with self.subTest(error=error):
                opener = self.sequence(error, self.page())
                sleeps, raised = self.attempt_verify(opener)
                self.assertIsNone(raised)
                self.assertEqual((sleeps, len(opener.calls)), ([5], 2))

    def test_verify_reports_a_persistent_transient_error_at_the_deadline(self):
        sleeps, error = self.attempt_verify(self.sequence(HTTPError('url', 503, 'down', {}, None)), 20)
        self.assertIsInstance(error, ValueError)
        self.assertIn('503', str(error))
        self.assertEqual(sum(sleeps), 20)

    def test_verify_fails_at_once_on_other_client_errors(self):
        for code in (400, 401, 403, 410):
            with self.subTest(code=code):
                opener = self.sequence(HTTPError('url', code, 'failure', {}, None), self.page())
                sleeps, error = self.attempt_verify(opener)
                self.assertIsInstance(error, HTTPError)
                self.assertEqual((sleeps, len(opener.calls)), ([], 1))

    def test_verify_fails_at_once_on_a_diverging_digest_or_malformed_page(self):
        wheel_only = {self.wheel.name: self.manifest['files'][self.wheel.name]}
        for outcome in ({self.wheel.name: '0' * 64}, {'example_pkg-1.2.3-py2-none-any.whl': '0' * 64}):
            with self.subTest(outcome=outcome):
                opener = self.sequence(self.page(wheel_only), self.page(outcome))
                sleeps, error = self.attempt_verify(opener)
                self.assertIsInstance(error, ValueError)
                self.assertEqual((sleeps, len(opener.calls)), ([5], 2))
        for page in (self.page(name='other'), self.page(meta={'api-version': '2.0'}), {'files': []}):
            with self.subTest(page=page):
                opener = self.sequence(page)
                sleeps, error = self.attempt_verify(opener)
                self.assertIsInstance(error, (ValueError, KeyError))
                self.assertEqual((sleeps, len(opener.calls)), ([], 1))

    def test_prepare_never_retries(self):
        for opener in (self.sequence(self.page({}), self.page()), self.sequence(HTTPError('url', 503, 'down', {}, None))):
            with self.subTest(opener=opener):
                try:
                    self.prepare(opener)
                except OSError:
                    pass
                self.assertEqual(len(opener.calls), 1)
                shutil.rmtree(self.root / 'pending', ignore_errors=True)

    def test_downloaded_artifact_mismatch_fails_before_registry_lookup(self):
        self.write_archives(name='example-pkg')
        with zipfile.ZipFile(self.wheel, 'a') as archive:
            archive.writestr('extra.txt', 'changed bytes')
        with self.assertRaisesRegex(ValueError, 'manifest'):
            self.prepare(self.failing(AssertionError('must not query PyPI')))

    def test_stale_staging_directory_is_rejected(self):
        (self.root / 'pending').mkdir()
        (self.root / 'pending' / 'old.whl').write_text('stale')
        with self.assertRaises(FileExistsError):
            self.prepare(self.response())

    def test_missing_or_extra_distributions_fail(self):
        self.sdist.unlink()
        with self.assertRaises(ValueError):
            module.distributions('example-pkg', '1.2.3', self.dist)
        self.write_archives()
        (self.dist / 'unexpected.txt').write_text('unexpected')
        with self.assertRaises(ValueError):
            module.distributions('example-pkg', '1.2.3', self.dist)

    def test_metadata_and_filenames_must_match_expected_identity(self):
        for name, version in [('other', '1.2.3'), ('example-pkg', '2.0.0')]:
            self.write_archives(name, version)
            with self.subTest(name=name, version=version), self.assertRaises(ValueError):
                module.distributions('example-pkg', '1.2.3', self.dist)
        self.write_archives()
        for path in [self.wheel, self.sdist]:
            renamed = path.with_name(path.name.replace('1.2.3', '2.0.0'))
            path.rename(renamed)
            with self.assertRaises(ValueError):
                module.distributions('example-pkg', '1.2.3', self.dist)
            renamed.rename(path)

    def test_gnu_format_sdist_fails(self):
        for extra in ((), ('example_pkg-1.2.3/' + 'x' * 120,)):
            self.write_archives(tar_format=tarfile.GNU_FORMAT, extra=extra)
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, r'example_pkg-1\.2\.3\.tar\.gz.*GNU'):
                module.distributions('example-pkg', '1.2.3', self.dist)

    def test_pax_sdist_with_long_paths_passes(self):
        self.write_archives(extra=('example_pkg-1.2.3/' + 'x' * 120,))
        self.assertEqual(len(module.distributions('example-pkg', '1.2.3', self.dist)['files']), 2)

    def test_prerelease_manifest_checks_both_formats_and_hashes(self):
        version = '1.2.3.dev38'
        self.write_archives(version=version, filename_version=version)
        result = subprocess.run([sys.executable, module.__file__, 'manifest-prerelease', 'Example.Pkg',
                                 version, str(self.dist)], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads((self.dist / 'manifest.json').read_text()), {
            'package': 'example-pkg', 'version': version, 'files': {
                path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (self.wheel, self.sdist)}})
        for operation, extra in ((module.distributions, ()), (module.prepare, (self.root / 'pending',)),
                                 (module.verify, ())):
            lookup = {'opener': self.failing(AssertionError('must not query'))} if extra or operation is module.verify else {}
            with self.subTest(operation=operation.__name__), self.assertRaisesRegex(ValueError, 'stable X.Y.Z'):
                operation('example-pkg', version, self.dist, *extra, **lookup)

    def test_prerelease_rejects_noncanonical_versions(self):
        for version in ('1.2.3', '1.2.3rc1', '1.2.3.dev', '01.2.3.dev1', '1.2.3.dev01',
                        '1.2.3.dev1+local', '1.2.3.dev١', '1.2.3.dev1\n'):
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, 'X.Y.Z.devN'):
                module.distributions('example-pkg', version, self.dist, prerelease=True)

    def test_prerelease_rejects_invalid_distributions(self):
        version = '1.2.3.dev38'
        self.write_archives(version=version, filename_version='1.2.3.dev39')
        with self.assertRaisesRegex(ValueError, 'Wheel filename'):
            module.distributions('example-pkg', version, self.dist, prerelease=True)
        self.write_archives(version='1.2.3', filename_version=version)
        with self.assertRaisesRegex(ValueError, 'Distribution metadata'):
            module.distributions('example-pkg', version, self.dist, prerelease=True)
        self.write_archives(version=version, filename_version=version, tar_format=tarfile.GNU_FORMAT)
        with self.assertRaisesRegex(ValueError, 'GNU-format'):
            module.distributions('example-pkg', version, self.dist, prerelease=True)

    def test_invalid_package_or_unstable_version_fails(self):
        for package, version in [('bad/name', '1.2.3'), ('example-pkg', '1.2.3rc1'), ('example-pkg', '01.2.3')]:
            with self.subTest(package=package, version=version), self.assertRaises(ValueError):
                module.distributions(package, version, self.dist)


class SourceVersionTests(unittest.TestCase):
    def setUp(self):
        self.commit = 'a' * 40
        self.policy = {'tag_prefix': 'v', 'outputs': {'packages': ['example-pkg']}}
        self.validation = {
            'repository_path': module.runpy.run_path(str(Path(__file__).with_name('validate-release.py')))['repository_path'],
            'git': Mock(side_effect=[self.commit, self.commit, '']),
            'policy_at': Mock(return_value=self.policy),
            'check_current': Mock(return_value='1.2.3'),
        }

    def test_validates_exact_tag_main_ancestry_and_policy(self):
        self.assertEqual(module.source_version('example-pkg', 'v1.2.3', self.validation), '1.2.3')
        self.validation['git'].assert_any_call('rev-parse', 'refs/tags/v1.2.3^{commit}')
        self.validation['git'].assert_any_call('merge-base', '--is-ancestor', self.commit, 'refs/remotes/origin/main')
        self.validation['policy_at'].assert_called_once_with(self.commit, '.github/release-policy.json')
        self.validation['check_current'].assert_called_once_with(self.commit, self.policy)

    def test_empty_tag_fails_before_git(self):
        for tag in ['', None]:
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, 'tag is required'):
                module.source_version('example-pkg', tag, self.validation)
        self.validation['git'].assert_not_called()

    def test_wrong_tag_commit_fails(self):
        self.validation['git'].side_effect = [self.commit, 'b' * 40]
        with self.assertRaisesRegex(ValueError, 'tag commit'):
            module.source_version('example-pkg', 'v1.2.3', self.validation)

    def test_tag_version_or_package_contract_mismatch_fails(self):
        for package, tag in [('other', 'v1.2.3'), ('example-pkg', 'v2.0.0')]:
            self.validation['git'].side_effect = [self.commit, self.commit, '']
            with self.subTest(package=package, tag=tag), self.assertRaisesRegex(ValueError, 'contract'):
                module.source_version(package, tag, self.validation)

    def test_ancestry_or_version_validation_errors_propagate(self):
        self.validation['git'].side_effect = [self.commit, self.commit, ValueError('not on main')]
        with self.assertRaisesRegex(ValueError, 'not on main'):
            module.source_version('example-pkg', 'v1.2.3', self.validation)
        self.validation['git'].side_effect = [self.commit, self.commit, '']
        self.validation['check_current'].side_effect = ValueError('mirror mismatch')
        with self.assertRaisesRegex(ValueError, 'mirror mismatch'):
            module.source_version('example-pkg', 'v1.2.3', self.validation)


class RepositorySourceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'user.email', 'test@example.com')
        self.add_package('.', 'root-pkg', '1.0.0', 'v', '.github/release-policy.json')
        self.add_package('packages/alpha', 'alpha-pkg', '2.3.4', 'alpha-v', '.github/alpha.json')
        self.add_package('packages/beta', 'beta-pkg', '7.0.1', 'beta-v', '.github/beta.json')
        self.commit()
        for tag in ('v1.0.0', 'alpha-v2.3.4', 'beta-v7.0.1'):
            self.git('tag', '-a', tag, '-m', tag)
        previous = Path.cwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, previous)

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root, text=True).strip()

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def add_package(self, directory, name, version, prefix, policy_path):
        base = '' if directory == '.' else directory + '/'
        self.write(base + 'VERSION', version)
        self.write(base + 'pyproject.toml', (
            '[build-system]\nrequires = ["setuptools", "wheel"]\nbuild-backend = "setuptools.build_meta"\n'
            f'[project]\nname = "{name}"\nversion = "{version}"\n'
            'description = "Fixture"\nreadme = "README.md"\n'
            '[tool.setuptools]\npy-modules = ["sample"]\n'))
        self.write(base + 'sample.py', 'VALUE = 1\n')
        self.write(base + 'README.md', 'Fixture package.\n')
        self.write(base + 'CHANGELOG.md', f'## [{version}]\n\n- Release {name}.\n')
        policy = {
            'release_branch': 'main', 'version': {'path': base + 'VERSION', 'format': 'text'},
            'mirrors': [{'path': base + 'pyproject.toml', 'format': 'toml', 'key': 'project.version'}],
            'tag_prefix': prefix, 'changelog': base + 'CHANGELOG.md',
            'outputs': {'github_release': True, 'packages': [name]},
        }
        self.write(policy_path, json.dumps(policy))

    def commit(self):
        self.git('add', '.')
        self.git('commit', '-qm', 'fixture')
        self.git('update-ref', 'refs/remotes/origin/main', 'HEAD')

    def source(self, name='alpha-pkg', tag='alpha-v2.3.4', directory='packages/alpha', policy='.github/alpha.json'):
        return module.source_version(name, tag, package_directory_path=directory, release_policy_path=policy)

    def test_tag_of_another_commit_than_the_checkout_fails(self):
        self.write('sample.py', 'VALUE = 2\n')
        self.commit()
        with self.assertRaisesRegex(ValueError, 'tag commit'):
            module.source_version('root-pkg', 'v1.0.0')

    def test_publisher_checks_out_the_release_commit_not_the_tag(self):
        workflow = (Path(__file__).parent.parent / '.github/workflows/publish-python.yml').read_text()
        self.assertIn('ref: ${{ github.event.inputs.release-commit || github.sha }}', workflow)
        self.assertNotIn('git checkout', workflow)

    def test_root_defaults_are_compatible(self):
        self.assertEqual(module.source_version('root-pkg', 'v1.0.0'), '1.0.0')

    def test_nested_packages_use_independent_versions_policies_and_notes(self):
        self.assertEqual(self.source(), '2.3.4')
        self.assertEqual(self.source('beta-pkg', 'beta-v7.0.1', 'packages/beta', '.github/beta.json'), '7.0.1')

    def test_builds_root_and_nested_distributions_with_independent_versions(self):
        for directory, package, tag, policy in (
                ('.', 'root-pkg', 'v1.0.0', '.github/release-policy.json'),
                ('packages/alpha', 'alpha-pkg', 'alpha-v2.3.4', '.github/alpha.json'),
                ('packages/beta', 'beta-pkg', 'beta-v7.0.1', '.github/beta.json')):
            with self.subTest(package=package):
                version = self.source(package, tag, directory, policy)
                destination = self.root / 'built' / package
                result = subprocess.run(
                    [sys.executable, '-m', 'build', '--no-isolation', directory, '--outdir', str(destination)],
                    capture_output=True, text=True, check=False)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                result = subprocess.run(
                    [sys.executable, '-m', 'twine', 'check', '--strict',
                     *map(str, destination.iterdir())], capture_output=True, text=True, check=False)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                manifest = module.distributions(package, version, destination)
                self.assertEqual(manifest['version'], version)
                self.assertEqual(len(manifest['files']), 2)

    def test_wrong_policy_package_or_tag_fails(self):
        for changes in ({'policy': '.github/beta.json'}, {'name': 'beta-pkg'}, {'tag': 'beta-v7.0.1'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.source(**changes)

    def test_invalid_directory_or_policy_path_fails_before_git(self):
        for directory in ('', '..', '../escape', '/tmp', '-option', 'packages/../alpha',
                          'packages//alpha', './packages/alpha', 'packages\\alpha',
                          'missing', 'packages/alpha/VERSION', 'packages/alpha\n'):
            with self.subTest(directory=directory), self.assertRaises(ValueError):
                self.source(directory=directory)
        for policy in ('', '.', '../policy.json', '/tmp/policy.json', '-policy',
                       '.github//alpha.json', '.github/../alpha.json', '.github/alpha.json\n',
                       '.github/missing.json'):
            with self.subTest(policy=policy), self.assertRaises(ValueError):
                self.source(policy=policy)

    def test_directory_symlinks_inside_or_outside_repository_fail(self):
        (self.root / 'alias').symlink_to(self.root / 'packages', target_is_directory=True)
        (self.root / 'outside').symlink_to(self.root.parent, target_is_directory=True)
        for directory in ('alias/alpha', 'outside'):
            with self.subTest(directory=directory), self.assertRaises(ValueError):
                self.source(directory=directory)

    def test_invalid_package_policy_version_and_notes_fail(self):
        policy = (self.root / '.github/alpha.json').read_text()
        cases = [('.github/alpha.json', '{}'), ('packages/alpha/VERSION', '2.3.4rc1'),
                 ('packages/alpha/pyproject.toml', '[project]\nversion = "9.9.9"\n'),
                 ('packages/alpha/CHANGELOG.md', '## [2.3.4]\n\n### Added\n')]
        for path, text in cases:
            original = (self.root / path).read_text()
            self.write(path, text)
            self.commit()
            self.git('tag', '-f', 'alpha-v2.3.4')
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.source()
            self.write(path, original)
        self.assertEqual((self.root / '.github/alpha.json').read_text(), policy)

    def test_tag_commit_and_main_ancestry_still_required_for_nested_package(self):
        tagged = self.git('rev-parse', 'HEAD')
        self.write('unrelated', 'new commit')
        self.commit()
        with self.assertRaisesRegex(ValueError, 'tag commit'):
            self.source()
        self.git('tag', '-f', 'alpha-v2.3.4')
        self.git('update-ref', 'refs/remotes/origin/main', tagged)
        with self.assertRaisesRegex(ValueError, 'merge-base'):
            self.source()


if __name__ == '__main__':
    unittest.main()
