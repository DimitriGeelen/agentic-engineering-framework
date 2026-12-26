#!/usr/bin/env bats
# T-5438 — claude-fw --termlink tags its session with project=<name> as well as
# fw-project=<hash> (T-3693, unchanged), at spawn and again on every auto-restart.
#
# Unit legs source the helpers out of bin/claude-fw; the spawn leg drives the REAL
# wrapper against a stub `termlink` that logs its argv. No live session is touched.

export CLAUDE_FW_NO_SIDECAR=1   # T-3747: no always-on sidecar under a fixture

setup() {
    FRAMEWORK_ROOT="$(cd "${BATS_TEST_DIRNAME}/../.." && pwd)"
    SRC="$FRAMEWORK_ROOT/bin/claude-fw"
    STATE="$(mktemp -d)"
    BINDIR="$(mktemp -d)"
    BASE="$(mktemp -d)"
    cat > "$BINDIR/termlink" <<STUB
#!/bin/bash
printf '%s\n' "\$*" >> "$STATE/calls"
case "\$1" in
    pty)
        [ "\$2" = "inject" ] && printf '%s\\n' "\$4" > "$STATE/inject.last"
        if [ "\$2" = "output" ]; then
            tok=\$(sed -E 's/.*__CLAUDE_FW_EXIT_([A-Za-z0-9]+)_%s__.*/\\1/' "$STATE/inject.last" 2>/dev/null)
            printf '__CLAUDE_FW_EXIT_%s_0__\n' "\$tok"
        fi
        exit 0 ;;
    *) exit 0 ;;
esac
STUB
    chmod +x "$BINDIR/termlink"
}

teardown() {
    rm -rf "${STATE:-/nonexistent}" "${BINDIR:-/nonexistent}" "${BASE:-/nonexistent}"
    return 0
}

load_helpers() {
    eval "$(sed -n '/^_fw_project_tag() {/,/^}/p;/^_fw_project_name_tag() {/,/^}/p;/^_fw_project_pid_tag() {/,/^}/p;/^_cfw_project_tags() {/,/^}/p;/^termlink_retag() {/,/^}/p' "$SRC")"
}

mkproj() {  # $1 = directory name under $BASE
    mkdir -p "$BASE/$1/.context/working"
    touch "$BASE/$1/.framework.yaml"
    (cd "$BASE/$1" && pwd -P)
}

expected_hash_tag() {
    printf 'fw-project=%s' "$(printf '%s' "$1" | sha256sum | cut -c1-16)"
}

@test "tag list holds the unchanged hash tag and project=<basename>" {
    load_helpers
    root=$(mkproj "050-my-project")
    PROJECT_ROOT="$root" run _cfw_project_tags
    [ "$status" -eq 0 ]
    [ "$output" = "$(expected_hash_tag "$root"),project=050-my-project" ]
}

@test "hash tag is byte-identical to the T-3693 form" {
    load_helpers
    root=$(mkproj "proj")
    PROJECT_ROOT="$root" run _fw_project_tag
    [ "$output" = "$(expected_hash_tag "$root")" ]
}

@test "name is sanitised: spaces, commas, = and : become single dashes" {
    load_helpers
    root=$(mkproj "My Proj, v2=x:y")
    PROJECT_ROOT="$root" run _fw_project_name_tag
    [ "$output" = "project=My-Proj-v2-x-y" ]
    [[ "$output" != *","* ]]
}

@test "name is sanitised: odd characters collapse and edge dashes are trimmed" {
    load_helpers
    root=$(mkproj " (weird)  name! ")
    PROJECT_ROOT="$root" run _fw_project_name_tag
    [ "$output" = "project=weird-name" ]
}

@test "a name with nothing usable gives no name tag, hash tag alone" {
    load_helpers
    root=$(mkproj "!!!")
    PROJECT_ROOT="$root" run _cfw_project_tags
    [ "$output" = "$(expected_hash_tag "$root")" ]
}

@test "without PROJECT_ROOT the root walk finds the .framework.yaml ancestor" {
    load_helpers
    root=$(mkproj "walked")
    mkdir -p "$root/sub/dir"
    cd "$root/sub/dir"
    unset PROJECT_ROOT
    run _cfw_project_tags
    [ "$output" = "$(expected_hash_tag "$root"),project=walked" ]
}

@test "restart retag re-applies both tags with --add on the session" {
    load_helpers
    root=$(mkproj "retag-proj")
    PATH="$BINDIR:$PATH" PROJECT_ROOT="$root" TERMLINK_SESSION="claude-master-42" termlink_retag
    grep -qxF "tag claude-master-42 --add $(expected_hash_tag "$root") --add project=retag-proj" "$STATE/calls"
}

@test "restart retag is a silent no-op without a session, and tolerates a failing termlink" {
    load_helpers
    root=$(mkproj "p")
    PATH="$BINDIR:$PATH" PROJECT_ROOT="$root" TERMLINK_SESSION="" termlink_retag
    [ ! -s "$STATE/calls" ]
    printf '#!/bin/bash\nexit 1\n' > "$BINDIR/termlink"
    PATH="$BINDIR:$PATH" PROJECT_ROOT="$root" TERMLINK_SESSION="s" run termlink_retag
    [ "$status" -eq 0 ]
    [ -z "$output" ]
}

@test "the restart loop calls termlink_retag before injecting, only on restarts" {
    grep -q '\[ "${restart_count:-0}" -gt 0 \] && termlink_retag' "$SRC"
    retag=$(grep -n 'termlink_retag   # T-5438' "$SRC" | cut -d: -f1)
    inject=$(grep -n 'termlink_inject "${_tl_pin}' "$SRC" | cut -d: -f1)
    [ -n "$retag" ] && [ -n "$inject" ] && [ "$retag" -lt "$inject" ]
}

@test "real wrapper: termlink spawn carries master,claude,framework,fw-project=<hash>,project=<name>" {
    root=$(mkproj "spawn proj")
    cd "$root"
    run timeout 90 env PATH="$BINDIR:$PATH" FW_NO_STARTUP_BANNER=1 PROJECT_ROOT="$root" \
        bash "$SRC" --termlink --no-restart -p "hello"
    spawn=$(grep '^spawn ' "$STATE/calls")
    [[ "$spawn" == *"--tags master,claude,framework,$(expected_hash_tag "$root"),project=spawn-proj "* ]]
}
