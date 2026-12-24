# Task Creation Agent

> Creates new tasks following the framework's task system specification.

## Purpose

Guide the creation of properly structured tasks with:
- Unique ID generation
- Required field population
- Correct file placement
- Initial commit with task reference

## When to Use

- Starting new work that requires tracking
- Before making changes (Tier 1 enforcement)
- When `metrics.sh` shows work happening without task context

## Inputs Required

| Field | Required | Description |
|-------|----------|-------------|
| name | yes | Short, descriptive task name |
| description | yes | What this task accomplishes |
| workflow_type | yes | specification, design, build, test, refactor, decommission |
| owner | yes | human or agent name |
| priority | no | high, medium (default), low |
| tags | no | Categorization tags |

## Workflow

1. **Generate ID** — Find highest existing T-XXX, increment
2. **Gather inputs** — Prompt for required fields
3. **Create file** — Populate template, write to `.tasks/active/`
4. **Validate** — Check YAML parses, required fields present
5. **Report** — Show created task summary

## Validation Rules

- ID must be unique
- Name must be non-empty
- Description must be non-empty
- workflow_type must be one of: specification, design, build, test, refactor, decommission
- Status starts as `captured` or `started-work` (if work begins immediately)
- File must be valid YAML + Markdown

## Handoff classes (T-2125, T-2141)

A task created here will eventually route to ONE of two Watchtower handoff classes at completion. Know which one *while* authoring the ACs so the right shape of Human criteria lands:

| Class | Trigger | Route | Decision verb |
|-------|---------|-------|---------------|
| **Inception go/no-go** | `workflow_type: inception` | `/inception/<id>` | `fw inception decide T-XXX go\|no-go\|defer --rationale "..."` (agent-blocked under `$CLAUDECODE=1`, T-1259) |
| **Partial-complete review** | `workflow_type: build` with `### Human` ACs | `/review/<id>` | Human ticks `[x]` on Human ACs + `fw task update --status work-completed` |

The two are NOT interchangeable — they route to different pages, produce different audit records, and answer different operator questions. The CLI verb `fw task review T-XXX` is the same for both (and emits the class-correct URL automatically — T-2125), but the decision-flow downstream of that URL diverges. Inceptions get a GO/NO-GO/DEFER recommendation block; partial-completes get the Human ACs evidenced and ticked. See CLAUDE.md §Presenting Work for Human Review.

## Integration

- **AI Agents:** Can invoke via natural language (e.g., "create a new task for X")
- **Script:** `create-task.sh` handles mechanical operations
- **Output:** Returns task ID and file path

## Example Usage

```bash
# Interactive mode
./agents/task-create/create-task.sh

# With arguments
./agents/task-create/create-task.sh --name "Fix login bug" --type build --owner human
```

### Declaring the write set (T-5889)

`write_set:` lists the files a task intends to write. It gives the task a BVP blast radius
before close, and an input for `fw write-set check`.

| Form | Effect |
|------|--------|
| `fw task create … --write-set "lib/a.py,tests/unit/a_*"` | `write_set:` list |
| `… --write-set none` | `write_set: []`: declared, writes nothing |
| option left out | undeclared: no blast radius from this field |
| `fw task update T-XXX --write-set …` | set or replace the list |
| `fw task update T-XXX --clear-write-set` | remove the field (undeclared) |
| `"write_set": ["lib/a.py"]` in a `create-batch` row or an arc template task | list; `[]` = writes nothing |

Globs are relative to the project root. Absolute paths, `..`, empty entries, and commas or
braces inside an entry are refused before anything is written (`lib/write_set.py`).

## Error Handling

| Error | Response |
|-------|----------|
| Duplicate ID | Regenerate ID |
| Missing required field | Prompt for input |
| Invalid workflow_type | Show valid options |
| File write failure | Report error, suggest fix |
