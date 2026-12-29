"""Run the real CLI in a fresh folder, with a two-page fixture and damaged copies."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import pymupdf as pdf

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[3]
CLI = ROOT / "plugins" / "lecture-tools" / "skills" / "lecpdf-to-ada-tex" / "scripts" / "lecture.py"
sys.path.insert(0, str(CLI.parent))
import lecture as api


def doctor():
    engine = shutil.which("lualatex")
    api.require(sys.version_info >= (3, 10) and engine and CLI.is_file() and api.TEMPLATE.is_file(),
                "Check Python version, PATH and repository files.")
    print(sys.version.split()[0], pdf.VersionBind, engine)
    print(subprocess.check_output([engine, "--version"], timeout=20).splitlines()[0].decode())
    for item in ("tagpdf.sty", "latex-lab-testphase-tikz.sty", "unicode-math.sty", "luamml.sty", "tikz.sty", "latinmodern-math.otf"):
        if os.environ.get("LECTURE_TEXMF") and (Path(os.environ["LECTURE_TEXMF"]) / item).is_file():
            continue
        p = subprocess.run(["kpsewhich", item], capture_output=True, timeout=20)
        api.require(not p.returncode and p.stdout.strip(), f"Missing {item}")


def exercise():
    parent = ROOT / "proofs"
    parent.mkdir(exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix="lecture-", dir=parent))
    print(run, flush=True)
    source = run / "Lec. 7 - Dynamics.pdf"
    work = run / "Lecture7"
    tex = work / "Lecture7.tex"
    with pdf.open() as d:
        page = d.new_page()
        page.insert_text((50, 70), "Speed at constant acceleration, from rest. v = at")
        page.draw_line((80, 120), (200, 120))
        page.draw_circle((80, 120), 2, fill=(0, 0, 0))
        page.insert_text((70, 106), "A")
        d.new_page().insert_text((50, 70), "Time (s)    Speed (m/s)\n2                6")
        d.save(source)
    original = api.digest(source)
    log = run / "actions.txt"

    def drive(action, target, error=None, input_pdf=source):
        cmd = [sys.executable, str(CLI), action, str(input_pdf), str(target)]
        p = subprocess.run(cmd, capture_output=True, timeout=780)
        message = (p.stdout + p.stderr).decode(errors="replace")
        with log.open("a", encoding="utf8") as f:
            print(cmd, p.returncode, message, file=f)
        api.require((p.returncode != 0 and error in message) if error else p.returncode == 0, message)

    drive("prepare", run)
    api.require(len(list((work / "pages").glob("*.png"))) == 2, "Page render count")
    starter = tex.read_text(encoding="utf8")
    drive("prepare", run, "Lecture7")
    api.require(tex.read_text(encoding="utf8") == starter, "Duplicate intake changed source TeX")
    content = starter.replace("LECTURE TITLE", "Constant acceleration").replace("LECTURE ID", "Lecture 7").replace("COURSE TOPIC", "Dynamics")
    content = content.replace("% Source 1 | figures ?", r"""% Source 1 | figures 1
\section{Constant acceleration}
From rest, $v=at$. Track \({\underline{q}}_k'\). The label is '\underline{quoted}'.
\begin{center}
\begin{tikzpicture}[alt={A horizontal line starts at point A and extends to the right.}]
\draw (0,0)--(4,0);
\fill (0,0) circle (2pt) node[above=3pt] {$A$};
\end{tikzpicture}
\end{center}
\key{ALT} Point A marks the start of the line.""")
    content = content.replace("% Source 2 | figures ?", r"""% Source 2 | figures 0
\subsection{Observed speed}
\begingroup
\tagpdfsetup{table/header-rows={1}}
\begin{tabular}{lr}
Time (s)&Speed (m/s)\\
2&6
\end{tabular}
\endgroup""")
    wrong = run / "different.pdf"
    with pdf.open(source) as d:
        d[0].insert_text((50, 155), "Different input")
        d.save(wrong)
    drive("build", work, "wrong workspace", wrong)
    for variant, reason in [
        (content.replace("% Source 2 | figures 0", ""), "ordered"),
        *((content.split(r"\subsection{Observed speed}")[0] + br + r"\end{document}", "Empty source")
          for br in (r"\newpage", r"\pagebreak[4]", r"\newpage{}", r"\cleardoublepage")),
        (content.replace("figures 1", "figures 0"), "TikZ count"),
        (content.replace("From rest", r"\includegraphics{scan}"), "Redraw diagrams"),
        (content.replace("From rest", r"\input{notes}"), "Inline the lecture"),
        (content.replace("From rest", r"\include{chapter}"), "Inline the lecture"),
        (content.replace("Constant acceleration", "LECTURE TITLE"), "Replace the title"),
        (content.replace("figures 1", "figures ?"), "ordered"),
    ]:
        tex.write_text(variant, encoding="utf8")
        drive("build", work, reason)
    tex.write_text(content, encoding="utf8")
    drive("build", work)
    proof, = work.glob("proof-*")
    record = json.loads((proof / "checks.json").read_text(encoding="utf8"))
    api.require(record["tables"] == 1 and record["formulas_with_mathml"] >= 1
                and record["headings"] and len(record["figure_alt"]) == 1, "Missing tags")
    result = proof / "Lecture7.pdf"
    api.require(api.digest(source) == original and api.digest(result) == record["pdf"]
                and len(list(proof.glob("proof-*.png"))) == record["pages"], "Evidence mismatch")
    api.require(len(list(proof.glob("gray-*.png"))) == len(record["color_pages"]) == record["pages"]
                and not any(c["review"] for c in record["color_pages"]), "Check grayscale proofs and palette")
    missing = run / "missing-scripts.pdf"
    with pdf.open(result) as d:
        def attachment(suffix, token):
            for i in range(1, d.xref_length()):
                if d.xref_get_key(i, "F")[1].endswith(suffix):
                    stream, = api.REF.findall(d.xref_get_key(i, "EF/F")[1])
                    if token in d.xref_stream(int(stream)):
                        return int(stream)
            raise AssertionError(f"Missing {token} in {suffix}")

        xml = attachment(".xml", b"msubsup")
        tree = ET.fromstring(d.xref_stream(xml))
        base, sub, sup = tree.find(".//{*}msubsup")
        api.require(base.tag.endswith("}munder") and "".join(sub.itertext()).strip() in ("k", "𝑘")
                    and "′" in "".join(sup.itertext()), "MathML lost a subscript or prime")
        d.update_stream(attachment(".tex", b"underline"), rb"\(\underline{q}_k'\)")
        d.update_stream(xml, b'<math xmlns="http://www.w3.org/1998/Math/MathML">'
                        b'<munder><mi>q</mi><mo>_</mo></munder></math>')
        d.save(missing)
    with pdf.open() as d:
        for v, expected in [(118, []), (119, ["Graphic #959595 on #FFFFFF below 3:1",
                                              "Text #777777 on #FFFFFF below 4.5:1"])]:
            page = d.new_page()
            page.insert_text((50, 70), "Label", color=(v / 255,) * 3)
            page.draw_line((50, 85), (150, 85), color=((v + 30) / 255,) * 3)
            screen = api.contrast(page.get_drawings(), page.get_texttrace())
            api.require(screen["review"] == expected, str(screen))
            with log.open("a", encoding="utf8") as f:
                print("Contrast", screen, file=f)
        page = d.new_page()
        page.insert_text((50, 70), "Low", color=(.4649, .4657, .4657))
        page.insert_text((50, 90), "High", color=(.4657, .4648, .4648))
        screen = api.contrast([], page.get_texttrace())
        api.require(screen["review"] and screen["text"]["#777777 on #FFFFFF"] < 4.5, str(screen))
        with log.open("a", encoding="utf8") as f:
            print("Shared hex label", screen, file=f)
        page = d.new_page()
        page.draw_rect((50, 60, 120, 90), color=None, fill=(225/255, 239/255, 237/255))
        screen = api.contrast(page.get_drawings(), [])
        api.require(screen["pale_shapes"] == 1 and screen["review"], "Missed unoutlined fill")
    mutations = [
        ("Figure", "Alt", "(pics/diagram.png)", "descriptive"),
        ("Figure", "Alt", "(...)", "descriptive"),
        ("Figure", "Alt", "null", "descriptive"),
        ("Formula", "AF", "null", "MathML"),
        ("section", "S", "/P", "heading"),
        ("TH", "S", "/TD", "header rows"),
    ]
    for i, (role, field, value, expected) in enumerate(mutations):
        bad = run / f"{role}-{i}.pdf"
        with pdf.open(result) as d:
            for i in range(1, d.xref_length()):
                if d.xref_get_key(i, "S")[1] == "/" + role:
                    d.xref_set_key(i, field, value)
            d.save(bad)
        try:
            api.inspect_pdf(bad, 1)
        except ValueError as exc:
            api.require(expected in str(exc), str(exc))
            with log.open("a", encoding="utf8") as f:
                print(role, "rejected", exc, file=f)
        else:
            raise AssertionError("Accepted " + role + " defect")
    raster = run / "raster.pdf"
    with pdf.open(result) as d:
        d[0].insert_image(pdf.Rect(30, 30, 50, 50), filename=str(work / "pages" / "001.png"))
        d.save(raster)
    for target, count, reason in [(raster, 1, "Raster"), (result, 2, "TikZ count"),
                                  (missing, 1, "dropped scripts")]:
        try:
            api.inspect_pdf(target, count)
        except ValueError as exc:
            api.require(reason in str(exc), str(exc))
            with log.open("a", encoding="utf8") as f:
                print("rejected", exc, file=f)
        else:
            raise AssertionError(reason)
    # The build may flag a typographic near miss. It must still return a render for inspection.
    api.require(not record["possible_overlaps"], "Clean diagram flagged")
    crowded = content.replace("above=3pt", "inner sep=0pt").replace(
        r"\end{tikzpicture}", r"\node at (2,1) {Speed};\node at (2,1) {$v_0$};\end{tikzpicture}")
    tex.write_text(crowded, encoding="utf8")
    drive("build", work)
    overlap, = set(work.glob("proof-*")) - {proof}
    hits = json.loads((overlap / "checks.json").read_text(encoding="utf8"))["possible_overlaps"]
    api.require(hits and len(hits[0]["x_pt"]) >= 2 and (overlap / "proof-001.png").exists(),
                "Expected separate dot and math collisions")
    tex.write_text(content.replace("From rest", r"\hbox to 1pt{Too wide}"), encoding="utf8")
    drive("build", work, "Overfull")
    tex.write_text(content, encoding="utf8")
    # Inserting the table of contents can change the page of a forward reference on pass two.
    ref = run / "references"
    ref.mkdir()
    (ref / "source_info.json").write_bytes((work / "source_info.json").read_bytes())
    (ref / "references.tex").write_text(r"""\DocumentMetadata{tagging=on,lang=en-US,pdfversion=2.0}
\documentclass[11pt,letterpaper]{article}
\usepackage[margin=.88in]{geometry}
\usepackage{amsmath,unicode-math,tikz,hyperref}
\hypersetup{pdftitle={Dynamics}}
\begin{document}
% Source 1 | figures 0
\tableofcontents
\section{Overview}
Momentum starts on page \pageref{last}.
\vspace*{380pt}
% Source 2 | figures 0
\section{Momentum}\label{last}
The motion starts from rest.
\section{Force}
\section{Moment}
\section{Energy}
\section{Impact}
\section{Friction}
\section{Work}
\end{document}""", encoding="utf8")
    drive("build", ref)
    settled, = ref.glob("proof-*/checks.json")
    passes = json.loads(settled.read_text(encoding="utf8"))["passes"]
    api.require(3 <= passes <= 4, "Contents fixture did not exercise the third pass. Check layout and rerun handling.")
    final_log = (settled.parent / "references.log").read_text(encoding="utf8", errors="replace")
    api.require("Label(s) may have changed" not in final_log and "Rerun to get cross-references right" not in final_log,
                "Unstable page reference")
    print("Contents fixture passes", passes)
    print("PASS", proof)


if __name__ == "__main__":
    doctor()
    if sys.argv[1:] != ["--doctor"]:
        exercise()
