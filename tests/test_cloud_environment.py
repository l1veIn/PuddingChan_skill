"""Smoke test the public cloud helpers independently of the user's PATH."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CloudEnvironmentTest(unittest.TestCase):
    def test_private_interpreter_without_system_tools(self):
        # Use the very interpreter running this suite (can be the managed python.exe).
        # Keep Windows runtime variables but remove user site packages and tool paths.
        env = {k: v for k, v in os.environ.items()
               if k.upper() in {"SYSTEMROOT", "WINDIR", "TMP", "TEMP", "TMPDIR", "LANG"}}
        env["PATH"] = ""
        with tempfile.TemporaryDirectory(prefix="角色 预检 ") as tmp:
            def run(*args):
                result = subprocess.run(
                    [sys.executable, "-I", "-X", "utf8", "-B", *args], cwd=tmp,
                    env=env, capture_output=True, encoding="utf-8", timeout=60,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout

            scripts = ROOT / "scripts"
            run(scripts / "cloud_queue.py", "--help")
            run(scripts / "lanes.py", "--help")
            run("-c", """
import runpy, sys
from pathlib import Path
import numpy as np
from PIL import Image
tools = runpy.run_path(sys.argv[1])
with tools["encoder"](Path("参考片.mp4"), (64, 64), cloud=True) as add:
    for i in range(120):
        add(np.full((64, 64, 3), i, dtype=np.uint8), i)
Image.new("RGBA", (500, 500), "blue").save("0001.png")
""", scripts / "lanes.py")
            result = json.loads(run(scripts / "compare_native.py", "--scan", tmp))
            self.assertEqual(result["scanned"], 1)
            self.assertFalse(result["approved"])


if __name__ == "__main__":
    unittest.main()
