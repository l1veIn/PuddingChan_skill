# 视频生产、并行与恢复

## 同段重录

先看原片，能重新取帧就复用。需要新版本时，同条件重拍或修改输入后重新检查，用新请求号提交。网络重试沿用原号和原参数查单。

**云端 H3 提示词上限 2000 字符。** 本体单录 `auto_compact` 默认启用，核对 `compaction` 后保持检查和提交参数一致。拼录先用 `studio_video {"action":"compact","prompt":"本次完整提示词"}`，只在本机缩写已知重复句。看 `ready`，再逐栏确认正背、特征、朝向、远近腿、关键姿势、末势和禁止项。仍超长时手动压缩重复约束，保留身份、同步停姿、每栏独有的动作与末势、固定镜头和无声空手要求。改后重查，不覆盖原单或本地母片。

## 调度边界

按[本地制作环境](../../puddingchan/references/hosts.md#本地制作环境)准备托管工具，辅助脚本用其 `root/python.exe`。按[项目和账号](../../puddingchan/references/hosts.md#批量制作与恢复)去重，同一选帧或合包一次只由一人写入。

## 布丁云计价

- 按实际授权在布丁云与本机 ComfyUI 间安排。本机不扣布丁点。有可复用片时先复用。
- 生图调 `studio_generate_image pricing`，视频调 `studio_video pricing`。看 `image_models`、`video_models` 的模型、计费单位和 `credits`。仅同单位 `original_credits > credits` 时可展示折扣，优先用 `discount_label`。折扣说明不参与扣点。
- 用 `studio_video_budget` 估算剩余动作，生图另计。下单用 `inspect` 或 `body_inspect` 的 `credits`，实扣看钱包。

## 预算与复用

试录前、收片后或计划变化时用 `studio_video_budget` 更新。它只检查预算和记录计划，不下单。按职业用 `pilot_ids` 核对小样。四组带装通过[技术复核](../../puddingchan/references/hosts.md#复核与全自动)后才按委托扩展。

1. `{"job":"男鬼剑","mode":"cloud","reserve_percent":0}` 查骨架、`trios`、`solo` 和 `warnings`。建项后 `{"action":"configure","project":"my_patch","mode":"mixed","reserve_percent":20}` 保存本次安排。示例比例仅影响预估。`cloud` 全云端，`mixed` 云端拼录加本机单录，`local` 本机单人单段。
2. 传 `project` 和 `expected_user_id` 对账。`spent` 为视频实扣，`pending` 为在途预扣，`refunded` 为已退。这里的 `remaining_credits` 是待录费用估算。
3. `studio_video` 的 `project` 使用 `project.json` 中的稳定 id，`segment` 用本版两位段号，单录如 `body:01`，按左中右拼录如 `body:18+03+04`。技能另标。`reused_ids` 已通过，`waiting_ids` 在途或待审，均不重复提交。查最新 `trio_ids` 与 `repacked_ids`，复核同朝向取景和握点再试拼一组，不能重复录已通过的栏。
4. 按段记录目检结果。`accepted` 附项目内实际对照图或记录，相对路径、非空、最大 8 MB，指纹失效后重新审。`review` 待审或可复取，`redo` 只重估确认原片无法修复的坏段，回片即转待审。`auto` 移除本段人工决定。更换定妆另存工艺版本，不能借此重置授权。

```json
{"action":"configure","project":"my_patch","review":"已看同屏叠装备对照，左栏通过，中栏等复查，右栏原片缺末势","items":[{"segment":"18","state":"accepted","evidence":"stages/04_qc/lane18.json"},{"segment":"03","state":"review"},{"segment":"04","state":"redo"}]}
```

5. 区间 `lower_credits` 到 `upper_credits` 按 `range_note` 解释。低值为首轮通过，高值按每组三栏补一栏、每四条单录补一条向上取整，与自选预留取较大值。混合模式的本机返修看 `scenario_local_retries`。`full_retry_credits` 另估全段各补一次。`base_credits` 和 `reserve_credits` 分项列出。区间只描述场景，不能当作授权上限。

### 先复用，再选单录或三栏

1. 从 `retime_first_ids` 查可复用的同姿窗口。按取景和动作难度选三栏或单录，参考 `extra_for_singles` 比较差价。
2. 对 `lane_advice` 按组看 `ids`、`checks` 和 `reason`。这是基于动作模板的提示，不能替代真实定妆、取景、握点或深度复核。以下状态仅影响建议和预估，无自动支付或签收。

| 状态 | 处理 |
|---|---|
| `trial` | 同条件下优先试一组。核实同一角色、同一套定妆、同一正背模式和没有重复任务，合格后按实际证据登记。 |
| `review` | 转面、持械、换腿、衣摆或短停姿需要先看图。默认仍按单录估，不能因为有三个段就拼。 |
| `solo` | 持械同时转面、换腿或贴边等情况优先单录。保留现有合格素材，只补真正缺失的段。 |
| `planned` | 已在计划中的拼录组仍有需复核项。保留栏序，按清单逐栏复查。 |

3. `candidates` 包含不同风险的备选。只有当前可用、互不重叠的 `trial` 计入 `opportunities` 及 `expanded:true` 新增试算。已确认分组不被自动替换，仅本机模式不拼。需要实际采用时，复核后另行 `configure`。
4. 回片后按 [逐栏复核](lanes.md#3-逐栏拆片和复核) 看控片、回片与原装备。高贴合仍可能正背颠倒。长袍遮腿也可能造成低分。倒立时人物轮廓下缘可能是头发。复核朝向、标记、发型和脚底，再判定是否真缺姿。只有已确认原片不能修复的段才登记 `redo`。查 `redo_ids` 并核对当批限额，单独补坏段。新单在途或回片待审即暂停。禁止单帧重绘、镜像和贴补。
5. 按实际支持的 768P 单价评估首录与补录成本。同输入下比较原生输出，不能把供应商积分或缩小图当作玩家实际花费。

## 同一套动作，分别准备云端和本地输入

- 先做 [动作控制片](motion.md)。云端常规段仍采用同一定妆、同一角色的 [横版三栏](lanes.md)，沿用姿态、深度提示和逐栏挑帧。使用 `cloud_motion`，控片必须是 120 帧、24 fps、无声，视频流和容器均为 5.000 秒。输出请求仍填 5 秒，`duration` 不能证明输入时长。非工坊的短素材无需拉长。
- 布丁云 `studio_video` 的 `inspect` 与 `body_inspect` 返回 `references`。逐条核实 frames、seconds、sha256、retimed，原图、动作段与首尾也要确认。托管环境用 PyAV 验证视频时长和真实解码帧数，兼容旧手工环境的 ffprobe。旧版 124 帧无声控片在本机检查重复定格并全程重排，核对首尾姿态。其他超长或异常参考片应拆段或从姿态表重导，禁止截尾。输入变化应重做离线 inspect 和必要的授权核价，已在途的订单仍按原编号查询。
- 本地 `provider=comfyui` 保持单人单段，选 `motion` 母片。H3 会先按输出帧数限制输入，再把参考片向下裁至 `5+17k` 帧。124 原样入模。若只有 120 帧，布丁酱在编码前仅在末端追加 4 帧末姿，否则会只剩 107 帧。72 补到 73，48 补到 56。不要在 ComfyUI 中直连未对齐短片。检查 `inspect.local_timing`，要求 source_frames + pad_frames = model_frames，model_frames 满足上式且不大于 output_frames。旧客户端缺少此回执时先升级，勿绕行裸脚本。
- 只补模型输入。禁止复制末帧伪造回片、延长目标动作或挪动挑帧时窗。核对真实回片的首尾、最后几次停姿和原装备。发现历史截尾先查原片，确无末势才单独返工该段。不要将旧条件缓存直接复用到已补齐的任务。中断时仅通过工坊用原任务和种子恢复。

## 本机单角单段

查询本体进度时，`studio_media` 传 `{"action":"refresh","provider":"comfyui","project":"hero_v01","id":"<submit 返回的 local- 工单编号>"}` 即可，不用重复传 role、segment 或 seed。也可用 `studio_get_status` 传 `{"project":"hero_v01","media_job_id":"<同一工单编号>","wait_seconds":35}` 等待更新。只有确认回片成功后才用 `studio_craft land` 做落格，不用落格代替查询。

1. 先按 motion.md 取得真实序列或核对兼容模板，按 craft-sop.md 准备控制片，带深度的控制片逐帧复核。固定镜头、全身、背景、色板和控片各姿态时窗。提示词分别描述定妆、原版外形排除项、朝向、动作节奏、循环和关键停姿。背身频繁时给背面图，动作拥挤时按完整受力拆组。
2. `studio_media` 用 `provider=comfyui`。用 `inspect` 核对 project、role、segment 和整数 seed，带相同参数与 `input_sha256` 提交 `submit`。按返回的 id 查进度，回片核对实际帧数、时长、首尾和循环。
3. 批量用 `python scripts/queue.py 计划文件 --exe 同版pudding.exe绝对路径` 检查 JSON 数组。逐项补 input_sha256 和 review，加 `--run` 执行。中断沿用原计划与 .events.jsonl，放置 pause.flag 可停新增。

### 只有一个姿势反复拍错

只错一格时先[复取原片](craft-sop.md)。也可用本机 `studio_media` 定点修正已有动作中窗口唯一的一格，消耗一次本机推理。

1. 传 `action=inspect`、`provider=comfyui`、原 project、role、两位 segment、未用过的整数 seed、从零起算的整数 `focus_frame` 和完整英文 `prompt`。文件格 108 对应界面第 109 帧。提示词按真实控片描述单个姿势、左右遮挡、手腕相对腰带的位置、完整定妆、空手、脚底、固定机位和静止背景。别要求演完整个动作，别把被身体遮住的手写成往镜头前伸。
2. 核对 `focus.frame` 和 `focus.center`。用相同参数和新的 `input_sha256` 提交。本机编码会重复目标姿势的完整人偶输入，保留原画幅、肢体提示和母片。
3. 回片后正常用 `studio_craft land` 传原段号和新种子，不另传 focus_frame。结果应只含一格。需要复取时用该版 land_receipt，samples 与 shifts 只指定同一个文件格。复查通过后调用 `select` 并传单元素数组，如 `frames:[108]` 和真实依据。禁止整段选用。合成后复查前后格、握持、脸、衣摆、脚底及其他格是否保持原样。仍不符合就保留原版并标注待修，不用手贴或移动刀柄迁就人物。
4. 调整定点提示词时保留 project、role、segment 和 focus_frame，换新 seed，带完整 prompt 重新 inspect 并提交。

## 本地动态 Buff 和觉醒演出

本机 ComfyUI 和 H3 可直接使用项目参考画。

1. 看本项目已授权参考画的构图、姿势和留白。也可用本项目已保存的生图回执编号。
2. 调 `studio_media` 离线核对一次。下面为格式示例，替换实际项目、图片编号和动作描述。演出用 `performance` 区分 `buff` 和 `awakening`。不传本体的 `role` 与 `segment`。

```json
{
  "action":"inspect",
  "provider":"comfyui",
  "project":"hero_v01",
  "performance":"awakening",
  "image_job_id":"project_reference",
  "prompt":"保持参考图中的面部和服饰，镜头固定。先压低肩膀蓄力，抬手挥出光刃，衣摆和发梢跟随惯性回落。末尾保持完整收势。",
  "background":"scene",
  "ratio":"16:9",
  "frames":73,
  "seed":17001
}
```

3. `scene` 保留场景，`green` 或 `blue` 请求纯色底，按人物、武器和发光颜色避开同色。纯色底是生成要求，仍要复查反光和边缘。比例可用 `16:9`、`9:16`、`1:1`。原生无声 24 fps，73 帧约 3.04 秒，124 帧约 5.17 秒。短片较易来不及收势，动作多时优先 124 帧。两者均不从本体取帧，也不填补静态尾帧。
4. 核对 `task`，已有任务用 `refresh` 查进度。首次提交保留原输入，把 action 改为 `submit` 并附 `input_sha256`。修改素材或参数后重新检查。
5. 调 `studio_media` 查进度，传 `{"action":"refresh","provider":"comfyui","project":"hero_v01","id":"<返回的 fx- 工单编号>"}`。完成后检查 `status=succeeded`、`output` 和 `result.sha256`。无声视频在 `stages/05_skills_fx/raw/`，回执在 `run/media/<id>/result.json`。纯色底另看 `key_border_min`，表示所有帧里最低的边缘主色占比，不代表已经抠干净。
6. 使用 `studio_layers` 的 [sequence](../../puddingchan/references/extras.md) 前先核对工具定义、真实演出目标、层序和时间窗口。用本地回片的 `id` 填 `job_id`，用 `result.sha256` 填 `source_sha256`。不要填图片编号或提交前的输入摘要。绿幕、蓝幕选同名 `keying`，完整背景需经核实后明确设定羽化宽度。分别检查首尾、脸、手、服装连贯性、纯色残边和遮挡。技术回读只证明帧率、帧数、分辨率、音轨和摘要通过。未实际看过的标明待复核，不可视为通过，不直接安装或上传。

## 布丁酱视频任务

先看工具列表和账号权限。有权限时用 `studio_video` 或同版 CLI 的 `pudding call studio_video`，标准输入为 UTF-8 JSON。沿用布丁酱登录态，禁止将令牌或供应商密钥传给工具。不可用时先离线备料，不能自行改走另一个付费渠道。

1. 用 `{"action":"list","project":"my_patch","limit":50,"offset":0}` 查旧单。按 `scope.has_more` 和 `scope.next_offset` 翻页至结束，空页也要检查。按项目、段和本地记录核实是否已有结果。首次仅做已确认定妆的一条小样。
2. 用 `{"action":"inspect","project":"my_patch","segment":"body:01","prompt":"固定镜头，全身入画，按参考视频完成本段动作","duration":5,"ratio":"1:1"}` 检查本机素材与当前云端价格。实际试录补齐 `images`、`videos` 数组中的本机绝对路径，首尾帧模式用 `first_frame` 和可选的 `last_frame`，与参考视频互斥。记录 `input_sha256`、`credits` 和字节数。收费看布丁点，时间和字节数另列。
3. 核实本项目有效上传与付费授权后，保留原输入，将 action 改成 `submit`，带 `decision_id`、原 `input_sha256`、本单现价 `max_credits`、`upload_approved=true`、`spend_approved=true` 和 `expected_user_id`。每个新动作生成独立的 `idempotency_key`（如 UUID），发送前落盘。结果未知先查列表，只用原编号和完全相同的输入恢复，禁止换新编号重发。
4. 记录返回的 `id`，用 `refresh` 和该 id 看进度。服务端排队递补，预扣、等待、处理中都按在途记账。提示 `needs_input` 时用原参数原编号恢复。明确撤单才用 `cancel`，确认退款后再释放预算。成功用 `download` 取回对应 id 的成片，校验并登记工坊，再选帧和目检。下载失败只重取原片。
5. 断网、账户切换、余额不符或扣点未决时暂停新增，回到原账号查清原单。

## 布丁云并行队列

每个项目一份 UTF-8 JSON 数组。用 `python scripts/cloud_queue.py 计划文件 --exe 同版pudding.exe绝对路径` 检查素材和报价。

1. 每行填 project、segment。单录如 `body:04`，附 role、可选 prompt。三栏如 `body:18+03+04`，附[拼录目录](lanes.md) pack 和清单摘要 pack_sha256。小样标 `scope="pilot"`。
2. 核对后补 input_sha256、review（单录至少 8 字）、expected_user_id、项目 decision_id、稳定唯一的 idempotency_key 和单笔现价 max_credits。已有[云端委托](../../puddingchan/references/hosts.md#云端用点)时加 `--run --autopilot --upload-consent --spend-consent`。按需指定并行数 `--window`，玩家指定批次限额时加 `--limit`。
3. 同名 .pause 文件暂停新增。中断后用原计划加 `--refresh` 核单取片，未接单再用原参数和原编号 `--run`。
4. `awaiting_review` 只表示原片已下载并核对摘要。单录按[布丁云单录](craft-sop.md#布丁云单录)使用 `body_take` 还原画布，三栏按[拆栏流程](lanes.md#3-逐栏拆片和复核)逐栏检查。CPU 复核可与后续录制并行。不同帧率和画布的云片不可只改文件名当成本地片。

## 返工决策

回片逐栏目检。接触点错开先查整帧原点、取样窗和相位。动作、末势、装备或身份确实缺失时，保留相邻合格栏和已通过的局部格。按[复取与选用](art-review.md#先看取样再决定是否花点补录)逐帧记录覆盖。
