# Notion Change-Log Style

Load this reference before writing a Notion change-log page.

## Language and hierarchy

- Write page titles, summaries, decisions, and explanations in Chinese by
  default.
- Keep file paths, commands, class or function names, mathematical identifiers,
  citation keys, source titles, URLs, and exact errors in their original form.
- Keep parent pages as indexes, not narrative histories.
- Name daily pages `YYYY-MM-DD - <简洁主题>`.
- Put the newest same-day section first.
- Use `## HH:mm - <简洁标题>` for an update heading.
- Include only headings with useful content. Never add placeholder values such
  as `无`, `无新增`, or `N/A`.

## Entry template

Use `更新摘要` in every entry. Add the remaining sections only when useful.

```markdown
## HH:mm - 简洁标题
- 时间戳：YYYY-MM-DDTHH:mm:ss-07:00

### 更新摘要
一句话说明完成了什么以及结果。

### 修改文件
- `path/to/file`

### 行为变化
- 用户可见、工作流、数学或架构变化。

### 测试结果
- `command`：通过、失败，或未运行及其原因。

### 决策记录
- 已确定且值得保留的决策及理由。

### 未决问题
- 尚未解决且需要后续处理的问题。

### 下一步
- 已确定的后续动作。
```

When the latest section represents the same task, replace it with a consolidated
version instead of adding another section.

## Notion Markdown

Follow the current Notion enhanced-Markdown specification:

- <https://developers.notion.com/guides/data-apis/enhanced-markdown>
- <https://www.notion.com/help/math-equations>

Use blank lines to separate blocks and paragraphs. Use `<br>` only for an
intentional line break inside one rich-text paragraph. Do not use a raw newline
as a substitute when the two lines must remain in the same paragraph.

Use inline code for paths, commands, filenames, and identifiers when they are
not mathematical expressions. Escape Notion Markdown control characters only
when they are literal text. Do not escape content inside code blocks.

## Mathematics

Use KaTeX-compatible LaTeX.

### Inline equations

Wrap inline mathematics in one dollar sign on each side:

```markdown
系统满足 $A(\rho)^\mathsf{T}P(\rho)+P(\rho)A(\rho)\preceq 0$。
```

Keep the delimiters in the same paragraph as the surrounding prose. Do not wrap
the expression in inline code, and do not place spaces between a delimiter and
the equation solely for formatting.

### Display equations

Put each delimiter on its own line, with a blank line before and after the
equation block:

```markdown
由参数依赖 Lyapunov 函数可得

$$
\begin{aligned}
\dot V(x,\rho)
  &= x^\mathsf{T}\left(
     A^\mathsf{T}P+PA+
     \sum_{i=1}^{n_\rho}\dot\rho_i
     \frac{\partial P}{\partial\rho_i}
     \right)x \\
  &\le -\alpha\lVert x\rVert_2^2
\end{aligned}
$$

因此系统满足所需的衰减条件。
```

Use `aligned` for multiple aligned rows. Do not use the unsupported `align`
environment inside a Notion equation block. Use `\\` inside `aligned` only to
separate mathematical rows.

### Escaping and transport

- Write a single LaTeX backslash in the final Notion Markdown source.
- Escape backslashes only as required by the JSON or programming-language
  transport. Do not double-escape the content itself.
- A fetched JSON representation may display `\\` because JSON escapes a single
  stored backslash. Inspect the decoded page text before concluding that Notion
  stored two backslashes.
- Do not wrap display equations in fenced code blocks in an actual log.
- Keep raw dollar signs used as currency escaped or expressed as plain prose so
  they are not mistaken for math delimiters.

## Mathematical rendering check

For a math-sensitive entry, verify both the fetched source and the rendered
Notion page:

- Inline expressions remain in their paragraph without visible `$`.
- Display equations are centered and show no visible `$$`.
- `\rho`, `\mathcal{P}`, subscripts, superscripts, `\mathsf{T}`,
  `\frac`, `\sum`, `\partial`, `\preceq`, and `\lVert...\rVert` render.
- Multiline `aligned` content appears as separate aligned rows with no visible
  `\\`.
- `<br>` creates a line break and is not displayed literally.

If rendering fails, update the same task section with corrected Markdown,
re-fetch it, and inspect the rendered page again. Do not add a duplicate test
section.
