#!/bin/bash
# Fabric Agent - Component topology system for codebase self-awareness
#
# Commands:
#   register <path>     Create component card for a file
#   scan                Batch-create skeleton cards for unregistered files
#   search <keyword>    Search components by tags, name, purpose
#   get <component>     Show full component card
#   deps <file-path>    Show dependencies for a file (what it uses + what uses it)
#   impact <file-path>  Full transitive downstream chain
#   blast-radius [ref]  Downstream impact of a commit (default: HEAD)
#   ui <route>          Interactive elements on a route
#   drift               Detect unregistered, orphaned, stale and under-populated components
#   validate [id]       Deep-validate component edges
#   lint [--strict]     Lint subsystem capability cards
#   normalize [--apply] Rename edge kinds/node types to the declared vocabulary (T-5608)
#   vocab-check         Undeclared kinds/types, hand-edited depended_by (T-5608)
#   overview            Compact subsystem summary for onboarding
#   subsystem <id>      Drill into one subsystem
#   stats               Component count, edge count, coverage
#
# Usage:
#   fw fabric search "learnings"
#   fw fabric impact agents/context/lib/learning.sh
#   fw fabric blast-radius HEAD
#   fw fabric drift
#   fw fabric overview

set -euo pipefail

VERSION="0.1"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRAMEWORK_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
source "$FRAMEWORK_ROOT/lib/paths.sh"
FABRIC_DIR="$PROJECT_ROOT/.fabric"
COMPONENTS_DIR="$FABRIC_DIR/components"
LIB_DIR="$SCRIPT_DIR/lib"

# Colors provided by lib/colors.sh (via paths.sh chain)

# Ensure fabric directory exists
ensure_fabric_dirs() {
    mkdir -p "$COMPONENTS_DIR"
}

show_usage() {
    echo -e "${BOLD}Fabric Agent${NC} v${VERSION} — Component topology system"
    echo ""
    echo "Usage: fw fabric <command> [args]"
    echo ""
    echo "Registration:"
    echo "  register <path>      Create component card for a file"
    echo "  scan                 Batch-create skeletons for unregistered files"
    echo ""
    echo "Navigation (UC-1):"
    echo "  search <keyword>     Search by tags, name, purpose"
    echo "  get <component>      Show full component card"
    echo "  deps <file-path>     Dependencies: what it uses + what uses it"
    echo ""
    echo "Impact (UC-2):"
    echo "  impact <file-path>   Full transitive downstream chain"
    echo ""
    echo "UI (UC-3):"
    echo "  ui <route>           Interactive elements on a route"
    echo ""
    echo "Onboarding (UC-4):"
    echo "  overview             Compact subsystem summary"
    echo "  subsystem <id>       Drill into one subsystem"
    echo ""
    echo "Regression (UC-5):"
    echo "  blast-radius [ref]   Downstream impact of commit (default: HEAD)"
    echo ""
    echo "Completeness (UC-6):"
    echo "  drift                Detect unregistered/orphaned/stale"
    echo "  validate [id]        Deep-validate component edges"
    echo "  lint [--strict]      Lint subsystem capability cards (T-4153)"
    echo "  normalize [--apply]  Map edge kinds/node types onto the declared vocabulary,"
    echo "                       regenerate depended_by (dry run by default; T-5608)"
    echo "                       --convert-plain-edges: plain-string edges -> references, listed (T-5620)"
    echo "  vocab-check          Undeclared edge kind/node type, hand-edited depended_by"
    echo ""
    echo "Enrichment:"
    echo "  enrich [--dry-run] [--subsystem X]  Auto-detect dependency edges"
    echo "         [--no-describe]              Skip the purpose/subsystem fill (default: on)"
    echo "         [--describe-only]            Fill purpose/subsystem, no edge detection"
    echo "         [--list-refusals]            Name every file that describes itself nowhere"
    echo ""
    echo "Meta:"
    echo "  stats                Component count, edge count, coverage"
}

# verb_usage VERB — one verb's usage (T-5510). Returns 1 for an unknown verb.
verb_usage() {
    local u
    case "$1" in
        register)     u="register <file-or-dir> [--yes]   Create component card(s) for a file or directory" ;;
        scan)         u="scan                             Batch-create skeleton cards for every unregistered file matching .fabric/watch-patterns.yaml, then auto-enrich them (WRITES cards)" ;;
        search)       u="search <keyword>                 Search components by tags, name, purpose" ;;
        get)          u="get <component>                  Show full component card" ;;
        deps)         u="deps <file-path>                 Dependencies: what it uses + what uses it" ;;
        impact)       u="impact <file-path>               Full transitive downstream chain" ;;
        blast-radius) u="blast-radius [ref]               Downstream impact of a commit (default: HEAD)" ;;
        ui)           u="ui <route>                       Interactive elements on a route" ;;
        drift)        u="drift [--summary]                Detect unregistered/orphaned/stale components" ;;
        validate)     u="validate [id]                    Deep-validate component edges" ;;
        lint)         u="lint [--strict] [subsystems.yaml] Lint subsystem capability cards" ;;
        normalize)    u="normalize [--apply] [--convert-plain-edges]  Map edge kinds and node types onto the declared vocabulary and regenerate depended_by (dry run unless --apply); --convert-plain-edges turns plain-string edges into references and lists each" ;;
        vocab-check)  u="vocab-check                      Report undeclared edge kinds/node types and a depended_by that differs from the generated one" ;;
        overview)     u="overview                         Compact subsystem summary" ;;
        subsystem)    u="subsystem <id>                   Drill into one subsystem" ;;
        stats)        u="stats                            Component count, edge count, coverage" ;;
        *) return 1 ;;
    esac
    echo "Usage: fw fabric $u"
}

# T-5510: a help flag anywhere after the verb prints that verb's usage and exits 0
# BEFORE the verb runs. The verbs below take their arguments positionally and none
# of them parsed -h/--help, so `fw fabric scan --help` ran the scan (ring20: 354
# cards written) and every verb created .fabric/components/ first. `enrich` is
# argparse-based and answers --help itself without side effects, so it passes through.
if [ $# -ge 2 ] && [ "$1" != "enrich" ]; then
    for _arg in "${@:2}"; do
        case "$_arg" in
            -h|--help)
                if verb_usage "$1"; then exit 0; fi
                break
                ;;
        esac
    done
fi

# Route to subcommand
case "${1:-}" in
    register)
        shift
        source "$LIB_DIR/register.sh"
        do_register "$@"
        ;;
    scan)
        shift
        source "$LIB_DIR/register.sh"
        do_scan "$@"
        ;;
    search)
        shift
        source "$LIB_DIR/query.sh"
        do_search "$@"
        ;;
    get)
        shift
        source "$LIB_DIR/query.sh"
        do_get "$@"
        ;;
    deps)
        shift
        source "$LIB_DIR/query.sh"
        do_deps "$@"
        ;;
    impact)
        shift
        source "$LIB_DIR/traverse.sh"
        do_impact "$@"
        ;;
    blast-radius)
        shift
        source "$LIB_DIR/traverse.sh"
        do_blast_radius "$@"
        ;;
    ui)
        shift
        source "$LIB_DIR/ui.sh"
        do_ui "$@"
        ;;
    drift)
        shift
        source "$LIB_DIR/drift.sh"
        do_drift "$@"
        ;;
    validate)
        shift
        source "$LIB_DIR/drift.sh"
        do_validate "$@"
        ;;
    lint)
        shift
        exec python3 -I "$LIB_DIR/cardlint.py" "$FABRIC_DIR/subsystems.yaml" "$@"
        ;;
    normalize)
        shift
        exec python3 -I "$LIB_DIR/normalize.py" "$COMPONENTS_DIR" "$@"
        ;;
    vocab-check)
        shift
        exec python3 -I "$LIB_DIR/normalize.py" "$COMPONENTS_DIR" --lint "$@"
        ;;
    overview)
        shift
        source "$LIB_DIR/summary.sh"
        do_overview "$@"
        ;;
    subsystem)
        shift
        source "$LIB_DIR/summary.sh"
        do_subsystem "$@"
        ;;
    stats)
        shift
        source "$LIB_DIR/summary.sh"
        do_stats "$@"
        ;;
    enrich)
        shift
        exec python3 "$LIB_DIR/enrich.py" "$@"
        ;;
    -h|--help|help)
        show_usage
        ;;
    "")
        show_usage
        ;;
    *)
        echo -e "${RED}Unknown command: $1${NC}"
        echo "Run 'fw fabric help' for usage"
        exit 1
        ;;
esac
