# release.json

In `<project>/Printables/`, next to `listing.md`. ethan reads `notes`, `untested` and every `none` in the preview: Chinese, or the English of the listing. A field that does not apply is `{"none": "reason"}`.

```json
{
  "ai_assisted": true,
  "ai_source": "README: 和 AI 一起设计",
  "license": "CC BY 4.0",
  "files": {"Clamp_Left.stl": 1, "Nut.stl": 2, "Clamp_parametric.SLDPRT": null},
  "preview_file": "Clamp_Left.stl",
  "gallery": ["1-on-desk.jpg", "2-parts.jpg", "assembly.gif"],
  "pictures": {"sizes": "measure.jpg", "print": "print.jpg"},
  "untested": ["I have not load-tested it."],
  "sldprt": {
    "file": "Clamp_parametric.SLDPRT",
    "inputs": [{"name": "StripL", "model": 132.9, "label": 133, "why": "0.4 mm play at each end"}],
    "examples": [{"size": "StripL=300,DeskT=18", "text": "`StripL` 300, `DeskT` 18"}],
    "not_in_part": {}
  },
  "assembly": {"site": "Clamp_Assembly", "gif": "assembly.gif", "steps": "together.jpg", "allow": []},
  "site": {"entries": ["Clamp_Assembly", "Clamp_Left", "Clamp_Nut"], "stl": {"Clamp_Left": "Clamp_Left.stl", "Clamp_Nut": "Nut.stl"}, "commit": "Add the clamp to the 3D models page", "not_printed": {}, "not_shown": {}, "other_files": {}},
  "printables": null,
  "private_words": [],
  "notes": ["README 没写材料，正文里没有提。"]
}
```

- `files`: how many of each to print, `null` for the part. `preview_file`: the main visible part. `gallery`: the first one is the cover, a real photo if there is one.
- `untested`, `examples[].text`: word for word as in the description. If the project says nothing about tests, write a sentence that is true either way, such as "There is no load test for it."
- `inputs`, `examples`: leave out only for a part without variables that ethan drew himself. `label` is what the reader measures, in pictures and text; `model` is the value in the file, which may hold the play as well.
- `allow`: `"<mesh>|<mesh>=<mm3>: <why they bend>"`, only for snaps. `site.stl`: which published STL each entry shows; compare names, not only shapes. `not_printed`: site entries that show something bought, such as a board. `not_shown`: published STLs without a site entry, such as a test piece. `other_files`: every other site file or entry that changed, with a reason.
- `private_words`: names in this project that must not go public, four letters or more; the same list goes into the plan of `solidworks.py`.
