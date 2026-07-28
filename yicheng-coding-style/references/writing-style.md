# Code Writing Style

Use this reference when implementing, editing, refactoring, or reviewing source code under Yicheng Coding Style.

## Helper Placement

- Helper functions are allowed when they reduce real complexity.
- If a helper is short, obvious, and only used inside one function, usually implement it in place instead of creating layered helper chains.
- If a helper is generally useful, or its target is not limited to the current function, prefer placing it in a public `lib`, `helper`, utility, shared, or common area.
- Before creating a reusable helper, inspect the project for existing common library/helper folders and reusable utilities.
- If no suitable shared folder exists and the project size justifies one, create a shared area that follows the project's existing naming and layout conventions.
- Do not create a shared helper area for tiny projects unless the helper is clearly reusable and would otherwise create duplication.

## Naming

- Function names and variable names should be simple, readable, and short.
- Prefer abbreviated words for variables when the abbreviation is common, recognizable, and consistent with the surrounding code.
- A single variable identifier should preferably stay within 10 letters when practical.
- Prefer lower camelCase for functions and variables where the language ecosystem allows it.
- Keep function and variable naming style consistent within the project, package, and file.
- If a function or variable name must be long, and is at least three words, use underscores to preserve readability where the language style permits it.
- If a name exceeds the 10-letter preference, it should be because the shorter or abbreviated form would be unclear, conflict with project conventions, or break a public/domain/API term.
- Do not mix naming styles casually. Use underscores for long names only when that choice fits the surrounding language and project conventions.
- Choose compact names that describe the role of the value or behavior without turning the name into a sentence.
- Avoid private one-off verbose names when a short, conventional abbreviation would remain readable.

## Reuse And Duplication

- Avoid overlapping implementations.
- Before writing new functionality, inspect existing `lib`, `helper`, utility, shared, or common code to find reusable logic.
- The same functional logic should not be implemented twice.
- New code should prefer reuse or extension over duplicate behavior.
- If existing logic is almost but not quite suitable, prefer a small extension or parameterization when it stays readable and does not create speculative abstraction.
- If reuse would make the code harder to understand than a direct implementation, document the reason as an exception during explicit invocation.

## Function Shape

- Keep functions focused on one coherent responsibility.
- Avoid helper chains that force readers to jump through several tiny functions to understand one local behavior.
- Do not hide simple branch or validation logic behind a helper unless it is reused or the enclosing function would become meaningfully clearer.
- When a function grows long but cannot realistically be split, use clear internal blocks, spacing, and comments to preserve readability.
