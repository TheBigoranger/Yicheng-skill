# Code Testing

Use this reference when writing, modifying, or reviewing tests under Yicheng Coding Style.

## Coverage Expectations

- Project code should have tests.
- Tests must cover core functionality.
- Tests must check helpers where helpers carry meaningful logic.
- Tests must check boundary conditions.
- Tests must not only test normal behavior.
- Tests must include adversarial or invalid-use checks to ensure incorrect usage fails clearly.
- Test coverage should be comprehensive enough for the feature's risk and blast radius.

## Invalid-Use And Adversarial Checks

- For each meaningful feature, identify at least one incorrect, malformed, unauthorized, out-of-range, or otherwise invalid use case when such a case exists.
- Assert that invalid use fails clearly through the project's expected error, status, return value, validation message, or exception pattern.
- Do not silently accept bad inputs in tests unless silent acceptance is the documented behavior.
- Include boundary cases around empty input, minimum and maximum values, missing fields, duplicate values, type mismatches, and unavailable dependencies when relevant.

## Test Organization

- Test code should follow the same project-management rules as source code.
- When tests grow, organize them into folders.
- In general, one source file should correspond to one test file.
- If there are not many test dimensions, nearby or related features may be tested together.
- A single feature should not be split across too many test files without reason.
- If an important feature has many test dimensions, split tests by major direction.
- When test files are split by direction, use a batch or aggregate test file only if the project's test runner or conventions benefit from that structure.

## Helper Tests

- Test helpers directly when they contain meaningful logic, are public/shared, or are likely to be reused.
- Do not over-test tiny private helpers that merely expose implementation details and are already covered through public behavior.
- When a helper is promoted to a shared `lib`, `helper`, utility, or common area, add focused tests unless existing tests already cover the behavior clearly.

## Execution Gate

- Run the relevant test set after writing or changing tests when the environment allows it.
- If tests cannot be run, report the reason and list the exact test command that should be run.
- For explicit invocation, do not call work complete without either passing verification or clearly recording the verification gap.
