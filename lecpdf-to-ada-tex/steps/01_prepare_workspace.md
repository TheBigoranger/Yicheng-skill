# Step 01: Prepare Workspace

## Goal

Prepare a self-contained lecture workspace from one input PDF.

This step creates the folder structure, records source metadata, splits the PDF into page images, and verifies the page image count.

Do not reconstruct the lecture content in this step.

## Input

The input is one PDF file selected by the user.

The PDF may be in:

```text
project root
input_pdfs/
any relative path provided by the user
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

Normalize to:

```text
Lecture1
Lecture2
Lecture3
```

If no lecture number can be detected, use the original PDF filename with "_ada" suffix as fallback:

```text
original_filename_ada
```

Example:

```text
Particle_Kinematics_ada
```

Record the uncertainty in `manual_review_items.md`.

Use this normalized or fallback value as `lecture_id` for downstream naming.

## Workspace Creation

Create a workspace in the project root by default:

```text
<lecture_id>/
```

Example:

```text
Lecture1/
  pages/
  pics/
  Lecture1.tex
  source_info.json
  content_plan.md
  accessibility_notes.md
  manual_review_items.md
  verification_report.md
```

If lecture number detection fails, create the workspace using the fallback `lecture_id`:

```text
Particle_Kinematics_ada/
```

Do not create:

```text
main.tex
main.pdf
```

Do not overwrite the original PDF.

## Source Info

Create `source_info.json` with fields like:

```json
{
  "original_pdf_name": "Lec. 1 - Particle Kinematics and Dynamics.pdf",
  "original_pdf_path": "input_pdfs/Lec. 1 - Particle Kinematics and Dynamics.pdf",
  "lecture_number": 1,
  "lecture_id": "Lecture1",
  "work_dir": "Lecture1",
  "tex_file": "Lecture1.tex",
  "compiled_pdf": "Lecture1.pdf",
  "build_log": "build_Lecture1.log"
}
```

When lecture number detection fails, set `lecture_number` to `null` and keep `lecture_id`, `work_dir`, and `tex_file` aligned to the fallback ID.

## Page Image Generation

Split the PDF into PNG page images under:

```text
pages/
```

Use stable filenames:

```text
page_001.png
page_002.png
page_003.png
```

Use sufficient resolution for visual reconstruction, around 200 DPI or comparable quality.

Use Python and PyMuPDF when available.

If PyMuPDF is missing, tell the user to install it:

```text
python -m pip install pymupdf
```

## Page Count Verification

Detect the source PDF page count.

Verify:

```text
number of page_*.png == source PDF page count
```

If the count does not match:

1. record the issue in `manual_review_items.md`;
2. record it in `verification_report.md`;
3. stop and ask for review unless the issue is clearly recoverable.

## Starter Files

Create these files if they do not exist:

```text
content_plan.md
accessibility_notes.md
manual_review_items.md
verification_report.md
```

Initialize `content_plan.md` with page sections:

```markdown
# Content Plan

## Source

- Original PDF:
- Lecture ID:
- Page count:

## Page 1

### Text regions

### Equation regions

### Figure regions

### Side notes

### Layout notes
```

Repeat the page structure for all pages.

## Strict Rules

- Do not reconstruct content yet.
- Do not crop figures yet unless needed for diagnostics.
- Do not overwrite the original PDF.
- Do not use full-page screenshots as final content.
- Do not create `main.tex` or `main.pdf`.
- Stop after workspace preparation if page generation fails.