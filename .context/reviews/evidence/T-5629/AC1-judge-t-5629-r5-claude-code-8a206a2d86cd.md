===VERDICT===
format: verdict/1
task: T-5629
reviewer: claude-code
round: 1
vote: amber
failed: [1]

## AC1 Designer editor still renders and saves after the change
Vote: amber
Evidence: image: .context/visual/T-5629/designer-editor@1024.png region 0,0,1024,110
Location: .context/visual/T-5629/designer-editor@1024.png region 0,0,1024,110
Evidence: image: .context/visual/T-5629/designer-editor@1440.png region 0,0,1440,75
Location: .context/visual/T-5629/designer-editor@1440.png region 0,0,1440,75
Evidence: image: .context/visual/T-5629/designer-editor@1920.png region 0,0,1920,75
Location: .context/visual/T-5629/designer-editor@1920.png region 0,0,1920,75
Evidence: image: .context/visual/T-5629/designer-editor@1920.png region 220,75,1380,925
Location: .context/visual/T-5629/designer-editor@1920.png region 220,75,1380,925
Evidence: "console: Failed to load resource: the server responded with a status of 404 (NOT FOUND)"
Location: .context/working/judge-evidence/T-5629/capture-notes.json:5
Evidence: "4 passed in 1.10s"
Location: command: python3 -m pytest -q -p no:cacheprovider tests/web/test_t5629_save_reports_ghosts.py
Rule: criterion Expected: "Editor and Save controls render unchanged; no layout break or console error"
Conclusion: The editor renders a loaded map with Save and Save to project visible and unclipped at 1024, 1440 and 1920, and the save reply tests pass, but every captured page logs one 404 console error, so the literal "no console error" clause is not met even though the diff (save() reply only) cannot have caused it.
Guidance: Rendering is fine at all three widths and the tests show the save path works. Two things stand in the way of green. (1) The criterion says "no console error", but /designer, /designer/app, /designer/ghosts and /designer/corpus each log one 404. The producer says these are /api/instances?template=investigate and /api/field-profile and that they come from before this change. The diff of bb23583f5 supports this: it touches only save()'s reply and no route, and field-profile is not in designer_api.py before the change either. But the 404 also appears on the non-editor pages ghosts and corpus, so it may be a third resource, and no baseline capture or network trace was supplied. Either supply a capture-notes or network trace from the commit before bb23583f5 that shows the same 404, or accept the restatement below. (2) No image shows a save happening. Saving is only evidenced by the tests, and /api was not captured.
  PROPOSED RESTATEMENT: The designer editor still renders and saves after the change (the save reply gained fields only): editor and Save controls render unchanged at 1024, 1440 and 1920, with no layout break and no console error that the change introduced
  The current evidence meets this restatement for rendering; saving is shown by tests/web/test_t5629_save_reports_ghosts.py (4 passed), not by a captured save.

## Counter-search
Searched: all three designer-editor captures for clipped or overlapping toolbar controls, the four judge-evidence captures, capture-notes.json, and the bb23583f5 diff for a route or template change
Found: no layout break. The toolbar wraps at every width, with Save on the second row at 1024 and 1920 and on the first row at 1440, which is the existing layout. The diff changes only save()'s JSON reply. The one item against the criterion is the 404 console error on every page.

## Change-my-mind
A capture or network trace from the commit before bb23583f5 that shows the same single 404 on /designer, with the operator reading "no console error" as "no new console error"; or a /designer capture with zero console errors.
===END===

Notes: the /api capture was not seen. It would show /api/health only, which says nothing about saving. Cannot reproduce: I did not re-run the browser capture. The pytest run printed "terminate called without an active exception" at interpreter exit, after the 4 tests passed.
