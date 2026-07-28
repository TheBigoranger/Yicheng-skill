# Code Comments

Use this reference when writing, modifying, or reviewing code comments under Yicheng Coding Style.

## Comment Requirement

- Code writing must pay attention to comments.
- Do not generate code with zero comments when this skill is explicitly active.
- Comments must improve readability; avoid noisy comments that only repeat obvious code.
- Balance this comment-heavy requirement with project language conventions, but explicit invocation still requires meaningful comments.

## Function Comments

- Functions should have descriptions.
- Function comments should describe how to call the function when that is not obvious.
- Core code should include examples where useful.
- Function comments should explain purpose, important inputs, important outputs, side effects, and failure behavior when those are not obvious from the signature.
- Do not add large ceremonial docblocks to trivial functions unless the surrounding project style requires them.

## Block And Inline Comments

- Important function blocks should have nearby comments.
- Important block comments should explain why the logic exists, not merely restate what the code says.
- Comments should explain naming reasons for variables when the name may not be self-evident.
- Add inline comments appropriately, especially around non-obvious branches, invariants, or failure handling.
- Prefer comments that preserve future reasoning: constraints, tradeoffs, assumptions, invariants, and why a simpler-looking approach is wrong.

## Spacing And Separators

- If a file contains multiple functions, separate them with clear spacing and, where appropriate, lightweight separators.
- If a function is especially long and cannot realistically be split, use spacing and separators to preserve readability.
- Keep separators lightweight and consistent with the file's language and project style.
- Do not use separators to hide a function that should be split into clearer units.

## Review Gate

- For explicit invocation, inspect new and changed files for meaningful comments before finishing.
- If a project convention discourages comments in a specific location, record that as an exception and place the explanation where it best preserves readability.
