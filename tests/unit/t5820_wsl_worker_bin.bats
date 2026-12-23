#!/usr/bin/env bats
# T-5820 — on WSL, `command -v claude` can find the Windows npm install under /mnt/c/. A review
# worker running it sees the repo as \\wsl.localhost\... and dies on git "dubious ownership".
# The claude-kind review worker must never be a binary on a Windows mount.
#
# The mount pattern (_WIN_MOUNT_RE) is overridden after sourcing, so no real /mnt/c is needed.
# The dispatch tests run cmd_dispatch itself in a sandbox project; every binary is a stub.

setup() {
    FRAMEWORK_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    SCRIPT="${T5820_SCRIPT:-$FRAMEWORK_ROOT/agents/termlink/termlink.sh}"
    T="$(cd "$(mktemp -d)" && pwd -P)"
    WIN="$T/mnt/c/npm"
    LIN="$T/linux/bin"
    TOOLS="$T/tools"
    PROJ="$T/proj"
    PD="$T/dispatch"
    mkdir -p "$WIN" "$LIN" "$TOOLS" "$PROJ/.context/working" "$PROJ/policy" "$PD" "$T/home/.local/bin"
    export HOME="$T/home"
    # PATH without any real claude: the system dirs only.
    SYS=/usr/bin:/bin
    ! PATH="$SYS" type -P claude || skip "a real claude sits in $SYS on this host"
    unset FW_DISPATCH_LEGACY_DIR FW_TERMLINK_MAX_WORKERS FW_DISPATCH_LIMIT TMUX TMUX_PANE
    export FW_DISPATCH_DIR="$PD" PROJECT_ROOT="$PROJ"
}

teardown() { rm -rf "$T"; }

stub() { mkdir -p "$(dirname "$1")"; printf '#!/bin/sh\nexit 1\n' > "$1"; chmod +x "$1"; }

# resolve <PATH prefix>
resolve() {
    run env PATH="$1:$SYS" bash -c "source '$SCRIPT' >/dev/null 2>&1; _WIN_MOUNT_RE='^$T/mnt/[a-z]/'; _resolve_claude_bin"
}

# dispatch <PATH prefix> — a real claude-kind review dispatch, up to whatever the stubs allow
dispatch() {
    local s
    for s in termlink tmux systemd-run sudo; do stub "$TOOLS/$s"; done
    cp "$FRAMEWORK_ROOT/policy/review-backends.yaml" "$PROJ/policy/"
    git -C "$PROJ" init -q
    git -C "$PROJ" -c user.name=t -c user.email=t@t add policy
    git -C "$PROJ" -c user.name=t -c user.email=t@t commit -qm init
    run env PATH="$TOOLS:$1:$SYS" TERMLINK_BIN="$TOOLS/termlink" bash -c "cd '$PROJ' && source '$SCRIPT' >/dev/null 2>&1
        _WIN_MOUNT_RE='^$T/mnt/[a-z]/'
        cmd_dispatch --task T-5820 --name t5820-seat --task-type review --prompt 'review it' --project '$PROJ' </dev/null"
    echo "$output"
}

@test "T-5820: Windows claude first, Linux claude second -> the Linux one" {
    stub "$WIN/claude"; stub "$LIN/claude"
    resolve "$WIN:$LIN"
    [ "$status" -eq 0 ]
    [ "$output" = "$LIN/claude" ]
}

@test "T-5820: only a Windows claude -> refusal naming it and the fix" {
    stub "$WIN/claude"
    resolve "$WIN"
    [ "$status" -ne 0 ]
    [[ "$output" == *"$WIN/claude"* ]]
    [[ "$output" == *"Install the Linux claude"* ]]
}

@test "T-5820: only a Linux claude -> that one, as before" {
    stub "$LIN/claude"
    resolve "$LIN"
    [ "$status" -eq 0 ]
    [ "$output" = "$LIN/claude" ]
}

@test "T-5820: a symlink outside the mount that points at the Windows claude is skipped" {
    stub "$WIN/claude"; stub "$LIN/claude"
    mkdir -p "$T/links"; ln -s "$WIN/claude" "$T/links/claude"
    resolve "$T/links:$LIN"
    [ "$status" -eq 0 ]
    [ "$output" = "$LIN/claude" ]
}

@test "T-5820: Windows claude on PATH, Linux one only in ~/.local/bin -> the ~/.local/bin one" {
    stub "$WIN/claude"; stub "$HOME/.local/bin/claude"
    resolve "$WIN"
    [ "$status" -eq 0 ]
    [ "$output" = "$HOME/.local/bin/claude" ]
}

@test "T-5820: no claude anywhere -> nothing printed, the caller's own refusal applies" {
    resolve "$LIN"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
}

@test "T-5820: the shipped pattern matches /mnt/<letter>/ only, and the environment cannot change it" {
    run env _WIN_MOUNT_RE=nothing bash -c "source '$SCRIPT' >/dev/null 2>&1
        for p in /mnt/c/npm/claude /mnt/d/claude /mnt/data/claude /usr/local/bin/claude /srv/mnt/c/claude; do
            if _on_windows_mount \$p; then echo \$p; fi
        done"
    [ "$status" -eq 0 ]
    [ "$output" = $'/mnt/c/npm/claude\n/mnt/d/claude' ]
}

@test "T-5820: a review dispatch records the Linux claude as its worker binary" {
    stub "$WIN/claude"; stub "$LIN/claude"
    dispatch "$WIN:$LIN"
    [ "$(cat "$PD"/t5820-seat-*/worker_bin)" = "$LIN/claude" ]
}

@test "T-5820: a review dispatch with only the Windows claude stops before recording a binary" {
    stub "$WIN/claude"
    dispatch "$WIN"
    [ "$status" -ne 0 ]
    [[ "$output" == *"the only claude found is the Windows install $WIN/claude"* ]]
    ! ls "$PD"/t5820-seat-*/worker_bin 2>/dev/null || false
}
