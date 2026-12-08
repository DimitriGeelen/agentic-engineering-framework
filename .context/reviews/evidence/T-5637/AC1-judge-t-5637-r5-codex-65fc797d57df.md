# Reviewer evidence — T-5637 AC#1

- dispatch: `judge-t-5637-r5-codex-65fc797d57df`
- worker kind: `codex` (vendor `openai`, model `gpt-6-astra`)
- seat: `codex`
- reviewed revision: `3b0ad3c5aca65764fe5039485ab1a2eeee804657`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `95f46c764906ec800772185447590602fbbb625fb297b469e0d1ad765b078846`
- result.md sha256: `7022d8d6152258d9ead02b4b4a2db3c9fe20c8b305b45b49375df508ea4c35d5`

## The worker's verdict block

```
## AC1 The disabled Terminal page reads clearly and the menu has no Terminal entry
Vote: amber
Evidence: image: .context/working/judge-evidence/T-5637/01-terminal.png region 40,184,1200,337
Location: .context/working/judge-evidence/T-5637/01-terminal.png region 40,184,1200,337
Evidence: image: .context/working/judge-evidence/T-5637/02-config.png region 0,0,180,100
Location: .context/working/judge-evidence/T-5637/02-config.png region 0,0,180,100
Evidence: image: .context/visual/T-5637/disabled@1024.png region 0,0,1024,1000
Location: .context/visual/T-5637/disabled@1024.png region 0,0,1024,1000
Evidence: image: .context/visual/T-5637/disabled@1440.png region 0,0,1440,1000
Location: .context/visual/T-5637/disabled@1440.png region 0,0,1440,1000
Evidence: image: .context/visual/T-5637/disabled@1920.png region 0,0,1920,1000
Location: .context/visual/T-5637/disabled@1920.png region 0,0,1920,1000
Rule: The disabled page must clearly state that the terminal is off, display one complete activation command, show no terminal pane or error, and have no Terminal entry in the Architecture menu.
Conclusion: The screenshots establish clear disabled-page wording, one complete activation command and no terminal pane or visible page error at all three widths, but none shows the Architecture menu expanded, leaving its entries unverified.
Guidance: Supply screenshots with the Architecture menu expanded while TERMINAL_ENABLED is 0 at 1024, 1440 and 1920 pixels so the absence of Terminal and the menu layout can be checked; the existing page content is readable and unclipped, and the theme control wraps onto a separate header row at 1024 pixels without overlap.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-5637
reviewer: codex
round: 1
vote: amber
failed: [1]

## AC1 The disabled Terminal page reads clearly and the menu has no Terminal entry
Vote: amber
Evidence: image: .context/working/judge-evidence/T-5637/01-terminal.png region 40,184,1200,337
Location: .context/working/judge-evidence/T-5637/01-terminal.png region 40,184,1200,337
Evidence: image: .context/working/judge-evidence/T-5637/02-config.png region 0,0,180,100
Location: .context/working/judge-evidence/T-5637/02-config.png region 0,0,180,100
Evidence: image: .context/visual/T-5637/disabled@1024.png region 0,0,1024,1000
Location: .context/visual/T-5637/disabled@1024.png region 0,0,1024,1000
Evidence: image: .context/visual/T-5637/disabled@1440.png region 0,0,1440,1000
Location: .context/visual/T-5637/disabled@1440.png region 0,0,1440,1000
Evidence: image: .context/visual/T-5637/disabled@1920.png region 0,0,1920,1000
Location: .context/visual/T-5637/disabled@1920.png region 0,0,1920,1000
Rule: The disabled page must clearly state that the terminal is off, display one complete activation command, show no terminal pane or error, and have no Terminal entry in the Architecture menu.
Conclusion: The screenshots establish clear disabled-page wording, one complete activation command and no terminal pane or visible page error at all three widths, but none shows the Architecture menu expanded, leaving its entries unverified.
Guidance: Supply screenshots with the Architecture menu expanded while TERMINAL_ENABLED is 0 at 1024, 1440 and 1920 pixels so the absence of Terminal and the menu layout can be checked; the existing page content is readable and unclipped, and the theme control wraps onto a separate header row at 1024 pixels without overlap.

## Counter-search
Searched: All five supplied screenshots for an expanded Architecture menu, a Terminal navigation entry, clipped command text, overlapping controls, terminal panes and visible page errors.
Found: Architecture remains collapsed in the supplied captures; the activation command is fully visible at every requested width, and no terminal pane or page error appears.

## Change-my-mind
Expanded Architecture-menu screenshots at the three requested widths showing all entries clearly, with no Terminal entry, clipping or overlap, would support green.
===END===
```
