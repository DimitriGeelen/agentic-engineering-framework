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
- 2026-12-24 AEF → ring20: asked for T-2873/T-2874 status and a pinnable release, whether the schema for env, MCP, plugins and route-to-subscription is designed and where, and whether AEF's needs can feed it.
