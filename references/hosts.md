# 工坊对话与委托

助手使用已接入的 MCP 或同版 `pudding call 工具名`，后者从标准输入读取 UTF-8 JSON。例中的项目、选项、原话和证据必须替换为本次实值。先用 `studio_decision triage` 和 `studio_get_status` 查重。已有工程沿用原项目 ID。见[宿主连接与安装](troubleshooting.md#三种入口)。

新建 `studio_decision request` 只用 `kind=choice`。旧式 `authorize` 和 `review` 返回 `status=use_chat` 时没有入队，按 `next_action` 在聊天中确认缺项或实审材料。不要重发、轮询或等工坊按钮。续作见[旧项目待办](troubleshooting.md#旧项目待办)。

## 等待玩家决定

普通角色先由玩家在本次对话里选正面。已明确委托助手代选时按[自动选款](#开启全自动制作)执行。无需切换窗口。已有同版本选款先读 `studio_decision get`，不重复出题。

1. 看过实际正面后，将同轮候选放进一条 `studio_decision` 请求。按展示顺序排列，每款 `artifact` 直接取该张 `image.path`。共用拼图只做预览，不能丢掉单张对应关系。`id` 固定到本项目本轮，保存返回的 `evidence_sha256`。

```json
{"action":"request","project":"hero_v01","id":"look-r1","kind":"choice","title":"选一款正面","summary":"第一款袖口利落，第二款保留了参考图的长披风。","options":[{"id":"a","label":"短袖口","artifact":"stages/02_pilot/cloud_images/aiimg_11111111-实际摘要.png"},{"id":"b","label":"长披风","artifact":"stages/02_pilot/cloud_images/aiimg_22222222-实际摘要.png"}],"recommendation":"b"}
```

2. `pending` 时在对话里给出同倍率的编号图片与关键差异，等玩家明确选款。多项目先推进其余工作。不要轮询、定时唤醒或把「继续」当作选择。收到「选第二张」后，按原顺序找到第二项的 `id`。同项目同待办先 `get` 核对原摘要和状态，再回答。

```json
{"action":"answer","project":"hero_v01","id":"look-r1","evidence_sha256":"本次展示时取得的完整摘要","selection":"b","user_reply":"选第二张"}
```

3. 回读 `status=resolved`、`decision.action=select` 和 `selected_option.artifact`，核对原图和对应云单。`source=chat` 记录转述的原话，`automatic` 记录助手代选。两者均不授予费用、安装或投稿权限。工具会核对云图与 `bind_design`、`choose`。玩家指的显示顺序、选项 ID、本地 `candidate` 和云图编号可以不同。
4. 若已在其他端解决，复用原结果。换图、退回或 `stale` 时保留旧版，使用新的轮次和真实材料。选款已 `cancelled` 时不推进。选款不受理 `review`、`authorize`，详见[旧项目待办](troubleshooting.md#旧项目待办)。

## 项目预算

本地制作不需云端授权。涉及布丁云时，先核对账号、[实时单价和预计范围](video.md#布丁云计价)、允许上传的参考及派生素材、用途和花点许可。已有明确答复就沿用。只问欠缺的内容。玩家指定的项目或整批上限要守住，未给数字时不要要求玩家填表或把预估写成上限。

1. 按设备和本次委托用 `studio_video_budget configure` 保存 `mode`。`local` 为本机单录，`cloud` 为布丁云，`mixed` 为云端三栏和本机单录。定妆和动作可以用不同渠道。仅视频走云端时附 `local_design:true`。
2. 已获准使用布丁云且当前账号已启用云端制作时，在原项目调用 `studio_enable_autopilot`。`purpose` 用 4–300 个字符说明本次获准的素材和用途，不写隐私或凭据。玩家有硬上限时附整数 `project_limit`（1–1000000）。续作保留原上限和选款方式，已有有效回执就复用，剩余额度不作新上限。`manual` 表示玩家选款，日常技术复核仍由受托助手完成。

```json
{"project":"hero_v01","cloud":true,"cloud_consent":true,"purpose":"上传本角色参考图、职业画布、选中正面、派生背面和动作控制片，制作定妆、动作及必要返修，已获花点许可","review_mode":"manual"}
```

3. 核对回执 `status=enabled`、`cloud=true`、`cloud_consent=true`、项目、模式、`user_id`、`decision_id`、`limit_credits` 和 `remaining_credits`。生图和视频共用这个项目额度。派单前复用原决定、查阅实际输入和报价，传同账号 `expected_user_id`、原 `input_sha256`、`decision_id`、获准的上传与花点标志，单笔 `max_credits` 取本单实时报价。
4. 额度内按委托安排背面、选段、拼录和必要的改条件重录。检查实际订单与钱包区分实扣、占用和已退。跨项目不可挪用。账号变更、余额或额度不足、授权范围不明、暂停、`end_turn=true` 时停该项目新增，说明具体原因，保留订单和原片。充值不自动提高原授权。需要续用时本人可在「算力钱包 → 原项目续用余额」核对并确认新上限，勿以改名、换号或另开项目重领额度。核对[未决订单与额度](troubleshooting.md#未决订单与额度)。

## 开启全自动制作

仅在本次明确委托助手选款时启用。云端按[项目预算](#项目预算)将 `review_mode` 设为 `automatic`。纯本机代选调用 `studio_enable_autopilot {"project":"hero_v01"}`，无需申请点数。核实返回 `mode=automatic` 后，在同一条 `choice` 里填实际 `recommendation` 和观察依据 `summary`，直接核对选中回执。只要求小样就止于小样。玩家点名要亲审的步骤保留图和证据，不能发会自动通过的推荐。暂停时不自动恢复。

## 复核与全自动

完成整身角色的委托通常包括技术复核。`manual` 和 `automatic` 都可以使用下列流程。仅试绘、只预览、要求亲审或未委托的部分按约定停下。缺少视觉能力时交由有视觉能力的审阅者核实。预览与选款都不能充作验收。

1. `02_pilot` 用四组当版带装连播和实际审图，按[动作工艺](craft-sop.md#取证与立项)记录身份、握点、遮挡、换脚及循环。`04_qc` 用全套图板、全武器握点和前景复核证据，按[独立角色交付](delivery.md#独立角色交付)检查指纹。需要其他类别时只复核项目已启用阶段。
2. 通过 `studio_checkpoint` 的 `raise` 提交项目内证据。已有 `open` 时先核对并复用。回读 `checkpoint.id` 和文件。受托助手实审后用原编号 `approve` 或 `reject`，填真实 `reviewer`、本次委托依据 `authorization` 和逐组观察 `note`。下例演示发现问题时如何退回。

```json
{"action":"raise","project":"hero_v01","stage":"02_pilot","evidence":["stages/02_pilot/gear-r1.gif"]}
```

```json
{"action":"reject","project":"hero_v01","checkpoint_id":"原检查点编号","reviewer":"Codex","authorization":"玩家委托完成全套并复核动作","note":"两组待机握刀稳定，走路换脚清楚。奔跑第 3 格柄端脱离手掌，先复取同姿窗口。"}
```

3. 确认 `checkpoint.channel=tool` 和本版状态。退回后先查原片，修订留对照，重新提交本版证据。通过时 `status=approved` 且对应阶段 `done`。不以进度事件代签。玩家指定亲审的步骤先展示本版材料，在对话中确认结论。旧待办按[原回执接续](troubleshooting.md#旧项目待办)。

## 批量制作与恢复

- 每项目一名协调者管理派单，记录版本、模式、账号、选款、订单键、输入摘要、游标、已选种子和剩余缺口。`studio_decision {"action":"triage","projects":["hero_v01","hero_v02"]}` 每次 1–128 个项目。`choice_ids` 指向待选款项，`pending_ids`、`checkpoint_id`、`budgets` 只作定位，逐一按原编号核实。
- `paused`、`unavailable` 或 `authorization` 先查原因。`human_review` 看是否已在聊天收到选择或有受托的旧复核。`agent_review`、`repair` 按原材料复查。`in_flight` 仅计本地在途，含状态不明任务。云单查 `studio_generate_image list` 和 `studio_video list`，视频按 `scope.next_offset` 查完有关页面。`inspect`、`complete` 要核对实物及回读后才报告。
- 断点先取回原单，校验输入、核对账号，再补缺项。只剩在途时查[指定任务](#在-dsh-里跟进任务)。正在复取、待审、冻结、在途或结果不明的片段不重发。各项目单独记账，另有整批限额时统一核总量。

## 短会话操作

用 `pudding mcp --lite design` 开始角色。另有 `body`、`voice`、`effects`、`delivery`、`all`。`brief:false` 可取完整单次回执。`studio_list_projects` 传精确项目 ID，`dnf_list_jobs` 传基础职业，`studio_get_status` 带 `compact:true`。短上下文只交接本项目、角色、当前步骤、证据、版本和未决项。非角色按[分类](independent.md)查证。命令、宿主权限和本机环境见[按需排障](troubleshooting.md)。

### 在 DSH 里跟进任务

建项或查状态后可读取 reference_image，它只提供项目内 context 的相对文件名。若是空值，请核对当前工程的素材登记。不要猜文件摘要，更不要搜索其他项目找替代原画。

开始接手或查阅审核依据时读一次 `studio_get_status` 完整状态，默认带最近 8 条本地任务。等待时先检查 tools/list 是否有 `compact`。有就用同一个工具轻量跟进，避免反复读取全部阶段、任务和产物。

1. 监看项目用 `{"project":"项目编号","compact":true}`。只跟一条任务时再加一个下表的编号字段。第一次立即返回当前状态和 `cursor`。
2. 仍在等待时，沿用原参数，带回刚收到的完整 `cursor` 和 `"wait_seconds":35`。单次最多 40 秒。若宿主超时更短，请缩短这个值。等待不上传、不提交新单、不取成片。MCP 走串行请求，有别的动作要处理时先做别的，不在一个连接上同时等多单。
3. `changed=false` 表示状态未变，`timed_out=true` 仅表示本次等待结束。任务仍 `pending=true` 时可继续等原单。不要因此换编号或重录。状态为 `unknown`、`blocked` 或 `needs_input=true` 时先核对原单，勿把 `pending=false` 当成功。再次查询必须用最新游标，切换项目或任务需重新获取。丢失游标只需重新查一次轻量状态。

| 等待对象 | 唯一选择字段 | 回执与后续操作 |
|---|---|---|
| 本地视频 | `media_job_id` 传 `studio_media` 的 `id` | 看 `media_job.status`。进度百分比小幅变化不会唤醒助手。成功后用原编号取完整回执，核对文件与首尾帧再落格。 |
| 云端视频 | `cloud_video_id` 传 `studio_video` 的 `id` | 看 `cloud_video.status`，成功后按原编号执行 `studio_video` 的 `download`，本体单录使用 `body_take`。 |
| 云端生图 | `cloud_image_id` 传 `studio_generate_image` 的 `job_id` | 看 `cloud_image.status`，成功后按原项目和编号执行 `studio_generate_image` 的 `poll` 落盘。 |

示例中的项目、编号和游标须换成实际回执。

```json
{"project":"项目编号","compact":true,"cloud_video_id":"视频任务编号","cursor":"上次返回的游标","wait_seconds":35}
```

不传任务编号时，轻量查询仅监看本地工坊状态，`pending` 表示有本机任务排队或运行。事件最多带最近 4 条新增摘要，省略正文、路径和原始响应。项目轻量查询不会主动查云单。查指定云单时使用布丁酱当前登录账号，只能查同项目提交的原单。

### 记录进展与签收

`studio_emit_event` 的 `status` 和 `percent` 描述整个阶段。一张立绘、一条回片或一栏动作完成时，把这件事写进 `summary`，阶段仍填 `running`，百分比在 0 到 99 之间。尚无可靠进度就省略百分比。按实际项目替换下面的编号、进度与路径。

```json
{"project":"项目编号","stage":"05_skills_fx","kind":"qc","status":"running","percent":60,"summary":"一觉立绘已排版，待复核其余演出","why":"已比对原版画布，尚未封包与回读","artifacts":["stages/05_skills_fx/layout_01/comparison.png"]}
```

仅当整个阶段完成时才可用 `status=done`，此时省略百分比或填 100。省略状态只写 `kind=done` 也会请求完工。收到进度矛盾提示后按实情改为 `running` 并重发，不能把进度改成 100 来消除报错。

整身角色项目的 05 演出需先完成编码、回读和复核，再用 `studio_attach` 回接。它会显示 `waiting_review`。用 `studio_checkpoint` 送审本版真实证据，复核通过后工坊自动标记 05 完成，无需另报 `done`。新版本不能沿用旧签收。07 最终合包、回读与验收另按 [交付](delivery.md) 执行。

## 本地制作环境

布丁酱按需从云端下载组件，在本机处理图片、制作参考片和提取视频帧。用布丁云生成视频时，无需安装本机视频模型。只看原版、查项目、算预算、讨论方案或尚未选渠道时，不下载任何组件。玩家也可在「创作设置 → 本地制作环境」查看路径和进度。仅需助手接手时，按下面顺序操作。

1. 先查 `tools/list`。调用 `studio_cloud_environment {"action":"status"}`，只检查，不上传、不扣点。精简 MCP 没显示该工具时核对完整 MCP 或同版 CLI 的 `pudding runtime cloud-status`。若两者都没有，提示升级布丁酱并重新连接助手，不要让玩家手工装依赖。
2. 读取 `ready`、`version`、`root`、`download_bytes`、`required_bytes`、`free_bytes` 和 `message`。已就绪直接复用。需要下载时，告诉玩家预计下载量、预留空间和保存位置。磁盘可用量未知不当作零，确实不足时提示清理该盘，不擅自移动或删除项目。项目保存位置与工具目录相互独立。
3. 玩家明确委托使用布丁云制作角色后，缺工具由一名协调者调用 `studio_cloud_environment {"action":"prepare"}`，或使用同版 CLI `pudding runtime prepare-cloud`。两个入口选一个，不为每个项目重复准备或新建授权待办。布丁酱从国内镜像按需取回固定版本，核对哈希，隔离在应用数据目录。无需安装系统 Python、FFmpeg、ffprobe、本机 H3 或 ComfyUI。禁止使用 winget、pip、自行搜索下载源、改系统 PATH 或切换生成渠道。工具准备不授予上传、扣点、安装游戏补丁或投稿权限。
4. 核实 `ready=true` 后运行 `studio_craft {"action":"check"}`，查看 `cpu_missing` 和实际报告。云端分支允许 `h3_ready=false`。图像处理、姿势匹配和复取用托管的 Python、Pillow、NumPy、SciPy、scikit-learn 等组件，以当前版本清单为准。PyAV 负责 H.264 编解码，逐片核对实际时长和帧数。辅助脚本 `scripts/lanes.py`、`scripts/cloud_queue.py`、`scripts/compare_native.py` 用回执 `root` 下的 `python.exe` 绝对路径启动，参数和路径分开传递，建议加 `-X utf8 -B`。文档中的 `python` 只是已核实解释器的简写。无 Shell 时沿用 [MCP 单录](craft-sop.md#布丁云单录)，在授权范围内按取景、返修风险和单价选择排期。
5. 下载中断或客户端切换后先重查 `status`，仍缺组件时通过原通道重试。有校验错误不能跳过。工具准备失败时保留已有项目、定妆、母片和订单，说明卡在哪一步。恢复后从原项目查在途和已完成任务，优先复用，不重发订单。缺组件或 H3 不可用不能作为重复付费的依据。

独立 Buff、语音和其他品类按各自指南检查，不能把角色环境就绪当作这些品类的编码器可用。Buff 另需已获许可的本机 RAD 编码器，语音转码另需支持 libvorbis 的 FFmpeg。
