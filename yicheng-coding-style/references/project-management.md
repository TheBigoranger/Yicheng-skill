# Code Management

Use this reference when creating files, moving files, changing project layout, adding project documentation, or reviewing project structure under Yicheng Coding Style.

## Project Size And Layout

- In an early project with five or fewer code files, flat organization is acceptable.
- For small projects, source code may live directly in the root or in a designated source folder.
- Once the number of project files grows beyond the early stage, apply this guidance.
- Avoid squeezing all project code into one folder.
- Use clear folder-level organization and indexes.
- Separate core feature implementation from loaded libraries, helpers, shared utilities, and test code.
- Existing project conventions take priority for exact folder names, but not for allowing disorder when the project is growing.

## Shared Code Areas

- Put reusable library/helper logic in a predictable shared location.
- Prefer existing folders such as `lib`, `helpers`, `utils`, `shared`, `common`, or the project's established equivalent.
- If no shared folder exists and the project is no longer tiny, create one using the project's naming style.
- Keep core feature files focused on product or domain behavior; keep generic support code in the shared area.

## README Placement

- Use README files for basic project explanation.
- Do not overuse README files.
- READMEs should generally exist only at the project root and at important core-code locations.
- Add a nested README only when it explains a core subsystem that would otherwise be hard to navigate.
- Do not create README files as filler or as a substitute for clear code organization.

## Tests As Project Structure

- Project management must account for the existence of tests.
- Test files and folders should be organized as the project grows.
- Keep test layout discoverable from the source layout when the project conventions allow it.
- Avoid letting source files and test files accumulate in one crowded directory once the project is beyond the early flat stage.

## Structure Review Gate

- Before adding files, inspect the existing file count, source folders, shared-code folders, and test folders.
- For explicit invocation, record an exception if the resulting structure violates this guidance because an external framework or existing project convention requires it.
