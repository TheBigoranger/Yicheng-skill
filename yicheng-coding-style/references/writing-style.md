# Code Writing Style

Use this reference when implementing, editing, refactoring, or reviewing source code under Yicheng Coding Style.

## Helper Ownership

- Keep a short single-use helper local or inline unless extraction creates a meaningful boundary or makes the behavior easier to test.
- Place a helper with the feature or domain that owns its behavior by default.
- Before adding reusable logic, search for existing implementations and extension points whose semantics actually match.
- Promote logic to a shared module only when it has a stable contract and multiple independent consumers. Do not create a catch-all `utils`, `common`, or `helpers` area merely because code may be reusable.
- Prefer a small local implementation when sharing would couple unrelated domains. Briefly explain that tradeoff when it materially affects maintenance.

## Naming

- Follow the repository and language conventions for casing, separators, exported names, and public APIs.
- Prefer the shortest name that remains clear in its scope; do not enforce a character or word-count ceiling.
- Use abbreviations only when they are established in the project, language, or problem domain. Do not shorten a name until its meaning becomes guesswork.
- Preserve exact domain, protocol, schema, and public-API terms when changing them would reduce traceability or compatibility.
- Keep naming style consistent within the project, package, and file. Do not introduce camelCase, snake_case, or another style merely because a name is long.
- Choose names that describe the role of a value or behavior without narrating the entire implementation.

## Function Boundaries

- Avoid helper chains that force readers to jump through several tiny functions to understand one local behavior.
- Do not hide simple branch or validation logic behind a helper unless it is reused or the enclosing function would become meaningfully clearer.
- When a function grows long but cannot realistically be split, use clear internal blocks, spacing, and comments to preserve readability.
