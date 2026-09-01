---
name: yicheng-writing-style
description: Draft, rewrite, edit, and audit English research prose in Yicheng's writing style, apply Yicheng's TeX conventions and preferred macro template, and maintain the evidence-backed style references through an explicit approval-gated refresh. Use for English papers, dissertations, technical manuals, reviewer responses, research sections, abstracts, introductions, explanations, and prose or mathematical writing in TeX files, including labels, cross-references, macros, and theorem environments. Apply automatically to English research-writing tasks and whenever the user invokes Yicheng Writing Style or $yicheng-writing-style.
---

# Yicheng Writing Style

Use this skill to produce direct, technically precise, reader-facing English research prose. Imitate the stable voice and structure, but correct grammar and do not imitate source errors.

## Route the Task

- For drafting or rewriting any research prose, read [core-and-nonnegotiable-rules.md](references/core-and-nonnegotiable-rules.md), [voice-and-tone.md](references/voice-and-tone.md), and [negative-list-and-banned-words.md](references/negative-list-and-banned-words.md).
- For a multi-paragraph passage, section, document, or explicit structural edit, also read [structure-breakdown.md](references/structure-breakdown.md).
- For any TeX task that creates or changes a preamble, mathematical macro, theorem environment, label, or internal cross-reference, also read [preferred-tex-template.tex](references/preferred-tex-template.tex). Inspect the target document first, reuse compatible existing definitions, then reuse a compatible preferred definition before creating a new one.
- For a style audit, read all four references. Report deviations and suggested changes without editing unless the user requested edits.
- For a normal writing task, do not scan the research corpus and do not change this skill or its references.

## Apply the Priority Order

Preserve, in order:

1. Technical truth and the user's explicit scope.
2. Definitions, symbols, assumptions, and the reader's ability to follow them.
3. Yicheng's strong style preferences.
4. Venue conventions and space limits.

Report a conflict only when it cannot be resolved without changing technical meaning.

## Protect Existing TeX

Edit prose only by default.

- Preserve mathematics, symbols, commands, labels, citations, references, environments, and document structure.
- In TeX source, keep each prose paragraph on one physical line. Do not hard-wrap a paragraph for column width or editor readability. Use a blank source line only for an actual paragraph boundary; preserve deliberate TeX line-break commands and environment structure.
- Write new inline mathematics with `$...$`. Do not use `\(...\)` as an inline-math delimiter.
- Before defining a new TeX macro or package configuration, check the target preamble and [preferred-tex-template.tex](references/preferred-tex-template.tex). Add a new definition only when neither provides a compatible one.
- Do not move paragraphs, sections, equations, figures, or tables unless restructuring is explicit.
- Keep the requested file and document scope exact.

## Draft or Rewrite

- State the concrete problem or object early.
- Use familiar words when they are equally precise.
- Prefer one main point per sentence and avoid stacked subordinate clauses.
- Build each paragraph as a connected unit. Use conjunctions, transitions, and subordinate clauses to connect related ideas instead of writing a chain of isolated sentences.
- In a research-paper Introduction, do not use interrogative sentences. State the research question, limitation, or mechanism gap declaratively.
- Define advanced material before use, explain its role, and add a small example when helpful.
- Maintain one visible narrative line and use transitions only for real logical relations.
- Correct grammar, spelling, articles, collocations, punctuation, and accidental ambiguity.

Before delivery, silently check the hard rules and banned-word list. Fix ordinary deviations without appending a compliance report. Report only a deviation that is necessary to preserve meaning or a required quotation.

## Refresh the Style References

Refresh only when the user explicitly asks to update or refresh Yicheng Writing Style.

1. Run the read-only analyzer and write its report to a temporary path outside the corpus and skill:

   ```powershell
   python scripts/analyze_corpus.py --output <temporary-report-path>
   ```

2. Combine the report with any explicit style feedback in the refresh request. Give direct user feedback priority over statistical patterns.
3. Propose reference changes before editing. Group them as additions, modifications, and removals; include confidence and short source evidence.
4. Wait for explicit user approval.
5. After approval, update only these maintained files:
   - [voice-and-tone.md](references/voice-and-tone.md)
   - [core-and-nonnegotiable-rules.md](references/core-and-nonnegotiable-rules.md)
   - [structure-breakdown.md](references/structure-breakdown.md)
   - [negative-list-and-banned-words.md](references/negative-list-and-banned-words.md)
6. Re-run the analyzer, its self-test, and the official skill validator after an approved update.

Maintain [preferred-tex-template.tex](references/preferred-tex-template.tex) separately from the corpus-derived style references. Update it only when the user explicitly changes a TeX preference or asks to learn from additional personal templates.

The analyzer discovers all TeX under `H:\office\UCI\research` except the top-level `paper reading` and `review` trees. It separately includes the published PDFs under `H:\office\UCI\research\paper reading\my paper`. It reads only pages 154-162 from the proceedings volume containing "Optimization Algorithm for Power Flow Calculation Using Graph Theory."

If a source directory or PDF extraction tool is unavailable, stop the refresh with the exact diagnostic. Continue to use the existing references for ordinary writing.
