# T-5930: a terminal grant counts only while the request it answers is open, so a test
# that writes a grant by hand files that request too.
# seed_tier0_grant ROOT COMMAND_HASH EPOCH
seed_tier0_grant() {
    local rid="T0R-fixture-$RANDOM$RANDOM"
    mkdir -p "$1/.context/approvals" "$1/.context/working"
    printf "command_hash: '%s'\nstatus: pending\nrequest_id: %s\n" "$2" "$rid" \
        > "$1/.context/approvals/pending-${2:0:12}.yaml"
    echo "$2 $3 $rid" > "$1/.context/working/.tier0-approval"
}
