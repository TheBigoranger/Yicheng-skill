# Step 07: Verify and Stop

## Goal

Verify the reconstructed lecture against the original PDF and stop for user review.

This is the final stage for one PDF.

Do not continue to another PDF.

## Inputs

Use:

```text
source_info.json
content_plan.md
<lecture_id>/<lecture_id>.tex
<lecture_id>/<lecture_id>.pdf
build_<lecture_id>.log
pages/
pics/
pics/figures_manifest.md
accessibility_notes.md
manual_review_items.md
```

Update:

```text
verification_report.md
manual_review_items.md
```

## Verification Checklist

Record the following in `verification_report.md`:

- source PDF name;
- lecture ID;
- source page count;
- generated page image count;
- page count match;
- LuaLaTeX compile status;
- generated PDF exists;
- text content present;
- equations present;
- important figures present;
- reconstructed text mirrors the original PDF wording where readable;
- short handwritten notes remain short and are not expanded into long explanations;
- no unnecessary textbook-style explanations were added;
- any added clarification is minimal and recorded in `manual_review_items.md`;
- colored source text is not reproduced with low contrast;
- color is not the only cue for meaning;
- low-contrast colored emphasis has been converted to bold, italic, labels, or high-contrast text;
- any semantic meaning originally conveyed by color is also expressed in text;
- figure crop captures the complete intended figure;
- figure crop is not just a local fragment;
- figure crop includes all major components;
- figure crop includes arrows, labels, variables, and object boundaries where present;
- hand-drawn sketches are captured as complete sketches;
- no figure asset is obviously just a tiny partial piece of the original figure;
- figure sizes are reasonably close to source layout;
- figure positions are reasonably close to source layout;
- figures with side notes use one shared figure block;
- figures with side notes place caption below the entire figure-note group;
- figure captions display as `ALT`, not `Figure`;
- no `\begin{minipage}[t]{...}` appears in the generated `.tex`;
- nearby notes and comments are preserved;
- nearby notes and comments are placed close to related figures;
- layout is reasonably similar to source PDF;
- no major overlap occurs;
- every meaningful figure has ALT text in `\caption{}`;
- no full-page screenshots are used as final content.
- all reconstructed figure environments use `[H]` fixed placement unless an exception is recorded;
- the generated `.tex` includes `\usepackage{float}`;
- figures remain near their related text, equation, or side note;
- no figure uses `[htbp]` unless explicitly justified in `manual_review_items.md`;
- the preamble includes `\tagpdfsetup{math/mathml/luamml/load=false}` unless unicode-math is loaded;
- data tables use `\tagpdfsetup{table/header-rows={...}}` so checkers do not report missing table headers;
- label/value contact or logistics blocks are not headerless layout tables;
- the tagged PDF has at least one real `\section` heading (inferred if the source has no visible title);
- `pdftitle` is not treated as a substitute for a heading;

## Faithfulness Check

Before stopping, compare the reconstructed text against the original page images.

Check that the agent did not:

- summarize the original text;
- expand terse notes into long paragraphs;
- add new explanations not present in the PDF;
- add new derivations or examples;
- explain equations beyond what the source says;
- change the original meaning;
- polish informal notes so much that the source style is lost.

If expansion occurred, revise the `.tex` file to more closely mirror the source.

Only keep added text when the original PDF is unclear and the clarification is necessary.

Record those cases in `manual_review_items.md`.

Use this format:

```markdown
- Added minimal clarification on page X because the original note was ambiguous: ...
```

## Accessibility and Color Check

Before stopping, check whether any important text relies on color or appears in low contrast.

If so:

1. convert it to high-contrast text;
2. add `\textbf{}` or `\emph{}` if emphasis is needed;
3. add explicit wording if color carried meaning;
4. record the change in `accessibility_notes.md`.

Do not preserve source colors if they may fail Canvas contrast checks.

Do not rely on color alone to convey meaning.

## Manual Review Items

Update `manual_review_items.md` with any issues involving:

- unclear text;
- uncertain equations;
- uncertain figure boundaries;
- possible missing figures;
- possible missing side notes;
- crop completeness;
- figure size or placement;
- ALT text uncertainty;
- compile warnings;
- visual mismatch;
- accessibility concerns;
- low-contrast color replacements;
- any necessary added clarification;
- any place where text may have been unintentionally expanded.

## Final Quality Gate

Before stopping, confirm:

- all pages were considered;
- the TeX file exists;
- the PDF was compiled if possible;
- required reports exist;
- figure manifest exists if figures were cropped;
- manual review items are recorded;
- source wording is preserved where readable;
- no avoidable explanatory expansion remains;
- color contrast issues are handled through high-contrast text, bolding, italic, labels, or structure;
- the compiled PDF has at least one tagged heading (`\section`).

## Stop Rule

After verification:

1. Stop immediately.
2. Summarize the result.
3. Wait for user review.
4. Do not continue to another PDF.

This is mandatory unless the user explicitly requests batch processing.

## Final Summary Format

Report:

- selected PDF;
- workspace created;
- generated `.tex` file;
- generated `.pdf` file;
- compile status;
- number of pages processed;
- number of figures cropped;
- whether `pics/figures_manifest.md` exists;
- main manual review items;
- uncertainties;
- any places where minimal clarification was added;
- any low-contrast color replacements made;
- whether it is ready for user review.