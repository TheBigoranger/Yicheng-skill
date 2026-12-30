---
name: orca-print-prep
description: Tune FDM print parameters and verify meshes, OrcaSlicer projects and toolpaths. 用于已有 STL 改版对比、摆放方向、材料预设、层高墙数、支撑、3MF 排盘、切片和逐层走线检查。涉及机械设计或改件的整套流程由 solidworks-to-orca 协调。
---

# OrcaSlicer Print Preparation

单独调用与上级协调采用同一分工。主会话按[独立语义复核](references/semantic.md)，在 Codex 中串行使用 `collaboration.spawn_agent`，每次指定 `fork_turns="none"` 和新任务名。其他宿主使用等效的全新隔离任务。只委派本技能。主会话只传角色、本文件绝对路径、本次目标与边界、原话、用户决定、修订及必要路径，核实身份、展示结果并代问。续办或重试重新派发，不能隔离就报告阻塞。

1. **独立执行者**读[打印准备流程](references/print.md)，由 LLM 理解全部原话并写出 `request.txt` 和结构化 `print.json`，返回候选指纹及路径后停止。只读网格、元数据或不落地的咨询可直接报告所查范围。
2. **独立审查者**按[独立语义复核](references/semantic.md)先读原话，再查[参数格式](references/print.md#打印参数)及候选参数，逐项核对来源、修订、范围、盘号、对象份数、设备、耗材、工艺和否定限制，只写 `semantic.json`，不得改方案或执行。
3. 主会话核实审查通过后另派新的**独立执行者**。先按[复核交接](references/semantic.md)运行 `--handoff`，再跑 `check.py print-plan FOLDER`，再按[打印准备流程](references/print.md)及[网格与切片核验](references/evidence.md)执行。任何输入或参数变化均重走独立复核。各角色不再委派。

不改原生 CAD。自制或改版件须有现行设计复核、验证回执与验收。`solidworks-design` 试件流程的试件改凭 `trial` 回执和用户对试件的确认原话。旧回执缺证时退回设计，仍可只读核查已有文件。待验设计不得当作外来件，成品验收前禁止打印导出、预切片或进入 Orca。**不上传、不排队、不打印。**

遇到决策点即返回主会话，附推荐在前的一个问题。交回阶段状态、修订、对象及盘号、参数变更与理由、证据和产物绝对路径、警告与未核项。需要改设计时交回具体失效、实值、限制及证据，停止切片。只读检查仅报告所查范围。
