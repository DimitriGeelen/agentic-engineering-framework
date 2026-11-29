#!/usr/bin/env bash
# lib/designer-version.sh — semver order for Workflow Designer versions (T-5454).
#
# 832 cuts two kinds of designer release (832 T-1539): stable `designer-vX.Y.Z` and
# bleeding-edge `designer-vX.Y.Z-be.N`, where a be cut PRECEDES the stable release of
# the same X.Y.Z. Semver order, which this file is the one implementation of:
#
#     0.54.0 < 0.55.0-be.1 < 0.55.0-be.2 < 0.55.0-be.10 < 0.55.0 < 0.55.1-be.1
#
# Neither `sort -V` (puts 0.55.0-be.1 AFTER 0.55.0) nor a lexical compare (PL-021:
# 0.9.0 above 0.11.0) gives that order. Readers: agents/designer/designer.sh
# (check-currency), lib/release.sh (tag-and-release refuses a be-cut pin).
# Pinned by tests/unit/t5454_designer_be_cuts.bats.
#
# Accepted shape: [designer-][v]X.Y.Z[-PRE][+BUILD], PRE = dot-separated identifiers
# (semver §11: numeric identifiers compare as integers and rank below alphanumeric;
# a longer set of identifiers ranks above a shorter equal prefix). Missing X.Y.Z
# components pad as 0. Build metadata is ignored.

# designer_version_norm <v> — strip a `designer-` and `v` prefix and `+build`.
designer_version_norm() {
    local v="${1#designer-}"
    v="${v#v}"
    printf '%s' "${v%%+*}"
}

# designer_version_is_be <v> — true when <v> is a bleeding-edge cut (-be.N).
designer_version_is_be() {
    local v; v="$(designer_version_norm "$1")"
    [[ "$v" =~ ^[0-9]+(\.[0-9]+)*-be\.[0-9]+$ ]]
}

# designer_version_cmp <a> <b> — prints -1, 0 or 1 (a<b, a==b, a>b). Exit 0.
designer_version_cmp() {
    local a b ac bc ap bp
    a="$(designer_version_norm "$1")"; b="$(designer_version_norm "$2")"
    ac="${a%%-*}"; bc="${b%%-*}"
    ap=""; bp=""
    [ "$ac" != "$a" ] && ap="${a#*-}"
    [ "$bc" != "$b" ] && bp="${b#*-}"

    local -a x y
    local n i xi yi
    IFS='.' read -r -a x <<< "$ac"
    IFS='.' read -r -a y <<< "$bc"
    n=${#x[@]}; [ ${#y[@]} -gt "$n" ] && n=${#y[@]}
    [ "$n" -lt 3 ] && n=3
    for ((i = 0; i < n; i++)); do
        xi="${x[i]:-0}"; xi="${xi//[^0-9]/}"; xi="${xi:-0}"
        yi="${y[i]:-0}"; yi="${yi//[^0-9]/}"; yi="${yi:-0}"
        if ((10#$xi > 10#$yi)); then echo 1; return 0; fi
        if ((10#$xi < 10#$yi)); then echo -1; return 0; fi
    done

    # Same core: a release ranks ABOVE any of its pre-releases.
    if [ -z "$ap" ] && [ -z "$bp" ]; then echo 0; return 0; fi
    if [ -z "$ap" ]; then echo 1; return 0; fi
    if [ -z "$bp" ]; then echo -1; return 0; fi

    IFS='.' read -r -a x <<< "$ap"
    IFS='.' read -r -a y <<< "$bp"
    n=${#x[@]}; [ ${#y[@]} -gt "$n" ] && n=${#y[@]}
    for ((i = 0; i < n; i++)); do
        if [ $i -ge ${#x[@]} ]; then echo -1; return 0; fi
        if [ $i -ge ${#y[@]} ]; then echo 1; return 0; fi
        xi="${x[i]}"; yi="${y[i]}"
        if [[ "$xi" =~ ^[0-9]+$ ]] && [[ "$yi" =~ ^[0-9]+$ ]]; then
            if ((10#$xi > 10#$yi)); then echo 1; return 0; fi
            if ((10#$xi < 10#$yi)); then echo -1; return 0; fi
        elif [[ "$xi" =~ ^[0-9]+$ ]]; then echo -1; return 0
        elif [[ "$yi" =~ ^[0-9]+$ ]]; then echo 1; return 0
        else
            if [[ "$xi" > "$yi" ]]; then echo 1; return 0; fi
            if [[ "$xi" < "$yi" ]]; then echo -1; return 0; fi
        fi
    done
    echo 0
}

# designer_version_gt <a> <b> — true (0) when a > b in semver order.
designer_version_gt() {
    [ "$(designer_version_cmp "$1" "$2")" = "1" ]
}
