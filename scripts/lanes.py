#!/usr/bin/env python3
"""Offline three-lane H3 guide assembly and independent recovery. No service calls."""
from __future__ import annotations

import argparse
from bisect import bisect_left
import contextlib
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
from fractions import Fraction
from itertools import zip_longest

import av
import numpy as np
from PIL import Image, ImageDraw

FPS = 24
COUNT = 124  # Local H3 control, generated return and landing windows stay on this clock.
CLOUD_SECONDS = 5
CLOUD_COUNT = FPS * CLOUD_SECONDS
# Nearest source tick on a closed interval. Both endpoints are mandatory.
SOURCE_FRAMES = [(i * (COUNT - 1) + (CLOUD_COUNT - 1) // 2) // (CLOUD_COUNT - 1)
                 for i in range(CLOUD_COUNT)]
WIDTH, HEIGHT = 1344, 768
LANE = WIDTH // 3
GRAY = 128


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def identifier(name):
    require(isinstance(name, str) and re.fullmatch(r"[\w][\w-]{0,63}", name) and
            not re.fullmatch(r"(?i:con|prn|aux|nul|com[1-9]|lpt[1-9])", name), "工艺角色标识无效")
    return name


def number(code):
    require(isinstance(code, str) and re.fullmatch("[0-9]{2}", code), "分段使用两位数字")
    return code


def local(base, name):
    require(isinstance(name, str) and Path(name).name == name and not re.search(r"[:\\/]", name), "文件名非法")
    f = base / name
    require(f.is_file() and not f.is_symlink() and f.resolve().parent == base.resolve(), "素材缺失或被重定向 " + name)
    return f


@contextlib.contextmanager
def fresh(out):
    require(not out.exists() and not out.is_symlink(), f"输出已存在，请选用新目录 {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".pudding-lanes-", dir=out.parent) as temp:
        stage = Path(temp) / "result"
        stage.mkdir()
        yield stage
        require(not out.exists(), "输出目录已被其他任务占用")
        stage.rename(out)


def cloud_spans(spans):
    """Project half-open windows, preserving separate visits to the same pose."""
    mapped = []
    for pose, a, b in spans:
        require(0 <= a < b <= COUNT, f"动作 {pose} 原窗口越界")
        left, right = bisect_left(SOURCE_FRAMES, a), bisect_left(SOURCE_FRAMES, b)
        require(left < right, f"5 秒控片会丢失动作 {pose} 的 [{a},{b}) 窗口，请用原片本地单录")
        mapped.append([pose, left, right])
    return mapped


def decode(path, size=None, *, cloud=False):
    expected = CLOUD_COUNT if cloud else COUNT
    with av.open(str(path)) as clip:
        require(len(clip.streams.video) == 1 and not clip.streams.audio, f"{path.name} 只接受单路无声视频")
        stream = clip.streams.video[0]
        stream.codec_context.thread_count = 2
        require(stream.average_rate == FPS, f"{path.name} 不是 24 fps")
        if cloud:
            require(len(clip.streams) == 1 and stream.start_time == clip.start_time == 0 and
                    stream.duration is not None and stream.duration * stream.time_base == CLOUD_SECONDS and
                    clip.duration == CLOUD_SECONDS * av.time_base, f"{path.name} 云端控片必须为严格 5 秒")
        start = None
        count = 0
        for frame in clip.decode(video=0):
            require(count < expected and not frame.is_corrupt and frame.pts is not None, f"{path.name} 多帧、坏帧或缺时间戳")
            if start is None:
                start = frame.pts
            valid = (frame.pts * frame.time_base * FPS == count if cloud else
                     abs((frame.pts - start) * frame.time_base * FPS - count) < .04)
            require(valid, f"{path.name} 第 {count} 帧时间戳不连续")
            if size is not None:
                require((frame.width, frame.height) == size, f"{path.name} 尺寸与任务不一致")
            else:
                require(1200 <= frame.width <= 1920 and 720 <= frame.height <= 1080 and
                        abs(frame.width / frame.height - 16 / 9) <= .045, "回片不是可识别的宽屏三栏尺寸")
                size = (frame.width, frame.height)
            count += 1
            yield frame
        require(count == expected, f"{path.name} 应有 {expected} 帧，实测 {count}。保留原片，先核对尾部和时间轴")


@contextlib.contextmanager
def encoder(path, size, *, cloud=False):
    with av.open(str(path), "w") as dst:
        stream = dst.add_stream("libx264", rate=FPS)
        codec = stream.codec_context
        codec.width, codec.height = size
        codec.pix_fmt = "yuv420p"
        codec.options = {"crf": "8", "threads": "2", "preset": "veryfast"}
        def append(rgb, index):
            f = av.VideoFrame.from_ndarray(np.ascontiguousarray(rgb), format="rgb24")
            f.pts = index
            f.time_base = Fraction(1, FPS)
            for packet in stream.encode(f):
                dst.mux(packet)
        yield append
        for packet in stream.encode():
            dst.mux(packet)
    for _ in decode(path, size, cloud=cloud):
        pass


def portrait(path, size):
    with Image.open(path) as pic:
        require(pic.format == "PNG" and pic.size == size and pic.mode in ("RGB", "RGBA"),
                "定妆尺寸或格式异常 " + path.name)
        if pic.mode == "RGBA":
            require(pic.getchannel("A").getextrema() == (255, 255), "任务图应为已铺灰底的定妆")
        rgb = np.asarray(pic.convert("RGB"))
    y, x = np.nonzero(np.any(rgb != GRAY, axis=2))
    require(len(x) > 128, "定妆图为空")
    crop = rgb[y.min():y.max()+1, x.min():x.max()+1]
    # Identity comparison strips only the gray border. No resize or color tolerance.
    return (crop.shape, hashlib.sha256(crop.tobytes()).hexdigest())


def has_output(folder, code):
    return any(any((folder / sub).glob(code + "_s*")) for sub in ("录像", "落格"))


def lane(base, code, index, offline):
    candidates = list(base.glob(number(code) + "*.json"))
    require(len(candidates) == 1, f"段 {code} 缺失或有重复任务")
    path = local(base, candidates[0].name)
    spec = read(path)
    require(spec["name"] == path.stem and spec["role"] == base.parent.name and
            not spec.get("reference_only") and not spec.get("lanes"), f"段 {code} 的版本、角色或用途不符")
    require(offline or not has_output(base.parent, code), f"段 {code} 已录、已在途或有落格结果")
    require((spec["z"], spec["rz"], spec["T"]) == (4, 3, COUNT) and spec.get("fps", FPS) == FPS and
            spec["pic2"] in (0, 1), f"段 {code} 的时基、倍率或背图开关不符")
    w, h = spec["w"], spec["h"]
    require(all(type(v) is int and v > 0 and v % 8 == 0 for v in (w, h)) and
            3*w <= LANE-16 and 3*h <= HEIGHT-24, f"段 {code} 太宽或太高，请单录")
    spans = spec["spans"]
    first, n = spec["first"], spec["n"]
    require(type(first) is int and first == 2 and type(n) is int and 1 <= n <= 10 and
            first + n <= len(spans), "目标窗口数量不符")
    prev = 0
    for frame, a, b in spans:
        require(all(type(v) is int and v >= 0 for v in (frame, a, b)) and prev <= a < b <= COUNT and
                str(frame) in spec["org"], f"{code} 时间窗口重叠、越界或没有世界坐标")
        prev = b
    targets = [v[0] for v in spans[first:first+n]]
    require(len(set(targets)) == n, "同一目标重复落格。先分开参考回摆与唯一目标窗口")
    inputs = {k: local(base, spec[k]) for k in ("A", "back", "motion")}
    looks = [portrait(inputs[k], (4*w, 4*h)) for k in ("A", "back")]
    files = [path, local(base, path.stem + ".txt"), *inputs.values()]
    hashes = {p.name: digest(p) for p in files}
    box = [index*LANE + (LANE-3*w)//2, (HEIGHT-3*h)//2, 3*w, 3*h]
    info = dict(segment=code, name=path.stem, pic2=int(spec["pic2"]), box=box, tint=bool(spec.get("tint")),
                size=[4*w, 4*h], targets=targets, spans=spans, cloud_spans=cloud_spans(spans),
                first=first, n=n, hashes=hashes)
    # The pack's local segment number may differ from the original body motion.
    if isinstance(spec.get("control_id"), str):
        info["control_id"] = spec["control_id"]
    # A landing table can omit non-target visits, including the last backswing.
    if "control_spans" in spec:
        info["control_spans"] = spec["control_spans"]
        info["cloud_control_spans"] = cloud_spans(spec["control_spans"])
    return info, looks, inputs


def text_cue(s):
    require(s.strip() and len(s) <= 620 and not re.search(r"[<>{}\r\n]|https?://", s), "请使用简短的单行动作和外观描述")
    return s.strip()


def prompt(appearance, cues, dual, tinted):
    reference = " <Picture 2> shows the same person from behind." if dual else ""
    guide = " The blue hints only identify far limbs. Never transfer this blue paint." if tinted else ""
    actions = "\n".join(f"{side} lane: {text_cue(cue)}" for side, cue in zip(("Left", "Center", "Right"), cues))
    p = (f"Picture: Three separate full-body pixel art sprites of the same character, aligned side by side. "
         f"Their single shared identity is <Picture 1>.{reference} {text_cue(appearance)}\n"
         f"Use the three performers in <Video 1> only for motion. All three move independently and simultaneously. "
         f"Each stays in its own vertical third throughout. Keep the guide's exact timing, size, position, facing and foot placement."
         f"{guide} Match every front/back change and near/far leg swap, including the first and final poses. "
         f"Freeze each held pose, then snap to the next without interpolation or blur.\n{actions}\n"
         "One person per lane, two arms and two legs each. Fixed camera. Flat uniform middle-gray background. "
         "No shadows, text, dividers, props, weapons or effects. Keep all heads, hands and feet fully visible.\nSound: Silence.\nScore: No music.")
    require(len(p) <= 2000, "H3 提示词超过 2000 字符，请缩短共用描述，保留每栏关键转向和末势")
    return p


def depth_hints(lanes):
    # Advisory only. Do not change the controls, prompt or manifest after approval.
    return [{"segment": row["segment"], "lane": pos, "name": row["name"],
             "check": "远侧肢体标蓝。先看控制片，核对回片有没有串蓝、遮挡次序与迈步相位。此前串色可优先单录。"}
            for pos, row in zip(("左", "中", "右"), lanes) if row.get("tint")]


def inspection_summary(info):
    out = {}
    for code, entry in info.items():
        ap = entry["appearance"]
        blocked = entry["status"].endswith("hold")
        ignored = set(entry.get("excluded_ticks", []))
        reasons, suspect = [], set()
        for label, ticks in (("未检出人物", entry.get("missing", [])), ("原片贴边", entry.get("edge", [])),
                             ("裁窗切边", entry.get("clip", [])), ("疑似蓝色控片人偶", ap["blue_ticks"]),
                             ("局部蓝色偏多", ap["tint_ticks"])):
            valid = set(ticks) - ignored
            if valid:
                suspect.update(valid)
                reasons.append(f"{label} {len(valid)} 帧")
        if entry.get("median_height", 98) < 98:
            reasons.append(f"人物偏小（中位高 {entry['median_height']} 像素）")
        # Link suspect video ticks to actual output frames; never suggest a paid redo
        # simply because a costume or an excluded tail happens to contain blue.
        affected = [w["frame"] for w in entry.get("review_windows", [])
                    if suspect.intersection(range(*w["span"]))]
        note = "本栏暂未导入" if blocked else "待助手看图"
        if reasons:
            note += " · " + "、".join(reasons)
        if entry.get("compare_frames"):
            note += " · 两次回片差异较大，复核转向、腿相与末势"
        out[code] = {"label": note, "blue_ticks": len(ap["blue_ticks"]),
                     "tint_ticks": len(ap["tint_ticks"]),
                     "affected_frames": affected,
                     "board": entry.get("board"), "compare_frames": entry.get("compare_frames", [])}
        if blocked or suspect:
            out[code]["next"] = ("先看原片与对照图，优先重取景或局部修复。"
                                 "相同问题反复出现时保留最佳结果并标记疑点，其他动作继续。")
    return out


def pack(a):
    src = a.tasks.resolve(strict=True)
    require(src.name == "任务" and not a.out.resolve().is_relative_to(src.parent), "选择源任务目录，输出需远离原工艺角色")
    source = identifier(src.parent.name)
    role = identifier(a.role)
    no = number(a.number)
    require(source.casefold() != role.casefold() and len(set(a.segments)) == 3 and no not in a.segments,
            "请另选独立角色、三码及打包段号")
    require(len(a.cue) == 3 and not set(a.segments).intersection(a.blocked), "需要逐栏动作描述，且不可与已锁定段重叠")
    profile = src.parent.parent / "角色配置" / source
    job = identifier(read(local(profile, "角色.json"))["职业"])
    rows = [lane(src, code, i, a.offline_check) for i, code in enumerate(a.segments)]
    specs = [row[0] for row in rows]
    require(all(r[1] == rows[0][1] for r in rows), "三栏的正背定妆不一致")
    dual = specs[0]["pic2"]
    require(all(s["pic2"] == dual for s in specs), "正背参考模式不一致，改用单独任务")
    all_ids = [i for s in specs for i in s["targets"]]
    require(len(set(all_ids)) == len(all_ids), "栏间目标有重复。只保留独立认领的帧")
    description = prompt(a.appearance, a.cue, dual, any(s["tint"] for s in specs))
    name = no + "三栏"
    spec = dict(name=name, role=role, w=WIDTH//4, h=HEIGHT//4, z=4, rz=4, T=COUNT, fps=FPS,
                pic2=dual, A=no+"_A.png", back=no+"_back.png", motion=no+"_motion.mp4", cloud_motion=no+"_cloud.mp4",
                lanes=specs, source_role=source, offline_check=a.offline_check, provider="cloud")
    with fresh(a.out) as tmp:
        tasks = tmp / "工作区" / role / "任务"
        cfg = tmp / "工作区" / "角色配置" / role
        tasks.mkdir(parents=True)
        cfg.mkdir(parents=True)
        write(cfg / "角色.json", {"职业": job, "用途": "三栏打包，回片须拆栏", "原角色": source})
        for key in ("A", "back"):
            shutil.copyfile(rows[0][2][key], tasks / spec[key])
        readers = [decode(r[2]["motion"], tuple(r[0]["box"][2:])) for r in rows]
        cloud = tasks / spec["cloud_motion"]
        cloud_ticks = {src_tick: i for i, src_tick in enumerate(SOURCE_FRAMES)}
        with (encoder(tasks / spec["motion"], (WIDTH, HEIGHT)) as push,
              encoder(cloud, (WIDTH, HEIGHT), cloud=True) as push_cloud):
            for tick, frames in enumerate(zip_longest(*readers)):
                require(None not in frames, "三栏控制片长度不同")
                canvas = np.full((HEIGHT, WIDTH, 3), GRAY, np.uint8)
                for info, frame in zip(specs, frames):
                    x, y, w, h = info["box"]
                    canvas[y:y+h, x:x+w] = frame.to_ndarray(format="rgb24")
                push(canvas, tick)
                if tick in cloud_ticks:
                    push_cloud(canvas, cloud_ticks[tick])
                if tick == COUNT // 2:
                    Image.fromarray(canvas).save(tmp / "preview.png")
        verify_sources(src, specs)
        spec["cloud_timing"] = dict(fps=FPS, frames=CLOUD_COUNT, seconds=CLOUD_SECONDS,
                                    source_frames=SOURCE_FRAMES, sha256=digest(cloud))
        write(tasks / (name + ".json"), spec)
        (tasks / (name + ".txt")).write_text(description, encoding="utf-8")
        receipt = {"schema": 2, "job": job, "role": role, "source_role": source, "number": no,
                   "offline_check": a.offline_check, "tasks": {p.name: digest(p) for p in tasks.iterdir()},
                   "profile": digest(cfg / "角色.json")}
        write(tmp / "manifest.json", receipt)
    return {"folder": str(a.out.resolve()), "role": role, "segment": no, "source_role": source,
            "motion": spec["motion"], "cloud_motion": spec["cloud_motion"], "cloud_sha256": spec["cloud_timing"]["sha256"],
            "depth_hints": depth_hints(specs),
            "offline_check": a.offline_check, "sha256": digest(a.out / "manifest.json")}


def verify_sources(base, rows):
    for row in rows:
        for name, expected in row["hashes"].items():
            require(digest(local(base, name)) == expected, f"{name} 在打包后有更改，核对版本")


def load_pack(base):
    receipt = read(local(base, "manifest.json"))
    role = identifier(receipt["role"])
    code = number(receipt["number"])
    work = base / "工作区"
    tasks = work / role / "任务"
    profile = work / "角色配置" / role / "角色.json"
    require(digest(profile) == receipt["profile"], "工艺角色配置已变化")
    for name, expected in receipt["tasks"].items():
        require(digest(local(tasks, name)) == expected, f"输入已改变 {name}")
    spec = read(local(tasks, code + "三栏.json"))
    require(spec["role"] == role and spec["offline_check"] == receipt["offline_check"] and
            spec["source_role"] == identifier(receipt["source_role"]) and len(spec["lanes"]) == 3, "打包信息不一致")
    for i, row in enumerate(spec["lanes"]):
        number(row["segment"])
        x, y, w, h = row["box"]
        require(0 < w <= LANE and 0 < h <= HEIGHT and i*LANE <= x <= (i+1)*LANE-w and 0 <= y <= HEIGHT-h
                and row["size"] == [4*w//3, 4*h//3], "裁剪元数据越界")
    return receipt, spec, tasks, profile


def handoff(a):
    receipt, spec, tasks, profile = load_pack(a.pack)
    require(not receipt["offline_check"], "离线验收样本不能进入提交工作区")
    require(digest(a.pack / "manifest.json") == a.sha256, "打包摘要变更")
    require(receipt.get("schema") == 2 and spec.get("cloud_motion") == receipt["number"] + "_cloud.mp4",
            "旧包缺少 5 秒控片，只支持拆栏回收。请从原任务重新打包")
    require(len(local(tasks, spec["name"] + ".txt").read_text(encoding="utf-8-sig")) <= 2000,
            "旧包提示词超过 2000 字符，请在独立版本缩写并重新复核")
    cloud = local(tasks, spec["cloud_motion"])
    require(spec.get("cloud_timing") == dict(fps=FPS, frames=CLOUD_COUNT, seconds=CLOUD_SECONDS,
                                            source_frames=SOURCE_FRAMES, sha256=receipt["tasks"][cloud.name]),
            "云端控片时间轴或摘要不符，请重新打包")
    for _ in decode(cloud, (WIDTH, HEIGHT), cloud=True):
        pass
    work = a.work.resolve(strict=True)
    role, source = receipt["role"], receipt["source_role"]
    require((work / "角色配置").resolve() == work / "角色配置", "目标配置目录重定向")
    original = work / source
    verify_sources(original / "任务", spec["lanes"])
    require(all(not has_output(original, r["segment"]) for r in spec["lanes"]), "已有回片或在途缓存，停止重复交接")
    require(read(work / "角色配置" / source / "角色.json")["职业"] == receipt["job"], "交接职业不一致")
    destination = work / role
    config = work / "角色配置" / role
    require(not config.exists() and not destination.exists(), "只交接到全新独立角色")
    with fresh(destination) as temp:
        (temp / "任务").mkdir()
        for name in receipt["tasks"]:
            shutil.copyfile(local(tasks, name), temp / "任务" / name)
        shutil.copyfile(a.pack / "manifest.json", temp / "lanes-manifest.json")
    with fresh(config) as temp:
        shutil.copyfile(profile, temp / "角色.json")
    return {"action": "inspect", "role": role, "segment": receipt["number"], "submitted": False}


def ink_box(rgb):
    # Robust estimate from the gray surround. Ignore sparse codec noise and single-pixel speckles.
    h, w, _ = rgb.shape
    samples = np.concatenate([rgb[:5].reshape(-1, 3), rgb[-5:].reshape(-1, 3)])
    bg = np.median(samples, axis=0).astype(np.int16)
    ink = np.max(np.abs(rgb.astype(np.int16) - bg), axis=2) > 28
    horizontal = np.flatnonzero(ink.sum(axis=0) >= 3)
    vertical = np.flatnonzero(ink.sum(axis=1) >= 3)
    if not len(horizontal) or not len(vertical) or ink.sum() < w*h*.005:
        return None
    return tuple(map(int, (horizontal[0], vertical[0], horizontal[-1]+1, vertical[-1]+1)))


def appearance(rgb):
    """Foreground ratios only. No identity or anatomy decisions from scores."""
    sample = rgb[::4, ::4].astype(np.int16)
    bg = np.median(np.concatenate([sample[:2], sample[-2:]], axis=0).reshape(-1,3), axis=0)
    fg = sample[np.max(np.abs(sample - bg.astype(np.int16)), axis=2) > 28]
    if len(fg) < 24:
        return None
    r, g, b = fg.T
    light = (3*r + 6*g + b) // 10
    return dict(blue=float(np.mean((b-r > 52) & (b-g > 30) & (b >= 92))),
                light=float(np.mean(light > 183)), dark=float(np.mean(light < 73)),
                warm=float(np.mean((r > 120) & (r-g > 6) & (r-b > 16))))


def appearance_refs(tasks, spec):
    refs = []
    for field in ("A", "back"):
        with Image.open(local(tasks, spec[field])) as pic:
            row = appearance(np.asarray(pic.convert("RGB")))
            if row:
                refs.append(row)
    require(refs, "定妆图没有可比较的轮廓")
    return refs


def blue_guide(row, refs):
    # Uniform blue is the mannequin used in control references. Do not reject
    # true blue costumes. A single flagged tick still needs visual inspection.
    return bool(row and row["blue"] >= .68 and row["blue"] - max(r["blue"] for r in refs) >= .55)


def appearance_notes(rows, refs):
    values = [x for x in rows if x]
    notes = {"blue_ticks":[i for i,x in enumerate(rows) if blue_guide(x, refs)]}
    # A small blue sleeve or leg can escape the full-mannequin check. This
    # threshold only requests review. Blue costumes must not fail automatically.
    ceiling = max(ref["blue"] for ref in refs)
    notes["tint_ticks"] = [i for i,x in enumerate(rows) if x and
                           x["blue"] > ceiling + .02 and not blue_guide(x,refs)]
    if notes["tint_ticks"]:
        notes["warning"] = "局部蓝色多于定妆，检查手臂、背手、裤腿和鞋。蓝衣角色按原图判断"
    if values:
        for k in ("blue", "light", "dark", "warm"):
            ratios = [x[k] for x in values]
            notes[k] = [round(float(u), 3) for u in (min(ratios), np.median(ratios), max(ratios))]
        notes["median_distance"] = round(float(np.median([
            min(sum(abs(x[k]-ref[k]) for k in x) for ref in refs) for x in values])), 3)
    return notes


def review_windows(row):
    """One diagnostic tick per target window. This never changes the actual picks."""
    if "first" not in row or "n" not in row or "spans" not in row:
        return []  # Legacy recovery with no timing metadata.
    first, n = row["first"], row["n"]
    windows = row["spans"][first:first+n]
    require(0 <= first and 1 <= n <= 64 and len(windows) == n and
            all(type(pose) is int and 0 <= start < end <= COUNT for pose, start, end in windows),
            "抽查动作窗口异常，请先核对控片")
    return [dict(frame=pose, span=[start, end], tick=(start+end-1)//2)
            for pose, start, end in windows]


def midpoints(path, dims, ticks):
    return {tick: frame.to_ndarray(format="rgb24")
            for tick, frame in enumerate(decode(path, dims)) if tick in ticks}


def disagreements(old, new):
    """Same motion, different takes. A large change is a review cue, not a pose classifier."""
    require(old.keys() == new.keys(), "两次回片的动作窗口不匹配")
    change = {}
    for tick, a in old.items():
        a, b = a[::2, ::2].astype(np.int16), new[tick][::2, ::2].astype(np.int16)
        require(a.shape == b.shape, "两次回片的取景尺寸不同")
        def ink(image):
            border = np.concatenate([image[:2], image[-2:]], axis=0).reshape(-1, 3)
            return np.max(np.abs(image - np.median(border, axis=0)), axis=2) > 28
        fg = ink(a) | ink(b)
        if fg.any():
            change[tick] = round(float(np.mean(np.max(np.abs(a-b), axis=2)[fg] > 28)), 3)
    typical = float(np.median(list(change.values()))) if change else 0
    # Absolute guard for a wholly different pose. A smaller, unusual change
    # can also expose a missing turn even if the silhouettes almost coincide.
    return change, {tick for tick, v in change.items()
                    if v >= .68 or (v >= .48 and v >= typical + .10)}


def previous_take(folder, report, code, dims, ticks):
    old = read(local(folder, "report.json"))
    key = "pack_sha256" if "pack_sha256" in report else "task_sha256"
    require(old.get(key) == report[key] and old["role"] == report["role"] and
            old.get("reference_test", False) == report.get("reference_test", False) and
            old.get("reference_sha256") == report.get("reference_sha256"),
            "请对照同一拼录包或同一控片任务的两次回片")
    require(old["source_sha256"] != report["source_sha256"], "同一原片不能当作两次回片")
    require(code in old["lanes"], f"对照目录没有 {code} 栏，请用 --only 选择已有栏")
    entry = old["lanes"][code]
    video = local(folder, entry["file"])
    require(digest(video) == entry["sha256"], f"{code} 栏旧回片已变化，请从原片重新拆栏")
    report["lanes"][code]["compared_sha256"] = entry["sha256"]
    return midpoints(video, dims, ticks)


def review_boards(out, report, rows, guide_path, comparison=None):
    """Draw control / earlier return (optional) / current return at the same ticks."""
    split_mode = "pack_sha256" in report
    windows = {code: review_windows(row) for code, row in rows.items()}
    if any(not w for w in windows.values()):
        require(not comparison, "旧任务没有目标时窗，无法自动对比")
        return
    controls = {}
    ticks = {w["tick"] for poses in windows.values() for w in poses}
    if split_mode:
        controls = midpoints(guide_path, (WIDTH, HEIGHT), ticks)
    else:
        # Older, square-return tasks sometimes have 120-frame inputs, not the
        # 124-frame master. Never pair up different clocks by simply truncating.
        with av.open(str(guide_path)) as clip:
            stream = clip.streams.video[0]
            if stream.frames == COUNT and stream.average_rate == FPS:
                controls = midpoints(guide_path, (stream.width, stream.height), ticks)
    for code, poses in windows.items():
        item, row = report["lanes"][code], rows[code]
        size = tuple(item["size"])
        wanted = {w["tick"] for w in poses}
        current = midpoints(out / item["file"], size, wanted)
        old = previous_take(comparison, report, code, size, wanted) if comparison else {}
        change, flagged = disagreements(old, current) if comparison else ({}, set())
        item["compare_frames"] = [w["frame"] for w in poses if w["tick"] in flagged]
        item["review_windows"] = poses
        labels = (["guide"] if controls else []) + (["previous"] if old else []) + ["current"]
        item["board_rows"] = labels
        item["board"] = f"{code}_poses.png"
        item["review_note"] = "抽查各段停姿中点，不代表实际选帧。检查首尾、正背、换腿、握点与遮挡，差异先从原片重取。"
        tw, th = 168, 204
        cols = min(5, len(poses))
        block = 26 + th * len(labels)
        sheet = Image.new("RGB", (cols * tw, block * ((len(poses)+cols-1)//cols)), "#243243")
        draw = ImageDraw.Draw(sheet)
        for i, w in enumerate(poses):
            tick = w["tick"]
            x, y = tw * (i % cols), block * (i // cols)
            if tick in change:
                w["take_difference"] = change[tick]
            if tick in flagged:
                draw.rectangle((x, y, x+tw-1, y+24), fill="#af4727")
            title = f"#{w['frame']}  t{tick} " + ("  CHECK" if tick in flagged else "")
            draw.text((x+6, y+6), title, fill="white")
            samples = []
            if controls:
                rgb = controls[tick]
                if split_mode:
                    left, top, width, height = row["box"]
                    rgb = rgb[top:top+height, left:left+width]
                samples.append(rgb)
            if old:
                samples.append(old[tick])
            samples.append(current[tick])
            for j, rgb in enumerate(samples):
                tile = Image.fromarray(rgb)
                tile.thumbnail((tw-2, th-2), Image.Resampling.LANCZOS)
                top = y+26+j*th
                sheet.paste(tile, (x+(tw-tile.width)//2, top+(th-tile.height)//2))
                draw.text((x+3, top+1), labels[j], fill="white", stroke_width=1, stroke_fill="#243243")
        sheet.save(out / item["board"])


def single_crop(width, height, dims, boxes, mode="auto", offset=None):
    """Pick one stable cover window from the *whole* take, never track each pose."""
    frame = (width,height)
    scale = min(src/dst for src,dst in zip(frame,dims))
    w,h = [round(d*scale) for d in dims]
    centre = ((width-w)//2,(height-h)//2)
    visible = [b for b in boxes if b is not None]
    union = None
    if visible:
        l,t,r,b = zip(*visible)
        union = [min(l),min(t),max(r),max(b)]
    manual = offset is not None
    dx,dy = offset or (0,0)
    reason = None
    if mode == "auto" and not manual and union:
        l,t,r,b = union
        if r-l > w or b-t > h:
            mode = "contain"
            reason = f"全片人物跨度 {r-l}×{b-t} 超出裁窗 {w}×{h}，已等比缩小保全。请复核人物比例。"
        else:
            def shift(first,last,window,src,center):
                # Leave a codec guard if possible; avoid shifting a safe centred view.
                guard = min(2, (window-(last-first))//2, first, src-last)
                lo = max(0,last-window+guard)
                hi = min(src-window,first-guard)
                return 0 if lo <= center <= hi else (lo+hi)//2-center
            dx = shift(l,r,w,width,centre[0])
            dy = shift(t,b,h,height,centre[1])
    if mode == "contain":
        require(not (dx or dy), "保全模式使用居中留边，不能偏移")
        scale = max(src/dst for src,dst in zip(frame,dims))
        w,h = [round(d*scale) for d in dims]
        x,y = (width-w)//2,(height-h)//2
    else:
        x,y = centre[0]+dx,centre[1]+dy
        require(0 <= x <= width-w and 0 <= y <= height-h, "偏移超过画布")
        mode = "cover"
    return dict(fit=mode,crop=[x,y,w,h],offset=[dx,dy],foreground=union,fit_warning=reason)


def single(a):
    """Normalize a square return to the native single-task canvas, never stretch."""
    task = a.task.resolve(strict=True)
    tasks = task.parent
    spec = read(task)
    code = number(task.stem[:2])
    require(spec["name"] == task.stem and spec["role"] == tasks.parent.name and
            not spec.get("reference_only") and not spec.get("lanes"), "请选择本角色单段任务")
    require(spec["T"] == COUNT and spec.get("fps", FPS) == FPS and spec["z"] == 4 and
            all(type(spec[k]) is int and 16 <= spec[k] <= 512 and spec[k]%8 == 0
                for k in ("w", "h")), "单录时基或画布异常")
    dims = (spec["w"]*4, spec["h"]*4)
    source = a.video.resolve(strict=True)
    original_hash = digest(source)
    refs = appearance_refs(tasks, spec)
    guide_hash = digest(local(tasks, spec["motion"]))
    require(original_hash != guide_hash, "不能用控制片代替生成回片")
    with av.open(str(source)) as clip:
        require(len(clip.streams.video) == 1, "只接受单路视频")
        stream = clip.streams.video[0]
        width, height = stream.codec_context.width, stream.codec_context.height
        require(160 <= min(width,height) <= max(width,height) <= 2048 and
                (width == height or (width,height) == dims), "仅支持方形回片或原任务尺寸")
        require(stream.sample_aspect_ratio in (None, 0, 1), "请核查视频像素长宽比")
    # A second decode costs less than retaining up to 1.5 GiB of RGB in memory.
    boxes = [ink_box(frame.to_ndarray(format="rgb24")) for frame in decode(source,(width,height))]
    mode, offset = getattr(a,"fit","auto"), getattr(a,"offset",None)
    layout = single_crop(width,height,dims,boxes,mode,offset)
    fit = layout["fit"]
    x,y,w,h = layout["crop"]
    item = dict(name=task.stem, source_size=[width,height], size=list(dims), **layout,
                padding=[max(0,-x),max(0,-y),max(0,x+w-width),max(0,y+h-height)],
                missing=[], edge=[], clip=[], ticks=COUNT)
    samples, margins, heights = [], [], []
    with fresh(a.out) as out:
        temp = out/(code+".mp4")
        with encoder(temp, dims) as push:
            for tick, frame in enumerate(decode(source,(width,height))):
                rgb = frame.to_ndarray(format="rgb24")
                box = boxes[tick]
                if box is None:
                    item["missing"].append(tick)
                else:
                    l,t,r,b = box
                    heights.append(b-t)
                    if min(l,t,width-r,height-b) < 2:
                        item["edge"].append(tick)
                    margin = min(l-x,t-y,x+w-r,y+h-b)
                    margins.append(margin)
                    # Narrow but completely visible foreground still fits cover.
                    # Genuine source-edge loss remains a separate hard stop.
                    if margin < (0 if mode=="auto" and offset is None else 2):
                        item["clip"].append(tick)
                if fit == "contain":
                    cropped = np.full((h,w,3),GRAY,np.uint8)
                    cropped[-y:height-y,-x:width-x] = rgb
                else:
                    cropped = rgb[y:y+h,x:x+w]
                samples.append(appearance(cropped))
                patch = Image.fromarray(cropped).resize(dims,Image.Resampling.LANCZOS)
                push(np.asarray(patch),tick)
        require(original_hash == digest(source), "处理过程中回片已变化")
        item["min_margin"] = min(margins,default=None)
        item["median_height"] = int(np.median(heights)) if heights else 0
        item["appearance"] = appearance_notes(samples, refs)
        held = (any(item[k] for k in ("missing","edge","clip")) or
                item["median_height"] < 98 or item["appearance"]["blue_ticks"])
        if held and getattr(a, "review_tail",False):
            first,n = spec["first"],spec["n"]
            item["targets"] = [s[0] for s in spec["spans"][first:first+n]]
            if (first==2 and 1<=n and len(item["targets"])==n and
                    supports_tail(tasks.parent.parent) and redundant_last(dict(spec,targets=item["targets"]),item)):
                bad = excluded_tail(item)
                item.update(excluded_ticks=bad,max_pick=bad[0]-2,
                            issue="仅冗余末尾异常，复核后必须同时保存同名单栏记录")
                held = False
        state = "hold" if held else "review"
        dest = out/(code+"_"+state+".mp4")
        temp.rename(dest)
        item.update(status=state,file=dest.name,sha256=digest(dest))
        report = dict(source_sha256=original_hash, task_sha256=digest(task),
                      reference_sha256=guide_hash, appearance_refs=refs,
                      role=spec["role"], lanes={code:item}, submitted=False)
        if item.get("excluded_ticks"):
            write(dest.with_suffix(".lanes.json"),dict(**item,origin=original_hash,
                                                       task_sha256=report["task_sha256"]))
        review_boards(out, report, {code:spec}, tasks / spec["motion"], getattr(a,"compare",None))
        report["inspection"] = inspection_summary(report["lanes"])
        write(out/"report.json",report)
    return {"report":str(a.out/"report.json"),"state":{code:state},
            "inspection":report["inspection"],
            "fit":fit,"offset":item["offset"],"fit_warning":item["fit_warning"],
            "ignored_tail":item.get("excluded_ticks",[]),
            "min_margin":item["min_margin"],"tint_ticks":len(item["appearance"]["tint_ticks"])}


def excluded_tail(entry):
    guards = set(entry["missing"]+entry["edge"]+entry["clip"])
    if not guards or not guards.issubset({121,122,123}):
        return []
    return list(range(min(guards), COUNT))


def supports_tail(work):
    guard = work.resolve().parent/"引擎"/"pudding_timing.py"
    return (guard.is_file() and "def last_pick(" in guard.read_text(encoding="utf8") and
            "last_pick(video,len(V),sp)" in (guard.parent/"land.py").read_text(encoding="utf8"))


def redundant_last(row, entry):
    # land takes a median at t-1..t+1, with 2 <= t <= COUNT-3.
    guards = excluded_tail(entry)
    if not guards or entry["appearance"]["blue_ticks"] or entry["median_height"] < 98:
        return False
    spans = row["spans"]
    end = row["first"] + row["n"]
    if end < 1 or end + 1 != len(spans):
        return False
    pose, start, stop = spans[end]
    return (pose == spans[end-1][0] == row["targets"][-1] and stop == COUNT
            and start == spans[end-1][2] and start <= COUNT-4 and start < min(guards)
            and all(0 <= left < right <= start for _,left,right in spans[:end]))


def split(a):
    receipt, spec, tasks, _ = load_pack(a.pack)
    source = a.video.resolve(strict=True)
    original_hash = digest(source)
    guide_hash = digest(tasks / spec["motion"])
    require(original_hash != guide_hash or receipt["offline_check"], "控制片不能作为生成回片")
    testing = receipt["offline_check"]
    refs = appearance_refs(tasks, spec)
    wanted = [r["segment"] for r in spec["lanes"]]
    require(not a.only or number(a.only) in wanted, "指定段不在本次三栏")
    require(a.only or a.offset == [0, 0], "手调取景需用 --only 只修一栏")
    report = {"source_sha256": original_hash, "pack_sha256": digest(a.pack / "manifest.json"),
              "reference_test": testing, "role": receipt["source_role"], "lanes": {}, "submitted": False}
    report["appearance_refs"] = refs
    with fresh(a.out) as out:
        with contextlib.ExitStack() as stack:
            workers = {}
            for i, row in enumerate(spec["lanes"]):
                code = row["segment"]
                if a.only and a.only != code:
                    continue
                dest = out / (code + ".mp4")
                push = stack.enter_context(encoder(dest, tuple(row["size"])))
                item = report["lanes"][code] = {"name": row["name"], "targets": row["targets"],
                    "missing": [], "edge": [], "clip": [], "heights": [], "samples": [], "size": row["size"]}
                workers[i] = (row, item, push)
            for tick, frame in enumerate(decode(source)):
                rgb = frame.to_ndarray(format="rgb24")
                height, width, _ = rgb.shape
                for i, (row, item, push) in workers.items():
                    x, y, w, h = row["box"]
                    x = round(x*width/WIDTH) + a.offset[0]
                    y = round(y*height/HEIGHT) + a.offset[1]
                    w, h = round(w*width/WIDTH), round(h*height/HEIGHT)
                    left, right = round(i*width/3), round((i+1)*width/3)
                    require(left <= x and x+w <= right and 0 <= y <= height-h, "调整后的窗口跨栏或超出画面")
                    box = ink_box(rgb[:, left:right])
                    item["crop"] = [x, y, w, h]
                    if box is None:
                        item["missing"].append(tick)
                    else:
                        l, t, r, b = box
                        item["heights"].append(b-t)
                        if min(l, t, right-left-r, height-b) < 2:
                            item["edge"].append(tick)
                        if min(l+left-x, t-y, x+w-r-left, y+h-b) < 1:
                            item["clip"].append(tick)
                    item["samples"].append(appearance(rgb[y:y+h, x:x+w]))
                    patch = Image.fromarray(rgb[y:y+h, x:x+w]).resize(tuple(row["size"]), Image.Resampling.LANCZOS)
                    push(np.asarray(patch), tick)
        require(digest(source) == original_hash, "拆栏期间原片发生变化")
        for code, item in report["lanes"].items():
            heights = item.pop("heights")
            item["median_height"] = int(np.median(heights)) if heights else 0
            video = out / (code + ".mp4")
            held = any(item[k] for k in ("missing", "edge", "clip")) or item["median_height"] < 98
            item["appearance"] = appearance_notes(item.pop("samples"), refs)
            if item["appearance"]["blue_ticks"]:
                held = True
                item["issue"] = "疑似蓝色控片人偶，检查整栏身份。先回看原片，再决定是否只补坏段"
            row = next(r for r in spec["lanes"] if r["segment"] == code)
            if held and getattr(a, "review_tail", False) and redundant_last(row, item):
                bad = excluded_tail(item)
                item.update(excluded_ticks=bad, max_pick=bad[0]-2,
                            issue="仅末帧冗余窗异常，仍保留原片。核验正式动作和最后取样，禁止选取隔离帧")
                held = False
            state = "hold" if held else "review"
            if testing:
                state = "test_" + state
            dest = out / (code + "_" + state + ".mp4")
            video.rename(dest)
            item.update(status=state, file=dest.name, sha256=digest(dest))
        selected = {row["segment"]:row for row in spec["lanes"] if row["segment"] in report["lanes"]}
        review_boards(out, report, selected, tasks / spec["motion"], getattr(a,"compare",None))
        report["inspection"] = inspection_summary(report["lanes"])
        write(out / "report.json", report)
    return {"report": str(a.out / "report.json"),
            "state": {k: v["status"] for k, v in report["lanes"].items()},
            "inspection": report["inspection"]}


def recover(a):
    """Copy one visually reviewed return into a free local recording slot."""
    receipt, spec, tasks, _ = load_pack(a.pack)
    report = read(local(a.split, "report.json"))
    code = number(a.only)
    require(not receipt["offline_check"] and not report["reference_test"], "测试片不能登记为成品回片")
    require(report["pack_sha256"] == digest(a.pack / "manifest.json") and
            report["source_sha256"] == digest(a.video), "回片或打包摘要不匹配")
    require(report["role"] == receipt["source_role"], "原工艺角色不匹配")
    row = next((r for r in spec["lanes"] if r["segment"] == code), None)
    require(row and code in report["lanes"], "此段不在当前逐栏记录中")
    entry = report["lanes"][code]
    require(entry["status"] == "review" and row["targets"] == entry["targets"], "未通过拆栏检查，停止登记")
    if any(entry[k] for k in ("missing","edge","clip")):
        bad = excluded_tail(entry)
        require(bad and (len(bad)==1 or supports_tail(a.work)), "当前引擎或窗口不支持末尾隔离，停止登记")
        require(entry.get("excluded_ticks")==bad and entry.get("max_pick")==bad[0]-2
                and redundant_last(row,entry), "未确认冗余末帧隔离，禁止登记")
    f = local(a.split, code + "_review.mp4")
    require(digest(f) == entry["sha256"] == a.sha256, "请核对逐帧审阅的单栏 SHA-256")
    refs = appearance_refs(tasks, spec)
    require(not any(blue_guide(appearance(frame.to_ndarray(format="rgb24")), refs)
                    for frame in decode(f, tuple(row["size"]))), "疑似返还了蓝色控片人偶，请重新拆栏核查身份")
    require(a.review_note.strip() and 0 <= a.seed <= 4294967295, "需要实际审阅说明和有效的本地回收编号")
    work = a.work.resolve(strict=True)
    source = work / identifier(receipt["source_role"])
    origin = source / "任务"
    require(origin.resolve() == origin and origin.is_dir(), "源任务目录重定向或不存在")
    verify_sources(origin, [row])
    require(not has_output(source, code), "原段有回片、在途或落格缓存，停止登记")
    for _ in decode(f, tuple(row["size"])):
        pass
    folder = source / "录像"
    require(folder.resolve() == folder, "录像目录发生重定向")
    folder.mkdir(exist_ok=True)
    path = folder / f"{code}_s{a.seed}.mp4"
    payload = f.read_bytes()
    require(hashlib.sha256(payload).hexdigest() == a.sha256, "单栏文件发生变化")
    note = path.with_suffix(".lanes.json")
    with note.open("x", encoding="utf-8") as dest:
        json.dump({"review": a.review_note.strip(), "file": path.name, "sha256": a.sha256,
                   "pack": report["pack_sha256"], "origin": report["source_sha256"],
                   "crop": entry["crop"], "targets": row["targets"],
                   "excluded_ticks": entry.get("excluded_ticks",[]), "max_pick": entry.get("max_pick",COUNT-3)}, dest, ensure_ascii=False, indent=2)
    with path.open("xb") as dest:
        dest.write(payload)
    return {"recording": str(path), "segment": code, "next": "landing review"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(required=True)
    sub = commands.add_parser("pack")
    sub.add_argument("--tasks", type=Path, required=True)
    sub.add_argument("--segments", nargs=3, required=True)
    sub.add_argument("--blocked", nargs="*", default=[])
    sub.add_argument("--role", required=True)
    sub.add_argument("--number", default="90")
    sub.add_argument("--appearance", required=True)
    sub.add_argument("--cue", action="append", required=True)
    sub.add_argument("--offline-check", action="store_true", help="仅测试，可以检查历史任务，但禁止交接或作为回片使用")
    sub.add_argument("--out", type=Path, required=True)
    sub.set_defaults(run=pack)
    sub = commands.add_parser("handoff")
    sub.add_argument("--pack", type=Path, required=True)
    sub.add_argument("--sha256", required=True)
    sub.add_argument("--work", type=Path, required=True, help="已配置的工艺工作区，含角色配置子目录")
    sub.set_defaults(run=handoff)
    sub = commands.add_parser("split")
    sub.add_argument("--compare", type=Path, help="同一拼录包上一次拆栏目录，按停姿抽查差异")
    sub.add_argument("--pack", type=Path, required=True)
    sub.add_argument("--video", type=Path, required=True)
    sub.add_argument("--only")
    sub.add_argument("--offset", type=int, nargs=2, default=[0, 0])
    sub.add_argument("--out", type=Path, required=True)
    sub.add_argument("--review-tail", action="store_true",help="仅核验最后一至三帧的同姿冗余窗，不跳过正式动作")
    sub.set_defaults(run=split)
    sub = commands.add_parser("single")
    sub.add_argument("--compare", type=Path, help="同一控片任务上一次单录复核目录，按停姿抽查差异")
    for flag in ("task","video","out"):
        sub.add_argument("--"+flag, type=Path, required=True)
    sub.add_argument("--offset", type=int, nargs=2, help="手动锁定裁窗相对中心偏移，默认全片自动取景")
    sub.add_argument("--fit", choices=("auto","cover","contain"),default="auto")
    sub.add_argument("--review-tail", action="store_true",help="核验冗余末帧，保留取样保护记录")
    sub.set_defaults(run=single)
    sub = commands.add_parser("recover")
    for flag in ("pack", "split", "video", "work"):
        sub.add_argument("--" + flag, type=Path, required=True)
    sub.add_argument("--only", required=True)
    sub.add_argument("--sha256", required=True)
    sub.add_argument("--seed", type=int, required=True)
    sub.add_argument("--review-note", required=True)
    sub.set_defaults(run=recover)
    options = p.parse_args()
    print(json.dumps(options.run(options), ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, KeyError, IndexError, TypeError, OSError, av.error.FFmpegError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(2)
