# Step 05: Accessibility and ALT Text

## Goal

Ensure the generated LaTeX is accessibility-oriented and that every meaningful figure has factual ALT text in `\caption{}`.

This step checks accessibility structure, caption configuration, reading order, color contrast, non-color emphasis, and ALT text quality.

## Inputs

Use:

```text
<lecture_id>/<lecture_id>.tex
content_plan.md
pics/figures_manifest.md
manual_review_items.md
```

Resolve `<lecture_id>` from `source_info.json`: use normalized lecture ID when available, otherwise use fallback lecture ID.

Update:

```text
<lecture_id>/<lecture_id>.tex
accessibility_notes.md
manual_review_items.md
verification_report.md
```

## Required Document Metadata

Every `.tex` file must include this before `\documentclass`:

```latex
\DocumentMetadata{
  tagging=on,
  lang=en-US,
  pdfstandard=ua-2
}
```

## Caption Configuration

Every `.tex` file must include:

```latex
\usepackage{caption}
\captionsetup[figure]{name=ALT}
```

Figure captions must display as:

```text
ALT 1: ...
```

not:

```text
Figure 1: ...
```

Do not manually write captions beginning with `Figure` unless the original source explicitly requires it.

## ALT Text Requirements

Every meaningful figure must have factual ALT text inside `\caption{}`.

ALT text must:

- be factual;
- be based only on visible content;
- avoid invented interpretation;
- describe the figure itself;
- include visible objects;
- include spatial relationships;
- include labels, variables, point names, and arrow directions when visible;
- not replace nearby side notes if those side notes are separately transcribed.

ALT text should describe what is visible, not explain hidden theory beyond the figure.

## ALT Text Length

Aim for 40 to 100 words for meaningful figures when practical.

Shorter ALT text may be acceptable for very simple figures, but it must still be factual and useful.

## Side Notes and ALT Text

If a side note is separately transcribed as visible LaTeX text, do not absorb the side note’s meaning into the ALT text.

The ALT text should describe the figure itself.

The side note should remain visible near the figure.

## Reading Order

Check that the source content is ordered logically in the LaTeX source.

The order should follow the expected reading flow, not merely visual coordinates.

Side notes should appear near the related figure or equation.

## Required Headings

The tagged PDF must have at least one heading.

`pdftitle` is metadata only. A document that is only tables or paragraphs will fail Canvas with **Major: The document does not have any headings**.

Before finishing this step, confirm:

- the `.tex` contains at least one `\section{...}`;
- headings are `\section` / `\subsection`, not `\section*` alone;
- if the source had no visible title, a fallback heading was inferred from a table name, topic, or filename;
- numbering is off (`\setcounter{secnumdepth}{0}`) when the source has no section numbers;
- no heading is named `Page 1`, `Page 2`, or similar.

Record inferred headings in `accessibility_notes.md` and `manual_review_items.md`.

## Color and Contrast

The generated PDF should avoid Canvas accessibility contrast failures.

Do not preserve source colors if they create low contrast.

If colored text in the source is mainly used for emphasis, replace or supplement it with accessible non-color emphasis, such as:

```latex
\textbf{...}
\emph{...}
```

or explicit labels:

```latex
\textbf{Note:}
\textbf{Important:}
\textbf{Case 1:}
\textbf{Conclusion:}
```

If color is semantically meaningful, explain the meaning in text so the document does not rely on color alone.

For example:

```latex
\textbf{Positive case:} ...
\textbf{Negative case:} ...
```

or:

```latex
\textbf{Known:} ...
\textbf{Unknown:} ...
```

Color may be preserved only when:

- contrast is sufficient;
- the text remains readable;
- the color is not the only cue for meaning;
- the same meaning is also represented by text, bolding, labels, or structure.

## Preferred Emphasis Strategy

Prefer these accessible emphasis methods:

```latex
\textbf{...}
\emph{...}
```

Use color only as secondary decoration.

For lecture notes, it is acceptable to convert colored handwritten emphasis into bold black text if that improves accessibility.

## Contrast Failure Prevention

Avoid using low-contrast text colors such as:

- light blue;
- light green;
- yellow;
- orange;
- faint purple;
- pale gray.

If the source uses these colors, convert the text to high-contrast black text and use bold or italic emphasis instead.

## Color Meaning Rule

If the original source uses color to distinguish cases, categories, signs, directions, known/unknown quantities, or warnings, do not rely on color alone.

Represent the meaning with explicit text labels.

Examples:

```latex
\textbf{Case 1:} ...
\textbf{Case 2:} ...
```

```latex
\textbf{Positive direction:} ...
\textbf{Negative direction:} ...
```

```latex
\textbf{Known quantities:} ...
\textbf{Unknown quantities:} ...
```

If keeping the color helps visual similarity, the color may remain only as a secondary cue after the text label or bold/italic emphasis.

## Color Preservation Priority

When reconstructing colored source text, use this priority order:

1. Preserve the meaning.
2. Ensure Canvas accessibility and sufficient contrast.
3. Use bold, italic, labels, or structure for emphasis.
4. Preserve the original color only if it remains readable and non-essential.
5. Avoid color if it may create contrast failures.

## Accessibility Check Rule

Before final verification, check whether any important text relies on color or appears in low contrast.

If so:

1. convert it to high-contrast text;
2. add `\textbf{}` or `\emph{}` if emphasis is needed;
3. add explicit wording if color carried meaning;
4. record the change in `accessibility_notes.md`.

## Tables

Avoid tables unless structurally necessary.

If tables are used, keep them simple and accessible.

Distinguish data tables from layout tables.

A data table (grading weights, schedules, numeric grids) must declare header rows so PDF tagging emits `TH` cells:

```latex
\tagpdfsetup{table/header-rows={1}}
\begin{tabular}{l r}
Item & Weight \\
Prelab sheet (x4) & 10\% \\
\end{tabular}
```

Without this, Canvas and similar checkers report **Major: Table does not have a header**, even if the first row looks like a header visually.

A layout table (two-column Instructors / TAs / office hours block) is not a data table. Reconstruct it as a `description` list, not `tabular`.

If a layout `tabular` cannot be avoided:

```latex
\tagpdfsetup{table/tagging=presentation}
```

Restore `\tagpdfsetup{table/header-rows={1}}` before the next data table.

Do not use `enumitem` `leftmargin=*` with tagged PDF; it can fail compilation. Use an explicit margin or default lists.

Record table tagging choices in `accessibility_notes.md`.

## Links

If links appear, ensure link text is meaningful.

## Accessibility Notes

Update `accessibility_notes.md` with:

- metadata status;
- heading status (at least one real `\section`; inferred headings noted);
- caption configuration status;
- ALT text status;
- reading order notes;
- color/contrast notes;
- non-color emphasis notes;
- unresolved accessibility concerns.

## Verification Additions

Update `verification_report.md` to include checks for:

- colored source text is not reproduced with low contrast;
- color is not the only cue for meaning;
- low-contrast colored emphasis has been converted to bold, italic, labels, or high-contrast text;
- any semantic meaning originally conveyed by color is also expressed in text;
- figure captions display as `ALT`, not `Figure`;
- every meaningful figure has factual ALT text;
- reading order is logical;
- no full-page screenshots are used as final content;
- data tables declare `table/header-rows` so header cells are `TH`;
- label/value logistics are lists, not headerless layout tables;
- the document has at least one real `\section` heading (not only `pdftitle`);

## Strict Rules

Do not:

- invent ALT text details;
- use `Figure` as the visible caption label for accessibility figures;
- omit ALT text for meaningful figures;
- use full-page screenshots as final content;
- move side-note meaning into ALT text when the side note is separately visible;
- preserve low-contrast text colors that may fail Canvas checks;
- rely on color alone to convey meaning;
- sacrifice accessibility to visually match the original color;
- omit all `\section` headings because the source PDF has no visible title;
- treat `pdftitle` as a substitute for a heading.