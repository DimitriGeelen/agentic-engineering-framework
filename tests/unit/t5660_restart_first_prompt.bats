#!/usr/bin/env bats
# T-5660 — an INTERACTIVE fresh restart may carry a first prompt, so a continuous
# run carries on instead of stopping at an empty prompt (operator ruling 2026-12-10).
#
# Precedence: armed directive > FW_RESTART_PROMPT (`off` disables all) > focus
# anchor goal 1 (read through lib/anchor.py) > .context/restart-prompt.md > nothing.
# Headless restarts and FW_RESTART_MODE=continue are untouched; the fw-<dir> session
# name is kept. The wrapper runs for real against a stub `claude` that records argv
# (one line per launch: argc, then each argument tab-separated), as in t3629.

export CLAUDE_FW_NO_SIDECAR=1

load ../test_helper

setup() {
    REPO="$FRAMEWORK_ROOT"
    WRAPPER="${REPO}/bin/claude-fw"
    TDIR="$(mktemp -d)"
    guard_project_root "$TDIR"
    mkdir -p "${TDIR}/.context/working" "${TDIR}/stubbin"
    git -C "$TDIR" init -q
    git -C "$TDIR" config user.email t@t.t
    git -C "$TDIR" config user.name t

    cat > "${TDIR}/stubbin/claude" <<'STUB'
#!/bin/bash
root=$(git rev-parse --show-toplevel 2>/dev/null)
{ printf '%s' "$#"; for a in "$@"; do printf '\t%s' "$a"; done; printf '\n'; } >> "${root}/.stub-argv"
exit 0
STUB
    chmod +x "${TDIR}/stubbin/claude"
    SIGNAL="${TDIR}/.context/working/.restart-requested"
    ARGV="${TDIR}/.stub-argv"
    BASE=$(printf '%s' "${TDIR##*/}" | tr -c 'A-Za-z0-9._-' '-')
    unset FW_RESTART_PROMPT FW_RESTART_MODE
}

teardown() { rm -rf "$TDIR"; }

write_signal() {   # $1 = optional directive
    python3 - "$SIGNAL" "${1:-}" <<'PY'
import json, sys, datetime
d = {"timestamp": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
     "session_id": "s1", "reason": "critical_budget_auto_handover", "tokens": 300000}
if sys.argv[2]:
    d["directive"] = sys.argv[2]
json.dump(d, open(sys.argv[1], "w"))
PY
}

arm() { printf 'enabled: true\ncurrent_iteration: 0\n' > "${TDIR}/.context/working/.continuous-mode.yaml"; }
arm_directive() { printf 'directive: %s\n' "$1" > "${TDIR}/.context/working/.next-directive.yaml"; }

# Build a valid anchor in the fixture through the lib itself (operator verb, run
# outside agent control on a throwaway repo — never this project's anchor).
anchor_goal() {
    env -u CLAUDECODE -u AI_AGENT python3 - "$REPO/lib" "$TDIR" "$1" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import anchor
anchor.set_goal(Path(sys.argv[2]), 1, sys.argv[3], "fixture words")
PY
}
anchor_no_goal() {
    env -u CLAUDECODE -u AI_AGENT python3 - "$REPO/lib" "$TDIR" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import anchor
anchor.park(Path(sys.argv[2]), "something", "later", "fixture words")
PY
}
prompt_file() { printf '%s\n' "$@" > "${TDIR}/.context/restart-prompt.md"; }

run_wrapper() {
    cd "$TDIR" || return 1
    run env PATH="${TDIR}/stubbin:${PATH}" HOME="$TDIR" \
        FW_NO_STARTUP_BANNER=1 FW_NO_TERMINATOR=1 \
        FW_MAX_RESTARTS=2 FW_RESTART_WINDOW=3600 \
        timeout 180 bash "$WRAPPER" "$@"
}

# The first relaunch (line 2 of the argv log).
relaunch() { sed -n 2p "$ARGV"; }
named_with() { printf '3\t-n\tfw-%s-r1\t%s' "$BASE" "$1"; }
ANCHOR_PROMPT_PREFIX="Run /resume. Then continue toward the anchor's goal 1: "

@test "no source: the budget restart argv is exactly as before (-n fw-<dir>-r1)" {
    write_signal
    run_wrapper
    [ "$(relaunch)" = "$(printf '2\t-n\tfw-%s-r1' "$BASE")" ]
    ! grep -q 'First prompt:' <<<"$output"
}

@test "file: .context/restart-prompt.md is passed, # lines and blanks dropped" {
    prompt_file "# a comment" "" "Carry on with the plan."
    write_signal
    run_wrapper
    [ "$(relaunch)" = "$(named_with 'Carry on with the plan.')" ]
    grep -q 'First prompt: .context/restart-prompt.md' <<<"$output"
}

@test "a file with only comments counts as no source" {
    prompt_file "# only a comment"
    write_signal
    run_wrapper
    [ "$(relaunch)" = "$(printf '2\t-n\tfw-%s-r1' "$BASE")" ]
}

@test "anchor goal 1 wins over the file" {
    anchor_goal "Ship the restart prompt"
    prompt_file "from the file"
    write_signal
    run_wrapper
    p="${ANCHOR_PROMPT_PREFIX}Ship the restart prompt. Before anything that needs the operator (Tier 0, inception decisions, releases), stop and ask."
    [ "$(relaunch)" = "$(named_with "$p")" ]
    grep -q "First prompt: derived from the focus anchor's goal 1" <<<"$output"
}

@test "the source is also logged to .context/working/.compact-log" {
    prompt_file "from the file"
    write_signal
    run_wrapper
    grep -q 'restart #1: first prompt from file (T-5660)' "${TDIR}/.context/working/.compact-log"
}

@test "an anchor with no goals falls through to the file" {
    anchor_no_goal
    prompt_file "from the file"
    write_signal
    run_wrapper
    [ "$(relaunch)" = "$(named_with 'from the file')" ]
}

@test "an invalid anchor falls through to the file" {
    mkdir -p "${TDIR}/.context/project"
    printf 'not: [valid\n' > "${TDIR}/.context/project/anchor.yaml"
    prompt_file "from the file"
    write_signal
    run_wrapper
    [ "$(relaunch)" = "$(named_with 'from the file')" ]
}

@test "FW_RESTART_PROMPT wins over the anchor and the file" {
    anchor_goal "Ship the restart prompt"
    prompt_file "from the file"
    write_signal
    FW_RESTART_PROMPT="from env" run_wrapper
    [ "$(relaunch)" = "$(named_with 'from env')" ]
    grep -q 'First prompt: FW_RESTART_PROMPT' <<<"$output"
}

@test "the armed directive wins over FW_RESTART_PROMPT" {
    write_signal "do the directive"
    FW_RESTART_PROMPT="from env" run_wrapper
    [ "$(relaunch)" = "$(named_with 'do the directive')" ]
    grep -q 'First prompt: the armed directive' <<<"$output"
}

@test "FW_RESTART_PROMPT=off disables everything, the directive included" {
    anchor_goal "Ship the restart prompt"
    prompt_file "from the file"
    write_signal "do the directive"
    FW_RESTART_PROMPT=off run_wrapper
    [ "$(relaunch)" = "$(printf '2\t-n\tfw-%s-r1' "$BASE")" ]
    ! grep -q 'First prompt:' <<<"$output"
}

@test "a prompt starting with '-' is not passed as an option" {
    prompt_file "- first item"
    write_signal
    run_wrapper
    [ "$(relaunch)" = "$(named_with ' - first item')" ]
}

@test "re-arm (clean exit, armed run): directive from .next-directive.yaml is the first prompt" {
    arm
    arm_directive "rearm directive"
    run_wrapper
    [ "$(relaunch)" = "$(named_with 'rearm directive')" ]
}

@test "re-arm without a directive uses the file" {
    arm
    prompt_file "from the file"
    run_wrapper
    [ "$(relaunch)" = "$(named_with 'from the file')" ]
}

@test "headless restart is unchanged: -p <directive>, no name, no first-prompt line" {
    prompt_file "from the file"
    write_signal "headless directive"
    FW_RESTART_PROMPT="from env" run_wrapper -p "start"
    [ "$(relaunch)" = "$(printf '2\t-p\theadless directive')" ]
    ! grep -q 'First prompt:' <<<"$output"
}

@test "headless restart with no directive still refuses (exit 1) even with a prompt source" {
    prompt_file "from the file"
    write_signal
    FW_RESTART_PROMPT="from env" run_wrapper -p "start"
    [ "$status" -eq 1 ]
    [ "$(wc -l < "$ARGV")" -eq 1 ]
}

@test "FW_RESTART_MODE=continue is unchanged: no first prompt is added" {
    prompt_file "from the file"
    write_signal
    FW_RESTART_MODE=continue run_wrapper
    [ "$(relaunch)" = "$(printf '2\t-n\tfw-%s-r1' "$BASE")" ]
    ! grep -q 'First prompt:' <<<"$output"
}

@test "wrapper parses" {
    bash -n "$WRAPPER"
}
