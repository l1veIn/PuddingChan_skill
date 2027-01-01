---
name: puddingchan-craft
description: 布丁酱官方 DNF 美术制作工艺。用于从参考图或创意绘制定妆、制作动作、特效、武器、语音和其他补丁，或继续修帧、审图、封包。已完成作品的导入、投稿与管理交给 puddingchan。
---

# 布丁酱官方制作

1. 用同级 `puddingchan` 的 MCP 或 CLI 查重。按[目标类型与角色工序](references/production.md)选工艺，用[原版与共享范围](../puddingchan/references/dnf-semantics.md)核对职业、图层与握点。续作先看 `studio_get_status` 与已有原片，标注看 `studio_frame_notes`。
2. 新项目用 `studio_init_project`，组合委托按独立作品拆分。用[项目计划](../puddingchan/references/workflows.md)组织工作，`studio_step_event` 补充外部完成的步骤和真实对照。
3. 估算时间和用点，按玩家选定渠道推进。角色按职业画布另绘 DNF 原生像素定妆，默认在对话选款，受托代选时直接选定。选款用 `studio_decision answer` 记录。
4. 逐组看动作与带装对照，技术复核用 `studio_checkpoint` 记录。返修先查原片和相邻帧，保留最好版本。连续尝试没改善就换方法，说明具体帧和代价，其他动作照常推进。
5. [回读交付](../puddingchan/references/delivery.md)，先给能打开的成品或对照，再报实花和下一步。玩家要亲看时留在成品预览，已委托自动投稿时直接交给 `puddingchan` 送审。

共享文档从已安装的 `puddingchan` 根目录读取。直接使用开源源码时，该目录是本文件的上级目录。
