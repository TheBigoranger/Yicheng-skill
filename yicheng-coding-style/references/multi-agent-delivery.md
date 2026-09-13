# Multi-Agent Delivery

Use this reference only when the user or a governing instruction explicitly authorizes subagents or delegated review for project-wide construction, rewrite, architecture migration, or broad restructuring.

## Activation Gate

- A large task does not by itself authorize creating subagents. Obtain authorization from the request or an applicable governing instruction.
- Do not start this workflow for ordinary edits, narrow bug fixes, or isolated test additions.
- Before creating agents, check whether an equivalent implementation or review fleet already exists. Reuse it or avoid duplication.
- Define the shared scope, acceptance criteria, write boundaries, and integration owner before delegation.

## Responsibilities

- The coordinator owns scope, acceptance criteria, integration, verification freshness, and the final evidence-based decision.
- Implementation work may include source and paired tests when test-first development or tight source-test iteration is useful.
- A test owner selects and runs checks independently enough to detect implementation mistakes rather than reproduce them.
- An independent reviewer examines behavior, comments, structure, integration risks, and evidence without assuming that passing coverage proves correctness.
- Assign responsibilities according to the task. Do not create one agent per named role when fewer agents can preserve independence and complete the work safely.

## Scheduling And Write Boundaries

- Use a dependency-aware schedule. Test design may precede implementation, and independent research or review may run in parallel when permitted.
- Serialize work only when one result genuinely depends on another or simultaneous edits would collide.
- Give each writing agent a clear file or responsibility boundary. Inspect the current worktree before integration and preserve unrelated changes.
- Agents may propose cross-boundary changes, but the integration owner decides and applies them without silently overwriting another writer's work.

## Verification Invariants

- Map acceptance criteria to observable checks before declaring completion.
- Any code change after a successful test run invalidates the affected evidence. Rerun the relevant checks, including after comment or documentation edits that touch source files, generated output, doctests, or tooling.
- A failing or incomplete check returns work to the responsible implementation owner with the exact failure and expected outcome.
- The coordinator stops only when behavior, tests, comments, structure, and integration satisfy the task criteria, or when the remaining gap is explicitly reported.

## Fallback Without Subagents

- If subagents are unavailable or unauthorized, continue as a normal single-agent workflow. Do not claim to have simulated independent review.
- Preserve the same acceptance, testing, comment, structure, and verification-freshness gates that apply to the work.
