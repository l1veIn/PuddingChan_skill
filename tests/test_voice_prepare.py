"""Smoke a normal script invocation with one failed, retryable row."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class VoicePrepare(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg"),"needs FFmpeg")
    def test_direct_script_has_stdlib_queue_and_nonfinal_retry_plan(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project, game = root/"project", root/"game"
            (game/"SoundPacks").mkdir(parents=True)
            (project/"context").mkdir(parents=True)
            def put(path, content):
                (project/path).write_text(json.dumps(content),"utf8")
            put("project.json",{})
            put("context/job_slice.json",dict(client_root=str(game)))
            put("context/voice_catalog.json",dict(pack="unused",xml_sha256="0"*64,
                items=[dict(path="line",channels=1,rate=44100)]))
            put("lines.json",dict(sample=False,lines=[dict(path="line", label="Unreviewed")]))
            script = Path(__file__).parents[1]/"scripts/voice_prepare.py"
            p = subprocess.run([sys.executable,"-B","-X","utf8",script,"--workspace",project,
                "--plan","lines.json","--out","result","--workers","3"],capture_output=True,timeout=20)
            self.assertNotEqual(p.returncode,0)
            self.assertNotIn(b"Traceback",p.stderr)
            out = project/"result"
            self.assertFalse((out/"recipe.json").exists())
            self.assertTrue(json.loads((out/"partial_recipe.json").read_text("utf8"))["sample"])
            retry=json.loads((out/"retry_plan.json").read_text("utf8"))
            self.assertEqual([row["path"] for row in retry["lines"]],["line"])
            self.assertTrue(retry["sample"])
