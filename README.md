# Yicheng Skills

This repository holds three plugins that you can install separately. Between them they contain six skills, and every host uses the same source files.

| Plugin | Skills | What it does |
| --- | --- | --- |
| [lecture-tools](plugins/lecture-tools/skills/lecpdf-to-ada-tex/SKILL.md) | `lecpdf-to-ada-tex` | Rebuilds lecture PDFs as editable, tagged LuaLaTeX, keeping the derivations and diagrams |
| [mechanical-tools](plugins/mechanical-tools/skills/) | [solidworks-design](plugins/mechanical-tools/skills/solidworks-design/SKILL.md), [orca-print-prep](plugins/mechanical-tools/skills/orca-print-prep/SKILL.md), [solidworks-to-orca](plugins/mechanical-tools/skills/solidworks-to-orca/SKILL.md), [publish-3d-model](plugins/mechanical-tools/skills/publish-3d-model/SKILL.md) | Reviews mechanical designs and print plans independently, verifies models, runs design acceptance, previews slices and, once you approve a preview, publishes finished models to Printables and a personal website |
| [shopping-tools](plugins/shopping-tools/skills/price-hunt/SKILL.md) | `price-hunt` | Checks that products match, then compares stock, discounts, shipping and the final delivered price |

## Install by host

Run only the install lines for the plugins you want. If the host already has a standalone skill with the same name, check which version it calls. If you are upgrading an older lecture install, the `lecpdf-to-ada-tex/` directory has moved to `plugins/lecture-tools/skills/lecpdf-to-ada-tex/`. The skill name is unchanged.

### Codex

```sh
codex plugin marketplace add TheBigoranger/Yicheng-skill
codex plugin add lecture-tools@yicheng-skill
codex plugin add mechanical-tools@yicheng-skill
codex plugin add shopping-tools@yicheng-skill
```

### Claude Code

```sh
claude plugin marketplace add TheBigoranger/Yicheng-skill
claude plugin install lecture-tools@yicheng-skill
claude plugin install mechanical-tools@yicheng-skill
claude plugin install shopping-tools@yicheng-skill
```

### Cursor and Antigravity

Use an existing copy of the repository or clone it first.

```sh
git clone https://github.com/TheBigoranger/Yicheng-skill.git
cd Yicheng-skill
```

For the **Antigravity CLI**, install the plugins you need from the repository root.

```sh
agy plugin install ./plugins/lecture-tools
agy plugin install ./plugins/mechanical-tools
agy plugin install ./plugins/shopping-tools
```

For **Cursor**, the [marketplace manifest](.cursor-plugin/marketplace.json) defines the plugin directories. If your client isn't connected to a private marketplace, copy the complete skill folders from the chosen plugin's `skills/` into `.cursor/skills/` in the target project. The **Antigravity IDE** uses `.agents/skills/` instead. Keep the mechanical skills side by side, and avoid overwriting existing directories with the same names. When you update a copy installed by hand, update its scripts and reference files too.

[Codex plugins](https://developers.openai.com/plugins/build/plugins) · [Claude Code marketplaces](https://code.claude.com/docs/en/plugins/create-marketplace) · [Cursor's official template](https://github.com/cursor/plugin-template) · [Antigravity skills](https://antigravity.google/docs/skills/)

## Requirements

- **Lectures** need Python 3.10+, PyMuPDF and a LuaLaTeX that supports tagging, LuaMML, unicode-math and TikZ. Someone still has to check the reading order and semantics by hand. `.cursor/skills/verify-lecpdf` is for maintainers' regression tests and is not installed with the plugin.
- **Mechanical** search, mesh and toolpath checks use the Python standard library. The design and print workflows need a host that can start separate tasks that don't inherit the conversation. Native modelling, motion and simulation need Windows with the matching SolidWorks, Interop, PowerShell and required modules. Animation checks also use FFmpeg and FFprobe. The path interference, stress and wall thickness scripts need uv, which downloads their libraries on first use. Set up the OrcaSlicer MCP and its official skill separately. The offline `--ad5m` build works only with matching Adventurer 5M presets, and `ORCASLICER_EXE` can give the absolute path to the program. The preview workflow never sends a print job.
- **Price comparison** needs live product sources. The region and postcode come from what the current user provides. Testing coupons depends on what the retailer channel permits and on having an isolated cart that can be restored.
- **Model publishing** needs Windows, SolidWorks, uv, Node.js, Git, SSH, the `humanizer` skill, and Claude in Chrome signed in to Printables. The website repository, Raspberry Pi host and private terms are set in `~/.config/publish-3d-model/config.json`. Copy the skill's `config.example.json` there and fill it in. The skill is written for the repository owner's website.

### Mechanical Tools 2.6.1

Version 2.6.1 checks a test piece with the same `service.csv` table and the same evaluator as a finished part. The separate list of file and field pairs in `trial.json` is gone, and receipts from 2.6.0 must be issued again.

Version 2.6.0 shortens the design workflow. The main session asks for the available space, material, nozzle, build plate and source of the mating sizes in one message. A test piece that copies the interfaces of a signed revision needs one confirmation and a `check.py trial` receipt. Finished parts keep the full process. `wall.py` finds the thinnest walls of a whole part in seconds. `stress.py` also reports the largest principal stress and the tension across printed layers. Simulation with contact gets no second mesh when the first result is far from every limit. `Sw.cs` and `sw.ps1` hold the C# modelling code that used to be rewritten for each part.

Version 2.5.1 fixes three faults found when 2.5.0 was run on Windows. `sweep.py` now finds the boundary when a key pose itself clashes. `stress.py` treats an unreadable STEP file as wrong input, code 2. The rules now say that a run without JSON output means uv could not install the libraries, so use the fallback.

Version 2.5.0 makes `solidworks-design` use the two scripts from 2.3.0. Interference starts with `sweep.py`. Stress starts with a hand calculation, then `stress.py`. When a library is missing or the solver fails, the script exits with code 3 and names the fallback, which starts with SolidWorks. Code 2 means wrong input. `sweep.py` now needs `--control`, a pose that must clash. `check.py status` lists which receipts are still valid after a change.

Version 2.4.0 moves the personal settings of `publish-3d-model` out of the repository. Before you upgrade, copy your `config.json` to `~/.config/publish-3d-model/`.

Version 2.3.0 adds two scripts to `solidworks-design`. `sweep.py` checks a whole insertion path for interference from STEP files. `stress.py` runs a linear stress analysis of one part with NGSolve. Both run through uv and need no SolidWorks.

Version 2.2.0 makes `solidworks-design` run cheap checks such as wall thickness before interference and simulation. After a change, it repeats only the checks that change affects.

Version 2.1.0 added `publish-3d-model`, which used to be the separate `publishing-tools` plugin. If you installed `publishing-tools`, uninstall it. The three design and print skills were upgraded together in 2.0.0. An LLM turns the user's own words into parameters, and a separate reviewer in a fresh, isolated task checks each one against the original request. The main session checks that the task is real and the digest matches. Once the review passes, it assigns another task to do the work. Python validates structure, files and engineering values. If the host can't isolate tasks, read-only checks remain available, but anything that needs independent review stops.

- [Mechanical design](plugins/mechanical-tools/skills/solidworks-design/references/evidence.md) is reviewed before the option cards are shown. Sign-off requires `--seen`, `--approve-option` and `--reply` together. It permits modelling only. Exporting for print also needs acceptance of the finished part for that revision and the user's authorization.
- [Print preparation](plugins/mechanical-tools/skills/orca-print-prep/references/print.md) starts with the `check.py print-plan FOLDER` preflight. Generating a toolpath receipt and the fallback `--ad5m` build both require `--plan FOLDER`. Custom parts from older versions without independent review must go back to the design stage and be verified again. Their existing files can still be checked read-only.
- [Handoff checks](plugins/mechanical-tools/skills/solidworks-design/references/semantic.md) use the digest and task ID originally saved by the main session. Scripts for the old interface are still in `solidworks-to-orca/scripts`, and the new required arguments apply to them too.

### Built-in mechanical library

The [offline atlas](plugins/mechanical-tools/skills/solidworks-design/library/atlas/index.html) ships with solidworks-design. Of the 219 structure cards, 209 have previews. There are 490 images in total, 348 of them for STEMFIE variants. You can look up 3,394 STEMFIE variants in the model table, and there are 65 dimension tables for standard parts. Some variants have only data and a link to the original site. The [selection guide](plugins/mechanical-tools/skills/solidworks-design/library/atlas/selection.md) keeps the notes on adapting latches and joinery.

Run these commands from the repository root. The atlas is written in Chinese, so search with Chinese keywords (the first example means "cam quick lock") or a part number. Searches run offline. Only `--fetch` goes online, and only when the file isn't cached.

```sh
cd plugins/mechanical-tools/skills/solidworks-design
python scripts/search.py "凸轮快锁" --limit 3
python scripts/search.py SPN-NUT-0022 --json
python scripts/search.py --fetch p34-003.step --json
python scripts/search.py --fetch draw --json
python scripts/search.py --fetch snap_pin --render --json
```

- For STEMFIE, use the unique filename from the search results. 419 original files have a historical SHA-256. The rest get only a basic format check. The script decompresses stpZ files automatically. A mesh bounding box gives only the outer extents in the file's coordinate system, and STL units are read as millimetres.
- Of the other 152 cards, 150 have an upstream download, including 4 mechanism cards that offer only a motion GIF. The 2 vendor cards link to datasheets. The web page links straight to the original site. The script uses the card ID to fetch a pinned version of the upstream package, then checks the selected files and any shared source they need against SHA-256. The cache is a `mechanical-atlas` folder under `LOCALAPPDATA`, `XDG_CACHE_HOME` or `~/.cache`, in that order of priority.
- The 24 BOSL2 examples use built-in parameters and upstream source. `--fetch snap_pin` prepares the source, and adding `--render` generates the STL on your computer. Install OpenSCAD and add it to PATH, or set `OPENSCAD_EXE` to the absolute path of the executable. The output includes the triangle count and a comparison with the original file. Face order can change the hash.

### Private records

Keep notes and test pieces outside the repository. Store each note as `function/revision/note.md`, with `preview.png` in the same folder. Pass `--notes DIR` or set `SOLIDWORKS_NOTES` to search them along with the atlas, or use `--no-notes` to leave them out. You can also set `notes` and an optional absolute `openscad` path in `mechanical-atlas/config.json` under `APPDATA`, `XDG_CONFIG_HOME` or `~/.config`. Command-line options override environment variables, which override the config file. You can still point to a full older atlas with `--library DIR` or `SOLIDWORKS_LIBRARY`.

The atlas contains third-party previews under their own licences, and some allow only non-commercial use. Check the [sources and licences](plugins/mechanical-tools/skills/solidworks-design/library/atlas/sources.md) before you reuse them. Ten cards have no preview because their sources don't clearly allow redistribution.

## Maintenance checks

```sh
python -B check.py
python -B -m unittest discover -s plugins/mechanical-tools/skills/solidworks-design/scripts
uv run --with numpy --with manifold3d --with ngsolve python -B -m unittest discover -s plugins/mechanical-tools/skills/solidworks-design/scripts -p "test_[sw][twa]*.py"
python -B -m unittest discover -s plugins/mechanical-tools/skills/orca-print-prep/scripts
python -B -m unittest discover -s plugins/mechanical-tools/skills/solidworks-to-orca/scripts
python -B .cursor/skills/verify-lecpdf/check.py
```

The lecture regression test uses synthetic input and writes to `proofs/`, which Git ignores. If MiKTeX needs extra local packages, set `LECTURE_TEXMF`.
