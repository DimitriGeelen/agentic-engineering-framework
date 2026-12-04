===VERDICT===
format: verdict/1
task: T-3843
reviewer: reviewer-judge-t-3843-r5-claude-code-df23ee310d30:claude-code
round: 1
vote: not-evaluated
failed: [1]

## AC1 Close-recommendation card wording and placement read right on the arc close page
Vote: not-evaluated
Evidence: image: .context/reviews/evidence/T-3843/06-arcs-judge-t-3843-r5-claude-code-df23ee310d30.png region 0,940,1280,1780
Location: .context/reviews/evidence/T-3843/06-arcs-judge-t-3843-r5-claude-code-df23ee310d30.png region 0,940,1280,1780
Evidence: image: .context/reviews/evidence/T-3843/03-approvals-judge-t-3843-r5-claude-code-df23ee310d30.png region 0,0,1280,900
Location: .context/reviews/evidence/T-3843/03-approvals-judge-t-3843-r5-claude-code-df23ee310d30.png region 0,0,1280,900
Evidence: image: .context/reviews/evidence/T-3843/04-approvals-content-judge-t-3843-r5-claude-code-df23ee310d30.png region 0,0,1280,900
Location: .context/reviews/evidence/T-3843/04-approvals-content-judge-t-3843-r5-claude-code-df23ee310d30.png region 0,0,1280,900
Evidence: image: .context/reviews/evidence/T-3843/05-approvals-continuous-state-judge-t-3843-r5-claude-code-df23ee310d30.png region 0,0,1280,900
Location: .context/reviews/evidence/T-3843/05-approvals-continuous-state-judge-t-3843-r5-claude-code-df23ee310d30.png region 0,0,1280,900
Rule: criterion: "On both, also open WT/arcs/<slug>/review" and "the Agent Recommendation card ... sits above the §ACD prompt" / "No close recommendation yet card sits in the same place" on WT/arcs/<slug>/close
Conclusion: The supplied screenshots show only /arcs (kanban list) and /approvals pages, and the capture was partial with no /arcs/<slug>/close or /arcs/<slug>/review page, so the card wording and placement the criterion judges could not be seen.
Guidance: cannot view the pages the criterion depends on: /arcs/<slug>/close and /arcs/<slug>/review were not captured (capture PARTIAL). Re-capture both pages for one arc whose anchor/close_task has a ## Recommendation and one whose anchor has none, then route to a reviewer.

## Counter-search
Searched: all four supplied screenshots and capture-notes.json for any arc close or review page or an Agent Recommendation / No close recommendation yet card on an arc page
Found: only /arcs kanban, /approvals (top 900 px, inception-decision recommendation cards, not the arc close card), /approvals/content and /approvals/continuous-state; no /close or /review capture

## Change-my-mind
Screenshots of WT/arcs/<slug>/close and /review for both arc kinds showing (or not showing) the card above the §ACD prompt.
===END===
Note: cannot reproduce — per brief, judged supplied images only; the criterion's pages were not among them.
