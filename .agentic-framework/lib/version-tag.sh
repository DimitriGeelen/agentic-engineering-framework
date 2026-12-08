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
# T-5631: between be-tags the nearest EARLIER be-tag and the commit distance are
# recorded too (`version_tag_distance:`, from `git describe --tags --match
# 'v*-be.*'`), and the label reads "<tag> + N commits". Exactly on a tag the
# T-5615 output is unchanged; with no reachable be-tag nothing is shown.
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

# "<tag> <distance>" for the nearest be-tag at or before HEAD of $1, or empty.
# Exactly on a tag the distance is 0 and the tag is fw_be_tag_at_head's (highest
# of several), so T-5615's choice is kept.
fw_be_tag_nearest() {
    local froot="$1" exact desc dist tag
    { [ -d "$froot/.git" ] || [ -f "$froot/.git" ]; } || return 0
    exact="$(fw_be_tag_at_head "$froot")"
    if [ -n "$exact" ]; then
        echo "$exact 0"
        return 0
    fi
    desc="$(git -C "$froot" describe --tags --long --match 'v[0-9]*-be.*' HEAD 2>/dev/null)" || return 0
    # <tag>-<N>-g<sha>; the tag itself contains hyphens, so strip from the right.
    desc="${desc%-g*}"
    dist="${desc##*-}"
    tag="${desc%-*}"
    case "$dist" in ''|*[!0-9]*) return 0 ;; esac
    [ -n "$tag" ] || return 0
    echo "$tag $dist"
}

# fw_tag_label <tag> <distance>  →  "<tag>" or "<tag> + N commit(s)"
fw_tag_label() {
    local tag="$1" dist="${2:-0}"
    [ -n "$tag" ] || return 0
    case "$dist" in
        ''|0|*[!0-9]*) echo "$tag" ;;
        1) echo "$tag + 1 commit" ;;
        *) echo "$tag + $dist commits" ;;
    esac
}

# fw_record_version_tag <framework.yaml> <framework_root>
# Best-effort, like fw_record_version_sha: a source without git leaves the file
# untouched (we learned nothing, so we do not erase what an earlier run knew).
fw_record_version_tag() {
    local yf="$1" froot="${2:-${FRAMEWORK_ROOT:-.}}" tag tmp
    [ -f "$yf" ] || return 0
    { [ -d "$froot/.git" ] || [ -f "$froot/.git" ]; } || return 0
    git -C "$froot" rev-parse HEAD >/dev/null 2>&1 || return 0
    local nearest dist
    nearest="$(fw_be_tag_nearest "$froot")"
    tag="${nearest% *}"
    dist="${nearest##* }"
    [ -n "$nearest" ] || { tag=""; dist=""; }
    tmp="${yf}.vttmp"
    if [ -n "$tag" ]; then
        if grep -q "^version_tag:" "$yf" 2>/dev/null; then
            sed "s/^version_tag:.*/version_tag: $tag/" "$yf" > "$tmp" && mv "$tmp" "$yf"
        else
            echo "version_tag: $tag" >> "$yf"
        fi
    elif grep -q "^version_tag:" "$yf" 2>/dev/null; then
        # No be-tag reachable: a stale tag would name the wrong build.
        grep -v "^version_tag:" "$yf" > "$tmp" && mv "$tmp" "$yf"
    fi
    if [ -n "$tag" ] && [ "${dist:-0}" != "0" ]; then
        if grep -q "^version_tag_distance:" "$yf" 2>/dev/null; then
            sed "s/^version_tag_distance:.*/version_tag_distance: $dist/" "$yf" > "$tmp" && mv "$tmp" "$yf"
        else
            echo "version_tag_distance: $dist" >> "$yf"
        fi
    elif grep -q "^version_tag_distance:" "$yf" 2>/dev/null; then
        # Exactly on a tag, or no tag at all: a stale distance would mislabel it.
        grep -v "^version_tag_distance:" "$yf" > "$tmp" && mv "$tmp" "$yf"
    fi
    return 0
}

# fw_version_tag <framework_root> <project_root> <fw_version>
# Prints the label: "<tag>" exactly on a be-tag, "<tag> + N commits" after one.
# A git checkout answers live. A vendored copy has no tags, so use the field
# `fw upgrade` recorded — only when the pinned `version:` equals the running
# version, so a copy replaced without an upgrade never shows another build's tag.
fw_version_tag() {
    local froot="$1" proot="$2" ver="$3" yf pinned nearest tag dist
    if [ -d "$froot/.git" ] || [ -f "$froot/.git" ]; then
        nearest="$(fw_be_tag_nearest "$froot")"
        [ -n "$nearest" ] && fw_tag_label "${nearest% *}" "${nearest##* }"
        return 0
    fi
    yf="$proot/.framework.yaml"
    [ -f "$yf" ] || return 0
    pinned=$(grep "^version:" "$yf" 2>/dev/null | head -1 | sed 's/^version:[[:space:]]*//' || true)
    [ -n "$pinned" ] && [ "$pinned" = "$ver" ] || return 0
    tag=$(grep "^version_tag:" "$yf" 2>/dev/null | head -1 | sed 's/^version_tag:[[:space:]]*//' || true)
    dist=$(grep "^version_tag_distance:" "$yf" 2>/dev/null | head -1 | sed 's/^version_tag_distance:[[:space:]]*//' || true)
    fw_tag_label "$tag" "$dist"
}

# fw_version_display <version> <tag>
fw_version_display() {
    if [ -n "${2:-}" ]; then
        echo "$1 ($2)"
    else
        echo "$1"
    fi
}
