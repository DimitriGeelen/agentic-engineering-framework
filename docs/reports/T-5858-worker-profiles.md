# T-5858 — Per-dispatch worker profiles for TermLink workers

Status: exploring (operator request 2026-12-24). Research artifact (C-001).
Builds on T-5406 (GO 2026-11-24: ring20's orchestration as a separate module) and T-5409 (pickup, waiting on ring20's first release).

## The question

How should AEF give each TermLink worker the configuration it needs (environment variables, MCP servers, tools and permissions, plugins and skills, subscription route, model) per dispatch, through pre-configured worker types the operator admits, instead of letting workers inherit the operator's user-level Claude settings?

## Why now

- T-5854 round 2 (T-5819 R4) found that a review seat's own narrow allow list restricts nothing on this host, because the operator's user settings, which every seat loads, allow everything. The round-2 check that refuses such seats blocks every Claude review here.
- Dropping user settings would also drop what a worker legitimately needs. The operator: "we want to pass over relevant information to review in other sessions".
- The operator has asked for pre-configured, preloaded workers repeatedly; AEF decided to adopt ring20's design a month ago and did not follow up.

## What ring20 shows (its /orchestration and /orchestration/register pages, read 2026-12-24)

- **Registry** `policy/orchestration-registry/`; ledger `.context/orchestration/commissions.jsonl` (586 rows, 41 commissions: 16 work, 25 review; newest 2026-10-20).
- **Admitted entries**, each a YAML file pinned by sha256 and a version:
  - `analyst-readonly@2`: one-shot subagent, class internal, activity review, routes rt-claude-sub and rt-codex-sub, tools Read/Grep/Glob, no writes, workflow orch-analyst, idempotent, credentials none/never, mcp/skills/plugins empty.
  - `writer-lowrisk@3`: one-shot, coding, tools Read/Grep/Glob/Edit/Write/Bash, writes only the commission worktree, effect marker commit-trailer, credentials none/never, mcp/skills/plugins empty.
- **Register page** creates a *candidate* (status proposed) under `policy/orchestration-registry/candidates/`. The form fields are: id, based-on entry and why it does not fit, workflow, activity route, max data class (public, internal, estate-confidential; secret approved on no route), executor kind, lifetime (standing workers in a later slice), effect marker, routes, tools, write paths, idempotency and the prompt (secret-scanned). Nothing runs until the operator admits it (`orch-registry.py admit <id>@<version> --task T-XXXX --i-am-human`). Credentials stay none/never until slice S-3.
- **Routes**: rt-aef-agent, rt-antigravity-sub, rt-claude-sub, rt-codex-sub, rt-mistral-sub, rt-ollama-local, rt-opencode-sub, rt-openrouter-gw, rt-termlink-agent, rt-workflow-designer-agent. A write-capable worker is enabled only on rt-claude-sub; the other routes are stored as allowed but not enabled until enforcement adapters exist (AEF T-3582).
- **Gates before launch**: 4.3 route (policy mismatch, e.g. a write-capable entry on a read-only route), 4.6 caps (commissions per hour, attempts per commission).

## What AEF has

| Need | AEF today |
|---|---|
| Which harness and vendor runs a review seat | `policy/review-backends.yaml` (kinds, isolation blocks, credentials named by location) |
| Settings a review seat loads | user settings + signed `policy/review-worker-settings.json`, derived per dispatch (T-5854) |
| Per-dispatch env, MCP, tools for work dispatch | caller flags on `fw termlink dispatch` (`--env`, `--tools`, `--mcp-config`, ...); refused for review seats (T-3580) |
| Worker-type registry and admission | none |

## Open questions

IW-1 to IW-3, in the task file.

## Dialogue log

- 2026-12-24 operator (on T-5854 option 1, "stop loading user settings into seats"): "your recommendation doesn't make sense because we want to pass over relevant information to review in other sessions ... we've got workers, orchestration, registered workers ... things we can implement in our AEF that we preload pre-configured workers ... with environment variables, tell them which MCPs to take, which tools they have, which subscription, which plugins ... individual per dispatch session in a TermLink worker ... we do want to pass dynamically but [recognise] the security risks with that ... maybe via these pre-configured workers as in the links here". Links: ring20 Watchtower /orchestration and /orchestration/register.
- 2026-12-24 ring20 (msg 4dff200c): T-2873 (ring20 specifics to config) done 2026-11-25; T-2874 (separate versioned module, first release) NOT started, no release or tag; fixed point for now: commit c63901260 on ring20 master (last change to the registry and orch-registry.py). Designed: entry format (S-1 contract §3: provisions{tools, mcp, skills, plugins, write_paths}, bindings[{route, allowed, enabled}], credentials[{scope, mode}]); routes (route-schema v0.3, side file policy/orchestration-routes.yaml, §8 has three questions for AEF); credential modes and vendor logins (S-3 contract §3.5, §4; S-3b contract-only, dormant). NOT designed: the element shape of mcp/skills/plugins (workers get no live MCP, only pre-fetched snapshots), and a per-type env schema (env today is only a per-commission overlay hashed into the commission, S-1 §2.3). Subscription = a binding to a route id; the login a route uses lives in the route file. They will take AEF's list into a design task.
- 2026-12-24 AEF → ring20: pinned c63901260 as reference; asked for the §8 text (their docs/designs/ is not served by their file viewer); sent the list: N1 per-type env (allowlist, fixed values or named source, hashed per dispatch, no caller overlay for reviews), N2 subscription from the route never from user settings, N3 permissions incl. "load user settings: no" and absolute-launcher allow rules, N4 model pin per entry/route, N5 entry sha+version bound into each dispatch record, N6 mcp element shape, NH7 skills/plugins shape, NH8 per-route caps. Review seats need N1-N5 first.
- 2026-12-24 ring20 (msg 7368fc96), operator decision recorded in ring20 T-2874 (cf5a37819), verbatim: "The current orchestration should move to AF orchestration, but until it's good enough, we will keep our one, until an AF has published it, we still keep ours." Consequences: target = AEF arc-030; no ring20 module release (T-2874 parked); reference = ring20 commit c63901260 (ask for a newer one when needed); ring20 keeps running and maintaining its own until AEF publishes and its operator judges it good enough; cutover is a ring20 task; AEF's N1-N8 list is input to AEF's design. Answers IW-2; T-5409 (pin ring20's module) loses its premise and becomes "port from the reference".
- 2026-12-24 operator: "1 yes 2 yes 3 and should we also create an arc for the orchestrator and scope and create tasks in it?" → user-settings check set to warn (T-5854); arc-030 created with slices. Then: "ok what about the orchestration arc there is more functionality in there" (link /orchestration) → arc-030 broadened to ring20's whole orchestration (commission lifecycle, work→review pairing with round caps, gates 4.3/4.6, supervisor runs with preflight and halt, snapshots, vendor logins, containment, direct-dispatch monitor, entry×route stats, arc-010 growth parts): T-5866..T-5874.
- 2026-12-24 ring20 (msg 7370c918): AEF's list recorded as ring20 T-3165 (start is its operator's call). §8 questions: 8.1 data-class approvals per backend or per project; 8.2 enforces_tool_policy per AEF worker kind; 8.3 does fw resolver's variant selection have a notion of route.
- 2026-12-24 AEF → ring20 (T-5859, agent proposals): 8.1 per project with a backend maximum (AEF keeps backends and approvals per project); 8.2 yes, per kind as data in the backend registry, read by run.sh, kinds without an enforcement adapter declare none; 8.3 no: select_variant picks prompt/workflow variants; route_cache (arc-003) learns a model per task_type; proposal: route = kind + subscription/login + tool policy, variants orthogonal, route_cache chooses among routes an entry enables. Sent the arc-030 task list.
- 2026-12-24 AEF → ring20 (earlier): asked for T-2873/T-2874 status and a pinnable release, whether the schema for env, MCP, plugins and route-to-subscription is designed and where, and whether AEF's needs can feed it.
