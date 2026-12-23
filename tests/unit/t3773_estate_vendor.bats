#!/usr/bin/env bats
# T-3773 (operator ruling 2026-12-11, Option 1): a consumer's vendor sync ships no estate-bound
# review backend. This estate's subscriptions live in the framework repo's committed
# .context/estate/review-backends.yaml, which no vendored path covers; the vendored
# policy/review-backends.yaml carries only the generic entries and the openrouter pin.
#
# Fixture: an empty git project vendored from this framework tree (fw vendor --target), then the
# vendored copy is read the way a consumer reads it (PROJECT_ROOT = consumer,
# FRAMEWORK_ROOT = consumer/.agentic-framework).

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    export TEST_TEMP_DIR
    C="$TEST_TEMP_DIR/consumer"
    mkdir -p "$C"
    git init -q "$C"
    unset FW_ESTATE CLAUDECODE
}

teardown() {
    [ -d "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"
}

estate_ids() {  # ids the framework's own overlay declares
    python3 -c 'import sys,yaml; print(" ".join(b["id"] for b in yaml.safe_load(open(sys.argv[1]))["backends"]))' \
        "$FRAMEWORK_ROOT/.context/estate/review-backends.yaml"
}

@test "precondition: this repo declares estate backends in its overlay" {
    [ -f "$FRAMEWORK_ROOT/.context/estate/review-backends.yaml" ]
    [ -n "$(estate_ids)" ]
}

@test "no vendored path covers the estate overlay" {
    run "$FRAMEWORK_ROOT/bin/fw" vendor --print-includes --upgrade
    [ "$status" -eq 0 ]
    [ -n "$output" ]
    while IFS= read -r inc; do
        [ -n "$inc" ] || continue
        case ".context/estate/review-backends.yaml" in
            "$inc"|"$inc"/*) echo "vendored include covers the overlay: $inc"; false ;;
        esac
    done <<< "$output"
}

@test "fw vendor ships the shipped registry only: no estate-bound entry, no overlay" {
    run "$FRAMEWORK_ROOT/bin/fw" vendor --target "$C" --source "$FRAMEWORK_ROOT"
    [ "$status" -eq 0 ]
    V="$C/.agentic-framework"
    [ -f "$V/policy/review-backends.yaml" ]
    [ ! -e "$V/.context/estate" ]
    [ ! -e "$C/.context/estate" ]
    run python3 - "$V/policy/review-backends.yaml" "$(estate_ids)" <<'PY'
import sys, yaml
bs = yaml.safe_load(open(sys.argv[1]))["backends"]
ids = {b["id"] for b in bs}
assert not [b["id"] for b in bs if "estate" in b], "estate-bound entry vendored"
leaked = ids & set(sys.argv[2].split())
assert not leaked, f"estate backends vendored: {leaked}"
o = next(b for b in bs if b["id"] == "openrouter")
assert o["cost_class"] == "paid" and o["approval_required"] is True
print("ok", sorted(ids))
PY
    [ "$status" -eq 0 ] || { echo "$output"; false; }
    # the consumer, reading its vendored copy, is entitled to none of this estate's backends
    run env PROJECT_ROOT="$C" FRAMEWORK_ROOT="$C/.agentic-framework" \
        python3 "$C/.agentic-framework/lib/review_cost.py" list-backends
    [ "$status" -eq 0 ]
    for id in $(estate_ids); do
        if echo "$output" | grep -q "^$id "; then echo "consumer lists $id"; false; fi
    done
    echo "$output" | grep -q "^openrouter "
    # and its doctor line says it declares none
    run env PROJECT_ROOT="$C" FRAMEWORK_ROOT="$C/.agentic-framework" \
        python3 "$C/.agentic-framework/lib/review_cost.py" estate-status
    [[ "$output" == PASS*"none declared"* ]]
}

@test "the self-vendor file set holds the shipped registry, not the overlay" {
    # T-5823: the policy helper syncs policy/ whole through the shared enumerator,
    # so the guard is on what that enumerator yields, not on a name list.
    sed -n '/^_self_vendor_policy()/,/^}/p' "$FRAMEWORK_ROOT/lib/upgrade.sh" | sed 's/#.*//' \
        | grep -qF '<(_sv_source_files "$FRAMEWORK_ROOT" policy)'
    source "$FRAMEWORK_ROOT/lib/self-vendor-files.sh"
    local inc files=""
    for inc in lib agents web policy; do
        files="$files
$(_sv_source_files "$FRAMEWORK_ROOT" "$inc")"
    done
    echo "$files" | grep -qxF "$FRAMEWORK_ROOT/policy/review-backends.yaml"
    if echo "$files" | grep -F 'estate/review-backends'; then false; fi
    if grep -n 'estate/review-backends' "$FRAMEWORK_ROOT/lib/upgrade.sh"; then false; fi
}
