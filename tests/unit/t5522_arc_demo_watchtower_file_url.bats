#!/usr/bin/env bats
# T-5522 — `fw arc close --demo <url>`: a Watchtower /file/<path> link to a valid
# demo used to fail "does not reference arc id ... in first 32KB", because the
# page wraps the file in ~40KB of CSS and the check judged the HTML, not the file.
# A /file/ URL on this project's Watchtower port is now validated as the file.
#
# All fixtures: no network. The CONTROL test ("names the arc → pass") is what
# separates this from a check that refuses everything.

setup() {
    FRAMEWORK_ROOT="${FRAMEWORK_ROOT:-$(cd "$BATS_TEST_DIRNAME/../.." && pwd)}"
    P="$(mktemp -d)"
    mkdir -p "$P/.context/arcs" "$P/.context/working" "$P/docs/reports"
    printf '4711\n' > "$P/.context/working/watchtower.port"
    printf 'id: demo-arc\nslug: demo-arc\nanchor_task: T-9001\n' > "$P/.context/arcs/demo-arc.yaml"
}

teardown() {
    [ -n "${P:-}" ] && rm -rf "$P"
    return 0
}

_evidence() {
    local path="$1" ref="$2"
    { printf '# demo evidence for %s\n\n' "$ref"
      head -c 400 /dev/zero | tr '\0' 'x'; printf '\n'; } > "$path"
}

# Run _arc_validate_demo_url with curl shadowed by a recorder, so any network
# attempt is visible (and fails).
_validate() {
    local url="$1"
    mkdir -p "$P/bin"
    printf '#!/bin/sh\necho called >> "%s/curl.log"\nexit 7\n' "$P" > "$P/bin/curl"
    chmod +x "$P/bin/curl"
    ( cd "$P" && PATH="$P/bin:$PATH" PROJECT_ROOT="$P" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" \
        bash -c "source '$FRAMEWORK_ROOT/lib/arc.sh'; _arc_validate_demo_url '$url' demo-arc '$P/.context/arcs/demo-arc.yaml'" 2>&1 )
}

@test "CONTROL: our Watchtower /file/ URL to a file naming the arc passes, with no network call" {
    _evidence "$P/docs/reports/demo.md" "demo-arc"
    run _validate "http://192.168.1.5:4711/file/docs/reports/demo.md"
    [ "$status" -eq 0 ]
    [ ! -f "$P/curl.log" ]
    [[ "$output" == *"validating docs/reports/demo.md"* ]]
}

@test "the file is judged: a /file/ URL to a file not naming the arc fails" {
    _evidence "$P/docs/reports/other.md" "nothing-relevant"
    run _validate "http://localhost:4711/file/docs/reports/other.md"
    [ "$status" -ne 0 ]
    [[ "$output" == *"does not reference arc id"* ]]
    [ ! -f "$P/curl.log" ]
}

@test "a /file/ URL to a missing file fails as a missing path" {
    run _validate "http://localhost:4711/file/docs/reports/absent.md"
    [ "$status" -ne 0 ]
    [[ "$output" == *"does not exist"* ]]
}

@test "fragment and query are ignored; percent-encoding is decoded" {
    _evidence "$P/docs/reports/a b.md" "demo-arc"
    run _validate "http://localhost:4711/file/docs/reports/a%20b.md?x=1#L3"
    [ "$status" -eq 0 ]
}

@test "path traversal in a /file/ URL is not mapped to a local path" {
    _evidence "$P/docs/reports/demo.md" "demo-arc"
    run _validate "http://localhost:4711/file/docs/../docs/reports/demo.md"
    [ "$status" -ne 0 ]
    [ -f "$P/curl.log" ]
}

@test "another port's /file/ URL is NOT treated as ours (goes to the network)" {
    _evidence "$P/docs/reports/demo.md" "demo-arc"
    run _validate "http://localhost:9999/file/docs/reports/demo.md"
    [ "$status" -ne 0 ]
    [ -f "$P/curl.log" ]
}

@test "the configured PORT counts as ours when no triple file exists" {
    rm -f "$P/.context/working/watchtower.port"
    _evidence "$P/docs/reports/demo.md" "demo-arc"
    run bash -c "cd '$P' && FW_PORT=4712 PROJECT_ROOT='$P' FRAMEWORK_ROOT='$FRAMEWORK_ROOT' bash -c \"source '$FRAMEWORK_ROOT/lib/config.sh' 2>/dev/null; source '$FRAMEWORK_ROOT/lib/arc.sh'; _arc_demo_url_local_path http://h:4712/file/docs/reports/demo.md\""
    [ "$status" -eq 0 ]
    [ "$output" = "docs/reports/demo.md" ]
}

@test "remote URL body is searched in full, not a 32KB/64KB prefix" {
    mkdir -p "$P/bin"
    # Fake curl: HEAD → 200; GET → 50KB of filler then the slug.
    cat > "$P/bin/curl" <<'SH'
#!/bin/sh
for a in "$@"; do [ "$a" = "-w" ] && { printf '200'; exit 0; }; done
head -c 50000 /dev/zero | tr '\0' 'y'; printf '\ndemo-arc\n'
SH
    chmod +x "$P/bin/curl"
    run bash -c "cd '$P' && PATH='$P/bin:$PATH' PROJECT_ROOT='$P' FRAMEWORK_ROOT='$FRAMEWORK_ROOT' bash -c \"source '$FRAMEWORK_ROOT/lib/arc.sh'; _arc_validate_demo_url https://example.invalid/x demo-arc\""
    [ "$status" -eq 0 ]
    ! grep -q "first 32KB" "$FRAMEWORK_ROOT/lib/arc.sh"
}
