# T-5885 build report: a refused MCP call gives its egress approval back

## Read first: the event in the brief is the wrong one

The brief asked for wiring on `PostToolUse`. The Claude Code hooks reference
(https://code.claude.com/docs/en/hooks, read 2026-12-24) says `PostToolUse` runs after a tool
succeeds, and `PostToolUseFailure` runs when "an MCP tool returned an error result". Wired only
on `PostToolUse`, the hook would never release anything. The script accepts both events; the
wiring that matters is `PostToolUseFailure`.

This rests on the documentation and synthetic payloads. No live failed MCP call was observed:
the repo logs no such payloads, and auto mode denied a scan of the session transcripts.

## What changed

| Where | Change |
|---|---|
| `lib/mcp_egress.py:57` | `REFUSALS`: the error texts that release; `:68` tools that never release |
| `lib/mcp_egress.py:247` | `_state` honours release rows |
| `lib/mcp_egress.py:344` | `release`: appends a logged release row (reason, first 300 characters of the error) |
| `lib/mcp_egress.py:361`, `:388`, `:399` | recognise a failed call, classify the refusal, hook body |
| `lib/mcp_egress.py:453` | upload block message: in-project place, `--target` with the call's path |
| `agents/context/mcp-egress-post.sh` | new hook, always exit 0 (`fw hook` finds it by file name; no dispatcher edit) |
| `lib/init.sh:1440` | consumer template entry |

`consume` is unchanged. It already recorded the `tool_use_id`, on the use row in
`mcp-egress-uses.jsonl`; that row is what the release matches. A released approval keeps its
original expiry.

## How a failed MCP call is recognised

1. `PostToolUseFailure` with a text `error` and no `is_interrupt`; or `PostToolUse` whose
   response is an object with `isError: true` (assumed shape). A bare string on `PostToolUse`
   is ambiguous and keeps the approval spent.
2. The error text must start with a known refusal made before the tool acts: Playwright's
   `File access denied: … is outside allowed roots` (text checked in Playwright's public source),
   or JSON-RPC `MCP error -32601` / `-32602`.
3. Same tool and same `tool_use_id` as the use.

This is narrower than "any error" on purpose. A timeout can follow a completed send. Tools that
run caller-supplied code (`browser_evaluate`, `browser_run_code_unsafe`, TermLink exec, run,
inject, dispatch and similar) never release, because the caller could send data and then throw
a fake refusal. Other tools' refusals stay spent, as today, until added to `REFUSALS`.

## Wiring (operator runs it; nothing applied)

Effective line, `PostToolUseFailure`:

    bash /opt/999-Agentic-Engineering-Framework/.context/runme/t5885-wire-mcp-egress-post-failure/runme.sh

Line printed by the `propose` command in the brief, `PostToolUse` (not needed; it would start a
process after every successful MCP call and release nothing):

    bash /opt/999-Agentic-Engineering-Framework/.context/runme/t5885-wire-mcp-egress-post-posttooluse/runme.sh

`fw hook-wiring propose` refuses `PostToolUseFailure`, because `EVENTS` in
`lib/hook_wiring.py:55` does not list it. That file was outside this task's scope, so the
effective runme was made with `fw runme new` around the same operator-only
`hook_wiring.py apply` command. It has not been run or rehearsed.

## Consumer template

Not covered by the operator-wires-hooks ruling: T-5403 limits the ruling to
`.claude/settings.json`, counts `fw init`/`fw upgrade` as framework writers, and its own build
added its hook to `lib/init.sh`. So the entry was added, on `PostToolUseFailure`. New projects
get it from `fw init`. `fw upgrade` compares with this repo's own settings, so existing
consumers are only prompted to regenerate once the operator has wired it here.

Criterion 4 is left unticked: the template entry uses a different event from the one it names.

## Tests

- `bin/fw test invariants`: 175 ok, 0 failed (after the code commit).
- `tests/unit/test_t5885_mcp_egress_release.py`: 30 passed.
- `t5394_mcp_egress.bats` 26/26, `hook_producer_site_parity.bats` 6/6,
  `settings_regenerate_preserves_hooks.bats` 8/8, no skips.
- `t5405_publish_ban.bats`: 12/13 when run with `-j 3` beside three other suites. The failing
  test (13, init and upgrade) then passed on its own, in this tree and in a clean clone of the
  earlier HEAD. Cause of the failure under load not investigated.

## Found, not changed

- `mcp-egress-uses.jsonl` is not in the operator-record guard, only the approvals file is. An
  agent that edits it by hand can reopen a spent approval. This was already so (delete a row);
  a hand-written release row is now a second way. Fix: add it to the lists in
  `lib/shell_write_scan.py` and `agents/context/check-human-ac-tick.py`.
- `--target` matches text anywhere in the call's input. A call that names the approved path and
  a second file also passes.
- A call refused by a permission prompt fires neither event, so that approval stays spent.
