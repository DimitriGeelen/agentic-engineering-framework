#!/bin/bash
# self-vendor-files.sh — which source files `fw vendor self` keeps in .agentic-framework/.
#
# T-5823: the _self_vendor_{libs,agents,web,policy} helpers (lib/upgrade.sh) and the
# audit's check_self_vendor_drift each carried their own extension or name list. A
# tracked file with an unlisted extension (web/requirements.txt, policy/*.nft) was
# never synced, and every check stayed green because each used a similar list. One
# enumeration, used by both sides, so they cannot disagree about what counts.
#
# The set is what do_vendor (bin/fw) ships for the same include: the whole subtree
# minus do_vendor's excludes. Gitignored files are dropped too: they are host-local
# and must not be committed into the copy. tests/unit/t5823_self_vendor_whole_tree.bats
# fails if do_vendor gains an exclude this function does not honour.

# _sv_source_files <framework-root> <include>
# Prints the absolute path of every file under <root>/<include> that belongs in the
# copy, one per line. Prints nothing when the subtree is absent. Always returns 0.
_sv_source_files() {
    local root="$1" inc="$2" files ignored rc=0
    [ -d "$root/$inc" ] || return 0
    files=$(cd "$root" && find "$inc" \
        \( -name __pycache__ -o -name node_modules -o -name .git -o -path 'lib/ts/src' \) -prune -o \
        -type f ! -name '*.pyc' ! -name '.DS_Store' \
        ! -path 'lib/ts/tsconfig.json' ! -path 'lib/ts/package.json' ! -path 'lib/ts/package-lock.json' \
        -print 2>/dev/null) || true
    [ -n "$files" ] || return 0
    # check-ignore exits 0 = some ignored, 1 = none, anything else = git could not
    # answer (no git, not a repository). The last case means "not ignored": skipping
    # files on a git failure would hide drift. A tracked file is never reported.
    ignored=$(printf '%s\n' "$files" | git -C "$root" -c core.quotePath=off check-ignore --stdin 2>/dev/null) || rc=$?
    if [ "$rc" -eq 0 ] && [ -n "$ignored" ]; then
        files=$(printf '%s\n' "$files" | grep -vxF -f <(printf '%s\n' "$ignored")) || true
        [ -n "$files" ] || return 0
    fi
    while IFS= read -r inc; do
        printf '%s/%s\n' "$root" "$inc"
    done <<< "$files"
    return 0
}
