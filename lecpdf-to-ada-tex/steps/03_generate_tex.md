# Step 03: Generate Semantic LaTeX

## Goal

Generate the lecture `.tex` file from `content_plan.md` using semantic LaTeX.

This step reconstructs text, equations, references, and document structure. Figures may be inserted as placeholders first if figure crops are not ready, then completed during the figure crop/layout step.

The generated document should be a continuous lecture document, not a page-by-page transcription with visible page headings.

The generated text should faithfully mirror the original PDF. This is reconstruction, not textbook rewriting.

## Inputs

Use:

```text
source_info.json
content_plan.md
pages/
```

Generate or revise:

```text
<lecture_id>/<lecture_id>.tex
```

## Required Filename

Use the lecture ID from `source_info.json`.

Filename priority:

1. Use the normalized lecture ID when available.
2. If the normalized lecture ID is unavailable, use the fallback lecture ID.

Example resolved filename:

```text
<lecture_id>/<lecture_id>.tex
```

Do not use:

```text
main.tex
main.pdf
```

Do not use the full original PDF stem as the `.tex` filename.

## Required LaTeX Metadata

The `.tex` file must include this before `\documentclass`:

```latex
\DocumentMetadata{
  tagging=on,
  lang=en-US,
  pdfstandard=ua-2
}
```

## Required Preamble Elements

The preamble should include useful packages for:

- math;
- figures;
- captions;
- color;
- hyperlinks;
- layout;
- TikZ if needed;
- equation alignment;
- cross-references;
- fixed figure placement.

It must include:

```latex
\usepackage{amsmath}
\usepackage{amssymb}
\usepackage{mathtools}
\usepackage{graphicx}
\usepackage{xcolor}
\usepackage{caption}
\usepackage{float}
\usepackage{hyperref}
\usepackage{cleveref}
\captionsetup[figure]{name=ALT}
\crefname{equation}{}{}
\Crefname{equation}{}{}
\tagpdfsetup{math/mathml/luamml/load=false}
\tagpdfsetup{table/header-rows={1}}
```

`\tagpdfsetup{math/mathml/luamml/load=false}` is required unless `unicode-math` or `lua-unicode-math` is loaded. It prevents the tagpdf luamml warning.

`\tagpdfsetup{table/header-rows={1}}` is required whenever the document contains data tables. It tags the first row as `TH`. Accessibility checkers report **Table does not have a header** if this is omitted.

If a later table has a different header-row pattern, set `table/header-rows` again immediately before that table.

## Data Tables vs Layout Tables

Use `tabular` / `tabularx` / `longtable` only for true data tables.

Do not use a two-column `tabular` for label/value logistics (Instructors, TAs, office hours, units). Reconstruct those as a `description` list (or similar semantic list).

If a layout `tabular` is unavoidable, wrap it with presentation tagging and then restore data-table headers:

```latex
\tagpdfsetup{table/tagging=presentation}
\begin{tabular}{ll}
...
\end{tabular}
\tagpdfsetup{table/tagging=, table/header-rows={1}}
```

Use `mathtools` for improved equation reconstruction, including underbracket-like structures when needed.

Use `cleveref` for all internal references when the lecture contains references.

Use `float` so reconstructed figures can use fixed placement with `[H]`.

Figure captions must display as `ALT`, not `Figure`.
## Document Structure

Use semantic LaTeX:

- at least one real `\section` heading (required for tagged PDF navigation);
- paragraphs for normal text;
- itemize/enumerate for lists;
- display math for equations;
- figures from `pics/`;
- captions with factual ALT text;
- logical reading order.

Use `\section{...}` for major headings, topic transitions, and whenever the tagged PDF would otherwise have no headings.

Use `\subsection{...}` only for meaningful subdivisions under a major topic.

Do not create artificial sections that are not visually or logically present in the source, except the required fallback heading when the source has no visible headings.

## Faithful Reconstruction Rule

The generated LaTeX must mirror the original PDF content as closely as practical.

Do not summarize, paraphrase, expand, or embellish the original lecture notes.

The goal is to reconstruct the source, not to rewrite it into a textbook.

When the source text is readable, preserve its wording.

When the source uses terse lecture-note style, preserve that style.

For example, if the source says:

```text
move right until roll w/o slip
```

do not rewrite it as:

```latex
The ball continues moving to the right until the rolling-without-slipping condition is eventually satisfied.
```

Prefer:

```latex
move right until rolling without slipping
```

or:

```latex
move right until roll w/o slip
```

depending on readability.

## Minimal Clarification Rule

Only add additional explanatory text when the original PDF is not sufficiently clear to reconstruct the meaning.

If extra clarification is added, it must be:

- minimal;
- clearly consistent with the source;
- not a new explanation;
- recorded in `manual_review_items.md`.

Use this note format in `manual_review_items.md`:

```markdown
- Added minimal clarification on page X because the original handwritten note was ambiguous: ...
```

## No Textbook Expansion Rule

Do not add:

- new derivations;
- new examples;
- background theory;
- extra explanatory paragraphs;
- interpretation beyond the visible content;
- expanded explanations of equations unless the source contains them;
- polished textbook prose that changes the original lecture-note style.

## Preserve Original Brevity

If the original note is short, keep it short.

If the original text is a fragment, it is acceptable for the reconstructed text to remain a fragment when that matches the source style.

Examples:

```latex
\textbf{Case 1:} $\omega_0 = 0$, $v_0 > 0$: move right until rolling without slipping.
```

is preferred over:

```latex
\textbf{Case 1:} When the initial angular velocity is zero and the initial translational velocity is positive, the ball will initially slide to the right. Friction will then act to change the rotational motion until the rolling-without-slipping condition is reached.
```

unless the longer explanation is visibly present in the PDF.

## Sectioning and Page Flow Rule

The original PDF page boundaries are visual references only.

Do not convert each PDF page into a LaTeX section.

Do not create visible headings such as:

```latex
\section{Page 1}
\section{Page 2}
\section{Page 3}
```

or:

```latex
\subsection{Page 1}
```

This is incorrect.

## Logical Sectioning

Automatically infer logical sections from the lecture content.

Use section headings only when the source shows a meaningful topic change, title, major heading, or conceptual division.

Good examples:

```latex
\section{Particle Kinematics}
\section{Newton's Second Law}
\section{Work and Energy}
\section{Impulse and Momentum}
```

If the source has smaller but still meaningful subdivisions, use:

```latex
\subsection{Rectangular Coordinates}
\subsection{Normal and Tangential Coordinates}
```

Do not invent excessive headings.

If the source does not clearly have section headings, still add at least one real `\section` inferred from the content. Table-only pages (rubrics, schedules, grading grids) are the usual case: use the table name or first-column header as the section title.

`\hypersetup{pdftitle=...}` is not a substitute for a heading. Checkers report **Major: The document does not have any headings** when the body has no `\section`.

Do not use `\section*` as the only heading. Prefer unnumbered real sections:

```latex
\setcounter{secnumdepth}{0}
\section{Professional Content}
```

Record inferred headings in `manual_review_items.md`.

## Maximum Section Depth

The deepest allowed heading level is:

```latex
\subsection{...}
```

Do not use:

```latex
\subsubsection{...}
\paragraph{...}
\subparagraph{...}
```

unless the user explicitly requests it.

## Continuous Lecture Flow

The reconstructed LaTeX should read as one continuous lecture document.

Do not force a new LaTeX page for every original PDF page.

Avoid inserting:

```latex
\newpage
\clearpage
\pagebreak
```

just because the source PDF moved to the next page.

Use page breaks only when clearly necessary for layout stability or to avoid severe overlap.

The generated PDF does not need to preserve exact page breaks. It should preserve content order, logical reading flow, and reasonable visual similarity.

## Page Boundary Comments

It is acceptable to use LaTeX comments to mark source page boundaries for debugging:

```latex
% Source page 1
% Source page 2
```

But these comments must not become visible headings in the final PDF.

## Reading Order

Use the source page images to determine reading order, but merge content across pages into a continuous semantic document.

Content from `page_001.png`, `page_002.png`, and later pages should flow naturally unless the lecture itself introduces a new topic or heading.

## Prohibited Page-Based Structure

Do not generate:

```latex
\section{Page 1}
...
\section{Page 2}
...
```

Do not generate one visible section per source page.

Do not insert page breaks after every source page.

Do not treat page image filenames as document headings.

## Correct Reconstruction Pattern

Prefer this style:

```latex
\section{Kinematics of Particles}

Text from the beginning of the lecture continues here.

\[
...
\]

More explanation follows.

\subsection{Velocity and Acceleration}

Text continues here.

% Source page 2
Additional content continues naturally from the previous page.
```

instead of this incorrect style:

```latex
\section{Page 1}
...

\newpage
\section{Page 2}
...
```

## Text Reconstruction

Convert visible text into normal LaTeX text.

Preserve:

- original reading order;
- original wording when readable;
- original brevity and lecture-note style;
- major headings;
- short annotations;
- bullet lists;
- emphasized terms;
- variable definitions;
- nearby explanatory notes;
- handwritten explanatory content when readable;
- color-coded statements when meaningful.

Do not silently skip text.

Do not rewrite terse source notes into expanded prose.

If text is unclear, make the best reasonable transcription and record the uncertainty in:

```text
manual_review_items.md
```

## Handwritten Notes as Text

Handwritten lecture notes should usually be reconstructed as LaTeX text and math, not inserted as figure images.

If the source page contains colored handwritten explanations, case distinctions, short comments, or derivations, transcribe them into semantic LaTeX.

For example, use text and inline math:

```latex
If $\omega_0 = 0$ and $v_0 > 0$, move right until rolling without slipping.
```

or display math:

```latex
\[
v_G(t^*) = \frac{mR^2 v_0 - RI\omega_0}{I + mR^2}.
\]
```

Only crop the actual diagram, sketch, FBD, graph, or mechanism as an image.

Do not convert a page of handwritten notes into one large figure.

Do not use image crops as a shortcut for OCR or transcription.

## Color and Emphasis Accessibility Rule

The source PDF may contain many colored handwritten or typed text elements.

Do not preserve low-contrast colors if they may fail Canvas accessibility checks.

If color is used only for emphasis, replace or supplement the color with accessible semantic emphasis instead of relying on color.

Preferred alternatives include:

```latex
\textbf{important text}
\emph{important text}
```

or structured wording such as:

```latex
\textbf{Note:} ...
\textbf{Important:} ...
\textbf{Case 1:} ...
\textbf{Conclusion:} ...
```

If the source uses color to distinguish cases, do not rely on color alone. Use labels such as:

```latex
\textbf{Case 1:} If $\omega_0 = 0$ and $v_0 > 0$, ...
\textbf{Case 2:} If $\omega_0 > 0$ and $v_0 = 0$, ...
```

If preserving color is helpful and the contrast is sufficient, color may be used sparingly. However, the meaning must still be understandable without color.

Do not use pale, low-contrast colors such as light blue, light green, yellow, orange, faint purple, or pale gray for essential text unless also emphasized with bold text or another non-color cue.

## Color Meaning Rule

If color carries semantic meaning in the source, express that meaning in text.

For example, instead of relying on red and blue text alone, write:

```latex
\textbf{Positive direction:} ...
\textbf{Negative direction:} ...
```

or:

```latex
\textbf{Known quantities:} ...
\textbf{Unknown quantities:} ...
```

The generated document must not require the reader to distinguish colors to understand the content.

## Color Preservation Priority

When reconstructing colored source text, use this priority order:

1. Preserve the meaning of the colored text.
2. Ensure Canvas accessibility and sufficient contrast.
3. Use bold, italic, labels, or structure for emphasis.
4. Preserve the original color only if it remains readable and non-essential.
5. Avoid color if it may create contrast failures.

## Prohibited Color Behavior

Do not:

- reproduce low-contrast colored text just because the source used color;
- rely on color alone to indicate meaning;
- use pale colors for essential explanations;
- make handwritten colored notes into images merely to preserve color;
- sacrifice accessibility to visually match the original color.

## Equation Reconstruction

Convert equations to editable LaTeX math whenever possible.

Use the environment that best matches the source layout.

Use:

```latex
\begin{equation*}
...
\end{equation*}
```

for unnumbered displayed equations.

Use:

```latex
\begin{equation}
...
\label{eq:...}
\end{equation}
```

only when numbering or cross-reference is needed.

## Equation Explanation Rule

Do not explain equations beyond what the source states.

If the source only shows an equation, reproduce the equation.

If the source includes a short note next to the equation, transcribe the note faithfully.

Do not add additional explanation of what the equation means unless the source includes it.

## Multi-Line Equation Rule

Preserve the original multi-line structure of equations.

Do not collapse a multi-line displayed equation into one long line.

Do not force multi-line equations into a single `\[ ... \]` line if that harms readability or differs from the source layout.

Use the environment that best matches the visual structure.

### Aligned Derivations

If the source shows a multi-line derivation with aligned equals signs or aligned operators, use:

```latex
\begin{equation*}
\begin{aligned}
...
\end{aligned}
\end{equation*}
```

For numbered aligned derivations, use:

```latex
\begin{equation}
\begin{aligned}
...
\end{aligned}
\label{eq:...}
\end{equation}
```

Example:

```latex
\begin{equation*}
\begin{aligned}
T &= \frac{1}{2}m v^2 + \frac{1}{2}I\omega^2 \\
  &= \frac{1}{2}m(\dot{x}^2+\dot{y}^2) + \frac{1}{2}I\dot{\theta}^2 .
\end{aligned}
\end{equation*}
```

### One Long Equation Split Across Lines

If the source shows one long equation broken across multiple lines, use `split` inside `equation` or `equation*`:

```latex
\begin{equation*}
\begin{split}
...
\end{split}
\end{equation*}
```

### Multiple Centered Equations

If the source shows multiple displayed equations stacked vertically without a shared alignment point, use:

```latex
\begin{gather*}
...
\end{gather*}
```

Use numbered `gather` only when the source requires equation numbers.

Do not use `gather` merely because an equation has multiple lines. Use `aligned` when the source has alignment structure.

### Multiple Alignment Columns

If the source uses multiple alignment points or side-by-side aligned expressions, use:

```latex
\begin{equation*}
\begin{alignedat}{2}
...
\end{alignedat}
\end{equation*}
```

## Cross-References

If the lecture contains cross-references to equations, figures, examples, pages, or sections, use `cleveref`.

When referencing labeled equations, figures, or other objects, prefer:

```latex
\cref{...}
```

instead of manually writing:

```latex
Eq. (...)
Figure ...
```

## Equation Reference Name Rule

For equation references, configure `cleveref` so that equation references display with no text prefix.

The preamble must include:

```latex
\crefname{equation}{}{}
\Crefname{equation}{}{}
```

This allows equation references to appear as just the number when appropriate.

## Labeling Rule

When the source lecture clearly references a displayed equation, assign a meaningful label.

Use stable labels such as:

```latex
\label{eq:lecture1-energy}
\label{eq:lecture1-momentum}
\label{fig:lecture1-free-body}
```

Do not invent labels unnecessarily for equations or figures that are never referenced.

Do not label every equation by default.

Label only when one of the following is true:

- the source visibly numbers the equation;
- the source refers to the equation later;
- a figure, note, or paragraph refers to the equation;
- the label is useful for preserving an existing reference.

## Equation Numbering

Preserve equation numbering when the source uses it.

If the source equation is unnumbered, use an unnumbered environment such as:

```latex
\begin{equation*}
...
\end{equation*}
```

If the source has a visible equation number or the text references it, use a numbered `equation` environment and add a meaningful `\label{...}`.

## Underbrace and Underbracket Reconstruction

Carefully preserve visible `underbrace`, `underbracket`, or similar annotated equation structures from the source PDF.

If the source contains an underbrace, reconstruct it with:

```latex
\underbrace{...}_{...}
```

If the source contains an underbracket-like annotation, use:

```latex
\underbracket{...}_{...}
```

The preamble should include:

```latex
\usepackage{mathtools}
```

Do not simplify away underbraces or underbrackets if they are part of the pedagogical meaning of the lecture.

Do not replace a structured annotated equation with plain text if the visual source clearly uses underbraces or underbrackets.

Preserve annotations above or below equation terms when visible.

## Equation Fidelity Rule

When reconstructing equations:

- preserve line breaks when visible;
- preserve alignment points when meaningful;
- preserve underbraces and underbrackets;
- preserve annotations above or below equation terms;
- preserve equation numbering when the source uses it;
- preserve cross-reference targets when the source references them;
- avoid collapsing derivations into dense one-line formulas;
- avoid rasterizing equations unless absolutely necessary.

If an equation is unclear, record the uncertainty in:

```text
manual_review_items.md
```

## Initial Figure Handling

If figure crops are not yet ready, insert clear placeholders in the TeX comments:

```latex
% TODO Figure page 2, figure 1:
% Crop complete figure from page_002.png.
% Preserve side note on the right.
```

Do not use full-page screenshots as final content.

If a figure is already cropped and available in `pics/`, insert it using an appropriate figure environment.

Every meaningful figure must eventually have factual ALT text inside `\caption{}`.

## Figure vs Text Reminder

Before inserting any image, confirm that the source region is genuinely visual.

Do not insert image crops for:

- handwritten prose;
- case lists;
- equations;
- inequalities;
- definitions;
- derivations that can be transcribed;
- colored text explanations.

These should be reconstructed as LaTeX text and math.

Only insert cropped images for true diagrams, sketches, mechanisms, FBDs, plots, graphs, coordinate systems, or geometry.

## Initial Side-Note Handling

If a figure has nearby side notes or handwritten comments, keep them associated with the figure.

If the final crop/layout has not yet been completed, insert a clear comment such as:

```latex
% TODO Side note for Figure page 2, figure 1:
% Place this note to the right of the figure in the final layout.
```

Do not move side-note meaning into ALT text if the side note should be visible text.

Do not expand side-note meaning beyond the source.

## Layout

Preserve the original layout as reasonably as possible, but prioritize:

1. content correctness;
2. accessibility;
3. LuaLaTeX compilability;
4. visual similarity.

Use layout tools only when needed:

- `minipage`;
- `parbox`;
- `tikzpicture`;
- `figure`;
- simple spacing commands.

Do not over-engineer layout if a simple semantic structure is sufficient.

## Minipage Rule

Do not use optional vertical alignment arguments in `minipage`.

Do not use:

```latex
\begin{minipage}[t]{0.45\textwidth}
```

Use:

```latex
\begin{minipage}{0.45\textwidth}
```

This applies to all figure layouts, especially figure-and-side-note layouts.

## Figure Caption Label Rule

The generated `.tex` file must configure figure captions to display as `ALT`.

Use:

```latex
\usepackage{caption}
\captionsetup[figure]{name=ALT}
```

Do not let captions display as `Figure`.

Do not manually write visible captions beginning with `Figure` unless the source document explicitly requires it.

## Figure Float Placement Rule

Figures should use fixed placement with the `float` package.

The generated `.tex` file must include:

```latex
\usepackage{float}
```

When inserting reconstructed lecture figures, use:

```latex
\begin{figure}[H]
...
\end{figure}
```

Do not use:

```latex
\begin{figure}[htbp]
```

unless the user explicitly asks to allow floating figures.

The goal is to keep figures close to their original source location and avoid LaTeX moving them far away from the related text, equation, or side note.

For figures with side notes, the entire figure-note group must also use `[H]`:

```latex
\begin{figure}[H]
\centering

\begin{minipage}{0.48\textwidth}
\centering
\includegraphics[width=\linewidth]{pics/example_figure.png}
\end{minipage}
\hfill
\begin{minipage}{0.45\textwidth}
Side note or nearby explanation transcribed as LaTeX text.
\end{minipage}

\caption{Factual ALT text describing the visible figure content.}
\end{figure}
```

## Figure Placement Prohibition

Do not generate figure environments using:

```latex
\begin{figure}[htbp]
```

Do not allow important diagrams to float away from the associated text.

Use `[H]` for all reconstructed lecture figures unless there is a strong layout reason not to, and record that exception in `manual_review_items.md`.

## Prohibited Behavior

Do not:

- use full-page screenshots as final content;
- use image crops as a shortcut for handwriting OCR;
- reproduce low-contrast colored text when accessible non-color emphasis is better;
- rely on color alone to convey meaning;
- summarize, expand, or rewrite the original lecture notes into textbook prose;
- add new explanations not present in the source;
- add new derivations or examples;
- silently skip content;
- invent content;
- invent ALT text for figures not yet inspected;
- create visible headings such as `\section{Page 1}` or `\section{Page 2}`;
- make each PDF page into a visible section;
- insert `\newpage`, `\clearpage`, or `\pagebreak` after every source page;
- use heading levels deeper than `\subsection`;
- crop handwritten text/math as figures when it can be transcribed;
- collapse multi-line equations into one line;
- remove underbraces or underbrackets that are visible in the source;
- ignore cross-references that appear in the source;
- label every equation unnecessarily;
- use `\begin{minipage}[t]{...}`;
- use `tabular` for label/value layout instead of a list;
- leave data tables without `\tagpdfsetup{table/header-rows={...}}`;
- omit all `\section` headings, even when the source has no visible title;
- treat `pdftitle` as a substitute for a document heading;
- use `\section*` as the only heading (it may not tag as `H1`);
- rename output files to `main.tex` or `main.pdf`;
- overwrite the original PDF;
- output the compiled PDF to the project root.

## Manual Review Notes

Update `manual_review_items.md` if:

- text is unclear;
- logical sectioning is unclear;
- the model is tempted to create page-based sections;
- handwriting is difficult to transcribe;
- colored text meaning is unclear;
- a source color may carry semantic meaning;
- an equation is uncertain;
- an underbrace or underbracket is difficult to reconstruct;
- a cross-reference target is unclear;
- an equation number is uncertain;
- a figure placeholder remains unresolved;
- a side-note placement is uncertain;
- layout differs substantially from the source;
- minimal clarification was added because the original source was ambiguous.

## Completion Criteria for This Step

This step is complete when:

- `<lecture_id>/<lecture_id>.tex` exists;
- required metadata appears before `\documentclass`;
- required packages and caption/cross-reference settings are included;
- visible text is reconstructed as LaTeX text;
- original wording and brevity are preserved where readable;
- no unnecessary explanatory expansion was added;
- colored emphasis is converted to accessible non-color emphasis when needed;
- handwritten notes are reconstructed as text/math when possible;
- equations are reconstructed as editable LaTeX math whenever possible;
- multi-line equations remain multi-line;
- visible underbraces and underbrackets are preserved;
- source references are represented using `\cref{...}` where appropriate;
- visible headings are based on logical lecture topics, not source page numbers;
- the document has at least one real `\section` (inferred if the source has no visible heading);
- heading depth does not exceed `\subsection`;
- source page boundaries are comments only, not visible headings;
- no forced page break is inserted merely because the original PDF page changed;
- figure placeholders or initial figure environments are present only for true visual figures;
- uncertainties are recorded in `manual_review_items.md`.