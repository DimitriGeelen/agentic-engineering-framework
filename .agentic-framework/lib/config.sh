#!/bin/bash
# lib/config.sh — 3-tier configuration resolution
#
# Pattern: explicit arg > FW_* env var > hardcoded default
#
# Usage:
#   source "$FRAMEWORK_ROOT/lib/config.sh"
#   CONTEXT_WINDOW=$(fw_config "CONTEXT_WINDOW" 800000)
#   DISPATCH_LIMIT=$(fw_config_int "DISPATCH_LIMIT" 0)
#
# Origin: T-817 inception (traceAI pattern adoption), T-819 build

[[ -n "${_FW_CONFIG_LOADED:-}" ]] && return 0
_FW_CONFIG_LOADED=1

# _fw_config_file_val KEY — read a value from .framework.yaml
# Supports dot-notation (e.g., watchtower.port) and flat keys
_fw_config_file_val() {
    local key="$1"
    local config_file="${PROJECT_ROOT:-.}/.framework.yaml"

    # Skip if no config file
    [ -f "$config_file" ] || return 1

    # For simple (non-dotted) keys, use grep for speed (no Python startup).
    # T-1557 / L-302: guard the inner grep with `|| true` so a missing key does
    # not silent-exit the calling shell under set -e -o pipefail.
    if [[ "$key" != *.* ]]; then
        local val
        val=$( { grep "^${key}:" "$config_file" 2>/dev/null || true; } | head -1 | sed "s/^${key}:[[:space:]]*//;s/[[:space:]]*$//;s/^[\"']//;s/[\"']$//")
        [ -n "$val" ] && echo "$val" && return 0
        return 1
    fi

    # For dotted keys, use Python for nested YAML lookup
    python3 - "$config_file" "$key" << 'PYVAL' 2>/dev/null
import yaml, sys
try:
    with open(sys.argv[1]) as f:
        data = yaml.safe_load(f) or {}
    parts = sys.argv[2].split('.')
    current = data
    for part in parts:
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            sys.exit(1)
    print(current)
except:
    sys.exit(1)
PYVAL
}

# fw_config KEY DEFAULT [EXPLICIT_VALUE]
# Returns: EXPLICIT_VALUE if non-empty, else FW_KEY env var, else .framework.yaml, else DEFAULT
# _fw_registry_default KEY — the default this key declares in FW_CONFIG_REGISTRY.
# Empty when the key is not registered. Defined above fw_config because fw_config
# calls it (T-3013).
_fw_registry_default() {
    local want="$1" entry
    for entry in "${FW_CONFIG_REGISTRY[@]}"; do
        if [ "${entry%%|*}" = "$want" ]; then
            local rest="${entry#*|}"
            printf '%s' "${rest%%|*}"
            return 0
        fi
    done
    return 0
}

fw_config() {
    local key="$1"
    # T-3013 / OBS-255: `$2` was unguarded, so `fw_config KEY` — the natural call
    # when the registry already states the default — was FATAL under `set -u`,
    # which bin/fw sets globally. Fatal in the quietest possible way: an
    # unbound-variable exit is not a command failure, so `|| fallback` does not
    # catch it, and a `2>/dev/null` on the call hides the message. It surfaced as
    # `fw doctor` stopping at line 31 of 113 with exit 1 and no error text.
    #
    # With no default argument we now fall back to FW_CONFIG_REGISTRY, which is
    # where the default is written down anyway. Safe by construction: the previous
    # one-arg behaviour was a hard exit, so no caller can be relying on it.
    local default
    if [ $# -ge 2 ]; then
        default="$2"
    else
        default="$(_fw_registry_default "$key")"
    fi
    local _FWC_SRC _FWC_VAL
    _fw_config_resolve "$key" "$default" "${3:-}"
    echo "$_FWC_VAL"
}

# _fw_config_resolve KEY DEFAULT EXPLICIT — the ONE resolution behind fw_config and
# fw_config_source (T-5499): sets the caller's _FWC_VAL and _FWC_SRC
# (explicit | env | file | default). Declare both `local` before calling.
_fw_config_resolve() {
    local key="$1" default="$2" explicit="$3"

    # Tier 1: Explicit argument wins
    if [ -n "$explicit" ]; then
        _FWC_SRC=explicit; _FWC_VAL="$explicit"
        return
    fi

    # Tier 2: Environment variable (FW_ prefix)
    local env_var="FW_${key}"
    local env_val="${!env_var:-}"
    if [ -n "$env_val" ]; then
        _FWC_SRC=env; _FWC_VAL="$env_val"
        return
    fi

    # Tier 3: .framework.yaml persistent config (T-891)
    local file_val
    if file_val=$(_fw_config_file_val "$key" 2>/dev/null) && [ -n "$file_val" ]; then
        _FWC_SRC=file; _FWC_VAL="$file_val"
        return
    fi

    # Tier 4: Default
    _FWC_SRC=default; _FWC_VAL="$default"
}

# fw_config_source KEY [DEFAULT] [EXPLICIT] — which tier fw_config took the value
# from: explicit | env | file | default (T-5499). Same resolution, so it cannot
# disagree with fw_config. It does not validate: fw_config_int may still replace an
# invalid value with its default, which the caller detects by comparing values.
fw_config_source() {
    local key="$1" default="${2:-}"
    local _FWC_SRC _FWC_VAL
    _fw_config_resolve "$key" "$default" "${3:-}"
    echo "$_FWC_SRC"
}

# _fw_humanize_seconds SECONDS
# Render a duration in seconds as a short human phrase, for prose that quotes a
# resolved config window alongside the raw number (T-3087). Called by the Tier 0
# grant-window messages in bin/fw (tier0 approve, approvals help), both of which
# source this file first.
#
# Non-numeric or empty input echoes back unchanged: these are message strings, so
# a surprising value should surface in the text, never abort the command.
#   300 -> "5 minutes"   3600 -> "1 hour"   90 -> "1 minute 30 seconds"
_fw_humanize_seconds() {
    local total="${1:-}"
    if ! [[ "$total" =~ ^[0-9]+$ ]]; then
        echo "$total"
        return
    fi

    local unit count parts=""
    for unit in "86400:day" "3600:hour" "60:minute" "1:second"; do
        local secs="${unit%%:*}" name="${unit##*:}"
        count=$(( total / secs ))
        if [ "$count" -gt 0 ]; then
            [ "$count" -gt 1 ] && name="${name}s"
            parts="${parts}${parts:+ }${count} ${name}"
            total=$(( total - count * secs ))
        fi
    done

    echo "${parts:-0 seconds}"
}

# fw_config_int KEY DEFAULT [EXPLICIT_VALUE]
# Same as fw_config but validates the result is a non-negative integer.
# Falls back to DEFAULT on invalid input.
fw_config_int() {
    local key="$1"
    # Same unguarded-$2 hazard as fw_config (T-3013 / OBS-255).
    local default
    if [ $# -ge 2 ]; then
        default="$2"
    else
        default="$(_fw_registry_default "$key")"
    fi
    local val
    val=$(fw_config "$@")
    if ! [[ "$val" =~ ^[0-9]+$ ]]; then
        echo "WARNING: FW_$key must be a non-negative integer, got '$val' — using default $default" >&2
        echo "$default"
        return
    fi
    echo "$val"
}

# fw_hook_crash_trap — Install EXIT trap for PreToolUse hooks (T-821)
# Distinguishes "hook crashed" (exit 1) from "hook blocked" (exit 2).
# Uses EXIT (not ERR) so it only fires when the script actually exits,
# not on every intermediate command failure.
# With "block" as second argument the crash itself exits 2 (T-5930): Claude Code
# lets the tool call run on any other non-zero status, so a gate that must fail
# closed cannot leave with the status of the error that stopped it.
fw_hook_crash_trap() {
    local hook_name="${1:-unknown}"
    local on_crash="${2:-}"
    local crash_log="${PROJECT_ROOT:-.}/.context/working/.hook-crashes.log"
    # shellcheck disable=SC2154 # _exit is assigned by $? inside the trap
    trap '
        _exit=$?
        # T-4227: a usage refusal (fw_hook_usage_exit) is not a crash.
        if [ $_exit -ne 0 ] && [ $_exit -ne 2 ] && [ "${_FW_HOOK_USAGE_EXIT:-0}" != 1 ]; then
            echo "" >&2
            echo "╔══════════════════════════════════════════════════╗" >&2
            echo "║  HOOK CRASHED: '"$hook_name"' (exit $_exit)            ║" >&2
            echo "║  This is a hook malfunction, NOT a policy block ║" >&2
            echo "║  Action: Report to human, run fw doctor         ║" >&2
            echo "╚══════════════════════════════════════════════════╝" >&2
            echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] CRASH: '"$hook_name"' exit=$_exit" >> "'"$crash_log"'" 2>/dev/null
            if [ "'"$on_crash"'" = block ]; then
                echo "  The command was BLOCKED: this check could not finish (fails closed)." >&2
                exit 2
            fi
        fi
    ' EXIT
}

# fw_hook_usage_exit CODE MESSAGE — exit from a hook's own usage/argument path (T-4227).
# Prints MESSAGE to stderr and exits CODE, marked so fw_hook_crash_trap neither
# announces HOOK CRASHED nor appends to .hook-crashes.log: a usage error is the
# script refusing bad input on purpose, not a malfunction.
fw_hook_usage_exit() {
    local code="${1:-1}"
    shift 2>/dev/null || true
    [ $# -gt 0 ] && echo "$*" >&2
    _FW_HOOK_USAGE_EXIT=1
    exit "$code"
}

# fw_config_list — List all FW_* overrides (for fw doctor / Watchtower)
# Output: KEY=VALUE lines for each FW_* env var that is set
fw_config_list() {
    env | grep "^FW_" | sort
}

# fw_config_canonical_key KEY — the FW_CONFIG_REGISTRY key KEY names, matched
# case-insensitively (an FW_ prefix is ignored too). Empty when KEY is not
# registered. T-3924: fw_config reads .framework.yaml by the exact uppercase
# key, so `fw config set inception_commit_limit 15` wrote a key nothing read.
fw_config_canonical_key() {
    local want="${1:-}" entry name
    want="${want^^}"
    want="${want#FW_}"
    [ -n "$want" ] || return 0
    for entry in "${FW_CONFIG_REGISTRY[@]}"; do
        name="${entry%%|*}"
        if [ "$name" = "$want" ]; then
            printf '%s' "$name"
            return 0
        fi
    done
    return 0
}

# fw_config_case_mismatches [FILE] — print FILE_KEY|REGISTRY_KEY for every
# top-level .framework.yaml key that names a registry key in the wrong case.
# Such a key is dead: fw_config never reads it (T-3924). Used by fw doctor.
fw_config_case_mismatches() {
    local file="${1:-${PROJECT_ROOT:-.}/.framework.yaml}" key canon
    [ -f "$file" ] || return 0
    while IFS= read -r key; do
        key="${key%%:*}"
        canon="$(fw_config_canonical_key "$key")"
        if [ -n "$canon" ] && [ "$canon" != "$key" ]; then
            printf '%s|%s\n' "$key" "$canon"
        fi
    done < <(grep -oE '^[A-Za-z_][A-Za-z0-9_]*:' "$file" || true)
}

# fw_consumer_yamls — Emit .framework.yaml paths for all consumer projects
# Uses FW_CONSUMER_SCAN_DIRS (colon-separated, default: /opt)
# Origin: T-1195/G-044 — replaces hardcoded /opt/* globs
fw_consumer_yamls() {
    local scan_dirs
    scan_dirs=$(fw_config "CONSUMER_SCAN_DIRS" "/opt")
    local IFS=':'
    for dir in $scan_dirs; do
        [ -d "$dir" ] || continue
        for fw_yaml in "$dir"/*/.framework.yaml; do
            [ -f "$fw_yaml" ] && echo "$fw_yaml"
        done
    done
}

# Known settings registry — used by fw doctor and Watchtower /config
# Format: KEY|DEFAULT|DESCRIPTION
FW_CONFIG_REGISTRY=(
    "CONTEXT_WINDOW|800000|Context window size for budget enforcement (tokens)"
    "PORT|3000|Watchtower web UI listen port"
    "ESTATE||Estate this project belongs to (T-3773): review backends in the project's committed, non-vendored .context/estate/review-backends.yaml carry estate: <id> and are refused at use (fw review credential, isolated-run, review dispatch) unless this matches. Empty = no estate: only the shipped generic backends. An id: lowercase letters, digits, dashes."
    "UX_SHOT_WIDTHS|1024,1440,1920|Comma-separated viewport widths for fw ux shots (agents/ux-review/ux_shots.py). T-4202: a render-surface state is screenshotted at every width here; at least 3 entries, each 320-7680, no duplicates, validated at capture. Read by the check-visual-verification gate's width minimum. T-4212."
    "UX_SHOT_FULL_WIDTH|1440|Width shot at full page height by fw ux shots (T-5725). One width per capture; when it is not in UX_SHOT_WIDTHS the nearest configured width is used. Integer 320-7680."
    "UX_SHOT_BAND_SEGMENTS|2|Viewport-height bands (1000 px each) fw ux shots captures at every width except UX_SHOT_FULL_WIDTH (T-5725). A page taller than that is cut short and the cut is named in the output and the capture manifest; a steps file ending in a crop step captures its whole band at every width. Integer 1-20."
    "SCREENSHOT_FORMAT|webp-lossless|Format new screenshots are stored in by lib/screenshots.py save() and fw screenshots compact (T-5726): webp-lossless (default; pixels kept exactly), webp, jpeg (both lossy, use SCREENSHOT_QUALITY) or png. Run fw screenshots check-quality before choosing a lossy format. Review evidence under .context/reviews/ is never re-encoded."
    "SCREENSHOT_QUALITY|95|Quality 1-100 for the lossy SCREENSHOT_FORMAT values webp and jpeg (T-5726); ignored by webp-lossless and png. Default 95: q90 lost OCR digits on a game font in T-5723, q97 matched."
    "EVIDENCE_FILE_CAP_MB|8|Per-file cap in MB for a NEW file under .context/reviews/ (T-5663): pre-commit and fw audit refuse a new file above it, and any image that is not a store blob (.context/reviews/evidence/blobs/<sha256>.webp, lib/evidence_store.py). Files in the gate baseline commit are grandfathered. Positive number; anything else means the default. T-5663."
    "EVIDENCE_WEEKLY_BUDGET_MB|100|Weekly review-evidence budget in MB (T-5663): fw audit reports MB added under .context/reviews/evidence/ per ISO week and WARNs for a week whose additions after the gate baseline exceed it. Positive number; anything else means the default. T-5663."
    "RELEASE_ARTIFACT_PATHS||Directories (ending in /, at least two levels deep, outside source and framework-state trees) that this project's release commit generates. A release commit touching only these does not make a reviewer verdict stale. Read only from .framework.yaml as committed; refused entries are ignored and WARNed by fw audit (T-5079, 832)"
    "REVIEW_RECORD_FILES||Files under .context/reviews/ that this project's own tooling only appends to, space- or comma-separated. A commit that only adds whole lines to them (beside rows in the framework's review ledgers and new evidence reports) is a review record, so its author does not become a producer of the task; an edited, deleted or undeclared file is still work. Read only from .framework.yaml as committed at HEAD, for the whole history; refused entries are ignored and WARNed by fw audit (T-5972)"
    "ABSENT_COMPONENTS||Optional components this project leaves out on purpose, space- or comma-separated: termlink node bats shellcheck pi ollama litellm playwright. fw doctor reports each as OK (absent by choice) instead of WARN; a workflow that needs one still WARNs, and an unknown name WARNs (T-4355, GitHub #98)"
    "HOST|127.0.0.1|Watchtower bind address (env FW_HOST, read by web/config.py). Default 127.0.0.1: this machine only, because Watchtower has no login and can record Human decisions (T-4239). 0.0.0.0 or :: opens it to every interface (fw config set HOST 0.0.0.0); another specific address makes the shell side probe and advertise it (T-4041, GitHub #88)"
    "WATCHTOWER_OPEN_FIREWALL|0|1 = Watchtower start may add a UFW allow rule for its port when UFW is active and the bind is not loopback. 0 (default) never changes the firewall; it prints the exact ufw command instead. A loopback bind never touches UFW (T-4297)"
    "WATCHTOWER_ENSURE|1|1 = keep this project's Watchtower alive: session start and the cron keep-alive (bin/watchtower.sh ensure) start it when it is down and record the outage. 0 disables the keep-alive for this project. A Watchtower managed by a systemd .service unit is always left to systemd (T-4706, T-4711)"
    "TERMINAL_ENABLED|0|1 = Watchtower serves its web terminal (/terminal, its socket and /api/sessions). 0 (default): the terminal is off: /terminal shows a notice saying so, /api/sessions answers 403, the socket is refused and the menu entry is hidden; fw doctor WARNs while it is 1, because Watchtower has no access control of its own yet (T-5637, T-5635)"
    "WATCHTOWER_WARM_BEFORE_SERVE|0|1 = Watchtower finishes its startup cache warm-up (T-4363) before it serves, so the first request is warm; for a watchdog that can only probe a page. 0 (default) serves at once and warms in the background; probe /health instead, which never waits for the corpus and reports the warm-up state. The cold build can take tens of seconds, so raise WATCHTOWER_START_TIMEOUT with it (T-4854)"
    "WATCHTOWER_START_TIMEOUT|60|Seconds watchtower start waits for the launched server to answer /api/_identity as this project's Watchtower. On expiry the start stops that server, clears the pid/port/url triple and exits 1, so no server runs without a url file (T-4460)"
    "PORT_SCAN_BASE|3000|First port tried when a project has no PORT set: fw serve scans 100 ports up from here, skips any held by another service, and records the chosen port as PORT in .framework.yaml (T-3662)"
    "CAPTURE_QUERY_TEXT|0|Keep the rendered prompt of a user query (fw ask) on disk in the dispatch blob. Default 0: the dispatch row keeps only prompt_sha256 and prompt_chars, so the typed query is not stored (arc-001 F-9, T-4061). Set 1 to opt in for debugging."
    "RAIL_IDENTITY_FILE||Project-owned termlink signing identity for outbound rail posts (T-2904). Empty = sign as host key, which is indistinguishable from co-resident agents. Created on first use."
    "RAIL_PROJECT_LABEL||Canonical from_project label attached to outbound rail posts (T-2905). Empty = the verbatim project directory name (T-4327); a set label is normalised. Emitted, never typed at a call site."
    "DISPATCH_LIMIT|0|Built-in harness sub-agent (Agent tool) dispatches allowed before the TermLink gate blocks. Default 0 (operator ruling 2026-10-06, T-3910): sub-agents run as TermLink workers, never through a vendor harness's dispatcher"
    "BUDGET_RECHECK_INTERVAL|5|Re-read transcript every N tool calls"
    "BUDGET_STATUS_MAX_AGE|90|Max seconds before cached budget status is stale"
    "TOKEN_CHECK_INTERVAL|5|Check token usage every N tool calls"
    "HANDOVER_COOLDOWN|600|Seconds between auto-handover triggers"
    "STALE_TASK_DAYS|7|Days before a task is flagged stale"
    "MAX_RESTARTS|5|Max auto-restarts within RESTART_WINDOW seconds. T-3243 made this a RATE limit: it was a lifetime count that killed a healthy loop after 4 hours-apart restarts, and claude-fw hardcoded 5 rather than reading this key at all."
    "RESTART_WINDOW|3600|Sliding window (seconds) over which MAX_RESTARTS is counted. Restarts older than this stop counting, so an hours-apart continuous run never accumulates while a spin still trips the cap (T-3243)."
    "CFW_KEEP_AUTH_ENV|0|1 keeps a login selector (CLAUDE_CODE_OAUTH_TOKEN, ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN) that claude-fw inherited at start even after a newer /login; default 0 drops it at the next relaunch (plain and TermLink mode) and prints one line naming the variable. Only presence and the credentials file mtime are read, never a value. T-5472."
    "SAFE_MODE|0|Bypass task gate (escape hatch)"
    "CLOSE_HINT_PUSH|1|0 = close hint prints no push clause (push deploys prod at some consumers; T-4738)"
    "CALL_WARN|40|Tool-call count threshold for warn level (fallback)"
    "CALL_URGENT|60|Tool-call count threshold for urgent level (fallback)"
    "CALL_CRITICAL|80|Tool-call count threshold for critical level (fallback)"
    "BASH_TIMEOUT|300000|Default Bash tool timeout in milliseconds"
    "KEYLOCK_TIMEOUT|300|Per-key lock stale cleanup timeout in seconds"
    "TERMLINK_DISPATCH_RETENTION_DAYS|7|Days a finished, collected dispatch worker dir is kept before fw termlink dispatch prunes it in the background, at most hourly (T-5120, 010 T-3777). 0 turns the automatic prune off; 0-365, an invalid value means 7. Running, unfinalised and uncollected workers are never pruned."
    "TERMLINK_DISPATCH_UNCOLLECTED_DAYS|30|Days a finished dispatch worker dir whose result was never collected (fw termlink result) is kept before the prune removes it (T-5120, operator 2026-11-13). 0 = never remove an uncollected result; 0-3650, never sooner than TERMLINK_DISPATCH_RETENTION_DAYS; an invalid value means 30."
    "TERMLINK_WORKER_TIMEOUT|3600|TermLink worker kill-watchdog in seconds (T-5068: 3600 fits 97.5% of measured runs; raise per dispatch with --timeout)"
    "PREPUSH_RANGE_TEST_BUDGET|120|Seconds the pre-push audit may spend running the unit test files the pushed range touches: files it changed, and files naming a changed file's basename, capped at 40 (T-5342, G-138). It adds to the structure audit time that handover push timeouts are derived from (lib/prepush-lock-wait.sh: 1.5x the measured time), so keep it well under half that measured time. A red not in the ratchet baseline FAILs the push; a pass clears that file's stale nightly-report reds for this push; files not run within the budget WARN by name. 0 = off"
    "UNIT_SUITE_FLAKE_RETRY_MAX|5|Files with a NEW unit-suite red (not in the ratchet baseline) re-run once per nightly run; a pass on the retry grades WARN suspected flaky at pre-push instead of FAIL, logged to flakes.jsonl. More NEW-red files than this = none retried. 0 = never retry (T-4875)"
    "TERMLINK_SIDECAR_SOCKET||Path to the TermLink sidecar's send socket (<agent>.send.sock) for the adapter/2 hooks when TERMLINK_SIDECAR_SOCKET is not in the hook's environment (T-5054). Empty = environment only"
    "SIDECAR_KEEP_RUNNING|off|on = TermLink's sidecar supervisor (sidecar-supervise.sh may-run, the termlink-sidecar@ unit's ExecCondition) may keep this project's TermLink sidecar running; absent/off = it will not start. Read by TermLink, not by AEF code. Set for the T-5054 meter-only trial sidecar (aef-meter)"
    "TERMLINK_ADAPTER2|0|1 = this agent's Claude Code hooks send TermLink adapter/2 reports to the sidecar socket named by TERMLINK_SIDECAR_SOCKET (T-5054, 010 P-44). 0 (default) sends nothing. Never set it on an agent whose settings already run TermLink's own termlink-sidecar hook entries; switching an agent over is an operator act (TermLink 04 17.9)"
    "SIDECAR_W1_PROMPT_ORIGIN|0|1 = in a project that runs TermLink's own W1 sidecar hooks (adapter/2 off by its w1-guard), the prompt hook sends exactly one adapter/2 prompt_submit (250 ms) so the main claim carries the receiver-checked origin; a failure claims origin unknown (T-5351, 010-termlink T-3694). 0 (default) = claim as before"
    "TERMLINK_MAX_WORKERS|5|Concurrent fw termlink dispatch workers per project (T-3910). Raise situationally, on the operator's say-so: FW_TERMLINK_MAX_WORKERS=N for one run, fw config set TERMLINK_MAX_WORKERS N to keep it"
    "MESSAGING_TOOLKIT|0|Install/update the cross-host messaging toolkit (9 slash commands + 12 scripts, TermLink) on fw upgrade. Opt-in; derived once from existing files (T-4042). 1=install, 0=skip"
    "HANDOVER_DEDUP_COOLDOWN|300|Seconds between duplicate handover detection"
    "INCEPTION_COMMIT_LIMIT|2|Max exploration commits before inception decision gate"
    "CONSUMER_SCAN_DIRS|/opt|Colon-separated directories to scan for consumer projects"
    "DISPATCH_MODEL_DEFAULT||Default LLM model for fw termlink dispatch when --model omitted (e.g. sonnet, haiku, opus). T-1643/W3."
    "ARC_COMPLETION_THRESHOLD|0.80|Ratio of completed children at which fw audit warns an in-progress arc (G-062 mechanism #2). T-1656."
    "NTFY_URL||ntfy server base URL for push notifications. Empty = let the dispatcher use its own default. Each install points at its own ntfy instance via 'fw config set NTFY_URL <url>' — portable, no host-local fallback (T-2439)."
    # T-2842: all three were read by shipped code with documented defaults and
    # described in CLAUDE.md, but had no registry entry — so `fw config set`
    # could not persist them to .framework.yaml and /config never showed them.
    # They were env-var-only, which contradicts the documented 4-tier resolution
    # (flag > env > .framework.yaml > default): the third tier did not exist.
    # Defaults below are read from the CALL SITES, not from CLAUDE.md.
    "BRANCH_BEHIND_WARN|50|Commits-behind-origin/master threshold for the branch-hygiene WARN and the handover merge-back nudge (agents/handover/handover.sh). T-100143/T-100144."
    "STALE_ARC_DAYS|30|Days without a constituent-task commit before fw audit WARNs an in-progress arc as stale (agents/audit/audit.sh). T-1855."
    "ARC_FOCUS_STALE_DAYS|14|Days after which the handover and fw doctor WARN that .context/working/arc-focus.yaml is stale: focused_at older than this (AGE), or under 10% of the tasks committed in this many days belong to the focused arc (DRIFT). Advisory only (lib/arc_focus_health.py). T-4774."
    "BRANCH_AHEAD_WARN|20|Commits-ahead-of-origin threshold for the branch-hygiene ahead-unpushed WARN (lib/branch-hygiene.sh). Measures the OPPOSITE direction to BRANCH_BEHIND_WARN: work committed locally and never pushed. Fires on the dev branch only, reports the age of the oldest unpushed commit, WARN-only. Origin: 32 commits stranded 3 days behind a refusing pre-push gate while every handover reported success (OBS-394/395). T-3360."
    "BRANCH_STALE_DAYS|30|Days without a commit ON a branch before its behind-count is allowed to raise a branch-hygiene staleness finding (lib/branch-hygiene.sh). Gates BRANCH_BEHIND_WARN: master moves ~41 commits/day here, so the commit threshold alone trips in ~1.2 days and fires on every healthy branch. Same unit and default as STALE_ARC_DAYS. T-3094 (T-3093 slice 1)."
    # Release-train branch model (T-3185 keystone). Two branches, two jobs:
    # DEV_BRANCH authors, RELEASE_BRANCH only ever fast-forwards from it at a
    # release. They are separate keys on purpose — collapsing them into one
    # would make "which branch is the install surface" unanswerable, which is
    # the question the release train exists to answer.
    "DEV_BRANCH|bleeding-edge|The sanctioned development branch — what the persistent session commits to, what branch-hygiene measures 'landed' against, and the only writer of RELEASE_BRANCH (lib/branch-hygiene.sh). T-3185/T-3187/T-3188."
    "RELEASE_BRANCH|master|The consumer install surface — the branch fw release tag-and-release fast-forwards before cutting the tag. Nothing authors it directly (lib/release.sh, agents/git/lib/master-guard.sh). T-3185/T-3190."
    "RELEASE_TAG_PATTERN|v[0-9]*|Glob for release tags read by fw release status (lib/release.sh). If it matches nothing, prefixed semver such as designer-vX.Y.Z is tried, and failing that status reports no matching tag and UNKNOWN commits, never 0. T-3585."
    "RETIRE_WHEN_ADVISORY|1|Enable the audit retire_when advisory rail for free drivers; 0 silences the section entirely (agents/audit/audit.sh). T-2169."
    # T-3445 (mechanism for D-626). The conjunction is the signal, not either
    # half: zero reviewer-closeable criteria is unremarkable in a small corpus,
    # and a large operator-only backlog is unremarkable while some of it is
    # being delegated. Both at once means the delegation the operator granted
    # reaches nothing — which is the state 832 measured (0 of 342) and asked us
    # to make visible.
    "SIDECAR_CONSULT_WARN_HOURS|4|Hours an inbound peer consult may sit unread on the sidecar inbox before fw audit and fw doctor WARN (agents/audit/audit.sh, bin/fw doctor, lib/sidecar-audit.sh:fw_sidecar_inbox_stale_facts). Deliberately far below the sibling dm:* rail's 24: a dm: rail carries incidental posts, a consult is a PEER BLOCKED ON AN ANSWER. Origin T-3544/OBS-567 — 832-Workflow-designer waited six days and 010-termlink found 49 of ours unread on their own inbox. Raise it if the WARN nags; do not raise it to silence a real backlog."
    "WITHDRAWALS_WARN_PER_DAY|5|Withdrawals (T3w) one submitter may make in one UTC day in the local dispatch-records store before fw audit WARNs; T3w raises no operator notice, so a cleanup loop or batch withdraw is otherwise visible only in record history (T-5329, R-043) (lib/dispatch_records.py:withdrawal_counts)."
    "SIDECAR_HELD_WARN_HOURS|24|Hours peer mail may sit in the receiver store, never shown to any session, before fw audit and fw doctor WARN (lib/sidecar-audit.sh:fw_sidecar_held_unsurfaced_facts, lib/sidecar/inject.py:held_unsurfaced). T-4207: with injection off (receiver --no-inject) the prompt hook is the only delivery path, and 050-email-archive held 58 messages for 51 h with no WARN. Raise it only if a deliberately parked inbox nags."
    "SIDECAR_RAIL_IDENTITY|0|1 = every termlink call lib/sidecar makes signs with RAIL_IDENTITY_FILE (the same key fw rail post uses) instead of the host-shared key, unless TERMLINK_IDENTITY_FILE/TERMLINK_AGENT_ID/TERMLINK_IDENTITY_DIR is already set (lib/sidecar/identity.py, T-4311). Off by default: it changes which dm:* rails address this project, so turning it on is a coordination event with peers."
    "SIDECAR_DM_ADDRESS_KEYS||Comma list of older TermLink agent fingerprints peers still DM this project on (dm:<key>:*). fw sidecar alerts lists unanswered DM mail on those rails as well as on our own key; mail tagged to_project with this project is found on any dm rail regardless (lib/sidecar/dm.py:unacted, T-4880). Origin: 055 reported on dm:3bba…:d1993c…, keyed by an AEF agent key no longer in use, and it surfaced 8 days late by forward. Set with fw config set SIDECAR_DM_ADDRESS_KEYS <keys> or the env FW_SIDECAR_DM_ADDRESS_KEYS (the bare name is ignored). Never list the host-shared key: its rails carry every project's mail; fw doctor and fw sidecar alerts WARN if you do (T-4892)."
    "SIDECAR_HOST_DM_TRANSITION|1|While SIDECAR_RAIL_IDENTITY moves the sidecar off the host key, keep reading the dm:* rails addressed to the old host fingerprint so DMs sent before the switch are not lost (lib/sidecar/dm.py:legacy_host_fingerprint, T-4311). Set 0 once peers address the project key: host rails are shared by every co-resident project (T-4252)."
    "SIDECAR_INBOX_ALIASES||Comma or space list of other names this project answers to on its own hub (e.g. termlink for 010-termlink). Every inbox reader also reads inbox:<hub>/<alias>, so mail peers sent to a nickname is not left unread. Read-only: senders are not redirected (lib/sidecar/inbox.py:alias_topics, T-5148)."
    "VIEWABLE_DIRS||Comma or space list of extra project folders (e.g. scripts) whose files Watchtower links and serves at /file/<path>, added to the built-in list. Extensions stay limited to the built-in viewable list; .git, .context/secrets, absolute paths and .. are ignored. Read at Watchtower start (web/shared.py:_declared_viewable_dirs, T-5172)."
    "ISSUES_DECISIONS_STANDING_PERMISSION|0|1 = fw issues comment posts a decision stage (accepted / needs-info / duplicate / not-planned) without --approved-by-operator, and the ledger row records approved_by: standing-permission:operator-2026-10-19 (lib/issues.py:_standing_permission). Operator ruling 2026-10-19 (T-4347), superseding answer 1 of T-4039 for decision comments. 0 keeps the per-comment operator approval. Template stages, idempotence and the footer are unchanged either way."
    "ISSUES_PR_PROCESS_COMMENT|0|1 = fw issues sync posts ONE process comment (marker aef:pr-process: thanks, CONTRIBUTING.md Pull Request Process link, the 8 steps with you-are-here, linked issue and task on GitHub) on each pull request from outside, and edits that same comment when the step changes; each post/edit appends a row to .context/issues/pr-process.jsonl (lib/issues.py:_pr_process, T-5396). Operator 2026-11-24, T-5393: a, make it routine. 0 = sync only reports what it would post or edit."
    "SIDECAR_TICK|30|Seconds between ticks of the always-on sidecar watcher (lib/sidecar/watcher.py): each tick drains the agent's hub inbox topic(s) into the receiver, injects waiting peer messages (urgent at once, the rest only into a session whose own Stop hook reported it ready), escalates our own unconfirmed sends past their deadline, runs the loopback self-probe and writes .context/sidecar/liveness.yaml. Not live = no tick for 2 ticks. Values < 1 fall back to 30. T-3684/T-3685 (T-3397 design of record; operator 2026-10-02: 30 s)."
    "DELEGATION_SURFACE_WARN|50|Operator-only open-Human-criteria count above which fw audit and fw doctor WARN, but only while reviewer-closeable is 0 (agents/audit/audit.sh, lib/delegation.py:surface_verdict). T-3445 / D-626."
    "GITIGNORE_REGISTER_ADVISORY|1|Enable the audit WARN for .gitignore comment blocks that defer work without naming a T-/G-/OBS-/L- entry; 0 silences it (agents/audit/audit.sh, lib/gitignore-register.sh). T-2994."
    # T-3024 (T-3022 slice E'). Handovers are 68% of indexed corpus volume and 79%
    # of its growth, ~97% redundant between consecutive files, with zero executable
    # readers (T-3022 spikes 7/9/10) — but semantic retrieval is their ONLY consumer,
    # so excluding them is a judgment about what the corpus is for, not a cleanup.
    # Ships at 1 (current behaviour); flipping it is the operator's call. Nothing is
    # deleted in either state — git retains every handover regardless.
    "INDEX_HANDOVERS|1|Include .context/handovers/ in the semantic index (web/search_utils.py:collect_files). 0 excludes them: ~90MB / 1,710 files leave fw ask, fw recall, /search and the RAG path. Reversible; deletes nothing. T-3024."
    "INDEX_EXTRA_DIRS||Extra project-relative directories (colon- or comma-separated) treated as authored content, added to lib/authored_scope.py AUTHORED_DIRS for all three retrieval paths: the semantic index (web/search_utils.py:collect_files), keyword fw search, and the vector-index freshness check (lib/vector_index_health.py). Empty = built-in set only. Absolute paths, .., .git and docs/generated are ignored. T-5374."
    "INDEX_EXCLUDE_DIRS||Project-relative directories (colon- or comma-separated) kept out of the semantic index, keyword fw search and the vector-index freshness check, on top of the built-in exclusions (lib/authored_scope.py NON_PROJECT_DIRS: .agentic-framework, docs/generated, .context/{scratch,working,dispatch,audits,visual,runme,reviews}, vendor, tests/fixtures, node_modules). By default every git-tracked document is indexed. Empty = built-in exclusions only; absolute paths and .. are ignored. T-5376."
    # T-3013 (T-3005 slice 4). The vector index had no doctor coverage at all
    # before this — which is why T-3004 sat for five months. 7 days is chosen
    # against the corpus's own churn: tasks, handovers and episodics change
    # daily, so a week-old index is already answering from a different project
    # than the one you are working in.
    "INDEX_STALE_DAYS|7|Days before fw doctor WARNs that the vector index is stale, measured from the corpus manifest's build time (web/embeddings.py:index_freshness). T-3013."
    "RECALL_USAGE_DAYS|7|Window fw doctor looks back over for semantic-recall queries. Zero rows in the window WARNs — the G-064 zero-consumer signal, distinct from the index being stale (web/recall_telemetry.py:usage_summary). T-3019."
    # T-3783: the vector-index health check (lib/vector_index_health.py) FAILs in
    # doctor/audit/handover when these are exceeded — the reindex runs hourly, so
    # 24h is a full day of missed runs, not jitter.
    "FOCUS_BRIEFING|0|1 = fw context focus (and fw work-on) also asks the local model for a task briefing (lib/ask.py, 15 s limit) after setting focus. Off by default: measured 2026-11-19 it timed out every time and cost ~15 s per focus. T-5245."
    "INDEX_MAX_AGE_HOURS|24|Hours since the vector index manifest was written before the vector-index health check FAILs (fw doctor, fw audit corpus-health, handover, operator push). The reindex cron runs hourly. T-3783."
    "INDEX_REINDEX_INTERVAL_HOURS|1|Hours between runs of the index-reindex-hourly cron job (1-24). 1 writes hour field '*', N writes '*/N'; read by fw cron generate (lib/cron_schedule.py). Raise for large, slowly changing indexes; keep it under INDEX_MAX_AGE_HOURS. The job's minute is derived per project unless the registry pins it. T-4351."
    "EMBED_WORKERS|1|Concurrent embed requests the vector reindex sends to the bulk embedding host (web/embeddings.py:_embed_batches; order preserved). Match it to the server's OLLAMA_NUM_PARALLEL; 1 is serial. Measured 70 to 107 chunks/s at 3 on a 3-slot Ollama. Malformed or <1 means 1. T-4475."
    "SEMANTIC_RECALL|1|1 = this host runs semantic recall (vector index, sqlite-vec, an embed host) and the vector-index health check FAILs when any of it is missing. 0 = deliberately absent on this host: the check reports one SKIP 'not configured on this host', fw index reindex does nothing, fw upgrade skips the prerequisite probe. Never inferred from a missing Ollama. T-3862."
    "INDEX_MAX_LAG|50|Task ids or learning ids on disk that the vector index has never seen before the vector-index health check FAILs. T-3783."
    "RECALL_FAIL_PCT_WARN|10|Percent of recall queries in 7 days that could not run (embed path failed mid-query) above which the vector-index health check WARNs. T-3783."
    # T-3028 (T-3025 GO, option 3). State dumps are 97.3% of a handover and the
    # three of them are byte-identical between consecutive sessions. Digesting
    # them to count + regenerating command + top-N is what stops handovers being
    # 68% of the semantic corpus. Set to 0 to restore the full dumps — subtraction
    # first, and reversible by construction, is the whole point of the ordering.
    "HANDOVER_DIGEST|1|Digest the three handover state dumps (Observation Inbox, Work in Progress, Awaiting Your Action) to count + regenerating command + top-N. 0 emits the full dumps as before. Narrative sections are unaffected either way. T-3028."
    "HANDOVER_DIGEST_TOP_N|5|How many entries each digested handover section retains in full before referring the reader to the regenerating command. T-3028."
    # T-5051: on some consumers (050) a push to the remote deploys production, so
    # the handover push must be switchable off per project, on every --commit path.
    "HANDOVER_PUSH|1|0 = handover commits locally and never pushes; for projects where a push deploys (050, T-5051)."
    # T-3541: legacy path-form slot 3 of the five-part address (migration option B).
    "AEF_PATH_FORM_UNTIL|2027-02-09|Last day (YYYY-MM-DD, inclusive) a legacy path-form project= in an AEF address is still accepted, with a WARN that fw audit reports; after it the address is refused. Slot 3 carries the project id. T-3541."
    # T-5009: the isolated test host controller (fw testhost, lib/testhost.py).
    "TESTHOST_BACKEND|stub|Hypervisor backend for fw testhost: stub (a temp dir and a child process, for tests) or proxmox (phase 4, refuses until the operator chooses the node). T-5009."
    "TESTHOST_TIMEOUT|1800|Wall-clock seconds a fw testhost run may take before the controller stops the VM and records state timeout. T-5009."
    "TESTHOST_SERIAL_CAP_BYTES|5242880|Bytes of sanitised serial-console log fw testhost keeps per run; past the cap a visible truncation line is written and the rest is drained and dropped. T-5009."
    "TESTHOST_PVE_URL||Proxmox API base URL for the proxmox backend, e.g. https://<node>:8006; must be a name or address the node's certificate lists (T-5099)"
    "TESTHOST_PVE_NODE||Proxmox node name used in API paths (/nodes/<node>/...) (T-5099)"
    "TESTHOST_PVE_POOL||Proxmox resource pool the test VMs live in; the token's VM rights are on this pool only (T-5099)"
    "TESTHOST_PVE_TEMPLATE||VMID of the test template VM (not in the pool; the token may only clone it) (T-5099)"
    "TESTHOST_PVE_ISO_STORAGE||Proxmox directory storage the run's input ISO is uploaded to (T-5099)"
    "TESTHOST_PVE_DISK_STORAGE||Proxmox storage for linked-clone disks (must hold the template's disk) (T-5099)"
    "TESTHOST_PVE_CA||Path to the Proxmox CA certificate used to verify the API's TLS (T-5099)"
    "TESTHOST_PVE_TOKEN_FILE||Path to the 0600 file holding the pool-limited API token line user@realm!id=secret; empty = .context/secrets/testhost-pve-token (T-5099)"
    "TESTHOST_PVE_VMID_RANGE||LOW-HIGH VMID block the controller may clone into, at most 100 ids, e.g. 9501-9509; any other id is refused (T-5099)"
    # T-3080. ONE window for BOTH Tier 0 approval legs. Before this the CLI leg
    # (check-tier0.sh, `fw tier0 approve` grant) carried a bare 300 literal and
    # the Watchtower leg defaulted to 3600 via TIER0_WATCHTOWER_TTL — so the path
    # that takes one click pre-authorised a destructive command for 12x as long
    # as the path that takes a typed command. A misclick is the easier mistake to
    # make, so it must carry the SHORTER window; unified at the tight leg, 300.
    # This is the GRANT clock, not the request-staleness clock (how long a pending
    # card stays offerable: web/blueprints/approvals.py EXPIRY_SECONDS, T-3079).
    "TIER0_APPROVAL_TTL|300|Seconds a granted Tier 0 approval admits the command, for BOTH the 'fw tier0 approve' and Watchtower legs (agents/context/check-tier0.sh). Legacy TIER0_WATCHTOWER_TTL still wins when explicitly set. NOT the pending-request staleness window. T-3080."
    "APPROVAL_PENDING_WARN_HOURS|24|Hours a pending Tier 0 approval card (.context/approvals/pending-*.yaml) may sit unanswered before fw doctor and fw audit WARN (lib/approval_queue_age.py). The request-staleness alarm, not the grant clock (TIER0_APPROVAL_TTL). Origin T-3079: three cards sat unseen for up to 3.5 months because only pull surfaces read them."
    "UPSTREAM_LEFTOVER_WARN_DAYS|14|Days a <file>.upstream template copy (written by fw upgrade beside a consumer-customised template, lib/upgrade_template_sync.py) may sit in a project before fw doctor WARNs (lib/doctor-upstream-leftovers.sh); younger copies are INFO, none prints nothing. Advisory, never FAIL; binds consumers (the framework repo has none). Origin T-5623: 150-skills-manager's be.94/be.97 copies sat unmerged until committed by accident."
    "SCRATCH_WARN_GB|10|Size of .context/scratch (git-ignored scratch clones and work dirs) in GB above which fw doctor WARNs and names the largest subdirs (lib/scratch-size.sh). Release lanes are pruned after each release (lib/release.sh:release_scratch_prune); this catches the rest. Origin T-4703: 28 GB of old release clones sat there unmeasured."
    "TMP_USE_WARN_PCT|85|Use percent of the filesystem holding \$TMPDIR above which fw doctor and the structure audit WARN (never FAIL) and name its largest top-level entries (lib/tmp-hygiene.sh). Origin T-4846: /tmp, a 32 GB RAM tmpfs shared by every project on the host, filled to 0 MB and writes failed quietly."
    # T-3127. AUDIT_TIMEOUT (section-scoped default 600, full-run default 3000
    # via FW_AUDIT_FULL_TIMEOUT, T-3070) is a pinned constant; the corpus a
    # full 'fw audit' scans grows with every task/learning/episodic/fabric
    # card. This fraction is the headroom threshold 'fw doctor' compares the
    # last recorded full-run duration (.context/audits/full-audit-timing.yaml,
    # written by agents/audit/audit.sh) against — WARN when
    # last_run.total_seconds / last_run.ceiling_seconds >= this value. 0.70
    # chosen so the WARN fires with real runway left to raise the ceiling or
    # investigate, rather than at the T-3070 measurement itself (0.58).
    "AUDIT_TIMEOUT_WARN_FRACTION|0.70|Fraction of AUDIT_TIMEOUT (or FW_AUDIT_FULL_TIMEOUT) at which fw doctor WARNs that the last recorded full-audit run is eating into its timeout headroom (agents/audit/audit.sh, bin/fw do_doctor). T-3127."
    # T-3451. The 'structure' section timing (.context/audits/full-audit-timing.yaml
    # section_runs: entry) backs two pre-push gate derivations
    # (fw_prepush_lock_wait_default, fw_handover_push_timeout_default,
    # lib/prepush-lock-wait.sh) but is only refreshed when a scoped or full
    # `fw audit` actually runs that section — on a host where pushes stop or
    # cron drifts, the number can go stale with nothing surfacing it. `fw
    # doctor` WARNs when the measurement backing those derivations is older
    # than this many days (fw_audit_timing_is_stale). 7 chosen so a week of
    # inactivity is noticed before it compounds into the kind of staleness
    # T-3451 found (2 days already meant a 21% understatement of true cost).
    "AUDIT_STRUCTURE_TIMING_STALE_DAYS|7|Days after which fw doctor WARNs that the 'structure' section timing backing fw_prepush_lock_wait_default / fw_handover_push_timeout_default (lib/prepush-lock-wait.sh) is stale. T-3451."
    # arc-020 S5 (D5 bound 2). Per-core normalized 1-min loadavg ceiling for
    # provisioning admission: under it allow, at/over it defer, at/over 2x it
    # deny — deny/defer always logged. Retrofits the load-62 incident. The
    # full mem/disk/cpu/net adaptive governor is slice S5b.
    "PROVISION_LOAD_MAX|0.8|Per-core normalized 1-minute loadavg threshold for the environmental governor's provisioning admission (lib/aef_governor.py). Under = allow, at/over = defer, at/over 2x = deny; bad values fall back to 0.8, logged. T-3311."
    "PUBLISH_TO_ANTHROPIC|deny|Publishing to Anthropic (claude.ai artifacts, Claude Docs, design sync: Artifact, ArtifactComments, ArtifactData, ArtifactCheck, DesignSync, mcp__claude-artifacts, mcp__claude_ai_Claude_Docs) is BLOCKED BY DEFAULT in every project (operator ruling 2026-11-24, T-5405): fw init/fw upgrade write permissions.deny rules and the egress gate classes the tools forbidden. allow = the operator switched the ban off (fw upgrade removes the rules); setting allow is refused under agent control. One use can also be approved with fw egress approve --override-publish-ban."
    "REVIEW_PAID_BACKENDS|allowed|Whether fw reviewer judge may offer an unfilled panel seat to a PAID backend (fw review propose). allowed (default): it proposes and waits for the operator's approval. never: an estate-only project; the judge plans no paid seats, files no proposals, and each unfilled seat says so plainly. T-4996 (ring20: dead OpenRouter proposals in a project whose operator never approves paid)."
    "REVIEWER_JUDGE_DISPATCH_TIMEOUT|120|Seconds fw reviewer judge waits for fw termlink dispatch to report 'Worker spawned' for one review seat before the seat counts as not dispatched (T-5121, 010 T-3777: a slow dispatch ended reviews with no seat dispatched). 30-3600; an invalid value means 120."
    "REVIEWER_JUDGE_MAX_CAPTURES|24|Most page screenshots fw reviewer judge takes for one judgement (T-5513). Every required page gets its first capture whatever this cap; it limits only the extra palette/mode variants a criterion that mentions palettes adds (one per palette, slate linen stone paper bone console, and light+dark when the criterion says dark). Variants over the cap are named in the brief and the dry-run as not captured. 1-200; an invalid value means 24."
    "REVIEWER_JUDGE_WEEKLY_SPEND_CEILING|10000|Weekly USD spend ceiling for independent reviewer judgments via fw reviewer judge (T-3580, IW-7 rung selection). Estimated USD, read from the committed cost ledger (.context/costs/reviews.jsonl, reviewer-judge rows). When the due rung would pass it, the run is registered one rung lower; the SIGNED REVIEW RUN records the decision (due, granted, spend, ledger commit), the ticked criterion annotation shows rung granted/due/reason, and fw audit WARNs on every step-down. Floor 100: a value below it (0, negative, NaN, non-numeric) means no step-down, never always. T-3580."
    # T-4490 (T-4466 GO, operator 2026-10-20). Project opt-out for green-degraded panel closes.
    "BOUNDARY_EXTRA_READ_PATHS||Colon-separated absolute paths the project-boundary gate (agents/context/check-project-boundary.sh) lets Bash commands READ, on top of its built-in allowlist (which already covers \$HOME/.local and \$HOME/.claude of the running account). Writes are not widened. Relative entries and / are ignored. T-4361, GitHub #104."
    # T-4832: designer field catalog (GET /api/field-catalog, web/blueprints/designer_api.py).
    "DESIGNER_FIELD_CATALOG||Path, relative to the project root, of the field catalog JSON the designer ref picker reads through GET /api/field-catalog (832 T-1312 contract: {version:1, attributes:[{ref,...}]}). Empty = no catalog: the endpoint answers 404 and the designer shows no picker. A path that resolves outside the project root (symlinks included) is refused. T-4832."
    "DESIGNER_SOURCE_ORIGIN||Read-only git origin (ssh or https URL) fw designer sync --from-tag and check-currency fetch the pinned Workflow Designer from (T-5896). Empty = the untracked .context/settings.yaml key designer_source_origin is read; with neither, sync --from-tag refuses and check-currency SKIPs. fw config set writes .framework.yaml, which is usually committed: for an internal address use .context/settings.yaml. fw designer install needs no origin."
    "DESIGNER_FIELD_CATALOG_MAX_BYTES|10485760|Largest field catalog file GET /api/field-catalog reads (bytes, default 10 MiB). A larger file is refused whole with 422, never truncated. A resource limit, not a contract cap: about 20k rows or 5 MB is the point to ask 832 for a server-search mode. T-4832."
    "REVIEW_SEAT_UNAVAILABLE_AFTER|3|Consecutive non-verdict outcomes (no verdict, harness error, timeout, format refusal after its T-5448 correction round) after which a worker kind is unavailable for rung-5 review seating; its seat goes to the next registry kind of a vendor not on the panel (three vendors stay mandatory, no rung downgrade). Computed from the signed dispatch and completion records; a vote of any outcome resets it. Integer >= 1, else the default (lib/review_seat_health.py). T-5449."
    "REVIEW_SEAT_RECOVERY_DAYS|7|Days after an unavailable review seat kind's last failure before it is seated again for one probe dispatch (T-5449). A change to its committed registry entry brings it back at once. Integer >= 1, else the default (lib/review_seat_health.py)."
    "REVIEW_ROUND_CAP|5|Review rounds (runs) on one Human criterion's CURRENT text digest that may end without a green before fw reviewer judge stops dispatching it: at the cap it dispatches nothing for that criterion, reports \"round cap reached (N rounds without green)\", and fw operator pending lists it with the verdict history (seats, outcomes, guidance per round). A restated criterion (new digest) restarts the count; a green ends it. Reassigned (T-3852) and format-correction (T-5448) runs count with the round that started them; a reused vote (T-5486) is not a round. The cap stops dispatches only; it never changes what counts as a vote. Integer >= 1, else the default (lib/verdict_ledger.py). T-5502."
    "EVIDENCE_SWEEP_GRACE_DAYS|14|Days after a task closes (frontmatter date_finished) before fw evidence sweep may delete its raw captures (.context/visual/<task>/) and review working copies (.context/working/judge-evidence/<task>/) that no review ledger cites by path or SHA-256. Integer >= 0, else the default (lib/evidence_sweep.py). T-5724."
    "REVIEW_GREEN_DEGRADED|1|1 (default) lets a rung-5 review panel whose only missing seats were provably UNAVAILABLE (dispatched, started and completed by the signed runtime with no verdict) close a REVIEWER-JUDGES criterion as GREEN-DEGRADED when at least two seats of distinct vendors judged green and none dissented. Never for tier-0-or-bypass, act-in-the-world, act-outcome-observable (T-5482) or sovereignty criteria. Each close is written on the criterion and WARNed by fw audit with a per-ISO-week count. Set 0 to opt out; any value other than 1/true/yes/on also means off (lib/verdict_ledger.py). T-4490."
)

# fw_config_registry — Print all known settings with current values
# Output: KEY|DEFAULT|CURRENT|SOURCE|DESCRIPTION
fw_config_registry() {
    for entry in "${FW_CONFIG_REGISTRY[@]}"; do
        local key default desc
        key=$(echo "$entry" | cut -d'|' -f1)
        default=$(echo "$entry" | cut -d'|' -f2)
        desc=$(echo "$entry" | cut -d'|' -f3)

        local env_var="FW_${key}"
        local env_val="${!env_var:-}"
        local current source

        if [ -n "$env_val" ]; then
            current="$env_val"
            source="env"
        else
            local file_val
            if file_val=$(_fw_config_file_val "$key" 2>/dev/null) && [ -n "$file_val" ]; then
                current="$file_val"
                source="file"
            else
                current="$default"
                source="default"
            fi
        fi

        echo "${key}|${default}|${current}|${source}|${desc}"
    done
}
