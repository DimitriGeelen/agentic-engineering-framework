#!/usr/bin/env bats
# T-5532: fabric card edges must be {target, type} mappings.
#
# Every fabric reader skips an edge that is not a mapping with target+type, so
# a plain-string edge or an id/relationship edge is silently invisible. The
# AEF-ontology-agent found 82 + 9 of them; no check flagged edge shape.
# Predicate: agents/fabric/lib/edge_shape.py (shared by fw fabric drift + fw audit).

FRAMEWORK_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
SCANNER="$FRAMEWORK_ROOT/agents/fabric/lib/edge_shape.py"

setup() {
    TMP_PROJECT=$(mktemp -d)
    export TMP_PROJECT
    mkdir -p "$TMP_PROJECT/.fabric/components" "$TMP_PROJECT/lib" "$TMP_PROJECT/tests/unit" \
        "$TMP_PROJECT/.context/working" "$TMP_PROJECT/.tasks/active"
    touch "$TMP_PROJECT/lib/a.sh" "$TMP_PROJECT/lib/b.sh" "$TMP_PROJECT/tests/unit/a.bats"
    printf 'patterns: []\n' > "$TMP_PROJECT/.fabric/watch-patterns.yaml"
    export PROJECT_ROOT="$TMP_PROJECT"
    export FW_DEV=1
}

teardown() {
    [ -d "${TMP_PROJECT:-}" ] && rm -rf "$TMP_PROJECT"
}

_good_card() {
    cat > "$TMP_PROJECT/.fabric/components/lib-a.yaml" <<'EOF'
id: lib/a.sh
name: a
type: script
location: lib/a.sh
depends_on:
- target: lib/b.sh
  type: calls
depended_by:
- target: tests/unit/a.bats
  type: tests_by
EOF
}

_bad_card() {
    cat > "$TMP_PROJECT/.fabric/components/lib-a.yaml" <<'EOF'
id: lib/a.sh
name: a
type: script
location: lib/a.sh
depends_on:
- id: lib/b.sh
  relationship: invokes
- target: lib/b.sh
  type: calls
- lib/b.sh
depended_by:
- tests/unit/a.bats
EOF
}

@test "T-5532-A: well-formed card scans clean" {
    _good_card
    run python3 "$SCANNER" "$TMP_PROJECT/.fabric/components"
    [ "$status" -eq 0 ]
    [[ "$output" == *"##MALFORMED_EDGES=0##"* ]]
}

@test "T-5532-B: string and id/relationship edges are flagged" {
    _bad_card
    run python3 "$SCANNER" "$TMP_PROJECT/.fabric/components"
    [ "$status" -eq 0 ]
    [[ "$output" == *"##MALFORMED_EDGES=3##"* ]]
    [[ "$output" == *"plain string"* ]]
    [[ "$output" == *"missing target/type"* ]]
}

@test "T-5532-C: fw fabric drift reports malformed edges" {
    _bad_card
    cd "$TMP_PROJECT"
    run "$FRAMEWORK_ROOT/bin/fw" fabric drift --summary
    [ "$status" -eq 0 ]
    [[ "$output" == *"Malformed edges:"* ]]
    [[ "$output" == *"malformed-edges: 3"* ]]
}

@test "T-5532-D: fw fabric drift is silent on a well-formed card" {
    _good_card
    cd "$TMP_PROJECT"
    run "$FRAMEWORK_ROOT/bin/fw" fabric drift --summary
    [ "$status" -eq 0 ]
    [[ "$output" == *"malformed-edges: 0"* ]]
}

@test "T-5532-E: --fix normalises to {target, type} and drops duplicates" {
    _bad_card
    run python3 "$SCANNER" "$TMP_PROJECT/.fabric/components" --fix
    [ "$status" -eq 0 ]
    [[ "$output" == *"0 malformed remain"* ]]
    run python3 - "$TMP_PROJECT/.fabric/components/lib-a.yaml" <<'EOF'
import sys, yaml
d = yaml.safe_load(open(sys.argv[1]))
assert d["depends_on"] == [
    {"target": "lib/b.sh", "type": "invokes"},
    {"target": "lib/b.sh", "type": "calls"},
], d["depends_on"]
assert d["depended_by"] == [{"target": "tests/unit/a.bats", "type": "tested_by"}], d["depended_by"]  # T-5607 vocabulary
assert d["id"] == "lib/a.sh" and d["location"] == "lib/a.sh"
print("OK")
EOF
    [ "$status" -eq 0 ]
    [[ "$output" == *"OK"* ]]
}

@test "T-5532-F: --fix on a test card types its string depends_on as tests" {
    cat > "$TMP_PROJECT/.fabric/components/tests-unit-a.yaml" <<'EOF'
id: tests/unit/a.bats
name: a.bats
location: tests/unit/a.bats
depends_on:
- lib/a.sh
depended_by: []
EOF
    run python3 "$SCANNER" "$TMP_PROJECT/.fabric/components" --fix
    [ "$status" -eq 0 ]
    grep -q "^- target: lib/a.sh$" "$TMP_PROJECT/.fabric/components/tests-unit-a.yaml"
    grep -q "^  type: tests$" "$TMP_PROJECT/.fabric/components/tests-unit-a.yaml"
}
