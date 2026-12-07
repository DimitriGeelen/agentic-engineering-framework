===VERDICT===
format: verdict/1
task: T-5629
reviewer: claude-code
round: 1
vote: amber
failed: [1]

## AC1 Designer editor still renders and saves after the change
Vote: amber
Evidence: image: .context/visual/T-5629/designer-editor@1920.png region 0,0,1920,1000
Location: .context/visual/T-5629/designer-editor@1920.png region 0,0,1920,1000
Evidence: image: .context/visual/T-5629/designer-editor@1024.png region 152,90,720,820
Location: .context/visual/T-5629/designer-editor@1024.png region 152,90,720,820
Evidence: image: .context/visual/T-5629/designer-editor@1440.png region 360,90,720,820
Location: .context/visual/T-5629/designer-editor@1440.png region 360,90,720,820
Evidence: image: .context/working/judge-evidence/T-5629/01-designer.png region 585,38,165,32
Location: .context/working/judge-evidence/T-5629/01-designer.png region 585,38,165,32
Evidence: "console: Failed to load resource: the server responded with a status of 404 (NOT FOUND)"
Location: .context/working/judge-evidence/T-5629/capture-notes.json:5
Rule: criterion Expected: "Editor and Save controls render unchanged; no layout break or console error", at 1024, 1440 and 1920 wide with a map loaded
Conclusion: The Save and Save to project controls render unclipped at all three widths and the canvas renders a loaded map at 1920 and 1280, but at 1024 and 1440 the Open project map modal covers the canvas so no loaded map is shown there, and the capture recorded a 404 console error on /designer, so the literal "no console error" clause is not shown met.
Guidance: (1) Name the resource that returns 404 on /designer (and on /designer/ghosts, /designer/app and /designer/corpus) and fix it, or show it is there before this change and outside its scope. The change only adds reply fields in web/blueprints/designer_api.py save(), so it probably did not cause the 404. (2) Re-capture designer-editor@1024 and @1440 with a map loaded and the Open project modal closed. (3) Show a save working, for example a Save click with its reply or toast. No image shows a save happening.

## Counter-search
Searched: all three designer-editor captures, the 01-designer and 03-designer-app captures at 1280 px, capture-notes.json, and the bb23583f5 diff of web/blueprints/designer_api.py for a cause of a layout break
Found: the diff changes only the JSON reply of save() (a clean save keeps {ok, v}), the toolbar wraps onto two rows at every width with Save still visible and unclipped, and there is no visual break. The only items against the criterion are the 404 console error and the modal covering the canvas at 1024 and 1440.

## Change-my-mind
A capture-notes record with zero console errors on /designer (or proof the 404 also appears at the commit before bb23583f5), plus 1024 and 1440 captures that show a loaded map with Save visible.
===END===

Notes: no baseline from before the change was supplied, so "unchanged" was judged against the current captures only. The toolbar wraps at 1024, 1280, 1440 and even 1920 (Save drops to a second row); this is the frontend's existing layout and the backend-only change does not touch it. /api was not captured; this criterion does not depend on it.
