import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('release-range.py')
spec = importlib.util.spec_from_file_location('release_range', SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ReleaseRangeTest(unittest.TestCase):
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
        self.first = self.commit('first')
        self.second = self.commit('second')
        self.publish(self.second)

    def git(self, *args):
        return subprocess.check_output(['git', *args], text=True).strip()

    def commit(self, message):
        self.git('commit', '-qm', message, '--allow-empty')
        return self.git('rev-parse', 'HEAD')

    def publish(self, sha):
        self.git('update-ref', 'refs/remotes/origin/main', sha)

    def cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False)

    def test_dispatch_replays_the_parent_to_commit_push(self):
        self.publish(self.commit('later'))
        self.assertEqual(module.dispatch_range(self.second), (self.first, self.second))

    def test_dispatch_requires_a_full_lowercase_non_zero_sha(self):
        for value in (self.second[:12], self.second.upper(), '0' * 40, '', 'main'):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'full commit SHA'):
                module.dispatch_range(value)

    def test_dispatch_rejects_a_non_commit_object(self):
        with self.assertRaisesRegex(ValueError, 'full commit SHA'):
            module.dispatch_range(self.git('rev-parse', f'{self.second}^{{tree}}'))

    def test_dispatch_rejects_a_root_commit(self):
        with self.assertRaisesRegex(ValueError, 'exactly one parent'):
            module.dispatch_range(self.first)

    def test_dispatch_rejects_merge_and_side_branch_commits(self):
        self.git('checkout', '-qb', 'side')
        side = self.commit('side')
        self.git('checkout', '-q', 'main')
        self.git('merge', '-q', '--no-ff', '-m', 'merge', 'side')
        merge = self.git('rev-parse', 'HEAD')
        self.publish(merge)
        with self.assertRaisesRegex(ValueError, 'exactly one parent'):
            module.dispatch_range(merge)
        with self.assertRaisesRegex(ValueError, 'first-parent'):
            module.dispatch_range(side)

    def test_dispatch_rejects_a_commit_absent_from_origin_main(self):
        with self.assertRaisesRegex(ValueError, 'first-parent'):
            module.dispatch_range(self.commit('unpushed'))

    def test_push_range_passes_through(self):
        result = self.cli('push', '0' * 40, self.second)
        self.assertEqual((result.returncode, result.stdout), (0, f'{"0" * 40} {self.second}\n'))

    def test_cli_dispatch_and_failures(self):
        result = self.cli('dispatch', self.second)
        self.assertEqual((result.returncode, result.stdout), (0, f'{self.first} {self.second}\n'))
        for args in (('dispatch', 'a' * 40), ('dispatch', 'short'), ('schedule',)):
            with self.subTest(args=args):
                result = self.cli(*args)
                self.assertEqual((result.returncode, result.stdout), (1, ''))
                self.assertIn('release range failed: ', result.stderr)


if __name__ == '__main__':
    unittest.main()
