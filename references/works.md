# 作品与合集

用同一套 MCP 或 CLI。先看宿主的工具清单。旧版已有工坊交付仍可用 `studio_publish list`，成品接入缺失时用同版 CLI 或[旧包登记](delivery.md#从已复核产物登记作品)。

## 外部成品

1. NPK 用 `studio_import_npk inspect` 查组，按需翻页。每组一件，其他组保留。零散文件按独立作品整理。职业和目标不明时只核对缺项。
2. `studio_receive_work` 先 `inspect`，再按相同参数改为 `import` 并带回 `input_sha256`。只在本地按实际文件登记，不需要定妆和动作制作历史。例子中的路径、职业及组名换成实查值。

```json
{"action":"inspect","project":"hero_a","title":"旅途外观","job":"女鬼剑","patch_type":"character","files":[{"path":"E:/patch/hero.npk","group":"character:swordman_atequipment"}],"collection_name":"旅途"}
```

角色也可直接交 `body.img` 和可选 `front.img`。散图或语音附游戏内 `target`，语音另给 PNG 或 WebP 封面。特效用 `fx`、散件用 `avatar_piece`。觉醒与 Buff 附 `subclasses`，BK2 保留原名。通用图像仅收已核实用途的独立图像包。每份导入检查预览、包含范围和剩余组。

## 送审

以下操作用 `studio_publish`。

1. `account` 取得 `expected_user_id`，`mine` 带该值查本人作品和近期审核。核对来源与核心文件摘要，跳过已上架或待审版本。
2. `list` 按 `project` 取 `tag、digest、patch_type`。连同项目、账号和按需填写的标题、简介、合集名传给 `inspect`。更新原作另带 `update_skin_id、base_revision`，用原作品当前版本。
3. 按明确的公开授权和分发范围，用相同参数与预检的 `input_sha256`、`approved=true、rights_confirmed=true` 送 `submit`。预检有 `verify_effects` 或 `split` 时，核对无误后分别传 `effects_confirmed=true` 或 `split_confirmed=true`。批量用 `batch_inspect / batch_submit`，外层带账号和 `items`，每批最多 50 件，每件独立核对。断线先查原回执。分别汇报待审、跳过、需处理的作品。

## 管理

- `mine` 获取作品、当前修订号及合集。已有作品改资料用 `edit`，带 `expected_user_id、skin_id、base_revision、approved=true` 和要改的 `title、summary、visibility`（public / followers / private）。加入或移出用 `collection_id`，空字符串移出，创建并加入用 `new_collection`。
- `reorder` 带账号、合集 ID、原顺序 `previous_ids`、完整新顺序 `ordered_ids` 和 `approved=true`。资料改动无需重新交补丁。发生版本冲突先刷新。
- `restore` [恢复本人作品](delivery.md#恢复已发布成品)，得到已发布素材，原始制作历史仍在作者的原工程中。
