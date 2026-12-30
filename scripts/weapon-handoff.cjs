#!/usr/bin/env node
"use strict";

// Offline preflight. Never invent a target, approve a project, or submit a file.
const fs = require("node:fs");
const path = require("node:path");
const {createHash} = require("node:crypto");
function check(value, message) { if (!value) throw new Error(message); }

function inspect(workspace) {
  check(workspace,"请提供武器工坊目录");
  const root = fs.realpathSync(workspace);
  function local(name) {
    check(typeof name === "string" && name.length < 300, "清单路径异常");
    let p = root;
    for (const part of name.split("/")) {
      check(part && !/[\\:*?"<>|\x00-\x1f]/.test(part) && !/[ .]$/.test(part), "需使用项目内相对路径");
      p = path.join(p,part);
      check(!fs.lstatSync(p).isSymbolicLink(), "项目材料不接受重定向");
    }
    check(fs.statSync(p).isFile(), "交付材料需要是文件");
    return p;
  }
  const read = f => JSON.parse(fs.readFileSync(local(f),"utf8").replace(/^\uFEFF/,""));
  const meta = read("project.json");
  check(meta.patch_types.includes("weapon"),"项目未声明武器");
  const state = read("run/state.json");
  for (const id of ["01_survey","04_qc","05_skills_fx","07_deliver"]) {
    check(state.stages.find(s=>s.id===id)?.status==="done",id+" 尚未完成，请先复查该阶段证据与事件");
  }
  check(state.phase==="completed" && state.checkpoint?.status!=="open","仍有工序或审核在等待");
  const m = read("deliverables/submission.json");
  check(m.schema===1 && m.project===meta.id && m.patch_type==="weapon","检查 schema、project 和 patch_type");
  check(m.approved===true,"请先逐项验收当前版本，清单尚未签收");
  check(Array.isArray(m.files) && m.files.length && m.files.length<=4096,"交付清单缺失或过长");
  const labels = new Set(), targets=new Set();
  let bytes=0;
  for (const f of m.files) {
    const p=f.path, lower=p.toLowerCase();
    check(!labels.has(lower),"重复文件 "+p);
    labels.add(lower);
    if (!["poster.png","preview.webp","weapon.npk"].includes(p)) {
      check(/^weapons?\/.+\.img$/.test(p),"不能混入本体或其他附件 "+p);
      const t=f.target?.toLowerCase();
      check(t && /^sprite\/character\/[a-z0-9_]+\/[a-z0-9_]*equipment\/weapon\/[a-z0-9_/-]+\.img$/.test(t)
        && !t.includes("//") && !targets.has(t),"武器目标路径缺失、无效或重复 "+p);
      targets.add(t);
    }
    const file=local("deliverables/"+p);
    const size=fs.statSync(file).size;
    bytes+=size;
    check(size>0 && size<=200*1024*1024 && bytes<=768*1024*1024, "文件为空或超限 "+p);
    const actual=createHash("sha256").update(fs.readFileSync(file)).digest("hex");
    check(f.sha256?.toLowerCase()===actual,"内容已变更，请重新回读并签收 "+p);
  }
  check(labels.has("weapon.npk") !== (targets.size>0),"武器散件与合包须二选一");
  return {project:meta.id,job:meta.job,files:m.files.length,bytes,layers:targets.size,
    input:targets.size?"img":"npk",preview:labels.has("preview.webp")?"custom":"generated",
    status:"本机清单与文件一致，仍需在投稿页确认预览和上传范围"};
}
if (require.main===module) {
  try { console.log(JSON.stringify(inspect(process.argv[2]),null,2)); }
  catch(e) { console.error(e.message);process.exitCode=1; }
}
module.exports={inspect};
