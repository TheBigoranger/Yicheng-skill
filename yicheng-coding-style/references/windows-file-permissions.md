# Windows File Publication And Consumer Permissions

Read this when code creates, copies, moves, or atomically replaces files consumed by another account; when publishing outputs from Codex on Windows; or when a workflow succeeds for the agent but fails for the user.

## Access Is Part Of The Output Contract

- A generated artifact is not delivered successfully until its intended consumer can access it with their normal privileges. Successful agent reads, hashes, tests, or builds do not establish access under another identity.
- Do not assume the agent, host user, terminal, editor, service, and elevated process use equivalent tokens. Compare actual identities and group attributes when diagnosing a discrepancy. A normal administrator account may have its administrator group marked deny-only.
- Preserve intended destination permissions when replacing existing files. For newly created outputs, verify the directory's intended inheritance policy; do not copy private staging ACLs into a shared/user workspace.

## Temporary Files And Atomic Replacement

On Windows, Python private temporary directories/files can carry restrictive DACLs. Moving or renaming a file, including `Path.replace` and same-volume `os.replace`, can preserve its original ACL rather than inherit permissions from its new directory. Merely placing `TemporaryDirectory` inside the project does not make it safe for publication. Treat `shutil.move` as a move with permission semantics that depend on its actual path; do not rely on incidental cross-volume copying.

For outputs intended to inherit normal destination permissions:

1. Validate all inputs and staged outputs before replacing accepted data.
2. Create a fresh sibling file in the actual destination directory with the intended inherited permissions. A reused temporary filename must not retain a stale private ACL.
3. Copy content into that sibling without copying the private source security descriptor, then atomically replace the final path. Copying bytes to a fresh destination is different from moving the existing private file.
4. If the destination intentionally uses a protected/custom ACL, preserve or explicitly apply that policy; do not enable inheritance merely to make a test pass.
5. Verify resulting access for the intended ordinary consumer. Keep existing atomicity and failure-preservation guarantees; do not replace atomic publication with an unvalidated in-place overwrite.

## Permission Failure Diagnosis And Repair

- Preserve complete stdout/stderr and application logs before cleaning, rerunning, or replacing artifacts. An OS-level `Permission denied` may appear only on stderr, leaving the application's log truncated. Diagnose the first causal error rather than downstream missing-reference or missing-output warnings.
- Inspect the failing artifact's owner, DACL, inheritance, parent directory, and actual consumer token. Check other relevant files from the same publisher; do not assume only the first failing file is affected.
- Save the original ACLs/paths and verify the intended destination policy. Scope repairs to identified artifacts within the authorized project; restoring parent inheritance with `icacls.exe <exact-path> /inheritance:e` is appropriate only when that inheritance is intended. Do not apply blanket ACL resets, broad ownership changes, Everyone full control, or elevated-user execution as routine fixes.
- Verify content hashes remain unchanged after permission-only repair. Fix the producer alongside existing artifacts so later regeneration does not recreate the failure.
- If `Set-Acl` requests `SeSecurityPrivilege` for an ordinary DACL repair, avoid escalating privileges unnecessarily: use an access-only operation such as the narrowly scoped `icacls` inheritance change when supported and authorized. A permission error does not justify bypassing a host approval denial.

## Regression And Delivery Evidence

- For a confirmed private-staging defect, add a Windows regression exercising the real publication path into a destination with the intended permissions. Verify outputs, including replacements, retain intended consumer access; demonstrate failure before the fix and success afterward where feasible.
- Account for temporary test-directory ACLs so the fixture itself does not invalidate the test. A passing test under the file's creator alone is insufficient evidence of cross-account access.
- Reproduce the original failed operation under the normal consumer account, repair it, and repeat the same operation and actual end-to-end entrypoint there. Record identity, exit status, and current artifact checks. An agent or elevated-admin build cannot substitute for this evidence.
- If the intended account cannot be exercised, distinguish ACL/static evidence from an actual consumer run and report the remaining gap. Do not claim the user's environment is fixed solely because the agent's environment passes.
