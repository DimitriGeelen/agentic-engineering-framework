# Shared helpers for the fresh-machine simulation files (T-1635, T-3747):
#   tests/unit/upgrade_fresh_machine_simulation.bats
#   tests/unit/upgrade_fresh_machine_simulation_vendored.bats
#   tests/unit/t5962_upgrade_keeps_schedule.bats
# Split out because one file outgrew the unit runner's 900s per-file cap under
# full-suite load. Both files are the §Consumer-Facing Command Hygiene guard.

setup() {
    TEST_TEMP_DIR="$(mktemp -d -t fw-fresh-machine-XXXXXX)"
    export FRAMEWORK_ROOT
}

teardown() {
    [ -d "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"
}

# Build a simulated "tagged framework release" by cloning FRAMEWORK_ROOT
# into a bare repo. The bare URL is suitable for file:// upstream_repo.
make_upstream_bare() {
    local bare="$1"
    # --shared keeps it cheap (no full object copy); --bare is required for
    # the consumer's clone-from-upstream path.
    git clone --quiet --bare --shared "$FRAMEWORK_ROOT" "$bare" 2>/dev/null
}

# Build a consumer project: proj/.agentic-framework/ (clone of upstream)
# + proj/.framework.yaml (with upstream_repo pointing at the bare).
make_fresh_consumer() {
    local proj="$1"
    local upstream_bare="$2"
    mkdir -p "$proj"
    git clone --quiet --depth=1 "file://$upstream_bare" "$proj/.agentic-framework" 2>/dev/null
    cat > "$proj/.framework.yaml" <<YAML
project_name: $(basename "$proj")
version: 1.0.0
provider: claude
upstream_repo: file://$upstream_bare
YAML
}

# Run a command under "fresh-machine" simulation:
#   - cwd = consumer project (so PROJECT_ROOT resolves to it, not to the
#     dev-host's framework repo via find_project_root's upward walk)
#   - env -i  (full env strip — no FRAMEWORK_ROOT, no PROJECT_ROOT, no
#     framework-shim PATH entries leaking from the dev machine)
#   - minimal PATH (/usr/local/bin:/usr/bin:/bin only — what a fresh
#     LXC / container would have)
#   - HOME = tempdir (so any ~/.local/bin/fw shim on the dev host is
#     invisible)
fresh_run() {
    local proj="$1"; shift
    (cd "$proj" && env -i \
        PATH="/usr/local/bin:/usr/bin:/bin" \
        HOME="$TEST_TEMP_DIR/home" \
        "$proj/.agentic-framework/bin/fw" "$@")
}

# Build a consumer the way a user does: `fw init` in an empty git repo.
make_vendored_consumer() {
    local proj="$1"
    mkdir -p "$proj"
    git init -q "$proj"
    (cd "$proj" && "$FRAMEWORK_ROOT/bin/fw" init . --provider claude >/dev/null 2>&1)
}

# The upstream bare is cloned from committed HEAD; overlay the working-tree
# copies of the named files as one extra commit so the test judges the code
# under edit, not the last commit.
# T-4587: push to an explicit branch and point the bare's HEAD at it. When
# FRAMEWORK_ROOT is a detached HEAD (a CI checkout pinned to a sha), the bare's
# HEAD is a bare sha, `push origin HEAD` has no branch to update and fails, and
# the consumer's clone (which follows the bare's HEAD) never sees the overlay.
overlay_upstream() {
    local bare="$1"; shift
    local wc="$TEST_TEMP_DIR/overlay-wc"
    git clone --quiet "$bare" "$wc" 2>/dev/null
    local f
    for f in "$@"; do cp "$FRAMEWORK_ROOT/$f" "$wc/$f"; done
    git -C "$wc" add -- "$@"
    git -C "$wc" -c user.name=t -c user.email=t@t commit --quiet --no-gpg-sign -m "overlay" >/dev/null 2>&1 || true
    git -C "$wc" push --quiet origin HEAD:refs/heads/fw-test-overlay
    git --git-dir="$bare" symbolic-ref HEAD refs/heads/fw-test-overlay
    rm -rf "$wc"
}
