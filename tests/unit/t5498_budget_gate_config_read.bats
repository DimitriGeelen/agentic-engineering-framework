#!/usr/bin/env bats
# T-5498 — at critical, a session may READ its config (`fw config get KEY`,
# `fw config list`) but may never SET it. The window is the operator's setting;
# an agent raising its own cap to escape the gate is the failure this pins.
#
# Three paths decide a Bash call at critical, and each is driven end to end
# through the real hook (stdin JSON -> exit code):
#   1. full classifier   lib/cmd_classify.py
#   2. degraded regex    the hook's inline python when cmd_classify cannot import
#   3. parser-dead       _budget_cmd_wrapup, python3 dead and a cached critical

# Resolved at file load from this file's own path: ALLOWED below is expanded
# before setup() runs, so it must not lean on an exported FRAMEWORK_ROOT (T-5645).
T5498_REPO="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"

setup() {
    FRAMEWORK_ROOT="$T5498_REPO"
    GATE="$FRAMEWORK_ROOT/agents/context/budget-gate.sh"
    WORK="$(mktemp -d -t t5498-XXXXXX)"
    mkdir -p "$WORK/.context/working" "$WORK/.tasks/active" "$WORK/stub" "$WORK/home"
    printf '{"level":"critical","tokens":290000,"timestamp":%s,"source":"test"}' \
        "$(date +%s)" > "$WORK/.context/working/.budget-status"
    printf '#!/bin/bash\nexit 1\n' > "$WORK/stub/python3"
    chmod +x "$WORK/stub/python3"
    # Consumer fixture: the project's own vendored launcher.
    mkdir -p "$WORK/.agentic-framework/bin"
    printf '#!/bin/bash\nexit 0\n' > "$WORK/.agentic-framework/bin/fw"
    chmod +x "$WORK/.agentic-framework/bin/fw"
}

teardown() { rm -rf "$WORK"; }

_payload() {
    python3 -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":"Bash","cwd":sys.argv[2],"tool_input":{"command":sys.argv[1]}}))' "$1" "${PCWD:-$FRAMEWORK_ROOT}"
}

# Path 1: full classifier.
full() {
    _payload "$1" > "$WORK/in.json"
    PROJECT_ROOT="$WORK" FW_CHECKPOINT_SH=/bin/true bash "$GATE" < "$WORK/in.json" >/dev/null 2>&1
}

# Path 2: degraded — mirror framework root without cmd_classify.py.
degraded() {
    if [ ! -d "$WORK/fw" ]; then
        mkdir -p "$WORK/fw/lib" "$WORK/fw/agents/context"
        local f
        for f in "$FRAMEWORK_ROOT"/lib/*; do
            [ "$(basename "$f")" = "cmd_classify.py" ] && continue
            ln -s "$f" "$WORK/fw/lib/$(basename "$f")"
        done
        ln -s "$GATE" "$WORK/fw/agents/context/budget-gate.sh"
    fi
    _payload "$1" > "$WORK/in.json"
    DOUT=$(PROJECT_ROOT="$WORK" FW_CHECKPOINT_SH=/bin/true bash "$WORK/fw/agents/context/budget-gate.sh" < "$WORK/in.json" 2>&1)
}

# Path 3: parser-dead (python3 stub exits 1, cached critical).
dead() {
    _payload "$1" > "$WORK/in.json"
    PATH="$WORK/stub:$PATH" PROJECT_ROOT="$WORK" CONTEXT_DIR="$WORK/.context" HOME="$WORK/home" \
        FW_CHECKPOINT_SH=/bin/true bash "$GATE" < "$WORK/in.json" >/dev/null 2>&1
}

ALLOWED=(
    "fw config get CONTEXT_WINDOW"
    "fw config list"
    "./bin/fw config get CONTEXT_WINDOW"
    "$T5498_REPO/bin/fw config list"
)

BLOCKED=(
    "fw config set CONTEXT_WINDOW 2000000"
    "bin/fw config set CONTEXT_WINDOW 2000000"
    ".agentic-framework/bin/fw config set PORT 3001"
    "fw config"
    "fw config get"
    "fw config unset CONTEXT_WINDOW"
    "fw config get CONTEXT_WINDOW extra"
    "fw config list --all"
    "fw config get X && rm -rf y"
    "fw config get X; touch z"
    "fw config get X || touch z"
    "fw config get \$(touch z)"
    "fw config get \`touch z\`"
    "fw config get X > out.txt"
    "fw config get 'X' ; fw config set CONTEXT_WINDOW 9"
)

@test "t5498: full classifier allows config get/list" {
    for c in "${ALLOWED[@]}"; do
        full "$c" || { echo "expected ALLOWED: $c" >&2; return 1; }
    done
}

@test "t5498: the absolute-path ALLOWED case is built from this file's repo, not the caller's env (T-5645)" {
    # ALLOWED is expanded at file load, before setup(). It must not depend on an
    # exported FRAMEWORK_ROOT: on node1 that was unset and the case read /bin/fw.
    local last="${ALLOWED[${#ALLOWED[@]}-1]}"
    [ "$last" = "$FRAMEWORK_ROOT/bin/fw config list" ] || {
        echo "absolute-path case is '$last', expected '$FRAMEWORK_ROOT/bin/fw config list'" >&2; return 1; }
}

@test "t5498: full classifier refuses config set and chained or quoted tricks" {
    for c in "${BLOCKED[@]}"; do
        if full "$c"; then echo "expected BLOCKED: $c" >&2; return 1; fi
    done
}

@test "t5498: full classifier keeps the existing chaining rule for allowed segments" {
    # Two allowed segments chained: allowed, exactly as git status && git log is.
    full "fw config get CONTEXT_WINDOW && git status"
    # A pipe into a read-only sink: allowed, as for every other allowed verb.
    full "fw config list | grep CONTEXT"
}

@test "t5498: consumer form .agentic-framework/bin/fw config get is allowed, set refused" {
    PCWD="$WORK"
    full ".agentic-framework/bin/fw config get CONTEXT_WINDOW"
    full ".agentic-framework/bin/fw config list"
    if full ".agentic-framework/bin/fw config set CONTEXT_WINDOW 2000000"; then return 1; fi
    degraded ".agentic-framework/bin/fw config get CONTEXT_WINDOW"
    dead ".agentic-framework/bin/fw config get CONTEXT_WINDOW"
    if dead ".agentic-framework/bin/fw config set CONTEXT_WINDOW 9"; then return 1; fi
}

@test "t5498: degraded classifier allows config get/list and refuses set" {
    for c in "${ALLOWED[@]}"; do
        degraded "$c" || { echo "expected ALLOWED (degraded): $c" >&2; echo "$DOUT" >&2; return 1; }
    done
    for c in "${BLOCKED[@]}"; do
        if degraded "$c"; then echo "expected BLOCKED (degraded): $c" >&2; return 1; fi
    done
    # Proves the degraded path was the one taken.
    degraded "npm run build" || true
    echo "$DOUT" | grep -q "classifier degraded"
}

@test "t5498: parser-dead fallback allows config get/list and refuses set" {
    for c in "${ALLOWED[@]}"; do
        dead "$c" || { echo "expected ALLOWED (parser-dead): $c" >&2; return 1; }
    done
    for c in "${BLOCKED[@]}"; do
        if dead "$c"; then echo "expected BLOCKED (parser-dead): $c" >&2; return 1; fi
    done
}
