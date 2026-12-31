"""Offline checks for contributions. Signing and trust checks stay with the release tooling."""
from pathlib import Path
import base64
import gzip
import json
import unittest

ROOT = Path(__file__).resolve().parents[1]
K = ROOT / "knowledge"


def data(name):
    return json.loads((K / name).read_text("utf-8"))


class Knowledge(unittest.TestCase):
    def test_generic_image_workflow_keeps_its_own_delivery(self):
        catalog = json.loads((ROOT / "workflows.json").read_text("utf-8"))
        rows = [item for item in catalog["templates"] if item["id"] == "generic_img"]
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row.get("base_type", row["id"]), "generic_img")
        steps = row["steps"]
        self.assertTrue(any(s["display"] == "compare" and s["stage"] == "05_skills_fx" for s in steps))
        self.assertEqual(steps[-1]["stage"], "07_deliver")
        self.assertIn("references/independent.md#通用图像", (ROOT / "SKILL.md").read_text("utf-8"))

    def test_template_and_data_versions(self):
        doc = json.loads((ROOT / "updates/v1.json").read_text("utf-8"))
        last = json.loads(gzip.decompress(base64.b64decode(doc["payload"])))
        self.assertEqual(set(last), {"workflows.json", "knowledge/version.json", "knowledge/jobs.json",
                                    "knowledge/buffs.json", "knowledge/motion_annotations.json",
                                    "knowledge/budget_lanes.json", "knowledge/theater_aliases.tsv"})
        current = {name: (ROOT / name).read_text("utf-8") for name in last}
        self.assertLessEqual(set(current), set(json.loads((ROOT / "package.json").read_text())["files"]))
        sequence = data("version.json")["sequence"]
        previous = json.loads(last["knowledge/version.json"])["sequence"]
        if current != last:
            self.assertGreater(sequence, previous, "Bump the knowledge sequence when editing tables")
        before = {v["id"]: v for v in json.loads(last["workflows.json"])["templates"]}
        for row in json.loads(current["workflows.json"])["templates"]:
            old = before.pop(row["id"], None)
            if old and row != old:
                self.assertGreater(row["version"], old["version"], row["id"])
        self.assertFalse(before)

    def test_jobs_buffs_and_replays(self):
        jobs = {e["job_id"]: e["replay_folder"].lower() for e in data("jobs.json")}
        self.assertEqual(len(jobs), 18)
        reps = set()
        for line in (K / "theater_aliases.tsv").read_text("utf-8").splitlines():
            if line.startswith("#"):
                continue
            key, title, _, source, *tail = line.split("\t")
            self.assertNotIn(key, reps)
            self.assertIn(source, {"checked","alias","linked","caption","estimated","historical"})
            self.assertTrue(title)
            self.assertNotIn("..", key)
            reps.add(key)
        names, previews, slayers = set(), set(), set()
        for e in data("buffs.json")["entries"]:
            name = e["file_name"].lower()
            self.assertRegex(name, r"^[a-z0-9_-]+\.bk2$")
            self.assertNotIn(name, names)
            names.add(name)
            owner = jobs[e["job_id"]]
            for rep in e["previews"]:
                self.assertEqual(rep.split("/")[0], owner)
                self.assertNotIn(rep, previews)
                previews.add(rep)
            if e["label"] == "散打":
                slayers.add(owner)
        self.assertGreaterEqual(len(names), 72)
        self.assertEqual(slayers, {"fighter", "atfighter"})

    def test_lane_ids_and_frame_bounds(self):
        rigs = data("motion_annotations.json")["rigs"]
        lanes = data("budget_lanes.json")
        self.assertEqual(set(lanes), set(rigs))
        for job, rig in rigs.items():
            ids = set()
            for seg in rig["segments"]:
                self.assertNotIn(seg["id"], ids)
                ids.add(seg["id"])
                self.assertTrue(1 <= len(seg["frames"]) <= 10)
                self.assertTrue(all(0 <= f < rig["expected"] for f in seg["frames"]))
            for triple in lanes[job]["groups"] + lanes[job]["candidates"]:
                self.assertEqual(len(set(triple)), 3)
                self.assertLessEqual(set(triple), ids)
            self.assertLessEqual(set(lanes[job]["reasons"]), ids)
