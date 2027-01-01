# 从一张参考到独立交付

新项目把助手聊天中的参考图与生成的职业定妆分开。按[定妆与首姿检查](art-review.md#从参考到第一帧)实际生图。逐段看首个正式姿势，异常先复取。付费重录前查[同段重录](video.md#同段重录)。

## 明确作品

普通独立角色从已给参考、目标职业、制作范围和本次委托开始。已明确的选择不重复询问。涉及上传或花点先核[项目授权](../../puddingchan/references/hosts.md#云端用点)。玩家默认在对话中选正面，明确允许代选时交助手处理。受托助手负责同款背面、衣料修整、试录、挑帧、四组小样和全套质检。

优先看玩家提供的参考和目标服装，混用不同皮肤会导致整套返工。选角以玩家偏好、辨识度、美术表现和游戏原尺寸可读性为先，用握法、剪影和招牌动作评估穿帮风险。多角色先做默认可并装组合。每个共用槽只放一个默认外观，同槽的高人气替换款独立打包，并注明会影响哪些职业。不要为了等量凑数重复人物。真人或梗角色先听玩家提供的原声、确认经典服装，区分梗来源和实际录音。

## 取证与立项

以下工具名同时适用于 MCP 和 CLI 的 call 子命令。项目字段 project 后续固定。role 是本地工艺工作区中的唯一角色目录名，可用中英文、数字、下划线，换装或重做定妆时另起版本。保留作品表、定妆 SHA-256、原图来源、动作索引和原始时长。例子里的变量由助手用实际查询值替换。

```json
{"id":"hero_v01","job":"从本机查询的职业","subclass":"转职","name":"角色与服装","patch_types":["character"],"reference_image":"参考图绝对路径"}
```

助手使用 CLI 建项时，上例等价于 `pudding studio init hero_v01 --job "从本机查询的职业" --subclass "转职" --name "角色与服装" --type character --reference "参考图绝对路径"`。有图时传本机 PNG、JPG、JPEG、WebP 或 GIF，大小不超过 64 MB。工坊会将副本存入项目的 `context/`。没有图时省略 `reference_image` 或 `--reference`。

总览卡片和项目页眉共用参考图。优先选能清楚看到脸部的单人图，避免用拼版图当封面。已建项目没有登记参考图时，可把已获准的 PNG 参考图作为项目内的 `context/cover.png`，保留原建项记录。没有封面时尝试显示工坊留存的正面定妆图，再缺图就用默认背景。封面仅用于展示，不代表定妆已获确认。

1. `studio_init_project` 后查 `studio_get_status`，核对项目 path 与游戏根分离。工坊可查看进度和产物，无需保持打开。旧项目见[导入与恢复](../../puddingchan/references/import-legacy.md)。
2. 已选布丁云时先按[本地制作环境](../../puddingchan/references/hosts.md#本地制作环境)用 `studio_cloud_environment` 查状态，按需准备。随后运行 `studio_craft {"action":"check"}`，核对 CPU 工具。`h3_ready=false` 不阻塞云端制作，`install_plan` 只用于本机模型规划。以下操作都传 project 和 role。init 按真实 job_id 与帧数匹配制作模板，返回 art_dir 和 config_dir。status 可续查进展。职业别名、共享槽和演出目标不一致时停止检查该项。
3. 用 `studio_craft design` 生成职业画布，已有画布用 `design_refs`。按[分轮定妆](art-review.md#分轮定妆)用 `design_plan` 的完整提示词绘制 DNF 像素角色，[选好正面](../../puddingchan/references/hosts.md#等待玩家决定)再补背面。[云图](art-review.md#云端定妆)用 `bind_design` 关联。本机绘制在 `art_dir/定妆/清单.json` 记录识别点和材质，同编号保存 `候选_1_正面.png`、`候选_1_背面.png`。两路都用 `quantize` 落格，核对原稿和 1 倍图再 `choose`，传整数 `candidate` 和目检依据 `why`。格距异常见[单独复核](art-review.md#只有格距不准时)。
4. 新角色先填六项英文描述再准备动作。用 `studio_craft describe`，见下方示例。已有角色先核对旧描述，逐段确认原职业模板中的服装、左右和动作信息。模板随客户端和职业不同而变化，REP 的动作证据优先。
5. 先按 motion.md 生成和检查真实演出控制，保留重复、停留、远侧、翻转。已有角色模板用 prepare 加两位 segment 单独生成相应片段。新客户端返回的 `cloud_motion.path` 只用于在线控片（120 帧、5 秒）。本地使用完整 124 帧母片。检查错误提示，禁止从母片直接截尾凑时长。单录方形回片见 [单录取景](lanes.md)，原片未贴边时允许从同一份重取。检查动作关键姿态全貌、每次过肩、前后视、左右手、腿色和末势，截图与最终送入编码器的参考视频都要复查。需要背面的片段必须带背面图。没有深度资料时标记“未确认”，不要说已经分层。
6. 依据[复用与选段](video.md#先复用再选单录或三栏)安排本机单录、[布丁云单录](#布丁云单录)或[拼录](lanes.md)。核对回片容器、宽高、解码帧数、时基与素材指纹。`studio_craft land` 传 `segment` 和整数 `seed`。对照原片和时序图后，`select` 用同一参数及 `why` 记录合格段。保留逐帧映射，不覆盖已通过的局部格。
7. compose 带 partial=true 仅做小样，boards 输出总图、脸和武器。gif 带 partial=true 可输出标有“试跑”的前景对照 GIF。先试走路与一个最难动作，再将休闲待机、战斗待机、走路、奔跑各叠原装备连播至少两轮。逐组看身份、换脚、握点、前景遮挡和首尾，另看转身与武器挡手的连续镜头。留本版对照和具体帧位，按[技术复核](../../puddingchan/references/hosts.md#复核与全自动)办完 `02_pilot`，单次录制不能代替四组。全套委托通过后继续，要求先看小样则停在这里。
8. 扩展顺序为通用移动和跳跃、攻击、重心改变、倒地、翻转、变装。每次只填缺失格。正式 compose 不带 partial。原版 LINK 依靠实测映射沿用。若真实分段重合先决定哪个来源是主帧。清点原版总帧数、确切空白、链接和实际画稿，不用填充静止图凑数。
9. boards 后逐张查看，grip 扫描全部可切装备。随后运行 studio_craft 的 front_scan，不传 frames。从原版全画布对比每件装备和身体的连通性，查没有握点标记的文件格、整段刀身分离和细小柄端缺口。按 missing 补齐缺格，按 review_frames 逐武器查看，保留前后证据。**在技术验收前处理遮挡**，避免封包时才返修。detached_frames 查手与装备分离，exposure_frames 查武器从身体或衣料穿出。看过三联图、确认属于漏挡后，用 suggested_front_frames 对照原登记，保留原有帧和排除项，只在本项目 config_dir 的 角色.json 更新「前景层 → 帧」整数数组。原值为“握着的”时必须保留其展开的所有原帧。重做 compose、boards、grip、front_scan 和受影响的 front，核对 uncovered、covered_error 及相邻格，再登记本次检查。不要把漏挡加进豁免。旧版缺少这些字段时，按封包报告的具体帧号补查。零握点异常不等于没有分离，爪尖、特效摆件等提示需目检。改帧后重跑。对握点边缘、前后遮挡和 front_flagged 涉及的格，使用 studio_craft 的 front，传绝对文件格号数组 frames（每批最多 24 格）。逐武器打开原版、基础版、前景版三联图。报告中的 uncovered、covered_error、expected、handle_extra 分别是漏挡、误挡、应挡和握柄附近额外遮盖候选像素。按手指和原版前后关系判断，不能只追求数值归零。逐一复核 flagged、manual、双手、装备边缘和原版看不到握点的帧。修改后重做相关审图和握点。确认全部后才能调用 reviewed，带 seen 数组（依次为“总图”“脸”“武器”）和具体 why。任何新修订都会使旧签收失效。
10. 按[受托复核](../../puddingchan/references/hosts.md#复核与全自动)实审 `04_qc`。通过后核对 `03_body`，用 `studio_craft pack` 取得 `images.body_img` 和 `images.front_img`，按[独立角色交付](../../puddingchan/references/delivery.md#独立角色交付)调用 `studio_build_npk`。另用 `verify`、`gif`、`preview` 核对工艺封包、对比图和预览页，两条链分别留存。

## MCP 填写角色描述

云端新绑默认微调栅格，偏差不超过 5% 且无裁损时直接目检和量化同一候选。出现告警先查原稿与报告，按[重新栅格复核](art-review.md#从原始云图重新栅格)处理，勿把技术校正当新设计再让玩家选。

本节和下一节可直接用桌面端提供的工具完成，不依赖命令行。所有示例沿用同一个项目 id、角色目录 role 和已选定的造型。把示例内容换成真实参考。各工具参数要分别发送。

向 `studio_craft` 发送一次完整的 `describe`。

```json
{"project":"hero_v01","role":"hero_v01","action":"describe","description":{"appearance":"Short brown hair, amber goggles, a dark hoodless cape with a bronze clasp, dark trousers and boots.","pronoun":"She","who":"lantern keeper","perf":"a red-haired performer in a pale uniform","no":"no red hair, no pale uniform, no blue limbs, no weapons","keep":"Keep the goggles, shoulder cape, trouser length and both boots consistent."}}
```

- appearance 写目标角色，pronoun 用 He、She 或 They，who 写英文人物名词。perf 写**控片中原职业**的外观，no 明确排除原职业的发色、服装、武器、深度提示色，keep 写动作变化时仍要保留的饰品、衣摆和鞋等。
- 只填空项，同样内容可续用。某段出现旧服装或缺动作描述时，在 description 中另外加 `"actions":{"04":"Walk to the right, alternating legs. Keep both hands empty."}`，键用本职业的两位段号，值为该段完整英文动作，保留另外六项原文。已写入的冲突内容会被保护，勿覆盖。工具不改动作审核标记。动作仍要逐一复核。
- 本机手工维护的旧工艺角色六项对应 config_dir/描述.json 的“外观、X、who、perf、no、keep”。MCP 不接收此文件路径或任意 JSON 修改请求。

## MCP 本地录制与扩展

1. 调用 `studio_craft {"action":"check"}` 检查 cpu_missing 和 h3_ready，再用 `studio_media {"action":"probe"}` 核对 configured、native_runtime 和 local_parallelism。本地 MiniMax H3 使用 `provider:"comfyui"`。缺运行时按 [宿主配置](../../puddingchan/references/hosts.md) 处理，不擅自切付费通道。
2. 先用 `studio_get_status {"project":"hero_v01"}` 续查审核和在途，再用 `studio_video_budget {"action":"estimate","project":"hero_v01","mode":"local"}` 获取本职业分段。查 segments 总数、solo 的 id 和 label、reused_ids、waiting_ids。首次只估算，不把在途或待审段再次发单。已确定本机路线时按照 [视频预算](video.md) 保存计划。这里 `segment` 是两位数字字符串，勿加 `body:` 前缀。
3. 对每个未准备的目标段调用 `studio_craft`。下例为本机某版男鬼剑的走路。动作段号依实际列表而定。

```json
{"action":"prepare","project":"hero_v01","role":"hero_v01","segment":"04"}
```

查看 report、`studio_get_status` 返回的 stages 中本次控制图及提示，用 `read_image` 检查前后姿势和末势。已准备过的段先查现有任务和修订记录，不反复 prepare 覆盖当前条件。云端的 `cloud_motion.path` 不传给本机。此处仍使用完整本地母片。

4. 调用 `studio_media` 做本机检查。seed 为本次确定的非负整数，段号、角色和种子一路不变。

```json
{"action":"inspect","provider":"comfyui","project":"hero_v01","role":"hero_v01","segment":"04","seed":415}
```

核对 task.name、task.pic2、local_timing、id 和 input_sha256。existing 为真先看旧片。同段在途先查进度。录制时向 `studio_media` 发送同一组参数，把 action 改为 submit 并加入这次返回的 input_sha256。不需要图片地址、视频地址、云端付款或上传参数。

5. 按返回的 id 从 `studio_get_status` 的 media_jobs 查 queued、running、succeeded 或 failed。本机不用 refresh。快照只显示最近 8 条，及时记下段、种子、摘要、id、状态和 output。任务移出列表时按原参数再 inspect，查 existing、在途和旧记录。没有证据时不要重发。参考 [视频与排队](video.md) 处理暂停、旧片或输入冲突。
6. worker 在工艺角色目录保存录像，验帧数、24 fps 和分辨率后将原片副本写入项目 `stages/02_pilot/raw/`。扩展阶段的本地原片也在这里，以 output 为准。succeeded 只表示完成录制。**无需搬片、改名或调用导入**，直接向 `studio_craft` 发送同段同种子的落格请求。若已核实原片 SHA-256 可另传 recording_sha256；input_sha256 是送录条件摘要，不能代替原片摘要。

```json
{"action":"land","project":"hero_v01","role":"hero_v01","segment":"04","seed":415}
```

7. 记录 land 返回的 recording_sha256。由 `studio_get_status` 的 stages[].artifacts 找本次 `审图_…_s415.png` 等实际对照图，用项目 path 加相对路径交给 `read_image`。同段存在多个种子时核对文件名、种子和时间。原片、原画、落格和装备逐帧一致后，才向 `studio_craft` 传相同 project、role、segment、seed，action 改为 select，并写明真实观察的 why。部分通过只传核准的原始文件格 frames。未通过先看下节的 retime，保留合格格。动作实际复核通过后在 `studio_video_budget` 登记相应证据，不能只用 succeeded 抵扣。
8. 举例，若查询到男鬼剑此版共 19 段，先试走路和一个高风险转身或挥砍。常用四组为 01 待机与举拳、03 战斗待机与受击、04 走路、05 跑步。按上文完成部分合成、装备复核和 `studio_checkpoint` 的 02_pilot 送审。用实际对照图、GIF 或审核页作 evidence，控制图、模板和文字记录不能代替。全套委托回读本版 02 为 done 后再按列表扩展，别遗漏 02 抱肩与推掌。四段都已通过则最多剩 15 段，另有通过、在途、待审或复用的段继续扣除。最后全量合成，核对实际覆盖文件格和前景。其他骨架不能照搬这套段号。

## 只换失败帧

若 `land` 或 `retime` 提示某些文件格「无可见像素」，先查提示中的段号、种子与文件格。文件格从零计数，不是原片时间轴帧号。

- **原版素体或原版带装**。先看原职业对应原图、控制图和动作裁窗，空白或窗口错误先查模板，不换种子。
- **候选抠像后或成帧后**。对照该姿势的原片和控制片，看人物是否始终在画面内。人物完整则先查取样窗口、背景与服装近色造成的误抠、裁切或成帧处理。确认人物出画后，才固定镜头、要求全身始终入画并换种子只重录坏段。定点返修仍只复核目标格。旧版仅报 `zero-size array` 时也按这个顺序检查，不能据此判定模型失败。
- 空图报错本次没有新候选，不使用目录中同名旧图当作新结果。首次落格失败时不能直接 `retime`，复取失败则保留原候选和回执。不要复制相邻帧补空格。

先执行 `land` 并保留原片、回执和候选图。实际查看原片、原落格和可用的装备对照。需要改取样点时，在 `select` **之前**用未选候选做 `retime`。整段或单格已选过的种子都不能原地覆盖。若已选，保留原版，先找同一段未入选的其他候选；没有可用备选再按下文补录。不能通过删选用记录、重跑 land 或改写回执解除保护。若无法加载 scikit-learn，先查是否用到了错误的解释器。布丁云角色使用已验证的托管环境，已有手工工艺使用其完整解释器。

用 `studio_craft` 的 `retime` 传 project、role、segment、seed、why，并把对应 `land` 返回的 **land_receipt** 项目相对路径原样传回，省略 recording_sha256。工具核对本项目登记的回执、角色、段号、种子和原片的完整 SHA-256。旧版没有此字段时，可单独传原回执中的 recording_sha256，必须是完整的 64 位十六进制串。格式报错先核对传参，不能认定原片已变。若实片摘要确实不同，停止复取并查清原片来源。不得用当前文件的新摘要覆盖旧证据。

按需传 samples（文件格号字符串映射到原片中心帧的整数）和 shifts（文件格号字符串映射到 [dx, dy] 整数），至少一个非空。从零计数。工具只接受本格在原控制表中的实际区间，包括第二圈，同一连续窗口须足够取中心和两邻帧。它会按原逻辑重算全段的像素相位、色板、时间和配准，把旧候选归档，原片不变。只对指定格作整帧平移，必须有脚底、手或整身共同偏差的证据。校位后重新核手脚，自动评分来自校位前。原来合格的其他格用原片保留。合成后的单格还可与独立复算的 RGBA 做全像素比较。重复 land 会重新计算候选，不能覆盖已确认的复取。

只变种子可保留原条件。确须改提示词时，对已完成的本地单段执行 `studio_media`，action=revise，provider=comfyui，传 project、role、segment、**旧** seed、旧 input_sha256、完整新 prompt 和 why。它归档旧条件与提示词并返回新摘要，不会发单。再换从未用过的种子独立 inspect 及送录。改定妆、控制图或模型需另起版本。不要删除条件标记、强制命中缓存，或抹去已有审核记录。

人物左右腿互换、发型断裂或头盔消失时找到具体文件格。在原片相邻窗口和重复循环中找备选，确认同样有问题才更换种子。先归档旧提示词、控制和原片。修订提示词只描述已核实的差异，明确左右、远近及每个极姿。重新 inspect 绑定新指纹。只生成坏段。完成落格和逐帧复查后，用 `studio_craft` 的 select 加原段号、新 seed、frames（待替换的从零开始的文件格整数数组）与 why。普通完整录像即使尚无整段基准，也能用新版 land 的证据先选合格的部分。用 select 传 frames 和逐格观察，按 selection.selected_slots、selection.missing_slots 区分已选和缺口。先用 compose 加 partial:true 叠装复查。后续仅追加缺口。已有局部选帧时，只有明确决定放弃本段全部局部记录才可不带 frames 并传 replace_partial:true 改选整段。定点片仍须先有整段基准。检查合成后其余目标是否保持原样。若两套都有问题则在项目标明待返工，不靠手绘贴片掩盖。

## 交接输出

每个阶段只向玩家展示一个可直接打开的页面或对比图，列清做了什么、为什么、还缺什么以及能否交付。每批保留 start、end、耗时、重试、选帧来源、修订和异常。预览时序、真实 REP 时序、游戏实测明确区分。

无显卡接续原片见[已有回片](../../puddingchan/references/troubleshooting.md#无显卡接手已有回片)。

## 布丁云单录

适用于只有 MCP、无法运行脚本的助手，或已有本机原片且需要按本批授权转云端补一段。沿用当前角色和项目。先核对[本地制作环境](../../puddingchan/references/hosts.md#本地制作环境)，再查 `studio_get_status`、`studio_video_budget` 与视频订单，核实输入、账号、余额和限额。用 `studio_video` 的 `list` 明传 `project`，可进一步按 `segment` 筛选。分页按账号扫描，`scope.has_more` 为真时即使本页为空也用 `scope.next_offset` 继续查，`account_total` 是账号总数。没准备动作则先 `studio_craft prepare`。若 `cloud_motion.error` 非空，保留母片、核查原因并恢复后复验，不能绕过校验。不要因片段失败换项目或清账。云端和本机有各自的收费与执行约束。

1. `studio_video` 传 `{"action":"body_inspect","project":"my_patch","role":"Hero01","segment":"body:04","stage":"02_pilot"}`。段号按实际，正式本体用 `03_body`。本机自动读取前后定妆、动作与提示词。核对 `ready`、`prompt`、`targets`、`references`、`credits` 和 `input_sha256`。超长时只会将匹配的模板语句缩写，必须核对定妆、动作、握点、远近腿与末势。仍超限时显式传精简过的 `prompt` 再检查。参考片为 120 帧 5 秒，回片另行解码。不得把客户或服务密钥作为参数。
2. 在原授权范围内复用 `decision_id`。保留上一步参数改为 `body_submit`，附 `why`（至少 8 字）、`expected_user_id`、原 `input_sha256`、`upload_approved:true`、`spend_approved:true`、本单报价 `max_credits` 和固定唯一 `idempotency_key`。提交前记下编号。中断先查列表，仅用原单号与原参数恢复。补录另查[同段重录](video.md#同段重录)。
3. 拿到 id 后用 `studio_get_status` 传 `project`、`compact:true`、`cloud_video_id`，后续带上 cursor 与 wait_seconds 等待。任务成功后用 `studio_video` 传 `{"action":"body_take","id":"订单编号","project":"my_patch","role":"Hero01","segment":"body:04","stage":"02_pilot","seed":901}`，seed 仅为本机未使用的录像编号。它只查原单、下载、校验及还原画布，保留原片。若 `hold` 查原片与报告，禁止强行登记或自动再付费。若成功先读 `poses`，检查姿势与末帧，按 `next` 原样调用 `studio_craft` 落格。原片下载成功或工坊登记不代表选用。 核对全片前景与 fit、offset、report。先平移裁窗保持原比例，确实装不下时才缩放保全。依据最后有效停姿及选帧范围核对 ignored_tail，末势未结束不可忽略，原片和有效取帧窗必须保留。
4. 看落格返回的审图与时序图，对每处重点格解释正背、换腿、伸手和握点。先在真实停姿中复取，不能用单帧重绘、镜像或拼贴补齐。余额或玩家指定上限不足时，继续处理已有原片。三栏订单继续按 [逐栏复核](lanes.md) 的独立拆栏步骤办理。
