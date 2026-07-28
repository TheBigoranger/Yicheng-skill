# Multi-Agent Audit

Use this reference only for project-level builds, project-level rewrites, architecture migrations, or broad restructuring under Yicheng Coding Style.

## Activation Gate

- Multi-agent audit is only considered for project-level builds and project-level rewrites.
- Before starting a fleet, determine whether a multi-agent writing/review fleet already exists.
- If this skill, another skill, or another part of the workflow has already created a similar fleet, do not create a duplicate.
- The fleet is sequential, not parallel-first.
- Do not start this workflow for ordinary small code edits, narrow bug fixes, or isolated test additions.

## Role Boundaries

- Coordinator coordinates, evaluates, reads agent outputs, reports progress to the main agent, and decides loop continuation.
- Writer handles working/source code only.
- Tester handles tests and test execution.
- Manager handles comments and project-structure review.
- Preserve role boundaries even when the same main agent must simulate the phases because subagents are unavailable.

## Sequential Lifecycle

1. Start a coordinator agent first.
2. Coordinator loads code-management guidance.
3. Coordinator reports progress to the main agent.
4. Coordinator reads the outputs of the other agents.
5. Coordinator has the longest lifecycle and is released last.
6. Start a writer agent.
7. Writer loads writing-style, project-management, and comments guidance.
8. Writer writes only working/source code.
9. Writer must not touch test code.
10. Writer waits for acceptance and feedback.
11. Writer only exits when coordinator says the task is complete.
12. Start a tester agent only after writer has finished source code.
13. Tester loads testing and comments guidance.
14. Tester writes tests.
15. Tester runs tests.
16. Tester reports test data to coordinator.
17. Tester waits for coordinator instructions after running tests.
18. Start a manager agent only after tester has run tests.
19. Manager loads comments and project-management guidance.
20. Manager first checks whether comments meet the standard.
21. If comments do not meet the standard, manager improves comments according to the rules.
22. Manager then gives project-structure feedback to coordinator.
23. Coordinator studies writer output, tester data, and manager feedback.
24. Coordinator decides whether to send work back to writer.
25. If another loop is needed, repeat writer -> tester -> manager -> coordinator.
26. Stop only when collected data satisfies the coordinator and main agent.

## Loop Decision

- Coordinator should continue the loop when tests fail, core behavior is incomplete, source code violates writing-style gates, comments fail the comments gate, or project structure is not acceptable.
- Coordinator should stop when source behavior, tests, comments, and structure satisfy the loaded references and the main agent's task criteria.
- Coordinator should report the reason for each loop and the specific role that must act next.

## Fallback Without Subagents

- If subagents are unavailable, the main agent should simulate the same phases sequentially and clearly report that no real fleet was created.
- The simulated sequence must still preserve the writer -> tester -> manager -> coordinator order.
- The fallback must not skip testing, comment review, or structure review just because no real fleet exists.
