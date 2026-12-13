# T-5795: "serves" links for the component map (T-5780 step c)

Status: exploring. Task: T-5795. Parent: T-5780 (map repair).

## Why this exists

The component map's prediction of what a task changes failed the shared ontology's O-1 measure
(T-5758: 143 tasks from T-5000, recall 0.33, precision 0.05). Steps a and b of T-5780 repair links
between files. Step c asks whether the map should also record which feature or process step each
component serves, because most misses are files that serve one feature with no link between them.

## Evidence so far

| Source | What it says |
|---|---|
| Ontology agent T-159 (msg 95df196d) | 84% of missed pairs are script+script serving one feature with no call between them (audit.sh with handover.sh, init.sh, upgrade.sh; init.sh with upgrade.sh). |
| Step b measured (msg 54fe77da) | Fixed maps 3a006e411^ vs 3a006e411: recall 0.329 → 0.362, precision 0.051 → 0.058. |
| Step c estimate (msg 983f7280) | Co-change stand-in (K or more shared tasks before T-5000), scored on the 143 later tasks: K≥2 0.588 / 0.051, K≥3 0.537 / 0.058 (median 22 files predicted), K≥5 0.423 / 0.054. An estimate, not a measurement. |

Caveat (theirs): declared serves links will differ from co-change. History can propose candidate
groups; people confirm and name them.

## Open questions

IW-1 to IW-4 are in the task file.

## External consultation (2026-12-13, operator request: "get external consultation, put in context software development practices and lessons, together with product management practices and lessons")

Three independent inputs: published research and practice (web search), and two model seats (codex, and a
separate Claude seat) run by `fw review isolated-run`. Each seat ran outside the repo with tools off and saw
only a neutral bundle: the problem, the numbers, options a-d, and six questions. My own leaning was left out.
Both seats were labelled independent and are logged as internal in .context/costs/reviews.jsonl. Full answers
were kept outside the repo; they are summarised below.

### Software-engineering research and practice

- **Evolutionary (logical) coupling works, and is modest.** Zimmermann et al. (ICSE 2004, ROSE) mined
  co-change rules from version history: after a first change it predicted 26% of the further files to change,
  and 30% of its file suggestions were right. Hassan and Holt found historical approaches beat some
  structural ones. Our 84% "no code link" finding is the standard result in this literature.
- **Noise:** bulk commits (sweeps, renames, vendored drops) manufacture false coupling, so tools use support
  and confidence thresholds plus a bulk-size filter, and present coupling as a signal, never a rule. Tangled
  changes make unrelated modules look related: Herzig and Zeller found up to 15% of bug fixes were tangles.
- **Feature location and traceability:** declared trace links are costly to establish and maintain, and decay
  when nobody pays to keep them true. The traceability "grand challenge" principle: the cost of creating and
  keeping links must be lower than the expected benefit. One study (Chalmers) found feature annotations kept
  INSIDE the code cost little and co-evolve with it; externally stored links are more brittle.
- **Recurring failure modes** (seats and surveys agree): decay of declared links; cross-cutting code (one file,
  many features); cold start (history cannot cover new files); hub/popularity bias; broad groups turning into
  all-to-all prediction cliques.

### Product-management practice

- Capability maps and product areas last when they are **small** (one or two levels, roughly 7-20 top items),
  **named after durable user outcomes**, **owned** by someone, and **reviewed** on a cadence. GitLab keeps its
  category list as a data file with unique names, and does not move categories for team capacity; Mattermost
  keeps a product-area table with an owner each; ServiceNow gives capability entries draft/published/archived
  states.
- **User story maps** (Patton): activities form the backbone, steps and stories hang below; deliberately
  transient, a planning tool, not a long-lived index. A named pitfall: mapping system features instead of
  user actions.
- Allow **many-to-many** membership and an explicit **unclassified** state; do not force every file into one
  box or treat completeness as success. Maintain during relevant changes, not in a separate classification
  exercise. Taxonomies built bottom-up from code drift fastest; ones anchored to what users invoke last longest.

### What the two seats recommend (they agree on the substance)

| Question | codex | Claude seat |
|---|---|---|
| Definition of feature | Hybrid: reviewed process steps where they describe stable behaviour, plus a few narrowly defined capabilities; CLI commands seed discovery only; arcs are evidence, not taxonomy | Process steps (a), extended; CLI command only as a fallback tag. Our own examples (audit with handover, init with upgrade) cross CLI commands, so (b) would miss exactly them |
| Declared vs history | Both, different meanings: declared = intended relation, history = weighted evidence; ranked candidates with reasons | Both, history primary (no maintenance); declared tags only for cold start, explanation, and as a prior |
| Bulk/tangled evidence | Count per task, normalise each task's contribution (a 40-file task is 780 equal pairs otherwise), compare against each file's baseline change rate, build filters without looking at the holdout | Weight pairs by 1/(files-1), drop or downweight the largest ~5% of tasks, follow renames, skip mechanical diffs, require support and confidence, recency decay |
| Who confirms | Reviewer agent for routine cases, human for disputed meaning or taxonomy changes | Reviewer agent against evidence (a drift report); the human names the top-level list once, as a product decision |
| Stop if | gains rest on large vague groups; candidate inspection costs more than it saves; declarations cannot be kept during ordinary work; a simple ranked history recommender does as well; gains vanish across time windows | precision stays near 0.05 (wants > ~0.15, or a top-5 that is mostly right); history alone matches declared features in replay; hand-checked misses are mostly incidental edits; no owner acts on drift; agents' choices would not change |
| Next step | A bounded pilot: measure missed consequential dependencies, inspection effort, annotation upkeep; agree a candidate budget first | Build history-derived ranked prediction first; add declared process-step tags only where replay shows cold-start gaps |

Both stress: precision 0.058 means about 19 of 20 predicted files did not change, and a median of 22 predicted
files is too broad to drive review strength. Mean precision and median size do not establish the review burden.

### What this changes in the plan (proposal, for the operator)

1. Before any declared links: **hand-check ~30 missed pairs** to see how many are incidental edits (tests the
   target itself, A1).
2. **Offline replay, no curation:** filtered, ranked co-change (task-normalised, bulk-downweighted, baseline-
   corrected, filters fixed before looking at the 143 later tasks) vs CLI-command groups vs process-step groups,
   scored on recall, precision at top-5, and candidate count. Measure after step a lands.
3. **Declared "serves" links only where the replay shows a gap** history cannot fill (new or rarely changed
   files), named against a small top-level list the operator sets once; routine membership confirmed by the
   reviewer agent against a drift report, disputes to the operator.
4. **Success bar agreed up front:** e.g. top-5 precision clearly above 0.15 at recall at least 0.5. Stop if a
   ranked history recommender alone meets it.

### Sources

- Zimmermann, Weißgerber, Diehl, Zeller, "Mining version histories to guide software changes", ICSE 2004:
  https://www.st.cs.uni-saarland.de/papers/icse2004 and https://www.st.uni-trier.de/diehl/pubs/icse04.pdf
- Robbes et al., benchmarking change prediction (cites Hassan and Holt): https://www.inf.usi.ch/faculty/lanza/PUBS/P/Robb2010b.pdf
- Herzig, Zeller, "The impact of tangled code changes", MSR 2013: https://www.st.cs.uni-saarland.de/publications/files/herzig-msr-2013.pdf
- Fine-grained analysis of change couplings: https://www.researchgate.net/profile/Martin-Pinzger/publication/4193727_Fine-grained_analysis_of_change_couplings/links/616d202425467d2f0050449d/Fine-grained-analysis-of-change-couplings.pdf
- Logical dependencies identification: https://www.ime.usp.br/~gerosa/papers/Logical_Dependencies_Identification.pdf
- CodeScene, change coupling: https://codescene.ta.philips.com/docs/guides/technical/change-coupling.html
- Dit et al., feature location survey: https://www.cs.wm.edu/~denys/pubs/JSME-FL-SurveyCRCV1.pdf ; Rubin and Chechik: https://www.cs.utoronto.ca/~chechik/pubs/locationsurvey12.pdf
- Traceability in maintenance, mapping study: https://arxiv.org/pdf/2108.02133 ; Grand challenges of traceability: https://arxiv.org/pdf/1710.03129
- Cost and benefit of tracing features with embedded annotations: https://research.chalmers.se/en/publication/551768 ; Maintaining feature traceability: https://gsd.uwaterloo.ca/sites/default/files/ji-2015-annotations.pdf
- GitLab product categories: https://handbook.gitlab.com/handbook/product/categories/index.html ; Mattermost product ownership areas: https://handbook.mattermost.com/operations/research-and-development/product/product-management-team-handbook/product-ownership-areas ; ServiceNow capability maps: https://www.servicenow.com/docs/r/washingtondc/impact/capabilities-map.html ; Product Focus taxonomy: https://productfocus.com/?p=4822
- User story mapping: https://www.nngroup.com/articles/user-story-mapping/ ; https://www.infoq.com/news/2009/02/backlog-lacks-backbone ; https://mockflow.com/glossary/user-story-mapping

## Dialogue Log

- 2026-12-13, agent → operator: presented the scope; asked IW-1 (what is a feature: a process steps, b CLI
  commands, c arcs, d new; agent leaned b) and IW-2 (who confirms: operator, or reviewer agent with operator on
  dispute; agent leaned reviewer).
- Operator: "get external consultation, put in context software development practices and lessons" and
  "together with product management practices and lessons". Done above. Course correction from it: the agent's
  lean to (b) does not survive the seats' point that our own cited pairs cross CLI commands; the plan moves to
  history-first replay, with declared links only where it shows gaps.
