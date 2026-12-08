# Reviewer evidence — T-5638 AC#1

- dispatch: `judge-t-5638-r5-antigravity-3d364d60f15e`
- worker kind: `antigravity` (vendor `google`, model `worker default`)
- seat: `antigravity`
- reviewed revision: `da58ffe29fe974a40ab1abfcbdfcc0c989f9c483`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `8b706e7fa0ef17b13b50b7a0efd903f458ce8763b7860d44cb1131c639270b9e`
- result.md sha256: `1047e0f6d4f229f941e014b4d8e9239b70663dc43259d9e5130f1807f988821f`

## The worker's verdict block

```
## AC1 Disabled Terminal page shows no pin star and keeps its breadcrumb; top bar shows no Terminal pin
Vote: not-evaluated
Evidence: image: .context/working/judge-evidence/T-5638/01-terminal.png region 0,0,900,220
Location: .context/working/judge-evidence/T-5638/01-terminal.png region 0,0,900,220
Evidence: image: .context/working/judge-evidence/T-5638/02-tasks.png region 0,0,900,120
Location: .context/working/judge-evidence/T-5638/02-tasks.png region 0,0,900,120
Evidence: image: .context/working/judge-evidence/T-5638/03-settings.png region 0,0,900,120
Location: .context/working/judge-evidence/T-5638/03-settings.png region 0,0,900,120
Evidence: image: .context/working/judge-evidence/T-5638/04-settings.png region 0,0,900,120
Location: .context/working/judge-evidence/T-5638/04-settings.png region 0,0,900,120
Evidence: image: .context/working/judge-evidence/T-5638/05-settings-appearance.png region 0,0,900,120
Location: .context/working/judge-evidence/T-5638/05-settings-appearance.png region 0,0,900,120
Evidence: image: .context/visual/T-5638/disabled-terminal@1024.png region 0,0,1024,250
Location: .context/visual/T-5638/disabled-terminal@1024.png region 0,0,1024,250
Evidence: image: .context/visual/T-5638/disabled-terminal@1440.png region 0,0,1440,220
Location: .context/visual/T-5638/disabled-terminal@1440.png region 0,0,1440,220
Evidence: image: .context/visual/T-5638/disabled-terminal@1920.png region 0,0,1920,220
Location: .context/visual/T-5638/disabled-terminal@1920.png region 0,0,1920,220
Evidence: "return set() if terminal_enabled() else {ENDPOINT}"
Location: web/blueprints/settings.py:169
Evidence: "hidden = _hidden_pin_endpoints()"
Location: web/blueprints/settings.py:216
Evidence: "if endpoint not in valid or endpoint in _hidden_pin_endpoints():"
Location: web/blueprints/settings.py:271
Rule: criterion: Breadcrumb reads 'Architecture › Terminal' with no pin star at its right; neither page shows a Terminal pin in the top bar; layout as before at 1024/1440/1920 (and brief rule: read every visual evidence screenshot; return not-evaluated if images cannot be opened)
Conclusion: cannot view .context/visual/T-5638/top-bar@1024.png, .context/visual/T-5638/top-bar@1440.png, and .context/visual/T-5638/top-bar@1920.png because their pixel heights (38951, 38556, and 38548 px) exceed this seat's 32768 px PNG dimension limit, so the /tasks top-bar visual evidence at 1024/1440/1920 px could not be evaluated even though the 8 viewable screenshots and the pin-gating code satisfy the disabled Terminal page and top-bar checks.
Guidance: cannot view .context/visual/T-5638/top-bar@1024.png (1024x38951), .context/visual/T-5638/top-bar@1440.png (1440x38556), or .context/visual/T-5638/top-bar@1920.png (1920x38548) due to the 32768 px PNG dimension limit; re-capture those three /tasks top-bar shots cropped to the viewport or <= 16000 px height (or route this criterion to a reviewer seat that can read >32768 px tall PNGs).
```

## The worker's full output (result.md)

```
### Review Notes (T-5638, seat `antigravity`)

- **Viewable screenshots checked (8 of 11):**
  - [01-terminal.png](file:///tmp/tl-dispatch/judge-t-5638-r5-antigravity-3d364d60f15e/tree/.context/working/judge-evidence/T-5638/01-terminal.png) and [disabled-terminal@1024.png](file:///tmp/tl-dispatch/judge-t-5638-r5-antigravity-3d364d60f15e/tree/.context/visual/T-5638/disabled-terminal@1024.png), [disabled-terminal@1440.png](file:///tmp/tl-dispatch/judge-t-5638-r5-antigravity-3d364d60f15e/tree/.context/visual/T-5638/disabled-terminal@1440.png), [disabled-terminal@1920.png](file:///tmp/tl-dispatch/judge-t-5638-r5-antigravity-3d364d60f15e/tree/.context/visual/T-5638/disabled-terminal@1920.png): breadcrumb reads `Architecture › Terminal` with no pin star at its right, and the top bar shows no Terminal pin. (At 1024 px in `disabled-terminal@1024.png`, the theme-toggle moon icon wraps onto a second nav line; this comes from pre-existing `base.html` nav markup not modified by T-5638.)
  - [02-tasks.png](file:///tmp/tl-dispatch/judge-t-5638-r5-antigravity-3d364d60f15e/tree/.context/working/judge-evidence/T-5638/02-tasks.png), [03-settings.png](file:///tmp/tl-dispatch/judge-t-5638-r5-antigravity-3d364d60f15e/tree/.context/working/judge-evidence/T-5638/03-settings.png), [04-settings.png](file:///tmp/tl-dispatch/judge-t-5638-r5-antigravity-3d364d60f15e/tree/.context/working/judge-evidence/T-5638/04-settings.png), [05-settings-appearance.png](file:///tmp/tl-dispatch/judge-t-5638-r5-antigravity-3d364d60f15e/tree/.context/working/judge-evidence/T-5638/05-settings-appearance.png): top bar shows no Terminal pin. `02-tasks.png` is capped at 16,000 px height at a single width and is too tall/narrow to inspect 1024/1440/1920 px layouts.
- **Unviewable screenshots (3 of 11):**
  - `.context/visual/T-5638/top-bar@1024.png` — `read_file` failed: `dimensions 1024x38951 exceed 32768 dimension limit`
  - `.context/visual/T-5638/top-bar@1440.png` — `read_file` failed: `dimensions 1440x38556 exceed 32768 dimension limit`
  - `.context/visual/T-5638/top-bar@1920.png` — `read_file` failed: `dimensions 1920x38548 exceed 32768 dimension limit`
- **Source inspection:** [settings.py](file:///tmp/tl-dispatch/judge-t-5638-r5-antigravity-3d364d60f15e/tree/web/blueprints/settings.py#L161-L274), [terminal_gate.py](file:///tmp/tl-dispatch/judge-t-5638-r5-antigravity-3d364d60f15e/tree/web/terminal_gate.py#L1-L48), [shared.py](file:///tmp/tl-dispatch/judge-t-5638-r5-antigravity-3d364d60f15e/tree/web/shared.py#L265-L295), [_breadcrumb.html](file:///tmp/tl-dispatch/judge-t-5638-r5-antigravity-3d364d60f15e/tree/web/templates/_breadcrumb.html#L1-L15), and [_pins.html](file:///tmp/tl-dispatch/judge-t-5638-r5-antigravity-3d364d60f15e/tree/web/templates/_pins.html#L1-L13) consistently hide `terminal.terminal_page` from `pin_state_for()`, `_pinned_items()`, and `_toggle_pin()` while `TERMINAL_ENABLED` is `0`, while preserving the `Architecture › Terminal` breadcrumb. Because the three `top-bar@{1024,1440,1920}.png` screenshots cannot be opened in this seat, AC1 must be marked `not-evaluated` per T-3986.

===VERDICT===
format: verdict/1
task: T-5638
reviewer: antigravity
round: 1
vote: not-evaluated
failed: [1]

## AC1 Disabled Terminal page shows no pin star and keeps its breadcrumb; top bar shows no Terminal pin
Vote: not-evaluated
Evidence: image: .context/working/judge-evidence/T-5638/01-terminal.png region 0,0,900,220
Location: .context/working/judge-evidence/T-5638/01-terminal.png region 0,0,900,220
Evidence: image: .context/working/judge-evidence/T-5638/02-tasks.png region 0,0,900,120
Location: .context/working/judge-evidence/T-5638/02-tasks.png region 0,0,900,120
Evidence: image: .context/working/judge-evidence/T-5638/03-settings.png region 0,0,900,120
Location: .context/working/judge-evidence/T-5638/03-settings.png region 0,0,900,120
Evidence: image: .context/working/judge-evidence/T-5638/04-settings.png region 0,0,900,120
Location: .context/working/judge-evidence/T-5638/04-settings.png region 0,0,900,120
Evidence: image: .context/working/judge-evidence/T-5638/05-settings-appearance.png region 0,0,900,120
Location: .context/working/judge-evidence/T-5638/05-settings-appearance.png region 0,0,900,120
Evidence: image: .context/visual/T-5638/disabled-terminal@1024.png region 0,0,1024,250
Location: .context/visual/T-5638/disabled-terminal@1024.png region 0,0,1024,250
Evidence: image: .context/visual/T-5638/disabled-terminal@1440.png region 0,0,1440,220
Location: .context/visual/T-5638/disabled-terminal@1440.png region 0,0,1440,220
Evidence: image: .context/visual/T-5638/disabled-terminal@1920.png region 0,0,1920,220
Location: .context/visual/T-5638/disabled-terminal@1920.png region 0,0,1920,220
Evidence: "return set() if terminal_enabled() else {ENDPOINT}"
Location: web/blueprints/settings.py:169
Evidence: "hidden = _hidden_pin_endpoints()"
Location: web/blueprints/settings.py:216
Evidence: "if endpoint not in valid or endpoint in _hidden_pin_endpoints():"
Location: web/blueprints/settings.py:271
Rule: criterion: Breadcrumb reads 'Architecture › Terminal' with no pin star at its right; neither page shows a Terminal pin in the top bar; layout as before at 1024/1440/1920 (and brief rule: read every visual evidence screenshot; return not-evaluated if images cannot be opened)
Conclusion: cannot view .context/visual/T-5638/top-bar@1024.png, .context/visual/T-5638/top-bar@1440.png, and .context/visual/T-5638/top-bar@1920.png because their pixel heights (38951, 38556, and 38548 px) exceed this seat's 32768 px PNG dimension limit, so the /tasks top-bar visual evidence at 1024/1440/1920 px could not be evaluated even though the 8 viewable screenshots and the pin-gating code satisfy the disabled Terminal page and top-bar checks.
Guidance: cannot view .context/visual/T-5638/top-bar@1024.png (1024x38951), .context/visual/T-5638/top-bar@1440.png (1440x38556), or .context/visual/T-5638/top-bar@1920.png (1920x38548) due to the 32768 px PNG dimension limit; re-capture those three /tasks top-bar shots cropped to the viewport or <= 16000 px height (or route this criterion to a reviewer seat that can read >32768 px tall PNGs).

## Counter-search
Searched: all 5 rendered-page screenshots in .context/working/judge-evidence/T-5638/, all 6 visual-evidence screenshots in .context/visual/T-5638/, and web/blueprints/settings.py, web/terminal_gate.py, web/shared.py, web/templates/base.html, web/templates/_breadcrumb.html, and web/templates/_pins.html to check whether /tasks at 1024/1440/1920 px could be verified without the unreadable PNGs or whether any defect existed in the viewable shots.
Found: the 8 viewable screenshots show the expected 'Architecture › Terminal' breadcrumb with no pin star and no Terminal pin in the top bar, and settings.py hides terminal.terminal_page pins cleanly when TERMINAL_ENABLED=0; however, 02-tasks.png is a single 16000 px tall default-width capture that does not cover 1024/1440/1920 px, and all three top-bar@{1024,1440,1920}.png files failed to open with a 32768 px dimension limit error.

## Change-my-mind
Readable captures of .context/visual/T-5638/top-bar@1024.png, .context/visual/T-5638/top-bar@1440.png, and .context/visual/T-5638/top-bar@1920.png (each <= 32768 px tall, e.g. viewport-only or top-bar crops of /tasks) that open in read_file and show /tasks at 1024, 1440, and 1920 px with no Terminal pin in the top bar and layout intact.
===END===

Summary: 0 green, 0 amber, 0 red, 0 escalate, 1 not-evaluated
```
