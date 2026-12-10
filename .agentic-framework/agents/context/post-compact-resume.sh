#!/bin/bash
# Session Resume Hook — Reinject structured context on session recovery
# Fires on SessionStart with matchers "compact" and "resume" (T-188).
# Outputs additionalContext JSON so Claude has framework state immediately.
#
# Triggers:
#   - After /compact (manual compaction recovery)
#   - After claude -c / --resume (session continuation)
#   - On "startup" of a claude-fw budget auto-restart (T-179) — a fresh session by
#     default (T-3166); FW_RESTART_MODE=continue relaunches with --resume instead
#
# Part of: T-111 (compact-resume), T-179/T-188 (auto-restart)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRAMEWORK_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
source "$FRAMEWORK_ROOT/lib/paths.sh"
LATEST="$PROJECT_ROOT/.context/handovers/LATEST.md"
FOCUS_FILE="$PROJECT_ROOT/.context/working/focus.yaml"

# T-2376: capture the SessionStart matcher (source) up-front so we can branch
# before doing any work. Claude Code passes the hook input JSON on stdin once;
# read it here so later subshells re-use SAVED_STDIN rather than re-reading a
# now-empty stdin. SOURCE_TAG ∈ {startup, resume, compact} (default resume).
SAVED_STDIN=$(cat 2>/dev/null || echo "")
SOURCE_TAG=$(python3 -c "
import json, sys
try:
    d = json.loads(sys.stdin.read() or '{}')
    src = d.get('source') or d.get('matcher') or 'resume'
    print(src if src in ('startup', 'resume', 'compact') else 'resume')
except Exception:
    print('resume')
" <<< "$SAVED_STDIN" 2>/dev/null || echo "resume")

# T-3877: ensure Watchtower runs — on EVERY source, cold startup included (a
# reboot is a cold start), so this sits before the startup early exits below.
# Detached: the hook never waits on it and never fails because of it.
if [ -f "$FRAMEWORK_ROOT/lib/watchtower-ensure.sh" ] && command -v setsid >/dev/null 2>&1; then
    # T-3915: close fds 3-9 too — a detached server inheriting a caller's extra
    # descriptor (bats uses fd 3) kept the caller waiting forever after its own
    # work was done, and each such run leaked a Watchtower (13 found, up to 5 h old).
    ( PROJECT_ROOT="$PROJECT_ROOT" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" setsid bash -c \
        '. "$FRAMEWORK_ROOT/lib/watchtower-ensure.sh" && fw_watchtower_ensure' \
        </dev/null >/dev/null 2>&1 3>&- 4>&- 5>&- 6>&- 7>&- 8>&- 9>&- & ) >/dev/null 2>&1
fi

# T-2376: this hook now also fires on SessionStart source "startup" (added so the
# budget-critical auto-restart path — claude-fw → a fresh `claude` (T-3166), which emits
# "startup" — advances the continuous loop the way manual /compact does). But a
# *genuine* cold `claude` start ALSO emits "startup", and this hook never fired
# on cold starts before T-2376. To preserve that behavior, only proceed on
# "startup" when claude-fw left the `.auto-restart-pending` sentinel (i.e. this
# startup is a loop auto-restart continuation); otherwise no-op. compact/resume
# are unaffected.
RESTART_SENTINEL="$PROJECT_ROOT/.context/working/.auto-restart-pending"
# T-3168: the sentinel also needs a TTL. claude-fw's restart *signal* has carried a
# 300s one from the start; the sentinel that gates this same path had none, so any
# leak — a cancelled countdown, a crash between write and relaunch, a machine that
# went to sleep — steered the next cold start days later. Stale is treated as absent,
# and removed rather than left to mislead the start after this one too.
RESTART_SENTINEL_TTL="${FW_RESTART_SENTINEL_TTL:-300}"
# T-5298 (ring20 T-2784): claude-fw copies the restart signal's `by` into the
# sentinel as a `by=<cause>` line. Read it before the sentinel is consumed, keep
# only a safe character set, and name it in the banner; empty = budget restart.
RESTART_BY=""
if [ -f "$RESTART_SENTINEL" ]; then
    RESTART_BY=$(sed -n 's/^by=//p' "$RESTART_SENTINEL" 2>/dev/null | head -1 | tr -cd 'A-Za-z0-9 ._:-' | cut -c1-60)
fi
if [ -n "$RESTART_BY" ]; then
    RESTART_CAUSE="restart requested by: ${RESTART_BY}"
else
    RESTART_CAUSE="budget restart"
fi
if [ "$SOURCE_TAG" = "startup" ]; then
    if [ -f "$RESTART_SENTINEL" ]; then
        _sentinel_mt=$(stat -c %Y "$RESTART_SENTINEL" 2>/dev/null || echo 0)
        _sentinel_age=$(( $(date +%s) - _sentinel_mt ))
        rm -f "$RESTART_SENTINEL" 2>/dev/null    # one-shot either way: consume the marker
        if [ "$_sentinel_age" -ge "$RESTART_SENTINEL_TTL" ]; then
            exit 0                               # stale — treat as a cold start
        fi
    else
        exit 0                                   # cold start — preserve pre-T-2376 no-op
    fi
fi
# T-4172: a budget restart under FW_RESTART_MODE=continue relaunches with
# `--resume <id>`, so it arrives as source "resume" beside the same sentinel.
# Consume it here too and remember the cause, so the header can say "budget
# restart" rather than a plain resume (and the sentinel cannot leak onward).
BUDGET_RESTART_CONTINUE=0
if [ "$SOURCE_TAG" = "resume" ] && [ -f "$RESTART_SENTINEL" ]; then
    _sentinel_mt=$(stat -c %Y "$RESTART_SENTINEL" 2>/dev/null || echo 0)
    _sentinel_age=$(( $(date +%s) - _sentinel_mt ))
    rm -f "$RESTART_SENTINEL" 2>/dev/null
    [ "$_sentinel_age" -lt "$RESTART_SENTINEL_TTL" ] && BUDGET_RESTART_CONTINUE=1
fi

# T-712/T-713: Clear ALL session-scoped volatile state on session recovery.
# These files are counters, caches, and flags that are valid only within a
# single session. Carrying them across compact/resume causes stale-state bugs:
# - .agent-dispatch-counter: old count blocks agent dispatch
# - .handover-cooldown: old cooldown prevents handover in new session
# - .loop-detect.json: old patterns cause false loop detection
VOLATILE_FILES=(
    .budget-gate-counter
    .agent-dispatch-counter
    .edit-counter
    .tool-counter
    .prev-token-reading
    .handover-cooldown
    .loop-detect.json
    .new-file-counter
    .approval-notified
)
for vf in "${VOLATILE_FILES[@]}"; do
    rm -f "$PROJECT_ROOT/.context/working/$vf" 2>/dev/null
done

# T-1087: Seed .budget-status with fresh {ok, 0, now} instead of deleting.
# Regression of T-145/T-271/T-712/T-713: plain rm leaves the fast path to
# fall through to slow path, which re-reads the resumed JSONL and picks up
# the pre-compact final usage entry as the "last usage" (claude -c continues
# writing to the same JSONL; the first post-compact assistant message with
# a usage block hasn't landed yet on the first few tool calls). Seeding with
# ok lets fast path serve the correct initial state for STATUS_MAX_AGE (90s),
# during which real post-compact usage entries accumulate in the JSONL.
# T-3241 (folds in field report 001-CashWeb T-222/G-087): stamp session_id even
# on this deliberate reset, so a reader (checkpoint.sh budget) can tell this
# value apart from a stale or foreign-session cache.
_pcr_session_id=""
if [ -f "$PROJECT_ROOT/.context/working/session.yaml" ]; then
    _pcr_session_id=$(grep "^session_id:" "$PROJECT_ROOT/.context/working/session.yaml" 2>/dev/null | cut -d: -f2 | tr -d ' ') || true
fi
# T-3598: also stamp the CLAUDE session id from this hook's stdin. Without it a
# seed written by one Claude process (say a TermLink worker restarting) is a
# legacy-shaped cache every other process in the project would trust as its own.
_pcr_claude_sid=$(python3 -c "
import json, re, sys
try:
    d = json.loads(sys.stdin.read() or '{}')
except Exception:
    d = {}
print(re.sub(r'[^A-Za-z0-9._-]', '', d.get('session_id') or ''))
" <<< "$SAVED_STDIN" 2>/dev/null || true)
cat > "$PROJECT_ROOT/.context/working/.budget-status" <<BUDGET_EOF
{"level": "ok", "tokens": 0, "timestamp": $(date +%s), "session_id": "${_pcr_session_id:-unknown}", "claude_session_id": "${_pcr_claude_sid}", "source": "post-compact-resume"}
BUDGET_EOF

# T-1088: Write the session-start timestamp in ISO-8601 Z format. budget-gate.sh
# and checkpoint.sh read this file and filter JSONL usage entries lexically
# so pre-compact entries (still in the same JSONL because claude -c continues
# the file) are excluded from the "last usage" scan. This is the authoritative
# fix for the T-1087 regression class; T-1087's ok-seed is the safety net that
# covers the first ~90 seconds before the slow-path runs.
date -u +"%Y-%m-%dT%H:%M:%S.000Z" > "$PROJECT_ROOT/.context/working/.session-start-ts"

# Build context string
CONTEXT=""

# T-5666 (T-5016 slice 2): the operator-owned focus anchor goes FIRST, before the
# handover's sections, inside the ~2KB the harness shows. Rendered now from the
# anchor file (ages and counts computed, never copied from text). An empty anchor
# is one line. A failure prints nothing rather than blocking session start.
ANCHOR_BRIEF=$(PROJECT_ROOT="$PROJECT_ROOT" PYTHONPATH="$FRAMEWORK_ROOT" \
    timeout 20 python3 "$FRAMEWORK_ROOT/lib/run_module.py" lib.anchor brief 2>/dev/null || true)

# Handover (primary recovery document)
if [ -f "$LATEST" ]; then
    # Extract key sections (strip heading lines, keep content lean)
    WHERE=$(sed -n '/^## Where We Are/,/^## /p' "$LATEST" | grep -v "^## " | head -10)
    WIP=$(sed -n '/^## Work in Progress/,/^## /p' "$LATEST" | grep -v "^## " | head -20)
    SUGGESTED=$(sed -n '/^## Suggested First Action/,/^## /p' "$LATEST" | grep -v "^## " | head -5)
    GOTCHAS=$(sed -n '/^## Gotchas/,/^## /p' "$LATEST" | grep -v "^## " | head -10)

    # T-4353 (GH #96): the header names what actually happened. Only `compact`
    # is a compaction; a claude-fw auto-restart (`startup`) is a fresh session
    # and `resume` continues a prior one — calling either "Post-Compaction" made
    # the agent report a compaction that never happened.
    # T-4172: name the handover being restored, so the reader can tell which
    # session this one follows.
    HANDOVER_ID=$(sed -n '2,10{s/^session_id:[[:space:]]*//p}' "$LATEST" | head -1 | tr -d '"'"'"' ')
    HANDOVER_LINE="Restoring from handover ${HANDOVER_ID:-unknown} (.context/handovers/LATEST.md)."
    case "$SOURCE_TAG" in
        compact) RECOVERY_HEADER="# Post-Compaction Context Recovery (automatic)

${HANDOVER_LINE}" ;;
        startup)
            if [ -n "$RESTART_BY" ]; then
                _why="Fresh session started by claude-fw (${RESTART_CAUSE})."
            else
                _why="Fresh session started by claude-fw after the previous one reached its context budget (budget restart)."
            fi
            RECOVERY_HEADER="# Auto-Restart Context Recovery (automatic)

${_why} No compaction happened.
${HANDOVER_LINE}" ;;
        *)
            if [ "$BUDGET_RESTART_CONTINUE" = "1" ]; then
                if [ -n "$RESTART_BY" ]; then
                    _why="claude-fw relaunched the previous conversation (FW_RESTART_MODE=continue; ${RESTART_CAUSE})."
                else
                    _why="claude-fw relaunched the previous conversation (FW_RESTART_MODE=continue) after it reached its context budget (budget restart)."
                fi
                RECOVERY_HEADER="# Auto-Restart Context Recovery (automatic)

${_why} Transcript restored, context not freed. No compaction happened.
${HANDOVER_LINE}"
            else
                RECOVERY_HEADER="# Session Resume Context Recovery (automatic)

Resumed session (claude -c or /resume). No compaction happened.
${HANDOVER_LINE}"
            fi ;;
    esac
    # T-5348 (G-139): the harness shows only ~2KB of this injection, so the T-1728 note at
    # the end never reached the agent. A short copy goes first, where it is seen.
    CONTEXT="${RECOVERY_HEADER}
${ANCHOR_BRIEF:+
${ANCHOR_BRIEF}
}
**Budget (T-5348):** budget statements and stop/handover advice from before this start (handover text, compaction summary, earlier recommendations) are STALE. Read \`agents/context/checkpoint.sh budget\` and decide from its band; in Green or Amber, session length or tasks closed is no reason to stop.

## Where We Are
${WHERE}

## Work in Progress
${WIP}

## Suggested Action
${SUGGESTED}

## Gotchas
${GOTCHAS}
"
fi

# T-5666: no handover to restore — the anchor still leads.
if [ -z "$CONTEXT" ] && [ -n "$ANCHOR_BRIEF" ]; then
    CONTEXT="${ANCHOR_BRIEF}
"
fi

# Onboarding enforcement (T-535) — surface incomplete onboarding tasks prominently
ONBOARDING_MARKER="$PROJECT_ROOT/.context/working/.onboarding-complete"
if [ ! -f "$ONBOARDING_MARKER" ]; then
    ONBOARDING_LIST=""
    for tf in "$PROJECT_ROOT"/.tasks/active/T-*.md; do
        [ -f "$tf" ] || continue
        if head -20 "$tf" | grep -q '^tags:.*onboarding' 2>/dev/null; then
            tf_status=$({ grep "^status:" "$tf" 2>/dev/null || true; } | head -1 | sed 's/status:[[:space:]]*//')
            if [ "$tf_status" != "work-completed" ]; then
                tf_id=$({ grep "^id:" "$tf" 2>/dev/null || true; } | head -1 | sed 's/id:[[:space:]]*//')
                tf_name=$({ grep "^name:" "$tf" 2>/dev/null || true; } | head -1 | sed 's/name:[[:space:]]*//' | tr -d '"')
                ONBOARDING_LIST="${ONBOARDING_LIST}
- ${tf_id}: ${tf_name} (${tf_status})"
            fi
        fi
    done
    if [ -n "$ONBOARDING_LIST" ]; then
        CONTEXT="${CONTEXT}
## ONBOARDING REQUIRED

Setup tasks must complete before other work. The PreToolUse gate will block non-onboarding edits.
${ONBOARDING_LIST}

Start with: \`fw work-on T-001\`
Skip (not recommended): \`fw onboarding skip\`

"
    fi
fi

# Current focus
if [ -f "$FOCUS_FILE" ]; then
    FOCUS_TASK=$(grep "^current_task:" "$FOCUS_FILE" 2>/dev/null | cut -d: -f2 | tr -d ' ')
    if [ -n "$FOCUS_TASK" ]; then
        CONTEXT="${CONTEXT}
## Current Focus: ${FOCUS_TASK}
"
    fi
fi

# T-1661: Current arc focus (single arc, mirrors task focus model).
ARC_FOCUS_FILE="$PROJECT_ROOT/.context/working/arc-focus.yaml"
if [ -f "$ARC_FOCUS_FILE" ]; then
    CURRENT_ARC=$(grep "^current_arc:" "$ARC_FOCUS_FILE" 2>/dev/null | cut -d: -f2 | tr -d ' "')
    if [ -n "$CURRENT_ARC" ] && [ "$CURRENT_ARC" != "null" ]; then
        CONTEXT="${CONTEXT}
## Current Arc: ${CURRENT_ARC}
"
    fi
fi

# Active tasks summary
# T-2160 (arc-009 Slice 1): split work-completed (partial-complete = Agent ACs
# done, Human ACs pending) into a separate listing. Primary "Active Tasks" list
# carries only in-progress entries (started-work / captured / issues). Mirrors
# the handover footer split.
TASK_SUMMARY=""
PARTIAL_SUMMARY=""
PARTIAL_COUNT=0
for f in "$PROJECT_ROOT/.tasks/active"/*.md; do
    [ -f "$f" ] || continue
    tid=$({ grep "^id:" "$f" 2>/dev/null || true; } | head -1 | sed 's/id:[[:space:]]*//')
    tname=$({ grep "^name:" "$f" 2>/dev/null || true; } | head -1 | sed 's/name:[[:space:]]*//')
    tstatus=$({ grep "^status:" "$f" 2>/dev/null || true; } | head -1 | sed 's/status:[[:space:]]*//')
    thoriz=$({ grep "^horizon:" "$f" 2>/dev/null || true; } | head -1 | sed 's/horizon:[[:space:]]*//' || echo "now")
    if [ "$tstatus" = "work-completed" ]; then
        PARTIAL_SUMMARY="${PARTIAL_SUMMARY}
- ${tid}: ${tname} (horizon: ${thoriz})"
        PARTIAL_COUNT=$((PARTIAL_COUNT + 1))
    else
        TASK_SUMMARY="${TASK_SUMMARY}
- ${tid}: ${tname} (${tstatus}, horizon: ${thoriz})"
    fi
done

if [ -n "$TASK_SUMMARY" ]; then
    CONTEXT="${CONTEXT}
## Active Tasks
${TASK_SUMMARY}
"
fi

if [ "$PARTIAL_COUNT" -gt 0 ]; then
    CONTEXT="${CONTEXT}
## Partial-Complete — awaiting human (${PARTIAL_COUNT} tasks)
Agent ACs done. Human ACs pending — see Watchtower /review/T-XXX or run \`$(_emit_user_command "task review T-XXX")\`.
${PARTIAL_SUMMARY}
"
fi

# Git state
BRANCH=$(git -C "$PROJECT_ROOT" branch --show-current 2>/dev/null)
LAST_COMMIT=$(git -C "$PROJECT_ROOT" log -1 --pretty=format:"%h %s" 2>/dev/null)
UNCOMMITTED=$(git -C "$PROJECT_ROOT" status --porcelain 2>/dev/null | wc -l | tr -d ' ')

CONTEXT="${CONTEXT}
## Git State
- Branch: ${BRANCH}
- Last commit: ${LAST_COMMIT}
- Uncommitted: ${UNCOMMITTED} files
"

# Fabric topology overview (T-213 — spatial memory injection)
# T-1083: use FRAMEWORK_ROOT for script, PROJECT_ROOT for data — the consumer
# has .fabric/ but fabric.sh lives in .agentic-framework/.
if [ -f "$PROJECT_ROOT/.fabric/subsystems.yaml" ]; then
    FABRIC_OVERVIEW=$(PROJECT_ROOT="$PROJECT_ROOT" "$FRAMEWORK_ROOT/agents/fabric/fabric.sh" overview 2>/dev/null)
    if [ -n "$FABRIC_OVERVIEW" ]; then
        CONTEXT="${CONTEXT}

${FABRIC_OVERVIEW}"
    fi
fi

# Fabric describe pass (T-3431, D-592) — a bounded `fw fabric enrich --describe`
# on EVERY session start/resume/compact, not only the T-3430 nightly cron, so a
# session is born with the best fabric the code can derive and sees what it
# cannot. `--quiet` forces the fast describe-only path (~3s measured on 1,314
# cards; full edge recomputation measured 13s — over budget, and stays the
# cron's/explicit-call's job). Never blocks the session: on timeout or a
# non-zero exit, the last-known line is read back from the cache file instead.
FABRIC_DESCRIBE_TIMEOUT="${FW_FABRIC_DESCRIBE_TIMEOUT:-10}"
# T-3915: GNU `timeout 0` means NO limit — a 0, empty or non-numeric value
# would let session start wait unbounded (measured: 15 min). Bound it.
case "$FABRIC_DESCRIBE_TIMEOUT" in
    ''|*[!0-9.]*|.|0|0.0|00) FABRIC_DESCRIBE_TIMEOUT=10 ;;
esac
FABRIC_CACHE="$PROJECT_ROOT/.context/working/.fabric-describe.last"
if [ -d "$PROJECT_ROOT/.fabric/components" ]; then
    FABRIC_OUT=$(cd "$PROJECT_ROOT" && PROJECT_ROOT="$PROJECT_ROOT" timeout "$FABRIC_DESCRIBE_TIMEOUT" \
        "$FRAMEWORK_ROOT/bin/fw" fabric enrich --describe --quiet 2>/dev/null)
    FABRIC_RC=$?
    if [ "$FABRIC_RC" -eq 0 ] && [ -n "$FABRIC_OUT" ]; then
        printf '%s\n' "$FABRIC_OUT" > "$FABRIC_CACHE" 2>/dev/null
    elif [ -f "$FABRIC_CACHE" ]; then
        FABRIC_OUT=$(cat "$FABRIC_CACHE" 2>/dev/null)
    else
        FABRIC_OUT=""
    fi
    if [ -n "$FABRIC_OUT" ]; then
        CONTEXT="${CONTEXT}

## Fabric Quality
${FABRIC_OUT}
"
    fi
fi

# Discovery findings (T-241 — surface WARN/FAIL discoveries at session start)
DISC_FILE="$PROJECT_ROOT/.context/audits/discoveries/LATEST.yaml"
if [ -f "$DISC_FILE" ]; then
    DISC_SUMMARY=$(python3 -c "
import yaml, sys
with open('$DISC_FILE') as f:
    data = yaml.safe_load(f)
if not data or 'findings' not in data:
    sys.exit(0)
items = [f for f in data['findings'] if f.get('level') in ('WARN', 'FAIL')]
if not items:
    sys.exit(0)
for f in items:
    print(f\"- [{f['level']}] {f['check']}\")
" 2>/dev/null)
    if [ -n "$DISC_SUMMARY" ]; then
        CONTEXT="${CONTEXT}

## Discovery Findings (WARN/FAIL)
${DISC_SUMMARY}
"
    fi
fi

# T-1630 (B-4 of T-1626): Hook health probe on session resume.
# Re-uses the lib/doctor-hook-exercise.py helper (B-3a / T-1629) to invoke
# every PreToolUse/PostToolUse hook from /tmp and surface any whose path
# doesn't resolve. Catches the T-1626 witness scenario (bare-relative
# .agentic-framework/bin/fw paths that break under cd) at the moment the
# agent's session resumes — not contingent on a real tool call firing.
# Silent on healthy hooks. Probe failure is non-fatal (degrades to no-op).
# T-4622: the helper-path override is FW_RESUME_HOOK_EXERCISE_HELPER. It used to
# be FW_DOCTOR_HOOK_EXERCISE, which T-4523 made doctor's on/off switch (=0) — so
# the unit-suite runner's FW_DOCTOR_HOOK_EXERCISE=0 became helper path "0" here
# and silently disabled this probe.
HOOK_EXERCISE_HELPER="${FW_RESUME_HOOK_EXERCISE_HELPER:-$FRAMEWORK_ROOT/lib/doctor-hook-exercise.py}"
SETTINGS_FILE="$PROJECT_ROOT/.claude/settings.json"
if [ -f "$HOOK_EXERCISE_HELPER" ] && [ -f "$SETTINGS_FILE" ]; then
    HOOK_PROBE=$(SETTINGS_FILE="$SETTINGS_FILE" python3 "$HOOK_EXERCISE_HELPER" 2>/dev/null || echo "")
    if [ -n "$HOOK_PROBE" ]; then
        HOOK_PROBE_FAIL=$(echo "$HOOK_PROBE" | head -1 | cut -d'|' -f2)
        if [ "${HOOK_PROBE_FAIL:-0}" -gt 0 ]; then
            # T-4461: TIMEOUT| lines are undetermined, not broken — list only FAIL| lines.
            HOOK_PROBE_DETAIL=$(echo "$HOOK_PROBE" | grep '^FAIL|' | sed 's/^FAIL|/- /' | sed 's/|/ \/ /g')
            CONTEXT="${CONTEXT}

## Broken Hook Warning (T-1630)

The framework probed your hook configuration from /tmp (foreign CWD that mimics agent cd-drift) and found ${HOOK_PROBE_FAIL} hook(s) failed to resolve. This is the T-1626 witness pattern — these hooks will silently fail on every tool call until fixed.

${HOOK_PROBE_DETAIL}

**Action:** Run \`fw upgrade\` (regenerates hook paths to absolute form) or \`fw doctor\` for the full check.
"
        fi
    fi
fi

# T-2364/T-2365 (T-2158 S2+S3): Inject next-directive when continuous-mode is
# enabled AND .next-directive.yaml is present. Increments current_iteration in
# .context/working/.continuous-mode.yaml; refuses to inject (LOOP TERMINATED)
# when caps are hit. Helper exits 0 always; empty stdout = no-op (continuous-mode
# off OR no directive present) — matches the degrade-to-no-op posture of the
# rest of this hook. Sibling of T-2363 substrate (checkpoint.sh writes directive
# into restart signal; this hook surfaces it in additionalContext on resume).
#
# T-2365 AC#3 / T-2376: SOURCE_TAG was extracted at the top of this hook from the
# SessionStart input JSON. Manual `/compact` (source=compact) resets the iteration
# counter to 0 before the post-resume increment, so a fresh manual compact begins a
# fresh loop; `resume` and auto-restart `startup` advance it.
INJECTOR="$FRAMEWORK_ROOT/agents/context/inject-next-directive.py"
if [ -f "$INJECTOR" ]; then
    DIRECTIVE_SECTION=$(python3 "$INJECTOR" --project-root "$PROJECT_ROOT" --source "$SOURCE_TAG" 2>/dev/null || echo "")
    if [ -n "$DIRECTIVE_SECTION" ]; then
        CONTEXT="${CONTEXT}

${DIRECTIVE_SECTION}"
    fi
fi

# T-3878: a runme watch dies with the session that armed it. Name anything
# handed over to the operator that nobody is watching any more.
if [ -f "$FRAMEWORK_ROOT/lib/runme.sh" ]; then
    _runme_findings=$(PROJECT_ROOT="$PROJECT_ROOT" bash -c '. "$1/lib/runme.sh" && runme_pending' _ "$FRAMEWORK_ROOT" 2>/dev/null | grep -v '^runme: nothing pending$' || true)
    if [ -n "$_runme_findings" ]; then
        CONTEXT="${CONTEXT}

## Operator Runmes Needing Attention (T-3878)

\`\`\`
${_runme_findings}
\`\`\`
Act on these before other work: re-arm a lost watch so the operator's run is observed."
    fi
fi

CONTEXT="${CONTEXT}

## Post-Compact Budget Note (T-1728)

Any budget assertion you see in the **handover narrative above** (e.g. \"Budget at 92%\", \"stopping new work\", \"context near critical\") was true at handover time but is **STALE in this resumed session**. The budget gauge was reset to {ok, 0, now} on resume (T-1087/T-1088). Do not defer to the prior session's budget statements when deciding whether to start new work.

- **Live gauge (fast, safe):** \`./agents/context/checkpoint.sh budget\` — current level, tokens, age; reports \`unknown\` with a reason instead of a raw cat's plausible-looking but untrustworthy value (T-3241: a scan failure or a stale/foreign-session cache both used to read byte-identical to a healthy fresh session).
- **On-demand probe:** \`./agents/context/checkpoint.sh status\` — exact token count from session JSONL.
- **Doctor surface:** \`bin/fw doctor\` — flags out-of-range budget alongside other health.

---
*This context was auto-injected by the session resume hook (T-111/T-188). Run \`fw resume status\` for full details.*
"

# Output JSON with additionalContext for Claude Code
python3 -c "
import json, sys
context = sys.stdin.read()
output = {
    'hookSpecificOutput': {
        'hookEventName': 'SessionStart',
        'additionalContext': context
    }
}
print(json.dumps(output))
" <<< "$CONTEXT"
