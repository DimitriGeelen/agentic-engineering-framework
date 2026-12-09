===VERDICT===
format: verdict/1
task: T-5629
reviewer: reviewer-judge-t-5629-r5-claude-code-2d4238d15363:claude-code
round: 1
vote: green
failed: []

## AC1 Designer editor still renders and saves; editor and Save controls unchanged at 1024, 1440 and 1920
Vote: green
Evidence: image: .context/visual/T-5629/designer-editor@1024.png region 14,72,162,30
Location: .context/visual/T-5629/designer-editor@1024.png region 14,72,162,30
Evidence: image: .context/visual/T-5629/designer-editor@1440.png region 476,39,162,30
Location: .context/visual/T-5629/designer-editor@1440.png region 476,39,162,30
Evidence: image: .context/visual/T-5629/designer-editor@1920.png region 14,39,162,30
Location: .context/visual/T-5629/designer-editor@1920.png region 14,39,162,30
Evidence: image: .context/visual/T-5629/designer-editor@1920.png region 220,75,1380,925
Location: .context/visual/T-5629/designer-editor@1920.png region 220,75,1380,925
Evidence: image: .context/working/judge-evidence/T-5629/02-designer-app.png region 585,39,165,30
Location: .context/working/judge-evidence/T-5629/02-designer-app.png region 585,39,165,30
Evidence: "return _ok(v=v, **_ghost_report(i, minted))"
Location: web/blueprints/designer_api.py:655
Evidence: "return {}  # clean save keeps the {ok, v} shape (T-2564/T-4607 pins)"
Location: web/blueprints/designer_api.py:676
Evidence: "\"url\": \"/api/field-profile\","
Location: .context/working/judge-evidence/T-5629/05-console-before-after.json:21
Rule: criterion: "editor and Save controls render unchanged at 1024, 1440 and 1920, with no layout break and no console error that the change introduced"
Conclusion: At every width the "Save to project" and "Save" buttons and the editor canvas are fully visible, not clipped and not overlapping. The change is server-side only: it adds fields to the reply and keeps the {ok, v} shape for a clean save. The only console errors are 404s that are identical before and after bb23583f5, so the change introduced none.

## Counter-search
Searched: all three editor widths for clipped, wrapped or overlapping toolbar controls; the 01-04 judge pages; 05-console-before-after.json for any error present AFTER but not BEFORE; git show bb23583f5 for any js, html or css file; 06-after-reloaded-saved-version.png for proof that the save persisted
Found: The toolbar wraps onto 2 rows at 1024 and 1440 and onto 1 row plus Save controls at 1920, all readable and with no overlap. The before and after console logs are identical: 404s for /api/field-profile, /api/instances and /api/field-suggestions only. No client file changed. The reload shows v5 with "create the task EDITED" persisted. I could not reproduce the run because no live server was used in this review, so I judged the supplied images and logs.

## Change-my-mind
A capture at 1024, 1440 or 1920 in which the "Save" or "Save to project" button is missing, clipped or overlapped; or a console or page error that appears on the AFTER server but not on the BEFORE server.
===END===
Notes: The /designer/ghosts and /designer/corpus pages render cleanly. The 404s on /designer/ghosts and the editor routes predate this change. The 05/06 save-reload shots show /api/save returning {ok:true,v:5} and the edit persisted.
