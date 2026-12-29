---
name: solidworks-design
description: Design and validate mechanical parts and assemblies in SolidWorks. 用于机械结构设计、工装夹具、选材、锁扣联动与榫卯结构库、方案图、原生 CAD、受力与运动仿真、装配动画、卡死空转排查、可打印性和设计验收。跨阶段任务由 solidworks-to-orca 协调。
---

# SolidWorks Mechanical Design

主会话单独调用时，每次新建只执行 `solidworks-design` 的独立子代理，不继承主会话。Codex 用 `collaboration.spawn_agent`，指定 `fork_turns="none"` 和新任务名。其他宿主用等效的全新隔离任务。只发“独立执行者”、本文件绝对路径、本次目标与边界、相关需求和用户决定原话、修订及必要文件路径。等待结果，代为展示、提问与交付。续办或重试重新派发，不能隔离就报告阻塞。主会话不加载下文链接或直接执行。

受上级明确委派的独立执行者按[设计流程](references/design.md)执行，按需查[核验命令与数据](references/evidence.md)。不再委派，不调用打印技能，不进入 Orca。**用户明确验收本版之前不得打印导出。**

遇到决策点即返回主会话，附推荐在前的一个问题。交回阶段状态、修订、成果和证据绝对路径、未核项及下一步。选型附每套图、判据表与展示时的 SHA-256，送验附验证结果。需要切片时仅在本版验收且获准导出后交接打印件清单、份数、文件指纹、单位基准、材料、层向和工艺限制。不得把方案确认当作成品验收。
