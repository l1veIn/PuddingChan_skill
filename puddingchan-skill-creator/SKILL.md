---
name: puddingchan-skill-creator
description: 帮工艺作者把已有制作 Skill 接入布丁酱本机工艺商店。适合登记新工艺、给同一个 Skill 增加工艺、声明协作 Skill 和检查 pudding-craft.json。
---

# 布丁酱工艺开发

先读作者目标目录的 `SKILL.md` 和已有工艺，确认适用品类、输入、产出及依赖。保留作者的做法。纯本地绘制、LoRA、逐帧处理和单独调用布丁云都可以，视频、云和官方步骤均可选。

1. **写做法**　入口 Skill 说明如何按工艺编号选择方法、怎样核对产物、把哪些对照和成品交给平台。由 `puddingchan` 管理项目、计划、大屏事件和投稿。
2. **登记**　目录名与入口的 `name` 一致。每套工艺有独立编号，使用本 Skill 目录下的 [登记脚本](scripts/craft.py)。同目录再次 `add` 会追加工艺，旧单卡自动保留。修改已有卡时沿用编号，更新内容和版本后跑 `check`。
3. **回读**　若该目录已安装到助手，在 `studio_crafts` 用 `action=list` 和 `patch_type` 找到它，再把条目的 `id` 作为 `craft_id` 调 `action=read`。区分文件校验通过与商店已发现。

```sh
python scripts/craft.py add ./sprite-lab --id local-ink --title "本机描线" --author "示例作者" --version 1.0 --summary "根据草稿生成透明动作帧" --type character --service local --requirements "本机已有描线模型"
python scripts/craft.py check ./sprite-lab
```

`--type`、`--service`、`--skill` 可重复。服务按实际填写 `local`、`assistant`、`pudding_image`、`pudding_video` 或 `external`。协作 Skill 只填额外需要的名称。声明只供发现，上传和用点仍按用户委托。
