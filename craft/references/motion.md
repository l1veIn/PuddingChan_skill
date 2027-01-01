# 从本机动作到 MiniMax H3 任务

助手通过布丁酱 MCP 代跑。也可以用 `pudding call <工具名>`，通过标准输入传 UTF-8 JSON。先查本机工具清单，缺接口时说明 EXE 版本差异。以下示例的职业、编号和路径均需替换成本次实际返回值。

## 1. 先查职业与动作

1. 用 `dnf_list_jobs` 查 `job_id`、共享职业和客户端实测帧数。共享外观不代表共用技能录像或声库。
2. 走路、跑步等通用动作先调 `dnf_motion_control`，只传 `job`，从匹配的标注列表找段号。职业间可能同名不同号。`reference_only` 只辅助看动作。
3. 大动作先调 `dnf_replay_list`，传职业、技能名或英文关键字及版本筛选。复制对应 `rel_path`。`title_source` 中的工艺别名和动作释义需结合原片复核，不能凭近义名判定转职。用 `dnf_replay_inspect` 查 `body_runs` 的帧号、起止毫秒、回摆和图层区间。`body_frames_used` 只是去重清单。
4. 用 `dnf_motion_control` 传 `job` 和 `skill` 录像路径，按实录顺序切出 R 开头的独立段号。每段最多十个姿势。分身冲突、不可见、越界或更换本体会隔开区块，预热也不跨越。优先测试能暴露遮挡、握点和脚底问题的一段。
5. 规划全套时调用 `dnf_motion_index`，输入 `job` 与 `reserved`。后者先合并已录、在途、待审和其他人认领的本体帧号。将 `tasks` 的 `skill`、`segment` 和 `targets` 一起记账。每格只分配一次，运动参考仍可含重复和上下文。`linked_to` 按本机 IMG 的显式链接单列，源帧通过复核后再回填。`blank` 为原版占位，`uncovered` 要单独查。保留 `failed` 和 `gap_count`。分配齐全也不能认定已生成、已审或实机无误。索引不会锁定任务，派工前再核账本。

## 2. 导出并看图

向 `dnf_motion_control` 补充同职业 `project` 和本次 `segment`。导出用 CPU。已委托布丁云角色时，先用 `studio_cloud_environment` 按[本地制作环境](../../puddingchan/references/hosts.md#本地制作环境)准备托管工具。通过 PyAV 编码、回读并核对实际帧数和时长。旧手工环境也可使用原有 ffmpeg、ffprobe 和 libx264。预查和规划无需这些程序。输出在工坊项目 `stages/02_pilot/control/` 下的新目录，保留 MP4、PNG 和 JSON。不得把原版参考片当角色回片。

- 对照 PNG 上排是本机原装，下排是控制人偶。蓝色是走跑动作中远侧肢体的二维遮挡提示，没有度量深度。录像技能段保留原始姿态。看脚底、交叉腿、两手、发梢和衣摆。遇到 `smear_review` 或 `coat_review`，重点看速度残影、遮臂与长衣摆。没有视觉能力时交给能看图的审阅者。
- 同一套姿态独立编码两份 24 fps 控片。`video` 指向本地母片 `motion.mp4`（124 帧），`cloud_video` 指向 `cloud.mp4`（120 帧，视频流与容器均为 5.000 秒）。`dnf_motion_prepare` 分别写出 `motion` 与 `cloud_motion`。
- 云端第 i 帧取母片 `(i*123+59)//119`，从 0 到 123 全程覆盖。只缩短分散的重复定格，保留首尾、回摆与每次动作。检查 `cloud_timing.source_frames`、`cloud_spans` 和任务里的 `cloud_control_spans`。窗口变空就拆段重做。禁止只截前 120 帧、改容器标签冒充合格或用云端时窗覆盖母片时窗。
- 取帧仍按 124 帧基准。`spans` 使用从零起算的 `[本体格, 视频开始帧, 视频结束帧)`。`first` 和 `n` 指定有效目标，不把预热和重复补时当新增帧。`runs` 保留原片毫秒，模型用的延长停顿不能当实机时序。
- `org` 是 700×700 画布中的裁窗原点，游戏坐标加 100。`w,h` 为实际原像素窗口，`rz` 为控片倍率，`z` 为生成目标倍率。窗口按动作范围扩展。不得套用其他段尺寸或缩短手脚。
- 缺客户端图层、骨架基线不匹配、远侧标注为空、没有可靠本体或解码失败时，先核对职业、安装和版本。仅部分录像缺失时可选同职业已复核的手标段，不补造缺口时序。

## 3. 冻结任务和接落格

已有签收的同职业工艺角色、透明原尺寸正背定妆和外观描述后调用 `dnf_motion_prepare`。旧角色只读，`role` 需为本次全新独立工艺标识。一次将这批动作放在 `items` 中。示例仅说明字段。

```json
{
  "project": "本次工坊项目",
  "source_role": "已定妆工艺角色",
  "role": "新录制批次_v01",
  "items": [{
    "control": "本次控片的目录名",
    "segment": "70",
    "action": "Tuck the knees, turn the back to camera, extend the kick to screen right, pull the foot back, then repeat the kick before landing.",
    "rear": true
  }]
}
```

- `control` 只用返回的 metadata 所在目录末级名。`segment` 是新批内自己分配的不重复两位工艺段号，与原版录像的 R 段独立。按实际镜头写 `action`，背转时使用 `rear`。若来自全套索引，把相应 `targets` 数组放进同一个 item，防止重复认领。省略时默认认领该段所有不同目标。试录和全套规划按本次委托、检查点和实际订单核对。
- `control_spans` 保留完整动作顺序。给旧落格程序的 `spans[first:first+n]` 每个目标只取一个较长窗口并按时间排列。不要把略去的重复姿势从原视频删掉。选帧后逐格对照武器和衣物，落格合并只导入已通过的目标。链接格和待补格由主工程统一处理。
- 先用 `studio_media` 传 `action=inspect`、`provider=comfyui`、同一工坊项目、新工艺角色及两位工艺段号。核实正背、提示词、分辨率和输入摘要，准备与检查均不生成视频。仅在本批已获授权、未重复排队且输入未变时才按媒体流程提交。布丁云另用 `studio_video` 查询价格，经授权才提交素材和付费。
- 勿对新录像段调用旧工艺的“全量准备”。动态段的相机和时间表来自本次控片，重新准备会覆盖这些窗口。重做先保留旧稿、原片、审核及输入摘要，换新任务标识以隔离编码、采样和落格缓存。
