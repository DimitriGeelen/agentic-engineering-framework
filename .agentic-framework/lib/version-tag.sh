#!/bin/bash
# lib/version-tag.sh — the be-tag a build sits exactly on (T-5615).
#
# FW_VERSION (bin/fw _derive_version) is release-based on purpose: it excludes
# vX.Y.Z-be.N tags so every version comparison stays release-based (T-4431).
# A field tester on a be-tag therefore reads `1.8.15+3777.g277042c72` and cannot
# tell which be-tag that is. This file adds the tag as DISPLAY ONLY:
#
#   writer  fw_record_version_tag  — called by `fw upgrade` beside
#                                     fw_record_version_sha; writes `version_tag:`
#                                     into the consumer's .framework.yaml, or
#                                     removes it when the source is on no be-tag
#   reader  fw_version_tag         — live `git tag --points-at` in a git checkout;
#                                     the recorded field in a vendored copy
#   display fw_version_display     — "<version> (<tag>)"
#
# Writer and reader live together (L-399: a pin format is a producer/consumer
# contract). NOTHING that compares versions may read `version_tag` — the field
# names a build, it does not order builds. tests/unit/t5615_version_build_tag.bats
# pins that lib/version-relation.sh and lib/release-tags.sh never mention it.

# The highest vX.Y.Z-be.N tag pointing exactly at HEAD of $1, or empty.
fw_be_tag_at_head() {
    local froot="$1"
    { [ -d "$froot/.git" ] || [ -f "$froot/.git" ]; } || return 0
    git -C "$froot" tag --points-at HEAD --list 'v[0-9]*-be.*' 2>/dev/null | sort -V | tail -1
}

# fw_record_version_tag <framework.yaml> <framework_root>
# Best-effort, like fw_record_version_sha: a source without git leaves the file
# untouched (we learned nothing, so we do not erase what an earlier run knew).
fw_record_version_tag() {
    local yf="$1" froot="${2:-${FRAMEWORK_ROOT:-.}}" tag tmp
    [ -f "$yf" ] || return 0
    { [ -d "$froot/.git" ] || [ -f "$froot/.git" ]; } || return 0
    git -C "$froot" rev-parse HEAD >/dev/null 2>&1 || return 0
    tag="$(fw_be_tag_at_head "$froot")"
    tmp="${yf}.vttmp"
    if [ -n "$tag" ]; then
        if grep -q "^version_tag:" "$yf" 2>/dev/null; then
            sed "s/^version_tag:.*/version_tag: $tag/" "$yf" > "$tmp" && mv "$tmp" "$yf"
        else
            echo "version_tag: $tag" >> "$yf"
        fi
    elif grep -q "^version_tag:" "$yf" 2>/dev/null; then
        # The source moved off a be-tag: a stale tag would name the wrong build.
        grep -v "^version_tag:" "$yf" > "$tmp" && mv "$tmp" "$yf"
    fi
    return 0
}

# fw_version_tag <framework_root> <project_root> <fw_version>
# A git checkout answers live. A vendored copy has no tags, so use the field
# `fw upgrade` recorded — only when the pinned `version:` equals the running
# version, so a copy replaced without an upgrade never shows another build's tag.
fw_version_tag() {
    local froot="$1" proot="$2" ver="$3" yf pinned
    if [ -d "$froot/.git" ] || [ -f "$froot/.git" ]; then
        fw_be_tag_at_head "$froot"
        return 0
    fi
    yf="$proot/.framework.yaml"
    [ -f "$yf" ] || return 0
    pinned=$(grep "^version:" "$yf" 2>/dev/null | head -1 | sed 's/^version:[[:space:]]*//' || true)
    [ -n "$pinned" ] && [ "$pinned" = "$ver" ] || return 0
    grep "^version_tag:" "$yf" 2>/dev/null | head -1 | sed 's/^version_tag:[[:space:]]*//' || true
}

# fw_version_display <version> <tag>
fw_version_display() {
    if [ -n "${2:-}" ]; then
        echo "$1 ($2)"
    else
        echo "$1"
    fi
}
