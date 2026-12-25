#!/bin/bash
# lib/render_surface.sh
#
# Render-surface predicate (T-1766, P-013). Decides whether a task touches
# the human-review rendering surface — surfaces where what the human sees
# depends on layout/CSS/template choices that no deterministic test can
# fully capture.
#
# Contract: a "render surface" file is one whose change affects what a
# human sees on a Watchtower review/task/inception/approvals page. The
# subjective question — "does this look right?" — must be answered by
# eyes, not by tests. Tasks touching these files must declare at least
# one [REVIEW] Human AC so the human review path catches the visual
# layer.
#
# Single source of truth: RENDER_SURFACE_PATTERNS. Other consumers
# (lint checks, audit, future CI) source this lib instead of duplicating
# the pattern list. Drift between consumers was the T-1764 root cause.
#
# Public API:
#
#   task_touches_render_surface <task_file>
#       Return 0 (yes) if task's frontmatter `components`, body file
#       references, or `## Verification` block mention any path matching
#       RENDER_SURFACE_PATTERNS. Return 1 (no) otherwise.
#
#   render_surface_files_in <task_file>
#       Print one matched render-surface path per line.

# Guard against double-sourcing
[[ -n "${_FW_RENDER_SURFACE_LOADED:-}" ]] && return 0
_FW_RENDER_SURFACE_LOADED=1

# Render-surface path patterns (glob-style, matched as bash extglob via
# `case` statements). Single source of truth for any consumer that needs
# to know "does this file affect the human-review render?"
#
# Adding a new pattern? Update the list AND extend
# tests/unit/test_render_surface_gate.bats with a fixture covering it.
RENDER_SURFACE_PATTERNS=(
    "web/templates/*.html"
    "web/templates/*.j2"
    "web/static/*.css"
    "web/static/*.js"
    "web/blueprints/*.py"
    "web/shared.py"
    "web/app.py"
    "web/embeddings.py"
    "web/search.py"
    "web/search_utils.py"
)


_render_surface_path_matches() {
    local path="$1"
    local pat
    for pat in "${RENDER_SURFACE_PATTERNS[@]}"; do
        # shellcheck disable=SC2053  # glob match intentional
        case "$path" in
            $pat) return 0 ;;
        esac
    done
    return 1
}


_render_surface_extract_task_id() {
    # Echo the task id (e.g. T-2056) from a task file's frontmatter or filename.
    local task_file="$1"
    local tid
    # Prefer frontmatter id: T-NNN
    tid=$(awk '/^---$/{n++; next} n==1 && /^id:[[:space:]]*T-[0-9]+/{print $2; exit}' "$task_file" 2>/dev/null)
    if [[ -z "$tid" ]]; then
        # Fall back to filename T-NNN-*.md
        tid=$(basename "$task_file" 2>/dev/null | grep -oE '^T-[0-9]+' | head -1)
    fi
    echo "$tid"
}

# Directory of this lib, captured at source time: the ownership helper lives
# beside it (lib/task_commits.py), in the framework repo and in a vendored copy.
_RENDER_SURFACE_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

_render_surface_git_touched_paths() {
    # Print, each ended by NUL (a file name may hold a newline, T-5892), every
    # file touched by a commit that BELONGS to the given task id. Nothing when
    # $1 is empty, there is no git repository, or no commit belongs to the task
    # (brand-new task, first-close case; the caller then falls back to the task
    # body). Non-zero when git could not say, with the reason on stderr: that is
    # not "no files", and the callers below treat it as touching the surface.
    #
    # Ownership is lib/task_commits.py's single definition (T-3189): the
    # SUBJECT opens with a task-id list naming the task ("T-XXX: ...",
    # "T-1, T-2: close"). A body "Ref: T-XXX" or a mid-subject mention is a
    # cross-reference, not authorship. T-3198/T-3904 narrowed this path to
    # subject-prefixed commits but kept mention fallbacks for tasks with no
    # prefixed commit; those fallbacks are what still donated a referencing
    # commit's files, so they are gone rather than narrowed again.
    local task_id="$1"
    [[ -z "$task_id" ]] && return 0
    python3 "$_RENDER_SURFACE_LIB_DIR/task_commits.py" files "$task_id" -z \
        --root "$(env -u GIT_DIR -u GIT_WORK_TREE git rev-parse --show-toplevel 2>/dev/null || pwd)"
}

_render_surface_matches() {
    # The render-surface files of a task, one per line (a newline inside a name
    # shown as \n). Source: git history; the body + components scan only when
    # git answers that the task has no files. Returns 3 when git could not say.
    #
    # Git is the primary signal (T-2061, L-435): the body scan cannot tell
    # "task modifies X" from "task discusses X", and a task whose entire point
    # is "X is intentionally untouched" still tripped the gate on prose.
    local task_file="$1" list p
    list=$(mktemp) || return 3
    if ! _render_surface_git_touched_paths "$(_render_surface_extract_task_id "$task_file")" > "$list"; then
        rm -f "$list"
        return 3
    fi
    if [[ ! -s "$list" ]]; then
        { _render_surface_body_candidates "$task_file" || true; } | tr '\n' '\0' > "$list"
    fi
    while IFS= read -r -d '' p; do
        [[ -z "$p" ]] && continue
        if _render_surface_path_matches "$p"; then
            printf '%s\n' "${p//$'\n'/\\n}"
        fi
    done < "$list"
    rm -f "$list"
}

_render_surface_body_candidates() {
    # Fallback: body + components scan (the legacy primary signal).
    # Used only when git evidence is empty — preserves first-close and test
    # fixture behaviour. Body-text mentions on tasks WITH git history are
    # ignored to fix L-435 false-positive class (T-2061).
    local task_file="$1"
    python3 - "$task_file" <<'PY'
import re, sys, yaml
fp = sys.argv[1]
with open(fp) as f:
    text = f.read()

# Frontmatter components list
fm_match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
components = []
if fm_match:
    try:
        fm = yaml.safe_load(fm_match.group(1)) or {}
        comps = fm.get("components", []) or []
        if isinstance(comps, list):
            components = [str(c).strip() for c in comps if c]
    except Exception:
        pass

# Body file references — any token matching a path-like shape.
# Conservative: only relative paths starting with a known repo dir.
# HTML comments are template guidance, not work done (T-4307): the task
# template's own comment names web/app.py, which must not trip the gate.
body = text[fm_match.end():] if fm_match else text
body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
body_paths = re.findall(
    r"(?:^|[\s`'\"\(])((?:web|lib|bin|agents|tests|tools|prompts|policy|deploy|docs|\.tasks|\.context|\.fabric)/[A-Za-z0-9_/.-]+\.(?:html|j2|css|js|py|md|yaml|yml|sh|bats|json|toml))",
    body
)
candidates = list(dict.fromkeys(components + body_paths))
print("\n".join(candidates))
PY
}

task_touches_render_surface() {
    local task_file="$1" found
    [[ -f "$task_file" ]] || return 1
    if ! found=$(_render_surface_matches "$task_file"); then
        echo "render surface: git could not say which files this task changed; treated as touching it" >&2
        return 0
    fi
    [[ -n "$found" ]]
}


render_surface_files_in() {
    local task_file="$1"
    [[ -f "$task_file" ]] || return 1
    _render_surface_matches "$task_file" || echo "(git could not say which files this task changed)"
}
