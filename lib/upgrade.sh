#!/bin/bash
# fw upgrade - Sync framework improvements to a consumer project
#
# Runs in a consumer project directory, reads .framework.yaml to find the
# framework, then updates governance sections, templates, hooks, and seeds.
# Project-specific content is preserved.

# T-2755: the version-relation comparator is a hard dependency of BOTH the
# "Pinned:" header line and the T-1912 precheck below it. bin/fw:688 sources it
# with `2>/dev/null || true`, so an absent or unreadable file degrades silently —
# and what degrades is the loudest line in the output. Source it here too, next
# to the code that needs it (L-399: a contract split across files drifts).
# Idempotent — skipped when bin/fw already provided it.
declare -F _emit_user_command >/dev/null 2>&1 || source "$(dirname "${BASH_SOURCE[0]}")/fw-command.sh" 2>/dev/null || true  # printed-command builder (T-5304)
if ! declare -f fw_version_relation >/dev/null 2>&1; then
    # shellcheck source=version-relation.sh
    source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/version-relation.sh"
fi
# T-5823: the file set the _self_vendor_* helpers sync, shared with the audit. Not
# optional: without it the helpers would enumerate nothing and report "in sync".
# shellcheck source=self-vendor-files.sh
declare -f _sv_source_files >/dev/null 2>&1 || \
    source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/self-vendor-files.sh"
# T-5615: be-tag recorder (display only; no comparison reads version_tag).
declare -f fw_record_version_tag >/dev/null 2>&1 || \
    source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/version-tag.sh" 2>/dev/null || true

# T-1481: Opt-in remediation for OBS-023's structural cause. Removes
# framework hooks from $HOME/.claude/settings.json that duplicate
# project-level. Always creates a timestamped backup. Honors dry-run.
# Args: 1=user-level path, 2=project-level path, 3=dry-run bool
_do_dedupe_user_hooks() {
    local user_settings="$1"
    local proj_settings="$2"
    local dry_run="$3"

    local result rc
    result=$(USER_FILE="$user_settings" PROJ_FILE="$proj_settings" python3 -c "
import json, os, sys

def fw_hook_set(path):
    s = set()
    try:
        with open(path) as f:
            data = json.load(f)
    except (json.JSONDecodeError, FileNotFoundError, OSError):
        return s
    for event, entries in data.get('hooks', {}).items():
        for entry in entries:
            for hook in entry.get('hooks', []):
                cmd = hook.get('command', '')
                if 'fw hook' in cmd:
                    name = cmd.split('fw hook ')[-1].strip().split()[0]
                elif '.agentic-framework' in cmd:
                    name = cmd.strip().split('/')[-1]
                else:
                    continue
                s.add((event, name))
    return s

proj = fw_hook_set(os.environ['PROJ_FILE'])
try:
    with open(os.environ['USER_FILE']) as f:
        data = json.load(f)
except (json.JSONDecodeError, FileNotFoundError, OSError) as e:
    print(f'ERROR|{e}')
    sys.exit(0)

removed = []
new_hooks = {}
for event, entries in data.get('hooks', {}).items():
    new_entries = []
    for entry in entries:
        kept = []
        for hook in entry.get('hooks', []):
            cmd = hook.get('command', '')
            tup = None
            if 'fw hook' in cmd:
                name = cmd.split('fw hook ')[-1].strip().split()[0]
                tup = (event, name)
            elif '.agentic-framework' in cmd:
                name = cmd.strip().split('/')[-1]
                tup = (event, name)
            if tup is not None and tup in proj:
                removed.append(f'{tup[0]}:{tup[1]}')
            else:
                kept.append(hook)
        if kept:
            ne = dict(entry)
            ne['hooks'] = kept
            new_entries.append(ne)
    if new_entries:
        new_hooks[event] = new_entries

data['hooks'] = new_hooks
print('REMOVED|' + ','.join(removed))
print('JSON_START')
print(json.dumps(data, indent=2))
print('JSON_END')
" 2>/dev/null) || true
    rc=0

    # Detect ERROR
    if grep -q '^ERROR|' <<<"$result"; then   # T-5833: here-string, no SIGPIPE miss
        echo -e "  ${YELLOW}WARN${NC}  $user_settings: $(echo "$result" | grep '^ERROR|' | head -1 | sed 's/^ERROR|//')"
        return 1
    fi

    local removed_list
    # T-1560 / L-302: pipefail guard. If $result has no REMOVED| line, line 92's
    # `[ -z "$removed_list" ]` branch is the intended path — without the guard,
    # set -e -o pipefail kills the function before line 92 runs.
    removed_list=$( { echo "$result" | grep '^REMOVED|' || true; } | head -1 | sed 's/^REMOVED|//')

    if [ -z "$removed_list" ]; then
        echo -e "  ${GREEN}OK${NC}  --dedupe-user-hooks: no duplicates in $user_settings"
        return 0
    fi

    local removed_count
    removed_count=$(echo "$removed_list" | tr ',' '\n' | wc -l)

    if [ "$dry_run" = true ]; then
        echo -e "  ${CYAN}WOULD REMOVE${NC}  $removed_count duplicate hook(s) from $user_settings"
        echo -e "    Pairs: $(echo "$removed_list" | tr ',' ' ')"
        return 0
    fi

    local backup="${user_settings}.bak-$(date +%s)"
    cp "$user_settings" "$backup"
    # Extract the JSON block between markers
    echo "$result" | sed -n '/^JSON_START$/,/^JSON_END$/p' | sed '1d;$d' > "$user_settings"
    echo -e "  ${GREEN}REMOVED${NC}  $removed_count duplicate hook(s) from $user_settings"
    echo -e "    Pairs: $(echo "$removed_list" | tr ',' ' ')"
    echo -e "    Backup: $backup"
    return 0
}

# T-2095 (T-2078 V1-D, F2): self-vendor extraction.
#
# Refreshes the framework's own .agentic-framework/lib/ from FRAMEWORK_ROOT/lib/.
# Origin: T-1217 — without this, new lib/*.sh files (e.g., watchtower.sh from
# T-1154) go stale in the vendored copy, causing pre-push audit errors for the
# framework repo itself.
#
# Was inlined in do_upgrade body until T-2095 — extracted so it can be invoked
# explicitly via `fw vendor self` (cron / pre-push / manual) AND opted out of
# do_upgrade via `--no-self-vendor` (operators who have wired pre-push and don't
# want the inline redundancy).
#
# Structural consumer-safety: the function early-returns when
# $FRAMEWORK_ROOT/.agentic-framework/lib does not exist — this is the case for
# any consumer's vendored copy (no nested .agentic-framework/lib/). T-1217's
# guard is preserved unchanged; the extraction is pure refactor.
#
# Args:
#   $1 — dry_run flag ("true" / "false"). When "true", reports what would
#        be synced without copying files.
# Return:
#   0 — sync completed (or nothing to sync, or consumer-skip)
# ---------------------------------------------------------------------------
# T-3165 (arc-012): the concurrent-session withholding guard.
#
# THE PROBLEM. The T-2240 pre-push gate refuses a push when a vendored-class file
# is stale in the COMMITTED tree, and prescribes `fw vendor self` as the fix. That
# command syncs every vendored class from the WORKING tree — including files a
# concurrent task has uncommitted. So the remedy for my drift silently stages
# someone else's unfinished work into `.agentic-framework/`, which is exactly
# where consumers pull from. Third occurrence in three consecutive sessions.
#
# It is a false-green of the usual family: the signal that would reveal the
# problem — a stale-vendor warning — has just been cleared by the command that
# caused it. Nothing objects, and the agent only avoids it by already knowing
# which files belong to another task. Nothing surfaces that list.
#
# THE RULE. A source file that differs from HEAD is by construction not yet
# committed, so vendoring it ships uncommitted work across a trust boundary.
# Real runs therefore withhold dirty vendored-class files by default. The caller
# names their own via FW_VENDOR_ONLY so the push gate can still be cleared
# normally, and FW_VENDOR_ALL=1 restores the old sweep as a logged, explicit act.
#
# DRY-RUN AND --check ARE DELIBERATELY NOT GUARDED. They are drift DETECTORS, and
# a detector that hides drift because the file is dirty is the very blindness this
# guard exists to prevent (T-3165 AC4). They report what is truly out of sync;
# only the mutating path withholds.
# ---------------------------------------------------------------------------
_SV_DIRTY_SET=""
_SV_WITHHELD=""
_SV_GUARD_READY=false

# Build the dirty set once per process. Any failure leaves the set empty, which
# means "withhold nothing" — the guard fails OPEN, because refusing to sync on a
# git hiccup would break the push-gate remedy for everyone.
_sv_guard_init() {
    [ "$_SV_GUARD_READY" = true ] && return 0
    _SV_GUARD_READY=true
    _SV_DIRTY_SET=""
    command -v git >/dev/null 2>&1 || return 0
    git -C "$FRAMEWORK_ROOT" rev-parse --git-dir >/dev/null 2>&1 || return 0
    # Porcelain v1: XY<space>path. Rename rows carry "old -> new"; keep the new
    # path, which is the one on disk. Untracked ("??") counts as dirty — an
    # untracked lib/*.py is uncommitted work exactly like a modified one.
    _SV_DIRTY_SET=$(git -C "$FRAMEWORK_ROOT" status --porcelain 2>/dev/null \
        | cut -c4- | sed 's/.* -> //')
    return 0
}

# 0 = withhold this file, 1 = sync it.
_sv_is_withheld() {
    local src="$1" rel
    [ "${FW_VENDOR_ALL:-0}" = "1" ] && return 1
    _sv_guard_init
    [ -n "$_SV_DIRTY_SET" ] || return 1
    rel="${src#$FRAMEWORK_ROOT/}"
    # The caller's own in-flight files. Space-separated repo-relative paths.
    case " ${FW_VENDOR_ONLY:-} " in
        *" $rel "*) return 1 ;;
    esac
    # T-5833: a here-string, never `printf … | grep -q`. Under pipefail grep -q exits on the
    # first match, printf takes SIGPIPE, the pipeline is 141 and `|| return 1` said "not
    # withheld" for exactly the dirty file (49/50 misses at a 4,000-line dirty set).
    grep -qxF -- "$rel" <<<"$_SV_DIRTY_SET" || return 1

    # Already reported? Withhold silently — helpers may re-examine a path.
    if grep -qxF -- "$rel" <<<"$_SV_WITHHELD"; then
        return 0
    fi
    _SV_WITHHELD="${_SV_WITHHELD}${rel}
"
    # AC2: name each withheld file AT the moment it is withheld. Reporting from a
    # single end-of-run hook would need a call site in bin/fw — a file a concurrent
    # task holds uncommitted, which is the exact hazard this guard exists to stop.
    # The preamble prints once; the file lines accumulate under it.
    if [ "${_SV_GUARD_BANNER:-0}" != "1" ]; then
        _SV_GUARD_BANNER=1
        echo -e "  ${YELLOW}Self-vendor: withholding uncommitted file(s) not named by this caller${NC}" >&2
        echo "  Each differs from HEAD, so vendoring it would ship another task's" >&2
        echo "  unfinished work to consumers under your commit." >&2
        echo "    if one is YOURS:  cd $(_fw_quote_word "$PROJECT_ROOT") && FW_VENDOR_ONLY=\"<path> <path>\" $(_fw_cmd) vendor self" >&2
        echo "    sync anyway:      cd $(_fw_quote_word "$PROJECT_ROOT") && FW_VENDOR_ALL=1 $(_fw_cmd) vendor self   (logged Tier-2)" >&2
    fi
    echo "      withheld: $rel" >&2
    return 0
}

# T-4419: scoped detection for `fw vendor self --check --task T-XXXX | --paths p…`.
# T-3156: the copy decision used to be content-only (`diff -q` / `cmp -s`), so a
# source whose ONLY change was its exec bit never re-copied: T-3051 chmod'ed
# agents/handover/discard-manifest.sh 644 -> 755 and the vendored copy stayed 644
# for three months behind a clean --check and a clean `git status` (the wrong mode
# was the recorded mode). Every helper that propagates the exec bit now also
# treats an exec-bit mismatch as drift, and syncs the bit in both directions.
# 0 = exec bits differ (dst exists), 1 = same.
_sv_mode_differs() {
    [ -f "$2" ] || return 1
    if [ -x "$1" ]; then [ ! -x "$2" ]; else [ -x "$2" ]; fi
}

# Make dst's exec bit match src's. Always returns 0.
_sv_sync_mode() {
    if [ -x "$1" ]; then chmod +x "$2"; else chmod a-x "$2"; fi
    return 0
}

# The whole-tree --check answers "is every vendored class in sync", which is right for
# audit and pre-push but wrong at a task close: with parallel workers in one checkout,
# another worker's uncommitted edit is drift for everyone. When _SV_SCOPE_ACTIVE=1,
# helpers skip any source not named in _SV_SCOPE (newline-separated repo-relative
# paths), and a skipped source that IS out of sync is named as in flight. The line
# deliberately lacks "would sync", so it never reaches the --check verdict.
# 0 = skip this file (out of scope), 1 = examine it.
_sv_scope_skip() {
    local src="$1" dst="$2" rel
    [ "${_SV_SCOPE_ACTIVE:-0}" = "1" ] || return 1
    rel="${src#$FRAMEWORK_ROOT/}"
    printf '%s\n' "${_SV_SCOPE:-}" | grep -qxF -- "$rel" && return 1
    if [ ! -f "$dst" ] || ! cmp -s "$src" "$dst" || _sv_mode_differs "$src" "$dst"; then
        echo "  Self-vendor: in flight, not this task: $rel"
    fi
    return 0
}

_self_vendor_libs() {
    local dry_run="${1:-false}"
    local _self_vendor="$FRAMEWORK_ROOT/.agentic-framework"
    # T-1217 structural guard — consumer's .agentic-framework/ has no nested
    # .agentic-framework/lib/, so this branch is the consumer-safe early exit.
    if [ ! -d "$_self_vendor/lib" ]; then
        return 0
    fi
    local _sv_updated=0
    local _sv_src _sv_rel _sv_dst _sv_dst_dir
    # T-5823: the whole subtree, from the enumeration the audit also uses
    # (lib/self-vendor-files.sh). Extension lists here were widened one miss at a
    # time (T-2307 *.md, T-2455 *.py) and still skipped lib/seeds/*.yaml.
    # Subdirectories are mirrored; missing ones are created at real-run only.
    while IFS= read -r _sv_src; do
        [ -f "$_sv_src" ] || continue
        # T-3165: real runs withhold a concurrent task's uncommitted files.
        # Detectors (dry-run / --check) are deliberately exempt.
        [ "$dry_run" = true ] || ! _sv_is_withheld "$_sv_src" || continue
        _sv_rel="${_sv_src#$FRAMEWORK_ROOT/lib/}"
        _sv_dst="$_self_vendor/lib/$_sv_rel"
        _sv_scope_skip "$_sv_src" "$_sv_dst" && continue   # T-4419
        if [ ! -f "$_sv_dst" ] || ! diff -q "$_sv_src" "$_sv_dst" > /dev/null 2>&1 || _sv_mode_differs "$_sv_src" "$_sv_dst"; then
            if [ "$dry_run" != true ]; then
                _sv_dst_dir=$(dirname "$_sv_dst")
                [ -d "$_sv_dst_dir" ] || mkdir -p "$_sv_dst_dir"
                cp "$_sv_src" "$_sv_dst"
                _sv_sync_mode "$_sv_src" "$_sv_dst"
            fi
            _sv_updated=$((_sv_updated + 1))
        fi
    done < <(_sv_source_files "$FRAMEWORK_ROOT" lib)
    if [ "$_sv_updated" -gt 0 ]; then
        # T-2239: dry-run reports what WOULD happen; real-run reports what DID.
        # Same prefix, distinct verb — preserves the count semantic for both modes
        # and prevents the message from lying about state when the cp guard above
        # is honoured. T-2240 pre-push gate's regex (`would sync`) catches this
        # class along with all six other _self_vendor_* helpers via one match.
        if [ "$dry_run" = true ]; then
            echo -e "  ${GREEN}Self-vendor:${NC} would sync $_sv_updated file(s) to .agentic-framework/lib/"
        else
            echo -e "  ${GREEN}Self-vendor:${NC} synced $_sv_updated file(s) to .agentic-framework/lib/"
        fi
    fi
    return 0
}

# T-2241 (F2 N×M follow-on): self-vendor the framework's own .tasks/templates/
# from FRAMEWORK_ROOT/.tasks/templates/ to .agentic-framework/.tasks/templates/.
# Sibling to _self_vendor_libs — same shape, same dry-run/real-run wording split,
# same structural consumer-safety. T-2240 pre-push gate greps for "would sync" —
# this helper's output uses the identical prefix so the gate catches BOTH classes
# automatically (libs + templates) with one regex.
#
# Origin: T-2240 close surfaced template drift as a sibling class — vendored copy
# of `.tasks/templates/default.md` lacked `arc_id` + `bvp_scores` comment blocks
# the master had (T-1849 / T-1918). Without this helper, every consumer vendoring
# from origin would inherit stale templates and miss schema fields.
#
# Inputs:
#   $1 — dry_run ("true" / "false"). When "true", computes what WOULD sync
#        without copying files.
# Return:
#   0 — sync completed (or nothing to sync, or consumer-skip)
_self_vendor_templates() {
    local dry_run="${1:-false}"
    local _self_vendor="$FRAMEWORK_ROOT/.agentic-framework"
    # Structural guard mirror of _self_vendor_libs: consumer's vendored copy has
    # no nested .agentic-framework/.tasks/templates/, so this branch is the
    # consumer-safe early exit. Also covers the (unlikely but valid) case of a
    # fresh framework checkout where .agentic-framework/ exists but the templates
    # dir hasn't been created yet — fall through silently.
    if [ ! -d "$_self_vendor/.tasks/templates" ]; then
        return 0
    fi
    local _svt_updated=0
    local _svt_src _svt_name _svt_dst
    for _svt_src in "$FRAMEWORK_ROOT/.tasks/templates/"*.md; do
        [ -f "$_svt_src" ] || continue
        # T-3165: real runs withhold a concurrent task's uncommitted files.
        # Detectors (dry-run / --check) are deliberately exempt.
        [ "$dry_run" = true ] || ! _sv_is_withheld "$_svt_src" || continue
        _svt_name=$(basename "$_svt_src")
        _svt_dst="$_self_vendor/.tasks/templates/$_svt_name"
        _sv_scope_skip "$_svt_src" "$_svt_dst" && continue   # T-4419
        if [ ! -f "$_svt_dst" ] || ! diff -q "$_svt_src" "$_svt_dst" > /dev/null 2>&1; then
            if [ "$dry_run" != true ]; then
                cp "$_svt_src" "$_svt_dst"
            fi
            _svt_updated=$((_svt_updated + 1))
        fi
    done
    # T-3974: the WM-001..003 workflow tasks ride along, so a vendored FRAMEWORK_ROOT
    # can seed them into a consumer (init and upgrade read them from here).
    for _svt_src in "$FRAMEWORK_ROOT/.tasks/workflow/"WM-*.md; do
        [ -f "$_svt_src" ] || continue
        [ "$dry_run" = true ] || ! _sv_is_withheld "$_svt_src" || continue
        _svt_dst="$_self_vendor/.tasks/workflow/$(basename "$_svt_src")"
        _sv_scope_skip "$_svt_src" "$_svt_dst" && continue   # T-4419
        if [ ! -f "$_svt_dst" ] || ! diff -q "$_svt_src" "$_svt_dst" > /dev/null 2>&1; then
            if [ "$dry_run" != true ]; then
                mkdir -p "$_self_vendor/.tasks/workflow"
                cp "$_svt_src" "$_svt_dst"
            fi
            _svt_updated=$((_svt_updated + 1))
        fi
    done
    if [ "$_svt_updated" -gt 0 ]; then
        if [ "$dry_run" = true ]; then
            echo -e "  ${GREEN}Self-vendor:${NC} would sync $_svt_updated template(s) to .agentic-framework/.tasks/templates/"
        else
            echo -e "  ${GREEN}Self-vendor:${NC} synced $_svt_updated template(s) to .agentic-framework/.tasks/templates/"
        fi
    fi
    return 0
}

# T-2263 (arc-006 Slice 2C): self-vendor the framework's own BVP-policy templates
# from FRAMEWORK_ROOT/policy/{value-drivers.yaml,bvp-scoring-rubric.md} to
# .agentic-framework/policy/. Sibling to _self_vendor_libs (T-2095) and
# _self_vendor_templates (T-2241) — same shape, same dry-run/real-run wording
# split, same structural consumer-safety. T-2240 pre-push gate's regex
# (`would sync`) catches all three classes (libs + templates + policy) via one
# match, so policy-file drift in the framework repo blocks push the same way
# lib/ drift does.
#
# File set: the whole of policy/ via _sv_source_files (T-5823). It was a hand-kept
# name list, extended after each miss (T-2287, T-2329, T-3064, T-3428, T-3580,
# T-4411, T-5394, T-5475), while do_vendor always shipped policy/ whole.
#
# Inputs:
#   $1 — dry_run ("true" / "false"). When "true", computes what WOULD sync
#        without copying files.
# Return:
#   0 — sync completed (or nothing to sync, or consumer-skip)
_self_vendor_policy() {
    local dry_run="${1:-false}"
    local _self_vendor="$FRAMEWORK_ROOT/.agentic-framework"
    # Structural guard mirror of siblings: consumer's vendored copy has no
    # nested .agentic-framework/policy/, so this branch is the consumer-safe
    # early exit. The framework repo carries the dir; a one-time bootstrap
    # (mkdir .agentic-framework/policy/ + cp the two templates) primed it
    # under T-2263.
    if [ ! -d "$_self_vendor/policy" ]; then
        return 0
    fi
    local _svp_updated=0
    local _svp_name _svp_src _svp_dst _svp_dst_dir
    # Subdirectory entries (T-2287: capability-overlay/tool-set.yaml) need the
    # mkdir -p below, since a fresh copy lacks the directory.
    while IFS= read -r _svp_src; do
        _svp_name="${_svp_src#$FRAMEWORK_ROOT/policy/}"
        _svp_dst="$_self_vendor/policy/$_svp_name"
        [ -f "$_svp_src" ] || continue
        _sv_scope_skip "$_svp_src" "$_svp_dst" && continue   # T-4419
        # T-3165: real runs withhold a concurrent task's uncommitted files.
        # Detectors (dry-run / --check) are deliberately exempt.
        [ "$dry_run" = true ] || ! _sv_is_withheld "$_svp_src" || continue
        if [ ! -f "$_svp_dst" ] || ! diff -q "$_svp_src" "$_svp_dst" > /dev/null 2>&1; then
            if [ "$dry_run" != true ]; then
                _svp_dst_dir="$(dirname "$_svp_dst")"
                [ -d "$_svp_dst_dir" ] || mkdir -p "$_svp_dst_dir"
                cp "$_svp_src" "$_svp_dst"
            fi
            _svp_updated=$((_svp_updated + 1))
        fi
    done < <(_sv_source_files "$FRAMEWORK_ROOT" policy)
    if [ "$_svp_updated" -gt 0 ]; then
        if [ "$dry_run" = true ]; then
            echo -e "  ${GREEN}Self-vendor:${NC} would sync $_svp_updated file(s) to .agentic-framework/policy/"
        else
            echo -e "  ${GREEN}Self-vendor:${NC} synced $_svp_updated file(s) to .agentic-framework/policy/"
        fi
    fi
    return 0
}

# T-2264: self-vendor the framework's own bin/fw shim. Fourth sibling of
# _self_vendor_libs (T-2095) / _self_vendor_templates (T-2241) / _self_vendor_policy
# (T-2263) — same shape, same dry-run/real-run wording split, same structural
# consumer-safety. T-2240 pre-push gate's regex (`would sync`) catches all four
# classes via one match.
#
# Why: developer edits bin/fw without re-vendoring → `.agentic-framework/bin/fw`
# silently diverges. Consumers vendoring from origin then inherit the stale shim.
# Caught live during T-2263 close (13-line drift after Slice 2C wiring landed in
# bin/fw without a follow-up vendor refresh).
#
# Scope intentionally narrow: ONLY bin/fw, NOT agents/. Closing agents/ drift
# is a larger surface (~30 dirs, subprocess invocations) that needs its own
# design pass.
#
# Inputs:
#   $1 — dry_run ("true" / "false"). When "true", computes what WOULD sync
#        without copying files.
# Return:
#   0 — sync completed (or nothing to sync, or consumer-skip)
_self_vendor_shim() {
    local dry_run="${1:-false}"
    local _self_vendor="$FRAMEWORK_ROOT/.agentic-framework"
    # Structural guard mirror of siblings: consumer's vendored copy has no
    # nested .agentic-framework/bin/, so this branch is the consumer-safe
    # early exit.
    if [ ! -d "$_self_vendor/bin" ]; then
        return 0
    fi
    # T-2711: ENUMERATE bin/, do not name files.
    #
    # This helper used to carry a hardcoded list — `for _shim in fw claude-fw` —
    # while the audit gate (agents/audit/audit.sh check_self_vendor_drift) scans
    # ALL of .agentic-framework/bin for `*.sh + *.py + fw + claude-fw + *.md`.
    # Everything in bin/ outside those two names was therefore gated by the audit
    # and synced by nobody: `fw vendor self` reported success, `--check` reported
    # in-sync, and the T-2240 pre-push gate still refused — pointing the operator
    # at a verb that could not fix it. Four files were in that hole:
    # hook-enable.sh, integrate-go-live.sh, migrate-horizon-null-completed.sh,
    # watchtower.sh.
    #
    # Third instance of the shape (T-2266 agents/, T-2502 claude-fw, now bin/*.sh).
    # The first two were closed by adding the missing NAME. Naming is the defect —
    # each new bin/ script silently re-opened the hole. The three sibling helpers
    # (_self_vendor_libs / _agents / _web) already enumerate; this one now matches
    # them, so the set is derived, not maintained (L-399).
    local _svs_updated=0
    local _svs_src _svs_rel _svs_dst
    while IFS= read -r _svs_src; do
        [ -f "$_svs_src" ] || continue
        # T-3165: real runs withhold a concurrent task's uncommitted files.
        # Detectors (dry-run / --check) are deliberately exempt.
        [ "$dry_run" = true ] || ! _sv_is_withheld "$_svs_src" || continue
        _svs_rel="${_svs_src#$FRAMEWORK_ROOT/bin/}"
        _svs_dst="$_self_vendor/bin/$_svs_rel"
        _sv_scope_skip "$_svs_src" "$_svs_dst" && continue   # T-4419
        if [ ! -f "$_svs_dst" ] || ! diff -q "$_svs_src" "$_svs_dst" > /dev/null 2>&1 || _sv_mode_differs "$_svs_src" "$_svs_dst"; then
            if [ "$dry_run" != true ]; then
                mkdir -p "$(dirname "$_svs_dst")"
                cp "$_svs_src" "$_svs_dst"
                _sv_sync_mode "$_svs_src" "$_svs_dst"
            fi
            _svs_updated=$((_svs_updated + 1))
        fi
    # Recursive, matching the audit's own scan. bin/ is flat today, so -maxdepth 1
    # would pass right now — and would silently re-open this exact hole the first
    # time someone adds bin/<subdir>/foo.sh. Parity means matching the gate's
    # traversal, not just its current results.
    # T-2793: enumerate EVERY file in bin/, not a name list.
    #
    # T-2711 fixed this helper to enumerate the directory instead of naming two
    # files — but kept a name FILTER (*.sh, *.py, fw, claude-fw, *.md), so the
    # hole only narrowed. `bin/fw-shim` and `bin/fw-router` are extensionless and
    # match none of them: neither was ever synced or gated. T-2304 added *.md,
    # T-2502 added claude-fw, T-2711 added enumeration; each closed the instance
    # in front of it and left the shape intact.
    #
    # bin/ holds executables and nothing else, so "every regular file" is the
    # honest predicate. agents/audit/audit.sh:check_self_vendor_drift scans bin/
    # the same way — the two must agree or the gate refuses what the helper
    # cannot fix (L-399 producer/consumer parity).
    done < <(find "$FRAMEWORK_ROOT/bin" \( -path '*/node_modules/*' -o -path '*/__pycache__/*' -o -path '*/.git/*' \) -prune -o -type f ! -name "*.pyc" -print 2>/dev/null)
    if [ "$_svs_updated" -gt 0 ]; then
        # T-2711: report the real count. This printed a hardcoded "1 file(s)"
        # regardless of how many were copied — a status line that agreed with
        # reality only by coincidence.
        if [ "$dry_run" = true ]; then
            echo -e "  ${GREEN}Self-vendor:${NC} would sync $_svs_updated file(s) to .agentic-framework/bin/"
        else
            echo -e "  ${GREEN}Self-vendor:${NC} synced $_svs_updated file(s) to .agentic-framework/bin/"
        fi
    fi
    return 0
}

# T-2266: self-vendor the framework's own agents/ tree. Fifth sibling of
# _self_vendor_libs (T-2095) / _self_vendor_templates (T-2241) / _self_vendor_policy
# (T-2263) / _self_vendor_shim (T-2264). Same shape, same dry-run/real-run wording
# split, same structural consumer-safety. T-2240 pre-push gate's regex
# (`would sync`) catches all five classes via one match.
#
# Why: agents/ holds *.sh + *.py executed by the framework (audit, context,
# task-create, dispatch, etc.). Developer edits agents/ without re-vendoring →
# `.agentic-framework/agents/` silently diverges. Audit at agents/audit/audit.sh:1534
# scans bin+lib+agents+web for drift; agents/ was flagged on the same regex but
# `fw vendor self` could not fix it pre-T-2266. Mitigation pointed at full
# `fw vendor` (consumer-direction) — wrong tool, wrong direction.
#
# Recursive: agents/ has subdirectories (audit/, context/, git/, ...). Helper
# mirrors the directory tree under .agentic-framework/agents/, creating missing
# subdirs at real-run only.
#
# File set: the whole subtree via _sv_source_files (T-5823), the same enumeration
# audit.sh:check_self_vendor_drift uses. It was an extension list (T-2266, T-2304),
# which left agents/git/lib/*.txt and agents/testhost/template/ out of the copy.
#
# Inputs:
#   $1 — dry_run ("true" / "false"). When "true", computes what WOULD sync
#        without copying files (and without creating directories).
# Return:
#   0 — sync completed (or nothing to sync, or consumer-skip)
_self_vendor_agents() {
    local dry_run="${1:-false}"
    local _self_vendor="$FRAMEWORK_ROOT/.agentic-framework"
    # Structural guard mirror of siblings: consumer's vendored copy has no
    # nested .agentic-framework/agents/, so this branch is the consumer-safe
    # early exit.
    if [ ! -d "$_self_vendor/agents" ]; then
        return 0
    fi
    local _sva_updated=0
    local _sva_src _sva_rel _sva_dst _sva_dst_dir
    while IFS= read -r _sva_src; do
        [ -f "$_sva_src" ] || continue
        # T-3165: real runs withhold a concurrent task's uncommitted files.
        # Detectors (dry-run / --check) are deliberately exempt.
        [ "$dry_run" = true ] || ! _sv_is_withheld "$_sva_src" || continue
        _sva_rel="${_sva_src#$FRAMEWORK_ROOT/agents/}"
        _sva_dst="$_self_vendor/agents/$_sva_rel"
        _sv_scope_skip "$_sva_src" "$_sva_dst" && continue   # T-4419
        if [ ! -f "$_sva_dst" ] || ! diff -q "$_sva_src" "$_sva_dst" > /dev/null 2>&1 || _sv_mode_differs "$_sva_src" "$_sva_dst"; then
            if [ "$dry_run" != true ]; then
                _sva_dst_dir=$(dirname "$_sva_dst")
                [ -d "$_sva_dst_dir" ] || mkdir -p "$_sva_dst_dir"
                cp "$_sva_src" "$_sva_dst"
                _sv_sync_mode "$_sva_src" "$_sva_dst"
            fi
            _sva_updated=$((_sva_updated + 1))
        fi
    done < <(_sv_source_files "$FRAMEWORK_ROOT" agents)
    if [ "$_sva_updated" -gt 0 ]; then
        if [ "$dry_run" = true ]; then
            echo -e "  ${GREEN}Self-vendor:${NC} would sync $_sva_updated agents/ file(s) to .agentic-framework/agents/"
        else
            echo -e "  ${GREEN}Self-vendor:${NC} synced $_sva_updated agents/ file(s) to .agentic-framework/agents/"
        fi
    fi
    return 0
}

# T-2267: self-vendor the framework's own web/ tree. Sixth (and current-final)
# sibling of _self_vendor_libs (T-2095) / _self_vendor_templates (T-2241) /
# _self_vendor_policy (T-2263) / _self_vendor_shim (T-2264) / _self_vendor_agents
# (T-2266). Same shape, same dry-run/real-run wording split, same structural
# consumer-safety. T-2240 pre-push gate's regex (`would sync`) catches all six
# classes via one match.
#
# Why: web/ holds *.sh + *.py — Flask app, blueprints, shared helpers, smoke
# tests. Developer edits web/ without re-vendoring → `.agentic-framework/web/`
# silently diverges. Audit at agents/audit/audit.sh:1534 scans bin+lib+agents+web
# for drift; pre-T-2267 web/ was flagged but `fw vendor self` could not fix it
# (mitigation pointed at full `fw vendor` — wrong tool, wrong direction).
#
# Recursive: web/ has subdirectories (blueprints/, etc.). Helper mirrors the
# directory tree under .agentic-framework/web/, creating missing subdirs at
# real-run only.
#
# File set: the whole subtree via _sv_source_files (T-5823), the same enumeration
# audit.sh:check_self_vendor_drift uses. It was an extension list (T-2267, T-2412),
# which left web/requirements.txt stale in the copy.
#
# Inputs:
#   $1 — dry_run ("true" / "false"). When "true", computes what WOULD sync
#        without copying files (and without creating directories).
# Return:
#   0 — sync completed (or nothing to sync, or consumer-skip)
_self_vendor_web() {
    local dry_run="${1:-false}"
    local _self_vendor="$FRAMEWORK_ROOT/.agentic-framework"
    # Structural guard mirror of siblings: consumer's vendored copy has no
    # nested .agentic-framework/web/, so this branch is the consumer-safe
    # early exit.
    if [ ! -d "$_self_vendor/web" ]; then
        return 0
    fi
    local _svw_updated=0
    local _svw_src _svw_rel _svw_dst _svw_dst_dir
    while IFS= read -r _svw_src; do
        [ -f "$_svw_src" ] || continue
        # T-3165: real runs withhold a concurrent task's uncommitted files.
        # Detectors (dry-run / --check) are deliberately exempt.
        [ "$dry_run" = true ] || ! _sv_is_withheld "$_svw_src" || continue
        _svw_rel="${_svw_src#$FRAMEWORK_ROOT/web/}"
        _svw_dst="$_self_vendor/web/$_svw_rel"
        _sv_scope_skip "$_svw_src" "$_svw_dst" && continue   # T-4419
        if [ ! -f "$_svw_dst" ] || ! diff -q "$_svw_src" "$_svw_dst" > /dev/null 2>&1 || _sv_mode_differs "$_svw_src" "$_svw_dst"; then
            if [ "$dry_run" != true ]; then
                _svw_dst_dir=$(dirname "$_svw_dst")
                [ -d "$_svw_dst_dir" ] || mkdir -p "$_svw_dst_dir"
                cp "$_svw_src" "$_svw_dst"
                _sv_sync_mode "$_svw_src" "$_svw_dst"
            fi
            _svw_updated=$((_svw_updated + 1))
        fi
    done < <(_sv_source_files "$FRAMEWORK_ROOT" web)
    if [ "$_svw_updated" -gt 0 ]; then
        if [ "$dry_run" = true ]; then
            echo -e "  ${GREEN}Self-vendor:${NC} would sync $_svw_updated web/ file(s) to .agentic-framework/web/"
        else
            echo -e "  ${GREEN}Self-vendor:${NC} synced $_svw_updated web/ file(s) to .agentic-framework/web/"
        fi
    fi
    return 0
}

# T-4392: self-vendor the framework's own tools/ tree. Sibling of _self_vendor_agents
# / _self_vendor_web, same shape and the same "would sync" wording, so --check and the
# T-2240 pre-push gate pick it up with no new regex.
#
# Why: do_vendor ships `tools` whole to consumers (T-2942) because `fw corpus explain`
# execs $FRAMEWORK_ROOT/tools/corpus_explain.py — and wherever the vendored fw runs,
# FRAMEWORK_ROOT is .agentic-framework/. The tracked .agentic-framework/tools/ had no
# helper here, so it went stale (corpus_spec.py, bpmn_to_tasks.py) behind a green
# --check and a green audit.
#
# Filter: every file under tools/ except __pycache__/ and *.pyc — the same scope
# do_vendor copies, so the self-vendored tree matches what a consumer receives.
#
# Inputs:  $1 — dry_run ("true"/"false")
# Return:  0 always (nothing to sync, or consumer-skip)
_self_vendor_tools() {
    local dry_run="${1:-false}"
    local _self_vendor="$FRAMEWORK_ROOT/.agentic-framework"
    # Consumer-safety mirror of the siblings: a consumer's vendored copy has no
    # nested .agentic-framework/tools/, so this is the early exit there.
    if [ ! -d "$_self_vendor/tools" ] || [ ! -d "$FRAMEWORK_ROOT/tools" ]; then
        return 0
    fi
    local _svx_updated=0
    local _svx_src _svx_rel _svx_dst _svx_dst_dir
    while IFS= read -r _svx_src; do
        [ -f "$_svx_src" ] || continue
        # T-3165: real runs withhold a concurrent task's uncommitted files.
        # Detectors (dry-run / --check) are deliberately exempt.
        [ "$dry_run" = true ] || ! _sv_is_withheld "$_svx_src" || continue
        _svx_rel="${_svx_src#$FRAMEWORK_ROOT/tools/}"
        _svx_dst="$_self_vendor/tools/$_svx_rel"
        _sv_scope_skip "$_svx_src" "$_svx_dst" && continue   # T-4419
        if [ ! -f "$_svx_dst" ] || ! diff -q "$_svx_src" "$_svx_dst" > /dev/null 2>&1 || _sv_mode_differs "$_svx_src" "$_svx_dst"; then
            if [ "$dry_run" != true ]; then
                _svx_dst_dir=$(dirname "$_svx_dst")
                [ -d "$_svx_dst_dir" ] || mkdir -p "$_svx_dst_dir"
                cp "$_svx_src" "$_svx_dst"
                _sv_sync_mode "$_svx_src" "$_svx_dst"
            fi
            _svx_updated=$((_svx_updated + 1))
        fi
    done < <(find "$FRAMEWORK_ROOT/tools" \( -path '*/__pycache__' -o -path '*/node_modules' -o -path '*/.git' \) -prune -o -type f ! -name "*.pyc" -print 2>/dev/null)
    if [ "$_svx_updated" -gt 0 ]; then
        if [ "$dry_run" = true ]; then
            echo -e "  ${GREEN}Self-vendor:${NC} would sync $_svx_updated tools/ file(s) to .agentic-framework/tools/"
        else
            echo -e "  ${GREEN}Self-vendor:${NC} synced $_svx_updated tools/ file(s) to .agentic-framework/tools/"
        fi
    fi
    return 0
}

# T-2661: self-vendor the framework's ROOT single-file payload — the files
# do_vendor's includes list names at the repo root rather than as a tree:
# .secret-scan-patterns / .secret-scan-allowlist (T-2656: the scanner's data,
# without which a vendored scanner runs patternless), status-transitions.yaml
# (T-2674) and metrics.sh. No sibling covered them, so the tracked
# .agentic-framework/.secret-scan-allowlist sat 666 bytes behind its source
# behind a green --check and a green audit. Same "would sync" wording as the
# siblings, so --check and the T-2240 pre-push gate pick it up with no new regex.
# Parity: agents/audit/audit.sh:check_self_vendor_drift scans the same list.
#
# Inputs:  $1 — dry_run ("true"/"false")
# Return:  0 always (nothing to sync, or consumer-skip)
_SELF_VENDOR_ROOT_DATA=".secret-scan-patterns .secret-scan-allowlist status-transitions.yaml metrics.sh"
_self_vendor_root_data() {
    local dry_run="${1:-false}"
    local _self_vendor="$FRAMEWORK_ROOT/.agentic-framework"
    # Consumer-safety mirror of the siblings: a consumer's vendored copy has no
    # nested .agentic-framework/, so this is the early exit there.
    [ -d "$_self_vendor" ] || return 0
    local _svr_updated=0
    local _svr_rel _svr_src _svr_dst
    for _svr_rel in $_SELF_VENDOR_ROOT_DATA; do
        _svr_src="$FRAMEWORK_ROOT/$_svr_rel"
        _svr_dst="$_self_vendor/$_svr_rel"
        [ -f "$_svr_src" ] || continue
        # T-3165: real runs withhold a concurrent task's uncommitted files.
        [ "$dry_run" = true ] || ! _sv_is_withheld "$_svr_src" || continue
        _sv_scope_skip "$_svr_src" "$_svr_dst" && continue   # T-4419
        if [ ! -f "$_svr_dst" ] || ! cmp -s "$_svr_src" "$_svr_dst" || _sv_mode_differs "$_svr_src" "$_svr_dst"; then
            if [ "$dry_run" != true ]; then
                cp "$_svr_src" "$_svr_dst"
                _sv_sync_mode "$_svr_src" "$_svr_dst"
            fi
            _svr_updated=$((_svr_updated + 1))
        fi
    done
    if [ "$_svr_updated" -gt 0 ]; then
        if [ "$dry_run" = true ]; then
            echo -e "  ${GREEN}Self-vendor:${NC} would sync $_svr_updated root data file(s) to .agentic-framework/"
        else
            echo -e "  ${GREEN}Self-vendor:${NC} synced $_svr_updated root data file(s) to .agentic-framework/"
        fi
    fi
    return 0
}

# T-2793 (OBS-151): self-vendor the VERSION file. Seventh sibling of
# _self_vendor_libs / _templates / _policy / _shim / _agents / _web.
#
# Why it was missing and why that matters more now. `fw vendor self` synced six
# classes of CONTENT and never the copy's identity, so .agentic-framework/VERSION
# held whatever the last full `do_vendor` wrote — measured at 1.6.234 against a
# source at 1.6.114, a number from a different era. Anything comparing the two
# (fw_version_relation, doctor's pinned-vs-installed, consumer-recovery ordering)
# was reasoning about a version nothing had ever run.
#
# It stops being cosmetic once the CLI is vendored (T-2793): a vendored copy has
# no .git, so _derive_version falls through to this file, and VERSION becomes the
# ONLY statement of which framework a consumer is running.
#
# SYNC-ONLY — bin/fw calls this outside the --check set, and that asymmetry is the
# whole design. The VERSION file is rewritten in the working tree on every commit
# (it carries the git-derived major.minor.commits-since-tag; measured 1.6.114 ->
# 1.6.120 across six commits in one session). A checked class would therefore go
# red again the moment you commit the sync that cleared it — the T-2240 pre-push
# gate refuses, `fw vendor self` fixes it, the commit re-breaks it. A gate that
# cannot be satisfied is worse than one that does not fire.
#
# Stated plainly because it IS the unwitnessable-check shape (T-2726): a sync with
# no verifier. Accepted here only because the drift is guaranteed rather than
# occasional, harmless between vendor runs, and cleared by every mutating run. If
# VERSION ever stops moving per commit, this belongs back inside --check.
#
# (An earlier revision of this comment claimed VERSION "moves only at release" and
# used that to justify checking it. That was wrong — the per-commit rewrite was
# observed immediately afterwards. Left recorded rather than deleted: the claim
# was load-bearing for the design and the correction is the reason it changed.)
#
# Inputs:  $1 — dry_run ("true"/"false")
# Return:  0 always (nothing to sync, or consumer-skip)
_self_vendor_version() {
    local dry_run="${1:-false}"
    local _self_vendor="$FRAMEWORK_ROOT/.agentic-framework"
    local _svv_src="$FRAMEWORK_ROOT/VERSION"
    local _svv_dst="$_self_vendor/VERSION"
    # Consumer-safety mirror of the siblings: a consumer's vendored copy has no
    # nested .agentic-framework/, so this is the early exit there.
    [ -d "$_self_vendor" ] || return 0
    [ -f "$_svv_src" ] || return 0
    if [ ! -f "$_svv_dst" ] || ! diff -q "$_svv_src" "$_svv_dst" >/dev/null 2>&1; then
        if [ "$dry_run" = true ]; then
            echo -e "  ${GREEN}Self-vendor:${NC} would sync VERSION ($(tr -d '\n' < "$_svv_dst" 2>/dev/null || echo none) → $(tr -d '\n' < "$_svv_src")) to .agentic-framework/"
        else
            cp "$_svv_src" "$_svv_dst"
            echo -e "  ${GREEN}Self-vendor:${NC} synced VERSION ($(tr -d '\n' < "$_svv_src")) to .agentic-framework/"
        fi
    fi
    return 0
}

# T-3064: read `vendored_path:` out of a designer pin without a YAML parser.
#
# grep/sed rather than python3 on purpose: the only other caller is do_vendor in
# bin/fw, which must work on a fresh machine carrying nothing beyond bash and
# coreutils (§Consumer-Facing Command Hygiene, T-1633). That caller inlines the
# same four lines rather than sourcing this file — see the note at its use site
# for why a shared definition was rejected there.
#
# Capture-then-strip, never `grep | sed` on a live producer (L-387).
#
# Inputs:  $1 — path to a designer-pin.yaml
# Output:  the relative artifact path, or nothing when the key is absent
# Return:  0 always (absence is a valid answer, not an error)
_designer_pin_vendored_path() {
    _designer_pin_path "$1" vendored_path
}

# T-4836: the same read for any *_path key of the pin. validator_path (T-4830)
# names 832's validator, delivered beside the build by every path below.
#
# Inputs:  $1 — path to a designer-pin.yaml; $2 — key (vendored_path | validator_path)
# Output:  the relative path, or nothing when the key is absent
# Return:  0 always
_designer_pin_path() {
    local _dpv_pin="$1" _dpv_key="$2" _dpv_line
    _dpv_line="$(grep -E "^${_dpv_key}:" "$_dpv_pin" 2>/dev/null | head -1 || true)"
    [ -n "$_dpv_line" ] || return 0
    _dpv_line="${_dpv_line#"${_dpv_key}":}"
    _dpv_line="${_dpv_line%%#*}"
    printf '%s' "$_dpv_line" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//' -e 's/^"//' -e 's/"$//'
    return 0
}

# T-4836: the pin keys whose files are delivered (vendored, self-vendored,
# installed). One list, so a new pinned file is one word here.
_DESIGNER_PIN_PATH_KEYS="vendored_path validator_path"

# T-3064 (A2/A5): self-vendor the SINGLE PINNED Workflow Designer build from
# FRAMEWORK_ROOT/vendor/designer/<pinned> into .agentic-framework/vendor/designer/.
# Eighth sibling of _self_vendor_libs (T-2095) / _templates (T-2241) / _policy
# (T-2263) / _shim (T-2264) / _agents (T-2266) / _web (T-2267) / _version (T-2793)
# — same shape, same dry-run/real-run wording split, so the T-2240 pre-push gate's
# `would sync` regex catches this class through the same one match.
#
# ONE FILE, NOT THE DIRECTORY. vendor/designer/ holds nine historical builds
# (~7.7 MB) of which exactly one is pinned; vendoring the directory would put the
# framework repo's release history into every consumer. The pinned name is read
# from policy/designer-pin.yaml `vendored_path:`, so a pin bump retargets the sync
# by itself — and the superseded build is pruned from the vendored tree rather
# than left to accumulate.
#
# Why the artifact is vendored at all (the A5 decision, recorded in T-3064's
# `## Decisions`): the DECLARATION was already vendored and the ARTIFACT was not,
# so every consumer carried a pin naming a file it had never been given.
# Fetch-at-onboarding was rejected — 832-Workflow-designer lives on an internal
# OneDev a consumer may have no route or credentials to, which would put a network
# round-trip in the one path that must not fail open (A4).
#
# Inputs:
#   $1 — dry_run ("true" / "false"). When "true", computes what WOULD sync
#        without copying files.
# Return:
#   0 — sync completed (or nothing to sync, or consumer-skip)
_self_vendor_designer() {
    local dry_run="${1:-false}"
    local _self_vendor="$FRAMEWORK_ROOT/.agentic-framework"
    local _svd_pin="$FRAMEWORK_ROOT/policy/designer-pin.yaml"
    # Consumer-safety mirror of the siblings: a consumer's vendored copy has no
    # nested .agentic-framework/, so this is the early exit there.
    [ -d "$_self_vendor" ] || return 0
    [ -f "$_svd_pin" ] || return 0
    # T-4836: one pass per pinned file (build, then validator).
    local _svd_key _svd_rel _svd_src _svd_dst _svd_updated _svd_pruned _svd_dir _svd_old _svd_base _svd_what
    for _svd_key in $_DESIGNER_PIN_PATH_KEYS; do
        _svd_rel="$(_designer_pin_path "$_svd_pin" "$_svd_key")"
        [ -n "$_svd_rel" ] || continue
        _svd_src="$FRAMEWORK_ROOT/$_svd_rel"
        _svd_dst="$_self_vendor/$_svd_rel"
        # No source file: nothing to sync, and NOT this helper's job to report it.
        # `fw doctor` already WARNs on pinned-but-absent (T-3064 A1) at the surface an
        # operator reads; a second voice here would fire on every vendor run.
        [ -f "$_svd_src" ] || continue
        if _sv_scope_skip "$_svd_src" "$_svd_dst"; then   # T-4419
            continue
        fi

        _svd_updated=0
        _svd_pruned=0
        _svd_dir="$(dirname "$_svd_dst")"

        if [ ! -f "$_svd_dst" ] || ! cmp -s "$_svd_src" "$_svd_dst"; then
            if [ "$dry_run" != true ]; then
                [ -d "$_svd_dir" ] || mkdir -p "$_svd_dir"
                # rm first: the vendored copy is installed 0444 (never edited in
                # place, same contract as `fw designer sync`), so cp over it fails.
                rm -f "$_svd_dst"
                cp "$_svd_src" "$_svd_dst"
                chmod 0444 "$_svd_dst"
            fi
            _svd_updated=1
        fi

        # Prune superseded versions so a pin bump does not leave the old file
        # behind — a vendored tree that accumulates one ~900 KB build per release is
        # the directory-vendoring outcome arriving slowly. Siblings share the pinned
        # name up to its version: <stem>-<version>.<ext>.
        _svd_base="$(basename "$_svd_rel")"
        if [ -d "$_svd_dir" ]; then
            for _svd_old in "$_svd_dir/${_svd_base%%-[0-9]*}"-*."${_svd_base##*.}"; do
                [ -f "$_svd_old" ] || continue
                # `[ a = b ] && continue` would be an AND-list evaluating to 1 on the
                # common (non-matching) branch, and this file is sourced into bin/fw's
                # `set -e` — which would abort the whole vendor run on the first
                # superseded build it found. Explicit if, deliberately.
                if [ "$_svd_old" = "$_svd_dst" ]; then
                    continue
                fi
                [ "$dry_run" = true ] || rm -f "$_svd_old"
                _svd_pruned=$((_svd_pruned + 1))
            done
        fi

        if [ "$_svd_updated" -gt 0 ] || [ "$_svd_pruned" -gt 0 ]; then
            _svd_what="$_svd_updated file(s)"
            if [ "$_svd_pruned" -gt 0 ]; then
                _svd_what="$_svd_what + $_svd_pruned superseded"
            fi
            if [ "$dry_run" = true ]; then
                echo -e "  ${GREEN}Self-vendor:${NC} would sync $_svd_what to .agentic-framework/$(dirname "$_svd_rel")/"
            else
                echo -e "  ${GREEN}Self-vendor:${NC} synced $_svd_what to .agentic-framework/$(dirname "$_svd_rel")/"
            fi
        fi
    done
    return 0
}

# T-5609 (T-5563 GO, slice 3): bring the consumer's component cards onto the
# declared fabric vocabulary, once per upgrade, with the consumer's OWN vendored
# normalizer (agents/fabric/lib/normalize.py, T-5608) — the copy step 4b just
# wrote. Called only after the vendor step succeeded.
#
# A live run applies; --dry-run previews with the framework's normalizer (the
# one the vendor step would deliver) and writes nothing. Unmapped kinds or node
# types are left as they are and listed with the command to inspect them. The
# step never fails the upgrade: the new framework is already written, and a
# failure here would leave a half-state. Nothing is committed in the consumer;
# changed cards join the "commit these" list (T-4697).
#
# Inputs: $1 — target project dir; $2 — dry_run ("true"/"false")
# Return: 0 always.
_t5609_fabric_normalize() {
    local target_dir="$1" dry_run="${2:-false}"
    local comps="$target_dir/.fabric/components" norm out rc=0 changed unmapped
    local inspect="cd $(_fw_quote_word "$target_dir") && .agentic-framework/bin/fw fabric normalize"
    if [ ! -d "$comps" ]; then
        echo -e "  ${CYAN}SKIP${NC}  no .fabric/components — nothing to normalize"
        return 0
    fi
    if [ "$dry_run" = true ]; then
        norm="$FRAMEWORK_ROOT/agents/fabric/lib/normalize.py"
    else
        norm="$target_dir/.agentic-framework/agents/fabric/lib/normalize.py"
    fi
    if [ ! -f "$norm" ]; then
        echo -e "  ${CYAN}SKIP${NC}  the vendored framework has no fabric normalizer ($norm)"
        return 0
    fi
    if ! command -v python3 >/dev/null 2>&1; then
        echo -e "  ${YELLOW}WARN${NC}  python3 not found — cards not normalized. Later: $inspect --apply"
        return 0
    fi
    out=$(mktemp "${TMPDIR:-/tmp}/fw-upgrade-normalize.XXXXXX") || {
        echo -e "  ${YELLOW}WARN${NC}  could not create a temp file — cards not normalized. Later: $inspect --apply"
        return 0
    }
    if [ "$dry_run" = true ]; then
        ( cd "$target_dir" && python3 -I "$norm" .fabric/components --limit 10 ) > "$out" 2>&1 || rc=$?
    else
        ( cd "$target_dir" && python3 -I "$norm" .fabric/components --apply --limit 10 ) > "$out" 2>&1 || rc=$?
    fi
    changed=$(sed -n 's/.*##CHANGED=\([0-9]*\)##.*/\1/p' "$out" | tail -1)
    unmapped=$(sed -n 's/.*##UNMAPPED=\([0-9]*\)##.*/\1/p' "$out" | tail -1)
    if [ -z "$changed" ] || { [ "$rc" -ne 0 ] && [ "$rc" -ne 1 ]; }; then
        # Refused (relation count would change) or crashed: nothing was written.
        echo -e "  ${YELLOW}WARN${NC}  fabric normalize did not run to completion (exit $rc) — no card written:"
        awk 'NR<=8 {print "    " $0}' "$out"
        echo "    Inspect: $inspect"
        rm -f "$out"
        return 0
    fi
    if [ "$dry_run" = true ]; then
        if [ "$changed" -gt 0 ]; then
            echo -e "  ${CYAN}WOULD UPDATE${NC}  fabric normalize would change $changed card(s) in .fabric/components"
        else
            echo -e "  ${GREEN}OK${NC}  0 cards changed — cards already on the declared vocabulary"
        fi
    elif [ "$changed" -gt 0 ]; then
        _t4697_wrote .fabric/components/
        echo -e "  ${GREEN}UPDATED${NC}  $changed cards changed — edge kinds/node types renamed, depended_by regenerated (relations unchanged)"
        echo "    The cards changed in your working tree and are not committed: review and commit .fabric/components"
    else
        echo -e "  ${GREEN}OK${NC}  0 cards changed — cards already on the declared vocabulary"
    fi
    if [ "${unmapped:-0}" -gt 0 ]; then
        echo -e "  ${YELLOW}NOTE${NC}  $unmapped unmapped edge kind(s)/node type(s) left as they are (upgrade continues):"
        grep '^  ? unmapped' "$out" | sed 's/^  /    /'
        echo "    Inspect: $inspect"
    else
        # T-5613: state the zero, so "nothing unmapped" is not left to inference.
        echo "    unmapped: 0 edge kinds/node types"
    fi
    rm -f "$out"
    return 0
}

# T-4672: re-install the pinned Workflow Designer into a CONSUMER after step 4b
# refreshed its vendored copy. A consumer holds two copies: the vendored build in
# .agentic-framework/vendor/designer/ (do_vendor refreshes it) and the INSTALLED
# build at <project>/<vendored_path>, which `fw designer status` and /designer
# read. Only `fw init` ever installed, so every pin bump left an upgraded
# consumer NOT SYNCED until someone ran `fw designer install` (832, be.3).
#
# Only where a designer was already installed (any *.html in the install dir):
# upgrade keeps what the project has current, it does not onboard new features.
# The install itself is fw_init_install_designer (lib/init.sh) — same verify-
# against-pin, same outcome wording — run with FRAMEWORK_ROOT on the vendored
# copy, which is the pin `fw designer status` reads afterwards.
#
# Inputs: $1 — target project dir; $2 — dry_run ("true"/"false")
# Return: 0 always (advisory, like the init step); prints nothing when there is
# nothing to do.
_t4672_sync_designer() {
    local target_dir="$1" dry_run="${2:-false}"
    local vendored="$target_dir/.agentic-framework"
    # Dry run: the vendored pin has not been refreshed yet, so read the incoming one.
    local src_root="$vendored"
    [ "$dry_run" = true ] && src_root="$FRAMEWORK_ROOT"
    local rel
    rel="$(_designer_pin_vendored_path "$src_root/policy/designer-pin.yaml")"
    [ -n "$rel" ] || return 0

    local inst_dir="$target_dir/$(dirname "$rel")" _f _installed=0
    for _f in "$inst_dir"/*.html; do
        if [ -f "$_f" ]; then _installed=1; break; fi
    done
    [ "$_installed" -eq 1 ] || return 0
    # T-4836: current only when the validator (if pinned) is installed too — every
    # consumer upgraded before T-4836 has the build and no validator.
    local vrel _current=0
    vrel="$(_designer_pin_path "$src_root/policy/designer-pin.yaml" validator_path)"
    if [ -f "$target_dir/$rel" ] && [ -f "$src_root/$rel" ] && cmp -s "$target_dir/$rel" "$src_root/$rel"; then
        _current=1
        if [ -n "$vrel" ] && [ -f "$src_root/$vrel" ] && ! cmp -s "$target_dir/$vrel" "$src_root/$vrel" 2>/dev/null; then
            _current=0
        fi
    fi
    if [ "$_current" -eq 1 ]; then
        _t4736_prune_root_designer "$target_dir" "$rel" "$src_root" "$dry_run"
        return 0
    fi

    if [ "$dry_run" = true ]; then
        echo -e "  ${CYAN}WOULD INSTALL${NC}  Workflow Designer $(basename "$rel") (the installed build does not match the new pin)"
        _t4736_prune_root_designer "$target_dir" "$rel" "$src_root" "$dry_run"
        return 0
    fi
    _t4697_wrote "$(dirname "$rel")/"
    FRAMEWORK_ROOT="$vendored" fw_init_install_designer "$target_dir"
    # Prune only once the pinned build is really in place: a refused install
    # must not also take away the build the project was using.
    [ -f "$target_dir/$rel" ] && _t4736_prune_root_designer "$target_dir" "$rel" "$src_root" "$dry_run"
    return 0
}

# T-4736: prune superseded Workflow Designer builds from the consumer ROOT
# (<project>/vendor/designer/). _self_vendor_designer prunes the vendored tree;
# nothing pruned the installed copy, so every pin bump left ~1.2 MB behind
# (050 be.16: an untracked 0.25.0 and a tracked 0.14.0 next to 0.26.0).
#
# A superseded build is deleted ONLY when both hold:
#   - it is untracked in the consumer's git (a tracked file is the project's
#     decision, and deleting it would show up as an unasked-for change), and
#   - it is byte-identical to the build of the same name that AEF published
#     (FRAMEWORK_ROOT/vendor/designer/ keeps every released build), so a file
#     the user wrote or edited under a designer-like name is never touched.
# Everything else is listed with the command that removes it, and kept.
# T-4823: except a TRACKED build that is byte-identical to the published one
# and unchanged against HEAD: it is removed and journalled (_t4697_wrote), so
# the T-4692 commit list's git add line stages its removal together with the
# new build. Kept, it sat outside that line and got committed next to the new
# one (055 be.37). A tracked build with local changes is still kept.
#
# T-5475: the rule above found too little. AEF's own vendor/designer/ stopped
# keeping every build (T-5273 onward delete the previous one at a re-pin), so a
# consumer's 0.43.0 … 0.52.0 had no same-named copy to compare with, and
# validate-workflow-*.py was never looked at. 010 be.82 held five builds and
# eight validators. A superseded file now counts as published ("known") only
# when ALL hold:
#   - its name is exactly aef-workflow-designer-<ver>.html or
#     validate-workflow-<ver>.py, <ver> = X.Y.Z or X.Y.Z-be.N;
#   - <ver> is OLDER than the pin's version (lib/designer-version.sh, semver);
#   - its sha256 is a published sha for that kind and version: a row of
#     policy/designer-published-shas.tsv (mined from the pin's git history by
#     tools/designer-published-shas.sh), the current pin itself, or the sha of
#     the same-named file AEF still ships.
# The pinned build and validator are never touched; anything newer, unknown or
# modified is kept and named with the reason.
#
# Inputs: $1 target dir, $2 pinned rel path, $3 pin source root, $4 dry_run
# Return: 0 always (advisory).
_t5475_sha256() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" 2>/dev/null | awk '{print $1}'
    else
        shasum -a 256 "$1" 2>/dev/null | awk '{print $1}'
    fi
}

# _t5475_known_sha <kind> <ver> <sha> <src_root>: 0 when <sha> is published for <kind> <ver>.
_t5475_known_sha() {
    local kind="$1" ver="$2" sha="$3" src_root="$4" _r _t _pin _pv _name
    [ -n "$sha" ] || return 1
    for _r in "$FRAMEWORK_ROOT" "$src_root"; do
        _t="$_r/policy/designer-published-shas.tsv"
        if [ -f "$_t" ] && awk -F'\t' -v k="$kind" -v v="$ver" -v s="$sha" \
            '$1==k && $2==v && $3==s {f=1} END {exit !f}' "$_t"; then
            return 0
        fi
        _pin="$_r/policy/designer-pin.yaml"
        if [ "$kind" = designer ] && [ -f "$_pin" ]; then
            _pv="$(_designer_pin_path "$_pin" version)"
            [ "$_pv" = "$ver" ] && [ "$(_designer_pin_path "$_pin" sha256)" = "$sha" ] && return 0
        elif [ "$kind" = validator ] && [ -f "$_pin" ]; then
            _pv="$(basename "$(_designer_pin_path "$_pin" validator_path)")"
            [ "$_pv" = "validate-workflow-$ver.py" ] && [ "$(_designer_pin_path "$_pin" validator_sha256)" = "$sha" ] && return 0
        fi
        if [ "$kind" = designer ]; then _name="aef-workflow-designer-$ver.html"; else _name="validate-workflow-$ver.py"; fi
        if [ -f "$_r/vendor/designer/$_name" ] && [ "$(_t5475_sha256 "$_r/vendor/designer/$_name")" = "$sha" ]; then
            return 0
        fi
    done
    return 1
}

_t4736_prune_root_designer() {
    local target_dir="$1" rel="$2" src_root="$3" dry_run="${4:-false}"
    local rdir="$(dirname "$rel")" _f _name _rel_f _known _tracked _kind _ver _cmp _why
    local _pin="$src_root/policy/designer-pin.yaml" _pinver _vrel
    [ "$(type -t designer_version_cmp)" = function ] || \
        source "$(dirname "${BASH_SOURCE[0]}")/designer-version.sh"
    _pinver="$(_designer_pin_path "$_pin" version)"
    _vrel="$(_designer_pin_path "$_pin" validator_path)"
    for _f in "$target_dir/$rdir"/aef-workflow-designer-*.html "$target_dir/$rdir"/validate-workflow-*.py; do
        [ -f "$_f" ] || continue
        _name="$(basename "$_f")"
        _rel_f="$rdir/$_name"
        if [ "$_rel_f" = "$rel" ] || { [ -n "$_vrel" ] && [ "$_rel_f" = "$_vrel" ]; }; then
            continue
        fi
        _kind=""; _ver=""
        if [[ "$_name" =~ ^aef-workflow-designer-([0-9]+\.[0-9]+\.[0-9]+(-be\.[0-9]+)?)\.html$ ]]; then
            _kind=designer; _ver="${BASH_REMATCH[1]}"
        elif [[ "$_name" =~ ^validate-workflow-([0-9]+\.[0-9]+\.[0-9]+(-be\.[0-9]+)?)\.py$ ]]; then
            _kind=validator; _ver="${BASH_REMATCH[1]}"
        fi
        _known=0; _why=""
        if [ -z "$_kind" ]; then
            _why="its name is not a published designer or validator name"
        elif [ -z "$_pinver" ]; then
            _why="the pin names no version to compare with"
        else
            _cmp="$(designer_version_cmp "$_ver" "$_pinver")"
            if [ "$_cmp" != "-1" ]; then
                _why="$_ver is not older than the pinned $_pinver"
            elif _t5475_known_sha "$_kind" "$_ver" "$(_t5475_sha256 "$_f")" "$src_root"; then
                _known=1
            else
                _why="does not match any published AEF build (sha256 differs from the published $_kind $_ver)"
            fi
        fi
        _tracked=0
        if git -C "$target_dir" ls-files --error-unmatch -- "$_rel_f" >/dev/null 2>&1; then
            _tracked=1
        fi
        if [ "$_tracked" -eq 1 ] && { [ "$_known" -eq 0 ] || ! git -C "$target_dir" diff --quiet HEAD -- "$_rel_f" 2>/dev/null; }; then
            [ -n "$_why" ] || _why="has local changes"
            echo -e "  ${YELLOW}KEPT${NC}  superseded designer build $_rel_f is tracked in git ($_why) — remove it with: ${BOLD}cd $target_dir && git rm $_rel_f${NC}"
        elif [ "$_tracked" -eq 1 ] && [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD REMOVE${NC}  superseded designer build $_rel_f (tracked, identical to the published AEF build; the commit list stages the removal)"
        elif [ "$_tracked" -eq 1 ]; then
            # T-4823: journalled, so the commit list's one git add line stages
            # the removal next to the new build (055 be.37).
            rm -f "$_f"
            _t4697_wrote "$_rel_f"
            echo -e "  ${GREEN}REMOVED${NC}  superseded designer build $_rel_f (tracked, identical to the published AEF build; stage it with the git add line below)"
        elif [ "$_known" -eq 0 ]; then
            echo -e "  ${YELLOW}KEPT${NC}  $_rel_f $_why — remove it by hand if it is not yours: ${BOLD}rm $target_dir/$_rel_f${NC}"
        elif [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD PRUNE${NC}  superseded designer build $_rel_f (untracked, identical to the published AEF build)"
        else
            rm -f "$_f"
            echo -e "  ${GREEN}PRUNED${NC}  superseded designer build $_rel_f (untracked, identical to the published AEF build)"
        fi
    done
    return 0
}

# T-2755 — render the "Pinned:" header line from a COMPUTED relation.
#
# fw_upgrade_render_pin_line <consumer_version> <framework_version> <relation> <force_downgrade>
#
# Extracted from do_upgrade so the wording is reachable by a test without
# standing up a whole consumer. That is not incidental tidiness: the defect this
# replaces survived because the only way to see the line was to run a real
# upgrade against a real mismatched consumer, which no test did.
#
# `relation` is whatever fw_version_relation produced — this function never
# compares versions itself. One comparator, one answer, two readers (this line
# and the T-1912 guard below it).
fw_upgrade_render_pin_line() {
    local cversion="$1" fversion="$2" relation="$3" force_downgrade="${4:-false}"

    # The suffix comes from the same predicate the guard obeys, so the header
    # cannot promise an outcome the guard is about to contradict two lines later.
    local note=""
    if fw_version_relation_should_refuse "$relation"; then
        if [ "$force_downgrade" = true ]; then
            note=" — --force-downgrade given, proceeding anyway"
        else
            note=" — upgrade will refuse"
        fi
    fi

    # T-5372: equal strings with a non-`same` relation were decided by the
    # recorded commit (be-tags keep VERSION); say so, or "behind v1.8.15" next
    # to "v1.8.15" reads as a contradiction.
    local same_str=""
    [ "$cversion" = "$fversion" ] && same_str=" by commit; same version string"

    case "$relation" in
        same)
            echo -e "  Pinned:    v${cversion} ${GREEN}(current)${NC}" ;;
        behind)
            echo -e "  Pinned:    v${cversion} ${YELLOW}(behind v${fversion}${same_str})${NC}" ;;
        ahead)
            echo -e "  Pinned:    v${cversion} ${RED}(AHEAD of v${fversion}${same_str}${note})${NC}" ;;
        diverged)
            echo -e "  Pinned:    v${cversion} ${RED}(diverged from v${fversion}${same_str}${note})${NC}" ;;
        foreign-source)
            # T-2762: the fault is the SOURCE, not the consumer's pin — so the line
            # names the source. Rendering this as "undecidable" (the old fallthrough)
            # understated it: undecidable proceeds by default, this refuses.
            echo -e "  Pinned:    v${cversion} ${RED}(source does not contain this consumer's commit${note})${NC}" ;;
        *)
            # undecidable, or a relation this function has not been taught.
            # Say so — do NOT fall through to "behind". Claiming a direction we
            # cannot compute is the entire defect (see lib/version-relation.sh).
            echo -e "  Pinned:    v${cversion} ${YELLOW}(direction undecidable vs v${fversion}${note})${NC}" ;;
    esac
}

# T-2839: classify an upstream_repo value into something `git clone` can use.
#
# Prints the resolved clone source and returns 0; returns 2 when the value is
# not classifiable. Split out of do_upgrade so it can be tested directly — the
# bug it fixes was one inline `if` whose else-branch was unreachable by any test.
#
# Origin: a consumer carried `upstream_repo: /opt/agentic-engineering-framework`.
# The old logic recognised a fixed set of URL prefixes and treated EVERYTHING
# else as GitHub owner/repo shorthand, so an absolute path became
# `https://github.com//opt/agentic-engineering-framework.git` and the operator
# got `Repository not found` from GitHub — pointing at the wrong system, since
# the fault was in local config. "Not a URL I recognise" is not evidence of
# GitHub shorthand; it is evidence of not knowing, and that now refuses.
_fw_classify_upstream_source() {
    local _v="$1"
    [ -n "$_v" ] || return 2

    # Recognised URL schemes and git's SSH shorthand — pass through untouched.
    if printf '%s' "$_v" | grep -qE '^(https?|ssh|git|file)://|^git@'; then
        printf '%s\n' "$_v"
        return 0
    fi

    # Local filesystem paths. git clones these natively; they are never GitHub
    # shorthand. This is the leg whose absence caused the reported failure.
    # The tilde is QUOTED on purpose: bash performs tilde expansion on `case`
    # patterns, so an unquoted ~/* silently becomes /root/* (or whatever $HOME
    # is) and never matches a literal "~/…". Caught by exercising the classifier
    # rather than by reading it.
    case "$_v" in
        /*|./*|../*|'~'/*|'~') printf '%s\n' "$_v"; return 0 ;;
    esac

    # Strict GitHub shorthand: exactly owner/repo, both segments non-empty, no
    # leading or trailing slash. Deliberately strict — the previous permissive
    # fallback is what manufactured the bogus URL.
    if printf '%s' "$_v" | grep -qE '^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$'; then
        printf 'https://github.com/%s.git\n' "$_v"
        return 0
    fi

    return 2
}

# ─────────────────────────────────────────────────────────────────────────────
# T-3150 — project-owned regions in a consumer's CLAUDE.md
# ─────────────────────────────────────────────────────────────────────────────
#
# Step [1/10] rebuilds a consumer's CLAUDE.md as (consumer header) + (framework
# governance). The previous form was `sed -n '1,/^## Core Principle$/{ /^## Core Principle$/d; p; }'`
# applied to the consumer file: what survived an upgrade was whatever happened
# to sit ABOVE the line `## Core Principle`. That is a content-shaped contract —
# a consumer that organised its governance coherently, putting its own
# completion rules next to the framework's completion rules and therefore BELOW
# that heading, lost them silently on every upgrade. Observed three times in one
# upgrade of a live consumer.
#
# The markers below make survival DECLARED rather than inferred from position:
#
#     <!-- project-owned: begin -->
#     ...anything...
#     <!-- project-owned: end -->
#
# Semantics (see T-3150):
#   1. At least one well-formed region  => rebuilt file is
#      header + framework governance + every region in file order, verbatim,
#      INCLUDING the marker lines (that is what makes the next upgrade find
#      them again).
#   2. ALL regions survive — not just the first.
#   3. A region that already sits above `## Core Principle` is in the header
#      already; it is de-duplicated by content so a second upgrade is a no-op.
#   4. No markers => byte-identical behaviour to the positional path.
#   5. An unmatched marker REFUSES the rewrite. Guessing at to-EOF, or falling
#      through to the positional path, would destroy the content the operator
#      was marking in order to protect.

# Report unmatched project-owned markers in $1. Prints one human-readable line
# per problem (empty output = well-formed) and always exits 0; the caller
# decides what an unmatched marker means.
_fw_project_owned_check() {
    awk '
        /^[[:space:]]*<!-- project-owned: begin -->[[:space:]]*$/ {
            if (open) {
                print "line " openline ": <!-- project-owned: begin --> has no matching <!-- project-owned: end --> (a second begin opens at line " NR ")"
                bad = 1
                exit
            }
            open = 1; openline = NR; next
        }
        /^[[:space:]]*<!-- project-owned: end -->[[:space:]]*$/ {
            if (!open) {
                print "line " NR ": <!-- project-owned: end --> has no matching <!-- project-owned: begin -->"
                bad = 1
                exit
            }
            open = 0; next
        }
        END {
            if (!bad && open) {
                print "line " openline ": <!-- project-owned: begin --> has no matching <!-- project-owned: end -->"
            }
        }
    ' "$1"
}

# Number of project-owned regions opened in $1.
_fw_project_owned_count() {
    grep -c '^[[:space:]]*<!-- project-owned: begin -->[[:space:]]*$' "$1" 2>/dev/null || true
}

# T-4232: governance lines of $1 that rebuilding CLAUDE.md onto $2 (the new governance
# tail) would delete. A line counts when it sits in the governance section (from
# `## Core Principle`), is not blank, and appears nowhere in $2. Project-owned regions
# are part of $2, so they never count. Prints one line per deleted line.
_fw_governance_at_risk() {
    local tail_file
    tail_file=$(mktemp) || return 0
    printf '%s\n' "$2" > "$tail_file"
    sed -n '/^## Core Principle$/,$ p' "$1" \
        | grep -Fxv -f "$tail_file" \
        | grep -vE '^[[:space:]]*$' || true
    rm -f "$tail_file"
}

# Print the $2'th (1-based) project-owned region of $1, marker lines included.
# One region per call rather than an array — `mapfile -d ''` needs bash 4.4 and
# this file still has to run under macOS's bash 3.2 (same reason _sed_i exists).
_fw_project_owned_region() {
    awk -v want="$2" '
        /^[[:space:]]*<!-- project-owned: begin -->[[:space:]]*$/ {
            idx++
            if (idx == want) { inr = 1; print; next }
        }
        inr {
            print
            if ($0 ~ /^[[:space:]]*<!-- project-owned: end -->[[:space:]]*$/) inr = 0
        }
    ' "$1"
}

# T-3884: the enforcement baseline is sha256(json.dumps(settings.hooks,
# sort_keys=True)) — the same hash `fw enforcement baseline` writes.
_ef_hooks_hash() {   # _ef_hooks_hash <settings.json>
    python3 -c '
import json, hashlib, sys
with open(sys.argv[1]) as f:
    data = json.load(f)
print(hashlib.sha256(json.dumps(data.get("hooks", {}), sort_keys=True).encode()).hexdigest())
' "$1" 2>/dev/null
}

# T-3882: step 3b's "run 'fw cron install' to deploy" is one mid-run line; 832
# counted a dry run as the install. The closing next steps say it again, with
# the job ids. Prints nothing when no job was added.
# T-4704: "Next steps" item 2 names the consumer's focused task, never a fixed id
# (it used to print T-012, the framework's own task, absent in every consumer, and
# quoting it tripped the consumer's focus-drift gate). No focused T-NNNN: a T-XXXX
# placeholder, preceded by the command that creates a task. $1 = target_dir.
_t4704_commit_next_step() {
    local focus="$1/.context/working/focus.yaml" id=""
    [ -f "$focus" ] && id=$(sed -n 's/^current_task:[[:space:]]*["'\'']*\(T-[0-9][0-9]*\).*/\1/p' "$focus" 2>/dev/null | head -1)
    if [ -n "$id" ]; then
        echo "  2. Commit: cd $1 && fw git commit -m '$id: fw upgrade — sync framework improvements'"
    else
        echo "  2. Commit: cd $1 && fw work-on \"framework upgrade\" --type build   # no task is focused: create one"
        echo "             cd $1 && fw git commit -m 'T-XXXX: fw upgrade — sync framework improvements'   # T-XXXX = that task's id"
    fi
}

_t3882_cron_next_step() {   # _t3882_cron_next_step <target> "<id id ...>"
    local ids="$2" n
    [ -n "$ids" ] || return 0
    n=$(wc -w <<< "$ids" | tr -d ' ')
    echo "  4. ${n} new cron job(s) (${ids}) are NOT running yet — deploy: cd $1 && fw cron install"
}

# _ef_baseline_state <project> → missing | nosettings | match | changed
_ef_baseline_state() {
    local b="$1/.context/project/enforcement-baseline.sha256" s="$1/.claude/settings.json" h
    [ -f "$s" ] || { echo nosettings; return 0; }
    [ -f "$b" ] || { echo missing; return 0; }
    h=$(_ef_hooks_hash "$s")
    if [ -n "$h" ] && [ "$h" = "$(tr -d '[:space:]' < "$b")" ]; then echo match; else echo changed; fi
}

# _ef_step10_action <pre-state> <post-state> → ok | refresh | create | warn-drift | skip
# A baseline that matched before and differs now was changed by THIS upgrade
# (step 5) and is refreshed; one that already differed before is a drift the
# upgrade must not launder.
_ef_step10_action() {
    case "$2" in
        nosettings) echo skip ;;
        missing)    echo create ;;
        match)      echo ok ;;
        changed)    if [ "$1" = match ]; then echo refresh; else echo warn-drift; fi ;;
    esac
}

# T-4424: the upgrade flag grammar, declared once. The parser in do_upgrade and the
# bare-from-consumer handoff replay both read it, so the replay never has to guess
# whether a word after a flag is that flag's value or the target. Adding a flag to
# the parser's case without declaring it here fails t4424_upgrade_flag_declaration.bats,
# and an undeclared flag reaching the replay is refused, not split from its value.
_FW_UPGRADE_VALUE_FLAGS=(--from-upstream)
_FW_UPGRADE_SWITCH_FLAGS=(--dry-run --allow-delete-locals --force --force-downgrade
    --strict --no-self-vendor --with-messaging --without-messaging --dedupe-user-hooks
    -h --help)
# Value flags not forwarded to upstream: the clone IS the source.
_FW_UPGRADE_HANDOFF_DROP=(--from-upstream)

_upgrade_flag_in() {   # _upgrade_flag_in WORD LIST... -> 0 when WORD is one of LIST
    local _w="$1" _f; shift
    for _f in "$@"; do [ "$_f" = "$_w" ] && return 0; done
    return 1
}

# T-5655 (T-5648 F2): check out only what the upgrade uses from a --no-checkout clone.
# The framework's committed tree is ~1.9 GB (review evidence, mostly), the vendored part
# ~80 MB; with --filter=blob:none a sparse checkout downloads only the latter's contents.
# The path list is the CLONE's own `fw vendor --print-includes --upgrade` (do_vendor's
# includes plus what the upgrade reads), so it always matches the code that will vendor.
# Stage 1 checks out bin/ and the designer pin (all the printer needs), stage 2 the list.
# Falls back to the full checkout, with one INFO line, when git is older than 2.25, the
# upstream predates --print-includes, or the list is unusable. FW_UPGRADE_SPARSE=0
# forces the full checkout. Returns non-zero only when no checkout could be made.
_upgrade_sparse_checkout() {
    local _c="$1" _gv _maj _min _sc _list _p _why=""
    _gv=$(git --version 2>/dev/null | sed -n 's/^git version \([0-9][0-9]*\)\.\([0-9][0-9]*\).*/\1 \2/p')
    read -r _maj _min <<<"${_gv:-0 0}"
    if [ "${FW_UPGRADE_SPARSE:-1}" = 0 ]; then
        _why="FW_UPGRADE_SPARSE=0"
    elif [ "${_maj:-0}" -lt 2 ] || { [ "${_maj:-0}" -eq 2 ] && [ "${_min:-0}" -lt 25 ]; }; then
        _why="git ${_maj:-?}.${_min:-?} is older than 2.25 (no sparse-checkout)"
    fi
    if [ -z "$_why" ]; then
        _sc="$(git -C "$_c" rev-parse --absolute-git-dir 2>/dev/null)/info/sparse-checkout"
        if mkdir -p "$(dirname "$_sc")" 2>/dev/null \
                && git -C "$_c" config core.sparseCheckout true \
                && git -C "$_c" config core.sparseCheckoutCone false \
                && printf '%s\n' "/bin/" "/policy/designer-pin.yaml" > "$_sc" \
                && git -C "$_c" checkout -q 2>/dev/null; then
            if ! grep -q -- '--print-includes' "$_c/bin/fw" 2>/dev/null; then
                _why="the upstream predates fw vendor --print-includes"
            else
                _list=$(bash "$_c/bin/fw" vendor --print-includes --upgrade 2>/dev/null) || _list=""
                [ -n "$_list" ] || _why="fw vendor --print-includes printed nothing"
                while IFS= read -r _p; do
                    [ -z "$_why" ] || break
                    if ! [[ "$_p" =~ ^[A-Za-z0-9._][A-Za-z0-9._/-]*$ ]] || [[ "/$_p/" == */../* ]]; then
                        _why="fw vendor --print-includes printed an unusable path"
                    fi
                done <<<"$_list"
                if [ -z "$_why" ]; then
                    { printf '%s\n' "/bin/" "/policy/designer-pin.yaml"
                      while IFS= read -r _p; do printf '/%s\n' "$_p"; done <<<"$_list"
                    } > "$_sc"
                    if git -C "$_c" read-tree -mu HEAD 2>/dev/null; then
                        echo "  Checkout: only the $(wc -l <<<"$_list" | tr -d ' ') paths fw vendor and fw upgrade use (T-5655)"
                        return 0
                    fi
                    _why="the sparse checkout failed"
                fi
            fi
        else
            _why="the sparse checkout could not be set up"
        fi
        # Widen to everything, then switch sparse off: the result is today's full tree.
        echo "  INFO  full checkout: $_why"
        printf '%s\n' "/*" > "$_sc" 2>/dev/null || true
        git -C "$_c" read-tree -mu HEAD 2>/dev/null || git -C "$_c" checkout -q -f 2>/dev/null || return 1
        git -C "$_c" config core.sparseCheckout false 2>/dev/null || true
        return 0
    fi
    echo "  INFO  full checkout: $_why"
    git -C "$_c" checkout -q
}

# T-4424: rebuild the caller's argv for the upstream bin/fw into _UPGRADE_REPLAY_ARGS:
# "upgrade" TARGET, then every flag in order, a value flag together with its value,
# minus _FW_UPGRADE_HANDOFF_DROP and the positional target (TARGET re-supplies it).
# Returns 1, naming the word, on a flag in neither declared list.
_upgrade_build_replay() {
    _UPGRADE_REPLAY_ARGS=("upgrade" "$1"); shift
    local _ra _rname
    while [ $# -gt 0 ]; do
        _ra="$1"; shift
        case "$_ra" in
            -*=*)
                _rname="${_ra%%=*}"
                if ! _upgrade_flag_in "$_rname" "${_FW_UPGRADE_VALUE_FLAGS[@]}"; then
                    echo "ERROR: upgrade handoff: '$_rname' is not a declared value flag (_FW_UPGRADE_VALUE_FLAGS in lib/upgrade.sh)" >&2
                    return 1
                fi
                _upgrade_flag_in "$_rname" "${_FW_UPGRADE_HANDOFF_DROP[@]}" \
                    || _UPGRADE_REPLAY_ARGS+=("$_ra")
                ;;
            -*)
                if _upgrade_flag_in "$_ra" "${_FW_UPGRADE_VALUE_FLAGS[@]}"; then
                    if [ $# -eq 0 ]; then
                        echo "ERROR: upgrade handoff: $_ra needs a value" >&2
                        return 1
                    fi
                    _upgrade_flag_in "$_ra" "${_FW_UPGRADE_HANDOFF_DROP[@]}" \
                        || _UPGRADE_REPLAY_ARGS+=("$_ra" "$1")
                    shift
                elif _upgrade_flag_in "$_ra" "${_FW_UPGRADE_SWITCH_FLAGS[@]}"; then
                    _UPGRADE_REPLAY_ARGS+=("$_ra")
                else
                    echo "ERROR: upgrade handoff: '$_ra' is in neither _FW_UPGRADE_VALUE_FLAGS nor _FW_UPGRADE_SWITCH_FLAGS (lib/upgrade.sh); refusing to guess whether it takes a value" >&2
                    return 1
                fi
                ;;
            *) ;;   # the positional target
        esac
    done
}

do_upgrade() {
    local target_dir=""
    local dry_run=false
    local force=false
    local dedupe_user_hooks=false
    # T-1634: explicit upstream URL for bare-from-consumer auto-clone path.
    # Empty by default — bare-from-consumer detection falls back to
    # $target_dir/.framework.yaml's upstream_repo field.
    local from_upstream=""
    # T-1839: opt-in escape hatch for legitimate downgrade scenarios (e.g.
    # operator rolling consumer back to an older framework version on purpose).
    # Default refuses ahead→behind direction with diagnostic + T-1828 context.
    local force_downgrade=false
    # T-2093 F4 (T-2078 V1-B): opt-in strict mode — any per-step non-zero
    # aborts the upgrade and emits a PARTIAL diagnostic. Off by default for
    # backward-compat; the same per-step counter (failed_steps) drives a
    # non-blocking footer warning when off.
    local strict=false
    local failed_steps=0
    local _strict_abort_step=""
    local _t4870_patches_lost=0
    # T-2095: --no-self-vendor once skipped the inline self-vendor call. T-4688
    # removed that call (it wrote into the upgrade SOURCE); the flag stays
    # accepted so forwarded/scripted invocations keep parsing.
    local no_self_vendor=false
    local messaging_flag=""   # T-4042: "" | 1 (--with-messaging) | 0 (--without-messaging)
    # T-3850: passed through to do_vendor, which otherwise refuses when local
    # files under .agentic-framework/ would be deleted or overwritten.
    local -a _vendor_extra=()
    # T-4405: the caller's argv, kept for the bare-from-consumer handoff, which
    # replays it to the upstream bin/fw (it used to replay two flags and drop the rest).
    local -a _caller_args=("$@")

    while [[ $# -gt 0 ]]; do
        # T-4424: a declared value flag with no value used to make `shift 2` fail
        # without shifting, and this loop spun forever.
        if [[ $# -lt 2 ]] && _upgrade_flag_in "$1" "${_FW_UPGRADE_VALUE_FLAGS[@]}"; then
            echo -e "${RED}$1 needs a value${NC}" >&2
            return 1
        fi
        case $1 in
            --dry-run) dry_run=true; shift ;;
            --allow-delete-locals) _vendor_extra+=(--allow-delete-locals); shift ;;
            --force) force=true; shift ;;
            --force-downgrade) force_downgrade=true; shift ;;
            --strict) strict=true; shift ;;
            --no-self-vendor) no_self_vendor=true; shift ;;
            --with-messaging) messaging_flag=1; shift ;;
            --without-messaging) messaging_flag=0; shift ;;
            --dedupe-user-hooks) dedupe_user_hooks=true; shift ;;
            --from-upstream)
                from_upstream="$2"; shift 2 ;;
            --from-upstream=*)
                from_upstream="${1#--from-upstream=}"; shift ;;
            -h|--help)
                echo -e "${BOLD}fw upgrade${NC} - Sync framework improvements to consumer project"
                echo ""
                echo "Usage: fw upgrade [target-dir] [options]"
                echo ""
                echo "Arguments:"
                echo "  target-dir              Project to upgrade (default: current directory)"
                echo ""
                echo "Options:"
                echo "  --dry-run               Show what would change without modifying files"
                echo "  --force                 Overwrite even if project files are newer"
                echo "  --strict                Abort on the first per-step failure with a PARTIAL"
                echo "                          diagnostic (T-2093 V1-B, F4). Without this flag the"
                echo "                          upgrade continues on step failure (current behaviour)"
                echo "                          but a PARTIAL footer surfaces the count."
                echo "  --allow-delete-locals   Let the vendor step delete/overwrite local files under"
                echo "                          .agentic-framework/ not listed in .fwvendor-preserve.yaml"
                echo "                          (T-3850; logged Tier-2, copies kept). Default: refuse."
                echo "  --with-messaging        Install/update the cross-host messaging toolkit (sets MESSAGING_TOOLKIT=1)"
                echo "  --without-messaging     Skip the toolkit (sets MESSAGING_TOOLKIT=0); existing files are listed, never deleted"
                echo "  --no-self-vendor        Accepted, no effect: upgrade never self-vendors its"
                echo "                          source (T-4688); run 'fw vendor self' in the"
                echo "                          framework repo instead."
                echo "  --force-downgrade       Allow upgrade to rewrite the consumer's pinned version"
                echo "                          to a LOWER framework version (T-1839 guard bypass)."
                echo "                          Default: refuse with diagnostic referencing T-1828."
                echo "  --dedupe-user-hooks     Remove framework hooks from \$HOME/.claude/settings.json"
                echo "                          that duplicate project-level (T-1481, addresses OBS-023)."
                echo "                          A timestamped backup is created before modification."
                echo "  --from-upstream URL     Clone the given upstream framework repo to a tempdir and"
                echo "                          use it as the upgrade source (T-1634). Bypasses the"
                echo "                          upstream_repo field in .framework.yaml. Tempdir is"
                echo "                          cleaned up on exit."
                echo "  -h, --help              Show this help"
                echo ""
                echo "What gets upgraded:"
                echo "  - CLAUDE.md governance sections (project-specific sections preserved)"
                echo "  - Task templates"
                echo "  - Seed files (practices, decisions, patterns — universal items only)"
                echo "  - Git hooks"
                echo "  - .claude/settings.json (hook config)"
                echo "  - .claude/commands/resume.md"
                local _n_sk _n_sc
                _n_sk=$(ls "$FRAMEWORK_ROOT/lib/templates/skills"/*.md 2>/dev/null | wc -l)
                _n_sc=$(ls "$FRAMEWORK_ROOT/lib/templates/scripts"/*.sh 2>/dev/null | wc -l)
                echo "  - OPT-IN messaging toolkit (cross-host agent messaging over TermLink, T-1867/T-4042):"
                echo "      $((_n_sk)) slash commands in .claude/commands/, $((_n_sc)) scripts in scripts/."
                echo "      Controlled by MESSAGING_TOOLKIT in .framework.yaml (--with-messaging / --without-messaging)"
                echo "  - lib/*.sh (fw subcommands: inception, upgrade, init, etc.)"
                echo "  - Agent scripts (task-create, handover, git, healing, fabric, etc.)"
                echo "  - bin/fw (CLI entry point)"
                return 0
                ;;
            -*)
                echo -e "${RED}Unknown option: $1${NC}" >&2
                return 1
                ;;
            *)
                target_dir="$1"; shift
                ;;
        esac
    done

    # T-2094 F8 (T-2078 V1-C): pre-flight tooling check. Fail fast BEFORE any
    # mutation if a required tool is missing — minimal LXC / Alpine containers
    # can lack one of python3/git/diff/sed/mktemp and the existing flow crashes
    # mid-step with a generic "command not found" and no rollback. Cheap
    # insurance per T-2078 §F8 ("Fix shape: explicit pre-flight at the top of
    # do_upgrade after arg parse").
    local _t2094_missing=()
    for _t2094_required in python3 git diff sed mktemp; do
        command -v "$_t2094_required" >/dev/null 2>&1 || _t2094_missing+=("$_t2094_required")
    done
    if [ "${#_t2094_missing[@]}" -gt 0 ]; then
        for _t2094_t in "${_t2094_missing[@]}"; do
            echo "ERROR: required tool missing: $_t2094_t" >&2
        done
        echo "Aborting before any file mutation. Install the missing tool(s) and re-run." >&2
        return 1
    fi

    # Default to PROJECT_ROOT or current directory
    if [ -z "$target_dir" ]; then
        target_dir="${PROJECT_ROOT:-$PWD}"
    fi

    # Resolve to absolute path
    target_dir="$(cd "$target_dir" 2>/dev/null && pwd)" || {
        echo -e "${RED}ERROR: Directory does not exist: $target_dir${NC}" >&2
        return 1
    }
    # T-4406: a stray /.framework.yaml makes `/` look like a project; §3c would then
    # seed /policy/{value-drivers.yaml,bvp-scoring-rubric.md}.
    source "$(dirname "${BASH_SOURCE[0]}")/fs-root-guard.sh"
    fw_refuse_fs_root "fw upgrade target" "$target_dir" || return 1

    # Must have .framework.yaml
    if [ ! -f "$target_dir/.framework.yaml" ]; then
        echo -e "${RED}ERROR: Not a framework project — no .framework.yaml found in $target_dir${NC}" >&2
        echo "Run: $(_emit_user_command "init $target_dir")  first."
        return 1
    fi

    # Don't upgrade the framework itself
    if [ "$target_dir" = "$FRAMEWORK_ROOT" ]; then
        echo -e "${RED}ERROR: Cannot upgrade the framework project itself${NC}" >&2
        return 1
    fi

    # T-1542: Detect bare-from-consumer invocation (FRAMEWORK_ROOT is the
    # consumer's vendored copy). Source and target collapse — do_vendor's late
    # guard at step 4b would fire AFTER steps 1-4a have mutated state. Fail
    # fast BEFORE any mutation with a copy-pasteable corrected command.
    local _consumer_vendor_canon=""
    if [ -d "$target_dir/.agentic-framework" ]; then
        _consumer_vendor_canon=$(cd "$target_dir/.agentic-framework" 2>/dev/null && pwd -P) || _consumer_vendor_canon=""
    fi
    local _fw_root_canon
    _fw_root_canon=$(cd "$FRAMEWORK_ROOT" 2>/dev/null && pwd -P) || _fw_root_canon="$FRAMEWORK_ROOT"
    if [ -n "$_consumer_vendor_canon" ] && [ "$_fw_root_canon" = "$_consumer_vendor_canon" ]; then
        # T-1634: bare-from-consumer auto-clone path. Source and target
        # collapse — instead of erroring (T-1542 behaviour), try to clone
        # upstream to a tempdir and re-run with that as source.

        # Resolve upstream URL — three-leg fallback chain (T-2232):
        #   1. --from-upstream flag (explicit operator override)
        #   2. .framework.yaml upstream_repo: (auto-filled by fw init since T-575)
        #   3. vendored .agentic-framework/.upstream sentinel (T-2232 self-healing
        #      for legacy consumers init'd before T-575 or without a framework
        #      origin at init time — the durable fix for ring20-dashboard's
        #      .121do field failure class)
        # _upstream_source records which leg fired, used for the observability
        # line below and for the self-healing yaml-persist step at the end.
        local _upstream_url="$from_upstream"
        local _upstream_source=""
        [ -n "$_upstream_url" ] && _upstream_source="--from-upstream flag"
        if [ -z "$_upstream_url" ] && [ -f "$target_dir/.framework.yaml" ]; then
            # T-4849: folded/quoted-aware read (lib/yaml.sh), not grep+sed.
            source "$(dirname "${BASH_SOURCE[0]}")/yaml.sh"
            _upstream_url=$(get_yaml_field "$target_dir/.framework.yaml" upstream_repo)
            [ -n "$_upstream_url" ] && _upstream_source=".framework.yaml upstream_repo:"
        fi
        # T-2232 leg 3: vendored .upstream sentinel (written by do_vendor in
        # bin/fw — see the parallel block there). Read first line that is not
        # a comment and not empty; that's the URL.
        local _sentinel_path="$_consumer_vendor_canon/.upstream"
        if [ -z "$_upstream_url" ] && [ -f "$_sentinel_path" ]; then
            _upstream_url=$(grep -v '^[[:space:]]*#' "$_sentinel_path" 2>/dev/null \
                | grep -v '^[[:space:]]*$' \
                | head -1 \
                | sed -E 's/[[:space:]]+$//')
            [ -n "$_upstream_url" ] && _upstream_source="vendored .agentic-framework/.upstream sentinel (T-2232)"
        fi

        if [ -z "$_upstream_url" ]; then
            echo -e "${RED}ERROR: fw upgrade invoked from inside the consumer's vendored framework, and no upstream URL is known${NC}" >&2
            echo "" >&2
            echo "  FRAMEWORK_ROOT: $_fw_root_canon" >&2
            echo "  target_dir:     $target_dir" >&2
            echo "  Vendored copy:  $_consumer_vendor_canon" >&2
            echo "" >&2
            echo "  Source and target collapse — would self-copy and corrupt state." >&2
            echo "  No changes made." >&2
            echo "" >&2
            echo -e "${BOLD}Remediation (pick one):${NC}" >&2
            echo "" >&2
            echo "  1. Add the upstream URL to .framework.yaml (one-time, persists):" >&2
            echo "       echo 'upstream_repo: https://github.com/OWNER/REPO.git' >> $(_fw_quote_word "$target_dir/.framework.yaml")" >&2
            echo "       $(_emit_user_command_in "$target_dir" "upgrade")" >&2
            echo "" >&2
            echo "  2. Specify upstream URL inline:" >&2
            echo "       $(_emit_user_command_in "$target_dir" "upgrade --from-upstream https://github.com/OWNER/REPO.git")" >&2
            echo "" >&2
            echo "  3. Run from an upstream framework checkout with explicit target:" >&2
            echo "       cd /path/to/agentic-engineering-framework && bin/fw upgrade $(_fw_quote_word "$target_dir")" >&2
            echo "" >&2
            return 1
        fi

        # T-2839: classify before cloning, and refuse rather than guess. Applied
        # to all three resolution legs (flag, .framework.yaml, sentinel) so the
        # rule cannot differ by where the value came from — the reported failure
        # existed on the yaml leg only, which is exactly how it stayed unnoticed.
        local _upstream_clone_src
        if ! _upstream_clone_src=$(_fw_classify_upstream_source "$_upstream_url"); then
            echo -e "${RED}ERROR: upstream repo value is not a clone source fw can use${NC}" >&2
            echo "" >&2
            echo "  Value:        $_upstream_url" >&2
            echo "  Supplied by:  $_upstream_source" >&2
            echo "" >&2
            echo "  fw accepts:" >&2
            echo "    - a URL:            https://… ssh://… git://… file://… git@host:path" >&2
            echo "    - a local path:     /abs/path, ./rel, ../rel, ~/path" >&2
            echo "    - GitHub shorthand: owner/repo  (exactly two segments)" >&2
            echo "" >&2
            echo "  Fix the value named above — this is local configuration, not a" >&2
            echo "  problem with any remote. No changes made." >&2
            echo "" >&2
            return 1
        fi
        _upstream_url="$_upstream_clone_src"

        echo -e "${BOLD}Bare-from-consumer detected — auto-cloning upstream${NC}"
        echo "  Upstream URL:  $_upstream_url"
        echo "  Resolved via:  $_upstream_source"
        echo "  Target:        $target_dir"
        echo ""

        # Tempdir with trap-based cleanup. Use a sentinel filename component
        # so a stuck/corrupted dir is easy to identify and clean up manually.
        local _tmpd
        _tmpd=$(mktemp -d -t fw-upstream-XXXXXX) || {
            echo -e "${RED}ERROR: mktemp failed${NC}" >&2
            return 1
        }
        # shellcheck disable=SC2064  # expand _tmpd now, not at trap time
        trap "rm -rf '$_tmpd'" EXIT INT TERM HUP

        # T-4405: replay the caller's own arguments, in order and exactly, minus two
        # things: the target (re-supplied below as the resolved absolute path) and
        # --from-upstream (the clone IS the source now). A drop-list, not an allow-list:
        # the hand-kept allow-list here forwarded --force and --dedupe-user-hooks only,
        # so --allow-delete-locals reached upstream missing and its run refused asking
        # for it (ring20-dashboard, msg 41b1ed56). T-4424: value flags come from the
        # declared list, so a value is never mistaken for the target.
        local -a _UPGRADE_REPLAY_ARGS=()
        if ! _upgrade_build_replay "$target_dir" ${_caller_args[@]+"${_caller_args[@]}"}; then
            rm -rf "$_tmpd"
            trap - EXIT INT TERM HUP
            return 1
        fi
        local -a _replay_args=("${_UPGRADE_REPLAY_ARGS[@]}")
        local _replay_shown
        _replay_shown=$(printf '%q ' "${_replay_args[@]}")

        # T-4234: a dry run still fetches. Every per-file report (vendored files,
        # settings hooks, CLAUDE.md) lives in the upstream's own do_upgrade, so a
        # dry run that stops at the plan shows the operator nothing to decide on.
        # The clone lands in the temp dir only; the child runs with --dry-run
        # (it is in the replay) and writes nothing to the consumer.
        if [ "$dry_run" = true ]; then
            echo "  [dry-run] would clone $_upstream_url into $_tmpd/fw"
            echo "  [dry-run] would re-invoke: $_tmpd/fw/bin/fw ${_replay_shown% }"
            echo "  [dry-run] fetching upstream into the temp dir to preview the changes (consumer untouched)"
        fi

        echo -n "  Cloning... "
        # T-3886 (GitHub #87): full history, not --depth=1. The origin guard below
        # must find the consumer's recorded version_sha, and a shallow clone cannot
        # see it. --filter=blob:none keeps the clone cheap; a server that ignores
        # filters falls back to a full clone (git warns, does not fail).
        # T-4302: a LOCAL source is cloned by path, not file://. Over file:// git ignores
        # the filter and packs the whole history on every upgrade: ~40 s wall and ~58 s
        # CPU on the 12k-commit framework repo (--depth=1 was ~9 s). A path clone
        # hardlinks the objects (~2 s CPU) and keeps the full history the guard needs.
        # A shallow local source stays shallow on a path clone, so the guard still
        # refuses it with the runnable remedy.
        local _sparse_note=""
        local _clone_filter=(--filter=blob:none) _clone_src="${_upstream_url#file://}" _clone_from="$_upstream_url"
        if [ -d "$_clone_src" ]; then
            _clone_filter=()
            _clone_from="$_clone_src"
        fi
        # T-5655: --no-checkout, then _upgrade_sparse_checkout checks out only the
        # vendored paths (local path clones too: the full tree is ~1.9 GB of writes).
        if ! GIT_TERMINAL_PROMPT=0 git clone ${_clone_filter[@]+"${_clone_filter[@]}"} --no-checkout --quiet "$_clone_from" "$_tmpd/fw" 2>"$_tmpd/clone.err" \
                || ! _sparse_note=$(GIT_TERMINAL_PROMPT=0 _upgrade_sparse_checkout "$_tmpd/fw" 2>>"$_tmpd/clone.err"); then
            echo "FAILED"
            if [ "$dry_run" = true ]; then
                echo -e "${YELLOW}WARN${NC}  [dry-run] preview unavailable: could not fetch $_upstream_url — the plan above is all this dry run can show." >&2
                sed 's/^/    /' "$_tmpd/clone.err" >&2 2>/dev/null || true
                rm -rf "$_tmpd"
                trap - EXIT INT TERM HUP
                return 0
            fi
            echo -e "${RED}ERROR: git clone failed${NC}" >&2
            sed 's/^/    /' "$_tmpd/clone.err" >&2 2>/dev/null || true
            return 1
        fi
        echo "ok"
        [ -n "$_sparse_note" ] && echo "$_sparse_note"

        # T-2756: the downgrade guards (T-1839 pin, T-1912 runtime) live in the
        # child, and the child is whatever the upstream holds — a stale fork, an
        # old tag, or a master that lags the consumer's bleeding-edge commit may
        # predate them. Decide ahead/diverged here, in the fw that started the
        # run, against the clone's history, before its code runs at all.
        # foreign-source/undecidable stay with the child (shallow remedy, T-3886).
        local _ac_pin _ac_sha _ac_ver
        _ac_pin=$(grep "^version:" "$target_dir/.framework.yaml" 2>/dev/null | sed 's/^version:[[:space:]]*//' || true)
        _ac_sha=$(grep "^version_sha:" "$target_dir/.framework.yaml" 2>/dev/null | sed 's/^version_sha:[[:space:]]*//' || true)
        _ac_ver=$(git -C "$_tmpd/fw" describe --tags --match 'v[0-9]*' --exclude '*-be.*' 2>/dev/null) || _ac_ver=""
        _ac_ver="${_ac_ver#v}"
        if [ -z "$_ac_ver" ] && [ -f "$_tmpd/fw/VERSION" ]; then
            _ac_ver=$(head -1 "$_tmpd/fw/VERSION")
        fi
        if [ -n "$_ac_pin" ] && [ "$force_downgrade" != true ]; then
            # Bare call, not $(...) — the reason travels via a global (see lib/version-relation.sh).
            fw_version_relation "$_ac_pin" "${_ac_ver:-unknown}" "$_ac_sha" "$_tmpd/fw" >/dev/null
            case "$FW_VERSION_RELATION" in
                ahead|diverged)
                    echo -e "${RED}REFUSED${NC}  Consumer v$_ac_pin vs upstream clone v${_ac_ver:-unknown}: ${FW_VERSION_RELATION}." >&2
                    echo -e "          ${FW_VERSION_RELATION_REASON}." >&2
                    echo -e "          Handing off to the clone would downgrade the runtime (.agentic-framework/)" >&2
                    echo -e "          and the pinned version; the clone's own fw may not guard against it." >&2
                    echo -e "          Nothing was run from the clone and the consumer is unchanged." >&2
                    echo -e "          To proceed anyway: re-run with ${BOLD}--force-downgrade${NC}." >&2
                    rm -rf "$_tmpd"
                    trap - EXIT INT TERM HUP
                    return 1
                    ;;
            esac
        fi

        echo -e "  ${GREEN}Handing off to upstream's bin/fw:${NC} ${_replay_shown% }"
        echo ""
        # T-2099 (fork-bomb fix, SEV-1): explicitly scope FRAMEWORK_ROOT + PROJECT_ROOT
        # for the cloned upstream's bin/fw. Without this, the cloned fw re-runs
        # resolve_framework which (per T-498 preference) picks the CONSUMER's vendored
        # copy again → infinite recursion → fork bomb. The companion fix in bin/fw
        # makes resolve_framework honour a caller-supplied FRAMEWORK_ROOT.
        # Origin: /opt/termlink ran fw upgrade twice in one hour, fork-bombed both
        # times. Forensic evidence + recipe via framework.upgrade.report TermLink topic.
        # T-3886: FW_AUTOCLONE_SOURCE tells the child's origin guard that its
        # FRAMEWORK_ROOT is this temp dir (deleted on exit), so any remedy it prints
        # must not name that path. FW_AUTOCLONE_UPSTREAM is the URL to re-clone from.
        # T-5214: FW_FRAMEWORK_ROOT_HANDOFF marks this FRAMEWORK_ROOT as handed over on
        # purpose; bin/fw honours a foreign inherited root only with it, then clears it.
        env FRAMEWORK_ROOT="$_tmpd/fw" FW_FRAMEWORK_ROOT_HANDOFF=1 PROJECT_ROOT="$target_dir" \
            FW_AUTOCLONE_SOURCE=1 FW_AUTOCLONE_UPSTREAM="$_upstream_url" \
            "$_tmpd/fw/bin/fw" "${_replay_args[@]}"
        local _rc=$?
        # T-2232 self-healing: if the upstream resolved via the vendored
        # .upstream sentinel (precedence-3 leg) and the auto-clone succeeded,
        # persist the URL to .framework.yaml so the next upgrade skips the
        # sentinel fallback. Operator gets a clean .framework.yaml without
        # having to remediate by hand. Skipped on dry-run (T-4234: the preview
        # hands off too, so the guard is explicit) and
        # on failure (we only want to durably commit a known-good URL).
        if [ "$_rc" -eq 0 ] && [ "$dry_run" != true ] \
           && [ "$_upstream_source" = "vendored .agentic-framework/.upstream sentinel (T-2232)" ] \
           && [ -f "$target_dir/.framework.yaml" ] \
           && ! grep -q "^upstream_repo:" "$target_dir/.framework.yaml" 2>/dev/null; then
            echo "upstream_repo: $_upstream_url" >> "$target_dir/.framework.yaml"
            echo -e "  ${GREEN}Self-heal:${NC} persisted upstream_repo to .framework.yaml (T-2232)"
        fi
        # trap fires on return — tempdir cleaned up
        return $_rc
    fi

    local project_name
    project_name=$(basename "$target_dir")
    local changes=0
    local skipped=0

    # Version comparison
    local fw_version="${FW_VERSION:-unknown}"
    local project_version=""
    if [ -f "$target_dir/.framework.yaml" ]; then
        project_version=$(grep "^version:" "$target_dir/.framework.yaml" 2>/dev/null | sed 's/^version:[[:space:]]*//' || true)
    fi

    # T-2755: compute the relation ONCE, here, and let both the header and the
    # T-1912 precheck below read the same answer.
    #
    # The header used to be `[ "$project_version" = "$fw_version" ]` — equality,
    # not direction. Every mismatch therefore rendered "(behind)", including the
    # ones the guard was about to refuse. Field instance (2026-08-03,
    # /opt/002-Claude-Partner-Network): the same output carried
    #     Pinned:  v1.6.354 (behind v1.6.8)
    #     REFUSED  Consumer v1.6.354 is AHEAD of framework v1.6.8
    # two lines apart. A reader who trusts the header reaches for
    # --force-downgrade at the exact moment the guard is protecting them.
    #
    # The comparator already existed — T-2713 replaced `sort -V` with git
    # ancestry precisely because a resetting counter cannot order. It was wired
    # into the guard and not into the sentence above it, so the loudest line in
    # the output was the one line still guessing.
    local _rel="" _rel_sha=""
    if [ -n "$project_version" ]; then
        _rel_sha=$(grep "^version_sha:" "$target_dir/.framework.yaml" 2>/dev/null | sed 's/^version_sha:[[:space:]]*//' || true)
        # Bare call, not $(...) — the reason travels via a global (see lib/version-relation.sh).
        fw_version_relation "$project_version" "$fw_version" "$_rel_sha" "$FRAMEWORK_ROOT" >/dev/null
        _rel="$FW_VERSION_RELATION"
    fi

    echo -e "${BOLD}fw upgrade${NC} - Syncing framework improvements"
    echo ""
    echo "  Project:   $target_dir ($project_name)"
    echo "  Framework: $FRAMEWORK_ROOT (v${fw_version})"
    # T-4453: VERSION is shared by master and a -be cut, so name the revision vendored.
    local _src_sha _src_tag
    _src_sha=$(git -C "$FRAMEWORK_ROOT" rev-parse --short=12 HEAD 2>/dev/null) || _src_sha=""
    if [ -n "$_src_sha" ]; then
        # T-4566: a label, not a version floor — a -be tag is exactly what this line must
        # name on a -be cut, so it is not excluded; a release tag on the same commit wins.
        _src_tag=$(git -C "$FRAMEWORK_ROOT" tag --points-at HEAD 2>/dev/null \
            | awk '/-be\./ { be = $0; next } { print; exit } END { if (NR && be != "") print be }' \
            | head -n1) || _src_tag=""
        echo "  Commit:    ${_src_sha}${_src_tag:+ ($_src_tag)}"
    fi
    if [ -n "$project_version" ]; then
        fw_upgrade_render_pin_line "$project_version" "$fw_version" "$_rel" "$force_downgrade"
    else
        echo -e "  Pinned:    ${YELLOW}<none>${NC} (version tracking will be added)"
    fi
    if [ "$dry_run" = true ]; then
        echo -e "  Mode:      ${YELLOW}DRY RUN${NC} (no changes will be made)"
    fi
    echo ""

    # T-4692: snapshot the target's dirty paths BEFORE any mutation, so the
    # summary can name exactly what this upgrade left for the consumer to commit.
    # Dry run collects the governance files a live run would create instead.
    # T-4697: and journal every path this run writes (_t4697_wrote) — a busy
    # checkout has other writers, and the list must name only this run's files.
    # T-4717: the helper is the one beside THIS lib/upgrade.sh (the running code),
    # never "$FRAMEWORK_ROOT/lib/…", and a failure is kept as a reason for the
    # summary instead of being dropped by 2>/dev/null.
    local _t4692_before="" _t4692_would=() _t4697_log="" _t4717_why=""
    local _t4814_upstream=()   # T-4814: files KEPT/PRESERVED with a <file>.upstream beside them
    if [ "$dry_run" != true ]; then
        _t4717_commit_list_snapshot "$target_dir"   # sets _t4692_before / _t4717_why
        _t4697_log=$(mktemp "${TMPDIR:-/tmp}/fw-upgrade-wrote.XXXXXX") || _t4697_log=""
        [ -n "$_t4697_log" ] || [ -n "$_t4717_why" ] || _t4717_why="could not create the write journal in ${TMPDIR:-/tmp}"
    fi

    # T-1912: pre-step-1 version-ahead precheck.
    # Mirrors the step-9 T-1839 guard (lib/upgrade.sh:1100-1112) but fires
    # BEFORE any mutation. The step-9 guard correctly protects the pinned
    # version in .framework.yaml, but step 4b's do_vendor (line ~620) had
    # already copied framework runtime files over the consumer's newer
    # runtime by then — split-brain (runtime older, pin newer). Worked
    # example: 2026-05-18 dimitri-mint-dev consumer at v1.6.260 against
    # framework at v1.6.225. T-1839 closed the pin door; T-1912 closes
    # the runtime door at the same checkpoint so the guard is complete.
    # T-5372: no `project_version != fw_version` condition — be-tags share
    # VERSION with master, so equal strings must still be decided by ancestry.
    if [ -n "$project_version" ] \
       && [ "$fw_version" != "unknown" ] \
       && [ "$force_downgrade" != true ]; then
        # T-2713: relation via git ancestry, not `sort -V`. The guard below is
        # unchanged in intent; it is simply no longer fed a fabricated direction.
        local _precheck_direction _precheck_sha
        _precheck_sha=$(grep "^version_sha:" "$target_dir/.framework.yaml" 2>/dev/null | sed 's/^version_sha:[[:space:]]*//' || true)
        # T-4235: a shallow source cannot see the recorded sha; fetch its history
        # ourselves rather than refusing with "run fetch --unshallow". On failure
        # the relation below still refuses with that remedy (T-3714).
        fw_source_fetch_history "$FRAMEWORK_ROOT" "$_precheck_sha" "$dry_run" || true
        # Bare call, not $(...) — the reason travels via a global (see lib/version-relation.sh).
        fw_version_relation "$project_version" "$fw_version" "$_precheck_sha" "$FRAMEWORK_ROOT" >/dev/null
        _precheck_direction="$FW_VERSION_RELATION"
        if fw_version_relation_should_refuse "$_precheck_direction"; then
            echo -e "${RED}REFUSED${NC}  Consumer v$project_version vs framework v$fw_version: ${_precheck_direction}." >&2
            echo -e "          ${FW_VERSION_RELATION_REASON}." >&2
            if [ "$_precheck_direction" = "foreign-source" ]; then
                # T-2762: different fault, different remedy. The consumer is fine;
                # the SOURCE is wrong, so "force the downgrade" is the wrong verb to
                # put in front of the reader. Naming the targeted bypass is L-399
                # discipline — a block message that offers only a mechanism aimed at
                # another failure is how agents end up routing around the gate.
                if fw_source_is_shallow "$FRAMEWORK_ROOT" && [ "${FW_AUTOCLONE_SOURCE:-0}" = 1 ]; then
                    # T-3886 (#87): the shallow source is the auto-clone, which is deleted
                    # on exit, so `fetch --unshallow` on it is not a remedy. Name the
                    # recorded SHA and a copy the operator can keep and run.
                    echo -e "          Remedy: clone the framework without --depth, then run that copy against this consumer:" >&2
                    echo -e "            ${BOLD}git clone ${FW_AUTOCLONE_UPSTREAM:-<upstream-url>} framework-full && framework-full/bin/fw upgrade $target_dir${NC}" >&2
                elif fw_source_is_shallow "$FRAMEWORK_ROOT"; then
                    # T-3714: truncated history, not a foreign one — one command fixes it.
                    echo -e "          Remedy: ${BOLD}git -C $FRAMEWORK_ROOT fetch --unshallow${NC}, then re-run fw upgrade." >&2
                else
                    echo -e "          Upgrading from it would overwrite the consumer's files with a" >&2
                    echo -e "          history that never held them." >&2
                    echo -e "          Likely cause: a stale global shim. Check which fw is running:" >&2
                    echo -e "            readlink -f \"\$(command -v fw)\"" >&2
                    echo -e "          Then re-run from the consumer's own vendored framework, or from an" >&2
                    echo -e "          upstream checkout that contains the consumer's commit." >&2
                fi
                echo -e "          To proceed anyway: ${BOLD}FW_ALLOW_FOREIGN_SOURCE=1${NC} (logged Tier-2)." >&2
            else
                echo -e "          Running fw upgrade here would downgrade the runtime (.agentic-framework/)" >&2
                echo -e "          AND the pinned version, creating a split-brain state (T-1912 class)." >&2
                echo -e "          To proceed anyway: re-run with ${BOLD}--force-downgrade${NC}." >&2
            fi
            return 1
        fi
        if [ "$_precheck_direction" = "undecidable" ]; then
            echo -e "${YELLOW}WARN${NC}    Version relation undetermined: ${FW_VERSION_RELATION_REASON}." >&2
            echo -e "          Proceeding (T-2713 default). This upgrade records version_sha, so the" >&2
            echo -e "          next comparison will be decidable. Set FW_UNDECIDABLE_VERSION_PROCEED=0 to refuse instead." >&2
        fi
    fi

    # T-4278: an upgrade that refuses must leave the consumer byte-identical. The
    # vendor step (4b) refuses on consumer-local files (T-3850), but by then steps
    # 0-4 had written: ring20 got the new CLAUDE.md governance over the old code.
    # Ask for the same verdict here, before the first write. Same flags as step 4b.
    if [ "$dry_run" != true ] && [ -d "$target_dir/.agentic-framework" ]; then
        # T-5604: do_vendor lives in bin/fw. Without it the precheck cannot decide, so
        # refuse (fail closed) and say so, instead of the local-files message below.
        if ! declare -F do_vendor >/dev/null; then
            echo -e "${RED}REFUSED${NC}  The vendor precheck cannot run: do_vendor is not loaded (it is defined in bin/fw)." >&2
            echo -e "          Run the upgrade through fw (fw upgrade), not by sourcing lib/upgrade.sh alone: nothing was changed." >&2
            return 1
        fi
        local _pre_vendor_rc=0 _pre_vendor_out
        # Capture, then print: `|| rc=` keeps errexit+pipefail from exiting bin/fw,
        # and T-5516 reads the output for edited framework files below.
        _pre_vendor_out=$(do_vendor --target "$target_dir" --source "$FRAMEWORK_ROOT" --precheck ${_vendor_extra[@]+"${_vendor_extra[@]}"} 2>&1) \
            || _pre_vendor_rc=$?
        [ -n "$_pre_vendor_out" ] && printf '%s\n' "$_pre_vendor_out" | sed 's/^/  /'
        if [ "$_pre_vendor_rc" -ne 0 ]; then
            echo -e "${RED}REFUSED${NC}  The vendor step would refuse (local files under .agentic-framework/, T-3850)," >&2
            echo -e "          so the upgrade refused before any step wrote: nothing was changed." >&2
            echo -e "          Keep them: list them in .fwvendor-preserve.yaml, then re-run fw upgrade." >&2
            echo -e "          Lose them: re-run with ${BOLD}--allow-delete-locals${NC} (logged Tier-2; copies kept)." >&2
            # T-5516: an edited framework file may be a local patch this release now
            # carries (aef-greenfield-test, T-5507): then neither keep nor lose it.
            if [[ "$_pre_vendor_out" == *"edited locally"* ]]; then
                echo -e "          Reverse it: if the edited files carry a local patch that this release now" >&2
                echo -e "          includes, undo the patch (git checkout -- <file>, or git revert <patch commit>)," >&2
                echo -e "          then re-run fw upgrade." >&2
            fi
            return 1
        fi
    fi

    # T-4688: no self-vendor here. The _self_vendor_* helpers write into
    # $FRAMEWORK_ROOT/.agentic-framework/, and do_upgrade refuses target ==
    # FRAMEWORK_ROOT above, so the step (T-1217 / T-2095) only ever mutated the
    # SOURCE serving this upgrade: a clone used to rehearse then upgrade came out
    # dirty (TermLink be.6: tools/corpus_lenses.yaml modified, a file added).
    # Self-vendoring belongs to the framework repo's own `fw vendor self` (pre-push
    # gate T-2240, audit drift scan). --no-self-vendor is still accepted (no-op).
    if [ "$no_self_vendor" = true ]; then
        echo -e "  ${YELLOW}Self-vendor skipped${NC} (--no-self-vendor)"
    else
        echo -e "  ${YELLOW}Self-vendor skipped${NC} (upgrade never writes its source; run \`fw vendor self\` in the framework repo — T-4688)"
    fi

    # ── 1. CLAUDE.md — preserve project sections, update governance ──
    # T-3884: did the enforcement baseline match BEFORE this upgrade touched
    # settings.json? Step 10 refreshes it only then — never launders a drift.
    local _ef_pre_state
    _ef_pre_state=$(_ef_baseline_state "$target_dir")
    # T-3882: cron jobs step 3b ADDED in this (real) run, for the closing next steps.
    local _cron_added_ids=""

    echo -e "${YELLOW}[1/10] CLAUDE.md governance sections${NC}"

    local project_claude="$target_dir/CLAUDE.md"
    local template_file="$FRAMEWORK_ROOT/lib/templates/claude-project.md"

    if [ -f "$project_claude" ] && [ -f "$template_file" ]; then
        # T-3150: refuse before touching anything when a project-owned marker is
        # unmatched. Both the positional path and a to-EOF guess would drop or
        # mangle exactly the content the markers were added to protect.
        local marker_problems
        marker_problems=$(_fw_project_owned_check "$project_claude")
        if [ -n "$marker_problems" ]; then
            echo -e "  ${RED}REFUSED${NC}  Unmatched project-owned marker in $project_claude" >&2
            printf '        %s\n' "$marker_problems" >&2
            echo -e "        A project-owned region is \`<!-- project-owned: begin -->\` ... \`<!-- project-owned: end -->\`." >&2
            echo -e "        Close the region (or remove the stray marker) and re-run \`fw upgrade\`." >&2
            echo -e "        CLAUDE.md was NOT rewritten — no other upgrade step ran." >&2
            return 1
        fi

        # Extract project-specific sections (everything before "## Core Principle")
        local project_header
        project_header=$(sed -n '1,/^## Core Principle$/{ /^## Core Principle$/d; p; }' "$project_claude")

        # Extract governance sections from template (from "## Core Principle" onwards)
        local governance
        governance=$(sed -n '/^## Core Principle$/,$ p' "$template_file")

        if [ -z "$project_header" ]; then
            # No project header found — file might be the raw template or custom
            project_header="# CLAUDE.md

Claude Code integration for the Agentic Engineering Framework.
For the provider-neutral framework guide, see \`FRAMEWORK.md\`.

This file is auto-loaded by Claude Code. It contains the full operating guide
plus Claude Code-specific integration notes.

## Project Overview

**Project:** $project_name

<!-- Add your project description, tech stack, and conventions below -->

## Tech Stack and Conventions

<!-- Define your project's tech stack, coding standards, and conventions here -->

## Project-Specific Rules

<!-- Add any project-specific rules that agents must follow -->

"
        fi

        # Fix any leftover placeholders in existing file
        if grep -q "__PROJECT_NAME__" "$project_claude" 2>/dev/null; then
            if [ "$dry_run" != true ]; then
                _sed_i "s|__PROJECT_NAME__|$project_name|g" "$project_claude"
                echo -e "  ${GREEN}FIXED${NC}  Replaced __PROJECT_NAME__ placeholder"
                changes=$((changes + 1))
            else
                echo -e "  ${CYAN}WOULD FIX${NC}  __PROJECT_NAME__ placeholder"
                changes=$((changes + 1))
            fi
        fi

        # T-3150: collect the declared project-owned regions that must survive.
        # Regions already contained in the header sit above `## Core Principle`
        # and would otherwise be emitted twice — de-duplicating by content is
        # what makes a second `fw upgrade` a no-op.
        local project_owned="" _po_count _po_i _po_region
        _po_count=$(_fw_project_owned_count "$project_claude")
        _po_i=1
        while [ "$_po_i" -le "${_po_count:-0}" ]; do
            _po_region=$(_fw_project_owned_region "$project_claude" "$_po_i")
            _po_i=$((_po_i + 1))
            [ -n "$_po_region" ] || continue
            case "$project_header" in *"$_po_region"*) continue ;; esac
            if [ -n "$project_owned" ]; then
                project_owned="$project_owned
$_po_region"
            else
                project_owned="$_po_region"
            fi
        done

        # The tail the rebuilt file should carry: framework governance, then the
        # surviving project-owned regions. With no markers this is byte-for-byte
        # the pre-T-3150 tail.
        local governance_tail="$governance"
        if [ -n "$project_owned" ]; then
            governance_tail="$governance
$project_owned"
        fi

        # Compare current governance with template
        local current_governance
        current_governance=$(sed -n '/^## Core Principle$/,$ p' "$project_claude")

        # T-4232: the rebuild below replaces the whole governance section. A line the
        # consumer added or edited inside it is deleted with no trace (the .bak is the
        # only copy, and the post-write detector is skipped by dry-run). Refuse before
        # writing unless the section is the stock copy of the template this project was
        # last upgraded from: the vendored copy, still pre-upgrade at this step (step
        # 4b syncs it later). A stock copy only loses framework text the template dropped.
        local _gv_at_risk="" _gv_base="$target_dir/.agentic-framework/lib/templates/claude-project.md"
        if [ "$current_governance" != "$governance_tail" ]; then
            _gv_at_risk=$(_fw_governance_at_risk "$project_claude" "$governance_tail")
        fi
        if [ -n "$_gv_at_risk" ]; then
            local _gv_stock=false
            if [ -f "$_gv_base" ]; then
                local _gv_base_tail
                _gv_base_tail=$(sed -n '/^## Core Principle$/,$ p' "$_gv_base")
                if [ -n "$project_owned" ]; then
                    _gv_base_tail="$_gv_base_tail
$project_owned"
                fi
                [ "$current_governance" = "$_gv_base_tail" ] && _gv_stock=true
            fi
            # T-4894: a line some older framework template carried is framework text, not a
            # local edit (0506: governance older than even the vendored template). Set those
            # aside; with no git history to read, the helper sets nothing aside.
            local _gv_known=0 _gv_kerr
            if [ "$_gv_stock" != true ] && [ -f "$FRAMEWORK_ROOT/lib/governance_known.py" ]; then
                _gv_kerr=$(mktemp)
                _gv_at_risk=$(printf '%s\n' "$_gv_at_risk" \
                    | python3 "$FRAMEWORK_ROOT/lib/governance_known.py" filter "$FRAMEWORK_ROOT" 2>"$_gv_kerr") \
                    || _gv_at_risk=$(_fw_governance_at_risk "$project_claude" "$governance_tail")
                _gv_known=$(sed -n 's/^known=\([0-9]*\)$/\1/p' "$_gv_kerr" | tail -1)
                rm -f "$_gv_kerr"
                _gv_known=${_gv_known:-0}
                if [ -z "$_gv_at_risk" ]; then
                    _gv_stock=true
                    echo -e "  ${CYAN}NOTE${NC}  $_gv_known governance line(s) are text from an older framework template; the rebuild replaces them (T-4894)"
                fi
            fi
            if [ "$_gv_stock" != true ]; then
                local _gv_n
                _gv_n=$(printf '%s\n' "$_gv_at_risk" | wc -l | tr -d ' ')
                echo -e "  ${RED}REFUSED${NC}  $_gv_n line(s) in the CLAUDE.md governance section would be deleted" >&2
                printf '%s\n' "$_gv_at_risk" | head -8 | sed 's/^/        /' >&2
                [ "$_gv_n" -gt 8 ] && echo "        ... ($((_gv_n - 8)) more)" >&2
                if [ "$_gv_known" -gt 0 ]; then
                    echo -e "        ($_gv_known more line(s) are text from an older framework template; those are not at risk — T-4894)" >&2
                fi
                echo -e "        These are not in the framework template and not inside a project-owned region." >&2
                echo -e "        Move them into a region below the governance section, between" >&2
                echo -e "        \`<!-- project-owned: begin -->\` and \`<!-- project-owned: end -->\`, then re-run \`fw upgrade\`." >&2
                echo -e "        Or remove them if the framework now carries the rule." >&2
                echo -e "        CLAUDE.md was NOT rewritten — no other upgrade step ran." >&2
                return 1
            fi
        fi

        if [ "$current_governance" = "$governance_tail" ]; then
            echo -e "  ${GREEN}OK${NC}  Already up to date"
            # T-4821: a backup identical to CLAUDE.md holds nothing to recover.
            if [ "$dry_run" != true ] && [ -f "${project_claude}.bak" ] \
                && cmp -s "$project_claude" "${project_claude}.bak"; then
                rm -f "${project_claude}.bak"
                echo -e "  ${GREEN}REMOVED${NC}  CLAUDE.md.bak (identical to CLAUDE.md)"
            fi
        else
            changes=$((changes + 1))
            if [ "$dry_run" = true ]; then
                local current_lines new_lines
                current_lines=$(echo "$current_governance" | wc -l)
                new_lines=$(echo "$governance_tail" | wc -l)
                echo -e "  ${CYAN}WOULD UPDATE${NC}  Governance sections ($current_lines → $new_lines lines)"
            else
                # Backup before overwriting
                cp "$project_claude" "${project_claude}.bak"
                # Write combined file, fix any leftover placeholders
                project_header="${project_header//__PROJECT_NAME__/$project_name}"
                printf '%s\n%s\n' "$project_header" "$governance_tail" > "$project_claude"
                if cmp -s "$project_claude" "${project_claude}.bak"; then
                    # T-4821: the rewrite produced the same bytes; keep no backup of them.
                    rm -f "${project_claude}.bak"
                    _t4697_wrote "$project_claude"
                    echo -e "  ${GREEN}OK${NC}  Already up to date (rewrite changed no byte)"
                else
                    _t4697_wrote "$project_claude" "${project_claude}.bak"
                    echo -e "  ${GREEN}UPDATED${NC}  Governance sections refreshed from framework template. Backup: CLAUDE.md.bak"
                fi
                if [ -n "$project_owned" ]; then
                    local _po_kept
                    _po_kept=$(printf '%s\n' "$project_owned" \
                        | grep -c '^[[:space:]]*<!-- project-owned: begin -->[[:space:]]*$' || true)
                    echo -e "  ${GREEN}KEPT${NC}     $_po_kept project-owned region(s) preserved verbatim below governance"
                fi

                # T-1629/G-055: Detect inline-customization regressions in
                # governance sections. The wholesale-replace above cannot
                # preserve project-specific INLINE additions inside governance
                # (extra rows in tables, modified bullet text). Surface lost
                # lines so the operator decides whether to re-apply them.
                # Without this audit the regression goes silent — observed
                # 2026-05-03 (PL-124 hit twice within 7d → G-055).
                local lost_lines lost_count
                lost_lines=$(grep -Fxv -f "$project_claude" "${project_claude}.bak" 2>/dev/null \
                    | grep -vE '^[[:space:]]*$' || true)
                if [ -n "$lost_lines" ]; then
                    lost_count=$(printf '%s\n' "$lost_lines" | wc -l)
                    echo -e "  ${YELLOW}!${NC}  $lost_count line(s) in CLAUDE.md.bak are absent from the new CLAUDE.md."
                    echo -e "      These may be project-specific inline customizations the template"
                    echo -e "      merge cannot preserve. First lines:"
                    printf '%s\n' "$lost_lines" | head -8 | sed 's/^/        /'
                    if [ "$lost_count" -gt 8 ]; then
                        echo "        ... ($((lost_count - 8)) more — full diff: diff CLAUDE.md.bak CLAUDE.md)"
                    fi
                    echo -e "      ${YELLOW}Review and re-apply if needed, then remove CLAUDE.md.bak to clear.${NC}"
                    echo -e "      Background: G-055 / PL-124 (.context/project/{concerns,learnings}.yaml)"
                fi
            fi
        fi
    elif [ ! -f "$project_claude" ]; then
        changes=$((changes + 1))
        if [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD CREATE${NC}  CLAUDE.md from template"
            _t4692_would+=("CLAUDE.md")
        else
            sed "s|__PROJECT_NAME__|$project_name|g" "$template_file" > "$project_claude"
            _t4697_wrote "$project_claude"
            echo -e "  ${GREEN}CREATED${NC}  CLAUDE.md from template"
        fi
    else
        echo -e "  ${YELLOW}SKIP${NC}  Template not found at $template_file"
        skipped=$((skipped + 1))
    fi

    # ── 0. Directory skeleton (T-2758; placed after step 1's refusals, T-4503) ──
    #
    # Step 8 below has always created the .context/ subdirectories. It runs FIVE
    # STEPS TOO LATE: step 3 copies seed files into .context/project/, and on a
    # consumer that doesn't have that directory yet the cp fails, `fw upgrade`
    # exits 1, and steps 4-10 — hooks, resume.md, shim, vendor — never run. The
    # consumer is left half-upgraded, having already taken steps 1 and 2.
    #
    # The ordering was invisible because every consumer that reached step 3 had
    # been through `fw init`, which creates the tree. The shape that breaks is a
    # project holding .framework.yaml and little else — which is exactly what the
    # tests construct, and why lib_upgrade.bats had three red tests attributed to
    # resume.md drift when the run was dying long before resume.md.
    #
    # Creating the skeleton up front rather than adding a mkdir at the one line
    # observed failing: the next step added below is written against a consumer
    # that already has its directories, and would inherit the same bug.
    if [ "$dry_run" != true ]; then
        local _skel
        for _skel in audits bus episodic handovers inbox project qa scans working; do
            mkdir -p "$target_dir/.context/$_skel"
        done
        mkdir -p "$target_dir/.tasks/templates" "$target_dir/.claude/commands" "$target_dir/policy"
    fi
    # T-4503: this block used to run BEFORE step 1, so a CLAUDE.md refusal (T-3150
    # marker, governance-deletion) had already created these dirs. Step 1 needs none
    # of them; step 3 (first reader) comes after.

    # T-3955/T-3956: one decision per template-owned project file. Any difference from the
    # template used to mean "drift → replace (.bak)", which overwrote a consumer's customised
    # /resume and, in 010-termlink (the toolkit's origin), 15 NEWER files with older copies.
    # lib/upgrade_template_sync.py updates only a stock copy (hash = what the framework last
    # wrote); a customised, newer or unrecorded file is KEPT and the template is written
    # beside it as <file>.upstream. Consumers can claim files in .fwvendor-preserve.yaml
    # (project_files:). Used by steps 2, 7 and 7b.
    local _uts="$FRAMEWORK_ROOT/lib/upgrade_template_sync.py" _uts_dry="" _uts_line
    local _t1867_changes=0
    [ "$dry_run" = true ] && _uts_dry="--dry-run"
    _uts_report() {   # one helper line -> colour + change count
        local line="$1" st="${1%% *}" _rel
        case "$st" in
            OK) return 0 ;;
            ERROR|WOULD-*) ;;
            *) _rel="${line#* }"; _rel="${_rel%% *}"; _t4697_wrote "$_rel" "$_rel.upstream" .context/upgrade-template-stamp.json ;;
        esac
        # T-4814: name every .upstream this run wrote again in the summary
        case "$st" in KEPT|PRESERVED) [ -f "$target_dir/$_rel.upstream" ] && _t4814_upstream+=("$_rel") ;; esac
        case "$st" in
            KEPT|WOULD-KEPT|PRESERVED|WOULD-PRESERVED) echo -e "  ${YELLOW}${st}${NC}  ${line#* }" ;;
            ERROR) echo -e "  ${YELLOW}WARN${NC}  template sync skipped — ${line#* } (file left untouched)"; return 0 ;;
            WOULD-*) echo -e "  ${CYAN}${st}${NC}  ${line#* }" ;;
            *) echo -e "  ${GREEN}${st}${NC}  ${line#* }" ;;
        esac
        changes=$((changes + 1)); _t1867_changes=$((_t1867_changes + 1))
    }

    # ── 2. Task templates ──
    # T-3965 (010 finding 17): this step was a bare cp on any difference, so a consumer's
    # customised default.md was lost on every upgrade. Same helper as steps 7/7b. The
    # shipped-hash list makes an UNSTAMPED stale stock copy (every consumer, the first time)
    # an update rather than a KEPT, so schema fields still arrive through the templates.
    echo -e "${YELLOW}[2/10] Task templates${NC}"

    local _tmpl_known="$FRAMEWORK_ROOT/lib/upgrade_template_shipped.py"
    _t1867_changes=0
    for tmpl in "$FRAMEWORK_ROOT/.tasks/templates/"*.md; do
        [ -f "$tmpl" ] || continue
        _uts_line=$(python3 "$_uts" "$target_dir" "$tmpl" ".tasks/templates/$(basename "$tmpl")" $_uts_dry "--known=$_tmpl_known" 2>&1) || _uts_line="ERROR helper failed: ${_uts_line:-no output}"
        _uts_report "$_uts_line"
    done
    # T-3974 (ring20): the workflow-management tasks WM-001..003 that the active-task
    # gate tells agents to focus. Never seeded before, so the advice failed on every
    # consumer. Missing → CREATED; stock → UPDATED; edited → KEPT + .upstream.
    for tmpl in "$FRAMEWORK_ROOT/.tasks/workflow/"WM-*.md; do
        [ -f "$tmpl" ] || continue
        _uts_line=$(python3 "$_uts" "$target_dir" "$tmpl" ".tasks/workflow/$(basename "$tmpl")" $_uts_dry 2>&1) || _uts_line="ERROR helper failed: ${_uts_line:-no output}"
        _uts_report "$_uts_line"
    done
    if [ "$_t1867_changes" -eq 0 ]; then
        echo -e "  ${GREEN}OK${NC}  All templates current"
    fi

    # T-3948: the T-2188 inception schema gate (installed with the hooks) refuses every edit to
    # an inception without target_blast_radius/voi_score. AEF backfilled its own corpus
    # (T-2193) but no consumer's: an upgraded project's older inceptions were left without the
    # fields, and the first agent edit to one was refused. Backfill them here.
    if [ -d "$target_dir/.tasks" ]; then
        local _isb_out _isb_n
        if [ "$dry_run" = true ]; then
            _isb_out=$(python3 "$FRAMEWORK_ROOT/lib/inception_schema_backfill.py" --dry-run "$target_dir/.tasks" 2>&1 || true)
        else
            _isb_out=$(python3 "$FRAMEWORK_ROOT/lib/inception_schema_backfill.py" "$target_dir/.tasks" 2>&1 || true)
        fi
        _isb_n=$(printf '%s\n' "$_isb_out" | grep -cE '^(WOULD BACKFILL|BACKFILLED) ' || true)
        local _isb_line
        while IFS= read -r _isb_line; do
            case "$_isb_line" in BACKFILLED\ *) _isb_line="${_isb_line#BACKFILLED }"; _t4697_wrote "${_isb_line%: *}" ;; esac
        done <<< "$_isb_out"
        if [ "${_isb_n:-0}" -gt 0 ]; then
            changes=$((changes + 1))
            if [ "$dry_run" = true ]; then
                echo -e "  ${CYAN}WOULD BACKFILL${NC}  inception schema fields on $_isb_n inception(s) (T-3948)"
            else
                echo -e "  ${GREEN}BACKFILLED${NC}  inception schema fields (target_blast_radius: 3, voi_score: 0.5) on $_isb_n inception(s) (T-3948)"
            fi
        else
            echo -e "  ${GREEN}OK${NC}  Every inception carries the schema fields"
        fi
    fi

    # ── 3. Seed files (universal governance items) ──
    echo -e "${YELLOW}[3/10] Seed files (universal governance)${NC}"

    local seed_updated=0
    for seed_name in practices decisions patterns; do
        local seed_file="$FRAMEWORK_ROOT/lib/seeds/${seed_name}.yaml"
        local project_file="$target_dir/.context/project/${seed_name}.yaml"

        [ -f "$seed_file" ] || continue

        if [ ! -f "$project_file" ]; then
            seed_updated=$((seed_updated + 1))
            if [ "$dry_run" != true ]; then
                cp "$seed_file" "$project_file"
                _t4697_wrote "$project_file"
            fi
        elif ! diff -q "$seed_file" "$project_file" > /dev/null 2>&1; then
            # File differs — check if project has added project-specific items
            # Count items in each
            local seed_count project_count
            seed_count=$(grep -c "^  - " "$seed_file" 2>/dev/null || true)
            project_count=$(grep -c "^  - " "$project_file" 2>/dev/null || true)
            seed_count=${seed_count:-0}
            project_count=${project_count:-0}

            if [ "$project_count" -gt "$seed_count" ]; then
                # Project has more items — has been customized, skip
                echo -e "  ${YELLOW}SKIP${NC}  ${seed_name}.yaml (has project-specific items — manual merge recommended)"
                skipped=$((skipped + 1))
            else
                seed_updated=$((seed_updated + 1))
                if [ "$dry_run" != true ]; then
                    cp "$seed_file" "$project_file"
                    _t4697_wrote "$project_file"
                fi
            fi
        fi
    done

    if [ "$seed_updated" -gt 0 ]; then
        changes=$((changes + 1))
        if [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD UPDATE${NC}  $seed_updated seed file(s)"
        else
            echo -e "  ${GREEN}UPDATED${NC}  $seed_updated seed file(s)"
        fi
    elif [ "$skipped" -eq 0 ]; then
        echo -e "  ${GREEN}OK${NC}  All seeds current"
    fi

    # ── 3b. Cron registry (T-448/T-653) ──
    local cron_seeded=0
    if [ ! -d "$target_dir/.context/cron" ]; then
        cron_seeded=$((cron_seeded + 1))
        if [ "$dry_run" != true ]; then
            mkdir -p "$target_dir/.context/cron"
        fi
    fi
    # T-5962: a project scheduled before the registry existed has its jobs only in a
    # crontab. Seeding `jobs: []` over that, then regenerating, dropped the whole
    # schedule. The older jobs go into the new registry; if they cannot be read, no
    # registry is written, so nothing regenerates the crontab from an empty one.
    local _ci_imported=0 _ci_out="" _ci_line _ci_root _ci_tmp
    if [ ! -f "$target_dir/.context/cron-registry.yaml" ]; then
        source "$FRAMEWORK_ROOT/lib/cron-seed.sh"
        source "$FRAMEWORK_ROOT/lib/cron-registry.sh"
        _ci_root=$(cron_project_root "$target_dir")
        cron_seeded=$((cron_seeded + 1))
        _ci_tmp="$target_dir/.context/cron-registry.yaml.tmp-import"
        if [ "$dry_run" != true ]; then
            cat > "$_ci_tmp" << 'CRONREGEOF'
# Cron Registry — Structured source of truth for scheduled jobs (T-448)
# Read by web/blueprints/cron.py and fw cron generate.
#
# Every job REQUIRES a unique, non-empty string `id:` (T-3171). `fw cron
# generate` refuses to write a crontab if any job is missing one or if two
# jobs share one — `fw cron list`, `fw cron run <id>`, and Watchtower
# pause/resume all key off `id:` directly and error/404 without it. If you
# are building this file from an existing crontab (no ids in `crontab -l`),
# invent a short kebab-case id per job before generating.
#
# Reserved ids — web/blueprints/cron.py special-cases these to infer
# "last run" from filesystem artifacts instead of cron audit output. Naming
# an unrelated job with one of these ids silently hijacks that display
# logic: docs-daily, retention-daily, pickup-process, liveness-1m.
jobs: []
CRONREGEOF
        fi
        if _ci_out=$(CRON_IMPORT_MAIN_ROOT="$_ci_root" cron_import_crontab "$_ci_tmp" "$target_dir" 2>&1); then
            if [ "$dry_run" != true ]; then
                _t4697_wrote .context/cron-registry.yaml
                mv "$_ci_tmp" "$target_dir/.context/cron-registry.yaml"
            fi
            while IFS= read -r _ci_line; do
                case "$_ci_line" in
                    IMPORTED\ *)
                        _ci_imported=$((_ci_imported + 1))
                        if [ "$dry_run" = true ]; then
                            echo -e "  ${CYAN}WOULD IMPORT${NC}  cron job ${_ci_line#IMPORTED }"
                        else
                            echo -e "  ${GREEN}IMPORTED${NC}  cron job ${_ci_line#IMPORTED }"
                        fi ;;
                    NOTE\ *) echo -e "  ${YELLOW}WARN${NC}  Cron import: ${_ci_line#NOTE }" ;;
                esac
            done <<< "$_ci_out"
        else
            rm -f "$_ci_tmp"
            cron_seeded=$((cron_seeded - 1))
            echo -e "  ${YELLOW}WARN${NC}  Older cron schedule could not be imported; no cron registry written, existing crontab left as it is"
            printf '%s\n' "$_ci_out" | sed 's/^/        /'
        fi
    fi
    if [ "$cron_seeded" -gt 0 ]; then
        changes=$((changes + 1))
        if [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD SEED${NC}  Cron registry + directory"
        else
            echo -e "  ${GREEN}SEEDED${NC}  Cron registry + directory"
        fi
    fi

    # T-3673: framework-owned cron jobs missing from an existing registry.
    # Add-only by id — an operator-edited job with the same id is never touched.
    if [ -f "$target_dir/.context/cron-registry.yaml" ] && [ -f "$FRAMEWORK_ROOT/lib/cron-seed.sh" ]; then
        source "$FRAMEWORK_ROOT/lib/cron-seed.sh"
        local _cs_out _cs_line _cs_added=0
        _cs_out=$(CRON_SEED_DRY_RUN=$([ "$dry_run" = true ] && echo 1) \
            cron_seed_ensure_jobs "$target_dir/.context/cron-registry.yaml" "$target_dir" 2>&1) || {
            echo -e "  ${YELLOW}WARN${NC}  Cron registry job merge failed: $_cs_out"
            _cs_out=""
        }
        while IFS= read -r _cs_line; do
            case "$_cs_line" in
                ADDED\ *)
                    _cs_added=$((_cs_added + 1)); changes=$((changes + 1))
                    if [ "$dry_run" = true ]; then
                        echo -e "  ${CYAN}WOULD ADD${NC}  cron job ${_cs_line#ADDED }"
                    else
                        echo -e "  ${GREEN}ADDED${NC}  cron job ${_cs_line#ADDED }"
                        _cron_added_ids="${_cron_added_ids:+$_cron_added_ids }${_cs_line#ADDED }"   # T-3882
                        _t4697_wrote .context/cron-registry.yaml
                    fi ;;
                PRESENT\ *) echo -e "  ${GREEN}OK${NC}  cron job ${_cs_line#PRESENT } already present" ;;
            esac
        done <<< "$_cs_out"
        # T-4555: also regenerate an existing source when no job was added. The
        # renderer itself changes between releases (T-3162 '; exit ${PIPESTATUS[0]}',
        # T-4351 reindex stagger), so a crontab the old framework generated no
        # longer matches what the unchanged registry renders to, and doctor/audit
        # report "registry edited but not generated" on a registry nobody edited.
        local _cg_src="$target_dir/.context/cron/agentic-audit.crontab" _cg_before=""
        if [ "$dry_run" != true ] && { [ "$_cs_added" -gt 0 ] || [ "$_ci_imported" -gt 0 ] || [ -f "$_cg_src" ]; }; then
            [ -f "$_cg_src" ] && _cg_before=$(cat "$_cg_src")
            # T-3835: $FRAMEWORK_ROOT may be the temp upstream clone; generate
            # resolves the consumer's durable fw itself and refuses a temp one.
            # Its refusal is shown, not swallowed.
            # T-4822: FW_REEXEC_DEPTH=1 — this fw IS the release being installed.
            # With target_dir a linked worktree, the T-3111 redirect would hand
            # generate to the main checkout's older fw and its older renderer.
            local _cg_out
            _t4697_wrote "$_cg_src"
            if _cg_out=$(cd "$target_dir" && PROJECT_ROOT="$target_dir" FW_REEXEC_DEPTH=1 "$FRAMEWORK_ROOT/bin/fw" cron generate 2>&1); then
                if [ "$_cs_added" -gt 0 ]; then
                    echo -e "  ${GREEN}OK${NC}  Cron source regenerated — run: $(_emit_user_command_in "$target_dir" "cron install")  to deploy"
                elif [ "$(cat "$_cg_src" 2>/dev/null)" != "$_cg_before" ]; then
                    changes=$((changes + 1))
                    echo -e "  ${GREEN}REGENERATED${NC}  Cron source (framework cron renderer changed) — run: $(_emit_user_command_in "$target_dir" "cron install")  to deploy"
                fi
            else
                echo -e "  ${YELLOW}WARN${NC}  'fw cron generate' failed — run it manually: $(_emit_user_command_in "$target_dir" "cron generate") && $(_fw_cmd) cron install"
                printf '%s\n' "$_cg_out" | sed 's/^/        /'
            fi
        fi
    fi

    # ── 3c. BVP policy files (T-2262 / arc-006 Slice 2B) ──
    # Sibling of T-2261's lib/init.sh wiring. Seed BVP-policy files on consumers
    # that pre-date T-2261. Copy-on-missing only — consumer customisation survives.
    local bvp_seeded=0
    if [ ! -f "$target_dir/policy/value-drivers.yaml" ] && [ -f "$FRAMEWORK_ROOT/policy/value-drivers.yaml" ]; then
        bvp_seeded=$((bvp_seeded + 1))
        if [ "$dry_run" != true ]; then
            mkdir -p "$target_dir/policy"
            cp "$FRAMEWORK_ROOT/policy/value-drivers.yaml" "$target_dir/policy/value-drivers.yaml"
            _t4697_wrote policy/value-drivers.yaml
        fi
    fi
    if [ ! -f "$target_dir/policy/bvp-scoring-rubric.md" ] && [ -f "$FRAMEWORK_ROOT/policy/bvp-scoring-rubric.md" ]; then
        bvp_seeded=$((bvp_seeded + 1))
        if [ "$dry_run" != true ]; then
            mkdir -p "$target_dir/policy"
            cp "$FRAMEWORK_ROOT/policy/bvp-scoring-rubric.md" "$target_dir/policy/bvp-scoring-rubric.md"
            _t4697_wrote policy/bvp-scoring-rubric.md
        fi
    fi
    if [ "$bvp_seeded" -gt 0 ]; then
        changes=$((changes + 1))
        if [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD SEED${NC}  BVP policy files ($bvp_seeded file(s))"
        else
            echo -e "  ${GREEN}SEEDED${NC}  BVP policy files ($bvp_seeded file(s))"
        fi
    fi

    # ── 3d. Project objectives authoring task (T-3636, T-3535 IW-3) ──
    # One authoring moment per project. A consumer with no objectives file and no
    # objectives-authoring task gets ONE task to write its own. Never a copy of the
    # framework's objectives.yaml (Directive 4) — that file is this repo's state.
    local _obj_lib="$FRAMEWORK_ROOT/lib/objectives-seed.sh"
    [ -f "$_obj_lib" ] || _obj_lib="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/objectives-seed.sh"
    if [ -f "$_obj_lib" ] && [ -d "$target_dir/.tasks" ]; then
        # shellcheck source=lib/objectives-seed.sh
        source "$_obj_lib"
        if [ "$(fw_objectives_seed_status "$target_dir")" = "needed" ]; then
            changes=$((changes + 1))
            if [ "$dry_run" = true ]; then
                echo -e "  ${CYAN}WOULD SEED${NC}  task: write down this project's objectives (.context/project/objectives.yaml)"
            else
                local _obj_task
                if _obj_task=$(fw_objectives_seed_task "$target_dir" "$FRAMEWORK_ROOT" "$project_name"); then
                    _t4697_wrote "$_obj_task"
                    echo -e "  ${GREEN}SEEDED${NC}  task $(basename "$_obj_task" .md): write down this project's objectives (one time)"
                else
                    echo -e "  ${YELLOW}WARN${NC}  could not seed the objectives task — see message above"
                fi
            fi
        fi
    fi

    # ── 4. Git hooks ──
    echo -e "${YELLOW}[4/10] Git hooks${NC}"

    # T-3129: `-e` — see lib/setup.sh; install-hooks itself is already
    # worktree-correct, this gate was the blind spot.
    if [ -e "$target_dir/.git" ]; then
        if [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD REINSTALL${NC}  Git hooks"
            changes=$((changes + 1))
        else
            if PROJECT_ROOT="$target_dir" "$FRAMEWORK_ROOT/agents/git/git.sh" install-hooks > /dev/null 2>&1; then
                echo -e "  ${GREEN}UPDATED${NC}  Git hooks reinstalled"
                changes=$((changes + 1))
            else
                echo -e "  ${YELLOW}WARN${NC}  Git hook installation failed"
                skipped=$((skipped + 1))
            fi
        fi
    else
        echo -e "  ${CYAN}SKIP${NC}  Not a git repository"
    fi

    # ── 4b. Vendored framework scripts (.agentic-framework/) ──
    # T-1157: Collapsed from 120-line handcrafted per-file sync into single do_vendor call.
    # do_vendor (bin/fw:118) maintains the canonical includes list (bin lib agents web docs
    # .tasks/templates FRAMEWORK.md metrics.sh). This eliminates the enumeration-divergence
    # bug that caused fw upgrade to silently skip web/ (T-1109 RCA).
    echo -e "${YELLOW}[4b/9] Vendored framework scripts${NC}"

    local vendored_dir="$target_dir/.agentic-framework"
    local _t5647_wt_old=0        # T-5647: 1 = the running Watchtower still serves pre-upgrade web/
    local _t5609_vendor=absent   # T-5609: absent | ok | failed — gates step 4d
    # T-5775: tests/ is not in the vendor includes, so a .agentic-framework/tests/ here is a
    # leftover this upgrade does not refresh; graded against the new code it fails (150, be.119).
    local _t5775_line=""
    if [ -f "$FRAMEWORK_ROOT/lib/stale-vendored-tests.sh" ]; then
        source "$FRAMEWORK_ROOT/lib/stale-vendored-tests.sh"
        if _t5775_line="$(fw_stale_vendored_tests "$target_dir")"; then
            echo -e "  ${YELLOW}NOTE${NC}  $_t5775_line"
        fi
    fi
    if [ -d "$vendored_dir" ]; then
        # T-2093 F5 fix: capture do_vendor's exit via PIPESTATUS — the pipe
        # through `sed` always exits 0 and used to mask vendor failures
        # (T-1109's enumeration-divergence class). Without this, a vendor
        # source missing a file produced a silent "Upgrade Complete".
        local _vendor_rc=0
        if [ "$dry_run" = true ]; then
            # T-3907: forward the flags so the preview predicts THIS run's verdict.
            do_vendor --target "$target_dir" --source "$FRAMEWORK_ROOT" --dry-run ${_vendor_extra[@]+"${_vendor_extra[@]}"} 2>&1 | sed 's/^/  /'
            _vendor_rc=${PIPESTATUS[0]}
        else
            _t4697_wrote .agentic-framework/
            do_vendor --target "$target_dir" --source "$FRAMEWORK_ROOT" ${_vendor_extra[@]+"${_vendor_extra[@]}"} 2>&1 | sed 's/^/  /'
            _vendor_rc=${PIPESTATUS[0]}
        fi
        if [ "$_vendor_rc" -eq 4 ] && [ "$dry_run" != true ]; then
            # T-4870: the vendor completed, but in-file patches the project declared
            # are gone and it set `on_missing: fail`. Not a partial sync.
            echo -e "  ${RED}FAIL${NC}  in-file patches lost (on_missing: fail) — see ACTION REQUIRED above"
            failed_steps=$((failed_steps + 1))
            _t4870_patches_lost=1
            if [ "$strict" = true ]; then
                _strict_abort_step="4b (vendor: in-file patches lost)"
                return 1
            fi
        elif [ "$_vendor_rc" -ne 0 ]; then
            echo -e "  ${YELLOW}WARN${NC}  do_vendor exited $_vendor_rc — vendor sync may be partial (F5)"
            failed_steps=$((failed_steps + 1))
            if [ "$strict" = true ]; then
                echo -e "  ${RED}STRICT ABORT${NC}  step 4b (vendor) failed — see T-2093 F4 + spec §F4"
                _strict_abort_step="4b (vendor)"
                return 1
            fi
        fi
        changes=$((changes + 1))
        if [ "$_vendor_rc" -eq 0 ]; then _t5609_vendor=ok; else _t5609_vendor=failed; fi
        # T-4672: the vendored pin may have moved; bring the installed designer with it.
        if [ "$_vendor_rc" -eq 0 ] && declare -F fw_init_install_designer >/dev/null; then
            _t4672_sync_designer "$target_dir" "$dry_run"
        fi
        # T-4132 + T-5647: a running Watchtower keeps serving the pre-upgrade web/
        # bytes (Flask debug=False, no reloader). T-4132 only printed a NOTE; a
        # field run (skills-manager, be.109) kept T-5637's closed /terminal page
        # open behind it. Now it is restarted, with the predicate `fw watchtower
        # current` uses. A systemd-managed one (T-4711) is left to systemd and named
        # again in the summary; a failed restart is a failed step, not an abort.
        if [ "$dry_run" != true ] && [ -f "$FRAMEWORK_ROOT/lib/watchtower-ensure.sh" ]; then
            local _t5647_rc=0
            # shellcheck source=/dev/null
            . "$FRAMEWORK_ROOT/lib/watchtower-ensure.sh"
            fw_watchtower_refresh_after_upgrade "$target_dir" "$vendored_dir" || _t5647_rc=$?
            case "$_t5647_rc" in
                3) _t5647_wt_old=1 ;;
                4) _t5647_wt_old=1; failed_steps=$((failed_steps + 1)) ;;
            esac
        fi
    else
        echo -e "  ${CYAN}SKIP${NC}  No .agentic-framework/ directory"
    fi

    # ── 4c. Shim migration + global install sync ──
    echo -e "${YELLOW}[4c/9] Shim migration + global install sync${NC}"

    # T-665: Migrate ~/.local/bin/fw from global symlink to project-detecting shim
    local local_bin="$HOME/.local/bin"
    # T-2793: prefer bin/fw-router (supersedes bin/fw-shim — same walk-up, plus
    # an announced global fallback so `fw init` still works in a bare directory).
    local shim_src="$FRAMEWORK_ROOT/bin/fw-router"
    [ -f "$shim_src" ] || shim_src="$FRAMEWORK_ROOT/bin/fw-shim"
    if [ -f "$shim_src" ] && [ -d "$local_bin" ]; then
        local current_fw="$local_bin/fw"
        if [ -L "$current_fw" ]; then
            # Current fw is a symlink (old style) — replace with shim
            local link_target
            link_target=$(readlink -f "$current_fw" 2>/dev/null || echo "")
            if [[ "$link_target" == *".agentic-framework/bin/fw"* ]] || [[ "$link_target" == *"/bin/fw" ]]; then
                if [ "$dry_run" = true ]; then
                    echo -e "  ${CYAN}WOULD MIGRATE${NC}  Replace symlink with project-detecting shim"
                else
                    # T-1278: defence-in-depth — if the resolved target sits
                    # next to a FRAMEWORK.md, refuse. It's a framework repo's
                    # bin/fw, not a PATH shim location.
                    # T-2759: MUST NOT be named target_dir. do_upgrade binds
                    # target_dir to the consumer at :566, and a second `local`
                    # in the same function scope REBINDS it rather than scoping
                    # a new one. Steps 5-10 then wrote .claude/settings.json,
                    # .mcp.json, resume.md, scripts/, the context subdirs, the
                    # .framework.yaml version pin and the enforcement baseline
                    # into dirname(readlink -f ~/.local/bin/fw) — while the run
                    # printed "=== Upgrade Complete ===" and exited 0.
                    local _shim_link_dir
                    _shim_link_dir=$(dirname "$link_target" 2>/dev/null || echo "")
                    # T-3831: FRAMEWORK.md alone does not mean "framework repo" —
                    # every vendored copy ships it since T-2805. The vendor's
                    # .upstream sentinel (T-2232) does: a vendored copy has it,
                    # the framework repo never does. A link into a vendored copy
                    # is a working (if old-style) entry point: leave it, go on.
                    if [ -n "$_shim_link_dir" ] && [ -f "$_shim_link_dir/../FRAMEWORK.md" ] \
                        && [ -f "$_shim_link_dir/../.upstream" ]; then
                        echo -e "  ${CYAN}SKIP${NC}  $current_fw links into a vendored copy ($_shim_link_dir/..) — left as is"
                        echo -e "         Not replacing it: writing the shim through it would overwrite that copy's bin/fw."
                    elif [ -n "$_shim_link_dir" ] && [ -f "$_shim_link_dir/../FRAMEWORK.md" ]; then
                        echo -e "  ${RED}REFUSED${NC}  $current_fw resolves into a framework repo ($_shim_link_dir/..)"
                        echo -e "         Refusing to overwrite a framework repo's bin/fw with the shim."
                        echo -e "         Inspect: ls -la $current_fw && readlink -f $current_fw"
                        return 1
                    else
                    # T-1278: remove symlink before copy. Plain `cp` follows the
                    # destination symlink and writes the shim *through* it into
                    # the framework repo's bin/fw, corrupting the real CLI into
                    # a shim → every fw call then infinite-exec-loops.
                    rm -f "$current_fw"
                    cp "$shim_src" "$current_fw"
                    chmod +x "$current_fw"
                    changes=$((changes + 1))
                    echo -e "  ${GREEN}MIGRATED${NC}  Replaced global symlink with project-detecting shim"
                    echo -e "  ${CYAN}INFO${NC}  Shim migration: fw now routes to the project you're standing in"
                    echo -e "  ${CYAN}INFO${NC}  Each project uses its own framework version (no global install dependency)"
                    fi
                fi
            fi
        elif [ -f "$current_fw" ] && ! grep -q 'find_fw' "$current_fw" 2>/dev/null; then
            # fw exists but isn't the shim — leave it alone (manual install)
            echo -e "  ${CYAN}SKIP${NC}  $current_fw exists but is not a symlink or shim"
        else
            echo -e "  ${GREEN}OK${NC}  fw shim already installed"
        fi
    fi

    # T-660 global-install sync REMOVED (T-2854, completing D-377).
    #
    # This block copied bin/fw, lib/*.sh and agents/context/*.sh into
    # $HOME/.agentic-framework on every upgrade, whenever that directory
    # existed. Since T-2800/T-2809 nothing creates it, so the only directories
    # it could still feed were pre-T-2800 residue — which is how one reached
    # 341MB on the origin host and stayed current enough to keep being used.
    #
    # Keeping a stale copy fed is worse than leaving it stale: a maintained
    # residue is indistinguishable from a supported install, and bin/fw-router
    # no longer consults it at all. Detection stays in `fw doctor`, which
    # reports the directory and the rm -rf to run.

    # ── 4d. Component fabric vocabulary (T-5609, T-5563 slice 3) ──
    echo -e "${YELLOW}[4d/9] Component fabric vocabulary (.fabric/components)${NC}"
    case "$_t5609_vendor" in
        ok)     _t5609_fabric_normalize "$target_dir" "$dry_run" ;;
        failed) echo -e "  ${CYAN}SKIP${NC}  the vendor step did not succeed — cards not normalized" ;;
        *)      echo -e "  ${CYAN}SKIP${NC}  no vendored framework (.agentic-framework/) to normalize with" ;;
    esac

    # T-3836: snapshot .mcp.json before step 5 — settings regeneration runs
    # lib/init.sh code that has rewritten it before. Step 6 compares against this.
    local _mcp_snapshot=""
    [ -f "$target_dir/.mcp.json" ] && _mcp_snapshot=$(cat "$target_dir/.mcp.json" 2>/dev/null || true)

    # ── 5. .claude/settings.json (hooks config) ──
    echo -e "${YELLOW}[5/10] Claude Code hooks (.claude/settings.json)${NC}"

    local settings_file="$target_dir/.claude/settings.json"
    local fw_settings="$FRAMEWORK_ROOT/.claude/settings.json"

    # T-2912: hook-gap detection extracted into a function so it can be run
    # BOTH before and after regeneration. The bug this closes: the block used
    # to compute "reason" once (before), regenerate, then print "UPDATED
    # (reason)" unconditionally — describing the trigger, not the result. If
    # the regenerator's own template doesn't know the missing hook (T-2710's
    # class), the after-state is identical to the before-state and the report
    # is a false positive. Compare hooks by TYPE enumeration (T-615: not count).
    # Source of truth: framework's own .claude/settings.json.
    _t2912_hook_gap() {
        local sfile="$1"
        local analysis
        analysis=$(FW_FILE="$fw_settings" CONSUMER_FILE="$sfile" FW_LIB="$FRAMEWORK_ROOT/lib" python3 -c "
import json, os, sys

# T-3113: extract_hooks was a third inline copy of the predicate that
# lib/hook-parity.sh (T-3112) had already consolidated for doctor's two call
# sites. Imported now, not copied. Same shape as lib/hook_portability.py below.
# NOTE the parse policy: this caller wants the LENIENT one (strict=False, an
# unparseable settings.json yields an empty set → missing = everything →
# needs_regen → the broken file gets regenerated). That is T-2912's shipped
# behaviour and it is the correct response here; doctor wants the strict policy
# instead. Both live in the module.
sys.path.insert(0, os.environ['FW_LIB'])
from hook_parity import extract_hooks

def check_stale_paths(path):
    stale = 0
    non_framework = 0
    try:
        with open(path) as f:
            data = json.load(f)
        for event, entries in data.get('hooks', {}).items():
            for entry in entries:
                for hook in entry.get('hooks', []):
                    cmd = hook.get('command', '')
                    if '/agents/context/' in cmd or 'PROJECT_ROOT=' in cmd:
                        stale += 1
                    # T-1627 (B-1 of T-1626): bare-relative '.agentic-framework/'
                    # paths break from any subdir of the consumer. Witness:
                    # /root/ring20-dashboard 2026-04-30 — every tool call fired
                    # 'PostToolUse:Edit hook error / .agentic-framework/bin/fw:
                    # not found' because settings.json predated T-1364's
                    # absolute-path baking AND the prior stale-detector below
                    # only saw '.agentic-framework' in the cmd and assumed
                    # framework-OK. Bare-relative is structurally broken — flag.
                    elif cmd and cmd.lstrip().startswith('.agentic-framework/'):
                        stale += 1
                    # T-679: Detect non-framework hooks (e.g., pre-existing project hooks)
                    # Framework hooks always contain 'fw hook' or '.agentic-framework'
                    elif cmd and 'fw hook' not in cmd and '.agentic-framework' not in cmd:
                        non_framework += 1
    except (json.JSONDecodeError, FileNotFoundError):
        pass
    # T-3906: project hooks are the consumer's own and the regenerator CARRIES
    # them — counting them as stale made every consumer with its own hooks
    # regenerate on each upgrade ('N hardcoded paths') and then end PARTIAL
    # naming nothing (832 on 1.8.3). Reported separately, never a gap.
    return stale, non_framework

fw_hooks = extract_hooks(os.environ['FW_FILE'])
consumer_hooks = extract_hooks(os.environ['CONSUMER_FILE'])
stale, project_hooks = check_stale_paths(os.environ['CONSUMER_FILE'])

missing = fw_hooks - consumer_hooks
missing_names = '; '.join(f'{e}:{n}' for e, n in sorted(missing)) if missing else ''
print(f'{len(fw_hooks)}|{len(consumer_hooks)}|{len(missing)}|{stale}|{missing_names}|{project_hooks}')
" 2>/dev/null || echo "0|0|0|0|parse-error|0")
        # Field order out: 1 fw 2 consumer 3 missing 4 stale 5 names 6 nonportable 7 project hooks
        local project_hooks="${analysis##*|}"
        analysis="${analysis%|*}"

        # T-2709 (T-2704 §5.1 — "this is the trap"): the two predicates above are
        # blind to a hook command carrying the GENERATING host's absolute checkout
        # path. Such a command contains 'fw hook' (so not non_framework), is not
        # bare-relative (so not stale), and its hook NAME matches (so missing = 0)
        # — reason never fires, no regeneration, and the consumer stays broken
        # across every `fw upgrade`. Same shared predicate as bin/fw doctor Check 6;
        # one module, two call sites (L-399: a contract shipped on one side only is
        # how this class recurs).
        local nonportable
        nonportable=$(python3 "$FRAMEWORK_ROOT/lib/hook_portability.py" "$sfile" 2>/dev/null | cut -d'|' -f2)
        [ -z "$nonportable" ] && nonportable=0
        echo "${analysis}|${nonportable}|${project_hooks:-0}"
    }

    if [ -f "$settings_file" ]; then
        local hook_analysis
        hook_analysis=$(_t2912_hook_gap "$settings_file")
        local fw_total consumer_total missing_count stale_hooks missing_names hook_nonportable
        fw_total=$(echo "$hook_analysis" | cut -d'|' -f1)
        consumer_total=$(echo "$hook_analysis" | cut -d'|' -f2)
        missing_count=$(echo "$hook_analysis" | cut -d'|' -f3)
        stale_hooks=$(echo "$hook_analysis" | cut -d'|' -f4)
        missing_names=$(echo "$hook_analysis" | cut -d'|' -f5)
        hook_nonportable=$(echo "$hook_analysis" | cut -d'|' -f6)

        local needs_regen=false
        [ "$missing_count" -gt 0 ] && needs_regen=true
        [ "${stale_hooks:-0}" -gt 0 ] && needs_regen=true
        [ "${hook_nonportable:-0}" -gt 0 ] && needs_regen=true

        if [ "$needs_regen" = true ]; then
            local reason=""
            if [ "$missing_count" -gt 0 ]; then
                reason="missing $missing_count hook(s): $missing_names"
            fi
            if [ "${stale_hooks:-0}" -gt 0 ]; then
                [ -n "$reason" ] && reason="$reason + "
                reason="${reason}${stale_hooks} hardcoded paths"
            fi
            if [ "${hook_nonportable:-0}" -gt 0 ]; then
                [ -n "$reason" ] && reason="$reason + "
                reason="${reason}${hook_nonportable} non-portable path(s) (host checkout baked in; expected \${CLAUDE_PROJECT_DIR})"
            fi
            if [ "$dry_run" = true ]; then
                # T-5740: the real run verifies its own effect (T-2912 below); the dry-run
                # used to promise WOULD UPDATE on the detector's reason alone, and be.116
                # consumers then got "Regeneration made no change … template does not know
                # these hooks" and a PARTIAL. Regenerate into a scratch copy — never the
                # target — and run the same detector on the result.
                local _t5740_dir _t5740_after _t5740_missing _t5740_names _t5740_stale _t5740_np
                _t5740_dir=$(mktemp -d)
                mkdir -p "$_t5740_dir/.claude"
                cp "$settings_file" "$_t5740_dir/.claude/settings.json"
                # The generator picks the fw prefix from these markers (framework repo vs consumer).
                if [ -x "$target_dir/bin/fw" ] && [ -f "$target_dir/FRAMEWORK.md" ]; then
                    mkdir -p "$_t5740_dir/bin"
                    : > "$_t5740_dir/bin/fw"; chmod +x "$_t5740_dir/bin/fw"
                    : > "$_t5740_dir/FRAMEWORK.md"
                fi
                ( force=true; generate_claude_code_config "$_t5740_dir" ) >/dev/null 2>&1 || true
                _t5740_after=$(_t2912_hook_gap "$_t5740_dir/.claude/settings.json")
                rm -rf "$_t5740_dir"
                _t5740_missing=$(echo "$_t5740_after" | cut -d'|' -f3)
                _t5740_names=$(echo "$_t5740_after" | cut -d'|' -f5)
                _t5740_stale=$(echo "$_t5740_after" | cut -d'|' -f4)
                _t5740_np=$(echo "$_t5740_after" | cut -d'|' -f6)
                if [ "${_t5740_missing:-0}" -gt 0 ] || [ "${_t5740_stale:-0}" -gt 0 ] || [ "${_t5740_np:-0}" -gt 0 ]; then
                    local _t5740_left=""
                    [ "${_t5740_missing:-0}" -gt 0 ] && _t5740_left="missing ${_t5740_missing} hook(s): ${_t5740_names}"
                    if [ "${_t5740_stale:-0}" -gt 0 ]; then
                        [ -n "$_t5740_left" ] && _t5740_left="$_t5740_left + "
                        _t5740_left="${_t5740_left}${_t5740_stale} hardcoded paths"
                    fi
                    if [ "${_t5740_np:-0}" -gt 0 ]; then
                        [ -n "$_t5740_left" ] && _t5740_left="$_t5740_left + "
                        _t5740_left="${_t5740_left}${_t5740_np} non-portable path(s)"
                    fi
                    echo -e "  ${RED}WOULD FAIL${NC}  $reason — regeneration would not close it; still ${_t5740_left}. lib/init.sh generate_claude_code_config's template does not know these hooks — fix the template, not the consumer."
                    failed_steps=$((failed_steps + 1))
                else
                    echo -e "  ${CYAN}WOULD UPDATE${NC}  $reason"
                    changes=$((changes + 1))
                fi
            else
                # T-2912: verify the regeneration's OWN effect — never trust the
                # pre-write "reason" string as a report of outcome. Snapshot the
                # file, regenerate, then diff and re-run the SAME detector on the
                # result. Only a run that both (a) mutated the file and (b) no
                # longer trips the detector reports UPDATED; anything else is
                # FAILED or PARTIAL, and no .bak survives a run that changed
                # nothing (a backup is evidence of a mutation that didn't happen).
                local _t2912_pre
                _t2912_pre=$(mktemp)
                cp "$settings_file" "$_t2912_pre"
                # T-4697: generate_claude_code_config (lib/init.sh) writes all of these (T-3836: .mcp.json too)
                _t4697_wrote .claude/settings.json .claude/settings.json.bak .mcp.json \
                    .claude/settings.json.pre-fw .claude/commands/resume.md

                # T-2093 F6 (T-2078 V1-B): subshell-scope the force=true override.
                # The old save_force / restore-on-exit pattern leaked force=true into
                # the rest of do_upgrade if generate_claude_code_config exited via
                # set -e mid-function — a stuck-on force=true crosses governance
                # (the flag is a sovereignty bypass). Subshell makes the override
                # impossible to leak; the parent's `force` stays untouched.
                # T-3833: output is captured, not discarded — the merge's
                # KEPT/CARRIED/REMOVED lines are how an operator learns what
                # happened to hooks the template does not own.
                local _regen_out
                _regen_out=$( ( force=true; generate_claude_code_config "$target_dir" ) )
                printf '%s\n' "$_regen_out" | grep -E '^ +(CARRIED|KEPT|REMOVED) ' || true

                local hook_analysis_after missing_count_after missing_names_after stale_after nonportable_after
                hook_analysis_after=$(_t2912_hook_gap "$settings_file")
                missing_count_after=$(echo "$hook_analysis_after" | cut -d'|' -f3)
                missing_names_after=$(echo "$hook_analysis_after" | cut -d'|' -f5)
                stale_after=$(echo "$hook_analysis_after" | cut -d'|' -f4)
                nonportable_after=$(echo "$hook_analysis_after" | cut -d'|' -f6)
                local gap_remains=false
                [ "${missing_count_after:-0}" -gt 0 ] && gap_remains=true
                [ "${stale_after:-0}" -gt 0 ] && gap_remains=true
                [ "${nonportable_after:-0}" -gt 0 ] && gap_remains=true

                if cmp -s "$_t2912_pre" "$settings_file"; then
                    # No mutation actually occurred — the generator's own
                    # template does not carry what the detector is asking for
                    # (T-2710's class: template lags the framework's real
                    # hook set). Do not write a .bak for a no-op, and do not
                    # call it OK — the detector still trips.
                    rm -f "$_t2912_pre"
                    if [ "$gap_remains" = true ]; then
                        echo -e "  ${RED}FAILED${NC}  Regeneration made no change; still $reason. lib/init.sh generate_claude_code_config's template does not know these hooks — fix the template, not the consumer."
                        failed_steps=$((failed_steps + 1))
                        if [ "$strict" = true ]; then
                            echo -e "  ${RED}STRICT ABORT${NC}  step 5 (hooks) failed to converge"
                            _strict_abort_step="5 (hooks)"
                            return 1
                        fi
                    else
                        echo -e "  ${GREEN}OK${NC}  Hooks already current (no-op)"
                    fi
                else
                    cp "$_t2912_pre" "${settings_file}.bak"
                    rm -f "$_t2912_pre"
                    changes=$((changes + 1))
                    if [ "$gap_remains" = true ]; then
                        # T-3906: name EVERY remaining component — the old line named only
                        # "missing", so a stale/non-portable remainder read "missing 0 hook(s): .".
                        echo -e "  ${YELLOW}PARTIAL${NC}  Hooks regenerated but gap remains: missing ${missing_count_after:-0}${missing_names_after:+ ($missing_names_after)}, stale paths ${stale_after:-0}, non-portable paths ${nonportable_after:-0}. Backup: settings.json.bak"
                        failed_steps=$((failed_steps + 1))
                        if [ "$strict" = true ]; then
                            echo -e "  ${RED}STRICT ABORT${NC}  step 5 (hooks) partial convergence"
                            _strict_abort_step="5 (hooks)"
                            return 1
                        fi
                    else
                        echo -e "  ${GREEN}UPDATED${NC}  Hooks regenerated ($reason). Backup: settings.json.bak"
                    fi
                fi
            fi
        else
            echo -e "  ${GREEN}OK${NC}  $consumer_total/$fw_total hooks present (all types matched)"
        fi
        # T-2861: a hook-converged consumer never takes the regenerate branch above,
        # so the template's worktree.bgIsolation=none default would never reach it.
        # Add the key only when ABSENT — an explicit operator value is left alone.
        if [ -f "$settings_file" ] && ! python3 -c "import json,sys; sys.exit(0 if 'bgIsolation' in (json.load(open(sys.argv[1])).get('worktree') or {}) else 1)" "$settings_file" 2>/dev/null; then
            if [ "$dry_run" = true ]; then
                echo -e "  ${CYAN}WOULD SET${NC}  worktree.bgIsolation=none (governance state is tracked; a background worktree forks it)"
                changes=$((changes + 1))
            elif python3 -c "
import json, os, sys, tempfile
p = sys.argv[1]
doc = json.load(open(p))
wt = doc.get('worktree')
if not isinstance(wt, dict):
    wt = {}
wt['bgIsolation'] = 'none'
doc = {'worktree': wt, **{k: v for k, v in doc.items() if k != 'worktree'}}
fd, tmp = tempfile.mkstemp(dir=os.path.dirname(p))
with os.fdopen(fd, 'w') as f:
    json.dump(doc, f, indent=2)
    f.write('\n')
os.replace(tmp, p)
" "$settings_file" 2>/dev/null; then
                _t4697_wrote .claude/settings.json
                echo -e "  ${GREEN}SET${NC}  worktree.bgIsolation=none (governance state is tracked; a background worktree forks it)"
                changes=$((changes + 1))
            else
                echo -e "  ${YELLOW}WARN${NC}  could not set worktree.bgIsolation=none in $settings_file (unparseable JSON?)"
            fi
        fi
        # T-3906: the consumer's own hooks are information, not a gap.
        local project_hook_count
        project_hook_count=$(echo "$hook_analysis" | cut -d'|' -f7)
        if [ "${project_hook_count:-0}" -gt 0 ]; then
            echo -e "    ${CYAN}↳${NC}  ${project_hook_count} project hook(s) of your own kept as-is (not framework hooks; never a gap)"
        fi

        # T-1479: Duplicate framework hook detection.
        # If $HOME/.claude/settings.json registers framework hooks for the same
        # (event, hook_name) tuples as the project-level config, every Claude
        # Code event fires both. Symptom: dual handover commits (OBS-023, fixed
        # in-script by T-1478's time-window dedup). Surface the overlap so the
        # consumer can choose which to keep — we don't auto-remove user state.
        local user_settings="$HOME/.claude/settings.json"
        if [ -f "$user_settings" ]; then
            local dup_analysis
            dup_analysis=$(USER_FILE="$user_settings" PROJ_FILE="$settings_file" python3 -c "
import json, os

def fw_hooks(path):
    out = set()
    try:
        with open(path) as f:
            data = json.load(f)
    except (json.JSONDecodeError, FileNotFoundError, OSError):
        return out
    for event, entries in data.get('hooks', {}).items():
        for entry in entries:
            for hook in entry.get('hooks', []):
                cmd = hook.get('command', '')
                if 'fw hook' in cmd:
                    name = cmd.split('fw hook ')[-1].strip().split()[0]
                elif '.agentic-framework' in cmd:
                    name = cmd.strip().split('/')[-1]
                else:
                    continue
                out.add((event, name))
    return out

user = fw_hooks(os.environ['USER_FILE'])
proj = fw_hooks(os.environ['PROJ_FILE'])
overlap = sorted(user & proj)
print('|'.join(f'{e}:{n}' for e, n in overlap))
" 2>/dev/null || echo "")
            if [ -n "$dup_analysis" ]; then
                local dup_count
                dup_count=$(echo "$dup_analysis" | tr '|' '\n' | wc -l)
                echo -e "  ${YELLOW}WARN${NC}  Duplicate framework hooks in $user_settings: $dup_count overlap"
                echo -e "    ${YELLOW}↳${NC}  Pairs: $(echo "$dup_analysis" | tr '|' ' ')"
                echo -e "    ${YELLOW}↳${NC}  Both fire on every Claude Code event (cause of OBS-023). Recommend removing duplicates from $user_settings."
                echo -e "    ${YELLOW}↳${NC}  To auto-remove (with backup): fw upgrade --dedupe-user-hooks"
            fi

            # T-1481: Opt-in remediation. Removes the duplicate framework hooks
            # from the user-level settings. Always backs up first; honors --dry-run.
            if [ "$dedupe_user_hooks" = true ]; then
                _do_dedupe_user_hooks "$user_settings" "$settings_file" "$dry_run"
            fi
        fi
    else
        local fw_hook_count=0
        if [ -f "$fw_settings" ]; then
            fw_hook_count=$(python3 -c "
import json
with open('$fw_settings') as f:
    data = json.load(f)
print(sum(len(v) for v in data.get('hooks', {}).values()))
" 2>/dev/null || echo "0")
        fi
        changes=$((changes + 1))
        if [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD CREATE${NC}  .claude/settings.json ($fw_hook_count hooks)"
            _t4692_would+=(".claude/settings.json")
        else
            # T-2093 F6 (T-2078 V1-B): subshell-scope force=true (see sibling
            # site ~line 916). Same mutation-leak risk; same fix.
            _t4697_wrote .claude/settings.json .claude/settings.json.pre-fw .mcp.json .claude/commands/resume.md
            ( force=true; generate_claude_code_config "$target_dir" )
            echo -e "  ${GREEN}CREATED${NC}  .claude/settings.json ($fw_hook_count hooks)"
        fi
    fi

    # T-5405: publishing to Anthropic is blocked by default (operator ruling 2026-11-24).
    # Keep the seven permissions.deny entries in step with PUBLISH_TO_ANTHROPIC; every other
    # entry is left alone. Runs for every branch above (converged, regenerated, created).
    if [ -f "$settings_file" ] && [ -f "$FRAMEWORK_ROOT/lib/publish_ban.py" ]; then
        local _pb_mode _pb_out _pb_act _pb_what
        _pb_mode=$(PROJECT_ROOT="$target_dir" python3 "$FRAMEWORK_ROOT/lib/publish_ban.py" mode 2>/dev/null || echo deny)
        if [ "$dry_run" = true ]; then
            _pb_out=$(python3 -c "
import sys; sys.path.insert(0, sys.argv[1]); import publish_ban as p
h = p.present(__import__('pathlib').Path(sys.argv[2])); m = sys.argv[3]
print('would-add' if m != 'allow' and len(h) < len(p.TOOLS) else 'would-remove' if m == 'allow' and h else 'none')
" "$FRAMEWORK_ROOT/lib" "$settings_file" "$_pb_mode" 2>/dev/null || echo none)
            if [ "$_pb_out" != none ]; then
                echo -e "  ${CYAN}WOULD UPDATE${NC}  publish-to-Anthropic deny rules (${_pb_out#would-}, PUBLISH_TO_ANTHROPIC=$_pb_mode)"
                changes=$((changes + 1))
            fi
        else
            _pb_out=$(python3 "$FRAMEWORK_ROOT/lib/publish_ban.py" ensure "$settings_file" "$_pb_mode" 2>/dev/null || echo "skipped	")
            _pb_act="${_pb_out%%	*}"; _pb_what="${_pb_out#*	}"
            case "$_pb_act" in
                added|removed)
                    _t4697_wrote .claude/settings.json
                    echo -e "  ${GREEN}${_pb_act^^}${NC}  publish-to-Anthropic deny rules: $_pb_what (PUBLISH_TO_ANTHROPIC=$_pb_mode)"
                    changes=$((changes + 1)) ;;
                skipped) echo -e "  ${YELLOW}WARN${NC}  could not update publish-to-Anthropic deny rules in $settings_file (unparseable JSON?)" ;;
            esac
        fi
    fi

    # ── 6. .mcp.json (MCP server configuration) ──
    echo -e "${YELLOW}[6/10] MCP server configuration (.mcp.json)${NC}"

    local mcp_file="$target_dir/.mcp.json"
    # Framework-recommended MCP servers
    local recommended_servers='{"context7":1,"playwright":1,"termlink":1,"fw":1}'

    if [ -f "$mcp_file" ] && [ -n "$_mcp_snapshot" ]; then
        # T-3836: compare against the pre-step-5 snapshot. Any server, or any env
        # key of a server, that existed before this upgrade and is gone now was
        # dropped by the upgrade itself — restore it and name it. "OK" below is
        # only printed when nothing had to be restored.
        local _mcp_restored
        _t4697_wrote "$mcp_file"
        _mcp_restored=$(MCP_FILE="$mcp_file" MCP_SNAPSHOT="$_mcp_snapshot" \
            MCP_DRY="$([ "$dry_run" = true ] && echo 1)" python3 -c "
import json, os
def servers_of(raw):
    if not isinstance(raw, dict):
        return {}
    s = raw.get('mcpServers') if isinstance(raw.get('mcpServers'), dict) else raw
    return s if isinstance(s, dict) else {}
try:
    before = servers_of(json.loads(os.environ['MCP_SNAPSHOT']))
except ValueError:
    before = {}
p = os.environ['MCP_FILE']
with open(p) as f:
    raw = json.load(f)
now = servers_of(raw)
restored = []
for name, entry in before.items():
    if name not in now:
        now[name] = entry
        restored.append(f'server {name}')
        continue
    if not isinstance(entry, dict) or not isinstance(now[name], dict):
        continue
    for field, val in entry.items():
        if field == 'env' and isinstance(val, dict):
            env_now = now[name].get('env') if isinstance(now[name].get('env'), dict) else {}
            for k, v in val.items():
                if k not in env_now:
                    env_now[k] = v
                    restored.append(f'{name}.env.{k}')
            now[name]['env'] = env_now
        elif field not in now[name]:
            now[name][field] = val
            restored.append(f'{name}.{field}')
if restored and not os.environ.get('MCP_DRY'):
    with open(p, 'w') as f:
        json.dump({'mcpServers': now}, f, indent=2)
        f.write('\n')
print(', '.join(restored))
" 2>/dev/null || echo "parse-error")
        if [ "$_mcp_restored" = "parse-error" ]; then
            echo -e "  ${YELLOW}WARN${NC}  .mcp.json could not be compared with its pre-upgrade copy (parse error)"
        elif [ -n "$_mcp_restored" ]; then
            changes=$((changes + 1))
            echo -e "  ${YELLOW}RESTORED${NC}  dropped during this upgrade: $_mcp_restored"
        fi
    fi

    if [ -f "$mcp_file" ]; then
        # Check for missing recommended servers. T-1354: servers live under
        # top-level `mcpServers` key (Claude Code schema). If an older file
        # has servers at the root, treat that as the full server map (the
        # merge path below will migrate it into mcpServers).
        local mcp_analysis
        mcp_analysis=$(RECOMMENDED="$recommended_servers" MCP_FILE="$mcp_file" python3 -c "
import json, os, sys
recommended = json.loads(os.environ['RECOMMENDED'])
try:
    with open(os.environ['MCP_FILE']) as f:
        raw = json.load(f)
except (json.JSONDecodeError, FileNotFoundError):
    raw = {}
servers = raw.get('mcpServers') if isinstance(raw.get('mcpServers'), dict) else raw
if not isinstance(servers, dict):
    servers = {}
missing = [k for k in recommended if k not in servers]
print(f'{len(servers)}|{len(missing)}|{\",\".join(missing)}')
" 2>/dev/null || echo "0|0|parse-error")
        local existing_count missing_mcp_count missing_mcp_names
        existing_count=$(echo "$mcp_analysis" | cut -d'|' -f1)
        missing_mcp_count=$(echo "$mcp_analysis" | cut -d'|' -f2)
        missing_mcp_names=$(echo "$mcp_analysis" | cut -d'|' -f3)

        if [ "$missing_mcp_count" -gt 0 ] && [ "$missing_mcp_names" != "parse-error" ]; then
            changes=$((changes + 1))
            if [ "$dry_run" = true ]; then
                echo -e "  ${CYAN}WOULD ADD${NC}  Missing MCP servers: $missing_mcp_names"
            else
                # Merge missing servers into existing config (preserves custom servers).
                # T-1354: writes under `mcpServers` wrapper; migrates old flat schema.
                RECOMMENDED="$recommended_servers" MCP_FILE="$mcp_file" python3 -c "
import json, os
recommended_keys = json.loads(os.environ['RECOMMENDED'])
mcp_file = os.environ['MCP_FILE']
with open(mcp_file) as f:
    raw = json.load(f)
servers = raw.get('mcpServers') if isinstance(raw.get('mcpServers'), dict) else dict(raw)
defaults = {
    'context7': {'command': 'npx', 'args': ['-y', '@upstash/context7-mcp']},
    'playwright': {'command': 'npx', 'args': ['@playwright/mcp@latest', '--no-sandbox']},
    'termlink': {'command': 'termlink', 'args': ['mcp', 'serve']},
    'fw': {'command': 'python3', 'args': ['.agentic-framework/agents/mcp/framework_mcp_server.py']},
}
for key in recommended_keys:
    if key not in servers and key in defaults:
        servers[key] = defaults[key]
with open(mcp_file, 'w') as f:
    json.dump({'mcpServers': servers}, f, indent=2)
    f.write('\n')
" 2>/dev/null
                echo -e "  ${GREEN}UPDATED${NC}  Added missing MCP servers: $missing_mcp_names (preserved $existing_count existing)"
            fi
        elif [ -z "${_mcp_restored:-}" ] || [ "${_mcp_restored:-}" = "parse-error" ]; then
            echo -e "  ${GREEN}OK${NC}  $existing_count MCP server(s) configured (all recommended present)"
        else
            echo -e "  ${GREEN}OK${NC}  $existing_count MCP server(s) configured after restore (all recommended present)"
        fi
    else
        changes=$((changes + 1))
        if [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD CREATE${NC}  .mcp.json (context7, playwright, termlink, fw)"
            _t4692_would+=(".mcp.json")
        else
            _t4697_wrote "$mcp_file"
            cat > "$mcp_file" << 'MCPJSON'
{
  "mcpServers": {
    "context7": {
      "command": "npx",
      "args": ["-y", "@upstash/context7-mcp"]
    },
    "playwright": {
      "command": "npx",
      "args": ["@playwright/mcp@latest", "--no-sandbox"]
    },
    "termlink": {
      "command": "termlink",
      "args": ["mcp", "serve"]
    },
    "fw": {
      "command": "python3",
      "args": [".agentic-framework/agents/mcp/framework_mcp_server.py"]
    }
  }
}
MCPJSON
            echo -e "  ${GREEN}CREATED${NC}  .mcp.json (MCP servers: context7, playwright, termlink, fw)"
        fi
    fi

    # T-3715: a server in .mcp.json that is not approved stops a restarted
    # Claude Code on the "New MCP server found" prompt; an autonomous agent
    # hangs there silently. Approve the framework's own servers in
    # .claude/settings.local.json, and name any the operator has disabled.
    local _mcp_appr _mcp_part
    _mcp_appr=$(python3 "$FRAMEWORK_ROOT/lib/mcp_approve.py" "$target_dir" \
        $([ "$dry_run" = true ] && echo --dry-run) 2>&1) || _mcp_appr="ERROR ${_mcp_appr:-helper failed}"
    while IFS= read -r _mcp_part; do
        case "$_mcp_part" in
            APPROVED\ *)
                changes=$((changes + 1))
                if [ "$dry_run" = true ]; then
                    echo -e "  ${CYAN}WOULD APPROVE${NC}  MCP servers in .claude/settings.local.json: ${_mcp_part#APPROVED }"
                else
                    _t4697_wrote .claude/settings.local.json
                    echo -e "  ${GREEN}APPROVED${NC}  MCP servers in .claude/settings.local.json (enabledMcpjsonServers): ${_mcp_part#APPROVED }"
                fi ;;
            DISABLED\ *)
                echo -e "  ${YELLOW}WARN${NC}  MCP servers disabled in .claude/settings.local.json: ${_mcp_part#DISABLED } — left off; their framework MCP tools will be absent" ;;
            ERROR\ *)
                echo -e "  ${YELLOW}WARN${NC}  could not pre-approve MCP servers (${_mcp_part#ERROR }) — a restarted Claude Code will ask \"New MCP server found\" and an unattended agent stalls there" ;;
        esac
    done <<< "${_mcp_appr//; /$'\n'}"

    # T-3698: pin the live hub dir into the termlink server when it carries
    # none (add-only; an existing value is never changed).
    if source "$(dirname "${BASH_SOURCE[0]}")/termlink-runtime.sh" 2>/dev/null; then
        local _tl_pin
        _tl_pin=$(fw_mcp_pin_termlink_runtime "$mcp_file" "$(fw_termlink_mcp_runtime_dir)" \
            "$([ "$dry_run" = true ] && echo 1)" 2>/dev/null) || true
        case "$_tl_pin" in
            would-pin\ *) changes=$((changes + 1))
                echo -e "  ${CYAN}WOULD PIN${NC}  termlink TERMLINK_RUNTIME_DIR=${_tl_pin#would-pin } (T-3698)" ;;
            pinned\ *) changes=$((changes + 1)); _t4697_wrote "$mcp_file"
                echo -e "  ${GREEN}UPDATED${NC}  termlink TERMLINK_RUNTIME_DIR=${_tl_pin#pinned } (T-3698)" ;;
        esac
    fi

    # ── 7. .claude/commands/resume.md ──
    # T-1383 (closes G-056): compare consumer file against shared template and
    # refresh on drift. Prior behavior preserved existing file regardless of
    # template changes, so upstream fixes never propagated.
    echo -e "${YELLOW}[7/10] Claude Code commands${NC}"

    # Template decisions go through lib/upgrade_template_sync.py (set up before step 2).
    local resume_tmpl="$FRAMEWORK_ROOT/lib/templates/resume-md.md"
    local _t1867_changes=0
    if [ ! -f "$resume_tmpl" ]; then
        echo -e "  ${YELLOW}WARN${NC}  template missing at lib/templates/resume-md.md — skipping"
    else
        _uts_line=$(python3 "$_uts" "$target_dir" "$resume_tmpl" ".claude/commands/resume.md" $_uts_dry 2>&1) || _uts_line="ERROR helper failed: ${_uts_line:-no output}"
        if [ "${_uts_line%% *}" = OK ]; then
            echo -e "  ${GREEN}OK${NC}  resume.md matches template"
        else
            _uts_report "$_uts_line"
        fi
    fi

    # ── 7b. Doorbell+mail toolkit propagation (T-1867) ──
    # Skills + supporting scripts from upstream lib/templates/{skills,scripts}/ to the
    # project's .claude/commands/ and scripts/. Only enumerated files are touched; every
    # decision goes through the same helper as step 7 (T-3955).
    local _t4042_nsk _t4042_nsc
    _t4042_nsk=$(ls "$FRAMEWORK_ROOT/lib/templates/skills"/*.md 2>/dev/null | wc -l)
    _t4042_nsc=$(ls "$FRAMEWORK_ROOT/lib/templates/scripts"/*.sh 2>/dev/null | wc -l)
    echo -e "${YELLOW}[7b/10] Messaging toolkit — cross-host agent messaging over TermLink: $((_t4042_nsk)) slash commands, $((_t4042_nsc)) scripts (opt-in, T-4042)${NC}"
    local _t4042_yaml="$target_dir/.framework.yaml" _t4042_cur="" _t4042_src _t4042_rel
    local -a _t4042_present=()
    for _t4042_src in "$FRAMEWORK_ROOT/lib/templates/skills"/*.md; do
        [ -f "$_t4042_src" ] || continue
        _t4042_rel=".claude/commands/$(basename "$_t4042_src")"
        [ -e "$target_dir/$_t4042_rel" ] && _t4042_present+=("$_t4042_rel")
    done
    for _t4042_src in "$FRAMEWORK_ROOT/lib/templates/scripts"/*.sh; do
        [ -f "$_t4042_src" ] || continue
        _t4042_rel="scripts/$(basename "$_t4042_src")"
        [ -e "$target_dir/$_t4042_rel" ] && _t4042_present+=("$_t4042_rel")
    done
    [ -f "$_t4042_yaml" ] && _t4042_cur=$(grep "^MESSAGING_TOOLKIT:" "$_t4042_yaml" 2>/dev/null | head -1 | sed 's/^MESSAGING_TOOLKIT:[[:space:]]*//; s/["'"'"'[:space:]]//g' || true)
    local _t4042_new="" _t4042_why=""
    if [ -n "$messaging_flag" ]; then
        _t4042_new="$messaging_flag"; _t4042_why="set by flag"
    elif [ "$_t4042_cur" = "0" ] || [ "$_t4042_cur" = "1" ]; then
        _t4042_new="$_t4042_cur"
    elif [ "${#_t4042_present[@]}" -gt 0 ]; then
        _t4042_new=1; _t4042_why="toolkit files already present (${#_t4042_present[@]})"
    else
        _t4042_new=0; _t4042_why="no toolkit files present"
    fi
    if [ "$_t4042_new" != "$_t4042_cur" ] && [ -f "$_t4042_yaml" ]; then
        if [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD SET${NC}  MESSAGING_TOOLKIT: $_t4042_new ($_t4042_why)"
        else
            _t4697_wrote "$_t4042_yaml"
            if grep -q "^MESSAGING_TOOLKIT:" "$_t4042_yaml" 2>/dev/null; then
                _sed_i "s/^MESSAGING_TOOLKIT:.*/MESSAGING_TOOLKIT: $_t4042_new/" "$_t4042_yaml"
            else
                echo "MESSAGING_TOOLKIT: $_t4042_new" >> "$_t4042_yaml"
            fi
            echo -e "  ${GREEN}SET${NC}  MESSAGING_TOOLKIT: $_t4042_new ($_t4042_why)"
        fi
    fi
    if [ "$_t4042_new" = "1" ]; then
        _t1867_changes=0
        local _t1867_src
        for _t1867_src in "$FRAMEWORK_ROOT/lib/templates/skills"/*.md; do
            [ -f "$_t1867_src" ] || continue
            _uts_line=$(python3 "$_uts" "$target_dir" "$_t1867_src" ".claude/commands/$(basename "$_t1867_src")" $_uts_dry 2>&1) || _uts_line="ERROR helper failed: ${_uts_line:-no output}"
            _uts_report "$_uts_line"
        done
        for _t1867_src in "$FRAMEWORK_ROOT/lib/templates/scripts"/*.sh; do
            [ -f "$_t1867_src" ] || continue
            _uts_line=$(python3 "$_uts" "$target_dir" "$_t1867_src" "scripts/$(basename "$_t1867_src")" $_uts_dry --exec 2>&1) || _uts_line="ERROR helper failed: ${_uts_line:-no output}"
            _uts_report "$_uts_line"
        done
        if [ "$_t1867_changes" -eq 0 ]; then
            echo -e "  ${GREEN}OK${NC}  messaging toolkit in sync (0 changes)"
        fi
        echo "  Disable: fw upgrade --without-messaging  (or: fw config set MESSAGING_TOOLKIT 0)"
    else
        echo -e "  ${GREEN}SKIP${NC}  messaging toolkit not installed (MESSAGING_TOOLKIT=0)"
        if [ "${#_t4042_present[@]}" -gt 0 ]; then
            echo "  Existing toolkit files are left untouched; remove them yourself if unwanted:"
            printf '    %s\n' "${_t4042_present[@]}"
        fi
        echo "  Enable: fw upgrade --with-messaging  (or: fw config set MESSAGING_TOOLKIT 1)"
    fi

    # ── 8. Context subdirectories (create missing) ──
    echo -e "${YELLOW}[8/10] Context subdirectories${NC}"

    local ctx_created=0
    for ctx_subdir in audits bus episodic handovers inbox project qa scans working; do
        local ctx_path="$target_dir/.context/$ctx_subdir"
        if [ ! -d "$ctx_path" ]; then
            ctx_created=$((ctx_created + 1))
            if [ "$dry_run" != true ]; then
                mkdir -p "$ctx_path"
            fi
        fi
    done

    if [ "$ctx_created" -gt 0 ]; then
        changes=$((changes + 1))
        if [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD CREATE${NC}  $ctx_created missing subdirectory(ies)"
        else
            echo -e "  ${GREEN}CREATED${NC}  $ctx_created missing subdirectory(ies)"
        fi
    else
        echo -e "  ${GREEN}OK${NC}  All context subdirectories present"
    fi

    # T-3861: fw init's .context/working/.gitignore never named the vector index,
    # and nothing rewrote that file afterwards — append the missing rules.
    # shellcheck source=lib/vec-index-gitignore.sh
    source "$FRAMEWORK_ROOT/lib/vec-index-gitignore.sh"
    local _vec_added
    if [ "$dry_run" = true ]; then
        _vec_added=$(fw_vec_index_ensure_ignored "$target_dir" --dry-run)
    else
        _vec_added=$(fw_vec_index_ensure_ignored "$target_dir")
    fi
    if [ "${_vec_added:-0}" -gt 0 ]; then
        changes=$((changes + 1))
        if [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD ADD${NC}  $_vec_added vector-index ignore rule(s) to .context/working/.gitignore"
            [ -e "$target_dir/.context/working/.gitignore" ] || _t4692_would+=(".context/working/.gitignore")
        else
            _t4697_wrote .context/working/.gitignore
            echo -e "  ${GREEN}ADDED${NC}  $_vec_added vector-index ignore rule(s) to .context/working/.gitignore"
        fi
    else
        echo -e "  ${GREEN}OK${NC}  Vector index gitignored"
    fi

    # T-4231: the same file never named the runtime counters, locks, pid/url,
    # cursors and logs that hooks write there — append the missing rules.
    # shellcheck source=lib/working-gitignore.sh
    source "$FRAMEWORK_ROOT/lib/working-gitignore.sh"
    local _wk_added _wk_tracked
    if [ "$dry_run" = true ]; then
        _wk_added=$(fw_working_ensure_ignored "$target_dir" --dry-run)
    else
        _wk_added=$(fw_working_ensure_ignored "$target_dir")
    fi
    if [ "${_wk_added:-0}" -gt 0 ]; then
        changes=$((changes + 1))
        if [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD ADD${NC}  $_wk_added runtime-state ignore rule(s) to .context/working/.gitignore"
            [ -e "$target_dir/.context/working/.gitignore" ] || _t4692_would+=(".context/working/.gitignore")
        else
            _t4697_wrote .context/working/.gitignore
            echo -e "  ${GREEN}ADDED${NC}  $_wk_added runtime-state ignore rule(s) to .context/working/.gitignore"
        fi
    else
        echo -e "  ${GREEN}OK${NC}  Runtime state under .context/working gitignored"
    fi
    # T-4701: ignoring does not untrack. Name every path and print the literal
    # command (never untrack here — the consumer's index is theirs to change).
    local -a _wk_paths=()
    local _wk_p
    while IFS= read -r _wk_p; do
        [ -n "$_wk_p" ] && _wk_paths+=("$_wk_p")
    done < <(fw_working_tracked_runtime "$target_dir")
    _wk_tracked=${#_wk_paths[@]}
    if [ "$_wk_tracked" -gt 0 ]; then
        echo -e "  ${YELLOW}NOTE${NC}  $_wk_tracked runtime file(s) under .context/working are already tracked (an ignore rule does not untrack):"
        # T-4754: grouped counts first (214 paths are not reviewable as a list);
        # the command below still names every path.
        printf '%s\n' "${_wk_paths[@]}" | fw_working_group_tracked | sed 's/^/        /'
        echo -e "        untrack all $_wk_tracked with (files stay on disk):"
        echo "        git -C \"$target_dir\" rm --cached --$(printf ' %q' "${_wk_paths[@]}")"
    fi

    # T-4684: T-4675 put dispatch worker dirs (env.sh, prompt, results) under
    # .context/dispatch/, ignored only by the framework's own root .gitignore.
    # shellcheck source=lib/dispatch-gitignore.sh
    source "$FRAMEWORK_ROOT/lib/dispatch-gitignore.sh"
    local _dp_added _dp_tracked
    if [ "$dry_run" = true ]; then
        _dp_added=$(fw_dispatch_ensure_ignored "$target_dir" --dry-run)
    else
        _dp_added=$(fw_dispatch_ensure_ignored "$target_dir")
    fi
    if [ "${_dp_added:-0}" -gt 0 ]; then
        changes=$((changes + 1))
        if [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD ADD${NC}  dispatch worker-dir ignore rule to .context/.gitignore"
            [ -e "$target_dir/.context/.gitignore" ] || _t4692_would+=(".context/.gitignore")
        else
            _t4697_wrote .context/.gitignore
            echo -e "  ${GREEN}ADDED${NC}  dispatch worker-dir ignore rule to .context/.gitignore"
        fi
    else
        echo -e "  ${GREEN}OK${NC}  Dispatch worker dirs (.context/dispatch/) gitignored"
    fi
    _dp_tracked=$(fw_dispatch_tracked "$target_dir" | wc -l | tr -d ' ')
    if [ "${_dp_tracked:-0}" -gt 0 ]; then
        echo -e "  ${YELLOW}NOTE${NC}  $_dp_tracked file(s) under .context/dispatch are already tracked (env.sh may hold environment values); untrack with:"
        echo -e "        git -C \"$target_dir\" rm -r --cached -- .context/dispatch"
    fi

    # T-5373: keylock's flock anchors persist under .context/locks/ by design,
    # ignored only by the framework's own root .gitignore.
    # shellcheck source=lib/locks-gitignore.sh
    source "$FRAMEWORK_ROOT/lib/locks-gitignore.sh"
    local _lk_added _lk_tracked
    if [ "$dry_run" = true ]; then
        _lk_added=$(fw_locks_ensure_ignored "$target_dir" --dry-run)
    else
        _lk_added=$(fw_locks_ensure_ignored "$target_dir")
    fi
    if [ "${_lk_added:-0}" -gt 0 ]; then
        changes=$((changes + 1))
        if [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD ADD${NC}  lock-file ignore rule to .context/.gitignore"
            [ -e "$target_dir/.context/.gitignore" ] || _t4692_would+=(".context/.gitignore")
        else
            _t4697_wrote .context/.gitignore
            echo -e "  ${GREEN}ADDED${NC}  lock-file ignore rule to .context/.gitignore"
        fi
    else
        echo -e "  ${GREEN}OK${NC}  Lock files (.context/locks/) gitignored"
    fi
    _lk_tracked=$(fw_locks_tracked "$target_dir" | wc -l | tr -d ' ')
    if [ "${_lk_tracked:-0}" -gt 0 ]; then
        echo -e "  ${YELLOW}NOTE${NC}  $_lk_tracked file(s) under .context/locks are already tracked; untrack with:"
        echo -e "        git -C \"$target_dir\" rm -r --cached -- .context/locks"
    fi

    # T-5271: the fleet cockpit's /drop page writes operator files (possibly
    # sensitive) into .context/inbox/files/, ignored by no project until now.
    # shellcheck source=lib/inbox-files-gitignore.sh
    source "$FRAMEWORK_ROOT/lib/inbox-files-gitignore.sh"
    local _if_added
    local -a _if_paths=()
    local _if_p
    if [ "$dry_run" = true ]; then
        _if_added=$(fw_inbox_files_ensure_ignored "$target_dir" --dry-run)
    else
        _if_added=$(fw_inbox_files_ensure_ignored "$target_dir")
    fi
    if [ "${_if_added:-0}" -gt 0 ]; then
        changes=$((changes + 1))
        if [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD ADD${NC}  dropped-files ignore rule (/inbox/files/) to .context/.gitignore"
            [ -e "$target_dir/.context/.gitignore" ] || _t4692_would+=(".context/.gitignore")
        else
            _t4697_wrote .context/.gitignore
            echo -e "  ${GREEN}ADDED${NC}  dropped-files ignore rule (/inbox/files/) to .context/.gitignore"
        fi
    else
        echo -e "  ${GREEN}OK${NC}  Dropped files (.context/inbox/files/) gitignored"
    fi
    while IFS= read -r _if_p; do
        [ -n "$_if_p" ] && _if_paths+=("$_if_p")
    done < <(fw_inbox_files_tracked "$target_dir")
    if [ "${#_if_paths[@]}" -gt 0 ]; then
        echo -e "  ${YELLOW}NOTE${NC}  ${#_if_paths[@]} dropped file(s) under .context/inbox/files are already tracked (an ignore rule does not untrack):"
        printf '        %s\n' "${_if_paths[@]}" | head -20
        echo -e "        untrack with (files stay on disk):"
        echo "        git -C \"$target_dir\" rm --cached --$(printf ' %q' "${_if_paths[@]}")"
    fi

    # ── 9. Version tracking (.framework.yaml) ──
    echo -e "${YELLOW}[9/10] Version tracking${NC}"

    # T-2713: `version:` is a tag counter that resets (1.6.354 → 1.6.121 →
    # 1.6.176), so it can never answer "is this consumer behind?". The commit
    # SHA can, via git ancestry. Writer lives in lib/version-relation.sh next to
    # the reader that consumes it.

    local fw_version="${FW_VERSION:-unknown}"
    local yaml_file="$target_dir/.framework.yaml"

    if [ -f "$yaml_file" ]; then
        [ "$dry_run" = true ] || _t4697_wrote "$yaml_file"
        local current_pinned
        current_pinned=$(grep "^version:" "$yaml_file" 2>/dev/null | sed 's/^version:[[:space:]]*//' || true)

        if [ "$current_pinned" = "$fw_version" ]; then
            echo -e "  ${GREEN}OK${NC}  Version $fw_version already recorded"
            # T-2713: backfill the SHA even when the counter already matches —
            # otherwise a same-version consumer stays permanently undecidable.
            if [ "$dry_run" != true ]; then
                fw_record_version_sha "$yaml_file" "$FRAMEWORK_ROOT"
                # T-5615: the be-tag the vendored commit sits on, for display.
                if declare -f fw_record_version_tag >/dev/null 2>&1; then fw_record_version_tag "$yaml_file" "$FRAMEWORK_ROOT"; fi
            fi
        else
            # T-1839: silent-downgrade guard. If consumer's pinned version is
            # AHEAD of the framework's version, refuse to rewrite — that would
            # be a silent downgrade. T-1828 family: framework VERSION rollback
            # leaves consumers in this state, and pre-T-1838 doctor advice
            # could send operators here unwittingly.
            if [ -n "$current_pinned" ] && [ "$current_pinned" != "$fw_version" ]; then
                # T-2713: ancestry, not string order (see lib/version-relation.sh).
                local _direction _pinned_sha
                _pinned_sha=$(grep "^version_sha:" "$yaml_file" 2>/dev/null | sed 's/^version_sha:[[:space:]]*//' || true)
                fw_version_relation "$current_pinned" "$fw_version" "$_pinned_sha" "$FRAMEWORK_ROOT" >/dev/null
                _direction="$FW_VERSION_RELATION"
                if fw_version_relation_should_refuse "$_direction" && [ "$force_downgrade" != true ]; then
                    echo -e "  ${RED}REFUSED${NC}  Consumer v$current_pinned vs framework v$fw_version: ${_direction}."
                    echo -e "          ${FW_VERSION_RELATION_REASON}."
                    echo -e "          Running fw upgrade here would downgrade the pinned version."
                    echo -e "          To proceed anyway: re-run with ${BOLD}--force-downgrade${NC}."
                    return 1
                fi
            fi
            changes=$((changes + 1))
            if [ "$dry_run" = true ]; then
                echo -e "  ${CYAN}WOULD UPDATE${NC}  version: ${current_pinned:-<none>} → $fw_version"
            else
                # Record upgraded_from before overwriting version
                if [ -n "$current_pinned" ]; then
                    if grep -q "^upgraded_from:" "$yaml_file" 2>/dev/null; then
                        _sed_i "s/^upgraded_from:.*/upgraded_from: $current_pinned/" "$yaml_file"
                    else
                        echo "upgraded_from: $current_pinned" >> "$yaml_file"
                    fi
                fi
                if grep -q "^version:" "$yaml_file" 2>/dev/null; then
                    _sed_i "s/^version:.*/version: $fw_version/" "$yaml_file"
                else
                    echo "version: $fw_version" >> "$yaml_file"
                fi
                # T-2713: record the framework commit alongside the counter.
                # VERSION resets, so it can never answer "does the framework
                # contain this consumer's code?". A SHA can, via git ancestry.
                fw_record_version_sha "$yaml_file" "$FRAMEWORK_ROOT"
                # T-5615: the be-tag the vendored commit sits on, for display.
                if declare -f fw_record_version_tag >/dev/null 2>&1; then fw_record_version_tag "$yaml_file" "$FRAMEWORK_ROOT"; fi
                # Record last_upgrade timestamp
                local upgrade_ts
                upgrade_ts=$(date -u +%Y-%m-%dT%H:%M:%SZ)
                if grep -q "^last_upgrade:" "$yaml_file" 2>/dev/null; then
                    _sed_i "s/^last_upgrade:.*/last_upgrade: $upgrade_ts/" "$yaml_file"
                else
                    echo "last_upgrade: $upgrade_ts" >> "$yaml_file"
                fi
                echo -e "  ${GREEN}UPDATED${NC}  version: ${current_pinned:-<none>} → $fw_version"
                # T-5631: name the build (be-tag, or nearest be-tag + N commits).
                if declare -f fw_version_tag >/dev/null 2>&1; then
                    local _build_label
                    _build_label="$(fw_version_tag "$FRAMEWORK_ROOT" "$target_dir" "$fw_version")" || _build_label=""
                    [ -z "$_build_label" ] || echo -e "          build: $(fw_version_display "$fw_version" "$_build_label")"
                fi
            fi
        fi
    else
        echo -e "  ${YELLOW}SKIP${NC}  No .framework.yaml found"
        skipped=$((skipped + 1))
    fi

    # ── 8a. Project identity back-fill (T-3750) ──
    # fw init mints project_id (T-3534, lib/setup.sh) but a consumer initialised
    # before T-3534 has none until someone runs `fw whoami --register`. Upgrade
    # is the one verb every consumer runs, so it back-fills here. ensure()
    # preserves an existing id unconditionally — never re-identify a project.
    if [ -f "$yaml_file" ] && [ -f "$FRAMEWORK_ROOT/lib/project_identity.sh" ]; then
        # shellcheck disable=SC1091
        . "$FRAMEWORK_ROOT/lib/project_identity.sh"
        local _pid_existing
        _pid_existing=$(fw_project_id "$target_dir")
        if [ -n "$_pid_existing" ]; then
            echo -e "  ${GREEN}OK${NC}  Project identity $_pid_existing"
        elif [ "$dry_run" = true ]; then
            echo -e "  ${CYAN}WOULD MINT${NC}  project_id (none recorded; T-3534)"
            changes=$((changes + 1))
        else
            echo -e "  ${GREEN}MINTED${NC}  project_id: $(fw_project_identity_ensure "$target_dir") (once; never changes)"
            changes=$((changes + 1))
        fi
    fi

    # ── 8b. Upgrade audit trail (.context/audits/upgrades.yaml) ──
    if [ "$dry_run" != true ] && [ -n "${current_pinned:-}" ] && [ "${current_pinned:-}" != "$fw_version" ]; then
        local audit_file="$target_dir/.context/audits/upgrades.yaml"
        _t4697_wrote "$audit_file"
        mkdir -p "$(dirname "$audit_file")"
        if [ ! -f "$audit_file" ]; then
            echo "# Upgrade audit trail (T-617)" > "$audit_file"
            echo "upgrades:" >> "$audit_file"
        fi
        local upgrade_ts
        upgrade_ts=$(date -u +%Y-%m-%dT%H:%M:%SZ)
        cat >> "$audit_file" <<EOF
  - timestamp: $upgrade_ts
    from_version: "${current_pinned:-unknown}"
    to_version: "$fw_version"
    framework_root: "$FRAMEWORK_ROOT"
EOF
        echo -e "  ${GREEN}LOGGED${NC}  Upgrade trail → .context/audits/upgrades.yaml"
    fi

    # ── 10. Enforcement baseline (T-884: auto-create if missing) ──
    echo -e "${YELLOW}[10/10] Enforcement baseline${NC}"
    # T-3884: "exists" is not "matches" — step 5 may have rewritten the hooks.
    local _ef_action
    _ef_action=$(_ef_step10_action "${_ef_pre_state:-match}" "$(_ef_baseline_state "$target_dir")")
    case "$_ef_action" in
        ok)
            echo -e "  ${GREEN}OK${NC}  Enforcement baseline matches settings.json" ;;
        create|refresh)
            local _ef_verb=CREATED _ef_would=CREATE _ef_why=""
            [ "$_ef_action" = refresh ] && { _ef_verb=REFRESHED; _ef_would=REFRESH; _ef_why=" (settings.json hooks regenerated by this upgrade)"; }
            if [ "$dry_run" = true ]; then
                echo -e "  ${CYAN}WOULD ${_ef_would}${NC}  Enforcement baseline${_ef_why}"
                changes=$((changes + 1))
            elif _t4697_wrote .context/project/enforcement-baseline.sha256 \
                && PROJECT_ROOT="$target_dir" "$FRAMEWORK_ROOT/bin/fw" enforcement baseline >/dev/null 2>&1; then
                echo -e "  ${GREEN}${_ef_verb}${NC}  Enforcement baseline${_ef_why}"
                changes=$((changes + 1))
            else
                echo -e "  ${YELLOW}SKIP${NC}  Could not write enforcement baseline — run: $(_emit_user_command_in "$target_dir" "enforcement baseline")"
                skipped=$((skipped + 1))
            fi ;;
        warn-drift)
            echo -e "  ${YELLOW}WARN${NC}  Enforcement baseline was already CHANGED before this upgrade — not refreshed (it guards against hook tampering)."
            echo -e "         Review the hooks: fw enforcement status; if they are right: fw enforcement baseline"
            skipped=$((skipped + 1)) ;;
        *)
            echo -e "  ${YELLOW}SKIP${NC}  No settings.json — enforcement baseline not applicable"
            skipped=$((skipped + 1)) ;;
    esac

    # T-4166 / G-114: T-4081/T-4127 are forward-only; reset stale index entries armed by a
    # Watchtower decision made before this upgrade (index only, worktree untouched).
    if [ "$dry_run" != true ] && [ -f "$FRAMEWORK_ROOT/lib/index_reconcile.py" ] \
       && git -C "$target_dir" rev-parse --git-dir >/dev/null 2>&1; then
        local _ir_out
        _ir_out=$(python3 -I "$FRAMEWORK_ROOT/lib/index_reconcile.py" --repo "$target_dir" --apply --quiet 2>&1 || true)
        # `|| true`: set -e is live here and the reconcile is advisory — it must never abort the upgrade.
        if grep -q '^RESET' <<<"$_ir_out"; then   # T-5833: here-string, no SIGPIPE miss
            echo -e "  ${GREEN}RECONCILED${NC}  Stale index entries reset to HEAD (G-114):"
            echo "$_ir_out" | sed 's/^/         /'
            changes=$((changes + 1))
        fi
    fi

    # T-1323: Detect stale tracked __pycache__ files inside vendored framework.
    # do_vendor now ships a .gitignore that prevents future leaks; this advisory
    # tells the consumer how to clean up files already added to their git index.
    if [ -d "$target_dir/.agentic-framework" ] && command -v git &>/dev/null; then
        # T-1824: use `wc -l` rather than `grep -c ... || echo 0`. grep -c exits 1
        # on zero matches DESPITE outputting `0`; the || echo 0 then appends a
        # second line so pyc_count becomes "0\n0" and breaks the integer test
        # below. wc -l always exits 0 — and prints 0 on empty input — so a
        # single newline-free integer is captured.
        local pyc_count
        # T-2092: trailing `|| true` is critical. `set -euo pipefail` is in
        # effect (bin/fw line 12); when no tracked pyc files exist (a clean
        # consumer — the common field state, NOT the framework dev tree
        # which has tracked .pyc files in .agentic-framework/), grep -E exits
        # 1, pipefail propagates to the pipeline, set -e then kills do_upgrade
        # silently BEFORE the "Upgrade Complete" summary prints. The consumer
        # sees all 10 steps "OK" but `fw upgrade` returns 1 with no error
        # message. T-1824 fixed the *output* shape but the *pipeline exit*
        # remained pipefail-unsafe. Found by T-2092 docker live-sim gate on
        # first run — exactly the class T-2078 F3 said was untested.
        pyc_count=$(cd "$target_dir" && git ls-files .agentic-framework/ 2>/dev/null \
            | grep -E '__pycache__|\.pyc$' | wc -l || true)
        if [ "$pyc_count" -gt 0 ]; then
            echo ""
            echo -e "${YELLOW}WARN${NC}  Vendored framework has $pyc_count tracked __pycache__/.pyc file(s)"
            echo -e "        Cleanup (one-time): cd $target_dir && git rm -r --cached '.agentic-framework/**/__pycache__' '.agentic-framework/**/*.pyc'"
            echo -e "        Future runs will not add these files (.gitignore now ships in vendored dir)"
        fi
    fi

    # ── Summary ──
    echo ""
    if [ "$dry_run" = true ]; then
        # T-2093 F4 (dry-run parity): when any step would have failed under
        # live mode, surface a PARTIAL hint so the operator can decide
        # whether to fix the cause or re-run with --strict. Without this
        # the dry-run lies — it announces success even when a stubbed step
        # already returned non-zero.
        if [ "$failed_steps" -gt 0 ] && [ "$strict" != true ]; then
            echo -e "${YELLOW}=== Dry Run PARTIAL ===${NC}"
            echo ""
            echo "  $failed_steps step(s) reported failure during dry-run."
            echo "  Run with ${BOLD}--strict${NC} to fail-fast on the first failure under live mode."
            echo ""
        else
            echo -e "${CYAN}=== Dry Run Complete ===${NC}"
            echo ""
        fi
        echo "  $changes change(s) would be made"
        echo "  $skipped item(s) skipped (manual review needed)"
        if [ "$failed_steps" -gt 0 ]; then
            echo "  $failed_steps step(s) reported failure"
        fi
        _t4692_emit_would_create ${_t4692_would[@]+"${_t4692_would[@]}"}
        _t5981_emit_dropped_backends "$target_dir"
        echo ""
        echo "Run without --dry-run to apply changes."
    else
        # T-2093 F4 (T-2078 V1-B): PARTIAL footer when failures slipped through
        # under non-strict mode. Strict mode already aborted inside the failing
        # step; this footer is the advisory equivalent — the operator sees the
        # banner and can re-run with --strict to fail-fast next time.
        if [ "$failed_steps" -gt 0 ] && [ "$strict" != true ]; then
            echo -e "${YELLOW}=== Upgrade PARTIAL ===${NC}"
            echo "  $failed_steps step(s) reported failure (non-strict mode — continue)"
            echo "  Re-run with ${BOLD}--strict${NC} to fail-fast on the first per-step failure."
        elif [ "$changes" -gt 0 ]; then
            echo -e "${GREEN}=== Upgrade Complete ===${NC}"
        else
            echo -e "${GREEN}=== Already Up To Date ===${NC}"
        fi
        echo ""
        echo "  $changes change(s) applied"
        echo "  $skipped item(s) skipped"
        if [ "$failed_steps" -gt 0 ]; then
            echo "  $failed_steps step(s) failed"
        fi
        # T-4724: the file list (or why it is missing) belongs with the counters
        # above, not after the doctor advisory where the be.15 field run found it.
        _t4692_emit_commit_list "$target_dir" "$_t4692_before" "$_t4697_log" "$_t4717_why"
        _t4814_emit_upstream_list "$target_dir" ${_t4814_upstream[@]+"${_t4814_upstream[@]}"}
        # T-5623: count every .upstream in the project, not only this run's.
        _t5623_emit_upstream_count "$target_dir" ${_t4814_upstream[@]+"${_t4814_upstream[@]}"}
        # T-4870: lost in-file patches are repeated here, after the counters, so
        # they are not one WARN line in the middle of the log (1409, twice).
        if [ -f "$FRAMEWORK_ROOT/lib/vendor_preserve.py" ]; then
            python3 "$FRAMEWORK_ROOT/lib/vendor_preserve.py" report --target "$target_dir" || true
        fi

        if [ "$changes" -gt 0 ]; then
            echo ""
            echo -e "${BOLD}Next steps:${NC}"
            echo "  1. Review changes: cd $target_dir && git diff"
            _t4704_commit_next_step "$target_dir"
            echo "  3. Run: $(_emit_user_command_in "$target_dir" "doctor")  # Verify health"
            _t3882_cron_next_step "$target_dir" "$_cron_added_ids"

            # T-2094 F10 (T-2078 V1-C): post-upgrade fw doctor advisory.
            _t2094_emit_doctor_advisory "$target_dir"

            # T-3113 (R7 leg L4): the replicas beside this project are still
            # running the enforcement code they forked with. Named here because
            # this is the one moment a pull-only propagation model gets to speak.
            _t3113_emit_worktree_advisory "$target_dir"
        fi
        # T-5647: repeat it after the counters, where the operator reads.
        if [ "$_t5647_wt_old" = 1 ]; then
            echo ""
            echo -e "  ${YELLOW}NOTE${NC}  The running Watchtower still serves the pre-upgrade web/ code (see step 4b for the command that restarts it)."
        fi
        _t3862_recall_prereqs "$target_dir"
        _t4069_stale_wrapper_notice "$target_dir"
        # T-5856: last, so it cannot scroll away.
        _t5856_emit_missing_designer "$target_dir"
        _t5981_emit_dropped_backends "$target_dir"
        # T-4870: on_missing: fail — the upgrade finished every step, then says no.
        if [ "$_t4870_patches_lost" = 1 ]; then
            return 4
        fi
    fi
}

# T-5856: pinned designer files the vendored copy still lacks, with the command that
# fetches them. do_vendor says the same mid-log, where 832 did not see it (be.121).
# Input: $1 — target project dir. Prints nothing when every pinned file is there.
_t5856_emit_missing_designer() {
    local target_dir="$1" v="$1/.agentic-framework" _k _rel
    local -a _miss=()
    [ -f "$v/policy/designer-pin.yaml" ] || return 0
    for _k in $_DESIGNER_PIN_PATH_KEYS; do
        _rel="$(_designer_pin_path "$v/policy/designer-pin.yaml" "$_k")"
        if [ -n "$_rel" ] && [ ! -f "$v/$_rel" ]; then _miss+=("$_rel"); fi
    done
    [ "${#_miss[@]}" -gt 0 ] || return 0
    echo ""
    echo -e "  ${YELLOW}ACTION${NC}  The upgrade source lacked the pinned Workflow Designer file(s): ${_miss[*]}"
    echo -e "          Fetch them: $(_emit_user_command_in "$target_dir" "designer sync --from-tag")"
}

# T-5981: the review backends this project's ledgers name that the registry it is left
# with does not have, and how to declare them (010-termlink, be.122: four seats gone,
# nothing said). Reads the upgrade source's registry, which is what step 4b vendors, so
# --dry-run says the same. In the summary, not step 4b, so it does not scroll away.
# Advice only: never writes ESTATE or the estate file. Input: $1 — target project dir.
_t5981_emit_dropped_backends() {
    local target_dir="$1" rc_py="$FRAMEWORK_ROOT/lib/review_cost.py" msg
    [ -f "$rc_py" ] || return 0
    if ! msg=$(PROJECT_ROOT="$target_dir" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" python3 "$rc_py" estate-dropped 2>/dev/null); then
        echo ""
        echo -e "  ${YELLOW}NOTE${NC}  could not check the review ledgers for dropped backends. Later: $(_emit_user_command_in "$target_dir" "doctor")"
        return 0
    fi
    [ -n "$msg" ] || return 0
    echo ""
    echo -e "  ${YELLOW}WARN${NC}  $msg"
}

# T-4717: lib/upgrade_commit_list.py beside the lib/upgrade.sh that is running.
# $FRAMEWORK_ROOT can name another tree (an inherited vendored copy, a scoped
# override), and the list must come from the code doing this upgrade.
_t4717_commit_list_helper() {
    printf '%s/upgrade_commit_list.py\n' "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
}

# T-4717: take the T-4692 before-snapshot. Sets the caller's _t4692_before (the
# snapshot file, empty on failure) and _t4717_why (why the list cannot be
# computed, empty when it can). $1 = target_dir. Returns 0.
_t4717_commit_list_snapshot() {
    local target="$1" helper err rc=0
    _t4692_before="" _t4717_why=""
    helper=$(_t4717_commit_list_helper)
    if [ ! -f "$helper" ]; then
        _t4717_why="$helper is missing"; return 0
    fi
    if ! command -v python3 >/dev/null 2>&1; then
        _t4717_why="python3 is not on PATH"; return 0
    fi
    _t4692_before=$(mktemp "${TMPDIR:-/tmp}/fw-upgrade-dirty.XXXXXX") || _t4692_before=""
    if [ -z "$_t4692_before" ]; then
        _t4717_why="could not create a snapshot file in ${TMPDIR:-/tmp}"; return 0
    fi
    err=$(python3 "$helper" snapshot "$target" 2>&1 > "$_t4692_before") || rc=$?
    if [ "$rc" -ne 0 ]; then
        _t4717_why="the before-snapshot failed (exit $rc): $(printf '%s\n' "$err" | tail -1)"
        rm -f "$_t4692_before"; _t4692_before=""
    fi
    return 0
}

# T-4692: end-of-summary list of the files this upgrade created or changed that
# git shows untracked/modified, with one `git add` line. Silent when there are
# none or the target is not a git repo. Advisory only: always returns 0.
# $1 = target_dir, $2 = snapshot file written before the first mutation,
# $3 = the T-4697 write journal. Only journalled paths are listed: no journal,
# no list (another process's file must never reach the git add line).
# T-4717: $4 = why the snapshot could not be taken (from
# _t4717_commit_list_snapshot). A known reason, or a report that fails, prints
# one reason line: an upgrade summary never goes silent where the list belongs.
_t4692_emit_commit_list() {
    local root="${1:-}" before="${2:-}" wrote="${3:-}" why="${4:-}" err rc=0
    if [ -z "$why" ] && [ -n "$root" ] && [ -n "$before" ] && [ -f "$before" ] && [ -n "$wrote" ] && [ -f "$wrote" ]; then
        { err=$(python3 "$(_t4717_commit_list_helper)" report "$root" "$before" "$wrote" 2>&1 >&3); } 3>&1 || rc=$?
        [ "$rc" -eq 0 ] || why="the report failed (exit $rc): $(printf '%s\n' "$err" | tail -1)"
    fi
    if [ -n "$why" ]; then
        echo ""
        echo "  Upgrade file list unavailable — $why. Check by hand: cd $root && git status"
    fi
    rm -f "$before" "$wrote"
    return 0
}

# T-4814: the files a live run KEPT or PRESERVED with the new template written
# beside them as <file>.upstream (ring20 be.37: left untracked, no guidance).
# $1 = target_dir, $@ = root-relative kept files (duplicates collapse). One
# line per file: the diff to read, then the three ways to resolve it. The
# .upstream is a comparison copy, never committed (the git add line omits it).
# Silent when none. Advisory only: always returns 0.
_t4814_emit_upstream_list() {
    local root="${1:-}" f q; shift || true
    [ "$#" -gt 0 ] || return 0
    echo ""
    echo "  Template updates written beside your edited files (.upstream, not committed):"
    echo "    cd $(printf '%q' "$root"), read the diff, then: keep yours (rm the .upstream),"
    echo "    take upstream (mv the .upstream over the file), or merge by hand and rm the .upstream."
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        q=$(printf '%q' "$f")
        echo "    diff -u $q $q.upstream"
    done < <(printf '%s\n' "$@" | awk '!seen[$0]++')
    return 0
}

# T-5623: one line counting every <file>.upstream in the project, split into new
# from this run and left from earlier runs, with the command to list them
# (150-skills-manager be.105: be.94/be.97 copies were never shown again and were
# later committed). $1 = target_dir, $@ = root-relative files this run KEPT or
# PRESERVED (the .upstream is beside each). Silent when none. Always returns 0.
_t5623_emit_upstream_count() {
    local root="${1:-}" f; shift || true
    local _fr="${FRAMEWORK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
    local -a _new=()
    for f in "$@"; do [ -n "$f" ] && _new+=(--new "$f"); done
    [ -d "$root" ] && [ -f "$_fr/lib/upstream_leftovers.py" ] || return 0
    python3 "$_fr/lib/upstream_leftovers.py" summary "$root" ${_new[@]+"${_new[@]}"} 2>/dev/null || true
    return 0
}

# T-4697: record paths this upgrade writes (relative to the target, or absolute;
# a trailing / covers a directory), for _t4692_emit_commit_list. Call it at each
# write site. No-op outside a live do_upgrade (the journal is unset). Returns 0.
_t4697_wrote() {
    [ -n "${_t4697_log:-}" ] || return 0
    local _p
    for _p in "$@"; do
        [ -z "$_p" ] || printf '%s\n' "$_p" >> "$_t4697_log"
    done
    return 0
}

# T-4692: dry-run counterpart — the governance files a live run would create.
# $@ = root-relative paths (duplicates collapse). Silent when empty.
_t4692_emit_would_create() {
    [ "$#" -gt 0 ] || return 0
    echo ""
    echo "  Files a live run would create (commit them after upgrading):"
    printf '%s\n' "$@" | awk '!seen[$0]++ {print "    new       " $0}'
    return 0
}

# T-3862: semantic-recall prerequisites (sqlite-vec, a reachable embed host), checked
# at upgrade time so the operator learns what to install or configure now, not from
# 7 FAILs in the next fw doctor. Advisory only: never changes the exit code.
# $1 = project root. Silent-OK lines are printed too, so "checked" is visible.
_t3862_recall_prereqs() {
    local root="${1:-}" out verdict msg hint
    [ -n "$root" ] && [ -f "${FRAMEWORK_ROOT:-}/lib/vector-index-health.sh" ] || return 0
    out=$(PROJECT_ROOT="$root" bash -c '
        source "$FRAMEWORK_ROOT/lib/config.sh" 2>/dev/null
        source "$FRAMEWORK_ROOT/lib/vector-index-health.sh"
        vector_recall_prereqs' 2>/dev/null) || true
    [ -n "$out" ] || return 0
    echo ""
    echo -e "  ${BOLD}Semantic recall prerequisites (advisory):${NC}"
    while IFS='|' read -r verdict msg hint; do
        case "$verdict" in
            OK)   echo -e "    ${GREEN}OK${NC}  $msg" ;;
            SKIP) echo -e "    ${CYAN}SKIP${NC}  $msg" ;;
            *)    echo -e "    ${YELLOW}${verdict}${NC}  $msg"
                  [ -n "$hint" ] && echo "          $hint" ;;
        esac
    done <<< "$out"
    return 0
}

# T-4069: end-of-run notice. A claude-fw wrapper started before bin/claude-fw
# changed keeps the code bash loaded, so the fix is dormant until it is relaunched.
# Advisory only: never changes the caller's exit code. $1 = project root.
_t4069_stale_wrapper_notice() {
    local root="${1:-}" helper out line pid start script mtime flag n=0
    helper="${FRAMEWORK_ROOT:-}/lib/stale_claude_fw.py"
    [ -n "$root" ] && [ -f "$helper" ] || return 0
    out=$(python3 "$helper" "$root" --stale-only 2>/dev/null || true)
    while IFS=$'\t' read -r pid start script mtime flag; do
        [ -n "$pid" ] || continue
        if [ "$n" -eq 0 ]; then echo ""; fi
        n=$((n + 1))
        echo "  NOTE: claude-fw pid $pid started $(date -u -d "@$start" '+%Y-%m-%d %H:%MZ'), before ${script##*/} changed $(date -u -d "@$mtime" '+%Y-%m-%d %H:%MZ') — fixes in it (e.g. T-4032) are not active until that session is relaunched"
    done <<< "$out"
    return 0
}

# T-2094 F10 (T-2078 V1-C): post-upgrade fw doctor advisory helper.
#
# Closes the verification loop within the same invocation — operator sees
# health-check output before the next action, when working memory of "what
# just upgraded" is still warm. Non-blocking by spec: doctor exit code does
# NOT affect do_upgrade exit. Per L-387 single-pipe discipline, the
# trim+indent stage uses awk (reads all input, prints first 20 lines) rather
# than `head -20 | sed` which closes stdin early and SIGPIPEs the upstream
# echo.
#
# Extracted as a helper so the bats suite can exercise it in isolation
# without spinning up a 10-step do_upgrade integration (T-2094 tests t3-t5).
#
# Args:
#   $1 — target_dir (consumer project root; passed to fw doctor as PROJECT_ROOT)
_t2094_emit_doctor_advisory() {
    local target_dir="$1"
    local _doctor_out=""
    local _doctor_rc=0
    echo ""
    echo -e "  ${BOLD}Post-upgrade health check (advisory):${NC}"

    # T-2845: run the CONSUMER's own fw, not $FRAMEWORK_ROOT's. During
    # `fw upgrade`, FRAMEWORK_ROOT is the temporary upstream clone
    # (/tmp/fw-upstream-XXXXXX/fw), so using it health-checked the upstream and
    # merely pointed it at the consumer's directory. The vendored copy the
    # operator will actually run was never exercised, and every advisory for a
    # vendored project reported `Active mode: global … vendored copy exists but
    # was not selected` — the harness describing itself, read for a long time as
    # a consumer fault. Fall back to FRAMEWORK_ROOT for consumers that genuinely
    # have no vendored copy (shared-tooling / global installs).
    #
    # BOTH the binary and FRAMEWORK_ROOT must move together. `fw` honours an
    # inherited FRAMEWORK_ROOT over its own location, and T-2099's fork-bomb fix
    # exports it scoped to the temp clone — so invoking the consumer's binary
    # while that export is still live puts the consumer's fw back into global
    # mode against the clone, and the output is byte-identical to not having
    # changed anything. Measured: same binary, clean env → "Active mode:
    # vendored"; with FRAMEWORK_ROOT inherited → "Active mode: global … vendored
    # copy exists but was not selected".
    local _doctor_fw="$FRAMEWORK_ROOT/bin/fw"
    local _doctor_fw_root="$FRAMEWORK_ROOT"
    if [ -x "$target_dir/.agentic-framework/bin/fw" ]; then
        _doctor_fw="$target_dir/.agentic-framework/bin/fw"
        _doctor_fw_root="$target_dir/.agentic-framework"
    fi
    # T-4691: capture to a FILE, not a pipe — the rc below is doctor's own exit
    # code and nothing else; no stage of ours can SIGPIPE and stand in for it.
    _doctor_out=$(mktemp "${TMPDIR:-/tmp}/fw-upgrade-doctor.XXXXXX")
    PROJECT_ROOT="$target_dir" FRAMEWORK_ROOT="$_doctor_fw_root" \
        "$_doctor_fw" doctor > "$_doctor_out" 2>&1 || _doctor_rc=$?
    awk 'NR<=20 {print "    " $0}' "$_doctor_out"
    rm -f "$_doctor_out"
    echo ""
    if [ "$_doctor_rc" -eq 141 ]; then
        echo -e "  ${YELLOW}Advisory:${NC} doctor exited 141 (SIGPIPE inside doctor, not a health finding) — doctor exit code does not affect upgrade success."
    elif [ "$_doctor_rc" -ne 0 ]; then
        echo -e "  ${YELLOW}Advisory:${NC} doctor exited $_doctor_rc — doctor exit code does not affect upgrade success."
    else
        echo -e "  ${GREEN}Advisory:${NC} doctor PASS (exit 0)."
    fi
    return 0  # always 0 — F10 is non-blocking by spec
}

# T-3113 (R7 leg L4): post-upgrade linked-worktree staleness advisory.
#
# `fw upgrade` refreshed the main checkout. Every linked worktree beside it is
# still running whatever enforcement code it forked with — and before this
# helper existed, `grep -c worktree lib/upgrade.sh` returned 0. The command that
# exists to propagate the framework was blind to the replicas of it.
#
# This is the LOUD half of R7. Vendored propagation is pull-only: no leg reaches
# a project that never upgrades, so the moment it does upgrade is the last moment
# available to say anything at all. L3 (T-3112) put the same information in
# `fw doctor`; this puts it where the operator is already thinking about
# staleness, with "what just changed" still warm.
#
# TWO FACTS, BOTH REPORTED. Either alone misleads:
#   - commits behind the authority's HEAD — tracked content (bin/fw, lib/, hooks
#     templates). A worktree 2000 commits behind runs 2000-commit-old enforcement.
#   - hook delta vs the authority's .claude/settings.json — NOT the same question.
#     `.claude/settings.json` drifts independently of commit distance; a worktree
#     can be 0 behind and still missing four hooks (measured: t100196-vendor-fix).
# Reporting only one produces a confident green that the other would have refuted.
#
# The hook half delegates to fw_hook_parity_delta (lib/hook-parity.sh, T-3112).
# lib/upgrade.sh holds no copy of the predicate; a bats test pins that.
#
# Non-blocking by spec, same contract as _t2094_emit_doctor_advisory above:
# always returns 0. An advisory that can fail an upgrade is an advisory operators
# learn to route around.
#
# Extracted as a helper so bats can exercise it directly without driving a
# ten-step do_upgrade — same reason _t2094 was extracted.
#
# Args:
#   $1 — target_dir (the project that was just upgraded)
_t3113_emit_worktree_advisory() {
    local target_dir="$1"
    local _hp_lib="${FRAMEWORK_ROOT:-}/lib/hook-parity.sh"

    echo ""
    echo -e "  ${BOLD}Linked worktrees (advisory):${NC}"

    if [ ! -f "$_hp_lib" ] || ! command -v git >/dev/null 2>&1; then
        echo -e "  ${YELLOW}SKIP${NC}  Cannot check — hook-parity library or git unavailable."
        echo -e "         Worktree staleness is UNCHECKED, not clean."
        return 0
    fi
    # shellcheck source=/dev/null
    source "$_hp_lib"

    local authority
    if ! authority=$(fw_hook_parity_authority_root "$target_dir" 2>/dev/null) || [ -z "$authority" ]; then
        # T-3105: an unenumerable set is stated, never passed over in silence.
        # "Not a git repo" is a legitimate state — but it is one in which this
        # advisory proves nothing, and a blank section reads as proof.
        echo -e "  ${YELLOW}SKIP${NC}  $target_dir is not a git repository — worktree set unenumerable."
        return 0
    fi

    local wt_list
    if ! wt_list=$(fw_hook_parity_linked_worktrees "$target_dir" 2>/dev/null); then
        echo -e "  ${YELLOW}SKIP${NC}  git worktree list failed — worktree set unenumerable."
        return 0
    fi

    local auth_head auth_settings="$authority/.claude/settings.json"
    auth_head=$(git -C "$authority" rev-parse HEAD 2>/dev/null || echo "")

    local wt wname behind delta stale=0 count=0
    while IFS= read -r wt; do
        [ -n "$wt" ] || continue
        count=$((count + 1))
        wname=$(basename "$wt")

        behind=""
        if [ -n "$auth_head" ]; then
            behind=$(git -C "$wt" rev-list --count "HEAD..$auth_head" 2>/dev/null || echo "")
        fi
        delta=$(fw_hook_parity_delta "$auth_settings" "$wt/.claude/settings.json")

        local behind_bad=0 hooks_bad=0
        [ -n "$behind" ] && [ "$behind" -gt 0 ] 2>/dev/null && behind_bad=1
        case "$delta" in ok*) ;; *) hooks_bad=1 ;; esac

        if [ "$behind_bad" -eq 0 ] && [ "$hooks_bad" -eq 0 ]; then
            echo -e "  ${GREEN}OK${NC}  $wname (up to date, ${delta#ok } hooks)"
            continue
        fi

        stale=$((stale + 1))
        local detail=""
        [ "$behind_bad" -eq 1 ] && detail="$behind commit(s) behind"
        if [ "$hooks_bad" -eq 1 ]; then
            [ -n "$detail" ] && detail="$detail, "
            detail="$detail$delta"
        fi
        # Unknown behind-count is reported as unknown rather than omitted — the
        # absence of a number must not read as zero.
        [ -z "$behind" ] && detail="$detail (behind-count unknown)"
        echo -e "  ${YELLOW}STALE${NC}  $wname ($detail)"
        echo -e "         $wt"
    done < <(printf '%s\n' "$wt_list")

    if [ "$count" -eq 0 ]; then
        echo -e "  ${CYAN}SKIP${NC}  examined 0 linked worktree(s) — none exist"
    elif [ "$stale" -eq 0 ]; then
        echo -e "  ${GREEN}OK${NC}  examined $count linked worktree(s), none stale"
    else
        echo ""
        echo -e "  $stale of $count linked worktree(s) run older enforcement than this project."
        echo -e "  Land and remove:  $(_emit_user_command "integrate run bleeding-edge --push")  (then $(_fw_cmd) worktree gc)"
        echo -e "  Or refresh in place: fw upgrade <worktree-path>"
    fi
    return 0  # always 0 — advisory, never blocks the upgrade
}
