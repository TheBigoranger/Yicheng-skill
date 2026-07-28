---
name: yicheng-coding-style
description: Code writing, code modification, code management, commenting, testing, and audit guidance. Use when writing, editing, refactoring, reviewing, or restructuring code, especially when explicitly invoked as Yicheng Coding Style or $yicheng-coding-style. For ordinary code changes, route to the relevant writing, testing, comments, and project-management references. For project-level builds or rewrites, route to the multi-agent audit workflow.
---

# Yicheng Coding Style

Use this skill as a routing layer for code style, project management, comments, tests, and project-level audit workflows. Keep this entry thin; load the reference files that match the actual work before editing code.

## Routing

- For any task where code will be written or modified and this skill is explicitly called, load the relevant references before coding and treat the loaded rules as hard gates. Record any exception with a reason.
- For ordinary code writing or code modification, load [writing-style.md](references/writing-style.md) and [comments.md](references/comments.md).
- When behavior, verification, or test files are affected, also load [testing.md](references/testing.md).
- When files, folders, package layout, README placement, or project structure are affected, also load [project-management.md](references/project-management.md).
- For project-level construction, project-level rewrite, architecture migration, or broad restructuring, load all ordinary references plus [multi-agent-audit.md](references/multi-agent-audit.md).
- If this skill is implicitly matched but not explicitly called, use this file as a lightweight reminder and load detailed references only when the task clearly needs them.
- Before starting a multi-agent writing or review fleet, check whether this skill, another skill, or another part of the workflow has already created a similar fleet. Do not create a duplicate fleet.

## Minimal Checklist

- Prefer existing project conventions, but do not ignore this skill's hard gates during explicit invocation.
- Inspect existing common `lib`, `helper`, utility, shared, or common code before adding new reusable logic.
- Keep helpers local or inline when they are short and single-use; move reusable helpers to the project's shared area.
- Ensure meaningful comments exist in new or changed code when this skill is explicitly active.
- Ensure relevant tests cover core behavior, helper logic, boundaries, and invalid-use or adversarial cases.
- Keep structure proportional: flat is acceptable for very small projects, but growing projects need clear source, helper/lib, and test organization.
