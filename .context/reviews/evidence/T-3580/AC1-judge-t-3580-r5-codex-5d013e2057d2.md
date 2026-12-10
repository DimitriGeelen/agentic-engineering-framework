# Reviewer evidence — T-3580 AC#1

- dispatch: `judge-t-3580-r5-codex-5d013e2057d2`
- worker kind: `codex` (vendor `openai`, model `gpt-6-astra`)
- seat: `codex`
- reviewed revision: `bd9f3cce21e72c2ffb99490b096494f5d9cfcc1b`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `906196c78787b04b415b14624a195df74019450b9faa6efd4a494e432a9c3f1f`
- result.md sha256: `2356be466e87e98b8760a3cb993594f7398b94e79b22d44f73f2ac99ff3dcd6e`

## The worker's verdict block

```
## AC1 Configuration spend ceiling setting
Vote: not-evaluated
Evidence: image: .context/reviews/evidence/blobs/f933c737e52d723849a81483cdda76827506c4273928639540e024107e8ddd91.webp region 40,420,1200,162
Location: .context/reviews/evidence/blobs/f933c737e52d723849a81483cdda76827506c4273928639540e024107e8ddd91.webp region 40,420,1200,162
Rule: The brief explicitly requires not-evaluated when Visual Verification cells contain invalid status “captured”.
Conclusion: The supplied image shows the setting, default 10000 and readable help, but the required config / REVIEWER_JUDGE_WEEKLY_SPEND_CEILING row (default, help text) verification cells at 1024, 1440 and 1920 pixels contain “captured”, preventing a passing render verdict.
Guidance: Evaluate the row at 1024, 1440 and 1920 pixels and replace each “captured” cell with its observed status: ok, clipped, hidden, overlap or unreachable; then resubmit for review.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-3580
reviewer: codex
round: 1
vote: not-evaluated
failed: [1]

## AC1 Configuration spend ceiling setting
Vote: not-evaluated
Evidence: image: .context/reviews/evidence/blobs/f933c737e52d723849a81483cdda76827506c4273928639540e024107e8ddd91.webp region 40,420,1200,162
Location: .context/reviews/evidence/blobs/f933c737e52d723849a81483cdda76827506c4273928639540e024107e8ddd91.webp region 40,420,1200,162
Rule: The brief explicitly requires not-evaluated when Visual Verification cells contain invalid status “captured”.
Conclusion: The supplied image shows the setting, default 10000 and readable help, but the required config / REVIEWER_JUDGE_WEEKLY_SPEND_CEILING row (default, help text) verification cells at 1024, 1440 and 1920 pixels contain “captured”, preventing a passing render verdict.
Guidance: Evaluate the row at 1024, 1440 and 1920 pixels and replace each “captured” cell with its observed status: ok, clipped, hidden, overlap or unreachable; then resubmit for review.

## Counter-search
Searched: The supplied screenshot containing the spend ceiling row for missing default, truncated help or inconsistent alignment.
Found: The row visibly shows default 10000, identifies the weekly USD ceiling for fw reviewer judge, and says reaching it degrades the rung one step and records the degradation in the verdict; this does not resolve the explicitly invalid verification cells.

## Change-my-mind
Valid observed verification statuses for the named row at all three configured widths, supported by the corresponding screenshots, would permit a substantive render verdict.
===END===
```
