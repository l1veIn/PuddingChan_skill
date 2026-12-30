#!/usr/bin/env python3
"""Local, optional pre-encoder for studio_voice_build. Requires Python 3.10+ and FFmpeg with libvorbis."""
import argparse
import array
import functools
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys

# Direct invocation adds scripts/ to sys.path. Our historical queue.py must
# not shadow the standard library module imported by ThreadPoolExecutor.
if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    sys.path[:] = [p for p in sys.path if Path(p).resolve() != here]
import concurrent.futures as futures


def digest(b):
    return hashlib.sha256(b).hexdigest()


def within(root, name):
    if not name or Path(name).is_absolute() or ".." in Path(name).parts:
        raise ValueError("需要工作区内相对路径")
    p = (root / name).resolve()
    if not p.is_relative_to(root):
        raise ValueError("文件路径越出项目")
    return p


def ffmpeg(data, *args):
    process = subprocess.run([FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error",
                              "-protocol_whitelist", "pipe", *map(str, args), "pipe:1"],
                             input=data, capture_output=True, timeout=90)
    if process.returncode or not process.stdout or process.stderr:
        raise ValueError(process.stderr.decode("utf8", "replace")[:400] or "FFmpeg 无输出")
    return process.stdout


def pcm(data, rate, channels, fmt="ogg"):
    raw = ffmpeg(data, "-f", fmt, "-i", "pipe:0", "-map", "0:a:0", "-ac", channels, "-ar", rate,
                 "-t", 120, "-f", "f32le")
    out = array.array("f")
    out.frombytes(raw)
    if sys.byteorder != "little":
        out.byteswap()
    if len(out) < 16 or len(out) >= rate * channels * 120 or not all(map(math.isfinite, out)):
        raise ValueError("录音无效或时长超限")
    return out


def db(value):
    return 20 * math.log10(max(value, 1e-8))


def rms(samples):
    return db(math.sqrt(math.fsum(x*x for x in samples) / len(samples)))


def peak(samples):
    return max(abs(min(samples)), abs(max(samples)))


def timing(samples, channels):
    threshold = peak(samples)*0.023
    if threshold < 2.3e-6:
        raise ValueError("原声或素材近乎无声，先核对并记录保留理由")
    left = next(i for i,x in enumerate(samples) if abs(x) > threshold) // channels
    tail = next(i for i,x in enumerate(reversed(samples)) if abs(x) > threshold) // channels
    return left, len(samples)//channels-tail


@functools.lru_cache(maxsize=128)
def decode_source(file, rate):
    fmt = {".mp3":"mp3", ".ogg":"ogg", ".wav":"wav", ".flac":"flac"}[file.suffix.lower()]
    if file.stat().st_size > 32*1024*1024:
        raise ValueError("单句素材不能超过 32 MB")
    raw = file.read_bytes()
    return digest(raw), pcm(raw, rate, 1, fmt)


def process(entry):
    row = targets[entry["path"]]
    rate, channels = row["rate"], row["channels"]
    if entry.get("speaker_status") not in ("confirmed", "uncertain"):
        raise ValueError("需要先筛除错标声源，再填写 confirmed 或 uncertain")
    source = within(project, entry["source"])
    source_sha, line = decode_source(source, rate)
    if entry.get("source_sha256", source_sha) != source_sha:
        raise ValueError("原素材已变更")
    if "samples" in entry:
        if entry.get("source_rate") != rate or entry.get("source_sha256") != source_sha:
            raise ValueError("剪裁前按目标采样率解码，再核对 source_sha256 与 source_rate")
    first, last = entry.get("samples", [0,len(line)])
    if not (isinstance(first,int) and isinstance(last,int) and 0 <= first < last <= len(line)
            and last-first >= rate*0.04):
        raise ValueError("采样区间无效")
    line = line[first:last]
    with pack.open("rb") as fh:
        fh.seek(row["offset"])
        orig = fh.read(row["bytes"])
    if digest(orig) != row["original_sha256"]:
        raise ValueError("原包与工坊目录不一致，请重新勘测")
    ref = pcm(orig, rate, channels)
    onset, end = timing(ref, channels)
    a,b = timing(line, 1)
    delay = min(max(0, int(row["samples"])-len(line)-int(.02*rate)), max(0, onset-a))
    if "delay" in entry:
        delay = round(float(entry["delay"]) * rate)
    if delay < 0 or len(line)+delay > row["samples"]+.299*rate:
        raise ValueError("素材超过原动作窗口，请换短句")
    levels = [rms(ref[onset*channels+i:end*channels:channels]) for i in range(channels)]
    target = max(-26.0, min(max(levels), -13.0))
    gain = target - rms(line[a:b])
    duration = len(line)/rate
    fade = min(0.022, duration*0.08)
    fx = ["highpass=f=60", "afade=t=in:st=0:d=0.004", f"afade=t=out:st={duration-fade:.6f}:d={fade:.6f}",
          f"volume={gain:.3f}dB", "alimiter=limit=0.80:attack=3:release=45:level=false:latency=true"]
    if channels==2:
        gl,gr = [10**((x-max(levels))/20) for x in levels]
        fx.append(f"pan=stereo|c0={gl:.8f}*c0|c1={gr:.8f}*c0")
    if delay:
        fx.append(f"adelay={delay}S:all=1")
    attenuation = 0.0
    for _ in range(4):
        settings = ",".join(fx+[f"volume={attenuation:.3f}dB"])
        data = ffmpeg(line.tobytes(), "-f","f32le","-ar",rate,"-ac",1,"-i","pipe:0","-af",settings,
                      "-c:a","libvorbis","-q:a","5","-f","ogg")
        decoded = pcm(data, rate, channels)
        peak_db = db(peak(decoded))
        if peak_db <= -1.02:
            break
        attenuation += -1.35-peak_db
    if not -53 < peak_db <= -1.0 or len(decoded)/channels > row["samples"]+.301*rate:
        raise ValueError("回读峰值或时长超出范围")
    if channels == 2:
        delta = rms(decoded[0::2])-rms(decoded[1::2])-levels[0]+levels[1]
        if abs(delta) > 1.35:
            raise ValueError("左右电平关系偏差过大")
    actual,stop = timing(decoded, channels)
    dst = output / f"{digest(entry['path'].encode())[:20]}.ogg"
    dst.write_bytes(data)
    return {**entry, "file":dst.relative_to(project).as_posix(), "sha256":digest(data),
            "original_sha256":row["original_sha256"], "source_sha256":source_sha, "samples":[first,last],
            "source_rate":rate, "rate":rate, "channels":channels, "delay":round(delay/rate,6),
            "target_db":round(target,2), "peak_db":round(peak_db,3), "onset":round(actual/rate,4),
            "active_end":round(stop/rate,4), "original_onset":round(onset/rate,4),
            "decoded_seconds":round(len(decoded)/(rate*channels),4)}


def main():
    global FFMPEG, project, pack, output, targets
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--plan", default="stages/06_voice/selection.json")
    parser.add_argument("--out", default="stages/06_voice/prepared")
    parser.add_argument("--workers", type=int, default=3, choices=range(1,9))
    args = parser.parse_args()
    FFMPEG = shutil.which("ffmpeg")
    if not FFMPEG:
        raise SystemExit("未找到 FFmpeg，已有 Ogg 可直接走 studio_voice_build")
    project = args.workspace.resolve(strict=True)
    if not (project/"project.json").is_file():
        raise ValueError("请提供布丁酱工坊项目目录")
    catalog = json.loads(within(project,"context/voice_catalog.json").read_text("utf-8-sig"))
    job = json.loads(within(project,"context/job_slice.json").read_text("utf-8-sig"))
    client = Path(job["client_root"]).resolve(strict=True)
    if project.is_relative_to(client) or any((p/"ImagePacks2").is_dir() for p in project.parents):
        raise ValueError("禁止在客户端内运行")
    pack = within(client/"SoundPacks",catalog["pack"])
    targets = {x["path"]:x for x in catalog["items"]}
    plan = json.loads(within(project,args.plan).read_text("utf-8-sig"))
    lines = plan["lines"]
    if not lines or len(set(x["path"] for x in lines))!=len(lines):
        raise ValueError("需要非空、不重叠的选句表")
    if any(x["path"] not in targets or not x["label"].strip() for x in lines):
        raise ValueError("目标未列入本职业语音目录，或缺少试听标题")
    output = within(project,args.out)
    output.mkdir(parents=True, exist_ok=False)
    result = {}
    issues = []
    with futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = {pool.submit(process,x):x for x in lines}
        for i, future in enumerate(futures.as_completed(pending),1):
            name = pending[future]["path"]
            try:
                result[name] = future.result()
            except Exception as e:
                issues.append({"path":name,"issue":str(e)})
            if i%25 == 0:
                print(f"{i}/{len(lines)} · {len(issues)} 项待核对",file=sys.stderr,flush=True)
    data = {"xml_sha256":catalog["xml_sha256"],"sample":plan.get("sample",True),
            "preserved":plan.get("preserved",{}),"lines":[result[x["path"]] for x in lines if x["path"] in result]}
    if issues:
        data["sample"] = True
        retry = {"sample":True, "lines":[x for x in lines if x["path"] not in result]}
        for name, obj in (("errors", issues), ("partial_recipe", data), ("retry_plan", retry)):
            (output/(name+".json")).write_text(json.dumps(obj,ensure_ascii=False,indent=2),"utf8")
        raise SystemExit(f"{len(issues)} 项需核查，已保留 {len(result)} 项。详见 {output/'errors.json'}")
    (output/"recipe.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),"utf8")
    print(json.dumps({"entries":len(lines),"recipe":(output/"recipe.json").relative_to(project).as_posix()}))


if __name__ == "__main__":
    main()
