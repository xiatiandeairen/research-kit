import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tools" / "data.py"


def run(*args, env=None):
    base = {k: v for k, v in os.environ.items() if k not in ("RESEARCH_KIT_DATA", "XDG_DATA_HOME")}
    base.update(env or {})
    return subprocess.run([sys.executable, str(DATA), *args], capture_output=True, text=True, env=base)


class DataDir(unittest.TestCase):
    def test_research_kit_data_wins_and_expands_home(self):
        r = run("dir", env={"RESEARCH_KIT_DATA": "~/rk", "XDG_DATA_HOME": "/xdg"})
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), str(Path.home() / "rk"))

    def test_xdg_data_home(self):
        r = run("dir", env={"XDG_DATA_HOME": "/xdg"})
        self.assertEqual(r.stdout.strip(), "/xdg/research-kit")

    def test_default_when_unset_or_empty(self):
        expected = str(Path.home() / ".local/share/research-kit")
        self.assertEqual(run("dir").stdout.strip(), expected)
        self.assertEqual(run("dir", env={"XDG_DATA_HOME": "", "RESEARCH_KIT_DATA": ""}).stdout.strip(), expected)

    def test_bad_usage_fails_with_usage(self):
        for args in ([], ["nope"]):
            r = run(*args)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("usage", r.stderr.lower())


if __name__ == "__main__":
    unittest.main()
