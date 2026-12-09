# Reviewer evidence — T-5629 AC#1

- dispatch: `judge-t-5629-r5-codex-5f51bb4486fd`
- worker kind: `codex` (vendor `openai`, model `gpt-6-astra`)
- seat: `codex`
- reviewed revision: `1b06bc22ab40de24cfe44e52711b13607876c6ec`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `8266549aa1e75f31bb8a3e55838d76d0442f3d42d6cf0339c27f5e6aa62ca34b`
- result.md sha256: `64fa8546307e6e9c5fc7ab856cdeb1abc90b7d4f9beaa1216c7e8d921a8e36e6`

## The worker's verdict block

```
## AC1 Designer renders and saves without introduced layout or console errors
Vote: green
Evidence: image: .context/visual/T-5629/designer-editor@1024.png region 0,0,1024,1000
Location: .context/visual/T-5629/designer-editor@1024.png region 0,0,1024,1000
Evidence: image: .context/visual/T-5629/designer-editor@1440.png region 0,0,1440,1000
Location: .context/visual/T-5629/designer-editor@1440.png region 0,0,1440,1000
Evidence: image: .context/visual/T-5629/designer-editor@1920.png region 0,0,1920,1000
Location: .context/visual/T-5629/designer-editor@1920.png region 0,0,1920,1000
Evidence: image: .context/working/judge-evidence/T-5629/01-designer.png region 0,0,1280,900
Location: .context/working/judge-evidence/T-5629/01-designer.png region 0,0,1280,900
Evidence: image: .context/working/judge-evidence/T-5629/02-designer-app.png region 0,0,1280,900
Location: .context/working/judge-evidence/T-5629/02-designer-app.png region 0,0,1280,900
Evidence: image: .context/working/judge-evidence/T-5629/03-designer-ghosts.png region 40,150,1200,775
Location: .context/working/judge-evidence/T-5629/03-designer-ghosts.png region 40,150,1200,775
Evidence: image: .context/working/judge-evidence/T-5629/04-designer-corpus.png region 34,130,1028,1765
Location: .context/working/judge-evidence/T-5629/04-designer-corpus.png region 34,130,1028,1765
Evidence: image: .context/working/judge-evidence/T-5629/05-after-edited-before-save.png region 400,236,1024,90
Location: .context/working/judge-evidence/T-5629/05-after-edited-before-save.png region 400,236,1024,90
Evidence: image: .context/working/judge-evidence/T-5629/05b-after-save-note-modal.png region 490,379,460,243
Location: .context/working/judge-evidence/T-5629/05b-after-save-note-modal.png region 490,379,460,243
Evidence: image: .context/working/judge-evidence/T-5629/06-after-reloaded-saved-version.png region 400,0,1024,326
Location: .context/working/judge-evidence/T-5629/06-after-reloaded-saved-version.png region 400,0,1024,326
Evidence: "error: Failed to load resource: the server responded with a status of 404 (NOT FOUND)"
Location: .context/working/judge-evidence/T-5629/05-console-before-after.json:7-138
Evidence: "create the task EDITED"
Location: .context/working/judge-evidence/T-5629/05-console-before-after.json:151
Rule: The restated criterion requires the editor and Save controls to render unchanged at 1024, 1440 and 1920, successful saving, and no console error introduced by the change.
Conclusion: Both Save controls remain visible, unobstructed and unclipped at all three widths, the editor renders with intact panels, the save dialog and reloaded v5 show the retained edit, and the recorded before/after console errors match.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-5629
reviewer: codex
round: 1
vote: green
failed: []

## AC1 Designer renders and saves without introduced layout or console errors
Vote: green
Evidence: image: .context/visual/T-5629/designer-editor@1024.png region 0,0,1024,1000
Location: .context/visual/T-5629/designer-editor@1024.png region 0,0,1024,1000
Evidence: image: .context/visual/T-5629/designer-editor@1440.png region 0,0,1440,1000
Location: .context/visual/T-5629/designer-editor@1440.png region 0,0,1440,1000
Evidence: image: .context/visual/T-5629/designer-editor@1920.png region 0,0,1920,1000
Location: .context/visual/T-5629/designer-editor@1920.png region 0,0,1920,1000
Evidence: image: .context/working/judge-evidence/T-5629/01-designer.png region 0,0,1280,900
Location: .context/working/judge-evidence/T-5629/01-designer.png region 0,0,1280,900
Evidence: image: .context/working/judge-evidence/T-5629/02-designer-app.png region 0,0,1280,900
Location: .context/working/judge-evidence/T-5629/02-designer-app.png region 0,0,1280,900
Evidence: image: .context/working/judge-evidence/T-5629/03-designer-ghosts.png region 40,150,1200,775
Location: .context/working/judge-evidence/T-5629/03-designer-ghosts.png region 40,150,1200,775
Evidence: image: .context/working/judge-evidence/T-5629/04-designer-corpus.png region 34,130,1028,1765
Location: .context/working/judge-evidence/T-5629/04-designer-corpus.png region 34,130,1028,1765
Evidence: image: .context/working/judge-evidence/T-5629/05-after-edited-before-save.png region 400,236,1024,90
Location: .context/working/judge-evidence/T-5629/05-after-edited-before-save.png region 400,236,1024,90
Evidence: image: .context/working/judge-evidence/T-5629/05b-after-save-note-modal.png region 490,379,460,243
Location: .context/working/judge-evidence/T-5629/05b-after-save-note-modal.png region 490,379,460,243
Evidence: image: .context/working/judge-evidence/T-5629/06-after-reloaded-saved-version.png region 400,0,1024,326
Location: .context/working/judge-evidence/T-5629/06-after-reloaded-saved-version.png region 400,0,1024,326
Evidence: "error: Failed to load resource: the server responded with a status of 404 (NOT FOUND)"
Location: .context/working/judge-evidence/T-5629/05-console-before-after.json:7-138
Evidence: "create the task EDITED"
Location: .context/working/judge-evidence/T-5629/05-console-before-after.json:151
Rule: The restated criterion requires the editor and Save controls to render unchanged at 1024, 1440 and 1920, successful saving, and no console error introduced by the change.
Conclusion: Both Save controls remain visible, unobstructed and unclipped at all three widths, the editor renders with intact panels, the save dialog and reloaded v5 show the retained edit, and the recorded before/after console errors match.

## Counter-search
Searched: Every supplied screenshot for missing controls, toolbar overlap, broken panels and save failure; the console comparison for additional after-change errors.
Found: At 1024 the toolbar wraps to three rows with Save to project and Save fully visible; at 1440 and 1920 both controls remain fully visible on the second row; the canvas extends beyond its viewport, and connector labels become more crowded after reload, but neither shows a broken editor layout or obstructed Save control; the recorded editor errors are the same field-profile, field-suggestions and applicable instances 404s before and after, while the save returns HTTP 200 and version 5.

## Change-my-mind
A supplied capture showing either Save control clipped or obscured at a required width, a reload losing the edited name, or a console comparison showing an error introduced by this change would change this vote.
===END===
```
