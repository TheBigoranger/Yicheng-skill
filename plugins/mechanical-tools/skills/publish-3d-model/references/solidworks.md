# The parametric part

`scripts/solidworks.py` copies the part and opens the copy in a hidden SolidWorks of its own. Other SolidWorks windows belong to ethan or other agents: never attach to them, close them or end them, and do not use the SolidWorks MCP server here, which talks to his window. Run one job at a time, `release` in the background: a timeout would leave its SolidWorks behind.

1. `inspect` shows variables, bodies and features.
2. Write `build/plan.json`. Body names say what to do: `Lid`, `Nut - print 2`, `REF_Desk - do not print`. One feature folder per part.
3. `stl` in the plan: every body that is printed, with its released STL, so that each is compared.
4. Sizes to test: the smallest and largest that the text allows, and every worked example.
5. `release`, again after every save: SolidWorks writes names and paths back each time. If it ends in an RPC error, its own hidden SolidWorks crashed: run it once more.

A source older than 2025 can no longer be opened in its old version; say so in `notes`.

To build a part, on a copy:
- What a user would measure comes first in Tools > Equations, in mm, with short names. Clearances come after.
- `IIF(a<b, …)` with calculated values can take the wrong branch. Use `(x+y+abs(x-y))/2` for the larger of two. With an `IIF` already there, work its sizes out by hand for each tested size.
- Separate bodies: untick "Merge result".
- Bodies that lie side by side never overlap, so `release` cannot tell whether they still fit together. Put them together at the smallest and largest size with trimesh, or limit the text to the sizes where you did.
- Tell ethan in `notes` what was rebuilt and what differs.

Rounding: a picture may say 133 for 132.9 when the published STL still fits that thing with its play. Keep decimals that decide the fit, such as a pin pitch. Tell the reader if the file opens with the exact value.
