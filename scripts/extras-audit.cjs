#!/usr/bin/env node
"use strict";

// Read-only adjunct to the pudding CLI. Never downloads, installs or edits files.
// A successful exit validates the requested references, not the contents of an NPK.
const fs = require("node:fs");
const path = require("node:path");
const {createHash} = require("node:crypto");
const {spawnSync} = require("node:child_process");

function check(ok, message) {
  if (!ok) throw new Error(message);
}
function array(value, name) {
  check(Array.isArray(value), name + " 必须为数组");
  return value;
}
function string(value, name) {
  check(typeof value === "string" && value.trim().length > 0, "缺少 " + name);
  return value.trim();
}
function safeRelative(value, ext) {
  const rel = string(value, "相对路径").replace(/\\/g, "/");
  check(!/[:\x00-\x1f]/.test(rel) && !rel.split("/").some(p => !p || p === "." || p === ".."),
    "路径必须为明确的相对路径：" + rel);
  if (ext) check(rel.toLowerCase().endsWith(ext), "扩展名不符：" + rel);
  return rel;
}
function call(method, params) {
  const cli = path.join(__dirname, "..", "bin", "pudding.cjs");
  const p = spawnSync(process.execPath, [cli, "call", method], {
    shell: false, windowsHide: true, encoding: "utf8", input: JSON.stringify(params),
    timeout: 180_000, maxBuffer: 32 * 1024 * 1024,
  });
  if (p.error || p.status !== 0) throw new Error(method + " 调用失败，检查同版 EXE、客户端和参数");
  const value = JSON.parse(p.stdout.replace(/^\uFEFF/, ""));
  check(value && !value.error && value.ok !== false, method + " 返回错误");
  return value;
}

function inspect(job, file, warnings) {
  const skill = safeRelative(file, ".rep");
  const keyword = path.posix.basename(skill).slice(0, -4);
  const list = call("dnf_replay_list", {job, keyword, limit:200});
  const entry = list.entries.find(r => r.rel_path === skill);
  check(entry && !entry.placeholder && entry.size_bytes > 1, "未找到本职业的有效录像：" + skill);
  const limit=200, pages = [];
  const counts = {body_runs:"body_runs_total",body_gaps:"body_gaps_total",skill_fx_imgs:"skill_fx_total",
    sound_events:"sound_events_total",unique_ogg_paths:"unique_ogg_count"};
  let needed = 1;
  for (let offset=0; offset<needed; offset+=limit) {
    const page = call("dnf_replay_inspect", {job, skill, offset, limit});
    check(page.offset===offset && page.rep_path===skill && /^[a-f0-9]{64}$/i.test(page.sha256),
      "路径、录像摘要或分页不匹配，请确认 EXE 版本：" + skill);
    const head = pages[0] || page;
    check(page.sha256===head.sha256, "翻页时录像已变化：" + skill);
    for (const [key,total] of Object.entries(counts)) {
      check(Number.isSafeInteger(page[total]) && page[total]>=0 && page[total]===head[total],
        "无效条目数：" + total);
      check(array(page[key], key).length===Math.min(limit, Math.max(0, page[total]-offset)),
        "分页返回数量不完整：" + key);
    }
    needed = Math.max(...Object.values(counts).map(name => head[name]));
    pages.push(page);
  }
  const first = pages[0];
  if (first.coord_mismatches) warnings.push(skill + " 有 " + first.coord_mismatches + " 处坐标偏差");
  if (first.body_gaps_total) warnings.push(skill + " 有本体未出现的时段，请核实变身或隐藏层");
  return {
    path:skill, variant:entry.variant, sha256:first.sha256, ms:first.duration_ms,
    scenes:first.scene_count, pages:pages.length, body_runs:first.body_runs_total,
    gaps:pages.flatMap(p=>p.body_gaps), sounds:first.sound_events_total, unique_ogg:first.unique_ogg_count,
    effects:pages.flatMap(p=>p.skill_fx_imgs),
  };
}

const index = new Map();
function resolveImg(filename) {
  const key = filename.toLowerCase();
  const parent = path.posix.dirname(key) + "/";
  if (!index.has(parent)) index.set(parent, call("dnf_search_assets", {keyword:parent, limit:100}).matches);
  const exact = m => m.img_path.toLowerCase()===key;
  let found = index.get(parent).filter(exact);
  if (!found.length || index.get(parent).length>=100)
    found = call("dnf_search_assets", {keyword:key, limit:100}).matches.filter(exact);
  check(found.length===1,"未找到唯一的官方 IMG 映射：" + filename);
  return found[0];
}

async function verifyFile(root, file) {
  const rel = safeRelative(file.path);
  const location = fs.realpathSync(path.resolve(root, rel));
  const sub = path.relative(root,location);
  check(sub && !path.isAbsolute(sub) && sub.split(path.sep)[0]!==".." && fs.statSync(location).isFile(),
    "附件必须在清单所在目录内：" + rel);
  check(/^[0-9a-f]{64}$/i.test(file.sha256), "缺少 SHA-256：" + rel);
  const hash = createHash("sha256");
  for await (const block of fs.createReadStream(location)) hash.update(block);
  check(hash.digest("hex")===file.sha256.toLowerCase(),"文件摘要不符：" + rel);
  return {path:rel, bytes:fs.statSync(location).size, sha256:file.sha256};
}

async function main() {
  if (process.argv[2]==="--help") {
    console.log("node scripts/extras-audit.cjs <plan.json>  |  只读核对。清单格式见 references/extras.md。");
    return;
  }
  check(process.argv.length===3, "请传入一份 UTF-8 JSON 清单。");
  const filename = fs.realpathSync(process.argv[2]);
  const plan = JSON.parse(fs.readFileSync(filename, "utf8").replace(/^\uFEFF/, ""));
  const job = string(plan.job,"job");
  const jobs = call("dnf_list_jobs", {probe_live_frames:true}).jobs;
  const matches = jobs.filter(j=>j.job_id===job || j.display_name===job || j.aliases.includes(job));
  check(matches.length===1, "职业缺失或别名冲突，请改用实时结果中的 job_id。");
  const spec = matches[0], warnings = [];
  const recordings = array(plan.replays ?? [], "replays").map(p=>inspect(spec.job_id,p,warnings));
  const images = [], seen = new Set();
  for (const target of array(plan.images ?? [],"images")) {
    const name = safeRelative(target.path,".img");
    const kind = target.kind;
    check(["fx","cutin","awakebody","weapon"].includes(kind),"未知图层类型：" + kind);
    const aliases = array(target.aliases ?? [],"aliases").map(a=>safeRelative(a,".img"));
    for(const p of [name,...aliases]) {
      check(!seen.has(p.toLowerCase()),"IMG 路径重复：" + p);
      seen.add(p.toLowerCase());
    }
    const refs = recordings.flatMap(r=>r.effects.filter(m=>m.img_path.toLowerCase()===name.toLowerCase())
      .map(m=>({rep:r.path, ...m})));
    if (kind==="fx" || kind==="awakebody") {
      check(refs.length>0,"本次录像没有调用该图层：" + name);
      check(refs.every(r=>r.owned_by_job && r.layer==="skill_fx"),
        "未通过职业前缀与技能图层核对，需独立复核：" + name);
    }
    images.push({kind,source:resolveImg(name),aliases:aliases.map(resolveImg),recordings:refs});
  }
  let buff = null;
  if (plan.buff) {
    const rel = safeRelative(plan.buff,".bk2");
    const rows = call("dnf_buff_list", {keyword:path.posix.basename(rel)}).entries;
    const matched = rows.filter(v=>v.rel_path===rel);
    check(matched.length===1 && /\/Cutscene_buf(?:_add)?\//i.test(rel),
      "未找到完全相同的 Buff 路径，检查拼写及实际转职，勿混用 rage：" + rel);
    buff=matched[0];
    warnings.push("Buff 文件存在，须另核对转职归属、编码和透明度");
  }
  check(recordings.length || images.length || buff, "至少指定一条录像、IMG 或 Buff。");
  const files=[];
  for (const file of array(plan.files ?? [],"files")) files.push(await verifyFile(path.dirname(filename),file));
  if (!files.length) warnings.push("未提供成品文件摘要");
  console.log(JSON.stringify({
    references_checked:true, game_verified:false, job:spec.job_id,
    shared:spec.shared_skeleton_with, recordings, images, buff, files, warnings,
    not_checked:["IMG 跨技能共用与别名像素","NPK 内部帧表与像素回读","Buff 解码和转职归属","视觉复审与实机"],
  },null,2));
}
main().catch(error=>{console.error(error.message);process.exitCode=1;});
