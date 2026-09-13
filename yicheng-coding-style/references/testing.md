# Code Testing

Use this reference when observable behavior could change, a defect is being fixed, tests are being added or changed, or verification is requested under Yicheng Coding Style.

## Behavior And Risk Mapping

- Map changed requirements and externally observable behavior to stable assertions.
- For a defect fix, add a regression case that fails before the fix and passes afterward when practical.
- Derive expected values independently from the implementation. Do not copy the implementation's logic into the test and mistake agreement for correctness.
- Cover core behavior and meaningful helper logic. Select boundaries, invalid use, dependency failures, concurrency, or fault injection according to the feature's risk and blast radius.
- Treat line or branch coverage as supporting evidence, not proof that behavior is correct.

## Invalid-Use And Adversarial Checks

- Identify incorrect, malformed, unauthorized, out-of-range, or otherwise invalid use cases that are plausible and material for the feature; do not add a token invalid case solely to satisfy a count.
- Assert that invalid use fails clearly through the project's expected error, status, return value, validation message, or exception pattern.
- Test boundaries such as empty input, extrema, missing or duplicate values, type mismatches, and unavailable dependencies only when they are meaningful to the contract.

## Test Organization

- Organize tests around stable behavior, feature boundaries, or the repository's established convention rather than requiring one test file per source file.
- Keep related scenarios discoverable and avoid fragmenting one feature across many files without a clear benefit.
- Split a large suite by risk or major behavior, and add an aggregate entrypoint only when the test runner or repository convention benefits from it.

## Helper Tests

- Test helpers directly when they expose a stable shared contract or when public behavior cannot localize failures clearly.
- Do not over-test tiny private helpers that merely expose implementation details and are already covered through public behavior.
- When a helper is promoted to a shared module, add focused contract tests unless existing tests already cover the behavior independently.

## Verification Evidence

- Run the relevant test set after changing observable behavior or tests when the environment allows it.
- Record the exact command, exit status, and any meaningful failures or skipped checks. A statement such as "tests passed" without identifying the executed check is insufficient.
- If tests cannot be run, report the reason, list the exact command that should be run, and distinguish the result as unverified.
- Do not call work complete without passing verification proportional to the changed behavior or clearly recording the remaining verification gap.
