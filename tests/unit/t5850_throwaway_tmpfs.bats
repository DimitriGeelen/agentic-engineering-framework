#!/usr/bin/env bats
# T-5850: the throwaway be-tag run's /tmp was a 2 GB tmpfs, too small for a full-history clone
# plus a vendored consumer (first real run, be.121: "No space left on device"). The size moved
# to FW_THROWAWAY_TMPFS (default 8g). This pins that the SIZE is all that changed: every
# isolation flag of the T-5577/T-5595 run is still on the container command.

setup() {
    LIB="$BATS_TEST_DIRNAME/../../lib/be-throwaway-run.sh"
    RUN=$(grep -A3 '"$ENGINE" run --rm' "$LIB")
}

@test "T-5850: /tmp tmpfs size comes from FW_THROWAWAY_TMPFS, default 8g" {
    [[ "$RUN" == *'size=${FW_THROWAWAY_TMPFS:-8g}'* ]]
}

@test "T-5850: isolation flags are unchanged on the container command" {
    [[ "$RUN" == *"--network none"* ]]
    [[ "$RUN" == *"--cap-drop ALL"* ]]
    [[ "$RUN" == *"--security-opt no-new-privileges"* ]]
    [[ "$RUN" == *"--user 65534:65534"* ]]
    [[ "$RUN" == *'/src:/src:ro'* ]]
    [[ "$RUN" == *'/work:/work:ro'* ]]
}

@test "T-5850: no host environment or credentials are passed in" {
    ! grep -qE -- '(^|[[:space:]])(-e|--env|--env-file)[[:space:]=]' <<<"$RUN"
}
