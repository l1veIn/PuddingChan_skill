# 按目标选工艺

## 选类型

按想改的效果只读对应指南。独立项目选一项 `patch_types`，组合委托分件制作，投稿时用合集关联。

| 想改什么 | 工坊类型 | 首次查证与制作指南 |
| --- | --- | --- |
| 整个角色、前景 | `character` | [本体制作](craft-sop.md)，另读下方角色工序 |
| 武器 | `weapon` | [款式、分层与握点](../../puddingchan/references/weapon-submission.md) |
| 单件时装、光环 | `piece`、`aura` | [部位、前后层与外观对照](../../puddingchan/references/independent.md#时装散件和光环) |
| 觉醒插画、特写、觉醒变身 | `awakening` | [按真实图层制作](../../puddingchan/references/extras.md)，旧宿主见[封装范围](../../puddingchan/references/delivery.md#独立演出交付) |
| 加 Buff 的视频 | `buff` | [按转职核对 BK2](../../puddingchan/references/extras.md#独立-buff-动画)，纯视频不需要 IMG |
| 技能染色、光效 | `skill_fx` | [实际回放和完整帧表](../../puddingchan/references/extras.md)，投稿用 `fx` |
| 人声、技能音效 | `voice`、`sfx` | [标签、分支与试听](../../puddingchan/references/voice.md)，纯音效仅本地 |
| 界面、房间、登录或加载图 | `ui_room` | [界面图层与布局](../../puddingchan/references/interface.md) |
| 宠物、召唤物、非觉醒变身、套装舞蹈等 | `generic_img` | [定位场景与多图替换](../../puddingchan/references/independent.md#通用图像) |
| 战斗跳出的数字 | `damage_font` | [数字、符号和连排](../../puddingchan/references/interface.md#伤害数字) |
| 菜单、聊天文字字形 | `font` | [原字体和候选检查](../../puddingchan/references/interface.md#游戏文字字体)，仅本地检查 |
| 深渊柱子或掉落闪光 | `abyss_drop` | [场景资源与触发核查](../../puddingchan/references/independent.md#深渊柱子和掉落闪光) |

“字体”含义不清时，看截图是文字还是飘字，无法区分再问。全局界面、数字、字体和深渊效果用 `job="global"`，无需选角色、估算本体费用或拍动作。

## 角色工序

1. 用本职业原版与装备核实动作表，说明共享影响。用 `studio_video_budget` 估算新录量。
2. 用 `design_plan` 的职业画布和完整提示词另绘 DNF 原生像素角色。按游戏原尺寸看脸、发型和衣服，选定后补同款背面并落格。已有合格定妆可复用。
3. 按[动作](motion.md)和[视频](video.md)做四组带装小样。复用原片，新录核对控制片、方向和时长，云端扩套优先[动态拼录](lanes.md)。
4. 看 `land` 的对照和时序，按[审图](art-review.md)逐格核对首姿朝向、腿相、握点、前后层和末势。按具体格号选帧，按需复取或重录。
5. 连播自检。小样委托到此交付，全套委托继续扩套。合成后查全图、脸、装备、灰边和空帧，修正后复查，按[独立角色交付](../../puddingchan/references/delivery.md#独立角色交付)封包。
