#!/usr/bin/env bats
# T-5535 (found by T-5521's clean-container run): install.sh puts fw in
# ~/.local/bin, which a login shell adds to PATH only if it existed at login.
# The closing banner told a fresh reader to run bare `fw doctor` / `fw serve`
# in a shell where fw was not on PATH. The banner now prints the export line
# first, and only when it is needed.

FRAMEWORK_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
INSTALL="$FRAMEWORK_ROOT/install.sh"

# Same shim as t4263_install_agent_restart_note.bats: extract the function, call it.
run_banner() {  # run_banner <target> <PATH>
    local target="$1" path="$2"
    env -i HOME=/home/reader PATH="$path" bash -c "
        set -euo pipefail
        TARGET_DIR='$target'
        $(grep -m1 '^PROVIDER=' "$INSTALL")
        BOLD=''; NC=''; GREEN=''; YELLOW=''; RED=''
        info() { echo \"[+] \$*\"; }
        warn() { echo \"[!] \$*\"; }
        $(sed -n '/^print_completion_banner()/,/^}$/p' "$INSTALL")
        print_completion_banner
    "
}

@test "T-5535: ~/.local/bin not on PATH — banner prints the export line before the first bare fw" {
    run run_banner /home/reader/my-project /usr/bin:/bin
    [ "$status" -eq 0 ]
    local export_ln fw_ln
    export_ln=$(printf '%s\n' "$output" | grep -n 'export PATH="$HOME/.local/bin:$PATH"' | head -1 | cut -d: -f1)
    fw_ln=$(printf '%s\n' "$output" | grep -nE '^[[:space:]]+fw (doctor|serve)' | head -1 | cut -d: -f1)
    [ -n "$export_ln" ] || { echo "no export line in: $output" >&2; return 1; }
    [ -n "$fw_ln" ]
    [ "$export_ln" -lt "$fw_ln" ]
}

@test "T-5535: ~/.local/bin already on PATH — no export line" {
    run run_banner /home/reader/my-project /home/reader/.local/bin:/usr/bin:/bin
    [ "$status" -eq 0 ]
    [[ "$output" == *"fw doctor"* ]]
    [[ "$output" != *'export PATH='* ]]
}
