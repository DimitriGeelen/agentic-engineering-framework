#!/bin/bash
# Audit Agent - Mechanical Compliance Checks
# Evaluates framework compliance against specifications
#
# Usage:
#   audit.sh                              # Full audit with terminal output
#   audit.sh --section structure,quality   # Run only specified sections
#   audit.sh --output /path/to/dir        # Write YAML report to custom dir
#   audit.sh --quiet                      # Suppress terminal output (cron-friendly)
#   audit.sh --cron                       # Shorthand for --output .context/audits/cron --quiet
#   audit.sh schedule install|remove|status  # Manage cron schedule
#
# Sections: structure, compliance, quality, traceability, enforcement,
#           learning, episodic, observations, gaps, handover, graduation,
#           research, oe-research, discovery, discovery-trends, workflow-maps, deployment
# Default (no --section): all except deployment, which is opt-in (T-275, T-4410)

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
FRAMEWORK_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
source "$FRAMEWORK_ROOT/lib/paths.sh"
source "$FRAMEWORK_ROOT/lib/config.sh"
source "$FRAMEWORK_ROOT/lib/watchtower.sh"
source "$FRAMEWORK_ROOT/lib/traceability.sh"
source "$FRAMEWORK_ROOT/lib/audit-anchor-task.sh"   # T-3356: T-1856 anchor_task detection
AUDITS_DIR="$CONTEXT_DIR/audits"

# --- Schedule Subcommand (dispatch before heavy init) ---
if [ "${1:-}" = "schedule" ]; then
    shift
    # T-602: Project-specific cron filename to prevent multi-project collision
    # T-604: Cron definitions are git-tracked in PROJECT_ROOT/.context/cron/
    # T-3790: Validate PROJECT_ROOT exists before proceeding
    if [ ! -d "$PROJECT_ROOT" ]; then
        echo "ERROR: PROJECT_ROOT does not exist: $PROJECT_ROOT" >&2
        exit 1
    fi
    project_slug=$(basename "$PROJECT_ROOT" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9_-]/-/g')
    CRON_INSTALL_DIR="${FW_CRON_INSTALL_DIR:-/etc/cron.d}"
    CRON_INSTALL="$CRON_INSTALL_DIR/agentic-audit-${project_slug}"
    CRON_SOURCE="$PROJECT_ROOT/.context/cron/agentic-audit.crontab"
    LEGACY_CRON_FILE="/etc/cron.d/agentic-audit"
    FW_PATH="$(readlink -f "$FRAMEWORK_ROOT/bin/fw" 2>/dev/null || echo "$FRAMEWORK_ROOT/bin/fw")"

    # Helper: copy project cron source to /etc/cron.d/ with sudo degradation
    _cron_copy_to_system() {
        local src="$1" dst="$2"
        if [ "$(id -u)" = "0" ]; then
            cp "$src" "$dst"
            chmod 644 "$dst"
            return 0
        elif command -v sudo >/dev/null 2>&1; then
            sudo cp "$src" "$dst"
            sudo chmod 644 "$dst"
            return 0
        else
            echo ""
            echo "NOTE: Root permissions required to install cron."
            echo "Run this command manually:"
            echo ""
            echo "  sudo cp \"$src\" \"$dst\" && sudo chmod 644 \"$dst\""
            echo ""
            return 1
        fi
    }

    # Helper: remove a system cron file with sudo degradation
    _cron_remove_from_system() {
        local dst="$1"
        if [ "$(id -u)" = "0" ]; then
            rm -f "$dst"
            return 0
        elif command -v sudo >/dev/null 2>&1; then
            sudo rm -f "$dst"
            return 0
        else
            echo "NOTE: Root permissions required to remove cron."
            echo "Run: sudo rm -f \"$dst\""
            return 1
        fi
    }

    # Generate the cron source file in PROJECT_ROOT (git-tracked)
    _cron_generate_source() {
        mkdir -p "$(dirname "$CRON_SOURCE")"
        cat > "$CRON_SOURCE" << CRONEOF
# Agentic Engineering Framework — Scheduled Audits (T-184 + T-196 + T-602 + T-604)
# Source of truth: $CRON_SOURCE (git-tracked)
# Installed to: $CRON_INSTALL (copy — use 'fw audit schedule install' to sync)
# Project: $PROJECT_ROOT
# Two audit tracks: Structural (project well-formed) + OE (controls working)
SHELL=/bin/bash
PATH=/usr/local/bin:/usr/bin:/bin

# === STRUCTURAL AUDITS (project well-formed) ===

# Task quality + structure integrity + discovery (every 30 min)
*/30 * * * * root PROJECT_ROOT="$PROJECT_ROOT" "$FW_PATH" audit --section structure,compliance,quality,discovery --cron 2>/dev/null

# Git traceability + episodic completeness + trend discoveries (hourly)
0 * * * * root PROJECT_ROOT="$PROJECT_ROOT" "$FW_PATH" audit --section traceability,episodic,discovery-trends --cron 2>/dev/null

# Observations + gaps (every 6 hours)
0 */6 * * * root PROJECT_ROOT="$PROJECT_ROOT" "$FW_PATH" audit --section observations,gaps --cron 2>/dev/null

# === OE AUDITS (controls working — T-195/T-196) ===

# Fast OE checks: CTL-001,003,004,018 + research CTL-014,021,022,023 (every 30 min)
15,45 * * * * root PROJECT_ROOT="$PROJECT_ROOT" "$FW_PATH" audit --section oe-fast,oe-research --cron 2>/dev/null

# Hourly OE checks: CTL-008,020 (hourly, offset from structural)
30 * * * * root PROJECT_ROOT="$PROJECT_ROOT" "$FW_PATH" audit --section oe-hourly --cron 2>/dev/null

# Daily OE checks: CTL-002,005,006,007,009,010,011,012,013,019,027 (daily at 7am)
0 7 * * * root PROJECT_ROOT="$PROJECT_ROOT" "$FW_PATH" audit --section oe-daily --cron 2>/dev/null

# Weekly OE checks: CTL-016 (Monday 9am)
0 9 * * 1 root PROJECT_ROOT="$PROJECT_ROOT" "$FW_PATH" audit --section oe-weekly --cron 2>/dev/null

# === FULL + MAINTENANCE ===

# Full audit — all sections (daily at 8am)
0 8 * * * root PROJECT_ROOT="$PROJECT_ROOT" "$FW_PATH" audit --cron 2>/dev/null

# Regenerate component reference docs (daily at 8:15am — T-387)
15 8 * * * root PROJECT_ROOT="$PROJECT_ROOT" "$FW_PATH" docs --all 2>/dev/null

# Retention: prune cron audit files older than 7 days (daily at 9am)
0 9 * * * root find "$CONTEXT_DIR/audits/cron" -name "*.yaml" -mtime +7 -delete 2>/dev/null
CRONEOF
    }

    case "${1:-status}" in
        install)
            if ! command -v crontab >/dev/null 2>&1 && [ ! -d /etc/cron.d ]; then
                echo "ERROR: cron not available on this system" >&2
                exit 1
            fi

            # T-3070: this command and 'fw cron install' used to be two
            # independent generators writing the SAME git-tracked source file
            # ($CRON_SOURCE) — this one from a hardcoded heredoc
            # (_cron_generate_source, below), 'fw cron install' from
            # .context/cron-registry.yaml. T-1112/T-1114 built the
            # registry-driven 'fw cron install' as the intended single
            # chokepoint, but this legacy entry point was never redirected to
            # it, so running 'fw audit schedule install' after editing the
            # registry silently reverted every registry-sourced schedule
            # fix back to the hardcoded template — confirmed live 2026-08-23
            # (three collision fixes reverted in one call). When a registry
            # exists, delegate entirely; the hardcoded heredoc path below
            # remains only for pre-T-448 consumer projects with no registry.
            if [ -f "$PROJECT_ROOT/.context/cron-registry.yaml" ]; then
                shift
                # T-3626: cd first. paths.sh set _FW_PATHS_DERIVED_BY, so the
                # nested fw (T-3285) re-anchors to the cwd project — without
                # this, an explicit PROJECT_ROOT run from another tree installs
                # THAT tree's crontab.
                cd "$PROJECT_ROOT" || exit 1
                exec "$FW_PATH" cron install "$@"
            fi

            # Migrate legacy cron if present
            if [ -f "$LEGACY_CRON_FILE" ]; then
                legacy_project=$(grep -m1 'PROJECT_ROOT=' "$LEGACY_CRON_FILE" 2>/dev/null | sed 's/.*PROJECT_ROOT="\([^"]*\)".*/\1/')
                if [ -n "$legacy_project" ]; then
                    echo "NOTE: Migrating legacy cron from $LEGACY_CRON_FILE"
                    if [ "$legacy_project" = "$PROJECT_ROOT" ]; then
                        echo "  Same project — removing old file"
                        _cron_remove_from_system "$LEGACY_CRON_FILE"
                    else
                        echo "  WARNING: Legacy cron belongs to $legacy_project"
                        echo "  That project should run 'fw audit schedule install' to migrate"
                    fi
                    echo ""
                fi
            fi

            # Handle basename collision
            if [ -f "$CRON_INSTALL" ]; then
                existing_project=$(grep -m1 'PROJECT_ROOT=' "$CRON_INSTALL" 2>/dev/null | sed 's/.*PROJECT_ROOT="\([^"]*\)".*/\1/')
                if [ -n "$existing_project" ] && [ "$existing_project" != "$PROJECT_ROOT" ]; then
                    echo "WARNING: Cron file $CRON_INSTALL belongs to $existing_project"
                    echo "  Both projects share basename '$project_slug' — using hash suffix"
                    project_hash=$(echo "$PROJECT_ROOT" | md5sum | head -c 8)
                    CRON_INSTALL="/etc/cron.d/agentic-audit-${project_slug}-${project_hash}"
                fi
            fi

            # Step 1: Generate source file in project (git-tracked)
            _cron_generate_source
            echo "Cron source: $CRON_SOURCE (git-tracked)"

            # Step 2: Copy to system cron directory
            mkdir -p "$CONTEXT_DIR/audits/cron"
            if _cron_copy_to_system "$CRON_SOURCE" "$CRON_INSTALL"; then
                echo "Cron installed: $CRON_INSTALL"
            fi

            echo ""
            echo "Schedule:"
            echo "  Every 30min: structure, compliance, quality (structural)"
            echo "  :15/:45:     oe-fast, oe-research (OE — control verification)"
            echo "  Hourly:      traceability, episodic (structural)"
            echo "  :30:         oe-hourly (OE — git + cron checks)"
            echo "  Every 6h:    observations, gaps (structural)"
            echo "  Daily 7am:   oe-daily (OE — deep control checks)"
            echo "  Daily 8am:   full audit (all sections)"
            echo "  Daily 8:15:  regenerate component docs (T-387)"
            echo "  Monday 9am:  oe-weekly (OE — behavioral patterns)"
            echo "  Daily 9am:   retention cleanup (>7 days)"
            echo ""
            echo "Reports: $CONTEXT_DIR/audits/cron/"
            ;;
        remove)
            removed=false
            if [ -f "$CRON_INSTALL" ]; then
                if _cron_remove_from_system "$CRON_INSTALL"; then
                    echo "Cron schedule removed: $CRON_INSTALL"
                    removed=true
                fi
            fi
            # Also remove legacy file if it belongs to this project
            if [ -f "$LEGACY_CRON_FILE" ]; then
                legacy_project=$(grep -m1 'PROJECT_ROOT=' "$LEGACY_CRON_FILE" 2>/dev/null | sed 's/.*PROJECT_ROOT="\([^"]*\)".*/\1/')
                if [ "$legacy_project" = "$PROJECT_ROOT" ]; then
                    if _cron_remove_from_system "$LEGACY_CRON_FILE"; then
                        echo "Legacy cron schedule removed: $LEGACY_CRON_FILE"
                        removed=true
                    fi
                fi
            fi
            if [ "$removed" = false ]; then
                echo "No cron schedule installed for this project."
            fi
            echo ""
            echo "NOTE: Project source file kept at $CRON_SOURCE"
            echo "  To remove: rm \"$CRON_SOURCE\""
            ;;
        status)
            # Find this project's installed cron file
            actual_cron=""
            if [ -f "$CRON_INSTALL" ]; then
                actual_cron="$CRON_INSTALL"
            elif [ -f "$LEGACY_CRON_FILE" ]; then
                legacy_project=$(grep -m1 'PROJECT_ROOT=' "$LEGACY_CRON_FILE" 2>/dev/null | sed 's/.*PROJECT_ROOT="\([^"]*\)".*/\1/')
                if [ "$legacy_project" = "$PROJECT_ROOT" ]; then
                    actual_cron="$LEGACY_CRON_FILE"
                fi
            fi

            if [ -n "$actual_cron" ]; then
                echo "Cron schedule: INSTALLED ($actual_cron)"

                # T-604: Drift detection — compare project source vs installed copy
                if [ -f "$CRON_SOURCE" ]; then
                    if ! diff -q "$CRON_SOURCE" "$actual_cron" >/dev/null 2>&1; then
                        echo "  ⚠ DRIFT DETECTED: project source ≠ installed copy"
                        echo "  Source: $CRON_SOURCE"
                        echo "  Installed: $actual_cron"
                        echo ""
                        echo "  To sync: fw audit schedule install"
                    else
                        echo "  Source: $CRON_SOURCE (in sync)"
                    fi
                else
                    echo "  ⚠ No project source file — run: $(_emit_user_command "audit schedule install")  to generate"
                fi

                echo ""
                grep -v "^#" "$actual_cron" | grep -v "^$" | grep -v "^SHELL\|^PATH" | while read -r line; do
                    echo "  $line"
                done
                echo ""
                # Show latest cron audit
                local_latest=$(find "$CONTEXT_DIR/audits/cron/" -maxdepth 1 -name '*.yaml' -type f -print0 2>/dev/null | xargs -r -0 ls -t 2>/dev/null | head -1)
                if [ -n "$local_latest" ]; then
                    echo "Latest cron audit: $(basename "$local_latest")"
                    grep -E "^[[:space:]]*(pass|warn|fail):" "$local_latest" 2>/dev/null | sed 's/^/  /'
                else
                    echo "No cron audit reports yet."
                fi
            else
                echo "Cron schedule: NOT INSTALLED"
                if [ -f "$CRON_SOURCE" ]; then
                    echo "  Project source exists: $CRON_SOURCE"
                    echo "  Install with: $(_emit_user_command "audit schedule install")"
                else
                    echo "  Install with: $(_emit_user_command "audit schedule install")"
                fi
            fi
            ;;
        *)
            echo "Usage: fw audit schedule {install|remove|status}"
            exit 1
            ;;
    esac
    exit 0
fi

# --- Argument Parsing ---
SECTIONS=""       # Comma-separated section names (empty = all)
OUTPUT_DIR=""     # Custom output directory (empty = default AUDITS_DIR)
QUIET=false       # Suppress terminal output
CHECK_IDS=""      # T-4209: comma-separated check ids (empty = not a single-check run)
LIST_CHECKS=false # T-4209: print the check ids and exit
CRON_MODE=false   # T-4542: --cron run (yields to a waiting push)
_AUDIT_ARGV=("$@") # T-4397: the lock holder re-runs this script with the same arguments

while [[ $# -gt 0 ]]; do
    case $1 in
        --section|--sections) SECTIONS="$2"; shift 2 ;;
        --check) CHECK_IDS="${2:-}"; shift $(( $# > 1 ? 2 : 1 )) ;;
        --list-checks) LIST_CHECKS=true; shift ;;
        --output) OUTPUT_DIR="$2"; shift 2 ;;
        --quiet) QUIET=true; shift ;;
        --cron) OUTPUT_DIR="$CONTEXT_DIR/audits/cron"; QUIET=true; CRON_MODE=true; shift ;;
        -h|--help)
            echo "Usage: audit.sh [options]"
            echo ""
            echo "Options:"
            echo "  --section NAMES   Comma-separated sections to run (default: all except deployment)"
            echo "  --check IDS       Run only these checks (comma-separated ids; see --list-checks)"
            echo "  --list-checks     Print the available check ids and their section"
            echo "  --output DIR      Write YAML report to custom directory"
            echo "  --quiet           Suppress terminal output (for cron)"
            echo "  --cron            Shorthand for --output .context/audits/cron --quiet"
            echo ""
            echo "Sections: structure, compliance, quality, traceability, enforcement,"
            echo "          learning, episodic, observations, gaps, handover, graduation,"
            echo "          oe-research, oe-fast, oe-hourly, oe-daily, oe-weekly,"
            echo "          discovery, discovery-trends, workflow-maps, deployment"
            echo "          (deployment is opt-in: it runs only with --section deployment)"
            echo ""
            echo "Subcommands:"
            echo "  schedule install  Install cron entries for periodic audits"
            echo "  schedule remove   Remove cron entries"
            echo "  schedule status   Show current schedule and latest results"
            exit 0
            ;;
        *) shift ;;
    esac
done

# --- Single-check selector (T-4209) ---
# A check is a top-level `check_<name>() {` function in this file; its id is the
# name with `check_` stripped and `_` shown as `-`. The section is the last
# `if should_run_section "<x>"` above it. Enumerating from the file itself means
# there is no id table to drift: a new check_* function is selectable on arrival.
# Logic that is still an inline block of a section is not selectable until it is
# lifted into a function (check_fabric_coverage was the first).
_audit_enumerate_checks() {
    awk '
        /^if should_run_section "[a-z0-9-]+"/ { match($0, /"[a-z0-9-]+"/); sec = substr($0, RSTART+1, RLENGTH-2) }
        /^check_[a-z0-9_]+\(\) \{/ { n = $1; sub(/\(\).*/, "", n); sub(/^check_/, "", n); gsub(/_/, "-", n); print n "  " (sec == "" ? "-" : sec) }
    ' "${BASH_SOURCE[0]}"
}

if [ "$LIST_CHECKS" = true ]; then
    _audit_enumerate_checks
    exit 0
fi

# Define the top-level functions of this file without running any section (they
# sit inside the structure block, which a single-check run skips). Errors are
# silenced here; the requested check's function is re-evaluated loudly by the caller.
_audit_load_functions() {
    local _blk
    while IFS= read -r -d $'\f' _blk; do
        eval "$_blk" 2>/dev/null || true
    done < <(awk '
        /^[A-Za-z_][A-Za-z0-9_]*\(\) \{/ { infn = 1 }
        infn { print }
        infn && /^\}$/ { infn = 0; printf "\f" }
    ' "${BASH_SOURCE[0]}")
}

# T-1162/T-866/T-1464: flock guard + timeout — prevent zombie accumulation in cron AND
# foreground races. Cron-mode (QUIET=true) stays silent on collision; foreground prints
# a stderr message so the human knows why their audit didn't run.
#
# T-2930 / OBS-221: contention exits 75 (EX_TEMPFAIL), NOT 0, in BOTH lock modes.
#
# The bug this fixes is not "contention exits 0" — exit 0 was deliberate, for cron's
# zero-zombie contract. The bug is that ONE code carried TWO meanings, and the two
# callers need opposite things from it:
#
#   cron      wants silence      — a contended run is a non-event, not a failure
#   pre-push  wants to refuse    — a contended run means the gate DID NOT EVALUATE
#
# Under exit 0 the pre-push hook read "did not run" as "ran and passed". Observed live
# 2026-08-11: a push printed "=== Pre-Push Audit Check ===", then "Another audit is
# already running — exiting", and was allowed through while an invariant was RED
# moments earlier. Nothing in the output distinguished audited-and-clean from
# not-audited-at-all — the same false-green class as T-1376's port-3000 literal.
#
# 75 is EX_TEMPFAIL from sysexits.h: it already means transient/retry to any reader,
# where a private code like 3 would mean nothing outside this repo. Exit codes now
# partition cleanly and every caller can tell the three apart:
#
#   0   ran, no failures        1   ran, warnings        2   ran, FAILURES
#   75  DID NOT RUN — lock contention; the verdict is unknown, not clean
#
# Callers decide what "did not run" is worth. See agents/git/lib/hooks.sh (blocks) and
# cron: since T-3162 every generated line ends '| logger ...; exit ${PIPESTATUS[0]}', so
# a contended cron run reports 75 to cron (previously logger's 0 masked it); pinned by
# tests/unit/t2930_audit_contention_exit_code.bats.
#
# Remedy shape accepted from 832 on the DM rail (539/541), filed here as OBS-224.
AUDIT_LOCK_DIR="${CONTEXT_DIR}/locks"
mkdir -p "$AUDIT_LOCK_DIR" 2>/dev/null
AUDIT_LOCK_FILE="$AUDIT_LOCK_DIR/audit.lock"

# T-3070: a full (unscoped) run walks all ~28 section headers, including a
# whole-tree secret/large-file scan and several sub-timeouts (bats 300s +
# corpus-lint 120s + corpus-health 90s) that section-scoped cron runs never
# touch. 600s is sized for those cron runs (each a handful of sections,
# minutes at most) — a full run measured on this corpus was still only
# 43% through its sections (12/28, killed mid EPISODIC MEMORY CHECKS) at
# the 590s mark, confirming 600s is not a contention artifact but simply too
# short for the unscoped case. FW_AUDIT_TIMEOUT still overrides either mode;
# FW_AUDIT_FULL_TIMEOUT is a full-run-only override for tuning without
# touching the cron-facing default.
if [ -z "$SECTIONS" ]; then
    AUDIT_TIMEOUT="${FW_AUDIT_TIMEOUT:-${FW_AUDIT_FULL_TIMEOUT:-3000}}"
else
    AUDIT_TIMEOUT="${FW_AUDIT_TIMEOUT:-600}"
fi

# T-3127: per-section + total-run timing capture. The full-run timeout budget
# (AUDIT_TIMEOUT above) is a pinned constant while the corpus it scans grows
# with every task/learning/episodic/fabric card (T-3070: 1729s measured
# against a 3000s ceiling, 42% headroom, OE-DAILY alone 824s/48%). Nothing
# asserted that headroom before this — when it reaches zero the failure mode
# is a mid-section timeout kill that reads exactly like the lock-contention
# misdiagnosis T-3070 spent months chasing. Uses bash's SECONDS builtin
# (integer seconds since shell start) rather than `date +%s.%N` subshells —
# sub-second precision buys nothing at this scale (sections run 1s-824s).
declare -a SECTION_NAMES=()
declare -a SECTION_DURATIONS=()
_SECTION_MARK_NAME=""
_SECTION_MARK_START=0
section_mark() {
    if [ -n "$_SECTION_MARK_NAME" ]; then
        local _dur=$(( SECONDS - _SECTION_MARK_START ))
        SECTION_NAMES+=("$_SECTION_MARK_NAME")
        SECTION_DURATIONS+=("$_dur")
        # T-3451: record every completed section into the ledger's
        # section_runs:, on BOTH full and `--section`-scoped runs — see
        # _audit_record_section_run below for why this is the fix.
        _audit_record_section_run "$_SECTION_MARK_NAME" "$_dur" 0
    fi
    _SECTION_MARK_NAME="$1"
    _SECTION_MARK_START=$SECONDS
    # T-4840: the watchdog reads the in-flight section from this marker, so the
    # timeout record no longer depends on the body's TERM trap running.
    if [ -n "$_AUDIT_INFLIGHT_FILE" ]; then
        printf '%s\n%s\n' "$1" "$SECONDS" > "$_AUDIT_INFLIGHT_FILE" 2>/dev/null
    fi
}

# T-4840: in-flight section marker, set by the flock arm (the only arm with a
# watchdog). Empty = no watchdog, nothing to mark. "$_AUDIT_INFLIGHT_FILE.fired"
# holds the killed section's name once the watchdog has fired; every later
# writer reads it so no write after the timeout can record timed_out: false.
_AUDIT_INFLIGHT_FILE=""
_audit_fired_section() {
    _AUDIT_FIRED_SECTION=""
    [ -n "$_AUDIT_INFLIGHT_FILE" ] && [ -f "$_AUDIT_INFLIGHT_FILE.fired" ] || return 1
    read -r _AUDIT_FIRED_SECTION 2>/dev/null < "$_AUDIT_INFLIGHT_FILE.fired"
    [ -n "$_AUDIT_FIRED_SECTION" ]
}

# Fixed path (not date-stamped) so `fw doctor` always reads the latest full
# run without globbing $AUDITS_DIR. Full (unscoped) runs only — section-scoped
# cron runs don't answer the timeout-headroom question this exists for, and
# writing from them would make "latest" mean "latest of either kind", which
# is not a number anyone could compare against AUDIT_TIMEOUT meaningfully.
AUDIT_TIMING_FILE="$CONTEXT_DIR/audits/full-audit-timing.yaml"
AUDIT_RUN_START_ISO="$(date -Iseconds)"

# _audit_write_timing_yaml TIMED_OUT[0|1] KILLED_SECTION TOTAL_SECONDS
# TIMED_OUT=1 (called from the TERM trap below) makes a killed section
# unambiguous in the record — distinguishing it from a section that ran to
# completion was exactly what T-3070's own run left no trace of (AC4).
#
# Full (unscoped) runs only, as before — this function's `last_run:` block is
# a full-run summary and stays that way (T-3451 did not change what triggers
# it, only what else the file carries — see below).
_audit_write_timing_yaml() {
    local timed_out="$1" killed_section="$2" total="$3"
    mkdir -p "$(dirname "$AUDIT_TIMING_FILE")" 2>/dev/null
    # T-4840: once the watchdog has fired, a completion write cannot undo it.
    if [ "$timed_out" != 1 ] && _audit_fired_section; then
        timed_out=1
        killed_section="$_AUDIT_FIRED_SECTION"
    fi

    # T-3451: this function used to own the WHOLE file — now section_runs:
    # (below) is written continuously by _audit_record_section_run,
    # including possibly by sections THIS very run already completed before
    # reaching here. Preserve it verbatim rather than dropping it; this
    # function still only ever composes the last_run: block itself.
    local _section_runs_block=""
    if [ -f "$AUDIT_TIMING_FILE" ]; then
        _section_runs_block=$(awk '/^section_runs:/{p=1} p' "$AUDIT_TIMING_FILE")
    fi

    {
        echo "# Full-audit run timing - written by agents/audit/audit.sh (T-3127, T-3451)"
        echo "last_run:"
        echo "  timestamp: \"$AUDIT_RUN_START_ISO\""
        echo "  total_seconds: $total"
        echo "  ceiling_seconds: $AUDIT_TIMEOUT"
        if [ "$timed_out" = 1 ]; then
            echo "  timed_out: true"
            # T-3202: WHICH ceiling killed the run. The internal watchdog sleeps
            # AUDIT_TIMEOUT and only then sends TERM, and this trap runs after the
            # in-flight command returns — so an internal kill records total >=
            # ceiling, always (measured: ceiling 45 -> total 50). total < ceiling
            # therefore PROVES a killer that is not our watchdog: an external
            # `timeout N` wrapper, a supervisor, an operator interrupt. Recorded
            # rather than left to be re-derived, because the previous record
            # (900s against a 3000s ceiling) read as an exhausted ceiling to every
            # reader and sent them to raise a limit that never bound anything.
            if [ "$total" -lt "$AUDIT_TIMEOUT" ]; then
                echo "  kill_source: external"
            else
                echo "  kill_source: internal"
            fi
            echo "  killed_in_section: \"$killed_section\""
        else
            echo "  timed_out: false"
        fi
        echo "  sections:"
        local i
        for i in "${!SECTION_NAMES[@]}"; do
            echo "    - name: \"${SECTION_NAMES[$i]}\""
            echo "      seconds: ${SECTION_DURATIONS[$i]}"
        done
        if [ -n "$_section_runs_block" ]; then
            printf '%s\n' "$_section_runs_block"
        fi
    } > "$AUDIT_TIMING_FILE.tmp.$BASHPID" && mv "$AUDIT_TIMING_FILE.tmp.$BASHPID" "$AUDIT_TIMING_FILE"
}

# _audit_record_section_run NAME SECONDS TIMED_OUT[0|1]
#
# T-3451: records NAME's measured wall-clock into the ledger's
# `section_runs:` list — a second block, independent of `last_run:` above,
# that `fw_audit_timing_read_section_measurement` (lib/prepush-lock-wait.sh)
# now reads FIRST. Called from section_mark() on every section boundary and
# from the TERM trap below for a killed in-flight section — for BOTH full
# and `--section`-scoped runs. That is the actual fix: the pre-push gate
# only ever pays the SCOPED cost (`fw audit --section structure`), and
# before this, only a full run's summary ever updated the number the gate's
# own derivations (fw_prepush_lock_wait_default,
# fw_handover_push_timeout_default) trust — so on a host where full audits
# run irregularly, that number silently went stale relative to what every
# push actually paid (measured T-3451: ledger said 268s, a clean scoped run
# right next to it took 325s).
#
# Lock contention is excluded from SECONDS by construction, not by choice
# made here: the flock above (`flock -n`) never blocks — a caller that can't
# get the lock exits 75 before any section_mark ever runs, so the SECONDS
# builtin only ever counts time already holding the lock. The value
# recorded is therefore uncontended section work only; a caller who had to
# wait FOR the lock pays that separately, already budgeted by
# fw_prepush_lock_wait_default. Recorded explicitly as
# `excludes_lock_wait: true` rather than left for a future reader to guess
# (T-3451 AC3 — see task's ## Decisions for why this is the chosen split
# rather than folding lock-wait into this number).
_audit_record_section_run() {
    local name="$1" seconds="$2" timed_out_flag="$3"
    [ -n "$name" ] || return 0
    mkdir -p "$(dirname "$AUDIT_TIMING_FILE")" 2>/dev/null
    # T-4840: the killed section stays timed_out whoever writes it last.
    if [ "$timed_out_flag" != 1 ] && _audit_fired_section \
       && [ "$_AUDIT_FIRED_SECTION" = "$name" ]; then
        timed_out_flag=1
    fi

    # Preserve last_run: verbatim — this function never owns that block,
    # only _audit_write_timing_yaml (full runs) does.
    local _last_run_block=""
    if [ -f "$AUDIT_TIMING_FILE" ]; then
        _last_run_block=$(awk '/^last_run:/{p=1} /^section_runs:/{p=0} p' "$AUDIT_TIMING_FILE")
    fi

    # Existing section_runs entries, minus the one we're about to replace.
    local _existing=""
    if [ -f "$AUDIT_TIMING_FILE" ]; then
        _existing=$(awk -v skip="$name" '
            /^section_runs:/ { in_sr = 1; next }
            in_sr && /^[^[:space:]]/ { in_sr = 0 }
            in_sr && /^[[:space:]]*-[[:space:]]*name:/ {
                n = $0; sub(/^[[:space:]]*-[[:space:]]*name:[[:space:]]*"?/, "", n); sub(/"?[[:space:]]*$/, "", n)
                keep = (n != skip)
            }
            in_sr && keep { print }
        ' "$AUDIT_TIMING_FILE")
    fi

    {
        echo "# Full-audit run timing - written by agents/audit/audit.sh (T-3127, T-3451)"
        if [ -n "$_last_run_block" ]; then
            printf '%s\n' "$_last_run_block"
        fi
        echo "section_runs:"
        if [ -n "$_existing" ]; then
            printf '%s\n' "$_existing"
        fi
        echo "  - name: \"$name\""
        echo "    seconds: $seconds"
        echo "    timestamp: \"$(date -Iseconds)\""
        if [ "$timed_out_flag" = 1 ]; then
            echo "    timed_out: true"
        else
            echo "    timed_out: false"
        fi
        echo "    excludes_lock_wait: true"
    } > "$AUDIT_TIMING_FILE.tmp.$BASHPID" && mv "$AUDIT_TIMING_FILE.tmp.$BASHPID" "$AUDIT_TIMING_FILE"
}

# _audit_watchdog_record NAME START
# T-4840: the watchdog's own timeout record, written BEFORE it signals the body.
# The body's TERM trap used to be the only writer, and bash 5.2 can lose that
# trap when the TERM lands while it is parsing a $(...) (see T-4840 Context).
# The .fired file is written first so any body write racing this one keeps
# timed_out (see _audit_fired_section).
#
# NAME empty means no section was in flight: PHASE ("(startup)" before the first
# section, "(summary)" after the last) names where the run was instead. That
# goes only into the full-run last_run: record, never into section_runs:, which
# holds real section measurements for the pre-push budget.
_audit_watchdog_record() {
    local name="$1" start="$2" phase="$3"
    local killed="${name:-$phase}"
    [ -n "$killed" ] || return 0
    printf '%s\n' "$killed" > "$_AUDIT_INFLIGHT_FILE.fired" 2>/dev/null
    if [ -n "$name" ]; then
        _audit_record_section_run "$name" "$(( SECONDS - ${start:-$SECONDS} ))" 1
    fi
    if [ -z "$SECTIONS" ]; then
        _audit_write_timing_yaml 1 "$killed" "$SECONDS"
    fi
}

# Use flock if available, otherwise simple lock file
#
# T-3298 / OBS-308: the flock arm must NEVER unlink $AUDIT_LOCK_FILE. flock
# binds to an open file description — an inode, not a path (lib/keylock.py
# docstring). Unlinking a held lock's path lets the next process create a NEW
# inode at the same path and flock it immediately, so two audits hold "the"
# lock at once. The lock file is a permanent rendezvous point: staleness needs
# no mtime heuristic here because the kernel releases the flock when its
# holder dies, whatever the file's age. The mtime-based stale sweep and the
# rm-on-exit both live only in the fallback arm below, where unlink IS the
# release mechanism.

# T-4542: who holds the lock, for a waiter to name. Written by the process that
# took the lock, into a SEPARATE file — `exec 200>` truncates the lock file on
# every contender's open, so nothing written into it survives. A reader trusts the
# record only while its pid is alive.
AUDIT_LOCK_HOLDER_FILE="$AUDIT_LOCK_DIR/audit.lock.holder"
_audit_write_lock_holder() {
    {
        echo "pid=$$"
        echo "since=$(date +%s)"
        echo "job=audit.sh ${_AUDIT_ARGV[*]}"
    } > "$AUDIT_LOCK_HOLDER_FILE.${BASHPID:-$$}" 2>/dev/null \
        && mv -f "$AUDIT_LOCK_HOLDER_FILE.${BASHPID:-$$}" "$AUDIT_LOCK_HOLDER_FILE" 2>/dev/null
    return 0
}
_audit_clear_lock_holder() {
    grep -qx "pid=$$" "$AUDIT_LOCK_HOLDER_FILE" 2>/dev/null && rm -f "$AUDIT_LOCK_HOLDER_FILE"
    return 0
}
# T-4542: a pre-push waiting on the lock leaves .context/locks/push-waiting (its
# pid). Back-to-back cron audits used to re-take the lock the moment it freed, so
# the push only ever saw it held and failed after its whole window. A cron audit
# now yields while a live push waits: exit 75 (did not run), silent like any other
# contended cron run. Foreground and pre-push audits are unaffected.
AUDIT_PUSH_WAITING_FILE="$AUDIT_LOCK_DIR/push-waiting"
if [ "$CRON_MODE" = true ] && [ -z "$CHECK_IDS" ] && [ -z "${_FW_AUDIT_LOCK_HOLDER:-}" ] \
   && [ -f "$AUDIT_PUSH_WAITING_FILE" ]; then
    _push_waiter=$(sed -n 's/^pid=//p' "$AUDIT_PUSH_WAITING_FILE" 2>/dev/null | head -1)
    case "$_push_waiter" in
        ''|*[!0-9]*) ;;
        *) kill -0 "$_push_waiter" 2>/dev/null && exit 75 ;;
    esac
fi

if [ -n "$CHECK_IDS" ]; then
    # T-4209: a single-check run is a read-only probe. It takes no lock, so it
    # neither waits for nor blocks a running full audit; and it starts no
    # watchdog or section ledger, because it runs no section. It also writes
    # neither the dated audit YAML nor history (see the dispatch after the header).
    :
elif command -v flock >/dev/null 2>&1 && [ -z "${_FW_AUDIT_LOCK_HOLDER:-}" ]; then
    # T-4397 — this process is the LOCK HOLDER and does no audit work. It takes the
    # flock, then runs the audit body as a child with the lock fd CLOSED (200>&-).
    # Bash does not close fd 200 for children, so when the audit itself held it, any
    # descendant that outlived the audit kept the lock: a process-substitution child
    # that backgrounded something holding its stdout did exactly that. Here no
    # descendant of the body can inherit the lock fd, so the lock is released the
    # moment this process exits, however it dies.
    exec 200>"$AUDIT_LOCK_FILE"
    if ! flock -n 200; then
        # Another audit is running. Cron mode (QUIET=true) stays silent; foreground
        # prints to stderr so the user understands why nothing ran. Both exit 75 —
        # the code says "did not run", the caller decides what that is worth.
        if [ "$QUIET" != true ]; then
            echo "Another audit is already running — exiting (no verdict produced)" >&2
        fi
        exit 75
    fi
    _audit_write_lock_holder
    _FW_AUDIT_LOCK_HOLDER=$$ bash "${BASH_SOURCE[0]}" "${_AUDIT_ARGV[@]}" 200>&- &
    _audit_body_pid=$!
    # TERM to the holder is forwarded to the body, whose own trap runs the section
    # ledger write and exits 124. `wait` returns early on a trapped signal, so loop
    # until the body is really gone before reporting its status.
    trap 'kill -TERM "$_audit_body_pid" 2>/dev/null' TERM
    wait "$_audit_body_pid"
    _audit_rc=$?
    while kill -0 "$_audit_body_pid" 2>/dev/null; do
        wait "$_audit_body_pid"
        _audit_rc=$?
    done
    # T-4840: a body the watchdog had to KILL (its TERM trap lost) still reports
    # the timeout exit, and its in-flight marker is cleared here, since a KILLed
    # body runs no EXIT trap.
    _audit_inflight="$CONTEXT_DIR/audits/.audit-inflight.$_audit_body_pid"
    if [ "$_audit_rc" = 137 ] && [ -f "$_audit_inflight.fired" ]; then
        _audit_rc=124
    fi
    rm -f "$_audit_inflight" "$_audit_inflight.fired"
    _audit_clear_lock_holder
    exit "$_audit_rc"
elif command -v flock >/dev/null 2>&1; then
    # T-4397 — the lock is held by the holder process that launched this body. The
    # body takes no lock fd, and it is removed from the environment so a nested audit
    # started by a section takes its own lock.
    _audit_lock_holder="$_FW_AUDIT_LOCK_HOLDER"
    unset _FW_AUDIT_LOCK_HOLDER
    # T-4840: in-flight section marker (see section_mark), keyed by this body's
    # pid so the holder can clear it after a KILL.
    mkdir -p "$CONTEXT_DIR/audits" 2>/dev/null
    _AUDIT_INFLIGHT_FILE="$CONTEXT_DIR/audits/.audit-inflight.$$"
    # Grace between the watchdog's TERM and its KILL (seconds).
    _AUDIT_KILL_GRACE="${_FW_AUDIT_KILL_GRACE:-5}"
    # Apply timeout: kill self if still running after AUDIT_TIMEOUT seconds.
    # T-1464 + T-1772: detach EVERY inherited fd in the watchdog subshell, not
    # just stdio. The `sleep` child reparents to init when its subshell exits,
    # carrying any inherited fds — including (a) FD 200, the flock fd, which
    # silently kept the audit lock held for AUDIT_TIMEOUT (default 600s), and
    # (b) any pipe fds from a parent shell pipeline (e.g. bats's per-test pipe
    # at FD 3, which makes the bats orchestrator hang waiting for EOF). Walk
    # /proc/self/fd and close everything > 2 that we don't already redirect.
    # T-3298: the subshell traps TERM and kills its own sleep child. Killing
    # only $AUDIT_TIMEOUT_PID reaps the subshell but not the sleep, which
    # reparents to init and lives up to AUDIT_TIMEOUT (600s scoped / 3000s
    # full) after a normal exit — observed live as audit.sh(251163)
    # orphaning sleep(251165). A process-group kill is not available here:
    # without job control the subshell shares the script's group, so
    # `kill -- -$AUDIT_TIMEOUT_PID` would TERM the audit itself. `wait` is
    # the one builtin a trap interrupts, so the TERM lands promptly.
    ( for _fd in /proc/self/fd/*; do
          _n="${_fd##*/}"
          case "$_n" in 0|1|2) ;; *) eval "exec $_n>&-" 2>/dev/null ;; esac
      done
      # T-4545: the trap kills $!, not a pid copied into a variable. A TERM that
      # lands between `sleep 1 &` and the copy would kill the previous, dead tick
      # and orphan the live one. A subshell inherits the audit's own $!, so fork a
      # no-op first: from here on $! names a child of this subshell.
      : &
      wait $!
      trap 'kill $! 2>/dev/null; exit 0' TERM
      # T-4397: tick once a second rather than sleeping AUDIT_TIMEOUT in one piece,
      # so the watchdog also notices its lock holder has died. An orphaned body must
      # not carry on unlocked alongside a new audit; it stops, and that stop is the
      # TERM below.
      _watchdog_left="$AUDIT_TIMEOUT"
      while [ "$_watchdog_left" -gt 0 ]; do
          sleep 1 &
          wait $!
          kill -0 "$_audit_lock_holder" 2>/dev/null || break
          _watchdog_left=$(( _watchdog_left - 1 ))
      done
      # T-4840: record first, then TERM, then KILL after a bounded grace. The
      # body's TERM trap stays as a second writer; when bash loses it (5.2,
      # TERM during $(...) parsing) the record is already on disk and the KILL
      # stops a body that would otherwise carry on.
      _wd_name="" _wd_start="" _wd_phase="(startup)"
      if [ -f "$_AUDIT_INFLIGHT_FILE" ]; then
          { read -r _wd_name; read -r _wd_start; } 2>/dev/null < "$_AUDIT_INFLIGHT_FILE"
          _wd_phase="(summary)"
      fi
      _audit_watchdog_record "$_wd_name" "$_wd_start" "$_wd_phase"
      kill -TERM $$ 2>/dev/null
      _wd_grace="$_AUDIT_KILL_GRACE"
      while [ "$_wd_grace" -gt 0 ] && kill -0 $$ 2>/dev/null; do
          sleep 1 &
          wait $!
          _wd_grace=$(( _wd_grace - 1 ))
      done
      if kill -0 $$ 2>/dev/null; then
          # The body's descendants go too (the section command in flight and
          # its subshells). Stop the body first so it forks nothing new while
          # the tree is walked; this subshell is skipped.
          kill -STOP $$ 2>/dev/null
          if command -v pgrep >/dev/null 2>&1; then
              _wd_tree="" _wd_level="$$"
              while [ -n "$_wd_level" ]; do
                  _wd_next=""
                  for _wd_p in $_wd_level; do
                      for _wd_child in $(pgrep -P "$_wd_p" 2>/dev/null); do
                          [ "$_wd_child" = "$BASHPID" ] && continue
                          _wd_next="$_wd_next $_wd_child"
                      done
                  done
                  _wd_tree="$_wd_tree $_wd_next"
                  _wd_level="$_wd_next"
              done
              for _wd_p in $_wd_tree; do
                  kill -KILL "$_wd_p" 2>/dev/null
              done
          fi
          kill -KILL $$ 2>/dev/null
          _wd_grace=10
          while [ "$_wd_grace" -gt 0 ] && kill -0 $$ 2>/dev/null; do
              sleep 1 &
              wait $!
              _wd_grace=$(( _wd_grace - 1 ))
          done
          # Re-assert: a body write that raced the first record cannot win now.
          # The holder may already have cleared the marker; clear what this
          # re-assert wrote back.
          _audit_watchdog_record "$_wd_name" "$_wd_start" "$_wd_phase"
          rm -f "$_AUDIT_INFLIGHT_FILE" "$_AUDIT_INFLIGHT_FILE.fired"
      fi
    ) </dev/null >/dev/null 2>&1 &
    AUDIT_TIMEOUT_PID=$!
    # The in-flight marker is cleared by the holder once this body is gone,
    # however it exits (T-4840); this trap only reaps the watchdog (T-3298 pin).
    trap "kill $AUDIT_TIMEOUT_PID 2>/dev/null" EXIT
    # T-3127/AC4: the watchdog above kills via SIGTERM. Without this trap, a
    # timeout kill leaves NO trace of which section died — which is precisely
    # how T-3070's mid-EPISODIC-MEMORY kill was misread as lock contention for
    # months. Record the in-flight section as timed_out before exiting; the
    # EXIT trap above still runs afterward and cleans up the lock as normal.
    #
    # T-3451: the section_runs: record fires on ANY run (full or scoped) —
    # a killed scoped run's own section is exactly the measurement the
    # pre-push gate's derivations need to know not to trust. The last_run:
    # summary write stays full-run-only, unchanged from T-3127.
    trap '
        if [ -n "${_SECTION_MARK_NAME:-}" ]; then
            _audit_record_section_run "$_SECTION_MARK_NAME" "$(( SECONDS - _SECTION_MARK_START ))" 1
        fi
        if [ -z "$SECTIONS" ] && [ -n "${_SECTION_MARK_NAME:-}" ]; then
            _audit_write_timing_yaml 1 "$_SECTION_MARK_NAME" "$SECONDS"
        fi
        exit 124
    ' TERM
    # T-4840 test hook: stand in for a lost trap (the body ignores TERM and
    # carries on), so a test can pin that the watchdog alone records and stops it.
    if [ "${_FW_AUDIT_TEST_IGNORE_TERM:-}" = 1 ]; then
        trap '' TERM
    fi
else
    # Fallback: simple lock file (less robust but prevents most zombies).
    # Same 75 as the flock arm — "in ALL modes" is the point. A fix applied to only
    # the arm the developer's host happens to take leaves the other silently on the
    # old contract, and flock's presence varies by platform (it is the arm a mac or
    # a slim container is most likely to miss).
    #
    # Stale sweep (older than timeout + 60s buffer) belongs to THIS arm only:
    # a crashed holder's pid file would otherwise block every later audit
    # forever. The flock arm needs no sweep — the kernel drops the lock when
    # its holder dies (T-3298).
    if [ -f "$AUDIT_LOCK_FILE" ]; then
        lock_age=$(( $(date +%s) - $(stat -c %Y "$AUDIT_LOCK_FILE" 2>/dev/null || echo 0) ))
        if [ "$lock_age" -gt $(( AUDIT_TIMEOUT + 60 )) ]; then
            rm -f "$AUDIT_LOCK_FILE"
        fi
    fi
    if [ -f "$AUDIT_LOCK_FILE" ]; then
        if [ "$QUIET" != true ]; then
            echo "Another audit is already running — exiting (no verdict produced)" >&2
        fi
        exit 75
    fi
    echo $$ > "$AUDIT_LOCK_FILE"
    _audit_write_lock_holder
    trap "rm -f '$AUDIT_LOCK_FILE' '$AUDIT_LOCK_HOLDER_FILE'" EXIT
fi

# T-4417 — every external read in the section path is bounded. Sections read git and
# python3 output through pipes (`done < <(git ... log)`, `$(python3 ...)`), and a read
# waits for EOF: the LAST holder of the pipe's write end must close it. A producer
# that leaves a descendant holding its stdout exits, the descendant keeps the pipe
# open, and the read blocks with no child to wait on until the body watchdog fires
# (600 s scoped / 3000 s full). `timeout` on the producer alone cannot help — the
# producer has already exited; it is the orphan that holds the pipe.
#
# So when stdout is a pipe, the producer writes to a temp file instead (an orphan
# then holds a file nobody waits on) and the file is copied to the pipe once the
# producer is done; stderr is merged into the same file when the caller merged it,
# so `2>&1` keeps its order. Every call is also time-bounded (FW_AUDIT_READ_TIMEOUT,
# default 300 s; 0 = no bound): on expiry the producer is stopped, the notice goes
# to stderr and the call returns 124. The `git` and `python3` functions below route
# every bare call in this body — and in the lib functions it sources — through it.
_AUDIT_TIMEOUT_CMD=()
_audit_timeout_probe() {
    _AUDIT_TIMEOUT_CMD=()
    local _t
    for _t in timeout gtimeout; do
        command -v "$_t" >/dev/null 2>&1 || continue
        # --foreground keeps the producer in our process group (TTY reads and
        # Ctrl-C behave as before); busybox timeout lacks it, so fall back.
        if command "$_t" --foreground -k 1 5 true >/dev/null 2>&1; then
            _AUDIT_TIMEOUT_CMD=("$_t" --foreground -k 5)
            return 0
        fi
        if command "$_t" -k 1 5 true >/dev/null 2>&1; then
            _AUDIT_TIMEOUT_CMD=("$_t" -k 5)
            return 0
        fi
    done
    return 0
}

# _audit_bounded [-t SECONDS] CMD [ARGS...]
_audit_bounded() {
    local _budget="${FW_AUDIT_READ_TIMEOUT:-300}"
    if [ "${1:-}" = "-t" ]; then
        _budget="$2"
        shift 2
    fi
    local -a _run=(command)
    if [ "${#_AUDIT_TIMEOUT_CMD[@]}" -gt 0 ] && [ "$_budget" -gt 0 ] 2>/dev/null; then
        _run=("${_AUDIT_TIMEOUT_CMD[@]}" "$_budget")
    fi
    local _rc=0 _out="" _err=""
    if [ -p /dev/stdout ]; then
        _out=$(mktemp "${TMPDIR:-/tmp}/fw-audit-read.XXXXXX" 2>/dev/null) || _out=""
    fi
    if [ -z "$_out" ]; then
        "${_run[@]}" "$@" || _rc=$?
    elif [ /dev/fd/1 -ef /dev/fd/2 ]; then
        "${_run[@]}" "$@" >"$_out" 2>&1 || _rc=$?
    elif [ -p /dev/stderr ] && _err=$(mktemp "${TMPDIR:-/tmp}/fw-audit-read.XXXXXX" 2>/dev/null); then
        "${_run[@]}" "$@" >"$_out" 2>"$_err" || _rc=$?
    else
        "${_run[@]}" "$@" >"$_out" || _rc=$?
    fi
    if [ -n "$_out" ]; then
        command cat "$_out"
        [ -n "$_err" ] && command cat "$_err" >&2
        command rm -f "$_out" ${_err:+"$_err"}
    fi
    if [ "$_rc" -eq 124 ] && [ "${_run[0]}" != command ]; then
        echo "audit: '$1 ${2:-}' exceeded its ${_budget}s read budget and was stopped (T-4417)" >&2
    fi
    return "$_rc"
}

git() {
    _audit_bounded git "$@"
}

python3() {
    _audit_bounded python3 "$@"
}

_audit_timeout_probe

# Section filter: returns 0 (true) if section should run
should_run_section() {
    [ -z "$SECTIONS" ] && return 0
    echo ",$SECTIONS," | grep -q ",$1,"
}

# Colors provided by lib/colors.sh (via paths.sh chain)

# Counters
PASS_COUNT=0
WARN_COUNT=0
FAIL_COUNT=0
# T-3126: FAIL_COUNT partitioned by scope. Their sum equals FAIL_COUNT.
FAIL_REF_COUNT=0
FAIL_WORKTREE_COUNT=0
declare -a FAIL_WORKTREE_TITLES

# Priority actions
declare -a PRIORITY_ACTIONS

# Findings for history (format: "LEVEL|CHECK|MESSAGE")
declare -a FINDINGS

# Timestamp for this audit
AUDIT_TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
AUDIT_DATE=$(date +"%Y-%m-%d")
AUDIT_DATETIME=$(date +"%Y-%m-%d-%H%M")

# T-4183 (832 OBS-380): finding text says `bin/fw`, which exists only in the
# framework checkout. A consumer's fw is .agentic-framework/bin/fw, so a pasted
# mitigation failed. Rewrite a standalone `bin/fw` token to the framework this
# audit runs from: project-relative when it lives under the project, absolute
# otherwise, unchanged in the framework repo. An already-qualified
# `.agentic-framework/bin/fw` is not a standalone token and is left alone.
_FW_CMD_DISPLAY=""
_fw_cmd_text() {
    case "$1" in *bin/fw*) ;; *) printf '%s' "$1"; return 0 ;; esac
    if [ -z "$_FW_CMD_DISPLAY" ]; then
        local _fr _pr
        _fr=$(cd "$FRAMEWORK_ROOT" 2>/dev/null && pwd) || _fr="$FRAMEWORK_ROOT"
        _pr=$(cd "$PROJECT_ROOT" 2>/dev/null && pwd) || _pr="$PROJECT_ROOT"
        case "$_fr" in
            "$_pr") _FW_CMD_DISPLAY="bin/fw" ;;
            "$_pr"/*) _FW_CMD_DISPLAY="${_fr#"$_pr"/}/bin/fw" ;;
            *) _FW_CMD_DISPLAY="$_fr/bin/fw" ;;
        esac
    fi
    if [ "$_FW_CMD_DISPLAY" = "bin/fw" ]; then printf '%s' "$1"; return 0; fi
    local _d=$'\001' _rep="${_FW_CMD_DISPLAY//\\/\\\\}"
    _rep="${_rep//&/\\&}"
    printf '%s' "$1" | sed -E "s${_d}(^|[[:space:]'\"(\`])bin/fw([[:space:]'\"\`)]|\$)${_d}\1${_rep}\2${_d}g"
}

# Logging functions
pass() {
    echo -e "${GREEN}[PASS]${NC} $1"
    PASS_COUNT=$((PASS_COUNT + 1))
    FINDINGS+=("PASS|$1|")
}

warn() {
    set -- "$(_fw_cmd_text "$1")" "$2" "$(_fw_cmd_text "$3")"
    echo -e "${YELLOW}[WARN]${NC} $1"
    echo "       Evidence: $2"
    echo "       Mitigation: $3"
    WARN_COUNT=$((WARN_COUNT + 1))
    PRIORITY_ACTIONS+=("$3")
    FINDINGS+=("WARN|$1|$3")
}

# T-3126: findings carry their SCOPE.
#
# The audit reads the working tree; that is what a health check is for. But the
# pre-push gate consumes this audit to decide a REF operation, and a FAIL owned
# by uncommitted edits, untracked files, or host state is not a property of the
# commit being pushed. Observed live 2026-08-23: two FAILs from a concurrent
# session's uncommitted bin/fw + agents/audit/audit.sh and two untracked
# tests/lint/*.bats files refused a push of a ref containing neither.
#
# The partition is emitted, not enforced, here. Verdicts are untouched: a FAIL is
# still a FAIL, still counted, still exit 2. Only the fourth argument is new, and
# it defaults to "ref" so every existing call site keeps blocking exactly as
# before. Callers that can PROVE a finding cannot be in any ref pass "worktree".
#
#   fail "<title>" "<evidence>" "<mitigation>" [ref|worktree] [<reason>]
fail() {
    local _scope="${4:-ref}" _reason="${5:-}"
    case "$_scope" in ref|worktree) ;; *) _scope="ref" ;; esac
    set -- "$(_fw_cmd_text "$1")" "$2" "$(_fw_cmd_text "$3")"
    echo -e "${RED}[FAIL]${NC} $1"
    echo "       Evidence: $2"
    echo "       Mitigation: $3"
    if [ "$_scope" = "worktree" ]; then
        echo "       Scope: worktree${_reason:+ ($_reason)} — not present in any committed ref"
        FAIL_WORKTREE_COUNT=$((FAIL_WORKTREE_COUNT + 1))
        FAIL_WORKTREE_TITLES+=("$1")
    else
        echo "       Scope: ref — property of committed content"
        FAIL_REF_COUNT=$((FAIL_REF_COUNT + 1))
    fi
    FAIL_COUNT=$((FAIL_COUNT + 1))
    PRIORITY_ACTIONS+=("$3")
    FINDINGS+=("FAIL|$1|$3")
}

info() {
    set -- "$(_fw_cmd_text "$1")"
    echo -e "${CYAN}[INFO]${NC} $1"
    PASS_COUNT=$((PASS_COUNT + 1))
    FINDINGS+=("INFO|$1|")
}

# --- Verdict-over-a-set emitters (T-3105) ---
#
# THE RULE: a check may only PASS over the set it actually evaluated, and must
# report that set's size. An empty or unenumerable candidate set is a WARN, not
# a PASS.
#
# Origin — three same-day instances of one class. None of them lied; each was
# true of what it looked at. The defect is that none STATED what it looked at,
# so "I found nothing" and "I looked nowhere" rendered identically:
#
#   1. The GO-scope-not-propagated scan (repaired by hand in T-3099) gated on a
#      prose phrase matching 2 of 444 completed inceptions, and 0 after the next
#      filter. Its candidate set was empty by construction, so every PASS it ever
#      printed asserted nothing — with 179 approved inceptions invisible behind
#      it.
#   2. This file's duplicate-task-ID check scans the main checkout only. Three
#      duplicate IDs living in worktree replicas were invisible for seven weeks
#      while it printed PASS.
#   3. Off-framework sibling: an errors store that returns "No errors found"
#      when it cannot read the store — byte-identical to a genuinely clean run.
#
# "No duplicate task IDs" is not falsifiable. "No duplicate task IDs among 3124
# task file(s)" is: a reader who believes the corpus is larger than 3124 now has
# something to disagree with. That is the whole point — the count is not
# decoration, it is the claim's scope, and a claim without a scope cannot be
# wrong, which is why it also cannot be trusted.
#
#   pass_over <count> "<set-description>" "<message>" [<evidence>] [<mitigation>]
#     count > 0         -> pass "<message> — examined <count> <set-description>"
#     count == 0        -> warn "<message> — NOT EVALUATED: candidate set empty"
#     empty/non-numeric -> routed to warn_unenumerable (see below)
#
#   warn_unenumerable "<source>" "<message>" [<evidence>] [<mitigation>]
#     -> warn "<message> — NOT EVALUATED: could not read <source>"
#
# Two verbs rather than one, because the two failures are known at different
# moments. "The set was empty" is known AFTER enumeration returns a number.
# "Could not enumerate" is known BEFORE any number exists — a missing store, an
# unreadable path, an absent dependency, a `$(python3 ... 2>/dev/null)` that
# collapsed to the empty string. T-3099's hand implementation had exactly this
# two-part shape: it tested for an empty pre-scan summary and warned, then
# parsed the counts and branched on zero. Folding both into one verb would force
# every caller to invent a sentinel count for "I never got one", and the obvious
# sentinel — 0 — is precisely the value that must NOT be conflated with it.
#
# pass_over therefore routes a non-numeric count to warn_unenumerable rather
# than trusting it: a caller whose command substitution collapsed to "" must not
# be reported as having measured a set of size 0. It measured nothing.
#
# Both paths WARN, never FAIL. audit's exit code 2 means a real failure; a check
# that did not evaluate is an unknown, and an unknown that exits 2 would train
# readers to ignore it. The same reasoning as the audit's own lock-contention
# exit 75 above: "did not run" is its own verdict, distinct from both pass and
# fail.
pass_over() {
    local _count="${1//[[:space:]]/}" _set="$2" _msg="$3" _evidence="${4:-}" _mitigation="${5:-}"
    case "$_count" in
        ''|*[!0-9]*)
            warn_unenumerable "$_set" "$_msg" "$_evidence" "$_mitigation"
            return
            ;;
    esac
    if [ "$_count" -gt 0 ]; then
        pass "$_msg — examined $_count $_set"
    else
        warn "$_msg — NOT EVALUATED: candidate set empty (0 $_set)" \
             "${_evidence:-The check ran and found nothing, because there was nothing to look at. A PASS here would assert coverage the check does not have (T-3105).}" \
             "${_mitigation:-Confirm that 0 $_set is the real corpus state and not a mis-scoped enumeration or a predicate that matches nothing}"
    fi
}

# T-5788: 0 when the audited project is the framework repo; otherwise prints one
# INFO naming the check as framework-repo only and returns 1. For checks that scan
# framework-owned source at the project root: a consumer keeps that source in
# .agentic-framework/, so their candidate set there is empty by construction and
# pass_over's empty-set WARN could never clear.
# "Is this the framework repo" is _fw_cmd's rule (FRAMEWORK.md + bin/fw at the
# root, lib/fw-command.sh), not _t3443_project_is_framework_root: that one compares
# paths, and the framework repo audited through its own vendored copy would read
# as a consumer (the T-5434 case) and lose these guards.
_audit_framework_source_only() {
    [ "$(_fw_cmd "$PROJECT_ROOT")" = "bin/fw" ] && return 0
    info "$1: framework-repo only — the source it scans lives in .agentic-framework/ here (T-5788)"
    return 1
}

# --- T-3126 scope predicates -------------------------------------------------
#
# Three helpers, all fail-safe: when they cannot answer, they answer "ref", so an
# unanswerable question keeps the pre-push gate blocking. A gate that could not
# decide is not a gate that passed (same reasoning as the exit-75 branch above).
#
# $1 is a git work tree root for every one of them; callers pass the root of the
# tree the check actually read (FRAMEWORK_ROOT for the vendored/lint checks),
# because in a split-root consumer that is a different repo from PROJECT_ROOT.

# 0 when <root> is a usable git work tree with a resolvable HEAD.
_t3126_git_ok() {
    git -C "$1" rev-parse --verify -q HEAD >/dev/null 2>&1
}

# 0 when <root>/<rel> is NOT in HEAD, or differs from its HEAD blob. i.e. "this
# path's current bytes exist nowhere in the committed history of this branch".
_t3126_path_uncommitted() {
    local _root="$1" _rel="$2"
    git -C "$_root" rev-parse -q --verify "HEAD:$_rel" >/dev/null 2>&1 || return 0
    git -C "$_root" diff --quiet HEAD -- "$_rel" 2>/dev/null || return 0
    return 1
}

# 0 when the self-vendor pair <rel> vs .agentic-framework/<rel> ALSO drifts in
# HEAD — i.e. the drift is committed and a consumer vendoring from origin would
# inherit it. Mirrors T-3125's _t3125_committed_drift decision (missing-dest
# counts as drift, because vendor-self syncs on absent OR different).
_t3126_pair_drifts_in_head() {
    local _root="$1" _rel="$2" _src _ven
    _src=$(git -C "$_root" rev-parse -q --verify "HEAD:$_rel" 2>/dev/null || true)
    _ven=$(git -C "$_root" rev-parse -q --verify "HEAD:.agentic-framework/$_rel" 2>/dev/null || true)
    # Neither side is in HEAD at all: the pair is entirely uncommitted, so no ref
    # carries this drift.
    [ -z "$_src" ] && [ -z "$_ven" ] && return 1
    [ "$_src" = "$_ven" ] && return 1
    return 0
}

warn_unenumerable() {
    local _source="$1" _msg="$2" _evidence="${3:-}" _mitigation="${4:-}"
    warn "$_msg — NOT EVALUATED: could not read $_source" \
         "${_evidence:-Enumeration of $_source failed or returned nothing parseable, so this check produced no verdict at all (T-3105).}" \
         "${_mitigation:-Repair or restore $_source, then re-run — this check asserts nothing until its candidate set can be enumerated}"
}

# --- New Project Grace Period (T-301) ---
# Detect new projects: <5 commits and no handover → suppress known day-1 noise
IS_NEW_PROJECT=false
_commit_count=$(git -C "$PROJECT_ROOT" rev-list --count HEAD 2>/dev/null || echo "0")
if [ "$_commit_count" -lt 5 ] && [ ! -f "$CONTEXT_DIR/handovers/LATEST.md" ]; then
    IS_NEW_PROJECT=true
fi

# Grace-aware warn/fail: downgrades to info for new projects
grace_warn() {
    if [ "$IS_NEW_PROJECT" = true ]; then
        info "$1 (grace: new project)"
    else
        warn "$1" "$2" "$3"
    fi
}
grace_fail() {
    if [ "$IS_NEW_PROJECT" = true ]; then
        info "$1 (grace: new project)"
    else
        fail "$1" "$2" "$3"
    fi
}

# T-2228 (T-2225 Slice 3): test-sentinel filter — skip T-Test-NNN files that
# may have leaked from tests into PROJECT_ROOT (tmp_project_root helper bypass).
# Real tasks are filed via `fw work-on` / `fw task create` which emit numeric
# T-NNNN ids; the `T-Test-` prefix is reserved for test fixtures.
_is_test_sentinel() {
    local name="${1##*/}"
    case "$name" in
        T-Test-*) return 0 ;;
        *) return 1 ;;
    esac
}

# Quiet mode: suppress terminal output (findings still collected for YAML)
if [ "$QUIET" = true ]; then
    exec 3>&1 1>/dev/null
fi

# Header
echo "=== AUDIT REPORT ==="
echo "Timestamp: $(date -Iseconds)"
echo "Project: $PROJECT_ROOT"
[ -n "$SECTIONS" ] && echo "Sections: $SECTIONS"
echo ""

# T-4209: single-check run. Validate the ids, run exactly those check functions,
# print the same SUMMARY / AUDIT-SCOPE lines and use the normal exit codes, then
# stop: no section runs, and no dated YAML, history or notification is written.
if [ -n "$CHECK_IDS" ]; then
    _valid_ids=$(_audit_enumerate_checks | awk '{print $1}')
    _bad_ids=""
    _run_fns=()
    IFS=',' read -r -a _req_ids <<< "$CHECK_IDS"
    for _id in "${_req_ids[@]}"; do
        _id="${_id//_/-}"
        [ -z "$_id" ] && continue
        if echo "$_valid_ids" | grep -qx -- "$_id"; then
            _run_fns+=("check_${_id//-/_}")
        else
            _bad_ids="$_bad_ids $_id"
        fi
    done
    if [ -n "$_bad_ids" ] || [ ${#_run_fns[@]} -eq 0 ]; then
        echo "Unknown audit check id(s):${_bad_ids:- (none given)}" >&2
        echo "Valid ids (fw audit --list-checks):" >&2
        echo "$_valid_ids" | sed 's/^/  /' >&2
        exit 2
    fi
    _audit_load_functions
    echo "Checks: ${_req_ids[*]}"
    echo ""
    for _fn in "${_run_fns[@]}"; do
        if ! declare -F "$_fn" >/dev/null 2>&1; then
            fail "Check function $_fn could not be loaded" \
                 "audit.sh defines it but extracting it from the script failed" \
                 "Run: bash -n $(basename "${BASH_SOURCE[0]}") and re-run"
            continue
        fi
        "$_fn"
    done
    echo ""
    echo "=== SUMMARY ==="
    echo -e "${GREEN}Pass:${NC} $PASS_COUNT"
    echo -e "${YELLOW}Warn:${NC} $WARN_COUNT"
    echo -e "${RED}Fail:${NC} $FAIL_COUNT"
    echo ""
    echo "AUDIT-SCOPE: fails=$FAIL_COUNT ref=$FAIL_REF_COUNT worktree=$FAIL_WORKTREE_COUNT"
    echo "=== END AUDIT ==="
    if [ $FAIL_COUNT -gt 0 ]; then exit 2; elif [ $WARN_COUNT -gt 0 ]; then exit 1; else exit 0; fi
fi

# --- Task File Scans (T-955) ---
# Single-pass Python scans replace 8 separate bash loops over task files.
# Each scan runs once, results reused by multiple sections.

# Active task scan: replaces loops 1/2/5/9/10 (compliance, quality, research, ownership, D2)
ACTIVE_SCAN=""
if should_run_section "compliance" || should_run_section "quality" || should_run_section "oe-research" || should_run_section "oe-daily" || should_run_section "discovery" || should_run_section "discovery-trends"; then
    ACTIVE_SCAN=$(python3 "$FRAMEWORK_ROOT/agents/audit/active-task-scan.py" \
        "$TASKS_DIR" "$PROJECT_ROOT/docs/reports" 2>/dev/null || echo "")
fi

# Completed task scan: replaces loops 3/4/7 (episodic, research artifacts, AC gate)
# T-1882: also populated when "compliance" section is requested — CTL-028 (status-
# drift detection) moved to compliance gate so pre-push audit catches the drift
# class before ship rather than only at oe-daily cron run (was: up to 24h window).
COMPLETED_SCAN=""
if should_run_section "episodic" || should_run_section "research" || should_run_section "oe-daily" || should_run_section "compliance"; then
    COMPLETED_SCAN=$(python3 "$FRAMEWORK_ROOT/agents/audit/completed-task-scan.py" \
        "$TASKS_DIR" "$CONTEXT_DIR/episodic" "$PROJECT_ROOT/docs/reports" 2>/dev/null || echo "")
fi

# ============================================
# SECTION 1: STRUCTURE CHECKS
# ============================================
if should_run_section "structure"; then
section_mark "structure"
echo "=== STRUCTURE CHECKS ==="

# Check .tasks/ directory
if [ -d "$TASKS_DIR" ]; then
    pass "Tasks directory exists"
else
    fail "Tasks directory missing" \
         ".tasks/ not found" \
         "Run: mkdir -p .tasks/{active,completed,templates}"
fi

# Check subdirectories
for subdir in active completed templates; do
    if [ -d "$TASKS_DIR/$subdir" ]; then
        pass "Tasks/$subdir directory exists"
    else
        warn "Tasks/$subdir directory missing" \
             ".tasks/$subdir not found" \
             "Run: mkdir -p .tasks/$subdir"
    fi
done

# Check template exists
if [ -f "$TASKS_DIR/templates/default.md" ]; then
    pass "Task template exists"
else
    warn "Task template missing" \
         ".tasks/templates/default.md not found" \
         "Re-run fw init to reseed it, or copy .tasks/templates/default.md from the framework repo"
fi

# T-5102: mail_hub (TermLink format V-7) — shape only, no network. Silent when
# absent or well-formed; one FAIL per malformed field (lib/mail_hub.py decides).
while IFS= read -r _mh_line; do
    [ -n "$_mh_line" ] || continue
    fail ".framework.yaml $_mh_line" \
         "mail_hub tells TermLink (reader P-11) which hub carries this project's mail; a malformed value reaches it unchecked" \
         "Rewrite it: $(_emit_user_command "config set-mail-hub --id <16 lowercase hex> --address <host:port>"), or delete the mail_hub block"
done < <(python3 "$FRAMEWORK_ROOT/lib/mail_hub.py" check "$PROJECT_ROOT/.framework.yaml" 2>/dev/null)

# T-1279 (G-052) / T-3107 (slice 2 of 3): duplicate task IDs, over the WHOLE
# corpus rather than the main checkout alone.
#
# A git worktree checks out its own snapshot of `.tasks/`, so "the task corpus"
# is the UNION of every worktree's view (see fw_task_view_dirs, lib/paths.sh,
# T-3104). Scanning one view printed "No duplicate task IDs" for seven weeks
# while T-2505, T-2506 and T-2428 each named a DIFFERENT task in a worktree
# replica.
#
# THE DISCRIMINATOR IS IDENTITY, NOT CONTENT. Git hands the same committed task
# to every worktree, and a worktree pinned to an older commit holds an older
# REVISION of that task — same task, different bytes. On this repo's corpus a
# content-hash compare yields 2744 findings and dies of irrelevance; `created:`
# (fixed at allocation, never rewritten) yields exactly 3 — the three known
# collisions, zero false positives. Falls back to the filename slug for the 18
# legacy files with no parseable `created:`. Do not "simplify" this back to a
# hash compare; tests/unit/t3107_corpus_duplicate_ids.bats tests 5-7 pin it.
#
# Four classes, three verdicts:
#   same ID twice INSIDE one view      -> FAIL (allocator bug, live)
#   across views, identity differs     -> WARN (fork artifact: two tasks, one number)
#   across views, identity same        -> silent, counted as differing revisions
#   across views, byte-identical       -> silent, counted as replication
# The FAIL and the WARN are emitted independently: an ID can be both, and
# neither may mask the other (test 7).
if ! declare -F fw_task_view_dirs >/dev/null 2>&1; then
    warn_unenumerable "the corpus view set" \
         "No duplicate task IDs" \
         "fw_task_view_dirs is undefined — lib/paths.sh is stale relative to this audit (T-3104 lifted the view enumerator there). The corpus could not be enumerated, so this check asserted nothing." \
         "Run 'fw upgrade' (or re-sync lib/paths.sh) so fw_task_view_dirs is defined, then re-run the audit"
else
    dup_views=$(fw_task_view_dirs 2>/dev/null)
    if [ -z "$dup_views" ]; then
        warn_unenumerable "the corpus view set" \
             "No duplicate task IDs" \
             "fw_task_view_dirs returned zero views. Even a repo with no worktrees must yield the local view, so an empty set means the enumeration is broken, not that the corpus is empty." \
             "Check 'git worktree list' and TASKS_DIR resolution, then re-run the audit"
    else
        dup_py=$(cat <<'DUP_PY'
import hashlib, os, re, sys
from collections import defaultdict

ID_RE = re.compile(r'^id:\s*(T-\d+)\s*$')
CREATED_RE = re.compile(r'^created:\s*(.+?)\s*$')
SLUG_RE = re.compile(r'^T-\d+-(.*)\.md$')

views, seen = [], set()
for line in sys.stdin:
    v = line.strip()
    if not v or not os.path.isdir(v):
        continue
    real = os.path.realpath(v)
    if real in seen:
        continue
    seen.add(real)
    views.append(v)

# record: (view, path, created, slug, content-hash)
by_id = defaultdict(list)
for view in views:
    for sub in ('active', 'completed'):
        d = os.path.join(view, sub)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if not f.startswith('T-') or not f.endswith('.md'):
                continue
            path = os.path.join(d, f)
            try:
                with open(path, 'rb') as fh:
                    raw = fh.read()
            except Exception:
                continue
            text = raw.decode('utf-8', 'replace')
            tid = created = None
            for i, line in enumerate(text.splitlines()):
                if i > 30:
                    break
                m = ID_RE.match(line)
                if m and tid is None:
                    tid = m.group(1)
                m = CREATED_RE.match(line)
                if m and created is None:
                    val = m.group(1).strip().strip('"').strip("'")
                    if val and val.lower() not in ('null', '~'):
                        created = val
            if tid is None:
                continue
            sm = SLUG_RE.match(f)
            slug = sm.group(1) if sm else f
            by_id[tid].append((view, path, created, slug,
                               hashlib.sha256(raw).hexdigest()))

files = sum(len(v) for v in by_id.values())
within_lines, fork_lines = [], []
n_identical = n_revisions = n_within = n_forks = 0

for tid in sorted(by_id, key=lambda t: (len(t), t)):
    recs = by_id[tid]

    # (a) same ID twice inside one view -> FAIL. Reported once per ID, not once
    #     per view: git replicates the offending pair into every worktree, so
    #     per-view reporting would multiply one allocator bug by the view count.
    per_view = defaultdict(list)
    for r in recs:
        per_view[r[0]].append(r)
    offending = sorted(p for v in per_view.values() if len(v) > 1 for p in (r[1] for r in v))
    if offending:
        n_within += 1
        within_lines.append('WITHIN %s (same ID twice inside one corpus view)' % tid)
        within_lines.extend('    - %s' % p for p in offending)

    # (b) across views: same task, or two tasks on one number?
    if len(per_view) < 2:
        continue
    by_created = all(r[2] for r in recs)
    ident = (lambda r: r[2]) if by_created else (lambda r: r[3])
    if len(set(ident(r) for r in recs)) > 1:
        n_forks += 1
        fork_lines.append('FORK %s (identity differs by %s)'
                          % (tid, 'created:' if by_created else 'filename slug'))
        for r in sorted(recs, key=lambda r: r[1]):
            fork_lines.append('    - %s  [%s]'
                              % (r[1], r[2] if by_created else 'slug: ' + r[3]))
    elif len(set(r[4] for r in recs)) == 1:
        n_identical += 1
    else:
        n_revisions += 1

print('=== WITHIN ===')
print('\n'.join(within_lines))
print('=== FORK ===')
print('\n'.join(fork_lines))
print('=== STATS ===')
print('files=%d views=%d identical=%d revisions=%d within=%d forks=%d'
      % (files, len(views), n_identical, n_revisions, n_within, n_forks))
DUP_PY
)
        dup_output=$(printf '%s\n' "$dup_views" | python3 -c "$dup_py" 2>&1)
        dup_rc=$?
        dup_stats=$(printf '%s\n' "$dup_output" | sed -n '/^=== STATS ===$/,$p' | sed -n '2p')
        if [ $dup_rc -ne 0 ] || [ -z "$dup_stats" ]; then
            warn_unenumerable "the corpus view set" \
                 "No duplicate task IDs" \
                 "The corpus scanner exited $dup_rc with no STATS line. First 5 lines of its output: $(printf '%s\n' "$dup_output" | head -5)" \
                 "Re-run the scanner by hand over 'fw_task_view_dirs' output to see the error, then re-run the audit"
        else
            dup_field() { printf '%s\n' "$dup_stats" | tr ' ' '\n' | sed -n "s/^$1=//p"; }
            dup_files=$(dup_field files); dup_nviews=$(dup_field views)
            dup_ident=$(dup_field identical); dup_revs=$(dup_field revisions)
            dup_within=$(printf '%s\n' "$dup_output" | sed -n '/^=== WITHIN ===$/,/^=== FORK ===$/p' | sed '1d;$d' | grep -v '^$')
            dup_forks=$(printf '%s\n' "$dup_output" | sed -n '/^=== FORK ===$/,/^=== STATS ===$/p' | sed '1d;$d' | grep -v '^$')
            dup_nforks=$(dup_field forks)

            [ -n "$dup_within" ] && fail "Duplicate task IDs detected (G-052)" \
                 "$dup_within" \
                 "Rename one of each pair: edit filename AND 'id:' frontmatter to a fresh T-NNNN"

            [ -n "$dup_forks" ] && warn "Cross-view task-ID collisions: $dup_nforks ID(s) name a different task in another corpus view" \
                 "$dup_forks" \
                 "Two tasks were minted onto one number across views (L-506 leg 2). Re-number the losing side in its worktree, or land/discard that worktree so the corpus holds one task per ID"

            if [ -z "$dup_within" ] && [ -z "$dup_forks" ]; then
                dup_set="task file(s) across $dup_nviews corpus view(s)"
                if [ "${dup_ident:-0}" -gt 0 ] || [ "${dup_revs:-0}" -gt 0 ]; then
                    dup_set="$dup_set ($dup_ident ID(s) byte-identical in every view, $dup_revs same-task at differing revisions)"
                fi
                pass_over "$dup_files" \
                     "$dup_set" \
                     "No duplicate task IDs" \
                     "Scanned every view fw_task_view_dirs enumerated, not just the main checkout (T-3107). Replication across views is counted, not reported — only a differing identity is a finding." \
                     "An empty or single-view corpus where you expect worktrees means the enumeration is mis-rooted — check 'git worktree list' and TASKS_DIR"
            fi
        fi
    fi
fi
# end duplicate-task-ID scan

# Validate all project YAML files parse correctly (T-207 regression test).
# T-1816: extended to .context/arcs/ — broken arc YAML silently 404s the
# /arcs/<id> page AND silently excludes the arc from the /arcs list page
# (try/except in web/blueprints/arcs.py:_list_arcs swallows the parse error).
yaml_fail_count=0
yaml_pass_count=0
for yaml_dir in "$PROJECT_ROOT/.context/project" "$PROJECT_ROOT/.context/arcs"; do
    [ -d "$yaml_dir" ] || continue
    for yf in "$yaml_dir"/*.yaml; do
        [ -f "$yf" ] || continue
        yf_name=$(basename "$yf")
        yf_rel="${yf#$PROJECT_ROOT/}"
        parse_err=$(python3 -c "
import yaml, sys
try:
    with open('$yf') as f:
        data = yaml.safe_load(f)
    if data is None:
        print('empty-file'); sys.exit(1)
    elif not isinstance(data, dict):
        print('not-a-mapping'); sys.exit(1)
except yaml.YAMLError as e:
    print(str(e).split(chr(10))[0]); sys.exit(1)
" 2>&1)
        # shellcheck disable=SC2181 # $? needed: parse_err captures output, exit code checked separately
        if [ $? -eq 0 ]; then
            yaml_pass_count=$((yaml_pass_count + 1))
        else
            yaml_fail_count=$((yaml_fail_count + 1))
            fail "YAML parse error: $yf_name" \
                 "$parse_err" \
                 "Fix the YAML syntax in $yf_rel (quote values containing ':' or '#')"
        fi
    done
done
# T-2456 (OBS-084): .context/inbox.yaml is a single top-level file (not under
# .context/project or .context/arcs), so the per-dir loop above never validated
# it. A note body with a backslash (e.g. a regex '\d+') written via `fw note`
# corrupted it as a YAML double-quoted-scalar escape error — and it sat unreadable
# for ~a day because no gate parsed it (`fw note list/triage` crashed, the audit
# was blind). Validate it explicitly with the same logic + counters so the
# pass-count message covers it and a future corruption FAILs the audit.
inbox_yaml="$PROJECT_ROOT/.context/inbox.yaml"
if [ -f "$inbox_yaml" ]; then
    parse_err=$(python3 -c "
import yaml, sys
try:
    with open('$inbox_yaml') as f:
        data = yaml.safe_load(f)
    if data is None:
        print('empty-file'); sys.exit(1)
    elif not isinstance(data, dict):
        print('not-a-mapping'); sys.exit(1)
except yaml.YAMLError as e:
    print(str(e).split(chr(10))[0]); sys.exit(1)
" 2>&1)
    # shellcheck disable=SC2181 # $? needed: parse_err captures output, exit code checked separately
    if [ $? -eq 0 ]; then
        yaml_pass_count=$((yaml_pass_count + 1))
    else
        yaml_fail_count=$((yaml_fail_count + 1))
        fail "YAML parse error: inbox.yaml" \
             "$parse_err" \
             "Fix .context/inbox.yaml — a note body with a backslash/quote corrupts it (T-2456); fw note now escapes new entries"
    fi
fi
if [ "$yaml_fail_count" -eq 0 ]; then
    pass_over "$yaml_pass_count" "project YAML file(s)" "All project YAML files parse correctly" \
         "" "No YAML files were found to parse — check that .context/, policy/ and .context/arcs/ exist and are populated"
fi

# T-2067: task-frontmatter parse check.
# A mangled `components:` list (or any other YAML break) in a task file
# made Watchtower `/review/T-XXX` render the "Task Not Found" 404 page —
# parse_frontmatter returns False (or empty dict on yaml.ScannerError),
# the route never reaches the 200-for-completed branch. Origins:
#   - T-2067: update-task.sh:1731 components-regex didn't handle
#     flow-style continuation lines; 4 corpus victims silently accumulated
#     (T-2018, T-2059, T-2060, T-2061).
#   - T-2069: `description: >` folded scalar terminated by blank line,
#     then col-0 numbered list interpreted as YAML keys; 1 corpus victim
#     (T-1845). Audit returns `{}` empty dict on yaml.ScannerError —
#     `if fm:` catches via Python truthiness but the diagnostic mis-attributed
#     it to the components-regex class. Tightened to distinguish False vs
#     empty-dict and mention both origin classes.
fm_fail_count=0
fm_fail_list=""
fm_trunc_count=0
fm_trunc_list=""
# T-2297: single batched python3 invocation (was per-file fork — 1 process per
# task file, ~178ms python+yaml startup × 2,261 files = 6.7 min on the audit's
# pre-push --section structure path). One fork now: file paths stream via stdin,
# python emits per-file rc<TAB>path lines; bash aggregates. Per-file rc semantics
# preserved exactly (0=ok, 2=False/None, 3=empty-dict yaml.ScannerError).
fm_parse_out=$(
    {
        for tdir in "$PROJECT_ROOT/.tasks/active" "$PROJECT_ROOT/.tasks/completed"; do
            [ -d "$tdir" ] || continue
            find "$tdir" -maxdepth 1 -name 'T-*.md' -not -name 'T-Test-*' -type f
        done
    } | python3 -c "
import sys
sys.path.insert(0, '$PROJECT_ROOT')
import os
try:
    from web.shared import parse_frontmatter
except ImportError as e:
    if not os.path.exists(os.path.join('$PROJECT_ROOT', 'web', 'shared.py')):
        sys.exit(0)  # web/ not present (consumer project) — skip silently
    # T-4612: web/shared.py is here but this python3 cannot import it (e.g. flask
    # installed for another interpreter). Skipping silently made the check vanish.
    print(f'IMPORT\t{type(e).__name__}: {e}')
    sys.exit(0)
for line in sys.stdin:
    tf = line.rstrip('\n')
    if not tf:
        continue
    try:
        with open(tf) as f:
            content = f.read()
        fm, _ = parse_frontmatter(content)
        if fm is False or fm is None:
            rc = 2
        elif isinstance(fm, dict) and len(fm) == 0:
            rc = 3
        elif isinstance(fm, dict) and any((' ' in str(k) or '\t' in str(k)) for k in fm):
            # T-2779: the silent half of the T-2069 class. A folded-scalar break whose
            # orphaned paragraph happens to contain 'word: word' parses as a junk top-level
            # key and truncates description to its first line — valid YAML, rc=0, invisible.
            # Predicate is whitespace-in-key, NOT unknown-key: the schema is deliberately
            # extensible (A2 treats unknown fields as silent additions), so an unknown-key
            # test would flag bvp_scores_proposed and every field added after it.
            rc = 4
        else:
            rc = 0
    except Exception:
        rc = 2
    print(f'{rc}\t{tf}')
" 2>/dev/null
)
while IFS=$'\t' read -r rc tf; do
    [ -z "$rc" ] && continue
    [ "$rc" = "0" ] && continue
    if [ "$rc" = "IMPORT" ]; then
        warn "Task frontmatter: check did not run — could not import web.shared with $(command -v python3)" \
             "$tf" \
             "The check reads frontmatter through web.shared.parse_frontmatter; install its dependencies (pyyaml, flask) for this python3, or put the interpreter that has them first on PATH."
        continue
    fi
    tf_rel="${tf#$PROJECT_ROOT/}"
    # T-2779: rc=4 is a separate class with a separate repair, so it gets its own counter.
    # Merging it into the unparseable count would tell the operator a number without
    # telling them which fix applies: an rc=2/3 file simply will not parse, while an rc=4
    # file parses fine and has already lost content that has to be reconstructed by hand.
    if [ "$rc" = "4" ]; then
        fm_trunc_count=$((fm_trunc_count + 1))
        fm_trunc_list="$fm_trunc_list\n  $tf_rel"
        continue
    fi
    fm_fail_count=$((fm_fail_count + 1))
    if [ "$rc" = "3" ]; then
        fm_fail_list="$fm_fail_list\n  $tf_rel  (empty-dict / yaml.ScannerError — T-2069 class: folded scalar or quoting break)"
    else
        fm_fail_list="$fm_fail_list\n  $tf_rel  (no/invalid frontmatter delimiters — T-2067 class: components regex mangle)"
    fi
done <<< "$fm_parse_out"
if [ "$fm_fail_count" -gt 0 ]; then
    warn "Task frontmatter: $fm_fail_count task(s) have unparseable YAML" \
         "Files: $(printf '%b' "$fm_fail_list")" \
         "T-2067 class (mangled components: list — wrapped flow-style left orphan continuation)." \
         "T-2069 class (folded scalar 'description: >' terminated by blank line then col-0 lines parsed as keys; quote the description string or move structured body out of frontmatter)."
fi
if [ "$fm_trunc_count" -gt 0 ]; then
    warn "Task frontmatter: $fm_trunc_count task(s) have description content parsed as frontmatter keys" \
         "Files: $(printf '%b' "$fm_trunc_list")" \
         "T-2779 (silent half of the T-2069 class): a 'description: >' folded scalar ended early, and an orphaned paragraph containing 'word: word' became a top-level key. The file parses, so the unparseable-YAML check above cannot see it — but description was truncated at the first line and the rest of the value is now a key." \
         "Repair differs from the loud class: re-indent the orphaned paragraphs back under 'description: >' by two spaces, then confirm the description reads whole again. The content is still in the file, just in the wrong place." \
         "Producer fixed in T-2778 (create-task.sh indented only the first line at all three emission sites); this check covers any other writer of task frontmatter."
fi

# T-1856 (T-NEW-8): Anchor-task existence check.
# Each .context/arcs/*.yaml may declare `anchor_task: T-XXX` — the originating
# inception or build task. Symmetric to T-1849's arc_id validation (which
# guards task→arc refs); this guards arc→task refs. WARN-only, never blocks
# (audit exit unaffected) — matches T-1846 §4 D4 (warn not block).
anchor_missing=0
anchor_checked=0
# T-3356: detection extracted to lib/audit-anchor-task.sh so the T-1856 rule is
# reachable without executing the whole `--section structure` block (which nests
# a 300s `bats tests/lint/` run via check_invariant_suite). audit.sh remains the
# sole emitter of warn/pass_over — the extraction moved detection, not policy.
# `< <(...)` not a pipe: the while body must run in THIS shell so warn's counter
# side effects survive.
while IFS=$'\t' read -r _anchor_rec _anchor_f2 _anchor_f3 _anchor_f4; do
    case "$_anchor_rec" in
        MISSING)
            warn "Arc '$_anchor_f2' anchor_task '$_anchor_f3' not found in .tasks/{active,completed}/" \
                 "Arc references a task that does not exist (hostage state in the reverse direction — T-1849 guards task→arc; this guards arc→task)" \
                 "Either restore the task file, or update '$_anchor_f4' to point at the correct anchor (or set anchor_task: null if it's been retired)"
            ;;
        SUMMARY)
            anchor_checked="$_anchor_f2"
            anchor_missing="$_anchor_f3"
            ;;
    esac
done < <(anchor_task_scan "$PROJECT_ROOT")
if [ "$anchor_missing" -eq 0 ]; then
    pass_over "$anchor_checked" "arc anchor_task reference(s)" \
         "All arc anchor_task references resolve to existing tasks" \
         "" "0 arcs declared a non-null anchor_task — either .context/arcs/ is empty or every arc has anchor_task: null"
fi

# T-2980 (arc-017, onboarding-curriculum): seed → corpus-map reference resolution.
#
# arc-017 chose to have the onboarding curriculum ROUTE to corpus maps rather than
# embed their content. That created a reference class nothing checked: each seeded
# task's `## For the Operator` section ends with `fw corpus explain <id>`, and if
# that id stops resolving the operator gets a tool error in their first hour, from
# a system they have no model of yet.
#
# FAIL rather than WARN, deliberately diverging from the anchor_task sibling above.
# Three reasons: the reference is a command we TELL a first-time operator to run,
# so the blast radius is the framework's first impression; the seeds are templates
# copied into every consumer project by `fw init`, so a dangling ref ships to every
# install made after it lands and is found one confused operator at a time; and the
# fix is a one-line edit. Warning about a deterministic, trivially-fixable,
# operator-facing dead end would be the wrong tier.
#
# Scope is seed → corpus-map only. Watchtower path refs (/fabric, /designer) resolve
# through a different mechanism and are not checked here.
seed_ref_missing=0
seed_ref_checked=0
if _audit_framework_source_only "Onboarding-seed corpus references"; then
if [ -d "$PROJECT_ROOT/lib/seeds/tasks" ] && [ -d "$PROJECT_ROOT/.context/designer/projects" ]; then
    while IFS= read -r _line; do
        [ -z "$_line" ] && continue
        _sfile="${_line%%:*}"
        _sref="${_line##* }"
        [ -z "$_sref" ] && continue
        seed_ref_checked=$((seed_ref_checked + 1))
        if [ ! -d "$PROJECT_ROOT/.context/designer/projects/$_sref" ]; then
            fail "Seed '${_sfile#"$PROJECT_ROOT"/}' routes to corpus map '$_sref', which is not in the store" \
                 "The seed tells a first-time operator to run 'fw corpus explain $_sref'; that command will error. Seeds are copied into every project by 'fw init', so this ships to new installs." \
                 "Either the reference is stale (fix the id in the seed — check 'ls .context/designer/projects/' for the current name), or the map is genuinely missing (restore it, or drop the 'Go deeper' line rather than leaving it dangling)"
            seed_ref_missing=$((seed_ref_missing + 1))
        fi
    done <<SEEDREFS
$(grep -roE --include='*.md' "corpus explain [a-z0-9][a-z0-9-]*" "$PROJECT_ROOT/lib/seeds/tasks" 2>/dev/null)
SEEDREFS
fi
if [ "$seed_ref_missing" -eq 0 ]; then
    pass_over "$seed_ref_checked" "onboarding-seed corpus reference(s)" \
         "All onboarding-seed corpus references resolve to existing maps" \
         "" "No 'fw corpus explain <id>' reference was found in lib/seeds/tasks — either the seeds stopped routing to maps, or lib/seeds/tasks is absent"
fi
fi  # framework-repo only (T-5788)

# T-2985 (arc-014, designer-corpus): corpus-lint findings reach the daily audit.
#
# The detectors work; nothing converted their output into work. `fw corpus lint` is
# not in audit, not on cron, not in any `## Verification` block — so a finding
# persisted exactly as long as nobody happened to type the command. T-2984 is the
# worked example: lane-geometry (T-2684) and lane-overflow (T-2688/T-2689) both fired
# on aef-session-lifecycle for ~4 weeks. That map is vendored into every consumer
# (T-2942) and is the one existing-project/T-001 routes a first-time operator to. It
# was found by hand-auditing arc-014, which is not a mechanism.
#
# WARN, not FAIL — and unlike the T-2980 sibling directly above, that divergence is
# the point. Seed→map references are homogeneous: dangling is always broken. Corpus
# findings are not. `emitterless-typed-event` on aef-dispatch-loop@v3 is a real seam
# (a typed catch whose throw legitimately lives outside the corpus), and `legacy-ref`
# on t2584-scratch is a scratch artefact. A blanket FAIL would exit 2 on a correct
# corpus, and an audit that fails for a known-acceptable reason trains people to stop
# reading it — which costs more than the findings do.
#
# Silent where the linter or the store is absent: vendored consumers may not carry
# tools/, and a fresh project has no map store. No traceback, no spurious WARN, and
# no PASS line claiming a scan that did not happen.
corpus_lint_findings=0
corpus_lint_scanned=0
_corpus_lint_py="$PROJECT_ROOT/tools/corpus_lint.py"
if [ -f "$_corpus_lint_py" ] && [ -d "$PROJECT_ROOT/.context/designer/projects" ]; then
    _cl_json=$(cd "$PROJECT_ROOT" && _audit_bounded -t 0 timeout 120 python3 "$_corpus_lint_py" --json 2>/dev/null)
    _cl_rows=$(printf '%s' "$_cl_json" | python3 -c '
import json, sys
try:
    d = json.load(sys.stdin)
except Exception:
    sys.exit(0)
print("SCANNED\t%d\t\t" % len(d.get("scanned", [])))
for f in d.get("findings", []):
    print("FINDING\t%s\t%s\t%s\t%s" % (
        f.get("rule", "?"), f.get("map", "?"), f.get("node", "") or "-",
        " ".join(str(f.get("detail", "")).split())))
' 2>/dev/null)
    while IFS=$'\t' read -r _clk _cl1 _cl2 _cl3 _cl4; do
        case "$_clk" in
            SCANNED) corpus_lint_scanned="${_cl1:-0}" ;;
            FINDING)
                warn "Corpus lint [$_cl1] ${_cl2} :: ${_cl3}" \
                     "${_cl4}" \
                     "Inspect with 'fw corpus explain ${_cl2%@*}'. Fix the map, or — if the finding is a genuine seam rather than a defect — mark it (aef:meta seamPending=\"...\") so it stops reporting and the marker records the judgement"
                corpus_lint_findings=$((corpus_lint_findings + 1))
                ;;
        esac
    done <<CORPUSLINT
$_cl_rows
CORPUSLINT
fi
if [ "$corpus_lint_findings" -eq 0 ] && [ -f "$_corpus_lint_py" ] && [ -d "$PROJECT_ROOT/.context/designer/projects" ]; then
    pass_over "$corpus_lint_scanned" "corpus map(s)" "Corpus maps lint clean" \
         "" "tools/corpus_lint.py ran but reported 0 maps scanned — check its --json output by hand (a 120s timeout also lands here)"
fi

# T-1855 (T-NEW-7): Stale-arc warning.
# For each arc with status: in-progress, check whether ANY task with matching
# arc_id: (slug or arc-NNN form) has been touched by a commit in the last
# FW_STALE_ARC_DAYS days (default 30). If no recent activity, emit WARN —
# the arc may have stalled. WARN-only, never blocks (T-1846 §4 D4).
# Silent on draft/closed/abandoned arcs and on arcs with zero matching tasks
# (population unknown — separate signal, not staleness).
stale_arc_threshold="${FW_STALE_ARC_DAYS:-30}"
stale_arc_count=0
arcs_checked_for_staleness=0
if [ -d "$PROJECT_ROOT/.context/arcs" ] && command -v git >/dev/null 2>&1 \
    && git -C "$PROJECT_ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    # T-2298: pre-compute task→arc_id map in ONE python3 pass (was per-task awk
    # fork inside per-arc loop — 8 arcs × 2,261 tasks = ~18K awk subprocesses,
    # ~90-100s wall-clock). Now: 1 python3 read of all task heads, in-memory
    # filter per arc. Skips T-Test-* sentinels (T-2228 parity with _is_test_sentinel).
    # T-2970: the map must union BOTH membership forms — `arc_id:` (T-1849
    # canonical) and the legacy `tags: [arc:<slug>]` — because arc_tasks_for
    # (lib/arc_membership.sh:108) does, and it is the reader everything else
    # agrees with. Reading arc_id: alone made four arcs read as ZERO tasks
    # (onboarding 015/016/017 and ladder-trigger-producer) and undercounted four
    # more; they then hit the zero-population `continue` below, whose stated
    # reason is "no tasks" and which therefore absorbed "tasks this map cannot
    # see" without distinction.
    #
    # This union already exists in this file at ~5250, added by T-1875 after the
    # same class cost 163 task-arc relationships across 5 arcs. T-2298's
    # performance rewrite of THIS pass (awk-fork-per-task → single python read)
    # did not carry it across. Keep both readers in step.
    task_arc_map=$(python3 -c "
import os, re
project_root = '$PROJECT_ROOT'
arc_id_re = re.compile(r'^arc_id:\s*([^\s#]+)', re.M)
arc_tag_re = re.compile(r'^tags:.*?\barc:([A-Za-z0-9_-]+)', re.M)
for d in ('active', 'completed'):
    tdir = os.path.join(project_root, '.tasks', d)
    if not os.path.isdir(tdir):
        continue
    try:
        names = os.listdir(tdir)
    except OSError:
        continue
    for fn in names:
        if not (fn.startswith('T-') and fn.endswith('.md')):
            continue
        if fn.startswith('T-Test-'):
            continue
        path = os.path.join(tdir, fn)
        try:
            with open(path) as f:
                head = f.read(4096)
        except Exception:
            continue
        # T-2970: emit one row per membership declaration; the per-arc filter
        # below matches on either, and duplicates are harmless (a task matching
        # both forms of the same arc still yields one arc).
        emitted = set()
        m = arc_id_re.search(head)
        if m:
            tag = m.group(1).strip().strip('\"').strip(chr(39))
            if tag and tag != 'null':
                emitted.add(tag)
        mt = arc_tag_re.search(head)
        if mt:
            emitted.add(mt.group(1).strip())
        for tag in emitted:
            print(f'{path}\t{tag}')
" 2>/dev/null)

    # T-4623: ONE history walk for every arc. The per-arc `git log --since -- <tasks>` below
    # walked the whole window once per in-progress arc (17 arcs x ~3,000 commits = ~50s of
    # the pre-push budget on a loaded host). The set of task paths any commit in the window
    # touched answers the same question for every arc. --no-renames lists both sides of an
    # active->completed move, as the pathspec form matched either side.
    recent_task_paths=$'\n'$(git -C "$PROJECT_ROOT" log --since="${stale_arc_threshold}.days.ago" \
                                  --format= --name-only --no-renames --relative -- .tasks 2>/dev/null \
                              | sort -u)$'\n'

    for af in "$PROJECT_ROOT/.context/arcs"/*.yaml; do
        [ -f "$af" ] || continue

        status_val=$(awk -F': ' '/^status:/ {sub(/^status:[[:space:]]*/, ""); print; exit}' "$af" \
                     | tr -d ' "' | head -c 32)
        [ "$status_val" = "in-progress" ] || continue
        # T-5313: a standing arc (standing: true, e.g. the risk arc) never closes
        # and is quiet between mitigation tasks by design — not stale.
        grep -qE '^standing:[[:space:]]*true[[:space:]]*(#.*)?$' "$af" && continue

        arc_numeric=$(awk -F': ' '/^id:/ {sub(/^id:[[:space:]]*/, ""); print; exit}' "$af" \
                      | tr -d ' "' | head -c 32)
        arc_slug=$(awk -F': ' '/^slug:/ {sub(/^slug:[[:space:]]*/, ""); print; exit}' "$af" \
                   | tr -d ' "' | head -c 64)
        [ -z "$arc_slug" ] && arc_slug=$(basename "$af" .yaml)

        # T-2298: filter pre-computed map by this arc's slug or arc-NNN id —
        # was per-task awk fork (one awk per task per arc). Now in-memory only.
        matching_tasks=()
        seen_paths=" "
        while IFS=$'\t' read -r tp ttag; do
            [ -z "$tp" ] && continue
            if [ "$ttag" = "$arc_slug" ] || [ "$ttag" = "$arc_numeric" ]; then
                # T-2970: a task may declare membership via BOTH arc_id: and the
                # legacy arc:<slug> tag, emitting two rows. Dedupe by path so the
                # "(N task(s) in arc)" count matches `fw arc list`.
                case "$seen_paths" in *" $tp "*) continue;; esac
                seen_paths="${seen_paths}${tp} "
                matching_tasks+=("$tp")
            fi
        done <<< "$task_arc_map"

        # Zero-population arcs can't be assessed for staleness — skip.
        #
        # T-2970: this skip is a reasoned EXCLUSION (staleness is not a
        # meaningful question for an arc with no constituents), and it used to
        # double as a HOLE — arcs whose tasks the map could not read landed here
        # too, indistinguishable. The union above closes the hole; the exclusion
        # stands. The PASS line below now reports the assessed count so the two
        # can never silently merge again.
        [ "${#matching_tasks[@]}" -eq 0 ] && continue

        arcs_checked_for_staleness=$((arcs_checked_for_staleness + 1))

        # Any commit since the threshold touching any matching task → fresh.
        recent=""
        for tp in "${matching_tasks[@]}"; do
            case "$recent_task_paths" in *$'\n'"${tp#"$PROJECT_ROOT"/}"$'\n'*) recent=1; break;; esac
        done

        if [ -z "$recent" ]; then
            warn "Arc '$arc_slug' has no task commits in the last ${stale_arc_threshold} days (${#matching_tasks[@]} task(s) in arc)" \
                 "Arc is in-progress but its constituent tasks show no recent git activity — may have stalled" \
                 "Either close/abandon the arc via 'fw arc close' or run 'fw task update T-XXX --last-update \$(date -u +%FT%TZ)' on a relevant task. Configurable via FW_STALE_ARC_DAYS (default 30)."
            stale_arc_count=$((stale_arc_count + 1))
        fi
    done
fi
if [ "$stale_arc_count" -eq 0 ]; then
    # T-2970: name the ASSESSED count, not "all". The previous wording ("All N
    # in-progress arc(s) ...") read as total coverage while N was whatever the
    # membership map happened to see — a census over survivors. Stating the
    # denominator is what makes a future shortfall visible. T-3105 moved the
    # census onto the shared verb, which also turns the previously-silent
    # zero-population case into a WARN instead of no line at all.
    pass_over "$arcs_checked_for_staleness" "in-progress arc(s) with constituents" \
         "All assessed arcs had task commits within ${stale_arc_threshold} days" \
         "" "No in-progress arc has any constituent task — either .context/arcs/ holds no in-progress entries, or the arc_id:/arc: tag join is resolving to nothing"
fi

# T-2969: draft arc with all constituents complete. `fw arc close` requires
# `in-progress` (lib/arc.sh:665), so an arc left in `draft` whose constituent
# tasks are all work-completed has no path to closure and nothing reports
# it — the stale-arc check above is silent on draft arcs BY DESIGN (right
# question, wrong population: draft-with-no-activity is backlog, not stall),
# and the close refusal itself names no remedy. Reuses task_arc_map computed
# above (same membership union: arc_id: + legacy arc:<slug> tag).
draft_complete_count=0
if [ -d "$PROJECT_ROOT/.context/arcs" ] && [ -n "${task_arc_map:-}" ]; then
    for af in "$PROJECT_ROOT/.context/arcs"/*.yaml; do
        [ -f "$af" ] || continue

        status_val=$(awk -F': ' '/^status:/ {sub(/^status:[[:space:]]*/, ""); print; exit}' "$af" \
                     | tr -d ' "' | head -c 32)
        [ "$status_val" = "draft" ] || continue

        arc_numeric=$(awk -F': ' '/^id:/ {sub(/^id:[[:space:]]*/, ""); print; exit}' "$af" \
                      | tr -d ' "' | head -c 32)
        arc_slug=$(awk -F': ' '/^slug:/ {sub(/^slug:[[:space:]]*/, ""); print; exit}' "$af" \
                   | tr -d ' "' | head -c 64)
        [ -z "$arc_slug" ] && arc_slug=$(basename "$af" .yaml)

        matching_tasks=()
        seen_paths=" "
        while IFS=$'\t' read -r tp ttag; do
            [ -z "$tp" ] && continue
            if [ "$ttag" = "$arc_slug" ] || [ "$ttag" = "$arc_numeric" ]; then
                case "$seen_paths" in *" $tp "*) continue;; esac
                seen_paths="${seen_paths}${tp} "
                matching_tasks+=("$tp")
            fi
        done <<< "$task_arc_map"

        # Zero-population draft arcs don't warn: 0/0 is vacuously "all
        # complete", which would fire on every empty draft arc — the
        # always-answers shape this whole class exists to avoid.
        [ "${#matching_tasks[@]}" -eq 0 ] && continue

        all_complete=1
        for tp in "${matching_tasks[@]}"; do
            case "$tp" in
                */completed/*) ;;
                *) all_complete=0; break ;;
            esac
        done

        if [ "$all_complete" -eq 1 ]; then
            warn "Arc '$arc_slug' is draft with all ${#matching_tasks[@]} constituent task(s) work-completed" \
                 "Draft arcs can't be closed directly ('fw arc close' requires in-progress) — this arc's work is finished but there's no path out of draft" \
                 "Run 'fw arc start $arc_slug' to move it to in-progress, then close via Watchtower (/arcs/$arc_slug/close)"
            draft_complete_count=$((draft_complete_count + 1))
        fi
    done
fi

# T-2169 (T-NEW-C, value-drivers v3 follow-up): retire_when advisory.
# For each ACTIVE free_driver in policy/value-drivers.yaml that has retire_when:
# text, run a per-driver recognition heuristic against the corpus. WARN when
# the heuristic says "looks recognisably met"; INFO when retire_when text is
# present but no dedicated heuristic exists (manual review). WARN-only, never
# blocks. One WARN per driver per run (de-duped by construction). Modelled on
# T-1855 stale-arc. Silence with FW_RETIRE_WHEN_ADVISORY=0.
if [ "${FW_RETIRE_WHEN_ADVISORY:-1}" != "0" ] \
   && [ -f "$PROJECT_ROOT/policy/value-drivers.yaml" ] \
   && command -v python3 >/dev/null 2>&1; then
    retire_when_findings=$(python3 - "$PROJECT_ROOT" "$FRAMEWORK_ROOT" <<'PY' 2>/dev/null
import sys, os, glob, subprocess, time
try:
    import yaml
except ImportError:
    sys.exit(0)

project_root = sys.argv[1]
framework_root = sys.argv[2]
vd_path = os.path.join(project_root, "policy", "value-drivers.yaml")
try:
    with open(vd_path) as fh:
        vd = yaml.safe_load(fh) or {}
except Exception:
    sys.exit(0)

# Active free drivers only — commented-out (candidate) entries don't appear in
# the parsed dict, so they're skipped by construction.
free = vd.get("free_drivers") or []

def recall_signals():
    """F-RECALL retire_when: 4 sub-criteria (a,b,c,d) — return count present."""
    s = 0
    # (a) positive-reinforcement / happiness capture in last 30d
    try:
        out = subprocess.check_output(
            ["git", "-C", project_root, "log",
             "--grep=positive-reinforcement", "--grep=happiness",
             "--since=30.days.ago", "--format=%H", "-n", "1"],
            stderr=subprocess.DEVNULL, text=True, timeout=5)
        if out.strip():
            s += 1
    except Exception:
        pass
    # (b) preference index file — among tracked files only (T-4891): a recursive
    # glob over a home-directory root never finished and held every pre-push.
    try:
        sys.path.insert(0, os.path.join(framework_root, "lib"))
        from tracked_files import find_named
        if find_named(project_root, ("preference-index.yaml", "preferences.yaml")):
            s += 1
    except Exception:
        pass
    # (c) auto-sync code in agents/ or lib/
    try:
        for d in ("agents", "lib"):
            dpath = os.path.join(project_root, d)
            if not os.path.isdir(dpath):
                continue
            out = subprocess.check_output(
                ["grep", "-rlE", "auto-sync|CLAUDE-sync", dpath],
                stderr=subprocess.DEVNULL, text=True, timeout=5)
            if out.strip():
                s += 1
                break
    except Exception:
        pass
    # (d) durable reflection log mtime within last 7 days
    refl_dir = os.path.join(project_root, ".context")
    if os.path.isdir(refl_dir):
        cutoff = time.time() - 7 * 86400
        hit = False
        for root, _, files in os.walk(refl_dir):
            for f in files:
                if "reflection" in f.lower() and f.endswith(".yaml"):
                    try:
                        if os.path.getmtime(os.path.join(root, f)) > cutoff:
                            hit = True
                            break
                    except OSError:
                        pass
            if hit:
                break
        if hit:
            s += 1
    return s

def orch_signal():
    """F-ORCH retire_when: T-1643 cleanly completed OR G-064 closed."""
    # (a) T-1643 in completed/ without partial-complete marker
    for tf in glob.glob(os.path.join(project_root, ".tasks", "completed", "T-1643*.md")):
        try:
            with open(tf) as fh:
                body = fh.read()
            if "partial-complete" not in body and "[REVIEW]" not in body:
                return True
        except Exception:
            pass
    # (b) G-064 closed in concerns.yaml
    cpath = os.path.join(project_root, ".context", "project", "concerns.yaml")
    if os.path.isfile(cpath):
        try:
            with open(cpath) as fh:
                c = yaml.safe_load(fh) or {}
            entries = c.get("concerns") or c.get("entries") or []
            if isinstance(entries, dict):
                entries = list(entries.values())
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                if entry.get("id") == "G-064" and entry.get("status") == "closed":
                    return True
        except Exception:
            pass
    return False

seen = set()
for drv in free:
    if not isinstance(drv, dict):
        continue
    drv_id = drv.get("id")
    rw = drv.get("retire_when")
    if not drv_id or not rw or not str(rw).strip():
        continue
    if drv_id in seen:  # WARN-cap safety
        continue
    seen.add(drv_id)
    if drv_id == "F-RECALL":
        s = recall_signals()
        if s >= 4:
            print(f"WARN|{drv_id}|retire_when condition appears met ({s}/4 signals) — review whether to retire|")
    elif drv_id == "F-ORCH":
        if orch_signal():
            print(f"WARN|{drv_id}|retire_when condition appears met (T-1643 completed cleanly OR G-064 closed) — review whether to retire|")
    else:
        print(f"INFO|{drv_id}|retire_when text present, no recognition heuristic — manual review|")
PY
)
    retire_warn=0
    retire_info=0
    while IFS='|' read -r rw_level rw_drv rw_msg rw_ctx; do
        [ -z "$rw_level" ] && continue
        case "$rw_level" in
            WARN)
                warn "free driver $rw_drv: $rw_msg" \
                     "Retire-when text in policy/value-drivers.yaml appears recognisably satisfied${rw_ctx:+ — $rw_ctx}" \
                     "Review the driver; if truly retired, comment it out or move to candidates section. Silence with FW_RETIRE_WHEN_ADVISORY=0."
                retire_warn=$((retire_warn + 1))
                ;;
            INFO)
                info "free driver $rw_drv: $rw_msg"
                retire_info=$((retire_info + 1))
                ;;
        esac
    done <<<"$retire_when_findings"
fi

# T-1927 (T-NEW-11, arc-006): per-driver coherence audit.
# WARN when an arc claims a driver is important (weight ≥ BVP_COHERENCE_ARC_MIN
# OR arc bvp_scores[Dn] ≥ BVP_COHERENCE_ARC_MIN) but ≥ BVP_COHERENCE_FRACTION of
# its constituent tasks score that driver ≤ BVP_COHERENCE_TASK_MAX.
#
# Per-driver, NOT aggregated (D3 rejected aggregation). Non-blocking — coherence
# WARNs are signal, not failure; the compliance section still drives exit codes.
#
# Thresholds (handoff §7 M4): arc-claims ≥4, task-scores ≤1, fraction ≥0.7.
# Configurable via env vars; defaults applied if unset.
BVP_COHERENCE_ARC_MIN="${BVP_COHERENCE_ARC_MIN:-4}"
BVP_COHERENCE_TASK_MAX="${BVP_COHERENCE_TASK_MAX:-1}"
BVP_COHERENCE_FRACTION="${BVP_COHERENCE_FRACTION:-0.7}"

# Run a python pass that enumerates in-progress arcs, reads their scoped_drivers
# and bvp_scores, walks constituent tasks via arc_id (post-T-1850 single source
# of truth), and emits one line per mismatched driver: "ARC|DRIVER|N_LOW|N_TOTAL".
bvp_coherence_findings=$(python3 - "$PROJECT_ROOT" "$BVP_COHERENCE_ARC_MIN" "$BVP_COHERENCE_TASK_MAX" "$BVP_COHERENCE_FRACTION" <<'PY' 2>/dev/null
import sys, re, glob, yaml
from pathlib import Path

PROJECT_ROOT = Path(sys.argv[1])
ARC_MIN = int(sys.argv[2])
TASK_MAX = int(sys.argv[3])
FRACTION = float(sys.argv[4])

_FM_RE = re.compile(r'^---\n(.*?)\n---', re.S)

# T-4375: each task's frontmatter is parsed once per run, not once per arc driver.
# Pure-python YAML over ~4,400 task files was ~40 s of the pre-push audit.
_FM_CACHE = {}

def _frontmatter(path):
    """Parsed frontmatter dict, or None (unreadable / no frontmatter / bad YAML)."""
    if path in _FM_CACHE:
        return _FM_CACHE[path]
    fm = None
    try:
        text = path.read_text()
    except Exception:
        text = None
    m = _FM_RE.match(text) if text is not None else None
    if m:
        try:
            fm = yaml.safe_load(m.group(1)) or {}
        except yaml.YAMLError:
            fm = None
    _FM_CACHE[path] = fm
    return fm

# A frontmatter whose only `arc_id` mentions sit on comment lines (the template's
# `# arc_id:` hint) has no arc_id key: skip parsing it for the index.
_ARC_ID_LINE_RE = re.compile(r'^(?![ \t]*#).*arc_id', re.M)

def task_score(path, driver_id):
    """Return int score for driver_id from task frontmatter, or None if absent."""
    fm = _frontmatter(path)
    if fm is None:
        return None
    scores = fm.get('bvp_scores') or {}
    if not isinstance(scores, dict):
        return None
    return scores.get(driver_id)

arcs_dir = PROJECT_ROOT / '.context' / 'arcs'
if not arcs_dir.is_dir():
    sys.exit(0)

# Index task files by their `arc_id:` frontmatter value.
tasks_by_arc = {}
for sub in ('active', 'completed'):
    for p in (PROJECT_ROOT / '.tasks' / sub).glob('T-*.md'):
        if p.name.startswith('T-Test-'):  # T-2228 (T-2225 Slice 3): skip test sentinels
            continue
        try:
            text = p.read_text()
        except Exception:
            continue
        m = _FM_RE.match(text)
        if not m:
            continue
        if not _ARC_ID_LINE_RE.search(m.group(1)):
            continue
        fm = _frontmatter(p)
        if fm is None:
            continue
        arc_id = fm.get('arc_id')
        if not arc_id:
            continue
        tasks_by_arc.setdefault(arc_id, []).append(p)

for arc_path in sorted(arcs_dir.glob('*.yaml')):
    try:
        arc = yaml.safe_load(arc_path.read_text()) or {}
    except yaml.YAMLError:
        continue
    if arc.get('status') != 'in-progress':
        continue
    slug = arc.get('slug') or arc_path.stem
    arc_nnn = arc.get('id')

    # Collect drivers the arc "claims" as important.
    claims = {}  # driver_id → asserted_value (arc-side)
    for sd in (arc.get('scoped_drivers') or []):
        try:
            w = int(sd.get('weight', 0))
        except (TypeError, ValueError):
            continue
        if w >= ARC_MIN:
            claims[sd.get('name', '?')] = w
    arc_bvp = arc.get('bvp_scores') or {}
    if isinstance(arc_bvp, dict):
        for did, val in arc_bvp.items():
            try:
                v = int(val)
            except (TypeError, ValueError):
                continue
            if v >= ARC_MIN:
                claims[did] = v

    if not claims:
        continue

    # Constituents — search by either slug or arc-NNN form per T-1849.
    constituents = list(tasks_by_arc.get(slug, []))
    if arc_nnn:
        constituents += list(tasks_by_arc.get(arc_nnn, []))
    constituents = list(set(constituents))
    if not constituents:
        continue

    for driver_id, claim_val in claims.items():
        scores = []
        for p in constituents:
            s = task_score(p, driver_id)
            if s is None:
                continue
            scores.append(int(s))
        if not scores:
            continue
        n_low = sum(1 for s in scores if s <= TASK_MAX)
        n_total = len(scores)
        if n_total == 0:
            continue
        frac = n_low / n_total
        if frac >= FRACTION:
            print(f"{slug}|{driver_id}|{claim_val}|{n_low}|{n_total}|{frac:.2f}")
PY
)

if [ -n "$bvp_coherence_findings" ]; then
    while IFS='|' read -r c_arc c_driver c_val c_low c_total c_frac; do
        warn "BVP coherence: arc ${c_arc} claims ${c_driver}=${c_val} but tasks don't support it (${c_low} of ${c_total} constituents score ${c_driver} ≤ ${BVP_COHERENCE_TASK_MAX}, ${c_frac} of fraction threshold ${BVP_COHERENCE_FRACTION})" \
             "Per-driver coherence check (T-1927, M4)" \
             "Either revise the arc claim (fw arc approve-driver / adjust bvp_scores) or revise the rubric (R2 detection — systematic single-driver warnings indicate rubric bias, not arc mis-scoring)"
    done <<< "$bvp_coherence_findings"
fi

# T-1881 (T-NEW-16, arc-grooming): ctl-arc-tag-only-pattern.
# After T-1880 consolidation, inline `grep ... arc:<slug>` legacy-tag scans
# are forbidden outside the canonical helpers. Any NEW occurrence in
# consumer code is silent-corpus #3 in waiting — a site reinventing the
# scan and missing the `arc_id` half of the union (L-397).
#
# Whitelist: lib/arc_membership.{sh,py} (canonical), lib/arc.sh (legacy
# wrappers kept as thin shims), lib/migrations/ (one-shot migration),
# tests/, docs/, .fabric/, .context/ (out-of-scope surfaces).
#
# Scope: lib/, web/, agents/, bin/, tools/ — source code paths.
# Failure mode: FAIL (not WARN) — silent corpora are the exact class
# this check exists to prevent.
arc_tag_only_violations=0
arc_tag_only_evidence=""
# Pattern: `grep` invocations targeting `arc:<slug>` (legacy tag form)
# in either `tags: [...]` or as a raw pattern argument. Excludes
# `current_arc:` and `arc_id:` which are different namespaces.
arc_tag_only_pattern='grep[^|]*"\^?tags:.*arc:|grep[^|]*arc:[A-Za-z0-9_-]'
# T-3105: count the files the scan actually walks. A grep that matches nothing
# and a grep that walked nothing print the same "no violations" line otherwise.
arc_tag_only_scanned=0
for scan_dir in lib web agents bin tools; do
    [ -d "$PROJECT_ROOT/$scan_dir" ] || continue
    arc_tag_only_scanned=$((arc_tag_only_scanned + $(find "$PROJECT_ROOT/$scan_dir" \
        \( -name '*.sh' -o -name '*.py' -o -name '*.bash' \) -type f 2>/dev/null | wc -l)))
    while IFS= read -r hit; do
        [ -z "$hit" ] && continue
        # Allowlist by path prefix.
        case "$hit" in
            *lib/arc_membership.sh:*|*lib/arc_membership.py:*) continue ;;
            *lib/arc.sh:*) continue ;;
            *lib/migrations/*) continue ;;
            *tests/*|*docs/*|*.fabric/*|*.context/*) continue ;;
        esac
        arc_tag_only_violations=$((arc_tag_only_violations + 1))
        arc_tag_only_evidence="$arc_tag_only_evidence$hit\n"
    done < <(grep -RnE "$arc_tag_only_pattern" \
                   --include='*.sh' --include='*.py' --include='*.bash' \
                   "$PROJECT_ROOT/$scan_dir" 2>/dev/null || true)
done
if [ "$arc_tag_only_violations" -eq 0 ]; then
    pass_over "$arc_tag_only_scanned" "source file(s) under lib/ web/ agents/ bin/ tools/" \
         "No inline arc:<slug> tag-only scans outside canonical lib (T-1881)" \
         "" "The scan walked no files — check that lib/ web/ agents/ bin/ tools/ exist under PROJECT_ROOT"
else
    fail "Found $arc_tag_only_violations inline arc:<slug> tag-only scan(s) outside canonical lib" \
         "$(printf '%b' "$arc_tag_only_evidence" | head -5)" \
         "Migrate to lib/arc_membership.{sh,py} (arc_tasks_for / scan_tasks_by_arc_membership). See T-1880 for pattern. Silent-corpus risk class L-397."
fi

# T-3516 (OBS-546): ctl-arc-membership-python-import.
# The check above requires the literal token `grep`, so it is blind to a
# Python file that re-derives arc membership without ever calling grep — a
# silent-corpus risk in exactly the language the shell-pattern check cannot
# see (T-3503 measured this live: two Python copies of arc membership both
# drifted wrong while the check above reported PASS in the same run).
#
# Inverted design (allowlist of DIRECT derivation, not blocklist of
# reinvention text): a blocklist of "bad regexes" is unbounded per language
# ("the set of ways to write a regex is not finite" — this task's own
# framing); an allowlist of files permitted to derive membership directly is
# finite. So: any Python file outside the allowlist that (a) iterates the
# task corpus (`.tasks/active` / `.tasks/completed` / a `T-*.md` glob) AND
# (b) references `arc_id` WITHIN 60 LINES of that iteration, and does NOT
# import the canonical helper, is a reinvention candidate.
#
# Comments are stripped (tokenize COMMENT tokens only — never strings, so a
# real `row["arc_id"]` access still counts) before matching, so a comment
# that merely NAMES the pattern does not trip the check — the exact class
# that broke a T-3502 verification line on a correct tree. The 60-line
# window (not file-wide co-occurrence) excludes large multi-purpose files
# that iterate the corpus in one function and resolve an unrelated arc_id
# in a different, distant function (measured false-positive risk on this
# corpus: agents/termlink/bvp-estimator/estimator.py, >1000 lines apart).
#
# Allowlist: lib/arc_membership.py (canonical), lib/migrations/ (one-shot
# migration), tests/, docs/, .fabric/, .context/ (out-of-scope surfaces).
# Scope: lib/, web/, agents/, bin/, tools/ — *.py only (shell reinvention is
# still caught by the grep-token check above; this is the Python half).
# Failure mode: FAIL — same class, same severity as T-1881.
if command -v python3 >/dev/null 2>&1; then
    arc_py_import_findings=$(python3 - "$PROJECT_ROOT" <<'PY'
import io
import re
import sys
import tokenize
from pathlib import Path

root = Path(sys.argv[1])
scan_dirs = ["lib", "web", "agents", "bin", "tools"]
allow_prefixes = ("lib/arc_membership.py", "lib/migrations/")
allow_infixes = ("/tests/", "/docs/", "/.fabric/", "/.context/")

corpus_iter_re = re.compile(
    r"""\.tasks[/'"]\s*/?\s*['"]?(active|completed)|glob\(\s*['"]T-\*\.md['"]"""
)
arc_id_re = re.compile(r"arc_id")
import_re = re.compile(
    r"(?:from\s+(?:lib\.)?arc_membership\s+import)|(?:import\s+(?:lib\.)?arc_membership\b)"
)
WINDOW = 60

scanned = 0
findings = []
for d in scan_dirs:
    base = root / d
    if not base.is_dir():
        continue
    for path in sorted(base.rglob("*.py")):
        rel = str(path.relative_to(root))
        if rel.startswith(allow_prefixes):
            continue
        if any(inf in ("/" + rel + "/") for inf in allow_infixes):
            continue
        scanned += 1
        try:
            src = path.read_text(errors="replace")
        except OSError:
            continue
        lines = src.splitlines()
        try:
            for tok in tokenize.generate_tokens(io.StringIO(src).readline):
                if tok.type == tokenize.COMMENT:
                    r, c = tok.start[0] - 1, tok.start[1]
                    if 0 <= r < len(lines):
                        lines[r] = lines[r][:c]
        except tokenize.TokenError:
            pass

        if import_re.search("\n".join(lines)):
            continue  # delegates — compliant regardless of local text

        iter_lines = [i for i, l in enumerate(lines) if corpus_iter_re.search(l)]
        if not iter_lines:
            continue
        arc_lines = [i for i, l in enumerate(lines) if arc_id_re.search(l)]
        if not arc_lines:
            continue
        for il in iter_lines:
            for al in arc_lines:
                if abs(il - al) <= WINDOW:
                    findings.append(f"{rel}:{il + 1}~{al + 1}")
                    break
            else:
                continue
            break

print(f"scanned={scanned}")
for f in findings:
    print("FINDING " + f)
PY
)
    arc_py_import_scanned=$(printf '%s\n' "$arc_py_import_findings" | grep '^scanned=' | cut -d= -f2)
    arc_py_import_evidence=$(printf '%s\n' "$arc_py_import_findings" | grep '^FINDING ' | sed 's/^FINDING //')
    arc_py_import_violations=0
    [ -n "$arc_py_import_evidence" ] && arc_py_import_violations=$(printf '%s\n' "$arc_py_import_evidence" | grep -c .)
    if [ "$arc_py_import_violations" -eq 0 ]; then
        pass_over "${arc_py_import_scanned:-0}" "Python file(s) under lib/ web/ agents/ bin/ tools/" \
             "No Python arc-membership derivation outside canonical import (T-3516, OBS-546)" \
             "" "The scan walked no files — check that lib/ web/ agents/ bin/ tools/ exist under PROJECT_ROOT"
    else
        fail "Found $arc_py_import_violations Python arc-membership derivation site(s) not importing the canonical helper" \
             "$(printf '%s\n' "$arc_py_import_evidence" | head -5)" \
             "Import from lib.arc_membership (scan_tasks_by_arc_membership / task_dict_in_arc / task_has_arc_membership) instead of re-deriving. See T-1880/T-3516."
    fi
fi

# T-2648 (OBS-097, 832's G-004 class): split-root asset-resolution lint.
# Framework-owned dirs (lib/ agents/ policy/ bin/ web/) resolved via
# PROJECT_ROOT are invisible bugs in this repo (roots coincide) but break
# every split-root consumer — the failing path structurally cannot fire
# where the code is developed (same class as OBS-096 / T-1633). Origin:
# T-2645 fixed 3 sys.path sites 832 reported; T-2648 calibration found 5
# more live (designer pin, 3× bin/fw subprocess paths, agents/ dir read).
# Scope: Python under web/ and lib/ (shell uses different resolution
# idioms — follow-up scope, see OBS-097). Correct resolution is
# FRAMEWORK_ROOT (web/shared.py) or Path(__file__)-derived in lib/.
#
# Semantic allowlist (NOT path-prefix): lines referencing the two
# per-project policy INSTANCE files (value-drivers.yaml,
# bvp-scoring-rubric.md — seeded from the framework template by
# `fw bvp driver --init`, T-2229) are legitimate PROJECT_ROOT reads;
# parity with lib/bvp.sh's own PROJECT_ROOT resolution. A site may also
# carry an inline `OBS-097-allow:` annotation WITH a stated reason —
# for surfaces that are PROJECT_ROOT-relative end-to-end where a lone
# resolution flip would make things worse (e.g. core.py /project listing,
# whose relative_to+serving pair both assume PROJECT_ROOT).
# Failure mode: FAIL — this exact class shipped a dead /review queue to
# a consumer (832 rail 253) and two silently-dead surfaces.
splitroot_violations=0
splitroot_evidence=""
splitroot_pattern='PROJECT_ROOT[[:space:]]*/[[:space:]]*["'\''](lib|agents|policy|bin|web)["'\'']'
# T-3105: population = the Python files this scan walks (see arc_tag_only above).
splitroot_scanned=0
if _audit_framework_source_only "No PROJECT_ROOT resolution of framework-owned assets"; then
for scan_dir in web lib; do
    [ -d "$PROJECT_ROOT/$scan_dir" ] || continue
    splitroot_scanned=$((splitroot_scanned + $(find "$PROJECT_ROOT/$scan_dir" -name '*.py' -type f 2>/dev/null | wc -l)))
    while IFS= read -r hit; do
        [ -z "$hit" ] && continue
        case "$hit" in
            # Per-project policy instances (T-2229 --init model).
            # value-drivers*.yaml also covers named driver sets
            # (policy/value-drivers-<name>.yaml, T-4984): set files are per
            # project, so FRAMEWORK_ROOT would be the wrong root for them.
            *value-drivers*.yaml*|*bvp-scoring-rubric.md*) continue ;;
            # Explicit annotated exemption (must carry a reason in-source).
            *OBS-097-allow:*) continue ;;
            *tests/*|*docs/*) continue ;;
        esac
        splitroot_violations=$((splitroot_violations + 1))
        splitroot_evidence="$splitroot_evidence$hit\n"
    done < <(grep -RnE "$splitroot_pattern" --include='*.py' \
                   "$PROJECT_ROOT/$scan_dir" 2>/dev/null || true)
done
if [ "$splitroot_violations" -eq 0 ]; then
    pass_over "$splitroot_scanned" "Python file(s) under web/ + lib/" \
         "No PROJECT_ROOT resolution of framework-owned assets (T-2648, OBS-097)" \
         "" "The scan walked no .py files under web/ or lib/ — the OBS-097 rail asserted nothing this run"
else
    fail "Found $splitroot_violations PROJECT_ROOT resolution(s) of framework-owned assets (breaks split-root consumers)" \
         "$(printf '%b' "$splitroot_evidence" | head -5)" \
         "Resolve via FRAMEWORK_ROOT (web/shared.py) or Path(__file__)-derived root in lib/. If the file is genuinely per-project state, extend the allowlist in this check WITH a stated reason. See OBS-097 / T-2645 / T-2648."
fi
fi  # framework-repo only (T-5788)

# T-1975 (L-417 prevention): stale-slice-reference scan.
# When a slice ships, satellite text/tests referencing "ship in T-NNNN"
# become stale and contradict reality. Origin: T-1971/T-1972/T-1973/T-1974
# cluster in BVP arc — 4 instances landed in 20 min, all the same pattern:
# substrate evolved, satellite didn't follow. This check scans source
# surfaces for two phrasings of the anti-pattern and flags references
# whose T-NNNN already lives in .tasks/completed/. WARN (not FAIL) until
# FP rate is measured.
#
# Pattern 1: "ship | ships | shipping in T-NNNN" (forecast — present/future)
# Pattern 2: "once (that )?slice ships"
# Past-tense "shipped in T-NNNN" is intentionally NOT matched — that's a
# historical reference (correct documentation), not a stale forecast.
#
# Scope: web/templates, web/blueprints, lib (source-of-truth surfaces).
# Allowlist: tests/, docs/, .fabric/, .context/, .tasks/, audit.sh itself.
stale_slice_count=0
stale_slice_evidence=""
# T-3105: population = the files this scan walks (see arc_tag_only above).
stale_slice_scanned=0
if _audit_framework_source_only "No stale-slice-references"; then
for scan_dir in web/templates web/blueprints lib; do
    [ -d "$PROJECT_ROOT/$scan_dir" ] || continue
    stale_slice_scanned=$((stale_slice_scanned + $(find "$PROJECT_ROOT/$scan_dir" \
        \( -name '*.html' -o -name '*.py' -o -name '*.sh' \) -type f 2>/dev/null | wc -l)))
    while IFS= read -r hit; do
        [ -z "$hit" ] && continue
        # Allowlist (out-of-scope or self-referential)
        case "$hit" in
            *agents/audit/audit.sh:*) continue ;;
            *tests/*|*docs/*|*.fabric/*|*.context/*|*.tasks/*) continue ;;
        esac
        # Extract T-NNNN from the matched line.
        t_id=$(echo "$hit" | grep -oE 'T-[0-9]{2,5}' | head -1)
        if [ -n "$t_id" ]; then
            # Only flag if T-NNNN resolves to a completed task.
            if ls "$PROJECT_ROOT/.tasks/completed/${t_id}-"*.md >/dev/null 2>&1; then
                stale_slice_count=$((stale_slice_count + 1))
                stale_slice_evidence="$stale_slice_evidence$hit\n"
            fi
        else
            # "once (that )?slice ships" — no T-NNNN to verify; always flag.
            stale_slice_count=$((stale_slice_count + 1))
            stale_slice_evidence="$stale_slice_evidence$hit\n"
        fi
    done < <(grep -RniE '(\<ship\>|\<ships\>|\<shipping\>)[[:space:]]+in[[:space:]]+T-[0-9]{2,5}|once[[:space:]]+(that[[:space:]]+)?slice[[:space:]]+ships?' \
                   --include='*.html' --include='*.py' --include='*.sh' \
                   "$PROJECT_ROOT/$scan_dir" 2>/dev/null || true)
done
if [ "$stale_slice_count" -eq 0 ]; then
    pass_over "$stale_slice_scanned" "file(s) under web/templates web/blueprints lib" \
         "No stale-slice-references (L-417)" \
         "" "The scan walked no files — the L-417 rail asserted nothing this run"
else
    warn "Found $stale_slice_count stale-slice-reference(s) — satellite text references a completed task as if still pending" \
         "$(printf '%b' "$stale_slice_evidence" | head -5)" \
         "Update the satellite to describe the live behaviour (origin: L-417, T-1971/T-1972/T-1973/T-1974)"
fi
fi  # framework-repo only (T-5788)

# T-2096 (OBS-036, sibling to L-417/T-1975): GO-scope-not-propagated scan.
# Forwards-pointing companion to the L-417 detector above. L-417 catches
# satellite text claiming "ships in T-NNNN" where T-NNNN is already
# completed (backwards staleness). This detector catches the inverse: a
# completed inception that recorded a GO and then propagated nothing — no
# related_tasks:, nobody back-referencing it, no build task declaring it via
# unlocks_inception_decision:. The GO scope was approved but never became
# work; humans following the breadcrumbs find a dead-end.
# Origin: T-2078 (May-29) — Recommendation said "V1 build slices (filed on GO)"
# but related_tasks: [] and the V1-a/b/c/d slices did not exist until T-2091's
# G-052 sweep backfilled them as T-2092..T-2095. WARN (not FAIL): a finding is
# "somebody should triage this", and the standing backlog is pre-existing debt,
# not a regression.
#
# T-3099: the candidate gate is STRUCTURAL. It was a regex over prose --
#   CLAIM_RE = r'filed on GO|sub-tasks (filed|created)|build slices (filed|created)
#               |child tasks (filed|spun off)'
# -- which measured 2 matches across 444 completed inceptions, 0 of which
# survived the related_tasks filter. The candidate set was empty by
# construction, so every PASS this check ever printed was vacuous. A rail keyed
# to how an author phrased a promise is silent exactly when the author writes
# carefully: an inverse correlation with the thing being measured. T-2822 --
# whose unbuilt keystone slice kept the worktree class alive for two weeks past
# its own approval -- says "each is a separate build slice", which the regex
# does not match. See docs/reports/T-3097-worktree-rca.md IW-4.
# There is no vocabulary anywhere in the predicate now: GO recorded, no
# related_tasks, no back-reference, no unlocks_inception_decision.
#
# T-2298 (preserved): single python3 pre-scan, O(M+N). Pass 1 walks completed/
# once to find candidates; pass 2 walks active/+completed/ once to build the set
# of every task id referenced by a related_tasks: line or an
# unlocks_inception_decision: entry. The original per-candidate grep fan-out
# (~1500 completed tasks x 3-4 greps + a cross-file grep per survivor) took
# 30-60s wall-clock. Skips T-Test-* sentinels (T-2228 parity).
GO_SCOPE_REPORT_DIR="$AUDITS_DIR/go-scope-unpropagated"
mkdir -p "$GO_SCOPE_REPORT_DIR" 2>/dev/null || true
GO_SCOPE_REPORT_PATH="$GO_SCOPE_REPORT_DIR/LATEST.md"
go_scope_summary=$(python3 -c "
import os, re, sys

# T-5886: the recorded-GO predicate and the bare-link rule live in one place,
# shared with the write-time hook. An import failure yields no summary line,
# which is reported below as not evaluated.
sys.path.insert(0, os.path.join('$FRAMEWORK_ROOT', 'lib'))
from inception_decisions import GO_DECISION_RE as GO_RE, bare_link_error

project_root = '$PROJECT_ROOT'
report_path = '$GO_SCOPE_REPORT_PATH'
completed_dir = os.path.join(project_root, '.tasks', 'completed')
active_dir = os.path.join(project_root, '.tasks', 'active')

WORKFLOW_RE = re.compile(r'^workflow_type: inception\$', re.M)
EMPTY_RT_RE = re.compile(r'^related_tasks: \[\]', re.M)
HAS_RT_RE = re.compile(r'^related_tasks:', re.M)
ID_RE = re.compile(r'^(T-\d+)')
INLINE_RT_LINE_RE = re.compile(r'^related_tasks:.*\bT-\d+\b.*\$', re.M)
# Inline list form plus the indented block form both occur in the corpus.
UNLOCKS_RE = re.compile(r'^unlocks_inception_decision:.*(?:\n[ \t]+-.*)*', re.M)
TID_RE = re.compile(r'\bT-\d+\b')
# T-3469 classification inputs. A body-level mention is WEAKER evidence than a
# declared link, so it never removes a finding — it only labels one. The
# predicate above decides what is flagged; these decide how a flagged item is
# described. Origin OBS-535: the WARN's single count read as 185 abandoned
# decisions when the measured candidate set was 30.
ANY_WF_RE = re.compile(r'^workflow_type:\s*(\S+)\s*\$', re.M)
CREATED_RE = re.compile(r'^created:\s*(\S{10})', re.M)
FOLLOWER_TYPES = set(['build', 'refactor', 'test', 'decommission'])


def task_files(d):
    if not os.path.isdir(d):
        return
    try:
        names = sorted(os.listdir(d))
    except OSError:
        return
    for fn in names:
        if not (fn.startswith('T-') and fn.endswith('.md')):
            continue
        if fn.startswith('T-Test-'):
            continue
        path = os.path.join(d, fn)
        try:
            with open(path) as f:
                content = f.read()
        except Exception:
            continue
        m = ID_RE.match(fn)
        if not m:
            continue
        yield path, fn, m.group(1), content


def no_related_tasks(content):
    if EMPTY_RT_RE.search(content):
        return True
    return not HAS_RT_RE.search(content)


# Pass 1: walk completed/ once. Count the population actually examined, and
# collect the structural candidates.
total_inceptions = 0
go_inceptions = 0
candidates = []   # (t_id, path)
cand_content = {}  # T-5886: candidate id -> text, to judge bare links against
cand_created = {}  # T-3469: candidate id -> created date, for the at-or-after test
completed_cache = []
for path, fn, t_id, content in task_files(completed_dir):
    completed_cache.append((t_id, content))
    if not WORKFLOW_RE.search(content):
        continue
    total_inceptions += 1
    if not GO_RE.search(content):
        continue
    go_inceptions += 1
    if no_related_tasks(content):
        candidates.append((t_id, path))
        cand_content[t_id] = content
        cm = CREATED_RE.search(content)
        if cm:
            cand_created[t_id] = cm.group(1)

# Pass 2: walk active/ once and reuse the completed/ read from pass 1. Collect
# every task id referenced by a related_tasks: line or an
# unlocks_inception_decision: entry. Self-references do not count as
# propagation.
referenced = set()
bare_ok = {}   # T-5886: task id -> may a bare T-XXX entry link to it


def bare_link_counts(tid):
    # A bare entry covers an inception only when the validator would accept it:
    # against one that lists inception_decisions it does not say which decision
    # was built. Non-candidates are never findings, so they do not matter here.
    if tid not in bare_ok:
        text = cand_content.get(tid)
        bare_ok[tid] = text is not None and bare_link_error(tid, text) is None
    return bare_ok[tid]


def harvest(owner_id, content):
    for m in INLINE_RT_LINE_RE.finditer(content):
        for tm in TID_RE.finditer(m.group(0)):
            if tm.group(0) != owner_id:
                referenced.add(tm.group(0))
    for m in UNLOCKS_RE.finditer(content):
        for tm in TID_RE.finditer(m.group(0)):
            tid = tm.group(0)
            if tid == owner_id:
                continue
            with_id = m.group(0)[tm.end():tm.end() + 1] == ':'
            if with_id or bare_link_counts(tid):
                referenced.add(tid)


# T-3469: the same two walks also collect body-level followers, so classifying
# costs no extra IO. cand_ids is known from pass 1, so this can fold in here.
cand_ids = set(t_id for t_id, _ in candidates)
followers = {}   # inception id -> list of (follower_id, 'active'|'completed')


def collect_followers(owner_id, content, where):
    wm = ANY_WF_RE.search(content)
    if not wm or wm.group(1) not in FOLLOWER_TYPES:
        return
    cm = CREATED_RE.search(content)
    if not cm:
        return
    created = cm.group(1)
    for tm in set(TID_RE.findall(content)):
        if tm == owner_id or tm not in cand_ids:
            continue
        ic = cand_created.get(tm)
        # At-or-after only: a task filed BEFORE the inception cannot be the work
        # its GO approved, however much it mentions it.
        if ic and created >= ic:
            followers.setdefault(tm, []).append((owner_id, where))


for t_id, content in completed_cache:
    harvest(t_id, content)
    collect_followers(t_id, content, 'completed')
for path, fn, t_id, content in task_files(active_dir):
    harvest(t_id, content)
    collect_followers(t_id, content, 'active')

findings = [(t_id, path) for t_id, path in candidates if t_id not in referenced]


def tier_of(t_id):
    # linked-late | in-flight | candidate.
    # T-3562: these tiers are decided by a MENTION in a later task body, never by
    # a declared link, so none of them is evidence that anything was built. The
    # comment here used to say the other two tiers mean the work propagated;
    # that belief is how T-3475 (D-645 slice 1, GO 2026-09-25) sat unbuilt
    # under an in-flight label, because an unrelated estimator task mentioned it.
    # candidate = no later build-class task mentions it at all.
    # in-flight = mentioned by at least one task still in active/.
    # linked-late = mentioned only by completed tasks. Built: UNKNOWN.
    # NOTE: comments, not a docstring. This whole scan lives inside a
    # double-quoted 'python3 -c' string, so a triple-quoted docstring closes
    # the shell string and the rest of the function is handed to bash as
    # commands. Single quotes here on purpose: a backtick inside this block
    # would be command-substituted by bash at evaluation time (T-3086).
    fol = followers.get(t_id)
    if not fol:
        return 'candidate'
    if any(where == 'active' for _, where in fol):
        return 'in-flight'
    return 'linked-late'


tiers = dict((t_id, tier_of(t_id)) for t_id, _ in findings)
n_cand = sum(1 for v in tiers.values() if v == 'candidate')
n_flight = sum(1 for v in tiers.values() if v == 'in-flight')
n_linked = sum(1 for v in tiers.values() if v == 'linked-late')


def id_key(pair):
    return int(pair[0].split('-')[1])


findings.sort(key=id_key, reverse=True)

lines = []
lines.append('# GO-scope-not-propagated inceptions')
lines.append('')
lines.append('Generated by fw audit (T-2096, structural predicate since T-3099).')
lines.append('Read-only: no task is closed, no status changed, no box ticked.')
lines.append('')
lines.append('## Criterion (structural — no prose is consulted)')
lines.append('')
lines.append('A completed task qualifies when ALL of:')
lines.append('')
lines.append('1. workflow_type: inception')
lines.append('2. the ## Decision block records a GO')
lines.append('3. related_tasks: is empty or absent')
lines.append('4. no task in active/ or completed/ names it on a related_tasks: line')
lines.append('5. no task declares unlocks_inception_decision: pointing at it')
lines.append('   (T-XXX:decision-id, or a bare T-XXX when the inception lists no')
lines.append('   inception_decisions:, T-5886)')
lines.append('')
lines.append('## Population examined')
lines.append('')
lines.append('- completed inceptions: ' + str(total_inceptions))
lines.append('- with a GO recorded:   ' + str(go_inceptions))
lines.append('- findings:             ' + str(len(findings)))
lines.append('')
lines.append('These are candidates for triage, not confirmed abandoned decisions:')
lines.append('some may have shipped work that was simply never linked back. Deciding')
lines.append('which is which is the judgement this check exists to force.')
lines.append('')
lines.append('## Tiers (T-3469)')
lines.append('')
lines.append('The predicate above decides WHAT is flagged and is unchanged. These')
lines.append('tiers describe a flagged item using one weaker signal the predicate')
lines.append('does not consult: whether a build/refactor/test/decommission task')
lines.append('created at-or-after the inception mentions it anywhere in its body.')
lines.append('A body mention is weaker than a declared link, so it never removes a')
lines.append('finding — it only labels one.')
lines.append('')
lines.append('EVERY item below has NO declared build link. A mention is a mention, not a')
lines.append('build: whether any of this work was built is UNKNOWN until a build task')
lines.append('declares it with unlocks_inception_decision: (T-1984). (T-3562: these tiers')
lines.append('used to describe a mention as evidence that the work was under way or done;')
lines.append('that label hid D-645 slice 1, unbuilt, for four days.)')
lines.append('')
lines.append('- candidate   (' + str(n_cand) + ') — no later build-class task mentions it at all.')
lines.append('- in-flight   (' + str(n_flight) + ') — mentioned by at least one task still in '
             'active/. A mention, not evidence that the work started.')
lines.append('- linked-late (' + str(n_linked) + ') — mentioned only by completed tasks. '
             'Whether it was built is UNKNOWN: check, then declare the link.')
lines.append('')
lines.append('Origin OBS-535: this scan used to report one undifferentiated count,')
lines.append('which read as abandonment for every tier at once.')
lines.append('')
for tier_name in ('candidate', 'in-flight', 'linked-late'):
    sel = [(t, p) for t, p in findings if tiers[t] == tier_name]
    lines.append('## ' + tier_name + ' (' + str(len(sel)) + ', most recent first)')
    lines.append('')
    if sel:
        for t_id, path in sel:
            row = '- ' + t_id + ' — ' + os.path.relpath(path, project_root)
            fol = followers.get(t_id)
            if fol:
                row += ' [followers: ' + ', '.join(
                    f_id + ('*' if where == 'active' else '')
                    for f_id, where in sorted(fol)[:6]) + ']'
            lines.append(row)
    else:
        lines.append('_None._')
    lines.append('')
lines.append('(* = follower still in active/)')

try:
    with open(report_path, 'w') as f:
        f.write('\n'.join(lines) + '\n')
except Exception:
    pass

# T-3469: the WARN leads with the candidate count, so the examples printed
# beside it must be examples OF that tier — not of whichever finding happens to
# have the highest id. Counts go before the sample so a sample containing an
# unexpected character cannot swallow a field on the shell read.
cand_list = [t for t, _ in findings if tiers[t] == 'candidate']
# Sample the tier the headline counts, and let the overflow count THAT tier
# too. An overflow measured against all 186 findings would re-inflate the very
# number this change exists to deflate -- '(+181 more)' beside a headline of 25.
sample_src = cand_list if cand_list else [t for t, _ in findings]
sample_of = 'candidate' if cand_list else 'unlinked'
sample = ', '.join(sample_src[:5])
overflow = len(sample_src) - min(5, len(sample_src))
if overflow > 0:
    sample += ' (+' + str(overflow) + ' more ' + sample_of + ')'
print('|'.join([str(total_inceptions), str(go_inceptions), str(len(findings)),
                str(n_cand), str(n_flight), str(n_linked), sample]))
" 2>/dev/null)

if [ -z "$go_scope_summary" ]; then
    # A scan that did not evaluate must not read as a scan that found nothing —
    # that is the exact defect T-3099 removed from this check. T-3105 replaced
    # the hand implementation with the shared verb: the behaviour is unchanged,
    # but there is now one definition of the rule rather than two that can drift.
    warn_unenumerable "the python3 pre-scan over $PROJECT_ROOT/.tasks" \
         "GO-scope-not-propagated scan" \
         "the pre-scan produced no summary line" \
         "Re-run the pre-scan without 2>/dev/null to see the error; the check asserts nothing until it does"
else
    IFS='|' read -r _gs_inceptions _gs_go _gs_count _gs_cand _gs_flight _gs_linked _gs_sample <<< "$go_scope_summary"
    if [ "${_gs_count:-0}" -eq 0 ]; then
        pass_over "${_gs_go:-0}" "GO-recorded completed inception(s) of ${_gs_inceptions:-0} completed inception(s)" \
             "No GO-scope-not-propagated inception(s) (sibling to L-417)" \
             "the workflow_type:inception filter matched ${_gs_inceptions:-0} completed task(s), of which 0 recorded a GO" \
             "Check the GO predicate against .tasks/completed/ by hand — an empty GO set is what T-3099 found and repaired, and it can regress"
    else
        warn "$_gs_count GO'd inception(s) have NO declared build link — whether they were built is UNKNOWN (${_gs_cand:-0} not even mentioned by a later task; ${_gs_flight:-0} mentioned by an open task; ${_gs_linked:-0} mentioned only by closed tasks; of ${_gs_go:-0} GO-recorded completed inception(s) examined). A mention is not a build (T-3562)." \
             "$_gs_sample" \
             "For each: find the task that builds it and declare unlocks_inception_decision: [T-XXXX:<decision-id>] on it (a bare [T-XXXX] when the inception lists no inception_decisions:, T-5886), or record that it was never built. The tiers are mentions only; the unmentioned ones are the likeliest abandoned, but a mention proves nothing either way (T-3475 was mentioned and unbuilt). Triage per tier: cat $GO_SCOPE_REPORT_PATH (origin: T-2078, T-2091, T-3099; tiers T-3469/OBS-535; wording T-3562)"
    fi
fi
# end GO-scope-not-propagated scan (T-3099)

# Fabric drift detection (T-212 — component topology integrity)
# T-4209: lifted into a function so `fw audit --check fabric-coverage` can run it
# alone; a full/structure run calls it at the end of this block, same position,
# so its output is unchanged.
check_fabric_coverage() {
if [ -d "$PROJECT_ROOT/.fabric/components" ]; then
    fabric_cards=$(find "$PROJECT_ROOT/.fabric/components/" -maxdepth 1 -name '*.yaml' -type f 2>/dev/null | wc -l)
    if [ "$fabric_cards" -gt 0 ]; then
        drift_result=$(python3 -c "
import yaml, glob, os, re, sys

PROJECT_ROOT = '$PROJECT_ROOT'
sys.path.insert(0, os.path.join('$FRAMEWORK_ROOT', 'agents', 'fabric', 'lib'))
from location_kind import is_path_location
FABRIC_DIR = os.path.join(PROJECT_ROOT, '.fabric')
COMP_DIR = os.path.join(FABRIC_DIR, 'components')
WATCH_FILE = os.path.join(FABRIC_DIR, 'watch-patterns.yaml')

# Get registered locations
registered = set()
for card_path in glob.glob(os.path.join(COMP_DIR, '*.yaml')):
    with open(card_path) as f:
        data = yaml.safe_load(f)
    if data and data.get('location'):
        registered.add(data['location'])

orphaned = 0

# T-2735: this check no longer answers which watched files have no card.
# That question has exactly one answer in this file: the drift check below,
# which routes through expand_patterns.py (the T-1842 canonical expander).
# Full rationale sits beside that check. Kept prose-only and ASCII here
# because this block is a double-quoted python3 -c string, where backticks
# and dollar signs are shell-interpolated before python ever sees them
# (L-408). A backtick pair in this comment ran a glob as a command.

# Check orphaned cards
for card_path in glob.glob(os.path.join(COMP_DIR, '*.yaml')):
    with open(card_path) as f:
        data = yaml.safe_load(f)
    if data and data.get('location'):
        loc = data['location']
        # T-3049, T-4654: skip locations that are not file paths (URL, IPv4,
        # CIDR, host:port, descriptive text). This count and
        # agents/fabric/lib/drift.sh both answer 'is this card's file still
        # there' through the one shared predicate, so the CLI and the daily
        # audit cannot report different orphan counts for one corpus.
        if not is_path_location(loc):
            continue
        if not os.path.exists(os.path.join(PROJECT_ROOT, loc)):
            orphaned += 1

print(f'{len(registered)} {orphaned}')
" 2>&1)
        fabric_registered=$(echo "$drift_result" | awk '{print $1}')
        fabric_orphan=$(echo "$drift_result" | awk '{print $2}')

        if [ "$fabric_orphan" -gt 0 ]; then
            warn "Fabric: $fabric_orphan orphaned card(s) (file deleted but card remains)" \
                 "$fabric_orphan cards reference missing files" \
                 "Run: fw fabric drift"
        fi
        # Coverage verdict belongs to the drift check below (T-2735) — it is the
        # one that routes through expand_patterns.py and the one that can WARN.
        pass "Fabric: $fabric_registered registered card(s)"

        # Check for unenriched cards (no depends_on AND no depended_by edges)
        # Cards explicitly marked `standalone: true` are excluded — these are
        # one-shot probes/tools with no framework imports by design (T-1754).
        unenriched_count=$(python3 -c "
import yaml, glob, os
COMP_DIR = os.path.join('$PROJECT_ROOT', '.fabric', 'components')
unenriched = 0
total = 0
for f in glob.glob(os.path.join(COMP_DIR, '*.yaml')):
    with open(f) as fh:
        d = yaml.safe_load(fh)
    if not d: continue
    if d.get('standalone') is True: continue
    total += 1
    deps = d.get('depends_on') or []
    depby = d.get('depended_by') or []
    if not deps and not depby:
        unenriched += 1
print(f'{unenriched} {total}')
" 2>&1)
        fabric_unenriched=$(echo "$unenriched_count" | awk '{print $1}')
        fabric_total=$(echo "$unenriched_count" | awk '{print $2}')
        fabric_enriched=$((fabric_total - fabric_unenriched))

        if [ "$fabric_unenriched" -gt 10 ]; then
            warn "Fabric: $fabric_unenriched/$fabric_total cards have no edges" \
                 "Graph coverage below target" \
                 "Run: fw fabric enrich"
        else
            # F-24: this line only ever measured depends_on/depended_by edges — it
            # never read purpose/subsystem. "cards enriched" claimed a broader
            # property (usable content) than the check tests, so a card with a
            # placeholder purpose and subsystem: unknown still counted as
            # "enriched" as long as it had an edge. Wording now matches what is
            # actually measured; it does not claim content quality.
            pass "Fabric edges: $fabric_enriched/$fabric_total cards have edges ($fabric_unenriched without edges)"
        fi
    fi
fi

# Fabric drift: check for unregistered source files
WATCH_PATTERNS="$PROJECT_ROOT/.fabric/watch-patterns.yaml"
if [ -f "$WATCH_PATTERNS" ] && [ -d "$PROJECT_ROOT/.fabric/components" ]; then
    drift_result=$(python3 - "$PROJECT_ROOT" "$FRAMEWORK_ROOT" << 'DRIFTEOF'
import yaml, glob, os, sys, subprocess

# T-2735: roots arrive as argv, not from __file__. A heredoc script read from
# stdin has __file__ == '<stdin>', so any path derived from it is silently
# wrong (T-2734). Env is the fallback, argv is the contract.
PROJECT_ROOT = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("PROJECT_ROOT", ".")
FRAMEWORK_ROOT = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("FRAMEWORK_ROOT", "")
COMP_DIR = os.path.join(PROJECT_ROOT, ".fabric", "components")
WATCH_FILE = os.path.join(PROJECT_ROOT, ".fabric", "watch-patterns.yaml")

# Get all registered locations
registered = set()
for f in glob.glob(os.path.join(COMP_DIR, "*.yaml")):
    try:
        with open(f) as fh:
            d = yaml.safe_load(fh)
        if d and d.get("location"):
            registered.add(d["location"])
    except Exception:
        pass

# Get files matching watch patterns.
#
# T-2735: delegate expansion to expand_patterns.py — the T-1842 canonical
# expander, already used by register.sh (scan) and drift.sh. T-1842 extracted it
# precisely so the glob + exclude predicate would have one source of truth, but
# migrated only the two callers its author had in hand; the audit copies were
# left behind. The copy that stood here recursed and joined the root correctly
# but silently dropped `exclude:` — the key the expander exists to honour, and
# the one whose absence produced 5946 junk cards in the T-1842 origin incident.
expander = os.path.join(FRAMEWORK_ROOT, "agents", "fabric", "lib", "expand_patterns.py")
proc = subprocess.run(
    [sys.executable, expander, WATCH_FILE, PROJECT_ROOT],
    capture_output=True, text=True,
)
if proc.returncode != 0:
    # Loud, not silent: a broken expander must not read as "no drift".
    print(f"ERR {proc.returncode}")
    sys.exit(0)
watched = [line for line in proc.stdout.split("\n") if line.strip()]
unregistered = [rel for rel in watched if rel not in registered]

# T-2737: the registry's own contents are evidence about the watch file.
# A card exists because someone decided that file is a significant component.
# If no pattern covers it, the coverage denominator is demonstrably incomplete
# and every drift number is measuring a subset without saying so.
#
# Derived, not judged: this makes no claim about which files *should* be
# watched. It reports that the project has already answered that question for
# N files in a way the watch file cannot see.
watched_set = set(watched)
carded_unwatched = [loc for loc in registered
                    if loc not in watched_set
                    and os.path.isfile(os.path.join(PROJECT_ROOT, loc))]

print(f"{len(unregistered)} {len(registered)} {len(watched)} {len(carded_unwatched)}")
DRIFTEOF
    )
    drift_unreg=$(echo "$drift_result" | awk '{print $1}')
    drift_total=$(echo "$drift_result" | awk '{print $2}')
    drift_watched=$(echo "$drift_result" | awk '{print $3}')
    drift_carded_unwatched=$(echo "$drift_result" | awk '{print $4}')
    # T-2735: a non-numeric result means the expander failed. Without this arm
    # the `-gt 0` test below fails on the non-numeric value and falls through to
    # pass() — an instrument that cannot run would report as an instrument that
    # ran and found nothing. That is the defect this task exists to remove.
    if ! [[ "$drift_unreg" =~ ^[0-9]+$ ]]; then
        fail "Fabric drift: coverage expander failed — coverage is UNMEASURED" \
             "expand_patterns.py returned: ${drift_result:-<no output>}" \
             "Run: python3 agents/fabric/lib/expand_patterns.py .fabric/watch-patterns.yaml ."
    elif [ "$drift_unreg" -gt 0 ] 2>/dev/null; then
        warn "Fabric drift: $drift_unreg source file(s) have no fabric card" \
             "$drift_unreg unregistered files matching watch-patterns.yaml" \
             "Run: fw fabric scan"
    else
        # T-2737: state the size of the set that was actually measured. The old
        # wording was "All watched source files registered ($drift_total cards)"
        # where drift_total is the CARD count — so it read as "N files were
        # checked" while N was the registry size. 832 hit exactly this: their
        # "(15 cards)" sat on a watch file that expanded to zero files.
        pass_over "$drift_watched" "watched file(s)" "Fabric drift: all watched files registered" \
             "" "watch-patterns.yaml expanded to zero files — 832 shipped exactly this state with a green line on it (T-2737)"
    fi

    # T-2737: the watch file is the denominator of every coverage check above,
    # and nothing verified it matches the project it was stamped into by
    # `fw context init`. Two derived signals, both WARN-only.
    if [[ "$drift_watched" =~ ^[0-9]+$ ]] && [ "$drift_watched" -eq 0 ] \
       && [[ "$drift_total" =~ ^[0-9]+$ ]] && [ "$drift_total" -gt 0 ]; then
        # Degenerate case: coverage reads as complete because nothing was
        # checked. This is the shape that reported 13% as 100%.
        warn "Fabric: watch-patterns.yaml matches 0 files while $drift_total card(s) exist" \
             "Coverage checks are comparing an empty set — every fabric verdict above is vacuous" \
             "Tailor .fabric/watch-patterns.yaml to this project's source layout"
    elif [[ "$drift_carded_unwatched" =~ ^[0-9]+$ ]] && [ "$drift_carded_unwatched" -gt 0 ]; then
        warn "Fabric: $drift_carded_unwatched card(s) point at files no watch pattern covers" \
             "The registry already treats these as components; drift checks cannot see them, so coverage is measured over a subset" \
             "Widen .fabric/watch-patterns.yaml, or remove the cards if they are not components"
    fi
fi
}
check_fabric_coverage

# T-1771 (T-1768 GO follow-up): cron drift check.
# Mirrors `bin/fw doctor` cron-drift logic so the registry → generated →
# deployed pipeline is monitored alongside fabric drift, hook threshold,
# etc. — same surface, same cron, no new alert channel. WARN was the
# doctor's level; here we use FAIL on substantive drift because cron
# drift means *tasks won't run* (silent execution failure), strictly
# more serious than a missing fabric card. Origin: T-1767 (cron-touching
# task closed work-completed while drift made the new job a no-op for
# 3 days). G-064 closure path.
_cron_registry="$PROJECT_ROOT/.context/cron-registry.yaml"
if [ -f "$_cron_registry" ] && fw_is_linked_worktree "$PROJECT_ROOT"; then
    # T-2435 (OBS-077): cron is a HOST-level concern installed once from the canonical
    # main checkout. A linked worktree derives a worktree-named target that is never
    # generated/installed (and must not be), so every cron drift check below is a pure
    # worktree artifact, not content drift. Skip with INFO (counts as PASS; never blocks
    # a worktree push). The real registry→generated→deployed chain is gated on main.
    info "Cron drift checks skipped — linked worktree (cron is host-level, managed from the main checkout)"
elif [ -f "$_cron_registry" ] && \
     { source "$FRAMEWORK_ROOT/lib/cron-registry.sh"; [ "$(cron_registry_job_count "$_cron_registry")" = "0" ]; }; then
    # T-2844: `fw init` seeds `jobs: []`. A freshly initialised project has no
    # deployed target either, so "present but not generated" is correct, not
    # drift — INFO/skip. T-3161: parity with `fw doctor` (bin/fw) — `jobs: []`
    # WITH a deployed target present is not fresh init, it is an unmigrated
    # legacy-lane project whose live crontab the registry knows nothing about
    # (G-088 / 001-CashWeb). That state must WARN, naming the trap directly
    # rather than the generic "run fw cron install" remedy (that command is
    # what erases the very jobs this WARN exists to protect — it now refuses
    # on an unmigrated target, see T-3161's install-side gate). A malformed
    # registry returns -1, not 0, and falls through to the checks below either way.
    _t3161_target_dir="${FW_CRON_INSTALL_DIR:-/etc/cron.d}"
    _t3161_slug=$(basename "$PROJECT_ROOT" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9_-]/-/g')
    _t3161_target="$_t3161_target_dir/agentic-audit-${_t3161_slug}"
    if [ -f "$_t3161_target" ]; then
        warn "Cron registry declares no jobs but a deployed crontab exists at $_t3161_target" \
             "$_cron_registry has jobs: [] while $_t3161_target is present on disk — likely an unmigrated legacy install, not a fresh project" \
             "Populate .context/cron-registry.yaml jobs: to match $_t3161_target before running fw cron install (T-3161)"
    else
        info "Cron drift checks skipped — registry declares no jobs (nothing to generate)"
    fi
elif [ -f "$_cron_registry" ]; then
    _cron_source="$PROJECT_ROOT/.context/cron/agentic-audit.crontab"
    _cron_target_dir="${FW_CRON_INSTALL_DIR:-/etc/cron.d}"
    _cron_slug=$(basename "$PROJECT_ROOT" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9_-]/-/g')
    _cron_target="$_cron_target_dir/agentic-audit-${_cron_slug}"

    # T-1943 (T-1942 audit-side sibling): registry → generated drift detection.
    # Mirrors bin/fw doctor logic so the third leg of the three-step sync
    # (registry → generated → deployed) is monitored at audit's daily-cron
    # cadence. FAIL severity because registry → generated drift means the new
    # cron entry is invisible to the OS scheduler — same "tasks won't run"
    # class as the deployed-side FAIL below. Origin: T-1935 (bvp-cost-estimator
    # registry entry sat 3+ days drifted while doctor reported "in sync").
    # T-1944: dry-run logic extracted to lib/cron_dry_run.py per L-332/L-408
    # (single source of truth + bash side stays parse-safe).
    if [ -f "$_cron_source" ]; then
        # T-4259: render with the fw path generate writes (cron_fw_path,
        # lib/cron-registry.sh — sourced by the job-count test above).
        _cron_dry_run=$(python3 "$FRAMEWORK_ROOT/lib/cron_dry_run.py" "$(cron_project_root "$PROJECT_ROOT" 2>/dev/null || echo "$PROJECT_ROOT")" "$_cron_registry" "$(cron_fw_path "$FRAMEWORK_ROOT" "$PROJECT_ROOT")" 2>/dev/null || echo "__SKIP__")
        if [ "$_cron_dry_run" != "__SKIP__" ] && [ -n "$_cron_dry_run" ]; then
            _cron_on_disk=$(cat "$_cron_source" 2>/dev/null)
            if [ "$_cron_dry_run" != "$_cron_on_disk" ]; then
                fail "Cron drift: $_cron_registry is ahead of $_cron_source (registry edited but not generated)" \
                     "Registry has been edited since the generated crontab was produced — new/modified jobs are invisible to the OS scheduler" \
                     "Run: fw cron generate"
            fi
        fi
    fi

    if [ -f "$_cron_source" ] && [ -f "$_cron_target" ]; then
        if diff -q "$_cron_source" "$_cron_target" >/dev/null 2>&1; then
            pass "Cron registry in sync with $_cron_target"
        else
            # T-3126: the comparand is $_cron_target_dir (host state, /etc/cron.d
            # by default). No git ref contains it, and no push creates or clears
            # it — so this FAIL cannot be a property of the ref being pushed.
            fail "Cron drift: $_cron_source differs from deployed $_cron_target" \
                 "Registry edits or generator output have not been deployed — cron jobs may be running stale or absent" \
                 "Run: fw cron install" \
                 worktree "host state: $_cron_target_dir"
        fi
    elif [ -f "$_cron_source" ] && [ ! -f "$_cron_target" ]; then
        # T-4748: WARN, not FAIL. Since T-4259 `fw init` generates the crontab, so
        # every fresh project starts here; installing into $_cron_target_dir is the
        # operator's host-level step, not drift. Parity with `fw doctor`. A deployed
        # file that DIFFERS (arm above) is still a FAIL.
        warn "Cron drift: generated but not installed at $_cron_target" \
             "Generated crontab exists but is not deployed — scheduled jobs are not running until the operator installs it" \
             "Run: fw cron install"
    elif [ ! -f "$_cron_source" ]; then
        warn "Cron drift: registry present but not generated" \
             "$_cron_registry exists but $_cron_source is missing" \
             "Run: fw cron install"
    fi
fi

# T-5962: separate from the in-sync checks above, which a registry that lost all its
# audit jobs passes (its crontab was generated from it). Same check as `fw doctor`.
if [ -f "$_cron_registry" ] && ! fw_is_linked_worktree "$PROJECT_ROOT"; then
    source "$FRAMEWORK_ROOT/lib/cron-seed.sh"
    _cron_no_audit=$(cron_defaults_any_audit "$_cron_registry" "$PROJECT_ROOT") || _cron_no_audit=""
    if [ -n "$_cron_no_audit" ]; then
        warn "Cron registry schedules no framework audits — nothing audits this project unattended" \
             "$_cron_registry holds none of the default set: $_cron_no_audit" \
             "Preview the default schedule: fw cron restore-defaults (adds nothing without --apply)"
    fi
fi

# T-3581: the reviewer-verdict ledger is a SOVEREIGNTY-relevant close path (a green row
# ticks a Human criterion and hands ownership to the agent), so it needs a consumer that
# is not the closer. Every row is cross-checked for schema, a signed review-dispatch
# record for the row's task, a producer set that is non-empty and excludes the reviewer,
# evidence paths inside the repo, and an introducing commit that exists and is not a
# producer's. A torn line is a failure. FAIL, not WARN: an unverifiable row is exactly what
# a forged close looks like, and it is a property of committed content.
#
# T-4623: this and the three detectors after it (Human-AC ticks, Watchtower decisions, index
# reconcile) are independent, read-only, and each replays git history — ~9-12s apiece on a
# loaded host, ~42s of the pre-push budget run one after another. They are started together
# here and each block collects its own result. The ledger audit used to run three times
# (twice more for step-downs and green-degraded below); those now read $_VL_AUDIT_OUT.
_AUDIT_PF_DIR=$(mktemp -d)
declare -A _AUDIT_PF_PID=()
# _audit_prefetch NAME CMD... — run CMD in the background, output captured as $(CMD 2>&1) would.
_audit_prefetch() {
    local _n="$1"; shift
    ( _pf_rc=0; "$@" >"$_AUDIT_PF_DIR/$_n.out" 2>&1 || _pf_rc=$?; echo "$_pf_rc" >"$_AUDIT_PF_DIR/$_n.rc" ) &
    _AUDIT_PF_PID[$_n]=$!
}
# _audit_collect NAME — wait for NAME, set _PF_OUT and _PF_RC. A run that left no exit code
# (killed) reads rc 1, so every caller takes its "could not run" branch, never its PASS.
_audit_collect() {
    local _n="$1"
    wait "${_AUDIT_PF_PID[$_n]}" 2>/dev/null || true
    _PF_OUT=$(cat "$_AUDIT_PF_DIR/$_n.out" 2>/dev/null || true)
    _PF_RC=$(cat "$_AUDIT_PF_DIR/$_n.rc" 2>/dev/null || true)
    _PF_RC=${_PF_RC:-1}
}
[ -f "$FRAMEWORK_ROOT/lib/verdict_ledger.py" ] && \
    _audit_prefetch vl env PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/verdict_ledger.py" audit
[ -f "$FRAMEWORK_ROOT/lib/codex_render_backing.py" ] && \
    _audit_prefetch crb env PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/codex_render_backing.py" audit
[ -f "$FRAMEWORK_ROOT/lib/human_ac_ticks.py" ] && \
    _audit_prefetch hat env PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/human_ac_ticks.py" audit
[ -f "$FRAMEWORK_ROOT/lib/accepted_miss.py" ] && \
    _audit_prefetch am env PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/accepted_miss.py" audit
[ -f "$FRAMEWORK_ROOT/lib/outside_commits.py" ] && \
    _audit_prefetch oc env PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/outside_commits.py" audit
[ -f "$FRAMEWORK_ROOT/lib/security_analysis_guard.py" ] && \
    _audit_prefetch sag env PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/security_analysis_guard.py" audit
[ -f "$FRAMEWORK_ROOT/lib/evidence_gate.py" ] && \
    _audit_prefetch eg env PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/evidence_gate.py" audit --root "$PROJECT_ROOT"
[ -f "$FRAMEWORK_ROOT/lib/watchtower_decision_revert.py" ] && \
    _audit_prefetch wdr python3 -I "$FRAMEWORK_ROOT/lib/watchtower_decision_revert.py" --repo "$PROJECT_ROOT"
[ -f "$FRAMEWORK_ROOT/lib/index_reconcile.py" ] && \
    _audit_prefetch ir python3 -I "$FRAMEWORK_ROOT/lib/index_reconcile.py" --repo "$PROJECT_ROOT"

_VL_AUDIT_OUT=""
if [ -f "$FRAMEWORK_ROOT/lib/verdict_ledger.py" ]; then
    _audit_collect vl
    _vl_out=$_PF_OUT
    _vl_rc=$_PF_RC
    _VL_AUDIT_OUT=$_vl_out
    if [ "$_vl_rc" -eq 0 ]; then
        pass "Reviewer-verdict ledger: $(echo "$_vl_out" | tail -1)"
    elif [ "$_vl_rc" -eq 2 ]; then
        # T-3962: name the total and say when the evidence is truncated — ring20 read "3"
        # from a head -3 sample when 10 rows failed.
        _vl_nfail=$(echo "$_vl_out" | grep -c '^FAIL' || true)
        fail "Reviewer-verdict ledger: ${_vl_nfail} row(s) do not verify" \
             "$([ "${_vl_nfail:-0}" -gt 3 ] && printf 'first 3 of %s: ' "$_vl_nfail")$(echo "$_vl_out" | grep '^FAIL' | head -3 | tr '\n' ';')" \
             "Inspect: python3 lib/verdict_ledger.py audit — a row with no signed review dispatch, an introducing commit by a producer, or a torn line must be removed or re-recorded by a real review dispatch; a refusal caused by a FIXED framework defect: fw reviewer verdict acknowledge <row> --fixed-by T-XXXX --reason '...'"
    elif [ "$_vl_rc" -eq 3 ]; then
        # T-3657: every failing row carries a committed acknowledgement naming the completed task
        # that fixed the defect behind it. T-4519: or is VOID (its worker was killed after
        # committing; the runtime signed the non-zero exit) or PROVISIONAL (its dispatch is still
        # running). WARN, never PASS — none of these rows counts.
        warn "Reviewer-verdict ledger: non-counting rows only (acknowledged/void/provisional) — $(echo "$_vl_out" | tail -1)" \
             "$(echo "$_vl_out" | grep '^WARN \(acknowledged\|void\|provisional\)' | head -3 | tr '\n' ';')" \
             "Inspect: python3 lib/verdict_ledger.py audit — acknowledged, void and provisional rows never count as verdicts; a later verdict on the criterion supersedes a void one"
    else
        fail "Reviewer-verdict ledger: audit could not run (rc=$_vl_rc) — the ledger is UNVERIFIED" \
             "$(echo "$_vl_out" | tail -2 | tr '\n' ';')" \
             "Run: python3 lib/verdict_ledger.py audit"
    fi
else
    # T-3581: absent validation code is a failure, not a skip — nothing else checks the ledger.
    fail "Reviewer-verdict ledger: lib/verdict_ledger.py is missing — the ledger is UNVERIFIED" \
         "verdict validation code unavailable" \
         "Restore it: bin/fw vendor self (or fw upgrade)"
fi

# T-5341 (Risk R-NEW-3): codex can vote green on a render criterion without opening the
# screenshots; in a rung-5 panel attached-only proof still counts. Each committed codex render
# green must have a peer seat in the same run, on the same criterion, that voted green with a
# logged view of the images (vote_checker's rule). Read-only, WARN-only, starts no dispatch.
if [ -f "$FRAMEWORK_ROOT/lib/codex_render_backing.py" ]; then
    _audit_collect crb
    _crb_out=$_PF_OUT
    _crb_rc=$_PF_RC
    if [ "$_crb_rc" -eq 0 ]; then
        pass "Codex render greens: $(echo "$_crb_out" | tail -1 | sed 's/^codex render greens: //') — every counted one backed by a viewing peer (T-5341)"
    elif [ "$_crb_rc" -eq 1 ]; then
        _crb_n=$(echo "$_crb_out" | grep -c '^UNBACKED' || true)
        warn "Codex render greens: ${_crb_n} not backed by a viewing peer — $(echo "$_crb_out" | tail -1) (T-5341)" \
             "$(echo "$_crb_out" | grep '^UNBACKED' | sed 's/^UNBACKED //' | tr '\n' ';')" \
             "Re-judge each named task with a seat that logs a view: bin/fw reviewer judge T-XXX"
    else
        warn "Codex render greens: not checked (rc=$_crb_rc) (T-5341)" \
             "$(echo "$_crb_out" | tail -2 | tr '\n' ';')" \
             "Run: python3 lib/codex_render_backing.py audit"
    fi
else
    warn "Codex render greens: not checked — lib/codex_render_backing.py is missing (T-5341)" \
         "backing check code unavailable" \
         "Restore it: bin/fw vendor self (or fw upgrade)"
fi

# T-5329 (Risk R-043): a T3w withdrawal raises no operator notice, so a cleanup loop or a
# batch withdraw can end wanted jobs, visible only in record history. Count withdrawals per
# submitter per UTC day in AEF's local dispatch-records store and WARN above the threshold.
# Read-only, never FAILs. Live withdrawals happen on TermLink's hub; this reads the local store.
if [ -f "$FRAMEWORK_ROOT/lib/dispatch_records.py" ]; then
    _wd_thr="$(fw_config WITHDRAWALS_WARN_PER_DAY 5 2>/dev/null)"
    case "$_wd_thr" in ''|*[!0-9]*) _wd_thr=5 ;; esac
    _wd_rc=0
    _wd_out=$(python3 "$FRAMEWORK_ROOT/lib/dispatch_records.py" withdrawals \
        --root "$PROJECT_ROOT/.context/dispatch-records" --threshold "$_wd_thr" 2>&1) || _wd_rc=$?
    if [ "$_wd_rc" -eq 0 ] && echo "$_wd_out" | grep -q '^INFO '; then
        info "Withdrawals per submitter/day: no local dispatch records (local backend not wired) (T-5329)"
    elif [ "$_wd_rc" -eq 0 ]; then
        pass "Withdrawals per submitter/day: $(echo "$_wd_out" | tail -1 | sed 's/^withdrawals: //') (T-5329)"
    elif [ "$_wd_rc" -eq 1 ]; then
        warn "Withdrawals per submitter/day: $(echo "$_wd_out" | grep -c '^OVER') submitter-day(s) over ${_wd_thr} — $(echo "$_wd_out" | grep '^OVER' | sed 's/^OVER //' | paste -sd ';' -) (T-5329)" \
             "T3w raises no operator notice; a burst may be a cleanup loop ending wanted jobs" \
             "Inspect: python3 lib/dispatch_records.py withdrawals --root .context/dispatch-records --threshold ${_wd_thr}"
    else
        warn "Withdrawals per submitter/day: not checked (rc=$_wd_rc) (T-5329)" \
             "$(echo "$_wd_out" | tail -2 | tr '\n' ';')" \
             "Run: python3 lib/dispatch_records.py withdrawals --root .context/dispatch-records"
    fi
fi

# T-3695: the PreToolUse Human-AC tick guard is a TEXT gate (Write|Edit diffed, Bash shell
# writes to .tasks/ refused); a script file or a run-time-built path is outside it (T-2742
# boundary). This is the after-the-fact half: every commit since the cutoff that ticks a
# `### Human` box without provenance (Watchtower/operator ledger row, inception decide,
# verify-acs auto-check, or a reviewer-verdict annotation) FAILs, and names an agent
# identity when the committer is one.
if [ -f "$FRAMEWORK_ROOT/lib/human_ac_ticks.py" ]; then
    _audit_collect hat
    _hat_out=$_PF_OUT
    _hat_rc=$_PF_RC
    if [ "$_hat_rc" -eq 0 ]; then
        pass "Human-AC ticks: $(echo "$_hat_out" | tail -1)"
    elif [ "$_hat_rc" -eq 2 ]; then
        fail "Human-AC ticks: $(echo "$_hat_out" | tail -1)" \
             "$(echo "$_hat_out" | grep '^FAIL' | head -3 | tr '\n' ';')" \
             "Inspect: python3 lib/human_ac_ticks.py audit — if the operator really ticked it, the operator records it in their own terminal: python3 lib/human_ac_ticks.py ack T-XXX --ac N (also the remedy for a Watchtower tick made before T-4070 or on a stale server — bin/fw watchtower restart); otherwise un-tick the box and hand the task over with fw task review T-XXX"
    elif [ "$_hat_rc" -eq 4 ]; then
        # T-3728: no commit exists (no repo, or unborn HEAD with no refs), so no committed
        # tick exists to judge — an unknown, not a failure (same tier as every other NOT
        # EVALUATED). A repo git cannot read stays rc 3 and FAILs.
        warn_unenumerable "git history ($(echo "$_hat_out" | tail -1))" "Human-AC ticks" \
             "$(echo "$_hat_out" | tail -1)" \
             "Expected in fixtures and fresh projects; in a real project, commit once and this check evaluates"
    else
        fail "Human-AC ticks: detector could not run (rc=$_hat_rc) — Human ticks UNVERIFIED" \
             "$(echo "$_hat_out" | tail -2 | tr '\n' ';')" \
             "Run: python3 lib/human_ac_ticks.py audit"
    fi
else
    fail "Human-AC ticks: lib/human_ac_ticks.py is missing — Human ticks UNVERIFIED" \
         "detector code unavailable" \
         "Restore it: bin/fw vendor self (or fw upgrade)"
fi

# T-5181 (T-5152 GO): an accepted miss `[~]` resolves an Agent criterion for P-010 only with
# a matching row in the append-only .context/reviews/accepted-misses.jsonl (operator verb
# `fw task accept-miss`). FAIL on a committed `[~]` with no matching row (bare, stale after
# an edit, or citing an unknown id) and on any commit that rewrote committed ledger rows.
if [ -f "$FRAMEWORK_ROOT/lib/accepted_miss.py" ]; then
    _audit_collect am
    _am_out=$_PF_OUT
    _am_rc=$_PF_RC
    if [ "$_am_rc" -eq 0 ]; then
        pass "Accepted misses: $(echo "$_am_out" | tail -1)"
    elif [ "$_am_rc" -eq 2 ]; then
        fail "Accepted misses: $(echo "$_am_out" | tail -1)" \
             "$(echo "$_am_out" | grep '^FAIL' | head -3 | tr '\n' ';')" \
             "Inspect: python3 lib/accepted_miss.py audit — a [~] the operator did not accept goes back to [ ] (the agent may add **Miss proposed:** under it); the operator accepts with: fw task accept-miss T-XXX --ac N --reason '...'; a rewritten ledger is restored from git"
    else
        fail "Accepted misses: audit could not run (rc=$_am_rc) — accepted misses UNVERIFIED" \
             "$(echo "$_am_out" | tail -2 | tr '\n' ';')" \
             "Run: python3 lib/accepted_miss.py audit"
    fi
else
    fail "Accepted misses: lib/accepted_miss.py is missing — accepted misses UNVERIFIED" \
         "detector code unavailable" \
         "Restore it: bin/fw vendor self (or fw upgrade)"
fi

# T-5049 (R-58): an outside contributor's commit on bleeding-edge must have arrived through a
# GitHub PR the operator merged. Unknown author = outside (policy/internal-identities.yaml);
# gh unavailable = WARN "unverified", never PASS. No policy file = not configured (consumers).
# T-5580: PR membership is GitHub's word, never the subject's. At pre-push the hook's
# FW_PUSH_RANGE (inherited by the prefetch) makes the check also judge every pushed commit by
# provenance, not author e-mail, and turns every "unverified" into a FAIL: the push is refused.
if [ -f "$FRAMEWORK_ROOT/lib/outside_commits.py" ]; then
    _audit_collect oc
    _oc_out=$_PF_OUT
    _oc_rc=$_PF_RC
    if [ "$_oc_rc" -eq 0 ]; then
        pass "$(echo "$_oc_out" | tail -1)"
    elif [ "$_oc_rc" -eq 1 ]; then
        warn "$(echo "$_oc_out" | tail -1)" \
             "$(echo "$_oc_out" | grep '^WARN' | head -3 | tr '\n' ';')" \
             "Make gh work (gh auth status) and re-run: python3 lib/outside_commits.py audit — an unverified PR is not a pass"
    elif [ "$_oc_rc" -eq 2 ]; then
        fail "$(echo "$_oc_out" | tail -1)" \
             "$(echo "$_oc_out" | grep '^FAIL' | head -3 | tr '\n' ';')" \
             "operator: inspect the commit; revert it or record the merge (python3 lib/outside_commits.py audit names each one)"
    else
        fail "Outside commits: check could not run (rc=$_oc_rc) — outside commits UNVERIFIED" \
             "$(echo "$_oc_out" | tail -2 | tr '\n' ';')" \
             "Run: python3 lib/outside_commits.py audit"
    fi
fi

# T-5578 (D-1143): a security analysis stays out of the public repo until its fix lands. At
# pre-push the hook's FW_PUSH_RANGE (inherited by the prefetch) makes the guard judge every file
# the pushed commits add or change (location .context/private/, name, front-matter marker);
# otherwise the tracked tree is judged by location and marker. Could not decide = FAIL.
# T-5618: the ruling binds the framework's own public repo. In a consumer (often private, and
# free to keep threat models) every finding is a WARN, so this rule never blocks its pushes.
_sag_fw_real=$(cd "$FRAMEWORK_ROOT" 2>/dev/null && pwd -P)
_sag_pr_real=$(cd "$PROJECT_ROOT" 2>/dev/null && pwd -P)
if [ -z "$_sag_fw_real" ] || [ "$_sag_fw_real" != "$_sag_pr_real" ]; then
    _sag_report() { warn "$1" "${2:-}" "${3:-} (consumer project: advisory only, T-5618)"; }
else
    _sag_report() { fail "$@"; }
fi
if [ -f "$FRAMEWORK_ROOT/lib/security_analysis_guard.py" ]; then
    _audit_collect sag
    _sag_out=$_PF_OUT
    _sag_rc=$_PF_RC
    if [ "$_sag_rc" -eq 0 ]; then
        pass "$(echo "$_sag_out" | tail -1)"
    elif [ "$_sag_rc" -eq 2 ]; then
        _sag_report "$(echo "$_sag_out" | tail -1)" \
             "$(echo "$_sag_out" | grep '^FAIL' | head -3 | tr '\n' ';')" \
             "Move it to .context/private/security/ (git rm --cached; amend or revert the commit); operator release: FW_ALLOW_SECURITY_ANALYSIS_PUSH=1 (logged Tier-2)"
    else
        _sag_report "Security analyses: check could not run (rc=$_sag_rc) — push UNVERIFIED" \
             "$(echo "$_sag_out" | tail -2 | tr '\n' ';')" \
             "Run: python3 lib/security_analysis_guard.py audit"
    fi
else
    _sag_report "Security analyses: lib/security_analysis_guard.py is missing — publishing UNVERIFIED" \
         "detector code unavailable" \
         "Restore it: bin/fw vendor self (or fw upgrade)"
fi

# T-5663 (T-5657 slice 3): review evidence stays small by structure. A file under
# .context/reviews/ committed after the gate baseline that is an image outside the store
# format, or a new file above EVIDENCE_FILE_CAP_MB, FAILs; evidence MB per ISO week is
# reported and a week above EVIDENCE_WEEKLY_BUDGET_MB WARNs. No baseline = WARN.
if [ -f "$FRAMEWORK_ROOT/lib/evidence_gate.py" ]; then
    _audit_collect eg
    _eg_out=$_PF_OUT
    _eg_rc=$_PF_RC
    echo "$_eg_out" | grep '^WEEK ' | sed 's/^WEEK /  Review evidence week /' || true
    if [ "$_eg_rc" -eq 0 ]; then
        pass "$(echo "$_eg_out" | tail -1)"
    elif [ "$_eg_rc" -eq 1 ]; then
        warn "$(echo "$_eg_out" | tail -1)" \
             "$(echo "$_eg_out" | grep '^WARN' | head -3 | tr '\n' ';')" \
             "Run: python3 lib/evidence_gate.py audit (no baseline: python3 lib/evidence_gate.py arm, then commit it)"
    else
        fail "$(echo "$_eg_out" | tail -1)" \
             "$(echo "$_eg_out" | grep '^FAIL' | head -3 | tr '\n' ';')" \
             "Store evidence images with lib/evidence_store.py put() and git rm the originals; run: python3 lib/evidence_gate.py audit"
    fi
fi

# T-5061 (G-130): a runaway file under .context/working/ filled a host disk (183 GB, Greenfield
# laptop). WARN by name and size; database files are skipped (large by design).
if [ -f "$FRAMEWORK_ROOT/lib/working-oversize.sh" ]; then
    # shellcheck source=/dev/null
    source "$FRAMEWORK_ROOT/lib/working-oversize.sh"
    _wo_out=$(fw_working_oversized "$CONTEXT_DIR/working")
    if [ -z "$_wo_out" ]; then
        pass "No oversized file under .context/working/"
    else
        warn "Oversized file(s) under .context/working/ ($(echo "$_wo_out" | wc -l)) — a runaway writer can fill the disk" \
             "$(echo "$_wo_out" | head -3 | while read -r _b _p; do printf '%s %s; ' "$(fw_working_human_size "$_b")" "$_p"; done)" \
             "Find what writes it, then truncate: : > .context/working/<file> (threshold FW_WORKING_FILE_WARN_BYTES, T-5061)"
    fi
fi

# T-4988 (T-4965 GO): the operator-owned grant file. Silent without a committed file. WARN, not
# FAIL: the trailer makes an agent or script change VISIBLE; it cannot prove who wrote it (the
# same-user residual, T-3581), and an invalid file already grants nothing.
if git -C "$PROJECT_ROOT" cat-file -e "HEAD:policy/access-grants.yaml" 2>/dev/null \
        && [ -f "$FRAMEWORK_ROOT/lib/access_grants.py" ]; then
    _ag_out=$(python3 "$FRAMEWORK_ROOT/lib/access_grants.py" audit "$PROJECT_ROOT" 2>&1)
    _ag_bad=$(python3 "$FRAMEWORK_ROOT/lib/access_grants.py" doctor "$PROJECT_ROOT" 2>&1 | grep '^WARN' || true)
    if [ -z "$_ag_out" ] && [ -z "$_ag_bad" ]; then
        pass "Access grants: committed file valid, every change carries 'Grants-Change: operator'"
    else
        warn "Access grants: $(printf '%s\n%s\n' "$_ag_out" "$_ag_bad" | grep -c '^WARN') finding(s)" \
             "$(printf '%s\n%s\n' "$_ag_out" "$_ag_bad" | grep '^WARN' | head -3 | tr '\n' ';')" \
             "A change without the trailer: the operator checks it (git show <sha> -- policy/access-grants.yaml) and, if theirs, re-commits it with 'Grants-Change: operator'; an invalid file grants nothing until fixed (fw grants show)"
    fi
fi

# T-4081 / G-114: a Watchtower decision commit that a later commit reverted (the scratch-index
# commit left the real index on the old blobs). WARN, not FAIL: recovery is operator-gated
# (restored ticks need operator provenance), and a FAIL would jam every push until then.
if [ -f "$FRAMEWORK_ROOT/lib/watchtower_decision_revert.py" ]; then
    _audit_collect wdr
    _wdr_out=$_PF_OUT
    _wdr_rc=$_PF_RC
    if [ "$_wdr_rc" -eq 0 ]; then
        pass "Watchtower decisions: $(echo "$_wdr_out" | tail -1)"
    elif [ "$_wdr_rc" -eq 2 ]; then
        warn "Watchtower decisions reverted at HEAD: $(echo "$_wdr_out" | tail -1)" \
             "$(echo "$_wdr_out" | grep '^REVERTED' | awk '{print $2}' | head -40 | tr '\n' ' ')" \
             "Operator-gated recovery (G-114): python3 lib/watchtower_decision_revert.py lists each task and the commit that recorded its decision"
    else
        warn "Watchtower decisions: detector could not run (rc=$_wdr_rc)" \
             "$(echo "$_wdr_out" | tail -2 | tr '\n' ';')" \
             "Run: python3 lib/watchtower_decision_revert.py"
    fi
fi

# T-4166 / G-114: staged index entries that would revert committed decisions on the next commit.
if [ -f "$FRAMEWORK_ROOT/lib/index_reconcile.py" ]; then
    _audit_collect ir
    _ir_out=$_PF_OUT
    _ir_rc=$_PF_RC
    if [ "$_ir_rc" -eq 0 ]; then
        pass "Index reconcile: no armed stale index entries"
    elif [ "$_ir_rc" -eq 2 ]; then
        warn "Armed stale index entries (G-114): $(echo "$_ir_out" | tail -1)" \
             "$(echo "$_ir_out" | grep '^ARMED' | awk '{print $3}' | head -20 | tr '\n' ' ')" \
             "Fix (index only, worktree untouched): bin/fw git reconcile-index --apply"
    else
        warn "Index reconcile: detector could not run (rc=$_ir_rc)" \
             "$(echo "$_ir_out" | tail -2 | tr '\n' ';')" \
             "Run: bin/fw git reconcile-index"
    fi
fi
rm -rf "$_AUDIT_PF_DIR"

# T-3580 round 7: every spend-ceiling step-down (a review run registered one rung below what IW-7
# requires) is a WARN — the lever must be visible even when it was exercised legitimately.
# T-4623: this and the green-degraded check read the ledger audit collected above
# ($_VL_AUDIT_OUT) rather than replaying the ledger twice more.
_audit_review_step_downs() {
    [ -f "$FRAMEWORK_ROOT/lib/verdict_ledger.py" ] || return 0
    local _sd
    _sd=$(printf '%s\n' "$_VL_AUDIT_OUT" | grep '^WARN step-down' || true)
    [ -z "$_sd" ] && return 0
    warn "Reviewer spend-ceiling step-downs: $(echo "$_sd" | wc -l | tr -d ' ') review run(s) granted a lower rung than IW-7 requires" \
         "$(echo "$_sd" | head -3 | tr '\n' ';')" \
         "Inspect: python3 lib/verdict_ledger.py audit — raise REVIEWER_JUDGE_WEEKLY_SPEND_CEILING to withdraw a step-down"
}
_audit_review_step_downs

# T-4490 (T-4466 GO): every GREEN-DEGRADED close (a rung-5 panel closed on >=2 green vendors while
# its other seats were provably unavailable) is a WARN, with the count per ISO week, so a seat that
# is always broken gets fixed rather than routed around.
_audit_review_green_degraded() {
    [ -f "$FRAMEWORK_ROOT/lib/verdict_ledger.py" ] || return 0
    local _gd _wk
    _gd=$(printf '%s\n' "$_VL_AUDIT_OUT" | grep '^WARN green-degraded' || true)
    [ -z "$_gd" ] && return 0
    _wk=$(echo "$_gd" | grep '^WARN green-degraded weekly:' | sed 's/^WARN green-degraded weekly: //' | tr '\n' ';')
    warn "Reviewer green-degraded closes: $(echo "$_gd" | grep -vc '^WARN green-degraded weekly:') criterion close(s) on a panel with unavailable seats (per ISO week: ${_wk})" \
         "$(echo "$_gd" | grep -v '^WARN green-degraded weekly:' | head -3 | tr '\n' ';')" \
         "Fix the unavailable seat kinds (fw reviewer judge names each reason); opt out per project: fw config set REVIEW_GREEN_DEGRADED 0"
}
_audit_review_green_degraded

# T-5180 (T-5171 GO): every criterion an operator widening let a reviewer close (a measured
# act-in-the-world step) is a WARN of its own, naming the task, criterion, widening id and ruling.
_audit_review_widened() {
    [ -f "$FRAMEWORK_ROOT/lib/verdict_ledger.py" ] || return 0
    local _wl
    _wl=$(printf '%s\n' "$_VL_AUDIT_OUT" | grep '^WARN widened:' || true)
    [ -z "$_wl" ] && return 0
    while IFS= read -r _line; do
        [ -n "$_line" ] || continue
        warn "Reviewer-closed act-in-the-world criterion under an operator widening: ${_line#WARN widened: }" \
             "" \
             "Inspect: python3 lib/human_ac_ticks.py delegation list — revoke the widening there if the ruling no longer holds"
    done <<<"$_wl"
}
_audit_review_widened

# T-3282 (G-104): the RUNNING Watchtower is a deployment surface of its own —
# source can be fixed, tested, and closed green while the process serves the
# pre-fix bytes (Flask debug=False, no reloader). The T-2938 detector fired
# only in `fw doctor`, an on-demand surface; both incidents (2026-08-12: six
# days stale, five inert web/ commits; 2026-09-05: six days, 201 commits
# including an operator-approved stderr sanitizer) ran under green cron and
# pre-push audits that had no line for it. This deploys the same detector to
# the surfaces that run unprompted. WARN, not FAIL: the state is
# host-environment (T-2437 classification), transiently true after every web/
# commit, and the remedy is one restart. Skipped in linked worktrees (host
# state is owned by the main checkout) and when no Watchtower is running.
_wt_cur_pid_f="$PROJECT_ROOT/.context/working/watchtower.pid"
if ! fw_is_linked_worktree "$PROJECT_ROOT" && [ -f "$_wt_cur_pid_f" ] \
   && [ -f "$FRAMEWORK_ROOT/lib/watchtower-staleness.sh" ]; then
    _wt_cur_pid=$(tr -d '[:space:]' < "$_wt_cur_pid_f" 2>/dev/null)
    if [ -n "$_wt_cur_pid" ] && kill -0 "$_wt_cur_pid" 2>/dev/null; then
        # shellcheck source=/dev/null
        . "$FRAMEWORK_ROOT/lib/watchtower-staleness.sh"
        _wt_cur_rc=0
        _wt_cur_list=$(watchtower_stale_sources "$_wt_cur_pid" "$(watchtower_web_dir)") || _wt_cur_rc=$?
        if [ "$_wt_cur_rc" -eq 0 ]; then
            _wt_cur_n=$(printf '%s\n' "$_wt_cur_list" | grep -c .)
            _wt_cur_sample=$(printf '%s\n' "$_wt_cur_list" | head -3 | while IFS= read -r _f; do basename "$_f"; done | tr '\n' ' ')
            warn "Watchtower serving stale code: pid $_wt_cur_pid predates $_wt_cur_n file(s) under web/" \
                 "${_wt_cur_sample}— every web/ change since the process started is inert, including operator review/decision surfaces (G-104)" \
                 "Run: bin/fw watchtower restart"
        elif [ "$_wt_cur_rc" -eq 2 ]; then
            warn "Watchtower currency cannot be determined: pid $_wt_cur_pid is running but $(watchtower_web_dir) is missing" \
                 "a missing web tree is not evidence of currency (T-4132)" \
                 "Run: bin/fw watchtower restart"
        else
            pass "Watchtower currency: running pid $_wt_cur_pid is newer than every file under web/"
        fi
    fi
fi

# T-4846: /tmp here is a 32 GB RAM tmpfs shared by every project on the host. It
# filled to 0 MB on 2026-10-27 (killed bats runs left bats-run-* trees there) and
# writes failed quietly, Watchtower's restart among them. WARN only: host state,
# often not ours. One df per run; du only when over, bounded by a timeout.
if [ -f "$FRAMEWORK_ROOT/lib/tmp-hygiene.sh" ]; then
    # shellcheck source=/dev/null
    . "$FRAMEWORK_ROOT/lib/tmp-hygiene.sh"
    _tu_pct="$(fw_config TMP_USE_WARN_PCT 2>/dev/null)"
    case "${_tu_pct:-}" in ''|*[!0-9]*) _tu_pct=85 ;; esac
    _tu_out=$(fw_tmp_usage_verdict "${TMPDIR:-/tmp}" "$_tu_pct") && _tu_rc=0 || _tu_rc=$?
    IFS=$'\t' read -r _tu_v _tu_use _tu_mnt _tu_top <<< "$_tu_out"
    if [ "$_tu_rc" -eq 1 ]; then
        warn "Temp filesystem $_tu_mnt is ${_tu_use}% full (over TMP_USE_WARN_PCT=$_tu_pct)" \
             "largest: $_tu_top — a full tmpfs fails writes quietly (T-4846)" \
             "Remove finished scratch there; AEF's own orphans (aef-bats-*, aef-verify-*) are swept by the next fw test run; other projects' entries are theirs to remove"
    elif [ "$_tu_rc" -eq 2 ]; then
        warn "Temp filesystem check could not run" "$_tu_use" "Check: df -Pk \"\${TMPDIR:-/tmp}\""
    else
        pass "Temp filesystem $_tu_mnt is ${_tu_use}% full (under TMP_USE_WARN_PCT=$_tu_pct)"
    fi
fi

# T-4637 (T-4635 RCA): long-lived agent processes (claude-fw, Watchtower, the
# TermLink hub, tmux servers) in a session-*.scope of a user without linger are
# SIGKILLed when systemd force-tears that slice down under load — six workers and
# the parent died at once on 2026-10-22, with nothing reporting it. Same predicate
# as fw doctor's [host] WARN (G-079). WARN: host state, fixed by the operator.
if ! fw_is_linked_worktree "$PROJECT_ROOT" && [ -f "$FRAMEWORK_ROOT/lib/process_placement.py" ]; then
    _pp_rc=0
    _pp_out=$(python3 "$FRAMEWORK_ROOT/lib/process_placement.py" \
        --watchtower-pid-file "$PROJECT_ROOT/.context/working/watchtower.pid" 2>/dev/null) || _pp_rc=$?
    if [ "$_pp_rc" -eq 1 ]; then
        while IFS= read -r _pp_line; do
            [ -n "$_pp_line" ] || continue
            warn "Fragile process placement: ${_pp_line%% lives in *}" "$_pp_line" \
                 "${_pp_line##*Fix: }"
        done <<< "$_pp_out"
    elif [ "$_pp_rc" -eq 0 ]; then
        pass "Process placement: no long-lived agent process in a non-lingering session scope"
    fi
fi

# T-3317 (OBS-336): exec-bit drift — tracked *.sh / bin/fw whose git index mode
# is 100755 but whose on-disk copy is not executable. Origin: a worker rewrite
# of agents/audit/audit.sh dropped the x-bit and `fw audit` died exit 126 —
# THIS rail, silently disabled by a mode change nothing watched (the T-3105
# class one level up: the audit had no check that it can itself run). FAIL,
# not WARN: a drifted audit.sh means the verdicts this file emits may simply
# stop being emitted. Shared predicate lib/exec-bit-drift.sh (G-079) — same
# helper `fw doctor` WARNs on; never re-derive the ls-files/awk line here.
# Scope worktree: the drift is on-disk mode only; committed content is intact.
if [ -f "$FRAMEWORK_ROOT/lib/exec-bit-drift.sh" ]; then
    # shellcheck source=/dev/null
    . "$FRAMEWORK_ROOT/lib/exec-bit-drift.sh"
    _xbit_repo="${FW_EXEC_BIT_REPO:-$PROJECT_ROOT}"
    if _xbit_list=$(exec_bit_drifted_files "$_xbit_repo"); then
        _xbit_n=$(printf '%s\n' "$_xbit_list" | grep -c .)
        _xbit_sample=$(printf '%s\n' "$_xbit_list" | head -3 | tr '\n' ' ')
        _xbit_join=$(printf '%s\n' "$_xbit_list" | tr '\n' ' ')
        fail "Exec-bit drift: $_xbit_n tracked file(s) indexed 100755 but not executable on disk" \
             "${_xbit_sample}— a drifted script dies exit 126 at exec time; a drifted audit.sh disables this audit rail itself (OBS-336)" \
             "Run: cd $_xbit_repo && chmod +x $_xbit_join" \
             worktree "on-disk mode drift; committed content still 100755"
    else
        _xbit_cand=$(exec_bit_candidates "$_xbit_repo" | grep -c .)
        pass_over "$_xbit_cand" "indexed-100755 script(s) (*.sh + bin/fw)" \
                  "Exec-bit parity: every 100755-indexed script is executable on disk"
    fi
fi

# T-3380: every script the DEPLOYED crontab invokes directly must be executable.
# Strict complement of the T-3317 check above, and the reason that one can pass
# while a scheduled job is dead: its candidate set is "files the index marks
# 100755", so a file committed 100644 is not examined at all. The question this
# answers is not "did disk drift from index?" but "can the things we schedule
# actually run?" — which is what a reader hears the PASS above as saying.
# Origin: agents/monitor/liveness-check.sh, committed 100644, invoked every
# minute for 34 days with 13,680 "Permission denied" failures and no output.
# It was the rail sampling Watchtower liveness, so a 5h35m outage went unseen.
# FAIL, not WARN, on the sibling's reasoning: the job does not run at all.
# Predicate lives in lib/cron_exec_bit.py (L-332/L-408: python stays in its own
# file so the bash side remains parse-safe) — never re-derive the parse inline.
if [ -f "$FRAMEWORK_ROOT/lib/cron_exec_bit.py" ]; then
    _cxb_dir="${FW_CRON_INSTALL_DIR:-/etc/cron.d}"
    _cxb_slug=$(basename "$PROJECT_ROOT" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9_-]/-/g')
    _cxb_target="$_cxb_dir/agentic-audit-${_cxb_slug}"
    if [ -f "$_cxb_target" ] && ! fw_is_linked_worktree "$PROJECT_ROOT"; then
        _cxb_broken=$(python3 "$FRAMEWORK_ROOT/lib/cron_exec_bit.py" "$_cxb_target" 2>/dev/null)
        if [ -n "$_cxb_broken" ]; then
            _cxb_n=$(printf '%s\n' "$_cxb_broken" | grep -c .)
            _cxb_sample=$(printf '%s\n' "$_cxb_broken" | head -3 | cut -f2 | tr '\n' ' ')
            fail "Cron exec-bit: $_cxb_n script(s) in $_cxb_target cannot be executed" \
                 "${_cxb_sample}— cron execs these directly, so each run dies 'Permission denied' and the job produces nothing; a dead sampling rail is invisible by construction" \
                 "Run: chmod +x <path> (and git update-index --chmod=+x <path> if tracked, so it does not come back)" \
                 worktree "host state: $_cxb_dir"
        else
            _cxb_seen=$(python3 "$FRAMEWORK_ROOT/lib/cron_exec_bit.py" --count "$_cxb_target" 2>/dev/null)
            pass_over "${_cxb_seen:-0}" "directly-invoked script(s) in the deployed crontab" \
                      "Cron exec-bit: every script cron execs directly is executable"
        fi
    fi
fi

# T-1722: cron-misload lint — detect dormant USER-field crontab files.
# PL-173 case (2): a source-of-truth crontab at .context/cron/*.crontab uses
# /etc/cron.d/ USER-field syntax ('m h dom mon dow USER cmd') but no matching
# /etc/cron.d/ counterpart exists -> the crontab is dormant (jobs don't run).
# This is the silent-failure mode that ran G-058 for 16 days. The standard
# registry check above only covers the framework's auto-generated
# agentic-audit.crontab; this loop covers every other .context/cron/*.crontab
# (release-mirror-canary, heartbeat, project-specific ad-hoc files, ...).
_cron_lint_dir="$PROJECT_ROOT/.context/cron"
if [ -d "$_cron_lint_dir" ] && fw_is_linked_worktree "$PROJECT_ROOT"; then
    # T-2437 (OBS-077 keystone): sibling of the registry-block worktree-skip
    # (T-2435). This lint reads /etc/cron.d/ for an install under the WORKTREE
    # slug that never exists — cron is installed once from the main checkout
    # under the MAIN slug — so every dormant-crontab FAIL here is a pure worktree
    # artifact. Cron install state is HOST-ENVIRONMENT, not content, so it is
    # owned by the main checkout and skipped in a linked worktree.
    #
    # The content-vs-environment classification (the keystone): a pre-push /
    # audit check may FAIL in a linked worktree ONLY when it measures committed
    # CONTENT drift (self-vendor T-2436, fabric, task YAML, secrets, hook
    # threshold). Checks that measure HOST/working-copy ENVIRONMENT state
    # (cron install at /etc/cron.d/, both legs here and at the registry block)
    # are INFO-skipped — they are managed from main and their absence in a
    # transient worktree is expected, not a regression. See L-486.
    info "Cron-misload lint skipped — linked worktree (cron install is host-level, managed from the main checkout)"
elif [ -d "$_cron_lint_dir" ]; then
    _cron_lint_target_dir="${FW_CRON_INSTALL_DIR:-/etc/cron.d}"
    _cron_lint_slug=$(basename "$PROJECT_ROOT" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9_-]/-/g')
    for _cf in "$_cron_lint_dir"/*.crontab; do
        [ -f "$_cf" ] || continue
        _cf_base=$(basename "$_cf" .crontab)
        # Skip the framework's own crontab -- handled by the registry check above.
        [ "$_cf_base" = "agentic-audit" ] && continue
        # USER-field syntax detection: any non-comment / non-VAR= line whose
        # first field is cron-numeric (digits/*/-/,) AND whose 6th field looks
        # like a Unix username (starts with [a-z_] then [a-z0-9_-]*).
        _cf_userlike=$(awk '
            /^[[:space:]]*#/ { next }
            /^[[:space:]]*$/ { next }
            /^[A-Z_][A-Z0-9_]*=/ { next }
            NF >= 7 && $1 ~ /^[0-9*,/-]+$/ && $6 ~ /^[a-z_][a-z0-9_-]*$/ { print "yes"; exit }
        ' "$_cf" 2>/dev/null)
        [ "$_cf_userlike" = "yes" ] || continue
        # Find a matching install. Try canonical names first, then content match.
        _cf_install=""
        for _cand in \
            "$_cron_lint_target_dir/$_cf_base" \
            "$_cron_lint_target_dir/termlink-$_cf_base" \
            "$_cron_lint_target_dir/${_cron_lint_slug}-$_cf_base"; do
            if [ -f "$_cand" ]; then
                _cf_install="$_cand"
                break
            fi
        done
        if [ -z "$_cf_install" ]; then
            # Content fallback: pick the first command in the crontab and search
            # /etc/cron.d/ for any file containing it.
            _cf_sig=$(awk '/^[0-9*]/ { for (i=7; i<=NF; i++) printf "%s ", $i; print ""; exit }' "$_cf" 2>/dev/null \
                | head -c 80)
            if [ -n "$_cf_sig" ] && [ -d "$_cron_lint_target_dir" ]; then
                _cf_install=$(grep -lF "$_cf_sig" "$_cron_lint_target_dir"/* 2>/dev/null | head -n1)
            fi
        fi
        if [ -n "$_cf_install" ]; then
            pass "cron(${_cf_base}): USER-field syntax installed at $_cf_install"
        else
            # T-3126: host-state comparand ($_cron_lint_target_dir).
            fail "cron(${_cf_base}): USER-field syntax but no install in $_cron_lint_target_dir" \
                 "Source: $_cf. Dormant -- scheduled jobs are not running (PL-173 / G-058 prevention)." \
                 "Install: sudo cp $_cf $_cron_lint_target_dir/${_cron_lint_slug}-$_cf_base && sudo systemctl reload cron" \
                 worktree "host state: $_cron_lint_target_dir"
        fi
    done
fi

# T-3095 (T-3093 slice 2): branch hygiene promoted onto the audit cron.
#
# The rail shipped 2026-07-04 with exactly one caller — `bin/fw doctor` — and
# doctor appears on ZERO cron lines. So nothing has ever put branch hygiene in
# front of anyone on a schedule, which is why four real strands (43-55 days,
# 202 unlanded commits on one of them) sat unread. This block is the same
# promotion `bin/fw doctor` -> audit that T-1771/T-1942/T-1943 did for cron
# drift: same surface, same cron, no new alert channel.
#
# It CALLS lib/branch-hygiene.sh rather than mirroring its classification. The
# cron-drift precedent above mirrored doctor's logic, and that second copy is
# the L-399 producer/consumer split this slice deliberately does not repeat —
# there is one predicate (fw_branch_hygiene) and both surfaces read it.
#
# WARN, never FAIL: T-3093 ruled out a blocking gate and per-strand auto-filing
# because both act on a signal whose false-positive rate was only fixed in
# slice 1 (T-3094 — recency, not behind-count), and both are much harder to
# walk back than a WARN. Audit's exit code is therefore unchanged by branch
# findings alone: warnings exit 1, never 2.
_bh_lib="$FRAMEWORK_ROOT/lib/branch-hygiene.sh"
if [ -f "$_bh_lib" ] && git -C "$PROJECT_ROOT" rev-parse --git-dir >/dev/null 2>&1; then
    if fw_is_linked_worktree "$PROJECT_ROOT"; then
        # Same guard and same reasoning as the cron blocks above (T-2435 /
        # T-2437, OBS-077): branch hygiene is a whole-repository concern
        # evaluated from the canonical checkout. A linked worktree derives a
        # different branch set and would report its own transient branch as
        # debris. Environment state, not content state -> INFO, never WARN.
        info "Branch hygiene skipped — linked worktree (branch set is whole-repo, evaluated from the main checkout)"
    elif ! git -C "$PROJECT_ROOT" rev-parse --verify -q origin/master >/dev/null 2>&1 \
         && ! git -C "$PROJECT_ROOT" rev-parse --verify -q master >/dev/null 2>&1; then
        # fw_branch_hygiene returns silently when there is no master lineage to
        # judge against — indistinguishable at the call site from a tidy repo.
        # Reporting that as "clean" is the false-green class this framework has
        # hit repeatedly (T-2732, OBS-185): a check that could not run must not
        # report as a check that ran and found nothing.
        info "Branch hygiene skipped — no master lineage to judge against (origin/master and master both absent)"
    else
        source "$_bh_lib"
        _bh_out=$(fw_branch_hygiene "$PROJECT_ROOT" 2>/dev/null || true)
        if [ -n "$_bh_out" ]; then
            _bh_count=$(printf '%s\n' "$_bh_out" | grep -c .)
            # T-3092: class-representative, not positional. A flat `head -N` is
            # what hid every remote finding in doctor (0 of 4 shown on this repo)
            # because emission order is local -> worktree -> remote and the local
            # classes filled the cap. Audit prints more sections than doctor, so
            # a truncated class here is even less likely to be noticed.
            _bh_shown=$(printf '%s\n' "$_bh_out" | fw_branch_hygiene_head 12 | sed '2,$s/^/         /')
            _bh_full="bash -c 'source \"$_bh_lib\"; fw_branch_hygiene \"$PROJECT_ROOT\"'"
            if [ "$_bh_count" -gt 12 ]; then
                _bh_shown="$_bh_shown
         … $((_bh_count - 12)) more (shown lines are one-per-class, not the worst)"
            fi
            # T-3194: name the branch the scan actually measured against.
            # A literal `master` here sends the operator to merge the older
            # tree into the newer one — remediation that undoes the finding.
            _bh_devname=$(_fw_bh_dev_name "$PROJECT_ROOT")
            _bh_fix="Cleanup: git branch -d <name> (merged); fw integrate run ${_bh_devname} (overdue merge-back). Full list: $_bh_full"
            # T-3510 (OBS-547): this mitigation line is an INSTRUCTION, and on
            # 2026-09-26 a batch-merge worker followed it into a deliberately parked
            # branch — taking the `fw arc close` sovereignty gate off by default.
            # Never recommend landing a branch the scan has just reported as
            # unlanded ON PURPOSE.
            _bh_ubd=$(printf '%s\n' "$_bh_out" | grep -c '^unlanded-by-design ')
            if [ "${_bh_ubd:-0}" -gt 0 ] && [ "${_bh_ubd:-0}" -eq "${_bh_count:-0}" ]; then
                _bh_fix="No landing is owed: every finding is unlanded-by-design — each branch is unlanded because its governing task is PARKED. Do NOT merge or batch-land them; resolve the task first. Full list: $_bh_full"
            elif [ "${_bh_ubd:-0}" -gt 0 ]; then
                _bh_fix="$_bh_fix — ${_bh_ubd} finding(s) are unlanded-by-design: their governing tasks are PARKED. EXCLUDE those branches from any merge or batch landing."
            fi
            if printf '%s\n' "$_bh_out" | grep -q '^parked-but-landed '; then
                _bh_fix="$_bh_fix — PARKED-BUT-LANDED present: a parked task's code is already live in ${_bh_devname}. Reconcile the task record against the tree before anything else, and do not delete the branch to make the finding go away."
            fi
            if printf '%s\n' "$_bh_out" | grep -q '^diverged-fork '; then
                # T-100195 (RCA T-100194): a fork is BOTH ahead and behind, so a
                # go-live `git merge` conflicts and a one-way `fw integrate`
                # cannot absorb what the target has. Different remedy, so it has
                # to be named separately or the mitigation is wrong.
                _bh_fix="$_bh_fix — FORK present: reconcile while small (merge origin/${_bh_devname} INTO the branch, or reset if its commits already landed). Do NOT use fw integrate on a fork."
            fi
            warn "Branch hygiene: $_bh_count finding(s) — stale branches, worktrees or remote refs" \
                 "$_bh_shown" \
                 "$_bh_fix"
        else
            pass "Branch hygiene: no stale branches, worktrees or remote refs"
        fi
    fi
fi

# T-1631 (B-3b of T-1626): Hook-failure threshold check.
# Reads .hook-counter + .hook-failure-counter (T-1628 telemetry) and
# warns if any hook is failing in production over threshold. Does NOT
# auto-register here — that's --register. Audit surfaces the signal;
# operator runs `fw concerns scan-hooks --register` (or cron job) to
# materialize G-entries.
HOOK_THRESHOLD_HELPER="$FRAMEWORK_ROOT/lib/hook-threshold.py"
HOOK_COUNTER_FILE="$PROJECT_ROOT/.context/working/.hook-counter"
if [ -f "$HOOK_THRESHOLD_HELPER" ] && [ -f "$HOOK_COUNTER_FILE" ]; then
    hook_threshold_out=$(PROJECT_ROOT="$PROJECT_ROOT" python3 "$HOOK_THRESHOLD_HELPER" 2>/dev/null)
    if [ -n "$hook_threshold_out" ]; then
        hook_failing=$(echo "$hook_threshold_out" | grep -c "^FAIL|" || true)
        warn "Hook threshold: $hook_failing hook(s) failing over threshold (T-1626)" \
             "$hook_threshold_out" \
             "Run: python3 $FRAMEWORK_ROOT/lib/hook-threshold.py --register (or fw upgrade if witness pattern)"
    else
        pass "Hook threshold: no hooks failing over threshold"
    fi
fi

# T-3062: the T-1845 whole-tree scanners used to live here, inside `structure`.
# They now live in SECTION 1b below. See that block for why.

# T-2244: Self-vendor drift FAIL (F2 N×M daily-cron backstop). Mirrors
# `bin/fw doctor` Check 2b (T-1434 + T-2243) and the pre-push gate
# (T-2240/T-2241). Audit is the third surface — daily cron catches any
# drift that slipped past the developer-facing gates (e.g.
# FW_SKIP_SELF_VENDOR_CHECK=1 push followed by forgotten follow-up).
#
# Only runs when PROJECT_ROOT == FRAMEWORK_ROOT (framework-repo audit).
# On consumer projects, .agentic-framework/ IS the source, not vendored.
# Per-class counters (libs + templates) so neither class can bury the
# other in the FAIL report — same pattern as T-2243 doctor leg.
check_self_vendor_drift() {
    if [ "$PROJECT_ROOT" != "$FRAMEWORK_ROOT" ]; then
        return 0
    fi
    if [ ! -d "$FRAMEWORK_ROOT/.agentic-framework" ]; then
        return 0
    fi

    local _sv_libs=0 _sv_tpl=0
    local _sv_libs_list="" _sv_tpl_list=""
    # T-3126: of the drifting pairs, how many still drift in HEAD. A pair whose
    # committed blobs already agree is drift a concurrent session created in the
    # working tree — real for `fw vendor self`, absent from every ref.
    local _sv_libs_head=0 _sv_tpl_head=0
    local _sv_git_ok=0
    _t3126_git_ok "$FRAMEWORK_ROOT" && _sv_git_ok=1

    # T-5823: the file set `fw vendor self` syncs (shared with lib/upgrade.sh).
    declare -F _sv_source_files >/dev/null 2>&1 || \
        source "$FRAMEWORK_ROOT/lib/self-vendor-files.sh" 2>/dev/null || true
    declare -F _sv_source_files >/dev/null 2>&1 || \
        warn "Self-vendor drift: files MISSING from the copy NOT CHECKED (lib/self-vendor-files.sh not loadable, T-5823)" \
             "Only files already present in .agentic-framework/ were compared" \
             "Restore lib/self-vendor-files.sh, then re-run"

    # libs class: .agentic-framework/{bin,lib,agents,web,policy,tools}/* vs source.
    # A file the copy lacks is drift too (T-5823); cmp fails on it.
    while IFS= read -r _vf; do
        [ -n "$_vf" ] || continue
        local _rel="${_vf#$FRAMEWORK_ROOT/.agentic-framework/}"
        local _src="$FRAMEWORK_ROOT/$_rel"
        if [ -f "$_src" ] && ! cmp -s "$_vf" "$_src" 2>/dev/null; then
            _sv_libs=$((_sv_libs + 1))
            if [ "$_sv_libs" -le 5 ]; then
                _sv_libs_list="$_sv_libs_list $_rel"
            fi
            # Cannot read git → count every pair as committed (fail-safe → ref).
            if [ "$_sv_git_ok" != "1" ] || _t3126_pair_drifts_in_head "$FRAMEWORK_ROOT" "$_rel"; then
                _sv_libs_head=$((_sv_libs_head + 1))
            fi
        fi
    # T-2304 (OBS-068) + T-2307 (follow-on): `*.md` is in scope for parity with
    # `_self_vendor_agents` (T-2266+T-2304) and `_self_vendor_libs` (T-2307).
    # AGENT.md intelligence files + lib/templates/*.md siblings drift silently
    # between source and vendored copies. Audit scans bin/lib/agents/web with
    # the same filter; bin has no tracked .md content (no-op there); lib/agents
    # both have tracked .md siblings and both helpers now sync them recursively
    # via `bin/fw vendor self`. Net: audit FAIL → helper SYNC closure, no
    # `fw vendor` full-mode fallback needed.
    # T-2502: `-name "claude-fw"` added — the extensionless operator auto-restart
    # wrapper (bin/claude-fw) matches neither `*.sh`/`*.py`/`*.md` nor `fw`, so the
    # vendored copy drifted undetected (sibling of T-2501's on-PATH drift). Parity:
    # `_self_vendor_shim` (lib/upgrade.sh) now syncs claude-fw too, so this FAIL is
    # clearable via `fw vendor self` (L-399 producer/consumer parity).
    # T-2793: bin/ is scanned WHOLE, the other three keep the name filter.
    # bin/ holds executables and nothing else, so a name filter there could only
    # ever be an incomplete list of them — and was: bin/fw-shim and bin/fw-router
    # are extensionless and matched none of *.sh/*.py/fw/claude-fw/*.md, so both
    # sat outside this gate AND outside _self_vendor_shim's sync set. Parity with
    # lib/upgrade.sh:_self_vendor_shim, which now enumerates bin/ the same way.
    # T-5823: the scans below start from the COPY, so they cannot see a file it lacks,
    # and the lib/agents/web one has a name filter. The source-side enumeration covers
    # both; `sort -u` counts a file found by both once. A class with no directory in
    # the copy is skipped, as the _self_vendor_* helpers do.
    done < <({
        for _svcls in bin lib agents web policy tools; do
            [ -d "$FRAMEWORK_ROOT/.agentic-framework/$_svcls" ] || continue
            _sv_source_files "$FRAMEWORK_ROOT" "$_svcls" 2>/dev/null \
                | awk -v r="$FRAMEWORK_ROOT/" '{ print r ".agentic-framework/" substr($0, length(r) + 1) }'
        done
        find "$FRAMEWORK_ROOT/.agentic-framework/bin" -type f ! -name "*.pyc" 2>/dev/null
        find "$FRAMEWORK_ROOT/.agentic-framework/lib" "$FRAMEWORK_ROOT/.agentic-framework/agents" "$FRAMEWORK_ROOT/.agentic-framework/web" -type f \( -name "*.sh" -o -name "*.py" -o -name "fw" -o -name "claude-fw" -o -name "*.md" \) 2>/dev/null
        # T-4392: tools/ scanned whole (minus *.pyc), parity with _self_vendor_tools.
        find "$FRAMEWORK_ROOT/.agentic-framework/tools" -path '*/__pycache__' -prune -o -type f ! -name "*.pyc" -print 2>/dev/null
        # T-2661: root single-file payload, parity with lib/upgrade.sh
        # _self_vendor_root_data (same list, kept literal here: audit does not
        # source upgrade.sh).
        for _svrd in .secret-scan-patterns .secret-scan-allowlist status-transitions.yaml metrics.sh; do
            printf '%s\n' "$FRAMEWORK_ROOT/.agentic-framework/$_svrd"
        done
    } | sort -u)

    # templates class: .agentic-framework/.tasks/templates/*.md vs source
    if [ -d "$FRAMEWORK_ROOT/.agentic-framework/.tasks/templates" ]; then
        while IFS= read -r _vf; do
            [ -f "$_vf" ] || continue
            local _rel="${_vf#$FRAMEWORK_ROOT/.agentic-framework/}"
            local _src="$FRAMEWORK_ROOT/$_rel"
            if [ -f "$_src" ] && ! cmp -s "$_vf" "$_src" 2>/dev/null; then
                _sv_tpl=$((_sv_tpl + 1))
                if [ "$_sv_tpl" -le 5 ]; then
                    _sv_tpl_list="$_sv_tpl_list $_rel"
                fi
                if [ "$_sv_git_ok" != "1" ] || _t3126_pair_drifts_in_head "$FRAMEWORK_ROOT" "$_rel"; then
                    _sv_tpl_head=$((_sv_tpl_head + 1))
                fi
            fi
        done < <(find "$FRAMEWORK_ROOT/.agentic-framework/.tasks/templates" -type f -name "*.md" 2>/dev/null)
    fi

    if [ "$_sv_libs" -eq 0 ] && [ "$_sv_tpl" -eq 0 ]; then
        pass "Self-vendor drift: vendored .agentic-framework/ in sync with source (libs + templates)"
        return 0
    fi

    if [ "$_sv_libs" -gt 0 ]; then
        # T-2436 (OBS-076): the T-2247 comment claimed `fw vendor self` only syncs
        # .agentic-framework/lib/, so this recommended full `fw vendor`. That is
        # STALE — since T-2264/T-2266/T-2267 `fw vendor self` runs all six helpers
        # (libs+templates+policy+shim+agents+web) = bin+lib+agents+web, the exact
        # scope this libs-class check scans. Recommend `fw vendor self` so the
        # FAIL's fix command AGREES with the canonical sync verb (and with
        # `fw vendor self --check`, the read-only verifier added in T-2436).
        # T-3126: ref-scoped iff at least one drifting pair still drifts in HEAD.
        fail "Self-vendor drift: libs class — $_sv_libs file(s) out of sync (T-2244)" \
             "First $([ $_sv_libs -gt 5 ] && echo 5 || echo $_sv_libs):$_sv_libs_list" \
             "Run: fw vendor self  (syncs all vendored .agentic-framework/ classes — verify with: fw vendor self --check)" \
             "$([ "$_sv_libs_head" -gt 0 ] && echo ref || echo worktree)" \
             "$_sv_libs_head of $_sv_libs drifting pair(s) also drift in HEAD"
    fi
    if [ "$_sv_tpl" -gt 0 ]; then
        # Templates class is correctly scoped to 'fw vendor self' — it syncs
        # .tasks/templates as a sibling of lib/ (lib/upgrade.sh _self_vendor_templates).
        fail "Self-vendor drift: templates class — $_sv_tpl file(s) out of sync (T-2244)" \
             "First $([ $_sv_tpl -gt 5 ] && echo 5 || echo $_sv_tpl):$_sv_tpl_list" \
             "Run: fw vendor self  (sync .agentic-framework/ templates with source)" \
             "$([ "$_sv_tpl_head" -gt 0 ] && echo ref || echo worktree)" \
             "$_sv_tpl_head of $_sv_tpl drifting pair(s) also drift in HEAD"
    fi
}
check_self_vendor_drift

# T-3443: both check_invariant_suite and check_dead_negation_lint below scan
# $FRAMEWORK_ROOT/tests — a property of the framework repository, not of
# whatever project PROJECT_ROOT points at. Before this, a fixture project audit
# (PROJECT_ROOT = a synthetic 3-file dir, FRAMEWORK_ROOT = this repo, e.g. any
# bats test that shells `audit.sh --sections structure`) paid the full cost of
# both checks anyway: `timeout 300 bats tests/lint/` (110 tests) plus the
# dead-negation source scan. Measured 2026-09-22: one such fixture audit inside
# tests/unit/fabric_watch_pattern_fitness.bats took ~4 min; that file shells six,
# so it alone needed 24+ min, and any verification line bundling it under
# `timeout 900` exited 124 regardless of host load (T-3435's close was blocked
# twice on exactly this).
#
# Resolves both paths (`pwd -P`) rather than comparing the raw strings, so a
# symlinked or trailing-slash PROJECT_ROOT does not read as a different
# directory than an unresolved FRAMEWORK_ROOT.
_t3443_project_is_framework_root() {
    local _p _f
    _p=$(cd "$PROJECT_ROOT" 2>/dev/null && pwd -P) || return 1
    _f=$(cd "$FRAMEWORK_ROOT" 2>/dev/null && pwd -P) || return 1
    [ -n "$_p" ] && [ "$_p" = "$_f" ]
}

# T-2837: run the structural invariant suite (tests/lint/) from audit.
#
# The suite had a runner since T-2697 (`fw test invariants`, and inside
# `fw test all`) but nothing invoked it on a schedule: 25 cron jobs, of which
# five run `fw audit`, and none ran any test suite. So a red invariant could sit
# unread indefinitely while every automated surface stayed green — which is what
# happened. `help-router-parity` was red while 20 verbs drifted out of `fw help`
# (T-2836), and `config-registry-parity` was red for two config keys that never
# reached /config (T-2838). Both were found by hand, not by the guards that were
# already asserting them correctly.
#
# Placed in the STRUCTURE section so it inherits the */30 cron and the pre-push
# audit. Cost is 51 tests in ~6s, measured — negligible against a 30-minute job.
#
# A missing bats emits WARN, never a silent pass: "not checked" and "checked and
# clean" are different states, and collapsing them is the exact failure mode this
# check exists to end.
check_invariant_suite() {
    if ! _t3443_project_is_framework_root; then
        info "Invariant suite (tests/lint) skipped — framework-repo property; PROJECT_ROOT is not the framework repo"
        return 0
    fi

    local _dir="$FRAMEWORK_ROOT/tests/lint"
    [ -d "$_dir" ] || return 0
    ls "$_dir"/*.bats >/dev/null 2>&1 || return 0

    if ! command -v bats >/dev/null 2>&1; then
        warn "Invariant suite (tests/lint) NOT CHECKED — bats is not installed (T-2837)" \
             "tests/lint/ holds the structural invariants (router↔help parity, config-registry parity, single-vendor-writer); none were evaluated this run" \
             "Install bats, or run the suite where bats exists: fw test invariants"
        return 0
    fi

    local _out _red _total
    # T-4623: file-parallel when GNU parallel is present (bats --jobs needs it). Serial, this
    # suite was ~50-60s of the pre-push budget on a loaded host; 8 jobs ran it in ~21s with the
    # same 149 results. Tests inside one file stay serial (--no-parallelize-within-files):
    # several share a file-level fixture. Without parallel it runs serially, as before.
    local -a _jobs_args=()
    if command -v parallel >/dev/null 2>&1; then
        _jobs_args=(--jobs 8 --no-parallelize-within-files)
    fi
    _out=$(cd "$FRAMEWORK_ROOT" && _audit_bounded -t 0 timeout 300 bats "${_jobs_args[@]}" tests/lint/ 2>&1) || true
    _red=$(printf '%s\n' "$_out" | grep -c '^not ok' || true)
    _total=$(printf '%s\n' "$_out" | grep -cE '^(not ok|ok) ' || true)

    if [ "$_red" -eq 0 ]; then
        # T-2837 hand-implemented the zero-population WARN here; T-3105 folded it
        # onto the shared verb so there is one definition of the rule. The
        # bespoke evidence and mitigation are preserved verbatim — a harness that
        # emits no TAP at all is a more specific diagnosis than "set empty".
        # T-3302 (A4): the message names its corpus — "Invariant suite green"
        # read like the whole test corpus was green while only tests/lint ran.
        pass_over "$_total" "structural invariant(s) (tests/lint/)" "Invariant suite (tests/lint) green" \
             "bats ran but emitted neither 'ok' nor 'not ok' — a harness error, not a green suite (T-2837)" \
             "Run manually and read the output: fw test invariants"
        return 0
    fi

    # T-3126: decide, per RED test, whether the failure is a property of the
    # COMMIT or of the working tree. The origin case (2026-08-23) was two
    # UNTRACKED tests/lint/*.bats files a concurrent session had dropped in: bats
    # collects them, an invariant goes red, and a ref containing neither file is
    # refused.
    #
    # Two independent grounds make one RED test worktree-scoped:
    #   (a) the .bats file DECLARING it is untracked-in-HEAD or modified-vs-HEAD
    #       — the assertion itself is not in any ref;
    #   (b) its failure evidence names at least one repo path and EVERY path it
    #       names is untracked-in-HEAD or modified-vs-HEAD — the assertion is
    #       committed, but everything it is complaining about is not. This is the
    #       shape of `no-untracked-test-files.bats`, whose whole subject is files
    #       that exist nowhere but the working tree.
    # The declaring file named by bats's own `(in test file …)` line is excluded
    # from (b)'s path harvest: it is present in every failure block and is
    # normally committed, so counting it would make (b) unreachable.
    #
    # The whole FINDING is worktree-scoped only when EVERY red test is, and at
    # least one was attributable. Any red test in committed code about committed
    # content, and any red test that cannot be attributed at all, makes it
    # ref-scoped — a mixture must keep blocking.
    local _inv_scope="ref" _inv_reason=""
    local _inv_dirty=0 _inv_clean=0 _inv_unattributed=0
    if _t3126_git_ok "$FRAMEWORK_ROOT"; then
        local _inv_decl _inv_evs _inv_ev _inv_any_ev _inv_all_unc
        while IFS='|' read -r _inv_decl _inv_evs; do
            if [ -z "$_inv_decl" ] && [ -z "$_inv_evs" ]; then
                _inv_unattributed=$((_inv_unattributed + 1))
                continue
            fi
            # (a) the assertion itself is not committed
            if [ -n "$_inv_decl" ] && _t3126_path_uncommitted "$FRAMEWORK_ROOT" "$_inv_decl"; then
                _inv_dirty=$((_inv_dirty + 1))
                continue
            fi
            # (b) everything the assertion names is not committed
            _inv_any_ev=0; _inv_all_unc=1
            local _oldifs="$IFS"; IFS=';'
            for _inv_ev in $_inv_evs; do
                [ -z "$_inv_ev" ] && continue
                _inv_any_ev=1
                _t3126_path_uncommitted "$FRAMEWORK_ROOT" "$_inv_ev" || _inv_all_unc=0
            done
            IFS="$_oldifs"
            if [ "$_inv_any_ev" = "1" ] && [ "$_inv_all_unc" = "1" ]; then
                _inv_dirty=$((_inv_dirty + 1))
            else
                _inv_clean=$((_inv_clean + 1))
            fi
        done < <(printf '%s\n' "$_out" | python3 "$FRAMEWORK_ROOT/lib/bats_red_attribution.py" "$FRAMEWORK_ROOT" 2>/dev/null)

        if [ "$_inv_clean" -eq 0 ] && [ "$_inv_unattributed" -eq 0 ] && [ "$_inv_dirty" -gt 0 ]; then
            _inv_scope="worktree"
            _inv_reason="all $_inv_dirty RED test(s) are about state not committed to HEAD"
        else
            _inv_reason="$_inv_clean RED test(s) about committed content, $_inv_unattributed unattributed"
        fi
    else
        _inv_reason="git HEAD unreadable — scope undecidable, defaulting to ref"
    fi

    fail "Invariant suite (tests/lint): $_red of $_total structural invariant(s) RED (T-2837)" \
         "$(printf '%s\n' "$_out" | grep '^not ok' | head -3 | sed 's/^not ok [0-9]* //' | tr '\n' ';')" \
         "Run: fw test invariants" \
         "$_inv_scope" "$_inv_reason"
}
check_invariant_suite

# T-3191: run the dead-negation lint (tools/bats-dead-negation-lint.py, T-3138)
# from a gate nothing has to choose to run.
#
# T-3138 measured 106 inert `! cmd` bats assertions and shipped the linter, but
# wired it into no runner: no audit section, no `fw test lint`, no cron, no
# hook. T-3190 reintroduced the exact class two days later in a brand-new
# suite (tests/unit/t3190_release_master_ff.bats) and it went green on every
# surface that ran — only mutation testing (not a scheduled check) caught it.
#
# Placed here, not in `fw test lint`, because `fw test lint` has the identical
# defect this whole section exists to close: nothing schedules it either (see
# the T-2837 comment on check_invariant_suite above — 25 cron jobs, 5 run `fw
# audit`, none ran a test suite). Audit is the one surface that is both
# cron'd (`*/30 * * * * ... audit --section structure ...`) and gates
# `git push` (pre-push runs agents/audit/audit.sh directly) — a red finding
# here is unavoidable, not opt-in.
#
# Placed inline (not report-read like check_unit_suite_report below) because
# the cost profile is opposite tests/unit's: this is a pure Python source-text
# scan over *.bats files, no subprocess, no bats binary required, no timeout
# risk. Measured: ~748 files in well under a second.
check_dead_negation_lint() {
    if ! _t3443_project_is_framework_root; then
        info "Dead-negation lint (tests/) skipped — framework-repo property; PROJECT_ROOT is not the framework repo"
        return 0
    fi

    local _tool="$FRAMEWORK_ROOT/tools/bats-dead-negation-lint.py"
    [ -f "$_tool" ] || return 0
    local _dir="$FRAMEWORK_ROOT/tests"
    [ -d "$_dir" ] || return 0
    [ -n "$(find "$_dir" -name '*.bats' -print -quit 2>/dev/null)" ] || return 0

    local _json
    _json=$(python3 "$_tool" "$_dir" --json 2>/dev/null) || true
    local _dead _scanned
    _dead=$(printf '%s' "$_json" | python3 -c "import json,sys
try:
    print(json.load(sys.stdin).get('dead',''))
except Exception:
    print('')" 2>/dev/null)
    _scanned=$(printf '%s' "$_json" | python3 -c "import json,sys
try:
    print(json.load(sys.stdin).get('files_scanned',''))
except Exception:
    print('')" 2>/dev/null)

    case "$_dead" in
        ''|*[!0-9]*)
            warn_unenumerable "dead-negation lint output (tests/)" \
                "Dead-negation lint (tests/) NOT CHECKED" \
                "python3 tools/bats-dead-negation-lint.py tests/ --json produced no parseable JSON" \
                "Run manually: python3 tools/bats-dead-negation-lint.py tests/"
            return 0
            ;;
    esac

    if [ "$_dead" -eq 0 ]; then
        pass_over "$_scanned" "bats file(s) scanned for dead negations (tests/, T-3138/T-3191)" \
            "Dead-negation lint (tests/) clean"
        return 0
    fi

    # Scope (T-3126 discipline): worktree only if every flagged file is
    # uncommitted-vs-HEAD — a dead negation living solely in an untracked or
    # locally-modified file is not a property of the ref being pushed.
    local _files _f _scope="ref" _reason="" _any=0 _all_unc=1
    _files=$(printf '%s' "$_json" | python3 -c "import json,sys
try:
    d = json.load(sys.stdin)
    print('\n'.join(sorted({f['path'] for f in d.get('findings', [])})))
except Exception:
    pass" 2>/dev/null)
    if _t3126_git_ok "$FRAMEWORK_ROOT" && [ -n "$_files" ]; then
        while IFS= read -r _f; do
            [ -z "$_f" ] && continue
            _any=1
            local _rel="${_f#"$FRAMEWORK_ROOT"/}"
            _t3126_path_uncommitted "$FRAMEWORK_ROOT" "$_rel" || _all_unc=0
        done <<< "$_files"
        if [ "$_any" -eq 1 ] && [ "$_all_unc" -eq 1 ]; then
            _scope="worktree"
            _reason="every flagged file is uncommitted-vs-HEAD"
        else
            _reason="at least one flagged file is committed to HEAD"
        fi
    else
        _reason="git HEAD unreadable — scope undecidable, defaulting to ref"
    fi

    fail "Dead-negation lint (tests/): $_dead inert '! cmd' assertion(s) found (T-3138, T-3191)" \
         "$(printf '%s' "$_json" | python3 -c "import json,sys
try:
    d = json.load(sys.stdin)
    for f in d.get('findings', [])[:3]:
        print('%s:%s: %s' % (f['path'], f['line'], f['text']))
except Exception:
    pass" 2>/dev/null | tr '\n' ';')" \
         "Fix each assertion (make it the block's last statement, or guard with a top-level ||) — see tools/bats-dead-negation-lint.py header" \
         "$_scope" "$_reason"
}
check_dead_negation_lint

# T-3302: surface the nightly tests/unit corpus run (agents/audit/unit-suite.sh,
# cron job unit-suite-nightly).
#
# tests/unit holds 615 bats + 191 pytest files and nothing scheduled them; reds
# there were invisible until an adjacent run tripped over them (two found by
# accident on 2026-09-06, OBS-359/OBS-360 → T-3300/T-3301). The corpus is too
# heavy to run from this audit (and its suites themselves spawn
# `audit.sh --section structure`, contending this very lock), so the run is
# nightly and this check only READS the report it leaves behind:
#   FAIL — the run RECORDED failures (complete or not — T-3602), or a complete
#          run exited non-zero
#   WARN — report missing, unparsable, finished >48h ago (two nightlies), or a
#          partial run (ceiling hit, per-file timeout, files never reached) that
#          recorded no failure — "N of M file(s) ran", the rest undetermined
#   PASS — fresh clean complete report, named over the set it examined
# The partial case is the one that is easy to get wrong in both directions. The
# unrun remainder is not a PASS (nothing was proven), but a recorded `not ok` is
# a verdict whether or not the run later hit its ceiling (OBS-587 — treating the
# whole list as unproven hid 46 red files for three weeks).
# The line text names its corpus ("Unit suite (<suite_dir>)", the report's own
# suite_dir relative to PROJECT_ROOT — T-3650; never a literal) — the whole point
# of OBS-361 is that a green line must not answer a broader question than the
# one it examined (same family as the invariant-suite rewording above).
#
# T-3621 — the pre-push RATCHET. The pre-push hook runs `audit.sh --section
# structure` (agents/git/lib/hooks.sh) and nothing else does with exactly that
# scope; the */30 cron runs structure,compliance,quality,discovery and the daily
# run is unscoped. Under that one scope, a red listed in the committed baseline
# (.context/audits/unit-suite/baseline.yaml) and not yet expired grades WARN.
# A red NOT in the baseline, or a baselined red past its expiry, FAILs. Every
# other scope FAILs on every red, baselined or not, so the backlog never reads
# green. A missing or unreadable baseline fails closed (every red FAILs). The
# baseline shrinks via agents/audit/unit_suite_baseline.py regenerate; growing
# it needs `add --i-am-human`.
_audit_is_prepush_scope() {
    [ "${SECTIONS:-}" = "structure" ]
}
check_unit_suite_report() {
    # T-4634: the same grader reads the integration-suite report
    # (FW_UNIT_SUITE_KIND=integration); the kind names the corpus, its report,
    # its cron job and its re-run command on every line.
    local _us_kind="unit-suite" _us_name="Unit suite" _us_noun="unit test(s)"
    local _us_rerun="agents/audit/unit-suite.sh"
    if [ "${FW_UNIT_SUITE_KIND:-unit}" = integration ]; then
        _us_kind="integration-suite" _us_name="Integration suite" _us_noun="integration test(s)"
        _us_rerun="agents/audit/integration-suite.sh"
    fi
    local _us_cron="${_us_kind}-nightly" _us_rel=".context/audits/${_us_kind}/LATEST.yaml"
    # T-4897: re-run with this project's own scheduled command, which carries the
    # consumer's FW_UNIT_SUITE_DIR. The bare default ran an empty corpus at 055.
    local _us_cron_cmd=""
    _us_cron_cmd="$(python3 - "$CONTEXT_DIR/cron-registry.yaml" "$_us_cron" <<'PY' 2>/dev/null
import sys, yaml
try:
    jobs = yaml.safe_load(open(sys.argv[1])) or []
except Exception:
    sys.exit(0)
if isinstance(jobs, dict):
    jobs = jobs.get("jobs") or []
for j in jobs:
    if isinstance(j, dict) and j.get("id") == sys.argv[2] and j.get("command"):
        print(" ".join(str(j["command"]).split()))
        break
PY
)"
    [ -n "$_us_cron_cmd" ] && _us_rerun="$_us_cron_cmd"
    local _report="${FW_UNIT_SUITE_REPORT:-$CONTEXT_DIR/audits/${_us_kind}/LATEST.yaml}"
    local _baseline="${FW_UNIT_SUITE_BASELINE:-$CONTEXT_DIR/audits/${_us_kind}/baseline.yaml}"
    if [ ! -f "$_report" ] && [ -z "$_us_cron_cmd" ]; then
        # T-5781 (ring20, msg d6660dd1): no registry entry means no nightly job, and
        # the by-hand default exits 3 on a consumer without FW_UNIT_SUITE_DIR
        # (T-5775) — name the job to register instead of a command that refuses.
        local _us_fwdir=""
        if [ -n "${FRAMEWORK_ROOT:-}" ] && [ -n "${PROJECT_ROOT:-}" ] \
            && [ "$FRAMEWORK_ROOT" != "$PROJECT_ROOT" ] && [ "${FRAMEWORK_ROOT#"$PROJECT_ROOT"/}" != "$FRAMEWORK_ROOT" ]; then
            _us_fwdir="${FRAMEWORK_ROOT#"$PROJECT_ROOT"/}/"
        fi
        warn "$_us_name NOT CHECKED — no $_us_cron job registered and no report at $_us_rel (T-3302, T-5781)" \
             "Nothing schedules this project's $_us_noun, so their reds stay invisible" \
             "Register it: add a job with id: $_us_cron to .context/cron-registry.yaml, command: FW_UNIT_SUITE_DIR=<your tests dir> PROJECT_ROOT=<project root> <project root>/${_us_fwdir}${_us_rerun} — then ${_us_fwdir}bin/fw cron generate and ${_us_fwdir}bin/fw cron install (installing cron is the operator's)"
        return 0
    fi
    if [ ! -f "$_report" ]; then
        warn "$_us_name NOT CHECKED — no report at $_us_rel (T-3302)" \
             "The scheduled runner ($_us_cron) has not produced a report; its reds are invisible until it does" \
             "Run once by hand: $_us_rerun — or wait for the nightly cron ($_us_cron)"
        return 0
    fi

    # T-3602: fields 8-10 carry run completeness — "<ran> of <expected> file(s)
    # ran", the per-file timeouts by name, and 1 when anything was left
    # undetermined (run ceiling hit, a file killed, or files never reached).
    local _parsed
    # T-3794: argv[4]=1 at the pre-push scope, where an INCOMPLETE run is not
    # graded on its own (fields 19-21: fallback state, graded-run label, note).
    local _us_prepush=0
    _audit_is_prepush_scope && _us_prepush=1
    # T-5342: argv[5] = files that passed at this pre-push (check_prepush_range_tests);
    # their reds in the graded report are stale and do not count for this push.
    local _us_passed=""
    [ "$_us_prepush" = 1 ] && [ "${FW_UNIT_SUITE_KIND:-unit}" = unit ] && _us_passed="${_FW_RANGE_PASSED:-}"
    _parsed=$(python3 - "$_report" "$_baseline" "${PROJECT_ROOT:-}" "$_us_prepush" "$_us_passed" <<'PYEOF' 2>/dev/null
import sys, os, glob, yaml, datetime
def _incomplete(r):
    # T-3794: why a run is no basis for a pre-push grade ("" = complete enough).
    # Per-file timeouts (T-3801/T-3083) are tolerated up to max(10, 5% of the
    # leg's files); ceiling-tagged entries "(...)" are the run being cut off.
    why = []
    if r.get("interrupted"):
        why.append("interrupted")
    if r.get("timed_out"):
        why.append("run ceiling hit")
    for leg in ("bats", "pytest"):
        l = (r.get("legs") or {}).get(leg) or {}
        if "files_completed" not in l:
            continue
        nf = int(l.get("files") or 0)
        done = int(l.get("files_completed") or 0)
        nr = int(l.get("files_not_run") or 0)
        ft = len([f for f in (l.get("files_timed_out") or []) if not str(f).endswith(")")])
        if nr:
            why.append("%s: %d of %d file(s) never reached" % (leg, nr, nf))
        elif done + ft < nf:
            why.append("%s: only %d of %d file(s) finished" % (leg, done, nf))
        if ft > max(10, nf * 0.05):
            why.append("%s: %d per-file timeout(s), over max(10, 5%% of %d)" % (leg, ft, nf))
    return "; ".join(why)
try:
    d = yaml.safe_load(open(sys.argv[1])) or {}
    latest = d
    # T-3794: at pre-push, grade the last COMPLETE run instead of an incomplete
    # LATEST (interrupted after 2 of 730 files graded 0 new reds → WARN → push).
    # Reds the incomplete run DID record still count (a recorded red is a verdict).
    fb_state, fb_label, fb_note = "none", "", ""
    why = _incomplete(d) if (len(sys.argv) > 4 and sys.argv[4] == "1") else ""
    if why:
        fb_state = "missing"
        fb_note = "LATEST (started %s) is INCOMPLETE: %s" % (d.get("started"), why)
        rdir = os.path.dirname(os.path.abspath(sys.argv[1]))
        cands = [os.environ.get("FW_UNIT_SUITE_LAST_COMPLETE") or os.path.join(rdir, "LAST-COMPLETE.yaml")]
        cands += sorted(glob.glob(os.path.join(rdir, "[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9].yaml")), reverse=True)[:14]
        for c in cands:
            try:
                f = yaml.safe_load(open(c))
            except Exception:
                continue
            fl = (f.get("legs") or {}) if isinstance(f, dict) else {}
            if not fl or any("files_completed" not in (fl.get(g) or {}) for g in ("bats", "pytest")) \
                    or _incomplete(f):
                continue
            for g in ("bats", "pytest"):
                fg = fl.get(g) or {}
                got = list(fg.get("failed") or [])
                for n in ((d.get("legs") or {}).get(g) or {}).get("failed") or []:
                    if n not in got:
                        got.append(n)
                fg["failed"], fg["failed_count"] = got, len(got)
                if got and not f.get("runner_exit"):
                    f["runner_exit"] = 1
            fb_state = "used"
            fb_label = "graded last COMPLETE run started %s; LATEST incomplete" % f.get("started")
            fb_note = "Graded the last COMPLETE run (%s, started %s) instead; reds LATEST did record are included. %s. " % (
                os.path.basename(c), f.get("started"), fb_note)
            d = f
            break
        if fb_state == "missing":
            fb_note += "; no complete run on record (LAST-COMPLETE.yaml or a dated report in %s)" % rdir
    # T-5342: drop reds whose file passed at this pre-push, in the graded run
    # and in LATEST (whose recorded reds are otherwise merged in above).
    passed_now = set(x for x in (sys.argv[5] if len(sys.argv) > 5 else "").split(",") if x)
    cleared, cleared_files = 0, set()
    def _red_file(leg, n):
        n = str(n)
        if leg == "bats":
            return n.split(": ", 1)[0]
        return os.path.basename(n.split("::", 1)[0].split(": ", 1)[0])
    if passed_now:
        for rep_ in ([d] if d is latest else [d, latest]):
            for g in ("bats", "pytest"):
                lg = (rep_.get("legs") or {}).get(g) or {}
                keep = []
                for n in lg.get("failed") or []:
                    if _red_file(g, n) in passed_now:
                        if rep_ is d:
                            cleared += 1
                            cleared_files.add(_red_file(g, n))
                    else:
                        keep.append(n)
                if "failed" in lg:
                    lg["failed"], lg["failed_count"] = keep, len(keep)
        if cleared and not any(((d.get("legs") or {}).get(g) or {}).get("failed") for g in ("bats", "pytest")) \
                and not any(((d.get("legs") or {}).get(g) or {}).get("error") for g in ("bats", "pytest")):
            d["runner_exit"] = 0
    # T-4875: reds whose file passed its one retry in the graded run. A red the
    # (incomplete) LATEST recorded again is not a flake: it failed twice.
    flaky = set()
    for e in d.get("suspected_flaky") or []:
        if isinstance(e, dict):
            flaky.add((e.get("leg"), str(e.get("name"))))
    if d is not latest:
        for g in ("bats", "pytest"):
            for n in ((latest.get("legs") or {}).get(g) or {}).get("failed") or []:
                flaky.discard((g, str(n)))
    legs = d.get("legs") or {}
    total = failed = 0
    names = []
    reds = []      # T-3621: (leg, name) pairs, matched against the baseline
    errors = []    # leg-level errors: never baselinable
    files = completed = not_run = 0
    per_file = True
    ftimed = []
    for leg in ("bats", "pytest"):
        l = legs.get(leg) or {}
        total += int(l.get("tests") or 0)
        failed += int(l.get("failed_count") or 0)
        names += ["%s: %s" % (leg, n) for n in (l.get("failed") or [])]
        reds += [(leg, str(n)) for n in (l.get("failed") or [])]
        if l.get("error"):
            names.append("%s: %s" % (leg, l["error"]))
            errors.append("%s: %s" % (leg, l["error"]))
        files += int(l.get("files") or 0)
        if "files_completed" in l:
            completed += int(l.get("files_completed") or 0)
            not_run += int(l.get("files_not_run") or 0)
            ftimed += ["%s: %s" % (leg, f) for f in (l.get("files_timed_out") or [])]
        else:
            per_file = False   # pre-T-3602 (v1) report: completion unknown
    rc = d.get("runner_exit")
    rc = 1 if rc is None else int(rc)
    # OBS-392: a run killed at its ceiling. An absent field (pre-T-3302 report
    # shape) reads false, preserving the existing behaviour.
    to = 1 if d.get("timed_out") else 0
    tos = int(d.get("timeout_seconds") or 0)
    age_h = -1
    fin = d.get("finished")
    if fin:
        try:
            t = datetime.datetime.strptime(str(fin), "%Y-%m-%dT%H:%M:%SZ") \
                .replace(tzinfo=datetime.timezone.utc)
            age_h = int((datetime.datetime.now(datetime.timezone.utc) - t)
                        .total_seconds() // 3600)
        except Exception:
            pass
    ran = ("%d of %d file(s) ran" % (completed, files)) if per_file \
        else ("unknown of %d file(s) ran (pre-T-3602 report: no per-file completion)" % files)
    partial = 1 if (to or ftimed or not_run or (per_file and completed < files)) else 0
    # Name EVERY recorded failure, up to a bound that keeps the line readable.
    shown = names[:25]
    if len(names) > 25:
        shown.append("... +%d more in the report" % (len(names) - 25))
    # T-3621: grade each recorded red against the ratchet baseline. "none" /
    # "bad" mean no baseline applies: the caller fails closed on every red.
    bl_state, n_base, new, expired, flaked = "none", 0, [], [], []
    try:
        b = yaml.safe_load(open(sys.argv[2]))
        ents = b.get("entries") if isinstance(b, dict) else None
        if not isinstance(ents, list):
            raise ValueError("no entries list")
        today = datetime.datetime.now(datetime.timezone.utc).date()
        base = {}
        for e in ents:
            try:
                exp_ok = datetime.date.fromisoformat(str(e.get("expires"))) >= today
            except Exception:
                exp_ok = False          # unreadable expiry: treat as expired
            base[(e.get("leg"), str(e.get("name")))] = exp_ok
        bl_state = "ok"
        for leg, n in reds:
            if (leg, n) not in base:
                if (leg, n) in flaky:
                    flaked.append("%s: %s" % (leg, n))
                else:
                    new.append("%s: %s" % (leg, n))
            elif base[(leg, n)]:
                n_base += 1
            else:
                expired.append("%s: %s" % (leg, n))
        new += errors
    except FileNotFoundError:
        bl_state = "none"
    except Exception:
        bl_state = "bad"
    def _bound(xs):
        return "; ".join(xs[:25] + (["... +%d more" % (len(xs) - 25)] if len(xs) > 25 else [])).replace("|", "/")
    # T-3650 (055 framework:pickup @225): name the directory the report
    # measured, relative to PROJECT_ROOT — not a literal that is only true in
    # this repo. No suite_dir in the report → empty → no directory named.
    sd = str(d.get("suite_dir") or "").rstrip("/")
    root = (sys.argv[3] if len(sys.argv) > 3 else "").rstrip("/")
    if sd and root and sd.startswith(root + "/"):
        sd = sd[len(root) + 1:]
    # T-4058: the kept failure-output dir, named relative to PROJECT_ROOT like sd.
    fd = str(d.get("failures_dir") or "").strip("/")
    if fd:
        fd = os.path.join(os.path.dirname(sys.argv[1]), fd)
        if root and fd.startswith(root + "/"):
            fd = fd[len(root) + 1:]
    rcommit = str((d.get("revision") or {}).get("commit") or "") if isinstance(d.get("revision"), dict) else ""
    print("%d|%d|%d|%d|%d|%d|%s|%s|%s|%d|%s|%d|%d|%d|%s|%s|%s|%s|%s|%s|%s|%d|%s|%d|%s|%s" % (
        total, failed, rc, age_h, to, tos,
        "; ".join(shown).replace("|", "/"), ran,
        ", ".join(ftimed).replace("|", "/"), partial,
        bl_state, n_base, len(new), len(expired), _bound(new), _bound(expired),
        sd.replace("|", "/"), fd.replace("|", "/"),
        fb_state, fb_label.replace("|", "/"), fb_note.replace("|", "/"),
        len(flaked), _bound(flaked), cleared, ", ".join(sorted(cleared_files)).replace("|", "/"),
        rcommit))
except Exception:
    pass
PYEOF
)
    if [ -z "$_parsed" ]; then
        warn_unenumerable "$_us_rel" \
             "$_us_name green" \
             "The report exists but could not be parsed — 'could not read' must not render as green (T-3302)" \
             "Inspect the report, then re-run: $_us_rerun"
        return 0
    fi

    local _us_total _us_failed _us_rc _us_age _us_timedout _us_timeout_s _us_names
    local _us_ran _us_ftimed _us_partial
    local _us_bl _us_nbase _us_nnew _us_nexp _us_new _us_exp _us_dir _us_fdir
    local _us_fb _us_fblabel _us_fbnote _us_nflaky _us_flaky _us_ncleared _us_cleared _us_commit
    IFS='|' read -r _us_total _us_failed _us_rc _us_age _us_timedout _us_timeout_s _us_names \
        _us_ran _us_ftimed _us_partial _us_bl _us_nbase _us_nnew _us_nexp _us_new _us_exp _us_dir _us_fdir \
        _us_fb _us_fblabel _us_fbnote _us_nflaky _us_flaky _us_ncleared _us_cleared _us_commit <<< "$_parsed"
    local _us_label="$_us_name${_us_dir:+ ($_us_dir)}"
    # T-5342 (G-138 option b): at pre-push with a known range, every line names
    # the graded report's commit and how many pushed commits are newer than it.
    if [ "$_us_prepush" = 1 ] && [ "${FW_UNIT_SUITE_KIND:-unit}" = unit ] && [ -n "${_FW_RANGE_SPEC:-}" ]; then
        local _us_newer=0 _us_r _us_c _us_stale
        if [ -n "$_us_commit" ] && git -C "$PROJECT_ROOT" cat-file -e "${_us_commit}^{commit}" 2>/dev/null; then
            for _us_r in $_FW_RANGE_SPEC; do
                _us_c=$(git -C "$PROJECT_ROOT" rev-list --count "$_us_r" "^$_us_commit" 2>/dev/null) || _us_c=0
                _us_newer=$(( _us_newer + ${_us_c:-0} ))
            done
            _us_stale="report commit ${_us_commit:0:9}, ${_us_newer} pushed commit(s) newer than it"
        else
            _us_stale="report commit ${_us_commit:-unknown}${_us_commit:+ (not in this repo)}, pushed commits newer than it: unknown"
        fi
        _us_label="$_us_label [$_us_stale]"
    fi
    if [ "${_us_ncleared:-0}" -gt 0 ]; then
        info "$_us_label: ${_us_ncleared} stale red(s) not counted for this push — their file(s) passed at pre-push: ${_us_cleared} (T-5342)"
    fi

    # T-3794: pre-push, incomplete LATEST, nothing complete to grade instead.
    # WARN would let the push through on a run that measured almost nothing.
    if [ "${_us_fb:-none}" = "missing" ]; then
        fail "$_us_label COULD NOT DETERMINE — the latest run is INCOMPLETE and no complete run is on record — pre-push ratchet (T-3794)" \
             "${_us_fbnote}. Grading only the files that ran would read the unmeasured rest as green" \
             "Run the suite to completion and do not interrupt it: $_us_rerun (a complete run writes LAST-COMPLETE.yaml; nightly cron: $_us_cron)"
        return 0
    fi
    # T-3794: the fallback names the run it graded, on every line it emits.
    if [ "${_us_fb:-none}" = "used" ]; then
        _us_label="$_us_label [$_us_fblabel]"
    fi
    # T-4058: a red names the kept failure output, so the assertion text is reachable.
    local _us_kept=""
    [ -n "$_us_fdir" ] && _us_kept="Failure output (assertion text, T-4058) kept at $_us_fdir/. "

    local _us_ceiling_txt="its timeout ceiling"
    [ "${_us_timeout_s:-0}" -gt 0 ] && _us_ceiling_txt="its ${_us_timeout_s}s ceiling"
    local _us_incomplete=""
    [ "${_us_fb:-none}" = "used" ] && _us_incomplete="$_us_fbnote"
    if [ "${_us_partial:-0}" -eq 1 ]; then
        _us_incomplete="${_us_incomplete}Run INCOMPLETE: $_us_ran"
        [ "${_us_timedout:-0}" -eq 1 ] && _us_incomplete="$_us_incomplete; run hit $_us_ceiling_txt"
        [ -n "$_us_ftimed" ] && _us_incomplete="$_us_incomplete; per-file timeout: $_us_ftimed"
        _us_incomplete="$_us_incomplete. Tests in files that did not finish are not determined, not green. "
    fi

    # T-3602 (OBS-587) — recorded failures are verdicts, even from a partial
    # run. A test killed by a ceiling never prints `not ok` (bats) or a FAILED
    # summary line (pytest); every failure in the report FINISHED and failed.
    # OBS-392 (T-3357) discarded the whole list of a timed-out run as a
    # "casualty list". Because the corpus never completed inside its ceiling,
    # that WARN was the only branch that ever ran: 46 bats + 6 pytest files sat
    # red and unreported from 2026-09-08 to 2026-09-30. Only the tests the run
    # never reached are undetermined, and the WARN below still covers them.
    if [ "$_us_failed" -gt 0 ]; then
        # T-3621 ratchet: only the pre-push scope, only with a readable baseline.
        local _us_bl_note=""
        case "${_us_bl:-none}" in
            ok)   _us_bl_note="Ratchet baseline (T-3621): ${_us_nbase} baselined, ${_us_nnew} new, ${_us_nexp} expired, ${_us_nflaky:-0} suspected flaky (passed on retry, T-4875${_us_flaky:+: $_us_flaky}). Only the pre-push scope grades baselined and suspected-flaky reds WARN; this scope FAILs on every red. " ;;
            bad)  _us_bl_note="Ratchet baseline (T-3621) UNREADABLE at $_baseline: failing closed on every red. " ;;
            *)    _us_bl_note="Ratchet baseline (T-3621) absent at $_baseline: failing closed on every red. " ;;
        esac
        if _audit_is_prepush_scope && [ "${_us_bl:-none}" = "ok" ]; then
            if [ "${_us_nnew:-0}" -gt 0 ] || [ "${_us_nexp:-0}" -gt 0 ]; then
                fail "$_us_label: ${_us_nnew} NEW red(s), ${_us_nexp} EXPIRED baselined red(s) — pre-push ratchet (T-3621)" \
                     "${_us_incomplete}NEW (not in baseline): ${_us_new:-none}. EXPIRED (baselined, past expiry): ${_us_exp:-none}. ${_us_nbase} other baselined red(s) grade WARN" \
                     "${_us_kept}New red: fix it or file a task (one bug = one task); only the operator may accept it into the baseline (python3 agents/audit/unit_suite_baseline.py add --i-am-human --name '<name>'). Expired: fix it, or the operator re-arms it the same way. Report: $_us_rel"
                return 0
            fi
            # T-4875: a NEW red whose file passed its one retry is a suspected
            # flake: WARN here, still a FAIL in every other scope.
            if [ "${_us_nflaky:-0}" -gt 0 ]; then
                warn "$_us_label: ${_us_nflaky} suspected flaky red(s) — NEW, but the file passed its one retry — pre-push ratchet grade; the full fw audit still FAILs them (T-4875)" \
                     "${_us_incomplete:-$_us_ran. }Suspected flaky: ${_us_flaky}. Logged with the first run's output in $(dirname "$_us_rel")/flakes.jsonl" \
                     "${_us_kept}Investigate each (T-4866): read the first run's output, file a task per flaky test (one bug = one task)"
            fi
            if [ "${_us_nbase:-0}" -gt 0 ] || [ "${_us_nflaky:-0}" -eq 0 ]; then
            warn "$_us_label: ${_us_nbase} BASELINED red(s), 0 new, 0 expired — pre-push ratchet grade; the full fw audit still FAILs them (T-3621)" \
                 "${_us_incomplete:-$_us_ran. }runner_exit=$_us_rc; baseline: $_baseline. Baselined reds are a known backlog owned by their triage tasks, not green" \
                 "${_us_kept}Fix the reds via their owning tasks (owner: in the baseline); once a nightly run shows them green, shrink the baseline: python3 agents/audit/unit_suite_baseline.py regenerate"
            fi
            # Unchanged rule: a stale report is still called stale.
            if [ "$_us_age" -lt 0 ] || [ "$_us_age" -ge 48 ]; then
                warn "$_us_label report STALE — last run ${_us_age}h ago, threshold 48h (T-3302)" \
                     "The scheduled cron ($_us_cron) has not produced a fresh report; reds since then are invisible" \
                     "Check the schedule (fw cron status, grep 'agentic-cron' syslog) or run by hand: $_us_rerun"
            fi
            return 0
        fi
        fail "$_us_label: $_us_failed of $_us_total $_us_noun RED (T-3302, T-3602)" \
             "${_us_incomplete:-$_us_ran. }${_us_bl_note}runner_exit=$_us_rc; recorded failures: ${_us_names:-none listed}" \
             "${_us_kept}Read the report ($_us_rel), fix or file per red (one bug = one task), re-run: $_us_rerun"
        return 0
    fi

    # No recorded reds, but part of the corpus produced no verdict: WARN, never
    # PASS. The unmeasured remainder is UNKNOWN, not green (OBS-392 still holds
    # for the tests that did not run).
    if [ "${_us_partial:-0}" -eq 1 ]; then
        warn "$_us_label COULD NOT DETERMINE — $_us_ran, no failures recorded (T-3302, T-3602)" \
             "${_us_incomplete}timed_out=$([ "${_us_timedout:-0}" -eq 1 ] && echo true || echo false), runner_exit=$_us_rc, report ${_us_age}h old. The tests that ran recorded no failure; the rest are UNMEASURED, not green" \
             "Get the named files under their per-file cap (FW_UNIT_SUITE_FILE_TIMEOUT) or raise the run budget (FW_UNIT_SUITE_TIMEOUT / FW_UNIT_SUITE_JOBS). Until a run completes, treat the unrun part of the suite as UNKNOWN"
        return 0
    fi

    if [ "$_us_rc" -ne 0 ]; then
        fail "$_us_label: $_us_failed of $_us_total $_us_noun RED (T-3302)" \
             "runner_exit=$_us_rc; first failures: ${_us_names:-none listed}" \
             "${_us_kept}Read the report ($_us_rel), fix or file per red (one bug = one task), re-run: $_us_rerun"
        return 0
    fi

    # A report older than two nightly slots means the schedule itself broke —
    # "checked two days ago" must not keep rendering as "checked".
    if [ "$_us_age" -lt 0 ] || [ "$_us_age" -ge 48 ]; then
        warn "$_us_label report STALE — last run ${_us_age}h ago, threshold 48h (T-3302)" \
             "The scheduled cron ($_us_cron) has not produced a fresh report; reds since then are invisible" \
             "Check the schedule (fw cron status, grep 'agentic-cron' syslog) or run by hand: $_us_rerun"
        return 0
    fi

    pass_over "$_us_total" "${_us_noun}${_us_dir:+ ($_us_dir)}" "$_us_label green" \
         "report parsed but recorded zero tests across both legs — a harness error, not a green corpus (T-3302)" \
         "Run manually and read the output: $_us_rerun"
}

# T-5342 (G-138): at pre-push, RUN the unit test files the pushed range touches.
# The ratchet above grades the last nightly report and runs nothing, so commits
# made after it pushed with their tests never run (2026-11-20: 12 reds, one a
# real regression), and a stale red then blocked the fix's push. Selection and
# runner: agents/audit/unit_suite_range.py. The range comes from the pre-push
# hook (FW_PUSH_RANGE, space-separated A..B); an older installed hook passes
# none, so it falls back to @{upstream}..HEAD — except inside a test harness,
# where an audit run must not start running the real suite. Budget:
# PREPUSH_RANGE_TEST_BUDGET seconds (0 = off; the runner sets 0 in every test it
# starts, so a test that runs the pre-push audit cannot recurse).
# Sets _FW_RANGE_SPEC and _FW_RANGE_PASSED for check_unit_suite_report.
_FW_RANGE_SPEC="" _FW_RANGE_PASSED=""
check_prepush_range_tests() {
    _audit_is_prepush_scope || return 0
    local _rt_budget _rt_range="${FW_PUSH_RANGE:-}" _rt_src="pushed range (pre-push hook)"
    _rt_budget="$(fw_config PREPUSH_RANGE_TEST_BUDGET 120 2>/dev/null)"
    [[ "$_rt_budget" =~ ^[0-9]+$ ]] || _rt_budget=120
    if [ "$_rt_budget" -eq 0 ]; then
        info "Range unit tests off at pre-push (PREPUSH_RANGE_TEST_BUDGET=0) (T-5342)"
        return 0
    fi
    if [ -z "$_rt_range" ]; then
        if [ -n "${BATS_TEST_FILENAME:-}${PYTEST_CURRENT_TEST:-}" ]; then
            info "Range unit tests not run — no FW_PUSH_RANGE, and inside a test harness (T-5342)"
            return 0
        fi
        _rt_range="@{upstream}..HEAD"
        _rt_src="fallback @{upstream}..HEAD — the installed pre-push hook passed no FW_PUSH_RANGE (fw git install-hooks updates it)"
    fi
    local _rt_suite="${FW_UNIT_SUITE_DIR:-$PROJECT_ROOT/tests/unit}"
    if [ ! -d "$_rt_suite" ]; then
        info "Range unit tests: no suite directory at $_rt_suite (T-5342)"
        return 0
    fi
    _FW_RANGE_SPEC="$_rt_range"
    local _rt_out _rt_args=() _r
    _rt_out=$(mktemp -t fw-rangetest-XXXXXX.json 2>/dev/null) || {
        warn "Range unit tests NOT RUN — mktemp failed (T-5342)" "No result file could be created" "Check TMPDIR, re-push"
        return 0
    }
    for _r in $_rt_range; do _rt_args+=(--range "$_r"); done
    local _rt_t0=$SECONDS
    python3 "$FRAMEWORK_ROOT/agents/audit/unit_suite_range.py" run --root "$PROJECT_ROOT" \
        --suite-dir "$_rt_suite" --budget "$_rt_budget" \
        --file-timeout "${FW_UNIT_SUITE_FILE_TIMEOUT:-900}" "${_rt_args[@]}" --out "$_rt_out" \
        < /dev/null 2>/dev/null
    local _rt_secs=$(( SECONDS - _rt_t0 ))
    local _rt_bl="${FW_UNIT_SUITE_BASELINE:-$CONTEXT_DIR/audits/unit-suite/baseline.yaml}"
    local _g
    _g=$(python3 "$FRAMEWORK_ROOT/agents/audit/unit_suite_range.py" grade --result "$_rt_out" --baseline "$_rt_bl" 2>/dev/null)
    rm -f "$_rt_out"
    local _st _nsel _nran _npass _nnew _new _nbase _base _nfl _fl _nun _un _ncut _cut _err _passed _nchg _blok
    IFS='|' read -r _st _nsel _nran _npass _nnew _new _nbase _base _nfl _fl _nun _un _ncut _cut _err _passed _nchg _blok <<< "$_g"
    if [ -z "$_g" ] || [ "${_st:-}" = error ]; then
        warn "Range unit tests NOT RUN — ${_err:-the selector produced no result} (T-5342)" \
             "Range: $_rt_range ($_rt_src). The pushed commits' tests are unmeasured, not green" \
             "Run by hand: python3 agents/audit/unit_suite_range.py run --range '$_rt_range'"
        return 0
    fi
    local _rt_head="Range unit tests ($_rt_range: $_nchg changed file(s), $_nsel test file(s) selected, ${_rt_secs}s, budget ${_rt_budget}s)"
    local _rt_cutnote=""
    [ "${_ncut:-0}" -gt 0 ] && _rt_cutnote=" $_ncut more matched over the cap and were not selected: $_cut."
    if [ "${_nsel:-0}" -eq 0 ]; then
        info "$_rt_head — no unit test file is changed by or names a file changed in the range (T-5342)"
        return 0
    fi
    _FW_RANGE_PASSED="$_passed"
    if [ "${_nnew:-0}" -gt 0 ]; then
        fail "$_rt_head: ${_nnew} red(s) not in the ratchet baseline — graded like a NEW red (T-5342)" \
             "Measured on the working tree at push. Red: $_new.${_rt_cutnote}" \
             "Fix the red before pushing, or file a task for it (one bug = one task); re-run one file: bats <file> / python3 -m pytest <file>"
    fi
    if [ "${_nfl:-0}" -gt 0 ]; then
        warn "$_rt_head: ${_nfl} red(s) passed on the one retry — suspected flaky (T-5342, T-4875)" \
             "Suspected flaky: $_fl" "Investigate each (T-4866); file a task per flaky test"
    fi
    if [ "${_nbase:-0}" -gt 0 ]; then
        warn "$_rt_head: ${_nbase} BASELINED red(s) still red (T-5342, T-3621)" \
             "Baselined: $_base" "Fix them via their owning tasks (owner: in the baseline)"
    fi
    if [ "${_nun:-0}" -gt 0 ]; then
        warn "$_rt_head: ${_nun} selected file(s) NOT RUN or not finished within the budget (T-5342)" \
             "Not determined, not green: $_un.${_rt_cutnote}" \
             "Run them by hand before relying on this push, or raise PREPUSH_RANGE_TEST_BUDGET (bin/fw config set PREPUSH_RANGE_TEST_BUDGET <seconds>)"
    fi
    if [ "${_nnew:-0}" -eq 0 ] && [ "${_nfl:-0}" -eq 0 ] && [ "${_nbase:-0}" -eq 0 ] && [ "${_nun:-0}" -eq 0 ]; then
        if [ "${_ncut:-0}" -gt 0 ]; then
            warn "$_rt_head: all $_npass selected green, but $_ncut matching file(s) were over the cap and not run (T-5342)" \
                 "Partial coverage, not green:${_rt_cutnote}" \
                 "Push in smaller ranges, or run the cut files by hand before relying on this push"
        else
            pass "$_rt_head: all $_npass green (T-5342)"
        fi
    fi
    return 0
}
check_prepush_range_tests
check_unit_suite_report

# T-4634: tests/integration ran in no gate — not at commit, not at pre-push, not
# in the nightly unit run (T-4596 RCA: claude_fw_restart_terminator.bats broke
# twice unseen). agents/audit/integration-suite.sh runs it nightly into its own
# report; this grades it with the same reader. There is no integration baseline
# and none may be created: every red FAILs, and the reds go to tasks. Skipped at
# the pre-push scope only — with no baseline, the open reds would block every
# push; the */30 cron and the daily audit grade it.
check_integration_suite_report() {
    if _audit_is_prepush_scope; then
        info "Integration suite not graded at pre-push — graded by the */30 and daily audits (T-4634)"
        return 0
    fi
    # T-5782 (ring20, msg ccfe7661): a project that declares no integration corpus
    # — no integration-suite-nightly registry entry, no report, no test files under
    # its own tests/integration — has nothing to run, so a WARN could never clear.
    # Once any of the three exists the grader below runs as before.
    local _is_report="${FW_INTEGRATION_SUITE_REPORT:-$CONTEXT_DIR/audits/integration-suite/LATEST.yaml}"
    if [ ! -f "$_is_report" ] \
        && ! grep -qE '^[[:space:]]*-?[[:space:]]*id:[[:space:]]*["'"'"']?integration-suite-nightly["'"'"']?[[:space:]]*$' \
            "$CONTEXT_DIR/cron-registry.yaml" 2>/dev/null \
        && [ -z "$(find "${PROJECT_ROOT:-.}/tests/integration" -maxdepth 2 -type f \
            \( -name '*.bats' -o -name 'test_*.py' -o -name '*_test.py' \) -print -quit 2>/dev/null)" ]; then
        info "Integration suite: no integration corpus declared (no integration-suite-nightly job, no tests/integration) — nothing to grade (T-5782)"
        return 0
    fi
    FW_UNIT_SUITE_KIND=integration FW_UNIT_SUITE_REPORT="${FW_INTEGRATION_SUITE_REPORT:-}" \
        FW_UNIT_SUITE_BASELINE="" check_unit_suite_report
}
check_integration_suite_report

# T-2577 (T-2571 S4): designer ghost↔task drift sweep, both directions.
# The save-time mint is non-fatal by contract (a failed mint must never break
# /api/save), so this sweep is the backstop that keeps the failure visible:
#   A: ghost with task:null older than the grace window — the mint failed (or
#      was skipped, e.g. no fw shim) and the documentation debt is invisible.
#   B: ghost task: T-ID resolving to no task file — the task was deleted or
#      renamed out from under the registry (dangling uuid↔task join).
# Silent when no registry exists (project has no designer store yet).
check_designer_ghost_drift() {
    local _reg="$PROJECT_ROOT/.context/designer/registry.yaml"
    [ -f "$_reg" ] || return 0
    local _out
    _out=$(python3 - "$_reg" "$PROJECT_ROOT" "${FW_GHOST_TASK_GRACE_HOURS:-24}" <<'PYEOF'
import glob, os, sys, time
import yaml
reg_p, root, grace_h = sys.argv[1], sys.argv[2], float(sys.argv[3])
try:
    reg = yaml.safe_load(open(reg_p)) or {}
except Exception:
    print("parse-error|||")
    raise SystemExit(0)
ghosts = reg.get("ghosts") or []
task_ids = set()
for f in glob.glob(os.path.join(root, ".tasks", "active", "T-*.md")) + glob.glob(
    os.path.join(root, ".tasks", "completed", "T-*.md")
):
    parts = os.path.basename(f).split("-")
    if len(parts) >= 2:
        task_ids.add(parts[0] + "-" + parts[1])
now = time.time()
unminted = [
    g.get("uuid", "?")
    for g in ghosts
    if not g.get("task") and (now - (g.get("first_seen") or 0)) > grace_h * 3600
]
dangling = [
    f"{g['task']}({g.get('uuid', '?')[:8]})"
    for g in ghosts
    if g.get("task") and g["task"] not in task_ids
]
print(f"{len(unminted)}|{' '.join(unminted[:5])}|{len(dangling)}|{' '.join(dangling[:5])}")
PYEOF
    )
    if [ "${_out%%|*}" = "parse-error" ]; then
        warn "Designer ghost registry unparseable: $_reg" \
             "yaml.safe_load failed — registry writes are atomic, so this suggests manual edit damage" \
             "Inspect the file; registry regenerates entries on next designer save"
        return 0
    fi
    local _unminted _unminted_list _dangling _dangling_list
    IFS='|' read -r _unminted _unminted_list _dangling _dangling_list <<< "$_out"
    if [ "${_unminted:-0}" -eq 0 ] && [ "${_dangling:-0}" -eq 0 ]; then
        pass "Designer ghost registry: ghost↔task joins clean"
        return 0
    fi
    if [ "${_unminted:-0}" -gt 0 ]; then
        warn "Designer ghosts without documentation task: $_unminted past grace window (T-2577)" \
             "uuids:$_unminted_list — save-time mint failed or was skipped; debt is invisible until minted" \
             "Re-save the referring diagram (re-triggers minting) or check the Watchtower stderr log for mint failures. Grace window: FW_GHOST_TASK_GRACE_HOURS (default 24)."
    fi
    if [ "${_dangling:-0}" -gt 0 ]; then
        warn "Designer ghost task joins dangling: $_dangling T-ID(s) resolve to no task file (T-2577)" \
             "entries:$_dangling_list — task deleted/renamed out from under the registry" \
             "Restore the task or clear the ghost's task: field so the next save re-mints"
    fi
}
check_designer_ghost_drift

# T-2621/T-2654: map-conformance rail — corpus maps vs their enforced machines.
# Which maps have a rail, and what each conforms against, lives in
# tools/conformance-registry.yaml (T-2652 GO slice 1); the checker dispatches
# on each entry's primitive. One audit line per registry entry. Divergence is
# the finding, not a failure of the rail — a map graduates to detail-authority
# only when its entry stays green (T-2619 cascading-detail model).
check_map_conformance() {
    local _tool="$PROJECT_ROOT/tools/corpus_conformance.py"
    local _registry="$PROJECT_ROOT/tools/conformance-registry.yaml"
    local _store="$PROJECT_ROOT/.context/designer/projects"
    if [ ! -f "$_tool" ] || [ ! -f "$_registry" ] || [ ! -d "$_store" ]; then
        return 0  # rail not applicable (consumer project / no corpus)
    fi
    local _maps
    _maps=$(python3 -c "
import yaml
doc = yaml.safe_load(open('$_registry')) or {}
print('\n'.join(doc.keys()))
" 2>/dev/null)
    if [ -z "$_maps" ]; then
        info "Map conformance: registry empty or unparseable — no maps opted into a rail"
        return 0
    fi
    local _map _out _rc
    while IFS= read -r _map; do
        [ -n "$_map" ] || continue
        _out=$(python3 "$_tool" --map "$_map" --root "$PROJECT_ROOT" 2>&1)
        _rc=$?
        case "$_rc" in
            0)
                if echo "$_out" | grep -q "SKIP"; then
                    info "Map conformance: $_map has no state-carrier annotations yet (rail dormant)"
                else
                    pass "Map conformance: $_map matches its enforced machine"
                fi
                ;;
            1)
                warn "Map conformance: $_map diverges from its enforced machine (T-2621/T-2654)" \
                     "$(echo "$_out" | grep -E 'map-asserts|code-allows' | tr '\n' '; ')" \
                     "Update the map (pair-draft round) or fix the registry source if the map is right — the rail must be green before the map graduates to detail-authority (T-2619)"
                ;;
            *)
                warn "Map conformance: checker failed to load $_map (T-2621/T-2654)" \
                     "$_out" \
                     "Inspect .context/designer/projects/$_map/, tools/conformance-registry.yaml, and tools/corpus_conformance.py"
                ;;
        esac
    done <<< "$_maps"
}
check_map_conformance

# T-2623: draft hygiene — drafts (id prefix draft-) untouched >30 days surface
# as INFO (never WARN: drafts are the cheap tier; staleness is a nudge, not drift).
check_stale_drafts() {
    local _store="$PROJECT_ROOT/.context/designer/projects"
    [ -d "$_store" ] || return 0
    local _now _stale="" _d _mp _upd
    _now=$(date +%s)
    for _d in "$_store"/draft-*/; do
        [ -d "$_d" ] || continue
        _mp="$_d/meta.json"
        [ -f "$_mp" ] || continue
        _upd=$(python3 -c "import json,sys; print(int(json.load(open(sys.argv[1])).get('updated') or 0))" "$_mp" 2>/dev/null || echo 0)
        if [ "${_upd:-0}" -gt 0 ] && [ $(( _now - _upd )) -gt $(( 30 * 86400 )) ]; then
            _stale="$_stale $(basename "$_d")"
        fi
    done
    if [ -n "$_stale" ]; then
        info "Stale draft(s), 30d+ untouched:$_stale — promote via the ceremony or delete from the gallery (T-2623)"
    fi
}
check_stale_drafts

# T-2994 (build slice of T-2992). A .gitignore rule is the only common
# suppression that emits nothing when it fires — no run, no report, no moment at
# which it says "I am suppressing something". So a comment beside one that
# promises future work is the single place where deferral prose is a strong
# signal rather than noise (measured: 184 false positives if the same
# vocabulary is scanned across lib/ + agents/).
#
# WARN, never FAIL. The remedy is "file it or name it", which is a judgement the
# operator makes, not a condition a gate can settle.
check_gitignore_register() {
    [ "${FW_GITIGNORE_REGISTER_ADVISORY:-1}" != "0" ] || return 0
    [ -f "$FRAMEWORK_ROOT/lib/gitignore-register.sh" ] || return 0
    # shellcheck source=/dev/null
    source "$FRAMEWORK_ROOT/lib/gitignore-register.sh"

    local _out _n _first
    if _out=$(fw_gitignore_unregistered_defers "$PROJECT_ROOT"); then
        return 0
    fi
    _n=$(echo "$_out" | grep -c .)
    _first=$(echo "$_out" | head -1 | cut -f2 | cut -c1-72)
    warn ".gitignore: $_n comment block(s) defer work without naming a register entry" \
         "First at line $(echo "$_out" | head -1 | cut -f1): $_first" \
         "File it (fw work-on / concerns.yaml) and name the id in the comment, or drop the promise. Origin T-2990: 'root-cause task pending' beside two rules, no task ever filed, 56MB over three months. Silence with FW_GITIGNORE_REGISTER_ADVISORY=0."
}
check_gitignore_register

# T-4695: a cron job's output is either committed by the job (commit_paths,
# wrapped in lib/cron_commit.py run) or untracked runtime state (ignore_paths).
# 87 tracked files sat modified in one session because neither held. WARN.
check_cron_output_hygiene() {
    [ -f "$FRAMEWORK_ROOT/lib/cron_commit.py" ] || return 0
    [ -f "$PROJECT_ROOT/.context/cron-registry.yaml" ] || return 0
    local _out _rc=0 _n
    _out=$(PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/cron_commit.py" check 2>&1) || _rc=$?
    if [ "$_rc" -eq 0 ]; then
        pass "Cron outputs: every declared output is committed by its job or untracked"
        return 0
    fi
    _n=$(echo "$_out" | grep -c .)
    warn "Cron outputs: $_n declared output file(s) neither committed by their job nor untracked" \
         "First: $(echo "$_out" | head -1 | tr '\t' ' ' | cut -c1-140)" \
         "commit_paths: check the job's own commit (lib/cron_commit.py run) in cron logs; ignore_paths: git rm --cached the file. List: python3 lib/cron_commit.py check"
}
check_cron_output_hygiene

# T-3861: the vector index is GiB-sized and lives in .context/working/, the
# directory handovers commit from. A consumer whose ignore rules predate T-3861
# commits it (ring20-dashboard: 1.2 GB blob in .git). WARN, never FAIL.
check_vec_index_ignored() {
    [ -f "$FRAMEWORK_ROOT/lib/vec-index-gitignore.sh" ] || return 0
    # shellcheck source=/dev/null
    source "$FRAMEWORK_ROOT/lib/vec-index-gitignore.sh"
    local _why
    if _why=$(fw_vec_index_unignored "$PROJECT_ROOT"); then
        return 0
    fi
    warn "Vector index can be committed: $_why" \
         "git check-ignore .context/working/fw-vec-index.db finds no rule (index is GiB-sized)" \
         "Run: fw upgrade (adds the rules to .context/working/.gitignore); if tracked: git rm --cached .context/working/fw-vec-index.db (T-3861)"
}
check_vec_index_ignored

# T-5271: the fleet cockpit's /drop page writes operator files (possibly
# sensitive) into .context/inbox/files/. A project that does not ignore the path,
# or already tracks a file under it, can publish a dropped file. WARN, never FAIL.
check_inbox_files_ignored() {
    [ -f "$FRAMEWORK_ROOT/lib/inbox-files-gitignore.sh" ] || return 0
    # shellcheck source=/dev/null
    source "$FRAMEWORK_ROOT/lib/inbox-files-gitignore.sh"
    local _out _tr _first
    if _out=$(fw_inbox_files_problems "$PROJECT_ROOT"); then
        return 0
    fi
    if grep -qx 'not-ignored' <<<"$_out"; then
        warn "Dropped files can be committed: .context/inbox/files/ is not gitignored" \
             "git check-ignore --no-index .context/inbox/files/x finds no rule" \
             "Run: fw upgrade (adds /inbox/files/ to .context/.gitignore) (T-5271)"
    fi
    _tr=$(sed -n 's/^tracked //p' <<<"$_out")
    if [ -n "$_tr" ]; then
        _first=$(head -1 <<<"$_tr")
        warn "Dropped files TRACKED by git: $(grep -c . <<<"$_tr") under .context/inbox/files/" \
             "First: $_first" \
             "Untrack without deleting: git rm --cached $(printf '%q' "$_first") (and each other path from: git ls-files .context/inbox/files) (T-5271)"
    fi
}
check_inbox_files_ignored

# T-2680 (T-2679 Slice 1). A grep that pins a YAML key at an exact indent, or a
# `grep -c` on a .context/ store whose failure is folded into 0, reads "none"
# when the store is reshaped — exit 0, plausible output. T-2676 (harvest.sh) and
# T-2677 (this file's graduation counter) were dead for months in exactly that
# shape. Static scan only; whether a flagged grep currently matches is the
# Slice 2 probe registry's job (T-2681). WARN, never FAIL.
check_silent_zero_store_greps() {
    [ -f "$FRAMEWORK_ROOT/lib/silent_zero_scan.py" ] || return 0
    local _out _n
    # T-5783 (ring20, msg a36eca2e): scan the PROJECT's own lib/ agents/ bin/. In a
    # consumer FRAMEWORK_ROOT is the vendored .agentic-framework/, which the
    # consumer cannot fix (a patch is lost on upgrade) and which the scanner skips
    # under PROJECT_ROOT; the framework repo grades its own files (same dir there).
    local _sz_root="${PROJECT_ROOT:-$FRAMEWORK_ROOT}"
    _out=$(python3 "$FRAMEWORK_ROOT/lib/silent_zero_scan.py" --root "$_sz_root" 2>&1) || {
        warn "Silent-zero store greps: scanner did not run" "$(echo "$_out" | head -1)" \
             "Run: python3 $FRAMEWORK_ROOT/lib/silent_zero_scan.py --root \"$_sz_root\""
        return 0
    }
    if [ -z "$_out" ]; then
        pass "Silent-zero store greps: none (no fixed-indent or zero-fallback store greps in this project's lib/ agents/ bin/)"
        return 0
    fi
    _n=$(echo "$_out" | grep -c .)
    warn "Silent-zero store greps: $_n grep(s) can read a reshaped store as empty" \
         "$(echo "$_out" | head -3 | cut -c1-140 | paste -sd ';' -)" \
         "Make the pattern indent-tolerant (^[[:space:]]*key:) or parse the YAML; for counts, fail loudly when the store is unreadable instead of '|| echo 0'. Full list: python3 lib/silent_zero_scan.py (T-2680)"
}
check_silent_zero_store_greps

# T-3420 (arc-011 sidecar, slice 8). `fw sidecar status` (T-3417) exposes two
# numbers that must not climb: `UNKNOWN` — consults the sweep has already
# recorded as never delivered — and `expired_unswept` — STORED rows past their
# deadline that the 5-minute cron sweep (T-3418) should have flipped and did
# not, i.e. the sweep itself has stopped. Both were only ever visible to
# someone who ran the verb by hand. This is the cron path watching them.
#
# WARN, never FAIL. The remedy for UNKNOWN is the OBS-447 retry ruling, which
# is the operator's; the remedy for expired_unswept is "check the cron", which
# the WARN names. Silent when the sidecar has never been used here (rc 1 from
# the fact function) so consumer projects without a hub are not nagged. Reads
# our own ledger only — no hub call, no termlink invocation; see
# lib/sidecar-audit.sh for why that is the whole design.
check_sidecar_ledger() {
    [ -f "$FRAMEWORK_ROOT/lib/sidecar-audit.sh" ] || return 0
    # shellcheck source=/dev/null
    source "$FRAMEWORK_ROOT/lib/sidecar-audit.sh"

    local _bad=0

    # T-3442: DM rails (dm:<a>:<b>) addressed to our TermLink identity are a
    # SEPARATE fact source from the ack ledger below — nothing drains them
    # automatically, so a rail can sit unread indefinitely regardless of
    # whether this project has ever SENT a consult (origin: 832's
    # substantive clause-2 answer, 3+ weeks unread on exactly such a rail).
    # Checked BEFORE the outbox-existence gate below on purpose: a project
    # that never sent anything can still have an unread rail addressed to
    # it, so this must not inherit the ledger's "no outbox → stay silent"
    # short-circuit. WARN, never FAIL: an operator-attention item, not a
    # framework defect.
    local _dm_rows _dm_rc
    _dm_rows=$(fw_sidecar_dm_stale_facts "$PROJECT_ROOT" 24); _dm_rc=$?
    if [ "$_dm_rc" -eq 2 ]; then
        _bad=1
        warn "Sidecar: DM-rail staleness check could not run" \
             "fw sidecar dm-stale --json produced no readable output" \
             "Run: bin/fw sidecar dm-stale --json — an unreadable check is the same silent-failure shape as an unreadable ledger (T-3420)"
    elif [ "$_dm_rc" -eq 0 ] && [ -n "$_dm_rows" ]; then
        _bad=1
        local _dm_topic _dm_unread _dm_age _dm_age_disp
        while IFS=$'\t' read -r _dm_topic _dm_unread _dm_age; do
            [ -z "$_dm_topic" ] && continue
            _dm_age_disp=$(awk -v h="$_dm_age" 'BEGIN{if (h>=48) printf "%.1fd", h/24; else printf "%.0fh", h}')
            warn "DM rail $_dm_topic has $_dm_unread unread post(s), oldest $_dm_age_disp" \
                 "fw sidecar dm-stale --json: unread=$_dm_unread age_hours=$_dm_age on $_dm_topic" \
                 "Run: bin/fw sidecar inbox --peek to confirm, then bin/fw sidecar inbox to drain and read it"
        done <<< "$_dm_rows"
    fi

    # T-3544/OBS-567: the INBOUND consult backlog. Placed here, beside the DM
    # check and BEFORE the outbox-existence gate, for the identical reason: a
    # project that has never sent a consult can still be sitting on unread
    # ones, so this must not inherit the ledger's "no outbox → stay silent"
    # short-circuit. The outbound ledger's own PASS line reads like a verdict
    # on the whole sidecar, which is how a six-day peer blockage went unseen
    # while every number on this check was green.
    local _ib_rows _ib_rc
    _ib_rows=$(fw_sidecar_inbox_stale_facts "$PROJECT_ROOT" "$(fw_config SIDECAR_CONSULT_WARN_HOURS)"); _ib_rc=$?
    if [ "$_ib_rc" -eq 2 ]; then
        _bad=1
        warn "Sidecar: consult-inbox backlog check could not run" \
             "fw sidecar inbox-stale --json produced no readable output" \
             "Run: bin/fw sidecar inbox-stale --json — an unreadable check is the same silent-failure shape as an unreadable ledger (T-3420)"
    elif [ "$_ib_rc" -eq 0 ] && [ -n "$_ib_rows" ]; then
        _bad=1
        local _ib_topic _ib_unread _ib_age _ib_from _ib_age_disp
        while IFS=$'\t' read -r _ib_topic _ib_unread _ib_age _ib_from; do
            [ -z "$_ib_topic" ] && continue
            if [ "$_ib_age" = "unknown" ]; then
                _ib_age_disp="age unknown"
            else
                _ib_age_disp=$(awk -v h="$_ib_age" 'BEGIN{if (h>=48) printf "%.1fd", h/24; else printf "%.0fh", h}')
            fi
            warn "$_ib_unread unread consult(s) on $_ib_topic, oldest $_ib_age_disp from $_ib_from" \
                 "fw sidecar inbox-stale --json: unread=$_ib_unread age_hours=$_ib_age from=$_ib_from on $_ib_topic" \
                 "A peer is waiting. Run: bin/fw sidecar inbox --peek to read without draining, then bin/fw sidecar inbox to drain"
        done <<< "$_ib_rows"
    fi

    local _facts _rc _unknown _expired _stored _delivered _total _deadletters
    # T-5504 (T-4012 IW-4): every urgent decision of the last 7 days, both directions,
    # is listed; downgrades (sender over the 3/day cap) and open dead-letters WARN.
    if [ -d "$PROJECT_ROOT/.context/sidecar/urgent" ]; then
        _ur_json=$(cd "$FRAMEWORK_ROOT" && PROJECT_ROOT="$PROJECT_ROOT" python3 -m lib.sidecar.urgent audit --json 2>/dev/null)
        if [ -z "$_ur_json" ]; then
            warn "Sidecar urgent register unreadable" \
                 "python3 -m lib.sidecar.urgent audit --json produced no output" \
                 "Run it from $FRAMEWORK_ROOT with PROJECT_ROOT=$PROJECT_ROOT to see the error (T-5504)"
        else
            _ur_counts=$(python3 -c 'import json,sys; s=json.load(sys.stdin); o=s["outbound"]; i=s["inbound"]; print(len(o), sum(1 for r in o if r.get("downgraded")), len(i), sum(1 for r in i if r.get("downgraded")), len(s["open_dead_letters"]))' <<<"$_ur_json" 2>/dev/null)
            read -r _ur_out _ur_outdg _ur_in _ur_indg _ur_dead <<<"${_ur_counts:-0 0 0 0 0}"
            info "Sidecar urgent (7 d): $_ur_out sent ($_ur_outdg downgraded), $_ur_in received ($_ur_indg downgraded) — list: python3 $FRAMEWORK_ROOT/lib/run_module.py lib.sidecar.urgent audit"
            while IFS= read -r _ur_line; do
                [ -n "$_ur_line" ] && info "  urgent: $_ur_line"
            done < <(cd "$FRAMEWORK_ROOT" && PROJECT_ROOT="$PROJECT_ROOT" python3 -m lib.sidecar.urgent audit 2>/dev/null)
            if [ "${_ur_outdg:-0}" -gt 0 ] || [ "${_ur_indg:-0}" -gt 0 ]; then
                warn "Sidecar: urgent cap hit — $(( _ur_outdg + _ur_indg )) urgent message(s) sent/handled as normal" \
                     "a sender passed 3 urgent per UTC day (T-4012 IW-4); noise, or a real incident" \
                     "Read the urgent lines above; repeated hits from one sender are the finding (T-5504)"
            fi
            if [ "${_ur_dead:-0}" -gt 0 ]; then
                warn "Sidecar: $_ur_dead dead-lettered message(s) not yet acknowledged by the operator" \
                     "a retry ladder gave up on them (T-4012 IW-6); they stay on fw operator pending until ack or drop" \
                     "Operator: bin/fw sidecar dead-letter list, then bin/fw sidecar dead-letter ack|drop <id> (T-5504)"
            fi
        fi
    fi

    _facts=$(fw_sidecar_ledger_facts "$PROJECT_ROOT"); _rc=$?
    # No outbox — the ledger has nothing to report. Any DM or consult-inbox
    # WARN above has already been printed by this point, so returning here
    # does not lose it (T-3544 added the second one under the same guarantee).
    [ "$_rc" -eq 1 ] && return 0
    if [ "$_rc" -ne 0 ] || [ -z "$_facts" ]; then
        warn "Sidecar ledger unreadable" \
             "$PROJECT_ROOT/.context/sidecar/outbox exists but 'fw sidecar status --json' produced no readable snapshot" \
             "Run: bin/fw sidecar status — a present outbox with an unreadable ledger is itself a silent-failure shape (T-3420)"
        return 0
    fi
    IFS=$'\t' read -r _unknown _expired _stored _delivered _total _deadletters <<< "$_facts"
    : "${_deadletters:=0}"   # five-field ledgers predate T-3434's column

    if [ "${_deadletters:-0}" -gt 0 ]; then
        # T-3434: a dead-letter is the retry ladder giving up after all 16
        # attempts (or losing the durable message file). It is a SUBSET of
        # UNKNOWN, and it is named separately because the remedy differs: an
        # UNKNOWN that the ladder is still working needs patience, a
        # dead-letter needs a human to decide whether the message still matters.
        _bad=1
        warn "Sidecar: $_deadletters consult(s) dead-lettered — the retry ladder is exhausted (reason ladder-exhausted)" \
             "fw sidecar status: dead_letters=$_deadletters of $_total message(s); every rung of the retry ladder (20 attempts, urgent 34) reached nobody (D-600, T-5503)" \
             "Run: bin/fw sidecar status --json — a dead-letter is terminal; re-sending means a NEW message, and the peer being unreachable that long is the finding"
    fi
    if [ "${_unknown:-0}" -gt "${_deadletters:-0}" ]; then
        _bad=1
        warn "Sidecar: $(( _unknown - _deadletters )) consult(s) recorded UNKNOWN — sent, never confirmed delivered" \
             "fw sidecar status: UNKNOWN=$_unknown of $_total message(s) ($_deadletters of them dead-lettered); a peer never saw these" \
             "Run: bin/fw sidecar status — the retry ladder (T-3434, D-600) re-posts and escalates these automatically; an UNKNOWN that is NOT a dead-letter was recorded some other way and is worth reading"
    fi
    if [ "${_expired:-0}" -gt 0 ]; then
        _bad=1
        warn "Sidecar: $_expired row(s) past their retry rung and unswept — the sweep cron is not running" \
             "fw sidecar status: expired_unswept=$_expired; cron 'sidecar-sweep-5m' should work each due rung within 5 minutes" \
             "Run: bin/fw cron status sidecar-sweep-5m && bin/fw sidecar sweep — if the sweep advances them, the cron slot is dead, not the ledger (T-3418, T-3434)"
    fi

    if [ "$_bad" -eq 0 ]; then
        pass "Sidecar ledger: $_total consult(s), $_delivered delivered, ${_stored} in flight, 0 UNKNOWN, 0 dead-lettered, 0 expired-unswept"
    fi
}
check_sidecar_ledger

# T-5236: a (user, hub) pair whose sends have had no usable hubs.toml profile for
# 7+ days is reported daily. The sends keep retrying; this is the "nothing is
# forgotten" leg of the operator ruling. Silent while no notice is that old.
check_hub_profile_notices() {
    local _ledger="$PROJECT_ROOT/.context/sidecar/hub-profile-notices.jsonl"
    [ -f "$_ledger" ] || return 0
    local _out _rc
    _out=$(PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/sidecar/profile_notices.py" stale --days 7 2>&1); _rc=$?
    if [ "$_rc" -ne 0 ]; then
        warn "Sidecar: hub-profile notice check could not run" \
             "profile_notices.py stale exit $_rc: $(printf '%s' "$_out" | tail -1)" \
             "Run: python3 lib/sidecar/profile_notices.py stale --days 7"
        return 0
    fi
    local _line
    while IFS= read -r _line; do
        [ -n "$_line" ] || continue
        warn "Hub profile unfixed for 7+ days: $_line" \
             "$_ledger" \
             "Apply the fix named in the notice (bin/fw operator pending); the waiting sends then go out and the notice resolves itself"
    done <<<"$_out"
}
check_hub_profile_notices

# T-3685 (arc-011 S-LIVE, R7/R14/R15). The always-on sidecar watcher: FAIL
# while it is enabled and NOT live (seq stalled for 2 ticks, or its loopback
# self-probe failed) — the same verdict fw doctor reads
# (lib/sidecar-audit.sh:fw_sidecar_watcher_facts). Never started here: WARN.
check_sidecar_watcher() {
    [ -f "$FRAMEWORK_ROOT/lib/sidecar-audit.sh" ] || return 0
    # shellcheck source=/dev/null
    source "$FRAMEWORK_ROOT/lib/sidecar-audit.sh"
    local _sw _sw_rc _sw_state _sw_seq _sw_age _sw_ms _sw_tl _sw_why _sw_wake _sw_warn
    _sw=$(fw_sidecar_watcher_facts "$PROJECT_ROOT"); _sw_rc=$?
    if [ "$_sw_rc" -ne 0 ]; then
        fail "Sidecar watcher liveness unreadable" \
             "fw sidecar liveness --json produced no readable verdict" \
             "Run: bin/fw sidecar liveness — an unreadable liveness check is a deaf agent that cannot tell (T-3685)"
        return 0
    fi
    IFS=$'\t' read -r _sw_state _sw_seq _sw_age _sw_ms _sw_tl _sw_why _sw_wake _sw_warn <<< "$_sw"
    case "$_sw_state" in
        live)
            if [ "$_sw_tl" = "absent" ]; then
                warn "Sidecar watcher live but inert: TermLink absent" \
                     "liveness.yaml termlink=absent" \
                     "Install TermLink; until then peer messages are stored and confirmed RECEIVED, never injected"
            else
                pass "Sidecar watcher live: seq $_sw_seq, last tick ${_sw_age}s ago, self-probe ${_sw_ms}ms"
            fi ;;
        not-live)
            fail "Sidecar watcher NOT live" \
                 "$_sw_why" \
                 "Run: bin/fw sidecar liveness; bin/fw sidecar ensure — cron sidecar-ensure-1m should have restarted it (T-3685)" ;;
        *)
            if [ "$_sw_wake" = "none" ]; then
                # T-3855 (ring20 §5.6): an inbox nothing would wake is a deaf agent.
                fail "Sidecar inbox with nothing to wake it" \
                     "$_sw_why" \
                     "Start: bin/fw sidecar start — every session's SessionStart hook (sidecar-autostart) and claude-fw start it; stopped or dead means no message is noticed"
            elif fw_sidecar_watcher_awaiting_first_session "$PROJECT_ROOT"; then
                # T-4258: fresh init — the SessionStart hook starts it; not a gap yet.
                info "No sidecar watcher yet — it starts at the first agent session (SessionStart sidecar-autostart)"
            else
                warn "No sidecar watcher in this project" \
                     "$_sw_why" \
                     "R14: every agent runs a sidecar. Start: bin/fw sidecar start (claude-fw --termlink starts it)"
            fi ;;
    esac
    # T-4423: enabled.json persisting a non-project agent id (a worker's start).
    if [ -n "$_sw_warn" ] && [ "$_sw_warn" != "-" ]; then
        warn "Sidecar enabled.json agent is not this project's agent" \
             "$_sw_warn" \
             "From the project's own session: bin/fw sidecar stop && bin/fw sidecar start (ensure already uses the project agent)"
    fi
}
check_sidecar_watcher

# T-4207 (arc-011 sidecar): peer mail held past SIDECAR_HELD_WARN_HOURS that no
# session was ever shown. Fact: lib/sidecar-audit.sh:fw_sidecar_held_unsurfaced_facts.
# Silent when the receiver never ran here (rc 1). rc 2 is "the check could not run".
check_sidecar_held_unsurfaced() {
    [ -f "$FRAMEWORK_ROOT/lib/sidecar-audit.sh" ] || return 0
    # shellcheck source=/dev/null
    source "$FRAMEWORK_ROOT/lib/sidecar-audit.sh"
    local _hu _hu_rc _hu_n
    _hu=$(fw_sidecar_held_unsurfaced_facts "$PROJECT_ROOT" "$(fw_config SIDECAR_HELD_WARN_HOURS)"); _hu_rc=$?
    case "$_hu_rc" in
        1) return 0 ;;
        2) warn "Held-mail check could not run" \
               "fw sidecar held-unsurfaced --json produced no readable output" \
               "Run: bin/fw sidecar held-unsurfaced --json — an unreadable check is the same silent-failure shape as an unreadable ledger (T-4207)" ;;
        *)
            _hu_n=$(printf '%s\n' "$_hu" | grep -c .)
            if [ "$_hu_n" -gt 0 ] 2>/dev/null; then
                warn "$_hu_n peer message(s) held past $(fw_config SIDECAR_HELD_WARN_HOURS)h, never shown to any session" \
                     "$(printf '%s' "$_hu" | head -3 | tr '\n' ';')" \
                     "Nothing is delivering them (injection off or no interactive session). Run: bin/fw sidecar held-unsurfaced --json (T-4207)"
            else
                pass "No peer mail held unsurfaced past $(fw_config SIDECAR_HELD_WARN_HOURS)h"
            fi ;;
    esac
}
check_sidecar_held_unsurfaced

# T-4418 (arc-011 sidecar): unread project-level inboxes on this hub that no known
# agent reads — mail sent to a nickname (ring20: 14 consults to
# inbox:<hub>/ring20-manager, never fetched). Fact:
# lib/sidecar-audit.sh:fw_sidecar_orphan_inbox_facts. Skipped without termlink.
check_sidecar_orphan_inboxes() {
    [ -f "$FRAMEWORK_ROOT/lib/sidecar-audit.sh" ] || return 0
    command -v termlink >/dev/null 2>&1 || return 0
    # shellcheck source=/dev/null
    source "$FRAMEWORK_ROOT/lib/sidecar-audit.sh"
    local _oi _oi_rc _oi_n
    _oi=$(fw_sidecar_orphan_inbox_facts "$PROJECT_ROOT"); _oi_rc=$?
    if [ "$_oi_rc" -ne 0 ]; then
        warn "Orphan-inbox check could not run" \
             "fw sidecar orphan-inboxes --json: the hub could not be asked" \
             "Run: bin/fw sidecar orphan-inboxes (T-4418)"
        return 0
    fi
    _oi_n=$(printf '%s\n' "$_oi" | grep -c .)
    if [ "$_oi_n" -gt 0 ] 2>/dev/null; then
        warn "$_oi_n orphan inbox(es) on this hub: unread posts no known agent reads" \
             "$(printf '%s' "$_oi" | head -3 | tr '\t\n' ' ;')" \
             "Mail sent to a nickname? Tell the senders the real circuit. Run: bin/fw sidecar orphan-inboxes (T-4418)"
    else
        pass "No orphan inboxes on this hub"
    fi
}
check_sidecar_orphan_inboxes

# T-3428 (OBS-463 leg 3, arc-006). A value driver that the estimator cannot
# score is only a NAME. T-3427 stopped it distorting the ranking (an unscorable
# driver is omitted from the scores map and so left out of the normalisation
# denominator) — but it still contributes NOTHING while its weight, rubric
# prose and rationale all read as a live scoring axis, and nobody is told.
# T-3428 removed the excuse: a declarative `scoring:` block needs no framework
# code change, so "there is no handler for it" is now an authoring gap rather
# than a framework limitation. This is the rail that names the gap.
#
# WARN, never FAIL, one line per driver so the id is actionable. The remedy is
# a policy/authoring decision (draft a spec, or write a handler for a rubric
# that genuinely needs judgement over prose) and must never block a push.
# Silent when the project has no policy/value-drivers.yaml — a project that
# never bootstrapped BVP gets no clean bill of health it did not earn, and no
# nagging either. `fw doctor` mirrors this check (bin/fw).
check_bvp_driver_scorability() {
    [ -f "$FRAMEWORK_ROOT/lib/bvp-scorability.sh" ] || return 0
    # shellcheck source=/dev/null
    source "$FRAMEWORK_ROOT/lib/bvp-scorability.sh"

    local _rows _rc
    _rows=$(fw_bvp_unscorable_drivers "$PROJECT_ROOT"); _rc=$?
    [ "$_rc" -eq 1 ] && return 0
    if [ "$_rc" -ne 0 ]; then
        warn "BVP driver scorability unreadable" \
             "policy/value-drivers.yaml exists but the scorability scan did not run (estimator unimportable, or YAML broken)" \
             "Run: bash -c 'source lib/bvp-scorability.sh; fw_bvp_unscorable_drivers \"\$PWD\"' — an unreadable scan is itself the silent shape T-3428 closes"
        return 0
    fi

    if [ -z "$_rows" ]; then
        pass "BVP drivers: every active free and arc-scoped driver is scorable (handler or scoring: spec)"
        return 0
    fi

    local _id _name _source _reason
    while IFS=$'\t' read -r _id _name _source _reason; do
        [ -z "$_id" ] && continue
        case "$_reason" in
            invalid-spec*)
                warn "BVP driver $_id has an INVALID scoring spec — treated as unscored" \
                     "$_source: '$_name' carries a scoring: block that does not validate ($_reason)" \
                     "Run: bin/fw bvp driver --validate-scoring <file> — a broken spec reads as a mechanism in the policy file and is none to the estimator (T-3428)"
                ;;
            *)
                warn "BVP driver $_id has neither a handler nor a scoring spec" \
                     "$_source: '$_name' cannot be scored, so it contributes nothing to any ranking while its weight and rubric read as a live axis (T-3427 omits it from the denominator)" \
                     "Give it a mechanism: draft a scoring: spec, check it with 'bin/fw bvp driver --validate-scoring <file>', try it with 'bin/fw bvp driver --explain $_id T-XXXX --scoring-file <file>'; schema in policy/value-drivers.yaml header (T-3428)"
                ;;
        esac
    done <<< "$_rows"
}
check_bvp_driver_scorability

# T-5490 (Ring20 msg 904e9a20). The BVP sweeps skip task files with
# uncommitted changes (T-4676). Where sessions commit only their own paths,
# framework-written task edits pile up and the sweep scores nothing, every
# night, while its summary line goes only to the cron log. Each cron sweep
# records its counts; lib/bvp_cost_health.py grades the last one. WARN-only,
# silent when no sweep has been recorded. `fw doctor` mirrors this (bin/fw).
#
# T-5492 (T-5489 GO, option A): the same module counts the ranked tasks
# (`fw bvp --include-proposed`) that have no cost, split by reason (never
# scored / blast radius unmeasured / other). WARN when most have none, with
# the next step per reason; silent when nothing is ranked. No score changes.
check_bvp_cost_health() {
    local _lib="$FRAMEWORK_ROOT/lib/bvp_cost_health.py"
    [ -f "$_lib" ] || return 0
    local _chk _task _rows _lvl _sum _det _fix
    for _chk in sweep uncosted; do
        case "$_chk" in sweep) _task=T-5490 ;; *) _task=T-5492 ;; esac
        _rows=$(python3 "$_lib" "$_chk" "$PROJECT_ROOT" 2>/dev/null) || continue
        while IFS=$'\t' read -r _lvl _sum _det _fix; do
            [ -z "$_lvl" ] && continue
            if [ "$_lvl" = "WARN" ]; then
                warn "$_sum" "$_det" "Fix: $_fix ($_task)"
            else
                pass "$_sum"
            fi
        done <<< "$_rows"
    done
}
check_bvp_cost_health

# T-3429 (arc-006, D-586). Arc-scoped drivers are now added by DEFAULT, on the
# word of a static reviewer instead of an operator click. That trade is only
# honest if the reviewer's verdict is still on the entry afterwards: an
# `approved_by: reviewer:...` row with no `reviewer:` block is an unfalsifiable
# claim — it reads exactly like a certified driver and carries no evidence that
# anything was ever checked. Same false-green family as the port-3000 lines: the
# row that asserts nothing is indistinguishable from the row that asserts
# everything, so nothing ever prompts anyone to look.
#
# WARN, never FAIL, one line per entry so the driver name is actionable. Silent
# when no in-progress arc has scoped drivers — a project that never approved one
# gets neither a clean bill of health it did not earn nor a nag.
check_arc_driver_reviewer_record() {
    local _arcs_dir="$PROJECT_ROOT/.context/arcs"
    [ -d "$_arcs_dir" ] || return 0

    local _out
    _out=$(python3 - "$_arcs_dir" <<'PY' 2>/dev/null
import sys
from pathlib import Path

import yaml

arcs = Path(sys.argv[1])
total = 0
bad = []
for f in sorted(arcs.glob("*.yaml")):
    try:
        arc = yaml.safe_load(f.read_text()) or {}
    except Exception:
        continue
    if str(arc.get("status") or "").lower() != "in-progress":
        continue
    for sd in (arc.get("scoped_drivers") or []):
        if not isinstance(sd, dict):
            continue
        total += 1
        by = str(sd.get("approved_by") or "")
        if not by.startswith("reviewer:"):
            continue
        rv = sd.get("reviewer")
        name = sd.get("name") or sd.get("id") or "?"
        if not isinstance(rv, dict) or not rv:
            bad.append((f.name, name, by, "no reviewer: block"))
        elif str(rv.get("verdict") or "").lower() == "fail":
            failed = [k for k, c in (rv.get("checks") or {}).items()
                      if isinstance(c, dict) and c.get("verdict") == "fail"]
            bad.append((f.name, name, by,
                        "verdict: fail (" + ", ".join(sorted(failed) or ["?"]) + ")"))
print(total)
for row in bad:
    print("\t".join(str(x) for x in row))
PY
)
    [ -n "$_out" ] || return 0
    local _total
    _total=$(printf '%s\n' "$_out" | head -1)
    [ "${_total:-0}" -eq 0 ] 2>/dev/null && return 0

    local _rows
    _rows=$(printf '%s\n' "$_out" | tail -n +2 | grep . || true)
    if [ -z "$_rows" ]; then
        pass "Arc driver reviewer records: $_total scoped driver(s) on in-progress arcs, every reviewer-approved one carries its verdict"
        return 0
    fi

    local _f _name _by _why
    while IFS=$'\t' read -r _f _name _by _why; do
        [ -z "$_name" ] && continue
        warn "Arc scoped driver '$_name' claims reviewer approval without a usable verdict" \
             ".context/arcs/$_f: approved_by: $_by but $_why — the row reads as certified and carries no evidence anything was checked (T-3429, D-586)" \
             "Run: bin/fw arc review-driver ${_f%.yaml} \"$_name\" --dry-run — then fix the driver or remove it with 'bin/fw arc remove-driver'"
    done <<< "$_rows"
}
check_arc_driver_reviewer_record

# T-4984 (T-4961 driver sets, slice 1). An arc may name a driver set
# (`driver_set: <name>` -> policy/value-drivers-<name>.yaml). A set that does
# not resolve or does not validate is a refusal for every task in that arc, so
# it must not sit unnoticed until a scorer trips on it: FAIL naming the arc and
# the reason. Project-level keys in a set, or a set file using the reserved
# name 'default', WARN. Silent when no arc names a set. One resolver for all
# of it: lib/driver_sets.py (never re-derived here).
check_arc_driver_sets() {
    [ -f "$FRAMEWORK_ROOT/lib/driver_sets.py" ] || return 0
    [ -d "$PROJECT_ROOT/.context/arcs" ] || return 0

    local _out _rc
    _out=$(python3 "$FRAMEWORK_ROOT/lib/driver_sets.py" audit "$PROJECT_ROOT" 2>&1); _rc=$?
    if [ "$_rc" -ne 0 ]; then
        fail "Arc driver sets could not be checked" \
             "lib/driver_sets.py audit exited $_rc: $(printf '%s' "$_out" | tail -1)" \
             "Run: python3 lib/driver_sets.py audit \"\$PWD\" — an unreadable check would hide a set that every scorer refuses (T-4984)"
        return 0
    fi
    [ -n "$_out" ] || return 0

    local _level _where _msg _ok=0 _bad=0
    while IFS=$'\t' read -r _level _where _msg; do
        case "$_level" in
            OK) _ok=$((_ok + 1)) ;;
            WARN)
                warn "Driver set warning: $_where" "$_msg" \
                     "Remove project-level keys (auto_promote, inception_scoring_exception) from set files and do not name a set 'default'; see docs/reports/T-4961-driver-sets.md §4"
                ;;
            FAIL)
                _bad=$((_bad + 1))
                fail "Arc driver set does not resolve: .context/arcs/$_where" "$_msg" \
                     "Fix the arc's driver_set: or the set file policy/value-drivers-<name>.yaml (contract: docs/reports/T-4961-driver-sets.md §4). Check with: python3 lib/driver_sets.py audit \"\$PWD\""
                ;;
        esac
    done <<< "$_out"
    if [ "$_bad" -eq 0 ] && [ "$_ok" -gt 0 ]; then
        pass "Arc driver sets: $_ok arc(s) name a driver set, every one resolves and validates (T-4984)"
    fi
}
check_arc_driver_sets

# T-3445 (mechanism for D-626) — the delegation surface. 832's ask (a).
#
# The operator ruled that a human-owned task whose open criteria are
# deterministic may be delegated to the agent and closed on a reviewer PASS.
# That ruling can be true and reach nothing, and for a while it did: 832
# measured 0 reviewer-closeable criteria out of 342, because every
# deterministic Human criterion is written `[REVIEW]` and `[REVIEW]` means
# human-only. A ruling with no delegable surface looks exactly like a ruling
# nobody has needed yet — which is why this is a rail and not a note.
#
# WARN only on the CONJUNCTION (reviewer-closeable 0 AND operator-only above
# FW_DELEGATION_SURFACE_WARN, default 50). Either half alone is unremarkable:
# a small corpus legitimately has no delegable criteria, and a large
# operator-only backlog is fine while some of it is being delegated. Silent on
# a project with no active tasks; never FAILs. Mirrored in `fw doctor`.
check_delegation_surface() {
    [ -d "$PROJECT_ROOT/.tasks/active" ] || return 0
    local _cli="$FRAMEWORK_ROOT/lib/delegation_cli.py"
    [ -f "$_cli" ] || return 0

    local _threshold _facts
    _threshold="${FW_DELEGATION_SURFACE_WARN:-50}"
    _facts=$(PROJECT_ROOT="$PROJECT_ROOT" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" \
             PYTHONPATH="$FRAMEWORK_ROOT" FW_DELEGATION_SURFACE_WARN="$_threshold" \
             python3 "$FRAMEWORK_ROOT/lib/run_module.py" lib.delegation_cli surface --facts 2>/dev/null || true)
    [ -n "$_facts" ] || return 0

    local _level _rc _rj _as _oo _tasks _thr _delegable
    IFS=$'\t' read -r _level _rc _rj _as _oo _tasks _thr _delegable <<< "$_facts"
    [ -n "${_level:-}" ] || return 0

    if [ "$_level" = "WARN" ]; then
        warn "Delegation surface: 0 reviewer-closeable or reviewer-judges criteria while $_oo are operator-only (threshold $_thr)" \
             "$_tasks active task(s) carry open Human criteria; reviewer-closeable $_rc, reviewer-judges $_rj, agent-self $_as, operator-only $_oo — the D-626 delegation reaches nothing" \
             "Run: bin/fw reviewer surface — then 'bin/fw task delegate <id> --dry-run' on anything it lists; if nothing is delegable, the criteria are written [REVIEW] where they should be [REVIEWER] (CLAUDE.md §AC Classification Guidance)"
    else
        pass "Delegation surface: reviewer-closeable $_rc, reviewer-judges $_rj, agent-self $_as, operator-only $_oo across $_tasks active task(s) with open Human criteria"
    fi
}
check_delegation_surface

# T-3262 (G-099). `fw doctor` (bin/fw:2390+) already compares the
# continuous-run wrapper ledger against the turn-driver state and WARNs when
# they disagree — but doctor is pull-only, and it was THIS daily cron that
# actually ran unattended through the 8-day blind window (2026-08-26 ->
# 2026-09-03) the disagreement produced, with nothing in it watching for the
# same drift. Mirror doctor's comparison here so the cron path catches it
# without anyone needing to run `fw doctor` by hand.
check_continuous_run_turn_driver() {
    local _crl="$PROJECT_ROOT/.context/working/continuous-run.jsonl"
    [ -f "$_crl" ] || return 0
    local _out
    _out=$(python3 - "$_crl" <<'PY' 2>/dev/null
import json, re, sys
last = None
armed = "unknown"  # T-4873: arming state carried forward from the last start record
try:
    with open(sys.argv[1], encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                last = json.loads(line)
            except Exception:
                continue
            if last.get("event") == "start":
                m = re.search(r"\barmed=(yes|no)\b", str(last.get("detail", "")))
                armed = m.group(1) if m else "unknown"
except Exception:
    pass
if last:
    print(f"{last.get('event','?')}\t{last.get('reason','?')}\t{last.get('ts','?')}\t{last.get('detail','')}\t{armed}")
PY
)
    [ -n "$_out" ] || return 0
    local _ev _reason _ts _detail _armed
    _ev=$(printf '%s' "$_out" | cut -f1)
    _reason=$(printf '%s' "$_out" | cut -f2)
    _ts=$(printf '%s' "$_out" | cut -f3)
    _detail=$(printf '%s' "$_out" | cut -f4)
    _armed=$(printf '%s' "$_out" | cut -f5)
    case "$_ev" in
        start|iterate)
            [ -f "$FRAMEWORK_ROOT/lib/continuous-mode.sh" ] || return 0
            # shellcheck source=/dev/null
            source "$FRAMEWORK_ROOT/lib/continuous-mode.sh"
            local _live
            # T-4809: `start armed` is written by EVERY claude-fw launch — reason
            # means "supervisor started", the run state is `armed=yes|no` in its
            # detail. A run that was never armed, or was deliberately disarmed, is
            # the ordinary interactive session, not drift: same exemption fw
            # doctor's twin has carried since T-4358 (GH #101).
            # T-4873: that exemption holds only when the run was not armed. A last start
            # that recorded armed=yes and a live state now unreadable or not armed is the
            # genuine drift G-099 exists for, so it still WARNs (055, be.48).
            if _live=$(fw_continuous_cli status 2>/dev/null); then
                :
            elif [ "$_armed" != "yes" ] \
                 && [[ "$_live" == *"Reason (live): state-unreadable-or-empty"* \
                    || "$_live" == *"Reason (live): .continuous-mode.yaml: enabled="*"(not armed)"* ]]; then
                :
            else
                warn "Continuous-run wrapper last recorded ARMED but the turn driver is not" \
                     "$(printf '%s' "$_live" | sed -n 's/^  Reason (live): //p')" \
                     "fw continuous arm --hours N --iterations N --directive '...' (T-3225). Same drift class as the 74-day and 8-day prior incidents (G-099)."
            fi
            ;;
        exit)
            warn "Continuous-run loop STOPPED: ${_reason}" \
                 "${_ts} — ${_detail}" \
                 "Relaunch with: claude-fw"
            ;;
    esac
}
check_continuous_run_turn_driver

# T-3268 (G-099 what_remains): "no detector yet for claude-fw cycling
# start/exit"... the recurrence T-3268 measured was not seconds-fast restarts
# but the SAME check_continuous_run_turn_driver-invisible symptom — a stale
# `last_terminated_reason` (bin/claude-fw:388's one-way latch) replayed on
# every turn in .stop-driver.log, which neither that check above nor doctor's
# equivalent reads (both only tail continuous-run.jsonl, a sibling ledger).
# Mirrors bin/fw doctor's twin of this check (T-3268) so the daily cron catches
# the cycling without a manual `fw doctor` run — same rationale T-3262 gave for
# porting its own check here.
check_continuous_run_cycling() {
    [ -f "$FRAMEWORK_ROOT/lib/continuous-mode.sh" ] || return 0
    # shellcheck source=/dev/null
    source "$FRAMEWORK_ROOT/lib/continuous-mode.sh"
    local _out
    _out=$(fw_continuous_cycling_facts "$PROJECT_ROOT" 3600 3 2>/dev/null)
    [ -n "$_out" ] || return 0
    local _count _cause _first _last _task _status
    _count=$(printf '%s' "$_out" | cut -f1)
    _cause=$(printf '%s' "$_out" | cut -f3)
    _first=$(printf '%s' "$_out" | cut -f4)
    _last=$(printf '%s' "$_out" | cut -f5)
    _task=$(printf '%s' "$_cause" | sed -n 's/.*human-gate:human-ac:\(T-[0-9]*\).*/\1/p')
    local _note=""
    if [ -n "$_task" ]; then
        _status=$(cat "$PROJECT_ROOT"/.tasks/active/"${_task}"-*.md "$PROJECT_ROOT"/.tasks/completed/"${_task}"-*.md 2>/dev/null | grep -m1 "^status:" | sed 's/^status: *//' || true)
        [ "$_status" = "work-completed" ] && _note=" — ${_task} is already work-completed, latch is provably stale"
    fi
    warn "Continuous-run Stop hook is cycling on a stale terminate reason" \
         "'${_cause}' repeated ${_count}x between ${_first} and ${_last}${_note}" \
         "bin/fw continuous disarm --reason \"<why it's stale now>\" (or fw continuous arm to re-arm cleanly)"
}
check_continuous_run_cycling

# T-3430 (OBS-464). A component card that says nothing is invisible to every
# other fabric health check: it IS registered, its file DOES exist, and its
# absent edges cannot be stale. 792 of 1314 cards on this repo carried the
# template `purpose: "TODO: …"` and 564 `subsystem: unknown` — for as long as
# the fabric has existed — because no check had an opinion about card CONTENT,
# only about card PRESENCE. `fw fabric drift` now has the class (T-3430) and
# `fw doctor` mirrors it, but both are pull-only; this is the scheduled path
# that sees the number without anyone asking.
#
# WARN, never FAIL: an underdescribed card is a quality debt, not a broken
# build, and the remedy is a one-line command the WARN names. Silent when the
# project has no .fabric/components/ — a project that never adopted the fabric
# gets neither a clean bill of health it did not earn nor a nag.
check_fabric_underpopulated() {
    local _cdir="$PROJECT_ROOT/.fabric/components"
    [ -d "$_cdir" ] || return 0
    local _scanner="$FRAMEWORK_ROOT/agents/fabric/lib/underpopulated.py"
    [ -f "$_scanner" ] || return 0

    local _json
    _json=$(python3 "$_scanner" "$_cdir" --json --limit 5 2>/dev/null) || {
        warn "Fabric card quality unreadable" \
             ".fabric/components/ exists but the under-populated scan did not run" \
             "Run: python3 agents/fabric/lib/underpopulated.py .fabric/components — an unreadable scan is itself the silent shape T-3430 closes"
        return 0
    }
    [ -n "$_json" ] || return 0

    # Flattened by a real file, not a heredoc-in-$(): that shape is the
    # canonical bin/fw self-lockout (L-332/L-408), and doctor shares the helper.
    local _facts _total _todo _unknown _noedges _first
    _facts=$(FW_FAB_JSON="$_json" python3 "$FRAMEWORK_ROOT/lib/fabric_doctor_facts.py" 2>/dev/null) || return 0
    [ -n "$_facts" ] || return 0
    IFS=$'\t' read -r _total _todo _unknown _noedges <<< "$_facts"
    _first=$(FW_FAB_JSON="$_json" python3 "$FRAMEWORK_ROOT/lib/fabric_doctor_facts.py" --offenders 2>/dev/null || true)

    if [ "${_total:-0}" -eq 0 ]; then
        pass "Fabric: 0 under-populated card(s) — every card has a purpose, a subsystem and at least one edge"
        return 0
    fi
    warn "Fabric: $_total under-populated card(s)" \
         "TODO purpose: $_todo, unknown subsystem: $_unknown, no edges: $_noedges${_first:+ — e.g. $_first}" \
         "Run: bin/fw fabric enrich --describe-only (fills purpose/subsystem from each file's own header; names what it refuses). Zero-edge cards want a look, not a re-run: bin/fw fabric drift"
}
check_fabric_underpopulated

# T-5532. An edge that is not a {target, type} mapping (a plain string, or
# id/relationship keys) is skipped by every fabric reader, so the card looks
# connected while the graph is not. 91 such edges sat unflagged until an
# outside validator found them. Same predicate as `fw fabric drift` section 5.
# WARN, never FAIL; silent when the project has no .fabric/components/.
check_fabric_edge_shape() {
    local _cdir="$PROJECT_ROOT/.fabric/components"
    [ -d "$_cdir" ] || return 0
    local _scanner="$FRAMEWORK_ROOT/agents/fabric/lib/edge_shape.py"
    [ -f "$_scanner" ] || return 0
    local _raw _n _first
    _raw=$(python3 "$_scanner" "$_cdir" --limit 3 2>/dev/null) || {
        warn "Fabric edge shape unreadable" \
             "the edge-shape scan did not run" \
             "Run: python3 agents/fabric/lib/edge_shape.py .fabric/components"
        return 0
    }
    _n=$(sed -n 's/^##MALFORMED_EDGES=\([0-9]*\)##$/\1/p' <<<"$_raw")
    : "${_n:=0}"
    if [ "$_n" -eq 0 ]; then
        pass "Fabric: every card edge is a {target, type} mapping"
        return 0
    fi
    _first=$({ grep '^  ! ' <<<"$_raw" || true; } | head -1 | sed 's/^ *! //')
    warn "Fabric: $_n malformed edge(s) (not {target, type})" \
         "every fabric reader skips them${_first:+ — e.g. $_first}" \
         "Run: python3 agents/fabric/lib/edge_shape.py .fabric/components --fix"
}
check_fabric_edge_shape

# T-5608 (T-5563 GO). Edge kinds and node types come from one declared list
# (agents/fabric/lib/vocabulary.py), and depended_by is generated from the
# forward edges. FAIL on an undeclared kind or node type, or a depended_by that
# differs from the generated one (a hand edit, or a writer outside the list).
# Same predicate as `fw fabric vocab-check`. Silent without .fabric/components/.
check_fabric_vocabulary() {
    local _cdir="$PROJECT_ROOT/.fabric/components"
    [ -d "$_cdir" ] || return 0
    local _scanner="$FRAMEWORK_ROOT/agents/fabric/lib/normalize.py"
    [ -f "$_scanner" ] || return 0
    local _raw _rc=0 _n _first
    _raw=$(python3 "$_scanner" "$_cdir" --lint --limit 3 2>&1) || _rc=$?
    _n=$(sed -n 's/^##VOCAB_FINDINGS=\([0-9]*\)##$/\1/p' <<<"$_raw")
    if [ -z "$_n" ]; then
        fail "Fabric vocabulary check did not run" \
             "normalize.py --lint exited $_rc without a result line" \
             "Run: bin/fw fabric vocab-check"
        return 0
    fi
    if [ "$_n" -eq 0 ]; then
        pass "Fabric: every edge kind and node type is declared; depended_by matches the forward edges"
        return 0
    fi
    _first=$({ grep '^  ! ' <<<"$_raw" || true; } | head -1 | sed 's/^ *! //')
    # T-5616: the core vocabulary binds the framework's own fabric. A consumer may
    # describe its own domain (ring20: ct, vm, host, mesh-uplink) and has no way yet to
    # declare it, so there the finding is a WARN, never a pre-push FAIL.
    local _fw_real _pr_real
    _fw_real=$(cd "$FRAMEWORK_ROOT" 2>/dev/null && pwd -P)
    _pr_real=$(cd "$PROJECT_ROOT" 2>/dev/null && pwd -P)
    if [ -n "$_fw_real" ] && [ "$_fw_real" = "$_pr_real" ]; then
        fail "Fabric: $_n vocabulary finding(s)" \
             "undeclared edge kind/node type or hand-edited depended_by${_first:+ — e.g. $_first}" \
             "Run: bin/fw fabric normalize (dry run), then bin/fw fabric normalize --apply"
    else
        warn "Fabric: $_n vocabulary finding(s) against the AEF core vocabulary" \
             "undeclared edge kind/node type or hand-edited depended_by${_first:+ — e.g. $_first}; a project's own domain kinds land here until it can declare them" \
             "Inspect: $(_emit_user_command "fabric vocab-check") — fix drift with $(_emit_user_command "fabric normalize"); domain kinds need no action"
    fi
}
check_fabric_vocabulary

# Design-conformance register (T-3691 items 3 + 5, T-3694)
# Predicate: lib/design_register.py — the same module fw doctor, /approvals and the
# update-task.sh close gate use. Registers are found via arc design_doc:/register_docs:
# AND any docs/**/*.md carrying a fenced `register:` YAML block.
#   FAIL: a row with no owner_task, an owner that does not exist, or an owner that is
#         completed while the row is not built (T-3561 closed owning R6 'partial').
#   WARN: a captured task that owns an unbuilt row or is an arc's keystone/slice 1,
#         captured for more than 3 days (T-3397/T-3561 sat captured while the arc
#         read healthy).
check_register_requirements() {
    local _mod="$FRAMEWORK_ROOT/lib/design_register.py"
    if [ ! -f "$_mod" ]; then
        fail "Design-conformance register: lib/design_register.py missing" "" \
             "Restore lib/design_register.py (bin/fw vendor self in consumers)"
        return 0
    fi
    local reg_out reg_rc=0
    reg_out=$(python3 "$_mod" violations --root "$PROJECT_ROOT" 2>&1) || reg_rc=$?
    if [ $reg_rc -eq 0 ]; then
        pass "Design-conformance register: every row has a live or finished-and-built owner"
    elif [ $reg_rc -eq 1 ]; then
        fail "Design-conformance register: $(printf '%s\n' "$reg_out" | grep -c .) row(s) without a valid owner" \
             "$reg_out" \
             "Point owner_task at the ACTIVE task that will build the row (or mark the row built with evidence)"
    else
        fail "Design-conformance register check could not run (rc=$reg_rc)" "$reg_out" \
             "python3 lib/design_register.py violations --root \"\$PROJECT_ROOT\""
    fi

    local ks_out ks_rc=0
    ks_out=$(python3 "$_mod" stale-keystones --root "$PROJECT_ROOT" --days 3 2>&1) || ks_rc=$?
    if [ $ks_rc -eq 0 ]; then
        pass "Stale keystones: none captured >3 days"
    elif [ $ks_rc -eq 1 ]; then
        warn "Stale keystones: $(printf '%s\n' "$ks_out" | grep -c .) captured >3 days" \
             "$ks_out" \
             "Start the keystone (fw work-on T-XXX) or re-plan the arc; listed on Watchtower /approvals"
    else
        warn "Stale-keystone check could not run (rc=$ks_rc)" "$ks_out" ""
    fi
}
check_register_requirements

# T-4370 (G-119): a task with github_issue: whose issue ledger lacks the stage its state implies
# (started-work -> in-progress, work-completed -> fixed-on-bleeding-edge, a commit in a v* tag ->
# released). WARN, never FAIL: the fix is re-running the lifecycle/release verbs. Internal-author
# issues (T-4342) are exempt. Read-only: no network, no gh.
check_issue_ledger_lag() {
    local _mod="$FRAMEWORK_ROOT/lib/issues_lag.py"
    if [ ! -f "$_mod" ]; then
        warn "Issue-ledger lag: lib/issues_lag.py missing — GitHub issue stages are UNCHECKED" "" \
             "Restore it: bin/fw vendor self (or fw upgrade)"
        return 0
    fi
    local lag_out lag_rc=0
    lag_out=$(python3 "$_mod" audit --root "$PROJECT_ROOT" 2>&1) || lag_rc=$?
    if [ $lag_rc -eq 0 ]; then
        pass "Issue-ledger lag: every linked task's GitHub issue has the stage its state implies"
    elif [ $lag_rc -eq 1 ]; then
        warn "Issue-ledger lag: $(printf '%s\n' "$lag_out" | grep -c '^LAG ') linked issue(s) behind their task (G-119)" \
             "$(printf '%s\n' "$lag_out" | sed 's/^LAG //' | head -5 | tr '\n' ';')" \
             "Post the missing stage: bin/fw issues lifecycle T-XXXX --event started|closed; released: bin/fw issues release vX --range ..."
    else
        warn "Issue-ledger lag check could not run (rc=$lag_rc)" "$lag_out" \
             "Run: python3 lib/issues_lag.py audit --root \"\$PROJECT_ROOT\""
    fi
}
check_issue_ledger_lag

echo ""
fi # end structure

# ============================================
# SECTION 1b: WHOLE-TREE SCANS
# ============================================
# T-1845: Audit-time secret-scan + large-file scan. These were both pre-commit
# only, which misses: --no-verify bypasses, files committed before the hook
# existed, hook installation drift on cron-run hosts. Audit-mode scan-tree
# closes the gap — same shape as the cron registry sync check above (the gate
# was wired but not measured at the audit horizon).
#
# T-3062: they belong to the DAILY horizon T-1845 named, and they were in
# `structure`, which is the horizon the pre-push hook runs on every push. That
# mismatch is why they are their own section now.
#
# Measured on this repo, `--section structure` before the split:
#
#   everything up to the hook-threshold check   51s
#   secret scan   (scan-tree)                  188s
#   large-file    (scan-tree)                   95s
#   the remaining nine checks                   13s
#   ------------------------------------------------
#   total                                      347s
#
# The pre-push hook bounds a push at 60s (handover.sh `_push_timeout`), so the
# gate could not finish inside the window it is given, on any path. Pushes were
# not blocked — they were killed partway through, which looks the same from the
# outside and reports nothing. Seven commits sat unpushed across four sessions.
# The same 283s was also being paid every 30 minutes by the `structural-30m`
# cron, which is where the audit lock contention in T-1719/OBS-221 came from.
#
# Scoping, so this stays honest: `should_run_section` is true for every section
# when no `--section` filter is given, so a full audit (`fw audit --cron`, the
# daily 08:00 job) still runs these. What changes is that a caller who asks for
# `structure` by name no longer gets them. Coverage moves from every-30-minutes
# to daily — which is the horizon T-1845 asked for in the first place. To run
# them on demand: `fw audit --section tree`.
if should_run_section "tree"; then
section_mark "tree"
echo "=== WHOLE-TREE SCANS ==="

SECRET_SCANNER="$FRAMEWORK_ROOT/agents/git/lib/secret-scan.sh"
if [ -x "$SECRET_SCANNER" ]; then
    _ss_out=$(PROJECT_ROOT="$PROJECT_ROOT" "$SECRET_SCANNER" scan-tree 2>&1)
    _ss_rc=$?
    if [ "$_ss_rc" -eq 3 ]; then
        # T-3971: no catalogue = content not scanned. Never a PASS (ring20 measured a
        # planted AWS key reported as "tracked tree clean").
        fail "Secret scan NOT CHECKED — tracked content was not scanned (T-3971, T-3983)" \
             "$(echo "$_ss_out" | tail -3)" \
             "The evidence names the cause. No catalogue: .agentic-framework/bin/fw upgrade (consumer) or bin/fw vendor self (framework repo). No tracked files: the project root is not a git work tree or its index is empty"
    elif [ "$_ss_rc" -ne 0 ]; then
        _ss_count=$(echo "$_ss_out" | grep -c "^  \[" || true)
        fail "Secret scan: $_ss_count finding(s) in tracked tree (T-1844)" \
             "$(echo "$_ss_out" | head -5)" \
             "Remove the secret from source + history (filter-repo if already committed); allowlist false-positives in the project-root .secret-scan-allowlist (not .agentic-framework/, which fw upgrade replaces)"
    else
        pass "Secret scan: tracked tree clean"
    fi
fi

LARGE_FILE_SCANNER="$FRAMEWORK_ROOT/agents/git/lib/large-file-scan.sh"
if [ -x "$LARGE_FILE_SCANNER" ]; then
    _lf_out=$(PROJECT_ROOT="$PROJECT_ROOT" "$LARGE_FILE_SCANNER" scan-tree 2>&1)
    _lf_rc=$?
    if [ "$_lf_rc" -ne 0 ]; then
        _lf_count=$(echo "$_lf_out" | grep -c "\[BLOCK\]" || true)
        warn "Large-file gate: $_lf_count tracked file(s) above block threshold (T-1845)" \
             "$(echo "$_lf_out" | head -5)" \
             "Untrack + add to .gitignore, or allowlist if deliberate: git rm --cached <path> && echo <path> >> .gitignore"
    else
        pass "Large-file gate: tracked tree clean"
    fi
fi

echo ""
fi # end tree

# ============================================
# WORKFLOW MAPS (T-5914, inception T-5912)
# ============================================
# Runs 832's pinned validator with the project's field catalog over the newest version of
# every map, and reports what each map declares. The validator judges what is present, so a
# map with no data, conditions or state changes passes it; the coverage line is what makes
# that absence visible. Predicate and counts: lib/workflow_map_check.py.
#
# Its own section, not part of `structure`, for one reason: validator errors FAIL here, and
# `structure` is what pre-push runs, so an error in one draft map would refuse every push of
# unrelated work. Cost is not the reason (under a second on 18 maps). A full audit runs it;
# on demand: `fw audit --section workflow-maps`.
if should_run_section "workflow-maps"; then
section_mark "workflow-maps"
echo "=== WORKFLOW MAPS ==="

check_workflow_maps() {
    local _store="$PROJECT_ROOT/.context/designer/projects"
    local _mod="$FRAMEWORK_ROOT/lib/workflow_map_check.py"
    if [ ! -d "$_store" ]; then
        info "Workflow maps: this project has no map store (.context/designer/projects), nothing to check"
        return 0
    fi
    local _out _rc=0 _err
    _err=$(mktemp "${TMPDIR:-/tmp}/fw-audit-maps.XXXXXX")
    _out=$(_audit_bounded -t 120 python3 "$_mod" --root "$PROJECT_ROOT" --framework "$FRAMEWORK_ROOT" \
           --catalog "$(fw_config DESIGNER_FIELD_CATALOG "" 2>/dev/null)" 2>"$_err") || _rc=$?
    if [ "$_rc" -ne 0 ]; then
        fail "Workflow maps NOT CHECKED: the map check could not run (rc=$_rc)" \
             "$(tail -3 "$_err")" \
             "The evidence names the cause. A missing or mismatched validator: fw designer install"
        rm -f "$_err"
        return 0
    fi
    rm -f "$_err"

    local _k _a _b _c _d _e _f _g _validator="" _catalog="no field catalog" _stale="" _errors=0 _warns=0 _gaps=0 _maps=0
    while IFS=$'\t' read -r _k _a _b _c _d _e _f _g; do
        case "$_k" in
            VALIDATOR) _validator="$_a" ;;
            CATALOG)
                case "$_a" in
                    used) _catalog="field catalog $_b" ;;
                    none)
                        warn "Workflow maps: no field catalog configured, so data fields and expected values are not checked against one" \
                             "$_b" "Set one: fw config set DESIGNER_FIELD_CATALOG <path relative to the project root>" ;;
                    *)
                        fail "Workflow maps: the configured field catalog cannot be used; maps were validated without it" \
                             "$_b" "Fix the file or the DESIGNER_FIELD_CATALOG setting (format v1: version 1 and an attributes list)" ;;
                esac ;;
            ERROR)
                _errors=$((_errors + 1))
                fail "Workflow map $_a: [$_b] $_c" "$_d" \
                     "Correct map ${_a%@*} in the designer and save a new version" ;;
            WARN)
                _warns=$((_warns + 1))
                warn "Workflow map $_a: [$_b] $_c" "$_d" \
                     "Correct map ${_a%@*} in the designer and save a new version" ;;
            STALE) _stale="${_stale:+$_stale, }$_a (meta.json latest: $_b)" ;;
            HELD) info "Workflow map ${_a%@*}: current version held at v$_b, newest is ${_a##*@}: $_c" ;;
            COVER)
                local _line="Workflow map coverage $_b: steps with data $_c/$_d, gateways fully conditioned $_e/$_f, steps with a declared state change $_g"
                if [ "$_a" = "full" ]; then
                    pass "$_line"
                else
                    _gaps=$((_gaps + 1))
                    warn "$_line" \
                         "Full coverage: every step has an aef:io, every deciding gateway has a condition or default on each branch, and at least one step has an aef:expect on a status field" \
                         "Add what the workflow does to map ${_b%@*}; how to write it: docs/reports/T-5912-workflow-map-data-and-checks.md (authoring guide)"
                fi ;;
            MAPS) _maps="$_a" ;;
        esac
    done <<< "$_out"

    if [ -n "$_stale" ]; then
        # T-5922: FAIL. Two readers disagree on which version is current, and nothing says why.
        fail "Workflow maps: meta.json 'latest' is not the newest version on disk and no reason is recorded; the newest was checked, readers of 'latest' get the other one" \
             "$_stale" \
             "cd $PROJECT_ROOT && python3 $FRAMEWORK_ROOT/lib/designer_store.py sync .context/designer/projects (or, if it is held back on purpose: designer_store.py hold <projects_dir> <map> <v> --reason '...')"
    fi
    info "Workflow maps: $_maps map(s) checked with $_validator and $_catalog: $_errors error(s), $_warns warning(s), $_gaps below full coverage"
}
check_workflow_maps

# T-5915: the status changes a map's steps declare (aef:expect on the status field) against the
# transitions the code enforces, both ways. The arrow check is check_map_conformance (structure,
# WARN). This one is here because it FAILs, and `structure` runs at pre-push (see above).
# Framework repo only: tools/conformance-registry.yaml says which map answers to which source.
check_map_state_changes() {
    local _tool="$PROJECT_ROOT/tools/corpus_conformance.py"
    if [ ! -f "$_tool" ] || [ ! -f "$PROJECT_ROOT/tools/conformance-registry.yaml" ] \
       || [ ! -d "$PROJECT_ROOT/.context/designer/projects" ]; then
        return 0
    fi
    local _out _rc=0 _err _k _a _b _c _d
    _err=$(mktemp "${TMPDIR:-/tmp}/fw-audit-mapstate.XXXXXX")
    _out=$(_audit_bounded -t 60 python3 "$_tool" --state-changes --root "$PROJECT_ROOT" 2>"$_err") || _rc=$?
    case "$_rc" in
        0|1|3) ;;
        *) fail "Workflow map state changes NOT CHECKED: the check could not run (rc=$_rc)" \
                "$(tail -3 "$_err")" "The evidence names the map or file that could not be read" ;;
    esac
    rm -f "$_err"
    while IFS=$'\t' read -r _k _a _b _c _d; do
        case "$_k" in
            FORBIDDEN)
                fail "Workflow map $_a: step $_b declares a status change the code forbids: $_c to $_d" \
                     "Allowed transitions: status-transitions.yaml, enforced by agents/task-create/update-task.sh" \
                     "Correct the step's expected status in map $_a and save a new version, or change the code's transitions if the map is right" ;;
            OMITTED)
                warn "Workflow map $_a: no step declares a status change the code allows: $_b to $_c" "" \
                     "Add the required and resulting status to the step of map $_a that makes this change" ;;
            UNCLEAR)
                warn "Workflow map $_a: step $_b declares a status that cannot be compared with the code" "$_c" \
                     "State the required status on the input and the resulting status on the output" ;;
            NONE) info "Workflow map $_a: its steps declare no status, so its state changes are not compared with the code" ;;
            MATCH) pass "Workflow map $_a: declared status changes are exactly the $_b the code allows" ;;
        esac
    done <<< "$_out"
}
check_map_state_changes

echo ""
fi # end workflow-maps

# ============================================
# SECTION 2: TASK COMPLIANCE CHECKS
# ============================================
if should_run_section "compliance"; then
section_mark "compliance"
echo "=== TASK COMPLIANCE CHECKS ==="

# Check each active task (T-955: uses single-pass scan)
task_count=0
valid_task_count=0

if [ -n "$ACTIVE_SCAN" ]; then
    task_count=$(echo "$ACTIVE_SCAN" | python3 -c "import sys,json; print(json.load(sys.stdin)['stats']['total'])" 2>/dev/null || echo "0")
    valid_task_count=$(echo "$ACTIVE_SCAN" | python3 -c "import sys,json; print(json.load(sys.stdin)['stats']['valid'])" 2>/dev/null || echo "0")

    # Emit warnings for compliance issues
    while IFS='|' read -r task_name issue; do
        [ -z "$task_name" ] && continue
        warn "Task $task_name $issue" \
             "Compliance check failed" \
             "Fix $issue in $task_name"
    done < <(echo "$ACTIVE_SCAN" | python3 -c "
import sys, json
data = json.load(sys.stdin)
for item in data['compliance']['issues']:
    print(f\"{item['task']}|{item['issue']}\")
" 2>/dev/null)
fi

if [ "$task_count" -eq 0 ]; then
    warn "No active tasks found" \
         ".tasks/active/ is empty" \
         "Create tasks for ongoing work"
else
    if [ "$valid_task_count" -eq "$task_count" ]; then
        pass_over "$task_count" "active task(s)" "All active tasks are valid"
    else
        echo "       $valid_task_count of $task_count tasks fully valid"
    fi
fi

echo ""
fi # end compliance

# ============================================
# SECTION 2B: TASK QUALITY CHECKS (P-001, P-004)
# ============================================
if should_run_section "quality"; then
section_mark "quality"
echo "=== TASK QUALITY CHECKS ==="

# Quality checks (T-955: uses single-pass scan)
quality_issues=0

if [ -n "$ACTIVE_SCAN" ]; then
    while IFS='|' read -r task_id issue task_file; do
        [ -z "$task_id" ] && continue
        warn "Task $task_id has $issue" \
             "Quality check failed" \
             "Fix in $task_file"
        quality_issues=$((quality_issues + 1))
    done < <(echo "$ACTIVE_SCAN" | python3 -c "
import sys, json
data = json.load(sys.stdin)
for item in data['quality']['issues']:
    print(f\"{item['id']}|{item['issue']}|{item['file']}\")
" 2>/dev/null)
fi

if [ "$quality_issues" -eq 0 ]; then
    pass_over "$task_count" "active task(s)" "All active tasks meet quality thresholds" \
         "" "0 active tasks were scanned for quality — the thresholds asserted nothing this run"
fi

echo ""
fi # end quality

# ============================================
# SECTION 2C: UNCLOSED-BUT-SATISFIED TASKS (T-3061, OBS-316/OBS-317)
# ============================================
# Active tasks where every Agent AC is ticked and no Human AC is left
# unticked, but the task is still sitting in started-work/issues. T-3060
# swept the corpus by hand and found 17 of 43 in-flight tasks in this state —
# this section is the recurring rail. Proposes only: it changes no status,
# ticks no box (A2). A ticked checkbox is a claim the agent that wrote it
# made, not evidence a human or a gate has verified — see CLAUDE.md's Human
# Task Completion Rule, which is exactly why this is a WARN, not a FAIL (A5).
if should_run_section "quality"; then
if [ -n "$ACTIVE_SCAN" ]; then
    UNCLOSED_REPORT_DIR="$AUDITS_DIR/unclosed-satisfied"
    mkdir -p "$UNCLOSED_REPORT_DIR"
    UNCLOSED_REPORT_PATH="$UNCLOSED_REPORT_DIR/LATEST.md"

    _unclosed_summary=$(echo "$ACTIVE_SCAN" | python3 -c "
import json, sys

data = json.load(sys.stdin)
u = data.get('unclosed_satisfied', {})
tasks = u.get('tasks', [])
count = u.get('count', 0)
no_verif = u.get('no_verification_count', 0)

report_path = '$UNCLOSED_REPORT_PATH'
lines = []
lines.append('# Unclosed-but-satisfied active tasks')
lines.append('')
lines.append('_Generated by \`fw audit\` (T-3061). Read-only — no task is closed, no')
lines.append('status changed, no box ticked by this scan._')
lines.append('')
lines.append('## Criterion')
lines.append('')
lines.append('A task in \`.tasks/active/\` qualifies when: frontmatter \`status:\` is')
lines.append('\`started-work\` or \`issues\`; the Acceptance Criteria section has at least')
lines.append('one Agent AC; every Agent AC is ticked \`- [x]\`; zero Human AC checkboxes')
lines.append('are left unticked. Lines inside HTML comment blocks (including the task')
lines.append('template\'s own example ACs) are excluded, so an unedited template never')
lines.append('self-qualifies.')
lines.append('')
lines.append('## Limits — read before acting on this list')
lines.append('')
lines.append('**A ticked box is a claim, not evidence.** This scan reads checkbox')
lines.append('characters; it does not run the task\'s \`## Verification\` block, does not')
lines.append('re-derive whether the described work actually shipped, and cannot tell a')
lines.append('genuinely finished task from one where an agent ticked ahead of itself.')
lines.append('Each row below is a **candidate for close, never a closure** — verify with')
lines.append('\`fw task verify T-XXX\` or a per-task review before touching')
lines.append('\`fw task update --status work-completed\`. Never batch-close on this list')
lines.append('alone (CLAUDE.md Human Task Completion Rule).')
lines.append('')
lines.append(f'Rows with an empty \`## Verification\` block need that scrutiny most —')
lines.append('nothing mechanical would gate their close.')
lines.append('')
lines.append(f'## Qualifying tasks ({count})')
lines.append('')
if tasks:
    lines.append('| Task | Status | Workflow | Name | Agent ACs | Verification cmds? |')
    lines.append('|------|--------|----------|------|----------:|--------------------|')
    for t in tasks:
        name = (t.get('name') or '').replace('|', '\\\\|')
        if len(name) > 55:
            name = name[:52] + '...'
        verif = 'yes' if t.get('has_verification') else '**no**'
        lines.append(f\"| {t['id']} | {t['status']} | {t['workflow_type']} | {name} | {t['agent_ac_count']} | {verif} |\")
else:
    lines.append('None found — every started-work/issues task with satisfied ACs has')
    lines.append('already been closed or has an outstanding box.')
lines.append('')

with open(report_path, 'w') as f:
    f.write('\n'.join(lines) + '\n')

# T-3105: print unconditionally. This line used to fire only when count > 0,
# so an empty summary meant EITHER no-findings OR the-python-above-died (its
# stderr goes to /dev/null) — and the shell below scored both as PASS.
# Emitting the count on every run lets the shell tell the two apart.
capped_ids = [t['id'] for t in tasks[:10]]
overflow = count - len(capped_ids)
id_str = ', '.join(capped_ids)
if overflow > 0:
    id_str += f' (+{overflow} more)'
print(f'{count}|{no_verif}|{id_str}')
" 2>/dev/null)

    if [ -z "$_unclosed_summary" ]; then
        warn_unenumerable "the unclosed-satisfied scan over .tasks/active/" \
             "Satisfied-but-unclosed active tasks" \
             "the python3 pass over ACTIVE_SCAN produced no summary line (its stderr is discarded)" \
             "Re-run the block without 2>/dev/null to see the error; until then this rail asserts nothing"
    else
        IFS='|' read -r _u_count _u_no_verif _u_ids <<< "$_unclosed_summary"
        if [ "${_u_count:-0}" -gt 0 ]; then
            warn "$_u_count active task(s) have every Agent AC ticked and no Human AC outstanding, but are still started-work/issues" \
                 "$_u_ids — $_u_no_verif of these have an empty ## Verification block (no mechanical close gate)" \
                 "Candidates for close, not closures — spot-check with 'fw task verify T-XXX' per task, then 'fw task update T-XXX --status work-completed'. Full list: $UNCLOSED_REPORT_PATH"
        else
            pass_over "$(find "$PROJECT_ROOT/.tasks/active" -maxdepth 1 -name 'T-*.md' -type f 2>/dev/null | wc -l)" \
                 "active task(s)" "No active tasks are satisfied-but-unclosed" \
                 "" ".tasks/active/ holds no task files — the scan had nothing to qualify"
        fi
    fi
fi
echo ""
fi # end unclosed-satisfied

# ============================================
# SECTION 3: GIT TRACEABILITY CHECKS
# ============================================
if should_run_section "traceability"; then
section_mark "traceability"
echo "=== GIT TRACEABILITY CHECKS ==="

if git -C "$PROJECT_ROOT" rev-parse --git-dir > /dev/null 2>&1; then
    # T-590: Traceability baseline — only count commits after baseline on imported projects
    TRACE_BASELINE_FILE="$PROJECT_ROOT/.context/project/traceability-baseline"
    trace_range=""
    if [ -f "$TRACE_BASELINE_FILE" ]; then
        trace_base=$(tr -d '[:space:]' < "$TRACE_BASELINE_FILE")
        if git -C "$PROJECT_ROOT" rev-parse --verify "$trace_base" >/dev/null 2>&1; then
            trace_range="${trace_base}..HEAD"
            pass "Traceability baseline active (excluding pre-ingestion commits)"
        fi
    fi

    # shellcheck disable=SC2086 # trace_range intentionally unquoted — empty means no range arg
    total_commits=$(git -C "$PROJECT_ROOT" log --oneline $trace_range 2>/dev/null | wc -l | tr -d ' ')
    # shellcheck disable=SC2086
    task_commits=$(git -C "$PROJECT_ROOT" log --oneline $trace_range 2>/dev/null | grep -cE "T-[0-9]+" || true)

    if [ "$total_commits" -gt 0 ]; then
        pct=$((task_commits * 100 / total_commits))

        if [ "$pct" -ge 80 ]; then
            pass "Git traceability: $pct% ($task_commits/$total_commits commits reference tasks)"
        elif [ "$pct" -ge 50 ]; then
            warn "Git traceability below target: $pct%" \
                 "$task_commits of $total_commits commits reference tasks" \
                 "Reference tasks in commit messages: git commit -m 'T-XXX: description'"
        else
            fail "Git traceability low: $pct%" \
                 "Only $task_commits of $total_commits commits reference tasks" \
                 "Enforce task references in commits"
        fi
    fi

    # Check for uncommitted changes (T-1392: filter session-state noise)
    # Session-state files (watchtower logs/pid, audits, monitors, focus, metrics
    # history, ephemeral approvals, counters) churn under normal operation and
    # would otherwise drown out signal from real source/code changes.
    _SESSION_STATE_FILTER='^\.context/(working/(watchtower\.|session\.yaml|focus\.yaml|\.session-metrics\.yaml|\.tool-counter|\.edit-counter|\.budget-status|\.gate-bypass-log\.yaml|\.approval-notified|\.restart-requested|\.dispatch-approval)|audits/|monitors/|approvals/(pending|resolved)-|project/metrics-history\.yaml|locks/)'
    _ALL_DIRTY=$(git -C "$PROJECT_ROOT" status --porcelain | awk '{print $2}')
    if [ -n "$_ALL_DIRTY" ]; then
        _REAL_DIRTY=$(printf '%s\n' "$_ALL_DIRTY" | grep -Ev "$_SESSION_STATE_FILTER" || true)
        _NOISE_COUNT=$(printf '%s\n' "$_ALL_DIRTY" | grep -Ec "$_SESSION_STATE_FILTER" || true)
        if [ -n "$_REAL_DIRTY" ]; then
            _REAL_COUNT=$(printf '%s\n' "$_REAL_DIRTY" | wc -l | tr -d ' ')
            warn "Uncommitted changes present" \
                 "$_REAL_COUNT real file(s) modified ($_NOISE_COUNT session-state file(s) ignored)" \
                 "Commit changes with task reference or stash"
        else
            pass "Working directory clean ($_NOISE_COUNT session-state file(s) churning, ignored)"
        fi
    else
        pass "Working directory clean"
    fi
    unset _SESSION_STATE_FILTER _ALL_DIRTY _REAL_DIRTY _NOISE_COUNT _REAL_COUNT

    # Quality Check: Verify task refs in commits exist as actual tasks
    #
    # T-3053: a commit subject may name more than one task ("T-A/T-B-side: ...",
    # "T-A: ...; T-B recommendation"). The question this check asks is whether the
    # commit is traceable to a real task, so ANY resolving ref answers it. Reading
    # only the first (`grep -oE "T-[0-9]+" | head -1`) reported a false orphan
    # whenever the leading ref did not resolve but a later one did.
    #
    # The traceability percentage at :2432 already counts a commit as referencing a
    # task when *any* T-ref is present — this loop was the only place that silently
    # narrowed that to the first, so the two measures disagreed about the same
    # commit. Any-resolves is the reading that makes them agree.
    orphan_refs=0
    # shellcheck disable=SC2086 # trace_range intentionally unquoted
    while IFS= read -r commit_line; do
        # Every ref in the subject, de-duplicated, order preserved.
        _refs=$(echo "$commit_line" | grep -oE "T-[0-9]+" | awk '!seen[$0]++')
        [ -n "$_refs" ] || continue

        _any_resolved=0
        _unresolved=""
        while IFS= read -r _ref; do
            [ -n "$_ref" ] || continue
            if [ -n "$(find "$TASKS_DIR" -name "${_ref}-*.md" -type f 2>/dev/null | head -1)" ]; then
                _any_resolved=1
            else
                _unresolved="${_unresolved}${_ref} "
            fi
        done <<< "$_refs"

        # At least one named task exists → the commit is traceable, which is what
        # this check measures. Unresolved siblings are deliberately not reported:
        # warning about them would re-introduce the noise class in the other
        # direction (a real task plus a stale mention is not an orphan commit).
        [ "$_any_resolved" -eq 1 ] && continue

        # Nothing resolved. Both pre-existing escapes still apply below.
        #
        # T-2058: suppress WARN when a later commit explicitly reverted this task
        # (deliberate orphan). Pattern: any commit message containing "revert ... T-NNNN".
        # Capture-then-grep avoids SIGPIPE on truncation (L-387 safe pattern).
        # T-3053: suppress only when EVERY unresolved ref has a revert chain — one
        # reverted task must not hide a genuinely orphaned sibling. For a single-ref
        # commit this is bit-identical to the pre-T-3053 test.
        _revert_log=$(git -C "$PROJECT_ROOT" log --all --format=%s 2>/dev/null)
        _all_reverted=1
        for _ref in $_unresolved; do
            if ! echo "$_revert_log" | grep -qiE "revert[^A-Za-z0-9_].*${_ref}([^0-9]|$)"; then
                _all_reverted=0
                break
            fi
        done
        unset _revert_log
        [ "$_all_reverted" -eq 1 ] && continue

        commit_sha=$(echo "$commit_line" | cut -d' ' -f1)
        # T-2851: a root commit predates every task by construction, so it
        # cannot reference one. `fw init`'s bootstrap commit (lib/init.sh:742)
        # is exactly this case and made every fresh project fail its own
        # traceability audit on day zero. Keyed on parentlessness, not on the
        # `T-000` sentinel — see lib/traceability.sh for why that distinction
        # is what stops this being a general P-002 escape hatch.
        if trace_is_root_commit "$PROJECT_ROOT" "$commit_sha"; then
            continue
        fi
        if [ "$orphan_refs" -eq 0 ]; then
            echo ""
        fi
        _ref_list=$(echo "$_unresolved" | sed 's/ *$//; s/ /, /g')
        warn "Commit $commit_sha references non-existent task $_ref_list" \
             "Task file(s) for $_ref_list not found in .tasks/" \
             "Create task or fix commit reference"
        orphan_refs=$((orphan_refs + 1))
    done < <(git -C "$PROJECT_ROOT" log --oneline $trace_range 2>/dev/null)
    unset _refs _ref _any_resolved _unresolved _all_reverted _ref_list

    if [ "$orphan_refs" -eq 0 ]; then
        pass_over "$task_commits" "task-referencing commit(s) in ${trace_range:-full history}" \
             "All commit task refs resolve to actual tasks" \
             "" "No commit in the traceability range carried a T-XXX reference, so nothing was resolved — check the range and the reference convention"
    fi

    # T-1255 (G-007): mirror drift check — github vs origin HEAD divergence.
    # Only runs when both 'origin' and 'github' remotes are configured.
    if git -C "$PROJECT_ROOT" remote get-url github >/dev/null 2>&1 \
       && git -C "$PROJECT_ROOT" remote get-url origin >/dev/null 2>&1; then
        _origin_head=$(_audit_bounded -t 0 timeout 10 git -C "$PROJECT_ROOT" ls-remote origin main 2>/dev/null | awk '"'"'{print $1}'"'"')
        _github_head=$(_audit_bounded -t 0 timeout 10 git -C "$PROJECT_ROOT" ls-remote github main 2>/dev/null | awk '"'"'{print $1}'"'"')
        if [ -n "$_origin_head" ] && [ -n "$_github_head" ]; then
            if [ "$_origin_head" = "$_github_head" ]; then
                pass "OneDev → GitHub mirror in sync (origin=github=${_origin_head:0:8})"
            else
                warn "OneDev → GitHub mirror drift (G-007): origin=${_origin_head:0:8} github=${_github_head:0:8}" \
                     "Direct push to github (or onedev down at handover time) likely caused divergence" \
                     "Investigate handover.sh push loop; ensure only origin is pushed (T-1255)"
            fi
        fi
    fi
else
    warn "Not a git repository" \
         "Git not initialized" \
         "Run: git init"
fi

echo ""
fi # end traceability

# ============================================
# SECTION: CORPUS HEALTH (T-3013, T-3005 slice 4)
# ============================================
#
# The one check in this file that actually retrieves something. Every other
# signal over the vector index counts rows or reads timestamps, which is why
# T-3004 ran five months green: nothing anywhere exercised embed → chunk →
# store → retrieve end to end.
#
# Its own section, deliberately NOT part of `structure`. `structure` is what
# pre-push runs, and pre-push already exceeds 180s and blocks every push
# (OBS-253); two embed round-trips would make a bad situation worse and would
# couple every push to Ollama being up. This runs on the 6-hourly cron instead.
if should_run_section "corpus-health"; then
section_mark "corpus-health"
echo "=== CORPUS HEALTH ==="

# T-3783: one predicate, shared with fw doctor / handover / the reindex cron
# (lib/vector_index_health.py). The previous body ran corpus_health() with
# cwd=PROJECT_ROOT and no FRAMEWORK_ROOT on the import path, so in every
# vendored consumer it reported "not importable — skipped" as INFO: the outage
# was graded as a pass. Unimportable, missing, stale, lagging, canary-miss and
# a missing index-reindex-hourly job are all FAIL now. Records the verdict and
# pushes the operator once when it turns red.
source "$FRAMEWORK_ROOT/lib/vector-index-health.sh"
_ch_out=$(vector_index_health) || true
while IFS='|' read -r _ch_v _ch_msg _ch_hint; do
    case "$_ch_v" in
        OK)   pass "Vector index — $_ch_msg" ;;
        WARN) warn "Vector index — $_ch_msg" "lib/vector_index_health.py" "${_ch_hint:-fw doctor}" ;;
        FAIL) fail "Vector index — $_ch_msg" "lib/vector_index_health.py (T-3783)" "${_ch_hint:-fw index reindex}" ;;
        SKIP) info "Vector index — $_ch_msg" ;;
    esac
done < <(printf '%s\n' "$_ch_out" | tail -n +2)

fi

# ============================================
# SECTION 4: ENFORCEMENT CHECKS
# ============================================
if should_run_section "enforcement"; then
section_mark "enforcement"
echo "=== ENFORCEMENT CHECKS ==="

# T-3541 (migration option B): legacy path-form slot 3 in AEF addresses. Each
# distinct path-form project= value read during the window leaves one WARN row in
# .context/working/aef-path-form-reads.jsonl; after AEF_PATH_FORM_UNTIL such an
# address is refused, so a non-zero count is the list of callers to migrate first.
_pf_json=$(PROJECT_ROOT="$PROJECT_ROOT" FW_AEF_PATH_FORM_LOG="$CONTEXT_DIR/working/aef-path-form-reads.jsonl" \
    python3 "$FRAMEWORK_ROOT/lib/aef_address.py" path-form-summary 2>/dev/null || true)
if [ -n "$_pf_json" ]; then
    _pf_line=$(printf '%s' "$_pf_json" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("%d|%d|%s|%s" % (d["count"], d["distinct"], d["example"] or "", d["window_end"]))' 2>/dev/null || true)
    IFS='|' read -r _pf_count _pf_distinct _pf_example _pf_end <<< "$_pf_line"
    if [ -n "${_pf_count:-}" ] && [ "$_pf_count" -gt 0 ] 2>/dev/null; then
        warn "AEF addresses: $_pf_count path-form project= read(s) ($_pf_distinct distinct) — refused after $_pf_end (AEF_PATH_FORM_UNTIL)" \
             "e.g. $_pf_example — log: .context/working/aef-path-form-reads.jsonl" \
             "Re-issue those addresses with project=<project-id> (fw whoami shows the id); slot 3 carries the id since T-3541"
    elif [ -n "${_pf_count:-}" ]; then
        pass "AEF addresses: no path-form project= reads (window ends $_pf_end)"
    fi
fi

# Check for bypass log
if [ -f "$CONTEXT_DIR/bypass-log.yaml" ]; then
    pass "Bypass log exists"
else
    # Only warn if there are commits without task refs (potential bypasses)
    if [ "$total_commits" -gt "$task_commits" ] 2>/dev/null; then
        warn "No bypass log found" \
             "Commits exist without task refs but no bypass log" \
             "Create .context/bypass-log.yaml to document exceptions"
    fi
fi

# T-1573 / F8: Surface .gate-bypass-log.yaml — auth-flag bypasses
# (--skip-sovereignty, --skip-acceptance-criteria, --skip-rca, etc.) are
# logged by update-task.sh:32-42 but nothing read the file before now.
#
# T-1862: split entries into SAFETY bypasses (--skip-* / --scope-reduction-acknowledged)
# vs OPERATIONAL overrides (--switch-focus). The former are correctness-gate skips
# and warrant a low threshold; the latter are routine cross-task work signals
# from T-1730 and should not contribute to the WARN count. Before this split,
# 51 normal --switch-focus events drowned out 3 genuine safety bypasses.
GATE_BYPASS_LOG="$PROJECT_ROOT/.context/working/.gate-bypass-log.yaml"
if [ -f "$GATE_BYPASS_LOG" ]; then
    # T-5783: grep exit 2 = unreadable log, reported, not read as zero bypasses
    gb_total=$(grep -cE "^[[:space:]]*- timestamp:" "$GATE_BYPASS_LOG" 2>/dev/null); _t5783_rc=$?
    if [ "$_t5783_rc" -gt 1 ]; then
        warn "Gate bypass log unreadable: $GATE_BYPASS_LOG" "grep exit $_t5783_rc" "Check the file's permissions and YAML"
        gb_total=0
    fi
    cutoff=$(date -u -d "7 days ago" +"%Y-%m-%dT%H:%M:%SZ" 2>/dev/null || \
             date -u -v-7d +"%Y-%m-%dT%H:%M:%SZ" 2>/dev/null || echo "1970-01-01T00:00:00Z")
    # T-1862: per-class counts. Awk walks entries, classifies by flag.
    read -r gb_safety gb_drift < <(awk -v cutoff="$cutoff" '
        BEGIN { in_window=0; current_flag="" }
        /^- timestamp:/ {
            # New entry: emit prior classification (if any), reset.
            if (in_window && current_flag != "") {
                if (current_flag == "--switch-focus") drift++; else safety++
            }
            ts=$0; gsub(/.*timestamp: ['"'"'"]?/, "", ts); gsub(/['"'"'"]?$/, "", ts);
            in_window = (ts >= cutoff)
            current_flag = ""
        }
        /^  flag:/ {
            f=$0; gsub(/.*flag: ['"'"'"]?/, "", f); gsub(/['"'"'"]?$/, "", f);
            current_flag = f
        }
        END {
            # Tail entry.
            if (in_window && current_flag != "") {
                if (current_flag == "--switch-focus") drift++; else safety++
            }
            print safety+0, drift+0
        }
    ' "$GATE_BYPASS_LOG" 2>/dev/null)
    gb_safety="${gb_safety:-0}"
    gb_drift="${gb_drift:-0}"
    gb_recent=$((gb_safety + gb_drift))
    if [ "$gb_safety" -gt 3 ]; then
        warn "Gate-bypass log: $gb_safety safety bypasses in last 7 days (+ $gb_drift drift overrides)" \
             "$gb_total total entries; safety-bypass-as-pattern signal" \
             "Review .context/working/.gate-bypass-log.yaml — investigate --skip-* / --scope-reduction-acknowledged callers"
    else
        pass "Gate-bypass log: $gb_safety safety + $gb_drift drift in last 7 days ($gb_total total)"
    fi
else
    pass "Gate-bypass log: clean (no bypasses recorded)"
fi

# Review and dispatch cost (T-3583 operator ruling, built T-3586): weekly cost by
# backend and class from .context/costs/reviews.jsonl, a WARN for any paid-class record
# with no approved proposal, a FAIL when the operator-owned registry does not validate
# (e.g. openrouter reclassified — it is pinned paid). lib/review_cost.py is the only parser.
if [ -f "$FRAMEWORK_ROOT/lib/review_cost.py" ]; then
    while IFS=$'\t' read -r _rc_lvl _rc_msg; do
        case "$_rc_lvl" in
            PASS) pass "$_rc_msg" ;;
            INFO) info "$_rc_msg" ;;
            WARN) warn "$_rc_msg" ".context/costs/reviews.jsonl + proposals.jsonl" \
                       "A paid review needs an approved proposal first: bin/fw review propose, operator approves" ;;
            FAIL) fail "$_rc_msg" "policy/review-backends.yaml" \
                       "Restore the registry: bin/fw review list-backends names the invalid entries" ;;
            "") ;;
            *) warn "Review-cost audit emitted unexpected output: ${_rc_lvl:0:120}" "lib/review_cost.py audit" \
                    "Run: python3 lib/review_cost.py audit" ;;
        esac
    done < <(PROJECT_ROOT="$PROJECT_ROOT" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" python3 "$FRAMEWORK_ROOT/lib/review_cost.py" audit 2>&1)
fi

# Subscription registry (T-5200, T-5190 S1): neutral subscription ids, never account data.
# FAIL when policy/subscriptions.yaml does not validate (account-looking value, duplicate id,
# unknown harness, assignment to an undefined id); silent when the file is absent.
if [ -f "$FRAMEWORK_ROOT/lib/subscriptions.py" ]; then
    while IFS=$'\t' read -r _sb_lvl _sb_msg; do
        case "$_sb_lvl" in
            PASS) pass "$_sb_msg" ;;
            FAIL) fail "$_sb_msg" "policy/subscriptions.yaml" \
                       "The operator fixes the registry: bin/fw quota subscription list names the ids" ;;
            "") ;;
            *) warn "Subscription audit emitted unexpected output: ${_sb_lvl:0:120}" "lib/subscriptions.py audit" \
                    "Run: python3 lib/subscriptions.py audit" ;;
        esac
    done < <(PROJECT_ROOT="$PROJECT_ROOT" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" python3 "$FRAMEWORK_ROOT/lib/subscriptions.py" audit 2>&1)
fi

# MCP egress gate (T-5394, G-140): lists every registered MCP server with the egress-capable
# tools/rules that cover it and the gate; FAIL when the PreToolUse hook is not wired.
if [ -f "$FRAMEWORK_ROOT/lib/mcp_egress.py" ]; then
    while IFS=$'\t' read -r _eg_lvl _eg_msg; do
        case "$_eg_lvl" in
            PASS) pass "$_eg_msg" ;;
            FAIL) fail "$_eg_msg" "policy/mcp-egress.yaml / .claude/settings.json" \
                       "Read the message: unwired hook -> fw upgrade (consumers) or fw hook-enable --name check-mcp-egress --matcher 'mcp__.*' --event PreToolUse; missing publish-ban rules -> fw upgrade" ;;
            WARN) warn "$_eg_msg" "lib/mcp_egress.py audit" "Run: bin/fw egress audit" ;;
            INFO|"") ;;
            *) warn "MCP egress audit emitted unexpected output: ${_eg_lvl:0:120}" "lib/mcp_egress.py audit" \
                    "Run: python3 lib/mcp_egress.py audit" ;;
        esac
    done < <(PROJECT_ROOT="$PROJECT_ROOT" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" python3 "$FRAMEWORK_ROOT/lib/mcp_egress.py" audit 2>&1)
fi

# Check for commit-msg hook (validates task references)
if [ -f "$PROJECT_ROOT/.git/hooks/commit-msg" ]; then
    pass "Commit-msg hook installed"
else
    warn "No commit-msg hook" \
         ".git/hooks/commit-msg not found" \
         "Install hooks: ./agents/git/git.sh install-hooks"
fi

# Tier 0 Checking: Consequential actions must ALWAYS have task refs
# Patterns from 011-EnforcementConfig.md
TIER0_PATTERNS="deploy-to-production|delete-|destroy-|modify-firewall|modify-secrets|database-migrate"

tier0_violations=0

# Check git history for Tier 0 patterns without task refs
if git -C "$PROJECT_ROOT" rev-parse --git-dir > /dev/null 2>&1; then
    while IFS= read -r commit_line; do
        commit_sha=$(echo "$commit_line" | cut -d' ' -f1)
        commit_msg=$(echo "$commit_line" | cut -d' ' -f2-)

        # Check if commit message contains Tier 0 patterns
        if echo "$commit_msg" | grep -qiE "$TIER0_PATTERNS"; then
            # Check if commit has task reference
            if ! echo "$commit_msg" | grep -qE "T-[0-9]+"; then
                fail "Tier 0 action without task ref: $commit_sha" \
                     "Commit '$commit_msg' contains consequential action pattern" \
                     "Tier 0 actions MUST have task refs - document in bypass-log with explanation"
                tier0_violations=$((tier0_violations + 1))
            fi
        fi
    done < <(git -C "$PROJECT_ROOT" log --oneline 2>/dev/null)
fi

# Check bypass log for any Tier 0 patterns (these should never be bypassed)
if [ -f "$CONTEXT_DIR/bypass-log.yaml" ]; then
    while IFS= read -r bypass_action; do
        if echo "$bypass_action" | grep -qiE "$TIER0_PATTERNS"; then
            action_text=$(echo "$bypass_action" | sed 's/.*action: "//' | sed 's/".*//')
            fail "Tier 0 action in bypass log" \
                 "Bypass log contains: $action_text" \
                 "Tier 0 actions should NEVER be bypassed - review and remediate"
            tier0_violations=$((tier0_violations + 1))
        fi
    done < <(grep "action:" "$CONTEXT_DIR/bypass-log.yaml" 2>/dev/null)
fi

if [ "$tier0_violations" -eq 0 ]; then
    pass "No Tier 0 violations detected"
fi

# T-3079: Tier 0 approval cards left unanswered. Only pull surfaces (/approvals,
# fw approvals pending) used to read .context/approvals/pending-*.yaml; three cards
# sat unseen for months. Same predicate as fw doctor: lib/approval_queue_age.py.
if [ -f "$FRAMEWORK_ROOT/lib/approval_queue_age.py" ]; then
    _aq_hours="$(fw_config APPROVAL_PENDING_WARN_HOURS)"
    _aq_rows=$(python3 "$FRAMEWORK_ROOT/lib/approval_queue_age.py" stale "$PROJECT_ROOT/.context/approvals" "${_aq_hours:-24}" 2>/dev/null) && _aq_rc=0 || _aq_rc=$?
    if [ "$_aq_rc" -eq 2 ]; then
        warn "Pending-approval age check could not run" \
             "lib/approval_queue_age.py exited 2" \
             "Run: python3 lib/approval_queue_age.py stale .context/approvals ${_aq_hours:-24}"
    elif [ "$_aq_rc" -eq 0 ] && [ -n "$_aq_rows" ]; then
        while IFS=$'\t' read -r _aq_file _aq_age _aq_kind _aq_preview; do
            [ -z "$_aq_file" ] && continue
            warn "Tier 0 approval request unanswered for ${_aq_age}h ($_aq_kind): $_aq_file" \
                 "Command: $_aq_preview" \
                 "Review: bin/fw approvals pending (or Watchtower /approvals); sweep: bin/fw approvals expire"
        done <<< "$_aq_rows"
    elif [ "$_aq_rc" -eq 0 ]; then
        pass "No Tier 0 approval request pending over ${_aq_hours:-24}h"
    fi
fi

# T-5259 (T-4649 slice 0): project extensions. Every modification of the framework
# in a project is the project operator's recorded decision (.framework-extensions.yaml).
# INFO lists the register; WARN: a registered path that does not exist, a
# .fwvendor-preserve.yaml entry with no decision behind it, a vendored file the
# vendor stamp shows locally modified with no decision. Silent with nothing to say.
# FAIL (T-5262): a csrf-exemption refused or missing at Watchtower startup, or
# whose proving test file does not exist.
if [ -f "$FRAMEWORK_ROOT/lib/extensions.py" ]; then
    _ext_rows=$(python3 "$FRAMEWORK_ROOT/lib/extensions.py" --project "$PROJECT_ROOT" audit 2>&1) && _ext_rc=0 || _ext_rc=$?
    if [ "$_ext_rc" -ne 0 ]; then
        warn "Project extensions check could not run" \
             "lib/extensions.py audit exited $_ext_rc: $(printf '%s' "$_ext_rows" | head -1)" \
             "Run: python3 lib/extensions.py --project . audit"
    elif [ -n "$_ext_rows" ]; then
        while IFS=$'\t' read -r _ext_lvl _ext_title _ext_ev _ext_mit; do
            case "$_ext_lvl" in
                INFO) info "$_ext_title" ;;
                WARN) warn "$_ext_title" "$_ext_ev" "$_ext_mit" ;;
                FAIL) fail "$_ext_title" "$_ext_ev" "$_ext_mit" ;;  # T-5262: csrf-exemption
            esac
        done <<< "$_ext_rows"
    fi
fi

echo ""
fi # end enforcement

# ============================================
# SECTION 5: LEARNING CAPTURE CHECKS
# ============================================
if should_run_section "learning"; then
section_mark "learning"
echo "=== LEARNING CAPTURE CHECKS ==="

# Check practices file (supports both 015-Practices.md and practices.yaml)
PRACTICES_MD="$PROJECT_ROOT/015-Practices.md"
PRACTICES_YAML="$PROJECT_ROOT/.context/project/practices.yaml"

if [ -f "$PRACTICES_MD" ]; then
    practice_count=$(grep -c "^## P-[0-9]" "$PRACTICES_MD" 2>/dev/null || true)
    if [ "$practice_count" -gt 0 ]; then
        pass "Practices documented: $practice_count practice(s) in 015-Practices.md"

        # Check if practices have origins
        practices_with_origin=$(grep -c "Origin:" "$PRACTICES_MD" 2>/dev/null || true)
        if [ "$practices_with_origin" -ge "$practice_count" ]; then
            pass_over "$practice_count" "documented practice(s)" "All practices have traceable origins"

            # Quality Check: Verify practice origins reference existing tasks
            # T-3053 (A3): the same `head -1` shape lived here, but it is the
            # opposite question and so needs the opposite fix. A commit subject
            # naming two tasks is traceable if EITHER resolves; an
            # `Origin: T-A, T-B` line asserts that BOTH are where the practice came
            # from, so every ref must resolve and each failure is its own broken
            # citation. Reading only the first was therefore a false GREEN here —
            # a stale second origin passed silently — where at the commit site it
            # was a false FAIL. No multi-ref Origin line exists in 015-Practices.md
            # today (7 Origin lines, all single-ref), so this closes a latent hole
            # rather than an observed one; the regression test supplies the case
            # the corpus does not.
            orphan_origins=0
            while IFS= read -r origin_line; do
                practice_id=$(echo "$origin_line" | grep -oE "P-[0-9]+" | head -1)
                while IFS= read -r task_ref; do
                    [ -n "$task_ref" ] || continue
                    task_file=$(find "$TASKS_DIR" -name "${task_ref}-*.md" -type f 2>/dev/null | head -1)
                    if [ -z "$task_file" ]; then
                        warn "Practice ${practice_id:-unknown} references non-existent task $task_ref" \
                             "Origin task $task_ref not found in .tasks/" \
                             "Fix origin reference in 015-Practices.md"
                        orphan_origins=$((orphan_origins + 1))
                    fi
                done < <(echo "$origin_line" | grep -oE "T-[0-9]+" | awk '!seen[$0]++')
            done < <(grep "Origin:" "$PRACTICES_MD" 2>/dev/null)

            if [ "$orphan_origins" -eq 0 ]; then
                pass_over "$practices_with_origin" "practice Origin: line(s)" \
                     "All practice origins resolve to actual tasks" \
                     "" "No Origin: line was found to resolve, so this check asserted nothing about 015-Practices.md"
            fi
        else
            warn "Some practices missing origin" \
                 "$practices_with_origin of $practice_count have Origin: field" \
                 "Add 'Origin: T-XXX' to each practice"
        fi
    else
        warn "No practices captured yet" \
             "015-Practices.md exists but no P-XXX entries" \
             "Extract learnings from completed tasks into practices"
    fi
elif [ -f "$PRACTICES_YAML" ]; then
    practice_count=$(python3 -c "
import yaml
with open('$PRACTICES_YAML') as f:
    data = yaml.safe_load(f) or {}
print(len(data.get('practices', [])))
" 2>/dev/null || true)
    if [ "$practice_count" -gt 0 ]; then
        pass "Practices documented: $practice_count practice(s) in practices.yaml"
    else
        pass "Practices file exists (practices.yaml, no entries yet)"
    fi
else
    warn "Practices file missing" \
         "No 015-Practices.md or .context/project/practices.yaml found" \
         "Run: fw init --force (or create practices file manually)"
fi

# Bugfix-learning coverage (G-016 detective control, T-1192 escalation)
LEARNINGS_FILE="$CONTEXT_DIR/project/learnings.yaml"
bugfix_total=0
bugfix_with_learning=0

if [ -d "$TASKS_DIR/completed" ]; then
    # Find completed tasks matching bugfix patterns (T-1192: broadened from anchored match)
    while IFS= read -r task_file; do
        [ -z "$task_file" ] && continue
        task_name=$({ grep "^name:" "$task_file" 2>/dev/null || true; } | head -1 | sed 's/^name:[[:space:]]*"*//;s/"*$//')
        # Match: Fix/Bugfix/Hotfix anywhere, or RCA, or G-0XX gap reference
        echo "$task_name" | grep -qiE '\bfix\b|\bbugfix\b|\bhotfix\b|\bRCA\b|\bG-[0-9]' || continue
        task_id=$({ grep "^id:" "$task_file" 2>/dev/null || true; } | head -1 | sed 's/^id:[[:space:]]*//')
        [ -z "$task_id" ] && continue
        bugfix_total=$((bugfix_total + 1))
        # Check if any learning references this task
        if [ -f "$LEARNINGS_FILE" ] && grep -q "$task_id" "$LEARNINGS_FILE" 2>/dev/null; then
            bugfix_with_learning=$((bugfix_with_learning + 1))
        fi
    done < <(find "$TASKS_DIR/completed" -name "T-*.md" -type f 2>/dev/null)
fi

if [ "$bugfix_total" -gt 0 ]; then
    coverage=$((bugfix_with_learning * 100 / bugfix_total))
    if [ "$coverage" -ge 35 ]; then
        pass "Bugfix-learning coverage: ${coverage}% ($bugfix_with_learning/$bugfix_total bugfixes have learnings)"
    elif [ "$coverage" -ge 10 ]; then
        warn "Bugfix-learning coverage: ${coverage}% ($bugfix_with_learning/$bugfix_total)" \
             "Only ${coverage}% of bugfixes have associated learnings (target: 35%)" \
             "Use: fw fix-learned T-XXX 'what was learned from this fix'"
    else
        # T-1192: Escalate to FAIL below 10% (G-016 structural enforcement)
        fail "Bugfix-learning coverage: ${coverage}% ($bugfix_with_learning/$bugfix_total)" \
             "Critical: below 10% threshold (target: 35%). Bugfix knowledge is being lost." \
             "After each fix: fw fix-learned T-XXX 'root cause and prevention'"
    fi
else
    pass "Bugfix-learning coverage: no completed bugfix tasks found"
fi

echo ""
fi # end learning

# ============================================
# SECTION 6: EPISODIC MEMORY CHECKS
# ============================================
if should_run_section "episodic"; then
section_mark "episodic"
echo "=== EPISODIC MEMORY CHECKS ==="

episodic_dir="$CONTEXT_DIR/episodic"

# Check 1: Every completed task should have an episodic summary (T-955: uses single-pass scan)
missing_episodic=0
if [ -n "$COMPLETED_SCAN" ]; then
    while IFS= read -r task_id; do
        [ -z "$task_id" ] && continue
        warn "Completed task $task_id has no episodic summary" \
             "$episodic_dir/${task_id}.yaml not found" \
             "Run: ./agents/context/context.sh generate-episodic $task_id"
        missing_episodic=$((missing_episodic + 1))
    done < <(echo "$COMPLETED_SCAN" | python3 -c "import sys,json; [print(x) for x in json.load(sys.stdin).get('missing_episodic',[])]" 2>/dev/null)
fi

if [ "$missing_episodic" -eq 0 ]; then
    _ep_pop=$(echo "$COMPLETED_SCAN" | python3 -c "import sys,json; print(json.load(sys.stdin).get('stats',{}).get('total',0))" 2>/dev/null || echo "")
    pass_over "$_ep_pop" "completed task(s)" "All completed tasks have episodic summaries" \
         "" "completed-task-scan reported no completed tasks — the coverage claim covers nothing"
    unset _ep_pop
fi

# Check 2: Episodic quality (non-empty required fields, enrichment status)
low_quality_episodic=0
pending_enrichment=0

if [ -d "$episodic_dir" ]; then
    shopt -s nullglob
    for episodic_file in "$episodic_dir"/*.yaml; do
        [ -f "$episodic_file" ] || continue
        filename=$(basename "$episodic_file")
        # Skip template
        [ "$filename" = "TEMPLATE.yaml" ] && continue

        task_id=$(basename "$episodic_file" .yaml)

        # Check enrichment status
        enrichment_status=$(grep "^enrichment_status:" "$episodic_file" 2>/dev/null | sed 's/enrichment_status: //' | tr -d ' ')
        if [ "$enrichment_status" = "pending" ]; then
            pending_enrichment=$((pending_enrichment + 1))
        fi

        # Check summary is not empty/TODO placeholder
        # Only flag if the first content line starts with [TODO (actual unfilled placeholder)
        summary_first_line=$(sed -n '/^summary:/,/^[a-z_]*:/p' "$episodic_file" 2>/dev/null | grep -v "^summary:" | grep -v "^\s*#" | grep -v "^\s*$" | head -1 | sed 's/^[[:space:]]*//')
        if [ -z "$summary_first_line" ] || echo "$summary_first_line" | grep -q "^\[TODO"; then
            low_quality_episodic=$((low_quality_episodic + 1))
        fi
    done
    shopt -u nullglob
fi

if [ "$pending_enrichment" -gt 0 ]; then
    warn "$pending_enrichment episodic summaries pending enrichment" \
         "Files with enrichment_status: pending" \
         "Enrich episodics with actual content, then set enrichment_status: complete"
fi

if [ "$low_quality_episodic" -gt 0 ] && [ "$pending_enrichment" -eq 0 ]; then
    warn "$low_quality_episodic episodics have empty or TODO summaries" \
         "Summary field is empty or contains [TODO]" \
         "Fill in summary field with actual task description"
fi

if [ "$pending_enrichment" -eq 0 ] && [ "$low_quality_episodic" -eq 0 ]; then
    episodic_count=$(find "$episodic_dir" -name "T-*.yaml" -type f 2>/dev/null | wc -l)
    pass_over "$episodic_count" "episodic summary file(s)" "All episodic summaries have quality content" \
         "" "$episodic_dir holds no T-*.yaml — the quality claim covers nothing"
fi

# Check 3: Orphaned episodic files (no matching task)
orphaned_episodic=0
if [ -d "$episodic_dir" ]; then
    shopt -s nullglob
    for episodic_file in "$episodic_dir"/T-*.yaml; do
        [ -f "$episodic_file" ] || continue
        task_id=$(basename "$episodic_file" .yaml)
        task_file=$(find "$TASKS_DIR" -name "${task_id}-*.md" -type f 2>/dev/null | head -1)
        if [ -z "$task_file" ]; then
            warn "Orphaned episodic: $task_id has no matching task file" \
                 "$episodic_file has no corresponding task" \
                 "Remove orphaned episodic or create matching task"
            orphaned_episodic=$((orphaned_episodic + 1))
        fi
    done
    shopt -u nullglob
fi

if [ -d "$episodic_dir" ] && [ "$orphaned_episodic" -eq 0 ]; then
    pass_over "$(find "$episodic_dir" -maxdepth 1 -name "T-*.yaml" -type f 2>/dev/null | wc -l)" \
         "episodic file(s)" "No orphaned episodic files" \
         "" "$episodic_dir exists but holds no T-*.yaml — nothing could be orphaned because nothing is there"
fi

echo ""
fi # end episodic

# ============================================
# SECTION 7: OBSERVATION INBOX CHECKS
# ============================================
if should_run_section "observations"; then
section_mark "observations"
echo "=== OBSERVATION INBOX CHECKS ==="

INBOX_FILE="$CONTEXT_DIR/inbox.yaml"

if [ -f "$INBOX_FILE" ]; then
    # T-2932: parse, do not grep — see handover.sh for the full note. The urgent
    # count below was converted to a YAML parse by T-2514; this line beside it was
    # left on the grep, which is the half-swept shape L-533 describes. It counted
    # the string anywhere in the file, so an observation quoting `status: pending`
    # inflated the total (OBS-233 did exactly that within an hour of being filed).
    pending_obs=$(python3 -c "
import yaml
try:
    d = yaml.safe_load(open('$INBOX_FILE')) or {}
    obs = d.get('observations', []) if isinstance(d, dict) else []
except Exception:
    obs = []
print(sum(1 for o in obs if isinstance(o, dict) and o.get('status') == 'pending'))
" 2>/dev/null) || pending_obs=0
    urgent_obs=0
    stale_obs=0

    if [ "$pending_obs" -gt 0 ]; then
        # Check for urgent pending observations
        # Count blocks that have both status: pending and urgent: true
        # T-2514: parse YAML properly. The prior regex block-split
        # `re.split(r'\n  - ', content)` did NOT match the real inbox format
        # (observations are `- id:` at column 0, not `  - `), producing one
        # mega-block whose first `captured:` (oldest obs) got mis-associated
        # with a `status: pending` bleeding in from a recent obs → phantom
        # "stale"/"urgent" counts. YAML parse is per-observation and exact.
        urgent_obs=$(python3 -c "
import yaml
try:
    d = yaml.safe_load(open('$INBOX_FILE')) or {}
    obs = d.get('observations', []) if isinstance(d, dict) else []
except Exception:
    obs = []
print(sum(1 for o in obs if isinstance(o, dict) and o.get('status') == 'pending' and o.get('urgent') is True))
" 2>/dev/null || true)

        # Check for stale observations (>7 days old)
        stale_obs=$(python3 -c "
import yaml
from datetime import datetime, timedelta, timezone
try:
    d = yaml.safe_load(open('$INBOX_FILE')) or {}
    obs = d.get('observations', []) if isinstance(d, dict) else []
except Exception:
    obs = []
cutoff = datetime.now(timezone.utc) - timedelta(days=7)
stale = 0
for o in obs:
    if not isinstance(o, dict) or o.get('status') != 'pending':
        continue
    c = o.get('captured')
    if c is None:
        continue
    try:
        ts = c if isinstance(c, datetime) else datetime.fromisoformat(str(c).replace('Z', '+00:00'))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        if ts < cutoff:
            stale += 1
    except Exception:
        pass
print(stale)
" 2>/dev/null || true)

        if [ "$urgent_obs" -gt 0 ]; then
            warn "$urgent_obs urgent observation(s) still pending" \
                 "Urgent items in .context/inbox.yaml need attention" \
                 "Run: fw note triage"
        fi

        if [ "$stale_obs" -gt 0 ]; then
            warn "$stale_obs observation(s) pending for >7 days" \
                 "Stale observations in .context/inbox.yaml" \
                 "Run: fw note triage — promote or dismiss stale items"
        fi

        if [ "$urgent_obs" -eq 0 ] && [ "$stale_obs" -eq 0 ]; then
            pass "Observation inbox: $pending_obs pending (none stale or urgent)"
        fi
    else
        pass "Observation inbox clean (0 pending)"
    fi
else
    pass "No observation inbox (not yet initialized)"
fi

echo ""
fi # end observations

# ============================================
# SECTION 8: CONCERNS REGISTER CHECKS (T-397: was gaps register)
# ============================================
if should_run_section "gaps"; then
section_mark "gaps"
echo "=== CONCERNS REGISTER CHECKS ==="

# T-397: Unified concerns register (was gaps.yaml)
GAPS_FILE="$CONTEXT_DIR/project/concerns.yaml"
[ -f "$GAPS_FILE" ] || GAPS_FILE="$CONTEXT_DIR/project/gaps.yaml"

# T-422: Warn if stale pre-migration files exist
if [ -f "$CONTEXT_DIR/project/gaps.yaml" ] && [ -f "$CONTEXT_DIR/project/concerns.yaml" ]; then
    warn "Stale gaps.yaml exists alongside concerns.yaml — remove gaps.yaml (T-397 migration)"
fi
if [ -f "$CONTEXT_DIR/project/risks.yaml" ]; then
    warn "Stale risks.yaml exists — risks are in concerns.yaml (T-397 migration)"
fi

if [ -f "$GAPS_FILE" ]; then
    # T-5783: an unreadable register is reported, not read as no watching gaps
    watching_count=$(grep -c 'status: watching' "$GAPS_FILE" 2>/dev/null); _t5783_rc=$?
    if [ "$_t5783_rc" -gt 1 ]; then
        warn "Concerns register unreadable: $GAPS_FILE" "grep exit $_t5783_rc" "Check the file's permissions"
        watching_count=0
    fi
    triggered_gaps=0

    if [ "$watching_count" -gt 0 ]; then
        # Run auto-checkable triggers
        triggered_gaps=$(python3 << PYEOF
import yaml, subprocess, os

project_root = os.environ.get('PROJECT_ROOT', '$PROJECT_ROOT')

with open('$GAPS_FILE') as f:
    data = yaml.safe_load(f)

triggered = 0
# T-397: concerns.yaml uses 'concerns' key, fallback to 'gaps'
items = data.get('concerns', data.get('gaps', []))
for gap in items:
    if gap.get('status') != 'watching':
        continue
    tc = gap.get('trigger_check', {})
    if tc.get('type') != 'auto':
        continue
    # T-5053: concerns may carry name/summary instead of title; a KeyError in
    # the try below would drop a triggered concern silently.
    label = gap.get('title') or gap.get('name') or gap.get('summary') or '(untitled)'

    check_cmd = tc.get('check', '')
    threshold = tc.get('threshold', '')
    if not check_cmd:
        continue

    # Substitute variables
    check_cmd = check_cmd.replace('$' + 'PROJECT_ROOT', project_root)

    try:
        result = subprocess.run(check_cmd, shell=True, capture_output=True, text=True, timeout=5)
        value = int(result.stdout.strip())

        # Parse threshold
        if threshold.startswith('>= '):
            target = int(threshold.split('>= ')[1].split()[0])
            if value >= target:
                print(f"  TRIGGERED: {gap.get('id', '?')} — {label}")
                print(f"    Value: {value}, Threshold: {threshold}")
                print(f"    Action: Review gap and decide — build or simplify")
                triggered += 1
        elif threshold.startswith('> '):
            target = int(threshold.split('> ')[1].split()[0])
            if value > target:
                print(f"  TRIGGERED: {gap.get('id', '?')} — {label}")
                print(f"    Value: {value}, Threshold: {threshold}")
                print(f"    Action: Review gap and decide — build or simplify")
                triggered += 1
    except:
        pass

print(triggered)
PYEOF
)
        # Extract just the count (last line)
        trigger_count=$(echo "$triggered_gaps" | tail -1)
        trigger_output=$(echo "$triggered_gaps" | head -n -1)

        if [ -n "$trigger_output" ]; then
            echo "$trigger_output"
            warn "Gap trigger(s) fired — review gaps register" \
                 "Auto-check found trigger conditions met" \
                 "Review .context/project/concerns.yaml and decide: build or simplify"
        fi

        if [ "${trigger_count:-0}" -eq 0 ]; then
            pass "Gaps register: $watching_count watching, no triggers fired"
        fi
    else
        pass "Gaps register: no gaps being watched"
    fi

    # T-5313: risk entries (type: risk) — validate the scoring fields and the
    # mitigation rule (any score >= 6 on an assessed open risk needs a
    # mitigation_task in the standing arc 'risk'). lib/risk_register.py.
    _rr_py="$FRAMEWORK_ROOT/lib/risk_register.py"
    if [ -f "$_rr_py" ]; then
        _rr_rc=0
        _rr_out=$(python3 "$_rr_py" --path "$GAPS_FILE" --root "$PROJECT_ROOT" 2>&1) || _rr_rc=$?
        _rr_errs=$(grep '^ERROR ' <<<"$_rr_out" || true)
        _rr_warns=$(grep '^WARN  ' <<<"$_rr_out" || true)
        _rr_sum=$(tail -1 <<<"$_rr_out")
        if [ "$_rr_rc" -ne 0 ]; then
            [ -n "$_rr_errs" ] && echo "$_rr_errs" | sed 's/^/    /'
            fail "Risk register invalid: $_rr_sum" \
                 "Risk entries in concerns.yaml carry out-of-range scores, unknown actors or wrong arithmetic" \
                 "Fix the entries listed above (python3 lib/risk_register.py; template .tasks/templates/risk-matrix.md)"
        elif [ -n "$_rr_warns" ]; then
            echo "$_rr_warns" | sed 's/^/    /'
            # T-5314: one block, three kinds of WARN line from risk_register.py —
            # score >= 6 with no mitigation_task; mitigation_task not found;
            # mitigation_task not in the standing arc 'risk'.
            warn "Risk register: mitigation rule not met (see lines above)" \
                 "Each risk at score >= 6 needs a mitigation_task, and that task must exist in the standing arc 'risk'" \
                 "No mitigation_task: file one with arc_id: risk and set mitigation_task: on the risk. Not found: correct the id or file the task. Not in the arc: set arc_id: risk on that task"
        else
            pass "Risk register: $_rr_sum"
        fi
    fi
else
    echo -e "  ${CYAN}SKIP${NC}  No concerns register (.context/project/concerns.yaml)"
fi

echo ""
fi # end gaps

# ============================================
# SECTION 8b: HANDOVER OPEN QUESTIONS (G-002)
# ============================================
if should_run_section "handover"; then
section_mark "handover"
echo "=== HANDOVER OPEN QUESTIONS CHECK ==="

HANDOVER_FILE="$CONTEXT_DIR/handovers/LATEST.md"

if [ -f "$HANDOVER_FILE" ]; then
    # Extract open questions section (between ## Open Questions and next ##)
    open_questions=$(sed -n '/^## Open Questions/,/^## /p' "$HANDOVER_FILE" | grep -v "^## " | grep -v "^\[TODO" | grep -v "^$" | grep -v "^1\. \[Question")

    if [ -n "$open_questions" ]; then
        # Count real items (numbered lines or bullet points with content)
        oq_count=$(echo "$open_questions" | grep -cE "^[0-9]+\.|^- " 2>/dev/null) || oq_count=0

        if [ "$oq_count" -gt 0 ]; then
            # Check how many are tracked in gaps.yaml or tasks
            untracked=0
            while IFS= read -r line; do
                # Extract the question text (strip numbering/bullets)
                question=$(echo "$line" | sed 's/^[0-9]*\.\s*//; s/^- //')
                [ -z "$question" ] && continue

                # Check if any keyword from the question appears in gaps or active tasks
                tracked=false
                for keyword in $(echo "$question" | tr ' ' '\n' | grep -E '^[A-Z]' | head -3); do
                    if grep -qi "$keyword" "$CONTEXT_DIR/project/gaps.yaml" 2>/dev/null; then
                        tracked=true
                        break
                    fi
                    if grep -rqi "$keyword" "$TASKS_DIR/active/" 2>/dev/null; then
                        tracked=true
                        break
                    fi
                done

                if [ "$tracked" = false ]; then
                    untracked=$((untracked + 1))
                fi
            done <<< "$(echo "$open_questions" | grep -E "^[0-9]+\.|^- ")"

            if [ "$untracked" -gt 0 ]; then
                warn "Handover has $untracked open question(s) with no matching gap or task" \
                     "$untracked of $oq_count open questions in LATEST.md appear untracked" \
                     "Register via 'fw gaps add' or 'fw task create' — see LATEST.md Open Questions section"
            else
                pass "Handover open questions: $oq_count tracked in gaps/tasks"
            fi
        else
            pass "Handover open questions: none (section empty or template placeholder)"
        fi
    else
        pass "Handover open questions: none"
    fi
else
    echo -e "  ${CYAN}SKIP${NC}  No handover file found"
fi

echo ""
fi # end handover

# ============================================
# SECTION 9: GRADUATION PIPELINE CHECK
# ============================================
if should_run_section "graduation"; then
section_mark "graduation"
echo "=== GRADUATION PIPELINE CHECKS ==="

LEARNINGS_FILE="$CONTEXT_DIR/project/learnings.yaml"
if [ -f "$LEARNINGS_FILE" ]; then
    # T-2677: shape-agnostic count. The old '^  - id: L-' (2-space only) grep
    # returned 0 against the real file (column-0 list items dominant), so the
    # >=20 branch — the ONLY programmatic caller of `fw promote suggest` —
    # never fired in the counter's entire life. Same file-shape-blindness
    # family as T-2676 (harvest) and T-2672 (resolve.sh).
    # T-5783: an unreadable store is reported, not read as zero learnings
    learning_count=$(grep -cE '^[[:space:]]*(- )?id: P?L-' "$LEARNINGS_FILE" 2>/dev/null); _t5783_rc=$?
    if [ "$_t5783_rc" -gt 1 ]; then
        warn "Learnings store unreadable: $LEARNINGS_FILE" "grep exit $_t5783_rc" "Check the file's permissions"
        learning_count=0
    fi

    if [ "$learning_count" -ge 20 ]; then
        # Check for promotion candidates using fw promote
        promote_output=$(PROJECT_ROOT="$PROJECT_ROOT" _audit_bounded "$FRAMEWORK_ROOT/bin/fw" promote suggest 2>/dev/null) || true
        # shellcheck disable=SC2034 # ready_count/almost_count used for debug logging
        ready_count=$(echo "$promote_output" | grep -c "ready for promotion" 2>/dev/null) || ready_count=0
        # shellcheck disable=SC2034
        almost_count=$(echo "$promote_output" | grep -c "^  " 2>/dev/null) || almost_count=0

        if echo "$promote_output" | grep -q "No learnings currently meet"; then
            pass "Graduation pipeline: $learning_count learnings, no promotions ready yet"
        else
            warn "Learnings ready for promotion — review graduation candidates" \
                 "$learning_count learnings, promotion candidates available" \
                 "Run: fw promote suggest"
        fi
    else
        pass "Graduation pipeline: $learning_count learnings (threshold: 20)"
    fi
else
    echo -e "  ${CYAN}SKIP${NC}  No learnings file"
fi

echo ""
fi # end graduation

# ============================================
# SECTION 10: INCEPTION RESEARCH ARTIFACT CHECK (T-178/T-185)
# ============================================
if should_run_section "research"; then
section_mark "research"
echo "=== INCEPTION RESEARCH CHECKS ==="

# Check completed inception tasks for research artifacts (T-955: uses single-pass scan)
missing_research=0
if [ -n "$COMPLETED_SCAN" ]; then
    while IFS= read -r task_id; do
        [ -z "$task_id" ] && continue
        warn "Inception task $task_id has no research artifact in docs/reports/" \
             "Completed inception with no persisted research output" \
             "Save research findings: docs/reports/${task_id}-*.md"
        missing_research=$((missing_research + 1))
    done < <(echo "$COMPLETED_SCAN" | python3 -c "import sys,json; [print(x) for x in json.load(sys.stdin).get('missing_research',[])]" 2>/dev/null)
fi

# T-3569: the scanner degrades to location-only when lib/research_preserved.py
# is missing; say so rather than let the degraded answer pass as the full one.
_c001_note=$(echo "$COMPLETED_SCAN" | python3 -c "import sys,json; print(json.load(sys.stdin).get('research_predicate_note',''))" 2>/dev/null || echo "")
if [ -n "$_c001_note" ]; then
    warn "C-001: $_c001_note" "In-task research records are not being counted" \
         "Restore lib/research_preserved.py (fw vendor self / fw upgrade)"
fi

if [ "$missing_research" -eq 0 ]; then
    inception_count=$(echo "$COMPLETED_SCAN" | python3 -c "import sys,json; print(json.load(sys.stdin).get('stats',{}).get('inception_count',0))" 2>/dev/null || echo "")
    # T-3105: "No completed inception tasks to check" used to be a PASS. It is
    # the empty-set case stated out loud and then scored as a success — the
    # exact shape this rule exists to remove.
    pass_over "$inception_count" "completed inception(s)" \
         "All completed inceptions have research artifacts" \
         "" "completed-task-scan reported no completed inceptions — C-001 coverage asserted nothing this run"
fi

echo ""
fi # end research

# ============================================
# SECTION 11: RESEARCH PERSISTENCE OE TESTS (C-001/C-002/C-003, T-194)
# ============================================
if should_run_section "oe-research"; then
section_mark "oe-research"
echo "=== RESEARCH PERSISTENCE OE CHECKS ==="

# C-001 OE: Inceptions being WORKED (started-work) or being DECIDED (carrying a
# substantive ## Recommendation) should have a docs/reports/ artifact.
# T-955: uses the single-pass scan. T-3073: set widened from started-work-only to
# include recommendation-bearing inceptions at any status — an inception asking the
# operator for a go/no-go has finished researching, whatever its status field says.
# The two populations are counted and reported separately so widening the set does
# not silently inflate a number the operator has learned to read one way.
c001_missing=0
c001_unreferenced=0
if [ -n "$ACTIVE_SCAN" ]; then
    while IFS='|' read -r task_id issue_type issue_reason artifact_name; do
        [ -z "$task_id" ] && continue
        if [ "$issue_reason" = "recommendation" ]; then
            _c001_population="awaiting decision — carries a substantive ## Recommendation, so research is finished"
        else
            _c001_population="in progress — status started-work"
        fi
        if [ "$issue_type" = "missing" ]; then
            warn "C-001: Inception $task_id ($issue_reason) has no research artifact in docs/reports/" \
                 "Inception $_c001_population, with no persisted research" \
                 "Create docs/reports/${task_id}-*.md — the thinking trail IS the artifact"
            c001_missing=$((c001_missing + 1))
        elif [ "$issue_type" = "unreferenced" ]; then
            warn "C-001: Inception $task_id ($issue_reason) has artifact but task doesn't reference it" \
                 "$artifact_name exists but not linked in task Updates" \
                 "Add artifact reference to ## Updates section of $task_id"
            c001_unreferenced=$((c001_unreferenced + 1))
        fi
    done < <(echo "$ACTIVE_SCAN" | python3 -c "
import sys, json
data = json.load(sys.stdin)
for item in data['research']['issues']:
    print(f\"{item['id']}|{item['type']}|{item.get('reason','started-work')}|{item.get('artifact','')}\")
" 2>/dev/null)
fi

# Population breakdown — printed whether or not anything is missing, so the
# operator can always see WHICH set produced the number (T-3073 A4).
_c001_counts=$(echo "$ACTIVE_SCAN" | python3 -c "
import sys, json
r = json.load(sys.stdin).get('research', {})
print('%d|%d|%d|%d' % (
    r.get('inception_active', 0), r.get('c001_missing_started', 0),
    r.get('inception_recommendation', 0), r.get('c001_missing_recommendation', 0)))
" 2>/dev/null || echo "0|0|0|0")
IFS='|' read -r _c001_n_started _c001_miss_started _c001_n_rec _c001_miss_rec <<< "$_c001_counts"

# T-3143: the PASS needs no C-001 issue of either kind — an unreferenced artefact
# WARNs above, and a PASS beside it contradicts that WARN.
if [ "$c001_missing" -eq 0 ] && [ "$c001_unreferenced" -eq 0 ]; then
    if [ $((_c001_n_started + _c001_n_rec)) -gt 0 ]; then
        pass "C-001: All inceptions have research artifacts — $_c001_n_started started-work, $_c001_n_rec awaiting decision"
    else
        pass "C-001: No active inception tasks to check"
    fi
else
    info "C-001 population breakdown: $_c001_miss_started/$_c001_n_started started-work missing an artefact, $_c001_miss_rec/$_c001_n_rec awaiting-decision missing an artefact"
fi

# C-002 OE: Check commit-msg hook has research artifact check installed
if grep -q "inception-research-warnings" "$PROJECT_ROOT/.git/hooks/commit-msg" 2>/dev/null; then
    pass "C-002: commit-msg hook has research artifact check"
else
    warn "C-002: commit-msg hook missing research artifact check" \
         "Hook at .git/hooks/commit-msg doesn't contain C-002 gate" \
         "Reinstall hooks: fw git install-hooks (or manually add C-002)"
fi

# C-002 OE: Check warning log for recent inception commits without research
WARN_LOG="$CONTEXT_DIR/working/.inception-research-warnings"
if [ -f "$WARN_LOG" ]; then
    recent_warns=$(grep -c "$(date +%Y-%m-%d)" "$WARN_LOG" 2>/dev/null || true)
    recent_warns=$(echo "$recent_warns" | tr -d '[:space:]')
    if [ "$recent_warns" -gt 0 ]; then
        warn "C-002: $recent_warns inception commit(s) today without docs/reports/ artifact" \
             "Warnings logged in .inception-research-warnings" \
             "Review commits and ensure research is persisted"
    else
        pass "C-002: No research warnings today"
    fi
else
    pass "C-002: No research warnings logged (clean or first run)"
fi

# C-003 OE: Check checkpoint hook is wired and firing
CHECKPOINT_LOG="$CONTEXT_DIR/working/.inception-checkpoint-log"
if grep -q "inception-research-counter\|INCEPTION_RESEARCH_INTERVAL\|C-003" "$FRAMEWORK_ROOT/agents/context/checkpoint.sh" 2>/dev/null; then
    pass "C-003: Research checkpoint logic present in checkpoint.sh"
else
    warn "C-003: Research checkpoint logic missing from checkpoint.sh" \
         "checkpoint.sh doesn't contain C-003 inception research check" \
         "Add C-003 research checkpoint to checkpoint.sh post-tool handler"
fi

if [ -f "$CHECKPOINT_LOG" ]; then
    today_prompts=$(grep -c "$(date +%Y-%m-%d)" "$CHECKPOINT_LOG" 2>/dev/null || true)
    today_prompts=$(echo "$today_prompts" | tr -d '[:space:]')
    echo "       C-003 checkpoint prompts today: $today_prompts"
fi

# C-006 OE (T-1716): Active inceptions with template-only Recommendation
# Detective for the T-679 rule decay pattern (T-1715 meta-RCA). Catches
# drift between filing-time gate sweeps. See lib/inception_recommendation.sh
# for the extracted check function (testable in isolation).
source "$FRAMEWORK_ROOT/lib/inception_recommendation.sh" 2>/dev/null || true
c006_missing=0
while IFS= read -r task_id; do
    [ -z "$task_id" ] && continue
    warn "C-006: Inception $task_id has template-only Recommendation block" \
         "T-679 rule decay (T-1715 family); agent filed without recommendation" \
         "Retrofit: write **Recommendation:** EXPLORING (still exploring, T-5226) or GO|NO-GO|DEFER + rationale + evidence; OR re-file via 'fw inception start --rationale ...' (T-1716 gate)"
    c006_missing=$((c006_missing + 1))
done < <(find_inceptions_without_recommendation "$PROJECT_ROOT/.tasks/active" 2>/dev/null)

if [ "$c006_missing" -eq 0 ]; then
    _c006_pop=$(grep -rl '^workflow_type:[[:space:]]*inception' "$PROJECT_ROOT/.tasks/active" 2>/dev/null | wc -l)
    pass_over "$_c006_pop" "active inception(s)" \
         "C-006: All active inceptions have a real Recommendation block" \
         "" "No active task declares workflow_type: inception — the Recommendation rail covered nothing this run"
    unset _c006_pop
fi

# C-006b (T-5226): an inception still at EXPLORING after every IW question is
# disposed is ready for a recommendation — the agent owes GO, NO-GO or DEFER.
# Same predicate as the review handoff and decide (inception_handoff_blockers).
source "$FRAMEWORK_ROOT/lib/inception-readiness.sh" 2>/dev/null || true
c006b_ready=0
c006b_exploring=0
if command -v inception_handoff_blockers >/dev/null 2>&1; then
    while IFS= read -r _c6b_f; do
        [ -n "$_c6b_f" ] || continue
        _c6b_kind=$(inception_handoff_blockers "$_c6b_f" | awk -F'\t' '$1 == "exploring" || $1 == "ready-for-recommendation" {print $1; exit}')
        _c6b_id=$(basename "$_c6b_f" | grep -oE '^T-[0-9]+')
        if [ "$_c6b_kind" = "ready-for-recommendation" ]; then
            warn "C-006b: Inception $_c6b_id is ready for a recommendation" \
                 "Every IW question is disposed but ## Recommendation still reads EXPLORING (T-5226)" \
                 "Replace EXPLORING with GO, NO-GO or DEFER plus a rationale in $_c6b_f"
            c006b_ready=$((c006b_ready + 1))
        elif [ "$_c6b_kind" = "exploring" ]; then
            c006b_exploring=$((c006b_exploring + 1))
        fi
    done < <(grep -lE '^workflow_type:[[:space:]]*inception' "$PROJECT_ROOT/.tasks/active"/T-*.md 2>/dev/null \
             | xargs -r grep -lE '\*\*Recommendation:\*\*[[:space:]]*\**EXPLORING' 2>/dev/null)
    if [ "$c006b_ready" -eq 0 ]; then
        pass "C-006b: No EXPLORING inception is waiting on a recommendation ($c006b_exploring still exploring)"
    fi
fi
unset _c6b_f _c6b_kind _c6b_id

# C-006c (T-5227): the daily inception routing. An inception whose revisit date has
# passed on a step someone owns is listed under that owner: agent (handover next
# actions), peer (a reminder the agent sends), operator (fw operator pending and the
# approvals page). One reader: lib/inception_lifecycle.py overdue_by_owner.
_c6c_out=$(PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/inception_lifecycle.py" \
    --overdue 2>/dev/null) || _c6c_out="__error__"
if [ "$_c6c_out" = "__error__" ]; then
    warn "C-006c: inception lifecycle check could not run" \
         "lib/inception_lifecycle.py --overdue failed" \
         "Run: bin/fw inception lifecycle --overdue"
elif [ -n "$_c6c_out" ]; then
    for _c6c_owner in agent peer operator; do
        _c6c_n=$(PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/inception_lifecycle.py" \
            --overdue --json --owner "$_c6c_owner" 2>/dev/null \
            | python3 -c 'import json,sys; d=json.load(sys.stdin); print(sum(len(v) for v in d.values()))' 2>/dev/null || echo 0)
        [ "${_c6c_n:-0}" -gt 0 ] || continue
        case "$_c6c_owner" in
            agent)    _c6c_route="handover next actions" ;;
            peer)     _c6c_route="the agent reminds the peer (fw sidecar send)" ;;
            operator) _c6c_route="fw operator pending and the approvals page" ;;
        esac
        warn "C-006c: $_c6c_n overdue inception(s) waiting on the $_c6c_owner" \
             "Revisit date passed (T-5227); routed to: $_c6c_route" \
             "List them: bin/fw inception lifecycle --overdue --owner $_c6c_owner"
    done
else
    pass "C-006c: No inception is past its revisit date"
fi
unset _c6c_out _c6c_owner _c6c_n _c6c_route

echo ""
fi # end oe-research

# ============================================
# OE-FAST: Controls checked every 30 minutes (T-195)
# CTL-001, CTL-003, CTL-004, CTL-018
# ============================================
if should_run_section "oe-fast"; then
section_mark "oe-fast"
echo "=== OE-FAST: 30-MINUTE CONTROL CHECKS ==="

# CTL-001 OE: Task-First Gate — focus file exists when source commits happen
FOCUS_FILE="$CONTEXT_DIR/working/focus.yaml"
if [ -f "$FOCUS_FILE" ]; then
    focus_task=$({ grep "^current_task:" "$FOCUS_FILE" 2>/dev/null || true; } | head -1 | sed 's/current_task: *//' | tr -d ' "')
    if [ -n "$focus_task" ] && [ "$focus_task" != "null" ] && [ "$focus_task" != "~" ]; then
        pass "CTL-001: Focus file has active task ($focus_task)"
    else
        # Only warn if there's evidence of recent activity
        recent_commits=$(git -C "$PROJECT_ROOT" log --oneline --since="30 minutes ago" 2>/dev/null | wc -l | tr -d ' ')
        if [ "$recent_commits" -gt 0 ]; then
            warn "CTL-001: Focus file empty but $recent_commits commit(s) in last 30min" \
                 "Task-first gate may not be firing" \
                 "Check .claude/settings.json hook configuration for check-active-task"
        else
            pass "CTL-001: Focus file empty (no recent activity — expected)"
        fi
    fi
else
    warn "CTL-001: Focus file missing ($FOCUS_FILE)" \
         "Task-first gate may not be creating focus state" \
         "Run: fw context focus T-XXX"
fi

# CTL-003 OE: Budget Gate — status file is fresh during active session
BUDGET_FILE="$CONTEXT_DIR/working/.budget-status"
if [ -f "$BUDGET_FILE" ]; then
    budget_age=$(find "$BUDGET_FILE" -mmin -5 2>/dev/null)
    if [ -n "$budget_age" ]; then
        pass "CTL-003: Budget status file fresh (< 5min old)"
    else
        # Not necessarily an error — no active session means stale file is fine
        budget_mtime=$(stat -c %Y "$BUDGET_FILE" 2>/dev/null || echo 0)
        now=$(date +%s)
        age_min=$(( (now - budget_mtime) / 60 ))
        if [ "$age_min" -gt 120 ]; then
            pass "CTL-003: Budget status file stale (${age_min}min — no active session)"
        else
            warn "CTL-003: Budget status file stale (${age_min}min old)" \
                 "Budget gate may not be running during active session" \
                 "Check PreToolUse hook wiring for budget-gate.sh"
        fi
    fi
else
    pass "CTL-003: Budget status file absent (no active session)"
fi

# CTL-004 OE: Context Checkpoint — tool counter behavior
TOOL_COUNTER="$CONTEXT_DIR/working/.tool-counter"
if [ -f "$TOOL_COUNTER" ]; then
    counter_val=$(tr -d '[:space:]' < "$TOOL_COUNTER" 2>/dev/null)
    counter_val=${counter_val:-0}
    # After a commit, post-commit hook resets to 0. High values without recent commit = checkpoint working
    last_commit_age=$(git -C "$PROJECT_ROOT" log -1 --format="%cr" 2>/dev/null || echo "unknown")
    pass "CTL-004: Tool counter at $counter_val (last commit: $last_commit_age)"
else
    pass "CTL-004: Tool counter absent (session not active or first run)"
fi

# CTL-018 OE: Token Budget Monitor — status file valid JSON
if [ -f "$BUDGET_FILE" ]; then
    if python3 -c "import json; d=json.load(open('$BUDGET_FILE')); assert 'level' in d" 2>/dev/null; then
        budget_level=$(python3 -c "import json; print(json.load(open('$BUDGET_FILE'))['level'])" 2>/dev/null)
        pass "CTL-018: Budget status valid JSON (level: $budget_level)"
    else
        fail "CTL-018: Budget status file is not valid JSON or missing 'level' field" \
             "$BUDGET_FILE content: $(head -1 "$BUDGET_FILE" 2>/dev/null)" \
             "Investigate budget-gate.sh output format"
    fi
else
    pass "CTL-018: Budget status absent (no active session — expected)"
fi

echo ""
fi # end oe-fast

# ============================================
# OE-HOURLY: Controls checked every hour (T-195)
# CTL-008, CTL-020
# ============================================
if should_run_section "oe-hourly"; then
section_mark "oe-hourly"
echo "=== OE-HOURLY: HOURLY CONTROL CHECKS ==="

# CTL-008 OE: Task Reference Gate — recent commits have T-XXX prefix
# T-590: Respect traceability baseline if set
# T-2998: --no-merges — the commit-msg hook admits any MERGE_HEAD commit, so git's
# default "Merge branch 'x'" subject is not a task-less commit (CTL-010 likewise).
_ctl008_range=""
_ctl008_baseline_file="$PROJECT_ROOT/.context/project/traceability-baseline"
if [ -f "$_ctl008_baseline_file" ]; then
    _ctl008_base=$(tr -d '[:space:]' < "$_ctl008_baseline_file")
    if git -C "$PROJECT_ROOT" rev-parse --verify "$_ctl008_base" >/dev/null 2>&1; then
        _ctl008_range="${_ctl008_base}..HEAD"
    fi
fi
if [ -n "$_ctl008_range" ]; then
    # shellcheck disable=SC2086 # _ctl008_range intentionally unquoted
    total_recent=$(git -C "$PROJECT_ROOT" log --oneline -20 --no-merges $_ctl008_range 2>/dev/null | wc -l | tr -d ' ')
else
    total_recent=$(git -C "$PROJECT_ROOT" log --oneline -20 --no-merges 2>/dev/null | wc -l | tr -d ' ')
fi
if [ "$total_recent" -gt 0 ]; then
    if [ -n "$_ctl008_range" ]; then
        # shellcheck disable=SC2086
        without_task=$(git -C "$PROJECT_ROOT" log --oneline -20 --no-merges $_ctl008_range 2>/dev/null | grep -cv '^[a-f0-9]* T-' || true)
    else
        without_task=$(git -C "$PROJECT_ROOT" log --oneline -20 --no-merges 2>/dev/null | grep -cv '^[a-f0-9]* T-' || true)
    fi
    without_task=$(echo "$without_task" | tr -d '[:space:]')
    ratio=$(( (total_recent - without_task) * 100 / total_recent ))
    # shellcheck disable=SC2086 # _ctl008_range intentionally unquoted (empty = no range arg)
    if [ "$ratio" -ge 95 ]; then
        pass "CTL-008: Task reference traceability ${ratio}% ($without_task/$total_recent without T-XXX)"
    elif [ "$ratio" -ge 80 ]; then
        grace_warn "CTL-008: Task reference traceability ${ratio}% ($without_task/$total_recent without T-XXX)" \
             "$(git -C "$PROJECT_ROOT" log --oneline -20 --no-merges ${_ctl008_range} | grep -v '^[a-f0-9]* T-' | head -3)" \
             "Ensure all commits use T-XXX prefix (commit-msg hook)"
    else
        grace_fail "CTL-008: Task reference traceability ${ratio}% ($without_task/$total_recent without T-XXX)" \
             "Many commits missing task references — hook may not be installed" \
             "Run: fw git install-hooks"
    fi
else
    pass "CTL-008: No commits to check"
fi

# CTL-020 OE: Continuous Audit — cron audit files produced recently
CRON_DIR="$AUDITS_DIR/cron"
if [ -d "$CRON_DIR" ]; then
    recent_cron=$(find "$CRON_DIR" -name '*.yaml' -mmin -60 -not -name 'LATEST*' 2>/dev/null | wc -l | tr -d ' ')
    if [ "$recent_cron" -gt 0 ]; then
        pass "CTL-020: $recent_cron cron audit file(s) in last hour"
    else
        warn "CTL-020: No cron audit files in last hour" \
             "$(find "$CRON_DIR" -maxdepth 1 -name '*.yaml' -type f -printf '%T@ %p\n' 2>/dev/null | sort -rn | head -1 | cut -d' ' -f2-)" \
             "Check cron schedule: crontab -l | grep agentic; cat /etc/cron.d/agentic-audit"
    fi
else
    grace_warn "CTL-020: Cron audit directory missing ($CRON_DIR)" \
         "Directory not created" \
         "Run: fw audit schedule install"
fi

echo ""
fi # end oe-hourly

# ============================================
# OE-DAILY: Controls checked once per day (T-195)
# CTL-002, CTL-005, CTL-006, CTL-007, CTL-009, CTL-010, CTL-011, CTL-012, CTL-013, CTL-019
# ============================================
if should_run_section "oe-daily"; then
section_mark "oe-daily"
echo "=== OE-DAILY: DAILY CONTROL CHECKS ==="

# CTL-002 OE: Tier 0 Guard — hook script exists + settings wired
if [ -x "$FRAMEWORK_ROOT/agents/context/check-tier0.sh" ]; then
    if grep -q 'check-tier0' "$PROJECT_ROOT/.claude/settings.json" 2>/dev/null; then
        pass "CTL-002: Tier 0 guard installed and wired in settings.json"
    else
        warn "CTL-002: Tier 0 guard script exists but not wired in settings.json" \
             "check-tier0.sh exists but settings.json doesn't reference it" \
             "Add PreToolUse Bash hook for check-tier0.sh in .claude/settings.json"
    fi
else
    fail "CTL-002: Tier 0 guard script missing or not executable" \
         "$FRAMEWORK_ROOT/agents/context/check-tier0.sh" \
         "Restore check-tier0.sh from git"
fi

# CTL-005 OE: Error Watchdog — hook script exists + settings wired
if [ -x "$FRAMEWORK_ROOT/agents/context/error-watchdog.sh" ]; then
    if grep -q 'error-watchdog' "$PROJECT_ROOT/.claude/settings.json" 2>/dev/null; then
        pass "CTL-005: Error watchdog installed and wired in settings.json"
    else
        warn "CTL-005: Error watchdog script exists but not wired in settings.json" \
             "error-watchdog.sh exists but settings.json doesn't reference it" \
             "Add PostToolUse hook for error-watchdog.sh in .claude/settings.json"
    fi
else
    fail "CTL-005: Error watchdog script missing or not executable" \
         "$FRAMEWORK_ROOT/agents/context/error-watchdog.sh" \
         "Restore error-watchdog.sh from git"
fi

# CTL-006 OE: Pre-Compact Handover — handover exists near compaction events
COMPACT_LOG="$CONTEXT_DIR/working/.compact-log"
if [ -f "$COMPACT_LOG" ]; then
    # Check each compaction has a handover within ~5min
    compact_count=$(wc -l < "$COMPACT_LOG" 2>/dev/null | tr -d ' ')
    handover_count=$(find "$CONTEXT_DIR/handovers" -maxdepth 1 -name 'S-*.md' -type f 2>/dev/null | wc -l | tr -d ' ')
    if [ "$handover_count" -ge "$compact_count" ] || [ "$compact_count" -eq 0 ]; then
        pass "CTL-006: Handover coverage for compactions ($handover_count handovers, $compact_count compactions)"
    else
        warn "CTL-006: Fewer handovers ($handover_count) than compactions ($compact_count)" \
             "Some compactions may not have triggered pre-compact handover" \
             "Check pre-compact.sh hook configuration in .claude/settings.json"
    fi
else
    pass "CTL-006: No compact log (no compactions recorded)"
fi

# CTL-007 OE: Post-Compact Resume — settings.json has resume hook
if grep -q 'post-compact-resume\|SessionStart' "$PROJECT_ROOT/.claude/settings.json" 2>/dev/null; then
    pass "CTL-007: Post-compact resume hook configured in settings.json"
else
    warn "CTL-007: Post-compact resume hook not found in settings.json" \
         "SessionStart hook missing" \
         "Add SessionStart:compact hook for post-compact-resume.sh"
fi

# CTL-009 OE: Inception Commit Gate — active inceptions with >2 commits have decision or bypass
shopt -s nullglob
for task_file in "$TASKS_DIR/active"/*.md "$TASKS_DIR/completed"/*.md; do
    [ -f "$task_file" ] || continue
    task_workflow=$({ grep "^workflow_type:" "$task_file" 2>/dev/null || true; } | head -1 | cut -d: -f2 | tr -d ' ')
    [ "$task_workflow" != "inception" ] && continue
    task_id=$({ grep "^id:" "$task_file" 2>/dev/null || true; } | head -1 | sed 's/id: //' | tr -d ' ')
    [ -z "$task_id" ] && continue

    # Count commits for this task
    task_commits=$(git -C "$PROJECT_ROOT" log --oneline --all --grep="$task_id" 2>/dev/null | wc -l | tr -d ' ')
    if [ "$task_commits" -gt 2 ]; then
        # Check for decision
        has_decision=$(grep -c "inception-decision\|fw inception decide\|Decision:.*GO\|Decision:.*NO-GO\|Decision\*\*: GO\|Decision\*\*: NO-GO\|Decision\*\*: DEFER\|Decision: DEFER\|Decision\*\*: SUPERSEDED\|Decision: SUPERSEDED" "$task_file" 2>/dev/null || true)
        has_decision=$(echo "$has_decision" | tr -d '[:space:]')
        # Check for bypass log entries
        has_bypass=$(grep -c "$task_id" "$CONTEXT_DIR/bypass-log.yaml" 2>/dev/null || true)
        has_bypass=$(echo "$has_bypass" | tr -d '[:space:]')
        if [ "$has_decision" -gt 0 ]; then
            pass "CTL-009: Inception $task_id has decision ($task_commits commits)"
        elif [ "$has_bypass" -gt 0 ]; then
            warn "CTL-009: Inception $task_id using bypasses ($task_commits commits, $has_bypass bypasses, no decision)" \
                 "Inception gate bypassed via --no-verify" \
                 "Record decision: fw inception decide $task_id go|no-go"
        else
            fail "CTL-009: Inception $task_id has $task_commits commits but no decision or bypass log" \
                 "Inception commit gate may not be installed" \
                 "Run: fw git install-hooks"
        fi
    fi
done
shopt -u nullglob

# CTL-027 OE: Inception Template Sections — inception tasks must have ## Recommendation and ## Decision (T-1263)
shopt -s nullglob
for task_file in "$TASKS_DIR/active"/*.md; do
    [ -f "$task_file" ] || continue
    task_workflow=$({ grep "^workflow_type:" "$task_file" 2>/dev/null || true; } | head -1 | cut -d: -f2 | tr -d ' ')
    [ "$task_workflow" != "inception" ] && continue
    task_id=$({ grep "^id:" "$task_file" 2>/dev/null || true; } | head -1 | sed 's/id: //' | tr -d ' ')
    [ -z "$task_id" ] && continue

    _missing=""
    grep -qE '^## Recommendation[[:space:]]*$' "$task_file" || _missing="## Recommendation"
    grep -qE '^## Decision[[:space:]]*$' "$task_file" || _missing="${_missing:+$_missing, }## Decision"
    if [ -n "$_missing" ]; then
        fail "CTL-027: Inception $task_id missing required sections: $_missing" \
             "fw inception decide will fail or duplicate decision blocks" \
             "Add missing sections to task file: $task_file"
    else
        pass "CTL-027: Inception $task_id has Recommendation + Decision sections"
    fi
done
shopt -u nullglob

# CTL-010 OE: Bypass Detector — --no-verify commits appear in bypass-log
BYPASS_LOG="$CONTEXT_DIR/bypass-log.yaml"
if [ -f "$BYPASS_LOG" ]; then
    bypass_count=$(grep -c "commit:" "$BYPASS_LOG" 2>/dev/null || true)
    bypass_count=$(echo "$bypass_count" | tr -d '[:space:]')
    if [ "$bypass_count" -gt 0 ]; then
        pass "CTL-010: Bypass log has $bypass_count entries (post-commit detector working)"
    else
        pass "CTL-010: Bypass log exists but empty (no bypasses detected)"
    fi
else
    # Check if any commits lack T-XXX (potential unlogged bypasses)
    no_task=$(git -C "$PROJECT_ROOT" log --oneline -20 --no-merges 2>/dev/null | grep -cv '^[a-f0-9]* T-' || true)
    no_task=$(echo "$no_task" | tr -d '[:space:]')
    if [ "$no_task" -gt 0 ]; then
        grace_warn "CTL-010: No bypass log but $no_task commit(s) without T-XXX prefix" \
             "post-commit hook may not be creating bypass-log.yaml" \
             "Check .git/hooks/post-commit exists and is executable"
    else
        pass "CTL-010: No bypass log needed (all commits have task references)"
    fi
fi

# CTL-011 OE: Audit Push Gate — pre-push hook installed
if [ -x "$PROJECT_ROOT/.git/hooks/pre-push" ]; then
    pass "CTL-011: pre-push hook installed and executable"
else
    warn "CTL-011: pre-push hook missing or not executable" \
         "$PROJECT_ROOT/.git/hooks/pre-push" \
         "Run: fw git install-hooks"
fi

# CTL-013 OE: Verification Gate — spot-check recently completed tasks
# (Full re-run of all verification is expensive; check latest 3)
verify_fail=0
shopt -s nullglob
recent_completed=$(find "$TASKS_DIR/completed" -maxdepth 1 -name '*.md' -type f -print0 2>/dev/null | xargs -r -0 ls -t 2>/dev/null | head -3)
# T-5132 (832 T-764 / RA-053, operator ruling): the spot-check keeps a ledger and reports its
# own coverage. A task whose last verdict was WARN is re-checked (up to CTL013_RECHECK_CAP) even
# after newer closes push it out of the latest-3 window, so it cannot read as "repaired" just
# by leaving the window.
CTL013_LEDGER="${CONTEXT_DIR:-$PROJECT_ROOT/.context}/audits/ctl013-spotcheck.json"
CTL013_RECHECK_CAP="${CTL013_RECHECK_CAP:-3}"
_ctl013_total=$(find "$TASKS_DIR/completed" -maxdepth 1 -name '*.md' -type f 2>/dev/null | wc -l | tr -d ' ')
_ctl013_results=()
_ctl013_recheck=$(python3 - "$CTL013_LEDGER" "$CTL013_RECHECK_CAP" <<'CTL013PY' 2>/dev/null || true
import json, sys
try:
    led = json.load(open(sys.argv[1]))
except Exception:
    led = {}
warns = sorted((v.get("last_checked", ""), k) for k, v in led.items() if v.get("verdict") == "WARN")
for _, k in warns[: int(sys.argv[2])]:
    print(k)
CTL013PY
)
for _rid in $_ctl013_recheck; do
    for _rf in "$TASKS_DIR/completed/${_rid}-"*.md; do
        [ -f "$_rf" ] || continue
        case " $recent_completed " in *" $_rf "*) ;; *) recent_completed="$recent_completed $_rf" ;; esac
    done
done
# T-5268: append-only history, one row per line run or skipped, so an unattended
# run can be matched to an incident later (.context/audits/verify-queue/history.jsonl,
# shared with verify-queue). Never fails the audit.
_ctl013_history() {  # task line outcome reason
    PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/unattended_verification.py" history \
        --runner ctl-013 --task "$1" --line "$2" --outcome "$3" --reason "$4" >/dev/null 2>&1 || true
}
for task_file in $recent_completed; do
    [ -f "$task_file" ] || continue
    task_id=$({ grep "^id:" "$task_file" 2>/dev/null || true; } | head -1 | sed 's/id: //' | tr -d ' ')

    # Extract verification commands (skip HTML comment blocks)
    in_verify=false
    in_comment=false
    verify_cmds=()
    while IFS= read -r line; do
        if echo "$line" | grep -q "^## Verification"; then
            in_verify=true
            continue
        fi
        if echo "$line" | grep -q "^## " && [ "$in_verify" = true ]; then
            break
        fi
        if [ "$in_verify" = true ]; then
            # Track HTML comment blocks (<!-- ... -->)
            if echo "$line" | grep -q '<!--'; then
                if ! echo "$line" | grep -q -- '-->'; then
                    in_comment=true
                fi
                continue
            fi
            if [ "$in_comment" = true ]; then
                if echo "$line" | grep -q -- '-->'; then
                    in_comment=false
                fi
                continue
            fi
            trimmed="${line#"${line%%[![:space:]]*}"}"
            [ -z "$trimmed" ] && continue
            echo "$trimmed" | grep -q '^#' && continue
            verify_cmds+=("$trimmed")
        fi
    done < "$task_file"

    if [ ${#verify_cmds[@]} -gt 0 ]; then
        cmd_pass=0
        cmd_fail=0
        cmd_skipped=0
        cmd_isolated_pass=0
        _skip_reasons=()
        for cmd in "${verify_cmds[@]}"; do
            # T-5268: one predicate decides, for both unattended rails (this one
            # and verify-queue / CTL-013b), whether a stored line may run outside
            # its close: lib/unattended_verification.py. It refuses a nested-audit
            # invocation (`fw audit`, T-1870/L-391 — we hold the audit lock, so the nested
            # call always fails), destructive and outward-facing lines, HTTP
            # writes, process control (kill/pkill/systemctl stop, 0506 P25), and
            # any line the author marked `# needs: fixture`. A skip is counted
            # as skipped, never as a pass. If the predicate cannot run, the line
            # is skipped too (fail closed: this runs unattended on a live host).
            _uv_rc=0
            _uv_why=$(python3 "$FRAMEWORK_ROOT/lib/unattended_verification.py" check "$cmd" 2>/dev/null) || _uv_rc=$?
            if [ "$_uv_rc" -ne 0 ]; then
                [ "$_uv_rc" -eq 3 ] || _uv_why="unattended-run predicate unavailable (rc=$_uv_rc)"
                cmd_skipped=$((cmd_skipped + 1))
                _skip_reasons+=("$_uv_why")
                _ctl013_history "$task_id" "$cmd" skipped "$_uv_why"
                continue
            fi
            if [ -n "${FW_AUDIT_VERIFY_DEBUG:-}" ]; then
                # T-1475: capture stderr/stdout so CTL-013 false positives can be
                # diagnosed (OBS-022 — audit reports bats fails, isolated runs pass).
                _aud_out=$(mktemp 2>/dev/null || echo "/tmp/fw-audit-verify-$$")
                # FW_AUDIT_VERIFY_TRACE=1 adds bash xtrace for deepest visibility.
                if [ -n "${FW_AUDIT_VERIFY_TRACE:-}" ]; then
                    _eval_rc=0
                    {
                        echo "PWD=$PWD"
                        echo "BASH_OPTS=$-"
                        echo "PATH=$PATH"
                        env | grep -E '^(BATS|TMPDIR|HOME|SHELL|TERM|TAP)' | sort
                        set -x
                        eval "$cmd"
                        set +x
                    } >"$_aud_out" 2>&1 || _eval_rc=$?
                else
                    # T-1475: brace-grouped redirection (NOT subshell). When the
                    # eval'd command was bats, the prior subshell variant produced
                    # rc=1 with no output (Heisenbug — observable failure with
                    # `( eval "$cmd" ) >X 2>&1`, but a brace-group `{ eval ...; } >X 2>&1`
                    # passes consistently). Root cause unconfirmed (likely bats
                    # parent-shell coupling); brace-group sidesteps it.
                    _eval_rc=0
                    { eval "$cmd"; } >"$_aud_out" 2>&1 || _eval_rc=$?
                fi
                if [ "$_eval_rc" -eq 0 ]; then
                    _ctl013_history "$task_id" "$cmd" pass ""
                else
                    _ctl013_history "$task_id" "$cmd" fail "rc=$_eval_rc"
                fi
                if [ "$_eval_rc" -eq 0 ]; then
                    cmd_pass=$((cmd_pass + 1))
                    rm -f "$_aud_out"
                else
                    cmd_fail=$((cmd_fail + 1))
                    echo "DEBUG ($task_id) FAIL (rc=$_eval_rc): $cmd" >&2
                    echo "DEBUG ($task_id) captured output (first 20 lines):" >&2
                    head -20 "$_aud_out" >&2 || true
                    echo "DEBUG ($task_id) ---" >&2
                    rm -f "$_aud_out"
                fi
            else
                # T-1475 / T-1870: brace-group (not subshell) to sidestep
                # the bats parent-shell coupling Heisenbug. Match the DEBUG
                # path's structure (which already uses brace-group). The
                # earlier implicit subshell variant (`eval ... >/dev/null`)
                # was a known reproducer.
                _eval_rc=0
                { eval "$cmd"; } >/dev/null 2>&1 || _eval_rc=$?
                # T-1870 / OBS-022 retry: a failing bats command often
                # fails inside the audit's polluted env but passes in
                # isolation. Re-run once under `env -i` (clean env). If
                # that passes, treat as OBS-022 isolation noise — PASS with
                # a note recorded in cmd_isolated_pass.
                if [ "$_eval_rc" -ne 0 ] && [[ "$cmd" == bats\ * ]]; then
                    if env -i PATH=/usr/bin:/usr/local/bin:/root/.cargo/bin HOME="$HOME" \
                            bash -c "cd '$PROJECT_ROOT' && $cmd" >/dev/null 2>&1; then
                        _eval_rc=0
                        cmd_isolated_pass=$((cmd_isolated_pass + 1))
                    fi
                fi
                if [ "$_eval_rc" -eq 0 ]; then
                    _ctl013_history "$task_id" "$cmd" pass ""
                    cmd_pass=$((cmd_pass + 1))
                else
                    _ctl013_history "$task_id" "$cmd" fail "rc=$_eval_rc"
                    cmd_fail=$((cmd_fail + 1))
                    # T-1395: FW_AUDIT_VERIFY_DEBUG=1 dumps captured output (T-1475).
                fi
            fi
        done
        if [ "$cmd_fail" -eq 0 ]; then
            _notes=""
            if [ "$cmd_skipped" -gt 0 ]; then
                # One note per distinct reason, with its count (T-5268).
                _skip_summary=$(printf '%s\n' "${_skip_reasons[@]}" | sort | uniq -c | \
                    awk '{n=$1; $1=""; sub(/^ /,""); printf "%s%s skipped — %s", (NR>1?", ":""), n, $0}')
                _notes="${_notes}${_notes:+, }${_skip_summary}"
            fi
            [ "$cmd_isolated_pass" -gt 0 ] && _notes="${_notes}${_notes:+, }$cmd_isolated_pass passed only in isolation — OBS-022 bats env-contam"
            if [ "$cmd_pass" -eq 0 ] && [ "$cmd_skipped" -gt 0 ]; then
                # T-5268: nothing ran, so nothing was verified. A skip that reads as a
                # PASS is the vacuous-green class (verify_queue.py UNSAFE note).
                info "CTL-013: $task_id not re-run unattended — every line skipped ($_notes)"
                _ctl013_results+=("$task_id SKIPPED")
            elif [ -n "$_notes" ]; then
                pass "CTL-013: $task_id verification re-run: $cmd_pass/$((cmd_pass + cmd_fail)) pass ($_notes)"
                _ctl013_results+=("$task_id PASS")
            else
                pass "CTL-013: $task_id verification re-run: $cmd_pass/$((cmd_pass + cmd_fail)) pass"
                _ctl013_results+=("$task_id PASS")
            fi
        else
            warn "CTL-013: $task_id verification re-run: $cmd_fail command(s) failing" \
                 "Verification commands that passed at completion now fail" \
                 "Review $task_id — environment may have changed"
            verify_fail=$((verify_fail + 1))
            _ctl013_results+=("$task_id WARN")
        fi
    fi
done
# T-5132: record this run, then report coverage — including every earlier WARN not re-checked.
_ctl013_cov=$(python3 - "$CTL013_LEDGER" "$_ctl013_total" "${_ctl013_results[@]}" <<'CTL013PY' 2>/dev/null || true
import json, os, sys, datetime
path, total, results = sys.argv[1], int(sys.argv[2] or 0), sys.argv[3:]
try:
    led = json.load(open(path))
except Exception:
    led = {}
today = datetime.date.today().isoformat()
checked = []
for r in results:
    tid, _, verdict = r.partition(" ")
    led[tid] = {"last_checked": today, "verdict": verdict}
    checked.append(tid)
stale = [f"{k} last checked {v.get('last_checked', '?')}, last verdict WARN"
         for k, v in sorted(led.items()) if v.get("verdict") == "WARN" and k not in checked]
try:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(led, fh, indent=1, sort_keys=True)
    os.replace(tmp, path)
except OSError:
    pass
print(("WARN" if stale else "PASS") + "|" + f"checked {len(checked)} of {total} completed"
      + ("; not re-checked this run: " + "; ".join(stale) if stale else ""))
CTL013PY
)
if [ -n "$_ctl013_cov" ]; then
    if [ "${_ctl013_cov%%|*}" = "WARN" ]; then
        warn "CTL-013 coverage: ${_ctl013_cov#*|}" \
             "An earlier spot-check failure was not re-checked in this run (T-5132)" \
             "Re-run the task's ## Verification, or raise CTL013_RECHECK_CAP"
    else
        pass "CTL-013 coverage: ${_ctl013_cov#*|}"
    fi
fi
shopt -u nullglob

# CTL-013b OE (T-2765): Verification Gate — rotating slice of the HUMAN REVIEW QUEUE.
#
# CTL-013 above covers the latest 3 files in completed/. The review queue lives in
# .tasks/active/ (221 tasks at filing) and was outside every rail's population — a
# stored block could rot after completion and stay red until the operator tripped it
# at close (L-539; found by T-2764, where two tasks had been red for a week).
#
# Bounded and ROTATING: `fw verify-queue` picks the least-recently-checked first and
# persists the cursor, so consecutive daily runs advance through the queue instead of
# re-checking the same head — which is precisely how CTL-013's fixed top-3 window let
# the tail rot. Set FW_VERIFY_QUEUE_AUDIT_LIMIT=0 to disable.
vq_limit="${FW_VERIFY_QUEUE_AUDIT_LIMIT:-3}"
if [ "$vq_limit" != "0" ] && [ -f "$FRAMEWORK_ROOT/lib/verify_queue.py" ]; then
    vq_json=$(cd "$PROJECT_ROOT" && PROJECT_ROOT="$PROJECT_ROOT" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" \
        FW_VERIFY_QUEUE_TIMEOUT="${FW_VERIFY_QUEUE_TIMEOUT:-90}" \
        python3 "$FRAMEWORK_ROOT/lib/verify_queue.py" --limit "$vq_limit" --json 2>/dev/null || true)
    vq_red=$(echo "$vq_json" | python3 -c "import json,sys
try: print(json.load(sys.stdin).get('red', 0))
except Exception: print(-1)" 2>/dev/null || echo -1)
    vq_checked=$(echo "$vq_json" | python3 -c "import json,sys
try: print(json.load(sys.stdin).get('checked', 0))
except Exception: print(0)" 2>/dev/null || echo 0)
    # T-5268: name each line the shared predicate refused (INFO, never a pass).
    while IFS= read -r _vq_skip; do
        [ -n "$_vq_skip" ] && info "CTL-013b: $_vq_skip"
    done < <(echo "$vq_json" | python3 -c "import json,sys
try: d=json.load(sys.stdin)
except Exception: sys.exit(0)
for r in d.get('results', []):
    for s in r.get('skips', []):
        print(f\"{r['task']} line skipped ({s['why']}): {s['line'][:100]}\")" 2>/dev/null || true)
    if [ "$vq_red" = "-1" ]; then
        info "CTL-013b: review-queue verification re-run produced no verdict (skipped)"
    elif [ "$vq_red" = "0" ]; then
        pass_over "$vq_checked" "review-queue task(s) re-run" \
             "CTL-013b: review-queue verification re-run, 0 red" \
             "" "fw verify-queue reported 0 red out of 0 checked — the rotating cursor covered no task this run"
    else
        vq_ids=$(echo "$vq_json" | python3 -c "import json,sys
d=json.load(sys.stdin)
print(' '.join(r['task'] for r in d.get('results', []) if r.get('status') == 'fail'))" 2>/dev/null || true)
        warn "CTL-013b: review-queue verification re-run: $vq_red of $vq_checked task(s) red" \
             "Awaiting human review with a failing stored block: $vq_ids" \
             "Run: fw verify-queue --task <id> — repair the line or confirm the regression before the human trips it at close"
    fi
fi

# CTL-019 OE: Auto-Restart — claude-fw wrapper exists
if [ -x "$FRAMEWORK_ROOT/bin/claude-fw" ]; then
    pass "CTL-019: claude-fw wrapper installed and executable"
else
    warn "CTL-019: claude-fw wrapper missing or not executable" \
         "$FRAMEWORK_ROOT/bin/claude-fw" \
         "Auto-restart won't work without claude-fw wrapper"
fi

# CTL-025 OE: P-010 Agent/Human AC split — partial-complete tasks have owner:human (T-955: uses scan)
if [ -n "$ACTIVE_SCAN" ]; then
    while IFS='|' read -r task_id owner is_valid; do
        [ -z "$task_id" ] && continue
        if [ "$is_valid" = "True" ]; then
            pass "CTL-025: $task_id partial-complete with owner:human ✓"
        else
            warn "CTL-025: $task_id is work-completed in active/ but owner is '$owner' (expected: human)" \
                 "Partial-complete task without human ownership" \
                 "Run: fw task update $task_id --owner human"
        fi
    done < <(echo "$ACTIVE_SCAN" | python3 -c "
import sys, json
data = json.load(sys.stdin)
for item in data['ownership']['issues']:
    print(f\"{item['id']}|{item['owner']}|{item['valid']}\")
" 2>/dev/null)
fi

# CTL-031 OE: stuck partial-complete after Human-AC re-class (T-1903, L-403)
#
# FORMERLY CTL-029 (renumbered T-3035). This control and the completable-but-not-
# completed detector below both shipped as CTL-029 — T-1903 claimed the id first,
# T-2055 reused it. The id stayed with T-2055's control because every downstream
# reference had attached to it (tests/unit/test_audit_completable_not_completed.bats
# asserts the literal "CTL-029: ... has all Agent ACs ticked", and
# docs/reports/T-2137 cites CTL-029 four times meaning that control). Renumbering
# this one touched only audit.sh. Audit logs and reports predating 2026-08-16 that
# say CTL-029 may mean either — disambiguate on the message text, not the id.
# Detects tasks in active/ with status: work-completed AND zero unchecked
# checkboxes (after HTML-comment strip). These are archive-eligible but
# didn't auto-archive because the partial-complete recheck only re-fires
# on `--status work-completed` re-invocation. Triggered by T-1894/T-1897-
# style re-class operations that drain Human ACs to zero after the first
# work-completed transition.
ARCHIVE_ELIGIBLE_OUT=$(PROJECT_ROOT="$PROJECT_ROOT" python3 - <<'PYAUDIT_ARCHIVE' 2>/dev/null
import os, re, sys
project_root = os.environ.get('PROJECT_ROOT', '.')
active_dir = os.path.join(project_root, '.tasks', 'active')
if not os.path.isdir(active_dir):
    sys.exit(0)
stuck = []
for fn in sorted(os.listdir(active_dir)):
    if not (fn.startswith('T-') and fn.endswith('.md')):
        continue
    path = os.path.join(active_dir, fn)
    try:
        text = open(path).read()
    except OSError:
        continue
    m = re.search(r'^id:\s*(T-\d+)', text, re.MULTILINE)
    task_id = m.group(1) if m else fn
    m = re.search(r'^status:\s*(\S+)', text, re.MULTILINE)
    if not m or m.group(1) != 'work-completed':
        continue
    ac_match = re.search(r'^## Acceptance Criteria\b(.*?)(?=^## )', text, re.MULTILINE | re.DOTALL)
    if not ac_match:
        continue
    ac = re.sub(r'<!--.*?-->', '', ac_match.group(1), flags=re.DOTALL)
    unchecked = len(re.findall(r'^\s*-\s*\[ \]', ac, re.MULTILINE))
    total = len(re.findall(r'^\s*-\s*\[[ x]\]', ac, re.MULTILINE))
    if total > 0 and unchecked == 0:
        stuck.append(task_id)
print('|'.join(stuck))
PYAUDIT_ARCHIVE
)
if [ -z "$ARCHIVE_ELIGIBLE_OUT" ]; then
    pass_over "$(find "$PROJECT_ROOT/.tasks/active" -maxdepth 1 -name 'T-*.md' -type f 2>/dev/null | wc -l)" \
         "active task(s)" "CTL-031: No archive-eligible stuck partial-complete tasks (T-1903/L-403)" \
         "" ".tasks/active/ holds no task files, so nothing could be stuck"
else
    stuck_count=$(echo "$ARCHIVE_ELIGIBLE_OUT" | tr '|' '\n' | wc -l)
    warn "CTL-031: $stuck_count stuck partial-complete task(s) — all ACs ticked, in active/ — run: bin/fw task archive-eligible" \
         "Tasks: $(echo "$ARCHIVE_ELIGIBLE_OUT" | tr '|' ' ')" \
         "Sweep with: bin/fw task archive-eligible (origin: T-1903, L-403)"
fi

echo ""
fi # end oe-daily

# ============================================
# CTL-026: Human Sovereignty Gate present in update-task.sh (T-1884, L-390 third instance)
# Originally lived inside the oe-daily block; promoted by T-1884 to fire on
# `compliance || oe-daily` so the pre-push audit catches a missing/regressed
# sovereignty gate BEFORE the commit ships. Detection class is different from
# CTL-028/CTL-012 (framework-source presence check rather than corpus scan),
# but the detection-window gap is identical — arguably more severe, because
# the gate-source can be regressed by the very commit being pushed.
# ============================================
if should_run_section "compliance" || should_run_section "oe-daily"; then
    if grep -qi 'sovereignty gate.*R-033' "$FRAMEWORK_ROOT/agents/task-create/update-task.sh" 2>/dev/null; then
        if grep -q 'human ownership is protected' "$FRAMEWORK_ROOT/agents/task-create/update-task.sh" 2>/dev/null; then
            pass "CTL-026: Human sovereignty gate present (completion + owner protection)"
        else
            warn "CTL-026: Completion gate present but owner protection missing" \
                 "update-task.sh has sovereignty gate but not owner protection" \
                 "Check update-task.sh for R-033 owner protection logic"
        fi
    else
        fail "CTL-026: Human sovereignty gate missing from update-task.sh" \
             "update-task.sh does not contain sovereignty gate" \
             "Re-implement R-033 gates in update-task.sh"
    fi
fi

# ============================================
# CTL-028: Status-drift detection (T-1870, L-390)
# Originally lived inside the oe-daily block; promoted by T-1882 to fire on
# `compliance || oe-daily` so the pre-push audit (which includes compliance)
# catches the `git mv → completed/` bypass class BEFORE the drift ships,
# rather than waiting up to 24h for the next oe-daily cron run.
# ============================================
if should_run_section "compliance" || should_run_section "oe-daily"; then
    status_desync_fail=0
    if [ -n "$COMPLETED_SCAN" ]; then
        while IFS='|' read -r task_id observed_status; do
            [ -z "$task_id" ] && continue
            warn "CTL-028: $task_id is in .tasks/completed/ but frontmatter status='$observed_status' (expected: work-completed)" \
                 "Likely cause: git mv bypassed the state machine (L-390)" \
                 "Fix: bin/fw task update $task_id --status work-completed — the normal close runs the AC and verification gates and usually passes (832 measured 3 of 4 real drifted tasks closing clean two weeks stale). If a gate legitimately fails, fix the work or re-open it. Only as a last resort: add --force, which BYPASSES those gates and logs a Tier-2 entry. Do not hand-edit frontmatter — that is the git-mv bypass (L-390) this control detects."
            status_desync_fail=$((status_desync_fail + 1))
        done < <(echo "$COMPLETED_SCAN" | python3 -c "
import sys, json
data = json.load(sys.stdin)
for item in data.get('status_desync', []):
    print(f\"{item['id']}|{item['status']}\")
" 2>/dev/null)
    fi
    if [ "$status_desync_fail" -eq 0 ]; then
        pass_over "$(echo "$COMPLETED_SCAN" | python3 -c "import sys,json; print(json.load(sys.stdin).get('stats',{}).get('total',0))" 2>/dev/null || echo "")" \
             "completed task(s)" "CTL-028: All completed/ tasks have frontmatter status: work-completed" \
             "" "completed-task-scan reported no completed tasks — the status-desync rail covered nothing"
    fi
fi

# ============================================
# CTL-030: horizon-drift on completed/ tasks (T-2162, arc-009 Slice 3)
# Stored horizon on completed/ is behaviorally irrelevant after T-2160 (render
# derives `past` from _location), but a non-null value is a YAML lie. T-2161
# nulled the existing pile; this rail catches future drift — typically each
# new task that closes carries `horizon: now` until the migration is re-run.
# Fix: bin/migrate-horizon-null-completed.sh (idempotent).
# ============================================
if should_run_section "compliance" || should_run_section "oe-daily"; then
    horizon_drift_fail=0
    if [ -n "$COMPLETED_SCAN" ]; then
        while IFS='|' read -r task_id observed_horizon; do
            [ -z "$task_id" ] && continue
            fail "CTL-030: $task_id is in .tasks/completed/ but stored horizon='$observed_horizon' (expected: null/absent — render derives 'past' from _location, T-2160)" \
                 "Origin: arc-009 horizon-axis-hardening (T-2160 derived-past, T-2161 migration, T-2162 audit rail)" \
                 "Fix: bin/migrate-horizon-null-completed.sh   (idempotent, only touches completed/ files with non-null horizon)"
            horizon_drift_fail=$((horizon_drift_fail + 1))
        done < <(echo "$COMPLETED_SCAN" | python3 -c "
import sys, json
data = json.load(sys.stdin)
for item in data.get('horizon_drift', []):
    print(f\"{item['id']}|{item['horizon']}\")
" 2>/dev/null)
    fi
    if [ "$horizon_drift_fail" -eq 0 ]; then
        pass_over "$(echo "$COMPLETED_SCAN" | python3 -c "import sys,json; print(json.load(sys.stdin).get('stats',{}).get('total',0))" 2>/dev/null || echo "")" \
             "completed task(s)" "CTL-030: All completed/ tasks have null/absent stored horizon (arc-009)" \
             "" "completed-task-scan reported no completed tasks — the horizon-drift rail covered nothing"
    fi
fi

# ============================================
# CTL-029: completable-but-not-completed detection (T-2055)
# Active-side mirror of CTL-028. Catches tasks where the agent finished the
# work (all Agent ACs ticked) but never ran `--status work-completed`, so the
# task lingers in active/ instead of partial-completing to the human or
# archiving cleanly.
# ============================================
if should_run_section "compliance" || should_run_section "oe-daily"; then
    completable_warn=0
    if [ -d "$PROJECT_ROOT/.tasks/active" ]; then
        while IFS='|' read -r task_id task_status; do
            [ -z "$task_id" ] && continue
            warn "CTL-029: $task_id has all Agent ACs ticked but status='$task_status' — completable, not closed" \
                 "Agent finished the work; task is shipped-but-unclosed (active/-side mirror of CTL-028)" \
                 "Run: bin/fw task update $task_id --status work-completed (or sweep all: bin/fw task archive-eligible)"
            completable_warn=$((completable_warn + 1))
        done < <(python3 - "$PROJECT_ROOT/.tasks/active" <<'PYEOF' 2>/dev/null
import os, re, sys

active_dir = sys.argv[1]
if not os.path.isdir(active_dir):
    sys.exit(0)

PLACEHOLDER_PAT = re.compile(r"^\s*-\s*\[[ x]\]\s*\[(First|Second|Third|Fourth|Fifth)\s+criterion\]\s*$", re.IGNORECASE)
AC_PAT = re.compile(r"^\s*-\s*\[([ x])\]")

for fname in sorted(os.listdir(active_dir)):
    if not fname.endswith(".md") or not fname.startswith("T-"):
        continue
    fpath = os.path.join(active_dir, fname)
    try:
        with open(fpath, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        continue

    fm_match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not fm_match:
        continue
    fm = fm_match.group(1)
    task_id_m = re.search(r"^id:\s*(T-\d+)", fm, re.MULTILINE)
    status_m = re.search(r"^status:\s*(\S+)", fm, re.MULTILINE)
    if not task_id_m or not status_m:
        continue
    task_id = task_id_m.group(1)
    status = status_m.group(1).strip()
    if status not in ("started-work", "issues"):
        continue
    owner_m = re.search(r"^owner:\s*(\S+)", fm, re.MULTILINE)
    owner = owner_m.group(1).strip() if owner_m else ""

    body = text[fm_match.end():]
    ac_start = re.search(r"^## Acceptance Criteria\s*$", body, re.MULTILINE)
    if not ac_start:
        continue
    after_ac = body[ac_start.end():]
    next_h2 = re.search(r"^## ", after_ac, re.MULTILINE)
    ac_block = after_ac[: next_h2.start()] if next_h2 else after_ac

    # Strip HTML comment blocks before scanning (template examples live there)
    ac_block = re.sub(r"<!--.*?-->", "", ac_block, flags=re.DOTALL)

    # Prefer ### Agent sub-section if present; else use whole AC block
    agent_h = re.search(r"^### Agent\s*$", ac_block, re.MULTILINE)
    if agent_h:
        rest = ac_block[agent_h.end():]
        next_h3 = re.search(r"^### |^## ", rest, re.MULTILINE)
        scan = rest[: next_h3.start()] if next_h3 else rest
    else:
        scan = ac_block

    ticked = 0
    unticked = 0
    real_ac_count = 0
    for line in scan.splitlines():
        m = AC_PAT.match(line)
        if not m:
            continue
        if PLACEHOLDER_PAT.match(line):
            continue
        real_ac_count += 1
        if m.group(1) == "x":
            ticked += 1
        else:
            unticked += 1

    if real_ac_count == 0:
        continue
    if unticked == 0 and ticked > 0:
        # T-3444: owner:human with an open ### Human criterion is the
        # partial-complete state CLAUDE.md prescribes (Agent ACs done,
        # human verification pending) — not a shipped-but-unclosed task.
        # Only owner:human suppresses; still fires for owner:human once
        # every Human criterion is ticked, or when no ### Human section
        # exists at all (human_unticked stays 0 in both cases).
        human_unticked = 0
        if owner == "human":
            human_h = re.search(r"^### Human\s*$", ac_block, re.MULTILINE)
            if human_h:
                hrest = ac_block[human_h.end():]
                next_h3h = re.search(r"^### |^## ", hrest, re.MULTILINE)
                human_scan = hrest[: next_h3h.start()] if next_h3h else hrest
                for line in human_scan.splitlines():
                    m = AC_PAT.match(line)
                    if not m or PLACEHOLDER_PAT.match(line):
                        continue
                    if m.group(1) != "x":
                        human_unticked += 1
        if owner == "human" and human_unticked > 0:
            continue
        print(f"{task_id}|{status}")
PYEOF
)
    fi
    if [ "$completable_warn" -eq 0 ]; then
        pass_over "$(find "$PROJECT_ROOT/.tasks/active" -maxdepth 1 -name 'T-*.md' -type f 2>/dev/null | wc -l)" \
             "active task(s)" "CTL-029: No completable-but-not-completed active tasks" \
             "" ".tasks/active/ holds no task files — the completability scan had nothing to consider"
    fi

    # T-3449: how many of CTL-029's completable-but-unclosed count are the
    # STRANDED shape specifically — owner:human, zero real ### Human
    # criteria, every ### Agent criterion ticked. Not a new WARN tier: these
    # tasks are already inside the count above (or, when owner:human with a
    # real Human criterion, correctly excluded from it by T-3444's
    # narrowing). This line names the subset and points at the one place it
    # is actionable (`fw review-queue`'s READY TO CLOSE section), because
    # `fw task delegate` declines this shape (nothing deterministic to
    # convert — D-626 reaches nothing here) and an agent cannot close a
    # human-owned task directly.
    _um_cli="$FRAMEWORK_ROOT/lib/unclosable_misfiled.py"
    if [ -f "$_um_cli" ] && [ -d "$PROJECT_ROOT/.tasks/active" ]; then
        _um_facts=$(PROJECT_ROOT="$PROJECT_ROOT" PYTHONPATH="$FRAMEWORK_ROOT" \
                    python3 "$FRAMEWORK_ROOT/lib/run_module.py" lib.unclosable_misfiled scan --facts 2>/dev/null || true)
        if [ -n "$_um_facts" ]; then
            IFS=$'\t' read -r _um_count _um_ids <<< "$_um_facts"
            if [ "${_um_count:-0}" -gt 0 ] 2>/dev/null; then
                info "CTL-029: $_um_count of the above are unclosable-misfiled (owner:human, no Human criteria, all Agent ACs ticked) — see: bin/fw review-queue"
            fi
        fi
    fi
fi

# ============================================
# CTL-012: AC-drift detection (T-955, AC-side twin of CTL-028)
# Originally lived inside the oe-daily block (T-955); promoted by T-1883 to
# fire on `compliance || oe-daily` so the pre-push audit catches completed
# tasks with unchecked Agent ACs BEFORE the drift ships. Same detection-window
# class as CTL-028 (was: up to 24h via oe-daily cron); same prevention class
# (L-390 meta-lesson extended to the symmetric twin).
# ============================================
if should_run_section "compliance" || should_run_section "oe-daily"; then
    ac_fail=0
    if [ -n "$COMPLETED_SCAN" ]; then
        # T-2202: 3-class taxonomy.
        # - class=drift           → genuine CTL-012 (real outstanding AC)
        # - class=missing-decide  → CTL-012-MISSING-DECIDE (inception task flipped
        #                            to work-completed without running
        #                            `fw inception decide`; auto-tick never ran)
        # Prose-DEFERRED scope-cut markers are filtered upstream in the scanner.
        while IFS='|' read -r ac_class task_id ac_line; do
            [ -z "$task_id" ] && continue
            case "$ac_class" in
                missing-decide)
                    warn "CTL-012-MISSING-DECIDE: Inception task $task_id flipped without decide ceremony" \
                         "$ac_line" \
                         "Auto-tick markers present but ## Decision section empty — run: fw inception decide $task_id go|no-go|defer --rationale '...' OR backfill the Decision section manually then tick the auto-tick ACs"
                    ;;
                *)
                    warn "CTL-012: Completed task $task_id has unchecked AC" \
                         "$ac_line" \
                         "Review task completion — AC gate may have been bypassed"
                    ;;
            esac
            ac_fail=$((ac_fail + 1))
        done < <(echo "$COMPLETED_SCAN" | python3 -c "
import sys, json
data = json.load(sys.stdin)
for item in data.get('unchecked_ac', []):
    cls = item.get('class', 'drift')
    print(f\"{cls}|{item['id']}|{item['line']}\")
" 2>/dev/null)
    fi
    if [ "$ac_fail" -eq 0 ]; then
        completed_count=$(echo "$COMPLETED_SCAN" | python3 -c "import sys,json; print(json.load(sys.stdin).get('stats',{}).get('total',0))" 2>/dev/null || echo "")
        pass_over "$completed_count" "completed task(s)" "CTL-012: All completed tasks have checked ACs" \
             "" "completed-task-scan reported no completed tasks — the AC-coverage claim covered nothing"
    fi
fi

# ============================================
# DISCOVERY: Omission detection (T-239)
# D1 (episodic quality decay), D2 (human review queue aging),
# D8 (handover quality decay)
# ============================================
if should_run_section "discovery"; then
section_mark "discovery"
echo "=== DISCOVERY: OMISSION DETECTION ==="

# D1: Episodic Quality Decay (Score 25)
# Scan episodic files for [TODO] placeholders
ep_dir="$CONTEXT_DIR/episodic"
if [ -d "$ep_dir" ]; then
    d1_total=0
    d1_todo=0
    shopt -s nullglob
    for ep_file in "$ep_dir"/T-*.yaml; do
        [ -f "$ep_file" ] || continue
        [ "$(basename "$ep_file")" = "TEMPLATE.yaml" ] && continue
        d1_total=$((d1_total + 1))
        if grep -qE '^\s*#?\s*\[TODO|: "\[TODO|^- "\[TODO' "$ep_file" 2>/dev/null; then
            d1_todo=$((d1_todo + 1))
        fi
    done
    shopt -u nullglob

    if [ "$d1_total" -gt 0 ]; then
        d1_pct=$((d1_todo * 100 / d1_total))
        if [ "$d1_pct" -gt 50 ]; then
            fail "D1: Episodic quality — $d1_pct% have [TODO] placeholders ($d1_todo/$d1_total)" \
                 "More than half of episodic summaries are unfilled" \
                 "Enrich episodics: fw context generate-episodic T-XXX"
        elif [ "$d1_pct" -gt 20 ]; then
            warn "D1: Episodic quality — $d1_pct% have [TODO] placeholders ($d1_todo/$d1_total)" \
                 "$d1_todo episodic summaries need enrichment" \
                 "Enrich episodics: fw context generate-episodic T-XXX"
        else
            pass "D1: Episodic quality — $d1_pct% [TODO] ($d1_todo/$d1_total)"
        fi
    else
        pass "D1: No episodic files to check"
    fi
else
    pass "D1: No episodic directory"
fi

# D2: Human Review Queue Aging (Score 20) (T-955: uses single-pass scan)
# T-373: Tasks awaiting human review are NORMAL. Only escalate when forgotten (>30 days).
d2_info=0
d2_warn=0
d2_fail=0
d2_details=""
if [ -n "$ACTIVE_SCAN" ]; then
    while IFS='|' read -r t_id age_hours age_days; do
        [ -z "$t_id" ] && continue
        if [ "$age_hours" -ge 720 ]; then
            d2_fail=$((d2_fail + 1))
            d2_details="$d2_details $t_id(${age_days}d)"
        elif [ "$age_hours" -ge 336 ]; then
            d2_warn=$((d2_warn + 1))
            d2_details="$d2_details $t_id(${age_days}d)"
        else
            d2_info=$((d2_info + 1))
        fi
    done < <(echo "$ACTIVE_SCAN" | python3 -c "
import sys, json
data = json.load(sys.stdin)
for item in data['review_queue']['tasks']:
    print(f\"{item['id']}|{item['age_hours']}|{item['age_days']}\")
" 2>/dev/null)
fi

# shellcheck disable=SC2034 # d2_total available for debug/summary
d2_total=$((d2_info + d2_warn + d2_fail))
if [ "$d2_fail" -gt 0 ]; then
    fail "D2: Human review queue — $d2_fail task(s) waiting >30d:$d2_details" \
         "Tasks may be forgotten" \
         "Review with: fw task verify (lists unchecked Human ACs)"
elif [ "$d2_warn" -gt 0 ]; then
    warn "D2: Human review queue — $d2_warn task(s) waiting >14d:$d2_details" \
         "Aging review items" \
         "Review with: fw task verify"
elif [ "$d2_info" -gt 0 ]; then
    pass "D2: Human review queue — $d2_info task(s) awaiting human action (normal)"
else
    pass "D2: Human review queue — no pending items"
fi

# D8: Handover Quality Decay (Score 20)
# Scan LATEST.md for [TODO] strings + check archive for TODO rot (T-393)
HANDOVER_LATEST="$CONTEXT_DIR/handovers/LATEST.md"
if [ -f "$HANDOVER_LATEST" ]; then
    d8_todos=$(grep -c '\[TODO' "$HANDOVER_LATEST" 2>/dev/null || true)
    d8_todos=$(echo "$d8_todos" | tr -d '[:space:]')

    if [ "$d8_todos" -gt 3 ]; then
        fail "D8: Handover quality — LATEST.md has $d8_todos [TODO] sections" \
             "Handover is a stale skeleton" \
             "Fill handover: edit .context/handovers/LATEST.md or run fw handover"
    elif [ "$d8_todos" -gt 0 ]; then
        warn "D8: Handover quality — LATEST.md has $d8_todos [TODO] section(s)" \
             "Some handover sections are unfilled" \
             "Fill remaining [TODO] sections in LATEST.md"
    else
        pass "D8: Handover quality — no [TODO] in LATEST.md"
    fi

    # D8b: Check last 10 handovers for TODO rot (archive check, T-393)
    d8b_stale=0
    d8b_checked=0
    while IFS= read -r hf; do
        [ -n "$hf" ] || continue
        d8b_checked=$((d8b_checked + 1))
        hf_todos=$(grep -c '\[TODO' "$hf" 2>/dev/null || true)
        hf_todos=$(echo "$hf_todos" | tr -d '[:space:]')
        [ "${hf_todos:-0}" -gt 3 ] && d8b_stale=$((d8b_stale + 1))
    done < <(find "$CONTEXT_DIR/handovers" -maxdepth 1 -name 'S-*.md' -type f -print0 2>/dev/null | xargs -r -0 ls -t 2>/dev/null | head -10)
    if [ "$d8b_stale" -gt 5 ]; then
        fail "D8b: Handover archive rot — $d8b_stale/$d8b_checked recent handovers have unfilled [TODO]s" \
             "Auto-generated handovers are not being filled" \
             "Clean stale handovers or fix template to reduce [TODO] generation"
    elif [ "$d8b_stale" -gt 2 ]; then
        warn "D8b: Handover archive — $d8b_stale/$d8b_checked recent handovers have [TODO]s" \
             "Some auto-generated handovers were not filled" \
             "Review and fill recent handovers"
    elif [ "$d8b_checked" -gt 0 ]; then
        pass "D8b: Handover archive — $d8b_stale/$d8b_checked recent handovers have [TODO]s"
    fi
else
    grace_warn "D8: No LATEST.md handover file found" \
         "Missing handover file" \
         "Run: fw handover"
fi

# D10: Decision-Without-Dialogue (Score 15, T-248)
# Tasks with owner:human + inception/specification completed without human AC checks
d10_result=$(python3 << 'D10EOF'
import yaml, glob, os, re

PROJECT_ROOT = os.environ.get("PROJECT_ROOT", ".")
TASKS_DIR = os.path.join(PROJECT_ROOT, ".tasks", "completed")
from datetime import datetime, timedelta, timezone
cutoff = datetime.now(timezone.utc) - timedelta(days=30)

def parse_frontmatter(path):
    try:
        content = open(path).read()
        m = re.match(r'^---\n(.*?)\n---', content, re.DOTALL)
        if m:
            return yaml.safe_load(m.group(1)) or {}
    except Exception:
        pass
    return {}

def parse_ts(s):
    if not s or s == "null":
        return None
    try:
        ts = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        return ts
    except (ValueError, TypeError):
        return None

flagged = []
for f in glob.glob(os.path.join(TASKS_DIR, "T-*.md")):
    fm = parse_frontmatter(f)
    finished = parse_ts(fm.get("date_finished"))
    if not finished or finished < cutoff:
        continue
    owner = fm.get("owner", "")
    wtype = fm.get("workflow_type", "")
    if owner != "human" or wtype not in ("inception", "specification"):
        continue
    # Check if any Human AC section exists and has unchecked boxes
    content = open(f).read()
    # Look for ### Human section with all boxes checked
    human_section = re.search(r'### Human\n(.*?)(?=\n##|\Z)', content, re.DOTALL)
    if not human_section:
        continue  # no human ACs — fine
    human_text = human_section.group(1)
    # T-1889: strip HTML comment blocks before counting — template stubs include
    # example `- [ ] [REVIEW] ...` lines inside <!-- ... --> that previously
    # produced false-positive "Human ACs exist but none checked" flags
    # (origin: T-1455 false-positive during arc-grooming review). Same canonical
    # strip pattern as lib/inception.sh:517.
    human_text = re.sub(r'<!--.*?-->', '', human_text, flags=re.DOTALL)
    checked = human_text.count("[x]")
    unchecked = human_text.count("[ ]")
    if unchecked > 0 and checked == 0:
        # Human ACs exist but none checked — decision without dialogue
        tid = fm.get("id", "?")
        flagged.append(tid)

if flagged:
    shown = flagged[:5]
    print(f"WARN {len(flagged)} {' '.join(shown)}")
else:
    print("PASS 0")
D10EOF
)
d10_level=$(echo "$d10_result" | awk '{print $1}')
d10_count=$(echo "$d10_result" | awk '{print $2}')
d10_detail=$(echo "$d10_result" | cut -d' ' -f3-)
case "$d10_level" in
    WARN)
        warn "D10: Decision-without-dialogue — $d10_count task(s): $d10_detail" \
             "Human-owned inception/spec tasks completed without human AC verification" \
             "Review flagged tasks — human dialogue may have been skipped"
        ;;
    PASS)
        pass "D10: Decision-without-dialogue — none detected"
        ;;
    *)
        # T-3105: the old catch-all `*)` scored an EMPTY detector result as a
        # PASS. The detector's stdout is the only channel, so a python that
        # dies produces "" -> level "" -> the success arm. Did-not-run and
        # ran-clean must not share a branch.
        warn_unenumerable "the D10 decision-without-dialogue detector" \
             "D10: Decision-without-dialogue" \
             "the detector emitted no recognised level (got: '${d10_level:-<empty>}')" \
             "Re-run the D10 python block by hand and read its stderr"
        ;;
esac

# D11: Concerns Register Staleness (Score 15, T-248/T-397)
# Concerns in "watching" status for >30 days with no recent update
GAPS_FILE="$CONTEXT_DIR/project/concerns.yaml"
[ -f "$GAPS_FILE" ] || GAPS_FILE="$CONTEXT_DIR/project/gaps.yaml"
if [ -f "$GAPS_FILE" ]; then
    d11_result=$(python3 << D11EOF
import yaml
from datetime import datetime, timedelta, timezone

cutoff = datetime.now(timezone.utc) - timedelta(days=30)
gaps_file = "$GAPS_FILE"

try:
    with open(gaps_file) as f:
        data = yaml.safe_load(f)
    gaps = data.get("gaps", []) if data else []
except Exception:
    gaps = []

stale = []
for g in gaps:
    status = g.get("status", "")
    if status != "watching":
        continue
    opened = g.get("opened", "")
    try:
        ts = datetime.fromisoformat(str(opened).replace("Z", "+00:00"))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        if ts < cutoff:
            stale.append(g.get("id", "?"))
    except (ValueError, TypeError):
        pass

if stale:
    print(f"WARN {len(stale)} {' '.join(stale)}")
else:
    print("PASS 0")
D11EOF
)
    d11_level=$(echo "$d11_result" | awk '{print $1}')
    d11_count=$(echo "$d11_result" | awk '{print $2}')
    d11_detail=$(echo "$d11_result" | cut -d' ' -f3-)
    case "$d11_level" in
        WARN)
            warn "D11: Gap register staleness — $d11_count gap(s) watching >30d: $d11_detail" \
                 "Gaps in watching status for over 30 days" \
                 "Review: fw gaps — close or escalate stale gaps"
            ;;
        PASS)
            pass "D11: Gap register staleness — all gaps fresh"
            ;;
        *)
            # T-3105: the old catch-all `*)` scored an EMPTY detector result
            # as a PASS. The detector's stdout is the only channel, so a
            # python that dies produces "" -> level "" -> the success arm.
            # Did-not-run and ran-clean must not share a branch.
            warn_unenumerable "the D11 gap-register staleness detector" \
                 "D11: Gap register staleness" \
                 "the detector emitted no recognised level (got: '${d11_level:-<empty>}')" \
                 "Re-run the D11 python block by hand and read its stderr"
            ;;
    esac
else
    pass "D11: Gap register — no gaps file"
fi

echo ""
fi # end discovery

# ============================================
# DISCOVERY-TRENDS: Temporal trend detection (T-240)
# D4 (audit trend regression), D5 (task lifecycle anomalies),
# D3 (commit velocity anomalies), D7 (commit bunching)
# D6 (completion velocity trends), D9 (control drift), D12 (bypass growth)
# ============================================
if should_run_section "discovery-trends"; then
section_mark "discovery-trends"
echo "=== DISCOVERY: TREND DETECTION ==="

# D4: Audit Trend Regression (Score 20)
# Compare 7-entry rolling average of warn+fail counts against previous 7-entry window
METRICS_HISTORY="$CONTEXT_DIR/project/metrics-history.yaml"
if [ -f "$METRICS_HISTORY" ]; then
    d4_result=$(python3 << 'D4EOF'
import yaml, sys
from pathlib import Path

mf = sys.argv[1] if len(sys.argv) > 1 else ""
try:
    with open(mf or "$METRICS_HISTORY") as f:
        data = yaml.safe_load(f)
    entries = data.get("entries", [])
except Exception:
    entries = []

if len(entries) < 3:
    print("SKIP insufficient_data")
    sys.exit(0)

# Current window (last 7 or fewer)
window = min(7, len(entries))
current = entries[-window:]
cur_wf = [e.get("warn", 0) + e.get("fail", 0) for e in current]
cur_avg = sum(cur_wf) / len(cur_wf)

# Previous window
if len(entries) > window:
    prev_end = len(entries) - window
    prev_start = max(0, prev_end - window)
    previous = entries[prev_start:prev_end]
    prev_wf = [e.get("warn", 0) + e.get("fail", 0) for e in previous]
    prev_avg = sum(prev_wf) / len(prev_wf) if prev_wf else 0

    if prev_avg > 0:
        pct_change = ((cur_avg - prev_avg) / prev_avg) * 100
    else:
        pct_change = 100 if cur_avg > 0 else 0

    # Check for consecutive fails
    fail_streak = 0
    for e in reversed(entries):
        if e.get("fail", 0) > 0:
            fail_streak += 1
        else:
            break

    if fail_streak >= 3:
        print(f"FAIL streak={fail_streak} cur_avg={cur_avg:.1f} prev_avg={prev_avg:.1f}")
    elif pct_change > 50:
        print(f"WARN pct={pct_change:.0f} cur_avg={cur_avg:.1f} prev_avg={prev_avg:.1f}")
    else:
        print(f"PASS pct={pct_change:.0f} cur_avg={cur_avg:.1f} prev_avg={prev_avg:.1f}")
else:
    print(f"PASS single_window cur_avg={cur_avg:.1f}")
D4EOF
)
    d4_level=$(echo "$d4_result" | awk '{print $1}')
    case "$d4_level" in
        FAIL)
            fail "D4: Audit trend regression — $d4_result" \
                 "Consecutive audit failures detected" \
                 "Investigate recurring failures: fw audit"
            ;;
        WARN)
            warn "D4: Audit trend regression — warn+fail avg increased >50% ($d4_result)" \
                 "Audit health trending worse" \
                 "Review recent audit findings: fw audit"
            ;;
        SKIP)
            pass "D4: Audit trend — insufficient history (<3 entries)"
            ;;
        *)
            pass "D4: Audit trend — stable ($d4_result)"
            ;;
    esac
else
    pass "D4: Audit trend — no metrics history yet"
fi

# D5: Task Lifecycle Anomalies (Score 20)
# Detect recently completed tasks with suspiciously fast cycle times (last 30 days)
# Also detect active tasks stuck >7 days without completion
# Refined in T-249: filter by workflow_type, commit count, effective cycle time
d5_result=$(python3 << 'D5EOF'
import yaml, glob, os, re, subprocess
from datetime import datetime, timedelta, timezone

PROJECT_ROOT = os.environ.get("PROJECT_ROOT", ".")
TASKS_DIR = os.path.join(PROJECT_ROOT, ".tasks")
cutoff = datetime.now(timezone.utc) - timedelta(days=30)

# Workflow types expected to complete quickly — not anomalous
FAST_TYPES = {"test", "specification", "decommission"}

anomalies = []

def parse_frontmatter(path):
    """Extract YAML frontmatter from markdown task file."""
    try:
        content = open(path).read()
        m = re.match(r'^---\n(.*?)\n---', content, re.DOTALL)
        if m:
            return yaml.safe_load(m.group(1)) or {}
    except Exception:
        pass
    return {}

def parse_ts(s):
    if not s or s == "null":
        return None
    try:
        ts = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        return ts
    except (ValueError, TypeError):
        return None

def count_commits(tid):
    """Count git commits referencing this task ID."""
    try:
        r = subprocess.run(
            ["git", "log", "--oneline", f"--grep={tid}:"],
            capture_output=True, text=True, timeout=5,
            cwd=PROJECT_ROOT
        )
        return len(r.stdout.strip().split('\n')) if r.stdout.strip() else 0
    except Exception:
        return -1  # unknown

# Check completed tasks for suspiciously fast cycle times
for f in glob.glob(os.path.join(TASKS_DIR, "completed", "T-*.md")):
    fm = parse_frontmatter(f)
    finished = parse_ts(fm.get("date_finished"))
    if not finished or finished < cutoff:
        continue
    created = parse_ts(fm.get("created"))
    if not created:
        continue

    cycle_min = (finished - created).total_seconds() / 60
    owner = fm.get("owner", "?")
    wtype = fm.get("workflow_type", "?")
    tid = fm.get("id", "?")
    name = str(fm.get("name", ""))

    # Only flag human-owned tasks — agent tasks completing fast is normal
    if owner != "human":
        continue

    # Filter 1: skip workflow types expected to be fast
    if wtype in FAST_TYPES:
        continue

    # Filter 2: only flag fast tasks (< 5 min)
    if cycle_min >= 5:
        continue

    # Filter 3: skip tasks with 1+ commits (proves work was captured).
    # Retroactive workflow (work first, task created+closed) produces 1 commit
    # at completion time — legitimate, not an anomaly. Real concern is 0 commits
    # AND fast cycle: work-completed without any captured artifact (T-1263).
    commits = count_commits(tid)
    if commits >= 1:
        continue

    # Filter 4: skip administrative batch-evidence/batch-tick tasks (T-1262)
    if name.startswith("Batch-evidence") or name.startswith("Batch-tick"):
        continue

    # Remaining: human task, fast, 0-1 commits, non-trivial type — flag it
    anomalies.append(f"{tid}({cycle_min:.0f}min,{owner})")

def is_partial_complete(path, fm):
    """T-100122: partial-complete (T-193) is a VALID long-lived state — a
    human-owned task whose Agent ACs are all ticked and >=1 Human AC is
    unticked is awaiting operator review (surfaced via /approvals and
    fw review-queue), not stuck. Excluding it stops D5 re-flagging the
    whole review backlog as lifecycle anomalies every day (22 of the 29
    anomalies in the origin WARN were review-queue entries)."""
    if fm.get("owner") != "human":
        return False
    try:
        content = open(path).read()
    except Exception:
        return False
    body = re.sub(r'^---\n.*?\n---', '', content, count=1, flags=re.DOTALL)
    # T-5133 (832 T-724): strip HTML comments and match headings only at line start. The
    # template's Human help comment says "... moved to ### Agent and" mid-line, which opened
    # a second Agent block and counted the Human box as an unticked Agent AC.
    body = re.sub(r'<!--.*?-->', '', body, flags=re.DOTALL)
    # T-100189: headings may carry suffixes ("### Human (T-1679 split — ...)")
    # and tasks may hold multiple ### Agent sections — findall + merge, else
    # partial-completes with annotated headings re-flag as anomalies (T-1062).
    agent_blocks = re.findall(r'^### Agent[^\n]*\n(.*?)(?=\n### |\n## |\Z)', body, re.DOTALL | re.M)
    human_blocks = re.findall(r'^### Human[^\n]*\n(.*?)(?=\n### |\n## |\Z)', body, re.DOTALL | re.M)
    if not agent_blocks or not human_blocks:
        return False
    agent_text = "\n".join(agent_blocks)
    human_text = "\n".join(human_blocks)
    agent_ticked = len(re.findall(r'- \[x\]', agent_text, re.IGNORECASE))
    agent_unticked = len(re.findall(r'- \[ \]', agent_text))
    human_unticked = len(re.findall(r'- \[ \]', human_text))
    return agent_ticked > 0 and agent_unticked == 0 and human_unticked > 0

# Check active tasks stuck >7 days in started-work (not captured or work-completed)
for f in glob.glob(os.path.join(TASKS_DIR, "active", "T-*.md")):
    fm = parse_frontmatter(f)
    status = fm.get("status", "")
    if status not in ("started-work", "issues"):
        continue  # captured/work-completed are normal states for aging
    created = parse_ts(fm.get("created"))
    if not created:
        continue
    age_days = (datetime.now(timezone.utc) - created).days
    if age_days > 7:
        if is_partial_complete(f, fm):
            continue  # awaiting human review — tracked on /approvals, not an anomaly
        tid = fm.get("id", "?")
        anomalies.append(f"{tid}({age_days}d-active)")

if anomalies:
    # Cap output to 10 items for readability
    shown = anomalies[:10]
    extra = f" (+{len(anomalies)-10} more)" if len(anomalies) > 10 else ""
    print(f"WARN {len(anomalies)} {' '.join(shown)}{extra}")
else:
    print("PASS 0")
D5EOF
)
d5_level=$(echo "$d5_result" | awk '{print $1}')
d5_count=$(echo "$d5_result" | awk '{print $2}')
d5_detail=$(echo "$d5_result" | cut -d' ' -f3-)
case "$d5_level" in
    WARN)
        warn "D5: Task lifecycle — $d5_count anomaly(s): $d5_detail" \
             "Tasks with unusual cycle times detected" \
             "Review flagged tasks for process issues"
        ;;
    PASS)
        pass "D5: Task lifecycle — no anomalies"
        ;;
    *)
        # T-3105: the old catch-all `*)` scored an EMPTY detector result as a
        # PASS. The detector's stdout is the only channel, so a python that
        # dies produces "" -> level "" -> the success arm. Did-not-run and
        # ran-clean must not share a branch.
        warn_unenumerable "the D5 task-lifecycle detector" \
             "D5: Task lifecycle" \
             "the detector emitted no recognised level (got: '${d5_level:-<empty>}')" \
             "Re-run the D5 python block by hand and read its stderr"
        ;;
esac

# D13: Inception Limbo (Score 15, T-1490 / OBS-025)
# Inception tasks where the human decision is recorded but the workflow
# never reached completed/. Two classes — both now sweep-eligible:
#   A) status=work-completed + has Decision + Human AC unchecked
#      (T-1423 sweep ticks AC + moves to completed/ when all ACs check out)
#   B) status=started-work + has GO/NO-GO Decision + all ACs checked
#      (T-1514 sweep promotes started-work→work-completed in place, then
#       runs class A logic. Underlying root cause closed in T-1515:
#       do_inception_decide now propagates update-task.sh exit codes.)
d13_result=$(python3 << 'D13EOF'
import os, glob, re

PROJECT_ROOT = os.environ.get("PROJECT_ROOT", ".")
ACTIVE = os.path.join(PROJECT_ROOT, ".tasks", "active")

DECISION_RE = re.compile(r"^\*\*Decision\*\*:\s*(GO|NO-GO|DEFER)", re.MULTILINE)
HUMAN_HEADER_RE = re.compile(r"^### Human\b", re.MULTILINE)
NEXT_HEADER_RE = re.compile(r"^## ", re.MULTILINE)
UNCHECKED_RE = re.compile(r"^\s*- \[ \]", re.MULTILINE)

def fm_field(text, name):
    m = re.search(rf"^{name}:\s*(\S.*?)\s*$", text, re.MULTILINE)
    return m.group(1).strip() if m else ""

def section(text, header_re):
    m = header_re.search(text)
    if not m:
        return ""
    rest = text[m.end():]
    n = NEXT_HEADER_RE.search(rest)
    return rest[: n.start()] if n else rest

def count_unchecked(text, header_re):
    sec = section(text, header_re)
    return len(UNCHECKED_RE.findall(sec))

class_a = []  # work-completed but Human AC unticked
class_b = []  # started-work but all ACs ticked + decision recorded

for f in sorted(glob.glob(os.path.join(ACTIVE, "T-*.md"))):
    try:
        text = open(f).read()
    except OSError:
        continue
    if fm_field(text, "workflow_type") != "inception":
        continue
    status = fm_field(text, "status")
    if not DECISION_RE.search(text):
        continue
    tid = fm_field(text, "id")
    human_unchecked = count_unchecked(text, HUMAN_HEADER_RE)
    if status == "work-completed" and human_unchecked > 0:
        class_a.append(f"{tid}(A:{human_unchecked}hu)")
    elif status == "started-work" and human_unchecked == 0:
        class_b.append(f"{tid}(B)")

total = len(class_a) + len(class_b)
if total == 0:
    print("PASS 0")
else:
    parts = class_a + class_b
    shown = parts[:8]
    extra = f" (+{total-8} more)" if total > 8 else ""
    a_n, b_n = len(class_a), len(class_b)
    print(f"WARN {total} A={a_n}/B={b_n} {' '.join(shown)}{extra}")
D13EOF
)
d13_level=$(echo "$d13_result" | awk '{print $1}')
d13_count=$(echo "$d13_result" | awk '{print $2}')
d13_detail=$(echo "$d13_result" | cut -d' ' -f3-)
case "$d13_level" in
    WARN)
        warn "D13: Inception limbo — $d13_count task(s): $d13_detail" \
             "Decision recorded but workflow stuck in active/" \
             "Recover both classes with: bin/fw inception sweep (T-1514)"
        ;;
    PASS)
        pass "D13: Inception limbo — no stuck inceptions"
        ;;
    *)
        # T-3105: the old catch-all `*)` scored an EMPTY detector result as a
        # PASS. The detector's stdout is the only channel, so a python that
        # dies produces "" -> level "" -> the success arm. Did-not-run and
        # ran-clean must not share a branch.
        warn_unenumerable "the D13 inception-limbo detector" \
             "D13: Inception limbo" \
             "the detector emitted no recognised level (got: '${d13_level:-<empty>}')" \
             "Re-run the D13 python block by hand and read its stderr"
        ;;
esac

# D3: Commit Velocity Anomalies (Score 16)
# Compare daily commit count against 7-day moving average
d3_result=$(python3 << 'D3EOF'
import subprocess, sys
from datetime import datetime, timedelta, timezone
from collections import Counter

try:
    r = subprocess.run(
        ["git", "log", "--format=%aI", "--since=14 days ago"],
        capture_output=True, text=True, timeout=10,
    )
    if r.returncode != 0 or not r.stdout.strip():
        print("SKIP no_data")
        sys.exit(0)

    # Count commits per day
    daily = Counter()
    for line in r.stdout.strip().split("\n"):
        if not line.strip():
            continue
        try:
            dt = datetime.fromisoformat(line.strip())
            daily[dt.strftime("%Y-%m-%d")] += 1
        except (ValueError, TypeError):
            pass

    if len(daily) < 3:
        print("SKIP insufficient_days")
        sys.exit(0)

    # Sort by date
    dates = sorted(daily.keys())
    today = datetime.now().strftime("%Y-%m-%d")
    today_count = daily.get(today, 0)

    # 7-day average (excluding today)
    past_dates = [d for d in dates if d != today][-7:]
    if not past_dates:
        print(f"PASS today={today_count}")
        sys.exit(0)

    avg = sum(daily[d] for d in past_dates) / len(past_dates)

    if avg > 0:
        ratio = today_count / avg
        # T-100123: "today" is a partial day — compare the drop side against
        # the prorated expectation (avg * fraction-of-day-elapsed), not the
        # full-day average. An audit run at 01:02 with avg=55 fired WARN on
        # 5 commits (ratio 0.09) despite being ~2x ahead of pace. Spike side
        # keeps the full-day average (a spike only grows as the day goes on).
        # Skip the drop check in the first 6h — even prorated, commit
        # patterns are too lumpy for a meaningful drop signal that early.
        now = datetime.now()
        day_frac = (now.hour * 3600 + now.minute * 60 + now.second) / 86400.0
        expected = avg * day_frac
        if ratio > 2:
            print(f"WARN spike today={today_count} avg={avg:.0f} ratio={ratio:.1f}x")
        elif day_frac >= 0.25 and expected > 0 and today_count > 0 and (today_count / expected) < 0.3:
            print(f"WARN drop today={today_count} expected_by_now={expected:.0f} avg={avg:.0f} ratio={today_count / expected:.1f}x")
        else:
            print(f"PASS today={today_count} avg={avg:.0f} ratio={ratio:.1f}x")
    else:
        print(f"PASS today={today_count} avg=0")

except Exception as e:
    print(f"SKIP error={e}")
D3EOF
)
d3_level=$(echo "$d3_result" | awk '{print $1}')
case "$d3_level" in
    WARN)
        warn "D3: Commit velocity — $d3_result" \
             "Unusual commit rate detected" \
             "Check if velocity reflects budget pressure or unusual activity"
        ;;
    SKIP)
        pass "D3: Commit velocity — insufficient data"
        ;;
    *)
        pass "D3: Commit velocity — normal ($d3_result)"
        ;;
esac

# D7: Commit Bunching (Score 16)
# Detect 5+ commits within any 10-minute window in the last 24h
d7_result=$(python3 << 'D7EOF'
import subprocess, sys
from datetime import datetime, timedelta, timezone

try:
    r = subprocess.run(
        ["git", "log", "--format=%aI", "--since=24 hours ago"],
        capture_output=True, text=True, timeout=10,
    )
    if r.returncode != 0 or not r.stdout.strip():
        print("PASS no_recent_commits")
        sys.exit(0)

    timestamps = []
    for line in r.stdout.strip().split("\n"):
        if not line.strip():
            continue
        try:
            timestamps.append(datetime.fromisoformat(line.strip()))
        except (ValueError, TypeError):
            pass

    timestamps.sort()

    if len(timestamps) < 5:
        print(f"PASS {len(timestamps)}_commits_24h")
        sys.exit(0)

    # Sliding window: check every 10-min window
    bunches = 0
    for i in range(len(timestamps)):
        window_end = timestamps[i] + timedelta(minutes=10)
        count = sum(1 for t in timestamps[i:] if t <= window_end)
        if count >= 5:
            bunches += 1
            # Skip ahead to avoid counting overlapping windows
            break

    if bunches > 0:
        print(f"INFO {bunches}_bunch(es) {len(timestamps)}_commits_24h")
    else:
        print(f"PASS {len(timestamps)}_commits_24h_no_bunching")

except Exception as e:
    print(f"PASS error={e}")
D7EOF
)
d7_level=$(echo "$d7_result" | awk '{print $1}')
case "$d7_level" in
    INFO)
        # INFO level — just report, don't warn
        pass "D7: Commit bunching — detected ($d7_result)"
        ;;
    *)
        pass "D7: Commit bunching — none ($d7_result)"
        ;;
esac

# D6: Completion Velocity Trends (Score 15, T-248)
# Detect sustained drops in task completion rate (7-day rolling average)
# T-5421 (050 item 2): computed in lib/completion_velocity.py, which also counts
# partial-complete tasks (work-completed, still in active/ awaiting human review).
d6_result=$(python3 "$FRAMEWORK_ROOT/lib/completion_velocity.py" "$PROJECT_ROOT" 2>/dev/null || echo "PASS could_not_compute")
d6_level=$(echo "$d6_result" | awk '{print $1}')
case "$d6_level" in
    WARN)
        d6_detail=$(echo "$d6_result" | cut -d' ' -f2-)
        warn "D6: Completion velocity — sustained drop ($d6_detail)" \
             "Task completion rate dropped >70% vs prior week" \
             "Check for blockers or process issues slowing work"
        ;;
    *)
        pass "D6: Completion velocity — normal ($d6_result)"
        ;;
esac

# D12: Bypass Log Growth (Score 12, T-248)
# Track --no-verify usage and bypass log entries
# T-4656: the path every writer uses (agents/git/lib/common.sh, check-tier0.sh,
# lib/tier0_action.py) and CTL-010 reads. It used to read
# .context/project/bypass-log.yaml, which nothing writes, so D12 reported
# "no log file" forever.
BYPASS_LOG="$CONTEXT_DIR/bypass-log.yaml"
if [ -f "$BYPASS_LOG" ]; then
    d12_result=$(python3 << D12EOF
import yaml
from datetime import datetime, timedelta, timezone

bypass_file = "$BYPASS_LOG"
now = datetime.now(timezone.utc)
cutoff_7d = now - timedelta(days=7)

try:
    with open(bypass_file) as f:
        data = yaml.safe_load(f)
    entries = data.get("bypasses", []) if data else []
except Exception:
    entries = []

# T-4656: the Tier-0 gate logs each human-approved fw inception decide with
# risk "INCEPTION DECISION: ..." (check-tier0.sh). That is the sanctioned way to
# record a GO/NO-GO, not a bypass. A forced decide ("FW FORCE: ...") still counts.
entries = [e for e in (entries or []) if isinstance(e, dict)
           and not str(e.get("risk", "")).startswith("INCEPTION DECISION")]

recent = 0
for e in entries:
    ts = e.get("timestamp", "")
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        if dt >= cutoff_7d:
            recent += 1
    except (ValueError, TypeError):
        pass

total = len(entries)
if recent >= 5:
    print(f"WARN {recent} recent_7d total={total}")
elif recent > 0:
    print(f"INFO {recent} recent_7d total={total}")
else:
    print(f"PASS total={total}")
D12EOF
)
    d12_level=$(echo "$d12_result" | awk '{print $1}')
    case "$d12_level" in
        WARN)
            d12_detail=$(echo "$d12_result" | cut -d' ' -f2-)
            warn "D12: Bypass log growth — $d12_detail bypasses in last 7 days" \
                 "Elevated bypass rate may indicate enforcement friction" \
                 "Review bypass reasons: fw git log --bypasses"
            ;;
        *)
            pass "D12: Bypass log — normal ($d12_result)"
            ;;
    esac
else
    pass "D12: Bypass log — no log file"
fi

# D9: Control Effectiveness Drift (Score 9, T-248)
# Detect controls that never fire or always fire across recent audits
d9_result=$(python3 << 'D9EOF'
import yaml, glob, os, re
from collections import Counter

PROJECT_ROOT = os.environ.get("PROJECT_ROOT", ".")
AUDITS_DIR = os.path.join(PROJECT_ROOT, ".context", "audits", "cron")

# Read last 10 cron audits
audit_files = sorted(glob.glob(os.path.join(AUDITS_DIR, "*.yaml")))[-10:]
if len(audit_files) < 3:
    print("PASS insufficient_audits")
else:
    # Count warn/fail per check across audits
    warn_counts = Counter()
    total_audits = len(audit_files)
    for af in audit_files:
        try:
            with open(af) as f:
                data = yaml.safe_load(f)
            checks = data.get("checks", []) if data else []
            for check in checks:
                if check.get("level") in ("warn", "fail"):
                    warn_counts[check.get("check", "?")] += 1
        except Exception:
            pass

    # Find controls that ALWAYS fire (warn/fail in every audit)
    always_fire = [k for k, v in warn_counts.items() if v >= total_audits and total_audits >= 3]
    if always_fire:
        print(f"INFO {len(always_fire)} always-fire: {' '.join(always_fire[:3])}")
    else:
        print(f"PASS {total_audits}_audits_checked")
D9EOF
)
d9_level=$(echo "$d9_result" | awk '{print $1}')
case "$d9_level" in
    INFO)
        d9_detail=$(echo "$d9_result" | cut -d' ' -f2-)
        pass "D9: Control drift — $d9_detail"
        ;;
    *)
        pass "D9: Control drift — normal ($d9_result)"
        ;;
esac

echo ""

# D14: Empty Recommendation in inception tasks (T-1497)
# Pickup-created inceptions land in the "Awaiting Decision" queue with
# HTML-comment-only Recommendation sections. The do_inception_decide gate
# (lib/inception.sh + lib/task-audit.sh:audit_inception_recommendation)
# now blocks decide-time, but capturing the pre-decide state in the audit
# trail makes the regression visible BEFORE someone tries to decide.
d14_result=$(python3 << 'D14EOF'
import os, re, glob

PROJECT_ROOT = os.environ.get("PROJECT_ROOT", ".")
ACTIVE_DIR = os.path.join(PROJECT_ROOT, ".tasks", "active")

def has_substantive_recommendation(text):
    # Locate ## Recommendation section body (until next ## heading)
    # T-1528: H2+ terminator (L-293) — prevents Updates entries with literal
    # `**Recommendation:**` text from false-positiving the substantive check.
    m = re.search(r'^## Recommendation\s*$(.*?)(?=^#{2,} |\Z)', text, re.MULTILINE | re.DOTALL)
    if not m:
        return True  # no section = different audit concern, not ours
    body = m.group(1)
    # Strip multi-line HTML comments
    body = re.sub(r'<!--.*?-->', '', body, flags=re.DOTALL)
    # T-1510: accept bulleted (`- **Recommendation:**` / `* **Recommendation:**`)
    # AND plain (`**Recommendation:**`) forms. Original \s* pattern only
    # allowed whitespace before the bold marker, so older inception tasks that
    # authored the recommendation as a list item (T-844, T-705) were
    # false-positived as empty.
    return bool(re.search(r'^\s*[-*]?\s*\*\*Recommendation:\*\*\s*\S', body, re.MULTILINE))

empty = []
for f in glob.glob(os.path.join(ACTIVE_DIR, "T-*.md")):
    try:
        with open(f) as fh:
            text = fh.read()
    except Exception:
        continue
    if "workflow_type: inception" not in text:
        continue
    # Only flag tasks where someone could try to decide (started-work or captured)
    fm = re.match(r'^---\n(.*?)\n---', text, re.DOTALL)
    if fm:
        status_m = re.search(r'^status:\s*(\S+)', fm.group(1), re.MULTILINE)
        if status_m and status_m.group(1) not in ("started-work", "captured"):
            continue
    if not has_substantive_recommendation(text):
        empty.append(os.path.basename(f).split("-")[0] + "-" + os.path.basename(f).split("-")[1])

if empty:
    # Cap output length so a long list doesn't blow up the audit yaml
    sample = " ".join(empty[:5])
    suffix = f" (+{len(empty)-5} more)" if len(empty) > 5 else ""
    print(f"WARN {len(empty)}_empty: {sample}{suffix}")
else:
    print("PASS no_empty_recommendations")
D14EOF
)
d14_level=$(echo "$d14_result" | awk '{print $1}')
case "$d14_level" in
    WARN)
        d14_detail=$(echo "$d14_result" | cut -d' ' -f2-)
        warn "D14: Empty inception Recommendation — $d14_detail" \
             "Inception tasks await decision with HTML-comment-only Recommendation" \
             "Fill ## Recommendation block with **Recommendation:** + rationale before decide"
        ;;
    *)
        pass "D14: Empty inception Recommendation — none ($d14_result)"
        ;;
esac

# D14b (T-3896, G-108): pending inceptions the decide gate would refuse. Asks the
# SAME shared predicate the gate, /approvals and /inception use
# (lib/inception-readiness.sh inception_handoff_blockers), so "what the queue
# offers" and "what the gate records" cannot drift apart unseen again. These
# are the agent's to finish; the pages show them as "not ready", without a GO.
d14b_list=""
d14b_n=0
if source "$FRAMEWORK_ROOT/lib/inception-readiness.sh" 2>/dev/null \
   && command -v inception_handoff_blockers >/dev/null 2>&1; then
    source "$FRAMEWORK_ROOT/lib/task-audit.sh" 2>/dev/null || true
    for _f in "$PROJECT_ROOT"/.tasks/active/T-*.md; do
        [ -f "$_f" ] || continue
        grep -qE '^workflow_type:[[:space:]]*inception' "$_f" || continue
        # decided already (a **Decision**: line with a value) → not pending
        grep -qE '^\*\*Decision(\*\*:|:\*\*)[[:space:]]*[A-Za-z]' "$_f" && continue
        _b=$(inception_handoff_blockers "$_f")
        if [ -n "$_b" ]; then
            d14b_n=$((d14b_n + 1))
            _id=$(basename "$_f" | cut -d- -f1-2)
            d14b_list="$d14b_list $_id($(printf '%s\n' "$_b" | grep -c .))"
        fi
    done
    if [ "$d14b_n" -gt 0 ]; then
        warn "D14b: $d14b_n pending inception(s) not decision-ready:$d14b_list" \
             "Each has blockers the decide gate would refuse (undisposed IW questions or an empty recommendation); /approvals shows them as 'not ready', without a GO" \
             "Agent work: give every IW a disposition (answered|deferred|dissolved) plus rationale, or do the research the inception exists for — never hand an unready inception to the operator (G-108)"
    else
        pass "D14b: every pending inception is decision-ready"
    fi
else
    warn "D14b: decision-readiness could NOT be checked — lib/inception-readiness.sh did not load" \
         "A missing predicate must not read as 'all ready'" \
         "Investigate $FRAMEWORK_ROOT/lib/inception-readiness.sh"
fi

# D15: Inception limbo state (T-1511, OBS-025)
# Inceptions with status=started-work, owner=human, all Human ACs ticked,
# but no **Decision**: line in the body. Operator checked the AC boxes
# intending to complete, then forgot to run `fw inception decide`. The
# task stays in active/ as a ghost — D5 anomaly only fires on age, so
# the bug is invisible until tasks rot. Excludes DEFER decisions
# (intentional keep-active).
d15_result=$(python3 << 'D15EOF'
import os, re, glob
PROJECT_ROOT = os.environ.get("PROJECT_ROOT", ".")
ACTIVE_DIR = os.path.join(PROJECT_ROOT, ".tasks", "active")

def is_limbo(text):
    fm = re.match(r'^---\n(.*?)\n---', text, re.DOTALL)
    if not fm:
        return False
    front = fm.group(1)
    if "workflow_type: inception" not in front:
        return False
    status_m = re.search(r'^status:\s*(\S+)', front, re.MULTILINE)
    owner_m = re.search(r'^owner:\s*(\S+)', front, re.MULTILINE)
    if not status_m or status_m.group(1) != "started-work":
        return False
    if not owner_m or owner_m.group(1) != "human":
        return False
    # Decision check — any **Decision**: line means not in limbo
    if re.search(r'^\*\*Decision\*\*:\s*\S', text, re.MULTILINE):
        return False
    # Human ACs — find ### Human section and check for unchecked items
    human_m = re.search(r'^### Human\s*$(.*?)(?=^### |^## |\Z)', text, re.MULTILINE | re.DOTALL)
    if not human_m:
        return False  # no Human section = different shape, not our concern
    human_body = human_m.group(1)
    # Strip HTML comments so commented-out templates don't count
    human_body = re.sub(r'<!--.*?-->', '', human_body, flags=re.DOTALL)
    unchecked = len(re.findall(r'^- \[ \]', human_body, re.MULTILINE))
    checked = len(re.findall(r'^- \[x\]', human_body, re.MULTILINE | re.IGNORECASE))
    # Limbo only when there ARE Human ACs AND none are unchecked
    return checked > 0 and unchecked == 0

limbo = []
for f in glob.glob(os.path.join(ACTIVE_DIR, "T-*.md")):
    try:
        with open(f) as fh:
            text = fh.read()
    except Exception:
        continue
    if is_limbo(text):
        bn = os.path.basename(f)
        # T-XXXX-slug.md → T-XXXX
        m = re.match(r'^(T-\d+)', bn)
        if m:
            limbo.append(m.group(1))

if limbo:
    sample = " ".join(limbo[:5])
    suffix = f" (+{len(limbo)-5} more)" if len(limbo) > 5 else ""
    print(f"WARN {len(limbo)}_limbo: {sample}{suffix}")
else:
    print("PASS no_limbo")
D15EOF
)
d15_level=$(echo "$d15_result" | awk '{print $1}')
case "$d15_level" in
    WARN)
        d15_detail=$(echo "$d15_result" | cut -d' ' -f2-)
        warn "D15: Inception limbo state — $d15_detail" \
             "Inception with all Human ACs ticked but no decision recorded — operator forgot to run fw inception decide" \
             "Run: fw inception decide T-XXX go|no-go|defer --rationale '...'"
        ;;
    PASS)
        pass "D15: Inception limbo state — none ($d15_result)"
        ;;
    *)
        # T-3105: the old catch-all `*)` scored an EMPTY detector result as a
        # PASS. The detector's stdout is the only channel, so a python that
        # dies produces "" -> level "" -> the success arm. Did-not-run and
        # ran-clean must not share a branch.
        warn_unenumerable "the D15 inception-limbo-state detector" \
             "D15: Inception limbo state" \
             "the detector emitted no recognised level (got: '${d15_level:-<empty>}')" \
             "Re-run the D15 python block by hand and read its stderr"
        ;;
esac

echo ""
fi # end discovery-trends

# ============================================
# OE-WEEKLY: Controls checked once per week (T-195)
# CTL-016
# ============================================
if should_run_section "oe-weekly"; then
section_mark "oe-weekly"
echo "=== OE-WEEKLY: WEEKLY CONTROL CHECKS ==="

# CTL-016 OE: Hypothesis Debugging — healing patterns resolved with mitigation
PATTERNS_FILE="$CONTEXT_DIR/project/patterns.yaml"
if [ -f "$PATTERNS_FILE" ]; then
    # T-5783: failure patterns carry `id:` (no `type:`), so the old "^  - type:"
    # grep counted 0 here for its whole life. Parse the YAML and count the
    # failure_patterns entries and those with a mitigation.
    _t5783_pc=$(python3 -c 'import sys,yaml
d=yaml.safe_load(open(sys.argv[1])) or {}
fp=[i for i in (d.get("failure_patterns") or []) if isinstance(i,dict)] if isinstance(d,dict) else []
print(len(fp), sum(1 for i in fp if i.get("mitigation")))' "$PATTERNS_FILE" 2>/dev/null) \
        || { warn "Patterns store unreadable: $PATTERNS_FILE" "YAML parse failed" "Fix the YAML"; _t5783_pc="0 0"; }
    total_patterns=${_t5783_pc% *}
    with_mitigation=${_t5783_pc#* }
    if [ "$total_patterns" -gt 0 ]; then
        ratio=$(( with_mitigation * 100 / total_patterns ))
        if [ "$ratio" -ge 80 ]; then
            pass "CTL-016: ${ratio}% of failure patterns have mitigations ($with_mitigation/$total_patterns)"
        else
            warn "CTL-016: Only ${ratio}% of failure patterns have mitigations ($with_mitigation/$total_patterns)" \
                 "Failure patterns without recorded resolutions" \
                 "Run: fw healing patterns — review unmitigated patterns"
        fi
    else
        pass "CTL-016: No failure patterns recorded"
    fi
else
    pass "CTL-016: No patterns file (first run or clean project)"
fi

echo ""
fi # end oe-weekly

# ============================================
# DEPLOYMENT: Pre-deploy quality gates (T-275)
# Only runs when explicitly requested (--section deployment)
# Not included in default full audit or pre-push checks
# ============================================
if [ -n "$SECTIONS" ] && should_run_section "deployment"; then
section_mark "deployment"
echo "=== DEPLOYMENT CHECKS ==="

# Check active task exists (must deploy under a task)
FOCUS_FILE="$CONTEXT_DIR/working/focus.yaml"
if [ -f "$FOCUS_FILE" ]; then
    FOCUS_TASK=$(grep -E '^(task_id|current_task):' "$FOCUS_FILE" 2>/dev/null | head -1 | awk '{print $2}' | tr -d '"')
    if [ -n "$FOCUS_TASK" ] && [ "$FOCUS_TASK" != "null" ]; then
        pass "Deploy gate: Active task $FOCUS_TASK"
    else
        fail "Deploy gate: No active task — set focus before deploying" \
             "focus.yaml has no task_id" \
             "Run: fw context focus T-XXX"
    fi
else
    fail "Deploy gate: No focus file — initialize session first" \
         "$FOCUS_FILE not found" \
         "Run: fw context init && fw context focus T-XXX"
fi

# Check git is clean (no uncommitted changes to source files)
DIRTY_SRC=$(cd "$PROJECT_ROOT" && git diff --name-only HEAD -- '*.py' '*.sh' '*.yml' '*.yaml' 'Dockerfile' 2>/dev/null | wc -l | tr -d ' ')
if [ "$DIRTY_SRC" = "0" ]; then
    pass "Deploy gate: Git clean (source files)"
else
    fail "Deploy gate: $DIRTY_SRC uncommitted source file(s)" \
         "$(cd "$PROJECT_ROOT" && git diff --name-only HEAD -- '*.py' '*.sh' '*.yml' '*.yaml' 'Dockerfile' 2>/dev/null | head -3)" \
         "Run: fw git commit -m 'T-XXX: pre-deploy commit'"
fi

# Check HEAD commit has task reference (traceability)
HEAD_MSG=$(cd "$PROJECT_ROOT" && git log -1 --format='%s' 2>/dev/null)
if echo "$HEAD_MSG" | grep -qE '^T-[0-9]+:'; then
    pass "Deploy gate: HEAD commit has task reference"
else
    warn "Deploy gate: HEAD commit lacks T-XXX reference" \
         "HEAD: $HEAD_MSG" \
         "Commit with task prefix: fw git commit -m 'T-XXX: ...'"
fi

# Check deployment files exist
for deploy_file in Dockerfile deploy/docker-compose.swarm.yml deploy/traefik-routes.yml; do
    if [ -f "$PROJECT_ROOT/$deploy_file" ]; then
        pass "Deploy gate: $deploy_file exists"
    else
        fail "Deploy gate: $deploy_file missing" \
             "$deploy_file not found in project root" \
             "Run: fw deploy scaffold --app <name> --pattern swarm --port-prod <N> --port-dev <N>"
    fi
done

# Check health endpoint responds (if server is running)
# F9 (T-2445): gate the health pass on the identity-verified resolver. A bare
# `|| echo http://localhost:PORT` fallback re-points at a FOREIGN service holding
# the default port and curls its /health (any server answers 200) → false pass.
# _watchtower_url returns non-zero when no Watchtower of OURS is reachable (T-1803).
if ! _wt_url=$(_watchtower_url 2>/dev/null); then
    _wt_url=""
fi
_wt_port=$(echo "$_wt_url" | grep -oP ':\K\d+$' || echo "3000")
if [ -n "$_wt_url" ] && curl -sf --max-time 3 "${_wt_url}/health" >/dev/null 2>&1; then
    pass "Deploy gate: Health endpoint responds on :${_wt_port}"
elif curl -sf --max-time 3 http://localhost:5050/health >/dev/null 2>&1; then
    pass "Deploy gate: Health endpoint responds on :5050"
else
    warn "Deploy gate: Health endpoint not reachable" \
         "Neither :${_wt_port} nor :5050 /health responded" \
         "Start server: fw serve (or check if health endpoint exists)"
fi

echo ""
fi # end deployment

# ============================================
# ORCHESTRATOR ARC CHECKS (T-1646 — drift defense for MCP-tool task_id enforcement)
# Origin: T-1641 W10. Probes /opt/termlink, classifies MCP tools, surfaces drift.
# ============================================
if should_run_section "orchestrator"; then
section_mark "orchestrator"
echo "=== ORCHESTRATOR ARC CHECKS ==="

ORCH_SCRIPT="$FRAMEWORK_ROOT/agents/audit/orchestrator-mcp-scan.sh"
ORCH_LATEST="$CONTEXT_DIR/audits/orchestrator-LATEST.yaml"

# T-2384: precondition is existence, not +x. The script is invoked via `bash`
# (line ~4511 below), so the executable bit is never required at runtime — the
# repo convention is non-+x agent scripts run via `bash`/sourced (30+ siblings),
# and the test (test_orchestrator_mcp_classify.py) only read_text()s it. The
# prior `[ ! -x ]` check was stricter than the invocation, so it WARNed on a
# git mode of 100644 that nothing actually breaks on. Relaxing to `[ ! -f ]`
# fixes the check/invocation mismatch at the root and is recurrence-proof
# (a `chmod +x` would re-fire this WARN on the next mode-strip).
if [ ! -f "$ORCH_SCRIPT" ]; then
    warn "Orchestrator scan: $ORCH_SCRIPT not found" \
         "$ORCH_SCRIPT missing" \
         "Restore the file (invoked via 'bash', +x not required)"
elif ! [ -d "${FW_TERMLINK_REPO:-/opt/termlink}/crates/termlink-mcp/src" ] && ! command -v termlink >/dev/null 2>&1; then
    info "Orchestrator scan: skipped — TermLink repo unreachable on this host"
else
    # T-2260 / arc-010 Slice 1B: capture orchestrator exit but always continue
    # to the framework-mcp summary block below — both legs share one scan but
    # each leg has its own pass/warn/fail surface line.
    bash "$ORCH_SCRIPT" >/dev/null 2>&1
    ORCH_EXIT_CAPTURED=$?
    if [ "$ORCH_EXIT_CAPTURED" = "0" ]; then
        ORCH_STATUS=$(grep -oE '^status: [a-z]+' "$ORCH_LATEST" 2>/dev/null | awk '{print $2}')
        ORCH_GATED=$(grep -oE '^gated_current: [0-9]+' "$ORCH_LATEST" 2>/dev/null | awk '{print $2}')
        ORCH_TOTAL=$(grep -oE '^current_count: [0-9]+' "$ORCH_LATEST" 2>/dev/null | awk '{print $2}')
        pass "Orchestrator-arc MCP scan: $ORCH_STATUS — $ORCH_GATED/$ORCH_TOTAL tools gated"
    else
        if [ "$ORCH_EXIT_CAPTURED" = "1" ]; then
            # T-5423 (050 item 5): one WARN per warning class, each with its own
            # evidence. The list is YAML with wrapped entries; `awk | head -1` took a
            # fragment of the first entry and paired the tag-format title (T-1649)
            # with tool-classification evidence.
            while IFS=$'\t' read -r _ow_title _ow_evidence _ow_fix; do
                [ -n "$_ow_title" ] || continue
                warn "$_ow_title" "$_ow_evidence" "$_ow_fix"
            done < <(python3 "$FRAMEWORK_ROOT/lib/orchestrator_warnings.py" "$ORCH_LATEST" 2>/dev/null)
        elif [ "$ORCH_EXIT_CAPTURED" = "2" ]; then
            ORCH_ERRS=$(awk '/^errors:/{flag=1; next} /^[a-z]/{flag=0} flag' "$ORCH_LATEST" 2>/dev/null | head -1 | sed 's/^- //')
            fail "Orchestrator-arc MCP scan: regression — gated tool lost its check_task_governance" \
                 "${ORCH_ERRS:-see $ORCH_LATEST}" \
                 "Restore the gate or update baseline if removal was intentional (commit body must explain)"
        elif [ "$ORCH_EXIT_CAPTURED" = "3" ]; then
            # T-2647 (832 G-001/F2): first-run condition — baseline state never
            # established on this install (fresh consumer; .context is excluded
            # from the vendor payload by design). INFO, not FAIL: nothing to
            # diff against is not a regression.
            info "Orchestrator-arc MCP scan: no baseline on this install yet — drift scan skipped (seed from a framework checkout's .context/audits/ to enable)"
        else
            warn "Orchestrator-arc MCP scan: probe failed (exit $ORCH_EXIT_CAPTURED)" \
                 "Cannot reach /opt/termlink via direct read or termlink interact" \
                 "Check FW_TERMLINK_REPO and TermLink session availability"
        fi
    fi

    # T-2260 / arc-010 Slice 1B (OR-2): surface the parallel framework-mcp leg
    # status. Always emitted (independent of orchestrator-leg exit code) — both
    # legs share one scan but each has its own pass/warn/fail surface line.
    if [ -f "$ORCH_LATEST" ]; then
        FW_MCP_LINE=$(python3 -c "
import yaml
d = yaml.safe_load(open('$ORCH_LATEST'))
ff = d.get('framework_findings') or {}
s = ff.get('status', 'missing')
gc = ff.get('gated_current', 0)
cc = ff.get('current_count', 0)
mp = 'present' if ff.get('manifest_present') else 'absent'
print(f'{s}|{gc}|{cc}|{mp}')
" 2>/dev/null)
        if [ -n "$FW_MCP_LINE" ]; then
            FW_MCP_STATUS=$(echo "$FW_MCP_LINE" | awk -F'|' '{print $1}')
            FW_MCP_GATED=$(echo "$FW_MCP_LINE" | awk -F'|' '{print $2}')
            FW_MCP_TOTAL=$(echo "$FW_MCP_LINE" | awk -F'|' '{print $3}')
            FW_MCP_MANIFEST_STATE=$(echo "$FW_MCP_LINE" | awk -F'|' '{print $4}')
            case "$FW_MCP_STATUS" in
                pass) pass "framework-mcp scan: PASS — $FW_MCP_GATED/$FW_MCP_TOTAL tools gated (manifest $FW_MCP_MANIFEST_STATE)" ;;
                warn) warn "framework-mcp scan: WARN — $FW_MCP_GATED/$FW_MCP_TOTAL tools gated (manifest $FW_MCP_MANIFEST_STATE)" \
                          "see framework_findings.warnings in $ORCH_LATEST" \
                          "Update .context/audits/framework-mcp-baseline.yaml or classify the new tool" ;;
                fail) fail "framework-mcp scan: FAIL — gated tool lost its governance call" \
                          "see framework_findings.errors in $ORCH_LATEST" \
                          "Restore the gate or update baseline if removal was intentional" ;;
                *)    info "framework-mcp scan: status=$FW_MCP_STATUS (unexpected)" ;;
            esac
        fi
    fi
fi

# T-2296 / arc-010: MCP manifest drift FAIL (daily-cron backstop to T-2294 pre-push gate).
# Routes `fw mcp check` exit codes into audit verdict:
#   0 → pass  (manifest in sync with tool-set.yaml)
#   1 → fail  (drift — operator/agent forgot `fw mcp emit-manifest` after edit)
#   2 → info  (absent — fresh project hasn't emitted yet; not a failure)
# Sibling to the existing framework-mcp scan block above; that one surfaces
# scan-vs-baseline drift, this one surfaces emitter-vs-source drift.
if [ -x "$PROJECT_ROOT/bin/fw" ] && [ -f "$PROJECT_ROOT/agents/mcp/manifest.py" ]; then
    MCP_DRIFT_OUT=$(_audit_bounded "$PROJECT_ROOT/bin/fw" mcp check 2>&1)
    MCP_DRIFT_EXIT=$?
    case "$MCP_DRIFT_EXIT" in
        0) pass "framework-mcp manifest: PASS — in sync with tool-set.yaml" ;;
        1) fail "framework-mcp manifest: FAIL — framework-mcp-manifest.json out of sync with tool-set.yaml" \
                "$(echo "$MCP_DRIFT_OUT" | head -1)" \
                "Run: bin/fw mcp emit-manifest && git add agents/mcp/framework-mcp-manifest.json && commit" ;;
        2) info "framework-mcp manifest: ABSENT — run \`bin/fw mcp emit-manifest\` (fresh project)" ;;
        *) info "framework-mcp manifest: status=$MCP_DRIFT_EXIT (unexpected)" ;;
    esac
fi

# T-2433 / arc-013: sandbox profile drift (the OS cage's static floor). Routes
# `fw sandbox status` exit codes into the audit verdict, sibling of the MCP block:
#   0 → pass  (emitted matches source; deployed matches emitted — or not installed yet,
#              which is the human's step and not a failure)
#   1 → fail  (stale: source edited but not re-emitted — or drift: deployed copy behind)
#   2 → info  (source present but never emitted)
# Both legs compare CONTENT (sha256) — touch / checkout / vendor-sync cannot trip it.
if [ -x "$PROJECT_ROOT/bin/fw" ] && [ -f "$PROJECT_ROOT/policy/sandbox-profile.yaml" ]; then
    SANDBOX_DRIFT_OUT=$(_audit_bounded "$PROJECT_ROOT/bin/fw" sandbox status 2>&1)
    SANDBOX_DRIFT_EXIT=$?
    case "$SANDBOX_DRIFT_EXIT" in
        0) pass "sandbox profile: PASS — $(echo "$SANDBOX_DRIFT_OUT" | head -1)" ;;
        1) fail "sandbox profile: FAIL — $(echo "$SANDBOX_DRIFT_OUT" | head -1)" \
                "policy/sandbox-profile.yaml, policy/sandbox-profile.d/, /etc/aef-sandbox" \
                "stale → bin/fw sandbox emit-profile (agent-safe); drift → sudo fw sandbox install (human/root)" ;;
        2) info "sandbox profile: ABSENT — run \`bin/fw sandbox emit-profile\`" ;;
        *) info "sandbox profile: status=$SANDBOX_DRIFT_EXIT (unexpected)" ;;
    esac
fi

# T-1798: Workflow → dispatcher coverage check.
# T-1776 surfaced default.yaml → worker_kind: TermLink at *runtime*
# (NotImplementedError). The structural prevention is to flag the gap at
# audit time. lib/workflow_coverage.py cross-references each workflow's
# declared worker_kind against lib/spawn._DISPATCHERS.keys().
COVERAGE_HELPER="$FRAMEWORK_ROOT/lib/workflow_coverage.py"
if [ -f "$COVERAGE_HELPER" ]; then
    # T-1803: extend with recency + stale flag. Exit codes:
    #   0 = PASS (ok and not warn)
    #   1 = FAIL (not ok — unroutable or missing-provider)
    #   2 = WARN (ok but stale)
    COVERAGE_OUT=$(PROJECT_ROOT="$PROJECT_ROOT" python3 -c "
import sys
sys.path.insert(0, '$FRAMEWORK_ROOT/lib')
import workflow_coverage
r = workflow_coverage.check_workflow_dispatcher_coverage()
r = workflow_coverage.enrich_with_dispatch_recency(r)
r = workflow_coverage.flag_stale_workflows(r)
print(workflow_coverage.format_audit_line(r))
if not r['ok']:
    sys.exit(1)
if r.get('warn'):
    sys.exit(2)
sys.exit(0)
" 2>&1)
    COVERAGE_RC=$?
    case "$COVERAGE_RC" in
        0)
            pass "Workflow dispatcher coverage: $COVERAGE_OUT"
            ;;
        2)
            warn "Workflow dispatcher coverage: $COVERAGE_OUT" \
                 "Workflows declared but not recently dispatched — consider deprecating" \
                 "Run: bin/fw resolver workflows ; review which workflows are still relevant"
            ;;
        *)
            fail "Workflow dispatcher coverage: $COVERAGE_OUT" \
                 "Workflow declares worker_kind without a spawn handler — runtime NotImplementedError trap" \
                 "Either add a handler to lib/spawn._DISPATCHERS, or change the workflow's worker_kind to a routable one (pi, ollama-loop, TermLink)"
            ;;
    esac
fi

echo ""
fi # end orchestrator

# ============================================
# ARC-COMPLETION CHECK (T-1656 / G-062 mechanism #2)
# Detect arcs whose constituent tasks are mostly completed but where the arc
# itself was never explicitly closed. Catches the "shipped without three-question
# check" failure mode codified in CLAUDE.md §Arc Completion Discipline.
# ============================================
if should_run_section "arc-completion" || should_run_section "oe-daily"; then
section_mark "arc-completion"
echo "=== ARC-COMPLETION CHECKS ==="

ARC_DIR="$CONTEXT_DIR/arcs"
if [ ! -d "$ARC_DIR" ] || ! ls "$ARC_DIR"/*.yaml >/dev/null 2>&1; then
    info "Arc registry empty — no arcs to evaluate"
else
    threshold="${FW_ARC_COMPLETION_THRESHOLD:-0.80}"

    # T-3507: membership index, built ONCE for the whole section.
    #
    # The loop below spawns a fresh python3 per arc, so nothing can cache across
    # iterations. Before this, the live scan ran only `if not items` — as a
    # FALLBACK when constituent_tasks: was empty — so whenever that deprecated
    # cache was non-empty the check computed completed/total over it alone.
    # Measured: orchestrator-rethink 31 of 124 members, watchtower-redesign 1 of
    # 70, project-shape-resilience 6 of 18. 174 task-arc relationships invisible.
    #
    # Simply deleting the `if not items` guard would fire the per-arc scan for all
    # ~20 arcs — 20 walks of 3,484 task files. That is the O(arcs x tasks) trap
    # T-3503 just removed from `fw bvp arcs`, which had exceeded a 300s timeout
    # because of it. So the corpus is walked once, here, and looked up per arc.
    #
    # Delegates to lib/arc_membership.py rather than keeping the inline tag/arc_id
    # regexes this block used to carry — the fourth reinvention of arc membership,
    # and one audit's own T-1881 rail cannot see because its pattern requires a
    # literal `grep` (OBS-546).
    ARC_MEMBERSHIP_MAP="$(mktemp)"
    ARC_MEMBERSHIP_DEGRADED=""
    if ! python3 - "$PROJECT_ROOT" "$FRAMEWORK_ROOT" > "$ARC_MEMBERSHIP_MAP" 2>/dev/null <<'PY'
import sys
sys.path.insert(0, sys.argv[2] + '/lib')
from arc_membership import scan_tasks_by_arc_membership
by_arc_id, by_tag = scan_tasks_by_arc_membership(sys.argv[1])
# One line per key: "<key>\t<space-separated task ids>". Both the arc_id keys
# (slug and arc-NNN forms) and the "arc:<slug>" tag keys are emitted verbatim;
# the per-arc lookup below unions whichever of them apply to that arc.
for key, tids in list(by_arc_id.items()) + list(by_tag.items()):
    print(key + "\t" + " ".join(sorted(set(tids))))
PY
    then
        ARC_MEMBERSHIP_DEGRADED="canonical membership helper unavailable"
        : > "$ARC_MEMBERSHIP_MAP"
        warn "Arc-completion membership DEGRADED to constituent_tasks: only" \
             "lib/arc_membership.py could not be loaded — completion ratios below are computed over the deprecated cache and may under-count" \
             "Check FRAMEWORK_ROOT resolution; the ratios are still printed but their denominators are not trustworthy"
    fi

    for arc_yaml in "$ARC_DIR"/*.yaml; do
        # Parse arc fields (id, status, constituent_tasks).
        # Use python to avoid yaml-library coupling — simple line scan suffices.
        eval "$(python3 - "$arc_yaml" "$PROJECT_ROOT" "$ARC_MEMBERSHIP_MAP" <<'PY'
import re, sys, os, glob
text = open(sys.argv[1]).read()
project_root = sys.argv[2]
membership_map_path = sys.argv[3] if len(sys.argv) > 3 else ""
def grab(field, default=""):
    m = re.search(rf'^{field}:\s*(.*?)$', text, re.MULTILINE)
    return m.group(1).strip() if m else default
arc_id = grab("id")
# T-1848: dual identity. `id:` is now arc-NNN (immutable); `slug:` (or filename
# stem) is the tag namespace. Tasks tagged `arc:dispatch-safety` won't match
# `arc:arc-001`. Audit must scan by slug.
arc_slug = grab("slug") or os.path.basename(sys.argv[1]).replace(".yaml", "")
status = grab("status")
ct_line = grab("constituent_tasks", "[]")
m = re.match(r'\[(.*?)\]', ct_line)
items = []
if m and m.group(1).strip():
    items = [s.strip().strip('"').strip("'") for s in m.group(1).split(",") if s.strip()]
# T-3507: UNION, not a fallback.
#
# This used to read `if not items and arc_slug:` — the live scan ran only when
# constituent_tasks: was EMPTY. The comment here claimed a union with the arc_id:
# scan (T-1875), and that union was real, but it lived inside the fallback branch,
# so it unioned only with itself. Any arc with a non-empty constituent_tasks: had
# its ratio computed over that deprecated append-only cache alone.
#
# Measured before the change: orchestrator-rethink saw 31 of 124 members,
# watchtower-redesign 1 of 70, project-shape-resilience 6 of 18 — 174 task-arc
# relationships invisible to the check. No verdict flipped (all three cross 0.80
# either way), so the defect was latent; its live cost was telling the operator
# "31/31 tasks completed" about an arc with 124 members, inside a WARN they act on.
#
# Membership now comes from the pre-loop index (built once, see the section
# header), so the union costs one corpus walk per RUN rather than one per arc.
# `constituent_tasks:` is still unioned in rather than discarded: it is deprecated
# but it is also the only record of authored order, and a task deleted from disk
# should not silently shrink an arc's historical denominator.
scan_ids = set()
if membership_map_path and os.path.isfile(membership_map_path):
    wanted = {k for k in (arc_slug, arc_id, f"arc:{arc_slug}") if k}
    try:
        with open(membership_map_path) as mh:
            for line in mh:
                key, _, rest = line.rstrip("\n").partition("\t")
                if key in wanted:
                    scan_ids.update(t for t in rest.split() if t)
    except OSError:
        pass
items = sorted(set(items) | scan_ids)
print(f'ARC_ID={arc_id!r}')
print(f'ARC_STATUS={status!r}')
print(f'ARC_TASKS=({" ".join(items)})')
PY
)"
        # Skip closed arcs and empty arcs.
        if [ "$ARC_STATUS" != "in-progress" ]; then continue; fi
        total="${#ARC_TASKS[@]}"
        if [ "$total" -eq 0 ]; then continue; fi

        # Count tasks at status work-completed across active+completed dirs.
        completed=0
        for tid in "${ARC_TASKS[@]}"; do
            tf=$({ ls "$PROJECT_ROOT"/.tasks/{active,completed}/"$tid"-*.md 2>/dev/null || true; } | head -1)
            if [ -n "$tf" ] && grep -qE "^status:[[:space:]]*work-completed" "$tf"; then
                completed=$((completed+1))
            fi
        done

        # Compute ratio in shell using awk (portable; no bc dependency).
        ratio=$(awk -v c="$completed" -v t="$total" 'BEGIN { printf "%.4f", c/t }')
        # Compare ratio >= threshold (awk again).
        ge=$(awk -v r="$ratio" -v th="$threshold" 'BEGIN { print (r+0 >= th+0) ? "1" : "0" }')

        if [ "$ge" = "1" ]; then
            warn "Arc '${ARC_ID}': ${completed}/${total} tasks completed (${ratio}) but arc still in-progress" \
                 "Threshold ${threshold} reached — code-complete without explicit closure (G-062 signature)" \
                 "Capture wire-evidence of the arc's headline_mechanic firing, then: fw arc close ${ARC_ID} --demo <path|url> --decision \"...\""
        else
            pass "Arc '${ARC_ID}': ${completed}/${total} (${ratio}) — below threshold ${threshold}, no closure pressure"
        fi
    done
    # T-3507: the pre-loop membership index is scratch state for this section only.
    rm -f "$ARC_MEMBERSHIP_MAP"

    # T-5517 (G-141): close-ready arcs (the /approvals predicate) with no CLOSE /
    # KEEP-OPEN recommendation are kept off every operator surface, so they are the
    # agent's work and are listed here. A failure to compute is a WARN, not silence.
    _aco_out=$(PROJECT_ROOT="$PROJECT_ROOT" timeout 180 python3 "$FRAMEWORK_ROOT/lib/arc_close_recommendation.py" owed 2>&1)
    _aco_rc=$?
    if [ "$_aco_rc" -ne 0 ]; then
        warn "Close-recommendation check for close-ready arcs could not run (exit $_aco_rc)" \
             "$(printf '%s' "$_aco_out" | tail -1)" \
             "Run: python3 lib/arc_close_recommendation.py owed"
    elif [ -n "$_aco_out" ]; then
        while IFS= read -r _aco_line; do
            [ -n "$_aco_line" ] || continue
            warn "$_aco_line" \
                 "The arc is not shown to the operator (/approvals, fw operator pending) until the agent's close recommendation exists" \
                 "Write **Recommendation:** CLOSE or KEEP-OPEN with Rationale and Evidence (the demo) in that task's ## Recommendation section"
        done <<< "$_aco_out"
    else
        pass "Every close-ready arc has a close recommendation (T-5517)"
    fi
fi

echo ""
fi # end arc-completion

# Flush the last section's timing, then persist the full-run record.
# Reaching this line means the run was NOT killed by the watchdog — the TERM
# trap owns that path and writes timed_out: true instead.
#
# T-3451: the flush is OUTSIDE the guard. `section_mark` closes the section
# opened before it, so on a `--section structure` run the one section that
# matters is only ever closed here — when this call sat inside the
# full-runs-only `if`, a scoped run measured its section and then discarded
# the measurement, which is precisely why the ledger went stale while the
# pre-push gate paid a cost nobody recorded.
#
# T-3127: `_audit_write_timing_yaml` stays full-runs-only. It writes the
# whole-run record (total_seconds vs the AUDIT_TIMEOUT ceiling), and a scoped
# run's total answers a different question — see the AUDIT_TIMING_FILE comment
# above. Per-section facts go to section_runs: from section_mark; the full-run
# summary stays gated. Two records, two lifetimes, one file.
#
# (Trailing comment on the `if` line below is deliberate — t3070's regression
# test extracts the AUDIT_TIMEOUT resolution block via an exact-line sed
# match on `if [ -z "$SECTIONS" ]; then`; an identical bare line here would
# re-trigger that same sed range and pull this block into the extraction.)
section_mark ""
if [ -z "$SECTIONS" ]; then  # T-3127: full runs only
    _audit_write_timing_yaml 0 "" "$SECONDS"
fi

# ============================================
# SUMMARY (always runs)
# ============================================
echo "=== SUMMARY ==="
echo -e "${GREEN}Pass:${NC} $PASS_COUNT"
echo -e "${YELLOW}Warn:${NC} $WARN_COUNT"
echo -e "${RED}Fail:${NC} $FAIL_COUNT"
echo ""

# Deduplicate and show priority actions
if [ ${#PRIORITY_ACTIONS[@]} -gt 0 ]; then
    echo "=== PRIORITY ACTIONS ==="
    printf '%s\n' "${PRIORITY_ACTIONS[@]}" | sort -u | head -5 | nl
fi

# ============================================
# YAML OUTPUT (always runs)
# ============================================

# Determine output directory and filename
EFFECTIVE_OUTPUT_DIR="${OUTPUT_DIR:-$AUDITS_DIR}"
mkdir -p "$EFFECTIVE_OUTPUT_DIR"

# Cron audits use datetime filenames (multiple per day); manual audits use date
if [ -n "$OUTPUT_DIR" ]; then
    AUDIT_FILE="$EFFECTIVE_OUTPUT_DIR/$AUDIT_DATETIME.yaml"
else
    AUDIT_FILE="$EFFECTIVE_OUTPUT_DIR/$AUDIT_DATE.yaml"
    # T-5131 (832 T-763 / RA-052, operator ruling): a dated record is never overwritten. An
    # earlier same-day record moves aside to <date>-<HHMM of its own mtime>.yaml (counter on a
    # clash), so <date>.yaml stays the newest and every run's record survives.
    if [ -e "$AUDIT_FILE" ]; then
        _t5131_hm=$(date -r "$AUDIT_FILE" +%H%M 2>/dev/null || echo 0000)
        _t5131_dst="$EFFECTIVE_OUTPUT_DIR/$AUDIT_DATE-$_t5131_hm.yaml"
        _t5131_n=2
        while [ -e "$_t5131_dst" ]; do
            _t5131_dst="$EFFECTIVE_OUTPUT_DIR/$AUDIT_DATE-$_t5131_hm-$_t5131_n.yaml"
            _t5131_n=$((_t5131_n + 1))
        done
        mv -n "$AUDIT_FILE" "$_t5131_dst" 2>/dev/null || true
    fi
fi

# Build YAML content
{
    echo "# Audit Results - $AUDIT_DATETIME"
    echo "timestamp: $AUDIT_TIMESTAMP"
    [ -n "$SECTIONS" ] && echo "sections: \"$SECTIONS\""
    echo "summary:"
    echo "  pass: $PASS_COUNT"
    echo "  warn: $WARN_COUNT"
    echo "  fail: $FAIL_COUNT"
    echo "findings:"
    for finding in "${FINDINGS[@]}"; do
        level=$(echo "$finding" | cut -d'|' -f1)
        check=$(echo "$finding" | cut -d'|' -f2)
        mitigation=$(echo "$finding" | cut -d'|' -f3)
        # T-687: Properly escape YAML strings — replace " with \" inside quoted values
        check="${check//\\/\\\\}"   # escape backslashes first
        check="${check//\"/\\\"}"   # then escape quotes
        mitigation="${mitigation//\\/\\\\}"
        mitigation="${mitigation//\"/\\\"}"
        echo "  - level: $level"
        echo "    check: \"$check\""
        if [ -n "$mitigation" ]; then
            echo "    mitigation: \"$mitigation\""
        fi
    done
} > "$AUDIT_FILE"

# Update LATEST-CRON symlink (only in custom output dirs, not default audits)
if [ -n "$OUTPUT_DIR" ]; then
    ln -sf "$(basename "$AUDIT_FILE")" "$EFFECTIVE_OUTPUT_DIR/LATEST-CRON.yaml" 2>/dev/null || true
fi

# Extract discovery findings (D1-D8) to LATEST.yaml
if should_run_section "discovery" || should_run_section "discovery-trends"; then
    DISC_DIR="$AUDITS_DIR/discoveries"
    mkdir -p "$DISC_DIR"
    DISC_PASS=0; DISC_WARN=0; DISC_FAIL=0; DISC_TOTAL=0
    DISC_FINDINGS=""
    for finding in "${FINDINGS[@]}"; do
        level=$(echo "$finding" | cut -d'|' -f1)
        check=$(echo "$finding" | cut -d'|' -f2)
        mitigation=$(echo "$finding" | cut -d'|' -f3)
        # Match D1-D9 prefix
        if echo "$check" | grep -qE '^D[0-9]+:'; then
            disc_id=$(echo "$check" | grep -oE '^D[0-9]+')
            DISC_TOTAL=$((DISC_TOTAL + 1))
            case "$level" in
                PASS) DISC_PASS=$((DISC_PASS + 1)) ;;
                WARN) DISC_WARN=$((DISC_WARN + 1)) ;;
                FAIL) DISC_FAIL=$((DISC_FAIL + 1)) ;;
            esac
            DISC_FINDINGS="${DISC_FINDINGS}  - id: $disc_id
    level: $level
    check: \"${check//\"/\\\"}\"
"
            if [ -n "$mitigation" ]; then
                DISC_FINDINGS="${DISC_FINDINGS}    mitigation: \"${mitigation//\"/\\\"}\"
"
            fi
        fi
    done
    if [ "$DISC_TOTAL" -gt 0 ]; then
        cat > "$DISC_DIR/LATEST.yaml" << DISCEOF
timestamp: $AUDIT_TIMESTAMP
findings:
$DISC_FINDINGS
summary:
  pass: $DISC_PASS
  warn: $DISC_WARN
  fail: $DISC_FAIL
  total: $DISC_TOTAL
DISCEOF
    fi
fi

# Trend detection: Compare with previous audits
echo ""
echo "=== TREND ANALYSIS ==="

# Get previous audit files (excluding today)
shopt -s nullglob
previous_audits=("$AUDITS_DIR"/*.yaml)
shopt -u nullglob

# T-1394: rolling window — exclude audits older than FW_AUDIT_TREND_WINDOW_DAYS
# (default 14). Without this, resolved issues stay flagged forever (e.g.
# "Uncommitted changes present (39 times)" persists after T-1392 fixed it).
TREND_WINDOW_DAYS="${FW_AUDIT_TREND_WINDOW_DAYS:-14}"
TREND_WINDOW_CUTOFF=$(date -d "${TREND_WINDOW_DAYS} days ago" +%Y-%m-%d 2>/dev/null \
    || date -v-${TREND_WINDOW_DAYS}d +%Y-%m-%d 2>/dev/null \
    || echo "1970-01-01")

# Filter to only files before today and within window
past_audits=()
for f in "${previous_audits[@]}"; do
    fname=$(basename "$f" .yaml)
    # Skip cron/, discoveries/ subdir entries — only date-named files
    case "$fname" in
        [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]) ;;
        [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]-*) fname="${fname:0:10}" ;;
        *) continue ;;
    esac
    if [ "$fname" = "$AUDIT_DATE" ]; then continue; fi
    # Lexicographic compare works for YYYY-MM-DD
    if [[ "$fname" < "$TREND_WINDOW_CUTOFF" ]]; then continue; fi
    [ -f "$f" ] && past_audits+=("$f")
done

if [ ${#past_audits[@]} -eq 0 ]; then
    echo "First audit recorded. Trends will appear after multiple audits."
else
    # Count how many times each warning/failure has appeared (temp file, POSIX-safe — no declare -A)
    ISSUE_COUNTS_FILE=$(mktemp)

    # T-5436: one grep + awk per audit file. The old loop forked two seds for every
    # WARN/FAIL check line of every audit in the window (~490 files, ~70 s of every
    # audit, the pre-push one included). Same selection, same stripping.
    for audit_file in "${past_audits[@]}"; do
        grep -A1 "level: WARN\|level: FAIL" "$audit_file" 2>/dev/null \
            | awk '/^[[:space:]]+check:/ { sub(/.*check: "/, ""); sub(/"$/, ""); print }'
    done >> "$ISSUE_COUNTS_FILE"

    # Find repeated issues (appeared 3+ times)
    repeated_issues=()
    if [ -s "$ISSUE_COUNTS_FILE" ]; then
        while IFS= read -r count_line; do
            count=$(echo "$count_line" | awk '{print $1}')
            check=$(echo "$count_line" | cut -d' ' -f2-)
            if [ "$count" -ge 3 ] 2>/dev/null; then
                repeated_issues+=("$check ($count times)")
            fi
        done < <(sort "$ISSUE_COUNTS_FILE" | uniq -c | sort -rn)
    fi
    rm -f "$ISSUE_COUNTS_FILE"

    if [ ${#repeated_issues[@]} -gt 0 ]; then
        echo -e "${YELLOW}Repeated issues detected in last ${TREND_WINDOW_DAYS} days (candidates for practice):${NC}"
        for issue in "${repeated_issues[@]}"; do
            echo "  - $issue"
        done
        echo ""
        echo -e "${CYAN}Consider creating a practice to address these recurring issues.${NC}"
        echo "Run: $(_emit_user_command "context add-learning \"description\" --task T-XXX")"
    else
        echo -e "${GREEN}No repeated issues in last ${TREND_WINDOW_DAYS} days (across ${#past_audits[@]} audits).${NC}"
    fi

    # Show trend summary
    echo ""
    echo "Audit history: ${#past_audits[@]} audit(s) in last ${TREND_WINDOW_DAYS} days + today"
fi

echo ""
echo "Audit saved to: $AUDIT_FILE"

# Retention: prune cron audit files older than 7 days
if [ -n "$OUTPUT_DIR" ] && [ -d "$OUTPUT_DIR" ]; then
    find "$OUTPUT_DIR" -name "*.yaml" -mtime +7 -delete 2>/dev/null || true
fi

# ============================================
# METRICS HISTORY APPEND (T-238)
# Appends summary metrics to time-series store after every audit run.
# Independent of section selection — always computes fresh values.
# ============================================
METRICS_HISTORY="$CONTEXT_DIR/project/metrics-history.yaml"
if [ -d "$CONTEXT_DIR/project" ]; then
    export AUDIT_PASS="$PASS_COUNT" AUDIT_WARN="$WARN_COUNT" AUDIT_FAIL="$FAIL_COUNT"
    export PROJECT_ROOT="$PROJECT_ROOT"
    python3 << 'METRICS_EOF'
import yaml, glob, os, subprocess, re
from datetime import datetime, timedelta, timezone

PROJECT_ROOT = os.environ.get("PROJECT_ROOT", os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
METRICS_FILE = os.path.join(PROJECT_ROOT, ".context", "project", "metrics-history.yaml")
TASKS_DIR = os.path.join(PROJECT_ROOT, ".tasks")
CONTEXT_DIR = os.path.join(PROJECT_ROOT, ".context")

# Compute metrics
active_tasks = len(glob.glob(os.path.join(TASKS_DIR, "active", "T-*.md")))
completed_tasks = len(glob.glob(os.path.join(TASKS_DIR, "completed", "T-*.md")))

# Velocity: commits in last 24h
try:
    r = subprocess.run(
        ["git", "log", "--oneline", "--since=24 hours ago"],
        capture_output=True, text=True, timeout=10, cwd=PROJECT_ROOT,
    )
    velocity = len([l for l in r.stdout.strip().split("\n") if l.strip()]) if r.returncode == 0 else 0
except Exception:
    velocity = 0

# Traceability (T-590: respect baseline if set)
try:
    trace_cmd = ["git", "log", "--oneline", "--format=%s"]
    baseline_file = os.path.join(CONTEXT_DIR, "project", "traceability-baseline")
    if os.path.isfile(baseline_file):
        baseline_sha = open(baseline_file).read().strip()
        trace_cmd.append(f"{baseline_sha}..HEAD")
    else:
        trace_cmd.extend(["-200"])
    r = subprocess.run(
        trace_cmd,
        capture_output=True, text=True, timeout=10, cwd=PROJECT_ROOT,
    )
    lines = [l for l in r.stdout.strip().split("\n") if l.strip()] if r.returncode == 0 else []
    traced = sum(1 for l in lines if re.search(r"T-\d+", l))
    traceability_pct = int(round(traced / len(lines) * 100)) if lines else 0
except Exception:
    traceability_pct = 0

# Episodic quality: % without [TODO] in summary
ep_dir = os.path.join(CONTEXT_DIR, "episodic")
ep_total = 0
ep_good = 0
if os.path.isdir(ep_dir):
    for f in glob.glob(os.path.join(ep_dir, "T-*.yaml")):
        ep_total += 1
        try:
            content = open(f).read()
            if "[TODO" not in content:
                ep_good += 1
        except Exception:
            pass
episodic_quality_pct = int(round(ep_good / ep_total * 100)) if ep_total > 0 else 100

# Open gaps
# T-397: Unified concerns register
gaps_file = os.path.join(CONTEXT_DIR, "project", "concerns.yaml")
if not os.path.exists(gaps_file):
    gaps_file = os.path.join(CONTEXT_DIR, "project", "gaps.yaml")
open_gaps = 0
if os.path.exists(gaps_file):
    try:
        with open(gaps_file) as f:
            gd = yaml.safe_load(f)
        items = (gd or {}).get("concerns", (gd or {}).get("gaps", []))
        open_gaps = sum(1 for g in items if g.get("status") == "watching")
    except Exception:
        pass

# Build entry
entry = {
    "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "pass": int(os.environ.get("AUDIT_PASS", "0")),
    "warn": int(os.environ.get("AUDIT_WARN", "0")),
    "fail": int(os.environ.get("AUDIT_FAIL", "0")),
    "active_tasks": active_tasks,
    "completed_tasks": completed_tasks,
    "velocity": velocity,
    "traceability_pct": traceability_pct,
    "episodic_quality_pct": episodic_quality_pct,
    "open_gaps": open_gaps,
}

# Load existing, append, prune >30 days
if os.path.exists(METRICS_FILE):
    try:
        with open(METRICS_FILE) as f:
            data = yaml.safe_load(f) or {}
    except Exception:
        data = {}
else:
    data = {}

entries = data.get("entries", [])
if not isinstance(entries, list):
    entries = []

entries.append(entry)

# Prune entries older than 30 days
cutoff_30d = datetime.now(timezone.utc) - timedelta(days=30)
pruned = []
for e in entries:
    # .get("timestamp", "") returns None when YAML has an explicit null value (T-1402)
    ts_str = e.get("timestamp") or ""
    try:
        ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
        if ts >= cutoff_30d:
            pruned.append(e)
    except (ValueError, TypeError, AttributeError):
        pruned.append(e)  # keep unparseable entries

# Downsample: for entries older than 7 days, keep only 1 per calendar day (T-431/A3)
cutoff_7d = datetime.now(timezone.utc) - timedelta(days=7)
recent = []
old_by_day = {}
for e in pruned:
    ts_str = e.get("timestamp") or ""
    try:
        ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
        if ts >= cutoff_7d:
            recent.append(e)
        else:
            day_key = ts.strftime("%Y-%m-%d")
            if day_key not in old_by_day:
                old_by_day[day_key] = e  # keep first (oldest) per day
    except (ValueError, TypeError, AttributeError):
        recent.append(e)

pruned = sorted(old_by_day.values(), key=lambda x: x.get("timestamp") or "") + recent

data["entries"] = pruned

# T-100190: same-dir temp + os.replace — a kill mid-dump must not truncate the
# live file (L-493 class; a cron audit killed mid-write corrupted this YAML and
# the pre-push gate then blocked all pushes until manual recovery).
tmp_path = METRICS_FILE + ".tmp"
with open(tmp_path, "w") as f:
    # Preserve header comment
    f.write("# Time-series metrics history\n")
    f.write("# Auto-appended by audit.sh on each run\n")
    f.write("# 30-day rolling retention\n")
    yaml.dump({"entries": pruned}, f, default_flow_style=False, sort_keys=False)
os.replace(tmp_path, METRICS_FILE)
METRICS_EOF
fi

echo ""
# T-3126: machine-readable scope partition of FAIL_COUNT, for callers that act on
# a REF rather than on the working tree (agents/git/lib/hooks.sh pre-push).
#
# Emitted unconditionally, including when there are no failures, so a consumer can
# tell "this audit partitions its findings" from "this audit predates T-3126".
# The pre-push gate treats an ABSENT line as ref=unknown and keeps blocking — an
# old vendored audit must not be read as a clean bill of health.
echo "AUDIT-SCOPE: fails=$FAIL_COUNT ref=$FAIL_REF_COUNT worktree=$FAIL_WORKTREE_COUNT"
for _t3126_wt in "${FAIL_WORKTREE_TITLES[@]:-}"; do
    [ -n "$_t3126_wt" ] && echo "AUDIT-SCOPE-WORKTREE: $_t3126_wt"
done
echo "=== END AUDIT ==="

# Restore stdout if quiet mode was active
if [ "$QUIET" = true ]; then
    exec 1>&3
fi

# T-709: Push notification on audit failures
if [ $FAIL_COUNT -gt 0 ] && [ -f "$FRAMEWORK_ROOT/lib/notify.sh" ]; then
    source "$FRAMEWORK_ROOT/lib/notify.sh"
    fw_notify "Audit Failures: $FAIL_COUNT" "Pass: $PASS_COUNT | Warn: $WARN_COUNT | Fail: $FAIL_COUNT" "health_check_failed" "audit"
fi

# Exit code based on findings
if [ $FAIL_COUNT -gt 0 ]; then
    exit 2
elif [ $WARN_COUNT -gt 0 ]; then
    exit 1
else
    exit 0
fi
