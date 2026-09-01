#!/usr/bin/env python3
"""Build a read-only evidence report from Yicheng's research-writing corpus.

The script inventories and analyzes source documents. It never edits the
research corpus or this skill. Write reports only to stdout or to an explicit
path outside both protected trees.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any


DEFAULT_ROOT = Path(r"H:\office\UCI\research")
DEFAULT_PAPERS = DEFAULT_ROOT / "paper reading" / "my paper"
EXCLUDED_TOP_LEVEL = {"paper reading", "review"}
BOOK_NAME = "Optimization Algorithm for Power Flow Calculation Using Graph Theory.pdf"
BOOK_PAGES = (154, 162)

NOISE_PATH_RE = re.compile(r"(?i)(template|guideline|placeholder)")
PLACEHOLDER_TEXT_RE = re.compile(r"(?i)(lorem ipsum|\\chapter\{appendix title\})")
SECONDARY_PATH_RE = re.compile(
    r"(?i)(presentation|present|slides?|rebuttal|response|reply to|comment|notes?)"
)
FINAL_PATH_RE = re.compile(
    r"(?i)(final|journal|arxiv|paper|dissertation|thesis|\\doc\\|/doc/)"
)
HIDDEN_ARTIFACT_RE = re.compile(r"(?i)(^|[\\/])\._|wordcount")

TRANSITIONS = (
    "in this paper",
    "to this end",
    "for example",
    "for instance",
    "in other words",
    "therefore",
    "however",
    "first",
    "then",
    "finally",
    "note that",
    "it follows that",
    "based on",
    "as a result",
    "in particular",
    "more specifically",
)
DEFINITION_SIGNALS = (
    "is defined as",
    "we define",
    "denote",
    "means",
    "refers to",
    "is called",
)
EXAMPLE_SIGNALS = ("for example", "for instance", "consider the", "as an example")
CLAUSE_MARKERS = (
    "which",
    "that",
    "while",
    "whereas",
    "because",
    "although",
    "since",
    "if",
    "when",
    "where",
)
BANNED_CANDIDATES = (
    "delve",
    "tapestry",
    "myriad",
    "groundbreaking",
    "game-changing",
    "seamless",
    "seamlessly",
    "transformative",
    "intricate",
    "multifaceted",
    "holistic",
    "paradigm shift",
    "pivotal",
    "navigate a new era",
    "navigating a new era",
    "rapidly evolving landscape",
    "unlock",
    "unlocks",
    "unlocking",
    "ecosystem of ideas",
    "the realm of",
    "serves as a testament to",
    "a beacon for the community",
    "elevates the discourse",
    "revolutionary",
)


def parse_args() -> argparse.Namespace:
    """Parse command-line options for a normal scan or the built-in self-test."""
    parser = argparse.ArgumentParser(
        description="Analyze Yicheng's TeX and published-PDF writing corpus."
    )
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--papers", type=Path, default=DEFAULT_PAPERS)
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--sample-limit", type=int, default=3)
    parser.add_argument("--self-test", action="store_true")
    return parser.parse_args()


def read_text(path: Path) -> str:
    """Read a TeX source using common encodings without changing the file."""
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def sha256(path: Path) -> str:
    """Return the SHA-256 digest of a source file."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def strip_tex_comments(text: str) -> str:
    """Remove unescaped TeX comments while keeping escaped percent signs."""
    lines = []
    for line in text.splitlines():
        match = re.search(r"(?<!\\)%", line)
        lines.append(line[: match.start()] if match else line)
    return "\n".join(lines)


def extract_headings(text: str) -> list[str]:
    """Extract section-level headings before other TeX markup is removed."""
    pattern = re.compile(
        r"\\(?:chapter|section|subsection)\*?(?:\[[^\]]*\])?\{([^{}]+)\}"
    )
    return [re.sub(r"\\[A-Za-z]+\*?", "", value).strip() for value in pattern.findall(text)]


def extract_tex_prose(text: str) -> tuple[str, list[str]]:
    """Remove TeX mechanics and retain prose suitable for style statistics."""
    text = strip_tex_comments(text)
    headings = extract_headings(text)
    if r"\begin{document}" in text:
        text = text.split(r"\begin{document}", 1)[1]
    text = re.split(r"\\begin\{thebibliography\}", text, maxsplit=1)[0]

    # Remove blocks that mostly contain equations, graphics, or code.
    envs = (
        "equation",
        "equation*",
        "align",
        "align*",
        "gather",
        "gather*",
        "multline",
        "multline*",
        "tikzpicture",
        "verbatim",
        "lstlisting",
    )
    for env in envs:
        text = re.sub(
            rf"\\begin\{{{re.escape(env)}\}}.*?\\end\{{{re.escape(env)}\}}",
            " ",
            text,
            flags=re.DOTALL,
        )

    text = re.sub(r"\\\[.*?\\\]", " ", text, flags=re.DOTALL)
    text = re.sub(r"\\\(.*?\\\)", " ", text, flags=re.DOTALL)
    text = re.sub(r"\$\$.*?\$\$", " ", text, flags=re.DOTALL)
    text = re.sub(r"(?<!\\)\$.*?(?<!\\)\$", " ", text, flags=re.DOTALL)

    # Keep visible arguments of common prose-formatting commands.
    prose_cmd = re.compile(
        r"\\(?:emph|textit|textbf|textrm|textnormal|underline|paragraph|"
        r"subparagraph|chapter|section|subsection|subsubsection)\*?"
        r"(?:\[[^\]]*\])?\{([^{}]*)\}"
    )
    for _ in range(4):
        updated = prose_cmd.sub(r" \1 ", text)
        if updated == text:
            break
        text = updated

    text = re.sub(
        r"\\(?:cite|citep|citet|ref|eqref|autoref|cref|Cref|label|"
        r"includegraphics|input|include|bibliography|bibliographystyle)"
        r"\*?(?:\[[^\]]*\])?\{[^{}]*\}",
        " ",
        text,
    )
    text = re.sub(r"\\begin\{[^{}]+\}|\\end\{[^{}]+\}", " ", text)
    text = re.sub(r"\\[A-Za-z@]+\*?(?:\[[^\]]*\])?", " ", text)
    text = text.replace("{", " ").replace("}", " ")
    text = text.replace("~", " ").replace(r"\%", "%").replace(r"\&", "&")
    text = re.sub(r"\s+", " ", text)
    return text.strip(), headings


def clean_pdf_text(text: str) -> str:
    """Remove common publisher furniture and normalize extracted PDF prose."""
    kept = []
    noise = re.compile(
        r"(?i)(accepted for publication|citation information: doi|"
        r"authorized licensed use|downloaded on:|copyright ©|"
        r"generic colorized journal|vol\. xx|doi: xxx)"
    )
    for line in text.splitlines():
        line = line.strip()
        if not line or noise.search(line) or re.fullmatch(r"\d+", line):
            continue
        kept.append(line)
    text = " ".join(kept)
    text = re.sub(r"(\w)-\s+(\w)", r"\1\2", text)
    text = re.sub(r"\s+", " ", text)
    ref_match = re.search(r"(?i)\s(?:references|bibliography)\s+(?:\[?1[\].]|1\.)", text)
    if ref_match:
        text = text[: ref_match.start()]
    return text.strip()


def extract_pdf(path: Path) -> tuple[str, tuple[int, int]]:
    """Extract a complete paper or the configured chapter from a proceedings PDF."""
    tool = shutil.which("pdftotext")
    if not tool:
        raise RuntimeError("pdftotext is required for published-PDF analysis")
    page_args: list[str] = []
    span = (1, 0)
    if path.name.casefold() == BOOK_NAME.casefold():
        span = BOOK_PAGES
        page_args = ["-f", str(span[0]), "-l", str(span[1])]
    command = [tool, *page_args, "-raw", str(path), "-"]
    result = subprocess.run(command, capture_output=True, check=False)
    if result.returncode:
        error = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"pdftotext failed for {path}: {error}")
    raw = result.stdout.decode("utf-8", errors="replace")
    if span[1] == 0:
        pages = raw.split("\f")
        span = (1, max(1, len([page for page in pages if page.strip()])))
    return clean_pdf_text(raw), span


def sentence_list(text: str) -> list[str]:
    """Split extracted prose into approximate English sentences."""
    return [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text)
        if len(sentence.split()) >= 4
    ]


def percentile(values: list[int], fraction: float) -> float:
    """Return a stable nearest-rank percentile for a nonempty integer list."""
    if not values:
        return 0.0
    ordered = sorted(values)
    index = round((len(ordered) - 1) * fraction)
    return float(ordered[index])


def classify_tex(path: Path, text: str) -> tuple[int, str | None]:
    """Assign an evidence tier and an optional exclusion reason."""
    path_text = str(path)
    if HIDDEN_ARTIFACT_RE.search(path_text):
        return 0, "hidden_or_wordcount_artifact"
    if NOISE_PATH_RE.search(path_text):
        return 0, "template_guideline_or_placeholder"
    if PLACEHOLDER_TEXT_RE.search(text):
        return 0, "template_guideline_or_placeholder"
    if SECONDARY_PATH_RE.search(path_text) or re.search(
        r"\\documentclass(?:\[[^\]]*\])?\{beamer\}|\\begin\{frame\}", text
    ):
        return 4, None
    if FINAL_PATH_RE.search(path_text):
        return 2, None
    return 3, None


def discover_sources(root: Path, papers: Path) -> tuple[list[Path], list[Path]]:
    """Discover in-scope TeX files and the separately re-included publications."""
    if not root.is_dir():
        raise FileNotFoundError(f"Research root is unavailable: {root}")
    if not papers.is_dir():
        raise FileNotFoundError(f"Published-paper directory is unavailable: {papers}")
    tex = []
    for path in root.rglob("*.tex"):
        rel = path.relative_to(root)
        if rel.parts and rel.parts[0].casefold() in EXCLUDED_TOP_LEVEL:
            continue
        tex.append(path)
    pdfs = sorted(papers.rglob("*.pdf"), key=lambda value: str(value).casefold())
    return sorted(tex, key=lambda value: str(value).casefold()), pdfs


def source_fingerprint(paths: list[Path]) -> str:
    """Build a content-and-path fingerprint used to confirm read-only scans."""
    digest = hashlib.sha256()
    for path in sorted(paths, key=lambda value: str(value).casefold()):
        digest.update(str(path).encode("utf-8"))
        digest.update(sha256(path).encode("ascii"))
    return digest.hexdigest()


def build_items(tex_paths: list[Path], pdf_paths: list[Path]) -> tuple[list[dict[str, Any]], Counter]:
    """Extract unique usable documents and count exclusion reasons."""
    exclusions: Counter = Counter()
    groups: dict[str, list[Path]] = {}
    for path in tex_paths:
        groups.setdefault(sha256(path), []).append(path)

    items: list[dict[str, Any]] = []
    for digest, paths in groups.items():
        if len(paths) > 1:
            exclusions["exact_duplicate_entries"] += len(paths) - 1
        candidates = []
        for path in paths:
            raw = read_text(path)
            tier, reason = classify_tex(path, raw)
            if reason:
                exclusions[reason] += 1
                continue
            candidates.append((tier, path.stat().st_mtime_ns, path, raw))
        if not candidates:
            continue
        tier, _, path, raw = min(candidates, key=lambda entry: (entry[0], -entry[1]))
        prose, headings = extract_tex_prose(raw)
        if len(prose.split()) < 60:
            exclusions["insufficient_prose"] += 1
            continue
        items.append(
            {
                "kind": "tex",
                "path": str(path),
                "hash": digest,
                "tier": tier,
                "words": len(prose.split()),
                "text": prose,
                "headings": headings,
                "pages": None,
            }
        )

    for path in pdf_paths:
        prose, pages = extract_pdf(path)
        if len(prose.split()) < 60:
            exclusions["pdf_insufficient_prose"] += 1
            continue
        items.append(
            {
                "kind": "pdf",
                "path": str(path),
                "hash": sha256(path),
                "tier": 1,
                "words": len(prose.split()),
                "text": prose,
                "headings": [],
                "pages": pages,
            }
        )
    return items, exclusions


def phrase_counts(text: str, phrases: tuple[str, ...]) -> dict[str, int]:
    """Count complete phrase occurrences without matching inside words."""
    lowered = text.casefold()
    return {
        phrase: len(re.findall(rf"(?<!\w){re.escape(phrase)}(?!\w)", lowered))
        for phrase in phrases
    }


def prose_metrics(text: str) -> dict[str, Any]:
    """Measure sentence shape and recurrent discourse signals for one text group."""
    sentences = sentence_list(text)
    lengths = [len(sentence.split()) for sentence in sentences]
    markers = [
        sum(
            len(re.findall(rf"\b{re.escape(marker)}\b", sentence, flags=re.IGNORECASE))
            for marker in CLAUSE_MARKERS
        )
        for sentence in sentences
    ]
    transitions = phrase_counts(text, TRANSITIONS)
    definitions = phrase_counts(text, DEFINITION_SIGNALS)
    return {
        "words": len(text.split()),
        "sentences": len(sentences),
        "sentence_words": {
            "median": statistics.median(lengths) if lengths else 0,
            "p75": percentile(lengths, 0.75),
            "p90": percentile(lengths, 0.90),
        },
        "clause_markers": {
            "mean_per_sentence": round(statistics.mean(markers), 3) if markers else 0,
            "sentences_over_three": sum(value > 3 for value in markers),
        },
        "first_person": phrase_counts(text, ("we", "our", "this paper")),
        "transitions": dict(
            sorted(transitions.items(), key=lambda entry: (-entry[1], entry[0]))
        ),
        "definition_signals": dict(
            sorted(definitions.items(), key=lambda entry: (-entry[1], entry[0]))
        ),
        "example_signals": phrase_counts(text, EXAMPLE_SIGNALS),
    }


def source_label(item: dict[str, Any]) -> str:
    """Format a compact source citation for the evidence report."""
    if item["kind"] == "pdf":
        start, end = item["pages"]
        page_text = f"p. {start}" if start == end else f"pp. {start}-{end}"
        return f"{item['path']} ({page_text})"
    return item["path"]


def find_examples(
    items: list[dict[str, Any]], phrases: tuple[str, ...], limit: int
) -> list[dict[str, str]]:
    """Find short source-linked examples that contain selected style signals."""
    examples = []
    for item in sorted(items, key=lambda entry: (entry["tier"], -entry["words"])):
        sentences = sentence_list(item["text"])
        for sentence in sentences:
            lowered = sentence.casefold()
            if any(phrase in lowered for phrase in phrases):
                excerpt = sentence if len(sentence) <= 260 else sentence[:257].rstrip() + "..."
                examples.append({"excerpt": excerpt, "source": source_label(item)})
                break
        if len(examples) >= limit:
            break
    return examples


def summarize(
    root: Path,
    papers: Path,
    tex_paths: list[Path],
    pdf_paths: list[Path],
    items: list[dict[str, Any]],
    exclusions: Counter,
    fingerprint: str,
    sample_limit: int,
) -> dict[str, Any]:
    """Aggregate corpus metrics and evidence into a serializable report."""
    all_text = " ".join(item["text"] for item in items)
    published = [item for item in items if item["tier"] == 1]
    published_text = " ".join(item["text"] for item in published)
    banned = phrase_counts(published_text, BANNED_CANDIDATES)
    hard_banned = [phrase for phrase, count in banned.items() if count == 0]

    tier_counts = Counter(item["tier"] for item in items)
    kind_counts = Counter(item["kind"] for item in items)
    pdf_spans = [
        {"path": item["path"], "pages": list(item["pages"])}
        for item in items
        if item["kind"] == "pdf"
    ]

    return {
        "roots": {"research": str(root), "published": str(papers)},
        "inventory": {
            "tex_candidates": len(tex_paths),
            "unique_tex_content": len({sha256(path) for path in tex_paths}),
            "pdf_candidates": len(pdf_paths),
            "source_fingerprint": fingerprint,
            "usable_documents": len(items),
            "usable_by_kind": dict(sorted(kind_counts.items())),
            "usable_by_tier": {str(key): tier_counts[key] for key in sorted(tier_counts)},
            "exclusions": dict(sorted(exclusions.items())),
            "pdf_page_spans": pdf_spans,
        },
        "metrics": {
            "all_usable": prose_metrics(all_text),
            "published_pdfs": prose_metrics(published_text),
            "by_tier": {
                str(tier): prose_metrics(
                    " ".join(item["text"] for item in items if item["tier"] == tier)
                )
                for tier in sorted(tier_counts)
            },
        },
        "banned_word_evidence": {
            "policy": (
                "Hard-ban only domain-neutral candidates absent from all published PDFs; "
                "do not place words with legitimate technical meanings on this list."
            ),
            "published_counts": banned,
            "hard_banned_candidates": hard_banned,
        },
        "examples": {
            "definitions": find_examples(items, DEFINITION_SIGNALS, sample_limit),
            "examples": find_examples(items, EXAMPLE_SIGNALS, sample_limit),
            "linear_transitions": find_examples(
                items, ("first", "then", "to this end", "therefore"), sample_limit
            ),
        },
        "heading_sequences": [
            {
                "source": source_label(item),
                "headings": item["headings"][:12],
            }
            for item in sorted(items, key=lambda entry: (entry["tier"], -entry["words"]))
            if item["headings"]
        ][: max(6, sample_limit * 2)],
    }


def render_markdown(report: dict[str, Any]) -> str:
    """Render the structured evidence report as readable Markdown."""
    inv = report["inventory"]
    metrics = report["metrics"]["all_usable"]
    published = report["metrics"]["published_pdfs"]
    lines = [
        "# Yicheng Writing Corpus Evidence Report",
        "",
        "This report is evidence for a proposed style refresh. It does not update the skill.",
        "",
        "## Inventory",
        "",
        f"- TeX candidates: {inv['tex_candidates']}",
        f"- Unique TeX contents: {inv['unique_tex_content']}",
        f"- Published PDFs: {inv['pdf_candidates']}",
        f"- Usable documents: {inv['usable_documents']}",
        f"- Source fingerprint: `{inv['source_fingerprint']}`",
        f"- Usable by tier: `{json.dumps(inv['usable_by_tier'], sort_keys=True)}`",
        f"- Exclusions: `{json.dumps(inv['exclusions'], sort_keys=True)}`",
        "",
        "### Published PDF page spans",
        "",
    ]
    for item in inv["pdf_page_spans"]:
        start, end = item["pages"]
        lines.append(f"- `{item['path']}`: pages {start}-{end}")

    lines.extend(
        [
            "",
            "## Aggregate prose signals",
            "",
            f"- Words: {metrics['words']}",
            f"- Approximate sentences: {metrics['sentences']}",
            (
                "- Sentence length in words: "
                f"median {metrics['sentence_words']['median']}, "
                f"75th percentile {metrics['sentence_words']['p75']}, "
                f"90th percentile {metrics['sentence_words']['p90']}"
            ),
            (
                "- Clause markers: "
                f"mean {metrics['clause_markers']['mean_per_sentence']} per sentence; "
                f"{metrics['clause_markers']['sentences_over_three']} sentences over three"
            ),
            f"- First-person signals: `{json.dumps(metrics['first_person'], sort_keys=True)}`",
            (
                "- Published-PDF sentence length in words: "
                f"median {published['sentence_words']['median']}, "
                f"75th percentile {published['sentence_words']['p75']}, "
                f"90th percentile {published['sentence_words']['p90']}"
            ),
            (
                "- Published-PDF clause markers: "
                f"mean {published['clause_markers']['mean_per_sentence']} per sentence; "
                f"{published['clause_markers']['sentences_over_three']} sentences over three"
            ),
            "",
            "### Recurrent transitions",
            "",
        ]
    )
    for phrase, count in metrics["transitions"].items():
        lines.append(f"- `{phrase}`: {count}")
    lines.extend(["", "### Definition and example signals", ""])
    for phrase, count in metrics["definition_signals"].items():
        lines.append(f"- Definition `{phrase}`: {count}")
    for phrase, count in metrics["example_signals"].items():
        lines.append(f"- Example `{phrase}`: {count}")

    lines.extend(["", "## Short source-linked examples", ""])
    for group, examples in report["examples"].items():
        lines.append(f"### {group.replace('_', ' ').title()}")
        lines.append("")
        for item in examples:
            lines.append(f"- “{item['excerpt']}”")
            lines.append(f"  Source: `{item['source']}`")
        lines.append("")

    lines.extend(["## Representative heading sequences", ""])
    for item in report["heading_sequences"]:
        lines.append(f"- `{item['source']}`")
        lines.append(f"  - {' -> '.join(item['headings'])}")

    banned = report["banned_word_evidence"]
    lines.extend(
        [
            "",
            "## Banned-word evidence",
            "",
            f"- Policy: {banned['policy']}",
            (
                "- Published-PDF counts: "
                f"`{json.dumps(banned['published_counts'], sort_keys=True)}`"
            ),
            (
                "- Eligible hard-banned candidates: "
                + ", ".join(f"`{word}`" for word in banned["hard_banned_candidates"])
            ),
            "",
        ]
    )
    return "\n".join(lines)


def is_within(path: Path, parent: Path) -> bool:
    """Return whether a resolved path is inside a protected parent path."""
    try:
        common = os.path.commonpath(
            [os.path.normcase(str(path.resolve())), os.path.normcase(str(parent.resolve()))]
        )
    except ValueError:
        return False
    return common == os.path.normcase(str(parent.resolve()))


def write_report(text: str, output: Path | None, root: Path) -> None:
    """Write only to an explicitly safe destination, otherwise use stdout."""
    if output is None:
        print(text)
        return
    skill_root = Path(__file__).resolve().parents[1]
    if is_within(output, root) or is_within(output, skill_root):
        raise ValueError(
            "Refusing to write a report inside the research corpus or skill directory"
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")


def run_self_test() -> None:
    """Exercise discovery, exclusion, extraction, deduplication, and write guards."""
    with tempfile.TemporaryDirectory() as temp_dir:
        base = Path(temp_dir)
        root = base / "research"
        papers = root / "paper reading" / "my paper"
        review = root / "review"
        project = root / "project"
        for folder in (papers, review, project):
            folder.mkdir(parents=True)

        prose = (
            r"\documentclass{article}\begin{document}\section{Introduction} "
            r"We first define a simple model. For example, consider one node. "
            r"Then we use the model to explain the method. "
            + "This sentence provides readable research prose. " * 12
            + r"\begin{equation}x=y\end{equation}\cite{ref}\end{document}"
        )
        (project / "main.tex").write_text(prose, encoding="utf-8")
        (project / "copy.tex").write_text(prose, encoding="utf-8")
        (project / "publisher-template.tex").write_text(prose, encoding="utf-8")
        (review / "excluded.tex").write_text(prose, encoding="utf-8")
        (papers / "excluded-by-main-scan.tex").write_text(prose, encoding="utf-8")

        tex, pdfs = discover_sources(root, papers)
        assert len(tex) == 3, f"expected 3 in-scope TeX candidates, found {len(tex)}"
        assert not pdfs
        items, excluded = build_items(tex, pdfs)
        assert len(items) == 1, f"expected one usable unique document, found {len(items)}"
        assert excluded["exact_duplicate_entries"] == 2
        assert excluded["template_guideline_or_placeholder"] == 1
        assert "x=y" not in items[0]["text"]
        assert "For example" in items[0]["text"]

        guarded = False
        try:
            write_report("test", root / "report.md", root)
        except ValueError:
            guarded = True
        assert guarded, "write guard did not protect the research corpus"

        guarded = False
        try:
            write_report("test", Path(__file__).resolve().parents[1] / "report.md", root)
        except ValueError:
            guarded = True
        assert guarded, "write guard did not protect the skill directory"
    print("Self-test passed.")


def main() -> int:
    """Run the requested scan and render a deterministic evidence report."""
    args = parse_args()
    if args.self_test:
        run_self_test()
        return 0
    if args.sample_limit < 1:
        raise ValueError("--sample-limit must be at least 1")

    tex_paths, pdf_paths = discover_sources(args.root, args.papers)
    fingerprint = source_fingerprint(tex_paths + pdf_paths)
    items, exclusions = build_items(tex_paths, pdf_paths)
    report = summarize(
        args.root,
        args.papers,
        tex_paths,
        pdf_paths,
        items,
        exclusions,
        fingerprint,
        args.sample_limit,
    )
    text = (
        json.dumps(report, indent=2, ensure_ascii=False)
        if args.format == "json"
        else render_markdown(report)
    )
    write_report(text, args.output, args.root)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (FileNotFoundError, RuntimeError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(2)
