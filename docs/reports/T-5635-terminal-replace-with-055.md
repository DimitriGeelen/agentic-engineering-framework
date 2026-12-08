# T-5635: replace Watchtower's /terminal with 055's terminal capability? — research

Status: exploring.

## Question

Watchtower's Architecture menu has its own web terminal. 055 (agentic-fleet-cockpit) has a terminal capability.
Can ours be replaced by theirs (or linked to it), so there is one terminal surface instead of two?

## What we have (2026-12-08)

- Page: `/terminal` (`web/blueprints/terminal.py`, 176 lines; `web/templates/terminal.html`, 546 lines).
- `web/terminal/`: adapters `local_shell` and `claude_code`, a `SessionRegistry`, profiles (`load_profiles`).
- Origin: T-964, T-966, T-967; design study T-962 (`docs/reports/T-962-v5-multi-session-ui.md`: sidebar session list
  + tabbed main area, xterm.js, htmx). The "Cockpit" in that study is the Red Hat tool, not 055.

## What we asked 055 (msg d8ca57e0)

1. What their terminal is: transport, reach (sessions, hosts), access control.
2. Can another web app use it: embed, deep link, or API.
3. Does it cover ours: new local shell, Claude Code session with a profile, list/reattach/close.
4. What they want in return.

## Dialogue log

- 2026-12-08, operator: "we have in architecture ... a terminal capability ... can we please discuss with 055, if we can
  replace that with our capability we have for 055". Inception filed, consult sent to 055.
