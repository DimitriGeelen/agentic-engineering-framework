===VERDICT===
format: verdict/1
task: T-5629
reviewer: reviewer-judge-t-5629-r5-claude-code-e3d154bb518e:claude-code
round: 1
vote: not-evaluated
failed: [1]

## AC1 Designer editor still renders and saves; Save controls unchanged at 1024, 1440, 1920
Vote: not-evaluated
Evidence: image: .context/visual/T-5629/designer-editor@1024.png region 14,72,162,30
Location: .context/visual/T-5629/designer-editor@1024.png region 14,72,162,30
Evidence: image: .context/visual/T-5629/designer-editor@1440.png region 476,39,162,30
Location: .context/visual/T-5629/designer-editor@1440.png region 476,39,162,30
Evidence: image: .context/visual/T-5629/designer-editor@1920.png region 14,39,162,30
Location: .context/visual/T-5629/designer-editor@1920.png region 14,39,162,30
Evidence: image: .context/working/judge-evidence/T-5629/03-designer-app.png region 585,39,165,30
Location: .context/working/judge-evidence/T-5629/03-designer-app.png region 585,39,165,30
Evidence: "return _ok(v=v, **_ghost_report(i, minted))"
Location: web/blueprints/designer_api.py:655
Evidence: "return {}  # clean save keeps the {ok, v} shape (T-2564/T-4607 pins)"
Location: web/blueprints/designer_api.py:677
Rule: criterion: "editor and Save controls render unchanged at 1024, 1440 and 1920, with no layout break and no console error that the change introduced"
Conclusion: At all three widths the editor canvas, palette, inspector and the "Save to project"/"Save" buttons render whole and unclipped in the toolbar (wrapping to a second row as the toolbar always does), and the change only adds fields to the POST save reply, so it cannot cause the two load-time 404s the capture recorded.
Guidance: The ledger treats /api as a required page and it was not captured (/api answers HTTP 404; /api/health renders only as a fragment). Not seeing it means I cannot record green. On the images I did see, the criterion holds: Save and Save to project render unclipped at 1024, 1440 and 1920, and the change touches only the save() reply. A seat whose capture includes /api, or a capture plan that drops /api for this criterion, can confirm.

## Counter-search
Searched: all three designer-editor shots for clipped, overlapping or missing toolbar controls; the 4 judge-evidence pages; capture-notes.json for console errors; the bb23583f5 diff for template, JS or route changes; a live probe of /favicon.ico
Found: the toolbar wraps differently at each width (expected responsive reflow, controls all visible); the 2 404s on /designer and /designer/app happen at page load, and /favicon.ico answers 404 live; the diff only touches the save() reply in designer_api.py (plus corpus_spec and tests), with no template, JS or GET-route changes

## Change-my-mind
A 404 or JS error from a URL that bb23583f5 added or changed, or a shot where the Save or Save to project button is clipped or overlaps another control.
===END===

Notes: cannot reproduce a live save (read-only reviewer). The record command refused green: required page '/api' has no verified screenshot (/api: HTTP 404).
