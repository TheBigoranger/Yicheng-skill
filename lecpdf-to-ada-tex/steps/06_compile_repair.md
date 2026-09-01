# Step 06: Compile and Repair

## Goal

Compile the generated lecture `.tex` file with LuaLaTeX, fix fatal errors, and save a build log.

## Inputs

Use the lecture workspace:

```text
<lecture_id>/
```

Compile:

```text
<lecture_id>.tex
```

Generate:

```text
<lecture_id>.pdf
build_<lecture_id>.log
```

Use `lecture_id` from `source_info.json` (normalized ID such as `Lecture1`, or fallback ID when lecture number detection failed).

## Compile Location

Compile from inside the lecture workspace.

For Lecture 1, use the equivalent of:

```text
cd Lecture1
lualatex Lecture1.tex
```

The compiled PDF must remain inside the lecture workspace:

```text
Lecture1/Lecture1.pdf
```

Do not output the compiled PDF to the project root.

## Build Log

Save the build log as:

```text
build_<lecture_id>.log
```

Capture stdout and stderr if possible.

Do not delete the build log.

## Compile Passes

Run LuaLaTeX at least once.

Run additional passes if needed for:

- references;
- captions;
- table of contents;
- cross-references.

## Repair Rules

Fix fatal compile errors.

Common issues to repair:

- missing packages;
- missing image paths;
- unescaped special characters;
- invalid math syntax;
- unmatched braces;
- invalid environments;
- figure paths with spaces;
- malformed captions;
- minipage syntax errors;
- `enumitem` `leftmargin=*` under tagged PDF (`Missing number, treated as zero`);
- tagpdf luamml warnings when `unicode-math` is not loaded (set `\tagpdfsetup{math/mathml/luamml/load=false}`).

## Special Layout Repair Rules

Do not introduce:

```latex
\begin{minipage}[t]{...}
```

Use:

```latex
\begin{minipage}{...}
```

Do not change figure captions back to `Figure`.

Keep:

```latex
\captionsetup[figure]{name=ALT}
```

Do not replace cropped figures with full-page screenshots to make compilation easier.

Do not remove content silently to make compilation pass.

If content must be simplified to compile, record it in `manual_review_items.md`.

## Failure Handling

If compilation cannot be fixed after reasonable attempts:

1. record the issue in `manual_review_items.md`;
2. record compile status in `verification_report.md`;
3. stop and summarize the problem.

## Strict Rules

- Do not overwrite the original PDF.
- Do not output PDFs to the project root.
- Do not rename output files to `main.tex` or `main.pdf`.
- Do not delete required assets.
- Do not silently remove difficult content.