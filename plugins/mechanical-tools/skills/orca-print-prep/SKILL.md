---
name: orca-print-prep
description: Tune FDM print parameters and verify meshes, OrcaSlicer projects and toolpaths. 用于已有 STL 改版对比、摆放方向、材料预设、层高墙数、支撑、3MF 排盘、切片和逐层走线检查。涉及机械设计或改件的整套流程由 solidworks-to-orca 协调。
---

# OrcaSlicer Print Preparation

主会话单独调用时，每次新建只执行 `orca-print-prep` 的独立子代理，不继承主会话。Codex 用 `collaboration.spawn_agent`，指定 `fork_turns="none"` 和新任务名。其他宿主用等效的全新隔离任务。只发“独立执行者”、本文件绝对路径、本次目标与边界、相关需求和用户决定原话、修订及必要文件路径。等待结果，代为展示、提问与交付。续办或重试重新派发，不能隔离就报告阻塞。主会话不加载下文链接或直接执行。

受上级明确委派的独立执行者按[打印准备流程](references/print.md)执行，按需查[网格与切片核验](references/evidence.md)。不再委派，不改原生 CAD。待验设计不得当作外来件，验收前禁止打印导出、预切片或进入 Orca。**不上传、不排队、不打印。**

遇到决策点即返回主会话，附推荐在前的一个问题。交回阶段状态、修订、对象及盘号、参数变更与理由、证据和产物绝对路径、警告与未核项。需要改设计时交回具体失效、实值、限制及证据，停止切片。只读检查仅报告所查范围。
