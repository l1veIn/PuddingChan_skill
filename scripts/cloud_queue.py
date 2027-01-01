"""Pudding Cloud studio_video coordinator. Upload requires --run and both approvals."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import time


def sibling(name):
    spec = importlib.util.spec_from_file_location("pudding_" + name, Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mcp = sibling("queue")
SKIP = {"accepted", "awaiting_review", "skipped", "assigned_local", "repair_review"}
IN_FLIGHT = {"queued", "submitting", "running"}
# Only exact pre-order rejections surfaced by the MCP video submit path.
# Unknown wording (including a different client version) stays ambiguous.
# These historic replies prove non-acceptance. Keep exact matching, retire the obsolete UI path.
LEGACY_DECLINES = {
    "本项目剩余额度不足，请在「待我处理 → 云端额度」核对原预算，必要时由玩家追加。结束本项目本轮，继续其他独立项目。":
        "旧限额不足，请在算力钱包核对用点方式。",
    "云端委托未开启或已关闭。请玩家在「待我处理 → 云端额度」核对预授权，结束本项目本轮，不要换号申请。":
        "云端委托未开启或已关闭。请在「创作设置」核对云端权限，并在原项目对话中确认上传和花点范围。",
}
DECLINED = {
    *LEGACY_DECLINES,
    "已到项目上限，请在算力钱包核对当前授权。",
    "云端制作未开启或已暂停，请在创作设置核对。",
    "云端授权暂停或账号、项目不匹配，请核对原委托。",
    "本次委托剩余可用点数不足，先复用已有素材或继续其他项目。充值后如需继续，请本人在「算力钱包 → 原项目续用余额」确认。",
    "本项目剩余额度不足，请核对原云端额度。暂停花点，先复用已有素材或继续其他独立项目。",
    "云端委托未开启或已关闭。请玩家在布丁酱创作设置中核对云端权限和原项目，勿换号申请。",
    "项目自动预算停用或授权编号已变化。请核对原委托，不能另开额度。",
    "当前在途任务已满，请等待已提交任务完成",
    "视频联调额度已用完",
    "视频服务商可用额度不足，已暂停派发",
}


def explicitly_declined(message):
    return message in DECLINED or bool(re.fullmatch(
        r"布丁点不足，本次需要 [0-9]+ 点|本项目剩余预算 [0-9]+ 点，本次需要 [0-9]+ 点。(?:请在算力钱包核对用点方式，未上传。|请先核对用量并调整项目总上限，未上传。|请先复用已有素材。充值后如需继续，请本人在「算力钱包 → 原项目续用余额」确认，未上传。)",
        message))


def require(check, message):
    if not check:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def request(row):
    """Bind singles to the original workshop, trios to a reviewed pack."""
    project, segment = row["project"], row["segment"]
    require(isinstance(project, str) and mcp.safe_name(project), "项目请用工坊短 ID")
    require(re.fullmatch(r"body:[0-9]{2}(?:\+[0-9]{2}\+[0-9]{2})?", segment), "用 body:01 或 body:01+02+03 标明原段")
    if "+" not in segment:
        require("pack" not in row and isinstance(row["role"], str) and mcp.safe_name(row["role"]), "单录请用原角色")
        return dict(project=project, segment=segment, role=row["role"], prompt=row.get("prompt", ""),
                    stage="02_pilot" if row.get("scope") == "pilot" else "03_body")
    lanes = sibling("lanes")
    folder = Path(row["pack"]).resolve(strict=True)
    receipt, spec, tasks, _ = lanes.load_pack(folder)
    require(receipt["schema"] == 2 and not receipt["offline_check"] and spec.get("provider") == "cloud"
            and lanes.digest(folder / "manifest.json") == row.get("pack_sha256"), "请用通过检查的本期云端拼录包和清单摘要")
    require(segment == "body:" + "+".join(s["segment"] for s in spec["lanes"]), "原段号或栏序与拼录包不符")

    def media(name):
        path = lanes.local(tasks, name).resolve(strict=True)
        require(path.is_relative_to(folder) and lanes.digest(path) == receipt["tasks"][name], "资料与打包清单不一致")
        return path

    cloud = media(spec["cloud_motion"])
    require(lanes.digest(cloud) == spec["cloud_timing"]["sha256"], "三栏参考片与清单不一致")
    images = [str(media(spec[k])) for k in (["A", "back"] if spec["pic2"] else ["A"])]
    return dict(project=project, segment=segment, ratio="16:9", duration=5, images=images, videos=[str(cloud)],
                prompt=media(spec["name"] + ".txt").read_text("utf-8-sig"))


def inspect(client, opts, ref=None):
    action = "body_inspect" if "role" in opts else "inspect"
    info = client.call("studio_video", action=action, **opts)
    refs = info.get("references") or []
    require(info.get("ready", True) and len(refs) == 1 and refs[0].get("frames") == 120
            and refs[0].get("seconds") == 5 and len(refs[0].get("sha256", "")) == 64,
            "检查提示词与 5 秒、120 帧参考片，未核验前不可提交")
    if "videos" in opts:
        require(refs[0]["sha256"] == digest(opts["videos"][0]), "实际发送的参考片与清单不一致")
    if ref:
        require(info["input_sha256"] == ref["input_sha256"], "请先核验素材摘要")
        require(type(info.get("credits")) is int and 0 < info["credits"] <= ref["max_credits"],
                "未取得当前价格或价格超过本单上限，请重新核价")
    return info


def prior_claims(client, project, resuming):
    claimed = set()
    offset = 0
    while True:
        page = client.call("studio_video", action="list", project=project, limit=100, offset=offset)
        for item in page["items"]:
            if (item["segment"].startswith("body:") and item.get("id") not in resuming
                    and item["status"] not in ("succeeded", "failed", "cancelled", "canceled")):
                claimed.update((project, part) for part in item["segment"][5:].split("+"))
        if not page["scope"]["has_more"]:
            return claimed
        require(page["scope"]["next_offset"] > offset, "无法确认旧订单分页")
        offset = page["scope"]["next_offset"]


def read_log(path):
    ledger = {}
    if path.exists():
        for line in path.read_text("utf-8").splitlines():
            entry = json.loads(line)
            require(entry.get("channel") == "cloud", "旧账本仅作历史记录，先核对原单与回片，勿用旧计划生成")
            if "idempotency_key" in entry:
                ledger[entry["idempotency_key"]] = entry
    return ledger


def lookup_order(client, ref):
    """Only an explicit negative reply allows an interrupted POST to be retried."""
    key = ref["idempotency_key"]
    try:
        result = client.call("studio_video", action="lookup_order", project=ref["project"],
                             expected_user_id=ref["expected_user_id"], idempotency_key=key)
    except RuntimeError as error:
        raise ValueError("接单结果待确认。请核对原账号和网络，旧版不支持查单时请更新布丁酱并重启助手。"
                         f"保留原编号。{error}") from error
    require(isinstance(result, dict) and result.get("project") == ref["project"]
            and type(result.get("user_id")) is int and result["user_id"] == ref["expected_user_id"]
            and result.get("key_hash") == hashlib.sha256(key.encode()).hexdigest()
            and "id" in result and "credits" in result, "查单回执不符，接单结果待确认")
    ident, cost = result["id"], result["credits"]
    if ident is None and cost is None:
        return None
    require(isinstance(ident, str) and re.fullmatch(r"vid_[a-fA-F0-9]{32}", ident)
            and type(cost) is int and 0 < cost <= ref["max_credits"], "原单编号或扣点异常，接单结果待确认")
    return ident


def check_delegation(client, ref, decision_id, quote):
    """Read the original receipt only. The client and server reserve the actual order."""
    require(quote == ref["max_credits"], "单价已变化，核实本单现价后再继续")
    receipt = client.call("studio_decision", action="get", project=ref["project"], id=decision_id)
    decision = receipt.get("decision") or {}
    auth = receipt.get("authorization") or {}
    budget = receipt.get("budget") or {}
    # The receipt's mode governs design selection. The client reports an
    # active manual grant only for a confirmed cloud mandate. Older clients
    # report active=False in manual mode and may omit enabled altogether.
    require(receipt.get("project") == ref["project"] and receipt.get("id") == decision_id
            and receipt.get("kind") == "authorize" and receipt.get("status") == "resolved"
            and receipt.get("mode") in ("automatic", "manual") and decision.get("action") == "grant"
            and decision.get("source") == "delegated" and auth.get("operation") == "project_budget"
            and auth.get("account") == str(ref["expected_user_id"]) and budget.get("active") is True
            and budget.get("enabled", True) is True,
            "本项目云端授权未生效、已暂停或账号不符。保留原计划，请核对云端权限")
    if budget.get("wallet_only") is True and budget.get("explicit_limit", False) is False:
        return  # This is a server-selected policy, never inferred from a null/zero balance.
    remaining = budget.get("remaining_credits")
    require(type(remaining) is int and remaining >= quote,
            "本项目剩余额度不足或待核对。仅暂停本项目，勿重复申请，请玩家在算力钱包核对原项目用点情况")


def run(args, client):
    require(not (args.run and args.refresh), "--refresh 只核对原单，不能同时使用 --run")
    rows = json.loads(args.plan.read_text("utf-8-sig"))
    require(isinstance(rows, list) and rows, "计划需要非空任务数组")
    log = args.plan.with_suffix(".cloud.jsonl")
    pause = args.plan.with_suffix(".pause")
    ledger = read_log(log)
    active, ready, keys = [], [], set()
    unresolved = []
    deferred = set()
    delegated = getattr(args, "autopilot", False)
    if delegated:
        require(args.run and not args.refresh, "--autopilot 仅用于 --run，恢复原单请单用 --refresh")
        require({"studio_enable_autopilot", "studio_decision"} <= client.names,
                "当前工具不支持自动额度，未派单。核对 MCP 和 CLI 版本，旧助手请在任务结束后重启")
    if args.run:
        require(args.upload_consent and args.spend_consent, "请确认本批上传与消费许可")
        require(args.limit is None or args.limit > 0, "指定的批次上限须大于 0")
        require(args.window >= 1, "窗口须为正整数")
    total = 0
    for row in rows:
        project, segment = row["project"], row["segment"]
        key = row.get("idempotency_key", "")
        prev = ledger.get(key)
        declined = prev and prev["state"] == "declined" and not prev.get("id")
        if args.refresh and (not prev or declined):
            continue
        if row.get("state") in SKIP and not prev:
            continue
        parts = segment.removeprefix("body:").split("+")
        require(len(parts) == len(set(parts)), "同一拼录包内原段重复认领")
        if not (args.run or args.refresh):
            info = inspect(client, request(row))
            mcp.event(log, state="inspect", channel="cloud", project=project, segment=segment,
                      **{k: info.get(k) for k in ("input_sha256", "references", "credits", "video_price")})
            continue
        require(re.fullmatch(r"[A-Za-z0-9._:-]{8,128}", key) and key not in keys, "每条需固定且唯一的请求编号")
        keys.add(key)
        uid, cap = row.get("expected_user_id"), row.get("max_credits")
        require(type(uid) is int and uid > 0 and type(cap) is int and 0 < cap <= 4294967295, "需核实账号与每条布丁点上限")
        total += cap
        ref = dict(channel="cloud", idempotency_key=key, expected_user_id=uid, max_credits=cap,
                   project=project, segment=segment, input_sha256=row.get("input_sha256"))
        if prev:
            require(all(prev[k] == v for k, v in ref.items()), "订单与原计划不符，请先核对账本")
        if prev and prev.get("id"):
            if prev["state"] == "awaiting_review":
                require(digest(prev["file"]) == prev["sha256"], "已下载原片有变化，请按原单核实")
            else:
                active.append(dict(ref, id=prev["id"]))
            continue
        if prev and not declined:
            require(prev["state"] == "dispatching", "账本缺少订单编号，接单结果待确认")
            try:
                ident = lookup_order(client, ref)
            except ValueError as error:
                if not args.refresh:
                    raise
                unresolved.append(f"{segment} {error}")
                continue
            if ident:
                active.append(dict(ref, id=ident))
                continue
            if args.refresh:
                unresolved.append(f"{segment} 暂未查到原单，未提交。继续时用原计划、原授权参数和 --run")
                continue
        if row.get("state") in SKIP:
            continue
        opts = request(row)
        inspect(client, opts, ref)
        require(len(row.get("review", "").strip()) >= (8 if "role" in opts else 1),
                "请说明本次录制用途，单录至少 8 个字")
        if "decision_id" in row:
            require(isinstance(row["decision_id"], str) and
                    re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", row["decision_id"]), "请核实该单的原授权编号")
        ready.append((ref, row, opts))
    if args.run:
        require(args.limit is None or total <= args.limit, "整批最高价超过指定上限")
        require(set(ledger) <= keys, "原计划订单被移除，请核对账本")
        if delegated and ready:
            # Keep pauses and recovery scoped to one project per plan. Never issue a grant here.
            first = ready[0][1]
            require(first.get("decision_id") and all(
                row.get(k) == first.get(k)
                for row in rows if row.get("state") not in SKIP
                for k in ("project", "expected_user_id", "decision_id")),
                "自动计划须仅含一个项目、同一账号及原 decision_id。不同项目请分开运行")
        for project in {ref["project"] for ref, _, _ in ready}:
            deferred.update(prior_claims(client, project, {r["id"] for r in active if r["project"] == project}))
    deadline = time.monotonic() + args.timeout
    while active or ready:
        index = None
        while ready and len(active) < args.window:
            if pause.exists():
                ready.clear()
                break
            # Re-records use distinct idempotency keys. A later take can start
            # when an earlier take settles, even within this same plan.
            occupied = {(r["project"], p) for r in active for p in r["segment"][5:].split("+")}
            index = next((i for i, (r, _, _) in enumerate(ready)
                          if all((r["project"], p) not in occupied for p in r["segment"][5:].split("+"))), None)
            if index is None:
                break
            ref, row, opts = ready.pop(index)
            if any((ref["project"], part) in deferred for part in ref["segment"][5:].split("+")):
                unresolved.append(f'{ref["project"]} {ref["segment"]} 已有云单未结束，本次未重复提交。请核对原单')
                continue
            current = inspect(client, opts, ref)
            if delegated:
                check_delegation(client, ref, row["decision_id"], current["credits"])
            paid = {k: v for k, v in ref.items() if k != "channel"}
            paid.update(opts, upload_approved=True, spend_approved=True)
            if "decision_id" in row:
                paid["decision_id"] = row["decision_id"]
            if "role" in opts:
                paid["why"] = row["review"]
            action = "body_submit" if "role" in opts else "submit"
            fingerprint = hashlib.sha256(json.dumps(
                [action, delegated, paid], sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            previous = ledger.get(ref["idempotency_key"])
            if previous:
                require(previous.get("request_sha256") == fingerprint,
                        "未接单请求的参数或授权已变化，仅可按原编号和原参数恢复")
            mcp.event(log, **ref, state="dispatching", request_sha256=fingerprint)
            try:
                ack = client.call("studio_video", action=action, **paid)
            except RuntimeError as error:
                if explicitly_declined(str(error)):
                    mcp.event(log, **ref, state="declined", request_sha256=fingerprint)
                    if "原项目续用余额" in str(error):
                        raise RuntimeError("旧限额不足，请在算力钱包核对用点方式。") from None
                    if str(error) in LEGACY_DECLINES:
                        raise RuntimeError(LEGACY_DECLINES[str(error)]) from None
                # Only a subsequent explicit --run can retry. Never retry in this loop.
                raise
            require(ack.get("id") and ack.get("project") == ref["project"] and ack.get("segment") == ref["segment"],
                    "接单状态未知，请先核对原单")
            ref["id"] = ack["id"]
            active.append(ref)
            mcp.event(log, **ref, state="inflight", concurrent=len(active), credits=ack.get("credits"),
                      **({"prior_takes": ack["prior_takes"]} if ack.get("prior_takes") else {}))
            require(not ack.get("local_warning") and ack["status"] in IN_FLIGHT | {"succeeded", "unknown"},
                    "订单或本机回执待核实，停止新增")
        for ref in list(active):
            state = client.call("studio_video", action="refresh", id=ref["id"])
            result = state.get("status")
            require(all(state.get(k) == ref[k] for k in ("id", "project", "segment")) and
                    result in IN_FLIGHT | {"succeeded", "unknown"}, "任务异常或状态不明，停止新增并核对原单")
            if result == "unknown":
                # Keep the existing receipt for --refresh, without spinning or
                # allowing another paid take for any lane of the same order.
                active.remove(ref)
                deferred.update((ref["project"], part) for part in ref["segment"][5:].split("+"))
                note = ("请用原单和原素材恢复" if state.get("needs_input") and not state.get("cancel_requested")
                        else "请凭任务编号核对原单")
                unresolved.append(f'{ref["project"]} {ref["segment"]} {ref["id"]} 待核对，{note}')
                mcp.event(log, **ref, state=result, credits=state.get("credits"), next=note)
            elif result == "succeeded":
                video = client.call("studio_video", action="download", project=ref["project"], id=ref["id"])
                require(video["id"] == ref["id"] and digest(video["path"]) == video["sha256"], "下载与订单不符，请核对原片")
                active.remove(ref)
                mcp.event(log, **ref, state="awaiting_review", sha256=video["sha256"], file=video["path"],
                          credits=state.get("credits"))
            else:
                mcp.event(log, **ref, state=result)
        if active:
            require(time.monotonic() <= deadline, "仍有在途任务，按原编号恢复")
            if not ready or len(active) >= args.window or index is None:
                time.sleep(12)
    require(not unresolved, "；".join(unresolved))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--exe", default=os.getenv("PUDDING_BIN", "pudding.exe"))
    mode = parser.add_mutually_exclusive_group()
    for name in ("run", "refresh"):
        mode.add_argument("--" + name, action="store_true")
    parser.add_argument("--upload-consent", action="store_true")
    parser.add_argument("--spend-consent", action="store_true")
    parser.add_argument("--autopilot", action="store_true",
                        help="核对单项目已有的云端授权，支持手选定妆及自动模式。不会开通或追加额度")
    parser.add_argument("--window", type=int, default=1)
    parser.add_argument("--limit", type=int, help="可选，仅在用户指定本批总上限时填写")
    parser.add_argument("--timeout", type=int, default=7200)
    args = parser.parse_args()
    client = mcp.Client(args.exe)
    try:
        require("studio_video" in client.names, "请更新同版布丁酱")
        run(args, client)
    finally:
        client.close()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
