"""Offline fake MCP. No account, video service, media upload or billing."""
from contextlib import redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("cloud", Path(__file__).resolve().parents[1]/"scripts/cloud_queue.py")
cloud = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cloud)


class Stub:
    def __init__(self, root):
        self.root = root
        self.jobs = {}
        self.calls = []
        self.peak = 0
        self.signed = True
        self.break_after_ack = False
        self.unknown = False
        self.frames = 120
        self.price = 1
        self.extra_page = False

    def call(self, tool, **args):
        if tool == "studio_get_status":
            return {"stages": [{"id": "02_pilot", "status": "done" if self.signed else "waiting"}]}
        assert tool == "studio_video"
        action = args["action"]
        self.calls.append(action)
        if action == "list":
            if self.extra_page:
                if not args["offset"]:
                    return dict(items=[], scope=dict(has_more=True, next_offset=100))
                return dict(items=[dict(status="queued", segment="body:18+01+04")], scope=dict(has_more=False))
            return dict(items=[], scope=dict(has_more=False))
        if action in ("inspect", "body_inspect"):
            return dict(input_sha256=args["segment"], ready=True, credits=self.price,
                        video_price={"original_credits": 3, "credits": self.price},
                        references=[dict(frames=self.frames, seconds=5, sha256="a"*64)])
        if action in ("submit", "body_submit"):
            key = args["idempotency_key"]
            assert args["spend_approved"] and args["upload_approved"] and key not in self.jobs
            assert args["expected_user_id"] == 9 and args["max_credits"] >= self.price
            assert args["input_sha256"] == args["segment"]
            if action == "body_submit":
                assert args["role"] == "demo" and args["why"]
            self.jobs[key] = dict(id=key, project=args["project"], segment=args["segment"],
                                  status="queued", credits=self.price)
            self.peak = max(self.peak, sum(x["status"] != "succeeded" for x in self.jobs.values()))
            if self.unknown:
                raise TimeoutError("ack")
            return self.jobs[key]
        key = args["id"]
        if action == "refresh":
            if self.break_after_ack:
                raise TimeoutError("refresh")
            job = self.jobs[key]
            job["status"] = "running" if job["status"] == "queued" else "succeeded"
            return job
        if action == "download":
            path = self.root / (key + ".stub")
            path.write_text("stub", encoding="utf8")
            return dict(id=key, path=str(path), sha256=cloud.digest(path))
        raise AssertionError(action)


class QueueTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name)
        self.args = SimpleNamespace(plan=path/"plan.json", upload_consent=True, spend_consent=True,
                                    run=True, refresh=False, limit=4, window=3, timeout=10)
        self.data = [dict(project="trial", role="demo", segment="body:"+x, input_sha256="body:"+x,
                          expected_user_id=9, idempotency_key="request-"+x, max_credits=1,
                          review="已核定妆和末势，授权云录") for x in ["01","02","03","04"]]
        self.client = Stub(path)
        sleep = patch.object(cloud.time, "sleep", lambda n: None)
        sleep.start()
        self.addCleanup(sleep.stop)

    def execute(self):
        self.args.plan.write_text(json.dumps(self.data), encoding="utf8")
        with redirect_stdout(io.StringIO()):
            cloud.run(self.args, self.client)

    def test_unverified_long_control_stops_before_any_upload(self):
        self.client.frames = 124
        with self.assertRaisesRegex(ValueError, "120"):
            self.execute()
        self.assertFalse(self.client.jobs)

    def test_per_order_decisions(self):
        original = self.client.call
        sent = []

        def check(tool, **params):
            if params.get("action") in ("body_submit", "submit"):
                sent.append((params["segment"], params.get("decision_id")))
            else:
                self.assertNotIn("decision_id", params)
            return original(tool, **params)

        for n, row in enumerate(self.data):
            row["decision_id"] = f"permission-{n}"
        self.client.call = check
        self.execute()
        self.assertEqual(sent, [(x["segment"], x["decision_id"]) for x in self.data])

    def test_windows_and_recovery(self):
        self.execute()
        self.assertEqual(self.client.peak, 3)
        self.execute()
        self.assertEqual(self.client.calls.count("body_submit"), 4)
        self.assertEqual(self.client.calls.count("download"), 4)

    def test_plan_only_inspects(self):
        self.args.run = False
        self.execute()
        self.assertEqual(set(self.client.calls), {"body_inspect"})
        item = json.loads(self.args.plan.with_suffix(".cloud.jsonl").read_text("utf8").splitlines()[0])
        self.assertEqual(item["video_price"], {"original_credits": 3, "credits": 1})
        self.assertEqual(item["credits"], 1)

    def test_budget_and_consent(self):
        self.args.limit = 3
        with self.assertRaises(ValueError): self.execute()
        self.args.limit = 4
        self.args.spend_consent = False
        with self.assertRaises(ValueError): self.execute()
        self.args.spend_consent, self.args.upload_consent = True, False
        with self.assertRaises(ValueError): self.execute()
        self.assertFalse(self.client.jobs)

    def test_overlapping_claims(self):
        self.data[1]["segment"] = "body:01+04+05"
        with self.assertRaisesRegex(ValueError, "重复认领"): self.execute()
        self.assertFalse(self.client.jobs)

    def test_overlapping_cloud_orders_on_later_page(self):
        self.client.extra_page = True
        with self.assertRaisesRegex(ValueError, "已有云单"): self.execute()
        self.assertFalse(self.client.jobs)
        self.assertEqual(self.client.calls.count("list"), 2)

    def test_single_pilot(self):
        self.data[0]["scope"] = "pilot"
        with self.assertRaises(ValueError): self.execute()
        self.assertFalse(self.client.jobs)
        self.client.signed = False
        self.data = self.data[:1]
        self.args.window = 1
        self.execute()
        self.assertEqual(len(self.client.jobs), 1)

    def test_failed_gate(self):
        self.client.signed = False
        with self.assertRaisesRegex(ValueError, "试录"): self.execute()
        self.assertFalse(self.client.jobs)

    def test_unknown_or_expensive_price(self):
        for price in (None, 2):
            self.client.price = price
            with self.assertRaisesRegex(ValueError, "核价"): self.execute()
        self.assertFalse(self.client.jobs)

    def test_unacknowledged_order_is_never_replayed(self):
        self.client.unknown = True
        with self.assertRaises(TimeoutError): self.execute()
        self.client.unknown = False
        with self.assertRaisesRegex(ValueError, "待确认"): self.execute()
        self.assertEqual(self.client.calls.count("body_submit"), 1)

    def test_disconnected_orders_recover_read_only(self):
        self.client.break_after_ack = True
        with self.assertRaises(TimeoutError): self.execute()
        self.assertEqual(len(self.client.jobs), 3)
        self.client.break_after_ack = False
        self.args.run, self.args.refresh = False, True
        self.client.calls.clear()
        self.execute()
        self.assertEqual(set(self.client.calls), {"refresh", "download"})
        self.assertEqual(len(self.client.jobs), 3)

    def test_ledger_cannot_be_silently_reset(self):
        self.execute()
        self.data.pop(0)
        with self.assertRaisesRegex(ValueError, "订单被移除"): self.execute()


if __name__ == "__main__":
    unittest.main()
