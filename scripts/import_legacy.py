"""Offline, copy-only legacy migration through the released Pudding CLI.

The source is data, never a Python runtime. A workspace-local copy is the
authoritative import. Native craft can also use a fresh role in a separately
configured trusted runtime. No approval, upload, install or payment operations.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time

VERSION = 1
BASE = Path("stages/03_body/legacy")
MARKER = Path("run/legacy-import.json")
INDEX = BASE / "inventory.json"
PICTURES = {".webp", ".png", ".jpg", ".jpeg", ".gif"}
ASSETS = PICTURES | {".json", ".mp4", ".csv", ".tsv", ".txt", ".npk", ".img", ".bk2",
                     ".ogg", ".wav", ".flac", ".mp3", ".webm", ".sha256"}
IMAGE_LIMIT = 32 * 1024**2
BLOCKED = re.compile(r"(?:^|[._-])(?:tokens?|auth|cookies?|sessions?|password|secrets?|credentials?|apikey|api_key|keys?|env|vault)(?:$|[._-])", re.I)


def check(ok, why):
    if not ok:
        raise ValueError(why)


def part(name):
    check(isinstance(name, str) and name and not re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
          and name not in (".", "..") and name.rstrip(". ") == name
          and not PureWindowsPath(name).is_reserved(), f"文件名越界或不安全 {name!r}")
    return name


def rel(name):
    check(isinstance(name, str), "路径字段必须是字符串")
    return Path(*(part(n) for n in name.replace("\\", "/").split("/")))


def local(path):
    # Examine each component without following pre-existing reparse points.
    check(".." not in path.parts and not str(path).startswith(("\\\\", "//")), "只允许本机路径，不能含上级目录")
    path = path.absolute()
    for p in reversed([path, *path.parents]):
        if p == p.parent:
            continue
        part(p.name)
        try:
            st = p.lstat()
        except FileNotFoundError:
            break
        check(not stat.S_ISLNK(st.st_mode) and not (getattr(st, "st_file_attributes", 0) & 0x400),
              f"禁止通过链接或重解析点读写 {p}")
    return path


def within(root, path):
    path = local(path)
    check(path.is_relative_to(root), f"路径超出允许位置 {path}")
    return path


def separate(a, b):
    return not a.is_relative_to(b) and not b.is_relative_to(a)


def obj(path):
    local(path)
    check(path.stat().st_size <= 8 * 1024**2, f"配置文件过大 {path.name}")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    check(isinstance(data, dict), f"配置需要 JSON 对象 {path.name}")
    return data


def data_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024**2), b""):
            h.update(chunk)
    return h.hexdigest()


def store(path, source, expected=None):
    """Atomic write to a new slot. Recovery can only reuse identical bytes."""
    local(path)
    if path.exists():
        check(expected and path.is_file() and digest(path) == expected,
              f"现有文件冲突，已保留原件 {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    local(path)
    with tempfile.NamedTemporaryFile(delete=False, dir=path.parent) as stream:
        tmp = Path(stream.name)
    try:
        if isinstance(source, bytes):
            tmp.write_bytes(source)
        else:
            local(source)
            shutil.copyfile(source, tmp)
            check(source.stat().st_size == tmp.stat().st_size, f"源素材长度变化 {source.name}")
        if expected:
            check(digest(tmp) == expected, f"复制期间源文件变化 {source}")
        if os.name == "nt":
            # Windows rename fails on collision.
            tmp.rename(path)
        else:
            os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def cli_path(value):
    exe = value or os.environ.get("PUDDING_BIN")
    if not exe and os.environ.get("LOCALAPPDATA"):
        candidate = Path(os.environ["LOCALAPPDATA"]) / "PuddingChan/bin/pudding.exe"
        if candidate.is_file():
            exe = str(candidate)
    exe = exe or shutil.which("pudding.exe") or shutil.which("pudding")
    check(exe and Path(exe).is_absolute() and Path(exe).is_file(), "请指定可信的 pudding 命令行程序绝对路径")
    return Path(exe)


class Client:
    def __init__(self, options):
        self.exe = cli_path(options.exe)
        self.game = str(local(options.game_dir)) if options.game_dir else None

    def __call__(self, tool, **args):
        if self.game and tool in {"dnf_list_jobs", "pudding_doctor", "studio_init_project",
                                  "studio_video_budget", "dnf_motion_control", "studio_craft"}:
            args["game_dir"] = self.game
        proc = subprocess.run([str(self.exe), "call", tool], input=data_bytes(args),
                              capture_output=True, timeout=180)
        if proc.returncode:
            hint = (proc.stderr or proc.stdout).decode("utf-8", "replace").strip()
            raise ValueError(f"{tool} 未完成，{hint[:300]}")
        return json.loads(proc.stdout.decode("utf-8-sig"))


def locate(source, source_id):
    source = local(source)
    check(source.exists(), f"找不到旧工程 {source}")
    if source_id:
        source_id = part(source_id)
    if source.is_file():
        check(source.name == "patch.json", "只接收工程目录或 patch.json")
        source = source.parent
    if source.parent.name == "design":
        check(not source_id or source_id == source.name, "编号与源目录不一致")
        if source.parent.parent.name == "打包配置":
            return locate(source.parents[2] / source.name, source.name)
        return "dnfmodel", source.parent.parent, source.name
    if source_id and local(source / "design" / source_id / "patch.json").is_file():
        return "dnfmodel", source, source_id
    if source_id and source.name != source_id:
        root = source / "工作区" if local(source / "工作区").is_dir() else source
        source = local(root / source_id)
    if local(source / "帧").is_dir():
        return "kit", source.parent, source.name
    raise ValueError("请选择 design/编号、工作区/角色，或对工作区指定 --source-id。只支持保有本体画稿的工程。")


def find_job(jobs, patch, hint, specified):
    cls, equip = patch.get("class"), patch.get("equipment")

    def select(label):
        found = [j for j in jobs if label in [j["job_id"], j["display_name"]]]
        if not found:
            found = [j for j in jobs if label in j.get("aliases", [])]
        check(len(found) == 1, f"不能唯一识别职业 {label}")
        return found[0]

    by_dir = [j for j in jobs if cls == j["class_dir"] and equip == j["equipment"]]
    job = select(specified or hint) if specified or hint else next(
        (j for j in by_dir if j["job_id"] == f"{cls}_{equip}"), None)
    check(job and (not cls or cls == job["class_dir"]) and (not equip or equip == job["equipment"]),
          "旧工程职业与当前骨架不一致，缺少职业时可指定 --job")
    if hint:
        check(select(hint)["job_id"] == job["job_id"], "指定职业与旧角色声明冲突")
    count = job.get("live_body_frames")
    check(type(count) is int and 0 < count <= 10000, "未读取到本机本体帧数，请先核实客户端目录")
    for value in (patch.get("frames"), patch.get("frame_count"), (patch.get("source") or {}).get("frame_count")):
        if value is not None:
            check(type(value) is int and value == count, f"声明帧数 {value} 与客户端 {count} 不一致")
    return job


def frame_slots(folder, count):
    from PIL import Image
    check(folder.is_dir(), "缺少 native_frames 或 帧 目录。仅有 NPK 请走独立 NPK 导入。")
    slots = {}
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() != ".png":
            continue
        local(path)
        check(re.fullmatch(r"\d{4}", path.stem), f"无法识别帧号 {path.name}")
        slot = int(path.stem)
        check(slot < count and slot not in slots, f"存在重复或越界帧 {path.name}")
        check(path.is_file() and path.stat().st_size <= IMAGE_LIMIT, f"无效帧 {path}")
        with Image.open(path) as im:
            check(im.format == "PNG" and im.size == (500, 500) and "A" in im.getbands()
                  and im.getchannel("A").getbbox() and im.getchannel("A").getextrema()[0] == 0, f"无效的 500×500 透明画稿 {path.name}")
        slots[slot] = path
    check(slots, "未找到可续作的本体画稿")
    return slots


class Plan:
    def __init__(self, root):
        self.root = root
        self.files = {}
        self.keys = set()
        self.notes = []
        self.cover = None

    def add(self, dest, src):
        key = rel(str(dest)).as_posix()
        check(key.casefold() not in self.keys, f"目标路径重复 {key}")
        self.keys.add(key.casefold())
        if isinstance(src, bytes):
            self.files[key] = (src, len(src), hashlib.sha256(src).hexdigest())
        else:
            within(self.root, src)
            check(src.is_file(), f"缺少素材 {src}")
            self.files[key] = (src, src.stat().st_size, digest(src))

    def tree(self, folder, dest, skip=(), shallow=False):
        within(self.root, folder)
        if not folder.is_dir():
            return
        for src in sorted(folder.iterdir()):
            if src.name in skip or src.name.startswith(".") or BLOCKED.search(src.name):
                continue
            within(self.root, src)
            if src.is_dir():
                if not shallow and src.name not in {"node_modules", "__pycache__", "venv", "cache", "缓存"}:
                    self.tree(src, dest / src.name)
            elif src.suffix.lower() in ASSETS:
                self.add(dest / src.name, src)

    def find_cover(self, options):
        for path in options:
            within(self.root, path)
            if path.is_file() and path.suffix.lower() in PICTURES and path.stat().st_size <= IMAGE_LIMIT:
                self.cover = path
                break

    def index(self):
        return [{"path": key, "size": size, "sha256": sha}
                for key, (_, size, sha) in sorted(self.files.items())]


def classic(plan, source_id, info, model, output):
    root = plan.root
    design = root / "design" / source_id
    output_dir = within(root, root / "output" / rel(info.get("out", source_id)))
    folder = within(root, output_dir / "native_frames")
    plan.tree(design, model, skip=("patch.json", "stage.json"))
    # Legacy grip rows lack per-frame revisions in some releases. Preserve
    # them for review but do not mix them into active evidence or approvals.
    if local(design / "stage.json").is_file():
        plan.add("archive/stage.json", design / "stage.json")
    # Include layers, grip reports, drawing plates and review evidence.
    plan.tree(output_dir, output, skip=("native_frames", "layers", "stage", "dev", "qa"))
    plan.tree(output_dir / "qa", Path("archive/qa"))
    config = local(design / "workbench" / "frame_edit.json")
    layer = output_dir / "layers"
    if config.is_file():
        edit = obj(config)
        if edit.get("layers"):
            ref = rel(edit["layers"])
            check(ref.parts[0] in ("output", "design", "materials") and len(ref.parts) >= 3,
                  "旧图层目录不属于素材、画稿或输出区")
            layer = within(root, root / ref)
            check(layer.is_dir(), "旧编辑依赖的图层已缺失，不能将旧握点报告当成可用")
            key = (model / "workbench/frame_edit.json").as_posix()
            edit["layers"] = (output / "layers").as_posix()
            plan.files.pop(key)
            plan.keys.remove(key.casefold())
            plan.add(key, data_bytes(edit))
    plan.tree(layer, output / "layers")
    material = info.get("materials")
    if material and material != "_":
        name = rel(material)
        plan.tree(root / "materials" / name, Path("materials") / name)
    cover = []
    char = info.get("character") or {}
    ref = char.get("reference_image")
    if ref:
        check(isinstance(ref, str), "旧参考图字段无效")
        path = Path(ref)
        if path.is_absolute():
            if path.is_relative_to(root):
                cover.append(path)
            cover.append(design / part(path.name))
        else:
            path = rel(ref)
            if path.parts[0] in ("design", "materials", "output"):
                cover.append(root / path)
            cover.append(design / path)
    if info.get("master"):
        master = rel(info["master"])
        cover += [output_dir / "parts/raw" / master, design / master]
    cover += [design / "three_view.webp", design / "front.png"]
    plan.find_cover(cover)
    keep = info.get("keep_frames") or {}
    if keep.get("from"):
        fp = rel(keep["from"])
        check(fp.parts[0] == "output" and len(fp.parts) > 1, "保留帧路径越界")
        if within(root, root / fp).is_dir():
            plan.tree(root / fp, Path("archive/keep_frames"))
        else:
            plan.notes.append("保留帧原目录已缺失，按现存画稿导入。")
        info.pop("keep_frames")
    return folder


def kit_assets(plan, role, model):
    work = plan.root
    art = work / role
    config = work / "角色配置" / role
    design = work / "打包配置/design" / role
    # Never import hooks, pickle files or prior selection/gate records as live inputs.
    for name in ("定妆", "录像", "任务", "审图", "成品", "语音", "附件"):
        plan.tree(art / name, Path("archive") / name)
    plan.tree(config, Path("archive/角色配置"), shallow=True)
    plan.tree(design, Path("archive/打包配置"))
    if local(design / "clips.json").is_file():
        plan.add(model / "clips.json", design / "clips.json")
    if local(art / "账本.tsv").is_file():
        plan.add("archive/账本.tsv", art / "账本.tsv")
    plan.find_cover([art / "定妆" / name for name in ("正面.png", "参考拼图.png", "候选总图.png")])
    return within(work, art / "帧")


def runtime_role(plan, project_id, job, args):
    if args.portable:
        return None
    settings = Path(os.environ.get("PUDDING_DATA_DIR") or Path(os.environ.get("LOCALAPPDATA", Path.home())) / "PuddingChan")
    settings = local(settings / "media-local.json")
    pref = obj(settings) if settings.is_file() else {}
    kit = os.environ.get("PUDDING_KIT_DIR") or pref.get("PUDDING_KIT_DIR")
    python = os.environ.get("PUDDING_PYTHON") or pref.get("PUDDING_PYTHON")
    if not (kit and python and Path(kit).is_absolute() and Path(python).is_absolute()
            and Path(python).is_file() and (Path(kit) / "配置.json").is_file()):
        plan.notes.append("未配置工艺运行时，将使用项目内逐帧模式。")
        return None
    runtime = local(Path(kit))
    work = local(runtime / obj(runtime / "配置.json")["工作区"])
    if not separate(plan.root, runtime) or not separate(plan.root, work):
        plan.notes.append("当前运行时与旧工作区重叠，改用项目内逐帧模式，避免写入旧目录。")
        return None
    if not (runtime / "新工艺.py").is_file() or not any(
        obj(t).get("职业") == job["display_name"] for t in (runtime / "职业库").glob("*/资料.json")
    ):
        plan.notes.append("运行时没有匹配的角色模板，将使用项目内逐帧模式。")
        return None
    art = local(work / project_id)
    cfg = local(work / "角色配置" / project_id)
    return dict(art_dir=str(art), config_dir=str(cfg), role=project_id)


BUNDLE_DIRS = {"original": Path("stages/01_survey/imported"),
               "process": BASE / "imported", "result": Path("archive/versions")}


def bundle_path(value):
    check(isinstance(value, str) and Path(value).is_absolute(), "需要本机绝对路径")
    p = local(Path(value))
    check(p.exists() and p.parent != p and not any(BLOCKED.search(k) for k in p.parts),
          f"请核对素材位置 {p}")
    return p


def supplement(plan, spec, count, slots, output):
    plan.extras = {}
    replacements = set()
    for n, folder in enumerate(spec.get("overrides", [])):
        for i, file in frame_slots(bundle_path(folder), count).items():
            check(i in slots, f"修订帧没有对应原画稿 {i}")
            prior = slots[i]
            if digest(file) == digest(prior):
                continue
            key = f"archive/revisions/{n:02}/{i:04}.png"
            check(key not in plan.files, "历史修订路径冲突")
            plan.files[key] = (prior, prior.stat().st_size, digest(prior))
            slots[i] = file
            replacements.add(i)
    for i in sorted(replacements):
        file = slots[i]
        key = (output / "native_frames" / f"{i:04}.png").as_posix()
        plan.files[key] = (file, file.stat().st_size, digest(file))
    sources = spec["sources"]
    check(set(sources) == set(BUNDLE_DIRS), "清单必须包含 original、process、result")
    seen = {src for src, _, _ in plan.files.values() if isinstance(src, Path)}
    def walk(path):
        local(path)
        if path.is_file():
            if (path.suffix.lower() in ASSETS or (kind == "result" and
                    re.fullmatch(r"part_[0-9]{2,5}[.]bin", path.name))) and path.stat().st_size:
                yield path
        elif path.is_dir():
            for item in sorted(path.iterdir()):
                if (item.name.startswith(".") or BLOCKED.search(item.name)
                        or item.name.lower() in {"__pycache__", "node_modules", "venv", "cache", "缓存"}):
                    continue
                yield from walk(item)
    for kind in ("result", "original", "process"):
        check(isinstance(sources[kind], list), "每类来源应为数组")
        for n, value in enumerate(sources[kind]):
            root = bundle_path(value)
            for file in walk(root):
                if file in seen:
                    continue
                seen.add(file)
                sub = rel(file.relative_to(root.parent).as_posix())
                target = BUNDLE_DIRS[kind] / f"{n:03}" / sub
                if kind == "process" and file.suffix.lower() == ".mp4":
                    target = BUNDLE_DIRS[kind] / "videos" / f"{len(plan.extras):05}_{file.name}"
                plan.extras[target.as_posix()] = (file, file.stat().st_size, digest(file))
    plan.overrides = len(replacements)
    plan.current = {}
    for name, value in spec.get("published", {}).items():
        current = bundle_path(value)
        match = next((key for key, v in plan.extras.items() if v[0] == current), None)
        check(match and match.startswith("archive/versions/"), f"当前成品不在独立结果目录 {name}")
        plan.current[name] = match


def asset_index(plan):
    return [{"path": k, "source": str(src), "sha256": sha, "size": size}
            for k, (src, size, sha) in sorted(plan.extras.items())]


def add_assets(ws, plan, rec):
    items = asset_index(plan)
    for path in BUNDLE_DIRS.values():
        within(ws, ws / path).mkdir(parents=True, exist_ok=True)
    for key, (source, _, sha) in plan.extras.items():
        store(within(ws, ws / rel(key)), source, sha)
    store(ws / "run/legacy-sources.json", data_bytes(items), rec["asset_fingerprint"])
    pointers = data_bytes(plan.current)
    store(ws / "archive/versions/current.json", pointers, hashlib.sha256(pointers).hexdigest())
    paths = [item["path"] for item in items]
    numbers = {k: sum(p.startswith(d.as_posix()+"/") for p in paths) for k, d in BUNDLE_DIRS.items()}
    numbers["process"] += sum(k.startswith("archive/") for k in plan.files)
    data = data_bytes(dict(schema=1, project=rec["id"], frames=rec["frames"], overrides=plan.overrides,
                           videos=sum(p.lower().endswith(".mp4") for p in paths + list(plan.files)),
                           **numbers))
    store(ws / "run/legacy-assets.json", data, hashlib.sha256(data).hexdigest())


def workspace_home(listing: dict) -> Path:
    # Older CLIs report the projects without their configured default directory.
    configured = os.environ.get("PUDDING_STUDIO_ROOT") or listing.get("projects_root")
    if not configured and os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        registry = Path(os.environ["LOCALAPPDATA"]) / "PuddingChan" / "studio_workspaces.json"
        if registry.is_file():
            configured = obj(registry).get("projects_root")
    home = Path(configured) if configured else Path.home() / "PuddingProjects"
    check(home.is_absolute(), "工坊根目录不是绝对路径，请在布丁酱设置中检查工坊目录")
    return home


def build_plan(args, client):
    kind, root, srcid = locate(args.source, args.source_id)
    part(srcid)
    plan = Plan(root)
    patch = (root / "design" / srcid if kind == "dnfmodel" else root / "打包配置/design" / srcid) / "patch.json"
    local(patch)
    if kind == "dnfmodel":
        check(patch.is_file(), "缺少旧工程 patch.json")
    info = obj(patch) if patch.is_file() else {}
    hint = None
    if kind == "kit":
        cfg = local(root / "角色配置" / srcid / "角色.json")
        if cfg.is_file():
            hint = obj(cfg).get("职业")
    jobs = client("dnf_list_jobs")["jobs"]
    job = find_job(jobs, info, hint, args.job)
    count = job["live_body_frames"]
    slug = re.sub("[^a-z0-9]+", "_", srcid.lower()).strip("_")[:10].rstrip("_") or "role"
    key = hashlib.sha256(f"{kind}|{os.path.normcase(str(root))}|{srcid.casefold()}".encode()).hexdigest()[:9]
    project_id = args.id or f"imp_{slug}_{key}"
    check(re.fullmatch("[a-z][a-z0-9_]{1,24}", project_id) and not project_id.endswith("_"),
          "新编号需为 2 到 25 位小写字母、数字或下划线，以字母开头，不能以下划线结尾")
    part(project_id)
    name = args.name or info.get("title") or srcid
    check(isinstance(name, str) and name.strip() and not re.search(r"[\x00-\x1f]", name), "无效项目名")
    model = Path("design") / project_id
    output = Path("output") / project_id
    if patch.is_file():
        plan.add("archive/source-patch.json", patch)
    if kind == "dnfmodel":
        folder = classic(plan, srcid, info, model, output)
    else:
        folder = kit_assets(plan, srcid, model)
    slots = frame_slots(folder, count)
    for slot, file in slots.items():
        plan.add(output / "native_frames" / f"{slot:04}.png", file)
    if plan.cover:
        plan.add(Path("archive") / ("cover" + plan.cover.suffix.lower()), plan.cover)
    elif slots:
        plan.cover = next(iter(slots.values()))
        plan.notes.append("未找到工作区内的参考图，暂用首张有效画稿作为封面。")
    # Standalone normalized descriptor. Keep third-party path hints and workflow
    # flags only in the original archived descriptor, never as active settings.
    normalized = {k: v for k, v in info.items() if k in {
        "title", "version", "materials", "master", "body", "composite_order", "figure_layers",
        "cover_layers", "standing_frames", "height_ratio", "preview_box", "weapon", "hand_detect",
        "hand_overrides", "license_note", "graft_hands", "grip_fallback", "grip_gap", "ink",
        "sheet_style", "skin_rule", "grade"}}
    if kind == "kit":
        normalized.pop("master", None)
        normalized.pop("materials", None)
    normalized.update({"title": name, "class": job["class_dir"], "equipment": job["equipment"],
                       "frames": count, "frame_count": count, "canvas": 500, "out": project_id,
                       "npk_stem": "A_" + project_id})
    char = dict(info.get("character") or {})
    char["reference_image"] = next(k for k, (f, _, _) in plan.files.items() if f == plan.cover)
    normalized["character"] = char
    plan.add(model / "patch.json", data_bytes(normalized))
    bundle = obj(args.bundle) if getattr(args, "bundle", None) else None
    if bundle is not None:
        check(bundle.get("role") == srcid, "清单与旧工程角色不符")
        supplement(plan, bundle, count, slots, output)
        plan.add("archive/bundle.json", data_bytes(bundle))
    inventory = plan.index()
    fingerprint = hashlib.sha256(data_bytes(inventory)).hexdigest()
    listing = client("studio_list_projects")
    projects = listing["projects"]
    existing = [p for p in projects if p["id"].casefold() == project_id]
    check(len(existing) <= 1, "工坊项目编号冲突")
    home = workspace_home(listing)
    path = args.workspace_dir or (Path(existing[0]["path"]) if existing else home / project_id)
    check(path.is_absolute(), "新项目路径必须为绝对路径")
    dst = local(path)
    check(separate(root, dst), "新项目必须与旧工作区分离")
    if os.environ.get("PUDDING_STUDIO_ROOT"):
        check(dst != local(home) and dst.is_relative_to(home), "新项目不在当前工坊根目录下")
    game = client("pudding_doctor").get("doctor", {}).get("client_root")
    check(game and separate(local(Path(game)), dst) and not any(
        p.name.casefold() == "imagepacks2" or (p / "ImagePacks2").is_dir() or (p / "DNF.exe").is_file()
        for p in (dst, *dst.parents)
    ), "请选择独立于游戏的工坊目录")
    if bundle is not None:
        for folder in bundle.get("overrides", []) + sum(bundle["sources"].values(), []):
            check(separate(bundle_path(folder), dst), "来源与新目录重叠")
    prior = None
    if dst.exists():
        marker = within(dst, dst / MARKER)
        check(marker.is_file(), "目标目录已存在且不属于此次导入，已停止覆盖，请换新编号或新目录")
        prior = obj(marker)
        check(prior.get("schema") == VERSION and prior.get("id") == project_id
              and prior.get("source_id") == srcid and prior.get("job_id") == job["job_id"]
              and prior.get("source_root") == str(root) and prior.get("name") == name
              and prior.get("fingerprint") == fingerprint, "目标已存在，源内容或导入参数有变化。保留原件，请换新编号")
    if existing:
        check(dst == local(Path(existing[0]["path"])) and prior, "编号已用于其他工坊目录")
    runtime = runtime_role(plan, project_id, job, args)
    completed = bool(prior and local(dst / INDEX).is_file() and local(dst / "run/legacy-ready.json").is_file())
    if prior:
        if not completed:
            check(runtime == prior.get("runtime"), "未完导入的运行时已变化，请切回原环境或换新编号")
        runtime = prior.get("runtime")
    if runtime and not completed:
        for field in ("art_dir", "config_dir"):
            where = local(Path(runtime[field]))
            check((prior or not where.exists()) and separate(dst, where) and separate(local(Path(game)), where),
                  f"新工艺角色目录已存在或不可用 {where}，请换新编号或用 --portable")
    # Check compatibility before creating a project or staging any files.
    client("studio_video_budget", job=job["job_id"])
    client("dnf_motion_control", job=job["job_id"])
    record = dict(schema=VERSION, id=project_id, name=name, job=job["display_name"], job_id=job["job_id"],
                  source_kind=kind, source_root=str(root), source_id=srcid, path=str(dst), runtime=runtime,
                  files=len(inventory), bytes=sum(item["size"] for item in inventory), fingerprint=fingerprint,
                  frames=len(slots), expected=count, warnings=plan.notes, approved=False)
    if bundle is not None:
        stamp = hashlib.sha256(data_bytes(asset_index(plan))).hexdigest()
        check(not prior or prior.get("asset_fingerprint") == stamp, "外部素材已变化，请保留已导入版本")
        record.update(asset_fingerprint=stamp, overrides=plan.overrides, subclass=bundle.get("subclass"),
                      asset_bytes=sum(item[1] for item in plan.extras.values()), asset_count=len(plan.extras))
    return plan, record, slots, completed, bool(prior)


def sync_budget(client, project, rec, slots):
    # A migrated drawing can be reused for review, not silently certified.
    status = client("studio_video_budget", project=project)
    if not status.get("supported"):
        return {"note": status.get("reason", "职业没有预算模板")}
    motions = client("dnf_motion_control", job=rec["job_id"])["segments"]
    ids = {s["id"] for s in status["solo"]}
    ids.update(label.split(" ", 1)[0] for g in status["trios"] for label in g)
    items = [dict(segment=s["id"], state="review") for s in motions
             if s["id"] in ids and s.get("frames") and all(i in slots for i in s["frames"])]
    if items:
        status = client("studio_video_budget", project=project, action="configure", items=items,
                        review="旧工程有完整画稿，先复核叠装备与相邻动作，不重复报录。")
    return {k: status.get(k) for k in ("waiting_ids", "reused_ids", "lower_credits", "upper_credits",
                                             "range_note", "remaining_credits", "usage_status")}


def apply_plan(plan, rec, slots, completed, resume, client):
    ws = Path(rec["path"])
    project = str(ws)
    project_id = rec["id"]
    legacy = ws / BASE
    if completed:
        ready = obj(ws / "run/legacy-ready.json")
        check(ready.get("fingerprint") == rec["fingerprint"] and
              digest(ws / INDEX) == rec["fingerprint"], "原导入回执与当前清单不一致，请检查工作区")
        snap = client("studio_get_status", project=project)
        check(snap["id"] == project_id and snap["job_id"] == rec["job_id"], "现有工程信息不符")
        modified = []
        for key, (_, size, sha) in plan.files.items():
            copy = within(ws, legacy / rel(key))
            if not copy.is_file() or copy.stat().st_size != size or digest(copy) != sha:
                modified.append(key)
        if "asset_fingerprint" in rec:
            check(digest(ws / "run/legacy-sources.json") == rec["asset_fingerprint"], "素材清单变动")
            for key, (_, size, sha) in plan.extras.items():
                copy = within(ws, ws / rel(key))
                if not copy.is_file() or copy.stat().st_size != size or digest(copy) != sha:
                    modified.append(key)
        return dict(action="unchanged", **rec, active_stage=snap["active_stage"],
                    local_changes=len(modified), changes_preview=modified[:10])
    if not resume:
        check(shutil.disk_usage(ws).free > rec["bytes"] + rec.get("asset_bytes", 0),
              "新工坊目录空间不足，未写入材料")
        store(ws / MARKER, data_bytes(rec))
    for key, (source, _, sha) in plan.files.items():
        store(within(ws, legacy / rel(key)), source, sha)
    store(ws / INDEX, data_bytes(plan.index()), rec["fingerprint"])
    if "asset_fingerprint" in rec:
        add_assets(ws, plan, rec)
    cover = next(k for k, (f, _, _) in plan.files.items() if f == plan.cover)
    snap = client("studio_init_project", id=project_id, job=rec["job_id"], name=rec["name"],
                  workspace_dir=project, patch_types=["character"], subclass=rec.get("subclass"), reference_image=str(legacy / cover))
    check(local(Path(snap["path"])) == ws and snap["job_id"] == rec["job_id"], "新工程路径或职业回读不一致")
    check(not snap.get("checkpoint") and not snap.get("deliverables"), "目标已有审核或交付，停止覆盖")
    if rec["runtime"]:
        role = rec["runtime"]["role"]
        craft = dict(role=role, project=project)
        fresh = client("studio_craft", action="init", **craft)
        for k in ("art_dir", "config_dir"):
            check(local(Path(fresh[k])) == Path(rec["runtime"][k]), "运行时角色目录有变，已停止复制")
        art = local(Path(fresh["art_dir"]))
        for slot in slots:
            item = f"output/{project_id}/native_frames/{slot:04}.png"
            store(within(art, art / "帧" / f"{slot:04}.png"), legacy / item, plan.files[item][2])
        client("studio_craft", action="status", **craft)
    else:
        client("studio_sync_dnfmodel", project=project, dnfmodel_root=str(legacy), dnfmodel_id=project_id)
    snap = client("studio_get_status", project=project)
    metrics = snap["metrics"]
    check(metrics["drawn_frames"] == len(slots) and metrics["total_frames"] == rec["expected"],
          "工坊回读与实际画稿数量不一致，请保留现场核对")
    check(not metrics.get("qc_approved_signature"), "新工程不应继承旧签收")
    budget = sync_budget(client, project, rec, slots)
    summary = f"旧工程导入 · {rec['job']} · 已回读 {len(slots)}/{rec['expected']} 帧，待复审"
    next_step = ("用工坊原角色重新生成审图和握点检查。保留已迁移帧，暂勿合成。"
                 if rec["runtime"] else "编辑项目内的画稿副本后，用 studio_sync_dnfmodel 重新核对。")
    why = "旧工程保留，原片及旧验收资料仅作对照。先复核定妆、四组常用动作和原装备，再决定哪些帧需要返工。"
    preview = [INDEX.as_posix(), (BASE / cover).as_posix()]
    for k in plan.files:
        if k.lower().endswith(".gif") and any(t in k for t in ("对比", "compare")):
            preview.append((BASE / k).as_posix())
            if len(preview) >= 4:
                break
    client("studio_emit_event", project=project, stage="02_pilot", kind="info",
           summary=summary, why=why, artifacts=preview)
    ready = dict(fingerprint=rec["fingerprint"], summary=summary, next_step=next_step, evidence=preview,
                 budget=budget, activated=int(time.time()), approved=False)
    store(ws / "run/legacy-ready.json", data_bytes(ready))
    return dict(action="imported", **rec, summary=summary, next_step=next_step, budget=budget,
                evidence=preview, metrics=metrics)


@contextmanager
def single_writer(ws):
    # The OS releases this lock on exit, including an interrupted import.
    guard = within(ws, ws / "run/legacy-import.lock")
    guard.parent.mkdir(parents=True, exist_ok=True)
    with guard.open("a+b") as fd:
        fd.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(fd.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("另一份导入正在写入当前项目，请等待此次任务结束") from exc
        yield


def attach_layers(ws, source, rows):
    """Attach a separately decoded front layer. Require exact RGBA hashes including blanks."""
    from PIL import Image
    ws, source = local(ws), local(source)
    check(separate(ws, source), "解码来源须独立于工坊")
    rec = obj(ws / MARKER)
    check(obj(ws / "run/legacy-ready.json")["fingerprint"] == rec["fingerprint"],
          "未完成本体迁移")
    output = within(ws, ws / BASE / "output" / part(rec["id"]))
    check([v[0] for v in rows] == list(range(rec["expected"])), "前景帧号不完整")
    layer = []
    for i, body, front, pixels in rows:
        name = f"{i:04}.png"
        src = within(source, source / name)
        for file, expected in ((within(ws, output / "native_frames" / name), body), (src, front)):
            check(file.stat().st_size <= IMAGE_LIMIT, f"画稿过大 {name}")
            with Image.open(file) as img:
                check(img.size == (500, 500) and img.format == "PNG" and "A" in img.getbands()
                      and hashlib.sha256(img.convert("RGBA").tobytes()).hexdigest() == expected,
                      f"画稿与成品不一致 {file}")
                if file == src:
                    check(250000 - img.getchannel("A").histogram()[0] == pixels, f"前景覆盖不一致 {name}")
        layer.append((src, digest(src)))
    for file, sha in layer:
        store(within(ws, output / "front_frames" / file.name), file, sha)
    proof = data_bytes(dict(project=rec["id"], fields=["id","body_rgba","front_rgba","visible"], rows=rows))
    store(ws / "run/legacy-layers.json", proof, hashlib.sha256(proof).hexdigest())


def execute(args):
    client = Client(args)
    plan, record, slots, done, resume = build_plan(args, client)
    if not args.apply:
        return dict(action="preview", **record, unchanged=done, resumable=resume and not done)
    ws = Path(record["path"])
    if not resume:
        ws.mkdir(parents=True)
    with single_writer(ws):
        done = done or local(ws / "run/legacy-ready.json").is_file()
        result = apply_plan(plan, record, slots, done, resume, client)
        if getattr(args, "layers", None):
            proof = obj(args.layers)
            check(proof["project"] == record["id"] and not record["runtime"],
                  "图层清单须对应当前逐帧项目")
            attach_layers(ws, bundle_path(proof["front_dir"]), proof["rows"])
            result["front_frames"] = len(proof["rows"])
        return result


def parser():
    ap = argparse.ArgumentParser(description="把本体旧工程复制到新的布丁酱工坊项目，默认只预览。")
    ap.add_argument("source", type=Path, help="旧根目录、design/编号、patch.json 或 工作区/角色")
    ap.add_argument("--source-id", help="从根目录迁移时的旧编号或角色名")
    ap.add_argument("--id", help="新工坊编号，不指定则按旧工程位置和编号生成")
    ap.add_argument("--job", help="可选职业，用本机知识库核实")
    ap.add_argument("--name", help="新项目显示名称")
    ap.add_argument("--workspace-dir", type=Path, help="新工程绝对路径，默认为工坊根目录下的编号")
    ap.add_argument("--game-dir", type=Path, help="可选游戏客户端目录")
    ap.add_argument("--exe", help="pudding 命令行程序绝对路径")
    ap.add_argument("--layers", type=Path, help="逐帧模式下独立前景目录及本体/前景 RGBA 校验单")
    ap.add_argument("--bundle", type=Path, help="本机复核过的分散素材清单 JSON")
    ap.add_argument("--portable", action="store_true", help="只用项目内逐帧模式，不写外部工艺角色目录")
    ap.add_argument("--apply", action="store_true", help="执行已校验的复制、建项和回读，不签收")
    return ap


def main():
    for output in (sys.stdout, sys.stderr):
        if hasattr(output, "reconfigure"):
            output.reconfigure(encoding="utf-8")
    try:
        result = execute(parser().parse_args())
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ImportError, subprocess.SubprocessError) as exc:
        print(json.dumps({"error": str(exc), "approved": False}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
