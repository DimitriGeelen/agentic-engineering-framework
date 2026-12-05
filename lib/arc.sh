#!/usr/bin/env bash
# lib/arc.sh — Arc system (T-1653 Phase 1 / T-1661 / T-1848)
#
# Arcs are first-class workspaces grouping tasks by theme. Two identities:
#
#   • slug  — human-readable filename stem (e.g., `orchestrator-rethink`).
#             Used in URLs, tags (arc:<slug>), and discussion. Stable but
#             not immutable — a slug may be renamed (rare; never auto).
#   • arc-NNN — immutable sequential numeric ID (e.g., `arc-001`) written
#             into the YAML's `id:` field at creation time. Never renumbered,
#             never reused, never deleted (status flips, file stays).
#
# D-Immutability axiom (T-1846 inception §11.3, captured here so future
# changes find it):
#
#   1. arc-NNN IDs are NEVER renumbered. Once `id: arc-007` is allocated,
#      arc-007 forever points at THAT yaml (whatever its slug becomes).
#   2. arc-NNN IDs are NEVER reused. If arc-007 is abandoned, the next
#      `fw arc create` allocates arc-008, not arc-007.
#   3. arc YAMLs are NOT deleted as part of normal flow. Abandonment is
#      a status transition (status: abandoned), not a file delete.
#      Manual `rm` is only permitted for fresh-mistake recovery (an arc
#      created within the current uncommitted session and not yet
#      referenced by any task or commit). All other state changes route
#      through `fw arc <verb>`.
#   4. The slug → arc-NNN mapping is read-only from the filename + `id:`
#      field. If a slug needs to change, both filename rename AND
#      task-tag migration must happen atomically (rare; covered by
#      a follow-up migration helper, not this script).
#
# Arcs surface via:
#   - `.context/arcs/<slug>.yaml` registry (filename stem = slug)
#   - `.context/working/arc-focus.yaml` (single-arc focus)
#   - `arc_id:` task-frontmatter field — CANONICAL source of truth (T-1849),
#                                  written by `fw arc tag` since T-2955
#   - `arc:<slug>` tag namespace — LEGACY (pre-T-1850, which migrated 162
#                                  tasks off it). Still READ, so the union in
#                                  lib/arc_membership.* stays correct for
#                                  un-migrated tasks; no longer written.
#     (T-3504: this block previously called the TAG namespace "canonical
#      during transition", contradicting two other lines in this same file
#      and the `fw arc help` output 50 lines apart. Reported by a peer agent
#      at agent-chat-arc @1090, whose point was that it makes the defect
#      self-justifying: an author who checks the help before writing is told
#      the deprecated form is the right one.)
#   - handover.sh `## Current Arc` section
#   - Watchtower landing-page section + `/tasks?arc=<slug>` filter chip
#   - Watchtower `/arcs/<slug>` AND `/arcs/<arc-NNN>` both resolve to the
#                                  same arc detail page
#
# Verbs:
#   create <slug> --name "..." --headline-mechanic "..." [--anchor T-XXXX]
#                 [--description "..."]
#       Allocates next arc-NNN, writes id: arc-NNN, file becomes <slug>.yaml.
#   focus <slug-or-id>                    # write arc-focus.yaml
#   list                                   # table of all arcs
#   show <slug-or-id>                      # detail
#   tag <slug-or-id> T-XXXX                # link task to arc (bidirectional)
#   close <slug-or-id> [--decision "..."]  # mark closed
#   migrate <slug> --anchor T-XXXX         # seed from related_tasks + legacy tags
#   owner <slug-or-id> on [--wake notice|worker] | off
#                                          # T-5251: opt the arc into the owner role
#                                          # (journal: true + owner: block)
#   journal <slug-or-id> tried|decided|next|outside [--field ...]
#                                          # T-5251: append to the arc journal
#   resume <slug-or-id>                    # T-5251: check + brief + set focus
#   (no handover verb: resume is the takeover, T-5224 IW-3)
#
# Source order (PROJECT_ROOT must be set by caller — bin/fw or test harness).

declare -F _emit_user_command >/dev/null 2>&1 || source "$(dirname "${BASH_SOURCE[0]}")/fw-command.sh" 2>/dev/null || true  # printed-command builder (T-5304)
set -u

PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}"
ARCS_DIR="${PROJECT_ROOT}/.context/arcs"
ARC_FOCUS_FILE="${PROJECT_ROOT}/.context/working/arc-focus.yaml"
# T-5221: where arc_instantiate finds lib/arc_instantiate.py and create-batch.sh.
_ARC_LIB_DIR="$( cd -- "$( dirname -- "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
_ARC_FW_ROOT="$(dirname "$_ARC_LIB_DIR")"

# T-1852 (T-NEW-5a): Lifecycle state machine.
# Four allowed states. arc_create defaults to `draft` going forward;
# arc_start transitions draft → in-progress; arc_close transitions
# in-progress → closed; arc_abandon (T-1854) transitions draft|in-progress
# → abandoned. Pre-T-1852 arcs remain `in-progress` (no force-migration).
# D-Immutability: status flips, file stays.
ARC_STATES=("draft" "in-progress" "closed" "abandoned")

# T-1914: source the canonical membership-scan helpers. lib/arc_membership.sh
# defines `arc_tasks_with_tag`, `arc_tasks_with_arc_id`, `arc_tasks_for`,
# and `task_has_arc_membership`. The private `_arc_tasks_*` wrappers below
# delegate to these (was: inline duplicates, kept drifting from canonical).
# Idempotent guard inside the lib prevents double-sourcing.
_arc_source_membership_lib() {
    local script_dir
    script_dir="$( cd -- "$( dirname -- "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
    # shellcheck source=lib/arc_membership.sh
    . "${script_dir}/arc_membership.sh"
}
_arc_source_membership_lib

# T-3429 (D-586): the external value-driver reviewer. Defines
# `arc_review_driver` and `_arc_driver_review_run` — the static check that
# replaced the operator-approval step as the DEFAULT path through
# `arc_approve_driver`. Same idempotent-source shape as the membership lib.
_arc_source_driver_review_lib() {
    local script_dir
    script_dir="$( cd -- "$( dirname -- "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
    # shellcheck source=lib/arc-driver-review.sh
    . "${script_dir}/arc-driver-review.sh"
}
_arc_source_driver_review_lib

# ─── helpers ────────────────────────────────────────────────────────────────

_arc_validate_id() {
    local id="$1"
    if ! [[ "$id" =~ ^[a-z][a-z0-9-]{1,63}$ ]]; then
        echo "Error: arc id must be lowercase slug ([a-z0-9-], 2-64 chars). Got: '$id'" >&2
        return 1
    fi
}

# T-1852: state-machine helpers.
#
# T-2968: ONE reader for status:. There were five, and they disagreed.
#
# The arc YAML template itself writes inline comments on top-level keys
# (`scoped_drivers: []   # max 3, weight <=6 each (M2)...`), so a comment on
# `status:` is house style, not an exotic input. arc-013 carries one, and the
# five readers returned five different values from that one line — the gate's
# reader welded the comment onto the value (having deleted every space first),
# `fw arc list` printed it raw, and one site was correct purely because it used
# awk's default field splitting rather than -F': '. Correct by accident is not
# correct: nothing stopped the next reader from being written the other way.
#
# Consequence while it stood: every _arc_require_status caller refused for
# arc-013 on a status value that appears nowhere in the file, while YAML-reading
# surfaces (fw audit, Watchtower) rendered it in-progress. Structurally
# unclosable, and only the refusal text said so.
#
# Comment stripping is YAML-faithful: a `#` opens a comment only when preceded
# by whitespace, so `status: a#b` keeps `a#b` — matching what yaml.safe_load does.
_arc_status_from_file() {
    local f="$1"
    [ -f "$f" ] || return 1
    awk -F': ' '/^status:/ {
            sub(/^status:[[:space:]]*/, "")
            sub(/[[:space:]]+#.*$/, "")
            print; exit
        }' "$f" \
        | tr -d ' "' | head -c 32
}

_arc_get_status() {
    local id="$1" f
    f="$(_arc_path "$id")"
    [ -f "$f" ] || return 1
    _arc_status_from_file "$f"
}

_arc_require_status() {
    # Refuse unless the arc is currently in one of the expected states.
    # Usage: _arc_require_status <id> <verb> <expected1> [expected2 ...]
    local id="$1" verb="$2"; shift 2
    local cur expected
    cur="$(_arc_get_status "$id")"
    for expected in "$@"; do
        [ "$cur" = "$expected" ] && return 0
    done
    echo "Error: 'fw arc ${verb}' refused — arc '$id' is currently '${cur:-unknown}'." >&2
    echo "       Expected one of: $*" >&2
    echo "       Allowed transitions (T-1852):" >&2
    echo "         draft       → in-progress (fw arc start)" >&2
    echo "         draft       → abandoned   (fw arc abandon, T-1854)" >&2
    echo "         in-progress → closed      (fw arc close)" >&2
    echo "         in-progress → abandoned   (fw arc abandon, T-1854)" >&2
    return 1
}

_arc_path() {
    echo "${ARCS_DIR}/$1.yaml"
}

# T-5313: a standing arc (`standing: true`, e.g. the risk arc) never closes —
# it holds mitigation tasks for as long as the project lives. close and
# abandon refuse it for every caller; un-standing it is an edit to the arc
# YAML, which is the operator's decision.
_arc_refuse_standing() {
    local id="$1" verb="$2" f
    f="$(_arc_path "$id")"
    if grep -qE '^standing:[[:space:]]*true[[:space:]]*(#.*)?$' "$f" 2>/dev/null; then
        echo "Error: 'fw arc ${verb}' refused — arc '$id' is a standing arc (standing: true) and never closes (T-5313)." >&2
        echo "       It holds mitigation tasks; finish or move those tasks instead." >&2
        echo "       To retire it, the operator removes 'standing: true' from $(_arc_path "$id") first." >&2
        return 1
    fi
    return 0
}

_arc_exists() {
    [ -f "$(_arc_path "$1")" ]
}

# T-1848: allocate next sequential arc-NNN ID.
# Scans existing .context/arcs/*.yaml for `id: arc-NNN` patterns, returns
# `arc-<max+1>` zero-padded to 3 digits. D-Immutability axiom (rule 2)
# means we use MAX not COUNT — abandoned/missing slots are NEVER reused.
_arc_next_numeric_id() {
    _arc_ensure_dir
    local max=0 cur
    if compgen -G "${ARCS_DIR}/*.yaml" >/dev/null 2>&1; then
        for f in "${ARCS_DIR}"/*.yaml; do
            cur=$(awk '/^id:[[:space:]]*arc-[0-9]/ {gsub(/[^0-9]/, "", $2); print $2; exit}' "$f")
            # T-1877: force decimal base — `008`/`009` are invalid octal and would
            # break the printf arithmetic expansion at the tail of this function.
            # Normalize at extract time so `max` is always integer-form.
            [ -n "$cur" ] || continue
            cur=$((10#$cur))
            if [ "$cur" -gt "$max" ]; then
                max="$cur"
            fi
        done
    fi
    # T-5221 review 11: ids of arcs removed again (instantiate rollback) are never reissued.
    if [ -f "${ARCS_DIR}/.retired-ids" ]; then
        while read -r cur _; do
            [[ "$cur" =~ ^arc-0*([0-9]+)$ ]] || continue
            cur=$((10#${BASH_REMATCH[1]}))
            [ "$cur" -gt "$max" ] && max="$cur"
        done < "${ARCS_DIR}/.retired-ids"
    fi
    printf 'arc-%03d\n' $((max + 1))
}

# T-1848: dual identity resolver.
# Given `slug` (filename stem) OR `arc-NNN` (numeric id), return the
# canonical slug (filename stem). Used by route handlers and the CLI
# to accept either form.
#
# Returns:
#   0 + slug-on-stdout when match found
#   1 + nothing        when no match
_arc_resolve_slug() {
    local input="$1"
    [ -n "$input" ] || return 1
    _arc_ensure_dir

    # Direct filename match (slug case)
    if [ -f "${ARCS_DIR}/${input}.yaml" ]; then
        echo "$input"
        return 0
    fi

    # Numeric id scan (arc-NNN case)
    if [[ "$input" =~ ^arc-[0-9]+$ ]]; then
        if compgen -G "${ARCS_DIR}/*.yaml" >/dev/null 2>&1; then
            for f in "${ARCS_DIR}"/*.yaml; do
                local stored
                stored=$(awk '/^id:[[:space:]]*/ {print $2; exit}' "$f")
                if [ "$stored" = "$input" ]; then
                    basename "$f" .yaml
                    return 0
                fi
            done
        fi
    fi

    return 1
}

# T-1848: normalize CLI input to the canonical slug (filename stem).
# Pure CLI ergonomics — any verb that takes <arc-id> arg routes through this.
# Returns the input unchanged when no match found (so error paths fire on
# the original user input, not a confused empty string).
_arc_normalize_input() {
    local input="$1"
    local slug
    slug=$(_arc_resolve_slug "$input") && [ -n "$slug" ] && { echo "$slug"; return 0; }
    echo "$input"
    return 0
}

# T-1848: return the canonical arc-NNN id for a slug (or arc-NNN passthrough).
# Returns:
#   0 + arc-NNN-on-stdout when arc has an allocated numeric id
#   0 + slug-on-stdout    when arc predates T-1848 migration (still in `id: <slug>` form)
#   1                     when arc not found
_arc_numeric_id_for() {
    local input="$1"
    local slug
    slug=$(_arc_resolve_slug "$input") || return 1
    awk '/^id:[[:space:]]*/ {print $2; exit}' "${ARCS_DIR}/${slug}.yaml"
}

_arc_ensure_dir() {
    mkdir -p "$ARCS_DIR" "$(dirname "$ARC_FOCUS_FILE")"
}

_arc_now() {
    date -u +"%Y-%m-%dT%H:%M:%SZ"
}

_arc_current_focus() {
    [ -f "$ARC_FOCUS_FILE" ] || return 0
    grep -E '^current_arc:' "$ARC_FOCUS_FILE" 2>/dev/null \
        | head -1 | awk -F': ' '{print $2}' | tr -d ' "'
}

# T-1668 §ACD Layer A — headline_mechanic validation.
# Forces user-facing deliverable description before any work begins.
_arc_validate_headline_mechanic() {
    local text="$1"
    local len=${#text}
    if [ "$len" -lt 30 ] || [ "$len" -gt 500 ]; then
        echo "Error: --headline-mechanic must be 30-500 chars (got $len)." >&2
        echo "  Describe a user-observable deliverable, e.g.:" >&2
        echo "  \"agent dispatches a task without --model → orchestrator picks based on task_type and history → user watches the decision on /orchestrator\"" >&2
        return 1
    fi
    local allowed='dispatch(es)?|route(s)?|select(s)?|pick(s)?|run(s)?|observe(s)?|watch(es)?|see(s)?|receive(s)?|get(s)?|execute(s)?|fire(s)?|complete(s)?|ask(s)?|request(s)?|land(s)?|trigger(s)?|invoke(s)?|edit(s)?|commit(s)?'
    if ! printf '%s' "$text" | grep -qiE "($allowed)"; then
        echo "Error: --headline-mechanic must describe an observable action." >&2
        echo "  Include a verb like: dispatches, runs, picks, sees, observes, receives, executes." >&2
        echo "  Got: \"$text\"" >&2
        return 1
    fi
    local substrate='infrastructure|groundwork|substrate|metadata capture|governance hook|audit page|framework path|the framework (populates|renders|captures|logs|tracks|warns|stores)'
    local has_substrate=0 has_user=0
    printf '%s' "$text" | grep -qiE "$substrate" && has_substrate=1
    printf '%s' "$text" | grep -qiE '(user|human|agent|developer|operator|caller|they|their)' && has_user=1
    if [ "$has_substrate" = "1" ] && [ "$has_user" = "0" ]; then
        echo "Error: --headline-mechanic appears to describe substrate, not a user-observable mechanic." >&2
        echo "  A real headline mechanic names WHO observes WHAT — not what the framework does internally." >&2
        return 1
    fi
    return 0
}

# T-1668 §ACD Layer B — demo path validation.
_arc_validate_demo_path() {
    local demo="$1" arc_id="$2" arc_yaml="$3"
    [ -f "$demo" ] || { echo "Error: --demo path '$demo' does not exist." >&2; return 1; }
    local size
    size=$(wc -c < "$demo" 2>/dev/null || echo 0)
    if [ "$size" -lt 256 ]; then
        echo "Error: --demo file '$demo' is too small ($size bytes; need ≥256)." >&2
        echo "  This gate exists to prevent trivial bypass with hand-typed placeholder files." >&2
        return 1
    fi
    case "$demo" in
        *.json|*.jsonl|*.yaml|*.yml|*.md|*.cast|*.mp4|*.log|*.txt|*.html|*.png|*.jpg|*.jpeg|*.gif|*.svg|*.webm) ;;
        *)
            echo "Error: --demo extension not in evidence allowlist." >&2
            echo "  Allowed: .json .jsonl .yaml .yml .md .cast .mp4 .log .txt .html .png .jpg .jpeg .gif .svg .webm" >&2
            return 1 ;;
    esac
    case "$demo" in
        *.json|*.jsonl|*.yaml|*.yml|*.md|*.log|*.txt|*.html|*.cast)
            if grep -qE "(${arc_id}|T-[0-9]+)" "$demo" 2>/dev/null; then
                local matched=0
                if grep -qE "${arc_id}" "$demo" 2>/dev/null; then matched=1; fi
                if [ "$matched" = "0" ]; then
                    while IFS= read -r tid; do
                        [ -z "$tid" ] && continue
                        grep -qE "${tid}" "$demo" 2>/dev/null && { matched=1; break; }
                    done < <(grep -oE 'T-[0-9]+' "$arc_yaml" 2>/dev/null | sort -u)
                fi
                if [ "$matched" = "0" ]; then
                    echo "Error: --demo file '$demo' references task IDs but none belong to arc '${arc_id}'." >&2
                    return 1
                fi
            else
                echo "Error: --demo file '$demo' does not reference arc id '${arc_id}' or any task id." >&2
                echo "  Wire-level evidence must be traceable to this arc." >&2
                return 1
            fi
            ;;
    esac
    return 0
}

# T-5522: if URL is this project's Watchtower `/file/<path>` page, print the
# repo-relative path it serves and return 0; otherwise return 1. "This project's"
# means the URL's port is one _watchtower_own_ports names (no network probe).
# The page wraps the file in ~40KB of CSS, so the URL body is the wrong thing to
# judge — the file it shows is the evidence.
_arc_demo_url_local_path() {
    local url="$1" rest hostport port path
    case "$url" in
        http://*)  rest="${url#http://}" ;;
        https://*) rest="${url#https://}" ;;
        *) return 1 ;;
    esac
    hostport="${rest%%/*}"
    [ "$hostport" = "$rest" ] && return 1
    path="/${rest#*/}"
    path="${path%%#*}"; path="${path%%\?*}"
    case "$path" in /file/?*) ;; *) return 1 ;; esac
    case "$hostport" in
        *:*) port="${hostport##*:}" ;;
        *) case "$url" in https://*) port=443 ;; *) port=80 ;; esac ;;
    esac
    case "$port" in ''|*[!0-9]*) return 1 ;; esac
    if ! declare -F _watchtower_own_ports >/dev/null 2>&1; then
        # shellcheck source=lib/watchtower.sh
        source "${FRAMEWORK_ROOT:-${PROJECT_ROOT:-.}}/lib/watchtower.sh" 2>/dev/null || return 1
    fi
    local own
    own=$(_watchtower_own_ports)
    grep -qx "$port" <<<"$own" || return 1
    path="${path#/file/}"
    # Percent-decoding, as Flask does before routing (%20 → space).
    path=$(printf '%b' "${path//%/\\x}")
    # Same refusals as the /file/ route: no traversal, no absolute path.
    case "$path" in ''|/*|*..*) return 1 ;; esac
    printf '%s\n' "$path"
}

_arc_validate_demo_url() {
    local url="$1" arc_id="$2" arc_yaml="${3:-}"
    local local_path
    if local_path=$(_arc_demo_url_local_path "$url"); then
        echo "  --demo URL is this project's Watchtower /file/ page: validating ${local_path}" >&2
        _arc_validate_demo_path "${PROJECT_ROOT:-.}/${local_path}" "$arc_id" "$arc_yaml"
        return $?
    fi
    if ! command -v curl >/dev/null 2>&1; then
        echo "Error: curl required to validate --demo URL." >&2
        return 1
    fi
    local code
    code=$(curl -s -o /dev/null -w "%{http_code}" -m 5 -L -I "$url" 2>/dev/null || echo "000")
    case "$code" in
        2*) ;;
        *) echo "Error: --demo URL '$url' returned HTTP $code (need 2xx)." >&2; return 1 ;;
    esac
    # T-5522: search the whole page (up to 8MB), not a prefix. A here-string,
    # not a pipe: grep -q exiting early must not SIGPIPE the producer (L-387).
    local body
    body=$(curl -s -m 10 -L --max-filesize 8388608 "$url" 2>/dev/null || true)
    if ! grep -qE "${arc_id}" <<<"$body"; then
        echo "Error: --demo URL '$url' body does not reference arc id '${arc_id}'." >&2
        echo "  If the evidence is a file in this repo, pass its path instead (e.g. docs/reports/...)." >&2
        return 1
    fi
    return 0
}

_arc_log_bypass() {
    local arc_id="$1" reason="$2" justification="$3"
    local logf="$PROJECT_ROOT/.context/audits/arc-bypass.jsonl"
    mkdir -p "$(dirname "$logf")"
    local now
    now="$(_arc_now)"
    printf '{"arc":"%s","ts":"%s","reason":"%s","justification":%s}\n' \
        "$arc_id" "$now" "$reason" "$(printf '%s' "$justification" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')" \
        >> "$logf"
}

# Membership-scan helpers. T-1914 consolidation: these three private wrappers
# delegate to the canonical helpers in `lib/arc_membership.sh` (sourced at
# script load via _arc_source_membership_lib). The inline implementations
# previously here drifted from the canonical helper (T-1913 had to patch
# both sides for the slug↔NNN union fix) — that's the L-397 silent-corpus
# pattern one layer deeper (equivalence-logic-inside-canonical-vs-inline).
# Names preserved (`_arc_*`) so existing call sites at lines 561, 601, 965,
# 972 keep working unchanged.
_arc_tasks_with_tag() { arc_tasks_with_tag "$@"; }
_arc_tasks_with_arc_id() { arc_tasks_with_arc_id "$@"; }
_arc_tasks_for() { arc_tasks_for "$@"; }

# ─── verbs ──────────────────────────────────────────────────────────────────

arc_create() {
    local id="" name="" anchor="" description="" headline_mechanic="" start_now=0
    while [ $# -gt 0 ]; do
        case "$1" in
            --name) name="$2"; shift 2;;
            --anchor) anchor="$2"; shift 2;;
            --description) description="$2"; shift 2;;
            --headline-mechanic) headline_mechanic="$2"; shift 2;;
            --start) start_now=1; shift;;
            -*) echo "Unknown flag: $1" >&2; return 2;;
            *) [ -z "$id" ] && id="$1" || { echo "Unexpected arg: $1" >&2; return 2; }; shift;;
        esac
    done

    [ -n "$id" ]   || { echo "Usage: fw arc create <arc-id> --name \"...\" --headline-mechanic \"...\" [--anchor T-XXXX]" >&2; return 2; }
    [ -n "$name" ] || { echo "Error: --name is required" >&2; return 2; }
    _arc_validate_id "$id" || return 2
    # T-1668 §ACD Layer A: refuse without a user-observable headline mechanic.
    if [ -z "$headline_mechanic" ]; then
        echo "Error: --headline-mechanic is required (§ACD/G-062)." >&2
        echo "  Describe the user-observable deliverable in one sentence:" >&2
        echo "    $(_emit_user_command "arc create $id --name \"$name\"") \\" >&2
        echo "      --headline-mechanic \"<who> <does what> <observes what user-visible result>\"" >&2
        echo "  Example: \"agent dispatches a task without --model → orchestrator picks based on task_type and history → user watches the decision on /orchestrator\"" >&2
        return 2
    fi
    _arc_validate_headline_mechanic "$headline_mechanic" || return 2
    _arc_ensure_dir

    if _arc_exists "$id"; then
        echo "Error: arc '$id' already exists at $(_arc_path "$id")" >&2
        return 1
    fi

    local now
    now="$(_arc_now)"

    # T-1848: allocate next sequential arc-NNN. D-Immutability: never reused.
    local arc_numeric_id
    arc_numeric_id="$(_arc_next_numeric_id)"

    # T-1816: yaml-safe-quote all free-text string fields. Origin: dispatch-safety
    # arc shipped with `name: Dispatch safety: Worker uncertainty handling` —
    # unquoted colon parsed as a nested mapping, broke Watchtower /arcs/dispatch-safety.
    # Quote name, description, headline_mechanic via yaml.safe_dump (handles colons,
    # arrows, quotes, hash marks). Anchor stays bare (validated as a task ID).
    local name_yaml desc_yaml hm_yaml
    name_yaml=$(printf '%s' "$name" | python3 -c 'import yaml,sys; print(yaml.safe_dump(sys.stdin.read().rstrip("\n"), default_style=chr(34)).rstrip())')
    desc_yaml=$(printf '%s' "$description" | python3 -c 'import yaml,sys; print(yaml.safe_dump(sys.stdin.read().rstrip("\n"), default_style=chr(34)).rstrip())')
    hm_yaml=$(printf '%s' "$headline_mechanic" | python3 -c 'import yaml,sys; print(yaml.safe_dump(sys.stdin.read().rstrip("\n"), default_style=chr(34)).rstrip())')

    # T-1851: constituent_tasks: field deprecated. Source-of-truth for arc
    # membership is task-side arc_id: (T-1849). Legacy arcs created before
    # 2026-05-16 retain their entries untouched (D-Immutability). Readers
    # (web/blueprints/arcs.py, agents/audit/audit.sh) already merge
    # arc_id/tag scan with legacy constituent_tasks via .get(..., []).
    # T-1852: new arcs are born `draft` by default. Use `fw arc start <slug>` to
    # transition to `in-progress` once the arc is ready to actively work.
    # --start flag (T-1852 counter-proposal): one-step convenience for the
    # "scaffold + immediately work" case — writes status: in-progress directly.
    local initial_status="draft"
    [ "$start_now" = "1" ] && initial_status="in-progress"

    cat > "$(_arc_path "$id")" <<YAML
id: ${arc_numeric_id}
slug: ${id}
name: ${name_yaml}
description: ${desc_yaml}
status: ${initial_status}
anchor_task: ${anchor}
# close_task: T-XXX  # T-3843: the arc's close-out task. Its ## Recommendation (CLOSE|KEEP-OPEN,
#                    # Rationale, Evidence) is the close recommendation on /arcs/<slug>/close and
#                    # gates fw arc review; anchor_task is the fallback when unset.
headline_mechanic: ${hm_yaml}
demo_evidence: null
created: ${now}
closed_at: null
decision: null
# T-1918 (arc-006, value-prioritisation): BVP scoring fields. Semantics in
# docs/reports/T-1915-bvp-inception.md §4 (D7-reframe) and §7 (M2).
bvp_scores: {}
scoped_drivers: []           # max 3, weight ≤6 each (M2). Approved by fw arc approve-driver (T-1926).
proposed_scoped_drivers: []  # uncapped persistence (D7-reframe). Estimator may write here freely.
YAML

    echo "Created arc '${id}' (${arc_numeric_id}) → $(_arc_path "$id")"
    [ -n "$anchor" ] && echo "  anchor: ${anchor}"
    echo "  headline_mechanic: ${headline_mechanic}"
    if [ "$start_now" = "1" ]; then
        echo "  status: in-progress (created with --start)"
    else
        echo "  status: draft (use: $(_emit_user_command "arc start ${id}")  to begin)"
    fi
    return 0
}

# T-1852: state transition — draft → in-progress.
arc_start() {
    local id="${1:-}"
    [ -n "$id" ] || { echo "Usage: fw arc start <arc-id>" >&2; return 2; }
    id="$(_arc_normalize_input "$id")"
    _arc_validate_id "$id" || return 2
    _arc_exists "$id" || { echo "Error: arc '$id' not found" >&2; return 1; }
    _arc_require_status "$id" "start" "draft" || return 1

    local f
    f="$(_arc_path "$id")"
    # In-place status flip. D-Immutability: file stays, only status: line edits.
    python3 - "$f" <<'PY'
import re, sys
fn = sys.argv[1]
text = open(fn).read()
new = re.sub(r'^status:\s*draft\s*$', 'status: in-progress', text, count=1, flags=re.MULTILINE)
if new == text:
    print("Error: status: draft line not found", file=sys.stderr)
    sys.exit(1)
open(fn, "w").write(new)
PY
    echo "Arc '$id' started: draft → in-progress"
    return 0
}

arc_focus() {
    local id="${1:-}"
    [ -n "$id" ] || { echo "Usage: fw arc focus <arc-id> | --clear" >&2; return 2; }

    _arc_ensure_dir

    if [ "$id" = "--clear" ] || [ "$id" = "none" ]; then
        cat > "$ARC_FOCUS_FILE" <<YAML
# Arc focus (T-1661). Set via 'fw arc focus <arc-id>'.
current_arc: null
focused_at: null
YAML
        echo "Arc focus cleared."
        return 0
    fi

    # T-1848: accept slug or arc-NNN; normalize to canonical slug for storage.
    id="$(_arc_normalize_input "$id")"

    _arc_validate_id "$id" || return 2

    if ! _arc_exists "$id"; then
        echo "Error: arc '$id' not found. Create it with: $(_emit_user_command "arc create $id --name \"...\"")" >&2
        return 1
    fi

    cat > "$ARC_FOCUS_FILE" <<YAML
# Arc focus (T-1661). Set via 'fw arc focus <arc-id>'.
current_arc: ${id}
focused_at: $(_arc_now)
YAML
    echo "Arc focus → ${id}"
}

arc_list() {
    _arc_ensure_dir
    local current
    current="$(_arc_current_focus)"

    if [ ! -d "$ARCS_DIR" ] || ! ls "$ARCS_DIR"/*.yaml >/dev/null 2>&1; then
        echo "No arcs registered. Create one with: $(_emit_user_command "arc create <id> --name \"...\"")"
        return 0
    fi

    printf "%-2s %-30s %-12s %-7s %s\n" "" "ID" "STATUS" "TASKS" "NAME"
    printf "%-2s %-30s %-12s %-7s %s\n" "" "----" "------" "-----" "----"
    for f in "$ARCS_DIR"/*.yaml; do
        local id slug status name task_count marker
        id=$(awk -F': ' '/^id:/ {print $2; exit}' "$f")
        # T-1848: slug is the tag namespace; arc-NNN is the display id.
        slug=$(awk -F': ' '/^slug:/ {print $2; exit}' "$f")
        [ -z "$slug" ] && slug="$(basename "$f" .yaml)"
        status=$(_arc_status_from_file "$f")   # T-2968: was printing the inline comment too
        name=$(awk -F': ' '/^name:/ {sub(/^name: /,""); print; exit}' "$f")
        task_count=$(_arc_tasks_for "${slug}" | wc -l | tr -d ' ')
        marker="  "
        if [ "$id" = "$current" ] || [ "$slug" = "$current" ]; then marker=" *"; fi
        printf "%-2s %-30s %-12s %-7s %s\n" "$marker" "$id" "$status" "$task_count" "$name"
    done
    [ -n "$current" ] && echo "" && echo "(* = focused arc)"
    return 0
}

arc_show() {
    local id="${1:-}"
    [ -n "$id" ] || { echo "Usage: fw arc show <arc-id>" >&2; return 2; }
    # T-1848: accept slug or arc-NNN.
    id="$(_arc_normalize_input "$id")"
    _arc_validate_id "$id" || return 2
    _arc_exists "$id" || { echo "Error: arc '$id' not found" >&2; return 1; }

    local f current
    f="$(_arc_path "$id")"
    current="$(_arc_current_focus)"

    cat "$f"
    echo ""
    # T-5251: owner role / journal state, read the same way 'fw arc owner' writes it.
    PROJECT_ROOT="$PROJECT_ROOT" python3 "${_ARC_LIB_DIR}/arc_owner.py" state "$id" 2>/dev/null || true
    # T-5252: today's wake count against the arc's daily wake limit (owner on only).
    PROJECT_ROOT="$PROJECT_ROOT" python3 "${_ARC_LIB_DIR}/arc_wake.py" today "$id" 2>/dev/null || true
    # T-5253: consequential decisions waiting for approval (silent when the arc keeps no journal).
    PROJECT_ROOT="$PROJECT_ROOT" python3 "${_ARC_LIB_DIR}/arc_journal.py" pending "$id" 2>/dev/null \
        | grep -v "no consequential decision is waiting" || true
    echo ""
    echo "─── Tasks tagged arc:${id} ───"
    local found=0
    while IFS= read -r tid; do
        if [ -z "$tid" ]; then continue; fi
        found=1
        # find task file & extract status/horizon
        local tf
        tf=$({ ls "$PROJECT_ROOT"/.tasks/{active,completed}/"$tid"-*.md 2>/dev/null || true; } | head -1)
        if [ -n "$tf" ]; then
            local s h n
            s=$(awk -F': ' '/^status:/ {print $2; exit}' "$tf")
            h=$(awk -F': ' '/^horizon:/ {print $2; exit}' "$tf")
            n=$(awk -F': ' '/^name:/ {sub(/^name: /,""); gsub(/^"/,""); gsub(/"$/,""); print; exit}' "$tf")
            printf "  %s [%s/%s]  %s\n" "$tid" "${s:-?}" "${h:-?}" "${n:-?}"
        else
            printf "  %s (file not found)\n" "$tid"
        fi
    done < <(_arc_tasks_for "${id}")
    [ "$found" -eq 0 ] && echo "  (no tasks yet — set 'arc_id: $id' on a task's frontmatter)"

    [ "$id" = "$current" ] && echo "" && echo "[FOCUSED]"
    return 0
}

arc_tag() {
    local id="${1:-}" tid="${2:-}"
    [ -n "$id" ] && [ -n "$tid" ] || { echo "Usage: fw arc tag <arc-id> T-XXXX" >&2; return 2; }
    # T-1848: accept slug or arc-NNN; tag uses slug namespace (T-NEW-3 will switch).
    id="$(_arc_normalize_input "$id")"
    _arc_validate_id "$id" || return 2
    _arc_exists "$id" || { echo "Error: arc '$id' not found" >&2; return 1; }

    if ! [[ "$tid" =~ ^T-[0-9]+$ ]]; then
        echo "Error: task id must look like T-NNNN. Got: '$tid'" >&2
        return 2
    fi

    local tf
    # Brace expansion lets ls find the task file in either active/ or completed/.
    # Earlier `ls A || ls B` form was buggy: `ls | head` always exits 0.
    tf=$({ ls "$PROJECT_ROOT"/.tasks/{active,completed}/"$tid"-*.md 2>/dev/null || true; } | head -1)
    [ -n "$tf" ] || { echo "Error: task $tid not found in .tasks/{active,completed}/" >&2; return 1; }

    # 0. Canonical write: task-side arc_id: (T-1849). Checked/written BEFORE the
    # legacy tag/constituent_tasks writes below so a conflict aborts atomically —
    # `fw arc tag` previously wrote only the deprecated `arc:<slug>` tag form and
    # never this field, despite the neighbouring comment naming arc_id: as the
    # source of truth (832 T-467 / T-2955).
    local existing_arc_id
    existing_arc_id="$(python3 - "$tf" <<'PY'
import re, sys
fn = sys.argv[1]
text = open(fn).read()
try:
    fm_end = text.index("\n---", 4)
except ValueError:
    fm_end = len(text)
head = text[:fm_end]
m = re.search(r'^arc_id:\s*(\S.*?)\s*$', head, re.MULTILINE)
v = m.group(1).strip() if m else ""
if v[:1] in ('"', "'"):
    e = v.find(v[0], 1)
    v = v[1:e] if e != -1 else v[1:]
else:  # T-3577: an unquoted trailing ' # comment' is not part of the value
    v = re.sub(r"(^|\s+)#.*$", "", v).strip()
print(v)
PY
)"
    if [ -n "$existing_arc_id" ]; then
        local existing_norm
        existing_norm="$(_arc_normalize_input "$existing_arc_id")"
        if [ "$existing_norm" = "$id" ]; then
            echo "Task $tid already has arc_id: ${existing_arc_id} — skipping arc_id write"
        else
            echo "Error: task $tid already has arc_id: ${existing_arc_id} (normalizes to '${existing_norm}'); refusing to overwrite with '${id}'. A task's arc_id: is a single-arc reference (T-1849) — resolve the conflict manually before tagging into a different arc." >&2
            return 1
        fi
    else
        python3 - "$tf" "$id" <<'PY'
import re, sys
fn, new_id = sys.argv[1], sys.argv[2]
text = open(fn).read()
try:
    fm_end = text.index("\n---", 4)
except ValueError:
    fm_end = len(text)
head, tail = text[:fm_end], text[fm_end:]
cm = re.search(r'^#\s*arc_id:', head, re.MULTILINE)
if cm:
    head = head[:cm.start()] + f"arc_id: {new_id}\n" + head[cm.start():]
else:
    rm = re.search(r'^related_tasks:.*$', head, re.MULTILINE)
    if rm:
        head = head[:rm.end()] + f"\narc_id: {new_id}" + head[rm.end():]
    else:
        head = head.replace("---\n", f"---\narc_id: {new_id}\n", 1)
open(fn, "w").write(head + tail)
PY
        echo "Set arc_id: ${id} on task $tid"
    fi

    local arc_tag="arc:${id}"

    # 1. Add tag to task file (idempotent).
    if grep -qE "^tags:.*${arc_tag}" "$tf"; then
        echo "Task $tid already has tag $arc_tag — skipping task edit"
    else
        # update-task.sh handles the tag append safely
        if [ -x "${FRAMEWORK_ROOT:-$PROJECT_ROOT}/agents/task-create/update-task.sh" ]; then
            (cd "$PROJECT_ROOT" && "${FRAMEWORK_ROOT:-$PROJECT_ROOT}/agents/task-create/update-task.sh" "$tid" --add-tag "$arc_tag" >/dev/null) \
                || { echo "Error: update-task.sh failed adding tag" >&2; return 1; }
        else
            python3 - "$tf" "$arc_tag" <<'PY'
import re, sys
fn, tag = sys.argv[1], sys.argv[2]
text = open(fn).read()
m = re.search(r'^(tags:\s*)(\[.*?\]|\S.*?)$', text, re.MULTILINE)
if m:
    cur = m.group(2).strip()
    if cur.startswith("["):
        new = cur.rstrip("]").rstrip() + (f', "{tag}"]' if cur != "[]" else f'"{tag}"]')
    else:
        new = f"[{cur}, \"{tag}\"]"
    text = text[:m.start(2)] + new + text[m.end(2):]
else:
    # insert after frontmatter line `---` open
    text = text.replace("---\n", f"---\ntags: [\"{tag}\"]\n", 1)
open(fn, "w").write(text)
PY
        fi
        echo "Tagged task $tid with $arc_tag"
    fi

    # 1.5. Set canonical arc_id: on task frontmatter (T-2955, 832 T-467).
    # The tag write above (arc:<slug>) is the legacy form; task-side arc_id:
    # is the actual source-of-truth per T-1849. `fw arc tag` used to write
    # only the deprecated form, leaving arc_id: unset — silently correct
    # (fw arc show unions both forms) but drifted from its own documented
    # canonical field. Never overwrites a DIFFERENT existing arc_id: — a
    # task belongs to one arc at a time, and a mismatch is a reassignment
    # decision this command should surface, not make silently.
    python3 - "$tf" "$id" <<'PY'
import re, sys
fn, arc_id = sys.argv[1], sys.argv[2]
text = open(fn).read()
m = re.search(r'^arc_id:[ \t]*(.*)$', text, re.MULTILINE)
if m:
    cur = m.group(1).strip()
    if cur[:1] in ('"', "'"):
        _e = cur.find(cur[0], 1)
        cur = cur[1:_e] if _e != -1 else cur[1:]
    else:  # T-3577: drop an unquoted trailing ' # comment'
        cur = re.sub(r"(^|\s+)#.*$", "", cur).strip()
    if cur == arc_id:
        print(f"Task already has arc_id: {arc_id} — skipping")
    elif cur:
        print(f"WARNING: task already has arc_id: {cur} (differs from '{arc_id}') "
              f"— not overwriting. A task belongs to one arc at a time (T-1849); "
              f"edit arc_id: by hand if reassignment is intended.")
    else:
        text = text[:m.start(1)] + arc_id + text[m.end(1):]
        open(fn, "w").write(text)
        print(f"Set arc_id: {arc_id} on task frontmatter")
else:
    m2 = re.search(r'^(related_tasks:.*)$', text, re.MULTILINE)
    if m2:
        text = text[:m2.end(1)] + f"\narc_id: {arc_id}" + text[m2.end(1):]
    else:
        text = text.replace("---\n", f"---\narc_id: {arc_id}\n", 1)
    open(fn, "w").write(text)
    print(f"Set arc_id: {arc_id} on task frontmatter")
PY

    # 2. Append to arc's constituent_tasks (idempotent).
    # T-1851: field deprecated for new arcs (post-2026-05-16). When the field
    # is absent, the Python heredoc below returns early via `if not m: sys.exit(0)`
    # — silent no-op for new arcs, continued maintenance for legacy arcs.
    # Canonical source-of-truth is task-side arc_id: (T-1849).
    local arc_file
    arc_file="$(_arc_path "$id")"
    python3 - "$arc_file" "$tid" <<'PY'
import re, sys
fn, tid = sys.argv[1], sys.argv[2]
text = open(fn).read()
m = re.search(r'^constituent_tasks:\s*(\[.*?\])\s*$', text, re.MULTILINE)
if not m:
    sys.exit(0)
cur = m.group(1).strip()
inner = cur[1:-1].strip()
items = [s.strip().strip('"').strip("'") for s in inner.split(",") if s.strip()]
if tid in items:
    sys.exit(0)
items.append(tid)
new = "[" + ", ".join(f'"{x}"' for x in items) + "]"
text = text[:m.start(1)] + new + text[m.end(1):]
open(fn, "w").write(text)
print(f"Added {tid} to arc constituents")
PY
    return 0
}

arc_close() {
    local id="" decision="" demo="" justification=""
    local i_am_human=false from_watchtower=false
    while [ $# -gt 0 ]; do
        case "$1" in
            --decision) decision="$2"; shift 2;;
            --demo) demo="$2"; shift 2;;
            --justification) justification="$2"; shift 2;;
            --i-am-human) i_am_human=true; shift;;
            --from-watchtower) from_watchtower=true; shift;;
            *) [ -z "$id" ] && id="$1" || { echo "Unexpected arg: $1" >&2; return 2; }; shift;;
        esac
    done
    [ -n "$id" ] || { echo "Usage: fw arc close <arc-id> --demo <path|url|none> [--justification \"...\"] [--decision \"...\"]" >&2; return 2; }
    # T-1848: accept slug or arc-NNN; downstream paths use canonical slug.
    id="$(_arc_normalize_input "$id")"
    _arc_validate_id "$id" || return 2
    _arc_exists "$id" || { echo "Error: arc '$id' not found" >&2; return 1; }

    # T-1852 state-machine guard: only `in-progress` arcs can be closed.
    # draft → closed is REFUSED — start the arc first (or abandon it via
    # fw arc abandon, T-1854). closed/abandoned arcs cannot be re-closed.
    _arc_require_status "$id" "close" "in-progress" || return 1
    _arc_refuse_standing "$id" "close" || return 1

    # T-1671 §ACD/G-062 Default-to-OPEN agent gate. Mirrors lib/inception.sh
    # do_inception_decide (T-1259/T-1260): closure decisions belong to the
    # human, recorded via Watchtower. Origin: 4th-instance auto-close incident
    # 2026-05-02 on this very arc — see T-1670, docs/reports/T-1670-default-to-open-gate-gap.md.
    #
    # T-3487 introduced FW_REQUIRE_ARC_CLOSE_APPROVAL as an OPT-IN switch, so the
    # refusal was off unless the var was set to 1.
    #
    # T-3508 restores the default to ON and makes the waiver opt-OUT. The switch
    # and its name are kept; only the default moved. Set
    # FW_REQUIRE_ARC_CLOSE_APPROVAL=0 to waive the identity check.
    #
    # WHY, and this is the part not to quietly re-flip: T-3487's authorisation
    # named "BVP and ARC drivers" and this verb is arc CLOSE, a different
    # decision class — the authorising quote itself ended "ask AEF agent". That
    # question was raised and PARKED (T-3487 is still captured/horizon:later),
    # and while it was open a batch-merge worker landed the branch under T-3506 on
    # the premise that it was one of "four independently-reviewed branches"
    # (OBS-547). Branch topology cannot express "deliberately unlanded", so the
    # sweeper could not have known. This default is the conservative position
    # until the operator rules; flipping it back is one line.
    #
    # The refusal this guards was earned over four repeat incidents (T-1670,
    # T-1671), one of them an agent auto-closing arc-003 and needing a revert.
    #
    # Independent of this switch, and unchanged: --demo and
    # --headline-mechanic fire for agent and human callers alike (see
    # arc_create's _arc_validate_headline_mechanic and the --demo validation
    # below — neither reads CLAUDECODE/i_am_human/from_watchtower), so waiving
    # the IDENTITY check never waives the EVIDENCE checks. arc_abandon and
    # arc_approve_driver --none carry the same gate shape at their own call
    # sites and are not touched here.
    if [ "${FW_REQUIRE_ARC_CLOSE_APPROVAL:-1}" != "0" ] && [ "${CLAUDECODE:-}" = "1" ] && [ "$i_am_human" = false ] && [ "$from_watchtower" = false ]; then
        local anchor="" wt_url=""
        anchor=$(awk -F': ' '/^anchor_task:/ {print $2; exit}' "$(_arc_path "$id")" 2>/dev/null | tr -d ' "' || true)
        if command -v fw_config >/dev/null 2>&1; then
            wt_url="$(fw_config WATCHTOWER_URL "" 2>/dev/null || true)"
        fi
        if [ -z "$wt_url" ]; then
            wt_url="$("${FRAMEWORK_ROOT:-$PROJECT_ROOT}/bin/fw" watchtower url 2>/dev/null || true)"
        fi
        echo "Error: agents must not invoke 'fw arc close' directly (§ACD/G-062, T-1671)." >&2
        echo "" >&2
        echo "  You appear to be running inside Claude Code (\$CLAUDECODE=1)." >&2
        echo "  Arc closure carries the same authority weight as inception go/no-go" >&2
        echo "  and belongs to the human (Default-to-OPEN: ≥2 prior pushbacks → OPEN" >&2
        echo "  regardless of new evidence)." >&2
        echo "" >&2
        echo "  Correct flow:" >&2
        if [ -n "$anchor" ]; then
            echo "    1. Agent: $(_emit_user_command "task review ${anchor}")" >&2
        else
            echo "    1. Agent: $(_emit_user_command "task review <arc-anchor-task>")" >&2
        fi
        echo "    2. Human: open the Watchtower URL, review the demo evidence," >&2
        echo "       run '$(_emit_user_command "arc close ${id} --demo <path> --decision \"...\"")'" >&2
        echo "" >&2
        if [ -n "$wt_url" ]; then echo "  Arc detail: ${wt_url}/arcs/${id}" >&2; else echo "  No Watchtower reachable for this project (start one with: $(_emit_user_command "serve"))." >&2; fi
        echo "" >&2
        echo "  Overrides (mirror T-1259 inception-decide): --i-am-human (human typing" >&2
        echo "  into an agent session, rare); --from-watchtower (Flask backend)." >&2
        echo "  See CLAUDE.md §Arc Completion Discipline." >&2
        return 1
    fi

    local f now
    f="$(_arc_path "$id")"
    now="$(_arc_now)"

    # T-3487: WHO/BY-WHAT-AUTHORITY provenance. Arc frontmatter previously
    # recorded no who/how field at all for closure (only status/closed_at/
    # decision/demo_evidence) — with the identity gate now opt-in, this is the
    # only remaining record of which of the three legal paths a close took.
    local closed_via
    if [ "$from_watchtower" = true ]; then
        closed_via="watchtower"
    elif [ "$i_am_human" = true ]; then
        closed_via="human"
    elif [ "${CLAUDECODE:-}" = "1" ]; then
        closed_via="agent"
    else
        closed_via="human"
    fi

    # T-1668 §ACD Layer B: refuse without --demo.
    if [ -z "$demo" ]; then
        echo "Error: --demo is required to close an arc (§ACD/G-062)." >&2
        echo "  Provide wire-level evidence the headline mechanic fired:" >&2
        echo "    $(_emit_user_command "arc close $id --demo <path-to-meta.json|stream-json|screencast> --decision \"...\"")" >&2
        echo "    $(_emit_user_command "arc close $id --demo <https://watchtower-url-showing-mechanic-state> --decision \"...\"")" >&2
        echo "  Or — if this arc has no runtime mechanic — bypass with explicit justification:" >&2
        echo "    $(_emit_user_command "arc close $id --demo none --justification \"<≥30 chars explaining why no demo applies>\" --decision \"...\"")" >&2
        if grep -q "^headline_mechanic:" "$f" 2>/dev/null; then
            echo "  Headline mechanic for this arc:" >&2
            grep "^headline_mechanic:" "$f" | sed 's/^/    /' >&2
        fi
        return 2
    fi
    if [ "$demo" = "none" ]; then
        if [ -z "$justification" ] || [ "${#justification}" -lt 30 ]; then
            echo "Error: --demo none requires --justification \"<≥30 chars>\"." >&2
            return 2
        fi
        _arc_log_bypass "$id" "no-runtime-mechanic" "$justification"
        echo "Logged --demo none bypass to .context/audits/arc-bypass.jsonl"
    else
        case "$demo" in
            http://*|https://*) _arc_validate_demo_url "$demo" "$id" "$f" || return 1 ;;
            *)                  _arc_validate_demo_path "$demo" "$id" "$f" || return 1 ;;
        esac
    fi

    python3 - "$f" "$now" "$decision" "$demo" "$closed_via" <<'PY'
import json, re, sys
fn, now, decision, demo, closed_via = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
text = open(fn).read()
text = re.sub(r'^status:.*$', 'status: closed', text, count=1, flags=re.MULTILINE)
text = re.sub(r'^closed_at:.*$', f'closed_at: {now}', text, count=1, flags=re.MULTILINE)
if decision:
    # T-3841: a JSON string is a valid YAML double-quoted scalar, so `"`, `\` and
    # newlines round-trip; the lambda keeps re.sub from reading `\` in the value
    # as a group reference; an arc without a `decision:` line gets one appended
    # instead of the decision being dropped.
    line = f'decision: {json.dumps(decision, ensure_ascii=False)}'
    if re.search(r'^decision:', text, re.MULTILINE):
        text = re.sub(r'^decision:.*$', lambda _m: line, text, count=1, flags=re.MULTILINE)
    else:
        text = text.rstrip("\n") + f'\n{line}\n'
safe_demo = demo.replace('"', '\\"')
if re.search(r'^demo_evidence:', text, re.MULTILINE):
    text = re.sub(r'^demo_evidence:.*$', f'demo_evidence: "{safe_demo}"', text, count=1, flags=re.MULTILINE)
else:
    text = text.rstrip("\n") + f'\ndemo_evidence: "{safe_demo}"\n'
if re.search(r'^closed_via:', text, re.MULTILINE):
    text = re.sub(r'^closed_via:.*$', f'closed_via: {closed_via}', text, count=1, flags=re.MULTILINE)
else:
    text = text.rstrip("\n") + f'\nclosed_via: {closed_via}\n'
open(fn, "w").write(text)
PY
    echo "Closed arc '${id}' at ${now}${decision:+ — ${decision}}"
    echo "  demo_evidence: ${demo}"
    echo "  closed_via: ${closed_via}"

    local current
    current="$(_arc_current_focus)"
    if [ "$current" = "$id" ]; then
        arc_focus --clear
    fi
    return 0
}

# T-1854 (T-NEW-6): abandon an arc that is no longer being pursued.
# Allowed source states: draft, in-progress (rejected from closed, abandoned).
# Refuses without --reason (≥30 chars). Refuses under $CLAUDECODE=1 unless
# --i-am-human or --from-watchtower (T-1671 agent-gate copy-paste from arc_close).
# Appends to .context/audits/arc-abandon.jsonl (separate from arc-bypass.jsonl).
# D-Immutability: arc YAML stays in .context/arcs/, never moved or deleted.
arc_abandon() {
    local id="" reason=""
    local i_am_human=false from_watchtower=false
    while [ $# -gt 0 ]; do
        case "$1" in
            --reason) reason="$2"; shift 2;;
            --i-am-human) i_am_human=true; shift;;
            --from-watchtower) from_watchtower=true; shift;;
            *) [ -z "$id" ] && id="$1" || { echo "Unexpected arg: $1" >&2; return 2; }; shift;;
        esac
    done
    [ -n "$id" ] || { echo "Usage: fw arc abandon <arc-id> --reason \"<≥30 chars>\"" >&2; return 2; }
    id="$(_arc_normalize_input "$id")"
    _arc_validate_id "$id" || return 2
    _arc_exists "$id" || { echo "Error: arc '$id' not found" >&2; return 1; }

    # T-1852 state-machine guard: draft and in-progress can be abandoned.
    # closed and abandoned arcs cannot be re-abandoned.
    _arc_require_status "$id" "abandon" "draft" "in-progress" || return 1
    _arc_refuse_standing "$id" "abandon" || return 1

    # T-1671 §ACD/G-062 Default-to-OPEN agent gate. Abandonment is a closure
    # decision — same authority weight as arc_close + inception decide. Mirror
    # the exact gate pattern from arc_close so the override semantics match.
    if [ "${CLAUDECODE:-}" = "1" ] && [ "$i_am_human" = false ] && [ "$from_watchtower" = false ]; then
        local anchor="" wt_url=""
        anchor=$(awk -F': ' '/^anchor_task:/ {print $2; exit}' "$(_arc_path "$id")" 2>/dev/null | tr -d ' "' || true)
        if command -v fw_config >/dev/null 2>&1; then
            wt_url="$(fw_config WATCHTOWER_URL "" 2>/dev/null || true)"
        fi
        if [ -z "$wt_url" ]; then
            wt_url="$("${FRAMEWORK_ROOT:-$PROJECT_ROOT}/bin/fw" watchtower url 2>/dev/null || true)"
        fi
        echo "Error: agents must not invoke 'fw arc abandon' directly (§ACD/G-062, T-1671)." >&2
        echo "" >&2
        echo "  You appear to be running inside Claude Code (\$CLAUDECODE=1)." >&2
        echo "  Arc abandonment carries the same authority weight as arc closure" >&2
        echo "  and belongs to the human (Default-to-OPEN: ≥2 prior pushbacks → OPEN" >&2
        echo "  regardless of new evidence)." >&2
        echo "" >&2
        echo "  Correct flow:" >&2
        if [ -n "$anchor" ]; then
            echo "    1. Agent: $(_emit_user_command "task review ${anchor}")" >&2
        else
            echo "    1. Agent: $(_emit_user_command "task review <arc-anchor-task>")" >&2
        fi
        echo "    2. Human: open the Watchtower URL, review the reasoning," >&2
        echo "       run '$(_emit_user_command "arc abandon ${id} --reason \"...\"")'" >&2
        echo "" >&2
        if [ -n "$wt_url" ]; then echo "  Arc detail: ${wt_url}/arcs/${id}" >&2; else echo "  No Watchtower reachable for this project (start one with: $(_emit_user_command "serve"))." >&2; fi
        echo "" >&2
        echo "  Overrides (mirror T-1259 inception-decide): --i-am-human (human typing" >&2
        echo "  into an agent session, rare); --from-watchtower (Flask backend)." >&2
        echo "  See CLAUDE.md §Arc Completion Discipline." >&2
        return 1
    fi

    # --reason validation. Symmetric to arc_close --justification (≥30 chars).
    if [ -z "$reason" ] || [ "${#reason}" -lt 30 ]; then
        echo "Error: --reason \"<≥30 chars>\" is required." >&2
        echo "  Abandonment is a final-state event — capture WHY in enough detail" >&2
        echo "  that a reader 6 months from now can understand the call:" >&2
        echo "    $(_emit_user_command "arc abandon $id --reason \"<detailed rationale, ≥30 chars>\"")" >&2
        return 2
    fi

    local f now status_at
    f="$(_arc_path "$id")"
    now="$(_arc_now)"
    status_at="$(_arc_get_status "$id")"

    # Append JSONL audit row BEFORE the YAML mutation so a partial-write leaves
    # the audit trail intact even if the python rewrite fails.
    local logf="$PROJECT_ROOT/.context/audits/arc-abandon.jsonl"
    mkdir -p "$(dirname "$logf")"
    printf '{"arc":"%s","ts":"%s","status_at_abandon":"%s","abandonment_reason":%s}\n' \
        "$id" "$now" "$status_at" \
        "$(printf '%s' "$reason" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')" \
        >> "$logf"

    python3 - "$f" "$now" "$reason" <<'PY'
import re, sys
fn, now, reason = sys.argv[1], sys.argv[2], sys.argv[3]
text = open(fn).read()
text = re.sub(r'^status:.*$', 'status: abandoned', text, count=1, flags=re.MULTILINE)

safe_reason = reason.replace('"', '\\"')
# abandoned_at: add if missing, else replace.
if re.search(r'^abandoned_at:', text, re.MULTILINE):
    text = re.sub(r'^abandoned_at:.*$', f'abandoned_at: {now}', text, count=1, flags=re.MULTILINE)
else:
    text = text.rstrip("\n") + f'\nabandoned_at: {now}\n'
# abandonment_reason: same pattern.
if re.search(r'^abandonment_reason:', text, re.MULTILINE):
    text = re.sub(r'^abandonment_reason:.*$', f'abandonment_reason: "{safe_reason}"', text, count=1, flags=re.MULTILINE)
else:
    text = text.rstrip("\n") + f'\nabandonment_reason: "{safe_reason}"\n'
open(fn, "w").write(text)
PY

    echo "Abandoned arc '${id}' at ${now} (was: ${status_at})"
    echo "  reason: ${reason}"
    echo "  audit:  .context/audits/arc-abandon.jsonl"

    local current
    current="$(_arc_current_focus)"
    if [ "$current" = "$id" ]; then
        arc_focus --clear
    fi
    return 0
}

arc_migrate() {
    local id="" anchor=""
    while [ $# -gt 0 ]; do
        case "$1" in
            --anchor) anchor="$2"; shift 2;;
            *) [ -z "$id" ] && id="$1" || { echo "Unexpected arg: $1" >&2; return 2; }; shift;;
        esac
    done
    [ -n "$id" ] || { echo "Usage: fw arc migrate <arc-id> --anchor T-XXXX" >&2; return 2; }
    _arc_validate_id "$id" || return 2
    _arc_exists "$id" || { echo "Error: arc '$id' not found — create first with: $(_emit_user_command "arc create <id>")" >&2; return 1; }

    local seeded=0
    # 1. Pull anchor's related_tasks.
    if [ -n "$anchor" ]; then
        local af
        af=$({ ls "$PROJECT_ROOT"/.tasks/{active,completed}/"$anchor"-*.md 2>/dev/null || true; } | head -1)
        if [ -n "$af" ]; then
            # extract related_tasks list (bare or array form)
            python3 - "$af" <<'PY' | while IFS= read -r related; do
import re, sys
text = open(sys.argv[1]).read()
m = re.search(r'^related_tasks:\s*\[(.*?)\]', text, re.MULTILINE | re.DOTALL)
if m:
    for tid in re.findall(r'T-\d+', m.group(1)):
        print(tid)
PY
                arc_tag "$id" "$related" >/dev/null && seeded=$((seeded+1))
            done
        fi
        # Also tag the anchor itself.
        arc_tag "$id" "$anchor" >/dev/null && seeded=$((seeded+1))
    fi

    # 2. Find tasks with legacy `from-T-XXXX` tag matching anchor.
    if [ -n "$anchor" ]; then
        while IFS= read -r tid; do
            if [ -z "$tid" ]; then continue; fi
            arc_tag "$id" "$tid" >/dev/null && seeded=$((seeded+1))
        done < <(_arc_tasks_with_tag "from-${anchor}")
    fi

    # 3. Already-tagged-with-arc tasks (idempotency check).
    while IFS= read -r tid; do
        if [ -z "$tid" ]; then continue; fi
        arc_tag "$id" "$tid" >/dev/null
    done < <(_arc_tasks_with_tag "arc:${id}")

    echo "Migration complete: $seeded task(s) processed for arc '${id}'"
    return 0
}

arc_help() {
    cat <<EOF
fw arc — Arc system (T-1653 / T-1661)

Verbs:
  create <id> --name "..." --headline-mechanic "..." [--anchor T-XXXX] [--description "..."]
                            Register a new arc. --headline-mechanic is REQUIRED
                            (§ACD/G-062): describes the user-observable deliverable;
                            substrate-only phrasing is refused.
                            T-1852: new arcs are born status: draft. Use 'fw arc start'
                            to transition to in-progress when ready.
  instantiate <template> --param k=v [...] [--dry-run]
                            T-5221: create an arc plus its tasks from a template arc
                            (.context/arcs/templates/<name>.yaml) in one call; tasks go
                            through fw task create-batch (one id reservation).
  start <id>                T-1852: transition draft → in-progress. Refused on any
                            other source state.
  focus <id> | --clear      Set/clear the focused arc (one at a time)
  list                      Show all arcs (* marks focused)
  show <id>                 Detail: metadata + constituent tasks
  tag <id> T-XXXX           Add arc:<id> tag to a task. Legacy: also appends to
                            arc's constituent_tasks: if present (T-1851 deprecation).
                            Source-of-truth is task-side arc_id: (T-1849).
  close <id> --demo <path|url|none> [--justification "..."] [--decision "..."]
                            Mark arc closed. --demo is REQUIRED (§ACD/G-062):
                            wire-level evidence of the headline_mechanic firing.
                            Use 'none' + --justification (≥30 chars) for arcs
                            with no runtime mechanic — bypass is logged.
  review <id>               T-1962: print Watchtower /arcs/<id>/close URL + QR code
                            for human approval. Mirrors 'fw task review T-XXX'.
                            Use this under \$CLAUDECODE=1 (T-1671 §ACD) — agents
                            emit the URL, humans submit the form.
  abandon <id> --reason "<≥30 chars>"
                            T-1854: mark arc abandoned (no longer pursued).
                            Allowed source states: draft, in-progress.
                            Refused under \$CLAUDECODE=1 (T-1671 agent-gate).
                            JSON row appended to .context/audits/arc-abandon.jsonl.
                            D-Immutability: YAML stays, never moved/deleted.
  approve-driver <id> "<name>" [--weight N] [--i-am-human|--from-watchtower]
  approve-driver <id> --none --justification "<≥30 chars>"
                            T-1926: append a scoped driver (cap 3, weight ≤6) or
                            declare none. Refused under \$CLAUDECODE=1 (§ACD, M6).
  judge-driver <id> "<name>"|--all [--json]
                            T-3527: judge a proposed/approved scoped driver
                            against the arc's own goal, wrapping (not
                            replacing) review-driver's static checks.
                            Read-only, no §ACD gate.
  remove-driver <id> "<name>" --rationale "<≥30 chars>" [--i-am-human|--from-watchtower]
  set-scoped-weight <id> "<name>" --weight N --rationale "<≥30 chars>" [--i-am-human|--from-watchtower]
                            T-1977: mutate scoped_drivers[].weight in place.
                            T-1976: remove a named entry from scoped_drivers:.
                            Refuses on unknown names. Symmetric with
                            'fw bvp driver --remove' for arc-scoped drivers.
                            Refused under \$CLAUDECODE=1 (§ACD, M6).
  show-suggestions <id>     T-1926: read-only render of proposed_scoped_drivers:
                            grouped by event timestamp.
  rescore <id>              T-2076: re-run BVP estimator on every active member
                            task of the arc. Auto-fired by approve-driver as a
                            deterministic consequence of authorisation. Only
                            updates bvp_scores_proposed: (sovereignty boundary).
  migrate <id> --anchor T-XXXX
                            Legacy verb: seed constituent_tasks from anchor's
                            related_tasks and legacy from-T-XXXX tags (idempotent).
                            T-1851: prefer task-side arc_id: + 'fw arc tag'.
  owner <id> on [--wake notice|worker] [--decision-review operator|reviewer|either] | off
                            T-5251: switch the arc's owner role on (journal: true
                            plus an owner: block; wake defaults to notice) or off
                            (journal: false; the journal file is kept). Other YAML
                            fields and comments are left as they were.
  journal <id> tried|decided|next|outside [fields]
                            T-5251: append one journal entry (lib/arc_journal.py).
                            tried: --text --result | decided: --text --reason
                            [--consequential] | next: --step --owner [--deadline
                            YYYY-MM-DD] | outside: --text --reason --where.
                            Any kind: --task T-XXXX, --by WHO (default: this
                            agent/session id). Refused unless 'fw arc owner <id> on'.
  approve <id> <entry-id> --words "<operator's words>"
                            T-5253: approve a consequential journal decision
                            (J-<n>, or J@<line> for an older row). Operator-only:
                            refused under \$CLAUDECODE=1 unless --i-am-human (logged).
                            Reviewer route: --dispatch-id <review dispatch> --outcome
                            green, accepted only when the arc's decision_review is
                            reviewer|either and the dispatch is a signed review
                            dispatch. Until approved, the arc is not resumable.
  resume <id>               T-5251: take over an arc. Runs the resumability check,
                            prints the brief (findings, latest decisions, next step
                            with owner and deadline, open member tasks), sets arc
                            focus, and task focus when the next step names an active
                            task. Exit 0 resumable, 1 not. There is no handover verb.
  wake-sweep                T-5252: wake the owner of every opted-in arc whose
                            latest next-step deadline has passed (once per
                            deadline; daily per-arc wake limit). Run by cron.

Examples:
  fw arc create orchestrator-rethink --name "Orchestrator routing rethink" --anchor T-1641 \\
    --headline-mechanic "agent dispatches without --model → orchestrator picks based on task_type → user observes routing on /orchestrator"
  fw arc close orchestrator-rethink --demo docs/reports/T-1643-Q1-wire-evidence.md --decision "shipped"
  fw arc focus orchestrator-rethink
  fw arc tag orchestrator-rethink T-1661
  fw arc list
  fw arc show orchestrator-rethink

Storage:
  .context/arcs/<id>.yaml          — registry
  .context/working/arc-focus.yaml  — focused arc (single)
  Task membership: arc_id: <id> in frontmatter (canonical, T-1849)
                   arc:<id> tag (legacy, pre-T-1850 — still read, not written)

Surfaces:
  - Handover: ## Current Arc section (if focus set)
  - Watchtower /: 'Arcs in flight' section
  - Watchtower /tasks?arc=<id>: filter chip
EOF
}

# T-1962: arc review verb — print Watchtower close-review URL + QR code.
# Mirrors `fw task review T-XXX` shape (T-631/T-634) for arc closure flow.
# Under $CLAUDECODE=1 the agent uses this in place of `fw arc close` (T-1671):
#   agent runs `fw arc review <slug>` → emits clickable URL + QR → human opens
#   /arcs/<slug>/close (T-1911/T-1902) → submits via the §ACD-exempt
#   `--from-watchtower` path which the Flask backend invokes.
# T-3553 (T-3548 Slice B) — check the demo evidence an arc ALREADY carries.
#
# `_arc_validate_demo_path` / `_arc_validate_demo_url` are thorough and have run at
# exactly one moment since T-1668: when the operator types `fw arc close --demo
# <path>`. Nothing ever looked at the `demo_evidence:` already recorded on the arc.
# So an arc could be surfaced close-ready with no demo at all and the first anyone
# heard of it was the close form — live at the time of writing, `readme-first-run`
# passed L1+L2+L3 with `demo_evidence: null`, and 11 of 18 in-progress arcs carry
# null.
#
# This verb is a READER. It validates, it never writes, and it never closes
# anything. The §ACD gates on `fw arc close` are untouched.
#
# Exit codes are the contract, because the caller must be able to tell three things
# apart that a boolean would flatten:
#   0  valid        — recorded, present, ≥256 bytes, allowlisted, traceable to this arc
#   1  invalid      — recorded but fails a rule, OR nothing recorded at all
#   2  indeterminate— a URL, which cannot be judged without the network
#
# `indeterminate` is deliberately NOT `valid`. Surfacing must not depend on a
# network call, and "we could not check" is a different sentence from "it checks
# out" — the same distinction T-3550 drew for a killed push an hour ago.
arc_demo_check() {
    local id="${1:-}"
    [ -n "$id" ] || { echo "Usage: fw arc demo-check <arc-id-or-slug> [--demo <path|url>]" >&2; return 2; }
    shift
    # T-5545: --demo judges a GIVEN demo (the one a close recommendation suggests,
    # which the close page pre-fills) instead of the arc's recorded demo_evidence.
    local given="" given_set=0
    while [ $# -gt 0 ]; do
        case "$1" in
            --demo) given="${2:-}"; given_set=1; shift 2 || shift ;;
            *) echo "Error: unknown option '$1'" >&2
               echo "Usage: fw arc demo-check <arc-id-or-slug> [--demo <path|url>]" >&2; return 2 ;;
        esac
    done
    id="$(_arc_normalize_input "$id")"
    _arc_validate_id "$id" || return 2
    _arc_exists "$id" || { echo "Error: arc '$id' not found" >&2; return 1; }

    local arc_path demo
    arc_path="$(_arc_path "$id")"

    if [ "$given_set" = "1" ]; then
        _arc_demo_check_given "$id" "$arc_path" "$given"
        return $?
    fi
    # Take the value up to the first ` #` comment — several arcs carry a long
    # trailing rationale after the path (continuous-run's is a paragraph).
    demo=$(awk -F'demo_evidence:[[:space:]]*' '/^demo_evidence:[[:space:]]*/ {print $2; exit}' "$arc_path")
    demo="${demo%%  #*}"
    demo="$(printf '%s' "$demo" | sed -e 's/^[[:space:]"]*//' -e 's/[[:space:]"]*$//')"

    if [ -z "$demo" ] || [ "$demo" = "null" ] || [ "$demo" = "~" ]; then
        echo "absent: arc '$id' records no demo_evidence." >&2
        echo "  §ACD (G-062): closure asks whether a captured artefact shows the" >&2
        echo "  headline_mechanic firing. With nothing recorded, that question has" >&2
        echo "  no subject — 'substrate is in place' is not an answer to it." >&2
        return 1
    fi

    case "$demo" in
        http://*|https://*)
            echo "indeterminate: demo_evidence is a URL ($demo)." >&2
            echo "  Validating it needs the network, which this check does not use." >&2
            echo "  Verify at close time: $(_emit_user_command "arc close $id --demo '$demo'")" >&2
            return 2 ;;
    esac

    # Multi-artefact entries are recorded by hand on several arcs, e.g.
    # `parallel-execution-aef`: "agents/.../single-host-parallel-demo.sh (T-2341,
    # exit 0) + docs/reports/T-2371-arc-011-wire-evidence-demo.md".
    #
    # PASS IF ANY CANDIDATE VALIDATES. G-062 asks whether a captured artefact
    # shows the headline_mechanic firing — one that does is enough, and the
    # sentence does not get less true because a second path was listed beside it.
    #
    # Judging only the first token was the first thing I wrote here, and it
    # reported `parallel-execution-aef` invalid: its leading token is a `.sh`,
    # which is not on the evidence allowlist, while the `.md` next to it passes
    # cleanly. That is the check being wrong about a real arc — exactly the false
    # negative this leg exists to remove, rebuilt one level down.
    local cand rc_last=1
    for cand in $(printf '%s' "$demo" | tr '+,' '  '); do
        case "$cand" in
            \(*|*\)|exit|[0-9]*) continue ;;   # prose fragments like "(T-2341," / "0)"
        esac
        case "$cand" in
            */*|*.*) ;;                        # only things shaped like a path
            *) continue ;;
        esac
        if _arc_validate_demo_path "$cand" "$id" "$arc_path" 2>/dev/null; then
            echo "valid: $cand"
            return 0
        fi
        rc_last=1
    done

    # Nothing validated — re-run the first candidate WITHOUT suppressing stderr so
    # the caller sees a real reason rather than a bare exit code.
    local first
    first=$(printf '%s' "$demo" | tr '+,' '  ' | awk '{print $1}')
    _arc_validate_demo_path "$first" "$id" "$arc_path"
    return "${rc_last:-1}"
}

# T-5545: judge one given demo exactly as `fw arc close --demo <value>` would, so a
# demo the gate will refuse is found before the arc is offered to the operator.
# Same exit contract as arc_demo_check: 0 valid, 1 refused, 2 indeterminate.
#   path               → _arc_validate_demo_path, relative to PROJECT_ROOT (the close
#                        page runs `fw arc close` from there)
#   our /file/ URL     → the file it serves (T-5522), no network
#   any other URL      → indeterminate: judging it needs the network
_arc_demo_check_given() {
    local id="$1" arc_path="$2" demo="$3"
    if [ -z "$demo" ]; then
        echo "absent: no demo given." >&2
        return 1
    fi
    local local_path
    case "$demo" in
        http://*|https://*)
            if local_path=$(_arc_demo_url_local_path "$demo"); then
                _arc_validate_demo_path "${PROJECT_ROOT:-.}/${local_path}" "$id" "$arc_path" || return 1
                echo "valid: $demo"
                return 0
            fi
            echo "indeterminate: demo is a URL ($demo); validating it needs the network." >&2
            return 2 ;;
    esac
    local p="$demo"
    case "$p" in /*) ;; *) p="${PROJECT_ROOT:-.}/$p" ;; esac
    # Validate the resolved path, but report errors in the operator's own terms.
    local err
    if err=$(_arc_validate_demo_path "$p" "$id" "$arc_path" 2>&1); then
        echo "valid: $demo"
        return 0
    fi
    printf '%s\n' "${err//$p/$demo}" >&2
    return 1
}

arc_review() {
    local id="${1:-}"
    [ -n "$id" ] || { echo "Usage: fw arc review <arc-id-or-slug>" >&2; return 2; }
    id="$(_arc_normalize_input "$id")"
    _arc_validate_id "$id" || return 2
    _arc_exists "$id" || { echo "Error: arc '$id' not found" >&2; return 1; }

    local arc_path status anchor name
    arc_path="$(_arc_path "$id")"
    status=$(_arc_status_from_file "$arc_path")   # T-2968: was correct only via default field splitting
    anchor=$(awk '/^anchor_task:[[:space:]]/ {print $2; exit}' "$arc_path" | tr -d ' "')
    name=$(awk -F': ' '/^name:[[:space:]]/ {sub(/^[[:space:]"]+/,"",$2); sub(/[[:space:]"]+$/,"",$2); print $2; exit}' "$arc_path")

    # Refuse on terminal states — no closure review needed.
    if [ "$status" = "closed" ] || [ "$status" = "abandoned" ]; then
        echo "Arc '$id' is $status — no close-review URL emitted." >&2
        echo "View arc detail: \$(fw watchtower url)/arcs/$id" >&2
        return 1
    fi

    # T-3843 (055 T-454): no close URL without the agent's close recommendation —
    # the rule `fw task review` already has (T-2421). It is read from the arc's
    # close-out task (`close_task:`), falling back to the anchor, which is usually
    # the arc's first design task. Same parser as the task gate; same bypass.
    local close_task rec_task rec_file="" _f
    close_task=$(awk '/^close_task:[[:space:]]/ {print $2; exit}' "$arc_path" | tr -d ' "')
    case "$close_task" in null|'~') close_task="" ;; esac
    rec_task="${close_task:-$anchor}"
    if [ -n "$rec_task" ]; then
        # A glob loop, not `ls <glob> | head`: with no match that pipeline
        # aborts fw under `set -euo pipefail` (055 T-454).
        for _f in "$PROJECT_ROOT"/.tasks/active/"$rec_task"-*.md "$PROJECT_ROOT"/.tasks/completed/"$rec_task"-*.md; do
            if [ -f "$_f" ]; then rec_file="$_f"; break; fi
        done
    fi
    if ! declare -F audit_inception_recommendation >/dev/null 2>&1; then
        # shellcheck source=lib/task-audit.sh
        source "${FRAMEWORK_ROOT:-${PROJECT_ROOT:-.}}/lib/task-audit.sh" 2>/dev/null || true
    fi
    # T-4320: only CLOSE / KEEP-OPEN is a close verdict. An anchor inception's GO
    # (or NO-GO / DEFER) decided whether to START the arc; accepting it here let
    # that day-one verdict stand in for a close recommendation nobody had filed.
    local rec_verdict=""
    if [ -n "$rec_file" ] && audit_inception_recommendation "$rec_file" 2>/dev/null; then
        rec_verdict=$(awk '
            /^## Recommendation[[:space:]]*$/ { in_rec=1; next }
            in_rec && /^###* / { exit }
            in_rec && /<!--/ { in_c=1 }
            in_rec && !in_c && /^[[:space:]]*[-*]?[[:space:]]*\*\*Recommendation:\*\*/ {
                sub(/^[[:space:]]*[-*]?[[:space:]]*\*\*Recommendation:\*\*[[:space:]]*\**/, "")
                match($0, /^[A-Za-z_-]+/)
                v = toupper(substr($0, RSTART, RLENGTH)); gsub(/_/, "-", v)
                print v; exit
            }
            in_rec && /-->/ { in_c=0 }
        ' "$rec_file")
        rec_verdict="${rec_verdict%-}"
    fi
    local wrong_verdict=""
    case "$rec_verdict" in
        CLOSE|KEEP-OPEN) ;;
        "") ;;
        *) wrong_verdict="$rec_verdict" ;;
    esac
    if [ -z "$rec_file" ] || [ -z "$rec_verdict" ] || [ -n "$wrong_verdict" ]; then
        if [ "${FW_ALLOW_EMPTY_RECOMMENDATION:-}" = "1" ]; then
            if ! declare -F _log_empty_recommendation_bypass >/dev/null 2>&1; then
                # shellcheck source=lib/review.sh
                source "${FRAMEWORK_ROOT:-${PROJECT_ROOT:-.}}/lib/review.sh" 2>/dev/null || true
            fi
            if declare -F _log_empty_recommendation_bypass >/dev/null 2>&1; then
                _log_empty_recommendation_bypass "${rec_task:-$id}" "arc_review" "${rec_file:-$arc_path}"
            fi
            echo "NOTE: arc '$id' has no close recommendation — emitting anyway (FW_ALLOW_EMPTY_RECOMMENDATION=1, logged)." >&2
        else
            echo "BLOCKED: arc '$id' has no close recommendation — no close URL emitted." >&2
            if [ -n "$wrong_verdict" ]; then
                echo "  $rec_task holds **Recommendation:** $wrong_verdict — a decision about starting the arc, not a close verdict (CLOSE or KEEP-OPEN)." >&2
            fi
            if [ -n "$wrong_verdict" ] && [ -z "$close_task" ]; then
                echo "  Agent action: set close_task: T-XXX in $arc_path (the close-out task) and write it there:" >&2
            elif [ -n "$rec_task" ]; then
                local _src="anchor_task"
                [ -n "$close_task" ] && _src="close_task"
                echo "  Write it in the ## Recommendation section of $rec_task ($_src):" >&2
                [ -z "$close_task" ] && echo "  (or set close_task: T-XXX in $arc_path to name the arc's close-out task)" >&2
            else
                echo "  Set close_task: T-XXX in $arc_path (the close-out task) and write it there:" >&2
            fi
            echo "    **Recommendation:** CLOSE | KEEP-OPEN" >&2
            echo "    **Rationale:** why — what shipped, what remains" >&2
            echo "    **Evidence:** the demo (docs/reports/... or URL) and the checks behind it" >&2
            echo "  Bypass (logged Tier-2): cd $(_fw_quote_word "$PROJECT_ROOT") && FW_ALLOW_EMPTY_RECOMMENDATION=1 $(_fw_cmd) arc review $id" >&2
            return 1
        fi
    fi

    # Source Watchtower helper for URL resolution (per-project port, T-885/T-1287/T-1376).
    if ! declare -F _watchtower_url >/dev/null 2>&1; then
        # shellcheck source=lib/watchtower.sh
        source "${FRAMEWORK_ROOT:-${PROJECT_ROOT:-.}}/lib/watchtower.sh" 2>/dev/null || true
    fi
    local base_url review_url
    if declare -F _watchtower_url >/dev/null 2>&1; then
        base_url=$(_watchtower_url "$id" 2>/dev/null || true)
    fi
    if [ -n "$base_url" ]; then review_url="${base_url}/arcs/${id}/close"; else review_url="(no Watchtower reachable for this project — start one with: fw serve)"; fi

    echo ""
    echo "══════════════════════════════════════════"
    echo "  Arc Close Review: $id"
    [ -n "$name" ]   && echo "  Name:   $name"
    [ -n "$status" ] && echo "  Status: $status"
    [ -n "$anchor" ] && echo "  Anchor: $anchor"
    [ -n "$close_task" ] && echo "  Close-out: $close_task"
    echo ""
    echo "  $review_url"
    echo ""

    # QR code (mirrors lib/review.sh emit_review).
    python3 -c "
import sys
try:
    import qrcode
    qr = qrcode.QRCode(border=1, box_size=1)
    qr.add_data('$review_url')
    qr.make()
    qr.print_ascii(invert=True)
except ImportError:
    print('  (install python3-qrcode for QR code)')
" 2>/dev/null

    echo ""
    echo "  Scan QR or open link above to review/approve arc closure."
    echo "  Human submits via the form → fw arc close --from-watchtower (T-1671 §ACD-exempt)."
    echo "══════════════════════════════════════════"
    echo ""
}

# ─── T-5251 (T-5224 slice 2): owner opt-in, journal, resume ────────────────
# The owner role is opt-in per arc (T-5224 IW-3). The logic lives in
# lib/arc_owner.py (YAML edit, brief) and lib/arc_journal.py (journal, check);
# these verbs are thin wrappers so the CLI and any Python caller agree.

# Who writes a journal entry when --by is not given: the sidecar/agent id the
# session runs under, else the session id, else "agent".
_arc_journal_author() {
    if [ -n "${FW_SIDECAR_AGENT_ID:-}" ]; then printf '%s' "$FW_SIDECAR_AGENT_ID"; return; fi
    if [ -n "${FW_AGENT_ID:-}" ]; then printf '%s' "$FW_AGENT_ID"; return; fi
    local sf="${PROJECT_ROOT}/.context/working/session.yaml" sid=""
    [ -f "$sf" ] && sid=$(awk '/^session_id:/ {print $2; exit}' "$sf" | tr -d '"'"'"'')
    printf '%s' "${sid:-agent}"
}

arc_owner() {
    local id="${1:-}" mode="${2:-}"
    if [ -z "$id" ] || [ -z "$mode" ] || [ "$id" = "--help" ] || [ "$id" = "-h" ]; then
        echo "Usage: fw arc owner <arc-id> on [--wake notice|worker] [--decision-review operator|reviewer|either] | off" >&2
        return 2
    fi
    shift 2
    case "$mode" in
        on|off) ;;
        *) echo "Error: fw arc owner: mode must be 'on' or 'off', got '$mode'" >&2; return 2;;
    esac
    local wake="" review=""
    while [ $# -gt 0 ]; do
        case "$1" in
            --wake) wake="${2:-}"; shift 2 || { echo "Error: --wake needs notice|worker" >&2; return 2; };;
            --wake=*) wake="${1#--wake=}"; shift;;
            --decision-review) review="${2:-}"; shift 2 || { echo "Error: --decision-review needs operator|reviewer|either" >&2; return 2; };;
            --decision-review=*) review="${1#--decision-review=}"; shift;;
            *) echo "Error: fw arc owner: unknown argument '$1'" >&2; return 2;;
        esac
    done
    id="$(_arc_normalize_input "$id")"
    _arc_exists "$id" || { echo "Error: arc '$id' not found" >&2; return 1; }
    local args=(set "$id" "$mode")
    [ -n "$wake" ] && args+=(--wake "$wake")
    [ -n "$review" ] && args+=(--decision-review "$review")   # T-5253
    PROJECT_ROOT="$PROJECT_ROOT" python3 "${_ARC_LIB_DIR}/arc_owner.py" "${args[@]}"
}

arc_journal() {
    local id="${1:-}" kind="${2:-}"
    if [ -z "$id" ] || [ -z "$kind" ] || [ "$id" = "--help" ] || [ "$id" = "-h" ]; then
        echo "Usage: fw arc journal <arc-id> tried|decided|next|outside [--text ..] [--result ..]" >&2
        echo "         [--reason ..] [--step ..] [--owner ..] [--deadline YYYY-MM-DD] [--where ..]" >&2
        echo "         [--task T-XXXX] [--consequential] [--category skip-step|accept-failed-check|defer|change-scope|other] [--by WHO]" >&2
        return 2
    fi
    shift 2
    case "$kind" in
        tried|decided|next|outside) ;;
        event) echo "Error: 'event' entries are written by update-task.sh on status changes, not by hand." >&2; return 2;;
        *) echo "Error: fw arc journal: kind must be tried|decided|next|outside, got '$kind'" >&2; return 2;;
    esac
    id="$(_arc_normalize_input "$id")"
    _arc_exists "$id" || { echo "Error: arc '$id' not found" >&2; return 1; }
    local enabled
    enabled=$(PROJECT_ROOT="$PROJECT_ROOT" python3 "${_ARC_LIB_DIR}/arc_owner.py" state "$id" --json 2>/dev/null \
        | python3 -c 'import json,sys; print("1" if json.load(sys.stdin).get("journal") else "0")' 2>/dev/null)
    if [ "$enabled" != "1" ]; then
        echo "Error: arc '$id' is not switched on for the owner role, so it keeps no journal." >&2
        echo "       Switch it on first: $(_emit_user_command "arc owner $id on")" >&2
        return 1
    fi
    local by="" args=()
    while [ $# -gt 0 ]; do
        case "$1" in
            --by) by="${2:-}"; shift 2 || { echo "Error: --by needs a value" >&2; return 2; };;
            --by=*) by="${1#--by=}"; shift;;
            *) args+=("$1"); shift;;
        esac
    done
    [ -n "$by" ] || by="$(_arc_journal_author)"
    PROJECT_ROOT="$PROJECT_ROOT" python3 "${_ARC_LIB_DIR}/arc_journal.py" append "$id" "$kind" --by "$by" "${args[@]}"
}

arc_resume() {
    local id="${1:-}"
    if [ -z "$id" ] || [ "$id" = "--help" ] || [ "$id" = "-h" ]; then
        echo "Usage: fw arc resume <arc-id>" >&2
        return 2
    fi
    id="$(_arc_normalize_input "$id")"
    _arc_exists "$id" || { echo "Error: arc '$id' not found" >&2; return 1; }
    local json rc=0
    # T-5363: `|| rc=$?` — a bare `rc=$?` on the next line is dead under set -e (T-4200).
    json=$(PROJECT_ROOT="$PROJECT_ROOT" python3 "${_ARC_LIB_DIR}/arc_owner.py" brief "$id" --json) || rc=$?
    if [ "$rc" -ne 0 ] && [ "$rc" -ne 1 ]; then
        return "$rc"
    fi
    PROJECT_ROOT="$PROJECT_ROOT" python3 "${_ARC_LIB_DIR}/arc_owner.py" brief "$id" || true
    PROJECT_ROOT="$PROJECT_ROOT" python3 "${_ARC_LIB_DIR}/arc_wake.py" today "$id" 2>/dev/null || true  # T-5252
    echo ""
    arc_focus "$id" || return 2
    local focus_task
    focus_task=$(printf '%s' "$json" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("focus_task") or "")')
    if [ -n "$focus_task" ] && [ "$rc" -ne 0 ]; then
        # T-5251: a stale next step is worse than none (1409's load test sent
        # fresh agents to the wrong step). Only a resumable arc moves task focus.
        echo "Task focus NOT moved to ${focus_task}: the arc is not resumable — fix the journal first (fw arc journal ${id} decided|next ...) or get each consequential decision listed above approved (fw arc approve, T-5253), then run fw arc resume ${id} again"
    elif [ -n "$focus_task" ]; then
        if PROJECT_ROOT="$PROJECT_ROOT" "${_ARC_FW_ROOT}/agents/context/context.sh" focus "$focus_task" >/dev/null 2>&1; then
            echo "Task focus → ${focus_task} (named by the latest next step)"
        else
            echo "Warning: could not set task focus to ${focus_task}; run: $(_emit_user_command "context focus ${focus_task}")" >&2
        fi
    fi
    return "$rc"
}

# ─── T-5253 (T-5224 slice 4): approval of consequential decisions ──────────
# The operator route is operator-only: lib/arc_journal.py refuses it under
# $CLAUDECODE=1 unless --i-am-human (logged to .gate-bypass-log.yaml), the same
# shape as `fw inception decide` (T-1259). The reviewer route is evidence-based:
# a signed review dispatch from the review-dispatch registry with outcome green,
# and only on arcs whose owner.decision_review is reviewer or either.
arc_approve() {
    local id="${1:-}" ref="${2:-}"
    if [ -z "$id" ] || [ -z "$ref" ] || [ "$id" = "--help" ] || [ "$id" = "-h" ]; then
        echo "Usage: fw arc approve <arc-id> <entry-id> --words \"<operator's words>\" [--i-am-human]" >&2
        echo "       $(_emit_user_command "arc approve <arc-id> <entry-id> --dispatch-id <review dispatch> --outcome green")" >&2
        echo "  Operator route: operator-only (refused under agent control)." >&2
        echo "  Reviewer route: only when the arc's owner.decision_review is reviewer or either." >&2
        return 2
    fi
    shift 2
    id="$(_arc_normalize_input "$id")"
    _arc_exists "$id" || { echo "Error: arc '$id' not found" >&2; return 1; }
    PROJECT_ROOT="$PROJECT_ROOT" python3 "${_ARC_LIB_DIR}/arc_journal.py" approve "$id" "$ref" "$@"
}

arc_dispatch() {
    local verb="${1:-help}"
    shift || true
    case "$verb" in
        create)  arc_create  "$@";;
        instantiate) arc_instantiate "$@";;            # T-5221 (T-5212 slice 2)
        start)   arc_start   "$@";;
        focus)   arc_focus   "$@";;
        list|ls) arc_list    "$@";;
        show)    arc_show    "$@";;
        tag)     arc_tag     "$@";;
        close)   arc_close   "$@";;
        review)  arc_review  "$@";;                     # T-1962
        demo-check) arc_demo_check "$@";;               # T-3553 (T-3548 Slice B)
        abandon) arc_abandon "$@";;
        migrate) arc_migrate "$@";;
        approve-driver)   arc_approve_driver   "$@";;   # T-1926 (arc-006)
        review-driver)    arc_review_driver    "$@";;   # T-3429 (arc-006, D-586)
        judge-driver)     arc_judge_driver     "$@";;   # T-3527 (D-662 slice 3 of 3)
        remove-driver)    arc_remove_driver    "$@";;   # T-1976 (arc-006)
        set-scoped-weight) arc_set_scoped_weight "$@";; # T-1977 (arc-006)
        show-suggestions) arc_show_suggestions "$@";;   # T-1926 (arc-006)
        rescore)          arc_rescore          "$@";;   # T-2076 (T-2065 GO): re-estimate member BVP
        owner)            arc_owner            "$@";;   # T-5251 (T-5224 slice 2)
        journal)          arc_journal          "$@";;   # T-5251
        resume)           arc_resume           "$@";;   # T-5251
        approve)          arc_approve          "$@";;   # T-5253 (T-5224 slice 4)
        wake-sweep)       PROJECT_ROOT="$PROJECT_ROOT" python3 "${_ARC_LIB_DIR}/arc_wake.py" sweep "$@";;  # T-5252 (cron)
        help|--help|-h) arc_help;;
        *) echo "Unknown verb: $verb" >&2; arc_help; return 2;;
    esac
}

# ─────────────────────────────────────────────────────────────────────────────
# T-1926 (arc-006, value-prioritisation): arc approve-driver + show-suggestions.
#
# arc_approve_driver: appends to scoped_drivers: (cap 3, M2 weight ≤6) or accepts
# `--none --justification "..."` to declare zero scoped drivers. On first
# approval (or on --none), flips arc status: draft → in-progress.
#
# arc_show_suggestions: read-only render of proposed_scoped_drivers: grouped by
# event timestamp (D7-reframe — workflow verb the human runs when focus shifts
# to an arc, NOT a debug verb).
#
# §ACD shape from T-1671 reused (refuse under $CLAUDECODE=1 unless --i-am-human
# or --from-watchtower). Form validation precedes authority gate per T-1920
# ordering decision.

arc_approve_driver() {
    local id="" name="" weight="" rationale="" justification="" want_none=false
    local i_am_human=false from_watchtower=false all_reviewed=false scoring_file=""
    while [ $# -gt 0 ]; do
        case "$1" in
            --weight) weight="$2"; shift 2;;
            --rationale) rationale="$2"; shift 2;;        # T-1976: persist rationale on scoped_drivers entry
            --none) want_none=true; shift;;
            --justification) justification="$2"; shift 2;;
            --i-am-human) i_am_human=true; shift;;
            --from-watchtower) from_watchtower=true; shift;;
            --all-reviewed) all_reviewed=true; shift;;   # T-3429 (D-586)
            --scoring-file) scoring_file="$2"; shift 2;;  # T-3429: give an ad-hoc driver a mechanism
            --help|-h) _arc_approve_help; return 0;;
            *)
                if [ -z "$id" ]; then id="$1"
                elif [ -z "$name" ]; then name="$1"
                else echo "Unexpected arg: $1" >&2; return 2; fi
                shift;;
        esac
    done

    if [ -z "$id" ]; then
        _arc_approve_help
        return 2
    fi

    id="$(_arc_normalize_input "$id")"
    _arc_validate_id "$id" || return 2
    _arc_exists "$id" || { echo "Error: arc '$id' not found" >&2; return 1; }

    # ── --none path ──
    if [ "$want_none" = "true" ]; then
        if [ -z "$justification" ]; then
            echo "Error: --none requires --justification (≥30 chars)." >&2
            echo "  Explain why this arc has no driver worth scoring separately." >&2
            return 2
        fi
        if [ "${#justification}" -lt 30 ]; then
            echo "Error: --justification must be ≥30 characters (got ${#justification})." >&2
            return 2
        fi
        if ! _arc_approve_driver_acd_gate "approve-driver --none" "$i_am_human" "$from_watchtower"; then
            return 1
        fi
        _arc_log_scoped_bypass "$id" "$justification"
        _arc_flip_to_in_progress_if_draft "$id"
        echo "OK: arc '$id' approved with no scoped drivers (--none)."
        echo "  Justification logged to .context/audits/arc-scoped-driver-bypass.jsonl"
        return 0
    fi

    # ── --all-reviewed path (T-3429, D-586) ──
    if [ "$all_reviewed" = "true" ]; then
        _arc_approve_all_reviewed "$id" "$rationale"
        return $?
    fi

    # ── approve-driver normal path ──
    if [ -z "$name" ]; then
        echo "Error: driver name is required." >&2
        _arc_approve_help
        return 2
    fi

    local w="${weight:-3}"
    if ! printf '%s' "$w" | grep -qE '^[0-9]+$'; then
        echo "Error: --weight must be an integer (got: $w)" >&2
        return 2
    fi
    if [ "$w" -lt 0 ] || [ "$w" -gt 6 ]; then
        echo "Error: --weight $w out of range. Scoped-driver weight is capped at 6 (M2)." >&2
        echo "  Reason: scoped drivers must not overwhelm the constitutional directives." >&2
        echo "  If you need a higher weight, propose this as a global free driver via fw bvp driver --add." >&2
        return 2
    fi

    local f
    f="$(_arc_path "$id")"

    # T-1979: Dedup check — refuse if name already in scoped_drivers.
    # Root cause of T-1976 round-trip bug: heredoc appended unconditionally.
    local existing_ts
    existing_ts=$(python3 - "$f" "$name" <<'PY'
import sys, yaml
fn, name = sys.argv[1], sys.argv[2]
d = yaml.safe_load(open(fn)) or {}
for sd in (d.get('scoped_drivers') or []):
    if sd.get('name') == name:
        ts = sd.get('approved_at', '?')
        # YAML parses unquoted ISO timestamps to datetime; render back to ISO-Z.
        if hasattr(ts, 'isoformat'):
            ts = ts.isoformat().replace('+00:00', 'Z')
        print(ts)
        break
PY
)
    # T-4473 (010-termlink T-3472): --scoring-file on an already-approved driver
    # ATTACHES the spec in place instead of hitting the dedup refusal below, which
    # left remove + re-approve (losing the approval record) as the only route.
    # Attaching changes how a sovereign-approved driver scores, so it takes the
    # operator path (--i-am-human / --from-watchtower) only.
    if [ -n "$existing_ts" ] && [ -n "$scoring_file" ]; then
        if [ "$i_am_human" = "false" ] && [ "$from_watchtower" = "false" ]; then
            echo "Error: attaching a scoring spec to the approved driver '$name' needs the operator path." >&2
            echo "  Re-run with --i-am-human (human typing) or from Watchtower." >&2
            return 1
        fi
        _arc_persist_scoring "$f" "$name" "$scoring_file" "attach" "$weight" || return $?
        echo "OK: attached scoring spec to approved driver '$name' on arc '$id' (approval record kept)."
        return 0
    fi
    if [ -n "$existing_ts" ]; then
        echo "Error: driver '$name' already in scoped_drivers (approved at $existing_ts)." >&2
        echo "  To re-approve with a different weight, first remove it:" >&2
        echo "    $(_emit_user_command "arc remove-driver $id \"$name\" --rationale \"<≥30 chars why>\"")" >&2
        return 1
    fi

    # Cap check: max 3 scoped drivers.
    local current_count
    current_count=$(python3 -c "
import yaml
d = yaml.safe_load(open('$f')) or {}
print(len(d.get('scoped_drivers') or []))
")
    if [ "$current_count" -ge 3 ]; then
        echo "Error: scoped_drivers: already at cap (3 entries). M2 enforces max 3 per arc." >&2
        echo "  Current drivers:" >&2
        python3 -c "
import yaml
d = yaml.safe_load(open('$f')) or {}
for sd in (d.get('scoped_drivers') or []):
    print(f\"    - {sd.get('name')} (weight={sd.get('weight')})\")
" >&2
        return 1
    fi

    # ── T-3429 (D-586): the reviewer, not the operator, is the default gate. ──
    #
    # Operator ruling 2026-09-22: "per default just create them and add them; if
    # needed institute an external value driver reviewer". So the §ACD refusal
    # that used to stand here became the OVERRIDE path (--i-am-human /
    # --from-watchtower still approve directly, recorded as approved_by: human),
    # and an unflagged call now runs the static reviewer instead of refusing.
    # Cap 3, weight ≤6 (M2) and the T-1979 dedup above are unchanged — the
    # ruling moved WHO certifies quality, not WHAT the structural limits are.
    local approved_by="human" reviewer_json=""
    if [ "$i_am_human" = "false" ] && [ "$from_watchtower" = "false" ]; then
        # An ad-hoc name with no proposed entry is reviewed from the arguments
        # (see FW_ARC_REVIEW_INLINE_ENTRY in lib/arc-driver-review.sh).
        local inline_entry
        inline_entry=$(python3 -c '
import json, sys
e = {"name": sys.argv[1], "weight": int(sys.argv[2]), "rationale": sys.argv[3]}
if len(sys.argv) > 4 and sys.argv[4]:
    e["scoring_file"] = sys.argv[4]
print(json.dumps(e))' "$name" "$w" "$rationale" "$scoring_file")
        reviewer_json=$(FW_ARC_REVIEW_INLINE_ENTRY="$inline_entry" \
            _arc_driver_review_run "$f" "$PROJECT_ROOT" "$name" "false" "json")
        local review_rc=$?
        if [ "$review_rc" -ne 0 ]; then
            echo "Error: driver '$name' did not pass review — not approved." >&2
            echo "" >&2
            python3 - "$reviewer_json" >&2 <<'PYREPORT'
import json, sys
try:
    d = json.loads(sys.argv[1] or "{}")
except Exception:
    d = {}
if d.get("error"):
    print("  " + d["error"])
for r in d.get("reviewed") or []:
    for k in ("a", "b", "c"):
        c = (r.get("checks") or {}).get(k) or {}
        if c.get("verdict") == "fail":
            print("  FAILED (%s) %s: %s" % (k, c.get("check"), c.get("reason")))
PYREPORT
            echo "" >&2
            echo "  Re-run the review after fixing it:" >&2
            echo "    $(_emit_user_command "arc review-driver $id \"$name\" --dry-run")" >&2
            echo "" >&2
            echo "  Overrides (the operator-approval path, now the exception — T-3429/D-586):" >&2
            echo "    --i-am-human       human typing into an agent session" >&2
            echo "    --from-watchtower  Flask backend POST" >&2
            return 1
        fi
        approved_by="reviewer:${FW_ARC_REVIEWER_ID:-static-v1}"
        echo "Reviewer PASS ($approved_by) — checks (a) scorable, (b) distinct, (c) distinguishes."
    fi

    # T-4473: validate a --scoring-file BEFORE the entry exists, so an invalid spec
    # never leaves an approved driver without one (the operator paths skip the
    # reviewer, which was the only place it was checked).
    if [ -n "$scoring_file" ]; then
        _arc_persist_scoring "$f" "$name" "$scoring_file" "check" || return $?
    fi

    # Append + flip-if-draft via python (preserves YAML structure).
    python3 - "$f" "$name" "$w" "$rationale" "$approved_by" "$reviewer_json" <<'PY'
import os, sys, datetime
try:
    from ruamel.yaml import YAML
    yaml_r = YAML(); yaml_r.preserve_quotes = True; yaml_r.indent(mapping=2, sequence=4, offset=2)
    HAS_RUAMEL = True
except ImportError:
    import yaml
    HAS_RUAMEL = False

fn, name, weight, rationale = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
approved_by = sys.argv[5] if len(sys.argv) > 5 else "human"
reviewer_json = sys.argv[6] if len(sys.argv) > 6 else ""

if HAS_RUAMEL:
    with open(fn) as fh: data = yaml_r.load(fh)
else:
    import yaml
    data = yaml.safe_load(open(fn).read())

sd = data.get('scoped_drivers') or []
ts = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')
entry = {'name': name, 'weight': weight, 'approved_at': ts, 'approved_by': approved_by}
if rationale:
    entry['rationale'] = rationale
# T-3429: carry the verdict onto the approved entry. Without it, an
# `approved_by: reviewer:...` row is an unfalsifiable claim — which is exactly
# what check_arc_driver_reviewer_record (agents/audit/audit.sh) WARNs about.
if reviewer_json:
    import json as _json
    try:
        _rv = _json.loads(reviewer_json)
    except Exception:
        _rv = None
    if isinstance(_rv, dict):
        for _r in (_rv.get('reviewed') or []):
            if _r.get('name') == name:
                entry['reviewer'] = {'verdict': _r.get('verdict'),
                                     'checks': _r.get('checks'),
                                     'ts': _r.get('ts'),
                                     'reviewer_id': _r.get('reviewer_id')}
                break
sd.append(entry)
data['scoped_drivers'] = sd

# T-1979: remove matching proposal from proposed_scoped_drivers (case-sensitive name match).
# Without this, the Proposed table still shows the driver after approval (T-1976 round-trip bug).
proposed = data.get('proposed_scoped_drivers') or []
new_proposed = [p for p in proposed if p.get('name') != name]
if len(new_proposed) < len(proposed):
    data['proposed_scoped_drivers'] = new_proposed
    print(f"Removed matching proposal for '{name}'.")

if data.get('status') == 'draft':
    data['status'] = 'in-progress'

# T-100191: same-dir temp + os.replace — atomic write (L-493 class)
tmp_fn = fn + '.tmp'
if HAS_RUAMEL:
    with open(tmp_fn, 'w') as fh: yaml_r.dump(data, fh)
else:
    with open(tmp_fn, 'w') as fh: yaml.safe_dump(data, fh, sort_keys=False, default_flow_style=False)
os.replace(tmp_fn, fn)
PY

    # T-4473: the spec the reviewer passed is now actually stored on the entry.
    if [ -n "$scoring_file" ]; then
        _arc_persist_scoring "$f" "$name" "$scoring_file" "new" || return $?
    fi

    echo "OK: approved scoped driver '$name' (weight=$w) on arc '$id'."
    local new_status
    new_status=$(_arc_status_from_file "$f")   # T-2968
    [ "$new_status" = "in-progress" ] && echo "  Arc status: draft → in-progress (first driver decision)."

    # T-2076 (T-2065 GO): deterministic-consequence rescore. Driver authorisation
    # is the sovereign act; BVP re-estimation is its mechanical consequence — runs
    # synchronously here so the constituent task scores reflect the new driver
    # weight immediately. Failure surfaces a WARN but does NOT roll back the
    # approval — sovereignty boundary is the approval, not the rescore.
    if ! arc_rescore "$id"; then
        echo "  WARN: rescore reported a failure (driver approval stands). Re-run: $(_emit_user_command "arc rescore $id")" >&2
    fi
    return 0
}

# T-1976: arc remove-driver — symmetry with `fw bvp driver --remove` for arc-scoped drivers.
# Removes a named entry from scoped_drivers:. Rationale ≥30 chars (R6).
# §ACD-gated (T-1671 / T-1926 pattern).
arc_remove_driver() {
    local id="" name="" rationale=""
    local i_am_human=false from_watchtower=false
    while [ $# -gt 0 ]; do
        case "$1" in
            --rationale) rationale="$2"; shift 2;;
            --i-am-human) i_am_human=true; shift;;
            --from-watchtower) from_watchtower=true; shift;;
            --help|-h) _arc_remove_driver_help; return 0;;
            *)
                if [ -z "$id" ]; then id="$1"
                elif [ -z "$name" ]; then name="$1"
                else echo "Unexpected arg: $1" >&2; return 2; fi
                shift;;
        esac
    done

    if [ -z "$id" ] || [ -z "$name" ]; then
        _arc_remove_driver_help
        return 2
    fi

    if [ -z "$rationale" ]; then
        echo "Error: --rationale is required (≥30 chars, R6)." >&2
        echo "  Explain why this scoped driver is being removed." >&2
        return 2
    fi
    if [ "${#rationale}" -lt 30 ]; then
        echo "Error: --rationale must be ≥30 characters (got ${#rationale})." >&2
        return 2
    fi

    id="$(_arc_normalize_input "$id")"
    _arc_validate_id "$id" || return 2
    _arc_exists "$id" || { echo "Error: arc '$id' not found" >&2; return 1; }

    local f
    f="$(_arc_path "$id")"

    # Refuse on unknown driver name (no silent no-op).
    local found
    found=$(python3 -c "
import yaml
d = yaml.safe_load(open('$f')) or {}
print('1' if any((sd.get('name') == '$name') for sd in (d.get('scoped_drivers') or [])) else '0')
")
    if [ "$found" != "1" ]; then
        echo "Error: scoped driver '$name' not found on arc '$id'." >&2
        echo "  Current drivers:" >&2
        python3 -c "
import yaml
d = yaml.safe_load(open('$f')) or {}
sd = d.get('scoped_drivers') or []
if not sd:
    print('    (none)')
else:
    for x in sd:
        print(f\"    - {x.get('name')} (weight={x.get('weight')})\")
" >&2
        return 1
    fi

    if ! _arc_approve_driver_acd_gate "remove-driver" "$i_am_human" "$from_watchtower"; then
        return 1
    fi

    python3 - "$f" "$name" <<'PY'
import os, sys, datetime
try:
    from ruamel.yaml import YAML
    yaml_r = YAML(); yaml_r.preserve_quotes = True; yaml_r.indent(mapping=2, sequence=4, offset=2)
    HAS_RUAMEL = True
except ImportError:
    import yaml
    HAS_RUAMEL = False

fn, name = sys.argv[1], sys.argv[2]
if HAS_RUAMEL:
    with open(fn) as fh: data = yaml_r.load(fh)
else:
    data = yaml.safe_load(open(fn).read())

sd = data.get('scoped_drivers') or []
sd2 = [x for x in sd if x.get('name') != name]
data['scoped_drivers'] = sd2

# T-100191: same-dir temp + os.replace — atomic write (L-493 class)
tmp_fn = fn + '.tmp'
if HAS_RUAMEL:
    with open(tmp_fn, 'w') as fh: yaml_r.dump(data, fh)
else:
    with open(tmp_fn, 'w') as fh: yaml.safe_dump(data, fh, sort_keys=False, default_flow_style=False)
os.replace(tmp_fn, fn)
PY

    # Audit row to the same bypass log used by approve-driver --none (single forensic surface).
    local log="$PROJECT_ROOT/.context/audits/arc-scoped-driver-removals.jsonl"
    mkdir -p "$(dirname "$log")"
    local ts rationale_safe
    ts=$(_arc_now)
    rationale_safe=$(printf '%s' "$rationale" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read())[1:-1])')
    printf '{"arc_id":"%s","ts":"%s","driver":"%s","rationale":"%s","who":"%s","agent_session":%s}\n' \
        "$id" "$ts" "$name" "$rationale_safe" "${USER:-unknown}" \
        "$([ "${CLAUDECODE:-}" = "1" ] && echo true || echo false)" >> "$log"

    echo "OK: removed scoped driver '$name' from arc '$id'."
    echo "  Rationale logged to .context/audits/arc-scoped-driver-removals.jsonl"
    return 0
}

# T-1977: arc set-scoped-weight — mutate scoped_drivers[].weight in place.
# Mirrors T-1929 /bvp slider commit at arc scope. §ACD-gated. R6 rationale ≥30 chars.
# Refuses on unknown name; weight constrained to 1-6 (M2).
arc_set_scoped_weight() {
    local id="" name="" weight="" rationale=""
    local i_am_human=false from_watchtower=false
    while [ $# -gt 0 ]; do
        case "$1" in
            --weight) weight="$2"; shift 2;;
            --rationale) rationale="$2"; shift 2;;
            --i-am-human) i_am_human=true; shift;;
            --from-watchtower) from_watchtower=true; shift;;
            --help|-h) _arc_set_scoped_weight_help; return 0;;
            *)
                if [ -z "$id" ]; then id="$1"
                elif [ -z "$name" ]; then name="$1"
                else echo "Unexpected arg: $1" >&2; return 2; fi
                shift;;
        esac
    done

    if [ -z "$id" ] || [ -z "$name" ]; then
        _arc_set_scoped_weight_help
        return 2
    fi

    if [ -z "$weight" ]; then
        echo "Error: --weight is required (1-6, M2)." >&2
        return 2
    fi
    if ! printf '%s' "$weight" | grep -qE '^[0-9]+$'; then
        echo "Error: --weight must be an integer (got: $weight)" >&2
        return 2
    fi
    if [ "$weight" -lt 1 ] || [ "$weight" -gt 6 ]; then
        echo "Error: --weight $weight out of range. Scoped-driver weight is 1-6 (M2 cap)." >&2
        echo "  Reason: scoped drivers must not overwhelm the constitutional directives." >&2
        return 2
    fi

    if [ -z "$rationale" ]; then
        echo "Error: --rationale is required (≥30 chars, R6)." >&2
        echo "  Explain why this weight is changing." >&2
        return 2
    fi
    if [ "${#rationale}" -lt 30 ]; then
        echo "Error: --rationale must be ≥30 characters (got ${#rationale})." >&2
        return 2
    fi

    id="$(_arc_normalize_input "$id")"
    _arc_validate_id "$id" || return 2
    _arc_exists "$id" || { echo "Error: arc '$id' not found" >&2; return 1; }

    local f
    f="$(_arc_path "$id")"

    # Refuse on unknown driver name (no silent no-op).
    local found
    found=$(python3 -c "
import yaml
d = yaml.safe_load(open('$f')) or {}
print('1' if any((sd.get('name') == '$name') for sd in (d.get('scoped_drivers') or [])) else '0')
")
    if [ "$found" != "1" ]; then
        echo "Error: scoped driver '$name' not found on arc '$id'." >&2
        echo "  Current drivers:" >&2
        python3 -c "
import yaml
d = yaml.safe_load(open('$f')) or {}
sd = d.get('scoped_drivers') or []
if not sd:
    print('    (none)')
else:
    for x in sd:
        print(f\"    - {x.get('name')} (weight={x.get('weight')})\")
" >&2
        return 1
    fi

    # ── T-3523 (D-661 leg 2, operator ruling 2026-09-27): the reviewer, not the
    # operator, gates a weight change — mirroring what T-3429/D-586 did for
    # `approve-driver`. Asked whether "agent-approved drivers" reaches the weight or
    # stops at adding one, the operator ruled it reaches the weight: a driver whose
    # weight nobody can tune is inert.
    #
    # The §ACD refusal that stood here becomes the OVERRIDE path, exactly as in
    # approve-driver: --i-am-human / --from-watchtower still change the weight
    # directly, and an unflagged agent call runs the static reviewer instead of being
    # refused. Reviewed BY NAME against the existing scoped_drivers[] entry — the
    # reviewer already handles an already-approved driver (it skips self-collision in
    # check_b and falls back to scoped_drivers), which is how the unscorable drivers
    # the T-3428 audit names get a verdict at all.
    #
    # WHAT THIS WAIVES, recorded because it is not small: a scoped-driver weight is a
    # BVP calibration parameter, and an agent tuning it is an agent adjusting the
    # instrument that ranks its own work. CLAUDE.md's producer-not-judge binding says
    # not to, and 832-Workflow-designer held the same line with us on their own RCA.
    # The operator has the authority to waive it and did. The counterweights are the
    # two immediately below and after: the reviewer must pass, the sticky guard stops
    # an agent overwriting the operator's own weights, and every change already lands
    # in .context/audits/arc-scoped-weight-changes.jsonl.
    local weight_set_by="human"
    if [ "$i_am_human" = "false" ] && [ "$from_watchtower" = "false" ]; then
        local _wrev_json="" _wrev_rc=0
        # `var=$(cmd)` is a simple command whose status IS the substitution's, so
        # under `set -e` a failing reviewer aborts the function before the branch
        # below can report it — the refusal became a silent exit 1. Caught by running
        # the agent path and getting no output at all.
        _wrev_json=$(_arc_driver_review_run "$f" "$PROJECT_ROOT" "$name" "false" "json") || _wrev_rc=$?
        if [ "$_wrev_rc" -ne 0 ]; then
            echo "Error: scoped driver '$name' did not pass review — weight unchanged." >&2
            echo "  A weight change is a calibration change; the reviewer gates it (D-586 pattern)." >&2
            echo "  Preview the verdict: $(_emit_user_command "arc review-driver $id \"$name\" --dry-run")" >&2
            echo "  Override as yourself: --i-am-human / --from-watchtower" >&2
            return 1
        fi
        weight_set_by="reviewer"
    fi

    # ── T-3523 (D-661 leg 3): operator-adjusted weights are STICKY ────────────
    # Operator ruling 2026-09-27, on scope: "it also covers ArcScope drivers,
    # absolutely." Same two routes as the task-score guard — provenance (the weights
    # were last set through the operator's own door) and digest (they no longer match
    # the stamp written with them, i.e. someone edited the arc YAML directly).
    # An agent yields to either; a human/watchtower caller is the operator speaking.
    #
    # NOW REACHABLE. When this guard was first written the §ACD gate above refused
    # agents outright, so it could not execute on any path — the L-573 class, caught
    # by testing the agent path rather than the --i-am-human one. That gap in D-661
    # leg 2 was filed as OBS-558 and the operator ruled to close it, so the reviewer
    # branch above now admits agents and this is the guard that stops a
    # newly-admitted agent from overwriting the operator's own weights.
    local _sticky_actor="agent"
    [ "$i_am_human" = true ] && _sticky_actor="human"
    [ "$from_watchtower" = true ] && _sticky_actor="watchtower"
    if [ "$_sticky_actor" = "agent" ]; then
        local _sticky_out _sticky_rc
        _sticky_out=$(python3 - "$f" "${FRAMEWORK_ROOT:-.}" <<'PY'
import sys, yaml
sys.path.insert(0, sys.argv[2] + '/lib')
try:
    import bvp_sticky as st
except Exception as exc:  # noqa: BLE001
    # Fail CLOSED, as the task-score guard does: declining costs one re-run,
    # overwriting costs an operator judgement nobody can see was discarded.
    print(f"REFUSING: sticky-check unavailable ({type(exc).__name__}: {exc})")
    sys.exit(4)
d = yaml.safe_load(open(sys.argv[1])) or {}
state = st.sticky_state(
    d.get('scoped_drivers'),
    confirmed_via=d.get('scoped_drivers_via'),
    stamped_digest=(d.get('scoped_drivers_stamp') or {}).get('digest'),
)
if state['sticky']:
    print(st.format_skip(str(d.get('id', 'arc')), 'scoped_drivers', state))
    sys.exit(3)
sys.exit(0)
PY
)
        _sticky_rc=$?
        if [ "$_sticky_rc" = "3" ]; then
            echo "$_sticky_out"
            echo "  Weights kept unchanged."
            echo "  To change them deliberately, run as yourself: fw arc set-scoped-weight $id \"$name\" --weight $weight --rationale \"...\" --i-am-human"
            echo "bvp sticky: 0 value(s) written, 1 skipped as operator-adjusted"
            return 0
        elif [ "$_sticky_rc" = "4" ]; then
            echo "$_sticky_out" >&2
            echo "  Not changing scoped-driver weights while the operator-adjustment guard cannot run." >&2
            return 1
        fi
    fi

    # Capture old weight for audit log, then mutate via ruamel (preserve comments).
    local old_weight
    old_weight=$(python3 - "$f" "$name" <<'PY'
import sys, yaml
fn, name = sys.argv[1], sys.argv[2]
d = yaml.safe_load(open(fn)) or {}
for sd in (d.get('scoped_drivers') or []):
    if sd.get('name') == name:
        print(sd.get('weight', '?'))
        break
PY
)

    python3 - "$f" "$name" "$weight" <<'PY'
import os, sys
try:
    from ruamel.yaml import YAML
    yaml_r = YAML(); yaml_r.preserve_quotes = True; yaml_r.indent(mapping=2, sequence=4, offset=2)
    HAS_RUAMEL = True
except ImportError:
    import yaml
    HAS_RUAMEL = False

fn, name, new_weight = sys.argv[1], sys.argv[2], int(sys.argv[3])

if HAS_RUAMEL:
    with open(fn) as fh: data = yaml_r.load(fh)
else:
    import yaml
    data = yaml.safe_load(open(fn).read())

sd = data.get('scoped_drivers') or []
for entry in sd:
    if entry.get('name') == name:
        entry['weight'] = new_weight
        break

# T-100191: same-dir temp + os.replace — atomic write (L-493 class)
tmp_fn = fn + '.tmp'
if HAS_RUAMEL:
    with open(tmp_fn, 'w') as fh: yaml_r.dump(data, fh)
else:
    with open(tmp_fn, 'w') as fh: yaml.safe_dump(data, fh, sort_keys=False, default_flow_style=False)
os.replace(tmp_fn, fn)
PY

    # T-3523: stamp what we just wrote, so the NEXT caller can tell whether these
    # weights are still the ones this verb put there, and record which door the
    # change came through. A human/watchtower change is stamped too — the provenance
    # route already protects it, and a uniform record is easier to reason about.
    python3 - "$f" "${FRAMEWORK_ROOT:-.}" "$_sticky_actor" <<'PY' || true
import sys, yaml
sys.path.insert(0, sys.argv[2] + '/lib')
try:
    import bvp_sticky as st
    from ruamel.yaml import YAML
    y = YAML(); y.preserve_quotes = True; y.indent(mapping=2, sequence=4, offset=2)
    with open(sys.argv[1]) as fh:
        data = y.load(fh)
    data['scoped_drivers_stamp'] = st.stamp(
        [dict(sd) for sd in (data.get('scoped_drivers') or [])])
    data['scoped_drivers_via'] = sys.argv[3]
    with open(sys.argv[1], 'w') as fh:
        y.dump(data, fh)
except Exception:
    # An unstamped write is UNPROTECTED, not wrong — the next caller reads a
    # missing stamp as "overwritable", which is the pre-T-3523 behaviour.
    pass
PY

    # Audit row to dedicated weight-change history.
    local log="$PROJECT_ROOT/.context/audits/arc-scoped-weight-changes.jsonl"
    mkdir -p "$(dirname "$log")"
    local ts rationale_safe
    ts=$(_arc_now)
    rationale_safe=$(printf '%s' "$rationale" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read())[1:-1])')
    printf '{"arc_id":"%s","ts":"%s","driver":"%s","old_weight":%s,"new_weight":%s,"rationale":"%s","who":"%s","agent_session":%s}\n' \
        "$id" "$ts" "$name" "${old_weight:-null}" "$weight" "$rationale_safe" "${USER:-unknown}" \
        "$([ "${CLAUDECODE:-}" = "1" ] && echo true || echo false)" >> "$log"

    echo "OK: set weight of scoped driver '$name' on arc '$id' (${old_weight:-?} → $weight)."
    echo "  Change logged to .context/audits/arc-scoped-weight-changes.jsonl"
    return 0
}

_arc_set_scoped_weight_help() {
    echo "Usage:"
    echo "  fw arc set-scoped-weight <arc-id> \"<name>\" --weight N --rationale \"<≥30 chars>\" [--i-am-human|--from-watchtower]"
    echo ""
    echo "  Mutates scoped_drivers[].weight in place (T-1977, mirrors T-1929 /bvp sliders)."
    echo "  Weight must be 1-6 (M2 cap). Rationale ≥30 chars (R6 anti-Goodhart)."
    echo "  Audit row appended to .context/audits/arc-scoped-weight-changes.jsonl."
    echo ""
    echo "  Refuses under \$CLAUDECODE=1 unless --i-am-human or --from-watchtower (M6, §ACD)."
}

_arc_remove_driver_help() {
    echo "Usage:"
    echo "  fw arc remove-driver <arc-id> \"<name>\" --rationale \"<≥30 chars>\" [--i-am-human|--from-watchtower]"
    echo ""
    echo "  Removes a named entry from scoped_drivers:. Refuses on unknown names."
    echo "  Rationale ≥30 chars (R6). Audit row appended to"
    echo "  .context/audits/arc-scoped-driver-removals.jsonl."
    echo ""
    echo "  Refuses under \$CLAUDECODE=1 unless --i-am-human or --from-watchtower (M6, §ACD)."
}

# T-3527 (D-662 slice 3 of 3): arc judge-driver — WRAPS review-driver's static
# scorable/distinct/distinguishes checks (T-3429) with the quality judgement they
# cannot make: whether the driver actually connects to THIS arc's own goal
# (description:/headline_mechanic:), not just to D1-D4 in the abstract. Also fixes
# OBS-559: a tooling failure in the wrapped scorability check (the estimator
# failing to import/execute) now comes back UNKNOWN with guidance, never a
# driver-quality fail — a check that could not run must not answer as one that did.
#
# Read-only. Unlike approve-driver/set-scoped-weight, this verb never mutates the
# arc YAML and carries no §ACD gate — there is nothing here for a human to approve
# or an agent to be refused; it only reports a verdict (lib/judge_verdict.py).
arc_judge_driver() {
    local id="" name="" emit="human" want_all=false
    while [ $# -gt 0 ]; do
        case "$1" in
            --all) want_all=true; shift;;
            --json) emit="json"; shift;;
            --help|-h) _arc_judge_driver_help; return 0;;
            *)
                if [ -z "$id" ]; then id="$1"
                elif [ -z "$name" ]; then name="$1"
                else echo "Unexpected arg: $1" >&2; return 2; fi
                shift;;
        esac
    done

    if [ -z "$id" ]; then _arc_judge_driver_help; return 2; fi
    id="$(_arc_normalize_input "$id")"
    _arc_validate_id "$id" || return 2
    _arc_exists "$id" || { echo "Error: arc '$id' not found" >&2; return 1; }

    if [ "$want_all" = "false" ] && [ -z "$name" ]; then
        echo "Error: driver name is required (or pass --all)." >&2
        _arc_judge_driver_help
        return 2
    fi

    local -a _jd_extra=()
    [ "$emit" = "json" ] && _jd_extra+=(--json)
    if [ "$want_all" = "true" ]; then
        PROJECT_ROOT="$PROJECT_ROOT" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" \
            PYTHONPATH="$FRAMEWORK_ROOT" \
            python3 "$FRAMEWORK_ROOT/lib/run_module.py" lib.arc_driver_judge_cli "$id" --all "${_jd_extra[@]}"
    else
        PROJECT_ROOT="$PROJECT_ROOT" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" \
            PYTHONPATH="$FRAMEWORK_ROOT" \
            python3 "$FRAMEWORK_ROOT/lib/run_module.py" lib.arc_driver_judge_cli "$id" "$name" "${_jd_extra[@]}"
    fi
}

_arc_judge_driver_help() {
    echo "Usage:"
    echo "  fw arc judge-driver <arc-id> \"<name>\" [--json]"
    echo "  fw arc judge-driver <arc-id> --all [--json]"
    echo ""
    echo "  Judges a proposed or approved scoped driver against the arc's own goal"
    echo "  (description:/headline_mechanic:), WRAPPING (not replacing) the static"
    echo "  scorable/distinct/distinguishes checks from 'fw arc review-driver' (T-3429)."
    echo "  Verdict is green/amber/red/unknown (T-3525, lib/judge_verdict.py);"
    echo "  non-green always carries actionable guidance. Read-only — never writes"
    echo "  reviewer: or scoped_drivers:, and carries no §ACD gate."
    echo ""
    echo "  A tooling failure in the wrapped scorability check comes back UNKNOWN,"
    echo "  never a fail (OBS-559, T-3527)."
}

arc_show_suggestions() {
    local id="${1:-}"
    if [ -z "$id" ] || [ "$id" = "--help" ] || [ "$id" = "-h" ]; then
        echo "Usage: fw arc show-suggestions <arc-id>"
        echo ""
        echo "  Render all entries in proposed_scoped_drivers: grouped by event timestamp."
        echo "  Read-only (D7-reframe: workflow verb the human runs when focus shifts to"
        echo "  an arc, NOT a debug verb)."
        echo ""
        echo "  See: fw arc approve-driver <arc-id> \"<name>\" [--weight N] [--i-am-human]"
        return 0
    fi
    id="$(_arc_normalize_input "$id")"
    _arc_validate_id "$id" || return 2
    _arc_exists "$id" || { echo "Error: arc '$id' not found" >&2; return 1; }
    local f
    f="$(_arc_path "$id")"
    python3 - "$f" "$id" <<'PY'
import sys, yaml
fn, arc_id = sys.argv[1], sys.argv[2]
data = yaml.safe_load(open(fn).read()) or {}
proposed = data.get('proposed_scoped_drivers') or []
approved = data.get('scoped_drivers') or []

print(f"Arc: {arc_id}")
print(f"Status: {data.get('status','-')}")
print()
print(f"Approved scoped_drivers ({len(approved)}/3):")
if approved:
    for sd in approved:
        print(f"  - {sd.get('name')} (weight={sd.get('weight')}, approved_at={sd.get('approved_at','-')})")
else:
    print("  (none yet)")
print()
print(f"Proposed (history, {len(proposed)} entries):")
if not proposed:
    print("  (none — primary agent has not yet proposed any drivers)")
else:
    # Group by ts; newest first.
    groups = {}
    for p in proposed:
        ts = p.get('ts', '?')
        groups.setdefault(ts, []).append(p)
    for ts in sorted(groups.keys(), reverse=True):
        print(f"  [{ts}]")
        for p in groups[ts]:
            print(f"    - {p.get('name','-')} (source={p.get('source','-')})")
            r = p.get('rationale')
            if r:
                print(f"      → {r}")
PY
    return 0
}

# ─────────────────────────────────────────────────────────────────────────────
# T-2076 (T-2065 GO scope): arc rescore — re-estimate BVP scores on every active
# member task of an arc. Two callsites:
#   1. Automatically invoked from arc_approve_driver as a deterministic
#      consequence of authorisation — new scoped-driver weight propagates to
#      member task scores immediately.
#   2. Standalone `fw arc rescore <arc-id>` for ad-hoc recompute (e.g. after a
#      bulk weight edit, recovery from a partial failure, or after the
#      estimator rubric_sha changes).
#
# Membership: union of `arc_id:` frontmatter (slug OR arc-NNN form) + legacy
# `arc:<slug>` tag — delegated to arc_tasks_for (lib/arc_membership.sh).
# Skips members already in .tasks/completed/ (final scores don't move).
#
# Sovereignty rail: this is NOT a decision-emitting operation. It re-runs the
# estimator (T-1922) which only writes bvp_scores_proposed: — never bvp_scores:.
# Confirmation still requires `fw bvp confirm` (T-1924). Safe to re-run.
#
# Idempotency: rerunning on the same corpus produces the same proposed scores
# (deterministic per rubric_sha) unless task body content changed.
# ─────────────────────────────────────────────────────────────────────────────
arc_rescore() {
    local input="${1:-}"
    if [ -z "$input" ] || [ "$input" = "--help" ] || [ "$input" = "-h" ]; then
        echo "Usage:"
        echo "  fw arc rescore <arc-id>"
        echo ""
        echo "  Re-run the BVP estimator on every active member task of the arc."
        echo "  Updates bvp_scores_proposed: (advisory layer); never touches"
        echo "  bvp_scores: (sovereignty boundary — confirm with fw bvp confirm)."
        echo ""
        echo "  Automatically fired by 'fw arc approve-driver' as a consequence"
        echo "  of authorisation. Run standalone after bulk weight edits or"
        echo "  estimator-rubric changes."
        [ -z "$input" ] && return 2 || return 0
    fi

    input="$(_arc_normalize_input "$input")"
    _arc_validate_id "$input" || return 2
    _arc_exists "$input" || { echo "Error: arc '$input' not found" >&2; return 1; }

    # Resolve to slug form for membership lookup (arc_tasks_for accepts either).
    local members
    members=$(arc_tasks_for "$input")
    if [ -z "$members" ]; then
        echo "  (no member tasks for arc '$input' — rescore skipped)"
        return 0
    fi

    # Filter to active members only (completed-task scores are frozen).
    local active_members=""
    local tid
    while IFS= read -r tid; do
        [ -n "$tid" ] || continue
        # arc_tasks_for already unioned active+completed; filter here.
        if ls "$PROJECT_ROOT"/.tasks/active/"$tid"-*.md >/dev/null 2>&1; then
            active_members="${active_members}${tid}"$'\n'
        fi
    done <<< "$members"

    if [ -z "$active_members" ]; then
        echo "  (no active member tasks for arc '$input' — rescore skipped)"
        return 0
    fi

    local count=0 failed=0 est_err
    # T-3964: fw comes from the framework root. A consumer has no PROJECT_ROOT/bin/fw
    # (it is .agentic-framework/bin/fw), so the old fallback failed every estimate.
    local fw_bin="${FW_BIN:-${FRAMEWORK_ROOT:-$PROJECT_ROOT}/bin/fw}"
    echo "  Rescoring member tasks of arc '$input'..."
    while IFS= read -r tid; do
        [ -n "$tid" ] || continue
        # Tidy summary, but keep the estimator's last error line: a bare "failed"
        # is what hid the missing binary from 010.
        if est_err=$("$fw_bin" bvp estimate "$tid" 2>&1 >/dev/null); then
            count=$((count + 1))
        else
            failed=$((failed + 1))
            echo "    WARN: estimator failed on $tid: $(printf '%s\n' "$est_err" | grep -v '^[[:space:]]*$' | tail -1)" >&2
        fi
    done <<< "$active_members"

    if [ "$failed" -eq 0 ]; then
        echo "  OK: rescored $count active member task(s)."
        return 0
    else
        echo "  Rescored $count task(s), $failed failed. See stderr above." >&2
        return 1
    fi
}

# T-3429 (D-586): approve every proposed driver that passes review, in proposal
# order, stopping at the M2 cap of 3 and naming what it skipped.
#
# Serial on purpose: each approval changes the cap headroom and the dedup set
# the NEXT review reads, so the reviews cannot be batched up front — the second
# driver has to be judged against the arc as the first one left it.
_arc_approve_all_reviewed() {
    local id="$1" rationale_override="${2:-}"
    local f
    f="$(_arc_path "$id")"

    local names
    names=$(python3 - "$f" <<'PY'
import sys, yaml
d = yaml.safe_load(open(sys.argv[1])) or {}
for p in (d.get('proposed_scoped_drivers') or []):
    if isinstance(p, dict) and p.get('name'):
        print(p['name'])
PY
)
    if [ -z "$names" ]; then
        echo "No proposed scoped drivers on arc '$id' — nothing to approve."
        return 0
    fi

    local approved=0 failed=0 skipped=0
    local skipped_names=""
    while IFS= read -r dname; do
        [ -z "$dname" ] && continue
        local count
        count=$(python3 -c "
import yaml
d = yaml.safe_load(open('$f')) or {}
print(len(d.get('scoped_drivers') or []))
")
        if [ "$count" -ge 3 ]; then
            skipped=$((skipped + 1))
            skipped_names="$skipped_names$dname, "
            continue
        fi
        # Weight from the proposal (proposals use `weight:` or `weight_suggestion:`).
        local w rat
        w=$(python3 - "$f" "$dname" <<'PY'
import sys, yaml
d = yaml.safe_load(open(sys.argv[1])) or {}
for p in (d.get('proposed_scoped_drivers') or []):
    if isinstance(p, dict) and p.get('name') == sys.argv[2]:
        print(p.get('weight') or p.get('weight_suggestion') or 3)
        break
PY
)
        rat="$rationale_override"
        if [ -z "$rat" ]; then
            rat=$(python3 - "$f" "$dname" <<'PY'
import sys, yaml
d = yaml.safe_load(open(sys.argv[1])) or {}
for p in (d.get('proposed_scoped_drivers') or []):
    if isinstance(p, dict) and p.get('name') == sys.argv[2]:
        print((p.get('rationale') or '').strip())
        break
PY
)
        fi
        if arc_approve_driver "$id" "$dname" --weight "${w:-3}" --rationale "$rat"; then
            approved=$((approved + 1))
        else
            failed=$((failed + 1))
        fi
    done <<< "$names"

    echo ""
    echo "--all-reviewed on arc '$id': $approved approved, $failed refused by review, $skipped skipped."
    if [ "$skipped" -gt 0 ]; then
        echo "  Skipped (scoped_drivers: at the M2 cap of 3): ${skipped_names%, }"
        echo "  Free a slot first: fw arc remove-driver $id \"<name>\" --rationale \"<≥30 chars why>\""
    fi
    [ "$failed" -gt 0 ] && return 1
    return 0
}

_arc_approve_help() {
    echo "Usage:"
    echo "  fw arc approve-driver <arc-id> \"<name>\" [--weight N] [--rationale R]"
    echo "  fw arc approve-driver <arc-id> --all-reviewed"
    echo "  fw arc approve-driver <arc-id> --none --justification \"<≥30 chars>\""
    echo ""
    echo "  Appends to scoped_drivers: (cap 3, M2 weight ≤6, default weight=3)."
    echo "  On first approval — or on --none — flips arc status: draft → in-progress."
    echo ""
    echo "  DEFAULT PATH (T-3429, D-586): the external value-driver reviewer certifies"
    echo "  the driver — checks (a) scorable, (b) distinct, (c) distinguishes — and the"
    echo "  entry is recorded as approved_by: reviewer:<id> with the verdict attached."
    echo "  On FAIL nothing is approved and the failed checks are named."
    echo "    Preview a verdict: fw arc review-driver <arc-id> \"<name>\" --dry-run"
    echo "    --scoring-file P   give an ad-hoc driver (one with no proposal behind it) the"
    echo "                       scoring spec check (a) needs; schema in policy/value-drivers.yaml."
    echo "                       Stored inline as scoring: on the entry. On an already-approved"
    echo "                       driver it attaches the spec in place (operator path only, T-4473)"
    echo "    --all-reviewed     approve every proposed driver that passes, up to the cap"
    echo ""
    echo "  OVERRIDE PATH: --i-am-human / --from-watchtower approve WITHOUT the reviewer,"
    echo "  recorded as approved_by: human. The operator ruling made this the exception."
    echo ""
    echo "  --none --justification declares the arc has no scoped drivers worth tracking;"
    echo "  it stays §ACD-gated (a negative ruling is sovereign) and the justification is"
    echo "  logged to .context/audits/arc-scoped-driver-bypass.jsonl."
}

# T-4473 (010-termlink T-3472): persist a --scoring-file spec INLINE on a scoped
# driver. arc_approve_driver used to hand the file to the reviewer only and write
# an entry without `scoring:`; the estimator reads only an inline block
# (estimator.py load_scoring_spec), so every spec approved this way scored
# nothing. A relative path resolves against PROJECT_ROOT, as the reviewer's does.
# Modes: check (validate only), new (entry just appended), attach (entry already
# approved; approval fields untouched; --weight, if given, must match).
# Exit: 0 ok, 2 invalid spec / weight mismatch / did not round-trip, 3 not found.
_arc_persist_scoring() {
    local f="$1" name="$2" scoring_file="$3" mode="$4" weight="${5:-}"
    FW_ROOT_FOR_EST="${FRAMEWORK_ROOT:-$PROJECT_ROOT}" python3 - "$f" "$name" "$scoring_file" "$mode" "$weight" "$PROJECT_ROOT" <<'PY'
import datetime, importlib.util, os, sys
import yaml
fn, name, sfile, mode, weight, root = sys.argv[1:7]
est_path = os.path.join(os.environ["FW_ROOT_FOR_EST"], "agents/termlink/bvp-estimator/estimator.py")
spec = importlib.util.spec_from_file_location("bvp_estimator_persist", est_path)
est = importlib.util.module_from_spec(spec); spec.loader.exec_module(est)
spath = sfile if os.path.isabs(sfile) else os.path.join(root, sfile)
try:
    loaded = yaml.safe_load(open(spath).read()) or {}
except Exception as e:
    print(f"Error: --scoring-file {sfile}: unreadable ({type(e).__name__}: {e})", file=sys.stderr); sys.exit(2)
block = loaded.get("scoring") if isinstance(loaded, dict) and isinstance(loaded.get("scoring"), dict) else loaded
errors = est.validate_scoring_spec(block) if isinstance(block, dict) and block else ["empty or non-mapping spec"]
if errors:
    print(f"Error: --scoring-file {sfile} does not validate: {errors[0]}", file=sys.stderr); sys.exit(2)
if mode == "check":
    sys.exit(0)
try:
    from ruamel.yaml import YAML
    y = YAML(); y.preserve_quotes = True; y.indent(mapping=2, sequence=4, offset=2)
    with open(fn) as fh: data = y.load(fh)
except ImportError:
    y = None; data = yaml.safe_load(open(fn).read())
entry = next((sd for sd in (data.get("scoped_drivers") or []) if sd.get("name") == name), None)
if entry is None:
    print(f"Error: driver '{name}' not in scoped_drivers", file=sys.stderr); sys.exit(3)
if mode == "attach" and weight and int(weight) != int(entry.get("weight", -1)):
    print(f"Error: --weight {weight} differs from the approved weight {entry.get('weight')}; attaching a spec does not change weight", file=sys.stderr); sys.exit(2)
ts = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
entry["scoring"] = block
entry["scoring_source"] = sfile
entry["scoring_attached_at"] = ts
tmp = fn + ".tmp"
with open(tmp, "w") as fh:
    if y:
        y.dump(data, fh)
    else:
        yaml.safe_dump(data, fh, sort_keys=False, default_flow_style=False)
os.replace(tmp, fn)
# Round-trip: what the estimator will read must be what was validated.
reread = yaml.safe_load(open(fn).read()) or {}
e2 = next((sd for sd in (reread.get("scoped_drivers") or []) if sd.get("name") == name), None)
s2 = est.load_scoring_spec(e2)
if s2 is None or est.validate_scoring_spec(s2):
    print(f"Error: scoring spec for '{name}' did not survive the write", file=sys.stderr); sys.exit(2)
PY
}

_arc_approve_driver_acd_gate() {
    local verb="$1" i_am_human="$2" from_watchtower="$3"
    if [ "${CLAUDECODE:-}" = "1" ] && [ "$i_am_human" = "false" ] && [ "$from_watchtower" = "false" ]; then
        echo "Error: agents must not invoke 'fw arc $verb' directly (§ACD, M6)." >&2
        echo "" >&2
        echo "  Driver approval is policy-edit authority (D8 — sovereignty at policy-edit time)" >&2
        echo "  and belongs to the human, recorded via Watchtower." >&2
        echo "" >&2
        echo "  Overrides (mirror T-1259 inception-decide / T-1671 arc-close):" >&2
        echo "    --i-am-human       human typing into an agent session (rare)" >&2
        echo "    --from-watchtower  Flask backend POST" >&2
        return 1
    fi
    return 0
}

_arc_log_scoped_bypass() {
    local arc_id="$1" justification="$2"
    local log="$PROJECT_ROOT/.context/audits/arc-scoped-driver-bypass.jsonl"
    mkdir -p "$(dirname "$log")"
    local ts
    ts=$(_arc_now)
    # Escape any embedded double-quotes in the justification for JSON safety.
    local justification_safe
    justification_safe=$(printf '%s' "$justification" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read())[1:-1])')
    printf '{"arc_id":"%s","ts":"%s","justification":"%s","who":"%s","agent_session":%s}\n' \
        "$arc_id" "$ts" "$justification_safe" "${USER:-unknown}" \
        "$([ "${CLAUDECODE:-}" = "1" ] && echo true || echo false)" >> "$log"
}

_arc_flip_to_in_progress_if_draft() {
    local id="$1"
    local f
    f="$(_arc_path "$id")"
    local cur
    cur=$(_arc_status_from_file "$f")   # T-2968: a commented draft arc never auto-promoted
    if [ "$cur" = "draft" ]; then
        python3 - "$f" <<'PY'
import re, sys
fn = sys.argv[1]
text = open(fn).read()
new = re.sub(r'^status:\s*draft\s*$', 'status: in-progress', text, count=1, flags=re.MULTILINE)
open(fn, "w").write(new)
PY
        echo "  Arc status: draft → in-progress (driver decision recorded)."
    fi
}

# ─────────────────────────────────────────────────────────────────────────────
# T-5221 (slice 2 of inception T-5212): fw arc instantiate — an arc plus its tasks from a
# template arc and parameters, in one call. The template format is documented in
# lib/arc_instantiate.py (which expands it); the arc is written by arc_create and the tasks
# by `fw task create-batch`, so there is still one writer of each.
#
# Order: expand + validate everything (template, parameters, arc id free, headline mechanic,
# every task entry via create-batch --dry-run) → create the arc → create-batch the tasks
# (one id reservation, purpose "arc:<slug>") → set anchor_task. --dry-run stops after the
# validation and writes nothing.

_arc_template_path() {
    local t="$1"
    if [ -f "$t" ]; then
        printf '%s\n' "$t"
    elif [ -f "${ARCS_DIR}/templates/$t.yaml" ]; then
        printf '%s\n' "${ARCS_DIR}/templates/$t.yaml"
    else
        return 1
    fi
}

arc_instantiate() {
    local template="" dry_run=0
    local -a params=()
    while [ $# -gt 0 ]; do
        case "$1" in
            --param) [ $# -ge 2 ] || { echo "Error: --param needs k=v" >&2; return 2; }
                     params+=(--param "$2"); shift 2;;
            --param=*) params+=(--param "${1#--param=}"); shift;;
            --dry-run) dry_run=1; shift;;
            -h|--help) _arc_instantiate_help; return 0;;
            -*) echo "Unknown flag: $1" >&2; return 2;;
            *) [ -z "$template" ] && template="$1" || { echo "Unexpected arg: $1" >&2; return 2; }; shift;;
        esac
    done
    [ -n "$template" ] || { _arc_instantiate_help >&2; return 2; }
    local tpath
    tpath="$(_arc_template_path "$template")" || {
        echo "Error: template '$template' not found (a path, or ${ARCS_DIR}/templates/<name>.yaml)" >&2
        return 2
    }

    local tmp
    tmp="$(mktemp -d "${TMPDIR:-/tmp}/fw-arc-instantiate.XXXXXX")" || return 1
    # shellcheck disable=SC2064
    trap "rm -rf '$tmp'" RETURN
    python3 "$_ARC_LIB_DIR/arc_instantiate.py" --template "$tpath" "${params[@]}" \
        --out-dir "$tmp" > "$tmp/arc.fields" || return 2
    local -a f=()
    local x
    while IFS= read -r -d '' x; do f+=("$x"); done < "$tmp/arc.fields"
    local slug="${f[0]}" name="${f[1]}" desc="${f[2]}" hm="${f[3]}" start="${f[4]}" anchor="${f[5]}" count="${f[6]}"

    _arc_validate_id "$slug" || return 2
    if _arc_exists "$slug"; then
        echo "Error: arc '$slug' already exists at $(_arc_path "$slug") — nothing created" >&2
        return 1
    fi
    _arc_validate_headline_mechanic "$hm" || return 2

    local batch="$_ARC_FW_ROOT/agents/task-create/create-batch.sh"
    local purpose="arc:$slug"
    if [ "$dry_run" = "1" ]; then
        echo "arc instantiate: dry run — template $tpath"
        echo "  arc:   $slug  \"$name\"  (status $([ "$start" = 1 ] && echo in-progress || echo draft))"
        echo "  headline_mechanic: $hm"
        [ -n "$anchor" ] && echo "  anchor: task $anchor"
        bash "$batch" --spec "$tmp/spec.jsonl" --purpose "$purpose" --new-arc "$slug" --dry-run || return $?
        echo "  nothing written"
        return 0
    fi

    # Validate every task before the arc exists, so a bad entry leaves nothing behind.
    bash "$batch" --spec "$tmp/spec.jsonl" --purpose "$purpose" --new-arc "$slug" --dry-run > /dev/null || return $?

    local -a cargs=("$slug" --name "$name" --headline-mechanic "$hm")
    [ -n "$desc" ] && cargs+=(--description "$desc")
    [ "$start" = "1" ] && cargs+=(--start)
    arc_create "${cargs[@]}" || return $?

    local out rc=0
    out="$(bash "$batch" --spec "$tmp/spec.jsonl" --purpose "$purpose")" || rc=$?
    printf '%s\n' "$out"
    if [ "$rc" -ne 0 ]; then
        if ! grep -lq "^arc_id: $slug\$" "${TASKS_DIR:-$PROJECT_ROOT/.tasks}"/active/T-*.md 2>/dev/null; then
            # D-Immutability: an arc-NNN is never reused. Record it before the file goes,
            # so _arc_next_numeric_id still counts it (T-5221 review 11).
            local gone_id
            gone_id="$(awk '/^id:[[:space:]]*arc-[0-9]/ {print $2; exit}' "$(_arc_path "$slug")" 2>/dev/null)"
            [ -n "$gone_id" ] && printf '%s %s %s instantiate-rollback\n' "$gone_id" "$slug" \
                "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "${ARCS_DIR}/.retired-ids"
            rm -f "$(_arc_path "$slug")"
            echo "Error: no task was created; arc '$slug' removed again (${gone_id:-its id} stays retired)" >&2
        else
            echo "Error: some tasks of arc '$slug' were not created; see: $(_emit_user_command "task id reconcile")" >&2
        fi
        return "$rc"
    fi

    if [ -n "$anchor" ]; then
        local anchor_id
        anchor_id="$(printf '%s\n' "$out" | grep -oE '^  T-[0-9]+' | sed -n "${anchor}p" | tr -d ' ')"
        if [ -n "$anchor_id" ]; then
            # Portable rewrite (GNU-only `sed -i` failed silently on BSD/macOS), checked: the
            # anchor is reported only when the arc file holds it (T-5221 review 4).
            if python3 - "$(_arc_path "$slug")" "$anchor_id" <<'PY'
import os, re, sys
fn, tid = sys.argv[1], sys.argv[2]
text = open(fn).read()
new, n = re.subn(r'(?m)^anchor_task:.*$', lambda m: 'anchor_task: ' + tid, text, count=1)
if not n:
    sys.exit(1)
tmp = fn + '.anchor.tmp'
with open(tmp, 'w') as fh:
    fh.write(new)
os.replace(tmp, fn)
PY
            then
                echo "  anchor_task: ${anchor_id}"
            else
                echo "Warning: could not set anchor_task: ${anchor_id} in $(_arc_path "$slug") (no anchor_task: line?) — set it with fw arc" >&2
            fi
        fi
    fi
    echo "arc instantiate: arc '$slug' with $count task(s) from $(basename "$tpath")"
    return 0
}

_arc_instantiate_help() {
    cat <<'EOF'
Usage: fw arc instantiate <template> --param k=v [--param k=v ...] [--dry-run]

Create an arc and its tasks from a template arc plus parameters, in one call (T-5221).
<template> is a path, or a name under .context/arcs/templates/<name>.yaml. The format
(params, arc, tasks; {param} placeholders) is documented in lib/arc_instantiate.py.
The arc is created through `fw arc create`, the tasks through `fw task create-batch`
with one id reservation; every task carries arc_id: <the new arc>.
--dry-run validates everything and prints what would be created; it writes nothing.
EOF
}
