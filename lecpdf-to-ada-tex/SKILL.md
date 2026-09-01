---
name: lecpdf-to-ada-tex
description: >-
  Converts lecture or course PDFs into structured, accessibility-minded LaTeX
  (semantic headings, lists, math, figures with alt text, tables). Use when the
  user mentions LecPDF-to-ADA-tex, lecture PDF to LaTeX, accessible TeX from
  PDF, ADA-friendly course notes, or remediating PDFs into source they can compile.
---

# LecPDF-to-ADA-tex

## Default Behavior

Process exactly one PDF per run unless the user explicitly requests otherwise.

After finishing one PDF, stop immediately and wait for user review.

Do not automatically continue to another PDF.

## Required Step Order

Follow these step files in order:

1. `steps/01_prepare_workspace.md`
2. `steps/02_extract_content.md`
3. `steps/03_generate_tex.md`
4. `steps/04_figure_crop_layout.md`
5. `steps/05_accessibility_alt.md`
6. `steps/06_compile_repair.md`
7. `steps/07_verify_stop.md`

Before starting each stage, read the corresponding step file.

Do not skip stages unless the user explicitly asks.

## Input

The input is one lecture PDF.

The PDF may be located in:

```text
project root
input_pdfs/
any user-specified relative path
```

The PDF name may look like:

```text
Lec. 1 - Particle Kinematics and Dynamics.pdf
Lec1_Particle_Kinematics.pdf
Lecture 1 - Introduction.pdf
```

## Lecture ID Detection

Detect the lecture number from filename patterns such as:

```text
Lec. 1
Lec 1
Lec1
Lecture 1
lecture_1
```

Normalize the output lecture ID as:

```text
Lecture1
Lecture2
Lecture3
```

If no lecture number can be detected, use the original PDF filename with "_ada" suffix as the fallback name:

```text
original_filename_ada
```

and record the uncertainty in `manual_review_items.md`.

## Workspace Structure

For each processed PDF, create a self-contained workspace in the current project root by default:

```text
Lecture<number>/
```

Example:

```text
Lecture1/
  pages/
  pics/
  Lecture1.tex
  Lecture1.pdf
  build_Lecture1.log
  source_info.json
  content_plan.md
  accessibility_notes.md
  manual_review_items.md
  verification_report.md
```

Do not use:

```text
main.tex
main.pdf
```

Do not name generated files after the full original PDF stem.

Do not overwrite the original input PDF.

## Non-Negotiable Rules

- Process only one PDF unless the user explicitly asks for batch processing.
- Stop after one PDF and wait for user review.
- Do not use full-page screenshots as final content.
- Do not silently skip pages.
- Do not invent ALT text details.
- Do not accept incomplete tiny figure crops.
- Never use the `[t]` option with minipage. Always use `\begin{minipage}{...}` without position specifiers.
- Figure captions must display as `ALT`, not `Figure`.
- Figures with side notes must use one shared `figure` block.
- For side-note figures, place the caption below the complete figure-note group.
- Do not overwrite or modify the original PDF.
- Do not output compiled PDFs to the project root.
- Do not delete `pages/`, `pics/`, `.tex`, `.pdf`, build logs, source info, content plan, or review reports.
- Data tables must declare PDF header rows with `\tagpdfsetup{table/header-rows={...}}`. Do not leave `tabular` cells as untagged `TD` only.
- Do not use `tabular` for label/value layout (contact blocks, logistics). Use a `description` or other list. If a layout `tabular` is unavoidable, set `\tagpdfsetup{table/tagging=presentation}` for that table only.
- The generated `.tex` must contain at least one real `\section{...}`. PDF metadata `pdftitle` is not a heading. Accessibility checkers report **Major: The document does not have any headings** when the body is only tables or paragraphs.

## Tagged PDF Preamble

After loading packages, every generated `.tex` file must include:

```latex
\tagpdfsetup{math/mathml/luamml/load=false}
\tagpdfsetup{table/header-rows={1}}
```

`math/mathml/luamml/load=false` is required unless `unicode-math` or `lua-unicode-math` is loaded. Without those packages, tagpdf warns that luamml will not create a MathML file.

`table/header-rows={1}` tags the first row of every following data table as `TH`. Accessibility checkers report **Table does not have a header** when all cells are `TD`.

Change `header-rows` per table when the header is not row 1 (for example `{1,2}`). The setting persists until it is changed or cleared.

## Required Document Headings

Tagged PDFs must contain at least one real heading.

`\hypersetup{pdftitle=...}` and `\DocumentMetadata` do **not** create heading tags. Canvas and similar checkers report **Major: The document does not have any headings** (Structural Remediation) when the body is only tables, paragraphs, or lists.

Every generated `.tex` file must include at least one:

```latex
\section{...}
```

If the source has no visible title or section headings, infer headings from logical structure: table names, first-column table headers, topic titles, or the filename stem.

When the source has no numbering, keep headings unnumbered but still use `\section` (not `\section*` alone, which may not produce a tagged `H1` or outline entry):

```latex
\setcounter{secnumdepth}{0}
\section{Professional Content}
\section{Technical Content}
```

Tighten `\section` spacing if headings would overflow a one-page source. Record inferred headings in `manual_review_items.md`.

Do not omit all `\section` commands merely to match a source that has no visible headings. Do not use page-number headings such as `\section{Page 1}`.

## Data Tables vs Layout Tables

Use a `tabular` / `tabularx` / `longtable` only when the source is a real data table (grading scheme, schedule, numeric grid).

For label/value blocks such as Instructors, TAs, office hours, or course logistics:

```latex
\begin{description}
  \item[Instructors] Name, email
  \item[TAs] Names
\end{description}
```

Do not encode that layout as a two-column `tabular`. Canvas/PDF checkers treat it as a table with no header.

If a layout table must remain a `tabular`:

```latex
\tagpdfsetup{table/tagging=presentation}
\begin{tabular}{ll}
...
\end{tabular}
\tagpdfsetup{table/tagging=, table/header-rows={1}}
```

Restore data-table tagging immediately afterward.

## Expected User Commands

The user may say:

```text
Use the lecture-pdf-to-ada-tex skill to process "Lec. 31 - xxx.pdf".
```

or:

```text
Process this PDF using the lecture-pdf-to-ada-tex skill.
```

or:

```text
Redo only the figure crop and layout stage for Lecture31.
```

When the user requests a full conversion, follow all step files in order.

When the user requests a specific stage, read the relevant step file and only modify that stage unless a downstream compile or verification update is necessary.

## Final Summary

After processing the requested PDF, summarize:

- selected PDF;
- created workspace;
- generated `.tex` file;
- whether the `.pdf` compiled successfully;
- number of pages processed;
- number of figures cropped;
- whether `pics/figures_manifest.md` was created or updated;
- compile status;
- manual review items;
- uncertainties;
- whether it is ready for user review.
