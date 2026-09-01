# Step 02: Extract Content Plan

## Goal

Inspect the generated page images and create a structured `content_plan.md`.

This is an OCR-like visual planning stage. It should identify text, equations, figures, side notes, and layout relationships before final LaTeX generation.

Do not rush directly into final TeX generation.

The main purpose of this step is to decide what should become LaTeX text/math and what should become cropped figures.

## Inputs

Use:

```text
source_info.json
pages/page_001.png
pages/page_002.png
...
```

Update:

```text
content_plan.md
manual_review_items.md
```

## Core Principle

Use a text-first and math-first reconstruction strategy.

Do not crop content as images just because it is handwritten.

Most handwritten lecture notes should become LaTeX text or math.

Only true visual diagrams, sketches, mechanisms, free-body diagrams, plots, graphs, coordinate systems, or geometry should be classified as figures.

## Faithful Transcription Rule

The content plan should mirror the original PDF as closely as possible.

Do not summarize, paraphrase, expand, or explain the lecture content unless the original text is unreadable or incomplete.

This means:

- preserve the original wording when readable;
- preserve the original order;
- preserve shortness and informality of handwritten notes;
- preserve case distinctions as written;
- preserve equation-adjacent notes as written;
- do not turn short notes into long paragraphs;
- do not add textbook-style explanations.

Allowed cleanup is limited to:

- obvious OCR or handwriting errors, such as misread letters, symbols, or word splits;
- shorthand that would otherwise be unclear in LaTeX;
- minimal connective text, meaning only a few words when needed for readability.

If the original PDF says:

```text
move right until roll w/o slip
```

do not rewrite it as:

```text
The object moves to the right until it reaches the condition of rolling without slipping.
```

Prefer a faithful version such as:

```text
move right until roll w/o slip
```

or, if needed for clarity:

```text
move right until rolling without slipping
```

Only add clarifying text when the original PDF is too ambiguous to be useful, and record the added clarification in `manual_review_items.md`.

Do not add new derivations, background theory, interpretations, equation explanations, or examples that are not present in the PDF.

## Required Extraction

For each page, identify:

- text regions;
- equation regions;
- figure regions;
- side comments or handwritten notes;
- mixed regions;
- layout relationships;
- color usage if meaningful;
- reading order;
- possible logical section headings.

## Region Type Classification

Classify each region as one of:

```text
text
math
figure
side_note
mixed
```

Use the following definitions.

### Text

Use `text` for explanatory prose, sentences, descriptions, definitions, conditions, conclusions, and short written notes.

Handwritten text is still text if it is mainly linguistic content.

### Math

Use `math` for formulas, equations, inequalities, variable relationships, derivations, and symbolic statements.

Handwritten math is still math if it can be reasonably reconstructed as LaTeX.

### Figure

Use `figure` only for genuinely visual content such as:

- mechanisms;
- free-body diagrams;
- geometric sketches;
- coordinate systems;
- plots;
- graphs;
- diagrams;
- mechanical drawings;
- objects with force arrows or motion arrows;
- pulley systems;
- blocks, rods, masses, sliders, joints, springs, or pulleys.

### Side Note

Use `side_note` for short notes associated with a nearby figure, equation, or diagram.

Side notes should usually be transcribed as visible LaTeX text and placed near the associated item.

### Mixed

Use `mixed` when a region contains both a true figure and surrounding handwritten text. Follow the Mixed Region Rule above.

## Handwritten Text vs Figure Classification Rule

Do not treat all handwritten content as a figure.

A region should be reconstructed as LaTeX text or math, not cropped as an image, if it mainly contains:

- explanatory sentences;
- conditional statements;
- short notes;
- definitions;
- derivation text;
- equations;
- inequalities;
- variable relationships;
- arrows used as text annotations;
- color-coded written explanations.

Examples that should usually become LaTeX text/math:

```text
if omega_0 = 0, v_0 > 0, move right until roll without slip
if omega_0 > 0, v_0 = 0, move left until roll without slip
What if we had both omega_0, v_0?
v_g(t*) = ...
If v_0 is large, omega_0 small, ball will keep moving to the right
```

These should not be cropped as figures unless the handwriting is impossible to transcribe accurately.

## True Figure Classification Rule

Only crop a region as a figure when it contains a meaningful visual object, diagram, plot, chart, geometry, mechanism, or free-body diagram.

Examples of true figures:

- pulley systems;
- blocks, rods, masses, springs, sliders, and mechanisms;
- free-body diagrams;
- coordinate systems;
- plots and graphs;
- geometric sketches;
- arrows attached to objects;
- force diagrams.

A small ball with force arrows is a figure.

A paragraph of handwritten explanation is text.

An equation is math.

A list of cases is text/math, not a figure.

## Mixed Region Rule

If a page region contains both a small diagram and nearby explanatory handwriting:

1. Crop only the actual diagram as a figure.
2. Transcribe the surrounding handwriting as LaTeX text or math.
3. Preserve the relative relationship in layout if important.

Do not crop the entire handwritten explanation as one big image unless transcription is not reliable.

## Text Regions

For each text region, record:

- approximate location;
- transcribed text;
- whether the text is a heading, paragraph, bullet, label, annotation, side note, or condition;
- whether the text should appear near a figure or equation;
- uncertainty level.

Do not copy large blocks blindly if the visual source is ambiguous. Record uncertainties.

Do not summarize or expand text regions. Keep the extracted content close to the source wording.

## Equation Regions

For each equation region, record:

- approximate location;
- LaTeX transcription;
- whether it is inline or display math;
- whether it is single-line or multi-line;
- whether it has alignment structure;
- whether it uses underbrace or underbracket;
- whether it is numbered or referenced;
- uncertainty level.

Equations should be reconstructed as editable LaTeX math whenever possible.

If an equation is unclear, record a best effort and mark it for review.

Do not add explanations for equations unless the source includes them.

## Figure Regions

For each true figure region, record:

- source page;
- approximate location;
- description of the complete intended figure;
- whether it has side notes;
- whether it should be cropped separately;
- whether nearby notes should be transcribed separately;
- suggested crop strategy;
- suggested LaTeX width;
- suggested LaTeX placement;
- uncertainty level.

Do not crop a tiny fragment. First identify the full intended figure block.

For each candidate figure, explicitly state why it is a figure.

## Side Notes

For side notes or nearby handwritten annotations, record:

- associated figure or equation;
- approximate location relative to the object;
- transcription;
- whether it should be separate LaTeX text or included in the crop;
- uncertainty level.

Side notes should usually remain visible LaTeX text near the associated figure.

Do not move side-note meaning into ALT text if the side note is separately transcribed.

Do not expand side notes into long explanations.

## Layout Notes

For each page, record:

- main reading order;
- approximate vertical/horizontal grouping;
- figure alignment;
- side-by-side layouts;
- whether a figure and note should share a figure block;
- any potential overlap or space issues.

## Page Boundary Rule for Content Planning

PDF page boundaries are only visual references.

When creating `content_plan.md`, do not treat each page as a final LaTeX section.

Use page sections in `content_plan.md` only for tracking source locations, such as:

```markdown
## Page 1
## Page 2
```

These are planning markers only.

They must not become visible LaTeX headings such as:

```latex
\section{Page 1}
```

During extraction, identify logical lecture topics and headings separately from page numbers.

Record possible logical sections as:

```markdown
### Possible logical section

- Title:
- Starts on source page:
- Reason:
```

If no real heading or topic transition is visible, still record a fallback logical section (table name, first-column header, topic, or filename stem). The generated TeX must have at least one `\section`, even when the source page shows no heading.

## Output Format for `content_plan.md`

Use this structure:

```markdown
# Content Plan

## Source

- Original PDF:
- Lecture ID:
- Page count:

## Global Logical Sections

### Possible logical section

- Title:
- Starts on source page:
- Reason:
- Confidence:

## Page 1

### Reading order

1.
2.
3.

### Text regions

- Region ID:
- Location:
- Content:
- Role:
- Associated item:
- Uncertainty:

### Equation regions

- Region ID:
- Location:
- LaTeX:
- Display type:
- Multi-line:
- Alignment:
- Underbrace/underbracket:
- Numbered or referenced:
- Uncertainty:

### Figure regions

- Figure ID:
- Location:
- Why this is a true figure:
- Complete figure description:
- Side notes:
- Crop strategy:
- Suggested LaTeX width:
- Suggested placement:
- Uncertainty:

### Side notes

- Associated item:
- Location:
- Transcription:
- Placement:
- Uncertainty:

### Mixed regions

- Region ID:
- Location:
- Figure component:
- Text/math component:
- Crop plan:
- Transcription plan:
- Uncertainty:

### Manual review items

-
```

## Manual Review

If handwriting is unclear, transcribe the best readable version and record the uncertainty in `manual_review_items.md`.

If a field is uncertain, record the best transcription or description you can and note why it is uncertain in the corresponding item and in `manual_review_items.md`.

Do not default to image crop just because handwriting recognition is difficult.

If any clarifying text is added beyond the visible source, record it in `manual_review_items.md`.

Use this format:

```markdown
- Added minimal clarification on page X because the original handwritten note was ambiguous: ...
```

## Strict Rules

- Do not generate final TeX in this step unless the user explicitly asks.
- Do not crop figures yet except for diagnostic tests.
- Do not accept incomplete figure identification.
- Do not classify handwritten prose or equations as figures.
- Do not summarize, paraphrase, expand, or rewrite lecture content.
- Do not add textbook-style explanations.
- Do not skip pages.
- Do not convert page numbers into visible LaTeX section headings.
- Record all uncertain content in `manual_review_items.md`.