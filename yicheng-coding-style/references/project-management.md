# Code Management

Use this reference when creating files, moving files, changing project layout, adding project documentation, or reviewing project structure under Yicheng Coding Style.

## Layout Decisions

- Follow the repository and framework layout unless the requested change exposes a concrete navigation, ownership, dependency, or testing problem.
- Keep code that changes together under the same feature or domain owner. Do not reorganize solely because a file-count threshold has been crossed.
- Split a module when it develops a stable public contract, independent consumers, distinct dependencies or tests, or a clear ownership boundary.
- Preserve dependency direction: domain code should not depend on a catch-all shared area whose ownership and contract are unclear.
- Keep restructuring proportional to the requested work; report a broader structural concern instead of expanding a narrow change.

## Shared Modules

- Keep support logic with its owning feature until multiple independent consumers and a stable contract justify promotion.
- Search existing domain modules and extension points before creating a new shared module.
- Extend an existing module only when its semantics and ownership match; do not force reuse across unrelated domains to remove superficial duplication.
- Name a new shared module for the capability or contract it owns. Avoid introducing generic `utils`, `common`, or `helpers` containers without an established repository convention and clear ownership.

## README Placement

- Keep project-wide setup and entrypoint information at the root documentation location established by the repository.
- Add subsystem documentation near its owner only when the subsystem has a stable boundary and cannot be navigated from code and existing documentation.
- Do not create README files as filler or as a substitute for clear code organization.

## Tests As Project Structure

- Follow the repository's established colocated or mirrored test layout.
- Keep tests discoverable from the behavior or module they verify; do not reorganize them solely to mirror every source file.

## Structure Review Gate

- Before adding or moving files, inspect the owning module, dependency direction, existing extension points, test layout, and repository conventions.
- In the handoff, explain a new boundary or shared module when its ownership is not self-evident from the layout.
