#!/usr/bin/env bats
# T-5583: invariant — no CI definition in this repository (the OneDev buildspec, the
# GitHub workflows) may hold a credential with write rights to the GitHub repository.
# A merged change can edit those files. The check is lib/ci_credential_guard.py; it
# refuses (exit 2) when it cannot read a file, and that fails this test too.

setup() {
    ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
}

@test "no CI definition holds a GitHub write credential" {
    run python3 -I "$ROOT/lib/ci_credential_guard.py" "$ROOT"   # -I: no module from the tree shadows the checker (T-5582)
    [ "$status" -eq 0 ] || { echo "$output"; return 1; }
}
