# Core and Nonnegotiable Rules

Use this reference as the priority system for every drafting, rewriting, or audit task.

## Priority Order

When rules compete, use this order:

1. Preserve technical truth and the user's explicit task.
2. Preserve the reader's ability to follow definitions, symbols, assumptions, and dependencies.
3. Apply Yicheng's strong style preferences.
4. Adapt to venue conventions and space limits.

Do not sacrifice a higher item to satisfy a lower item. If a conflict cannot be resolved without changing technical meaning, report it instead of silently choosing.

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

### Obey Scope

- Treat explicit limits such as prose-only, TeX-only, one-section-only, or audit-only as hard boundaries.
- Do not synchronize adjacent documents, change code, or restructure a document unless the task includes that work.
- In audit-only work, report deviations and suggested fixes without editing the source.

### Protect TeX Mechanics

For an existing `.tex` document, edit prose only by default.

- Preserve formulas, symbols, commands, labels, citations, references, environments, and document structure.
- Use `$...$` for every newly written or rewritten inline mathematical expression. Do not use `\(...\)`.
- Use `\begin{gather*} ... \end{gather*}` for every newly written or rewritten unnumbered centered display. Do not use `\[ ... \]` or an `equation*` environment.
- Write every newly introduced label as `\label{<type>: <descriptive key>}`, using a meaningful type prefix and exactly one space after the colon. Apply this rule to equations, figures, tables, algorithms, theorems, lemmas, propositions, sections, appendices, and every other labeled object. Examples include `\label{eq: LTI system}`, `\label{fig: system architecture}`, `\label{tab: numerical results}`, and `\label{sec: Introduction}`. Do not write no-space forms such as `\label{eq:LTI system}` or `\label{fig:system architecture}`.
- For newly written or revised internal cross-references, load `\usepackage{cleveref}` and use `\cref{...}`. Do not use `\eqref{...}` or `\ref{...}`. When `hyperref` is present, load `cleveref` after it.
- Configure `cleveref` with the user's preferred names:

  ```tex
  \crefname{equation}{}{}
  \crefname{algorithm}{Algorithm}{Algorithms}
  \crefname{figure}{Fig}{Figs}
  \crefname{proposition}{Proposition}{Propositions}
  \crefname{lemma}{Lemma}{Lemmas}
  \crefname{theorem}{Theorem}{Theorems}
  ```

- Assign a number to a displayed equation, figure, or table only when the document references it with `\cref`. Otherwise, keep it unnumbered.
- For an unreferenced displayed equation, use the appropriate starred mathematical environment. For an unreferenced figure or table, use a genuinely unnumbered caption mechanism such as `\caption*` when the document supports it. Do not treat `figure*` or `table*` as unnumbered environments because their star controls two-column width, not numbering.
- Before defining a new package configuration, mathematical macro, operator, theorem environment, or helper command, inspect the target preamble and [preferred-tex-template.tex](preferred-tex-template.tex). Reuse a compatible definition before introducing a new one.
- For a nontrivial brace-delimited expression, prefer scalable delimiters written as `\left\{ ... \right\}` rather than fixed-size `\{ ... \}`.
- Write a newly introduced inline vector as `$\begin{bmatrix} x_1 & \cdots & x_n \end{bmatrix}^\top$` by default.
- Stack vectors and matrices explicitly with `bmatrix`, ordinary brackets, or a bracketed row followed by $^\top$. Do not define or use `\col` or `\operatorname{col}` as a stacking operator.
- Use ordinary italic letters for mathematical symbols by default. Do not use `\mathsf` to distinguish matrices, selectors, or maps. When the ordinary symbol is already occupied, use `\mathscr` for the conflicting family.
- Write every matrix transpose as `^\top` in newly drafted or actually rewritten mathematics. Never use `^T`, `^{\mathrm{T}}`, `^{\mathsf{T}}`, `^\intercal`, or prime notation for a matrix transpose. When the requested passage already contains another matrix-transpose notation, normalize it to `^\top` within the requested scope.
- When editing an existing document, do not convert untouched inline-math delimiters outside the requested passage merely to normalize style.
- Do not move sections, paragraphs, displayed equations, figures, or tables unless restructuring is explicitly requested.
- Keep deliberate capitalization and domain notation intact.
- Keep every newly drafted or actually rewritten prose paragraph on one physical source line. Do not insert discretionary line breaks between its sentences or clauses.
- Apply the physical-line rule only to new or rewritten prose. Do not reflow untouched existing prose.
- Do not apply the physical-line rule to displayed mathematics, mathematical environments, or non-prose TeX code such as TikZ. Inline mathematics may use internal line breaks when it contains a multiline environment such as `bmatrix`.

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
- Every newly introduced label uses the form `<type>: <descriptive key>` with exactly one space after the colon.
- Every new or revised internal cross-reference uses the preferred `cleveref` configuration and `\cref`, not `\eqref` or `\ref`.
- Every numbered displayed equation, figure, and table is referenced with `\cref`; every unreferenced one is unnumbered.
- Every matrix transpose in newly drafted or actually rewritten mathematics uses `^\top`.
- Every new or rewritten stack uses explicit brackets rather than `\col`, and no mathematical symbol uses `\mathsf` for visual distinction.
- The requested edit boundary has not expanded.
- Newly written or rewritten mathematics follows the required TeX delimiter and environment conventions.
- Newly drafted or rewritten TeX prose uses one physical source line per logical paragraph.
- Any unresolved conflict is stated plainly.
