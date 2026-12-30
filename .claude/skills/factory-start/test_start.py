"""Offline launch checks. No network access or live process changes."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('starter', Path(__file__).with_name('start.py'))
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class StartTests(unittest.TestCase):
    def test_existing_does_not_restart(self):
        with patch.object(app, 'locked', return_value=True), patch.object(app, 'loaded', return_value=True), \
                patch.object(app.subprocess, 'run') as run, patch.object(app.subprocess, 'Popen') as spawn:
            app.start(False)
            run.assert_not_called()
            spawn.assert_not_called()

    def test_stopped_collector_reuses_existing_service(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(app, 'BOARD', Path(tmp)), \
                patch.object(app, 'PLIST', Path(tmp)/'job.plist'), \
                patch.object(app, 'locked', return_value=True), \
                patch.object(app, 'loaded', side_effect=[False, True, True]), \
                patch.object(app.subprocess, 'run') as run, patch.object(app.subprocess, 'Popen') as spawn:
            collector = app.BOARD/'collector/collect.py'
            collector.parent.mkdir()
            collector.touch()
            app.PLIST.write_bytes(app.plistlib.dumps({'ProgramArguments':['python3', str(collector)]}))
            app.start(False)
            app.start(False)
            run.assert_called_once_with(['launchctl', 'bootstrap', app.DOMAIN, str(app.PLIST)], check=True)
            spawn.assert_not_called()

    def test_missing_receiver_only(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(app, 'POLL', Path(tmp)), \
                patch.object(app, 'locked', side_effect=[False,False,True,True,True]), \
                patch.object(app, 'loaded', return_value=True), patch.object(app.subprocess, 'run') as run, \
                patch.object(app.subprocess, 'Popen') as spawn:
            run.return_value.returncode = 1
            app.start(False)
            app.start(False)
            spawn.assert_called_once()
            self.assertEqual(run.call_args.args[0][-1], '--prepare')
            self.assertTrue(all('install' not in c.args[0] for c in run.call_args_list))


if __name__ == '__main__':
    unittest.main()
