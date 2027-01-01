---
name: puddingchan
description: 在布丁酱工坊制作、修改、预览与验收 DNF 补丁，按品类查询本机资源。适用于角色、时装散件、光环、武器、技能特效、觉醒、Buff、语音、技能音效、UI、加载画面、伤害数字、文字字体检查、深渊闪光，以及宠物、召唤物、特殊变身和待机舞蹈等通用图像。亦适用于旧 NPK 拆分、旧 dnfmodel 工程续作和独立作品投稿。
---

# 布丁酱制作工坊

玩家说想法、给素材、看成品。你用 MCP 或同版 CLI 制作、看图纠错并交付，在对话里沟通，工坊自动记录，关着桌面端也能完成。

## 开工

1. 用 `pudding_doctor` 检查连接，`studio_list_projects` 查重。CLI 用 `pudding call 工具名` 读 UTF-8 JSON。按需[准备环境](references/hosts.md#本地制作环境)或[排查](references/troubleshooting.md)。
2. 对照[本机原版](references/dnf-semantics.md)和[知识库](references/knowledge.md)核实职业、路径与共享范围。只问会改变成品的缺项。
3. 新建用 `studio_init_project` 传 id、name、job、patch_types，按需加 subclass、skills、reference_image、workflow_id。续作在原项目用 `studio_get_status` 和 `studio_decision triage` 查进度、在途任务和可用素材。dnfmodel [旧工程](references/import-legacy.md)只读导入副本。
4. 遵循项目[流程](references/workflows.md)与[模板](workflows.json)。用 `studio_step_event` 补充关键对照和外部完成的步骤，附实际文件。

## 与玩家配合

- 先估时间和点数。本地制作直接做。玩家同意布丁云上传与扣点后，按[云端用点](references/hosts.md#云端用点)复用委托，按现价连续生成和返修。只在玩家指定时设置花费上限。
- 默认在[对话里选定妆](references/hosts.md#等待玩家决定)，给编号图，用 `studio_decision answer` 记录选择。委托代选时自行选定并给理由。技术复核由你看图、修正，用 `studio_checkpoint` 记录实测结果。
- 玩家要求发布前亲看时，做好成品再等反馈。明确委托自动投稿就直接送审。玩家说已标注时，用 `studio_frame_notes` 读取原项目，按动作和帧修正。

## 选类型

按想改的效果只读对应指南。独立项目选一项 `patch_types`，组合委托分件制作，投稿时用合集关联。

| 想改什么 | 工坊类型 | 首次查证与制作指南 |
| --- | --- | --- |
| 整个角色、前景 | `character` | [本体制作](references/craft-sop.md)，另读下方角色工序 |
| 武器 | `weapon` | [款式、分层与握点](references/weapon-submission.md) |
| 单件时装、光环 | `piece`、`aura` | [部位、前后层与外观对照](references/independent.md#时装散件和光环) |
| 觉醒插画、特写、觉醒变身 | `awakening` | [按真实图层制作](references/extras.md)，旧宿主见[封装范围](references/delivery.md#独立演出交付) |
| 加 Buff 的视频 | `buff` | [按转职核对 BK2](references/extras.md#独立-buff-动画)，纯视频不需要 IMG |
| 技能染色、光效 | `skill_fx` | [实际回放和完整帧表](references/extras.md)，投稿用 `fx` |
| 人声、技能音效 | `voice`、`sfx` | [标签、分支与试听](references/voice.md)，纯音效仅本地 |
| 界面、房间、登录或加载图 | `ui_room` | [界面图层与布局](references/interface.md) |
| 宠物、召唤物、非觉醒变身、套装舞蹈等 | `generic_img` | [定位场景与多图替换](references/independent.md#通用图像) |
| 战斗跳出的数字 | `damage_font` | [数字、符号和连排](references/interface.md#伤害数字) |
| 菜单、聊天文字字形 | `font` | [原字体和候选检查](references/interface.md#游戏文字字体)，仅本地检查 |
| 深渊柱子或掉落闪光 | `abyss_drop` | [场景资源与触发核查](references/independent.md#深渊柱子和掉落闪光) |

“字体”含义不清时，看截图是文字还是飘字，无法区分再问。全局界面、数字、字体和深渊效果用 `job="global"`，无需选角色、估算本体费用或拍动作。

## 角色工序

1. 用本职业原版与装备核实动作表，说明共享影响。用 `studio_video_budget` 估算新录量。
2. 用 `design_plan` 的职业画布和完整提示词另绘 DNF 原生像素角色。按游戏原尺寸看脸、发型和衣服，选定后补同款背面并落格。已有合格定妆可复用。
3. 按[动作](references/motion.md)和[视频](references/video.md)做四组带装小样。复用原片，新录核对控制片、方向和时长，云端扩套优先[动态拼录](references/lanes.md)。
4. 看 `land` 的对照和时序，按[审图](references/art-review.md)逐格核对首姿朝向、腿相、握点、前后层和末势。按具体格号选帧，按需复取或重录。
5. 连播自检。小样委托到此交付，全套委托继续扩套。合成后查全图、脸、装备、灰边和空帧，修正后复查，按[独立角色交付](references/delivery.md#独立角色交付)封包。

## 交付

- [回读成品](references/delivery.md)，核实实际路径、影响范围与预演。默认本地交付，按玩家明确委托安装或公开投稿。
- 旧 NPK 先 `studio_import_npk inspect` 清点，按独立作品导入并保留原包。新投稿先 `studio_publish inspect`，核对组件和合集，按[批量送审](references/delivery.md#批量送审)逐件提交。已有作品走更新，保留原口令。需要时用 `studio_publish restore` [恢复本人作品](references/delivery.md#恢复已发布成品)。
- **先给能打开的画面或成品，再报实花与下一步。** 区分离线检查和实机效果。批量制作时各项目独立推进。
