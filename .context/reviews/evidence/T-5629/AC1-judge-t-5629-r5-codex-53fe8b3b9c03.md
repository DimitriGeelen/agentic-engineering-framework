# Reviewer evidence — T-5629 AC#1

- dispatch: `judge-t-5629-r5-codex-53fe8b3b9c03`
- worker kind: `codex` (vendor `openai`, model `gpt-6-astra`)
- seat: `codex`
- reviewed revision: `29ede7f756eea0397a2997dce6447f485cfad766`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `adce8e7330a20f27655516b2a59f6eb0f2b182df2deb9a54bac637981d2049b3`
- result.md sha256: `1769f0fd3643fa317e8e42998a55e02c2b57fa33bc3b89eb8de144280529abae`

## The worker's verdict block

```
## AC1 Designer rendering and Save controls
Vote: amber
Evidence: image: .context/working/judge-evidence/T-5629/01-designer.png region 0,0,1280,900
Location: .context/working/judge-evidence/T-5629/01-designer.png region 0,0,1280,900
Evidence: image: .context/working/judge-evidence/T-5629/02-designer-ghosts.png region 0,0,1280,1086
Location: .context/working/judge-evidence/T-5629/02-designer-ghosts.png region 0,0,1280,1086
Evidence: image: .context/working/judge-evidence/T-5629/03-designer-app.png region 0,0,1280,900
Location: .context/working/judge-evidence/T-5629/03-designer-app.png region 0,0,1280,900
Evidence: image: .context/working/judge-evidence/T-5629/04-designer-corpus.png region 0,0,1095,2048
Location: .context/working/judge-evidence/T-5629/04-designer-corpus.png region 0,0,1095,2048
Evidence: image: .context/visual/T-5629/designer-editor@1024.png region 0,0,1024,1000
Location: .context/visual/T-5629/designer-editor@1024.png region 0,0,1024,1000
Evidence: image: .context/visual/T-5629/designer-editor@1440.png region 0,0,1440,1000
Location: .context/visual/T-5629/designer-editor@1440.png region 0,0,1440,1000
Evidence: image: .context/visual/T-5629/designer-editor@1920.png region 0,0,1920,1000
Location: .context/visual/T-5629/designer-editor@1920.png region 0,0,1920,1000
Rule: Editor and Save controls render unchanged at 1024, 1440 and 1920, with no layout break or console error introduced by the change.
Conclusion: All seven images render coherently and both Save controls remain visible and unobstructed at every required width, but the reported editor 404 errors remain unattributed and the images do not demonstrate a completed save.
Guidance: Provide the failed resource URLs and before-change console evidence establishing whether the two 404 errors on each editor route predate this change, plus evidence of a successful save and reload; no visual correction to the Save controls is indicated.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-5629
reviewer: codex
round: 1
vote: amber
failed: [1]

## AC1 Designer rendering and Save controls
Vote: amber
Evidence: image: .context/working/judge-evidence/T-5629/01-designer.png region 0,0,1280,900
Location: .context/working/judge-evidence/T-5629/01-designer.png region 0,0,1280,900
Evidence: image: .context/working/judge-evidence/T-5629/02-designer-ghosts.png region 0,0,1280,1086
Location: .context/working/judge-evidence/T-5629/02-designer-ghosts.png region 0,0,1280,1086
Evidence: image: .context/working/judge-evidence/T-5629/03-designer-app.png region 0,0,1280,900
Location: .context/working/judge-evidence/T-5629/03-designer-app.png region 0,0,1280,900
Evidence: image: .context/working/judge-evidence/T-5629/04-designer-corpus.png region 0,0,1095,2048
Location: .context/working/judge-evidence/T-5629/04-designer-corpus.png region 0,0,1095,2048
Evidence: image: .context/visual/T-5629/designer-editor@1024.png region 0,0,1024,1000
Location: .context/visual/T-5629/designer-editor@1024.png region 0,0,1024,1000
Evidence: image: .context/visual/T-5629/designer-editor@1440.png region 0,0,1440,1000
Location: .context/visual/T-5629/designer-editor@1440.png region 0,0,1440,1000
Evidence: image: .context/visual/T-5629/designer-editor@1920.png region 0,0,1920,1000
Location: .context/visual/T-5629/designer-editor@1920.png region 0,0,1920,1000
Rule: Editor and Save controls render unchanged at 1024, 1440 and 1920, with no layout break or console error introduced by the change.
Conclusion: All seven images render coherently and both Save controls remain visible and unobstructed at every required width, but the reported editor 404 errors remain unattributed and the images do not demonstrate a completed save.
Guidance: Provide the failed resource URLs and before-change console evidence establishing whether the two 404 errors on each editor route predate this change, plus evidence of a successful save and reload; no visual correction to the Save controls is indicated.

## Counter-search
Searched: All seven supplied images, including toolbar wrapping, Save button bounds, canvas boundaries, palette, inspector, and the supplied browser-error summary.
Found: At 1024 the toolbar wraps to three rows with Save controls intact; at 1440 and 1920 it occupies two rows with both controls intact. Canvas content extends beyond the visible viewport at every width, including the 1280 editor capture, without overlapping the toolbar or inspector controls. Ghosts and corpus render coherently. The browser summary reports two 404 errors on both /designer and /designer/app without identifying their URLs or origin. /api was not captured; no conclusion about that page is drawn.

## Change-my-mind
A successful editor save followed by reload preserving the saved change, together with resource-level console comparison showing that the reported 404 errors predate this revision and no new console errors occurred, would support green.
===END===
```
