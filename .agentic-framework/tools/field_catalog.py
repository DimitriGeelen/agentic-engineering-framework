#!/usr/bin/env python3
"""field_catalog — AEF's own field catalog for the workflow designer (T-5913, inception T-5912).

The business objects our workflow maps read and change (Task, inception decision, session,
handover, dispatch, verdict, Tier 0 approval, arc, …) in 832's catalog format v1 (T-1312):
served by GET /api/field-catalog, read by the pinned validator's --field-catalog.

  field_catalog.py generate   write policy/aef-field-catalog.json from the code
  field_catalog.py check      exit 1 when the committed file is not what the code gives

What is written by hand here is only what code cannot say: labels, meanings, types. The rest is
read from the file that owns it, every time:

  - which fields an object has  the ``owners`` of its entity (template front matter, heredoc,
                                dict literal). A field the owner has and this file does not
                                name, or the other way round, is an error (``omit`` lists the
                                ones left out on purpose, with the reason).
  - allowed values (``in``)     the ``values`` readers. A reader that finds nothing is an error:
                                an empty list would read as "anything goes".

Python sources are parsed, never imported. To add an attribute: name it below, point it at the
code that writes it (``via``) when no owner lists it, run ``generate``, commit both files.
"""

import ast
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = "policy/aef-field-catalog.json"

XSD = {"string": "xsd:string", "date": "xsd:date", "dateTime": "xsd:dateTime",
       "integer": "xsd:integer", "number": "xsd:decimal", "boolean": "xsd:boolean",
       "list": None, "object": None}   # no xsd type holds a list or an object


class CatalogError(Exception):
    """The code and this file disagree; the message names both sides."""


def _text(root, path):
    try:
        return (root / path).read_text(encoding="utf-8")
    except OSError as e:
        raise CatalogError(f"{path}: cannot be read ({e.strerror})") from e


# ── which fields an owner has ─────────────────────────────────────────────────────────────


def front_matter(path):
    """Keys of a template's front matter, the commented-out optional ones included."""
    def read(root):
        block = _text(root, path).split("---\n")[1]
        return re.findall(r"^(?:# )?([a-z][a-z_]*):", block, re.M)
    return path, read


def heredoc(path, start, end):
    """Top-level keys of a YAML or JSON heredoc: the lines between `start` and the line `end`."""
    def read(root):
        text = _text(root, path)
        if text.count(start) != 1:
            raise CatalogError(f"{path}: {start!r} found {text.count(start)} times, expected once")
        body = text.split(start, 1)[1].split(f"\n{end}\n", 1)[0]
        return re.findall(r'^(?:  ")?([a-z][a-z_]*)"?:', body, re.M)
    return path, read


def dict_literal(path, *anchor):
    """String keys of the one dict literal that has all `anchor` keys."""
    def read(root):
        found = {tuple(k.value for k in n.keys if isinstance(k, ast.Constant))
                 for n in ast.walk(ast.parse(_text(root, path))) if isinstance(n, ast.Dict)}
        found = [keys for keys in found if set(anchor) <= set(keys)]
        if len(found) != 1:
            raise CatalogError(f"{path}: {len(found)} dict literals have {anchor}, expected one")
        return list(found[0])
    return path, read


def shell_dict(path, start):
    """Keys of a one-entry-per-line dict in Python that a shell script carries."""
    def read(root):
        text = _text(root, path)
        if text.count(start) != 1:
            raise CatalogError(f"{path}: {start!r} found {text.count(start)} times, expected once")
        return re.findall(r"^    '(\w+)':", text.split(start, 1)[1].split("\n}\n", 1)[0], re.M)
    return path, read


# ── allowed values ────────────────────────────────────────────────────────────────────────


def yaml_list(path, *keys):
    def read(root):
        v = yaml.safe_load(_text(root, path))
        for k in keys:
            v = v[k]
        return list(v)
    return f"{path} {'.'.join(keys)}", read


def py_const(path, name):
    """A module constant: a literal, or a tuple/dict of literals and other constants."""
    def read(root):
        env = {}

        def val(n):
            if isinstance(n, ast.Constant):
                return n.value
            if isinstance(n, ast.Name):
                return env[n.id]
            if isinstance(n, (ast.Tuple, ast.List, ast.Set)):
                return [val(e) for e in n.elts]
            if isinstance(n, ast.Dict):            # the keys are the vocabulary
                return [val(k) for k in n.keys]
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "frozenset":
                return sorted(val(n.args[0]))      # a set has no order of its own
            raise KeyError(ast.dump(n)[:60])

        for node in ast.parse(_text(root, path)).body:
            if not isinstance(node, ast.Assign):
                continue
            target = node.targets[0]
            try:
                v = val(node.value)
            except KeyError as e:
                if isinstance(target, ast.Name) and target.id == name:
                    raise CatalogError(f"{path}: {name} is not made of literals ({e})") from e
                continue
            if isinstance(target, ast.Tuple):
                env.update(zip([t.id for t in target.elts], v))
            elif isinstance(target, ast.Name):
                env[target.id] = v
        if name not in env:
            raise CatalogError(f"{path}: no module constant {name}")
        return env[name]
    return f"{path} {name}", read


def py_writes(path, key):
    """Every string a module writes to `key`: {"key": "x"}, r["key"] = "x", r["key"], y = "x", z."""
    def read(root):
        out = []

        def add(n):
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                out.append((n.lineno, n.value))

        def is_key(t):
            return isinstance(t, ast.Subscript) and isinstance(t.slice, ast.Constant) and t.slice.value == key

        for n in ast.walk(ast.parse(_text(root, path))):
            if isinstance(n, ast.Dict):
                for k, v in zip(n.keys, n.values):
                    if isinstance(k, ast.Constant) and k.value == key:
                        add(v)
            elif isinstance(n, ast.Assign):
                for t in n.targets:
                    if is_key(t):
                        add(n.value)
                    elif isinstance(t, ast.Tuple) and isinstance(n.value, ast.Tuple):
                        for a, b in zip(t.elts, n.value.elts):
                            if is_key(a):
                                add(b)
        return [v for _, v in sorted(out)]
    return f"{path} writes to {key!r}", read


def py_returns(path, func):
    """The string constants a function returns."""
    def read(root):
        for n in ast.walk(ast.parse(_text(root, path))):
            if isinstance(n, ast.FunctionDef) and n.name == func:
                found = [r for r in ast.walk(n) if isinstance(r, ast.Return) and isinstance(r.value, ast.Constant)]
                return [r.value.value for r in sorted(found, key=lambda r: r.lineno)]
        raise CatalogError(f"{path}: no function {func}")
    return f"{path} {func}()", read


def grep(path, pattern, what, upper=False):
    """Group 1 of every match, split into words: for shell, which has no parser here."""
    def read(root):
        out = [w for m in re.findall(pattern, _text(root, path), re.M)
               for w in re.findall(r"[A-Za-z][A-Za-z0-9-]*", m)]
        return [w.upper() for w in out] if upper else out
    return f"{path} {what}", read


def int_range(path, pattern, what):
    """A small closed range written "0-3": every number in it. The catalog format has no range key;
    832's answer for a range this small is the list of its values (T-5912)."""
    def read(root):
        found = re.findall(pattern, _text(root, path), re.M)
        if len(found) != 1:
            raise CatalogError(f"{path}: {what} found {len(found)} times, expected once")
        low, high = map(int, found[0])
        return [str(n) for n in range(low, high + 1)]
    return f"{path} {what}", read


def regex_const(path, name):
    """The pattern text of a module-level ``NAME = re.compile(r"…")``."""
    def read(root):
        for n in ast.parse(_text(root, path)).body:
            if (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == name
                    and isinstance(n.value, ast.Call) and isinstance(n.value.args[0], ast.Constant)):
                return n.value.args[0].value
        raise CatalogError(f"{path}: no regex constant {name}")
    return f"{path} {name}", read


# ── the objects ───────────────────────────────────────────────────────────────────────────

ENUMS = "status-transitions.yaml"
TASK_MD = ".tasks/templates/default.md"
INC_MD = ".tasks/templates/inception.md"
INC_SH = "lib/inception.sh"
INC_LC = "lib/inception_lifecycle.py"
INC_READY = "lib/inception-readiness.sh"
INC_DEC = "lib/inception_decisions.py"
ASSUME = "lib/assumption.sh"
LEDGER = "lib/verdict_ledger.py"
T0_PY = "lib/tier0_action.py"
T0_SH = "agents/context/check-tier0.sh"
APPROVALS = "web/blueprints/approvals.py"
TERMLINK = "agents/termlink/termlink.sh"
GATE = "agents/context/budget-gate.sh"
CHECKPOINT = "agents/context/checkpoint.sh"
HANDOVER = "agents/handover/handover.sh"
PUSH_STATE = "lib/push-state.sh"
BUS = "lib/bus.sh"
RESOLVER = "lib/resolver.py"
SPAWN = "lib/spawn.py"
FW = "bin/fw"
LEARN = "agents/context/lib/learning.sh"
DECIDE = "agents/context/lib/decision.sh"
OBSERVE = "agents/observe/observe.sh"
PATTERN = "agents/context/lib/pattern.sh"
EPISODIC = "agents/context/lib/episodic.sh"
SCAN = "lib/reviewer/static_scan.py"
INC_WEB = "web/blueprints/inception.py"

TASK_ID = regex_const("lib/inception_decisions.py", "_TASK_ID_RE")


def f(dtype, text, values=None, key=None, pattern=None, via=None):
    """One attribute. values: readers whose union is `in`; via: the file that writes it when no
    owner of the entity lists it."""
    return {"dtype": dtype, "text": text, "values": values or [], "key": key,
            "pattern": pattern, "via": via}


def task_ref(text="The task's id, e.g. T-5913", key=None, via=None):
    return f("string", text, key=key, pattern=TASK_ID, via=via)


ENTITIES = {
    "Task": {
        "owners": [front_matter(TASK_MD)],
        "omit": {"write_set": "an optional declaration for the parallel-dispatch check; no workflow step reads it",
                 "demo_target": "a marker for demo workers, not a workflow field"},
        "fields": {
            "id": task_ref(key="primary"),
            "name": f("string", "The task's title"),
            "description": f("string", "One or two sentences on what the task is"),
            "status": f("string", "Where the task is in its lifecycle (the legacy values refined and blocked are "
                                  "read but can no longer be set)", [yaml_list(ENUMS, "statuses", "active")]),
            "workflow_type": f("string", "What kind of work it is", [yaml_list(ENUMS, "workflow_types")]),
            "owner": f("string", "Who holds the task", [yaml_list(ENUMS, "owners")]),
            "horizon": f("string", "When it should be considered for work", [yaml_list(ENUMS, "horizons")]),
            "tags": f("list", "Free labels"),
            "components": f("list", "Fabric components the task changed, filled in at completion"),
            "related_tasks": f("list", "Ids of related tasks"),
            "arc_id": f("string", "The arc the task belongs to (slug or arc-NNN); empty = none", key="foreign"),
            "created": f("dateTime", "When it was filed"),
            "last_update": f("dateTime", "When a framework verb last changed it"),
            "date_finished": f("dateTime", "When it was completed; empty until then"),
            "revisit_at": f("date", "When a deferred task is due to be looked at again"),
            "revisit_evidence_needed": f("string", "What evidence would make the revisit worth acting on"),
            "bvp_scores": f("object", "Confirmed value score per driver, 0-5"),
            "bvp_scores_proposed": f("list", "Value scores proposed by the estimator, not yet confirmed"),
            "cost_estimate": f("object", "Estimated cost: blast radius, tier and effort"),
            "cost_estimate_proposed": f("list", "Cost estimates proposed by the estimator, not yet confirmed",
                                        via=("lib/bvp.sh", r"cost_estimate_proposed")),
            "origin": f("object", "Who asked for it: the operator, an agent, a peer, …",
                        via=("agents/task-create/create-task.sh", r'line = "origin: ')),
            "unlocks_inception_decision": f("list", "The inception decisions this build task ships, T-XXX:decision-id",
                                            via=(INC_DEC, r'fm\.get\("unlocks_inception_decision"\)')),
            "github_issue": f("integer", "The GitHub issue it came from", via=("lib/issues.py", r"\^github_issue:")),
            "context": f("string", "Body section Context: background, problem, goal, expected outcome",
                         via=(TASK_MD, r"^## Context$")),
            "agent_criteria": f("list", "Acceptance criteria the agent checks; all must be ticked to complete",
                                via=(TASK_MD, r"^### Agent$")),
            "human_criteria": f("list", "Acceptance criteria left for the operator or an independent reviewer",
                                via=(TASK_MD, r"^### Human$")),
            "verification": f("list", "Commands that must pass before the task can complete",
                              via=(TASK_MD, r"^## Verification$")),
            "rca": f("string", "Root cause analysis, required for bug tasks", via=(TASK_MD, r"^## RCA$")),
            "decisions": f("string", "Choices made between alternatives", via=(TASK_MD, r"^## Decisions$")),
            "updates": f("string", "Dated log of what happened to the task", via=(TASK_MD, r"^## Updates$")),
        },
    },
    "Inception": {
        "owners": [front_matter(INC_MD)],
        "omit": {k: "the same field on every task (entity Task)" for k in (
            "name", "description", "status", "workflow_type", "owner", "horizon", "tags", "components",
            "related_tasks", "created", "last_update", "date_finished", "revisit_evidence_needed")},
        "fields": {
            "id": task_ref("The inception's task id", key="primary"),
            "waiting_on": f("string", "Who holds the next step while it is being explored",
                            [py_const(INC_LC, "WAITING_ON")], via=(INC_LC, r'"waiting_on"')),
            "revisit_at": f("date", "When it goes back to whoever it waits for (default filing date + 7)"),
            "step_entered_at": f("dateTime", "When it entered its current step", via=(INC_LC, r'"step_entered_at"')),
            "recommendation": f("string", "The agent's advice; EXPLORING = not ready for a decision",
                                [grep(INC_SH, r"^ +([A-Z|-]*EXPLORING[A-Z|-]*)\) ;;", "--recommendation")],
                                via=(INC_SH, r"\*\*Recommendation:\*\* \{rec\}")),
            "recommendation_rationale": f("string", "Why the agent recommends it",
                                          via=(INC_SH, r"\*\*Rationale:\*\*")),
            "evidence": f("string", "What backs the recommendation", via=(INC_SH, r"\*\*Evidence:\*\*")),
            "go_no_go_criteria": f("string", "Body section Go/No-Go Criteria, written before the recommendation",
                                   via=(INC_MD, r"^## Go/No-Go Criteria$")),
            "inception_decisions": f("list", "What a GO promises, each with where it ships; checked when it closes",
                                     via=(INC_DEC, r'fm\.get\("inception_decisions"\)')),
            "target_blast_radius": f("integer", "Expected number of components a GO would touch, 0-9"),
            "voi_score": f("number", "Value of answering the question, 0-1"),
            "problem_statement": f("string", "Body section Problem Statement", via=(INC_MD, r"^## Problem Statement$")),
        },
    },
    "InceptionQuestion": {
        "owners": [],
        "fields": {
            # the owner is the file the question stands in, not a line of the question itself
            "inception": task_ref("The inception whose file holds the question; with id it names one question",
                                  key="foreign", via=(INC_READY, r'oq=\$\(_inception_open_questions_text "\$task_file"\)')),
            "id": f("string", "The question's number within its inception, e.g. IW-1", key="primary",
                    via=(INC_READY, r"IW-\[0-9\]\+")),
            "question": f("string", "The question itself", via=(INC_MD, r"IW-1: <question text>")),
            "confidence": f("integer", "Confidence in the current answer, 0 (guess) to 3 (verified)",
                            [int_range(INC_MD, r"confidence: (\d+)-(\d+)", "confidence")],
                            via=(INC_MD, r"confidence: \d+-\d+")),
            "disposition": f("string", "How the question was settled; empty while it is open",
                             [grep(INC_READY, r'grep -qE "disposition:\[\[:space:\]\]\*\(([a-z|]+)\)"', "disposition")],
                             via=(INC_READY, r"disposition:")),
            "rationale": f("string", "The evidence for that disposition", via=(INC_READY, r"rationale:")),
        },
    },
    "InceptionDecision": {
        "owners": [],
        "fields": {
            "task_id": task_ref("The inception that was decided", key="primary", via=(INC_SH, r"local task_id=")),
            "decision": f("string", "The operator's decision",
                          [grep(INC_SH, r"^ +(go\|no-go\|defer)\) ;;", "decide <T-XXX> (written in capitals)", upper=True)],
                          via=(INC_SH, r"\*\*Decision\*\*: \{decision\}")),
            "rationale": f("string", "Why", via=(INC_SH, r"\*\*Rationale\*\*: \{rationale\}")),
            "date": f("dateTime", "When it was recorded", via=(INC_SH, r"\*\*Date\*\*: \{timestamp\}")),
            "diverges_from": f("string", "The agent's recommendation, when the operator decided otherwise",
                               via=(INC_SH, r"\*\*Diverges from Recommendation\*\*: \{diverges\}")),
            "corrected": f("string", "The verdict it replaced and who corrected it, if it was corrected",
                           via=(INC_SH, r"\*\*Corrected\*\*: from")),
        },
    },
    "Assumption": {
        "owners": [],
        "fields": {
            "id": f("string", "The assumption's id, A-NNN", key="primary", via=(ASSUME, r"^    'id': next_id,")),
            "statement": f("string", "What is assumed", via=(ASSUME, r"^    'statement': statement,")),
            "status": f("string", "Whether it was tested, and how that ended",
                        [grep(ASSUME, r"^    'status': '(\w+)',$", "add"),
                         grep(ASSUME, r'do_assumption_update "(\w+)"', "validate and invalidate")],
                        via=(ASSUME, r"^    'status':")),
            "validation_method": f("string", "How it will be tested", via=(ASSUME, r"^    'validation_method':")),
            "evidence": f("list", "What proved or disproved it, with dates", via=(ASSUME, r"^    'evidence':")),
            "linked_task": task_ref("The inception it belongs to", key="foreign", via=(ASSUME, r"^    'linked_task': task,")),
            "created": f("date", "When it was registered", via=(ASSUME, r"^    'created': timestamp,")),
            "resolved_date": f("date", "When it was validated or invalidated", via=(ASSUME, r"^    'resolved_date':")),
        },
    },
    "Session": {
        "owners": [heredoc("agents/context/lib/init.sh", 'cat > "$CONTEXT_DIR/working/session.yaml" << EOF', "EOF")],
        "fields": {
            "session_id": f("string", "The session's id, S-YYYY-MMDD-HHMM", key="primary"),
            "start_time": f("dateTime", "When the session was initialised"),
            "predecessor": f("string", "The session before it", key="foreign"),
            "status": f("string", "Session state",
                        [grep("agents/context/lib/init.sh", r"^status: (\w+)$", "session.yaml status")]),
            "uncommitted_changes": f("integer", "Uncommitted files at the start"),
            "active_tasks": f("list", "Open task ids at the start"),
            "tasks_touched": f("list", "Task ids worked on in the session"),
            "tasks_completed": f("list", "Task ids completed in the session"),
            "notes": f("list", "Session notes"),
        },
    },
    "Focus": {
        "owners": [heredoc("agents/context/lib/init.sh", 'cat > "$focus_file" << EOF', "EOF")],
        "fields": {
            "current_task": task_ref("The task the session is working on; the task gate reads it"),
            "priorities": f("list", "Priority queue"),
            "blockers": f("list", "What blocks the work"),
            "pending_decisions": f("list", "Decisions still to be taken"),
            "reminders": f("list", "Reminders for the session"),
            "focus_session": f("string", "The session that set the focus", key="foreign",
                               via=("agents/context/lib/focus.sh", r"focus_session")),
        },
    },
    "Handover": {
        "owners": [heredoc("agents/handover/handover.sh", 'cat > "$HANDOVER_FILE" << EOF', "---\n\n# Session Handover: $SESSION_ID"),
                   heredoc("agents/handover/handover.sh", 'cat > "$HANDOVER_FILE" << CHECKPOINT_EOF',
                           "---\n\n# Checkpoint: $SESSION_ID")],
        "omit": {k: "a usage or productivity figure; no workflow step reads it" for k in (
            "token_usage", "token_input", "token_cache_read", "token_cache_create", "token_output",
            "commits_per_turn", "first_commit_turn", "failed_tool_calls", "failed_tool_call_rate", "edit_bursts",
            "productive_turns_ratio", "session_turns", "session_commits", "session_commits_per_turn",
            "session_failed_tool_calls", "session_failed_tool_call_rate", "session_edit_bursts",
            "session_productive_turns_ratio")},
        "fields": {
            "session_id": f("string", "The session the handover closes", key="primary"),
            "timestamp": f("dateTime", "When it was generated"),
            "type": f("string", "checkpoint for a mid-session handover; absent on a full one",
                      [grep("agents/handover/handover.sh", r"^type: (\w+)$", "type")]),
            "enrichment_status": f("string", "Whether the narrative parts still have to be written"),
            "predecessor": f("string", "The session before it", key="foreign"),
            "tasks_active": f("list", "Task ids in progress"),
            "tasks_ready": f("list", "Task ids ready to start"),
            "tasks_parked": f("list", "Task ids parked for later"),
            "tasks_awaiting_review": f("list", "Task ids waiting on the operator"),
            "tasks_unknown_status": f("list", "Task ids whose status could not be read"),
            "tasks_touched": f("list", "Task ids worked on in the session"),
            "tasks_completed": f("list", "Task ids completed in the session"),
            "uncommitted_changes": f("integer", "Uncommitted files when it was generated"),
            "owner": f("string", "The agent that wrote it"),
            "session_narrative": f("string", "Free text on the session"),
            "where_we_are": f("string", "Body section Where We Are", via=(HANDOVER, r"## Where We Are$")),
            "suggested_first_action": f("string", "Body section Suggested First Action: where the next session starts",
                                        via=(HANDOVER, r"^## Suggested First Action$")),
        },
    },
    "Budget": {
        "owners": [],
        "fields": {
            "session_id": f("string", "The session measured", key="primary", via=(GATE, r'"session_id": "%s"')),
            "level": f("string", "Context budget band (Green, Amber, Red, Stop); unknown = not measured",
                       [py_returns("lib/budget_ladder.py", "level"),
                        grep(GATE, r"printf '\{\"level\": \"([a-z]+)\"", "level when nothing was measured")],
                       via=(GATE, r'"level": "%s"')),
            "tokens": f("integer", "Tokens in use", via=(GATE, r'"tokens": %d')),
            "window": f("integer", "The context window the band was computed for", via=(GATE, r'"window": %d')),
            "timestamp": f("integer", "When it was measured, in seconds since 1970", via=(GATE, r'"timestamp": %d')),
        },
    },
    "RestartSignal": {
        "owners": [],
        "fields": {
            "session_id": f("string", "The session that asked to be restarted", key="primary",
                            via=(CHECKPOINT, r'"session_id":"\$\{session_id')),
            "timestamp": f("dateTime", "When it was written; claude-fw ignores a signal older than 300 seconds",
                           via=(CHECKPOINT, r'^\{"timestamp":')),
            "reason": f("string", "What asked for the restart",
                        [grep(CHECKPOINT, r'"reason":"(\w+)"', "restart signal"),
                         grep(GATE, r'"reason":"(\w+)"', "restart signal")], via=(CHECKPOINT, r'"reason":"')),
            "tokens": f("integer", "Tokens in use at that moment", via=(CHECKPOINT, r'"tokens":\$')),
            "directive": f("string", "What the next session should do, if one was armed",
                           via=(CHECKPOINT, r'"directive\\":')),
        },
    },
    "PushState": {
        "owners": [],
        "fields": {
            "branch": f("string", "The branch whose pushes fail; the record is deleted when a push succeeds",
                        key="primary", via=(PUSH_STATE, r'^state\["branch"\] =')),
            "consecutive_failures": f("integer", "Failed pushes in a row",
                                      via=(PUSH_STATE, r'^state\["consecutive_failures"\] =')),
            "first_failure_ts": f("dateTime", "When the row of failures began",
                                  via=(PUSH_STATE, r'setdefault\("first_failure_ts"')),
            "last_failure_ts": f("dateTime", "When the last push failed", via=(PUSH_STATE, r'^state\["last_failure_ts"\] =')),
            "last_failure_kind": f("string", "killed = no answer in time, refused = a gate or the remote said no",
                                   via=(PUSH_STATE, r'^state\["last_failure_kind"\] =')),
            "last_session": f("string", "The session of the last failure", key="foreign",
                              via=(PUSH_STATE, r'state\["last_session"\] =')),
        },
    },
    "Learning": {
        "owners": [],
        "fields": {
            "id": f("string", "The learning's id, L-NNN (PL-NNN in a consumer project)", key="primary",
                    via=(LEARN, r'print "- id: " id')),
            "learning": f("string", "What was learned", via=(LEARN, r'print "  learning: ')),
            "source": f("string", "Where it came from", via=(LEARN, r'print "  source: ')),
            "task": f("string", "The task it was learned in", key="foreign", via=(LEARN, r'print "  task: ')),
            "date": f("date", "When it was recorded", via=(LEARN, r'print "  date: ')),
        },
    },
    "Decision": {
        "owners": [],
        "fields": {
            "id": f("string", "The decision's id, D-NNN (PD-NNN in a consumer project)", key="primary",
                    via=(DECIDE, r"^  - id: \$id$")),
            "decision": f("string", "What was decided", via=(DECIDE, r"^    decision: ")),
            "date": f("date", "When it was recorded", via=(DECIDE, r"^    date: ")),
            "task": f("string", "The task it was decided in", key="foreign", via=(DECIDE, r"^    task: ")),
            "rationale": f("string", "Why", via=(DECIDE, r"^    rationale: ")),
            "alternatives_rejected": f("list", "What was not chosen", via=(DECIDE, r"^    alternatives_rejected:$")),
        },
    },
    "Observation": {
        "owners": [],
        "fields": {
            "id": f("string", "The observation's id, OBS-NNN", key="primary", via=(OBSERVE, r"^\$\{ind\}- id: ")),
            "text": f("string", "What was noticed", via=(OBSERVE, r"^\$\{ind\}  text: ")),
            "captured": f("dateTime", "When it was noted", via=(OBSERVE, r"^\$\{ind\}  captured: ")),
            "context_task": f("string", "The task it was noticed in, if any", key="foreign",
                              via=(OBSERVE, r"^\$\{ind\}  context_task: ")),
            "tags": f("list", "Free labels", via=(OBSERVE, r"^\$\{ind\}  tags: ")),
            "status": f("string", "Whether it still has to be looked at",
                        [grep(OBSERVE, r"^\$\{ind\}  status: (\w+)$", "new note"),
                         grep(OBSERVE, r"s/status: pending/status: (\w+)/", "promote"),
                         grep(OBSERVE, r'fld \+ "status: (\w+)"', "dismiss")],
                        via=(OBSERVE, r"^\$\{ind\}  status: ")),
        },
    },
    "Pattern": {
        "owners": [],
        "fields": {
            "id": f("string", "The pattern's id: FP-NNN for a failure, SP-NNN for a success, WP-NNN for a workflow",
                    key="primary", via=(PATTERN, r'local entry="  - id: \$id$')),
            "pattern": f("string", "The pattern's short name", via=(PATTERN, r"^    pattern: ")),
            "description": f("string", "What happens; the name again when nothing was given",
                             via=(PATTERN, r"^    description: ")),
            "scope": f("string", "Where it applies", [grep(PATTERN, r"^    scope: (\w+)$", "scope")],
                       via=(PATTERN, r"^    scope: ")),
            "learned_from": f("string", "The task it was learned in, or unknown", key="foreign",
                              via=(PATTERN, r"^    learned_from: ")),
            "date_learned": f("date", "When it was recorded", via=(PATTERN, r"^    date_learned: ")),
            "mitigation": f("string", "What fixed it; failure patterns only", via=(PATTERN, r"^    mitigation: ")),
            "context": f("string", "How it came to be recorded; success and workflow patterns only",
                         via=(PATTERN, r"^    context: ")),
        },
    },
    "Episodic": {
        "owners": [heredoc(EPISODIC, 'cat > "$episodic_file" << HEREDOC', "HEREDOC"),
                   heredoc(EPISODIC, 'cat >> "$episodic_file" << HEREDOC\n\n# Summary', "HEREDOC"),
                   heredoc(EPISODIC, 'cat >> "$episodic_file" << HEREDOC\n\n# Related tasks', "HEREDOC")],
        "omit": {"generated_by": "a storage detail"},
        "fields": {
            "task_id": task_ref("The completed task it summarises; also its file name", key="primary"),
            "task_name": f("string", "The task's title"),
            "workflow_type": f("string", "What kind of work it was", [yaml_list(ENUMS, "workflow_types")]),
            "enrichment_status": f("string", "How complete the summary is; pending = it still has to be written by hand",
                                   [grep(EPISODIC, r'^ +(?:local )?enrichment_status="([a-z-]+)"$', "enrichment_status")]),
            "created": f("dateTime", "When the task was filed"),
            "completed": f("dateTime", "When the task was completed"),
            "duration_days": f("integer", "Days between the two"),
            "updates_count": f("integer", "Entries in the task's Updates section"),
            "first_commit": f("dateTime", "The task's first commit, if any", via=(EPISODIC, r'echo "first_commit: ')),
            "last_commit": f("dateTime", "The task's last commit, if any", via=(EPISODIC, r'echo "last_commit: ')),
            "summary": f("string", "What was done, from the commit messages"),
            "outcomes": f("list", "The ticked acceptance criteria, at most ten"),
            "accepted_misses": f("list", "Criteria the operator accepted as not met; absent when there are none",
                                 via=(EPISODIC, r'echo "accepted_misses:"')),
            "challenges": f("list", "Commits that mention a fix, revert, bug, issue or error",
                            via=(EPISODIC, r'echo "challenges:"')),
            "decisions": f("list", "Decisions from the task file and the decision register",
                           via=(EPISODIC, r'echo "decisions:"')),
            "artifacts": f("list", "Files the task's commits changed", via=(EPISODIC, r'echo "artifacts:"')),
            "git_timeline": f("list", "The task's commits with their times", via=(EPISODIC, r'echo "git_timeline:"')),
            "successes": f("list", "What worked well and why; written by hand", via=(EPISODIC, r'echo "successes:"')),
            "related_tasks": f("object", "Tasks it blocked, absorbed or spawned"),
            "tags": f("list", "Free labels, from the task"),
            "metrics": f("object", "Time taken, commits, files and lines changed; null = not measured"),
            "source_file": f("string", "The task file it was made from"),
        },
    },
    # An agent writes the report by hand, so no code writes its fields: each one points at the
    # code that requires it or reads it out of the report.
    "ResearchReport": {
        "owners": [],
        "fields": {
            "path": f("string", "The report's file, docs/reports/T-XXX-<topic>.md", key="primary",
                      via=(INC_WEB, r'index\[tid\] = f"docs/reports/\{rf\.name\}"')),
            "task_id": task_ref("The inception it belongs to, from the file name; its commits are refused without a report",
                                key="foreign", via=("agents/git/lib/hooks.sh", r"docs/reports/\$\{TASK_REF\}-<topic>\.md")),
            "dialogue_log": f("string", "Section Dialogue Log: what the operator asked, answered and corrected",
                              via=(SCAN, r"^_EVIDENCE_DIALOGUE_LOG_RE = ")),
            "five_whys": f("string", "Section 5-Whys: the root cause analysis, if there is one",
                           via=(SCAN, r"^_EVIDENCE_FIVE_WHYS_RE = ")),
            "candidates": f("list", "The table of candidate solutions compared, if there is one",
                            via=(SCAN, r"^def _count_candidate_matrix_rows")),
            "recommendation": f("string", "Section Recommendation; shown when the task file has none",
                                via=(INC_WEB, r'_extract_section\(artifact_body, "Recommendation"\)')),
        },
    },
    "DispatchWorkflow": {
        "owners": [],
        "fields": {
            "task_type": f("string", "The kind of work it is for; also its file name", key="primary",
                           via=(RESOLVER, r'"workflow_id": workflow\.get\("task_type"\)')),
            "inline": f("boolean", "true = the agent does this work itself; a dispatch is refused",
                        via=(RESOLVER, r'workflow\.get\("inline"\) is True')),
            "prompt_strategy": f("string", "How the prompt is built",
                                 [py_const(RESOLVER, "VALID_PROMPT_STRATEGIES")],
                                 via=(RESOLVER, r'workflow\.get\("prompt_strategy"')),
            "prompt_template": f("string", "The template file, if any", via=(RESOLVER, r'workflow\.get\("prompt_template"')),
            "worker_kind": f("string", "What runs the work", [py_const(RESOLVER, "VALID_WORKER_KINDS")],
                             via=(RESOLVER, r'workflow\.get\("worker_kind"\)')),
            "model": f("string", "The model to ask for", via=(RESOLVER, r'workflow\.get\("model"\)')),
            "effort": f("string", "The reasoning effort to ask for", via=(RESOLVER, r'workflow\.get\("effort"\)')),
        },
    },
    "Dispatch": {
        "owners": [dict_literal("lib/resolver.py", "dispatch_id", "prompt_strategy", "task_snapshot")],
        "omit": {"schema_version": "a storage detail",
                 "dry_run": "never on a stored row: the resolver removes the key before it writes one"},
        "fields": {
            "dispatch_id": f("string", "The dispatch's id", key="primary"),
            "ts": f("dateTime", "When it was recorded"),
            "task_id": f("string", "The task it works for, or another work id (WM-002, ask-adhoc)", key="foreign"),
            "parent_dispatch_id": f("string", "The dispatch that started it, if any", key="foreign"),
            "retry_of_dispatch_id": f("string", "The paused dispatch this one retries with the operator's answer",
                                      key="foreign", via=("lib/resolver.py", r'\{"retry_of_dispatch_id":')),
            "task_type": f("string", "The kind of work asked for; picks the workflow file"),
            "workflow_id": f("string", "The workflow file used"),
            "workflow_sha": f("string", "Its git blob"),
            "workflow_resolved_via": f("string", "How the workflow file was found"),
            "prompt_strategy": f("string", "How the prompt is built",
                                 [py_const("lib/resolver.py", "VALID_PROMPT_STRATEGIES")]),
            "prompt_template": f("string", "The template file, if any"),
            "template_sha": f("string", "Its git blob"),
            "worker_kind": f("string", "What runs the work",
                             [py_const("lib/resolver.py", "VALID_WORKER_KINDS")]),
            "model": f("string", "The model asked for"),
            "effort": f("string", "The reasoning effort asked for"),
            "variant_id": f("string", "The prompt variant, if any"),
            "blob_dir": f("string", "Folder holding its prompt and events"),
            "outcome": f("string", "pending until the worker ends",
                         [grep("lib/resolver.py", r'"outcome": "(\w+)",$', "new row"),
                          py_const("lib/spawn.py", "_VALID_OUTCOME_STATUSES")]),
            "origin": f("string", "What launched it"),
            "task_snapshot": f("object", "The task's status and ticked criteria at dispatch"),
            "terminal_event": f("object", "The worker's last event: its result, its error, or the question it paused on",
                                via=(SPAWN, r'extra\["terminal_event"\] =')),
            "events_count": f("integer", "How many events the worker sent", via=(SPAWN, r'extra = \{"events_count":')),
            "worker_writes": f("object", "The files that changed while it ran", via=(SPAWN, r'extra\["worker_writes"\] =')),
        },
    },
    "DispatchOutcome": {
        "owners": [dict_literal("lib/outcome.py", "dispatch_id", "outcome"),
                   dict_literal("lib/outcome.py", "verification_passed", "evaluator")],
        "omit": {"schema_version": "a storage detail",
                 "outcome": "the group the fields below sit in"},
        "fields": {
            "dispatch_id": f("string", "The dispatch evaluated", key="primary"),
            "task_id": f("string", "Its task, or other work id", key="foreign"),
            "ts": f("dateTime", "When it was evaluated"),
            "verification_passed": f("boolean", "Every verification command passed"),
            "ac_satisfied": f("boolean", "Every agent criterion is ticked"),
            "ac_total": f("integer", "Number of agent criteria"),
            "ac_checked": f("integer", "How many are ticked"),
            "verification_failed_commands": f("list", "The commands that failed"),
            "notes": f("string", "What was evaluated, or why nothing was"),
            "evaluator": f("string", "Which evaluator ran"),
        },
    },
    "WorkerRun": {
        "owners": [heredoc(TERMLINK, 'cat > "$wdir/meta.json" <<METAEOF', "METAEOF")],
        "omit": {k: "a launch setting, not something a workflow step reads" for k in (
            "env_keys", "tools_restricted", "permission_mode", "mcp_config", "strict_mcp", "allowed_tools",
            "fallback_used", "resolution_source")},
        "fields": {
            "name": f("string", "The worker's name (fw termlink dispatch)", key="primary"),
            "project": f("string", "The project folder it runs in"),
            "task": task_ref("The task it works for", key="foreign"),
            "task_type": f("string", "The kind of work"),
            "timeout": f("integer", "Seconds before the watchdog stops it"),
            "model": f("string", "The model asked for"),
            "model_used": f("string", "The model it runs on"),
            "subscription": f("string", "The account it runs on"),
            "identity_fingerprint": f("string", "The worker's own TermLink identity key, which it signs with (T-5951)"),
            "started": f("dateTime", "When it started"),
            "status": f("string", "Whether it is still running, and how it ended",
                        [grep(TERMLINK, r'^  "status": "(\w+)"$', "meta.json at launch"),
                         grep(TERMLINK, r"NEW_STATUS=\$\(.*&& echo (\w+) \|\| echo", "meta.json at exit 0"),
                         grep(TERMLINK, r"NEW_STATUS=\$\(.*\|\| echo (\w+)\)", "meta.json at any other exit")]),
            "exit_code": f("integer", "The worker's exit code", via=(TERMLINK, r"\.exit_code = \$ec")),
            "ended": f("dateTime", "When it ended", via=(TERMLINK, r"\.ended = \$fa")),
        },
    },
    "BusResult": {
        "owners": [shell_dict(BUS, "\nenvelope = {\n")],
        "fields": {
            "task_id": f("string", "The task whose channel it is on; together with id it names the result", key="foreign"),
            "id": f("string", "The result's number within its task, R-NNN", key="primary"),
            "agent_type": f("string", "What kind of agent posted it"),
            "timestamp": f("dateTime", "When it was posted"),
            "type": f("string", "The kind of result"),
            "summary": f("string", "One line on the result"),
            "size_bytes": f("integer", "Size of the payload"),
            "agent_id": f("string", "The agent that posted it, if it said so", via=(BUS, r"envelope\['agent_id'\] =")),
            "payload": f("string", "The result itself, when under 2048 bytes", via=(BUS, r"envelope\['payload'\] =")),
            "payload_ref": f("string", "The file holding a larger result", via=(BUS, r"envelope\['payload_ref'\] =")),
        },
    },
    "Verdict": {
        "owners": [dict_literal(LEDGER, "ac_digest", "delegation_class", "judgement", "rung")],
        "omit": {"judgement": "the full record behind verdict and guidance",
                 "evidence_sha256": "integrity data the ledger checks itself"},
        "fields": {
            "id": f("string", "The verdict row's id, V-YYYYMMDD-xxxxxxxx", key="primary"),
            "ts": f("dateTime", "When it was recorded"),
            "task": task_ref("The task reviewed", key="foreign"),
            "ac": f("integer", "Which Human criterion, counted from 1"),
            "ac_digest": f("string", "Fingerprint of the criterion's text; an edit voids the verdict"),
            "ac_text": f("string", "The criterion's title (first 160 characters)"),
            "criterion_class": f("string", "What kind of criterion it is",
                                 [py_const("lib/delegation.py", "CLASS_TO_DELEGATION")]),
            "delegation_class": f("string", "Who may close it",
                                  [py_const("lib/delegation.py", "DELEGATION_CLASSES")]),
            "outcome": f("string", "The reviewer's vote", [py_const(LEDGER, "OUTCOMES")]),
            "verdict": f("string", "The vote in the shared judge vocabulary",
                         [py_const("lib/judge_verdict.py", "STATES")]),
            "guidance": f("string", "What to change; required unless the vote is green"),
            "reviewer": f("string", "Who judged"),
            "rung": f("string", "The review strength used"),
            "dispatch_id": f("string", "The review dispatch it came from", key="foreign"),
            "run_id": f("string", "The review run, for a multi-seat review", key="foreign",
                        via=(LEDGER, r'rec\["run_id"\]')),
            "worker": f("string", "The worker that recorded it"),
            "revision": f("string", "The commit reviewed"),
            "evidence": f("list", "Files the verdict rests on"),
        },
    },
    "Tier0Request": {
        "owners": [shell_dict(T0_SH, "\ndata = {\n")],
        "fields": {
            "command_hash": f("string", "Fingerprint of the exact command text", key="primary"),
            "type": f("string", "The kind of approval asked for", [grep(T0_SH, r"^    'type': '(\w+)',$", "pending card")]),
            "risk": f("string", "Why the command was stopped"),
            "command_preview": f("string", "The first 200 characters of the command"),
            "status": f("string", "Where the request is",
                        [grep(T0_SH, r"^    'status': '(\w+)',$", "pending card"),
                         grep(APPROVALS, r'decision not in \(([^)]*)\)', "decision"),
                         grep("lib/tier0_request.py", r'^    card\["status"\] = "(consumed)"$', "after use"),
                         py_writes(APPROVALS, "status"),
                         py_writes("lib/approval_withdraw.py", "status")]),
            "timestamp": f("dateTime", "When the command was stopped"),
            "origin": f("object", "What issued the command"),
            "response": f("object", "The answer: decision, feedback, when and how",
                          via=(APPROVALS, r'data\["response"\] =')),
        },
    },
    "Tier0Approval": {
        "owners": [dict_literal(T0_PY, "verb", "targets", "scope", "state")],
        "omit": {k: "links the approval to the stopped request it answers (T-5930); not published yet"
                 for k in ("request_id", "command_hash")},
        "fields": {
            "id": f("string", "The approval's id, T0A-xxxxxxxxxx", key="primary"),
            "verb": f("string", "The action approved", [py_const(T0_PY, "VERBS")]),
            "targets": f("object", "What it applies to: remote and ref, repository and commit, or path"),
            "key": f("string", "Verb and targets as one key; a retry must match it exactly"),
            "scope": f("string", "How often it can be used", [py_writes(T0_PY, "scope")]),
            "approved_by": f("string", "Who approved it",
                             [grep(T0_PY, r'^ +approved_by = "([a-z-]+)"$', "approve-pending")]),
            "ts": f("number", "When it was approved, in seconds since 1970"),
            "expires": f("number", "When it lapses, in seconds since 1970"),
            "state": f("string", "Whether it can still be used", [py_writes(T0_PY, "state")]),
            "admitted_at": f("number", "When the command gate let the push through, in seconds since 1970",
                             via=(T0_PY, r'r\["admitted_at"\]')),
            "consumed_at": f("number", "When it was used up, in seconds since 1970", via=(T0_PY, r'r\["consumed_at"\]')),
            "consumed_by": f("string", "Which gate used it", via=(T0_PY, r'r\["consumed_by"\]')),
            "call_id": f("string", "The tool call that used it; a second firing of the same call passes",
                         via=(T0_PY, r'r\["call_id"\] = call_id')),
        },
    },
    "Tier0ActionRequest": {
        "owners": [dict_literal(T0_PY, "source", "command_preview", "command_hash", "actions")],
        "omit": {"request_id": "the id of the stopped request (T-5930); not published yet"},
        "fields": {
            "command_hash": f("string", "Fingerprint of the command that was stopped; empty from the pre-push gate",
                              key="primary"),
            "ts": f("number", "When it was written, in seconds since 1970"),
            "source": f("string", "Which gate stopped it: text-gate or pre-push"),
            "command_preview": f("string", "The first 200 characters of the command"),
            "actions": f("list", "The actions an approval would cover, each a verb with its targets"),
        },
    },
    "Tier0CommandApproval": {
        "owners": [],
        "fields": {
            "command_hash": f("string", "Fingerprint of the one command text approved", key="primary",
                              via=(T0_PY, r'\{chash\} \{int\(time\.time\(\)\)\} \{rid\}')),
            "approved_at": f("integer", "When it was approved, in seconds since 1970",
                             via=(T0_PY, r'\{chash\} \{int\(time\.time\(\)\)\} \{rid\}')),
        },
    },
    "BypassEntry": {
        "owners": [dict_literal(T0_PY, "action_key", "authorized_by", "match_path", "layer")],
        "fields": {
            "timestamp": f("dateTime", "When the approved command was let through"),
            "tier": f("integer", "The enforcement tier, 0"),
            "risk": f("string", "Why the command needed approval"),
            "action_key": f("string", "The approved action, when the approval was for an action", key="foreign"),
            "command_hash": f("string", "Fingerprint of the command, when the approval was for its exact text",
                              key="foreign", via=(T0_SH, r"'command_hash': os\.environ\['T0_COMMAND_HASH'\]")),
            "command_preview": f("string", "The first 120 characters of the command"),
            "authorized_by": f("string", "Who approved it"),
            "mechanism": f("string", "How it was approved"),
            "match_path": f("string", "Whether the action or the exact text matched",
                            [grep(T0_PY, r'"match_path": "([a-z-]+)"', "bypass entry"),
                             grep(T0_SH, r"'match_path': '([a-z-]+)'", "bypass entry")]),
            "layer": f("string", "Which gate let it through, for an action"),
        },
    },
    "Arc": {
        "owners": [heredoc("lib/arc.sh", 'cat > "$(_arc_path "$id")" <<YAML', "YAML")],
        "fields": {
            "id": f("string", "The arc's permanent id, arc-NNN", key="primary"),
            "slug": f("string", "Its short name, also its file name"),
            "name": f("string", "Its title"),
            "description": f("string", "What it is about"),
            "status": f("string", "Where the arc is in its lifecycle",
                        [grep("lib/arc.sh", r"^ARC_STATES=\((.*)\)$", "ARC_STATES")]),
            "anchor_task": task_ref("The task that carries the arc's goal and recommendation", key="foreign"),
            "close_task": task_ref("The task that closes the arc, when it is not the anchor", key="foreign",
                                   via=("lib/arc.sh", r"^# close_task: T-XXX")),
            "headline_mechanic": f("string", "Who does what and sees what: the result the arc must show"),
            "demo_evidence": f("string", "Path or URL showing the headline mechanic work"),
            "created": f("dateTime", "When it was created"),
            "closed_at": f("dateTime", "When it was closed"),
            "abandoned_at": f("dateTime", "When it was abandoned", via=("lib/arc.sh", r"abandoned_at: \{now\}")),
            "abandonment_reason": f("string", "Why it was abandoned",
                                    via=("lib/arc.sh", r'abandonment_reason: "\{safe_reason\}"')),
            "decision": f("string", "The closing decision"),
            "bvp_scores": f("object", "Value scores of the arc itself"),
            "scoped_drivers": f("list", "The arc's own value drivers, at most three"),
            "proposed_scoped_drivers": f("list", "Drivers proposed but not adopted"),
        },
    },
}


# ── building the catalog ──────────────────────────────────────────────────────────────────


def snake(name):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower()


def _row(root, entity, name, spec, owner_files):
    src = spec["via"][0] if spec["via"] else owner_files[name]
    row = {"ref": f"aef.{snake(entity)}.{name}", "notation": f"{entity}.{name}",
           "label": name.replace("_", " ").capitalize(), "system": "aef", "systemLabel": "AEF framework",
           "entity": entity, "dataType": spec["dtype"], "keyRole": spec["key"], "sources": [src],
           "description": spec["text"]}
    if XSD[spec["dtype"]]:
        row["datatype"] = XSD[spec["dtype"]]
    if spec["values"]:
        allowed = []
        for where, read in spec["values"]:
            got = read(root)
            if not got:
                raise CatalogError(f"{entity}.{name}: no allowed values found in {where}")
            allowed += [v for v in dict.fromkeys(got) if v not in allowed]
        row["in"] = allowed
        row["valueSource"] = "; ".join(where for where, _ in spec["values"])
    if spec["pattern"]:
        where, read = spec["pattern"]
        row["pattern"], row["valueSource"] = read(root), where
    return row


def build(root=ROOT):
    """The catalog the code gives today. Raises CatalogError naming every disagreement."""
    faults, rows = [], []
    for entity, e in ENTITIES.items():
        omit, fields, owner_files = e.get("omit", {}), e["fields"], {}
        try:
            for path, read in e["owners"]:
                for k in read(root):
                    owner_files.setdefault(k, path)
        except CatalogError as x:
            faults.append(f"{entity}: {x}")
            continue
        for k, path in owner_files.items():
            if k not in fields and k not in omit:
                faults.append(f"{entity}.{k}: {path} has it, the catalog neither names nor omits it")
        faults += [f"{entity}.{k}: omitted, but no owner has it" for k in omit if k not in owner_files]
        for name, spec in fields.items():
            if spec["via"]:
                path, pattern = spec["via"]
                try:
                    if not re.search(pattern, _text(root, path), re.M):
                        faults.append(f"{entity}.{name}: {path} no longer has /{pattern}/")
                except CatalogError as x:
                    faults.append(f"{entity}.{name}: {x}")
                    continue
            elif name not in owner_files:
                faults.append(f"{entity}.{name}: no owner has it ({', '.join(p for p, _ in e['owners']) or 'none'})")
                continue
            try:
                rows.append(_row(root, entity, name, spec, owner_files))
            except CatalogError as x:
                faults.append(f"{entity}.{name}: {x}")
    if faults:
        raise CatalogError("\n".join(faults))
    return {"version": 1, "generatedBy": "tools/field_catalog.py", "count": len(rows), "attributes": rows}


def render(cat):
    """One attribute per line, so a change shows as the lines it changes."""
    head = {k: v for k, v in cat.items() if k != "attributes"}
    rows = ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in cat["attributes"])
    return json.dumps(head)[:-1] + ', "attributes": [\n' + rows + "\n]}\n"


def main(argv):
    if len(argv) != 2 or argv[1] not in ("generate", "check"):
        print("usage: field_catalog.py generate|check", file=sys.stderr)
        return 64
    try:
        text = render(build())
        if argv[1] == "check" and _text(ROOT, OUT) != text:
            raise CatalogError(f"{OUT} is not what the code gives")
    except CatalogError as e:
        print(f"field catalog: {e}", file=sys.stderr)
        print("Correct tools/field_catalog.py if needed, then: python3 tools/field_catalog.py generate",
              file=sys.stderr)
        return 1
    if argv[1] == "generate":
        (ROOT / OUT).write_text(text, encoding="utf-8")
    print(f"field catalog: {OUT} {'written' if argv[1] == 'generate' else 'matches the code'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
