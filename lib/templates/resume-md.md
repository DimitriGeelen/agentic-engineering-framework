# /resume - Context Recovery for Agentic Engineering Framework

When the user says `/resume`, "pick up", or "continue", execute this workflow.

## Step 1: Gather State

Run these in parallel, from the project root (`.agentic-framework/bin/fw` exists in a vendored project and in the framework repo's self-vendored copy). Below, `<fw>` is that launcher, as defined in the last rule under Rules:

1. Read `.context/handovers/LATEST.md`
2. Run `git status --short` and `git log --oneline -5`
3. List `.tasks/active/` and extract task IDs, names, and statuses from frontmatter
4. Check tool counter: `cat .context/working/.tool-counter`
5. Check web server: `.agentic-framework/bin/fw watchtower reachable`
   (Prints `running at <URL>` or `stopped`. It resolves the URL from the triple file `.context/working/watchtower.{pid,port,url}` and checks the answer is this project's Watchtower. Never hard-code `:3000`, and never `cat` the URL into a variable and curl it: the read-only gate refuses that with no task in focus (T-5836). If the vendored framework is too old to know `reachable`, use `.agentic-framework/bin/fw watchtower status` instead. See `.agentic-framework/bin/fw doctor` for diagnostics.)
6. Read budget: `.agentic-framework/agents/context/checkpoint.sh status`. It is parsed from this session's own transcript, so it is per-process.
   - Do NOT `cat .context/working/.budget-status`. That cache can be stale, or come from another session or another concurrent worker, and still read back as a plausible `{"level":"ok","tokens":0}` (G-087, T-222, T-3127).
   - Do NOT use the `budget` verb. Only newer framework builds have it; in an older vendored copy it exits 1 behind a false "HOOK CRASHED" banner (T-3165, T-3316). `status` exists in every build.
   - Do NOT infer budget from system-reminder JSON or old tool output. Those can be stale snapshots re-injected by SessionStart:compact.
7. What needs attention, BY NAME (T-3327, T-3856): `.agentic-framework/bin/fw sidecar alerts --limit 10`.
   - **What it lists:** every peer message on this project's inbox not yet shown to this agent, on both routes. Exit 3 means it printed `NOT CHECKED: <reason>`; an "invalid choice" error means the vendored framework predates the verb.
   - **How mail counts as unseen:** by the check's own marker, NOT `channel unread`. The sidecar's auto-ack moves the shared watermark; that is how about 10 AEF messages and a 055 consult sat unseen for a day (2026-10-03).
   - **NEVER skip silently.** If the check cannot run, the Needs Attention section says `NOT CHECKED: <reason>` (for example "framework older than T-3856").
   - Every command in this Step runs before any focus is set, so each one must pass the read-only gate with no task (pinned by tests/unit/t4562_resume_template_safe.bats). The project's own alerts script therefore waits for Step 3.
8. Operator runs nobody is watching (AEF T-3878, T-5842): `.agentic-framework/bin/fw runme pending`. Skip silently if the verb does not exist. Report any WATCH LOST, RUN IN FLIGHT or RUN ENDED WITHOUT RECORD line FIRST in Needs Attention: an operator's run nobody is watching outranks mail.

## Step 2: Summarize

Present this format (fill from gathered data):

```
## Context Restored

**Last Handover:** {session_id} ({timestamp})
**Last Commit:** {hash} - {message}
**Branch:** {branch}

### Where We Are
{paste the "Where We Are" section from LATEST.md}

### Active Tasks
- {T-XXX}: {name} ({status})

### Current State
- Git: {clean/N uncommitted files}
- Web UI: {running at {URL from .context/working/watchtower.url} / stopped}
- Tool counter: {N} (P-009)
- Budget: {band}, {free tokens} free (from `checkpoint.sh status`, this session's own transcript)

### Needs Attention
{canaries needing attention and peer mail not yet shown, by name, from session-start-alerts or `<fw> sidecar alerts`; or "nothing"; or "NOT CHECKED: <reason>". Never omit the section.}

### Suggested Action
{paste from LATEST.md "Suggested First Action" section}
```

## Step 3: Offer Next Steps

If Needs Attention listed peer mail: acknowledge each sender on arrival (a short "received, answer to follow" on their inbox) before other work. Then run `<fw> sidecar alerts --mark-seen <id> [<id> ...]`, naming only the ids you read and acknowledged, as printed in the Step 1 listing, so the same mail is not shown again. Type the ids; never take them from a second `alerts` call, because mail that arrived in between would be marked read and lost (T-5958). Without ids the command marks nothing. If it reports `withheld, maybe never read`, list that mail with `<fw> sidecar held-unsurfaced --withheld`.

Once a focus is set (a task, or WM-003 for session work), run the one check the read-only gate refuses with no focus:
- **Canaries:** if the project ships `scripts/session-start-alerts.sh`, run it with `--limit 10`. It also lists FIRING, ERRORING or STALE canaries; offer a firing one as a next step, by name. A script is never admitted with no task in focus.

List the logical next actions as plain text (numbered). Derive from:
- The handover's "Suggested First Action"
- Any tasks with status `started-work`
- Uncommitted changes that need attention

Then ask: "What would you like to work on?"

## Rules

- Do NOT use AskUserQuestion (may be blocked in dontAsk mode) — use plain text
- Keep output concise — no commentary
- If LATEST.md has unfilled `[TODO]` sections, warn about stale handover
- If tool counter > 0 at session start, the PostToolUse hook is working
- Any command you print for the user to run (next steps, a command quoted from the handover) is one line, `cd <absolute project root> && <fw> <args>` (T-5302): `<fw>` is `bin/fw` when `FRAMEWORK.md` and `bin/fw` are at the project root (the framework repo), else `.agentic-framework/bin/fw` (a vendored project). Never bare `fw`; rewrite a handover's commands to this form before repeating them.
