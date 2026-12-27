#!/usr/bin/env bash
# ============================================================================
# Component Reference Doc Generator
# T-364: Generates markdown reference docs from Component Fabric data
#
# Usage:
#   fw docs [component-card.yaml]
#   fw docs --all
#
# Output: docs/generated/components/{card-name}.md, or $DOCGEN_OUTPUT_DIR.
# In a consumer DOCGEN_OUTPUT_DIR is required (T-5985).
# ============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRAMEWORK_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
source "$FRAMEWORK_ROOT/lib/paths.sh"

COMPONENTS_DIR="$FRAMEWORK_ROOT/.fabric/components"
# T-4522: DOCGEN_OUTPUT_DIR lets tests write somewhere other than the tracked tree.
OUTPUT_DIR="${DOCGEN_OUTPUT_DIR:-$FRAMEWORK_ROOT/docs/generated/components}"
GENERATOR="$SCRIPT_DIR/generate_component.py"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

# T-5985: in a consumer FRAMEWORK_ROOT is the vendored .agentic-framework/, whose
# docs/generated is tracked. Both spellings are checked, so a symlink cannot hide it.
if [ -n "${1:-}" ]; then
    _out_paths=$(python3 -c 'import os,sys; print(os.path.abspath(sys.argv[1])); print(os.path.realpath(sys.argv[1]))' "$OUTPUT_DIR")
    while IFS= read -r _out; do
        case "$_out/" in
            */.agentic-framework/*)
                echo "ERROR: fw docs will not write to $OUTPUT_DIR: it is inside a vendored .agentic-framework/, whose files only fw upgrade changes." >&2
                echo "These are the framework's own component docs, not this project's. To generate them anyway, set DOCGEN_OUTPUT_DIR to a directory outside it." >&2
                exit 1 ;;
        esac
    done <<< "$_out_paths"
    mkdir -p "$OUTPUT_DIR"
fi

if [ "${1:-}" = "--all" ]; then
    echo -e "${CYAN}Generating reference docs for all components...${NC}"
    # Batch mode (T-2049): one process builds the card index once, then loops —
    # avoids rebuilding the 768-card index per card (O(n²)).
    python3 "$GENERATOR" --all "$FRAMEWORK_ROOT" "$OUTPUT_DIR"
    echo -e "${GREEN}Done — docs in $OUTPUT_DIR${NC}"
elif [ -n "${1:-}" ]; then
    card="$1"
    [ -f "$card" ] || card="$COMPONENTS_DIR/$1"
    [ -f "$card" ] || card="$COMPONENTS_DIR/$1.yaml"
    if [ ! -f "$card" ]; then
        echo -e "${YELLOW}Card not found: $1${NC}" >&2
        exit 1
    fi
    python3 "$GENERATOR" "$card" "$FRAMEWORK_ROOT" "$OUTPUT_DIR"
else
    echo "Usage: fw docs [card.yaml | --all]"
    echo "  Generate reference docs from Component Fabric cards"
    echo ""
    echo "  --all              Generate for all components"
    echo "  card.yaml          Generate for a specific card"
fi
