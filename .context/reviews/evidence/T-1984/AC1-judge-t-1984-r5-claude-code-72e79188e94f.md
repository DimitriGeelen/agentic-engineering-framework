===VERDICT===
format: verdict/1
task: T-1984
reviewer: reviewer-judge-t-1984-r5-claude-code-72e79188e94f:claude-code
round: 1
vote: amber
failed: [1]

## AC1 Block message rhythm reads cleanly
Vote: amber
Evidence: "  - decision 'probe-decision': ships_in file path 'lib/does_not_exist_probe.py' does not exist at /tmp/rv1984/lib/does_not_exist_probe.py"
Location: command: bin/fw task update T-99991 --status work-completed
Evidence: "  Direct fw task update:  --skip-inception-scope-trace \"rationale\""
Location: agents/task-create/update-task.sh:1009
Evidence: "  Via git commit/wrapper: FW_SKIP_INCEPTION_SCOPE_TRACE=1 <command>"
Location: agents/task-create/update-task.sh:1010
Evidence: "  When to pick which: use --skip flag when calling fw task update directly;"
Location: command: bin/fw task update T-99991 --status work-completed
Evidence: "    echo \"\" >&2"
Location: agents/task-create/update-task.sh:993
Rule: criterion Expected: "message is one paragraph; names the failing decision id; says exactly which referent shape was tried; lists both --skip-inception-scope-trace flag AND FW_SKIP_INCEPTION_SCOPE_TRACE=1 env-var with one-line when-to-pick-which guidance"; If not: "keep it under 8 lines"
Conclusion: The live block names the decision id, the referent shape (file path), both overrides and when-to-pick guidance, but it prints about 19 lines in five blank-line-separated paragraphs, so the "one paragraph" and "under 8 lines" form is not met.
Guidance: Content clauses (1)-(4) are met. Collapse the shell block at agents/task-create/update-task.sh:992-1012 to one paragraph under 8 lines (header naming task and failing decision(s) with referent shape, one line per failure, one line with both overrides, one when-to-pick line); drop the blank echo lines and the generic resolve list, or route the shell through lib/inception_decisions.py:format_block_message, which is currently unused by the gate. Also reword "both required per L-399" to say both are accepted; as written it reads as if both overrides must be supplied.

## Counter-search
Searched: the shell gate check_inception_scope_trace at the reviewed revision for any call to format_block_message, and the Python format_block_message itself, for a path that prints a one-paragraph message
Found: the gate never calls format_block_message; it echoes its own multi-paragraph block; format_block_message is closer (about 8 lines) but is not what the user sees

## Change-my-mind
A run of the same probe at the reviewed revision whose block message is a single paragraph of fewer than 8 lines that still names the decision id, the referent shape, both overrides and the when-to-pick line.
===END===

Notes: reproduced in a git-archive copy of a586291d3 at /tmp/rv1984 (no change to the real repo). Probe task T-99991, workflow_type inception, one inception_decisions entry with ships_in lib/does_not_exist_probe.py; earlier gates passed; exit 1 with the INCEPTION-SCOPE-TRACE block. Full block output ran from "ERROR: INCEPTION-SCOPE-TRACE gate" to "use env-var when the call goes through git commit or other wrappers." with 4 blank separator lines (5 paragraphs, 19 lines).
