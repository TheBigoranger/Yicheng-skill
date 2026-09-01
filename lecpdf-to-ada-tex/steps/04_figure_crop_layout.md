# Step 04: Figure Crop and Layout

## Goal

Crop meaningful visual figures into `pics/`, insert them into the LaTeX source, and preserve size, position, side notes, and layout relationships as closely as practical.

This is a layout-sensitive stage.

This step is for true visual figures only. It is not a fallback OCR mechanism.

## Inputs

Use:

```text
pages/
content_plan.md
<normalized_lecture_id>/<normalized_lecture_id>.tex
```

Use the normalized lecture ID from `source_info.json`.

If `lecture_id` is missing, use a deterministic fallback ID.

Create or update:

```text
pics/
pics/figures_manifest.md
<normalized_lecture_id>/<normalized_lecture_id>.tex
manual_review_items.md
```

## Text-First Rule for Handwritten Lecture Notes

Before cropping any region as a figure, decide whether the region is primarily text, math, or a true visual diagram.

Do not crop a region as a figure if it mainly contains handwritten prose, conditions, equations, or explanatory notes.

Handwritten text should usually be transcribed into LaTeX text.

Handwritten equations should usually be transcribed into LaTeX math.

Only true diagrams, sketches, mechanisms, plots, graphs, or free-body diagrams should become image crops.

Incorrect behavior:

- cropping a full handwritten paragraph as an image;
- cropping a list of cases as an image;
- cropping equations as an image when they can be reconstructed in LaTeX;
- cropping handwritten explanation simply because it is colored or handwritten.

Correct behavior:

- transcribe colored handwritten text as LaTeX text;
- transcribe formulas as LaTeX math;
- crop only the small diagram or sketch;
- place transcribed notes near the cropped diagram when needed.

## Crop Candidate Validation

Before creating a crop, ask:

1. Is this region mostly a visual object or diagram?
2. Would it lose important meaning if transcribed as text/math?
3. Is there a mechanical sketch, graph, geometry, FBD, or visual system?
4. Is the crop needed because the content is genuinely visual?

If the answer is no, do not crop it. Transcribe it instead.

## Robust Figure Detection Principle

When identifying a meaningful figure, diagram, sketch, plot, or mechanical drawing, always detect the complete intended figure block first.

Do not crop a tiny local fragment just because it contains visible strokes, handwriting, or strong contrast.

Incorrect crops include:

- only the top of a pulley;
- only one corner of a hand-drawn sketch;
- only a few diagonal strokes;
- only a label or arrow cluster;
- only part of a free-body diagram;
- only a local object boundary without the rest of the mechanism.

Correct crops include:

- the full pulley system;
- the complete free-body diagram;
- the whole hand-drawn sketch;
- the full chart including axes and labels;
- the entire mechanism or geometry that belongs together visually.

## Complete Crop Rule

Every figure crop must capture the complete intended figure.

A valid crop must include the full visual object or visual group that the source page presents as one figure.

A crop must not stop at the first detected strokes.

A crop must not be based only on a local connected component if the visible page clearly indicates a larger figure region.

## Pixel-Coordinate Crop Rule

All figure crops must be based on the actual pixel coordinates of the rendered page image.

Do not guess crop offsets.

Do not crop using coordinates from the PDF page unless they have been correctly converted to the rendered image coordinate system.

The crop workflow must be:

1. Open or inspect the rendered page image, such as `pages/page_001.png`.
2. Determine the crop box in image pixel coordinates.
3. Apply the crop to that exact page image.
4. Save the crop into `pics/`.
5. Open or inspect the saved crop.
6. Verify that the crop is complete and correctly aligned.
7. If the crop is shifted, clipped, too small, or offset, redo the crop.

## Crop Preview Requirement

A crop is not acceptable until it has been visually checked.

Before inserting a cropped figure into LaTeX, verify:

- the crop contains the intended figure;
- the crop is not shifted;
- the crop is not missing the top, bottom, left, or right side;
- arrows, labels, variables, and objects are intact;
- the crop is not mostly irrelevant surrounding space;
- the crop is not a handwritten paragraph mistaken for a figure.

If the crop is wrong, replace it before continuing.

## Offset Failure Rule

If a crop appears offset, shifted, or only partially captures the intended figure, treat it as a crop failure.

Do not insert the failed crop into LaTeX.

Instead:

1. reopen the source page image;
2. recompute the crop box using image pixel coordinates;
3. use a larger margin;
4. save a corrected crop;
5. update `pics/figures_manifest.md`.

## Loose Bounding Box Rule

When determining crop boundaries:

1. Start from the full visible figure region.
2. Use a loose bounding box around the full figure.
3. Expand the crop margin slightly in all directions.
4. Prefer a larger crop over a crop that risks cutting off content.
5. If uncertain, enlarge the crop.

The crop should be slightly too large rather than too small.

## Required Inclusion Rule

A figure crop must not cut off:

- main objects;
- arrows;
- labels;
- dimensions;
- coordinate axes;
- point names;
- variable names;
- force vectors;
- supports;
- joints;
- sliders;
- rods;
- masses;
- pulleys;
- springs;
- blocks;
- object boundaries;
- handwritten symbols;
- meaningful nearby marks that are part of the sketch.

## Background and Notebook Rule

Many lecture pages may contain notebook lines, board background, or hand-drawn strokes.

Do not mistake a small cluster of pen strokes for the full figure.

If the figure is hand-drawn on lined paper or over a textured background:

- use the visible overall figure extent;
- include enough surrounding area to capture the full sketch;
- do not crop only a small fragment of the drawing.

## Figure Block Before Side-Note Separation

When a figure has nearby notes, comments, or handwritten annotations:

1. First detect the entire visual figure block.
2. Then decide whether nearby text should be:
   - transcribed separately as side text; or
   - included in the crop because it is visually inseparable.

Do not crop only a tiny part of the figure because side-note separation was attempted too early.

## Mixed Region Handling

If a region contains both a true diagram and handwritten explanation:

1. crop only the true diagram when separation is reliable;
2. transcribe the handwritten explanation as LaTeX text/math;
3. place the transcription near the figure if needed;
4. use a shared figure block only when the note must stay visually tied to the figure.

Do not crop the whole mixed region as a single image unless the text is visually inseparable or impossible to transcribe.

## Fallback Rule for Uncertain Separation

If it is unclear whether nearby handwritten text belongs inside or outside the figure:

- prefer one larger, more complete crop only if the text is visually inseparable from the figure;
- otherwise transcribe the text and crop the figure separately;
- keep the figure visually intact;
- record the uncertainty in `manual_review_items.md`.

Do not output a tiny incomplete crop in an attempt to be precise.

## Conservative Manual Crop Rule

If automatic crop detection is unreliable, use a conservative manual crop from the page image.

For a true diagram, it is better to include slightly more surrounding whitespace than to cut off the visual object.

For a text-heavy handwritten region, do not crop it as an image; transcribe it.

## Crop Completeness Check

Before accepting any crop, verify:

- Does the crop look like a complete figure rather than a fragment?
- Does it include all visible major components?
- Are labels and arrows intact?
- Is the figure recognizable on its own?
- Would a human reader understand this as the full figure region?

If the answer is no, enlarge the crop.

## Minimum Quality Rule

Do not save a crop if it contains only a tiny partial fragment of the intended figure.

If the figure cannot be reliably cropped, use one of these fallbacks:

1. create a larger conservative crop; or
2. mark the figure as needing manual review.

Never keep an obviously partial fragment as the final figure asset.

## Figure Naming

Use stable figure filenames:

```text
pics/fig_page001_01.png
pics/fig_page002_01.png
pics/fig_page002_02.png
```

Do not overwrite existing figure assets unless intentionally replacing a bad crop.

## Figure Size and Placement Rules

When inserting figures into LaTeX:

- Preserve approximate original size.
- Preserve approximate original position.
- Preserve whether the figure was centered, left-aligned, right-aligned, or paired with side notes.
- Do not insert every figure at the same width.
- Choose widths based on the original layout, such as:

```latex
0.35\textwidth
0.45\textwidth
0.6\textwidth
0.8\textwidth
```

Use `minipage`, `parbox`, or `tikz` nodes when useful for layout.

Do not simply crop and insert figures without considering size and position.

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

This applies especially to figure-and-side-note layouts.

## Side-Note Figure Layout Rules

When a figure has a side note, handwritten note, short comment, or nearby explanatory text:

1. Put the figure image and side-note text inside one shared `figure` environment.
2. Use separate minipages, parboxes, or TikZ nodes for image and side note when appropriate.
3. Place `\caption{...}` after the complete figure-note group.
4. The ALT caption must span the entire combined block.
5. Do not place the caption only below the image while the side note remains on the right.
6. Keep the side note visually near the related figure.
7. Keep the side note as visible LaTeX text when possible.
8. Do not move the meaning of the side note into the ALT caption if the side note is separately transcribed.

Preferred right-side note structure:

```latex
\begin{figure}[htbp]
\centering

\begin{minipage}{0.48\textwidth}
\centering
\includegraphics[width=\linewidth]{pics/example_figure.png}
\end{minipage}
\hfill
\begin{minipage}{0.45\textwidth}
Side note or nearby explanation transcribed as LaTeX text.
\end{minipage}

\caption{Factual ALT text describing the visible figure content, including main objects, spatial relationships, labels, variables, and arrow directions.}
\end{figure}
```

Preferred below-figure note structure:

```latex
\begin{figure}[htbp]
\centering
\includegraphics[width=0.65\textwidth]{pics/example_figure.png}

\medskip

\parbox{0.75\textwidth}{
Short side note or handwritten comment transcribed here.
}

\caption{Factual ALT text describing only the visible figure content.}
\end{figure}
```

## Figure Manifest

Create or update:

```text
pics/figures_manifest.md
```

For every cropped figure, record:

```text
- Figure file:
- Source page:
- Crop box in page image pixels: x0, y0, x1, y1
- Full intended figure captured: yes / no / uncertain
- Crop completeness: complete / uncertain / needs manual review
- Margin policy: tight / normal / loose
- Original approximate position:
- Suggested LaTeX width:
- Related side notes:
- Manual review needed:
- Notes:
```

## Strong Prohibition

Do not use image crops as a shortcut for OCR/transcription.

Only use crops for genuinely visual content.

## Strict Rules

- Do not use full-page screenshots as final content.
- Do not accept tiny partial figure crops.
- Do not accept shifted, offset, or half-missing crops.
- Do not crop text-heavy handwritten notes as images.
- Do not crop equations as images when they can be reconstructed in LaTeX.
- Do not use `\begin{minipage}[t]{...}`.
- Do not put captions only below the image when a side note is part of the figure block.
- Do not move side-note content into ALT text if it is separately transcribed.
- Record uncertain crops in `manual_review_items.md`.