# Negative List and Banned Words

Use this reference during drafting, rewriting, and the silent final style check. Hard bans apply to newly written prose and paraphrases, not to quotations, titles, bibliographic entries, or text the user requires verbatim.

## Hard-Banned Words and Phrases

Do not use the following domain-neutral promotional words and phrases.

| Banned form | Use a precise replacement |
|---|---|
| `delve` | `study`, `examine`, `consider`, or state the action |
| `tapestry` | `set`, `combination`, `structure`, or name the components |
| `myriad` | `many`, `several`, or give the number |
| `groundbreaking` | state the new result and its evidence |
| `game-changing` | state the measured or theoretical improvement |
| `seamless` | describe the interface or missing intermediate step |
| `seamlessly` | state how the two steps connect |
| `transformative` | state what changes and by how much |
| `intricate` | `detailed`, `complex`, or identify the difficult part |
| `multifaceted` | `has several parts`, followed by those parts |
| `holistic` | `complete`, `system-level`, or define the included scope |
| `paradigm shift` | `new formulation`, `new method`, or describe the change |
| `navigate a new era` | name the technical subject or the new result |
| `navigating a new era` | name the technical subject or the new result |
| `rapidly evolving landscape` | name the specific change with evidence, or delete the phrase |
| `unlock` | state the enabled operation or result |
| `unlocks` | state the enabled operation or result |
| `unlocking` | state the enabled operation or result |
| `ecosystem of ideas` | name the methods or components |
| `the realm of` | use the domain name directly |
| `serves as a testament to` | state the result that provides evidence |
| `a beacon for the community` | state the intended technical use |
| `elevates the discourse` | state the clarified or extended technical point |
| `revolutionary` | name the new mechanism and its verified difference |

Do not hard-ban `pivotal`, but prefer a direct causal statement when possible.

## Hard-Banned Punctuation

- Do not use a semicolon (`;`) in newly drafted or rewritten prose.
- Replace it with a period and an accurate transition when the second statement continues, contrasts with, or follows from the first.
- Use a conjunction or a subordinate clause when the two parts form one compact reasoning step and the resulting sentence remains easy to follow.
- Preserve a semicolon only inside a required quotation, title, code fragment, mathematical expression, or text that the user requires verbatim.

## Hard-Banned TeX Forms

- Do not use `\(...\)` for inline mathematics in newly drafted or rewritten TeX prose.
- Use `$...$` for inline mathematics.
- Do not change untouched delimiters outside the requested edit scope. Preserve literal delimiter examples in code, verbatim text, quotations, or text that the user requires unchanged.

## Context-Dependent AI Signals

Do not hard-ban the following forms. Flag them only when they replace a precise statement:

- `cutting-edge`, `state-of-the-art`, `unprecedented`, and `unparalleled` require a defined comparison set, metric, date, and evidence.
- `remarkable` requires a proved or measured result that explains what is surprising.
- `leverage` and `harness` should usually be `use`; keep them only when the text names the property or resource being exploited.
- `underscores` must follow evidence that supports the stated interpretation.
- `journey` should not describe a method or derivation, but it may retain a literal meaning.
- `pivotal` should name a logically necessary role, not general importance.

## Technical-Term Exemption

Never add a word to the hard-banned list if it has a legitimate technical use in the research domain.

- Do not ban terms such as `robust`, `stable`, `feasible`, `optimal`, `conservative`, `affine`, or `distributed` merely because they can be overused in general prose.
- Keep the term when it names a defined property.
- Improve a vague sentence around the term instead of replacing the term itself.

## Negative Writing Patterns

### Abstract Opening Before the Problem

Avoid broad claims about a field, a changing landscape, or general importance before naming the actual problem.

Repair: start with the plant, network, constraint, performance measure, or failure mode.

### Undefined Compression

Avoid introducing an acronym, symbol, certificate, or specialized construction and immediately using it in a claim.

Repair: define it, explain its role, and add a small example when the definition remains abstract.

### Clause Stacking

Avoid a sentence with several nested `which`, `that`, `while`, or conditional clauses.

Repair: keep the main claim with its essential condition, then move explanation or consequence to the next sentence. Preserve the relation with a transition or a repeated subject so that the revised passage does not become disconnected.

### Isolated Sentence Chains

Avoid a paragraph made of short statements that each express a related fact but do not show how the facts form one argument. Sentence-level simplicity must not make the paragraph sound like a list.

Repair: use an accurate conjunction, transition, or subordinate clause to express the relation. For example, replace `The relaxation is feasible. It provides a lower bound. The bound may not be attained.` with `When the relaxation is feasible, it provides a lower bound. However, the bound need not be attained.` Do not add a connector to every sentence, and do not combine ideas that do not share a real logical relation.

### Decorative Transitions

Avoid `however`, `therefore`, `moreover`, or `notably` when the logical relation is not present.

Repair: name the actual contrast, consequence, added fact, or remove the transition.

### Promotional Evaluation

Avoid claims such as `significant`, `substantial`, `superior`, `efficient`, or `scalable` unless the text gives the metric, comparison, proof, or complexity statement that supports them.

Repair: state the observed reduction, theorem, comparison setting, or computational cost.

### Nominalized Actions

Avoid strings of abstract nouns when a short verb states the same operation.

Repair examples:

- `the utilization of` -> `using`
- `the implementation of the calculation of` -> `computing`
- `provides an explanation of` -> `explains`

### Disconnected Sectioning

Avoid a new section that introduces a second storyline without closing or connecting the first.

Repair: state why the new object is the next required step, or move it to a location where that dependency already exists.

### Wrapped TeX Prose

Avoid discretionary physical line breaks within a newly drafted or actually rewritten TeX prose paragraph.

Repair: keep the complete logical paragraph on one physical source line. Do not reflow untouched existing prose. Leave displayed mathematics, mathematical environments, and non-prose TeX code such as TikZ in the layout required by that code. Inline mathematics may use internal line breaks when it contains a multiline environment such as `bmatrix`.

## Audit Checklist

Flag:

- Every hard-banned term outside a quotation or required title.
- Every semicolon outside required verbatim text, code, or mathematics.
- Every `\(...\)` inline-math delimiter introduced by the draft or rewrite.
- An advanced object used before definition.
- More than three stacked subordinate clauses when the sentence can be split safely.
- A claim of importance or improvement without evidence.
- A transition without a real logical relation.
- A paragraph that reads as a chain of isolated sentences even though the statements belong to one reasoning step.
- A paragraph that does not advance the document's main line.
- A discretionary physical line break within a newly drafted or actually rewritten TeX prose paragraph.
- A section or subsection titled exactly `Notation` whose prose is split into more than one logical paragraph.

Do not flag a precise technical term merely because it is uncommon in ordinary English.
