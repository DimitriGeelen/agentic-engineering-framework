#!/bin/bash
# Context Agent - add-pattern command
# Add a pattern to project memory

do_add_pattern() {
    ensure_context_dirs

    local pattern_type=""
    local pattern_name=""
    local task=""
    local mitigation=""
    local description=""

    # First arg is pattern type
    if [ $# -gt 0 ]; then
        pattern_type="$1"
        shift
    fi

    # Second arg is pattern name
    if [ $# -gt 0 ]; then
        pattern_name="$1"
        shift
    fi

    # Parse remaining arguments
    while [ $# -gt 0 ]; do
        case "$1" in
            --task)
                task="$2"
                shift 2
                ;;
            --mitigation)
                mitigation="$2"
                shift 2
                ;;
            --description)
                description="$2"
                shift 2
                ;;
            --switch-focus)
                shift  # T-1890: focus-drift hook sentinel; consumed silently
                ;;
            -*)
                echo -e "${RED}Unknown option: $1${NC}"
                exit 1
                ;;
            *)
                shift
                ;;
        esac
    done

    # Validate pattern type
    case "$pattern_type" in
        failure|success|workflow) ;;
        *)
            echo -e "${RED}Error: Pattern type must be 'failure', 'success', or 'workflow'${NC}"
            echo "Usage: $0 add-pattern <type> 'Pattern name' --task T-XXX [--mitigation 'text']"
            exit 1
            ;;
    esac

    if [ -z "$pattern_name" ]; then
        echo -e "${RED}Error: Pattern name required${NC}"
        exit 1
    fi

    local patterns_file="$CONTEXT_DIR/project/patterns.yaml"
    local date=$(date -u +"%Y-%m-%d")

    # Determine ID prefix
    local prefix=""
    local section=""
    case "$pattern_type" in
        failure) prefix="FP"; section="failure_patterns" ;;
        success) prefix="SP"; section="success_patterns" ;;
        workflow) prefix="WP"; section="workflow_patterns" ;;
    esac

    # Get next ID for this type
    local next_id=1
    if [ -f "$patterns_file" ]; then
        local max_id=$(grep -E "^[[:space:]]*-[[:space:]]+id:[[:space:]]*${prefix}-" "$patterns_file" | sed "s/.*${prefix}-0*//" | sort -n | tail -1)
        [ -n "$max_id" ] && next_id=$((max_id + 1))
    fi
    local id=$(printf "%s-%03d" "$prefix" $next_id)

    # Ensure patterns file exists with correct section format
    if [ ! -f "$patterns_file" ]; then
        cat > "$patterns_file" << 'EOF'
# Project Patterns - Learned from experience
# Categories: failure, success, workflow
# Added via: fw context add-pattern <type> "name" --task T-XXX

failure_patterns: []

success_patterns: []

workflow_patterns: []
EOF
    elif grep -q '^patterns: \[\]' "$patterns_file" && ! grep -q 'failure_patterns:' "$patterns_file"; then
        # Migrate old single-key format to three-section format
        _sed_i 's/^patterns: \[\]/\nfailure_patterns: []\n\nsuccess_patterns: []\n\nworkflow_patterns: []/' "$patterns_file"
    fi

    # Build YAML entry
    local entry="  - id: $id
    pattern: \"$pattern_name\"
    description: \"${description:-$pattern_name}\"
    scope: project
    learned_from: ${task:-unknown}
    date_learned: $date"

    if [ "$pattern_type" = "failure" ] && [ -n "$mitigation" ]; then
        entry="$entry
    mitigation: \"$mitigation\""
    elif [ "$pattern_type" = "success" ] || [ "$pattern_type" = "workflow" ]; then
        entry="$entry
    context: \"Added via context agent\""
    fi

    # Append to the correct section
    local temp_file=$(mktemp)
    awk -v section="${section}" -v entry="$entry" '
        BEGIN { in_section=0; inserted=0 }
        $0 ~ section ":" && !inserted {
            in_section=1
            # Handle inline empty array: "section: []" -> "section:" + entry
            if ($0 ~ /\[\]/) {
                sub(/\[\]/, "")
                sub(/[[:space:]]+$/, "")  # trim trailing whitespace
                print
                print entry
                in_section=0
                inserted=1
                next
            }
            print
            next
        }
        in_section && /^[a-z_]+_patterns:/ {
            # Reached next section — insert entry before it
            print entry
            print ""
            in_section=0
            inserted=1
        }
        { print }
        END {
            if (in_section && !inserted) {
                print entry
            }
        }
    ' "$patterns_file" > "$temp_file"

    mv "$temp_file" "$patterns_file"

    # T-1719 A1: patterns.yaml is an aggregate, but a small one (~8 chunks), so a
    # full re-embed per add is affordable and buys sub-hour retrievability. This
    # is the ONLY aggregate wired — learnings.yaml (~386 chunks) and
    # decisions.yaml (~112, written in a per-decision loop at task close) are
    # left to the hourly cron on purpose. See lib/post-write-index.sh.
    if [ -f "$FRAMEWORK_ROOT/lib/post-write-index.sh" ]; then
        # shellcheck source=/dev/null
        . "$FRAMEWORK_ROOT/lib/post-write-index.sh"
        fw_post_write_index "$patterns_file"
    fi

    echo -e "${GREEN}Pattern added: $id ($pattern_type)${NC}"
    echo "  $pattern_name"
    [ -n "$task" ] && echo "  From: $task"
    [ -n "$mitigation" ] && echo "  Mitigation: $mitigation"
    return 0
}
