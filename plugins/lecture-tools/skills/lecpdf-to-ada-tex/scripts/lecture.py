"""Prepare a single PDF, then build a reviewed, self-contained LaTeX source."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import mkdtemp
import xml.etree.ElementTree as ET

import pymupdf as pdf

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "lecture.tex"
MARK = re.compile(r"^% Source (\d+) \| figures (\d+)[ \t]*$", re.M)
REF = re.compile(r"(\d+) 0 R\b")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        h = sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
        return h.hexdigest()


def prepare(source, parent):
    source = source.resolve(strict=True)
    match = re.search(r"(?i)(?<![a-z])lec(?:ture)?[. _-]*(\d+)\b", source.stem)
    name = "Lecture" + str(int(match[1])) if match else re.sub(r"[^A-Za-z0-9_-]", "_", source.stem)[:64] + "_ada"
    folder = parent / name
    with pdf.open(source) as doc:
        require(doc.is_pdf and not doc.needs_pass and len(doc), "Provide a readable, unlocked PDF.")
        folder.mkdir(parents=True, exist_ok=False)
        pages = folder / "pages"
        pages.mkdir()
        blocks = []
        for i, page in enumerate(doc, 1):
            page.get_pixmap(matrix=pdf.Matrix(1800 / page.rect.width, 1800 / page.rect.width)).save(pages / f"{i:03}.png")
            blocks.append(f"% Source {i} | figures ?\n")
        meta = dict(file=source.name, sha256=digest(source), pages=len(doc))
    (folder / "source_info.json").write_text(json.dumps(meta, indent=2), encoding="utf8")
    starter = TEMPLATE.read_text(encoding="utf8").replace("% CONTENT", "\n".join(blocks))
    (folder / (name + ".tex")).write_text(starter, encoding="utf8")
    print(folder)


def inventory(tex, count):
    uncommented = re.sub(r"(?<!\\)%[^\n]*", "", tex)
    require(not re.search(r"\\(?:input|include|subfile|import|subimport)\b", uncommented),
            "Inline the lecture in the prepared TeX file before building.")
    require(not re.search(r"\\(?:includegraphics|includepdf|pgfimage)\b", uncommented), "Redraw diagrams in TikZ.")
    require(all(key not in tex for key in ("LECTURE TITLE", "LECTURE ID", "COURSE TOPIC")),
            "Replace the title and both running-head fields.")
    body = tex.partition(r"\begin{document}")[2].partition(r"\end{document}")[0]
    markers = list(MARK.finditer(body))
    require([int(m[1]) for m in markers] == list(range(1, count + 1)),
            "Supply one ordered '% Source N | figures K' marker per original page.")
    total = 0
    for i, mark in enumerate(markers):
        end = markers[i+1].start() if i+1 < len(markers) else len(body)
        part = re.sub(r"(?<!\\)%[^\n]*", "", body[mark.end():end])
        visible = re.sub(r"\\(?:newpage|clear(?:double)?page|pagebreak|smallskip|medskip|bigskip|par|noindent|centering)\b(?:\s*\[[0-4]\])?"
                         r"|\\(?:color|vspace|hspace)\*?\{[^{}]*\}", "", part)
        require(visible.strip(" \t\r\n{}"), f"Empty source page {i+1}. Transcribe or identify the blank page explicitly.")
        require(part.count(r"\begin{tikzpicture}") == int(mark[2]), f"Reconcile TikZ count for source page {i+1}.")
        total += int(mark[2])
    return total


def collisions(page, paths, spans):
    dots = [p["rect"] for p in paths if p["fill"] is not None
            and 1 < p["rect"].width < 6 and 1 < p["rect"].height < 6
            and sum(item[0] == "c" for item in p["items"]) >= 4]
    hits = [round(dot.x0, 1) for span in spans for ch in span["chars"]
            for dot in dots if not chr(ch[0]).isspace() and (pdf.Rect(ch[3]) & dot).get_area() > 2]
    # Paint bounds include tall integrals that extend past the font's nominal line box.
    boxes = page.get_bboxlog()
    math, labels = {}, {}
    for s in spans:
        i = s["seqno"]
        box = pdf.Rect(boxes[i][1])
        if "Math" in s["font"] and box.height < 3 * s["size"]:
            math[i] = box
        elif box.height < 1.5 * s["size"] and len(s["chars"]) >= 4:
            if "".join(chr(ch[0]) for ch in s["chars"]).replace(" ", "").isalpha():
                labels[i] = box
    for i in labels.keys() - math.keys():
        for box in math.values():
            overlap = labels[i] & box
            if overlap.width > 3 and overlap.height > 3:
                hits.append(round(overlap.x0, 1))
    return hits


def contrast(paths, spans):
    """Screen opaque template inks against both paper and any pale bodies on the page."""
    review = set()
    paper = (1., 1., 1.)
    backgrounds, text, graphics = {paper}, set(), set()
    pale = 0

    def rgb(c, opacity):
        if opacity != 1 or len(c) not in (1, 3):
            review.add("Check transparency or non-RGB paint manually")
        return c * 3 if len(c) == 1 else c[:3]

    def hexcode(c):
        return "#" + "".join(f"{round(v * 255):02X}" for v in c)

    def luminance(c):
        return sum(w * (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4)
                   for w, v in zip((.2126, .7152, .0722), c))

    for s in spans:
        if s["type"] != 3:
            text.add(rgb(s["color"], s["opacity"]))
    for p in paths:
        if p["color"] is not None:
            graphics.add(rgb(p["color"], p["stroke_opacity"]))
        if p["fill"] is None:
            continue
        fill = rgb(p["fill"], p["fill_opacity"])
        label = hexcode(fill)
        if label in ("#E1EFED", "#FFFFFF"):
            pale += label == "#E1EFED"
            backgrounds.add(fill)
            if p["color"] is None or not p["width"]:
                review.add("Check light fill without an outline")
        else:
            graphics.add(fill)
            if label not in ("#142D43", "#00665F", "#9B3E18"):
                review.add("Check custom fill and any overlaid text")

    def screen(inks, minimum, role):
        ratios = {}
        for fg in sorted(inks):
            for bg in sorted(backgrounds):
                lo, hi = sorted((luminance(fg), luminance(bg)))
                ratio = (hi + .05) / (lo + .05)
                pair = f"{hexcode(fg)} on {hexcode(bg)}"
                # Distinct PDF paints can share an 8-bit label.
                ratios[pair] = min(ratio, ratios.get(pair, ratio))
                if ratio < minimum:
                    review.add(f"{role} {pair} below {minimum}:1")
        return ratios

    return dict(text=screen(text, 4.5, "Text"), graphics=screen(graphics, 3, "Graphic"),
                pale_shapes=pale, review=sorted(review))


def inspect_pdf(path, expected):
    """Check the structure emitted by the supplied LuaLaTeX template, not arbitrary PDF/UA."""
    with pdf.open(path) as doc:
        key = lambda n, k: doc.xref_get_key(n, k)[1]
        refs = lambda n, k: [int(i) for i in REF.findall(key(n, k))]
        cat = doc.pdf_catalog()
        require(doc.metadata["title"].strip() and key(cat, "Lang") not in ("null", "")
                and key(cat, "MarkInfo/Marked") == "true", "Check PDF title, language and tagging.")
        root, = refs(cat, "StructTreeRoot")
        tags = Counter()
        seen = set()
        descriptions = []
        overlaps = []
        colors = []
        tables = Counter()

        def walk(n, table=None):
            if n in seen or key(n, "Type") != "/StructElem":
                return
            seen.add(n)
            role = key(n, "S").lstrip("/")
            mapped = key(root, "RoleMap/" + role)
            if mapped.startswith("/"):
                role = mapped[1:]
            tags[role] += 1
            if role == "Table":
                table = n
                tables[n] = 0
            if role == "TH" and table is not None:
                tables[table] += 1
            if role == "Figure":
                alt = key(n, "Alt").strip()
                require(alt not in ("", "null") and not re.search(
                    r"alternative text missing|^(?:\.{3}|…|todo|tbd|(figure|image|diagram)( \d+)?)$|\.(png|jpe?g|pdf)$", alt, re.I),
                    f"Figure {n} needs a descriptive TikZ alt. Use " r"\begin{tikzpicture}[alt={...}].")
                descriptions.append(alt)
            if role == "Formula":
                valid = False
                tex = ""
                for attachment in refs(n, "AF"):
                    suffix = Path(key(attachment, "F")).suffix.lower()
                    if suffix == ".tex":
                        stream, = refs(attachment, "EF/F")
                        tex = doc.xref_stream(stream).decode("utf8", errors="replace")
                    if suffix == ".xml" and not valid:
                        stream, = refs(attachment, "EF/F")
                        tree = ET.fromstring(doc.xref_stream(stream))
                        ns = "{http://www.w3.org/1998/Math/MathML}"
                        valid = tree.tag == ns+"math" and len(tree) and tree.find(".//"+ns+"merror") is None
                require(valid, f"Formula {n} needs attached MathML. Check unicode-math and rerun.")
                # Only check explicit accents in attached formulas. Macros still need inspection.
                bare = re.search(r"\\(?:under|over)line\b\s*(?:\{(?:[^{}]|\{[^{}]*\})*\}|\\[a-zA-Z]+|[a-zA-Z0-9])\s*[_^']", tex)
                if bare:
                    bases = {e[0] for e in tree.iter() if len(e) and e.tag in (ns+"msub", ns+"msup", ns+"msubsup")}
                    for e in tree.iter():
                        if len(e) == 2 and e.tag in (ns+"munder", ns+"mover") and e[1].text in ("_", "‾"):
                            require(e in bases, f"Formula {n}: LuaMML may have dropped scripts near {bare[0]}. "
                                    r"Group the base, e.g. {\underline{q}}_k', then check the attached MathML.")
            for child in refs(n, "K"):
                walk(child, table)

        for child in refs(root, "K"):
            walk(child)
        require(tags["H1"], "Use a real top-level section heading.")
        require(len(descriptions) == expected, "TikZ count differs from reachable Figure tags. "
                r"Describe each diagram with \begin{tikzpicture}[alt={...}].")
        require(all(tables.values()), r"Declare header rows locally, e.g. \tagpdfsetup{table/header-rows={1}}.")
        for i, page in enumerate(doc, 1):
            require(not page.get_image_info(), f"Raster image on output page {i}. Use native TikZ.")
            paths, spans = page.get_drawings(), page.get_texttrace()
            colors.append(dict(page=i, **contrast(paths, spans)))
            hits = collisions(page, paths, spans)
            if hits:
                overlaps.append(dict(page=i, x_pt=sorted(set(hits))))
        return dict(pages=len(doc), headings=tags["H1"], formulas_with_mathml=tags["Formula"],
                    figure_alt=descriptions, tables=len(tables), possible_overlaps=overlaps, color_pages=colors)


def build(source, folder):
    folder = folder.resolve(strict=True)
    meta = json.loads((folder / "source_info.json").read_text(encoding="utf8"))
    original = digest(source)
    require(meta["sha256"] == original, "Source changed or wrong workspace.")
    with pdf.open(source) as doc:
        count = len(doc)
    tex = folder / (folder.name + ".tex")
    content = tex.read_text(encoding="utf8")
    expected = inventory(content, count)
    dest = Path(mkdtemp(prefix="proof-", dir=folder))
    print(dest, flush=True)
    (dest / tex.name).write_text(content, encoding="utf8")
    engine = shutil.which("lualatex")
    require(engine, "LuaLaTeX not on PATH.")
    args = [engine, "--no-shell-escape", "--halt-on-error", "--interaction=nonstopmode"]
    if b"MiKTeX" in subprocess.check_output([engine, "--version"], timeout=30):
        args.append("--disable-installer")
        if os.environ.get("LECTURE_TEXMF"):
            args.append("--include-directory=" + str(Path(os.environ["LECTURE_TEXMF"]).resolve(strict=True)))
    rerun = re.compile(r"Rerun to get cross-references right|WARNING: mathml missing|"
                       r"Rerun to get outlines right|Label\(s\) may have changed|undefined references")
    for step in range(1, 5):
        log = dest / f"pass-{step}.log"
        with log.open("wb") as stream:
            proc = subprocess.run([*args, tex.name], cwd=dest, stdout=stream, stderr=subprocess.STDOUT, timeout=180)
        if proc.returncode:
            if b"text-unit para hooks differ" in log.read_bytes() and r"\paragraph" in content:
                raise ValueError(r"Check for \paragraph before display math. Use \subsection instead. " f"See {log}")
            raise ValueError(f"Build failed. See {log}")
        logtext = (dest / (tex.stem + ".log")).read_text(encoding="utf8", errors="replace")
        if step >= 2 and not rerun.search(logtext):
            break
    else:
        raise ValueError("References or MathML did not settle after four passes. Inspect the final log.")
    problem = re.search(r"Overfull \\[hv]box|Missing character:|undefined references|Reference .* undefined|"
                        r"Token not allowed in a PDF string", logtext)
    require(not problem, f"Inspect final log at {problem[0] if problem else ''}.")
    result = dest / (tex.stem + ".pdf")
    report = inspect_pdf(result, expected)
    require(digest(source) == original, "Original changed during build.")
    with pdf.open(result) as doc:
        for i, page in enumerate(doc, 1):
            page.get_pixmap(dpi=144).save(dest / f"proof-{i:03}.png")
            page.get_pixmap(dpi=144, colorspace=pdf.csGRAY).save(dest / f"gray-{i:03}.png")
    report.update(original=original, source_pages=count, pdf=digest(result), tex=digest(dest / tex.name),
                  visual_review="pending", commands=[*args, tex.name], passes=step)
    (dest / "checks.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    if report["possible_overlaps"]:
        print("REVIEW potential dot or math overlaps with labels", report["possible_overlaps"])
    for item in report["color_pages"]:
        if item["review"]:
            print("REVIEW contrast on page", item["page"], item["review"])
    print("Structural checks passed. Inspect all rendered pages before delivery.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "build"])
    parser.add_argument("source", type=Path)
    parser.add_argument("directory", type=Path, help="parent for prepare, prepared folder for build")
    options = parser.parse_args()
    try:
        (prepare if options.action == "prepare" else build)(options.source, options.directory)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, ET.ParseError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
