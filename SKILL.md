---
name: puddingchan
description: 布丁酱平台助手。用 MCP 或 pudding.exe 查询 DNF 资源、工坊与云端任务，导入现成 NPK 或 dnfmodel 成品，投稿、更新、管理本人作品与合集。兼容原来的“用布丁酱制作补丁”委托，支持作者自选制作 Skill。
---

# 布丁酱

按目标直接调用 MCP，或用同版 `pudding call 工具名` 传 UTF-8 JSON。桌面端用于看结果，关闭也能工作。连接有问题先用 `pudding_doctor`，需要时看[接入](references/hosts.md)和[排查](references/troubleshooting.md)。

- **管理已有作品**　按[作品管理](references/works.md)查本人作品，直接改资料、可见性或合集。更新文件沿用原作品编号。恢复成品用 `studio_publish restore`。
- **已有成品**　沿用作者的制作结果。已有工坊版本用 `studio_publish list`，外部成品走[成品导入与送审](references/works.md)。批量查重、按委托送审，逐件汇总。只有需要继续编辑原工程时才做 [dnfmodel 迁入](references/import-legacy.md)。
- **制作或返修**　查重后用 `studio_crafts` 按品类查工艺，优先沿用原项目或作者指定的方法。默认选同级 [官方制作](../puddingchan-craft/SKILL.md)（源码 `craft/SKILL.md`），自备工具也可直接做。按[工坊计划](references/workflows.md)记录关键结果。
- **查询与协作**　按需查[世界知识](references/knowledge.md)、[通用图像](references/independent.md#通用图像)、`studio_list_projects`、`studio_get_status`、`studio_frame_notes`。云端任务按[用点与渠道](references/hosts.md#云端用点)复用已确认的委托。状态不明先查原单，同批其余项目独立推进。

安装、用点与公开送审按玩家给定的范围执行。先给能打开的结果或审核记录，再报实花和下一步。
