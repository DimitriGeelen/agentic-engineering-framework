===VERDICT===
format: verdict/1
task: T-4394
reviewer: reviewer-judge-t-4394-r3-651d3c55abf2:reviewer
round: 1
vote: amber
failed: [1]

## AC1 /approvals sections hold the same tasks and reasons; reload after an unrelated commit skips the cold readiness cost
Vote: amber
Evidence: image: .context/reviews/evidence/T-4394/01-approvals-judge-t-4394-r3-651d3c55abf2.png region 40,473,1200,104
Location: .context/reviews/evidence/T-4394/01-approvals-judge-t-4394-r3-651d3c55abf2.png region 40,473,1200,104
Evidence: image: .context/reviews/evidence/T-4394/01-approvals-judge-t-4394-r3-651d3c55abf2.png region 40,444,400,20
Location: .context/reviews/evidence/T-4394/01-approvals-judge-t-4394-r3-651d3c55abf2.png region 40,444,400,20
Evidence: "_GLOBAL_GIT_INPUTS = (\".context/reviews/\", \".context/costs/\", \".context/secrets/\", \"policy/\","
Location: web/shared.py:2016
Evidence: "17 passed in 2.19s"
Location: command: python3 -m pytest tests/web/test_t4394_readiness_git_key.py -q -p no:cacheprovider
Rule: criterion: "the Decisions / Waiting / Arc closure / BVP proposals / Verifications sections hold the same tasks with the same reasons, and a reload after an unrelated commit no longer pays the cold readiness cost"
Conclusion: The capture shows all five named sections rendering (40 / 83 / 1 / 95 / 40, total 258, no console errors) with readable task reasons, but there is no before baseline to show the same tasks and reasons sit in each section, and the one timing signal in the image ("348 entries are being refreshed") follows a commit touching .context/reviews/ (a global input, so a legitimate full refresh), not an unrelated commit, so neither the grouping-unchanged clause nor the reload-cost clause is shown by the evidence.
Guidance: Add (a) a before/after listing of /approvals membership (task id, section, reason), taken from the rendered HTML at the parent of 47f59178e and at the reviewed revision, or the task's own fw ux shots crops of the Waiting / Arc closure / BVP proposals / Verifications sections (the 16,000 px capture shows only Decisions); and (b) a timed /approvals reload, or the refreshing_count, taken right after a commit that touches no global input (.context/reviews/, .context/costs/, policy/ ...) and does not mention any listed task, showing no mass refresh. The code side holds: _readiness_stamp no longer reads .git/logs/HEAD and the 17 key tests pass.

## Counter-search
Searched: the screenshot for a missing or empty section and for console errors; git show of the reviewed commit 0e90981b7 to see why 348 entries were refreshing; web/shared.py for the global input list; the T-4394 key tests
Found: all five sections present and no console errors; 0e90981b7 touches .context/reviews/mention-marks.jsonl and restatements.jsonl, which are global inputs, so the mass refresh is expected rather than a regression; no before baseline and no ux-shots crops for T-4394 anywhere in the repo

## Change-my-mind
A before/after section-membership diff that matches exactly, plus a capture or timing taken right after an unrelated commit showing no "entries are being refreshed" banner and a warm load time.
===END===
Notes: cannot reproduce the before state. The page now uses the T-5195 stale-serving path (the "being refreshed" banner comes from fcb0478d4), so "cold readiness cost" now appears as a refresh banner, not as a slow load.
