# Reviewer evidence — T-5629 AC#1

- dispatch: `judge-t-5629-r5-antigravity-23b9d2c70473`
- worker kind: `antigravity` (vendor `google`, model `worker default`)
- seat: `antigravity`
- reviewed revision: `1b06bc22ab40de24cfe44e52711b13607876c6ec`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `78b9d3d37f4177a0efd2d3eb3c3545135e7670fc1b831136a3ff53e1f3ac22cd`
- result.md sha256: `5802bf82d24bed3443aab75214ffb35160551b28c2b54e45128a07856468695d`

## The worker's verdict block

```
## AC1 The designer editor still renders and saves after the change (the save reply gained fields only): editor and Save controls render unchanged at 1024, 1440 and 1920, with no layout break and no console error that the change introduced
Vote: green
Evidence: "return _ok(v=v, _ghost_report(i, minted))"
Location: web/blueprints/designer_api.py:655
Evidence: "return {}  # clean save keeps the {ok, v} shape (T-2564/T-4607 pins)"
Location: web/blueprints/designer_api.py:676
Evidence: image: .context/visual/T-5629/designer-editor@1024.png region 10,68,180,40
Location: .context/visual/T-5629/designer-editor@1024.png region 10,68,180,40
Evidence: image: .context/visual/T-5629/designer-editor@1440.png region 470,34,185,40
Location: .context/visual/T-5629/designer-editor@1440.png region 470,34,185,40
Evidence: image: .context/visual/T-5629/designer-editor@1920.png region 10,34,180,40
Location: .context/visual/T-5629/designer-editor@1920.png region 10,34,180,40
Evidence: image: .context/working/judge-evidence/T-5629/01-designer.png region 280,80,720,420
Location: .context/working/judge-evidence/T-5629/01-designer.png region 280,80,720,420
Evidence: image: .context/working/judge-evidence/T-5629/02-designer-app.png region 580,34,185,40
Location: .context/working/judge-evidence/T-5629/02-designer-app.png region 580,34,185,40
Evidence: image: .context/working/judge-evidence/T-5629/03-designer-ghosts.png region 30,120,500,420
Location: .context/working/judge-evidence/T-5629/03-designer-ghosts.png region 30,120,500,420
Evidence: image: .context/working/judge-evidence/T-5629/04-designer-corpus.png region 30,120,960,420
Location: .context/working/judge-evidence/T-5629/04-designer-corpus.png region 30,120,960,420
Evidence: image: .context/working/judge-evidence/T-5629/05-after-edited-before-save.png region 390,220,145,100
Location: .context/working/judge-evidence/T-5629/05-after-edited-before-save.png region 390,220,145,100
Evidence: image: .context/working/judge-evidence/T-5629/05b-after-save-note-modal.png region 485,355,470,250
Location: .context/working/judge-evidence/T-5629/05b-after-save-note-modal.png region 485,355,470,250
Evidence: image: .context/working/judge-evidence/T-5629/06-after-reloaded-saved-version.png region 640,4,60,32
Location: .context/working/judge-evidence/T-5629/06-after-reloaded-saved-version.png region 640,4,60,32
Evidence: image: .context/working/judge-evidence/T-5629/06-after-reloaded-saved-version.png region 390,220,145,100
Location: .context/working/judge-evidence/T-5629/06-after-reloaded-saved-version.png region 390,220,145,100
Evidence: "error: Failed to load resource: the server responded with a status of 404 (NOT FOUND)"
Location: .context/working/judge-evidence/T-5629/05-console-before-after.json:10
Evidence: "error: Failed to load resource: the server responded with a status of 404 (NOT FOUND)"
Location: .context/working/judge-evidence/T-5629/05-console-before-after.json:27
Evidence: "/designer/app?load=%2Fapi%2Fversion%3Fid%3Daef-task-lifecycle%26v%3D5"
Location: .context/working/judge-evidence/T-5629/05-console-before-after.json:150
Evidence: "create the task EDITED"
Location: .context/working/judge-evidence/T-5629/05-console-before-after.json:151
Rule: criterion: "The designer editor still renders and saves after the change (the save reply gained fields only): editor and Save controls render unchanged at 1024, 1440 and 1920, with no layout break and no console error that the change introduced"
Conclusion: The 1024, 1440, and 1920 editor screenshots and all four rendered-page captures show the canvas and Save / Save to project controls visible and unclipped without layout breaks, the before-and-after log shows all observed 404 console errors predate the change, and the save-and-reload screenshots and log confirm saving persists the edit from v4 to v5 after the additive reply change in designer_api, so the restated criterion is met.
```

## The worker's full output (result.md)

```
### Evidence Review — T-5629 (Panel seat: `antigravity`)

*Note: This seat is read-only and cannot reproduce live server or browser runs; all judgments below are based directly on reading the source files, the recorded before/after console and save/reload JSON log, and inspecting all ten supplied screenshots.*

1. **Change scope ([designer_api.py](file:///tmp/tl-dispatch/judge-t-5629-r5-antigravity-23b9d2c70473/tree/web/blueprints/designer_api.py#L648-L693)):** `POST /api/save` now returns `_ok(v=v, **_ghost_report(i, minted))`. For clean maps (no dangling off-page links and no newly minted ghost tasks), `_ghost_report()` returns `{}` and keeps the exact `{"ok": true, "v": N}` reply shape. When dangling links or minted tasks exist, it adds `dangling_links`, `created_tasks`, and `message`. The vendored designer bundle ([designer-pin.yaml](file:///tmp/tl-dispatch/judge-t-5629-r5-antigravity-23b9d2c70473/tree/policy/designer-pin.yaml#L19-L21)) and templates are unchanged.
2. **Visual verification across widths (1024, 1440, 1920):**
   - [designer-editor@1024.png](file:///tmp/tl-dispatch/judge-t-5629-r5-antigravity-23b9d2c70473/tree/.context/visual/T-5629/designer-editor@1024.png): Toolbar wraps cleanly into 3 rows; `↓ Save to project` and `Save` render on row 3, fully visible, reachable, unclipped, and non-overlapping. Left tool palette, center BPMN canvas (`aef-task-lifecycle`), advisory banner, `Mode: select` indicator, and right workflow properties panel all render cleanly without overlap or layout break.
   - [designer-editor@1440.png](file:///tmp/tl-dispatch/judge-t-5629-r5-antigravity-23b9d2c70473/tree/.context/visual/T-5629/designer-editor@1440.png): Toolbar wraps cleanly into 2 rows with `↓ Save to project` and `Save` visible and unclipped on row 2; palette, canvas, banner, and properties panel render cleanly with no overlap.
   - [designer-editor@1920.png](file:///tmp/tl-dispatch/judge-t-5629-r5-antigravity-23b9d2c70473/tree/.context/visual/T-5629/designer-editor@1920.png): Toolbar shows all controls unclipped (`↓ Save to project` and `Save` on row 2 left); full canvas, both lanes, palette, and properties panel render cleanly with no overlap or layout break.
3. **Rendered pages:**
   - [01-designer.png](file:///tmp/tl-dispatch/judge-t-5629-r5-antigravity-23b9d2c70473/tree/.context/working/judge-evidence/T-5629/01-designer.png): `/designer` opens the "Open project map" modal cleanly over the editor with project cards and filter box.
   - [02-designer-app.png](file:///tmp/tl-dispatch/judge-t-5629-r5-antigravity-23b9d2c70473/tree/.context/working/judge-evidence/T-5629/02-designer-app.png): `/designer/app` renders the editor with `investigate` loaded and `↓ Save to project` / `Save` visible and unclipped.
   - [03-designer-ghosts.png](file:///tmp/tl-dispatch/judge-t-5629-r5-antigravity-23b9d2c70473/tree/.context/working/judge-evidence/T-5629/03-designer-ghosts.png): `/designer/ghosts` renders the pending references ghost card (`t2584-ghost-target`), referring workflows table, and recent claims table cleanly; [designer_ghosts.html](file:///tmp/tl-dispatch/judge-t-5629-r5-antigravity-23b9d2c70473/tree/web/templates/designer_ghosts.html) is static server-rendered HTML with no `/api/save` call.
   - [04-designer-corpus.png](file:///tmp/tl-dispatch/judge-t-5629-r5-antigravity-23b9d2c70473/tree/.context/working/judge-evidence/T-5629/04-designer-corpus.png): `/designer/corpus` renders the corpus card grid cleanly with zero console errors.
4. **Console before/after & Save + Reload ([05-console-before-after.json](file:///tmp/tl-dispatch/judge-t-5629-r5-antigravity-23b9d2c70473/tree/.context/working/judge-evidence/T-5629/05-console-before-after.json)):**
   - Every editor route (`/designer`, `/designer/app`, `/designer/app?load=...`, and node selection) records the exact same pre-existing 404s (`/api/instances?template=investigate`, `/api/field-profile`, `/api/field-suggestions`) before (`bb23583f5^`) and after (`HEAD`), with zero new console or page errors.
   - Save + reload screenshots ([05-after-edited-before-save.png](file:///tmp/tl-dispatch/judge-t-5629-r5-antigravity-23b9d2c70473/tree/.context/working/judge-evidence/T-5629/05-after-edited-before-save.png), [05b-after-save-note-modal.png](file:///tmp/tl-dispatch/judge-t-5629-r5-antigravity-23b9d2c70473/tree/.context/working/judge-evidence/T-5629/05b-after-save-note-modal.png), [06-after-reloaded-saved-version.png](file:///tmp/tl-dispatch/judge-t-5629-r5-antigravity-23b9d2c70473/tree/.context/working/judge-evidence/T-5629/06-after-reloaded-saved-version.png)) and JSON log confirm `POST /api/save` returned HTTP `200` `{"ok": true, "v": 5}` and reloading `v5` displays the `v5` toolbar badge and `"create the task EDITED"` on both the canvas node and the Name property field.

```
===VERDICT===
format: verdict/1
task: T-5629
reviewer: antigravity
round: 1
vote: green
failed: []

## AC1 The designer editor still renders and saves after the change (the save reply gained fields only): editor and Save controls render unchanged at 1024, 1440 and 1920, with no layout break and no console error that the change introduced
Vote: green
Evidence: "return _ok(v=v, **_ghost_report(i, minted))"
Location: web/blueprints/designer_api.py:655
Evidence: "return {}  # clean save keeps the {ok, v} shape (T-2564/T-4607 pins)"
Location: web/blueprints/designer_api.py:676
Evidence: image: .context/visual/T-5629/designer-editor@1024.png region 10,68,180,40
Location: .context/visual/T-5629/designer-editor@1024.png region 10,68,180,40
Evidence: image: .context/visual/T-5629/designer-editor@1440.png region 470,34,185,40
Location: .context/visual/T-5629/designer-editor@1440.png region 470,34,185,40
Evidence: image: .context/visual/T-5629/designer-editor@1920.png region 10,34,180,40
Location: .context/visual/T-5629/designer-editor@1920.png region 10,34,180,40
Evidence: image: .context/working/judge-evidence/T-5629/01-designer.png region 280,80,720,420
Location: .context/working/judge-evidence/T-5629/01-designer.png region 280,80,720,420
Evidence: image: .context/working/judge-evidence/T-5629/02-designer-app.png region 580,34,185,40
Location: .context/working/judge-evidence/T-5629/02-designer-app.png region 580,34,185,40
Evidence: image: .context/working/judge-evidence/T-5629/03-designer-ghosts.png region 30,120,500,420
Location: .context/working/judge-evidence/T-5629/03-designer-ghosts.png region 30,120,500,420
Evidence: image: .context/working/judge-evidence/T-5629/04-designer-corpus.png region 30,120,960,420
Location: .context/working/judge-evidence/T-5629/04-designer-corpus.png region 30,120,960,420
Evidence: image: .context/working/judge-evidence/T-5629/05-after-edited-before-save.png region 390,220,145,100
Location: .context/working/judge-evidence/T-5629/05-after-edited-before-save.png region 390,220,145,100
Evidence: image: .context/working/judge-evidence/T-5629/05b-after-save-note-modal.png region 485,355,470,250
Location: .context/working/judge-evidence/T-5629/05b-after-save-note-modal.png region 485,355,470,250
Evidence: image: .context/working/judge-evidence/T-5629/06-after-reloaded-saved-version.png region 640,4,60,32
Location: .context/working/judge-evidence/T-5629/06-after-reloaded-saved-version.png region 640,4,60,32
Evidence: image: .context/working/judge-evidence/T-5629/06-after-reloaded-saved-version.png region 390,220,145,100
Location: .context/working/judge-evidence/T-5629/06-after-reloaded-saved-version.png region 390,220,145,100
Evidence: "error: Failed to load resource: the server responded with a status of 404 (NOT FOUND)"
Location: .context/working/judge-evidence/T-5629/05-console-before-after.json:10
Evidence: "error: Failed to load resource: the server responded with a status of 404 (NOT FOUND)"
Location: .context/working/judge-evidence/T-5629/05-console-before-after.json:27
Evidence: "/designer/app?load=%2Fapi%2Fversion%3Fid%3Daef-task-lifecycle%26v%3D5"
Location: .context/working/judge-evidence/T-5629/05-console-before-after.json:150
Evidence: "create the task EDITED"
Location: .context/working/judge-evidence/T-5629/05-console-before-after.json:151
Rule: criterion: "The designer editor still renders and saves after the change (the save reply gained fields only): editor and Save controls render unchanged at 1024, 1440 and 1920, with no layout break and no console error that the change introduced"
Conclusion: The 1024, 1440, and 1920 editor screenshots and all four rendered-page captures show the canvas and Save / Save to project controls visible and unclipped without layout breaks, the before-and-after log shows all observed 404 console errors predate the change, and the save-and-reload screenshots and log confirm saving persists the edit from v4 to v5 after the additive reply change in designer_api, so the restated criterion is met.

## Counter-search
Searched: web/blueprints/designer_api.py, web/blueprints/designer.py, web/templates/designer_ghosts.html, policy/designer-pin.yaml, .context/working/judge-evidence/T-5629/05-console-before-after.json, and all ten supplied screenshots for layout breaks, clipped Save controls, or console errors introduced by the change (cannot reproduce live server or browser runs in this read-only seat)
Found: every editor console 404 (/api/instances?template=investigate, /api/field-profile, /api/field-suggestions) matches identically between bb23583f5^ and HEAD, designer_ghosts.html renders static server HTML without calling /api/save, and save_reload tested a clean map (aef-task-lifecycle) where _ghost_report returns {} while ghost-bearing maps receive additive fields only; no layout break, control clipping, or new console error was found at 1024, 1440, or 1920

## Change-my-mind
A console or page error on an editor or save route present on HEAD that is absent on bb23583f5^, a failed /api/save or unpersisted reload on v5 (including when _ghost_report returns dangling_links, created_tasks, and message), or a 1024, 1440, or 1920 capture where the editor canvas or Save / Save to project controls are clipped, overlapping, or missing.
===END===
```

Summary: 1 green, 0 amber, 0 red, 0 escalate, 0 not-evaluated
```
