"""Start the offline component in an empty staging directory and verify its output."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = ["evidence.py", "investigator.py", "incidents.sql", "research-results.json"]


class StagedRelease(unittest.TestCase):
    def test_clean_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in FILES:
                shutil.copyfile(ROOT / name, Path(tmp) / name)
            # -S disables installed packages. Only synthetic fixtures and local code run.
            env = {"PATH": os.defpath, "HOME": tmp, "PYTHONNOUSERSITE": "1"}
            if "SYSTEMROOT" in os.environ:
                env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
            raw = subprocess.check_output(
                [sys.executable, "-BS", "evidence.py"],
                cwd=tmp,
                env=env,
                text=True,
                timeout=30,
            )
            self.assertEqual(
                json.loads(raw), json.loads((ROOT / "evidence.json").read_text())
            )


if __name__ == "__main__":
    unittest.main()
