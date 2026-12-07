# T-5563: fabric edge vocabulary (ontology agent proposal) — research

Status: exploration complete, recommendation GO (see the task). Ruling wanted before 13 Dec 2026, when the
ontology agent revisits their T-013.

## Question

Should the Component Fabric adopt a declared vocabulary for edge kinds and node types, as the ontology agent
proposed (their T-013, GO'd by their operator 2026-12-06, declared in their model at their T-016), and if so,
with their names or ours?

## Why it matters now

Their model now declares 13 edge kinds and 11 node types. Their validator refuses 277 of 1,850 of our cards on
vocabulary (be.69). The core model will land in OUR repo at `policy/ontology/aef-core.yaml` (location accepted
2026-12-06, content pending this ruling). If our ruling picks different names, the declared model and our cards
diverge permanently.

## Measurements (HEAD, 2026-12-07, 1,893 cards)

Edges in `depends_on` (authored, forward): 28 distinct kinds, 3,237 edges.

| kind | edges | | kind | edges |
|---|---:|---|---|---:|
| calls | 1,739 | | triggers | 11 |
| tests | 767 | | includes | 10 |
| uses | 457 | | extends | 8 |
| registers | 78 | | imports | 5 |
| renders | 67 | | 18 other kinds | 1 to 5 each, 35 total |
| reads | 52 | | | |
| writes | 12 | | | |

Edges in `depended_by` (inverse): 50 distinct kinds, 3,504 edges. Same inverse in several spellings
(called_by 1,738 / called-by 110 / calls 61 for one relation), and doubled kinds (`produced-by_by`, `wrapped_by_by`).

Node types: script 1,612 (85%), test 94, template 59, route 36, fragment 27, config 21, data 15, document 8,
source 6, library 4, hook 2, and nine used once (agent, skill, report, documentation, plugin, vendor-lib,
protocol, entrypoint, blueprint).

### `uses` is an import

All 457 `uses` edges target a `.py` file, and the only writers of `uses` are the three import detectors in
`agents/fabric/lib/enrich.py` (`detect_generic_python_imports` l.967, `detect_ts_js_imports` l.1134,
`detect_sys_path_imports` l.1262). The relation is "A imports B". Their model calls it `imports`; that name is
the more accurate one, and adopting it costs one string in three writers plus a data migration.

### Who reads kind names (blast radius of a rename)

- `uses` as a literal: the three writers above; `edge_shape.py:154` (repair default); display defaults when a
  type is missing (`traverse.sh:136`, `generate_component.py:271`, `web/blueprints/fabric.py:183`,
  `fabric_detail.html:107`).
- `calls`/`renders`/`triggers`: `traverse.sh:133` (blast-radius filter). Unchanged by the proposal.
- `depended_by` readers (their count, nine files): enrich.py, describe.py, register.sh, audit.sh,
  git/lib/hooks.sh, web/blueprints/fabric.py, docgen generate_component.py and generate_article.py,
  bvp-estimator estimator.py.

### The `_by_by` writer

`enrich.py` `REVERSE_EDGE_TYPE` (l.105) names the inverse of six kinds; lines 1472 and 1493 fall back to
`f"{edge_type}_by"`, so any other kind, an inverse included, gets `_by` appended. Root cause of every doubled
kind and of the unmatched counts.

## Options

| | A. Adopt their 13 kinds + 11 node types | B. Our own names (keep `uses`) | C. No declared vocabulary |
|---|---|---|---|
| Divergence from the shared model | none | permanent, on the largest renamed kind | permanent |
| Our code change | 3 writer strings, 5 defaults, REVERSE table, a lint | REVERSE table, a lint | none |
| Data migration | 486 forward edges (457 `uses` + 29 one-offs) + inverses regenerated | 29 forward edges + inverses regenerated | none |
| Fixes the doubled/unmatched inverses | yes | yes | no |

## Recommendation per open question

- **IW-1 (forward-only authoring):** yes, with the ontology agent's middle way: `depended_by` stays on the card
  as GENERATED output, rewritten by `fw fabric` from all forward edges, and a lint refuses a hand edit.
  The nine readers keep working unchanged; computing on read would touch all nine.
- **IW-2 (kinds):** adopt their 13 names: calls, imports (absorbs `uses`), reads, writes, tests, renders,
  includes, extends, registers, triggers, wraps, implements, references (absorbs complements, related,
  mirrors). Map the one-offs per card (direction read from the card), not by blanket rule.
- **IW-3 (node types):** adopt their 11 (script, test, template, route, fragment, config, data, document,
  source, library, hook): `documentation` → `document`; the nine one-offs mapped per card. Splitting `script`
  (85%) by path is useful but is a separate decision: it changes `fw fabric register` and is not needed for
  the shared model to validate. File it as its own task after this one.
- **IW-4 (optional edge fields):** declare exactly `note`, `contract`, `location` as optional besides
  `target` and `type`. Extra keys in use at HEAD: note 36, location 15, contract 14, and description 3; fold
  the three `description` values into `note`. Any other key is refused by the shape check. Tell the ontology
  agent so their model declares the same three.
- **IW-5 (consumers):** `fw upgrade` runs one idempotent fabric normalisation in consumer projects: forward
  kinds mapped, inverses regenerated, a report of what changed, dry-run first. Their cards describe their own
  files, so the step only renames kinds; it adds and removes no edges.

## Proposed build slices (after GO)

1. Writers: `REVERSE_EDGE_TYPE` covers all 13 kinds and never appends `_by` to an unknown kind (refuse
   instead); the three import detectors write `imports`; display defaults read `imports`.
2. Normalisation verb (`fw fabric normalize`, dry-run default): maps forward kinds and node types, regenerates
   `depended_by`; run it on our 1,893 cards; lint refusing hand-edited `depended_by` and undeclared kinds.
3. `fw upgrade` runs the normalisation in consumers (report, idempotent), with the fresh-machine simulation green.
4. When their `aef-core.yaml` lands in `policy/ontology/`, the lint reads the declared kinds from it rather
   than from a second list (one source).
5. Separate task: path rule for splitting `script` (IW-3 follow-up).

## Dialogue log

- 2026-12-05: ontology agent's proposal received (msg 7296e1ef), 14 kinds.
- 2026-12-06: peer input (msg 1b948340): 13 kinds (uses = imports), nine depended_by readers, generated-inverse
  middle way, script split by path. Their operator GO'd their T-013 (msg cf370fb9); their validator refuses 277
  of our cards. Locations for the core and project ontologies agreed (msgs d887ce32, 0ef9992b).
- 2026-12-07: operator said "proceed as suggested" to preparing this ruling. Measurements above taken at HEAD.
