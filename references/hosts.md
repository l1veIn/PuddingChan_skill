# 宿主接入与故障恢复

选择「其他助手」时，把配置复制到支持本机 stdio MCP 的助手。请在此会话通过 MCP 调用 `pudding_doctor` 并传入引导里的 `connection_code`，等布丁酱显示连接成功再复制制作要求。CLI 自检、口头回复、仅复制配置都不算验证。换助手或过期后重新取码。此操作只测试连接，不授权上传、扣点或安装。参考图和要求一起发到助手对话框。分别确认本会话可用的看图与生图工具。

## 等待玩家决定

选款、终验、授权集中用 `studio_decision` 交到工坊「待我处理」。已有答案不再问，进度和技术取舍只写流程事件。若玩家只给了参考，开工时一次提出职业、服装、交付范围、定妆与视频渠道、参考及派生素材范围、候选数量、技术质检与费用方案。用现有材料填好，只留影响制作或授权的缺项。预算已涵盖的背面用图和必要返修不另请示。

1. 先查 `tools/list`。旧会话看不到工具时检查完整 MCP 或同版 CLI。两者都缺才沿用旧检查点与聊天确认，并告知不能自动续接。不得自行批准。
2. 查询 `{"action":"list","project":"hero_v01"}` 的 `policies` 和 `items`。按项目、用途、材料版本和检查点复用原待办，已有编号用 `get`。只对新的实际决定发一次 `request`，用稳定 id 和项目内真实相对路径。下例须替换为本轮实物和观察。

```json
{"action":"request","project":"hero_v01","id":"look-r1","agent":"Codex","kind":"choice","title":"保留哪一套外观？","summary":"A 的袖口更清楚，B 的披风更接近参考图。建议 A。","artifacts":["stages/02_pilot/a.png","stages/02_pilot/b.png"],"options":[{"id":"a","label":"短袖口","artifact":"stages/02_pilot/a.png"},{"id":"b","label":"长披风","artifact":"stages/02_pilot/b.png"}],"recommendation":"a"}
```

3. 请求直接返回终态时立即处理。仅单件、`manual`、玩家在线且下一步确需答复时，保持当前轮次对原 id 使用 `wait`。等待窗口结束仍为 pending，可在交互期间续等。夜间、多项目、`automatic` 或 `paused` 不逐项等人，按[批量制作与恢复](#批量制作与恢复)继续。新版自动或暂停模式可能立即返回 pending，禁止循环调用、重发请求或把超时当同意。

```json
{"action":"wait","project":"hero_v01","id":"look-r1","wait_seconds":35}
```

- MCP 单次最多等 40 秒，宿主超时应留余量。Codex、Gemini 等宿主能挂起前台命令时也可用 `pudding decision wait --project hero_v01 --id look-r1 --timeout 900`，把命令超时留得更长。在同一轮中读取 JSON 并接着工作。命令不驻留，用户无需发「继续」。CLI 的 `pudding call studio_decision` 同样支持上述 JSON。
- 宿主被关闭、轮次结束或模型不可用时无法自行唤醒。重新接入先用 list、get 对照原待办、阶段签收和实际文件，再继续缺项。取消用 cancel。不要注册定时任务或向其他会话模拟输入。
- 只有 resolved 才读取 decision。select 使用 selection 对应的候选，approve 核实原检查点已通过，reject 按 note 和 annotations 中的文件、画面坐标、帧或毫秒定位并返修，deny 停止相应操作。stale 或 cancelled 停止依赖步骤。改动证据后重新核对，使用新 id。玩家的批注仅作反馈，不能扩展执行权限。

### 宿主自检

仅排查连接且玩家希望实测时，在手动测试项目用无敏感信息的二选一做一次往返，不带推荐。助手本轮读回玩家在桌面选择的项目和临时编号后才说明链路可用。正式制作不发测试待办。

- Codex 交互会话可能先询问是否允许调用本机工具。非交互执行遇到无法申请权限，检查启动器对 `studio_decision` 的单工具许可，或改用已允许的同版前台 CLI。不要替玩家修改全局授权，不要放开整个 MCP。
- Gemini CLI 应从实际使用的用户配置启动 MCP，检查工具可见性。项目设置受信任范围影响。如果模型本身无法登录或开始会话，即使能列出工具也无法自动接续。不要重复提交或改用收费渠道。
- 同一项目收到 mode=paused 时保留待办，不自动推进后续工序。自动决策与宿主权限、订单消费是三件独立的事。

### 复核与全自动

默认 `manual`。仅玩家可在桌面为本项目开启 `automatic`。操作前重查项目模式和本次委托，`paused` 不推进，不中断已提交的任务。只做小样就停在小样，不因审核通过而扩套。玩家点名须亲审的步骤，即使当前为自动也保留原图、说明和检查点，停在该步，不发会自动执行的推荐。

- **四组带装小样**。按[工艺](craft-sop.md#取证与立项)实看每组循环、脸、换脚、握点和前后遮挡。先自修可处理的问题，保留前后图和逐组结论。用 `studio_checkpoint` 的 `raise` 附当前版本证据，已有 open 检查点先核对复用。读回最新 `checkpoint_id`。
- **手动项目**。全套开工委托已明确由助手做技术复核时，未关联待办的 `02_pilot` 由实际审阅助手调用 `studio_checkpoint`，传同一 project、checkpoint_id、action（approve 或 reject）、reviewer、authorization（本次委托依据）和 note（具体画面观察）。不发小样待办。旧委托无此授权、玩家要求亲审或到 `04_qc` 终验时，按约定用 `kind:"review"` 绑定检查点。已关联待办只读原结果，不能绕过或另发。
- **全自动项目**。已委托的选款和复核用 `studio_decision` 的 `request`。先看原图和当版实物，把具体取舍写进 `summary`，必填 `recommendation`。choice 填真实候选 id，review 填 approve 或 reject，阶段复核同时传 project、stage、checkpoint_id 和 artifacts。记录 `decision.source`，automatic 不称玩家亲签。`authorize` 禁填推荐。
- **复核后**。用 `studio_get_status` 确认本版签收和对应阶段完成后才推进。未绑定的咨询不推进阶段，不补发第二次 approve。退回时按问题格先复取、再按授权修订。证据不足、缺原图、无视觉能力、预算已用尽或授权不清，保留待解决项，不能代签。新版自动模式会拒绝无推荐或不满足质检条件的请求。先查错误和原状态，不能改走手动接口强行通过。转自动后遗留的无推荐待办保留原编号，不能篡改、撤销重发或重复等待。

自动复核中发现问题时，退回示例如下。编号、文件和观察须来自本版检查点。

```json
{"action":"request","project":"hero_v01","id":"pilot-r1","agent":"Codex","kind":"review","stage":"02_pilot","checkpoint_id":"cp-001","title":"复查四组带装小样","summary":"休闲和战斗待机握刀稳定，走路换脚清楚。奔跑第 3 格刀柄脱离掌心，先从原片相邻姿势复取。","artifacts":["stages/02_pilot/gear-r1.gif"],"recommendation":"reject"}
```

### 批量制作与恢复

1. **分开记账**。一名协调者按本批授权的项目清单工作，每项目独立记录角色、版本、委托、模式、账号、预算待办、检查点、任务编号、输入摘要、订单键、游标、实物和下一步。按项目分开计划和日志，每份计划只由一人派单。本机单卡串行，按账号限制排云单，回片与视觉复核可穿插。不得串用定妆、回执、额度或游标。
2. **先查再动**。`tools/list` 支持时用 `studio_decision` 的 `{"action":"triage","projects":["hero_v01","hero_v02"]}`，一次 1–128 个。单件可改传 `project`，省略范围会查全部，只处理本批。看 `projects[]` 各项目的 `next`，可读时核对 mode、pending_ids、checkpoint_id 和 budgets。`in_flight` 只统计本地排队、运行或状态未知的任务，`job_ids` 最多列八条。此处只提示下一步，不授权、不派单，也不能证明云单或实物已完成。旧版逐项目 `list`、`get` 加 `studio_get_status`，沿用旧检查点与原待办。
3. **轮流推进**。每轮先收已完成的原单、处理可复核项，再派缺项。参考下表，单件受阻只暂停有关操作，继续其他可做的工作。若共享账号账目不明，暂停该账号新增支出。仅剩在途任务时，选一个原任务按[跟进任务](#在-dsh-里跟进任务)带游标限时等变化，随后重查本批。只剩待人处理的项目时一次列出原因、已有预览和待办，不空转。
4. **中断先对账**。恢复后先查模式、原授权有效性、项目状态、检查点与最新文件。用 `studio_get_status` 查本地任务，按原编号用 `studio_media` 的 `refresh` 复查。按项目核对 `studio_generate_image` 和 `studio_video` 的 `list`、队列账本和钱包，视频翻完相关页。已有成品取回原单，在途沿原编号跟进，未决保留占额。仅在去重有效、账号和输入未变时按原 take 或原 idempotency_key 恢复，不换号补发。确认没有同段已选、待审、在途或可复取的原片后，才提交确实缺少且仍在授权内的任务。详见[视频恢复](video.md#布丁酱视频任务)与[取图](art-review.md#按张检查送审和取图)。

| next | 本轮动作 |
| --- | --- |
| paused、unavailable | 保留进展，记录暂停或无法读取的原因。 |
| authorization、human_review | 用 pending_ids 查原待办和授权。未解决时跳过相关操作。 |
| agent_review、repair | 对照当前检查点、批注及实物，逐项复核或修订。 |
| in_flight | 用真实任务编号核对进展，处理其他项目。 |
| inspect、complete | 查最新状态和产物。核实剩余动作、交付清单和回读后再报完成。 |

### 项目预算

先查实时价格、账号与项目，说明本轮上传范围和花费区间。先用 `list` 查本项目同账号已有申请，有待批或有效预算时用原 id `get`，不能换号重复申请。仅在 tools/list 的 authorization.operation 包含 project_budget 时使用。用实际 UID 字符串、项目和玩家同意的累计总上限替换示例。不要带 max_orders 或 input_sha256，不附随制作变化的过程文件。

```json
{"action":"request","project":"hero_v01","id":"budget-v1","kind":"authorize","title":"允许本项目使用布丁云，累计最多 1200 点","authorization":{"operation":"project_budget","account":"123","scope":"仅本项目的角色参考图、职业模板、派生正面和入选稿、配套背面、控片与提示词，用于四款正面、一张入选款背面、动作视频及必要返修","max_credits":1200}}
```

- 先复用有效授权。以 `get` 逐项核实 resolved、`decision.source=desktop`、`decision.action=grant`、授权范围、账号、模式和 `budget.active`。同一授权可覆盖本项目本账号范围内的素材上传、生图和视频，无需十分钟续签。自动模式不能批准支出。
- **桌面批量授权**。支持此功能时，限同账号 1–128 个项目，每个项目未暂停、没有在审检查点，且唯一待办是项目预算。玩家本人在桌面勾选，核对各项用途和分配额，明确批准各自的 `project_budget` 并开启相应项目的自动决策。允许部分项目未通过，助手逐项回读授权和模式，未获批的不提交。若另定整批上限，由协调者核对合计并逐项控制，工具没有跨项目共享额度。旧版由玩家逐项目批准。
- 每笔仍须先 inspect，检查素材用途，提交时复用同一 decision_id、实际输入摘要、本人账号、同意标志和该笔实时 credits 作为 max_credits。禁止把项目总额用作单笔报价。按既有规则复用同一订单键，不明结果不换号补发。额度不足先停新增，只有确需增额且没有未决申请时，才以新 id 申请新的累计总额。玩家批准后旧授权失效，已占用不会清零。一次性授权只在未启用项目预算时单独使用。
- get 的 budget.remaining_credits 是本机授权余量，reserved_credits 包含已提交的预留。多个助手共用，跨进程持久化，重启不重置。失败、退点或结果不明仍保守占用。实扣另查本项目订单和钱包，不能把预留说成实花。换机或此前已有单笔支出时先对账，只用可用余额授权后续工作，不能在两台设备分别领同一笔钱。只在额度、范围或账号变化时重新确认消费。
- 旧版只有单次授权时说明限制，建议用同版新客户端，不绕过授权检查。

### 一次性授权

未选项目预算的单次模式下，每次只申请一个明确操作。云单先 inspect，核对实时单价与已登录账号。用实际 UID 字符串、输入摘要、单笔上限和可读的素材范围替换以下示意值。

```json
{"action":"request","project":"hero_v01","id":"shot-01-r1","kind":"authorize","title":"上传待机参考并生成一条视频","authorization":{"operation":"video","account":"123","input_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","max_credits":30,"max_orders":1,"scope":"本项目待机 5 秒，正背图及控制片，仅本次"}}
```

- 使用单次模式时，云端生图用 image，视频用 video。仅桌面的 grant 有效，10 分钟内在 submit 或 body_submit 传 decision_id（对应待办 id）、原摘要、同一账号、原授权字段和限额。收据不触发下单。保留相同请求编号重试，先核实订单，绝不更号重扣。新素材、新账号或超限重新请求。自动模式也不得绕过。
- 另行上传、安装和公开投稿分别使用 upload、install、publish。明确告知目标及影响，独立确认。回执只表达意向，还要遵守执行端自身的确认和权限规则。禁止助手调用桌面的审批或策略设置。不得写入密码、访问凭据和签名链接。

## 短会话操作

用 `pudding mcp --lite design` 开始新角色。其余可选 `body`、`voice`、`effects`、`delivery`、`all`，仅向助手展示该阶段需要的工具并默认回短结果。普通 `pudding mcp` 保持兼容。可显式传 `brief:false` 获取单次全量回执，或用同版 CLI 的 `pudding call` 传 `brief:true`。该参数只改变回执展示，不修改原始证据。宿主额外挂载的无关 MCP 要在本次配置中单独排除。不要删改全局配置。

非角色项目先按[作品类别](independent.md)选工具。短会话可以用 `--lite all` 保留完整工具集。按阶段精简时，`design` 可查项目和建项，`effects` 查 IMG、UI、伤害数字、文字字体与演出，`voice` 管人声与纯音效，`delivery` 查交付及登记。纯音效需要核技能触发时再调完整 MCP 或 `effects` 查回放。武器按款式搜索用完整 MCP 或同版 CLI。下列第 2–4 项仅适用于角色本体。

1. 用短项目 ID 与角色代号，不把磁盘路径作为云单项目名。用 compact 查询，查看 path，打开图时只拼项目内路径。读取附件用 read_image，读文字限对应小节，不全盘搜索。已确认项目无需重复扫项目库。需要查重可传 `studio_list_projects {"project":"短ID","brief":true}`，职业用 `dnf_list_jobs {"job":"女格斗家","brief":true}`。未给 ID 的缩略列表可能不全。
2. 先按项目模式确定正面，补同款背面。正背均通过栅格和目检后用 `studio_craft choose`、`describe`。查本职业实际段号，按[技术复核](#复核与全自动)完成四组小样。未通过时保留合格段，禁止扩套。只交接本项目、角色、已选定妆、种子、未决格、证据路径、账单与剩余额度。
3. 本地首录可调用 `studio_body_queue {"action":"inspect","project":"hero_v01","role":"Hero01","segments":["01","02"],"seed":130}`。检查控制图、动作首尾及远近侧，单一角色同一造型，首批只选小样段。核对无误用相同参数改 `"action":"run"`，补上 `batch_sha256` 和实际核对的 `why`。一次 1–4 个段，5090 串行，默认最多等 180 秒后交还进度。按宿主超时设置更短的 wait_seconds。pending 以完全相同参数续接，不必再发 submit，已完成原片不会重新扣费。前台执行，退出后已交本地的单段可继续，未投递部分不会定时唤醒。
4. 完成后逐段读审图和时序对照，按 [复核](art-review.md) 独立判断。用 `studio_craft select` 传两位 segment、seed 和具体目检 why。只保留部分合格格可加 frames。不要用旧结论代替本版。需要复取传 land_receipt，首录批次禁止用于重拍。已选用后用 `studio_review_batch {"project":"hero_v01","role":"Hero01"}` 串行合成、审图、握点、前景检查。stopped 先看 failed_step，保留之前回执。复核 review_frames 实图并看总图、脸和装备。未签收不得说完工。
5. 不同云单、项目与本机工单不能复用 cursor。第一次给 `compact:true` 和准确任务 ID 即可，随后传回相同 ID、游标和等待秒数。若路径、复核清单或订单号未返回，针对该项补查一次，勿遍历整个硬盘。超长项目换短会话，只传下一步必需事实。

### DSH 限额与启动开销

- 新安装的 DSH 接入使用 `mcp --lite all`。已有配置不动。已知阶段时由宿主仅在这一轮 headless 调用追加临时 `--patch`，一次加载一组工具。先确认插件 ID 与已注册命令，不改变沙箱、审批和权限设置。下面仅适用于已经装有 mcp-pudding 的配置。没有 Godot 插件时省略最后两行。

```yaml
- id: mcp-pudding
  config:
    args: [mcp, --lite, body, --credit-cap, "0"]
    toolCallTimeoutMs: 300000
- id: mcp-godot-ai
  disabled: true
```

- `--credit-cap N` 放在命令末尾，N 为当前 MCP 进程允许预留的最高布丁点数。纯本地和复查用 0。每笔按 max_credits 预留，完全相同的输入与请求号重试不重复预留，结果不明时保留额度。进程关闭后不继承预留，因此重启或并行时必须先核实工坊、订单与钱包，按总预算分配各进程余量，不能各自领整批额度。参数本身不替代授权或服务端扣费。
- 本机旧片、云端新片须核对来源再互用。只在项目回执、云片字节、角色、段号、输入摘要均对应且没有旧本地条件冲突时，允许用新种子按原输入单段转本地返修。先用 studio_media inspect 查看 blocked_reason，不能删标记、缓存或把云片冒充本机录像。返修使用单段流程，批录用于首录。
- 新会话只带必需事实。首次看工具清单的成本与实际工作分开统计。汇总 totalTokens 时不要重复加 cacheReadTokens，不要用字符数直接代替计费 token。进度更新优先用工具自动记录。需要主动复核时写一个带证据的短回执即可。

## 短上下文助手先记住三件事

- 通用作品不传角色信息，以 `job="global"` 单独建项。职业相关作品将职业传给 job。英雄名、技能名绝不能填到 job。先以完整性别和基础职业查到 job_id，后续原样沿用 job_id，不要自行简称。项目创建或恢复后，以该项目返回的 job_id 为准。
- 回放搜索词给 keyword，普通版筛选用 variant=base。查询详情时，skill 原样取上一条返回的 rel_path（含目录与 .rep 后缀）。动作段用 segment，原样取本轮 R 开头的 id 或真实标注号。仅在导出时传 project。
- DSH 若不能直接拉起本地工具，可在已获助手使用授权时只让模型填写结构化工具名和 JSON 参数。由桌面宿主核对允许的工具、项目、动作、预算和素材路径，再代为调用 MCP。结果只回送必要字段，逐项看执行回执。模型报权限不足时不改操作系统权限。中文关键字与路径使用 UTF-8。模型填错字段时回送工具错误、上一步的确切标识及最小参数规范。不能跳过真正的视觉复核。

### DSH 在 Windows 上没有命令行权限

如果 pwsh 报 SetNamedSecurityInfoW 或需要额外批准，停止重复探测和请求提权。优先用已接入的 MCP。用 pudding_doctor 读取环境状态，用 studio_list_projects 和 studio_get_status 取项目，按品类查本机资料，角色演出用 studio_layers，界面和数字用 studio_interface，音效用 studio_sfx，文字字体用 dnf_font_inspect。让工具使用已配置的游戏路径，避免让模型展开环境变量。布丁云角色制作按[云端角色制作环境](#云端角色制作环境)直接通过 MCP 检查、准备基础工具，不用 Shell。已有手工配置和本机显卡路径按各自要求核对。
单帧觉醒立绘从取证到排版、封包见 [演出层](extras.md)。先查画布，再下单。每次请求只填该 action 接受的字段。云图结果见 [定妆与复核](art-review.md)。禁止把带签名的成图链接、密钥或令牌放入交接文档。

### 在 DSH 里跟进任务

建项或查状态后可读取 reference_image，它只提供项目内 context 的相对文件名。若是空值，请核对当前工程的素材登记。不要猜文件摘要，更不要搜索其他项目找替代原画。

开始接手或查阅审核依据时读一次 `studio_get_status` 完整状态，默认带最近 8 条本地任务。等待时先检查 tools/list 是否有 `compact`。有就用同一个工具轻量跟进，避免反复读取全部阶段、任务和产物。

1. 监看项目用 `{"project":"项目编号","compact":true}`。只跟一条任务时再加一个下表的编号字段。第一次立即返回当前状态和 `cursor`。
2. 仍在等待时，沿用原参数，带回刚收到的完整 `cursor` 和 `"wait_seconds":35`。单次最多 40 秒。若宿主超时更短，请缩短这个值。等待不上传、不提交新单、不取成片。MCP 走串行请求，有别的动作要处理时先做别的，不在一个连接上同时等多单。
3. `changed=false` 表示状态未变，`timed_out=true` 仅表示本次等待结束。任务仍 `pending=true` 时可继续等原单。不要因此换编号或重录。状态为 `unknown`、`blocked` 或 `needs_input=true` 时先核对原单，勿把 `pending=false` 当成功。再次查询必须用最新游标，切换项目或任务需重新获取。丢失游标只需重新查一次轻量状态。

| 等待对象 | 唯一选择字段 | 回执与后续操作 |
|---|---|---|
| 本地视频 | `media_job_id` 传 `studio_media` 的 `id` | 看 `media_job.status`。进度百分比小幅变化不会唤醒助手。成功后用原编号取完整回执，核对文件与首尾帧再落格。 |
| 云端视频 | `cloud_video_id` 传 `studio_video` 的 `id` | 看 `cloud_video.status`，成功后按原编号执行 `studio_video` 的 `download`。 |
| 云端生图 | `cloud_image_id` 传 `studio_generate_image` 的 `job_id` | 看 `cloud_image.status`，成功后按原项目和编号执行 `studio_generate_image` 的 `poll` 落盘并同步大屏。 |

示例中的项目、编号和游标须换成实际回执。

```json
{"project":"项目编号","compact":true,"cloud_video_id":"视频任务编号","cursor":"上次返回的游标","wait_seconds":35}
```

不传任务编号时，轻量查询仅监看本地工坊状态，`pending` 表示有本机任务排队或运行。事件最多带最近 4 条新增摘要，省略正文、路径和原始响应。项目轻量查询不会主动查云单。查指定云单时使用布丁酱当前登录账号，只能查同项目提交的原单。

旧版工具没有 `compact` 时，本地回片仍可用 `{"project":"项目编号","media_job_id":"提交回执的任务编号","wait_seconds":35}`。云单按对应工具的 `refresh` 或 `poll` 取状态。

### 记录进展与签收

`studio_emit_event` 的 `status` 和 `percent` 描述整个阶段。一张立绘、一条回片或一栏动作完成时，把这件事写进 `summary`，阶段仍填 `running`，百分比在 0 到 99 之间。尚无可靠进度就省略百分比。按实际项目替换下面的编号、进度与路径。

```json
{"project":"项目编号","stage":"05_skills_fx","kind":"qc","status":"running","percent":60,"summary":"一觉立绘已排版，待复核其余演出","why":"已比对原版画布，尚未封包与回读","artifacts":["stages/05_skills_fx/layout_01/comparison.png"]}
```

仅当整个阶段完成时才可用 `status=done`，此时省略百分比或填 100。省略状态只写 `kind=done` 也会请求完工。收到进度矛盾提示后按实情改为 `running` 并重发，不能把进度改成 100 来消除报错。

整身角色项目的 05 演出需先完成编码、回读和复核，再用 `studio_attach` 回接。它会显示 `waiting_review`。用 `studio_checkpoint` 送审本版真实证据，签收后工坊自动标记 05 完成，无需另报 `done`。新版本不能沿用旧签收。07 最终合包、回读与验收另按 [交付](delivery.md) 执行。

## 三种入口

1. 同版布丁酱桌面端的创作工坊可安装内置的 Skill 与本地 CLI。涉及修改宿主配置先确认用户希望安装。仅需导出供审阅时可运行 `pudding skill export --dir <尚未存在的绝对目录>`，逐项回读且不改宿主。已有部署先检查 `pudding --version --json` 和 `pudding skill status`。不要用项目目录中的任意同名程序代替受信任的 EXE。
2. Codex、DSH、Claude Code 可使用 stdio 服务，命令是经核实的 pudding.exe 完整路径，参数只有 mcp。初始化、列工具和调用均用标准 MCP。先检查实际发现的工具，再做小样。宿主安装后如需重开会话，用 CLI 继续当前工作。不要为测试覆盖正在用的配置。
3. 没有 MCP 的宿主使用同一 EXE 的 call 命令。由助手在 PowerShell 执行，避免让玩家运行脚本。

```powershell
$OutputEncoding = [Console]::OutputEncoding = [Text.UTF8Encoding]::new()
$exe = $env:PUDDING_BIN
if (-not $exe) { $exe = (Get-Command pudding.exe -CommandType Application).Source }
function Invoke-PuddingTool([string]$Tool, [hashtable]$Data) {
    $result = $Data | ConvertTo-Json -Compress -Depth 24 | & $exe call $Tool
    if ($LASTEXITCODE -ne 0) { throw "工具执行失败 $Tool" }
    ($result -join [Environment]::NewLine) | ConvertFrom-Json
}
Invoke-PuddingTool pudding_doctor @{}
Invoke-PuddingTool studio_list_projects @{}
# 仅在已确认工具可用且要核实云端角色制作条件时执行以下只读检查。
Invoke-PuddingTool studio_cloud_environment @{action="status"}
```

DSH、DeepSeek 等上下文较短的助手每次只处理一件事。先列项目，取当前一个项目的状态，再按类型只处理一个 IMG、一组声音或一个动作。对长结果按 offset、limit 翻页或用 Select-Object 提取字段；保留原始文件。JSON 解析错误先检查退出码和编码。不要让模型复述长路径清单。文本模型没有视觉时交接图像复核，不能凭自动得分代签。

## 云端角色制作环境

适用于布丁云角色本体和混用方案中的云端工序。只看原版、查项目、算预算、讨论方案或尚未选渠道时，不下载任何组件。玩家也可在「创作设置 → 云端制作环境」查看路径和进度。仅需助手接手时，按下面顺序操作。

1. 先查 `tools/list`。调用 `studio_cloud_environment {"action":"status"}`，只检查，不上传、不扣点。精简 MCP 没显示该工具时核对完整 MCP 或同版 CLI 的 `pudding runtime cloud-status`。若两者都没有，提示升级布丁酱并重新连接助手，不要让玩家手工装依赖。
2. 读取 `ready`、`version`、`root`、`download_bytes`、`required_bytes`、`free_bytes` 和 `message`。已就绪直接复用。需要下载时，告诉玩家预计下载量、预留空间和保存位置。磁盘可用量未知不当作零，确实不足时提示清理该盘，不擅自移动或删除项目。项目保存位置与工具目录相互独立。
3. 玩家明确委托使用布丁云制作角色后，缺工具由一名协调者调用 `studio_cloud_environment {"action":"prepare"}`，或使用同版 CLI `pudding runtime prepare-cloud`。两个入口选一个，不为每个项目重复准备或新建授权待办。布丁酱从国内镜像按需取回固定版本，核对哈希，隔离在应用数据目录。无需安装系统 Python、FFmpeg、ffprobe、本机 H3 或 ComfyUI。禁止使用 winget、pip、自行搜索下载源、改系统 PATH 或切换生成渠道。工具准备不授予上传、扣点、安装游戏补丁或投稿权限。
4. 核实 `ready=true` 后运行 `studio_craft {"action":"check"}`，查看 `cpu_missing` 和实际报告。云端分支允许 `h3_ready=false`。图像处理、姿势匹配和复取用托管的 Python、Pillow、NumPy、SciPy、scikit-learn 等组件，以当前版本清单为准。PyAV 负责 H.264 编解码，逐片核对实际时长和帧数。辅助脚本 `scripts/lanes.py`、`scripts/cloud_queue.py`、`scripts/compare_native.py` 用回执 `root` 下的 `python.exe` 绝对路径启动，参数和路径分开传递，建议加 `-X utf8 -B`。文档中的 `python` 只是已核实解释器的简写。无 Shell 时沿用 [MCP 单录](craft-sop.md#布丁云单录)，不要为赶进度擅自改用更贵的排期。
5. 下载中断或客户端切换后先重查 `status`，仍缺组件时通过原通道重试。有校验错误不能跳过。工具准备失败时保留已有项目、定妆、母片和订单，说明卡在哪一步。恢复后从原项目查在途和已完成任务，优先复用，不重发订单。缺组件或 H3 不可用不能作为重复付费的依据。

独立 Buff、语音和其他品类按各自指南检查，不能把角色环境就绪当作这些品类的编码器可用。Buff 另需已获许可的本机 RAD 编码器，语音转码另需支持 libvorbis 的 FFmpeg。

## 生成运行时

- 独立 EXE 能执行原版检索、回放、工程管理、语音对账和 IMG 封包。工艺中的像素处理、视频解码和生成需要相应运行时。云端角色优先走上节的托管工具。仅在需要本机录制时探测 ComfyUI。已有可用运行时直接沿用，避免覆盖。没有显卡可在 CPU 做取证、控制片、配音、封包与审核，动态生成可选获授权的云端或导入已有片。
- 玩家选用手动配置的本机工艺环境时，助手按实际结果调用 `pudding runtime init --python <解释器绝对路径> --game <已确认的ImagePacks2>`。它将内置生产工具展开到用户数据目录，返回版本路径，保留已有目录，不装模型。studio_craft 的 check 返回 cpu_missing、h3_ready 和报告。本地 H3 不可用时仍可走 CPU 路径。
- 以下仅用于诊断旧版手工环境。CPU 依赖按 check 返回的模块名核对。PIL 对应 Pillow，cv2 由 opencv-python-headless 或 opencv-python 提供，二者只选一个。已有可用的 cv2 就沿用，新建无窗口的 CPU 环境优先选择 opencv-python-headless。sklearn 对应 scikit-learn，其他常见模块为 numpy、scipy、av、psutil。优先使用已有可用的 64 位解释器。不要在布丁酱托管目录或系统解释器安装其他包。无法加载二进制模块时再实际 import 检查，不用只找得到包名作为成功证据。独立的帧表与图像演出编码主要使用 NumPy 和 Pillow。Buff 另需 av 和已获许可的本机 RAD 编码器，旧手工环境未配置托管媒体工具时，原有 ffmpeg 和 ffprobe 路径仍可用。
- 已有可信工艺目录时在工坊的生成设置里选择含 新工艺.py 和 配置.json 的目录，以及 Python 可执行文件。核对配置中的游戏目录、工作区、ComfyUI、模型、端口与共享锁。本地录制还要检查 ComfyUI 的解释器和节点。不能从他人目录复制密钥或虚拟环境。用 `pudding runtime plan` 只演练本地模型部署。展示许可、磁盘量和下载计划，用户同意后才可由助手运行 `pudding runtime install --agree-model-license`。取证和 CPU 工序无需下载模型。
- PUDDING_BIN 指向同版 CLI。PUDDING_DATA_DIR、PUDDING_STUDIO_ROOT、PUDDING_GAME_DIR、PUDDING_KIT_DIR、PUDDING_PYTHON 可在单次隔离进程指定本地数据、项目、客户端、既有运行时和 CPU 解释器，优先于默认值。测试与实际用户目录分离，不把这些值写回开源仓库。
- 助手只使用经过验证的发行二进制。Node 启动器在明确的 PUDDING_BIN、已安装的用户目录和真实 EXE 路径中查找。bootstrap 默认只验证本地文件。远端获取仅接受已确认 Release 的 HTTPS 地址和独立可信 SHA-256，校验通过才装。没有可核验发行件时停在本地，不猜下载地址。
