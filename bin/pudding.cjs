#!/usr/bin/env node
"use strict";
const {spawnSync}=require("node:child_process");
const fs=require("node:fs");
const path=require("node:path");
function run(bin,args) {
  const result=spawnSync(bin,args,{shell:false,stdio:"inherit",windowsHide:true});
  if(result.error)console.error("无法启动布丁酱引擎",result.error.code);
  process.exit(result.status??1);
}
const args=process.argv.slice(2);
if(args[0]==="--bootstrap"){
  run("powershell.exe",["-NoProfile","-NonInteractive","-File",path.join(__dirname,"..","scripts","bootstrap.ps1"),...args.slice(1)]);
}
const configured=process.env.PUDDING_BIN;
const candidates=configured?[configured]:[
  ...(process.env.LOCALAPPDATA?[path.join(process.env.LOCALAPPDATA,"PuddingChan","bin","pudding.exe")]:[]),
  path.join(__dirname,"..","pudding.exe"),
  ...(process.env.PATH||"").split(path.delimiter).filter(x=>path.isAbsolute(x)).map(x=>path.join(x,"pudding.exe"))
];
for(const bin of candidates){
  if(path.isAbsolute(bin)&&path.extname(bin).toLowerCase()===".exe"&&fs.statSync(bin,{throwIfNoEntry:false})?.isFile())run(bin,args);
}
console.error("未找到同版 pudding.exe。请从布丁酱创作工坊部署，或将 PUDDING_BIN 指向已核验的发行件。");
process.exit(2);
