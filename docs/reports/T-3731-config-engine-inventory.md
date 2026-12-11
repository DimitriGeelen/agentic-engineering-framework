# T-3731: configuration engine and external-module currency — inventory and recommendation

Inception T-3731 (operator request 2026-10-02): new config keys should appear on the Watchtower
config page without hand work, and each external module (TermLink, Workflow Designer, LiteLLM, ...)
should show installed version, required floor, latest available and upgrade advice.

Research run 2026-12-11, read-only. Every claim below names the file or command it came from.

## 1. Where configuration lives today (IW-1)

| Store | What it holds | Evidence |
|---|---|---|
| `FW_CONFIG_REGISTRY` (bash array) | 119 keys, each `KEY\|default\|description` | `lib/config.sh:280` |
| `SETTINGS` (python list) | the same 119 keys, hand-copied | `web/blueprints/config.py:13-14` ("mirrors lib/config.sh FW_CONFIG_REGISTRY") |
| `.framework.yaml` | per-project values (27 top-level keys here) | `fw config set` writes it |
| `FW_*` environment | overrides; 479 distinct `FW_*` names appear in code, 48 of them bypass/flag names (`FW_ALLOW_*`, `FW_SKIP_*`, ...) that are not settings | grep over lib agents bin web tools |
| `policy/*.yaml` pins | Designer pin (`policy/designer-pin.yaml`, `designer-published-shas.tsv`); review backends incl. LiteLLM/OpenRouter credential paths (`policy/review-backends.yaml`) | files |
| Constants in code | TermLink version floor `VERSION_FLOOR = (0, 11, 0)` | `lib/sidecar/termlink_transport.py:52` |

**Registry ↔ page parity is already enforced.** `tests/lint/config-registry-parity.bats:10` fails when
`lib/config.sh` and `web/blueprints/config.py` disagree; today both hold the same 119 keys (checked
by script, 0 differences either way).

**Code ↔ registry is NOT enforced.** 60 distinct keys are read through `fw_config` / `fw_config_int` /
`fw_config_bool`. Three of them are not in the registry, so they are invisible on the config page, in
`fw config list`, and to `fw doctor` range checks:

| Key | Read at | Effect of being unregistered |
|---|---|---|
| `PROTECT_MASTER` | `agents/git/lib/master-guard.sh:49` | the master-merge-only guard (CLAUDE.md §Release-Train) cannot be seen or set from Watchtower |
| `TERMLINK_VANISHED_MINUTES` | `agents/termlink/termlink.sh:621, 672` | tuning knob invisible |
| `WATCHTOWER_URL` | `lib/arc.sh:944, 1093` | override invisible |

So "a new key appears by itself" fails today exactly where a key is read in code but never added to
the registry. That is a missing lint, not a missing engine.

## 2. External modules today (IW-3)

| Module | Installed version read? | Floor? | Latest / currency? | Where |
|---|---|---|---|---|
| Workflow Designer | yes (pin) | pin is the requirement | **yes**: `designer pin current with origin (newest released …)` | `agents/designer/designer.sh:488`, `policy/designer-pin.yaml` |
| TermLink | yes (`termlink --version`, printed by `fw termlink check`) | floor exists but only in code, checked at sidecar probe time, not by doctor | no | `agents/termlink/termlink.sh:418-430`, `lib/sidecar/termlink_transport.py:52, 346` |
| LiteLLM | no | no | no | only a credential path (`policy/review-backends.yaml:212`) and an `ABSENT_COMPONENTS` value (`lib/config.sh:287`) |
| Review CLIs (codex, antigravity, opencode, claude) | no | no | no | `policy/review-backends.yaml` names them as backends only |

Designer is the one module with all four facts; it is the worked example to generalise. There is no
common place that lists the modules, so `fw doctor`, audit and the config page each know a different
subset (or nothing).

## 3. Discovery options (IW-2)

1. **Static lint (recommended).** Extend `tests/lint/config-registry-parity.bats` (or a sibling) with
   a code→registry leg: every key passed to `fw_config*` (bash) or the python readers must be in
   `FW_CONFIG_REGISTRY`. A new key then cannot ship without its registry row, and the existing
   parity leg puts it on the page. Cheap, deterministic, matches how parity is already held.
2. **Runtime scan on the page.** Watchtower greps code at request time and shows unknown keys.
   Rejected: slow, shows keys with no default or description, and moves an author-time error to
   the operator.
3. **Module manifests.** Each external module publishes its own key list. Useful for modules (see
   section 4), not needed for framework keys, which the lint already covers.

## 4. Recommendation

**GO**, two build slices under the existing arc `project-shape-resilience` (O-4: install and upgrade
while preserving project-owned state), not a new arc:

- **Slice A — keys cannot hide (small).** Register `PROTECT_MASTER`, `TERMLINK_VANISHED_MINUTES` and
  `WATCHTOWER_URL` (bash registry + page list), and add the code→registry lint leg so the next
  unregistered read fails in `fw test lint`. Headline: the operator opens `/config` and sees
  `PROTECT_MASTER` with its value and source.
- **Slice B — one module registry (medium).** `policy/modules.yaml`: per module, how to read the
  installed version, the required floor, how to read the latest release (or "none"), and the upgrade
  command. Designer's existing check becomes the first entry; TermLink's floor moves from
  `termlink_transport.py` into it (the code reads it from there). `fw doctor` prints one line per
  module (installed / floor / latest / verdict) and the config page shows the same table. LiteLLM and
  the review CLIs start as "installed version only" until a latest source is named.

**Headline mechanic (IW-4):** the operator opens the Watchtower config page and sees every live
setting, including ones added since the last release, and one row per external module saying whether
it is current, below its floor, or behind the latest release, with the upgrade command.

**Not in scope:** auto-upgrading modules, network calls on page load (latest-version lookups are
cached by the doctor/cron run), and any change to how values resolve (CLI > env > file > default).

**Scope / arc choice is the operator's (IW-4):** the operator floated "maybe even a separate arc
later". The recommendation above keeps it as two slices in `project-shape-resilience`, because slice
A is a lint plus three rows and slice B touches doctor, one policy file and the config page — below
the size that justifies an arc of its own. If the operator wants module currency tracked as its own
outcome, slice B can become the anchor of a new arc instead.

## Dialogue Log

- 2026-10-02, operator request (task origin): auto-discover new config keys (framework and external
  modules TermLink, Workflow Designer, LiteLLM) onto the config surface, with version monitoring and
  currency per module; "maybe even a separate arc later".
- 2026-12-11: research run under the autonomous mandate (agent only; no operator dialogue yet). The
  scope question (IW-4) is put to the operator through the inception review, not decided here.
