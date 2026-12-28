import os
from pathlib import Path
import runpy
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

VERIFY = Path(__file__).resolve().parents[1] / 'verify.py'
module = runpy.run_path(str(VERIFY))


class VerifyInstallTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.now = 0
        self.sleeps = []
        self.calls = []
        self.targets = []

    def verify(self, outcome, name='Example.Pkg', version='1.2.3.dev38'):
        def sleep(seconds):
            self.now += seconds
            self.sleeps.append(seconds)

        def run(command, *, timeout):
            target = Path(command[command.index('--target') + 1])
            self.assertTrue(target.is_dir())
            self.assertEqual(list(target.iterdir()), [])
            (target / 'install_fixture.py').write_text('VALUE = 42\n')
            self.calls.append((self.now, timeout, command))
            self.targets.append(target)
            if isinstance(outcome, Exception):
                self.now += timeout
                raise outcome
            return outcome(self.now) if callable(outcome) else outcome

        target = None
        try:
            target = module['verify_installable'](name, version, self.directory, run=run,
                                                  clock=lambda: self.now, sleep=sleep)
            return target
        finally:
            self.assertEqual(list(self.directory.iterdir()), [target] if target else [])

    def test_exact_fresh_install_is_exposed_to_the_callers_smoke_test(self):
        output = self.directory.parent / f'{self.directory.name}-github-output'
        self.addCleanup(output.unlink, missing_ok=True)
        main = module['main']
        with patch.object(sys, 'argv', [str(VERIFY), 'Example.Pkg', '1.2.3.dev38']), \
                patch.dict(os.environ, {'GITHUB_OUTPUT': str(output), 'RUNNER_TEMP': str(self.directory)}), \
                patch.dict(main.__globals__, {'verify_installable': self.successful_install}):
            main()
        self.assertEqual(len(self.targets), 1)
        self.assertEqual(output.read_text(), f'install-path={self.targets[0]}\n')
        target = output.read_text().strip().split('=', 1)[1]
        result = subprocess.run([sys.executable, '-c', 'from install_fixture import VALUE; assert VALUE == 42'],
                                cwd=self.directory, env={**os.environ, 'PYTHONPATH': str(target)},
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls, [(0, 660, [sys.executable, '-m', 'pip', '--isolated', '--no-input', 'install',
                          '--index-url', 'https://pypi.org/simple', '--no-cache-dir', '--ignore-installed',
                          '--target', str(self.targets[0]), 'example-pkg==1.2.3.dev38'])])
        self.assertEqual(self.sleeps, [])

    def successful_install(self, package, version, directory):
        self.assertEqual(Path(directory), self.directory)
        return self.verify(0, package, version)

    def test_install_can_succeed_after_index_cache_expires(self):
        self.verify(lambda now: 0 if now >= 600 else 1, version='1.2.3')
        self.assertEqual(self.calls[-1][:2], (600, 60))
        self.assertEqual(self.calls[-1][2][-1], 'example-pkg==1.2.3')
        self.assertEqual(len(set(self.targets)), 21)

    def test_expiry_stops_retries(self):
        with self.assertRaisesRegex(ValueError, 'example-pkg==1.2.3.dev38.*660s'):
            self.verify(1)
        self.assertEqual(sum(self.sleeps), 660)
        self.assertEqual(self.calls[-1][:2], (630, 30))

    def test_hanging_install_cannot_overrun_deadline(self):
        with self.assertRaisesRegex(ValueError, 'not installable'):
            self.verify(subprocess.TimeoutExpired('pip', 660))
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.now, 660)
        self.assertEqual(self.sleeps, [])

    def test_invalid_inputs_never_run_pip(self):
        for name, version in (('--help', '1.2.3'), ('package[extra]', '1.2.3'), ('pkg', '>=1.2.3'),
                              ('pkg', '1.2.3rc1'), ('pkg', '1.2.3.dev01'), ('pkg', '1.2.3; extra')):
            with self.subTest(name=name, version=version), self.assertRaises(ValueError):
                self.verify(0, name, version)
        self.assertEqual(self.calls, [])

    def test_pip_process_ignores_machine_configuration(self):
        with patch.object(subprocess, 'Popen') as popen:
            process = popen.return_value.__enter__.return_value
            process.wait.return_value = 0
            self.assertEqual(module['run_pip'](['pip'], timeout=7), 0)
            self.assertTrue(popen.call_args.kwargs['start_new_session'])
            self.assertEqual(popen.call_args.kwargs['env']['PIP_CONFIG_FILE'], os.devnull)
            process.wait.assert_called_once_with(timeout=7)

    def test_pip_timeout_kills_the_process_group_and_propagates(self):
        error = subprocess.TimeoutExpired('pip', 7)
        with patch.object(subprocess, 'Popen') as popen, patch.object(os, 'killpg') as killpg:
            process = popen.return_value.__enter__.return_value
            process.wait.side_effect = error
            process.pid = 123
            for kill_error in (None, ProcessLookupError):
                killpg.side_effect = kill_error
                with self.subTest(kill_error=kill_error), self.assertRaises(subprocess.TimeoutExpired) as raised:
                    module['run_pip'](['pip'], timeout=7)
                self.assertIs(raised.exception, error)
            self.assertEqual(killpg.call_count, 2)
            killpg.assert_called_with(123, signal.SIGKILL)
