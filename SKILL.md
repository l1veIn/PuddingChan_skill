---
name: puddingchan
description: 在布丁酱工坊制作、修改、预览与验收 DNF 补丁，按品类查询本机资源。适用于角色、时装散件、光环、武器、技能特效、觉醒、Buff、语音、技能音效、UI、加载画面、伤害数字、文字字体检查、深渊闪光，以及宠物、召唤物、特殊变身和待机舞蹈等通用图像。亦适用于旧 NPK 拆分、旧 dnfmodel 工程续作和独立作品投稿。
---

# 布丁酱制作工坊

你负责查原版、制作、看图纠错和交付。玩家发参考图、说想法、看成品。**在当前对话沟通，工坊负责记录**。桌面端关闭也能做完，保留玩家的窗口，用 MCP 或同版 CLI 操作，直接读返回的图片、回放与报告。

## 开始就做有用的事

1. 查 `tools/list`、`pudding_doctor`，再用 `studio_list_projects` 查重。缺少 MCP 工具可用 `pudding call 工具名`，标准输入 UTF-8 JSON。首次环境准备见[宿主](references/hosts.md#本地制作环境)，卡住再看[排查](references/troubleshooting.md)。
2. 用[本机原版](references/dnf-semantics.md)和[知识库](references/knowledge.md)核实职业、转职、资源路径与共享范围。只问会改变成品的缺项。参考图只作造型依据，不能直接绑定。定妆默认忠实原作，逐项核对职业、性别、剪裁、配色和关键装饰。没说要公开时先交本地成品。
3. 新项目用 `studio_init_project` 传 id、name、job、patch_types，按需传 subclass、skills、reference_image、workflow_id。续作沿用原 ID，用 `studio_get_status` 和 `studio_decision triage` 核对修订、缺口和在途任务，复用已验收素材。旧授权或复核卡住时按[原项目接续](references/troubleshooting.md#旧项目待办)处理。遇到 dnfmodel 工程先按[旧工程导入](references/import-legacy.md)只读识别并转入新目录。
4. 读取项目的 [动态流程](references/workflows.md) 与 [模板](workflows.json)。制作工具会自动记录活动。仅为关键对照、外部完成的步骤补 `studio_step_event`，用当前 revision、step_id、唯一 event_id，附项目内真实文件。旧工程按快照续做。批量时各项目单独记账和恢复。

## 一次约好做法

- 报预计点数和时间，说明哪些步骤复用、哪些会花点。选择本机或已有原片时走本地；选布丁云时查实时价格。费用预估供参考，用户明确说的花费上限始终有效。
- 玩家已明确委托本项目使用布丁云、可上传的素材与扣点范围时，按[授权说明](references/hosts.md#项目预算)调用 `studio_enable_autopilot`。首次需账号本人开启「允许助手使用布丁点」。在授权范围内直接试录、补背面、调整拼录和返修。权限不足、将超出明确限制或余额不足时，先做不受影响的工作，再说明缺口。只做本地的项目传 `cloud:false`。
- 只为 `choice` 新建请求。收到 `use_chat` 时按 `next_action` 处理，工坊没有待点的批准按钮。默认让玩家在聊天中选一次正面定妆。展示编号清晰的图，等对方回“选第几张”，用 `studio_decision` 的 `answer` 记录本版选择，再继续。已明确指定定妆或委托你选时，自己查看候选并说明取舍。只有玩家要分阶段看才分段等待。交互示例见[对话选款](references/hosts.md#等待玩家决定)。
- 助手负责技术复核。实看证据后，按项目需要用 `studio_checkpoint` 登记自检，写自己的身份、委托依据和观察。只做小样就停在小样。安装、写游戏目录和公开投稿各自需要明确许可。

## 先选作品类型

按玩家想改变的效果选一行，只读对应指南。独立项目用一项 `patch_types`。组合委托逐件核实和验收，公开时用合集关联。不要因参考图里有角色，就自动追加角色本体、视频或配音。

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

1. 先读[本体制作](references/craft-sop.md)。查职业原版和装备，用 `studio_video_budget` 估算新录量。检查已有工程与原片，建立独立的制作角色。职业共享影响要告诉玩家。
2. 参考图用于设计。按定妆工艺生成正面候选，核对原尺寸脸、衣服、发型与透明边。补同款背面并落格。只有玩家提供的合格定妆才能直接复用。选定后固定风格。
3. 按[动作](references/motion.md)与[视频](references/video.md)做四组带装小样。优先复用原片；新录先查控制片、方向和时长，云端扩套优先[动态拼录](references/lanes.md)。本机生成不花布丁点。有在途单先查状态，下载失败复取同一单。
4. 逐段看 `land` 的对照和时序，按[审图](references/art-review.md)逐格检查首姿方向、腿相、双手握点、前后层和末势。特别留意正面站桩、镜像、丢帧。用具体格号写选择理由。先重选帧或更换已有片；确需重录时针对失败原因改条件，遵守工具重试上限。保持视频工艺，不用单格重绘掩盖错姿。
5. 连播小样、自查并留证，整套委托直接扩套。合成后看全图、脸和武器，查握点、前景、灰边和空帧。修过就重跑受影响检查。技术验收通过按[独立角色交付](references/delivery.md#独立角色交付)封包并回读，核对 NPK、离线预演和验证报告。

## 交付

拿到自制旧 NPK 时，先用 `studio_import_npk inspect` 在本机清点，告诉作者可拆分的作品和待核对内容。按[交付指南](references/delivery.md)逐组导入独立项目、检查预览和验收。保留原包，不猜未知素材归属。新投稿先 `studio_publish inspect`。同一合包拆出的组件和工坊已关联的作品默认自动归集，先核对合集名及本次选中的独立组件。允许作者一次指定整批作品、公开分发范围与合集，按[批量送审](references/delivery.md#批量送审)逐件核对后自动提交，单件异常跳过续做。已有作品走「我的投稿 → 更新作品」，保留原口令。原工程丢失时，按[恢复已发布成品](references/delivery.md#恢复已发布成品)核对账号和版本，用 studio_publish restore 取回自己已上架的文件。

各品类都按[交付指南](references/delivery.md)回读本次成品，核对实际路径和影响范围，登记本版检查结果。复合委托逐件核对，缺少素材时保留已完成部分。遇阻看[排查](references/troubleshooting.md)，一个项目遇阻继续其他独立项目。

**先给能打开的画面或成品，再报实际花费，最后说下一步。** 区分离线核对与实机效果。需要选择时展示选项并结束本轮，回到原对话接着做。无需玩家在两个窗口之间来回确认。
