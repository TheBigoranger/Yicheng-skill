---
name: verify-lecpdf
description: Run the lecture reconstruction regression suite after changes to the CLI, tagged template or PDF checks.
---

From the repository root run `python .cursor/skills/verify-lecpdf/check.py`. Add `--doctor` for dependencies only. For a private flat MiKTeX support directory set LECTURE_TEXMF.

Keep inputs, failed runs and prior proofs. Verify a representative lecture separately with lecpdf-to-ada-tex. Inspect meaning and reading order against the source. Never execute unreviewed TeX.
