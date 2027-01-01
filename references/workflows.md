# 用 Skill 组织工坊流程

创作引导和大屏共用 [工艺模板](../workflows.json)。制作时先查项目当前计划，不必读完整模板库。以下工具可通过 MCP 调用，也可用同版 `pudding call 工具名` 从标准输入传入 UTF-8 JSON。示例里的项目、版本、步骤、证据必须换成本次实际值。

## 工艺商店

用 `studio_crafts` 传 `patch_type` 看内置、本机与社区工艺。只对选中的 `craft_id` 用 `action=read` 读说明，续作带 `project` 核对版本。新版建项传 `craft_id`，未收录的方法用 `free`。切换用 `action=switch`、项目、新工艺编号和当前 `workflow.craft.fingerprint` 作为 `previous_fingerprint`（旧项目留空字符串）。原有产物和计划保留。旧端没有此工具时直接用指定的方法。

工艺负责做法，平台负责查重、建项、展示、记录和交付。按所选工艺编号进入对应做法，按需使用 `skills` 中的协作工具，根据实际步骤调整看板。按需单独用 `studio_generate_image` 或 `studio_video`，服务声明仅用于展示，上传与用点按本次委托。

外部现成作品直接用 `studio_receive_work`。已有工坊项目用 `studio_prepare_submission` 预检、登记，返回 `checkpoint_args` 时用它发起交付复核。按委托实审本版预览和文件，用 `studio_checkpoint` 记录结果。看板的 `ready` 只表示有成果可看。

## 从新会话开始

1. 查重后为独立作品调用 `studio_init_project`，指定一项 `patch_types` 即可自动套用默认模板。若玩家选择了细分模板，另传 `workflow_id`。续做直接取项目现有计划。
2. 先查 `studio_get_status {"project":"petal","compact":true}` 的 `workflow`。记录当前 `revision` 和步骤 ID。首次接手、准备改计划或需要看步骤提示时调用 `studio_plan {"project":"petal"}` 读取完整步骤。若返回的能力没有新工具，先查完整 MCP 或同版 CLI。旧宿主按 [原阶段事件](independent.md#工坊里看什么) 工作。
3. 旧项目没有计划时，单纯查看用状态查询。确认要给旧独立作品添加流程后，首次调用 `studio_plan` 会建立项目快照。旧复合工程保留原看板，不能把多件作品硬套到单个品类。
4. 核对玩家的素材、设备和授权。先说明玩家将看到什么、何时需要选择。已有授权原片可以复用。只有参考图时将定妆、视频渠道和用图范围并入开工方案，缺项合并询问。有实际差异才修改计划，所有决定只影响当前工程。
5. 制作工具自动更新其负责的任务和原阶段。助手用 `studio_step_event` 补充当前步骤的决策、样张、阻塞和返修。避免逐帧播报或重复转发队列进度。并行工作让一个协调者维护流程，分工者只更新约定步骤。暂停后优先检查现有任务和文件。

## 静默更新与回读

1. 写入本项目的事件后，核对返回的 revision、active_step 和 seq。用同一项目的 studio_get_status（compact: true）回读 workflow。并行时 seq 可以更大，当前步骤也可能已经前进，不能仅凭最新步骤认定原事件失败。
2. 需要核对预览引用时，在已有计划的项目用 studio_plan 读 steps[].artifacts、timeline 和项目内实际文件。回读暂未生效时，检查项目和修订号，必要时用原 event_id 幂等重试。需要玩家决定时在[助手对话](hosts.md#等待玩家决定)中处理，技术质检用实际证据和检查点。多项目按[批量制作与恢复](hosts.md#批量制作与恢复)继续，不逐项等人。
3. 给玩家预览文件链接并说明已记录在哪个项目。写入成功不证明窗口已打开、视频已在客户端播放。没有事件接口时先看同版 CLI，再提供本地预览和缺口说明。不要用桌面自动化补齐这个缺口。界面验收只在玩家明确委托时单独进行。

## 发出展示事件

`studio_step_event` 的 `revision` 是项目当前计划修订号，从 1 开始。每个新决定用独立的 `event_id`，例如步骤名加本次修订和序号。在同一次调用超时后，用相同 ID 和相同内容重试，不要同时重新提交生成任务。版本落后时重新读取计划，在新步骤上确认还需要做什么。

| 事件 | 何时使用 |
| --- | --- |
| `start` | 开始当前环节，写明本次目标 |
| `note` | 解释取舍、复用和风险 |
| `preview` | 挂上本版对照或可播放小样，说明请看哪里 |
| `ready` | 本步骤的产物已备好，下一步仍依真实验收结果决定 |
| `blocked` | 说明缺件、待选项或工具问题以及下一步 |
| `skip` | 此环节不适用，在 `why` 中说明依据 |
| `rework` | 为何退回、影响哪些部分，`why` 必填 |
| 当前步骤 `events` 中的名字 | 补充工艺观察，例如 `alpha.issue`，只记说明 |

`preview` 和 `ready` 随附本版真实产物。用相对项目根目录的正斜线路径，只挂已存在、非空的普通文件。图片、视频和声音优先附可预览版本。链接、绝对路径、临时网址、脚本和网页都不要发给大屏。缺失样本时先核对旧记录，恢复或重新生成正确文件再上报。

例如在 Buff 小样发现透明边时，对已核实的原片调用 `studio_step_event`。

```json
{
  "project": "petal",
  "revision": 1,
  "step_id": "compare",
  "event_id": "compare_r1_preview01",
  "event": "preview",
  "summary": "请看退场最后三帧，花瓣外缘出现黑边",
  "why": "已对照同一时刻的原片，先检查透明通道",
  "artifacts": ["stages/05_skills_fx/compare_exit_v1.mp4"]
}
```

## 只调整当前项目

玩家退回时先处理实际检查点。向已有的 `compare` 步骤上报 `rework` 并给出原因。若需要单独展示返修和复核，读取 `studio_plan`，再向 `studio_update_plan` 提交完整的有序步骤列表。每项只保留 `id`、`title`、`stage`、`display`、可选的 `hint` 和 `events`。不要带上运行状态。保留已执行步骤及原阶段绑定。新增环节用新 ID。

以下示例基于默认 Buff 模板第一版。已有原片，保留已认可的入场部分，加两步处理退场。

```json
{
  "project": "petal",
  "revision": 1,
  "reason": "保留入场，单独处理退场黑边并复核",
  "steps": [
    {"id":"source","title":"定位原版","stage":"01_survey","display":"checklist","hint":"按职业、转职和技能确认原始 BK2，区分主 Buff 与怒气。"},
    {"id":"footage","title":"准备无声动画","stage":"05_skills_fx","display":"video","hint":"有原片就先检查复用。只有参考图时先确认动效制作方式。","events":["source.reuse"]},
    {"id":"compare","title":"入场与退场对照","stage":"05_skills_fx","display":"video","hint":"对照施放时刻、透明边、入场与退场。无法还原实机时标明离线预览。","events":["alpha.issue"]},
    {"id":"fix_alpha","title":"修正退场透明边","stage":"05_skills_fx","display":"frames"},
    {"id":"verify_alpha","title":"复核透明通道","stage":"05_skills_fx","display":"compare"},
    {"id":"deliver","title":"BK2 回读","stage":"07_deliver","display":"delivery","hint":"核对目标文件名、解码、时长、透明通道和无音轨。"}
  ]
}
```

返修交接时，先用 studio_plan 查看 steps[].artifacts 的当前样张及 	imeline 最近五条决定中的旧版相对路径。重新开工前请另存修订版，保留原样张。返修后标记就绪须明确挂载修订版。大屏制作记录最多列出最近 60 条助手记录。

成功后用返回的最新 `revision` 发事件，不能拿 `seq` 或模板的 `version` 代替。修订另存新文件。原版签收不代表新版通过。用 `studio_checkpoint` 在已启用的原阶段提交真实证据，交付前按 [交付指南](delivery.md) 回读实物。不得用步骤标题、跳过、展示事件或助手代写的说明替代签收、扣点、安装或服务端审核。涉及新费用或扩大范围，先核实对应授权。

## 维护或扩展模板

引导打开和新项目创建时，工坊在内置版本与本机 Codex、通用助手、DSH、共享助手、Gemini 和 Claude 的 puddingchan Skill 目录中读取 `workflows.json`。同一模板 ID 选有效的最高 `version`，与内置版本相同时内置优先。只提高发生变化的模板版本，保持其他模板不变。已有项目继续使用保存在本地的计划。不要直接编辑工程里的运行记录。

- 文件采用 UTF-8 JSON，顶层 `schema` 为 1，`templates` 是模板数组。模板必须注明 `id`、正整数 `version`、引导里的 `group`、`label`、`asset`、`example`、`pilot` 和 `steps`。这些文案只描述需求、所需素材和首个小样，不包含命令、网址或授权。避免在模板固化游戏路径、技能编号、价格和账号。
- 单个模板可含 1–64 个步骤。ID 以小写字母开头，限 48 个小写英文字母、数字、短横线或下划线。每一步的 `stage` 必须属于该品类实际启用的原阶段。同一阶段可以对应多个展示步骤。用 `events` 声明可选的工艺观察名，最多 16 个，如 `layout.overlap`。标准事件无需声明。
- 展示方式从现有组件中选。候选图用 `gallery`，前后对照用 `compare`，动画用 `video`，逐格用 `frames`，叠装用 `gear`，试听用 `audio`，任务用 `queue`，数据用 `stats`，核对用 `checklist`，成品用 `delivery`。缺少可预览媒体时保留实际说明和报告。
- 为已有能力添加细分流程时，用新的 `id` 并声明已支持的 `base_type`。例如选角背景可以复用 `ui_room`。新增模板只改变引导与展示，不能增设格式解析、安装或投稿权限。

将以下对象加入 `templates` 可以扩展选角背景工艺。

```json
{
  "id":"lobby_bg",
  "base_type":"ui_room",
  "version":1,
  "group":"界面与掉落",
  "label":"选角背景",
  "asset":"提供选角界面截图和希望采用的背景。",
  "example":"把背景换成雪山，保留角色站位。",
  "pilot":"先看角色名和按钮有没有被遮住。",
  "steps":[
    {"id":"source","title":"定位原画布","stage":"01_survey","display":"gallery"},
    {"id":"layout","title":"角色与按钮留白","stage":"05_skills_fx","display":"compare","events":["layout.overlap"]},
    {"id":"deliver","title":"背景包回读","stage":"07_deliver","display":"delivery"}
  ]
}
```

该扩展示例需先安装对应模板。新建用 `studio_init_project {"id":"lobby_snow","name":"雪山选角","job":"global","patch_types":["ui_room"],"workflow_id":"lobby_bg"}`，核对返回的项目计划。没有这个模板时先核实助手的 Skill 和宿主版本，不得把新 ID 直接写进 `patch_types`。
