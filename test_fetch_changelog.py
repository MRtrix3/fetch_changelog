from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import Mock, patch


class FetchChangelogTests(unittest.TestCase):
  def run_script(self, status, *options):
    script = Path(__file__).with_name('fetch_changelog')
    self.out = StringIO()
    self.err = StringIO()
    git = [b'main', b'origin/main', b'https://github.com/MRtrix3/mrtrix3.git',
           b'abc Merge pull request #2 from sample/other\n'
           b'aaa Merge pull request #2 from sample/other\n'
           b'def Merge pull request #2206 from sample/fix\n']
    missing = Mock(status_code=status)
    missing.json.return_value = {'message': 'error'}
    found = Mock(status_code=200)
    found.json.return_value = {'title': 'Later fix', 'user': {'login': 'sample'}, 'body': None}
    with patch.object(sys, 'argv', [str(script), '--tag=3.0.4', *options]), \
         patch('builtins.open', side_effect=FileNotFoundError), \
         patch('subprocess.check_output', side_effect=git), \
         patch('requests.get', side_effect=[missing, found]) as self.get, \
         redirect_stdout(self.out), redirect_stderr(self.err):
      runpy.run_path(str(script))

  def test_missing_pull_does_not_hide_later_entries(self):
    self.run_script(404)
    self.assertTrue(self.get.call_args[0][0].endswith('/pulls/2206'))
    self.assertIn('/pulls/2', self.err.getvalue())
    self.assertIn('404', self.err.getvalue())
    self.assertNotIn('error', self.out.getvalue())
    self.assertIn('Later fix', self.out.getvalue())
    self.assertIn('/pull/2206)', self.out.getvalue())

  def test_other_failures_still_stop_the_script(self):
    for status in (403, 500):
      with self.subTest(status=status), self.assertRaises(SystemExit) as exit:
        self.run_script(status)
      self.assertEqual(exit.exception.code, 1)
      self.get.assert_called_once()

  def test_no_fetch(self):
    with self.assertRaises(SystemExit) as exit:
      self.run_script(404, '--no-fetch')
    self.assertEqual(exit.exception.code, 0)
    self.get.assert_not_called()
