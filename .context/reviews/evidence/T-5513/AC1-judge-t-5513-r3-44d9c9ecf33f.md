===VERDICT===
format: verdict/1
task: T-5513
reviewer: reviewer-judge-t-5513-r3-44d9c9ecf33f:reviewer
round: 1
vote: amber
failed: [1]

## AC1 The new REVIEWER_JUDGE_MAX_CAPTURES row on the config page reads like its neighbours
Vote: amber
Evidence: image: .context/working/judge-evidence/T-5513/01-config.png region 40,11388,1200,137
Location: .context/working/judge-evidence/T-5513/01-config.png region 40,11388,1200,137
Evidence: image: .context/visual/T-5513/config-max-captures@1024.png region 38,370,950,208
Location: .context/visual/T-5513/config-max-captures@1024.png region 38,370,950,208
Evidence: image: .context/visual/T-5513/config-max-captures@1440.png region 120,227,1200,137
Location: .context/visual/T-5513/config-max-captures@1440.png region 120,227,1200,137
Evidence: image: .context/visual/T-5513/config-max-captures@1920.png region 235,179,1450,89
Location: .context/visual/T-5513/config-max-captures@1920.png region 235,179,1450,89
Evidence: "Most page screenshots fw reviewer judge takes per judgement: every page once, then palette/mode variants (one per palette, light+dark when asked) up to this cap; the rest are named as not captured (1-200; invalid means 24). T-5513."
Location: web/blueprints/config.py:128
Rule: criterion: "The row shows default 24 and a one-line description in the same layout as the rows around it; no layout break."
Conclusion: In all four images the row sits between FW_REVIEWER_JUDGE_DISPATCH_TIMEOUT and FW_REVIEWER_JUDGE_WEEKLY_SPEND_CEILING with value 24, default 24, a DEFAULT badge and its description in the same five columns as its neighbours with no clipping, overlap or layout break, but the description is one sentence that renders on 3 lines at 1920 px, 4 at 1440 px, 5 at 1280 px and 7 at 1024 px, so the literal "one-line description" does not hold as written.
Guidance: Nothing is wrong with the row itself; only the criterion's wording "one-line description" does not match what any width shows (the description wraps, as every neighbour's does). The operator accepts or rejects this restatement once; no code change is needed if it is accepted.
  PROPOSED RESTATEMENT: The row shows default 24 and a one-sentence description (plus its task reference) that wraps as its neighbours' descriptions do, in the same layout as the rows around it; no layout break.
  The evidence meets this restatement at 1024, 1280, 1440 and 1920 px.

## Counter-search
Searched: the row and its two neighbours on each side in the 1280 px full-page capture and in the 1024, 1440 and 1920 px crops, for clipped text, overlapping columns, a misaligned badge, a missing default or a description longer than its neighbours'; and web/blueprints/config.py:126-130 for the row's source text
Found: no clipping, overlap or misalignment in the new row at any width; its description (3 lines at 1920 px) is longer than DISPATCH_TIMEOUT's (2 lines) and as long as WEEKLY_SPEND_CEILING's (3 lines), so it is within its neighbours' range; the only wrapped default chips ("allowe/d", "1048576/0") are in other, older rows; the description is on more than one line at every width

## Change-my-mind
The operator accepting the restatement (then green on this same evidence), or a capture in which the description of FW_REVIEWER_JUDGE_MAX_CAPTURES occupies a single rendered line.
===END===
Notes: cannot reproduce (images judged as supplied, the page was not re-run). The page names the row FW_REVIEWER_JUDGE_MAX_CAPTURES (FW_ prefix, as for every row). The brief's capture line says "cap 60" while the page shows value 24 with the DEFAULT badge; that is outside this criterion and was not investigated.
