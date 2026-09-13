# Core and Nonnegotiable Rules

Use this reference as the priority system for every drafting, rewriting, or audit task.

## Priority Order

When rules compete, use this order:

1. Preserve technical truth and the user's explicit task.
2. Follow governing project instructions and mandatory venue or submission requirements.
3. Preserve the reader's ability to follow definitions, symbols, assumptions, and dependencies.
4. Apply Yicheng's strong style preferences.
5. Adapt to non-mandatory venue conventions and optimize for space.

Do not sacrifice a higher item to satisfy a lower item. Mandatory formatting requirements govern document mechanics, but they never justify a technically false claim or work outside the user's authorized scope. If a conflict cannot be resolved without changing technical meaning, report it instead of silently choosing.

## Nonnegotiable Rules

### Preserve Meaning

- Do not strengthen, weaken, generalize, or narrow a mathematical claim without instruction.
- Keep every condition, qualifier, quantifier, and exception needed for the claim to be correct.
- Distinguish a definition, assumption, sufficient condition, necessary condition, observation, and empirical result.
- Do not replace a precise technical term merely because it is uncommon in ordinary English.

### Define Before Use

- Define notation and material beyond the expected knowledge of a first-year graduate student before relying on it.
- Give the definition close to its first substantive use.
- State what a new object represents when the formal definition does not make its role obvious.
- Define a named family, cone, module, hierarchy, or other mathematical container as a set before stating its properties.
- Define an indexed relaxation or approximation together with the truncation, degree, or accuracy rule represented by its index.
- When defining an abbreviation for the first time, capitalize the initial letter of every word that contributes a letter to the abbreviation. For example, write `Linear Matrix Inequalities (LMIs)`, not `linear matrix inequalities (LMIs)`.
- Use the order `definition -> explanation -> small example` when the concept is not immediately familiar.

### Keep Symbols Consistent

- Preserve the meaning, type, dimensions, indices, and formatting of every symbol.
- Use one name for one object and do not reuse a symbol for a different object in the same scope.
- Keep equation references, theorem references, citations, and terminology aligned with the source.
- State existence assumptions where the existence claim is made. For example, say `nonempty and compact` before claiming that a continuous objective attains a minimum.
- Distinguish a feasible certificate, a supremum or infimum, and an attained optimum. Do not call a bound an optimal value unless feasibility, boundedness, and attainment support that wording.

### Introduction Citations: All Research Documents

- Apply this rule whenever drafting, rewriting, or auditing an introduction or introductory opening, including papers, dissertations, chapters, sections, and subsections. It is not limited to a chapter number or an explicit `Introduction` heading.
- Cite a concept, method, or factual claim at its first relevant appearance and place the citation immediately beside the supported wording. Use at most four publications in one citation command, normally fewer.
- Do not circumvent the limit with adjacent citation commands, citation-only sentences, or a succession of broad claims carrying unrelated reference groups. Split broad claims by their actual technical content and add source-supported explanation or transitions when needed.
- Preserve relevant existing citations and verify their meaning when redistributing them. Do not delete references simply to satisfy the group-size limit. Record any evidence-based exclusion.
- When integrating the author's publications, use the corresponding published Introductions and relevant source sections as ground truth for literature logic, attribution, assumptions, and contribution boundaries. Reuse and merge source prose where appropriate, adapting notation and transitions without copying source errors or transferring guarantees between different models.
- Before delivery, compare citation sets, check group sizes and adjacent-command evasions, and manually verify claim-to-source placement. A numerical group-size check alone is insufficient.

### Obey Scope

- Treat explicit limits such as prose-only, TeX-only, one-section-only, or audit-only as hard boundaries.
- Do not synchronize adjacent documents, change code, or restructure a document unless the task includes that work.
- In audit-only work, report deviations and suggested fixes without editing the source.

### Protect TeX Mechanics

For an existing `.tex` document, edit prose only by default.

- Follow governing project and venue requirements, then the document's established TeX conventions. Treat the personal conventions below and [preferred-tex-template.tex](preferred-tex-template.tex) as defaults only for a new standalone document or an explicitly authorized TeX-mechanics change when they are compatible.
- A prose-only edit must not add or remove packages, redefine macros or theorem environments, rename labels, replace cross-reference commands, renumber objects, or change display environments merely to conform to these preferences.
- Preserve formulas, symbols, commands, labels, citations, references, environments, and document structure.
- When the scoped task introduces inline mathematics and the target has no conflicting delimiter convention, prefer `$...$` rather than `\(...\)`.
- When the scoped task introduces an unnumbered centered display and the target has no conflicting environment convention, prefer `\begin{gather*} ... \end{gather*}` rather than `\[ ... \]` or `equation*`.
- When the scoped task introduces a label and the target has no conflicting label convention, prefer `\label{<type>: <descriptive key>}`, using a meaningful type prefix and exactly one space after the colon. Examples include `\label{eq: LTI system}`, `\label{fig: system architecture}`, `\label{tab: numerical results}`, and `\label{sec: Introduction}`.
- When the task is authorized to establish a cross-reference convention and the target has none, load `\usepackage{cleveref}` and use `\cref{...}`. When `hyperref` is present, load `cleveref` after it. In an existing document, preserve its `\cref`, `\eqref`, or `\ref` convention unless normalization is explicit.
- Configure `cleveref` with the user's preferred names:

  ```tex
  \crefname{equation}{}{}
  \crefname{algorithm}{Algorithm}{Algorithms}
  \crefname{figure}{Fig}{Figs}
  \crefname{proposition}{Proposition}{Propositions}
  \crefname{lemma}{Lemma}{Lemmas}
  \crefname{theorem}{Theorem}{Theorems}
  ```

- Where this skill is authorized to establish the numbering convention, assign a number to a displayed equation, figure, or table only when the document references it. Otherwise, keep it unnumbered.
- For an unreferenced displayed equation, use the appropriate starred mathematical environment. For an unreferenced figure or table, use a genuinely unnumbered caption mechanism such as `\caption*` when the document supports it. Do not treat `figure*` or `table*` as unnumbered environments because their star controls two-column width, not numbering.
- Before defining a new package configuration, mathematical macro, operator, theorem environment, or helper command, inspect the target preamble and [preferred-tex-template.tex](preferred-tex-template.tex). Reuse a compatible definition before introducing a new one.
- For a nontrivial brace-delimited expression, prefer scalable delimiters written as `\left\{ ... \right\}` rather than fixed-size `\{ ... \}`.
- Write a newly introduced inline vector as `$\begin{bmatrix} x_1 & \cdots & x_n \end{bmatrix}^\top$` by default.
- Stack vectors and matrices explicitly with `bmatrix`, ordinary brackets, or a bracketed row followed by $^\top$. Do not define or use `\col` or `\operatorname{col}` as a stacking operator.
- Use ordinary italic letters for mathematical symbols by default. Do not use `\mathsf` to distinguish matrices, selectors, or maps. When the ordinary symbol is already occupied, use `\mathscr` for the conflicting family.
- When the scoped task introduces matrix-transpose notation and the target has no conflicting notation convention, prefer `^\top` rather than `^T`, `^{\mathrm{T}}`, `^{\mathsf{T}}`, `^\intercal`, or prime notation. Do not normalize an existing document's transpose notation unless the user requests it.
- When editing an existing document, do not convert untouched inline-math delimiters outside the requested passage merely to normalize style.
- Do not move sections, paragraphs, displayed equations, figures, or tables unless restructuring is explicitly requested.
- Keep deliberate capitalization and domain notation intact.
- Keep every newly drafted or actually rewritten prose paragraph on one physical source line. Do not insert discretionary line breaks between its sentences or clauses.
- Apply the physical-line rule only to new or rewritten prose. Do not reflow untouched existing prose.
- Do not apply the physical-line rule to displayed mathematics, mathematical environments, or non-prose TeX code such as TikZ. Inline mathematics may use internal line breaks when it contains a multiline environment such as `bmatrix`.
- Keep every newly created or explicitly rewritten multiline environment readable in the TeX source. Put the environment body after `\begin{...}` on a new physical line, start `\end{...}` on a new physical line, and put each matrix, cases, aligned, array, tabular, or similar row on its own physical line. A row-ending `\\` must finish that source line except for an attached spacing option such as `\\[1ex]`. Do not reformat untouched environments solely to enforce this preference.
- In a newly created or explicitly rewritten passage, never put adjacent environments on the same physical source line. Put `\end{...}` and the next `\begin{...}` on separate lines. If a binary operator separates them, keep the operator on the closing-environment line and start the next `\begin{...}` on a new line. Thus, avoid both `\end{bmatrix}\begin{bmatrix}` and `\end{bmatrix} +\begin{bmatrix}` because repeated formatting can push the following environment farther right.

## Strong Preferences

These rules are strong defaults, not permission to damage precision:

- Use the most direct familiar wording that remains technically exact.
- Prefer one main point per sentence, but do not reduce a paragraph to a chain of disconnected short statements.
- Maintain paragraph-level coherence. Use conjunctions, transitions, and subordinate clauses when they naturally express sequence, cause, consequence, contrast, condition, qualification, or illustration.
- Avoid stacking more than three subordinate clauses, and keep the main claim visible when using them.
- Explain a new concept before compressing it into notation.
- Add a small example when it materially reduces abstraction.
- Maintain one visible narrative line through the passage or document.
- Correct language errors instead of imitating them.

The preferences may yield to mathematical precision, a required quotation, or a strict venue constraint. Keep the departure as small as possible.

## Conflict Examples

- If `robust` names a defined robustness property, keep it. Technical accuracy outranks a preference for simpler vocabulary.
- If splitting a sentence would separate a conclusion from its assumptions, retain the relation or restate the assumptions in the new sentence.
- If several short sentences belong to one reasoning step but sound isolated, connect them with an accurate conjunction, transition, or subordinate clause. Do not join unrelated claims merely to make the paragraph longer.
- If a journal requires a compact abstract, shorten examples before removing the problem, method, and result chain.
- If the user requests only wording changes, do not improve the section order even when the structure reference suggests a better order.
- If a hierarchy uses $\gamma_d$, define what level $d$ bounds before interpreting $\gamma_d$.

## Final Gate

Before delivery, check:

- Every claim still has its original strength and scope.
- Every advanced object is introduced before it is needed.
- Every abbreviation is defined on first use, with each contributing word capitalized.
- Symbols and references are consistent.
- The requested edit boundary has not expanded.
- Newly drafted or rewritten TeX prose uses one physical source line per logical paragraph.
- When the task is authorized to create or normalize TeX mechanics and no higher-priority convention conflicts, the new mechanics follow the applicable label, cross-reference, numbering, notation, delimiter, and environment preferences above.
- Newly created or explicitly rewritten multiline environment bodies and rows are not compressed onto one physical source line, and adjacent environments start on separate physical source lines.
- Any unresolved conflict is stated plainly.
