---
name: solidworks-design
description: Design and validate mechanical parts and assemblies in SolidWorks. 用于机械结构设计、工装夹具、选材、锁扣联动与榫卯结构库、方案图、原生 CAD、受力与运动仿真、装配动画、卡死空转排查、可打印性和设计验收。跨阶段任务由 solidworks-to-orca 协调。
---

# SolidWorks Mechanical Design

单独调用和总入口协调遵守同一顺序。主会话在 Codex 中每次用 `collaboration.spawn_agent`，指定 `fork_turns="none"` 和新任务名。其他宿主使用等效的全新隔离任务。只委派本技能的一个角色。只传角色、技能绝对路径、目标、原话、用户决定、修订、范围及必要文件和摘要。等待最终答复，代为展示和提问。续办、重试也新派，不能隔离就停止。

1. **独立执行者准备方案**。按[设计流程](references/design.md)和[核验命令与数据](references/evidence.md)，由 LLM 理解原话，完成每个方案的图、`request.txt`、`proposal.json` 和 `criteria.json`。按[独立语义复核](references/semantic.md)交回候选指纹后停止。纯咨询、检索、只读几何核查可直接报告其范围。
2. **独立审查者**。主会话另派新代理，按[独立语义复核](references/semantic.md)先读用户原话，再按[结构化判据](references/evidence.md#结构化检查)核对参数。只写 `semantic.json`，交回判定、问题和两份摘要。不得生成方案、修改参数或代签。
3. **独立执行者生成确认卡**。主会话核实独立任务及摘要后新派。按[复核交接](references/semantic.md)执行 `--handoff` 后才可出表，交主会话逐图展示和留存各方案的原始 SHA-256。由主会话 LLM 判断用户是否明确共同确认方案和判据，含糊或附带改动时不得确认。
4. **独立执行者续办**。转交用户原话、明确选择、图、表路径、展示时原始摘要及独立复核证据。缺失不得现算替代。签认后先将 `approval_sha256` 交主会话独立保存，核对后再建模。每次续办核对签认文件原摘要。按确认范围建模、验证、送验。对已确认的同一版保留原复核凭据。任何候选输入变化须新版本重审重签。

各角色不再委派、不调用打印技能、不进入 Orca。遇到决策点交回推荐在前的一个问题。报告阶段状态、修订、成果、证据绝对路径、未核项及下一步。方案确认仅授权建模。**用户明确验收本版前禁止打印导出。** 验收且获准导出后，交回打印件清单与份数、文件指纹、单位基准、材料、层向和工艺限制。
