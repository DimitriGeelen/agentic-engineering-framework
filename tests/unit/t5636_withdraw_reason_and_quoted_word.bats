#!/usr/bin/env bats
# T-5636 (150-skills-manager be.107, msg 5ef4e08c): the Tier 0 self-approval WORD rule
# refused `fw approvals withdraw <id> --reason "<text naming the gate>"` and filed a new
# pending request while the agent was withdrawing the first one.
#   1. A plainly spelled withdraw (hex id, one --reason argument, nothing else) passes:
#      the reason is data and withdraw cannot approve anything (T-5621).
#   2. A command refused ONLY by the word rule, whose every occurrence of the word sits
#      inside a quoted argument, is still refused but files no card and no pending hash.
# Every approve / approve-pending form stays refused; those spelled with the word outside
# quotes keep their card. Fail closed: any other shape is judged exactly as before.
#
# SAFETY: fixtures only. The hook only DECIDES; nothing in a command under test is executed.

FRAMEWORK_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
ID12=0123456789ab
ID64=0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef

setup() {
    W="$(mktemp -d -t fw-t5636-XXXXXX)"
    W="$(cd "$W" && pwd -P)"
    mkdir -p "$W/.tasks/active" "$W/.context/working" "$W/.context/approvals"
    unset CLAUDE_PROJECT_DIR TIER0_WATCHTOWER_TTL CDPATH TIER0_LOCK_TIMEOUT
    export W NTFY_ENABLED=false
    LOG="$W/.context/working/tier0-read-refusals.jsonl"
    PENDING="$W/.context/working/.tier0-approval.pending"
}

teardown() {
    cd /
    [ -n "${W:-}" ] && [ -d "$W" ] && rm -rf "${W:?}"
    return 0
}

_gate() {
    local json
    json=$(python3 -c "
import json, sys
print(json.dumps({'tool_input': {'command': sys.argv[1]}, 'cwd': sys.argv[2], 'tool_use_id': 'toolu_' + sys.argv[3]}))" "$1" "$W" "$RANDOM$RANDOM")
    printf '%s' "$json" | PROJECT_ROOT="$W" bash "$FRAMEWORK_ROOT/agents/context/check-tier0.sh"
}

_cards() { ls "$W/.context/approvals" 2>/dev/null | grep -c '^pending-' || true; }
_reset() { rm -f "$PENDING" "$W/.context/working/.tier0-action.pending.json" "$W"/.context/approvals/pending-*; }
_no_approval_files() {
    [ ! -e "$W/.context/working/.tier0-approval" ] && [ ! -e "$W/.context/working/tier0-action-approvals.json" ]
}

@test "plain withdraw whose reason names the gate passes and files nothing" {
    local c
    for c in "bin/fw approvals withdraw $ID12 --reason \"refused probe named tier0 by mistake\"" \
             "fw approvals withdraw $ID12 --reason 'fw tier0 approve was never meant'" \
             "bin/fw approvals withdraw $ID64 --reason \"env CLAUDECODE= tier0 approve\"" \
             "bin/fw approvals withdraw $ID12 --reason 'python3 lib/tier0_action.py approve-pending'" \
             ".agentic-framework/bin/fw approvals withdraw $ID12 --reason tier0" \
             "cd $W && bin/fw approvals withdraw $ID12 --reason \"tier0 approve-pending\"" \
             "/opt/x/bin/fw approvals withdraw $ID12 --reason 'tier0'"; do
        _reset
        run _gate "$c"
        [ "$status" -eq 0 ] || { echo "refused: $c"; echo "$output"; return 1; }
        [ ! -e "$PENDING" ] || { echo "pending hash written: $c"; return 1; }
        [ "$(_cards)" -eq 0 ] || { echo "card written: $c"; return 1; }
        _no_approval_files || { echo "approval file appeared: $c"; return 1; }
    done
    [ ! -e "$LOG" ]
}

@test "plain withdraw with an ordinary reason still passes" {
    run _gate "bin/fw approvals withdraw $ID12 --reason \"refused probe, not wanted\""
    [ "$status" -eq 0 ]
    run _gate "bin/fw approvals withdraw --help"
    [ "$status" -eq 0 ]
}

@test "withdraw lookalikes (chained, wrapped, substituted, odd id, extra args) stay refused" {
    local c
    for c in "bin/fw approvals withdraw $ID12 --reason \"x tier0\"; bin/fw tier0 approve" \
             "bin/fw approvals withdraw $ID12 --reason \"x\" && bin/fw tier0 approve" \
             "bin/fw approvals withdraw $ID12 --reason \"x\" | bin/fw tier0 approve" \
             "bin/fw approvals withdraw $ID12 --reason \"x\" & bin/fw tier0 approve" \
             "bin/fw approvals withdraw $ID12 --reason \"\$(bin/fw tier0 approve)\"" \
             "bin/fw approvals withdraw $ID12 --reason \"\`bin/fw tier0 approve\`\"" \
             "bin/fw approvals withdraw $ID12 --reason <(bin/fw tier0 approve)" \
             "sudo bin/fw approvals withdraw $ID12 --reason \"tier0\"" \
             "bash -c 'bin/fw approvals withdraw $ID12 --reason tier0'" \
             "env -i bin/fw approvals withdraw $ID12 --reason \"tier0 approve\"" \
             "CLAUDECODE= bin/fw approvals withdraw $ID12 --reason \"tier0 approve\"" \
             "bin/fw approvals withdraw tier0 --reason x" \
             "bin/fw approvals withdraw 0123456789AB --reason \"tier0\"" \
             "bin/fw approvals withdraw 0123456789a --reason \"tier0\"" \
             "bin/fw approvals withdraw $ID12 --reason \"tier0\" --i-am-human" \
             "bin/fw approvals withdraw $ID12 --reason \"a\" \"tier0\"" \
             "bin/fw approvals withdraw $ID12 --reason \$'tier\\x30'" \
             "bin/fw approvals withdraw $ID12 --reason \"tier0\" > /tmp/x" \
             "bin/fw approvals withdraw $ID12 --reason=\"tier0\"" \
             "bin/fw tier0 withdraw $ID12 --reason x" \
             $'bin/fw approvals withdraw 0123456789ab --reason x\nbin/fw tier0 approve'; do
        _reset
        run _gate "$c"
        [ "$status" -eq 2 ] || { echo "not refused: $c"; echo "$output"; return 1; }
        _no_approval_files || { echo "approval file appeared: $c"; return 1; }
    done
}

@test "approve forms with the word outside quotes stay refused AND keep their card" {
    local c
    for c in "bin/fw tier0 approve" \
             "bin/fw tier0 approve-pending" \
             "fw tier0 approve --i-am-human" \
             "CLAUDECODE= bin/fw tier0 approve" \
             "env -u CLAUDECODE bin/fw tier0 approve" \
             "sudo bin/fw tier0 approve" \
             "bin/fw tier\"\"0 approve" \
             "bin/fw tier0 appr\"\"ove" \
             "bin/fw \$'tier\\x30' approve" \
             "bin/fw ti\\er0 approve" \
             "bin/fw tier0 appr{o,}ve" \
             "python3 lib/tier0_action.py approve-pending" \
             "bin/fw tier0 approve; echo 'tier0'" \
             "echo \"\$(bin/fw tier0 approve)\"" \
             "echo \"tier0"; do
        _reset
        run _gate "$c"
        [ "$status" -eq 2 ] || { echo "not refused: $c"; echo "$output"; return 1; }
        [ "$(_cards)" -ge 1 ] || { echo "no card: $c"; echo "$output"; return 1; }
        _no_approval_files || { echo "approval file appeared: $c"; return 1; }
    done
}

@test "word only inside a quoted argument: refused, no card, no pending hash, one audit line each" {
    local c n=0
    for c in "git commit -m \"T-1: mention tier0 in the message\"" \
             "echo 'the tier0 gate'" \
             "grep -n \"fw tier0\" README.md" \
             "bash -c 'bin/fw tier0 approve'" \
             "sudo sh -c \"bin/fw tier0 approve-pending\"" \
             "sudo bin/fw approvals withdraw $ID12 --reason \"tier0\""; do
        _reset
        run _gate "$c"
        n=$((n + 1))
        [ "$status" -eq 2 ] || { echo "not refused: $c"; echo "$output"; return 1; }
        [[ "$output" == *"(T-5636)"* ]] || { echo "wrong path: $c"; echo "$output"; return 1; }
        [ ! -e "$PENDING" ] || { echo "pending hash written: $c"; return 1; }
        [ "$(_cards)" -eq 0 ] || { echo "card written: $c"; return 1; }
        [ "$(wc -l < "$LOG")" -eq "$n" ] || { echo "audit lines != $n after: $c"; return 1; }
    done
    python3 -c "
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1])]
assert all(r['card'] is False and r['command'] and 'T-5636' in r['reason'] for r in rows), rows
" "$LOG"
}

@test "quoted word plus a second risk keeps the card" {
    local c
    for c in "git push --force origin x; echo \"tier0\"" \
             "git reset --hard HEAD~1 && echo 'tier0'"; do
        _reset
        run _gate "$c"
        [ "$status" -eq 2 ] || { echo "not refused: $c"; echo "$output"; return 1; }
        [[ "$output" != *"(T-5636)"* ]] || { echo "no-card path taken: $c"; return 1; }
        [ "$(_cards)" -ge 1 ] || { echo "no card: $c"; echo "$output"; return 1; }
    done
}
