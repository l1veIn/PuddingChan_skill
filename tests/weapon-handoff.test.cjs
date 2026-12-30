const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const {createHash} = require("node:crypto");
const {inspect} = require("../scripts/weapon-handoff.cjs");

test("weapon handoff checks actual outcomes without approving or uploading", t => {
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),"weapon-handoff-"));
  t.after(()=>fs.rmSync(dir,{recursive:true,force:true}));
  const write=(file,data)=>{
    const p=path.join(dir,file);
    fs.mkdirSync(path.dirname(p),{recursive:true});
    fs.writeFileSync(p,typeof data==="string"?data:JSON.stringify(data));
  };
  write("project.json",{id:"fixture",patch_types:["weapon"]});
  const stages=["01_survey","04_qc","05_skills_fx","07_deliver"].map(id=>({id,status:"done"}));
  const state={phase:"completed",stages,checkpoint:{status:"approved"}};
  const sha256=createHash("sha256").update("draft").digest("hex");
  const file={path:"weapons/layer.img",target:"sprite/character/sample/equipment/weapon/sample/layer.img",sha256};
  const manifest={schema:1,project:"fixture",approved:true,patch_type:"weapon",files:[file]};
  const save=()=>{
    write("run/state.json",state);
    write("deliverables/submission.json",manifest);
  };
  write("deliverables/"+file.path,"draft");
  save();
  assert.equal(inspect(dir).layers,1);
  stages[1].status="pending"; save(); assert.throws(()=>inspect(dir),/04_qc/);
  stages[1].status="done"; manifest.approved=false;save();assert.throws(()=>inspect(dir),/签收/);
  manifest.approved=true;save();
  write("deliverables/"+file.path,"changed");assert.throws(()=>inspect(dir),/变更/);
  write("deliverables/"+file.path,"draft");
  write("deliverables/weapon.npk","draft");
  manifest.files.push({path:"weapon.npk",sha256});save(); assert.throws(()=>inspect(dir),/二选一/);
  manifest.files.shift();save();assert.equal(inspect(dir).input,"npk");
});
