# Reviewer evidence — T-5637 AC#1

- dispatch: `judge-t-5637-r5-codex-4711f2fd4a31`
- worker kind: `codex` (vendor `openai`, model `gpt-6-astra`)
- seat: `codex`
- reviewed revision: `0d4cc0f46e0424b007247bd4d3118f04106d8cd5`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `204e2e6cc6a37c23df24cd5c31233f3b02c3122900ef6930afe73c4cc2fb835f`
- result.md sha256: `ed13593c801a324490b58c4b4752d2bc2c73b25899521c6171547ec22f649a52`

## The worker's verdict block

```
## AC1 Disabled Terminal page and Architecture menu
Vote: green
Evidence: image: .context/working/judge-evidence/T-5637/01-terminal.png region 39,184,1202,337
Location: .context/working/judge-evidence/T-5637/01-terminal.png region 39,184,1202,337
Evidence: image: .context/working/judge-evidence/T-5637/02-config.png region 0,0,180,200
Location: .context/working/judge-evidence/T-5637/02-config.png region 0,0,180,200
Evidence: image: .context/visual/T-5637/disabled@1024.png region 37,246,950,337
Location: .context/visual/T-5637/disabled@1024.png region 37,246,950,337
Evidence: image: .context/visual/T-5637/disabled@1440.png region 120,184,1200,337
Location: .context/visual/T-5637/disabled@1440.png region 120,184,1200,337
Evidence: image: .context/visual/T-5637/disabled@1920.png region 235,184,1450,337
Location: .context/visual/T-5637/disabled@1920.png region 235,184,1450,337
Evidence: image: .context/visual/T-5637/arch-menu-open@1024.png region 526,38,161,201
Location: .context/visual/T-5637/arch-menu-open@1024.png region 526,38,161,201
Evidence: image: .context/visual/T-5637/arch-menu-open@1440.png region 526,38,161,201
Location: .context/visual/T-5637/arch-menu-open@1440.png region 526,38,161,201
Evidence: image: .context/visual/T-5637/arch-menu-open@1920.png region 526,38,161,201
Location: .context/visual/T-5637/arch-menu-open@1920.png region 526,38,161,201
Rule: The page clearly says the terminal is off, shows one complete copy-pasteable cd … && bin/fw config set TERMINAL_ENABLED 1 line, has no terminal pane or error, and the Architecture menu has no Terminal entry at 1024/1440/1920.
Conclusion: All supplied Terminal screenshots show the clear disabled explanation and complete single-line command without a terminal pane or page error, and all three open menus show only Fabric, Explorer, Designer, and Sessions.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-5637
reviewer: codex
round: 1
vote: green
failed: []

## AC1 Disabled Terminal page and Architecture menu
Vote: green
Evidence: image: .context/working/judge-evidence/T-5637/01-terminal.png region 39,184,1202,337
Location: .context/working/judge-evidence/T-5637/01-terminal.png region 39,184,1202,337
Evidence: image: .context/working/judge-evidence/T-5637/02-config.png region 0,0,180,200
Location: .context/working/judge-evidence/T-5637/02-config.png region 0,0,180,200
Evidence: image: .context/visual/T-5637/disabled@1024.png region 37,246,950,337
Location: .context/visual/T-5637/disabled@1024.png region 37,246,950,337
Evidence: image: .context/visual/T-5637/disabled@1440.png region 120,184,1200,337
Location: .context/visual/T-5637/disabled@1440.png region 120,184,1200,337
Evidence: image: .context/visual/T-5637/disabled@1920.png region 235,184,1450,337
Location: .context/visual/T-5637/disabled@1920.png region 235,184,1450,337
Evidence: image: .context/visual/T-5637/arch-menu-open@1024.png region 526,38,161,201
Location: .context/visual/T-5637/arch-menu-open@1024.png region 526,38,161,201
Evidence: image: .context/visual/T-5637/arch-menu-open@1440.png region 526,38,161,201
Location: .context/visual/T-5637/arch-menu-open@1440.png region 526,38,161,201
Evidence: image: .context/visual/T-5637/arch-menu-open@1920.png region 526,38,161,201
Location: .context/visual/T-5637/arch-menu-open@1920.png region 526,38,161,201
Rule: The page clearly says the terminal is off, shows one complete copy-pasteable cd … && bin/fw config set TERMINAL_ENABLED 1 line, has no terminal pane or error, and the Architecture menu has no Terminal entry at 1024/1440/1920.
Conclusion: All supplied Terminal screenshots show the clear disabled explanation and complete single-line command without a terminal pane or page error, and all three open menus show only Fabric, Explorer, Designer, and Sessions.

## Counter-search
Searched: All eight supplied screenshots for clipped commands, unclear disabled messaging, terminal panes, page errors, hidden controls, overlapping menu items, and a Terminal menu entry.
Found: The command and explanatory card remain readable at every width; menu items are fully visible and separated; the 1024 disabled header wraps the theme control onto another row without clipping it; the 1920 open dropdown overlays part of the subtitle but leaves the disabled explanation and command unobscured; the config capture shows a rendered settings page, although its scaled text is too small for detailed value verification.

## Change-my-mind
A supplied screenshot showing a Terminal menu entry, a terminal pane, a page error, or a clipped or incomplete activation command would change this verdict.
===END===
```
