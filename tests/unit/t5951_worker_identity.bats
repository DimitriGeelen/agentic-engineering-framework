#!/usr/bin/env bats
# T-5951 (T-3287 D1) — every dispatched worker signs with its own TermLink key: never the
# dispatcher's, the project's or the host's. Sandbox only, as in t4647: termlink and claude are
# stubs; `spawn` records its argv, `pty inject` runs run.sh under the dispatcher's FULL
# environment (a polluted tmux server), claude copies its own /proc environ. The termlink stub
# derives a fingerprint from the selected key path, so distinct keys give distinct values.

setup() {
    ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    TL="$ROOT/agents/termlink/termlink.sh"
    T="$BATS_TEST_TMPDIR"; STUB="$T/stub"; P="$T/proj"; DD="$T/dispatch"
    mkdir -p "$STUB" "$P/.context" "$DD"
    echo "RAIL_IDENTITY_FILE: .context/rail-identity.key" > "$P/.framework.yaml"
    echo projectkey > "$P/.context/rail-identity.key"
    cat > "$STUB/termlink" <<EOS
#!/bin/bash
case "\$1" in
    spawn) printf '%s\n' "\$@" > "$T/spawn.argv" ;;
    pty) [ "\$2" = inject ] && { setsid bash -c "\$4" > "$T/inject.out" 2>&1 < /dev/null 3>&- 4>&- & } ;;
    agent) f="\${TERMLINK_IDENTITY_FILE:-host}"
           [ "\$f" = host ] || [ -e "\$f" ] || echo "key \$f" > "\$f"
           printf '{"fingerprint":"%s"}\n' "\$(printf %s "\$f" | sha256sum | cut -c1-16)" ;;
    channel) env | grep '^TERMLINK_IDENTITY_FILE=' > "$T/post.env" ;;
    --version) echo "termlink stub" ;;
esac
exit 0
EOS
    cat > "$STUB/claude" <<EOS
#!/bin/bash
tr '\0' '\n' < /proc/\$\$/environ > "$T/\$FW_SIDECAR_AGENT_ID.env.tmp"
mv "$T/\$FW_SIDECAR_AGENT_ID.env.tmp" "$T/\$FW_SIDECAR_AGENT_ID.env"
echo '{"type":"result","result":"done"}'
EOS
    chmod +x "$STUB/termlink" "$STUB/claude"
}

wait_for_file() { local i; for i in $(seq 1 150); do [ -s "$1" ] && return 0; sleep 0.2; done; return 1; }

dispatch() {   # $1 name, rest: extra options
    local n="$1"; shift
    env -u TERMLINK_BIN PATH="$STUB:$PATH" FW_DISPATCH_DIR="$DD" FW_AGENT_SCOPE=0 PROJECT_ROOT="$P" \
        TERMLINK_IDENTITY_FILE="$P/.context/rail-identity.key" TERMLINK_AGENT_ID=parent \
        TERMLINK_IDENTITY_DIR="$T/parent-ids" \
        timeout 120 bash "$TL" dispatch --task T-5951 --name "$n" --project "$P" --prompt noop "$@"
}

@test "T-5951: the worker runs, and registers, with its own key; no parent identity reaches it" {
    run dispatch w1
    echo "$output"; [ "$status" -eq 0 ]
    key="$DD/w1/w1.worker-identity.key"
    grep -qx "TERMLINK_IDENTITY_FILE=$key" "$T/spawn.argv"
    ! grep -q 'rail-identity.key' "$T/spawn.argv" || false
    wait_for_file "$T/w1.env" || { cat "$T/inject.out"; false; }
    [ "$(grep -c '^TERMLINK_IDENTITY_FILE=' "$T/w1.env")" = 1 ]
    grep -qx "TERMLINK_IDENTITY_FILE=$key" "$T/w1.env"
    ! grep -qE '^TERMLINK_(AGENT_ID|IDENTITY_DIR)=' "$T/w1.env" || false
    [ "$(stat -c %a "$key")" = 600 ]
}

@test "T-5951: two workers differ, and each fingerprint is recorded for its dispatch id" {
    run dispatch w1; [ "$status" -eq 0 ]
    run dispatch w2; [ "$status" -eq 0 ]
    python3 - "$DD" <<'PY'
import json, sys, pathlib
d = pathlib.Path(sys.argv[1])
rows = {r["dispatch_id"]: r for r in map(json.loads, (d / "identities.jsonl").read_text().splitlines())}
fps = {n: json.loads((d / n / "meta.json").read_text())["identity_fingerprint"] for n in ("w1", "w2")}
assert all(fps.values()) and fps["w1"] != fps["w2"], fps
assert {n: rows[n]["identity_fingerprint"] for n in fps} == fps
assert rows["w1"]["task"] == "T-5951"
PY
}

@test "T-5951: a caller cannot choose the worker's identity with --env" {
    for k in TERMLINK_IDENTITY_FILE TERMLINK_AGENT_ID TERMLINK_IDENTITY_DIR; do
        run dispatch w3 --env "$k=x"
        [ "$status" -ne 0 ]
        [[ "$output" == *"$k refused"* ]]
    done
    [ ! -e "$T/spawn.argv" ]
}

@test "T-5951: an unreadable fingerprint is recorded as null and never falls back to the project key" {
    sed -i 's/^    agent) .*/    agent) exit 1 ;;\n    unused)/' "$STUB/termlink"
    run dispatch w4
    echo "$output"; [ "$status" -eq 0 ]
    [[ "$output" == *"recorded as unknown"* ]]
    grep -q '"identity_fingerprint": null' "$DD/identities.jsonl"
    wait_for_file "$T/w4.env"
    grep -qx "TERMLINK_IDENTITY_FILE=$DD/w4/w4.worker-identity.key" "$T/w4.env"
}

@test "T-5951: run.sh sets the key for every task type, after the environment is loaded" {
    rt=$(sed -n "/<<'RUNEOF'/,/^RUNEOF$/p" "$TL")
    set_at=$(grep -n '^export TERMLINK_IDENTITY_FILE="$WDIR/$WORKER_NAME.worker-identity.key"$' <<<"$rt" | cut -d: -f1)
    env_at=$(grep -n '\. "$WDIR/env.sh"' <<<"$rt" | tail -1 | cut -d: -f1)
    first_launch=$(grep -n '"$WORKER_BIN" -p\|python3 "$LOOP_BIN" --wdir' <<<"$rt" | head -1 | cut -d: -f1)
    [ "$env_at" -lt "$set_at" ] && [ "$set_at" -lt "$first_launch" ]
}

@test "T-5951: opening a seat's dir to another user leaves the private key closed" {
    line=$(grep -m1 "find \"\$WDIR\" ! -type l" "$TL"); [ -n "$line" ]
    ! grep -q 'chmod -R a+rX "$WDIR"' "$TL" || false
    WDIR="$T/seat"; mkdir -p "$WDIR/tree"; umask 077
    echo k > "$WDIR/s.worker-identity.key"; echo f > "$WDIR/tree/f"; echo out > "$T/outside"
    ln -s "$T/outside" "$WDIR/tree/link"
    chmod 600 "$WDIR"/*.key "$WDIR/tree/f" "$T/outside"
    eval "$line"
    [ "$(stat -c %a "$WDIR/s.worker-identity.key")" = 600 ]
    [ "$(stat -c %a "$WDIR/tree/f")" = 644 ]
    [ "$(stat -c %a "$T/outside")" = 600 ]
}

@test "T-5951: the key suffix is the same in termlink.sh, run.sh, rail-identity.sh and identity.py" {
    grep -qx 'WORKER_KEY_SUFFIX=".worker-identity.key"' "$TL"
    grep -qx 'WORKER_KEY_SUFFIX = ".worker-identity.key"' "$ROOT/lib/sidecar/identity.py"
    grep -qF '*.worker-identity.key)' "$ROOT/lib/rail-identity.sh"
}

rail() { env -u FW_DISPATCHED_WORKER PATH="$STUB:$PATH" PROJECT_ROOT="$P" FRAMEWORK_ROOT="$ROOT" "$@" \
    bash -c '. "$FRAMEWORK_ROOT/lib/rail-identity.sh"; do_rail post topic </dev/null'; }

@test "T-5951: fw rail post signs as the worker inside a worker, as the project outside one" {
    run rail FW_DISPATCHED_WORKER=1 TERMLINK_IDENTITY_FILE="$T/w.worker-identity.key"
    echo "$output"; [ "$status" -eq 0 ]
    grep -qx "TERMLINK_IDENTITY_FILE=$T/w.worker-identity.key" "$T/post.env"
    run rail TERMLINK_IDENTITY_FILE="$P/.context/rail-identity.key"
    [ "$status" -eq 0 ]
    grep -qx "TERMLINK_IDENTITY_FILE=$P/.context/rail-identity.key" "$T/post.env"
    # A worker key that leaked into a project process does not become the project's voice.
    run rail TERMLINK_IDENTITY_FILE="$T/w.worker-identity.key"
    [ "$status" -eq 0 ]
    grep -qx "TERMLINK_IDENTITY_FILE=$P/.context/rail-identity.key" "$T/post.env"
}
