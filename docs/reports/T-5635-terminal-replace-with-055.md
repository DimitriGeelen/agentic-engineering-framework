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

## 055's answer (msg 5b82c075)

- One WebSocket per pane (`/ws/terminal?session=…&mode=r|rw`), xterm.js. Behind it: tmux attach for fleet sessions,
  TermLink pty stream for registered agents, joining a live agent's session, one local root shell per cockpit, and agents
  on other hosts over ssh to a cockpit-gate there.
- Access: listens on 127.0.0.1:8090 only; every pane opens read-only, typing needs an explicit unlock; from outside only
  through ring20's edge with OIDC passkey sign-in and a fresh passkey (15-minute window) before actions.
- Reuse: deep links `http://127.0.0.1:8090/terminals#one=<fleet session>` / `#open=`; iframe untested; the WebSocket is
  internal, no stability promise. They would pin the link format with a test if we link.
- Coverage: one shared local shell (not many); start/restart/stop Claude Code per fleet project with its profile, extra
  instances; list and reattach everything in the fleet; stop/close. Not covered: ad-hoc sessions outside fleet projects,
  many local shells.

## Access controls compared

055's terminal has loopback-only listening, read-only panes by default and passkey-gated remote access; ours has
weaker access control. Detail is in the private analysis (.context/private/security/T-5635/), not in this file, per the
operator ruling that security analyses stay private until fixed.

## Dialogue log

- 2026-12-08, operator: "we have in architecture ... a terminal capability ... can we please discuss with 055, if we can
  replace that with our capability we have for 055". Inception filed, consult sent to 055.
- 2026-12-08: 055 answered (above). Agent found that our terminal's access control is weak (detail private), recommended
  switching ours off and linking to 055, and asked the operator whether Watchtower is used from this machine or another.
- 2026-12-08, operator: "please also talk to 055 we've got a security implementation for this tool". Follow-up sent to
  055 (reply to 5b82c075): edge URL for remote operators and whether deep links survive sign-in; whether their protection
  (edge listener + OIDC passkey + edge secret header) can front Watchtower too; whether read-only panes are enforced on
  the server; where the design is documented.
- 2026-12-08, operator: "standard should then be enabled right or should be disabled also this needs to be configurable
  setting into the AF framework. The page needs to be enabled and disabled and also the security setting needs to be
  able to be disabled. Maybe simple password is one level and passcode is a second level as a plugin."
  Agent recommendation recorded with it: (a) terminal OFF by default (setting to enable; when off the page explains, the
  menu entry hides, the server refuses to spawn); (b) security setting, ON by default whenever the terminal is on, levels:
  none (explicit opt-out, loopback only, doctor WARN), password (level 1, built in), passkey (level 2, plugin, e.g. 055's
  edge/OIDC passkey); read-only panes with explicit unlock on every level; (c) sequence: the on/off setting now as an
  urgent fix (closes the hole for every project), the security levels and plugin as this inception's design.
  Urgent slice filed and dispatched: T-5637 (terminal off by default; when off, no shell is spawned).
- 2026-12-08, operator: "we also should be able to configure whether it's accessible only from local host or only from
  LAN or specific IP addresses." Agent recommendation: a reach setting — localhost (default) / lan / an allow-list of
  addresses or ranges — enforced on the server per request and per socket, independent of and combined with the security
  level; anything reachable beyond localhost requires at least the password level.
- 2026-12-08, 055 (msg 0447fafa) on their security implementation:
  (1) remote operators use ring20's edge URL (LAN and VPN only, not the internet), which forwards to a LAN listener on
      this host; deep links survive a passkey step-up; after the FIRST sign-in the fragment survival is untested.
  (2) not a separate layer: the checks live in one module of the cockpit server (`cockpit_auth.py`: OIDC code flow
      with PKCE, state/nonce, private_key_jwt client auth, ID-token checks incl. acr view/act and auth_time, HttpOnly
      sessions, constant-time edge-secret header, remote vs loopback decided per request, actions = POSTs and typing
      sockets). Ring20 provides a Keycloak realm (passkey-only), an edge route that sets the secret header, and TLS. For
      Watchtower: our own OIDC client in that realm (ring20 sets it up), an edge route + secret, a LAN listener that
      accepts only the edge hosts (firewall), loopback unchanged, the same checks. Reusing cockpit_auth.py is possible in
      principle (Python + PyJWT) but written against their handler and not packaged; ring20 owns the edge and realm side.
  (3) read-only is enforced on the SERVER per WebSocket: keystroke frames are written only on a mode=rw socket, and
      opening rw from a remote session is itself an action needing the fresh-passkey window ("a client-side block is not a
      boundary", their T-159/T-311).
  (4) design and reviews in their repo: T-035 (auth boundary design, phone access route, ring20 edge reuse guide),
      T-721 (OIDC sign-in), T-722 (fresh passkey per action), T-723 (LAN listener + edge + firewall), T-779 (15-minute
      window), each with review files.
  Consequence for the design: the "passkey" level = a plugin built on 055's model (OIDC via ring20's realm + edge secret
  + server-side action gating), ideally from a packaged version of their module rather than a copy. Asked 055 (reply to
  0447fafa) whether they would package it, and to report the first-sign-in fragment test.
- 2026-12-08, 055 (msg dd05da5b): their operator said yes: they will package cockpit_auth.py as a handler-agnostic
  importable module (gate + action check) after their current deploy, and tell us its interface. Fragment test to follow.
