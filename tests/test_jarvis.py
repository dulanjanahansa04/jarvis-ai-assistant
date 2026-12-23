"""Basic tests. Run from the project root:  python -m unittest discover tests"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.commands import handle, is_online  # noqa: E402
from core import health  # noqa: E402


class TestCommands(unittest.TestCase):
    def test_help(self):
        self.assertIn("Commands:", handle("help"))

    def test_time(self):
        self.assertIn("The time is", handle("time"))

    def test_unknown(self):
        self.assertIn("don't understand", handle("blah blah"))

    def test_exit(self):
        self.assertEqual(handle("exit"), "EXIT")

    def test_is_online_returns_bool(self):
        self.assertIsInstance(is_online(timeout=0.5), bool)

    def test_diagnose_runs(self):
        report = health.diagnose()
        self.assertTrue(any("Memory:" in line for line in report))


if __name__ == "__main__":
    unittest.main()
