# lecpdf-to-ada-tex

Cursor/Codex skill for converting lecture PDFs into structured, accessibility-minded LaTeX.

## What It Does

This skill processes one lecture PDF at a time and produces a self-contained lecture workspace with semantic `.tex`, compiled PDF output, extracted figures, accessibility notes, and manual review items.

It is designed for:

- lecture PDF to LaTeX conversion;
- ADA-friendly course notes;
- semantic reconstruction of text, math, figures, and ALT captions;
- tagged PDF headings even when the source page has no visible title;
- staged verification before stopping for user review.

## Structure

```text
SKILL.md
agents/
  openai.yaml
steps/
  01_prepare_workspace.md
  02_extract_content.md
  03_generate_tex.md
  04_figure_crop_layout.md
  05_accessibility_alt.md
  06_compile_repair.md
  07_verify_stop.md
```

## Install

Clone or copy this skill folder under the user-level skills directory for your agent.

For Codex:

```text
~/.codex/skills/lecpdf-to-ada-tex/
```

On Windows, that usually means:

```text
C:\Users\<you>\.codex\skills\lecpdf-to-ada-tex\
```

For Cursor:

```text
~/.cursor/skills/lecpdf-to-ada-tex/
```

On Windows, that usually means:

```text
C:\Users\<you>\.cursor\skills\lecpdf-to-ada-tex\
```

In Codex, invoke the skill explicitly as `$lecpdf-to-ada-tex`. In Cursor, ask to use `lecpdf-to-ada-tex` or `lecture-pdf-to-ada-tex`.
