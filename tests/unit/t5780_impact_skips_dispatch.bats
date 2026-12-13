#!/usr/bin/env bats
# T-5780 step a: `fw fabric impact` follows the kinds declared in vocabulary.py
# (IMPACT_DEPENDENT_KINDS). A router that `dispatches` to a handler is not impacted
# when the handler changes; a script that `calls` it is. Fixture map, real fabric.sh.

setup() {
    REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    P="$BATS_TEST_TMPDIR/proj"
    mkdir -p "$P/.fabric/components" "$P/agents" "$P/bin"
    : > "$P/agents/h.sh"; : > "$P/bin/router"; : > "$P/agents/caller.sh"
    printf 'id: agents/h.sh\nname: h\nlocation: agents/h.sh\n' > "$P/.fabric/components/h.yaml"
    printf 'id: bin/router\nname: router\nlocation: bin/router\ndepends_on:\n- target: agents/h.sh\n  type: dispatches\n' \
        > "$P/.fabric/components/router.yaml"
    printf 'id: agents/caller.sh\nname: caller\nlocation: agents/caller.sh\ndepends_on:\n- target: agents/h.sh\n  type: calls\n' \
        > "$P/.fabric/components/caller.yaml"
}

@test "impact of a handler names its caller and not the router that dispatches to it" {
    cd "$P"
    run env PROJECT_ROOT="$P" bash "$REPO_ROOT/agents/fabric/fabric.sh" impact agents/h.sh
    [[ "$output" == *"calls"*"agents/caller.sh"* ]]
    [[ "$output" != *"bin/router"* ]]
}
