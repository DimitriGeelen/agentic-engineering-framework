#!/usr/bin/env bats
# T-5647 — fw upgrade left a running Watchtower on the pre-upgrade web/ code
# (skills-manager be.109: T-5637's closed /terminal page stayed open until a
# manual `fw watchtower restart`). fw_watchtower_refresh_after_upgrade
# (lib/watchtower-ensure.sh), called by lib/upgrade.sh after the vendor step,
# restarts a stale own-scope Watchtower, leaves a systemd-managed one to systemd
# (printing the systemctl line), and is silent when none runs or it is current.
#
# No live Watchtower is read or touched: the "server" is a sleep whose argv names
# web.app, the launcher is a stub (FW_WATCHTOWER_SH), cgroup/unit dirs are fakes.

setup() {
    FWROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    T="$(mktemp -d)"
    PROJ="$T/proj"; VEND="$PROJ/.agentic-framework"
    mkdir -p "$PROJ/.context/working" "$VEND/web/templates" "$VEND/bin"
    : > "$VEND/bin/fw"
    export FW_WATCHTOWER_PROC_DIR="$T/proc" FW_WATCHTOWER_SELF_CGROUP="$T/self.cgroup" FW_WATCHTOWER_UNIT_DIRS="$T/units"
    mkdir -p "$FW_WATCHTOWER_PROC_DIR" "$FW_WATCHTOWER_UNIT_DIRS"
    echo "0::/user.slice/session-1.scope" > "$FW_WATCHTOWER_SELF_CGROUP"
    CALLS="$T/calls"
    export FW_WATCHTOWER_SH="$T/watchtower.sh" STUB_RC=0
    cat > "$FW_WATCHTOWER_SH" <<EOF
#!/usr/bin/env bash
echo "\$1 \$PROJECT_ROOT" >> "$CALLS"
[ "\$1" = restart ] && echo 4242 > "\$PROJECT_ROOT/.context/working/watchtower.pid"
echo "stub \$1 output"
exit \$STUB_RC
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

_server() {   # a live process whose cmdline names web.app, cwd = the vendored tree
    ( cd "$VEND" && exec -a "python3 -m web.app" sleep 300 ) &
    SERVER=$!
    echo "$SERVER" > "$PROJ/.context/working/watchtower.pid"
    mkdir -p "$FW_WATCHTOWER_PROC_DIR/$SERVER"
    echo "0::/aef.slice/aef-watchtower-1-2.scope" > "$FW_WATCHTOWER_PROC_DIR/$SERVER/cgroup"
    ln -s "$VEND" "$FW_WATCHTOWER_PROC_DIR/$SERVER/cwd"
    sleep 0.3
}
_stale()   { touch -d "@$(( $(date +%s) + 60 ))" "$VEND/web/templates/x.html"; }
_current() { touch -d "@1000000000" "$VEND/web/templates/x.html"; }
_restarts() { [ -f "$CALLS" ] || { echo 0; return; }; grep -c '^restart ' "$CALLS" || true; }

@test "t5647: stale own-scope Watchtower -> restart called once, one OK line" {
    _server; _stale
    run fw_watchtower_refresh_after_upgrade "$PROJ" "$VEND"
    [ "$status" -eq 0 ]
    [ "$(_restarts)" -eq 1 ]
    grep -q "^restart $PROJ\$" "$CALLS"
    [ "${#lines[@]}" -eq 1 ]
    [[ "$output" == *"OK    Watchtower restarted (pid $SERVER -> 4242)"* ]]
    grep -q "stub restart output" "$PROJ/.context/working/watchtower-upgrade-restart.log"
}

@test "t5647: current Watchtower -> no restart, silent" {
    _server; _current
    run fw_watchtower_refresh_after_upgrade "$PROJ" "$VEND"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
    [ "$(_restarts)" -eq 0 ]
}

@test "t5647: systemd-managed Watchtower -> no restart, systemctl line, rc 3" {
    _server; _stale
    echo "0::/system.slice/ring20-watchtower.service" > "$FW_WATCHTOWER_PROC_DIR/$SERVER/cgroup"
    run fw_watchtower_refresh_after_upgrade "$PROJ" "$VEND"
    [ "$status" -eq 3 ]
    [ "$(_restarts)" -eq 0 ]
    [[ "$output" == *"run: systemctl restart ring20-watchtower.service"* ]]
    [[ "$output" == *"still serves the pre-upgrade web/ code"* ]]
}

@test "t5647: no Watchtower running -> silent, no call" {
    _stale
    run fw_watchtower_refresh_after_upgrade "$PROJ" "$VEND"
    [ "$status" -eq 0 ] && [ -z "$output" ] && [ ! -e "$CALLS" ]
    # a dead pid in the pid file is the same
    sh -c 'exit 0' & local p=$!; wait "$p" 2>/dev/null || true
    echo "$p" > "$PROJ/.context/working/watchtower.pid"
    run fw_watchtower_refresh_after_upgrade "$PROJ" "$VEND"
    [ "$status" -eq 0 ] && [ -z "$output" ] && [ ! -e "$CALLS" ]
}

@test "t5647: failed restart -> FAIL line naming log and command, rc 4" {
    _server; _stale
    STUB_RC=7 run fw_watchtower_refresh_after_upgrade "$PROJ" "$VEND"
    [ "$status" -eq 4 ]
    [ "$(_restarts)" -eq 1 ]
    [[ "$output" == *"FAIL  Watchtower restart failed (rc 7)"* ]]
    [[ "$output" == *"watchtower-upgrade-restart.log"* ]]
    [[ "$output" == *"cd $PROJ && .agentic-framework/bin/fw watchtower restart"* ]]
}

@test "t5647: a server running from another tree (framework repo's own) is not restarted" {
    _server; _stale
    rm "$FW_WATCHTOWER_PROC_DIR/$SERVER/cwd"; ln -s "$PROJ" "$FW_WATCHTOWER_PROC_DIR/$SERVER/cwd"
    run fw_watchtower_refresh_after_upgrade "$PROJ" "$VEND"
    [ "$status" -eq 0 ] && [ -z "$output" ]
    [ "$(_restarts)" -eq 0 ]
}

@test "t5647: a reused pid (cmdline lacks web.app) is not ours -> untouched" {
    _stale
    ( cd "$VEND" && exec sleep 300 ) & SERVER=$!
    echo "$SERVER" > "$PROJ/.context/working/watchtower.pid"
    run fw_watchtower_refresh_after_upgrade "$PROJ" "$VEND"
    [ "$status" -eq 0 ] && [ -z "$output" ]
    [ "$(_restarts)" -eq 0 ]
}

@test "t5647: upgrade wires it in, counts a failed restart, and repeats 'still old' in the summary" {
    grep -q 'fw_watchtower_refresh_after_upgrade "$target_dir" "$vendored_dir"' "$FWROOT/lib/upgrade.sh"
    grep -q '4) _t5647_wt_old=1; failed_steps=' "$FWROOT/lib/upgrade.sh"
    grep -q 'running Watchtower still serves the pre-upgrade web/ code' "$FWROOT/lib/upgrade.sh"
}
