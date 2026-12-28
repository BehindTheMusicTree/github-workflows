import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

import tomlkit
import yaml

ROOT = Path(__file__).resolve().parents[1]
STAGE = runpy.run_path(str(ROOT / 'release/python-prerelease.py'))['stage_version']


class StageVersionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        previous = Path.cwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, previous)
        self.nested = self.root / 'packages/alpha'
        self.nested.mkdir(parents=True)
        self.source = (
            '[project]\nname = "alpha-pkg"\nversion = "2.3.4" # base\n'
            'description = "Fixture"\nreadme = "README.md"\n'
            '[build-system]\nrequires = ["setuptools", "wheel"]\nbuild-backend = "setuptools.build_meta"\n'
            '[tool.setuptools]\npy-modules = ["alpha"]\n'
        )
        for directory in (self.root, self.nested):
            (directory / 'pyproject.toml').write_text(self.source)
            (directory / 'README.md').write_text('Fixture package.\n')
            (directory / 'alpha.py').write_text('VALUE = 1\n')
        self.lock = self.root / 'uv.lock'
        self.lock.write_text('leave unchanged\n')

    def test_stage_changes_only_selected_project_version(self):
        for directory, other in ((self.nested, self.root), (self.root, self.nested)):
            with self.subTest(directory=directory):
                project = directory / 'pyproject.toml'
                selected = '.' if directory == self.root else 'packages/alpha'
                self.assertEqual(STAGE('Alpha.Pkg', '2.3.4.dev38', selected), '2.3.4.dev38')
                self.assertEqual(project.read_text(), self.source.replace('2.3.4', '2.3.4.dev38'))
                self.assertEqual((other / project.name).read_text(), self.source)
                self.assertEqual(self.lock.read_text(), 'leave unchanged\n')
                project.write_text(self.source)

    def test_rejects_bad_source_without_writing(self):
        for name, version, directory in (
                ('beta', '2.3.4.dev38', '.'), ('alpha-pkg', '2.3.5.dev38', '.'),
                ('alpha-pkg', '2.3.4', '.'), ('alpha-pkg', '2.3.4.dev38', 'packages/../packages/alpha')):
            with self.subTest(name=name, version=version, directory=directory), self.assertRaises(ValueError):
                STAGE(name, version, directory)
        self.assertEqual((self.root / 'pyproject.toml').read_text(), self.source)
        for source in (self.source.replace('version = "2.3.4"', 'dynamic = ["version"]'),
                       self.source.replace('version = "2.3.4" # base\n', '')):
            project = self.nested / 'pyproject.toml'
            project.write_text(source)
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, 'static project.version'):
                STAGE('alpha-pkg', '2.3.4.dev38', 'packages/alpha')
            self.assertEqual(project.read_text(), source)

    def test_rejects_symlink_before_writing(self):
        (self.root / 'alias').symlink_to(self.nested, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'symlinks'):
            STAGE('alpha-pkg', '2.3.4.dev38', 'alias')
        project = self.nested / 'pyproject.toml'
        project.unlink()
        project.symlink_to(self.root / project.name)
        with self.assertRaisesRegex(ValueError, 'regular pyproject.toml'):
            STAGE('alpha-pkg', '2.3.4.dev38', 'packages/alpha')
        self.assertEqual(project.read_text(), self.source)

    def test_build_nested_prerelease(self):
        version = STAGE('alpha-pkg', '2.3.4.dev38', 'packages/alpha')
        dist = self.root / 'dist'
        commands = [
            [sys.executable, '-m', 'build', '--no-isolation', '--outdir', str(dist), '--', 'packages/alpha'],
            [sys.executable, '-m', 'twine', 'check', '--strict', str(dist / '*')],
            [sys.executable, str(ROOT / 'release/python-artifact.py'), 'manifest-prerelease', 'alpha-pkg',
             version, str(dist)],
        ]
        for command in commands:
            result = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(tomlkit.parse((self.nested / 'pyproject.toml').read_text())['project']['version'], version)
        manifest = json.loads((dist / 'manifest.json').read_text())
        self.assertEqual(manifest['version'], version)
        self.assertEqual(set(manifest['files']), {f'alpha_pkg-{version}-py3-none-any.whl', f'alpha_pkg-{version}.tar.gz'})


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.workflows = ROOT / '.github/workflows'
        self.prerelease = yaml.load((self.workflows / 'build-python-prerelease.yml').read_text(), Loader=yaml.BaseLoader)
        self.stable = yaml.load((self.workflows / 'publish-python.yml').read_text(), Loader=yaml.BaseLoader)
        self.build = self.prerelease['jobs']['build']

    def test_only_default_branch_non_delete_push_is_allowed(self):
        gate = next(step for step in self.build['steps'] if step.get('id') == 'provenance')['run']
        good = {'EVENT': 'push', 'REF': 'refs/heads/develop', 'DEFAULT_BRANCH': 'develop', 'DELETED': 'false'}
        for changes, allowed in (({}, True), ({'DEFAULT_BRANCH': 'main'}, False),
                                 ({'REF': 'refs/tags/develop'}, False), ({'DELETED': 'true'}, False),
                                 ({'EVENT': 'pull_request'}, False), ({'EVENT': 'workflow_dispatch'}, False),
                                 ({'DEFAULT_BRANCH': ''}, False), ({'DELETED': ''}, False)):
            with self.subTest(changes=changes):
                result = subprocess.run(['bash', '-ec', gate], env={**os.environ, **good, **changes},
                                        capture_output=True, check=False)
                self.assertEqual(result.returncode == 0, allowed, result.stderr)

    def test_checkouts_build_commands_and_outputs_are_explicit(self):
        checkouts = [step['with'] for step in self.build['steps'] if step.get('uses', '').startswith('actions/checkout@')]
        self.assertEqual([step['ref'] for step in checkouts], ['${{ github.sha }}', '${{ job.workflow_sha }}'])
        self.assertTrue(all(step['persist-credentials'] == 'false' for step in checkouts))
        self.assertEqual(self.prerelease['permissions'], {'contents': 'read'})
        prerelease_call = self.prerelease['on']['workflow_call']
        self.assertEqual(set(prerelease_call['outputs']), {'version', 'artifact-name', 'foundation-sha'})
        self.assertEqual(self.build['outputs']['version'], '${{ steps.prerelease.outputs.version }}')
        for workflow, command in ((self.stable, 'manifest'), (self.prerelease, 'manifest-prerelease')):
            step = next(step for step in workflow['jobs']['build']['steps']
                        if step.get('name') == 'Build and check wheel and sdist')
            self.assertIn(f'build-python.sh {command} ', step['run'])
        self.assertEqual(self.stable['on']['workflow_call']['inputs']['release-tag']['required'], 'true')
        self.assertNotIn('release-tag', prerelease_call['inputs'])

    def test_prerelease_is_not_a_tag_release_workflow(self):
        path = 'BehindTheMusicTree/github-workflows/.github/workflows/build-python-prerelease.yml'
        rules = json.loads((ROOT / 'conformance/rules.json').read_text())
        self.assertNotIn(path, rules['release_workflows'])
        check = runpy.run_path(str(ROOT / 'release/check-workflow-pins.py'))['check']
        with tempfile.TemporaryDirectory() as directory:
            caller = Path(directory) / 'caller.yml'
            caller.write_text(f'    uses: {path}@' + 'a' * 40 + '\n')
            check(Path(directory), 'b' * 40)
            caller.write_text(caller.read_text().replace('build-python-prerelease', 'publish-python'))
            with self.assertRaisesRegex(ValueError, 'align them in one PR'):
                check(Path(directory), 'b' * 40)
