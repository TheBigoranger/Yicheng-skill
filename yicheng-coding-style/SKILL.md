---
name: yicheng-coding-style
description: Apply Yicheng's code-writing, commenting, testing, and project-structure conventions when explicitly invoked or when a repository instruction adopts them. Load only the references matched by the task. Use the multi-agent delivery workflow only for an explicitly authorized project-wide effort.
---

# Yicheng Coding Style

Use this skill as a routing layer for code style, project management, comments, tests, Windows artifact publication, and project-level delivery workflows. Load only the references that match the current work.

## Precedence

Apply guidance in this order: the user's explicit requirements, repository instructions and established conventions, language or framework conventions, then this skill's preferences. Safety, permissions, and evidence requirements remain mandatory when their stated conditions apply. If a lower-priority preference is unsuitable, choose the clearer project-consistent option and briefly explain a material exception.

This skill supplies decision criteria only. It does not expand the requested scope, authorize file changes, or authorize delegation.

## Routing

- For source-code implementation, modification, refactoring, or review, load [writing-style.md](references/writing-style.md). When code is written or changed, also load [comments.md](references/comments.md).
- Load [testing.md](references/testing.md) when observable behavior could change, a defect is being fixed, tests are being added or changed, or verification is requested. A comment-only edit does not activate testing unless comments affect generated output, doctests, or tooling.
- For Windows artifact publication, file replacement across account or permission boundaries, or agent/user access discrepancies, load [windows-file-permissions.md](references/windows-file-permissions.md), including when this skill is implicitly matched.
- When files, folders, package layout, README placement, or project structure are affected, also load [project-management.md](references/project-management.md).
- Load [multi-agent-delivery.md](references/multi-agent-delivery.md) only when the user or a governing instruction explicitly authorizes subagents or delegated review for project-wide construction, rewrite, architecture migration, or broad restructuring. Project size alone does not authorize a fleet. Also load writing, comments, testing, and project-management references; load the Windows reference only when its own trigger applies.
- When this skill is implicitly matched, use this entrypoint as a lightweight reminder and load a detailed reference only when its routing condition is met.
