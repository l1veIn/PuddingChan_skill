# 视频生产、并行与恢复

## 同段重录限制

1. 先查当批成功、在途、未明订单和可复取的原片。以真实动作段为单位，单录与拼录共同计数。原单下载或恢复失败时只处理原单。先看同姿窗口和邻格，能复取就保留旧片。
2. 已成功的每个重复段需要最近成功任务 ID。下载并审阅原片，保留好栏，只改确实无法复取的坏段。`studio_video body_submit` 或 `submit` 传 `retry_from`（上述 ID 去重数组）和 `retry_reason`（至少 12 个有效文字或数字，写明问题格、无法复取的依据和调整）。输入有改动就重新 `inspect`，复用项目 `decision_id` 和当前单价。
3. 0.3.1 对话授权下，改变输入的必要返修直接按已授权范围和剩余额度执行。同一动作段累计至多四次成功且未退款的付费生成，含首录。重复输入、无法证实变化或已到上限时回到原片并处理其他段。不要用更换请求号、分组、段名或项目重复扣点。历史授权提示见[未决订单](troubleshooting.md#未决订单与额度)。

**云端 H3 提示词上限 2000 字符。** 本体单录 `auto_compact` 默认启用，核对 `compaction` 后保持检查和提交参数一致。拼录先用 `studio_video {"action":"compact","prompt":"本次完整提示词"}`，只在本机缩写已知重复句。看 `ready`，再逐栏确认正背、特征、朝向、远近腿、关键姿势、末势和禁止项。仍超长时手动压缩重复约束，保留身份、同步停姿、每栏独有的动作与末势、固定镜头和无声空手要求。改后重查，不覆盖原单或本地母片。

## 调度边界

按[云端环境](hosts.md#云端角色制作环境)准备托管工具，辅助脚本用其 `root/python.exe`。本机单卡串行。多角色由一名协调者按[项目和账号](hosts.md#批量制作与恢复)去重。每任务记录角色、定妆指纹、控片、分段、姿态格、取样窗、正背面、seed、模型、授权范围、输入摘要、时间、订单、栏号、修订原因和审阅者。审核可并行，同一选帧或合包只由一个人写入。

## 布丁云计价

- 按实际授权在布丁云与本机 ComfyUI 间安排。本机不扣布丁点，需已获准使用显卡。有可复用片时先复用。
- 生图调 `studio_generate_image pricing`，视频调 `studio_video pricing`。看 `image_models`、`video_models` 的模型、计费单位和 `credits`。仅同单位 `original_credits > credits` 时可展示折扣，优先用 `discount_label`。折扣说明不参与扣点。
- 估算用 `studio_video_budget` 的 `video_price`、`per_job` 与剩余条数。视频与生图分项估，按[同一项目授权](hosts.md#项目预算)合并核账。下单用本次 `inspect` 或 `body_inspect` 的 `credits`。价格未知、账号或计费条件变化、超额先停新增。实扣查订单和钱包，在途占额单列。

## 预算与复用

试录前、收片后或计划变化时用 `studio_video_budget` 更新。它只检查预算和记录计划，不下单。按职业用 `pilot_ids` 核对小样。四组带装通过[技术复核](hosts.md#复核与全自动)后才按委托扩展。

1. `{"job":"男鬼剑","mode":"cloud","reserve_percent":0}` 查骨架、`trios`、`solo` 和 `warnings`。建项后 `{"action":"configure","project":"my_patch","mode":"mixed","reserve_percent":20}` 保存本次安排。示例比例仅影响预估。`cloud` 全云端，`mixed` 云端拼录加本机单录，`local` 本机单人单段。
2. 传 `project` 和已核实的 `expected_user_id` 对账。`spent` 为同账号同项目成功视频实扣，`pending` 为在途或未决预扣，`refunded` 为已退，`usage_status` 标明账单可用性。此处 `remaining_credits` 估算待录本体及预留，项目可用额度另读授权回执。空值不可记零。
3. `studio_video` 的 `project` 使用 `project.json` 中的稳定 id，`segment` 用本版两位段号，单录如 `body:01`，按左中右拼录如 `body:18+03+04`。技能另标。`reused_ids` 已通过，`waiting_ids` 在途或待审，均不重复提交。查最新 `trio_ids` 与 `repacked_ids`，复核同朝向取景和握点再试拼一组，不能重复录已通过的栏。
4. 按段记录目检结果。`accepted` 附项目内实际对照图或记录，相对路径、非空、最大 8 MB，指纹失效后重新审。`review` 待审或可复取，`redo` 只重估确认原片无法修复的坏段，回片即转待审。`auto` 移除本段人工决定。更换定妆另存工艺版本，不能借此重置授权。

```json
{"action":"configure","project":"my_patch","review":"已看同屏叠装备对照，左栏通过，中栏等复查，右栏原片缺末势","items":[{"segment":"18","state":"accepted","evidence":"stages/04_qc/lane18.json"},{"segment":"03","state":"review"},{"segment":"04","state":"redo"}]}
```

5. 区间 `lower_credits` 到 `upper_credits` 按 `range_note` 解释。低值为首轮通过，高值按每组三栏补一栏、每四条单录补一条向上取整，与自选预留取较大值。混合模式的本机返修看 `scenario_local_retries`。`full_retry_credits` 另估全段各补一次。`base_credits` 和 `reserve_credits` 分项列出。区间只描述场景，不能当作授权上限。

### 先复用，再选单录或三栏

1. 先查 `retime_first_ids` 与原单，优先复取同姿时窗和已录版本。待审或在途不再派单。按取景、握点、身份和动作风险自行选三栏或单录，对比 `base_credits`、`all_single_credits` 和 `extra_for_singles` 留档。授权渠道和额度内不因拆组反复询问，超范围则停相关段。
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
2. studio_media 用 action=probe。provider=comfyui，action=inspect，传 project、role、segment 和整数 seed，取得 input_sha256、task、existing、gpu_busy。核实后将相同参数和指纹用于 submit。记录 id，提交进程退出后由 EXE 子进程运行，工坊从实际步骤更新排队、编码、采样、出视频和回片；百分比是阶段标记。完成后对照实际解码帧数、时长、分辨率、首尾和循环。成功只说明回片，未进入选帧验收。
3. 本机同一个 Windows 账号内的新版布丁酱工坊共享一张卡的执行锁，任务进程退出才释放。旧客户端、外部软件、不同账号有独立占用记录，先核实设备与其余队列，仍由同一协调人安排先后。大批量编译、链接、量化与本地视频错峰，检查物理和可提交内存的两项余量。采样阶段显示的是阶段百分比和本段累计时间，不能据此推断超时。内存保护暂停时先收缩其他负载，保留缓存，由工坊按原编号自动续录，不能调低保护线。记录重试次数和端到端耗时。
4. 多段可用 scripts/queue.py。给它独立的 JSON 数组计划，每项有 project、role、segment（两位字符串）、seed。先用 `python scripts/queue.py <计划文件> --exe <绝对路径>` 核对，不提交。在计划中补对应 input_sha256 和 review，只有真实试录段才写 scope=pilot，已签收扩展用 scope=body。加 --run 后走同一个 MCP，旁边写 .events.jsonl。计划目录放 pause.flag 可停新增。脚本不会自动签收、重录、付费或改正式选帧。恢复用同一计划和账本；长项目如近期列表查不到旧任务，先对照完整工坊历史和文件哈希。
本机检查返回 existing=false 仅说明当前任务没有匹配指纹的成片。若 blocked_reason 非空，先核对同段云端原片、输入指纹和缓存，保留原片与回执，已合格的不再录。需要返修时用独立工艺版本，切勿删除缓存、伪造输入标记或盲目重试。

5. 单卡共享锁控制并发。一段最多尝试三个不同种子，不要连续撞同一种错误。实际录过的种子按账本计次，只有没有独立录制记录、与原片 SHA-256 相同的复取副本才合并。不得删除或篡改账本。旧工艺仍可能按文件名计数，使用新版独立工作区。遇到中断先核实进程、锁、原始录像与输入标记。状态未知时先保留。只有确认没有在途任务才允许人工诊断残留锁。worker.log、decode.txt、录制记录和审图保留。长时间没有变化不等于已失败。

### 只有一个姿势反复拍错

先查真实控片和各候选对应的定格窗口，能复取就按 [只换失败帧](craft-sop.md) 处理。若原片全都错在同一格、整段其余动作已选作基准，可以在本地用 `studio_media` 返修一个文件格。只适用于本项目已选整段、原母片 124 帧且目标有效窗口唯一的本体任务。这个选项仍需一次完整的本机推理。仅返修一个文件格，不生成新的全段候选，不上传或消耗云点。

1. 传 `action=inspect`、`provider=comfyui`、原 project、role、两位 segment、未用过的整数 seed、从零起算的整数 `focus_frame` 和完整英文 `prompt`。文件格 108 对应界面第 109 帧。提示词按真实控片描述单个姿势、左右遮挡、手腕相对腰带的位置、完整定妆、空手、脚底、固定机位和静止背景。别要求演完整个动作，别把被身体遮住的手写成往镜头前伸。
2. 核对 `focus.frame`、`focus.center`、本机可用性、已有回片及阻塞提示。center 是原控片该姿势有效窗口的中心帧。工坊只在本地编码时重复这张完整人偶输入，保留原画幅、远近肢体提示、头脚和母片文件。用相同参数和新 `input_sha256` 提交 `action=submit`。工单、条件和录制次数按段内目标格隔离，仍受本地锁及录制上限约束。不要和原全段共用种子或用云端提交。
3. 回片后正常用 `studio_craft land` 传原段号和新种子，不另传 focus_frame。结果应只含一格。需要复取时用该版 land_receipt，samples 与 shifts 只指定同一个文件格。复查通过后调用 `select` 并传单元素数组，如 `frames:[108]` 和真实依据。禁止整段选用。合成后复查前后格、握持、脸、衣摆、脚底及其他格是否保持原样。仍不符合就保留原版并标注待修，不用手贴或移动刀柄迁就人物。
4. 需要修订定点提示词时，保留原 project、role、segment 和 focus_frame，换一个全新 seed，直接用新的完整 prompt 再次 inspect。核对新摘要和 blocked_reason 后，同参带新摘要 submit。不要调用全段 revise。相同输入反复 inspect 不发单、不占次数。不同提示词使用独立的编码缓存，旧目录和旧片留作对照。同格所有版本（含旧版、已进入采样的中断任务）合计最多三次，改写提示词不会重置额度。达到上限后只复核、复取已有片或标注待修。

## 本地动态 Buff 和觉醒演出

这条路线只用本机 ComfyUI 和 H3。只接受同一项目中已成功且已保存原图的生图回执。可直接用 MCP 完成，不需要助手启动命令行。没有可核对的原图或本地模型环境时先说明缺项，不自动切到付费视频。这里的动画不计入角色本体动作预算。

1. 用 `studio_get_status` 核对目标项目，用 `studio_generate_image` 的 `list` 确认已成功的图片编号、原图和 SHA-256。先看图是否与这次要做的演出相符，核对构图、姿势和留白。不要传其他工程的文件路径、视频或网址。
2. 调 `studio_media` 离线核对一次。下面为格式示例，替换实际项目、图片编号和动作描述。演出用 `performance` 区分 `buff` 和 `awakening`。不传本体的 `role` 与 `segment`。

```json
{
  "action":"inspect",
  "provider":"comfyui",
  "project":"hero_v01",
  "performance":"awakening",
  "image_job_id":"<本项目保存原图的 aiimg_ 编号>",
  "prompt":"保持参考图中的面部和服饰，镜头固定。先压低肩膀蓄力，抬手挥出光刃，衣摆和发梢跟随惯性回落。末尾保持完整收势。",
  "background":"scene",
  "ratio":"16:9",
  "frames":73,
  "seed":17001
}
```

3. `scene` 保留场景，`green` 或 `blue` 请求纯色底，按人物、武器和发光颜色避开同色。纯色底是生成要求，仍要复查反光和边缘。比例可用 `16:9`、`9:16`、`1:1`。原生无声 24 fps，73 帧约 3.04 秒，124 帧约 5.17 秒。短片较易来不及收势，动作多时优先 124 帧。两者均不从本体取帧，也不填补静态尾帧。
4. 看 `ready`、`existing`、`blocked_reason`、`gpu_busy` 和实际 `task`。已有同单用 `refresh` 查进度。首次任务仅在可用且获准使用本机显卡时保留原参数，把 action 改为 `submit`，另外传检查返回的完整 `input_sha256`。不要把返回的增强提示词或 task 对象覆盖原输入。修改图片、动作、镜头、比例、种子或帧数后重新检查。锁忙时先等在途任务结束，勿换目录、删除锁或重复提交。
5. 调 `studio_media` 查进度，传 `{"action":"refresh","provider":"comfyui","project":"hero_v01","id":"<返回的 fx- 工单编号>"}`。完成后检查 `status=succeeded`、`output` 和 `result.sha256`。无声视频在 `stages/05_skills_fx/raw/`，回执在 `run/media/<id>/result.json`。纯色底另看 `key_border_min`，表示所有帧里最低的边缘主色占比，不代表已经抠干净。
6. 使用 `studio_layers` 的 [sequence](extras.md) 前先核对工具定义、真实演出目标、层序和时间窗口。用本地回片的 `id` 填 `job_id`，用 `result.sha256` 填 `source_sha256`。不要填图片编号或提交前的输入摘要。绿幕、蓝幕选同名 `keying`，完整背景需经核实后明确设定羽化宽度。分别检查首尾、脸、手、服装连贯性、纯色残边和遮挡。技术回读只证明帧率、帧数、分辨率、音轨和摘要通过。未实际看过的标明待复核，不可视为通过，不直接安装或上传。

## 布丁酱视频任务

先看工具列表和账号权限。有权限时用 `studio_video` 或同版 CLI 的 `pudding call studio_video`，标准输入为 UTF-8 JSON。沿用布丁酱登录态，禁止将令牌或供应商密钥传给工具。不可用时先离线备料，不能自行改走另一个付费渠道。

1. 用 `{"action":"list","project":"my_patch","limit":50,"offset":0}` 查旧单。按 `scope.has_more` 和 `scope.next_offset` 翻页至结束，空页也要检查。按项目、段和本地记录核实是否已有结果。首次仅做已确认定妆的一条小样。
2. 用 `{"action":"inspect","project":"my_patch","segment":"body:01","prompt":"固定镜头，全身入画，按参考视频完成本段动作","duration":5,"ratio":"1:1"}` 检查本机素材与当前云端价格。实际试录补齐 `images`、`videos` 数组中的本机绝对路径，首尾帧模式用 `first_frame` 和可选的 `last_frame`，与参考视频互斥。记录 `input_sha256`、`credits` 和字节数。收费看布丁点，时间和字节数另列。
3. 核实本项目有效上传与付费授权后，保留原输入，将 action 改成 `submit`，带 `decision_id`、原 `input_sha256`、本单现价 `max_credits`、`upload_approved=true`、`spend_approved=true` 和 `expected_user_id`。每个新动作生成独立的 `idempotency_key`（如 UUID），发送前落盘。结果未知先查列表，只用原编号和完全相同的输入恢复，禁止换新编号重发。
4. 记录返回的 `id`，用 `refresh` 和该 id 看进度。服务端排队递补，预扣、等待、处理中都按在途记账。提示 `needs_input` 时用原参数原编号恢复。明确撤单才用 `cancel`，确认退款后再释放预算。成功用 `download` 取回对应 id 的成片，校验并登记工坊，再选帧和目检。下载失败只重取原片。
5. 断网、账户切换、余额不符或扣点未决时暂停新增，回到原账号查清原单。

## 布丁云并行队列

使用同版 `scripts/cloud_queue.py` 和布丁酱 MCP，一名协调者管理同账号窗口。每项目单独一个计划、账本和派单进程。本机单卡另用 `scripts/queue.py`。同一原段不在两边重复排队。

采用[对话授权](hosts.md#项目预算)时，玩家手选与助手代选的云端计划都在下方 `--run` 另加 `--autopilot`。每行复用本项目、同账号、同一 `decision_id`，`max_credits` 取本单实时报价。脚本用 `studio_decision get` 核对原授权，不能领新额度。暂停、超限、授权不符或接单不明时保留原账本，用 `--refresh` 回收已确认订单，不整批重跑。

1. 用 UTF-8 JSON 数组列出本批任务。每行有 `project`（原工坊项目 ID）和 `segment`。单录填 `body:04` 这样的原段与 `role`（原工艺角色），可传已复核的 `prompt`。三栏填 `body:18+03+04` 这样的原段顺序、`pack`（按[交接](lanes.md)核验的拼录目录绝对路径）和 `pack_sha256`（打包回执的 manifest 摘要）。不使用旧计划发新单。首次试录单独用一行 `scope="pilot"`。其余所需小样按[单录流程](craft-sop.md#布丁云单录)补齐，核实 `02_pilot` 已通过且有全套委托后才排常规任务。
2. 先由助手运行 `python scripts/cloud_queue.py 计划文件 --exe 同版pudding.exe绝对路径` 检查素材和当前价格，不上传、不扣费。复核素材、时序、分栏、提示词、实际输入和云端报价。已合格、待审、分派给本机或返修待审分别用 `state` 的 `accepted`、`awaiting_review`、`assigned_local`、`repair_review` 排除。先复取已有片，确实缺片的返修按上节逐单核验原授权，已覆盖的无需另问。
3. 每个新任务记录 `input_sha256`、`review`（至少八字的检查与云录依据）、`expected_user_id`、唯一稳定的 `idempotency_key`（如 UUID）及已获准的单笔布丁点上限 `max_credits`。保存计划后不得更换请求编号。取得本批材料上传与支出许可，再加 `--run --upload-consent --spend-consent --limit 本计划点数上限 --window 在途窗口`。此限额只控制本计划，不能代替逐项目授权。默认窗口为 1，之后按实际允许并发和队列状况调整。遇限流先暂停新增。
4. 队列会核对同项目云单、试录签收和计划总额，逐单重查素材与报价。与计划同名且改后缀为 `.pause` 的文件会暂停新增。中断用原计划加 `--refresh`，只查有编号的旧单和下载结果。丢失接单回执时先按上节核对订单，禁止换编号重试、清空 `.cloud.jsonl` 或改名绕过预算。发生未明预扣时保留占额。
5. `awaiting_review` 只表示原片已下载并核对摘要。单录按[布丁云单录](craft-sop.md#布丁云单录)使用 `body_take` 还原画布，三栏按[拆栏流程](lanes.md#3-逐栏拆片和复核)逐栏检查。CPU 复核可与后续录制并行。不同帧率和画布的云片不可只改文件名当成本地片。

## 返工决策

回片逐栏目检。接触点错开先查整帧原点、取样窗和相位。动作、末势、装备或身份确实缺失时，保留相邻合格栏和已通过的局部格。按[复取与选用](art-review.md#先看取样再决定是否花点补录)逐帧记录覆盖。
