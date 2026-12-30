---
name: puddingchan
description: 在布丁酱工坊制作、修改、预览与验收 DNF 补丁，按品类查询本机资源。适用于角色、时装散件、光环、武器、技能特效、觉醒、Buff、语音、技能音效、UI、加载画面、伤害数字、文字字体检查、深渊闪光，亦适用于旧 dnfmodel 工程续作和独立作品投稿准备。
---

# 布丁酱制作工坊

先给玩家看能打开的画面、能试听的声音或实测差异。助手执行命令、核对结果并说明限制。只讨论方案时只读，明确委托制作后再建项。制作、花点、上传素材、公开投稿和安装分别按本次授权执行。

需要选款、复核或授权时，先用 [工坊待办](references/hosts.md#等待玩家决定) 的 `studio_decision`，原 id 发一次 request 后立即 wait，在同一轮读回结果继续执行。pending 续等，拒绝或证据变化即停下相应操作。全自动只处理玩家已委托且有充分证据的选择和复核，绝不自动授权支出、上传、安装或投稿。

## 先选作品类型

按玩家想改变的效果选一行，只读对应指南。独立项目用一项 `patch_types`。组合委托逐件核实和验收，公开时用合集关联。不要因参考图里有角色，就自动追加角色本体、视频或配音。

| 想改什么 | 工坊类型 | 首次查证与制作指南 |
| --- | --- | --- |
| 整个角色、前景 | `character` | [本体制作](references/craft-sop.md)，另读下方角色工序 |
| 武器 | `weapon` | [款式、分层与握点](references/weapon-submission.md) |
| 单件时装、光环 | `piece`、`aura` | [部位、前后层与外观对照](references/independent.md#时装散件和光环) |
| 觉醒插画、特写、变身 | `awakening` | [按真实图层制作](references/extras.md)，旧宿主见[封装范围](references/delivery.md#独立演出交付) |
| 加 Buff 的视频 | `buff` | [按转职核对 BK2](references/extras.md#独立-buff-动画)，纯视频不需要 IMG |
| 技能染色、光效 | `skill_fx` | [实际回放和完整帧表](references/extras.md)，投稿用 `fx` |
| 人声、技能音效 | `voice`、`sfx` | [标签、分支与试听](references/voice.md)，纯音效仅本地 |
| 界面、房间、登录或加载图 | `ui_room` | [界面图层与布局](references/interface.md) |
| 战斗跳出的数字 | `damage_font` | [数字、符号和连排](references/interface.md#伤害数字) |
| 菜单、聊天文字字形 | `font` | [原字体和候选检查](references/interface.md#游戏文字字体)，仅本地检查 |
| 深渊柱子或掉落闪光 | `abyss_drop` | [场景资源与触发核查](references/independent.md#深渊柱子和掉落闪光) |

“字体”含义不清时，看截图是文字还是飘字，无法区分再问。全局界面、数字、字体和深渊效果用 `job="global"`，无需选角色、报本体预算或拍动作。

## 每个项目先做

1. 用本机 pudding MCP 的 `tools/list` 确认能力。未挂载时用同版 EXE 的 `pudding call 工具名`，标准输入 UTF-8 JSON。用 `pudding_doctor` 核对客户端。缺工具或依赖按[宿主和部署](references/hosts.md)排查。精简 MCP 可能不含建项或新工具，先查完整版。
2. 用 `studio_list_projects` 查重，已有项目按 ID、品类、来源和版本区分。续作先查当前检查点、上次修订、在途和交付清单。已建项先传 `studio_get_status {"project":"短ID","compact":true}`，从 `path` 找项目文件，不扫描用户目录。仅做分段续办时沿用本项目已核实的职业、勘测和定妆，不重跑全库。完整模式的写进度与检查点建议加 `brief:true` (支持时)，轻量模式已默认开启。已自动上屏的动作不重复发事件。每次换任务 ID 必须丢掉旧游标。
3. 按[客户端查询](references/dnf-semantics.md)锁定目标和共享范围。只在需要职业时查 `dnf_list_jobs`。资源路径、帧数、职业、声库与用途按本次证据记录。不可照搬旧项目路径。含角色本体时，一选好职业就按下方角色工序估算。
4. 调 `studio_init_project` 传 id、name、job、patch_types，按需传 subclass、skills 和本机 reference_image。新编号建议用 2–25 位小写字母、数字和下划线，以字母开头。沿用工坊管理目录。见[建项示例与检查点](references/independent.md)。旧工程与成品另走下方导入路径。
5. 打开工坊看板。新建独立作品自动套用 [工艺模板](workflows.json)，细分类型另传 `workflow_id`。读 [动态流程与事件](references/workflows.md) 和本项目 `studio_get_status` 的 `workflow`，按需调用 `studio_plan` 查询完整计划。续做沿用项目快照。旧复合项目保留原流程。
6. 用 `studio_step_event` 按 `revision`、`step_id`、唯一 `event_id` 展示关键决定和样张，`preview`、`ready` 附现存项目内相对路径。按本次素材和反馈用 `studio_update_plan` 调整后续展示步骤，说明原因。制作工具已自动上屏的状态无需再报。原阶段进度仍由制作工具和 `studio_emit_event` 负责，只有实物通过复核才签收。

## 导入与交付

- **从旧工程导入**　遇到 dnfmodel、旧角色工作区、旧版 patch.json 先读 [旧工程导入](references/import-legacy.md)。用随包的 `scripts/import_legacy.py` 在本机识别来源，核实职业、编号、目标目录与可复用证据。已有导入委托时由助手一次完成转换和回读，禁止在旧目录写入、重跑旧脚本或继承付费许可。核对新项目、预算、缺件和待审段。分散工程按原始素材、过程、历史交付三类使用 --bundle，优先回读最终修订及独立前景，不能凭单个目录缺文件判断原片已删。只有 NPK 的成品走导入投稿，不能宣称已恢复可编辑源工程。
- **独立作品与合集**　按 [交付](references/delivery.md) 对支持的品类逐件调用 `studio_prepare_submission`。角色外观、武器、散件、光环、觉醒演出、Buff、技能特效、语音、UI、伤害数字、深渊闪光分别登记、预览、审核和更新。合集只关联同作者作品。工具不上传，公开送审另核授权。
- **检查、归档、分发**　按 [交付](references/delivery.md) 校验真实输出。未经对应授权不启动游戏、不写游戏文件、不向平台提交、不收费。公开 Skill 仅含通用工艺，无客户端数据、用户工程、密钥、EXE 源码、角色素材或模型权重。

## 审核和交接

工坊底层校验使用 01_survey、02_pilot、03_body、04_qc、05_skills_fx、06_voice、07_deliver。只处理实际启用的阶段。展示步骤可按需要细分，同一步骤的就绪消息不能代替验收。用 `studio_checkpoint` 的 raise 提交待审图或报告。用 review 待办绑定该 checkpoint_id，在大屏签收或退回，回读阶段状态。在有明确代审委托时，代审者先逐项看证据，再用最新 checkpoint_id、reviewer、authorization、note 批准或退回，不能伪称玩家确认。仅授权本机试制不能推断同意公开发布。

卡住时报告最后一个有效产物、具体失败、已尝试恢复及仍可继续的工作。交接时给出项目 ID、当前生效版本、待复核帧、未解锁操作和离线结果。不要让玩家手跑脚本。

## 仅在制作角色本体时使用的工序

- 每轮本体审图都读 [灰边质检](references/art-review.md#灰边常规质检) 的 `edge_qc`，默认只检测。仅明确要求试修才开 `edge_repair`，候选另存，原帧不变。
- 续做角色某段时，优先用一次 `studio_get_status {"project":"短ID","handoff":"28","frame":140}` 找该段的控制、回片、审图和指定装备帧，frame 为可选的原始零基帧号。按回执直读相关图，不递归 glob，不整读 run/state.json。同名的历史审图可能来自已退回版本，先确认种子和选用记录，不按修改时间自动签收。等待另起一次 compact 查询。
- 使用 `pudding mcp --lite body` 时，优先看 [短会话操作](references/hosts.md#短会话操作) 和本步需要的几行。角色设计由人挑选或由明确授权的代审者挑选，制作助手不自行决定定妆、签收或扩套。本地新段可用 `studio_body_queue`，已选后用 `studio_review_batch`。两者均不替你判断画面。
- **选好职业立即报本体预算**。用 `studio_video_budget` 传 `job`，续作用 `project`。按 [预算与复用](references/video.md) 说明布丁云和本机 ComfyUI，可分段混用。先核当前服务端现价和折扣，云端缺价就报待核价，暂停付费任务。说明参考图复杂程度、握点遮挡和返工会影响实际花费。建项后用 `configure` 记录约定模式和预留，持续登记待审、复用、返工及已复核的拼录组。报已花、预扣、预计还需区间与返工假设，没拿到完整账单就说未核实。预估不授权付费，不上传素材。
- **本体时序**　按[动作证据](references/motion.md)查原始时间序列、重复停留与链接，测量实际画布、时窗和深度参考。
- **整身与小样**　读 [制作工序](references/craft-sop.md) 和 [定妆、动作与穿帮检查](references/art-review.md)。新角色先根据原图和职业画布用 `studio_craft design_plan` 准备[四个不同方向](references/art-review.md#分轮定妆)。玩家挑正面，按反馈再出四款或只为选中的一张补背面。费用按实际授权张数控制。正背定妆缩至原尺寸，实测走路与最难大动作，连播休闲待机、战斗待机、走路、奔跑。叠原装备作同屏对照。新动作不可借用原版裸身填补。
- **没有绘图能力的助手**　DSH、DeepSeek、豆包等可以用同一个 MCP 的 `studio_generate_image`，见 [云端定妆](references/art-review.md#云端定妆)。布丁酱负责鉴权、取图、落盘和进度。先查单价，再本机检查输入，获得本批素材上传、付费和额度授权才能提交。每幅候选单独计费，与视频分列。同一请求中断只能查原单或按原版本重试。没有看图能力时把候选交给能看图的审核者，不能从数值推断外观合格。
- **动作生成与挑帧**　先读 [视频调度](references/video.md)。保持同一定妆三栏拼录。云端只交经校验的 5 秒控片，本地优先使用 124 帧母片。检查首尾动作和实际入模帧数，勿裁短回片或挑帧时窗。由一个协调者统一账本。本地单卡串行单角单段，云端异步补位，CPU 挑帧按角色、段、栏分工。不要重录已通过、在途、待审或已有可复取的片段。布丁云仅用 `studio_video`，本机 ComfyUI 仅用 `studio_media` 或本地排队工具。查价不上传素材。提交云单前核对登录账号、本期素材上传许可、单笔和累计布丁点上限。默认无支出。
- **已有原片、返修、特殊外观**　按 [审图与返工](references/art-review.md) 先查身份、倾向性时差和取帧窗，优先原片复取。头发缩短、头盔消失、真实穿模不得贴片掩饰。局部变化失效相邻循环、握点、前景、关联演出与回读。

### 角色录制与复核

- 有活动工单时，用 `studio_get_status` 的 `compact:true` 和相应的 `media_job_id`、`cloud_video_id` 或 `cloud_image_id` 之一。带回上次 `cursor` 和 `wait_seconds:35` 等变化。超时仍为 pending 时沿用游标，禁止短间隔重复读完整项目。等待不会重新扣点。先读 [宿主和部署](references/hosts.md)。
- 不依赖 Shell 的助手可用 `studio_video` 的 `body_inspect → body_submit → body_take` 从当前已备料动作完成布丁云单录及还原，详见 [制作工序](references/craft-sop.md#布丁云单录)。单录默认 768P。脚本负责读时窗、计算候选和叠装。助手负责检查身份与方向、动作节奏及遮挡，按画面决定取舍和返修。
- 先复看既有原片。已通过或尚在评审的段不花点重录。只在原片缺正确姿势或无法恢复时才补坏段。拼录先看分组风险，再做一条实测。已明确改用云端的返修属于新一批有预算的任务，保留旧片、记录改变的条件，不可重置旧记录或伪造未试过。
- 进度分开报回片、选用、合成本体、带装备复核、签收。预筛满分也要看关键姿势。对长袍遮腿、前后朝向、武器握点和高分误判逐格查看 `review` 与停姿图，有疑问先复取。不具备看图能力时停在待复核。
