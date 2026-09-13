# Code Comments

Use this reference when writing, modifying, or reviewing code comments under Yicheng Coding Style.

## Preserve Decision Context

- Use comments to preserve information that is not apparent from the code: intent, constraints, assumptions, invariants, tradeoffs, and failure behavior.
- Do not require comments by count. Zero new comments is acceptable when changed code is self-explanatory and the repository does not require API documentation.
- Follow project and language documentation conventions. Avoid comments that repeat names, signatures, or obvious control flow.
- Document public APIs and complex functions when the project convention calls for it or when their contract is not apparent from the signature.
- Include a compact usage example when it resolves a non-obvious calling convention more clearly than prose.
- Describe side effects and failure behavior when they are not apparent from the signature or type system.
- Do not add large ceremonial docblocks to trivial functions unless the surrounding project style requires them.

## Placement

- Put an explanation next to the invariant, surprising branch, or failure path it protects.
- Explain why a simpler-looking implementation is wrong when future simplification would reintroduce a defect.
- Use lightweight separators only when they follow the file's existing convention and improve navigation; do not use them to disguise a missing code boundary.

## Review Gate

- Inspect changed code for undocumented assumptions, invariants, constraints, surprising branches, and failure handling before finishing. Do not use comment count as the gate.
- If the project keeps this reasoning outside source files, use its established documentation location rather than adding a local exception.
