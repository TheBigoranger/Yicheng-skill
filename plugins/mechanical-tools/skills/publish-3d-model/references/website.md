# The website entry

English in `src/data/3Dmodels.ts`, Chinese in `src/i18n/data/models.ts` (`modelTexts`, and `tags` for a new tag). Titles stay English on both. Copy the shape of the newest entry. A change to the viewer or the page is a visual change: 3 candidates first, and the other assemblies must still work.

- `public/3Dmodels/<Name>_<Part>.STL`: one per part, centred on 0,0,0, print face down; `<Name>.STL` for a single model. The SLDPRT gets the name of the main entry.
- `<Name>_Assembly`: `parts` in CAD coordinates, from `solidworks.py place`. The page lists the part files under it, plays it from apart to assembled, and offers a replay; check that it does.
- `turn` stands the model as in use (Y is up), with the side that shows how it works to the front. Do not copy it from another entry.
- `image`: the sizes picture as WebP, about 1200 px wide.
- `modelLinks`: `https://www.printables.com/model/PENDING` until the listing is live.
- The description says what it is for, its size, what was printed and what was not, and "with the help of AI" / "AI 辅助" where true.

The real way in, for each part, in CAD axes: `explode` is where it starts, `via` are stops on the way (one step each, the same stop twice waits), `step` is when it starts, `pitch` turns a right-hand screw. Lift a part over what is in its way before it moves sideways. A screw starts outside its nut and turns in. When `motion.py` fails, change the way in, not the limit.

A snap arm bends. Cut it from its part as a mesh of its own in `motion/`, in the frame of the whole centred part, name it in `mesh`, and lean it in on the way. Hooks with preload still overlap when closed: move the arm by that amount. Only if that does not work, use `allow`.

Tests: `tests/cad-topology.test.mjs` holds sizes of the files. Add the new ones, and the entry to the list in `tests/e2e/i18n-site.spec.ts`. Put every file in place before `release.py test`.
