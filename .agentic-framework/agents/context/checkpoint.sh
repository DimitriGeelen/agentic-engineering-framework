#!/bin/bash
# Context Checkpoint Agent — Token-aware context budget monitor
# Reads actual token usage from Claude Code JSONL transcript to warn
# before automatic compaction causes context loss.
#
# Primary: Token-based warnings from JSONL transcript (checked every 5 calls)
# Fallback: Tool call counter (when transcript unavailable)
#
# Note: Token reading lags by ~1 API call (~10-30K behind actual).
# Thresholds are set conservatively to account for this.
#
# Usage:
#   checkpoint.sh post-tool   — Called by Claude Code PostToolUse hook
#   checkpoint.sh reset       — Reset tool call counter (on commit)
#   checkpoint.sh status      — Show current context usage + useful headroom
#   checkpoint.sh budget      — Safe reader for .budget-status (T-3241)
#   checkpoint.sh baseline    — Session BASELINE tokens, bare integer (T-3248)
#
# Part of: Agentic Engineering Framework (P-009: Context Budget Awareness)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRAMEWORK_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
source "$FRAMEWORK_ROOT/lib/paths.sh"
source "$FRAMEWORK_ROOT/lib/config.sh"
fw_hook_crash_trap "checkpoint"
COUNTER_FILE="$CONTEXT_DIR/working/.tool-counter"
PREV_TOKENS_FILE="$CONTEXT_DIR/working/.prev-token-reading"
BASELINE_FILE="$CONTEXT_DIR/working/.session-baseline"

# CONFIGURED BUDGET CAP — not a measurement of the model's context window.
# A deliberate quality-and-cost dial, override via FW_CONTEXT_WINDOW / fw config set
# CONTEXT_WINDOW. Every percentage derived from it is a percentage OF THIS CAP, and
# the reader-facing messages say so (T-3204) — "~95% of context window" read as a
# hard limit approaching, when it is a policy dial at its configured value, and the
# two license opposite actions.
CONTEXT_WINDOW=$(fw_config_int "CONTEXT_WINDOW" 800000)

# Token thresholds (autoCompact disabled — D-027). T-4226: one ladder, computed by
# lib/budget_ladder.py from the spawn reserve R (the same table budget-gate.sh reads).
# Amber = warn (informational), Red = urgent (commit + checkpoint), Stop = critical (handover NOW).
# An unreadable ladder leaves every threshold above the cap: no band fires (fail open).
_LADDER=$(python3 -I "$FRAMEWORK_ROOT/lib/budget_ladder.py" "$CONTEXT_WINDOW" 2>/dev/null) || _LADDER=""
_ladder_get() { printf '%s\n' "$_LADDER" | sed -n "s/^$1=//p"; }
TOKEN_WARN=$(_ladder_get TOKEN_WARN)
TOKEN_URGENT=$(_ladder_get TOKEN_URGENT)
TOKEN_CRITICAL=$(_ladder_get TOKEN_CRITICAL)
BUDGET_RESERVE=$(_ladder_get BUDGET_RESERVE)
TOKEN_WARN=${TOKEN_WARN:-$((CONTEXT_WINDOW + 1))}
TOKEN_URGENT=${TOKEN_URGENT:-$((CONTEXT_WINDOW + 1))}
TOKEN_CRITICAL=${TOKEN_CRITICAL:-$((CONTEXT_WINDOW + 1))}

# Check tokens every N tool calls (balance: accuracy vs performance)
TOKEN_CHECK_INTERVAL=$(fw_config_int "TOKEN_CHECK_INTERVAL" 5)

# Fallback tool call thresholds (only used when transcript unavailable)
CALL_WARN=$(fw_config_int "CALL_WARN" 40)
CALL_URGENT=$(fw_config_int "CALL_URGENT" 60)
CALL_CRITICAL=$(fw_config_int "CALL_CRITICAL" 80)

ensure_counter() {
    mkdir -p "$(dirname "$COUNTER_FILE")"
    [ -f "$COUNTER_FILE" ] || echo "0" > "$COUNTER_FILE"
}

increment_counter() {
    ensure_counter
    local count
    count=$(tr -d '[:space:]' < "$COUNTER_FILE")
    count=$((count + 1))
    echo "$count" > "$COUNTER_FILE"
    echo "$count"
}

# Find current session JSONL transcript.
# T-2377: prefer the authoritative transcript_path that Claude Code passes to
# hooks on stdin (first arg here). Reconstructing the dir from PROJECT_ROOT is
# WRONG in git worktrees / background jobs — Claude Code keys the transcript dir
# on the session's LAUNCH cwd (the main repo), not the worktree's PROJECT_ROOT,
# so the gauge searched an empty/stale sibling dir and went blind (the loop never
# armed). Sibling hooks (subagent-stop.sh, chat-bare-path-scan.sh, session-end.sh)
# already consume stdin transcript_path; this brings the gauge into line.
# Reconstruction (T-2375 encoding fix + T-791 project scoping) remains the
# fallback for manual `status` invocation where no stdin path is available.
find_transcript() {
    local explicit="${1:-}"
    if [ -n "$explicit" ] && [ -f "$explicit" ]; then
        echo "$explicit"
        return 0
    fi
    # T-2375: match Claude Code's dir encoding (every non-alnum → '-', incl. '.').
    # T-2392: search ALL candidate project dirs — the PROJECT_ROOT-keyed dir AND
    # the primary-worktree (main-repo) dir Claude Code actually launched from —
    # then pick the GLOBALLY-newest transcript across them. Reconstructing from
    # PROJECT_ROOT alone is blind in worktree sessions (the live transcript lives
    # in the main-repo-keyed dir).
    local transcript
    transcript=$(
        while IFS= read -r d; do
            find "$d" -maxdepth 1 -name "*.jsonl" -type f ! -name "agent-*" -print0 2>/dev/null
        done < <(fw_claude_project_dirs) | xargs -r -0 ls -t 2>/dev/null | head -1
    )
    if [ -n "$transcript" ]; then
        echo "$transcript"
    fi
}

# Read effective context size for THIS conversation via the shared scan
# (T-2885, lib/context_tokens.py) — also used by budget-gate.sh, so the two
# gauges cannot drift apart again. Scopes usage entries to the dominant model
# since the last compact_boundary (not the newest raw entry), which is what
# resets this reading across a compaction — a reset checkpoint.sh's own
# inline copy never received (only budget-gate.sh's did, per T-2322).
# Uses tail -c (O(1) seek) so a 30MB transcript stays a ~2MB scan window.
get_context_tokens() {
    local transcript="$1"
    local session_start_ts=""
    local ts_file="$CONTEXT_DIR/working/.session-start-ts"
    if [ -f "$ts_file" ]; then
        session_start_ts=$(tr -d '[:space:]' < "$ts_file" 2>/dev/null) || session_start_ts=""
    fi
    tail -c 10000000 "$transcript" 2>/dev/null | python3 "$FRAMEWORK_ROOT/lib/context_tokens.py" "$session_start_ts" 2>/dev/null
}

# ── T-3248: useful-headroom BASELINE ─────────────────────────────────────────
# BASELINE = the context this session had already paid for at its FIRST measured
# turn — CLAUDE.md, the hook set, the injected handover, the opening prompt. It
# is the total (input + cache_read + cache_creation) of the EARLIEST usage entry
# of the dominant model since the last compact_boundary, filtered by
# .session-start-ts. Same scoping rules as lib/context_tokens.py, which returns
# the LAST in-scope entry (current usage); this takes the FIRST (the floor).
# Inlined rather than shared because the lib is out of T-3248's write-set — if
# the lib's scoping rules move, this scan must move with them.
# Same trust guard as the lib: fewer than 2 in-scope entries → 0 (not yet
# measurable), never a guess. Per-session-measured by construction: a heavier
# CLAUDE.md/hook set inflates the first turn's snapshot and thus the baseline.
# Reads the WHOLE transcript (no tail -c): the first entry lives at the HEAD of
# the post-boundary region, which a tail window truncates on long transcripts.
# Cached per (transcript, session-start-ts) in .session-baseline since the floor
# is constant for the life of a session — the full scan runs once. The cache is
# dropped on `reset` and on detected compaction (the floor is re-paid then).
get_baseline_tokens() {
    local transcript="$1"
    local session_start_ts=""
    local ts_file="$CONTEXT_DIR/working/.session-start-ts"
    if [ -f "$ts_file" ]; then
        session_start_ts=$(tr -d '[:space:]' < "$ts_file" 2>/dev/null) || session_start_ts=""
    fi
    T3248_TRANSCRIPT="$transcript" T3248_TS="$session_start_ts" T3248_CACHE="$BASELINE_FILE" \
        python3 - <<'PYEOF' 2>/dev/null
import json, os, time
from collections import Counter

transcript = os.environ["T3248_TRANSCRIPT"]
ts_filter = os.environ.get("T3248_TS", "")
cache_file = os.environ.get("T3248_CACHE", "")

# Fast path: baseline is constant per (transcript, session start).
if cache_file and os.path.exists(cache_file):
    try:
        with open(cache_file) as f:
            c = json.load(f)
        if (c.get("transcript") == transcript
                and c.get("session_start_ts", "") == ts_filter
                and isinstance(c.get("baseline_tokens"), int)
                and c["baseline_tokens"] > 0):
            print(c["baseline_tokens"])
            raise SystemExit(0)
    except SystemExit:
        raise
    except Exception:
        pass

entries = []  # (model, token_total) since the last compact_boundary, in order
try:
    with open(transcript, errors="replace") as f:
        for line in f:
            try:
                e = json.loads(line)
            except Exception:
                continue
            if e.get("type") == "system" and e.get("subtype") == "compact_boundary":
                entries = []
                continue
            model = e.get("message", {}).get("model", "")
            if model.startswith("<"):
                continue
            if ts_filter:
                entry_ts = e.get("timestamp", "")
                if entry_ts and entry_ts < ts_filter:
                    continue
            u = e.get("message", {}).get("usage")
            if u and "input_tokens" in u:
                entries.append((model, u["input_tokens"]
                                + u.get("cache_read_input_tokens", 0)
                                + u.get("cache_creation_input_tokens", 0)))
except Exception:
    print(0)
    raise SystemExit(0)

if not entries:
    print(0)
    raise SystemExit(0)
dominant, _ = Counter(m for m, _ in entries).most_common(1)[0]
in_scope = [t for m, t in entries if m == dominant]
if len(in_scope) < 2:
    print(0)
    raise SystemExit(0)
baseline = in_scope[0]
if cache_file:
    try:
        with open(cache_file, "w") as f:
            json.dump({"baseline_tokens": baseline, "transcript": transcript,
                       "session_start_ts": ts_filter,
                       "timestamp": int(time.time())}, f)
    except Exception:
        pass
print(baseline)
PYEOF
}

# T-3989 (1409): the critical auto-handover, callable on its own. checkpoint.sh runs it
# from PostToolUse, but PostToolUse never fires on a call PreToolUse budget-gate BLOCKED,
# so at critical the handover never ran and the session was cut off instead. budget-gate
# now calls `checkpoint.sh auto-handover <tokens>` on its block path. One implementation:
# same lock, same cooldown, same log.
# T-5507: HANDOVER_PUSH (T-5051) — 0 means this project pushes by its own route, so no
# handover leg may push, the detached retry below included. Same values handover.sh's
# _push_to_remotes treats as off.
_handover_push_enabled() {
    local _hp
    _hp=$(fw_config HANDOVER_PUSH 1 2>/dev/null || echo 1)
    case "$_hp" in
        0|false|False|FALSE|no|off) return 1 ;;
    esac
    return 0
}

_auto_handover_at_critical() {
    local tokens="${1:-0}"
    # --- Auto-trigger handover at critical (T-136) ---
    # Agent cannot be trusted to act on warnings at critical level.
    # Two guards:
    #   1. Re-entry lock: prevents recursive triggering within one checkpoint run
    #   2. Cooldown file: prevents re-firing for 10 minutes after last handover
    #      (Bug fix: without cooldown, every subsequent tool call re-triggers
    #       because tokens stay above critical — caused 23 handover commits in sprechloop)
    local handover_lock="$CONTEXT_DIR/working/.handover-in-progress"
    local handover_cooldown="$CONTEXT_DIR/working/.handover-cooldown"
    local COOLDOWN_SECONDS
    COOLDOWN_SECONDS=$(fw_config_int "HANDOVER_COOLDOWN" 600)

    local should_fire=true
    # T-3917 (G-110): a lock stranded by a kill no longer disables the
    # auto-handover forever — one predicate, shared with fw doctor.
    source "$FRAMEWORK_ROOT/lib/handover-lock.sh"
    local _stale_why
    if [ -f "$handover_lock" ] && _stale_why=$(fw_handover_lock_stale "$handover_lock"); then
        rm -f "$handover_lock"
        echo "[checkpoint] [auto] Cleared stale .handover-in-progress ($_stale_why) at $(date -u +%Y-%m-%dT%H:%M:%SZ)" \
            >> "$CONTEXT_DIR/working/.compact-log" 2>/dev/null || true
        echo "AUTO-HANDOVER: cleared a stale handover lock ($_stale_why)." >&2
    fi
    if [ -f "$handover_lock" ]; then
        should_fire=false
    elif [ -f "$handover_cooldown" ]; then
        local last_fired
        last_fired=$(tr -d '[:space:]' < "$handover_cooldown" 2>/dev/null)
        local now
        now=$(date +%s)
        if [ -n "$last_fired" ] && [ $((now - last_fired)) -lt "$COOLDOWN_SECONDS" ]; then
            should_fire=false
        fi
    fi

    if [ "$should_fire" = true ]; then
        echo "AUTO-HANDOVER: Triggering handover..." >&2
        fw_handover_lock_write "$handover_lock"   # T-3917: "<epoch> <pid>", not "1"
        date +%s > "$handover_cooldown"
        # T-1277: belt-and-braces — even with handover.sh's per-push timeout,
        # bound the total auto-handover wall time so the PostToolUse hook
        # cannot stall the Claude Code session for hours on slow networks.
        # Default 60s (push×N + commit + audit + handover write).
        _ah_total_timeout="${FW_HANDOVER_TOTAL_TIMEOUT:-60}"
        # T-2506: `bash <script>`, not bare exec — the budget-critical auto-handover
        # is the OTHER silent memory-capture path (T-179). A missing exec bit on the
        # vendored handover.sh would drop it exactly like pre-compact did. Interpreter
        # invocation makes it exec-bit-immune. Same class as pre-compact.sh fix.
        # T-2507: capture output to a durable file and branch on the handover's
        # TRUE exit code, then RECORD success/FAILED to the same .compact-log fw
        # doctor Check 5d reads. The budget-critical auto-handover failure was
        # echo-to-stderr ONLY (not-even-recorded) — the most catastrophic
        # memory-loss path, since the session is about to auto-restart. Now a
        # failed budget-critical handover surfaces exactly like a failed
        # pre-compact one. Sibling to T-2506 (pre-compact) / T-2374 (honest log).
        # T-5061 (G-130): the capture is its OWN file. It used to be .checkpoint.handover.stderr,
        # the very file budget-gate.sh appends this script's stderr to, so the `tail ... >&2`
        # below read the file it was writing. On the Greenfield laptop that file reached 183 GB.
        # The handover's output is also capped (head -c): a runaway writer inside the run is
        # cut off by SIGPIPE instead of filling the disk.
        _ah_capture="$CONTEXT_DIR/working/.checkpoint.handover.capture"
        local _ah_cap="${FW_HANDOVER_LOG_MAX_BYTES:-1048576}"
        case "$_ah_cap" in ''|*[!0-9]*) _ah_cap=1048576 ;; esac
        _ah_log="$CONTEXT_DIR/working/.compact-log"
        _ah_ts="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
        # T-3917: the handover runs in a subshell whose trap removes the lock on
        # ANY exit — a SIGTERM from the claude-fw terminator or a hook timeout
        # used to strand it (the normal-path rm below never ran). SIGKILL cannot
        # be trapped; the dead-pid test in fw_handover_lock_stale covers it.
        # T-3942 (832 G-083): judge the run by whether a handover COMMIT landed, not by the
        # exit of the timed run. handover.sh pushes after committing, under its own longer
        # push timeout; the 60 s outer timeout used to kill it mid-push, log FAILED and skip
        # the restart signal below although LATEST.md was already committed.
        local _ah_start _ah_ok=0 _ah_note=""
        _ah_start=$(date +%s)
        if ( trap 'rm -f "$handover_lock"' EXIT INT TERM HUP
             set -o pipefail
             timeout "$_ah_total_timeout" bash "$FRAMEWORK_ROOT/agents/handover/handover.sh" --commit 2>&1 \
                 | head -c "$_ah_cap" >"$_ah_capture" ); then
            _ah_ok=1
        elif _ah_sha=$(fw_handover_landed "${PROJECT_ROOT:-$(dirname "$CONTEXT_DIR")}" "$_ah_start"); then
            _ah_ok=1
            # T-4004 (1409 Ask 7b): the push the timeout cut off is usually just waiting on
            # the audit lock (pre-push). Finish it detached instead of leaving the handover
            # commit unpushed until someone notices: it outlives this hook and the restart.
            # T-5507: a project with HANDOVER_PUSH=0 (T-5051) pushes by its own route; the
            # retry must not push for it, and the note must not tell anyone to push.
            local _ah_push_log="$CONTEXT_DIR/working/.handover-push-retry.log"
            if ! _handover_push_enabled; then
                _ah_note=" (commit $_ah_sha landed; HANDOVER_PUSH=0, project setting: not pushed, the commit stays local — this project pushes through its own route)"
            elif command -v setsid >/dev/null 2>&1; then
                ( cd "${PROJECT_ROOT:-$(dirname "$CONTEXT_DIR")}" && \
                  setsid nohup bash -c 'echo "[$(date -u +%FT%TZ)] retrying handover push"; timeout 1800 "$1" push; echo "[$(date -u +%FT%TZ)] exit $?"' \
                      _ "${FW_BIN:-$FRAMEWORK_ROOT/bin/fw}" >> "$_ah_push_log" 2>&1 < /dev/null & ) 2>/dev/null || true
                _ah_note=" (commit $_ah_sha landed; push did not finish within ${_ah_total_timeout}s — retrying detached, log .handover-push-retry.log)"
            else
                _ah_note=" (commit $_ah_sha landed; push did not finish within ${_ah_total_timeout}s — run: $(_emit_user_command push))"
            fi
        fi
        if [ "$(stat -c %s "$_ah_capture" 2>/dev/null || echo 0)" -ge "$_ah_cap" ]; then
            echo "[checkpoint] [auto] Handover output cut at ${_ah_cap} bytes at $_ah_ts — a runaway writer (T-5061, G-130); see $_ah_capture" >> "$_ah_log" 2>/dev/null || true
        fi
        if [ "$_ah_ok" = 1 ]; then
            tail -5 "$_ah_capture" >&2 2>/dev/null || true
            echo "[checkpoint] [auto] Handover generated at $_ah_ts$_ah_note" >> "$_ah_log" 2>/dev/null || true
            echo "AUTO-HANDOVER: Handover committed. Fill [TODO] sections, then re-commit." >&2
            # T-186: Write restart signal for wrapper script (T-179 auto-restart)
            local restart_signal="$CONTEXT_DIR/working/.restart-requested"
            local session_id=""
            if [ -f "$CONTEXT_DIR/working/session.yaml" ]; then
                session_id=$(grep "^session_id:" "$CONTEXT_DIR/working/session.yaml" 2>/dev/null | cut -d: -f2 | tr -d ' ') || true
            fi
            # T-2363 (T-2158 S1): if .next-directive.yaml exists, fold its
            # `directive:` value into the restart signal so the resumed
            # session can pick it up. Absent file → JSON shape unchanged
            # (backward-compat with all pre-T-2363 sessions and old
            # claude-fw wrapper versions, which ignore unknown JSON keys).
            local _directive_file="$CONTEXT_DIR/working/.next-directive.yaml"
            local _directive_json=""
            if [ -f "$_directive_file" ]; then
                _directive_json=$(python3 -c "
import yaml, json, sys
try:
    with open('$_directive_file') as f:
        d = yaml.safe_load(f) or {}
    v = d.get('directive')
    if isinstance(v, str) and v.strip():
        print(',\"directive\":' + json.dumps(v.strip()))
except Exception:
    pass
" 2>/dev/null) || _directive_json=""
            fi
            cat > "$restart_signal" << SIGNAL_EOF
{"timestamp":"$(date -u +%Y-%m-%dT%H:%M:%SZ)","session_id":"${session_id:-unknown}","reason":"critical_budget_auto_handover","tokens":${tokens:-0}${_directive_json}}
SIGNAL_EOF
            echo "AUTO-RESTART: Signal written — wrapper will auto-restart on exit." >&2
        else
            tail -5 "$_ah_capture" >&2 2>/dev/null || true
            echo "[checkpoint] [auto] Handover FAILED at $_ah_ts — see $_ah_capture" >> "$_ah_log" 2>/dev/null || true
            echo "AUTO-HANDOVER: Failed — run '$(_fw_cmd) handover' manually." >&2
        fi
        rm -f "$handover_lock"
    fi
}

# T-4226: the band name for a used count, read off the ladder thresholds above.
_budget_band() {
    local tokens="$1"
    if [ "$tokens" -ge "$TOKEN_CRITICAL" ]; then echo "Stop"
    elif [ "$tokens" -ge "$TOKEN_URGENT" ]; then echo "Red"
    elif [ "$tokens" -ge "$TOKEN_WARN" ]; then echo "Amber"
    else echo "Green"
    fi
}

# T-4226: tokens still to add before a band's threshold is reached (0 once reached).
_tokens_to_go() {
    local to_go=$(( $1 - $2 ))
    [ "$to_go" -lt 0 ] && to_go=0
    echo "$to_go"
}

# T-5361: `budget` found a cache whose ONLY fault is age. Measure live from THIS
# Claude session's own transcript, found by its session id (CLAUDE_CODE_SESSION_ID,
# or the stem of FW_TRANSCRIPT_PATH) — never "the newest transcript", which in a
# TermLink worker is the parent's. No id, no own transcript, or a failed scan:
# print the cache's unknown answer ($1) with one more reason, as before.
_budget_live() {
    local cached="$1" sid="$2" age transcript="" d detail tokens model mstate prov level
    age=$(printf '%s\n' "$cached" | sed -n 's/^stale_age: //p')
    cached=$(printf '%s\n' "$cached" | grep -v '^stale_age: ')
    _budget_live_fail() { printf '%s\n' "$cached"; echo "reason: $1"; }
    if [ -z "$sid" ]; then
        _budget_live_fail "no Claude session id (CLAUDE_CODE_SESSION_ID / FW_TRANSCRIPT_PATH) to find this session's own transcript"
        return 0
    fi
    case "$sid" in *[!A-Za-z0-9._-]*|.*)
        _budget_live_fail "Claude session id is not a plain id; not used as a path"
        return 0 ;;
    esac
    if [ -n "${FW_TRANSCRIPT_PATH:-}" ] && [ -f "$FW_TRANSCRIPT_PATH" ] \
            && [ "$(basename "$FW_TRANSCRIPT_PATH" .jsonl)" = "$sid" ]; then
        transcript="$FW_TRANSCRIPT_PATH"
    else
        while IFS= read -r d; do
            if [ -f "$d/$sid.jsonl" ]; then transcript="$d/$sid.jsonl"; break; fi
        done < <(fw_claude_project_dirs)
    fi
    if [ -z "$transcript" ]; then
        _budget_live_fail "no transcript for this Claude session ($sid) under the project's ~/.claude/projects dir"
        return 0
    fi
    detail=$(tail -c 10000000 "$transcript" 2>/dev/null \
        | python3 "$FRAMEWORK_ROOT/lib/context_tokens.py" "$(cat "$CONTEXT_DIR/working/.session-start-ts" 2>/dev/null | tr -d '[:space:]')" --with-status 2>/dev/null) || detail=""
    tokens=$(printf '%s' "$detail" | cut -f1)
    model=$(printf '%s' "$detail" | cut -sf2)
    mstate=$(printf '%s' "$detail" | cut -sf3)
    prov=$(printf '%s' "$detail" | cut -sf4)
    if [[ "$tokens" =~ ^[0-9]+$ ]] && [ -n "$model" ] && [ "$mstate" = "measured" ]; then
        level=ok
        if [ "$tokens" -ge "$TOKEN_CRITICAL" ]; then level=critical
        elif [ "$tokens" -ge "$TOKEN_URGENT" ]; then level=urgent
        elif [ "$tokens" -ge "$TOKEN_WARN" ]; then level=warn
        fi
        echo "level: $level"
        echo "tokens: $tokens"
        echo "source: transcript (cache was ${age}s old)"
        echo "free_tokens: $((CONTEXT_WINDOW - tokens))"
        echo "band: $(_budget_band "$tokens")"
    elif [ "$mstate" = "young" ]; then
        local _prov=""
        [ "${prov:-0}" -gt 0 ] 2>/dev/null && _prov=" (newest provisional reading: ${prov})"
        echo "level: unknown"
        echo "reason: Context tokens: not yet measured since this session (re)started${_prov}. Do NOT use budget figures from before the restart (handover, compaction summary); check again after your next tool call."
        echo "source: transcript (cache was ${age}s old)"
    else
        _budget_live_fail "live scan of this session's transcript gave no measurement"
    fi
}

warn_by_tokens() {
    local tokens="$1"
    local pct=$((tokens * 100 / CONTEXT_WINDOW))

    if [ "$tokens" -ge "$TOKEN_CRITICAL" ]; then
        echo "" >&2
        echo "===========================================" >&2
        echo "Session wrapping up: ${tokens} tokens (~${pct}% of the ${CONTEXT_WINDOW}-token budget cap; Stop band)." >&2
        echo "Task files have all essential state. Commit and handover." >&2
        echo "Details: docs/context-compaction.md (budget ladder, what handover/compact capture)" >&2
        echo "===========================================" >&2
        echo "" >&2

        _auto_handover_at_critical "$tokens"
    elif [ "$tokens" -ge "$TOKEN_URGENT" ]; then
        echo "" >&2
        echo "WARNING: Context at ${tokens} tokens (~${pct}% of the ${CONTEXT_WINDOW}-token budget cap; Red band)." >&2
        echo "BUDGET: Do not start new implementation work. Commit and handover." >&2
        echo "ACTION: Commit work, then '$(_fw_cmd) handover --checkpoint'" >&2
        echo "Details: docs/context-compaction.md (budget ladder, what to do at each level)" >&2
        echo "" >&2
    elif [ "$tokens" -ge "$TOKEN_WARN" ]; then
        echo "" >&2
        echo "Note: Context at ${tokens} tokens (~${pct}%)." >&2
        echo "BUDGET: Propose only small, bounded tasks. Commit before starting new work. (docs/context-compaction.md)" >&2
        echo "" >&2
    fi
}

# Detect compaction: if previous reading was >100K and current is 0 or <10K,
# context was just compacted (summarized). This is a critical event because
# the agent's working memory has been destroyed.
# Note: Still useful with auto-compaction disabled (D-027) — detects manual /compact
# events and alerts the agent to run resume. Not dead code.
detect_compaction() {
    local tokens="$1"
    if [ -f "$PREV_TOKENS_FILE" ]; then
        local prev
        prev=$(tr -d '[:space:]' < "$PREV_TOKENS_FILE" 2>/dev/null) || prev=0
        if [ "${prev:-0}" -gt 100000 ] && [ "$tokens" -lt 10000 ]; then
            # T-3248: the post-compact session re-pays the floor — drop the
            # cached baseline so the next reading measures the new one.
            rm -f "$BASELINE_FILE"
            echo "" >&2
            echo "===========================================" >&2
            echo "COMPACTION DETECTED: Tokens dropped ${prev} -> ${tokens}." >&2
            echo "Context was summarized — working memory is lost." >&2
            echo "The auto-injected recovery banner you may have seen is a ~2KB PREVIEW of a" >&2
            echo "much larger (30-50KB) payload — most of it never reached you. Do not treat" >&2
            echo "that banner as complete." >&2
            echo "ACTION: Run '$(_fw_cmd) resume status' then '$(_fw_cmd) resume sync' — these" >&2
            echo "read the full state from disk, not the truncated preview." >&2
            echo "Details: docs/context-compaction.md" >&2
            echo "===========================================" >&2
            echo "" >&2
        fi
    fi
    echo "$tokens" > "$PREV_TOKENS_FILE"
}

warn_by_calls() {
    local count="$1"
    if [ "$count" -ge "$CALL_CRITICAL" ]; then
        echo "" >&2
        echo "===========================================" >&2
        echo "CRITICAL: $count tool calls since last commit (no token data)." >&2
        echo "ACTION: Commit now, then '$(_fw_cmd) handover'." >&2
        echo "===========================================" >&2
        echo "" >&2
    elif [ "$count" -ge "$CALL_URGENT" ]; then
        echo "" >&2
        echo "WARNING: $count tool calls since last commit (no token data)." >&2
        echo "Consider: $(_fw_cmd) handover --checkpoint" >&2
        echo "" >&2
    elif [ "$count" -ge "$CALL_WARN" ]; then
        echo "" >&2
        echo "Note: $count tool calls since last commit." >&2
        echo "" >&2
    fi
}

case "${1:-}" in
    auto-handover)
        # T-3989: budget-gate.sh calls this on its critical BLOCK path.
        _auto_handover_at_critical "${2:-0}"
        exit 0
        ;;
    post-tool)
        # T-2377: capture the hook stdin JSON so we can use the authoritative
        # transcript_path. Correct in worktrees / bg jobs where PROJECT_ROOT-based
        # reconstruction points at the wrong (launch-cwd) project dir. FW_TRANSCRIPT_PATH
        # is an explicit override for tests / manual runs.
        HOOK_INPUT=$(cat 2>/dev/null || true)
        HOOK_TRANSCRIPT=$(printf '%s' "$HOOK_INPUT" | python3 -c "
import sys, json
try: print(json.load(sys.stdin).get('transcript_path') or '')
except Exception: print('')
" 2>/dev/null) || HOOK_TRANSCRIPT=""
        HOOK_TRANSCRIPT="${HOOK_TRANSCRIPT:-${FW_TRANSCRIPT_PATH:-}}"

        count=$(increment_counter)

        # Only check tokens every N calls (23ms per check is fine, but no need every call)
        if [ $((count % TOKEN_CHECK_INTERVAL)) -eq 0 ] || [ "$count" -eq 1 ]; then
            have_tokens=false
            transcript=$(find_transcript "$HOOK_TRANSCRIPT" 2>/dev/null) || true
            if [ -n "${transcript:-}" ]; then
                tokens=$(get_context_tokens "$transcript") || true
                if [ "${tokens:-0}" -gt 0 ]; then
                    detect_compaction "$tokens"
                    warn_by_tokens "$tokens"
                    have_tokens=true
                elif [ -f "$PREV_TOKENS_FILE" ]; then
                    # Token reading is 0 but we had a previous reading — possible compaction
                    detect_compaction 0
                fi
            fi

            # Fallback: tool-call warnings (only if no token data)
            if [ "$have_tokens" = false ]; then
                warn_by_calls "$count"
            fi
        fi

        # --- Approval Notification (T-691, Gap 1 from T-636 research) ---
        # Check for resolved Watchtower approvals the agent hasn't seen yet.
        # When a human approves in Watchtower, the agent has no way to know
        # unless it retries the command. This closes the feedback loop.
        APPROVAL_CHECK_INTERVAL=3
        if [ $((count % APPROVAL_CHECK_INTERVAL)) -eq 0 ]; then
            APPROVALS_DIR="$PROJECT_ROOT/.context/approvals"
            NOTIFIED_FILE="$CONTEXT_DIR/working/.approval-notified"
            touch "$NOTIFIED_FILE" 2>/dev/null || true

            if [ -d "$APPROVALS_DIR" ]; then
                for resolved in "$APPROVALS_DIR"/resolved-*.yaml; do
                    [ -f "$resolved" ] || continue
                    basename_f=$(basename "$resolved")

                    # Skip if already notified
                    grep -qF "$basename_f" "$NOTIFIED_FILE" 2>/dev/null && continue

                    # Check if approved (not consumed/expired/rejected)
                    file_status=$(grep '^status:' "$resolved" 2>/dev/null | head -1 | sed 's/status: *//')
                    [ "$file_status" = "approved" ] || continue

                    # Check age — only notify for approvals < 1 hour old
                    responded_at=$(grep 'responded_at:' "$resolved" 2>/dev/null | head -1 | sed "s/.*responded_at: *'\\{0,1\\}//;s/'.*//")
                    if [ -n "$responded_at" ]; then
                        # T-1158: Portable date conversion
                        source "${FRAMEWORK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}/lib/compat.sh" 2>/dev/null || true
                        resp_epoch=$(_date_to_epoch "$responded_at" 2>/dev/null) || resp_epoch=0
                        now_epoch=$(date +%s)
                        age=$(( now_epoch - resp_epoch ))
                        [ "$age" -gt 3600 ] && continue
                    fi

                    # Extract command preview for the notification
                    cmd_preview=$(grep 'command_preview:' "$resolved" 2>/dev/null | head -1 | sed 's/command_preview: *//')

                    echo "" >&2
                    echo "────────────────────────────────────────────" >&2
                    echo "  APPROVAL READY — Human approved in Watchtower" >&2
                    echo "  Command: ${cmd_preview:0:120}" >&2
                    echo "  Action: Retry the blocked command now." >&2
                    echo "────────────────────────────────────────────" >&2
                    echo "" >&2

                    # Mark as notified
                    echo "$basename_f" >> "$NOTIFIED_FILE"
                done

                # --- Stale pending cleanup (Gap 3 from T-636 research) ---
                # Remove pending files older than 2 hours
                STALE_AGE=7200
                for pending in "$APPROVALS_DIR"/pending-*.yaml; do
                    [ -f "$pending" ] || continue
                    file_age=$(( $(date +%s) - $(stat -c %Y "$pending" 2>/dev/null || echo 0) ))
                    if [ "$file_age" -gt "$STALE_AGE" ]; then
                        rm -f "$pending"
                    fi
                done

                # --- Stale resolved cleanup (T-694) ---
                # Remove resolved files older than 7 days (bypass-log.yaml is the permanent record)
                STALE_RESOLVED_AGE=604800
                for resolved_old in "$APPROVALS_DIR"/resolved-*.yaml; do
                    [ -f "$resolved_old" ] || continue
                    file_age=$(( $(date +%s) - $(stat -c %Y "$resolved_old" 2>/dev/null || echo 0) ))
                    if [ "$file_age" -gt "$STALE_RESOLVED_AGE" ]; then
                        rm -f "$resolved_old"
                    fi
                done
            fi
        fi

        # --- Research Capture Checkpoint (C-003, T-194) ---
        # Every 20 tool calls, check if focused inception task has uncommitted research
        INCEPTION_RESEARCH_INTERVAL=20
        if [ $((count % INCEPTION_RESEARCH_INTERVAL)) -eq 0 ]; then
            FOCUS_FILE="$CONTEXT_DIR/working/focus.yaml"
            if [ -f "$FOCUS_FILE" ]; then
                focus_task=$(grep '^task_id:' "$FOCUS_FILE" 2>/dev/null | sed 's/task_id: *//' | tr -d ' "') || true
                if [ -n "$focus_task" ]; then
                    focus_task_file=$(find "$PROJECT_ROOT/.tasks" -name "${focus_task}-*" -type f 2>/dev/null | head -1)
                    if [ -n "$focus_task_file" ] && grep -q "^workflow_type: inception" "$focus_task_file" 2>/dev/null; then
                        # Check if research artifact has uncommitted changes or exists in working tree
                        has_research_change=$(git -C "$PROJECT_ROOT" diff --name-only 2>/dev/null | grep "^docs/reports/${focus_task}" || true)
                        has_staged_research=$(git -C "$PROJECT_ROOT" diff --cached --name-only 2>/dev/null | grep "^docs/reports/${focus_task}" || true)
                        if [ -z "$has_research_change" ] && [ -z "$has_staged_research" ]; then
                            # Also check if artifact exists at all
                            has_artifact=$(find "$PROJECT_ROOT/docs/reports/" -name "${focus_task}-*" -type f 2>/dev/null | head -1)
                            if [ -z "$has_artifact" ]; then
                                echo "" >&2
                                echo "NOTE: Inception checkpoint (C-003) — $count tool calls on $focus_task, no research artifact in docs/reports/" >&2
                                echo "  Create: docs/reports/${focus_task}-*.md (the thinking trail IS the artifact)" >&2
                                echo "" >&2
                            else
                                # Artifact exists but hasn't been modified — might be stale
                                artifact_age=$(( $(date +%s) - $(stat -c %Y "$has_artifact" 2>/dev/null || echo 0) ))
                                if [ "$artifact_age" -gt 1800 ]; then  # 30 min
                                    echo "" >&2
                                    echo "NOTE: Inception checkpoint (C-003) — research artifact for $focus_task not updated in $((artifact_age / 60))min" >&2
                                    echo "  Consider updating: $has_artifact" >&2
                                    echo "" >&2
                                fi
                            fi
                            # Log the prompt
                            echo "$(date -Iseconds) $focus_task prompted counter=$count" >> "$CONTEXT_DIR/working/.inception-checkpoint-log" 2>/dev/null || true
                        fi
                    fi
                fi
            fi
        fi

        exit 0
        ;;
    reset)
        # Clear all session-specific state.
        # Note: `fw context init` should call `checkpoint.sh reset` at session start
        # to ensure clean state. Bug 1 fix (no transcript cache) handles stale
        # transcripts regardless, but clearing prev-tokens prevents false compaction alerts.
        ensure_counter
        echo "0" > "$COUNTER_FILE"
        rm -f "$PREV_TOKENS_FILE"
        rm -f "$BASELINE_FILE"  # T-3248: baseline is per-session — re-measure next session
        rm -f "$CONTEXT_DIR/working/.restart-requested"  # T-186: clean up restart signal
        rm -f "$CONTEXT_DIR/working/.approval-notified"  # T-694: reset approval notification tracker
        echo "Counter reset."
        ;;
    status)
        ensure_counter
        echo "Tool calls since last commit: $(tr -d '[:space:]' < "$COUNTER_FILE")"
        # T-2377: honor an explicit transcript path (FW_TRANSCRIPT_PATH) for manual
        # runs; falls back to reconstruction when unset.
        transcript=$(find_transcript "${FW_TRANSCRIPT_PATH:-}" 2>/dev/null) || true
        if [ -n "${transcript:-}" ]; then
            # T-3204: `status` is where a human asks "where am I", so it is the one
            # caller that opts in to the model. The cap is a dial, and a dial you
            # cannot see the units of is not tunable — naming the model it is
            # currently being applied to is what makes the number actionable.
            detail=$(tail -c 10000000 "$transcript" 2>/dev/null \
                | python3 "$FRAMEWORK_ROOT/lib/context_tokens.py" "$(cat "$CONTEXT_DIR/working/.session-start-ts" 2>/dev/null | tr -d '[:space:]')" --with-model --with-status 2>/dev/null) || true
            tokens=$(printf '%s' "${detail:-}" | cut -f1)
            model=$(printf '%s' "${detail:-}" | cut -f2)
            # T-5354 (G-139, 0506): right after a compaction or restart the counter is
            # `young` (fewer than 2 usage entries since the boundary). A bare
            # "unavailable" left the agent to fall back on the stale figure in the
            # compaction summary; say what the state is and what to do instead.
            mstate=$(printf '%s' "${detail:-}" | cut -f3)
            provisional=$(printf '%s' "${detail:-}" | cut -f4)
            if [ "${tokens:-0}" -gt 0 ]; then
                pct=$((tokens * 100 / CONTEXT_WINDOW))
                echo "Context tokens: ${tokens} (~${pct}% of the ${CONTEXT_WINDOW}-token budget cap)"
                echo "Band: $(_budget_band "$tokens") — free $((CONTEXT_WINDOW - tokens)) tokens; spawn reserve R=${BUDGET_RESERVE} (Green spawns, Amber small only, Red and Stop none)"
                echo "To each band: Amber at ${TOKEN_WARN} used (+$(_tokens_to_go "$TOKEN_WARN" "$tokens")), Red at ${TOKEN_URGENT} (+$(_tokens_to_go "$TOKEN_URGENT" "$tokens")), Stop at ${TOKEN_CRITICAL} (+$(_tokens_to_go "$TOKEN_CRITICAL" "$tokens"))"
                echo "Model: ${model:-unknown} — the cap is a configured dial, not this model's window."
                echo "  Raise or lower it with: $(_fw_cmd) config set CONTEXT_WINDOW <tokens>"
            elif [ "${mstate:-}" = "young" ]; then
                _prov=""
                [ "${provisional:-0}" -gt 0 ] 2>/dev/null && _prov=" (newest provisional reading: ${provisional})"
                echo "Context tokens: not yet measured since this session (re)started${_prov}. Do NOT use budget figures from before the restart (handover, compaction summary); check again after your next tool call."
            else
                echo "Context tokens: unavailable (no usage data)"
            fi
            # T-3248: useful headroom — the work a session can actually do is
            # WINDOW - BASELINE, not WINDOW; every restart re-pays the baseline
            # in full (arc-012 E9: a 52.6k floor in a 58000 cap left ~4% to work
            # in, invisibly). Measurement only: no threshold, nothing gates on it.
            baseline=$(get_baseline_tokens "$transcript") || baseline=0
            if [ "${baseline:-0}" -gt 0 ] 2>/dev/null; then
                headroom=$((CONTEXT_WINDOW - baseline))
                hr_ratio=$(awk -v h="$headroom" -v w="$CONTEXT_WINDOW" 'BEGIN{printf "%.2f", h/w}')
                echo "Useful headroom: ${headroom} tokens (cap ${CONTEXT_WINDOW} - baseline ${baseline} paid before this session's first turn; ratio ${hr_ratio})"
            else
                echo "Useful headroom: unavailable (session baseline not yet measurable from transcript)"
            fi
        else
            echo "Context tokens: unavailable (no transcript)"
            echo "Useful headroom: unavailable (no transcript)"
        fi
        ;;
    baseline)
        # T-3248: bare-integer BASELINE for machine callers (budget-gate.sh and
        # tests); 0 = not yet measurable. Optional arg = explicit transcript
        # path (budget-gate has already resolved one); FW_TRANSCRIPT_PATH and
        # reconstruction are the fallbacks, same as `status`.
        transcript=$(find_transcript "${2:-${FW_TRANSCRIPT_PATH:-}}" 2>/dev/null) || true
        if [ -z "${transcript:-}" ]; then
            echo "0"
            exit 0
        fi
        get_baseline_tokens "$transcript" || echo "0"
        ;;
    budget)
        # T-3241 (folds in field report 001-CashWeb T-222/G-087): safe reader for
        # .budget-status. Never echoes a cached "ok" when the writer marked the
        # measurement unknown, the cache has aged past STATUS_MAX_AGE, or it was
        # written by a different session — each of those now reports "unknown"
        # plus the reason, instead of a plausible-looking but wrong level. Prefer
        # this over `cat .budget-status` directly (the exploitation path named in
        # the field report — CLAUDE.md's own Post-Compact Budget Note pointed
        # agents straight at a raw cat of this file as the "live gauge").
        BUDGET_FILE="$CONTEXT_DIR/working/.budget-status"
        MY_SESSION_ID=""
        if [ -f "$CONTEXT_DIR/working/session.yaml" ]; then
            MY_SESSION_ID=$(grep "^session_id:" "$CONTEXT_DIR/working/session.yaml" 2>/dev/null | cut -d: -f2 | tr -d ' ') || true
        fi
        if [ ! -f "$BUDGET_FILE" ]; then
            echo "level: unknown"
            echo "reason: no cache file"
            exit 0
        fi
        # T-3598: the framework session_id above is shared by every Claude
        # process in the project (session.yaml), so it cannot tell the parent
        # from a TermLink worker. The Claude session id can: CLAUDE_CODE_SESSION_ID
        # in a Bash call, else the stem of FW_TRANSCRIPT_PATH.
        MY_CLAUDE_SID="${CLAUDE_CODE_SESSION_ID:-}"
        if [ -z "$MY_CLAUDE_SID" ] && [ -n "${FW_TRANSCRIPT_PATH:-}" ]; then
            MY_CLAUDE_SID=$(basename "$FW_TRANSCRIPT_PATH" .jsonl)
        fi
        _budget_rc=0
        _budget_out=$(BUDGET_FILE="$BUDGET_FILE" MY_SESSION_ID="$MY_SESSION_ID" MY_CLAUDE_SID="$MY_CLAUDE_SID" CONTEXT_WINDOW="$CONTEXT_WINDOW" STATUS_MAX_AGE="$(fw_config_int "BUDGET_STATUS_MAX_AGE" 90)" python3 -c "
import json, os, time, sys

budget_file = os.environ['BUDGET_FILE']
my_sid = os.environ.get('MY_SESSION_ID') or 'unknown'
max_age = int(os.environ['STATUS_MAX_AGE'])

try:
    with open(budget_file) as f:
        s = json.load(f)
except Exception as e:
    print('level: unknown')
    print(f'reason: cache unreadable ({type(e).__name__})')
    sys.exit(0)

level = s.get('level', 'unknown')
tokens = s.get('tokens')
ts = s.get('timestamp', 0) or 0
sid = s.get('session_id', 'unknown')
age = int(time.time()) - ts if ts else 999999

reasons = []
if level == 'unknown':
    reasons.append('writer marked this measurement unknown (scan failed or could not be confirmed)')
if age > max_age:
    reasons.append(f'cache is {age}s old (max {max_age}s)')
if sid != 'unknown' and my_sid != 'unknown' and sid != my_sid:
    reasons.append(f'cache was written by session {sid}, not this session ({my_sid})')
csid = s.get('claude_session_id') or ''
my_csid = os.environ.get('MY_CLAUDE_SID') or ''
if csid and my_csid and csid != my_csid:
    reasons.append(f'cache was written by Claude session {csid}, not this one ({my_csid})')

if reasons:
    print('level: unknown')
    for r in reasons:
        print(f'reason: {r}')
    print(f'raw_level: {level}')
    print(f'raw_tokens: {tokens}')
    # T-5361: age is the ONLY reason -> the caller may measure live from this
    # session's own transcript. Exit 3 signals that; the lines above are kept
    # as the answer if the live measurement fails too.
    if len(reasons) == 1 and age > max_age:
        print(f'stale_age: {age}')
        sys.exit(3)
else:
    print(f'level: {level}')
    print(f'tokens: {tokens}')
    print(f'age_seconds: {age}')
    # T-4226: free tokens against the configured cap, and the band they name.
    # The level line above keeps the machine names (ok/warn/urgent/critical).
    if isinstance(tokens, int):
        band = {'ok': 'Green', 'warn': 'Amber', 'urgent': 'Red', 'critical': 'Stop'}.get(level, 'unknown')
        window = int(os.environ['CONTEXT_WINDOW'])
        print(f'free_tokens: {window - tokens}')
        print(f'band: {band}')
    # T-3248: pass the useful-headroom fields through when the writer measured
    # them (budget-gate rides them along in the same cache write). Absent or
    # null fields print nothing — measurement only, never a fabricated number.
    if isinstance(s.get('baseline_tokens'), int):
        print(f\"baseline_tokens: {s['baseline_tokens']}\")
        print(f\"headroom_tokens: {s.get('headroom_tokens')}\")
        print(f\"headroom_ratio: {s.get('headroom_ratio')}\")
") || _budget_rc=$?
        if [ "$_budget_rc" -eq 3 ]; then
            _budget_live "$_budget_out" "$MY_CLAUDE_SID"
        else
            printf '%s\n' "$_budget_out"
        fi
        ;;
    *)
        # T-4227: usage error, not a hook crash. T-4667: the message goes to stderr.
        fw_hook_usage_exit 1 "Usage: checkpoint.sh {post-tool|reset|status|budget|baseline}"
        ;;
esac
