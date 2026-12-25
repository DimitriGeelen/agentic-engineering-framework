#!/usr/bin/env bats
# T-5896: the designer source origin is a host-local setting, not a shipped pin field.
# Resolution order (agents/designer/designer.sh _designer_origin) and what each verb
# says when no origin is set. Every fixture is local: no network.

setup() {
    REPO="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    SCRIPT="$REPO/agents/designer/designer.sh"
    ROOT="$BATS_TEST_TMPDIR/proj"
    mkdir -p "$ROOT/policy" "$ROOT/.context" "$ROOT/vendor/designer"
    unset FRAMEWORK_ROOT FW_DESIGNER_SOURCE_ORIGIN
    export PROJECT_ROOT="$ROOT" FW_DESIGNER_PIN_FILE="$ROOT/policy/designer-pin.yaml"
    printf 'BUILD-5896' > "$BATS_TEST_TMPDIR/build.html"
    SHA="$(sha256sum "$BATS_TEST_TMPDIR/build.html" | cut -d' ' -f1)"
    cat > "$FW_DESIGNER_PIN_FILE" <<YAML
version: "9.9.9"
sha256: "$SHA"
bytes: 10
source_tag: "designer-v9.9.9"
vendored_path: "vendor/designer/fixture.html"
YAML
}

_env()      { export FW_DESIGNER_SOURCE_ORIGIN="$BATS_TEST_TMPDIR/from-env"; }
_config()   { echo "DESIGNER_SOURCE_ORIGIN: $BATS_TEST_TMPDIR/from-config" > "$ROOT/.framework.yaml"; }
_settings() { printf 'ollama_host: x\ndesigner_source_origin: %s\n' "$BATS_TEST_TMPDIR/from-settings" > "$ROOT/.context/settings.yaml"; }
_legacy()   { echo "source_origin: \"$BATS_TEST_TMPDIR/from-pin\"" >> "$FW_DESIGNER_PIN_FILE"; }

# The status guidance names the resolved origin; none of these paths exist.
_resolves_to() {
    run bash "$SCRIPT" status
    [ "$status" -eq 0 ]
    [[ "$output" == *"fetch the pinned tag from $BATS_TEST_TMPDIR/$1"* ]] || { echo "$output"; false; }
}

@test "order: env wins over config, settings and a legacy pin" {
    _env; _config; _settings; _legacy
    _resolves_to from-env
}

@test "order: config key wins over settings and a legacy pin" {
    _config; _settings; _legacy
    _resolves_to from-config
}

@test "order: .context/settings.yaml wins over a legacy pin; no deprecation note" {
    _settings; _legacy
    _resolves_to from-settings
    run bash "$SCRIPT" check-currency
    [[ "$output" != *"deprecated"* ]]
}

@test "order: single-quoted settings value (yaml.dump style) is unquoted" {
    printf "designer_source_origin: '%s'\n" "$BATS_TEST_TMPDIR/from-settings" > "$ROOT/.context/settings.yaml"
    _resolves_to from-settings
}

@test "legacy pin source_origin still works, with one deprecation line" {
    _legacy
    _resolves_to from-pin
    run bash "$SCRIPT" sync --from-tag
    [ "$status" -eq 4 ]
    [[ "$output" == *"unreachable at $BATS_TEST_TMPDIR/from-pin"* ]]
    [ "$(printf '%s\n' "$output" | grep -c 'deprecated')" -eq 1 ]
}

@test "sync and check-currency use the same origin as status" {
    _settings
    run bash "$SCRIPT" sync --from-tag
    [ "$status" -eq 4 ]
    [[ "$output" == *"unreachable at $BATS_TEST_TMPDIR/from-settings"* ]]
    run bash "$SCRIPT" check-currency
    [ "$status" -eq 0 ]
    [[ "$output" == *"could not reach origin $BATS_TEST_TMPDIR/from-settings"* ]]
}

@test "unset: sync --from-tag exits 3 with the exact command and the untracked alternative" {
    run bash "$SCRIPT" sync --from-tag
    [ "$status" -eq 3 ]
    [[ "$output" == *"cd $ROOT && .agentic-framework/bin/fw config set DESIGNER_SOURCE_ORIGIN <ssh-or-https-url>"* ]]
    [[ "$output" == *".context/settings.yaml"* ]]
    [ ! -f "$ROOT/vendor/designer/fixture.html" ]
}

@test "unset: status reports INFO, exits 0, and still says PRESENT for a valid build" {
    cp "$BATS_TEST_TMPDIR/build.html" "$ROOT/vendor/designer/fixture.html"
    run bash "$SCRIPT" status
    [ "$status" -eq 0 ]
    [[ "$output" == *"PRESENT ✓"* ]]
    [[ "$output" == *"INFO designer source origin not configured"* ]]
}

@test "set: status prints no origin line" {
    cp "$BATS_TEST_TMPDIR/build.html" "$ROOT/vendor/designer/fixture.html"
    _settings
    run bash "$SCRIPT" status
    [ "$status" -eq 0 ]
    [[ "$output" != *"not configured"* ]]
}

@test "unset: check-currency SKIPs, exits 0, no WARN" {
    run bash "$SCRIPT" check-currency
    [ "$status" -eq 0 ]
    [[ "$output" == *"SKIP"*"designer source origin not configured"* ]]
    [[ "$output" != *"WARN"* ]]
}

@test "unset: install from the vendored copy works" {
    local vend="$BATS_TEST_TMPDIR/vendored"
    mkdir -p "$vend/vendor/designer"
    cp "$BATS_TEST_TMPDIR/build.html" "$vend/vendor/designer/fixture.html"
    export FRAMEWORK_ROOT="$vend"
    run bash "$SCRIPT" install
    [ "$status" -eq 0 ] || { echo "$output"; false; }
    cmp "$BATS_TEST_TMPDIR/build.html" "$ROOT/vendor/designer/fixture.html"
}

@test "shipped pin has no source_origin" {
    run grep -n '^source_origin:' "$REPO/policy/designer-pin.yaml"
    [ "$status" -eq 1 ]
}

# Pattern built from parts so this file does not match itself.
_ip_origins() { git -C "$1" grep -lE "ssh://""git@[0-9]{1,3}(\.[0-9]{1,3}){3}" -- "${@:2}"; }

@test "lint: no tracked shipped file holds an ssh git origin with an IPv4 address" {
    run _ip_origins "$REPO" policy docs tests lib agents bin web tools
    [ "$status" -eq 1 ] || { echo "found in: $output"; false; }
}

@test "lint control: the same search finds a planted address" {
    git init -q "$BATS_TEST_TMPDIR/g"
    mkdir "$BATS_TEST_TMPDIR/g/policy"
    printf 'source_origin: "ssh://%s:6611/x"\n' "git@192.0.2.7" > "$BATS_TEST_TMPDIR/g/policy/p.yaml"
    git -C "$BATS_TEST_TMPDIR/g" add -A
    run _ip_origins "$BATS_TEST_TMPDIR/g" policy
    [ "$status" -eq 0 ]
    [ "$output" = "policy/p.yaml" ]
}
