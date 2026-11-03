import os
import stat
import tempfile
import unittest

from sw import tokenfile


class TokenFileTest(unittest.TestCase):
    def test_written_for_the_user_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "sub", "config.json")
            tokenfile.write("abc", 47100, path)
            self.assertEqual(tokenfile.read(path), {"token": "abc", "port": 47100})
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)

    def test_no_file_no_config(self):
        self.assertEqual(tokenfile.read("/nonexistent/config.json"), {})
