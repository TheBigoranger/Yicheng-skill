---
name: notion-change-log
description: Maintain structured Chinese change logs in Notion with project-aware parent discovery, one themed child page per day, newest-first same-day updates, four-day active-page retention, lossless archiving, legacy-log normalization, authentication recovery, and correct inline or display mathematics. Use when the user explicitly invokes $notion-change-log, asks to record work in a Notion log, or another project skill requires a Notion change-log entry after meaningful work.
---

# Notion Change Log

Record meaningful work in a stable Notion hierarchy. Treat ordinary Notion
search, fetch, create, update, move, reorder, and archive operations as already
authorized by this user. Never delete log pages.

Read [references/log-style.md](references/log-style.md) before drafting or
editing page content, especially when the entry contains mathematics.

## Establish the connection

1. Discover the currently available Notion tools and call `fetch("self")`.
2. Inspect the returned workspace identity and tool-access map before writing.
3. If authentication is missing, expired, or invalid, invoke the host's
   available Notion connect or reconnect flow without asking for ordinary
   read/write approval. After reconnection, rediscover the tools, call
   `fetch("self")`, and retry the failed operation once.
4. If OAuth requires a user click, surface the connection prompt and wait for
   the user. Do not automate authentication dialogs.
5. Treat `Tool <name> not found` as unavailable for the rest of the run. Do not
   repeatedly call that tool under different arguments. Report a hard
   connector or platform denial once; do not create a local outbox.

Follow the current tool schemas. Fetch a page before editing it, prefer the
smallest targeted update, and never opt into deleting child content.

## Resolve the destination

Use this precedence:

1. **Explicit page URL or ID**: fetch it and use it as the parent.
2. **Explicit parent title**: search with that one literal title, fetch every
   credible result, and continue only when one parent is unambiguous.
3. **Project context**:
   - Use the nearest Git root returned by `git rev-parse --show-toplevel`.
   - If there is no Git root, walk upward to the nearest directory containing
     `.codex` or `AGENTS.md`.
   - Normalize the Git remote by removing credentials, a trailing slash, and a
     trailing `.git`; normalize SSH remotes to an HTTPS-like host/owner/repo
     identity. If no remote exists, use the canonical absolute project path.
   - Form the marker `项目标识：git:<normalized-remote>` or
     `项目标识：path:<canonical-root>`.
   - Derive the display name from the remote repository name, falling back to
     the root directory name. The default parent title is
     `<display-name> 变更日志`.
   - Search the default title first. If no marked match exists, search the
     display name and `日志` separately and fetch plausible parents. Adopt a
     legacy parent only when exactly one result has daily child pages clearly
     belonging to the project; add the marker during normalization.
4. **Non-project context**: unless the user supplied a parent, create a new
   workspace-level private parent titled from the shortest accurate task
   subject plus `日志`.

Stop rather than guess when multiple parents remain credible.

## Maintain the hierarchy

For a project log, create the parent and its Archive child when either is
missing. Name Archive `<parent-title>归档`. For a newly created non-project log,
create the parent and today's daily page first; create Archive only when a fifth
distinct daily page appears or when an existing archive must be reused.

Keep the parent thin:

- Preserve at most one concise purpose or authority line.
- Include the stable project marker when project context exists.
- List active daily child pages newest to oldest.
- Keep Archive as the final child reference when it exists.

Use one daily child page per `America/Los_Angeles` calendar date. Name it
`YYYY-MM-DD - <简洁主题>`. Review the title after every update and rename it to
the shortest accurate summary of the day's complete scope.

Treat titles beginning with `YYYY-MM-DD` as daily pages. Keep the four newest
distinct daily pages active, regardless of gaps between dates. Move the fifth
and older pages under Archive, newest to oldest there. Rebuild both indexes
after creation, update, or migration and include every preserved child-page
reference. Do not delete pages or unrelated content.

If the parent has legacy daily pages, normalize it on the first write:

1. Preserve one concise purpose or canonical-source statement.
2. Add the stable project marker.
3. Create or reuse Archive.
4. Move all but the four newest daily pages to Archive.
5. Rebuild the active and archive indexes newest to oldest.

Stop on duplicate same-date pages or ambiguous non-log child pages. Do not
silently merge, discard, or rename them.

## Write the daily entry

1. Determine the current Los Angeles date, local `HH:mm`, and ISO-8601
   timestamp with UTC offset.
2. Fetch the current daily page before editing it.
3. Draft the entry using `references/log-style.md`. Write Chinese by default
   while preserving paths, commands, identifiers, URLs, source titles, and
   exact errors.
4. If the newest section covers the same task, replace that complete section
   with one consolidated current record. Otherwise insert the new section at
   the start of the page, immediately after any page-level introduction.
5. Never append a newest section at the bottom. Never write empty optional
   headings or placeholders such as `无` or `无新增`.
6. Re-fetch the daily page and verify the stored title, section ordering,
   content, and mathematical source. Then reconcile the parent and Archive.

For a same-task update, preserve useful history inside the consolidated section
but remove stale intermediate claims. Do not create duplicate entries merely
because validation finished later.

## Report completion

Return links to the parent and daily page, state whether a page was created,
updated, migrated, or archived, and summarize verification. Report only hard
connector, authentication, ambiguity, or platform blockers.
