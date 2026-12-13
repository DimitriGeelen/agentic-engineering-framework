"""Fabric vocabulary — the one declared list of edge kinds and node types (T-5608).

T-5563 GO (operator 2026-12-07, docs/reports/T-5563-fabric-edge-vocabulary.md)
adopts the shared ontology's names unchanged. This module is the single source:
enrich.py reads REVERSE_EDGE_TYPE from here, `fw fabric normalize` maps old
names onto the declared ones with the tables below, and the vocabulary lint
(`fw fabric vocab-check`, fw audit) refuses anything outside them.

Direction convention. An edge in `depends_on` of card A with target B reads
"A <kind> B". An entry in `depended_by` of card C with target S is the inverse
of a forward edge on S: "S <kind> C". Only forward edges are authored;
`depended_by` is generated from them.
"""

from __future__ import annotations

# The 13 forward edge kinds, each with its generated inverse name.
REVERSE_EDGE_TYPE = {
    "calls": "called_by",
    "imports": "imported_by",
    "reads": "read_by",
    "writes": "written_by",
    "tests": "tested_by",
    "renders": "rendered_by",
    "includes": "included_by",
    "extends": "extended_by",
    "registers": "registered_by",
    "triggers": "triggered_by",
    "wraps": "wrapped_by",
    "implements": "implemented_by",
    "references": "referenced_by",
    # T-5780 step a: a router handing a command to its handler. Ratified in the
    # shared ontology 2026-12-13 (AEF-ontology-agent operator ruling "2a", msg
    # 6b5ea17c). Not followed by impact: a change to the router does not change
    # its handlers, and a change to a handler does not change the router.
    "dispatches": "dispatched_by",
}
EDGE_KINDS = frozenset(REVERSE_EDGE_TYPE)
INVERSE_KINDS = frozenset(REVERSE_EDGE_TYPE.values())

# T-5780: the kinds `fw fabric impact` follows, declared once so the impact
# tool and anything that scores against it (the ontology agent's O-1 measure
# reads this list, their PD-021) cannot drift apart.
#   IMPACT_DEPENDENT_KINDS — when B changes, every A with "A <kind> B" is
#     impacted (and its own dependents, transitively).
#   IMPACT_DATAFLOW_KINDS — (write kind, read kind): when A changes, what A
#     writes is impacted, then every card that reads it.
# Every other kind carries no impact today, by this declaration: imports,
# includes, extends, tests, registers, wraps, implements, references and
# dispatches. Whether imports/includes/extends/tests should be followed is a
# separate decision, measured on its own.
IMPACT_DEPENDENT_KINDS = ("calls", "renders", "triggers")
IMPACT_DATAFLOW_KINDS = ("writes", "reads")
IMPACT_KINDS = frozenset(IMPACT_DEPENDENT_KINDS + IMPACT_DATAFLOW_KINDS)
NO_IMPACT_KINDS = EDGE_KINDS - IMPACT_KINDS

# The 11 node types (card `type:`).
NODE_TYPES = frozenset({
    "script", "test", "template", "route", "fragment", "config", "data",
    "document", "source", "library", "hook",
})

# Optional edge keys besides target and type (IW-4). `description` is folded
# into `note` by normalize.
EDGE_EXTRA_KEYS = ("note", "contract", "location")

# Old forward kind (in depends_on of A, target B) -> (declared kind, flip).
# flip=False: "A kind B". flip=True: the old name was an inverse written as a
# forward edge ("A wrapped_by B"), so the relation is "B kind A" and the edge
# moves onto B's card.
FORWARD_ALIASES = {
    **{k: (k, False) for k in REVERSE_EDGE_TYPE},
    "uses": ("imports", False),        # all `uses` were import-detector output
    "invokes": ("calls", False),
    "launches": ("calls", False),
    "emits": ("writes", False),
    "configured-by": ("reads", False),  # A is configured by B: A reads B
    "related": ("references", False),
    "mirrors": ("references", False),
    "complements": ("references", False),
    "called_by": ("calls", True),
    "called-by": ("calls", True),
    "invoked-by": ("calls", True),
    "used-by": ("imports", True),
    "uses_by": ("imports", True),
    "imported_by": ("imports", True),
    "wrapped_by": ("wraps", True),
    "produced-by": ("writes", True),
    "rendered_by": ("renders", True),
    "rendered-by": ("renders", True),
    "tested-by": ("tests", True),
    "tested_by": ("tests", True),
    "registered-by": ("registers", True),
    "registered_by": ("registers", True),
}

# Old spellings found in depended_by of card C (target S) -> declared kind of the
# relation "S kind C". Names of the form `<old forward kind>_by` (the old enrich
# fallback, e.g. `uses_by`, `wrapped_by_by`) are not listed: normalize reads them
# as the inverse of the forward edge "S <old kind> C" via FORWARD_ALIASES.
INVERSE_ALIASES = {
    **{v: k for k, v in REVERSE_EDGE_TYPE.items()},
    "called-by": "calls",
    "invoked_via_fw_hook": "calls",
    "invokes_at_process_one": "calls",
    "sourced_by": "calls",            # bash `source`; enrich writes source edges as calls
    "scheduled_by": "triggers",
    "used-by": "imports",
    "verified_by": "tests",
    "audited_by": "tests",
    "diagnoses": "tests",
    "reads_tags": "reads",
    "emitted_by": "writes",
    "surfaced_by": "renders",
    "htmx": "renders",
    "registered_in": "registers",
    "tracked_by": "references",
    "complements": "references",
    "related": "references",
    "mirrors": "references",
}

# Per-edge decisions where the generic tables would read the direction or kind
# wrongly. Key: (side, card id, target, old kind). Value: (source, target, kind)
# of the relation as it should be authored, or None to drop the entry because
# the relation is already present under another spelling. Each was checked
# against the file it names (T-5608).
EDGE_OVERRIDES = {
    # templates "used-by" the Python that renders them
    ("depends_on", "web/templates/_partials/badge.html", "web/app.py", "used-by"):
        ("web/app.py", "web/templates/_partials/badge.html", "renders"),
    ("depends_on", "web/templates/_review_error.html", "web/blueprints/review.py", "used-by"):
        ("web/blueprints/review.py", "web/templates/_review_error.html", "renders"),
    # hand-written `used-by` entries whose relation is already authored the other
    # way round (the Python renders/imports the file, not the reverse): the same
    # relation with its direction misread, so the entry is dropped
    ("depended_by", "web/app.py", "web/templates/_partials/badge.html", "used-by"): None,
    ("depended_by", "web/blueprints/discovery.py", "web/search.py", "used-by"): None,
    ("depended_by", "web/blueprints/fabric.py", "web/templates/fabric_explorer.html", "used-by"): None,
    ("depended_by", "web/blueprints/review.py", "web/templates/_review_error.html", "used-by"): None,
    ("depended_by", "capture-skill", "agents/capture/read-transcript.py", "used-by"): None,
    # a hook "configured-by" settings.json is registered there
    ("depends_on", "agents/context/block-plan-mode.sh", "settings-json", "configured-by"):
        ("settings-json", "agents/context/block-plan-mode.sh", "registers"),
}

# Old node type -> declared node type.
NODE_TYPE_ALIASES = {
    **{t: t for t in NODE_TYPES},
    "documentation": "document",
    "report": "document",
    "agent": "document",        # agents/session-capture/AGENT.md
    "skill": "document",        # .claude/commands/capture.md
    "plugin": "script",         # plugins/wezterm/termlink-chrome.lua
    "entrypoint": "script",     # web/app.py
    "blueprint": "route",       # web/blueprints/*.py, as fw fabric register types them
    "vendor-lib": "library",    # web/static/d3.v7.min.js
    "protocol": "library",      # web/terminal/adapters/base.py, an abstract base
    # legacy consumer types (T-5620, 150-skills-manager be.103 report)
    "docs": "document",
    "runtime": "source",        # runtime code: a source file, like the .rs cards typed source
    "module": "source",         # a code module: a source file
}
