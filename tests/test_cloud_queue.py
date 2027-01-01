"""Offline fake MCP. No account, video service, media upload or billing."""
from contextlib import redirect_stdout
import hashlib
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
        if action == "lookup_order":
            key = args["idempotency_key"]
            assert args == dict(action=action, project="trial", expected_user_id=9, idempotency_key=key)
            job = self.jobs.get(key, {})
            return dict(project="trial", user_id=9, key_hash=hashlib.sha256(key.encode()).hexdigest(),
                        id=job.get("id"), credits=job.get("credits"))
        if action in ("submit", "body_submit"):
            key = args["idempotency_key"]
            assert args["spend_approved"] and args["upload_approved"] and key not in self.jobs
            assert args["expected_user_id"] == 9 and args["max_credits"] >= self.price
            assert args["input_sha256"] == args["segment"]
            if action == "body_submit":
                assert args["role"] == "demo" and args["why"]
            self.jobs[key] = dict(id=f"vid_{len(self.jobs):032x}", project=args["project"], segment=args["segment"],
                                  status="queued", credits=self.price)
            self.peak = max(self.peak, sum(x["status"] != "succeeded" for x in self.jobs.values()))
            if self.unknown:
                raise TimeoutError("ack")
            return self.jobs[key]
        key = args["id"]
        if action == "refresh":
            if self.break_after_ack:
                raise TimeoutError("refresh")
            job = next(x for x in self.jobs.values() if x["id"] == key)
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

    def delegate(self, **overrides):
        self.client.names = {"studio_enable_autopilot", "studio_decision", "studio_video"}
        self.args.autopilot = True
        for row in self.data:
            row["decision_id"] = "first-grant"
        self.grant = dict(project="trial", id="first-grant", status="resolved", kind="authorize",
                          mode="automatic", decision=dict(source="delegated", action="grant"),
                          authorization=dict(operation="project_budget", account="9"),
                          budget=dict(active=True, remaining_credits=4))
        self.grant.update(overrides)
        self.checks = []
        original = self.client.call

        def check(tool, **params):
            self.assertNotEqual(tool, "studio_enable_autopilot")
            if tool == "studio_decision":
                self.assertEqual(params, dict(action="get", project="trial", id="first-grant"))
                self.checks.append(params)
                return self.grant
            if params.get("action") in ("body_submit", "submit"):
                self.assertEqual(params["decision_id"], "first-grant")
                if not self.grant["budget"].get("wallet_only"):
                    self.grant["budget"]["remaining_credits"] -= params["max_credits"]
            return original(tool, **params)

        self.client.call = check

    def test_delegated_reads_one_existing_grant_never_issues_another(self):
        self.delegate()
        self.execute()
        self.execute()
        self.assertEqual(len(self.checks), 4)
        self.assertEqual(len(self.client.jobs), 4)
        self.assertEqual(self.grant["budget"]["remaining_credits"], 0)

    def test_player_design_choice_uses_existing_cloud_grant_per_order(self):
        self.delegate(mode="manual", budget=dict(active=True, enabled=True, remaining_credits=4))
        self.execute()
        self.execute()
        self.assertEqual(len(self.checks), 4)
        self.assertEqual(len(self.client.jobs), 4)
        self.assertEqual(self.grant["mode"], "manual")
        self.assertEqual(self.grant["budget"]["remaining_credits"], 0)

    def test_manual_choice_cannot_reactivate_legacy_or_disabled_grants(self):
        self.delegate(mode="manual")
        for budget in (dict(active=False), dict(active=True, enabled=False), dict(enabled=True)):
            self.grant["budget"] = dict(budget, remaining_credits=4)
            with self.assertRaisesRegex(ValueError, "授权未生效"):
                self.execute()
        self.grant["budget"] = dict(active=True, enabled=True, remaining_credits=4)
        self.grant["decision"]["source"] = "desktop"
        with self.assertRaisesRegex(ValueError, "授权未生效"):
            self.execute()
        self.assertFalse(self.client.jobs)

    def test_delegated_requires_same_project_account_and_receipt(self):
        self.delegate()
        for field, value in [("project", "other"), ("expected_user_id", 8), ("decision_id", "second")]:
            original, self.data[-1][field] = self.data[-1][field], value
            with self.assertRaisesRegex(ValueError, "自动计划"):
                self.execute()
            self.data[-1][field] = original
        self.assertFalse(self.client.jobs)
        self.assertFalse(self.checks)

    def test_delegated_rejects_unknown_mode_lapsed_or_wrong_grant(self):
        self.delegate()
        for field, value in [("project", "other"), ("mode", "paused"), ("mode", "unknown"), ("status", "pending"),
                             ("decision", dict(action="grant", source="automatic")),
                             ("authorization", dict(operation="project_budget", account="3")),
                             ("budget", dict(active=False, remaining_credits=4))]:
            original, self.grant[field] = self.grant[field], value
            with self.assertRaisesRegex(ValueError, "授权未生效"):
                self.execute()
            self.grant[field] = original
        self.client.names.remove("studio_enable_autopilot")
        with self.assertRaisesRegex(ValueError, "不支持自动额度"):
            self.execute()
        self.assertFalse(self.client.jobs)

    def test_delegated_exhausted_recovers_only_prior_orders(self):
        self.delegate(budget=dict(active=True, remaining_credits=1))
        with self.assertRaisesRegex(ValueError, "剩余额度不足"):
            self.execute()
        self.assertEqual(len(self.client.jobs), 1)
        self.assertEqual(len(self.checks), 2)
        self.args.run, self.args.refresh, self.args.autopilot = False, True, False
        self.execute()
        self.assertEqual(len(self.checks), 2)
        self.assertEqual(self.client.calls.count("body_submit"), 1)
        self.assertEqual(self.client.calls.count("download"), 1)

    def test_delegated_price_drop_still_requires_fresh_quote(self):
        self.delegate()
        self.data[0]["max_credits"] = 2
        self.args.limit = 5
        with self.assertRaisesRegex(ValueError, "单价已变化"):
            self.execute()
        self.assertFalse(self.client.jobs)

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
        self.data[1]["segment"] = "body:01+04+01"
        with self.assertRaisesRegex(ValueError, "重复认领"): self.execute()
        self.assertFalse(self.client.jobs)

    def test_overlapping_cloud_orders_on_later_page(self):
        self.client.extra_page = True
        with self.assertRaisesRegex(ValueError, "已有云单"): self.execute()
        self.assertEqual(set(self.client.jobs), {"request-02", "request-03"})
        self.assertEqual(self.client.calls.count("download"), 2)
        self.assertEqual(self.client.calls.count("list"), 2)

    def test_unconfirmed_order_only_defers_its_own_lane_and_refresh_never_resubmits(self):
        original = self.client.call
        self.data[-1].update(segment="body:01", input_sha256="body:01")
        def check(tool, **params):
            job = original(tool, **params)
            if params["action"] in ("body_submit","refresh") and job is self.client.jobs.get("request-01"):
                job["status"] = "unknown"
            return job
        self.client.call = check
        with self.assertRaisesRegex(ValueError, r"body:01 vid_[0-9a-f]+ 待核对"):
            self.execute()
        self.assertEqual(set(self.client.jobs), {"request-01","request-02","request-03"})
        self.assertEqual(self.client.calls.count("download"), 2)
        self.assertEqual(self.client.calls.count("refresh"), 5)
        self.client.call = original
        self.args.run, self.args.refresh = False, True
        self.client.calls.clear()
        self.execute()
        self.assertEqual(self.client.calls, ["refresh","download"])

    def test_pilot_scope_is_not_an_interactive_gate(self):
        self.data[0]["scope"] = "pilot"
        self.client.signed = False
        self.data = self.data[:1]
        self.args.window = 1
        self.execute()
        self.assertEqual(len(self.client.jobs), 1)

    def test_authorized_batch_does_not_require_an_old_desktop_checkpoint(self):
        self.client.signed = False
        self.execute()
        self.assertEqual(self.client.calls.count("download"), 4)

    def test_wallet_without_batch_limit_allows_multiple_pilots_and_a_large_window(self):
        self.delegate(mode="manual", budget=dict(active=True, enabled=True, remaining_credits=None, wallet_only=True))
        self.args.window = 100
        self.args.limit = None
        self.client.signed = False
        for row in self.data[:3]:
            row["scope"] = "pilot"
        self.execute()
        self.assertEqual(len(self.client.jobs), 4)
        self.assertEqual(self.client.peak, 4)
        self.execute()
        self.assertEqual(self.client.calls.count("body_submit"), 4)

    def test_unknown_remaining_or_explicit_user_limits_never_infer_wallet(self):
        self.delegate(budget=dict(active=True, enabled=True, remaining_credits=None))
        self.args.limit = None
        for flag in (None, False, 1, "true"):
            self.grant["budget"]["wallet_only"] = flag
            with self.assertRaisesRegex(ValueError, "剩余额度不足"):
                self.execute()
        self.grant["budget"]["wallet_only"] = True
        self.args.limit = 2
        with self.assertRaisesRegex(ValueError, "超过指定上限"):
            self.execute()
        self.args.limit = None
        self.args.plan.with_suffix(".pause").touch()
        self.execute()
        self.assertFalse(self.client.jobs)

    def test_new_key_can_repeat_settled_segment_without_overlapping_orders(self):
        self.args.window = 8
        self.data[1].update(segment="body:01",input_sha256="body:01")
        original = self.client.call
        def checked(tool, **params):
            if params.get("action") == "list":
                return dict(items=[dict(status="succeeded",segment="body:01")],scope=dict(has_more=False))
            if params.get("action") == "body_submit":
                self.assertFalse(any(j["segment"]==params["segment"] and j["status"]!="succeeded"
                                     for j in self.client.jobs.values()))
            return original(tool, **params)
        self.client.call = checked
        self.execute()
        self.assertEqual(self.client.peak,3)
        self.assertEqual(len(self.client.jobs),4)

    def test_local_forwards_per_row_options_and_same_segment_seeds_no_gpu_or_pilot_gate(self):
        calls, jobs = [], {}
        folder = self.args.plan.parent
        class Local:
            def call(self, tool, **params):
                if tool == "studio_get_status":
                    return {"media_jobs":list(jobs.values()),"stages":[]}
                if tool == "studio_craft":
                    return {"report":"ok"}
                calls.append(params)
                ident = str(params["seed"])
                if params["action"] == "inspect":
                    return dict(id=ident, input_sha256="input", gpu_busy=True, existing=False,
                                local_timing=dict(source_frames=120,pad_frames=4,model_frames=124,output_frames=124))
                path=folder / (ident+".mp4")
                path.write_bytes(b"stub")
                jobs[ident]=dict(status="succeeded",id=ident,output=str(path))
                return jobs[ident]
            def close(self):
                pass
        row=dict(project="a",role="demo",segment="01",input_sha256="input",review="已看")
        self.args.plan.write_text(json.dumps([dict(row,seed=1),dict(row,seed=1),
                                               dict(row,seed=4,reserve_vram_gb=0)]),encoding="utf8")
        with patch.object(cloud.mcp, "Client", lambda _: Local()), patch.object(
                cloud.mcp.sys, "argv", ["queue.py",str(self.args.plan),"--run","--vram-headroom-gb","5.25"]), redirect_stdout(io.StringIO()):
            cloud.mcp.main()
        sent=[p for p in calls if p["action"]=="submit"]
        self.assertEqual([p["seed"] for p in sent],[1,4])
        self.assertTrue(all(p["vram_headroom_gb"]==5.25 for p in calls))
        self.assertNotIn("reserve_vram_gb",sent[0])
        self.assertEqual(sent[1]["reserve_vram_gb"],0)

    def test_unknown_or_expensive_price(self):
        for price in (None, 2):
            self.client.price = price
            with self.assertRaisesRegex(ValueError, "核价"): self.execute()
        self.assertFalse(self.client.jobs)

    def test_lost_ack_recovers_existing_id_without_requote_or_new_authorization(self):
        self.data = self.data[:1]
        self.delegate(budget=dict(active=True, remaining_credits=1))
        self.client.unknown = True
        with self.assertRaises(TimeoutError): self.execute()
        self.client.price = 10
        self.client.calls.clear()
        self.execute()
        self.execute()
        self.assertEqual(self.client.calls, ["lookup_order", "refresh", "refresh", "download"])
        self.assertEqual(len(self.checks), 1)
        self.assertEqual(self.grant["budget"]["remaining_credits"], 0)

    def test_no_order_refresh_never_posts_and_run_rechecks_original_request(self):
        self.data = self.data[:1]
        self.delegate()
        original, sent = self.client.call, []

        def disconnect(tool, **params):
            if params.get("action") == "body_submit":
                sent.append(params)
                if len(sent) == 1:
                    raise TimeoutError("before post")
            return original(tool, **params)

        self.client.call = disconnect
        with self.assertRaises(TimeoutError):
            self.execute()
        self.args.run, self.args.refresh, self.args.autopilot = False, True, False
        self.client.calls.clear()
        with self.assertRaisesRegex(ValueError, "暂未查到"):
            self.execute()
        self.assertEqual(self.client.calls, ["lookup_order"])
        self.args.run, self.args.refresh, self.args.autopilot = True, False, True
        self.client.price = 2
        with self.assertRaisesRegex(ValueError, "核价"):
            self.execute()
        self.client.price = 1
        self.grant["mode"] = "paused"
        with self.assertRaisesRegex(ValueError, "授权未生效"):
            self.execute()
        self.grant["mode"] = "manual"
        self.args.spend_consent = False
        with self.assertRaisesRegex(ValueError, "消费许可"):
            self.execute()
        self.args.spend_consent = True
        self.data[0]["prompt"] = "changed"
        with self.assertRaisesRegex(ValueError, "原编号和原参数"):
            self.execute()
        del self.data[0]["prompt"]
        self.assertEqual(len(sent), 1)
        self.execute()
        self.assertEqual(sent, [sent[0], sent[0]])
        self.assertEqual(len(self.client.jobs), 1)

    def test_uncertain_lookup_never_replays_or_confuses_other_users(self):
        self.client.unknown = True
        with self.assertRaises(TimeoutError):
            self.execute()
        original = self.client.call
        for reply in [None, {}, {"user_id": 10}, {"project": "different"}, {"key_hash": "bad"},
                      {"id": None}, {"credits": None}, {"credits": 2}]:
            def invalid(tool, **params):
                self.assertEqual(params["action"], "lookup_order")
                if reply is None:
                    raise RuntimeError("unsupported action")
                if not reply:
                    return {}
                return dict(original(tool, **params), **reply)
            self.client.call = invalid
            with self.assertRaisesRegex(ValueError, "旧版" if reply is None else "待确认"):
                self.execute()
        self.assertEqual(self.client.calls.count("body_submit"), 1)

    def test_interrupted_row_does_not_block_refresh_of_sibling_or_escape_batch_limit(self):
        original = self.client.call

        def disconnect(tool, **params):
            if params.get("action") == "body_submit" and params["segment"] == "body:02":
                raise TimeoutError("before post")
            return original(tool, **params)

        self.client.call = disconnect
        with self.assertRaises(TimeoutError):
            self.execute()
        self.client.call = original
        self.args.run, self.args.refresh = False, True
        with self.assertRaisesRegex(ValueError, "暂未查到"):
            self.execute()
        self.assertEqual(self.client.calls.count("download"), 1)
        self.args.run, self.args.refresh, self.args.limit = True, False, 3
        with self.assertRaisesRegex(ValueError, "超过指定上限"):
            self.execute()
        self.assertEqual(self.client.calls.count("body_submit"), 1)

    def test_preorder_denial_rechecks_original_authorization_and_request(self):
        self.delegate()
        attempts = []
        original = self.client.call
        refusals = iter([
            "当前在途任务已满，请等待已提交任务完成",
            "本项目剩余额度不足，请在「待我处理 → 云端额度」核对原预算，必要时由玩家追加。结束本项目本轮，继续其他独立项目。",
            "云端委托未开启或已关闭。请玩家在「待我处理 → 云端额度」核对预授权，结束本项目本轮，不要换号申请。",
            "布丁点不足，本次需要 1 点",
        ])

        def call(tool, **params):
            if params.get("action") == "body_submit":
                attempts.append(params)
                message = next(refusals, None)
                if message:
                    raise RuntimeError(message)
            return original(tool, **params)

        self.client.call = call
        log = self.args.plan.with_suffix(".cloud.jsonl")
        for n in range(4):
            with self.assertRaises(RuntimeError) as raised:
                self.execute()
            self.assertNotIn("待我处理", str(raised.exception))
            if n == 1:
                self.assertIn("算力钱包核对用点方式", str(raised.exception))
            if n == 2:
                self.assertIn("创作设置", str(raised.exception))
            self.assertEqual(len(attempts), n + 1)
            self.assertFalse(self.client.jobs)
            self.assertEqual(cloud.read_log(log)["request-01"]["state"], "declined")
        self.args.run, self.args.refresh, self.args.autopilot = False, True, False
        self.client.calls.clear()
        self.execute()
        self.assertFalse(self.client.calls)

        self.args.run, self.args.refresh, self.args.autopilot = True, False, True
        self.grant["mode"] = "paused"
        with self.assertRaisesRegex(ValueError, "授权未生效"):
            self.execute()
        self.grant["mode"] = "automatic"
        self.data[0]["prompt"] = "changed"
        with self.assertRaisesRegex(ValueError, "原编号和原参数"):
            self.execute()
        del self.data[0]["prompt"]
        self.data[0]["idempotency_key"] = "another-key"
        with self.assertRaisesRegex(ValueError, "订单被移除"):
            self.execute()
        self.data[0]["idempotency_key"] = "request-01"
        self.assertEqual(len(attempts), 4)
        self.execute()
        self.assertEqual(attempts[:5], [attempts[0]] * 5)
        self.assertEqual(len(self.client.jobs), 4)
        self.assertEqual(self.grant["budget"]["remaining_credits"], 0)

    def test_declined_refresh_still_collects_accepted_siblings(self):
        original = self.client.call

        def call(tool, **params):
            if params.get("action") == "body_submit" and params["segment"] == "body:02":
                raise RuntimeError("当前在途任务已满，请等待已提交任务完成")
            return original(tool, **params)

        self.client.call = call
        with self.assertRaises(RuntimeError):
            self.execute()
        self.args.run, self.args.refresh = False, True
        self.client.calls.clear()
        self.execute()
        self.assertEqual(set(self.client.calls), {"refresh", "download"})
        self.assertEqual(len(self.client.jobs), 1)

    def test_similar_but_uncertain_errors_are_not_declines(self):
        original = self.client.call

        def call(tool, **params):
            result = original(tool, **params)
            if params.get("action") == "body_submit":
                raise RuntimeError("当前在途任务已满，请等待已提交任务完成，接单结果待确认")
            return result

        self.client.call = call
        with self.assertRaises(RuntimeError):
            self.execute()
        self.args.run, self.args.refresh = False, True
        self.execute()
        self.assertEqual(self.client.calls.count("lookup_order"), 1)
        self.assertEqual(self.client.calls.count("download"), 1)
        self.assertEqual(self.client.calls.count("body_submit"), 1)

    def test_dialog_preorder_refusals_are_exact_matches_only(self):
        for message in (
            "本项目剩余额度不足，请核对原云端额度。暂停花点，先复用已有素材或继续其他独立项目。",
            "云端委托未开启或已关闭。请玩家在布丁酱创作设置中核对云端权限和原项目，勿换号申请。",
        ):
            self.assertTrue(cloud.explicitly_declined(message))
            self.assertFalse(cloud.explicitly_declined(message + "订单待核对"))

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
