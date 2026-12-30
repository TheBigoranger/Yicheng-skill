# The listing

`listing.md` starts with `**Title:**`, `**Summary:**`, `**Tags:**` and `**Description:**`. English, "I", short sentences, mm after every size. In this order:

1. What it is for and its size, one short paragraph. What was printed, what was not, and "with AI help" if true.
2. **What to measure or check first**, with the sizes picture. Its labels are the names of the variables.
3. **Print**, with the picture of the parts on the bed: how many of each, material and settings that were really used, supports.
4. **Put it together**: the GIF, the picture of the numbered steps, the steps as text. Say what to do when force is needed.
5. **Change the size**, for a parametric part: SolidWorks 2025 or newer (saved from 2027 in the 2025 format, tested only in 2027), Tools > Equations, type the sizes, Ctrl+Q. Export: expand Solid Bodies at the top of the tree, click the part, File > Save As, STL, Yes to the triangle count, "Selected bodies", because "All bodies" is preselected. Then two or more worked examples with common sizes, the limits, and which parts to print again, as plain text.

Leave out what does not apply. A fixed size says so in one sentence.

Look at his photos before use: private things in the background, people, screens, a cracked or wrongly assembled part. Crop, save anew without metadata, tell him of a fault. Without photos, the cover is a clean render, and the text calls it a render.

## Upload, only after `release.py guard`

Use Claude in Chrome, where he is signed in. Never type a password; if he is signed out, ask him to sign in.

1. Search his own models for the title. If the preview said "new page" and the model is there, stop: put its address into `printables`, preview and ask again. Edit only the address that the preview named, and delete each replaced file. The printer or slicer field stays empty.
2. Set the order of the photos last, because the form reorders them after an upload, and look at the cover.
3. Open `build/description.html` in a tab, copy all of it and paste it into the editor, so that pictures and GIF land inline. Check each picture and heading.
4. Category, tags, license; tick AI only if `ai_assisted`. Set `preview_file` as the 3D preview.
5. Publish, and compare the public page with the preview.
