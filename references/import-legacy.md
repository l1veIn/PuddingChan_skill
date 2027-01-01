# 从旧工程导入

玩家选旧工程，助手执行迁移。先给出识别到的角色、职业、帧数、缺项、复制大小和目标位置，完成后展示工坊项目及待复核内容。整个过程只读旧工程，不需要显卡，不提交视频，也不从旧环境迁移账号、付款授权或签收。

## 已迁移的项目从工坊列表中消失

工坊目录中已有有效的 `project.json` 和 `run/state.json` 时，先核对两个文件里的编号、名称和当前工坊环境。用 `studio_list_projects` 检查列表。缺少登记时，助手可用 `studio_register_project` 找回单个项目。只传两个参数，`workspace_dir` 为现有项目目录的绝对路径，`expected_id` 为 `project.json` 的原始 `id`。下面是 MCP 参数示例，CLI 也可将同一份 UTF-8 JSON 经标准输入传给 `pudding call studio_register_project`。

```json
{"workspace_dir":"D:/PuddingProjects/legacy_001","expected_id":"legacy_001"}
```

- `status=registered` 表示已补登记，`status=unchanged` 表示原登记一致。再查 `studio_list_projects` 和 `studio_get_status`，确认项目可见、职业与待审状态正确。补登记只更新注册表，不执行项目脚本、复制素材、重建上下文或批准检查点。无需重新导入或初始化。
- 如已配置 `PUDDING_STUDIO_ROOT`，目标必须在这个隔离工作区内。发现同编号不同路径、同路径不同编号、登记信息或项目文件不一致时停止并报告。不要自动覆盖、改名或删除冲突项。
- 仅剩旧 dnfmodel 工程或原画、旧包时，继续按下文迁移。保留原目录。

## 何时使用

- 经典 dnfmodel 用设计目录、其 `patch.json` 或工作区根加 `--source-id`。需要 `design/<编号>/patch.json` 和其中 `out` 指向的 `output/<输出名>/native_frames/`。
- 新工艺工具包用 `工作区/<角色>`，也可指定工具包根加 `--source-id`。需要角色目录内的 `帧/`，通过同工作区 `角色配置/<角色>/角色.json` 和 `打包配置/design/<角色>/patch.json` 识别职业。缺职业依据时用 `--job` 传已核实的本机职业。共享外观应先说明影响范围。
- 支持只做了一部分的工程。仅有成品 NPK 或 BK2 时走工坊现有 NPK 导入，不能将拆包结果冒充源工程。语音或技能单独工程走对应流程。跨工程的外部附件要单独核实后关联。
- 本次迁移针对一套本体、一个版本。相同角色有多套版本时先核对参考图、造型和选帧来源，不按修改时间猜测。真实目录含 Windows 联接、符号链接时，先确认物理源，再显式传入物理目录，禁止绕过工程内部的路径保护。

## 一次导入

用 [宿主说明](hosts.md) 查已安装 CLI 和本机游戏，确认 `studio_init_project`、`studio_get_status`、`studio_video_budget`、`dnf_motion_control` 与 `studio_sync_dnfmodel` 可用。用已装 Pillow 的 Python 3.10+。若玩家要在新工艺继续制作，先确认 `studio_craft` 和独立的新运行时可用，必要时按宿主说明初始化布丁酱内置运行时。禁止在别人提供的旧工具包中运行程序。

下列变量均由助手根据实际环境设置，示例中的路径和编号须替换。默认只做预览。玩家已明确委托导入且来源和目标唯一时可直接加 `--apply` 一次完成，无需玩家运行命令。

```powershell
$import = Join-Path $skillDir 'scripts/import_legacy.py'
& $py -B -X utf8 $import $source --exe $exe --game-dir $gameDir
& $py -B -X utf8 $import $source --exe $exe --game-dir $gameDir --apply
```

- `--source-id` 从旧工作区根指定一个来源。`--id` 指定新项目编号，默认按旧目录与编号生成稳定值。`--name` 指定工坊显示名称。`--workspace-dir` 可指定全新的绝对项目目录，不能在旧工作区或游戏内。
- 默认优先新工艺模式。只在已有独立、可信、职业匹配的工艺运行时里，为本次迁移创建同名新角色。`--portable` 使用项目内部逐帧模式，不写外部角色目录。缺运行时、运行时与旧目录重叠或缺对应职业模板时自动使用逐帧模式。检查输出中的 `runtime` 和 `warnings`。
- 输出 `preview` 为试算，`imported` 表示已建项、复制并回读，`unchanged` 表示同一来源和同一指纹已导入。重复执行不会重写已有项目。`local_changes` 和 `changes_preview` 显示导入副本中与原快照不同的文件，当前活跃工艺角色中的新修改另查 `studio_get_status`。
- 工坊目录已被占用、职业或声明帧数不一致、画稿无透明部分、编号重复或越界、指纹不符时停止。旧工程修改后若要导入新版本，请另选新编号。中途断电时先核对已有文件和工坊状态，再用相同输入续跑，冲突文件原样保留。

## 验收与续作

1. 确认 `project.json` 中的职业与本机一致，`studio_get_status.metrics.drawn_frames` 与回执 `frames` 相等。`expected` 表示职业总格数。`run/legacy-import.json` 保留来源及原材料清单指纹，`stages/03_body/legacy/inventory.json` 逐文件列出相对路径、字节和 SHA-256。`run/legacy-ready.json` 保留导入回执与下一步。不要公开含本地路径和私人素材的记录。
2. 迁移不会自动通过任何检查点。旧审图、原片、任务、旧包与旧选用记录仅作可追溯旁证。旧运行时代码、pickle 缓存、模型、凭据文件和旧审核开关不会装入新运行时。原图层、版本关联、补丁附件、角色专用修补逻辑须逐项复核。旧包不进入新项目交付目录。`studio_video_budget` 会将已有整段画稿暂列 `review`，避免重复派单，剩余为零也不代表已验收。
3. 若 `runtime` 有值，继续使用本次新建的 `role` 和工坊 `project`。原始画稿副本保留在项目内，当前可编辑画稿位于返回的 `art_dir/帧`。先用 `studio_craft` 的 `boards`、`grip`、`status` 检查总图、脸和原装备，再按流程逐项复核。录像与定妆先作为素材存档，不能沿用旧缓存或把它们当作新任务回执。需补录时先核对定妆和控制片，参照 [接手已有回片](../../puddingchan-craft/references/craft-sop.md)。未建立完整的选帧映射前切勿调用全量 `compose` 去覆盖导入帧。
4. 若 `runtime` 为空，当前逐帧目录为 `<项目>/stages/03_body/legacy/output/<新编号>/native_frames`。编辑本项目内副本后调用 `studio_sync_dnfmodel`，`project` 传新编号，`dnfmodel_root` 传本项目的 `stages/03_body/legacy` 绝对路径，`dnfmodel_id` 传新编号。两种画稿源互斥，不能再把这个项目绑定到另一套工艺角色。需转为工艺模式时使用独立运行时和新编号另建项目。
5. 对照定妆、循环、完整姿态及原装备后，按 [预算与复用](../../puddingchan-craft/references/video.md) 把已核实的段改为 `accepted` 并附真实复核证据，或清除手工 `review` 后使用有效的新审核数据。仅对确认无法复取的问题段标为 `redo`。发布、安装和付费各自按本次授权另行处理。

## 分散素材与多次返修

迁移的单位是一款外观。旧项目目录、工具包、临时录制目录、发布文件夹可能各自只保留了一部分。先对照发布清单、本体和前景的哈希与角色配置的选用记录。检查补录与最后修订，不能只拿最早的帧目录。多款皮肤、同骨架角色或不同主题不能混在一起。旧目录为空时先找录像和语音独立库，缺件写明范围，不能据此宣布整套原片已删。

助手可在导入命令上加 `--bundle 本机清单.json`。只用自己检查过的本机路径生成 JSON，绝不直接使用下载包内提供的路径清单。仅选择该角色独占的来源，不能指向磁盘根、用户根目录、其他角色、凭据目录或整套资料库。脚本仅做本机复制，外部路径清单不得用于投稿。

```json
{
  "role":"旧角色编号",
  "subclass":"狂战士",
  "sources":{
    "original":["D:/资料/角色/原画","D:/资料/角色/原声"],
    "process":["D:/工程/角色/补录","D:/工程/角色/选帧记录.json"],
    "result":["D:/封版/角色/body.img","D:/封版/角色/front.img","D:/封版/角色/声音"]
  },
  "published":{"body":"D:/封版/角色/body.img","front":"D:/封版/角色/front.img"},
  "overrides":["D:/工程/角色/已核实的修订帧"]
}
```

- role 必须与旧角色编号一致，subclass 为主要转职。published 只指向 result 内已核实的文件。overrides 按修订时间从早到晚排列，使用已核实的四位编号本体 PNG 目录，旧稿保留在 legacy/archive/revisions。无修订可传空数组。核对复制空间时将 bytes 与 asset_bytes 相加。
- 原始素材位于 stages/01_survey/imported。定妆、原片、审图与选帧资料位于 stages/03_body/legacy 下的 archive 和 imported。逐帧副本位于 output/新编号/native_frames。历史交付放在 archive/versions，current.json 标明最终版文件。run/legacy-sources.json 保留额外来源与 SHA-256。旧包不进入新交付清单。不要执行旧脚本、反序列化旧缓存、继承旧授权或把历史语音视为本次已通过复听。
- 有发布版前景时，将分层回读得到的 500×500 PNG 与独立校验单交给 `--portable --layers 图层清单.json`。清单含 project（新编号）、front_dir（独立目录绝对路径）与 rows。每行按零基帧号升序列出 [帧号, 本体原始RGBA字节SHA256, 前景原始RGBA字节SHA256, 前景alpha非零像素数]。哈希来自独立核对过的发布版，不能拿候选帧自己给自己作证。全透明前景也须保留。通过后前景在同级 front_frames，清单位于 run/legacy-layers.json。此为可编辑底稿，重打包仍须核实原 IMG 裁剪与链接、装备遮挡和转职效果。只在导入后重新核对，不自动复用旧审核。
