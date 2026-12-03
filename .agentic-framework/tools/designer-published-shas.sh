#!/usr/bin/env bash
# tools/designer-published-shas.sh — regenerate policy/designer-published-shas.tsv (T-5475).
#
# The table lists every Workflow Designer build and validator AEF has ever pinned,
# with the sha256 the pin recorded for it. It is mined from the git history of
# policy/designer-pin.yaml: every committed version of the pin names one build
# (version + sha256) and, from 0.30.0 on, one validator (validator_path +
# validator_sha256). `fw upgrade` reads the table to prove that a superseded file
# in a consumer's vendor/designer/ is the published bytes of an older version,
# because AEF's own vendor/designer/ does not keep every build (T-5273 onward
# delete the previous one at a re-pin).
#
# Usage: tools/designer-published-shas.sh [--check]
#   no flag  — rewrite policy/designer-published-shas.tsv
#   --check  — exit 1 when the committed table differs from what history gives
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$ROOT/policy/designer-published-shas.tsv"
PIN="policy/designer-pin.yaml"

_val() { # _val <key> <file>: unquoted scalar value of a top-level key
    grep -E "^$1:" "$2" 2>/dev/null | head -1 | sed -e "s/^$1:[[:space:]]*//" -e 's/[[:space:]]*#.*$//' -e 's/^"//' -e 's/"$//' || true
}

tmp="$(mktemp)"; pinf="$(mktemp)"
trap 'rm -f "$tmp" "$pinf"' EXIT
git -C "$ROOT" log --format=%H -- "$PIN" | while read -r c; do
    git -C "$ROOT" show "$c:$PIN" > "$pinf" 2>/dev/null || continue
    v="$(_val version "$pinf")"; s="$(_val sha256 "$pinf")"
    [ -n "$v" ] && [ -n "$s" ] && printf 'designer\t%s\t%s\n' "$v" "$s"
    vp="$(_val validator_path "$pinf")"; vs="$(_val validator_sha256 "$pinf")"
    if [ -n "$vp" ] && [ -n "$vs" ]; then
        vv="$(basename "$vp")"; vv="${vv#validate-workflow-}"; vv="${vv%.py}"
        printf 'validator\t%s\t%s\n' "$vv" "$vs"
    fi
done | sort -u -t$'\t' -k1,1 -k2,2V -k3,3 > "$tmp"

new="$(mktemp)"; trap 'rm -f "$tmp" "$pinf" "$new"' EXIT
{
    echo "# policy/designer-published-shas.tsv — every Workflow Designer build and validator AEF"
    echo "# has pinned, with the sha256 its pin recorded (T-5475). kind<TAB>version<TAB>sha256."
    echo "# Generated from the git history of policy/designer-pin.yaml by"
    echo "# tools/designer-published-shas.sh; regenerate after a re-pin. Read by fw upgrade to"
    echo "# prune superseded builds from a consumer's vendor/designer/ (lib/upgrade.sh)."
    cat "$tmp"
} > "$new"

if [ "${1:-}" = "--check" ]; then
    if cmp -s "$new" "$OUT"; then echo "designer-published-shas.tsv: current"; exit 0; fi
    echo "designer-published-shas.tsv: stale — run tools/designer-published-shas.sh" >&2
    diff "$OUT" "$new" >&2 || true
    exit 1
fi
cp "$new" "$OUT"
echo "wrote $OUT ($(grep -vc '^#' "$OUT") entries)"
