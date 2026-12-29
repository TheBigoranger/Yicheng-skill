"""Check the toolchain, prepare a PDF, then build self-contained lecture notes."""
import argparse
from collections import Counter
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import mkdtemp, TemporaryDirectory
import xml.etree.ElementTree as ET

try:
    import pymupdf as pdf
except (ImportError, OSError) as exc:
    pdf = None
    PDF_ERROR = str(exc)

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "lecture.tex"
PROOF_DPI = 144
MATHML_ARITY = {"mfrac": 2, "mroot": 2, "msub": 2, "msup": 2, "munder": 2, "mover": 2,
                "msubsup": 3, "munderover": 3}
MARK = re.compile(r"^% Source (\d+) \| figures (\d+)[ \t]*$", re.M)
REF = re.compile(r"(\d+) 0 R\b")
LITERAL_OR_COMMENT = re.compile(
    r"\\verb\*?([^a-zA-Z\s*])[^\n]*?\1|"
    r"\\begin\{(verbatim\*?|Verbatim|lstlisting)\}.*?\\end\{\2\}|"
    r"(?<!\\)(?P<slashes>(?:\\\\)*)%[^\n]*", re.S)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def dependencies(engine=False):
    problems = []
    if sys.version_info < (3, 10):
        problems.append("Use Python 3.10 or newer.")
    if pdf is None:
        problems.append(f"PyMuPDF unavailable in {sys.executable} ({PDF_ERROR}). "
                        "In a project environment using this Python, run "
                        "python -m pip install --upgrade --only-binary=:all: PyMuPDF. "
                        "The unrelated fitz package will not work.")
    if engine and not shutil.which("lualatex"):
        problems.append("LuaLaTeX not on PATH. Use an up-to-date TeX Live, MacTeX or MiKTeX "
                        "with LuaLaTeX, then reopen the shell.")
    require(not problems, "\n".join(problems))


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
    if name.startswith("-"):
        name = "notes_" + name
    folder = parent / name
    original = digest(source)
    with pdf.open(source) as doc:
        require(doc.is_pdf and not doc.needs_pass and len(doc), "Provide a readable, unlocked PDF.")
        try:
            folder.mkdir(parents=True, exist_ok=False)
        except FileExistsError as exc:
            raise ValueError(f"{folder} already exists, possibly from an incomplete run. "
                             "Retry with a new parent folder. Nothing was overwritten.") from exc
        pages = folder / "pages"
        pages.mkdir()
        blocks, clipped, comments, links, overviews = [], [], [], [], []
        for i, page in enumerate(doc, 1):
            scale = min(1800 / page.rect.width, 3600 / page.rect.height)
            if scale * 72 < PROOF_DPI:
                overviews.append(i)
            page.get_pixmap(matrix=pdf.Matrix(scale, scale)).save(pages / f"{i:03}.png")
            if clipped_scan(page):
                clipped.append(i)
            if any(a.info.get("content", "").strip() for a in page.annots()):
                comments.append(i)
            if page.get_links():
                links.append(i)
            blocks.append(f"% Source {i} | figures ?\n")
        require(original == digest(source), "Source changed during preparation. Start over.")
        meta = dict(file=source.name, sha256=original, pages=len(doc), clipped_scans=clipped,
                    comment_pages=comments, link_pages=links, overview_pages=overviews)
    (folder / "source_info.json").write_text(json.dumps(meta, indent=2), encoding="utf8")
    starter = TEMPLATE.read_text(encoding="utf8").replace("% CONTENT", "\n".join(blocks))
    (folder / (name + ".tex")).write_text(starter, encoding="utf8")
    if clipped:
        print("REVIEW visible scan edges on pages", clipped, file=sys.stderr)
    if comments:
        print("REVIEW possible annotation text on pages", comments, file=sys.stderr)
    if links:
        print("REVIEW link targets on pages", links, file=sys.stderr)
    if overviews:
        print(f"REVIEW source previews below {PROOF_DPI} dpi. Inspect enlarged regions on pages", overviews, file=sys.stderr)
    print(folder)
    return folder


def clipped_scan(page):
    """Flag possible cuts on single-image pages without exporting extra pixels."""
    images = page.get_images()
    if len(images) != 1 or images[0][1] or page.annot_xrefs():
        return None
    paints = page.get_bboxlog()
    if len(paints) != 1 or paints[0][0] != "fill-image":
        return None
    xref = images[0][0]
    if not xref or any(page.parent.xref_get_key(xref, k)[0] != "null" for k in ("Mask", "SMask", "OC")):
        return None
    box = pdf.Rect(paints[0][1])
    visible = page.rect * page.derotation_matrix
    for path in page.get_drawings(extended=True):
        if path["type"] == "clip":
            visible &= path["scissor"]
    if visible.intersects(box) and not (visible + (-1, -1, 1, 1)).contains(box):
        # The resource list can contain an unused image while an inline image is painted.
        w, h = images[0][2:4]
        # A 40 MP RGB buffer alone takes 120 MB before conversion or encoding.
        if not 0 < w * h <= 40_000_000:
            return None
        actual = page.get_image_info()
        if len(actual) != 1 or (actual[0]["width"], actual[0]["height"]) != (w, h):
            return None
        if pdf.Rect(actual[0]["bbox"]) == box and page.get_image_info(xrefs=True)[0]["xref"] == xref:
            return xref


def check_source(source, folder):
    meta = json.loads((folder / "source_info.json").read_text(encoding="utf8"))
    require(meta["sha256"] == digest(source), "Source changed or wrong workspace.")
    return meta


def scan(source, folder, page):
    meta = check_source(source, folder)
    require(page in meta.get("clipped_scans", []), "No eligible clipped scan on that page.")
    with pdf.open(source) as doc:
        require(1 <= page <= len(doc), "Source page out of range.")
        xref = clipped_scan(doc[page-1])
        require(xref, "No eligible clipped scan.")
        pix = pdf.Pixmap(doc, xref)
        if pix.colorspace and pix.colorspace.n > 3:
            pix = pdf.Pixmap(pdf.csRGB, pix)
        raw = pix.tobytes("png")
    require(meta["sha256"] == digest(source), "Source changed during scan.")
    path = folder / f"scan-{page:03}.png"
    with path.open("xb") as stream:
        stream.write(raw)
    print(path)


def ungrouped_script(picture):
    # A node can end in the middle of a path. Follow braces to the next line or path end.
    for mark in re.finditer(r"\\text(?:sub|super)script\s*(?=\{)", picture):
        depth = 0
        for token in re.finditer(r"\\.|[{}\];]", picture[mark.end():]):
            if token[0] == "{":
                depth += 1
            elif token[0] == "}":
                depth -= 1
                if depth < -1:
                    break
            elif token[0] == "]" and depth == -1:  # An option such as alt={...}.
                break
            elif token[0] == r"\\" and depth <= 0:
                if depth == 0:
                    return True
                break
            elif token[0] == ";" and depth == -1:
                return True
    return False


def inventory(tex, count):
    # Match in source order so a commented-out verbatim block cannot hide active TeX.
    def mask(token):
        if token["slashes"] is None:
            return "literal"
        return token[0] if MARK.fullmatch(token[0]) else token["slashes"]

    tex = LITERAL_OR_COMMENT.sub(mask, tex)
    require(not re.search(r"\\(?:input|include|subfile|import|subimport)\b", tex),
            "Inline the lecture in the prepared TeX file before building.")
    require(not re.search(r"\\(?:includegraphics|includepdf|pgfimage)\b", tex), "Redraw diagrams in TikZ.")
    preamble = tex.partition(r"\begin{document}")[0]
    require(not re.search(r"(?:\bPath\s*=\s*\{?|\\(?:set(?:main|sans|mono)font|fontspec)\s*\{)"
                          r"\s*(?:[A-Za-z]:[/\\]|/|\\\\)", preamble),
            "Replace absolute font paths with a portable font name or relative folder. Document how to obtain the font.")
    require(all(key not in tex for key in ("LECTURE TITLE", "LECTURE ID", "COURSE TOPIC")),
            "Replace the title and both running-head fields.")
    body = tex.partition(r"\begin{document}")[2].partition(r"\end{document}")[0]
    markers = list(MARK.finditer(body))
    require([int(m[1]) for m in markers] == list(range(1, count + 1)),
            "Supply one ordered '% Source N | figures K' marker per original page.")
    total = 0
    for i, mark in enumerate(markers):
        end = markers[i+1].start() if i+1 < len(markers) else len(body)
        part = body[mark.end():end]
        visible = re.sub(r"\\(?:newpage|clear(?:double)?page|pagebreak|smallskip|medskip|bigskip|par|noindent|centering)\b(?:\s*\[[0-4]\])?"
                         r"|\\(?:color|vspace|hspace)\*?\{[^{}]*\}", "", part)
        require(visible.strip(" \t\r\n{}"), f"Empty source page {i+1}. Transcribe or identify the blank page explicitly.")
        require(part.count(r"\begin{tikzpicture}") == int(mark[2]), f"Reconcile TikZ count for source page {i+1}.")
        for picture in re.findall(r"\\begin\{tikzpicture\}(.*?)\\end\{tikzpicture\}", part, re.S):
            require(not ungrouped_script(picture),
                    f"Source {i+1}: ungrouped text scripts can break TikZ labels across TeX versions. "
                    r"Group each affected line, e.g. {{A\textsubscript{1}}} or {{A\textsubscript{1}}\\B}.")
        total += int(mark[2])
    return total, MARK.sub("", body)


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
    """Estimate text backgrounds from paint order. Review complex shapes visually."""
    review = set()
    paper = (1., 1., 1.)
    backgrounds, text, graphics, fills = {paper}, set(), set(), []
    layered = set()
    rules = []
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

    for p in paths:
        inks = set()
        if p["color"] is not None:
            inks.add(rgb(p["color"], p["stroke_opacity"]))
        if p["fill"] is not None:
            fill = rgb(p["fill"], p["fill_opacity"])
            label = hexcode(fill)
            if label in ("#E1EFED", "#FFFFFF"):
                pale += label == "#E1EFED"
                backgrounds.add(fill)
                if p["color"] is None or not p["width"]:
                    review.add("Check light fill without an outline")
            else:
                inks.add(fill)
                if label not in ("#142D43", "#00665F", "#9B3E18"):
                    review.add("Check custom fill and any overlaid text")
        graphics.update(inks)
        # Stroke bounds need thickness even for a perfectly horizontal or vertical line.
        half = (p["width"] or 0) / 2
        box = p["rect"] + (-half, -half, half, half)
        if p["color"] is not None and p["rect"].height == 0 and len(p["items"]) == 1:
            rules.append(p["rect"])
        for _, rect, bg in reversed(fills):
            if bg not in backgrounds and rect.intersects(box):
                layered.update((fg, bg) for fg in inks if fg != bg or rect.contains(box))
            if rect.contains(box):
                break
        if p["fill"] is not None:
            fills.append((p["seqno"], p["rect"], fill))
        # Four points is about the x-height of small template text. A broad line can be a background.
        if p["color"] is not None and half >= 2:
            review.add("Check possible text or graphics over broad strokes")
            if p["rect"].is_empty and len(p["items"]) == 1:
                fills.append((p["seqno"], box, rgb(p["color"], p["stroke_opacity"])))

    for s in spans:
        if s["type"] == 3:
            continue
        ink = rgb(s["color"], s["opacity"])
        # Look through the middle third of each glyph box, away from underlines.
        # Spans can contain several baselines, especially in fractions.
        for rule in rules:
            if not s["bbox"][1] < rule.y0 < s["bbox"][3]:
                continue
            if any(rule.x0 < (x0+x1)/2 < rule.x1 and y0+(y1-y0)/3 < rule.y0 < y1-(y1-y0)/3
                   for ch, _, _, (x0, y0, x1, y1) in s["chars"] if not chr(ch).isspace()):
                review.add("Check a horizontal line crossing text. Label deletions in words.")
                break
        nearby = [(rect, fill) for i, rect, fill in reversed(fills)
                  if i < s["seqno"] and rect.intersects(s["bbox"])]
        if not nearby:
            text.add((ink, paper))
            continue
        for code, _, _, box in s["chars"]:
            if not chr(code).isspace():
                center = ((box[0]+box[2])/2, (box[1]+box[3])/2)
                text.add((ink, next((fill for rect, fill in nearby if rect.contains(center)), paper)))

    def screen(pairs, minimum, role):
        ratios = {}
        for fg, bg in sorted(pairs):
            lo, hi = sorted((luminance(fg), luminance(bg)))
            ratio = (hi + .05) / (lo + .05)
            pair = f"{hexcode(fg)} on {hexcode(bg)}"
            # Distinct PDF paints can share an 8-bit label.
            ratios[pair] = min(ratio, ratios.get(pair, ratio))
            if ratio < minimum:
                review.add(f"{role} {pair} below {minimum}:1")
        return ratios

    strokes = {(fg, bg) for fg in graphics for bg in backgrounds}
    return dict(text=screen(text, 4.5, "Text"), graphics=screen(strokes | layered, 3, "Graphic"),
                pale_shapes=pale, review=sorted(review))


def unmarked_text(path):
    """Read text outside marked runs in a disposable in-memory view of the output."""
    pages = {}
    with pdf.open(path) as doc:
        for i, page in enumerate(doc, 1):
            # shortcut: flat tagpdf runs, inspect other stream layouts manually.
            streams = page.get_contents()
            if len(streams) != 1:
                pages[i] = ["Check multiple content streams manually."]
                continue
            rest = re.sub(rb"/[^\s<>]+\s*<<[^<>]*?/MCID\s+\d+\s*>>\s*BDC\b.*?\bEMC\b",
                          b"\n", page.read_contents(), flags=re.S)
            doc.update_stream(streams[0], rest)
            lines = [s.strip() for s in page.get_text(clip=pdf.INFINITE_RECT()).splitlines() if s.strip()]
            if lines:
                pages[i] = lines
    return pages


def inspect_pdf(path, expected, *, formulas=None):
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
        empty_slots = []
        delimiter_bases = []
        overlaps = []
        colors = []
        tables = {}
        marked = {}

        def header_scope(n):
            scopes = [key(n, "A/Scope")]
            scopes.extend(key(a, "Scope") for a in refs(n, "A"))
            for cls in re.findall(r"/([^\s/\[\]]+)", key(n, "C")):
                scopes.append(key(root, "ClassMap/" + cls + "/Scope"))
            valid = {s[1:] for s in scopes if s in ("/Row", "/Column", "/Both")}
            require(len(valid) == 1, f"Table header {n} needs an unambiguous Row, Column or Both scope.")
            return valid.pop()

        def walk(n, parent, table=None, row=None):
            if key(n, "Type") != "/StructElem":
                return
            require(n not in seen and refs(n, "P") == [parent], f"Check structure parent or duplicate child at {n}.")
            seen.add(n)
            role = key(n, "S").lstrip("/")
            mapped = key(root, "RoleMap/" + role)
            if mapped.startswith("/"):
                role = mapped[1:]
            tags[role] += 1
            if role == "Table":
                table = n
                tables[n] = []
            if role in ("TR", "TH", "TD"):
                require(table is not None, f"Found {role} outside a Table.")
                if role == "TR":
                    tables[table].append([])
                else:
                    require(row is not None,
                            f"Table cell {n} needs a matching parent row.")
                    tables[table][-1].append(header_scope(n) if role == "TH" else "")
            if role == "Figure":
                alt = key(n, "Alt").strip()
                require(alt not in ("", "null") and not re.search(
                    r"alternative text missing|^(?:\.{3}|…|todo|tbd|(figure|image|diagram)( \d+)?)$|\.(png|jpe?g|pdf)$", alt, re.I),
                    f"Figure {n} needs a descriptive TikZ alt. Use " r"\begin{tikzpicture}[alt={...}].")
                descriptions.append(alt)
            if role != "Formula" and key(n, "AF") != "null":
                require(not any(key(a, "F").lower().endswith(".xml") for a in refs(n, "AF")),
                        f"Check Formula tagging for XML attached to {role} {n}.")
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
                        xml = doc.xref_stream(stream)
                        tree = ET.fromstring(xml)
                        ns = "{http://www.w3.org/1998/Math/MathML}"
                        valid = (tree.tag == ns+"math" and tree.find(".//"+ns+"merror") is None and
                                 any(e.tag in {ns+t for t in ("mi", "mn", "mo", "mtext", "ms")}
                                     and (e.text or "").strip() for e in tree.iter()))
                require(valid, f"Formula {n} needs attached MathML. Check unicode-math and rerun.")
                require(not any("\ufffd" in s for s in tree.itertext()),
                        f"Formula {n}: replacement character in MathML. Check {tex[:140]}. "
                        r"Move frames outside math, e.g. \fbox{\(\displaystyle x=y\)}, and verify the rebuilt expression.")
                empty = False
                for element in tree.iter():
                    kind = element.tag.removeprefix(ns)
                    if kind == "mo":
                        require((element.text or "").strip(), f"Formula {n}: empty operator. Check {tex[:140]}.")
                    if kind == "mfrac":
                        require(all("".join(e.itertext()).strip() for e in element),
                                f"Formula {n}: empty fraction operand. Label intentional blanks. Check {tex[:140]}.")
                    if kind in MATHML_ARITY and len(element) != MATHML_ARITY[kind]:
                        hint = (r" A \not overlay can lose the negation. Use a dedicated symbol or explicit negation."
                                if re.search(r"\\not\b", tex) else "")
                        raise ValueError(f"Formula {n}: MathML {kind} needs {MATHML_ARITY[kind]} children, "
                                         f"found {len(element)}. Check {tex[:140]}.{hint}")
                    # Empty bases can be intentional prescripts, as in isotope notation.
                    if kind == "msqrt":
                        empty |= not "".join(element.itertext()).strip()
                    elif kind in MATHML_ARITY and kind != "mfrac":
                        slots = element[1:] if kind in ("msub", "msup", "msubsup") else element
                        empty |= any(not "".join(e.itertext()).strip() for e in slots)
                        if (kind in ("msub", "msup", "msubsup") and element[0].tag == ns+"mo"
                                and (element[0].text or "").strip() in {")", "]", "}", "⟩", "⌋", "⌉"}):
                            if not delimiter_bases or delimiter_bases[-1] != n:
                                delimiter_bases.append(n)
                if empty:
                    empty_slots.append(n)
                if formulas is not None:
                    formulas.append(dict(id=n, tex=tex, mathml=xml.decode("utf8")))
                # Only check explicit accents in attached formulas. Macros still need inspection.
                bare = re.search(r"\\(?:under|over)line\b\s*(?:\{(?:[^{}]|\{[^{}]*\})*\}|\\[a-zA-Z]+|[a-zA-Z0-9])\s*[_^']", tex)
                if bare:
                    bases = {e[0] for e in tree.iter() if len(e) and e.tag in (ns+"msub", ns+"msup", ns+"msubsup")}
                    for e in tree.iter():
                        if len(e) == 2 and e.tag in (ns+"munder", ns+"mover") and e[1].text in ("_", "‾"):
                            require(e in bases, f"Formula {n}: LuaMML may have dropped scripts near {bare[0]}. "
                                    r"Group the base, e.g. {\underline{q}}_k', then check the attached MathML.")
            # tagpdf puts inline marked-content references beside child objects.
            before = len(marked)
            kids = key(n, "K")
            for page, mcid in re.findall(r"/Pg\s+(\d+) 0 R\s*/MCID\s+(\d+)", kids):
                token = int(page), int(mcid)
                require(token not in marked, f"Duplicate marked content {token} at {role} {n}.")
                marked[token] = n
            for child in REF.findall(kids):
                walk(int(child), n, table, n if role == "TR" else None)
            if role in ("Formula", "Figure", "H1", "H2", "H3"):
                require(len(marked) > before, f"{role} {n} has no marked content. Check the tagged PDF.")

        for child in refs(root, "K"):
            walk(child, root)
        for n in range(1, doc.xref_length()):
            if n not in seen and key(n, "Type") == "/StructElem":
                require(key(n, "S") not in ("/Formula", "/Figure", "/Table", "/TR", "/TH", "/TD"),
                        f"Unreachable {key(n, 'S')} element {n}. Check reading order and tagging.")
        require(tags["H1"], "Use a real top-level section heading.")
        require(len(descriptions) == expected, "TikZ count differs from reachable Figure tags. "
                r"Describe each diagram with \begin{tikzpicture}[alt={...}].")
        scopes = []
        for rows in tables.values():
            require(rows and rows[0] and len({len(row) for row in rows}) == 1,
                    "Incomplete table grid. Check tagging or split merged cells into simple tables.")
            counts = Counter(h for row in rows for h in row if h)
            require(counts, "Declare the actual header rows or columns locally with tagpdfsetup.")
            require(any("" in row for row in rows), "Table has no data cells. Check the declared header rows and columns.")
            for axis, groups in (("Row", rows), ("Column", zip(*rows))):
                if counts[axis] or counts["Both"]:
                    require(all(axis in g or "Both" in g for g in groups if "" in g),
                            f"Table missing a {axis} header. Verify each data cell's associations.")
            scopes.append(counts)
        # Check both directions. Tag counts can survive losing a whole passage.
        parent_tree, = refs(root, "ParentTree")
        parents = {k: list(map(int, REF.findall(row)))
                   for k, row in re.findall(r"(\d+)\s*\[([^\]]*)\]", key(parent_tree, "Nums"))}
        for i, page in enumerate(doc, 1):
            owners = parents.get(key(page.xref, "StructParents"), [])
            ids = re.findall(rb"/MCID\s+(\d+)\s*>>\s*BDC\b", page.read_contents())
            require(sorted(map(int, ids)) == list(range(len(owners))) and
                    all(marked.pop((page.xref, j), None) == owner for j, owner in enumerate(owners)),
                    f"Page {i}: marked content differs from the structure or parent tree. Check tagging and tagpdf version.")
            require(not page.get_image_info(), f"Raster image on output page {i}. Use native TikZ.")
            paths, spans = page.get_drawings(), page.get_texttrace()
            colors.append(dict(page=i, **contrast(paths, spans)))
            hits = collisions(page, paths, spans)
            if hits:
                overlaps.append(dict(page=i, x_pt=sorted(set(hits))))
        require(not marked, "Tagged PDF references missing marked content. Check the tagged pages.")
        return dict(pages=len(doc), lang=key(cat, "Lang"), headings=tags["H1"], formulas_with_mathml=tags["Formula"],
                    figure_alt=descriptions, tables=len(tables), header_scopes=scopes,
                    possible_overlaps=overlaps, color_pages=colors, empty_math_slots=empty_slots,
                    delimiter_script_bases=delimiter_bases)


def diagnostic(text):
    return text if len(text) <= 900 else text[:445] + "\n...\n" + text[-445:]


def compile_error(log, content):
    message = log.read_text(encoding="utf8", errors="replace")
    missing = re.search(r"File [^\w\n]([^'’\n]+)['’]\s+not found", message)
    if missing:
        f = missing[1]
        package = {"tikz.sty": "pgf", "pdfmanagement-init.sty": "pdfmanagement",
                   "documentmetadata-support.ltx": "latex-lab", "glyphtounicode.tex": "pdftex",
                   "latinmodern-math.otf": "lm-math"}.get(f)
        if f.startswith("latex-lab-"):
            package = "latex-lab"
        hint = f" (package {package})" if package else ""
        return (f"Missing {f}{hint}. Find the providing package in MiKTeX Console or TeX Live "
                f"using this distribution's package manager. Keep the format and packages in sync. See {log}")
    if "text-unit para hooks differ" in message and r"\paragraph" in content:
        return r"Check for \paragraph before display math. Use \subsection instead. " f"See {log}"
    lines = [s.strip() for s in message.splitlines() if s.strip()]
    start = next((i for i, line in enumerate(lines) if line.startswith("!")), None)
    if start is None:
        reason = diagnostic("\n".join(lines))
    else:
        reason = "\n".join(lines[start:start+6])[:900]
    return f"Build failed. {reason or 'No compiler output. Check LuaLaTeX.'} See {log}"


def build(source, folder):
    folder = folder.resolve(strict=True)
    require(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]*", folder.name), "Use the original prepared folder name.")
    original = check_source(source, folder)["sha256"]
    with pdf.open(source) as doc:
        count = len(doc)
    tex = folder / (folder.name + ".tex")
    data = tex.read_bytes()
    content = data.decode("utf8").replace("\r\n", "\n").replace("\r", "\n")
    expected, body = inventory(content, count)
    dest = Path(mkdtemp(prefix="proof-", dir=folder))
    print(dest, flush=True)
    (dest / tex.name).write_bytes(data)
    engine = shutil.which("lualatex")
    require(engine, "LuaLaTeX not on PATH.")
    args = [engine, "--no-shell-escape", "--halt-on-error", "--interaction=nonstopmode"]
    try:
        version = subprocess.check_output([engine, "--version"], timeout=30, stderr=subprocess.STDOUT)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        detail = diagnostic((exc.output or b"").decode(errors="replace").strip())
        why = f"timed out after {exc.timeout}s" if isinstance(exc, subprocess.TimeoutExpired) else f"failed ({exc.returncode})"
        raise ValueError(f"LuaLaTeX --version {why}. {detail or 'Check the engine installation.'}") from exc
    if b"MiKTeX" in version:
        args.append("--disable-installer")
        if os.environ.get("LECTURE_TEXMF"):
            args.append("--include-directory=" + str(Path(os.environ["LECTURE_TEXMF"]).resolve(strict=True)))
    rerun = re.compile(r"Rerun to get cross-references right|WARNING: mathml missing|"
                       r"Rerun to get outlines right|Label\(s\) may have changed|undefined references|Table widths have changed")
    lists = [(dest / tex.name).with_suffix(ext) for ext in (".toc", ".lof", ".lot")]
    previous = {}
    for step in range(1, 5):
        log = dest / f"pass-{step}.log"
        try:
            with log.open("wb") as stream:
                proc = subprocess.run([*args, tex.name], cwd=dest, stdout=stream, stderr=subprocess.STDOUT, timeout=180)
        except subprocess.TimeoutExpired as exc:
            raise ValueError(f"LuaLaTeX timed out after {exc.timeout}s. {compile_error(log, content)}") from exc
        if proc.returncode:
            raise ValueError(compile_error(log, content))
        logtext = (dest / (tex.stem + ".log")).read_text(encoding="utf8", errors="replace")
        current = {p: digest(p) for p in lists if p.exists()}
        lists_changed = current != previous
        previous = current
        if step >= 2 and not lists_changed and not rerun.search(logtext):
            break
    problem = re.search(r"Overfull \\[hv]box|Missing character:|undefined references|Reference .* undefined|multiply[- ]defined|"
                        r"Token not allowed in a PDF string", logtext)
    issue = problem or rerun.search(logtext)
    if issue:
        first = logtext.rfind("\n", 0, issue.start()) + 1
        context = "\n".join(logtext[first:first+600].splitlines()[:3])
        reason = "Final log" if problem else "References, MathML or table widths did not settle after four passes"
        raise ValueError(f"{reason}:\n{context}")
    result = dest / (tex.stem + ".pdf")
    formulas = []
    require(not lists_changed, f"Contents, figure or table list did not settle after four passes. See {log}")
    report = inspect_pdf(result, expected, formulas=formulas)
    targets = set(re.findall(r"\\(?:eqref|autoref|ref)\*?\s*\{([^{}]+)\}", body))
    if targets:
        aux = result.with_suffix(".aux").read_text(encoding="utf8", errors="replace")
        for label, value in re.findall(r"^\\newlabel\{([^{}]+)\}\{(.*)$", aux, re.M):
            if label in targets:
                require(not value.startswith("{}") and not re.search(r"\{(?:sub)*section\*\.", value),
                        f"Numeric reference to unnumbered target {label}. Use a name or the original literal number.")
    body = re.sub(r"\\begin\{tikzpicture\}.*?\\end\{tikzpicture\}", "", body, flags=re.S)
    if re.search(r"(?<!\\)(?:\\\\)*(?:\$|\\[(\[]|\\begin\{(?:equation|align|gather|multline|displaymath|math)\*?\})", body):
        require(formulas, "Visible math in source but no reachable Formula with MathML.")
    tables = re.findall(r"\\begin\{(?:tabular\*?|tabularx|longtable)\}", body)
    require(report["tables"] >= len(tables), "Check table tagging. Too few reachable tables.")
    require(digest(source) == original, "Original changed during build.")
    with pdf.open(result) as doc:
        for i, page in enumerate(doc, 1):
            page.get_pixmap(dpi=PROOF_DPI).save(dest / f"proof-{i:03}.png")
            page.get_pixmap(dpi=PROOF_DPI, colorspace=pdf.csGRAY).save(dest / f"gray-{i:03}.png")
    commands = ["lualatex", *("[local-tex-support]" if a.startswith("--include-directory=") else a
                              for a in args[1:]), tex.name]
    engine_version = next((s for s in version.decode(errors="replace").splitlines()
                           if s.startswith("This is Lua")), "LuaLaTeX")
    report.update(original=original, source_pages=count, pdf=digest(result), tex=digest(dest / tex.name),
                  visual_review="pending", unmarked_text=unmarked_text(result), commands=commands, passes=step,
                  engine=engine_version, pymupdf=pdf.VersionBind)
    (dest / "mathml.json").write_text(json.dumps(formulas, ensure_ascii=False, indent=2), encoding="utf8")
    (dest / "checks.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    if report["unmarked_text"]:
        print("REVIEW unmarked_text in checks.json for body text excluded from reading order.")
    if report["empty_math_slots"]:
        print("REVIEW empty script, accent or root slots by formula ID in mathml.json", report["empty_math_slots"])
    if report["delimiter_script_bases"]:
        print("REVIEW scripts attached only to closing delimiters. Group the full base in formulas",
              report["delimiter_script_bases"])
    if report["possible_overlaps"]:
        print("REVIEW potential dot or math overlaps with labels", report["possible_overlaps"])
    for item in report["color_pages"]:
        if item["review"]:
            print("REVIEW contrast on page", item["page"], item["review"])
    print(f"Structural checks passed. Verify language ({report['lang']}) and inspect all rendered pages.")
    return dest, report


def doctor():
    """Exercise the same template, PDF checks and renders as a real lecture."""
    print(f"Python {sys.version.split()[0]} / PyMuPDF {pdf.VersionBind} / {shutil.which('lualatex')}")
    # A lingering compiler helper can lock a log and mask the original diagnostic on Windows.
    with TemporaryDirectory(prefix="lecture-", ignore_cleanup_errors=True) as tmp, redirect_stdout(io.StringIO()):
        root = Path(tmp)
        source = root / "sample.pdf"
        with pdf.open() as d:
            d.new_page().insert_text((72, 72), "A to B")
            d.save(source)
        folder = prepare(source, root)
        tex = folder / (folder.name + ".tex")
        starter = tex.read_text(encoding="utf8")
        for key in ("LECTURE TITLE", "LECTURE ID", "COURSE TOPIC"):
            starter = starter.replace(key, "Sample")
        tex.write_text(starter.replace("% Source 1 | figures ?", r"""% Source 1 | figures 1
\section{Change}
The increase from A to B is \(3-1=2\).

\begin{tikzpicture}[alt={An arrow points from A to B.}]
\draw[motion] (0,0) node[left]{A} -- (2,0) node[right]{B};
\end{tikzpicture}

\begingroup
\tagpdfsetup{table/header-rows={1},table/header-columns={1}}
\begin{tabular}{lr}
Point & Value\\
A & 1\\
B & 3
\end{tabular}
\endgroup"""), encoding="utf8")
        try:
            proof, result = build(source, folder)
        except ValueError as exc:
            reason = re.sub(r" See [^\n]*pass-\d+\.log$", "", str(exc))
            raise ValueError(reason + "\nCheck the setup section of SKILL.md.") from exc
        expected = [{"Both": 1, "Column": 1, "Row": 2}]
        require(result["header_scopes"] == expected,
                f"Tagged sample needs table scopes {expected}, got {result['header_scopes']}. Check tagpdf and SKILL.md setup.")
        require(result["formulas_with_mathml"] and len(result["figure_alt"]) == 1 and result["pages"] == 1,
                f"Expected one page with tagged math and one figure. Got {result['pages']} pages, "
                f"{result['formulas_with_mathml']} formulas and {len(result['figure_alt'])} figures. Check SKILL.md setup.")
        for mode in ("proof", "gray"):
            require((proof / f"{mode}-001.png").is_file(), f"Missing {mode} render. Check PyMuPDF.")
    print(result["engine"], "OK: tagged math, figure, table, color and grayscale proofs.")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty():
            stream.reconfigure(encoding="utf8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("doctor", help="compile a tagged sample without installing packages")
    for name, explanation in (("prepare", "render source pages into a new workspace"),
                              ("scan", "inspect one authorized, visibly clipped scan"),
                              ("build", "compile reviewed TeX and inspect its PDF")):
        command = actions.add_parser(name, help=explanation)
        command.add_argument("source", type=Path)
        command.add_argument("directory", type=Path, help="parent for prepare, prepared folder otherwise")
        if name == "scan":
            command.add_argument("--page", type=int, required=True, help="one-based original page number")
    options = parser.parse_args()
    mupdf_error = getattr(getattr(pdf, "mupdf", None), "FzErrorBase", ())
    try:
        dependencies(options.action in ("doctor", "build"))
        if options.action == "doctor":
            doctor()
        elif options.action == "scan":
            scan(options.source, options.directory, options.page)
        else:
            (prepare if options.action == "prepare" else build)(options.source, options.directory)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, ET.ParseError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
    except mupdf_error as exc:
        parser.exit(1, f"MuPDF failed during {options.action}: {exc}. Check the PDF and retry in a fresh folder.\n")
