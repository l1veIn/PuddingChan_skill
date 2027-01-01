#!/usr/bin/env python3
"""在已有 Skill 目录中校验或追加布丁酱本机工艺。"""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import unicodedata

LIMIT = 64 * 1024
TYPES = "character weapon piece aura awakening buff skill_fx voice sfx ui_room damage_font abyss_drop font generic_img".split()
SERVICES = "local assistant pudding_image pudding_video external".split()
TEXT = {"title": 48, "author": 48, "version": 24, "summary": 240, "requirements": 160}
FIELDS = set(TEXT) | {"id", "patch_types", "services", "skills"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def valid_id(name, partner=False):
    return (isinstance(name, str) and re.fullmatch("[a-z][a-z0-9-]{0,63}", name)
            and name != "free" and (partner or name not in ("puddingchan", "puddingchan-craft")))


def regular(path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    require(kind(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 0x400,
            f"需要普通{'目录' if directory else '文件'}，不支持链接或重解析点 {path}")


def read(path, maximum=LIMIT):
    regular(path)
    with path.open("rb") as f:
        data = f.read(maximum + 1)
    require(len(data) <= maximum, f"{path.name} 超过 {maximum // 1024} KiB")
    return data


def check_entry(folder):
    regular(folder, directory=True)
    name = Path(os.path.abspath(folder)).name
    require(valid_id(name), "Skill 文件夹名须小写字母开头，限 64 个小写字母、数字和连字符，避开内置名称")
    lines = read(folder / "SKILL.md", 512 * 1024).decode("utf-8-sig").split("\n")
    require(lines[0].rstrip("\r") == "---", "SKILL.md 缺少文件头")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    require(end is not None, "SKILL.md 文件头未闭合")
    names = [s[5:].strip() for s in lines[1:end] if s.startswith("name:")]
    require(names == [name] and any(s.startswith("name:") for s in lines[1:33]),
            f"请在 SKILL.md 文件头前 32 行单独填写 name: {name}")
    return name


def unique_keys(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "工艺 JSON 有重复字段")
    return obj


def load(data):
    obj = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_keys)
    require(isinstance(obj, dict), "工艺声明应为 JSON 对象")
    if "crafts" not in obj:
        return [obj]  # 兼容旧版单卡
    require(set(obj) == {"schema", "crafts"} and type(obj["schema"]) is int
            and obj["schema"] == 1 and isinstance(obj["crafts"], list), "请使用 schema 1 和 crafts 数组")
    return obj["crafts"]


def check(cards, entry):
    require(1 <= len(cards) <= 32, "每份声明可登记 1 至 32 套工艺")
    ids = set()
    for i, card in enumerate(cards, 1):
        require(isinstance(card, dict) and not set(card) - FIELDS, f"第 {i} 项格式或字段不正确")
        key = card.get("id")
        require(valid_id(key), f"第 {i} 项工艺编号无效或与内置名称冲突")
        require(key not in ids, f"工艺编号重复 {key}")
        ids.add(key)
        for field, limit in TEXT.items():
            value = card.get(field, "")
            if field == "requirements" and value == "":
                continue
            require(isinstance(value, str) and value.strip() and len(value) <= limit
                    and all(unicodedata.category(c) not in ("Cc", "Cs") for c in value),
                    f"{key} 的 {field} 需要 1 至 {limit} 个可显示字符")
        types, services, skills = card.get("patch_types"), card.get("services"), card.get("skills", [])
        require(isinstance(types, list) and 1 <= len(types) <= 24 and all(t in TYPES for t in types),
                f"{key} 的 patch_types 无效")
        require(isinstance(services, list) and len(services) <= 8 and all(s in SERVICES for s in services),
                f"{key} 的 services 无效")
        require(isinstance(skills, list) and len(skills) <= 16 and all(valid_id(s, True) for s in skills)
                and entry not in skills and len(set(skills)) == len(skills),
                f"{key} 仅列其他协作 Skill，名称须有效且不重复，最多 16 个")


def append(path, entry, card):
    lock = path.with_suffix(".lock")
    with lock.open("xb"):
        pass
    try:
        old = read(path) if os.path.lexists(path) else None
        cards = [] if old is None else load(old)
        if old is not None:
            check(cards, entry)
        cards.append(card)
        check(cards, entry)
        obj = {"schema": 1, "crafts": cards}
        data = (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()
        if len(data) > LIMIT:
            data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
        require(len(data) <= LIMIT, "追加后超过 64 KiB")
        # 同目录内完成写入后才替换，外部编辑冲突时保留原稿。
        temp = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
        try:
            with temp:
                temp.write(data)
            current = read(path) if os.path.lexists(path) else None
            require(current == old, "工艺声明已被其他程序更改，请重新核对")
            os.replace(temp.name, path)
        finally:
            Path(temp.name).unlink(missing_ok=True)
    finally:
        lock.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    verify = commands.add_parser("check", help="只读校验已有工艺声明")
    sub = commands.add_parser("add", help="登记新工艺，保留已有工艺")
    for command in (verify, sub):
        command.add_argument("folder", type=Path, help="含 SKILL.md 的目录")
    for field in ("id", *TEXT):
        sub.add_argument("--" + field, required=field != "requirements", default="")
    sub.add_argument("--type", dest="patch_types", choices=TYPES, action="append", required=True)
    sub.add_argument("--service", dest="services", choices=SERVICES, action="append", default=[])
    sub.add_argument("--skill", dest="skills", action="append", default=[])
    args = parser.parse_args()
    path = args.folder / "pudding-craft.json"
    try:
        entry = check_entry(args.folder)
        if args.command == "add":
            card = {k: v for k, v in vars(args).items() if k in FIELDS and (v or k not in ("skills", "requirements"))}
            append(path, entry, card)
        cards = load(read(path))
        check(cards, entry)
    except (ValueError, OSError, RecursionError) as err:
        parser.error(str(err))
    print(f"{entry} · 已校验 {len(cards)} 套工艺 · " + "、".join(c["id"] for c in cards))


if __name__ == "__main__":
    main()
