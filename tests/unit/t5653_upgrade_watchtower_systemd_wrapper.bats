#!/usr/bin/env bats
# T-5653 — the T-5647 upgrade step was silent for ring20's systemd-managed
# Watchtower (be.110, msgs 77e89f75 / 92dc902a). ring20-watchtower.service runs a
# project wrapper (python3 <project>/bin/serve-watchtower-with-access-log.py), so
# the command line has no "web.app": fw_pid_same_process said "not ours" and
# fw_watchtower_refresh_after_upgrade returned 0 before it reached the systemd
# check. A pid living in the cgroup of the Watchtower unit is now recognised
# first, whatever its command line.
#
# No live Watchtower is read or touched: the "server" is a sleep, the launcher is
# a stub (FW_WATCHTOWER_SH), proc/cgroup/unit dirs are fakes.

setup() {
    FWROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    T="$(mktemp -d)"
    PROJ="$T/proj"; VEND="$PROJ/.agentic-framework"
    mkdir -p "$PROJ/.context/working" "$VEND/web/templates" "$VEND/bin" "$PROJ/bin"
    : > "$VEND/bin/fw"
    export FW_WATCHTOWER_PROC_DIR="$T/proc" FW_WATCHTOWER_SELF_CGROUP="$T/self.cgroup" FW_WATCHTOWER_UNIT_DIRS="$T/units"
    mkdir -p "$FW_WATCHTOWER_PROC_DIR" "$FW_WATCHTOWER_UNIT_DIRS"
    echo "0::/user.slice/session-1.scope" > "$FW_WATCHTOWER_SELF_CGROUP"
    CALLS="$T/calls"
    export FW_WATCHTOWER_SH="$T/watchtower.sh"
    cat > "$FW_WATCHTOWER_SH" <<EOF
#!/usr/bin/env bash
echo "\$1 \$PROJECT_ROOT" >> "$CALLS"
exit 0
EOF
    chmod +x "$FW_WATCHTOWER_SH"
    # shellcheck source=/dev/null
    source "$FWROOT/lib/watchtower-ensure.sh"
    SERVER=""
}

teardown() {
    [ -n "$SERVER" ] && kill -KILL "$SERVER" 2>/dev/null
    rm -rf "${T:?}"
    return 0
}

# A live process with ring20's wrapper command line (no "web.app"), in <cgroup>,
# working directory <cwd> (default: the vendored tree, as on ring20).
_wrapper_server() {
    local cg="$1" cwd="${2:-$VEND}"
    ( cd "$cwd" && exec -a "python3 $PROJ/bin/serve-watchtower-with-access-log.py" sleep 300 ) &
    SERVER=$!
    echo "$SERVER" > "$PROJ/.context/working/watchtower.pid"
    mkdir -p "$FW_WATCHTOWER_PROC_DIR/$SERVER"
    echo "0::$cg" > "$FW_WATCHTOWER_PROC_DIR/$SERVER/cgroup"
    ln -s "$cwd" "$FW_WATCHTOWER_PROC_DIR/$SERVER/cwd"
    sleep 0.3
}
_stale()   { touch -d "@$(( $(date +%s) + 60 ))" "$VEND/web/templates/x.html"; }
_current() { touch -d "@1000000000" "$VEND/web/templates/x.html"; }

@test "t5653: systemd unit + wrapper command line + stale -> NOTE with systemctl line, rc 3, no restart" {
    _wrapper_server /system.slice/ring20-watchtower.service; _stale
    run fw_watchtower_refresh_after_upgrade "$PROJ" "$VEND"
    [ "$status" -eq 3 ]
    [ ! -e "$CALLS" ]
    [ "${#lines[@]}" -eq 1 ]
    [[ "$output" == *"NOTE  Watchtower (pid $SERVER) still serves the pre-upgrade web/ code"* ]]
    [[ "$output" == *"run: systemctl restart ring20-watchtower.service"* ]]
}

@test "t5653: systemd unit + wrapper command line + current -> silent, rc 0" {
    _wrapper_server /system.slice/ring20-watchtower.service; _current
    run fw_watchtower_refresh_after_upgrade "$PROJ" "$VEND"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
    [ ! -e "$CALLS" ]
}

@test "t5653: unit named without 'watchtower' but whose unit file runs one -> NOTE, rc 3" {
    printf '[Service]\nWorkingDirectory=%s\nExecStart=/usr/bin/python3 %s/bin/serve-watchtower-with-access-log.py\n' \
        "$VEND" "$PROJ" > "$FW_WATCHTOWER_UNIT_DIRS/dash.service"
    _wrapper_server /system.slice/dash.service; _stale
    run fw_watchtower_refresh_after_upgrade "$PROJ" "$VEND"
    [ "$status" -eq 3 ]
    [[ "$output" == *"run: systemctl restart dash.service"* ]]
    [ ! -e "$CALLS" ]
}

@test "t5653: systemd unit with WorkingDirectory=<project root> -> still NOTE, rc 3" {
    _wrapper_server /system.slice/ring20-watchtower.service "$PROJ"; _stale
    run fw_watchtower_refresh_after_upgrade "$PROJ" "$VEND"
    [ "$status" -eq 3 ]
    [[ "$output" == *"run: systemctl restart ring20-watchtower.service"* ]]
}

@test "t5653: reused pid in an unrelated service (cron.service), no web.app -> untouched, silent" {
    _wrapper_server /system.slice/cron.service; _stale
    run fw_watchtower_refresh_after_upgrade "$PROJ" "$VEND"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
    [ ! -e "$CALLS" ]
}

@test "t5653: reused pid in the caller's own unit -> untouched, silent" {
    echo "0::/system.slice/ring20-watchtower.service" > "$FW_WATCHTOWER_SELF_CGROUP"
    _wrapper_server /system.slice/ring20-watchtower.service; _stale
    run fw_watchtower_refresh_after_upgrade "$PROJ" "$VEND"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
    [ ! -e "$CALLS" ]
}
