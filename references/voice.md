# 按本机事件制作角色语音和独立音效

先核实玩家允许本期原声用于哪些操作。决定角色、语言、职业、转职与实际改动范围。整身共用的职业也可能有独立声库，通用攻击、跳跃、死亡等会影响同职业其他转职。仅替换选定转职时，保留项要明确标注。立项、查库、编码和打包均可离线完成。试听发布、在线处理和分发另核授权。

## 先分清人声与音效

- 台词、喊声、受击语音按本机 `audio.xml` 标为 VOICE 且实际存在于该职业声库的路径制作。随机组或多段技能中，逐条判断事件类别，不凭技能名一次替换整串声音。
- 刀剑碰撞、枪声、爆炸等先用 `dnf_replay_inspect` 标记所在录像、声音事件、触发时刻与分支，按原版 XML 和声音包核实实际类型。纯 EFFECT、UNINTERRUPTED_EFFECT 不计入角色语音覆盖率。若同一路径同时被 VOICE 和效果引用，核对 `effect_aliases` 和共享范围后再决定是否替换。
- 人声走下方角色语音工序。纯音效走本节独立本地工序。`voice` 对应角色语音，`fx` 对应图像特效，均不可代替音效类目。Buff BK2 保持无音轨。

## 独立音效

1. 只处理刀声、枪声、爆炸或环境音，用 `studio_init_project` 建 `patch_types=["sfx"]` 的独立项目。全局音效用 `job="global"`。技能绑定音效先查实际职业、技能回放和声音分支。已有项目续作不改类型。
2. `dnf_replay_inspect` 逐页取 `sound_events` 的 ms、sound_id、ogg_path。按原始 `audio.xml` 复核随机与多段，标出同一路径跨技能、跨转职、怪物、UI 或人声共用的情况。用 `dnf_audio_list` **只传 keyword，不传 job** 查通用音效，避免按角色声库过滤掉效果。无回放时明确现场证据来源。
3. 纯音效用 `studio_sfx`，下例是一查一做。先用实际事件或路径关键字查 targets，超过 40 个候选继续收窄。替换路径必须按返回的目标核实，不能直接复制示例。

```jsonl
{"action":"inspect","project":"blade_sfx","keyword":"实际音效关键字"}
{"action":"build","project":"blade_sfx","revision":"fx01","replacements":[{"target":"sounds/实际路径.ogg","ogg":"stages/06_voice/fx01/hit.ogg"}]}
```

4. 检查目标在本机 XML 的 EFFECT 或 UNINTERRUPTED_EFFECT 映射与原版 SoundPacks 中均有依据。查询只查 XML，构建才查声音包，兼有 VOICE 的路径排除。原版声道和采样率会在构建前逐项比对，不匹配时根据返回的格式转换原素材再重试。未能证明归属、仅 VOICE、共享范围未获同意或工具无法识别的路径保持原声。不把其他职业的台词拼进来。用已授权的音效，按原声采样率、声道、响度和触发窗口准备 Ogg Vorbis，确认实际可解码，保留原始来源和对应表。每批 1–128 个目标，单条不超过 16 MiB，合计不超过 96 MiB。修订换新 revision，用 1–32 位英文字母、数字或下划线。
5. 读取 readback、package、recipe、evidence。用配方的 source_npk 和 target 回查原声，对照 format 的采样率、声道、时长。通过回读只证明打包前后一致，仍可能出现原版双声道、新声单声道的差异。对齐后重做样包或说明改动。听单次起落音、连续三次叠加、随机组替代分支与多段节奏。检查底噪、削波、突变和尾音。无法听审时保留为待听。将实际证据挂在 06_voice，按本地验收范围签收即可。不要调用角色语音覆盖率工具、`studio_bundle` 或 `studio_prepare_submission`。本地样包不代表已上架或可安装。

以下各节仅用于角色语音。

## 1．取真实目标

1. 用 MCP 的 `tools/list` 确认有 `studio_voice_catalog`、`studio_voice_prepare` 和 `studio_voice_build`。也可用本地同版 EXE 的 `pudding call <工具名>`，标准输入 UTF-8 JSON。只能调用 MCP 的助手请直接走下方第 3 节，整个过程无需 shell、手工拷贝或编辑配方文件。旧版缺少准备工具且不能运行脚本时，说明缺项并保留勘测结果。不要从搜索结果猜路径。
2. 用 `pudding_doctor` 核实本机音频库，再用 `dnf_list_jobs` 和 `studio_get_status` 核实职业。已有外观项目按实际选项续作。仅试语音可用 `studio_init_project` 单独建档，传实际职业和 `"patch_types":["voice"]`。
3. 调 `studio_voice_catalog`，例如 `{"project":"hero_voice_v01"}`。工具读取该项目职业对应的原版角色 NPK 和本机 `audio.xml`，在项目 `context/voice_catalog.json` 写出完整目录，向大屏记录进度。普通 `dnf_audio_list` 用于预查，有限行数，不可替代总目录。
4. 使用 `items[].path` 为唯一目标，保留每条的采样率、声道、时长、原声散列和对应标签。只有 XML 明确标注 VOICE 且原包存在的路径才计入分母。别名去重，`effect_aliases` 提示同时被效果引用的语音。纯音效、武器声、仅同名候选和别的职业不改。单列 `missing_files`（XML 有，角色包无）、`unmapped`（原包有，未确认 VOICE）、`candidates` 和未解析标签，不编辑 XML。

## 2．选句与复听

- `groups[].branches` 逐层展开 RANDOM、GROUP 和 RANDOMGROUP 下的 PLAYTAG。查看原始 `attrs`、顺序、概率、延时、空拍和 `targets`。同一随机分支可能跨多段触发。按分支串起起手、中段、收尾，检查相邻变体、同一路径被不同技能引用与左右声道。另看 `unresolved` 和 `cycles`。使用 `dnf_replay_inspect` 的本机演出核对触发时刻。
- 按角色原始目录挑选单句并实际听过每个采用片段。资料标题可能来自自动转写，录音有时混入提示音、网站播报、旁人、音乐或截断语句。排除可疑片。没有听审能力时写 `uncertain`，仅可出试听样包。听清声线和完整起止后才写 `confirmed`。标为 `rejected` 的片段不进入制作。
- 普攻、受击、闪避用不同短喊，冷却与缺蓝避免长句。连击、蓄力和终结按顺序递进，把有辨识度的台词留给窗口足够的关键演出。开启、跳跃和受击连听三次。原轨确认静音时保留节拍，记录实际解码采样数、线性峰值及原声散列。不要用无关素材填空。
- 选段、替换、保留及未决问题写入 `studio_emit_event`，传 `stage="06_voice"`、`summary`、`why` 和项目相对路径。工具自动发出的进度无需重报。

## 3．准备 Ogg Vorbis

### 只用 MCP 选句、转码和回读

先调 `studio_voice_catalog`，保存其 `xml_sha256`。该调用返回统计，明细由 `studio_voice_prepare` 分页返回。下面每行都是后者的一次调用参数。替换项目编号和玩家指定的本机角色录音目录。只读玩家给的音频与台词，不访问素材表里的网址。

```jsonl
{"action":"sources","source_dir":"D:/角色资料/语音台词/角色名","offset":0,"limit":20}
{"action":"targets","project":"hero_voice_v01","offset":0,"limit":20}
{"action":"groups","project":"hero_voice_v01","query":"<目标路径或事件名>","limit":1}
```

- `sources` 只读目录这一层的 MP3、WAV、Ogg、FLAC。可读取同目录 `语音元数据.json` 数组中按「音频文件」对应的「台词」，否则显示文件名提示。每项有 `source_id`、`transcript_hint`，可解码项另有 `duration_ms` 和信号起止估计 `active_ms`。有 `issue` 的条目先排查。文件更名或内容改变后重新取编号。估计区间和文字均不能代替试听。
- `targets` 用当前客户端查职业的有效语音槽。查看 `path`、`tags`、`duration_ms`、`rate`、`channels`、`group_ids` 和 `effect_aliases`。`query` 可按标签、事件名或路径筛选。对有组合事件的槽再用 `groups` 查完整分支，`query` 可填事件名或槽路径。先拆清随机组与多段，再决定逐槽选哪句。普通攻击与转职专属槽分开核对。
- 三个查询操作都把返回的 `next_offset` 原样传为下一次的 `offset`，直到它为 `null`。每页默认 20，最多 80，组合事件每页最多 3 组。筛选后的总数只是当前查询命中数，不能当作职业全量。
- `sources` 与 `prepare` 需要宿主预先配置工艺 Python，且本机 PATH 中有支持 libvorbis 的 FFmpeg。工具不会下载依赖，也不接受助手传入程序路径或命令。没有这些环境时仍可用 `targets` 和 `groups`。

由助手或制作者根据台词、角色语气、触发时刻和原声窗口亲自指定映射。下例各占位符均取自上一步的真实结果。仅凭文字无法听审时设 `uncertain`，只做局部试听，不标记已验收。

```json
{
  "action":"prepare",
  "project":"hero_voice_v01",
  "source_dir":"D:/角色资料/语音台词/角色名",
  "xml_sha256":"<本次勘测的完整 XML 指纹>",
  "sample":true,
  "lines":[{
    "path":"<targets 的完整 path>",
    "source_id":"<sources 的 16 位编号>",
    "label":"普通攻击 · 起手",
    "category":"普攻",
    "transcript":"<本句台词>",
    "speaker_status":"uncertain"
  }]
}
```

每次 1–512 条，同一目标只能出现一次。默认使用整句，不自动剪掉头尾。需要裁切时只在对应行附 `trim_ms`，单位毫秒，区间左闭右开，逐句听审后决定。时长或峰值不合格时换句。正式配方还需显式 `sample:false`，每个入选声源均已听审且标为 `confirmed`，有据保留的原声写入顶层 `preserved`，按完整路径对应具体原因。正式配方须覆盖全部有效槽。

返回 `failed:0` 且有 `recipe` 后，调 `studio_voice_build`，传同一 `project` 和返回的完整项目相对 `recipe`。不要猜准备目录名。每次准备都使用新目录。部分失败时查看 `issues`、`errors` 和 `partial_recipe`，成功项已保留。需要先试听成功项时可将 `partial_recipe` 传给 build，只能作为样包。仅有 MCP 时，如需在一份配方中合并补选项，重新传入修正后的整张选句表。单次转换不会自动合并前一次的映射。继续按第 4 节检查回读指标，明确哪些未听审。

### 只用 MCP 从已回读样包转为正式配方

先用 `tools/list` 核对 `studio_voice_prepare` 包含 `review_plan` 和 `finalize`。只适用于本项目已完整准备的 `sample:true` 配方和它经 `studio_voice_build` 回读的样包。若为 `partial_recipe.json`，先补齐转码失败项。助手没有听审能力时保留试听状态，等独立复听者提供对应报告。不得代写、改写听审结论，不得把勘测、文字判断或自动技术检查当作听过。

**先查证据。** 将下面的项目编号、样包配方和交付路径换成同一次制作返回的实际值。用 `studio_voice_prepare` 调用。

```json
{
  "action":"review_plan",
  "project":"hero_voice_v01",
  "recipe":"stages/06_voice/prepare_实际目录/recipe.json",
  "deliverable":"deliverables/实际样包文件名.npk",
  "view":"preserve",
  "offset":0,
  "limit":20
}
```

1. 查看 `manifest_sha256`、`sample_sha256`、`xml_sha256` 和两张清单的 `replace_sha256`、`preserve_sha256`。它们覆盖完整清单，跨页必须一致。保留项目内 `manifest` 文件。工具重新读取本机原声、XML、项目原始勘测、样包、审核索引和各条替换 Ogg，逐槽核对新旧摘要、采样率、声道、时长、素材身份和包内原始字节。外部录音按准备时记录的源文件名和完整摘要核对来源编号，不会重读项目外的录音库。
2. `view:"preserve"` 逐项查看未替换槽的路径、标签、原声指纹和已有保留理由。将 `next_offset` 传回 `offset`，直至为空。重新从 0 开始查看 `view:"replace"` 的全部替换项。有 `candidate_count` 时用 `view:"candidates"` 核对所有疑点，未决时只能保留样包。需要增补选句时重新准备样包和复听。不要把单次查询页数当作已听数量。
3. 独立听审者应当听完本版样包的全部替换项，记录听到的内容、异常、分支和结论。只听抽样或有疑点就停在试听版。如全部通过，复听者在 UTF-8 Markdown 正文后写唯一末行。格式示例中 8 代表实际替换槽数 `replace_count`，即使共用录音也按槽计。样包指纹用完整 64 位小写 SHA-256。复听者提供的项目内原样副本放在 `stages/06_voice/` 下，原文件字节摘要作为 `record_sha256`，改动换行也会导致摘要变化。

```text
PUDDING_VOICE_REVIEW_V1 {"scope":"all_replacements","reviewer":"实际复听者","sample_sha256":"本版完整样包指纹","reviewed_count":8,"decision":"pass"}
```

**再做决定。** 确认未替换项全部应保留后，由制作者本人调用 `studio_voice_prepare`。只填实际值。此调用不带分页参数。如果全部目标已替换，改用 `none_remaining`，理由写明已核实无剩余。已有逐项理由优先，填写的整组理由只适用于尚无原因的未替换槽。

```json
{
  "action":"finalize",
  "project":"hero_voice_v01",
  "recipe":"stages/06_voice/prepare_实际目录/recipe.json",
  "deliverable":"deliverables/实际样包文件名.npk",
  "manifest_sha256":"本次完整复核清单指纹",
  "listen_review":{
    "reviewer":"实际复听者",
    "scope":"all_replacements",
    "sample_sha256":"本版完整样包指纹",
    "reviewed_count":8,
    "record":"stages/06_voice/本版独立听审.md",
    "record_sha256":"原始报告完整指纹"
  },
  "preserve_decision":"keep_all_remaining",
  "preserve_reason":"逐项核对结果及本次选择保留原声的具体原因"
}
```

此步重新核对原证据和报告结论，仅另存 `formal_*.json`，保留旧配方、样包与复核清单。用返回的 `build_args` 单独调用 `studio_voice_build`，按照第 4 节检查正式包，特别注意有据保留数和替换数。报告指纹能核实文件对应关系，复听内容、报告来源可信度和最终质量仍由制作者核实。制作流程不会代替项目验收或安装。

### 已有 Ogg 或可使用独立脚本

**已有逐槽 Ogg** 可直接在项目内整理 `recipe.json`，无需 Python。对每条解码确认峰值、时长、声道和采样率，按第 4 节填写实测值。

**需要转码时**，助手可运行公开 Skill 内的 [voice_prepare.py](../scripts/voice_prepare.py)。该脚本需要 Python 3.10 以上、PATH 中支持 libvorbis 的 FFmpeg，无需 GPU、网络或第三方 Python 库。把听过并选中的单句放在项目 `stages/06_voice/clips/`。写 `stages/06_voice/selection.json`，例如下列结构。路径和字段用本次实际值替换。

```json
{
  "sample": true,
  "preserved": {},
  "lines": [
    {
      "path": "<items 中一个实际的 path>",
      "source": "stages/06_voice/clips/001.mp3",
      "label": "普通攻击 · 第一段",
      "category": "普攻",
      "transcript": "短喊",
      "speaker_status": "confirmed"
    }
  ]
}
```

```powershell
& $Python -X utf8 "$SkillDir/scripts/voice_prepare.py" --workspace $ProjectPath --workers 3
```

- `$ProjectPath` 为 `studio_get_status` 返回的项目路径。脚本只接受项目内相对输入，检查本机角色原包的 SHA-256，按目标采样率解码，参照原声起音、有效段响度和左右电平编码，复解码后输出 `stages/06_voice/prepared/recipe.json`。异常见同目录 `errors.json`。转码成功只代表音频技术检查通过。
- 需要剪辑时，先按目标采样率转单声道解码并听审，`samples` 用这份解码结果的整数采样区间 `[start,end)`，同时填写 `source_rate` 与源文件 `source_sha256`。可用 `delay` 指定非负起音延迟秒数。超出原轨窗口 0.3 秒的素材需换句。脚本不替你判断词义、口型或其他说话者。
- 默认局部样包。正式选句表显式设置 `sample=false`。保留原声用 `preserved` 对象，键为完整确认路径，值为具体原因。已替换路径不得再次保留。返修仅将问题条目送入新的 `--plan` 和 `--out` 项目内相对路径。按 `path` 合并回新的完整 recipe，先核对 XML 指纹一致，旧文件不覆盖。

## 4．打包与核验

调 `studio_voice_build`，输入 `{"project":"hero_voice_v01","recipe":"stages/06_voice/prepared/recipe.json"}`。工具重新查询本机声音和 XML，校验版本、声道、采样率、时长、Ogg 页、路径和散列，再把 NPK 写入项目 `deliverables/`。回读每个内部路径的字节和整个包的 SHA-256。项目保存本地审计与试听索引，语音阶段保持待复核。

少数条目出错时命令会失败，成功项保留在 `partial_recipe.json`（固定 sample）。按 `errors.json` 检查原因，修正 `retry_plan.json` 后用新的 --plan 和空 --out 只重做失败项。按 path 合并前复查 XML、原包散列、随机组、全体路径与本机 Ogg，确认无重复、无缺项、已听审才能生成正式配方。不能把静音误报为成功，也不能直接把样包改为正式。

手工整理 recipe 时，顶层用 `xml_sha256`（来自目录）、`sample`、`preserved` 和 `lines`。每行含 `path`、`file`（项目内 Ogg 相对路径）、`label`、`category`、`transcript`、`speaker_status`、`source_sha256`、`original_sha256`（目标原声）、`sha256`（最终 Ogg）及最终解码的 `peak_db`（应大于 −53 dBFS 且不高于 −1 dBFS）。Rust 工具读容器和校验散列，峰值由准备阶段实际解码获得。不要填写占位数值。

| 指标 | 审核口径 |
| --- | --- |
| covered / total、preserved、missing | 分开报替换、有据保留和缺口。complete 允许有据保留，fully_replaced 才表示所有确认目标都替换。 |
| partial_groups、untouched_groups | 分别核查部分缺漏组和未完成组。读取 audit 内具体分支，不能只看单个随机组。 |
| xml_only、unresolved_groups、candidates | 原版差异和引用疑点另列。即使目标已齐，也不能宣称每个标签实机触发无误。 |
| sample、speaker_review、offline_readback | 样包和未听审声源不可通过。回读仅证实本地包一致。 |
| installed_to_game、in_game_verified | 工具不会安装或启动游戏。游戏时序和实机触发另查。 |

从最终 NPK 重取关键片段，连听候选、随机分支和多段技能。按实际结果记录复核。大屏送审附试听、逐条核验和保留依据。交接仅在隔离目录收集本次相容的包和必要索引，原始声库、本地路径和内部记录不得当作公开资源一并上传。

## 独立语音交付与试听

1. 正式 `studio_voice_build` 返回的 deliverable、audit 和 labels 是这一批的包、审计和听审索引。用它们及听审证据提交 06_voice，确认未听审项为零。纯语音工程在下步登记后按返回的 checkpoint_args 提交 07_deliver，无需创建角色本体或调用带 front 的合并命令。旧工程回接按[附件流程](delivery.md#在角色工程中合并已核实的附件)处理。
2. 按[独立作品登记](delivery.md#从已复核产物登记作品)调用 `studio_prepare_submission`，传 `patch_type="voice"`，选 deliverables 下的正式声音 NPK，另附一份获授权的 PNG 封面或 WebP 预览。散音投稿逐个传 OGG 和准确的 sounds/ 目标路径，不能混入整包。缺封面或预览会被本地登记拒绝。回读报告和听审记录留在工程内。
3. 先听作品的试听片，再在已下载的剧场搭配中用目标职业和转职的同一技能对照原声。分别记录匹配、保留、漏播、重复或错位的事件，以及未触发的随机分支。关闭或切走该语音时应恢复对应原声。登记、在线试听、剧场触发、已安装和游戏实测分别报告。
