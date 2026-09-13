# Structure Breakdown

Load this reference for multi-paragraph passages, new sections, document-level drafts, or explicit restructuring. Do not use it to move existing TeX structure unless the user requested structural changes.

## Shared Linear Spine

Build one visible chain:

1. Start with the concrete problem, application, or limitation.
2. State the exact question or formulation.
3. Introduce only the notation and background needed for the next step.
4. Develop the method in dependency order.
5. Show the result with a proof, computation, or example.
6. Explain what the result means and what it does not establish.
7. Close by connecting the result to the next section or the stated goal.

Each section should answer the question created by the preceding section. Avoid parallel background threads that do not rejoin the main argument.

## Paragraph Pattern

Use this compact pattern when it fits:

1. Topic sentence: state the point of the paragraph.
2. Definition or condition: give what the reader needs.
3. Explanation: show why it matters or how it works.
4. Example or consequence: make the point concrete and verify its central identity or implication.
5. Bridge: connect to the next dependent step.

Do not force all five parts into every paragraph. A short transition paragraph may only need the point and bridge.

Treat the paragraph as one continuous movement. Its sentences do not each need an explicit connector, but they should not read as isolated claims placed next to one another. Use a stable subject, clear pronoun references, conjunctions, transitions, and subordinate clauses to carry the reader from the point to its explanation, qualification, contrast, consequence, or example. For example, use `because` or `since` for a reason, `therefore` or `thus` for a consequence, `however`, `although`, or `while` for a contrast, `if` or `when` for a condition, `which` or `that` for a qualification, and `for example` for an illustration. Choose only the relation that the reasoning supports.

## Research Paper

Prefer this order:

1. Concrete motivation and the limitation in existing methods.
2. Precise problem and contributions.
3. Notation and preliminaries used by the method.
4. Method or theorem sequence, ordered by dependency.
5. Numerical or experimental setup.
6. Results followed immediately by interpretation.
7. Limitations and conclusion.

For every introductory opening, apply the universal citation contract in `core-and-nonnegotiable-rules.md`. Integrate source literature through claim-level attribution and connected explanations, with concept-based subsections only when distinct threads need them.

Keep the introduction problem-led. Do not begin with a broad field survey when the specific technical difficulty can be stated directly.

For a tutorial-style technical section, add a one-sentence roadmap when the reader must pass through three or more dependent constructions. The roadmap should name the dependency order, not advertise the section.

### Notation Section

- Keep all prose in a section or subsection titled exactly `Notation` within one logical paragraph. Do not split it with a blank line or `\par`.
- Allow displayed formulas and mathematical environments within this paragraph to span the source lines required by their mathematics. Do not flatten mathematical code to satisfy the one-paragraph rule.
- Do not extend this restriction to `Preliminaries`, `Notation and Preliminaries`, or any differently titled section or subsection.

## Dissertation or Other Long Form

- Use the opening chapter to establish the common research problem, the major technical branches, the contributions, and the document map.
- Centralize notation and reusable preliminaries before the chapters that depend on them.
- Give each technical chapter its own local chain: motivation, problem formulation, method, numerical study, and chapter summary.
- Restate only the background needed to make a chapter locally readable. Refer back instead of reproducing a full derivation.

## Technical Manual

- Begin with a concrete use case that tells the reader why the machinery is needed.
- Move from the application to the general mathematical object.
- State assumptions immediately after the object they constrain.
- Separate modeling choices from certificates, algorithms, and implementation details.
- Introduce a small example inside the section where its notation is needed.
- End the opening with a map of the remaining manual.

## Reviewer Response

Use one self-contained block per comment:

1. Reproduce or identify the reviewer comment.
2. Acknowledge the exact concern without generic praise.
3. Answer the technical point directly.
4. State what was changed and where.
5. If no change was made, give the reason and evidence.

Use a short opening that states the overall revision status. Do not hide a partial answer behind courtesy language.

## Structural Audit

For each paragraph or section, ask:

- What question from the preceding text does this answer?
- Has every required concept already been defined?
- Is the example placed where the abstraction first becomes difficult?
- Does the paragraph unfold as one connected point, or does it read as a sequence of isolated sentences?
- Does the result receive an interpretation?
- Does the final sentence create the correct next question?
- If the section or subsection is titled exactly `Notation`, is all prose contained in one logical paragraph?

Flag a passage when these questions cannot be answered from the text itself.
