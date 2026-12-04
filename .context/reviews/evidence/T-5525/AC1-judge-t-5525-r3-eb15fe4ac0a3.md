===VERDICT===
format: verdict/1
task: T-5525
reviewer: reviewer-judge-t-5525-r3-eb15fe4ac0a3:reviewer
round: 1
vote: amber
failed: [1]

## AC1 Approvals page reads cleanly in every palette
Vote: amber
Evidence: image: .context/reviews/evidence/T-5525/02-approvals-palette-slate-mode-light-judge-t-5525-r3-eb15fe4ac0a3.png region 40,440,1200,105
Location: .context/reviews/evidence/T-5525/02-approvals-palette-slate-mode-light-judge-t-5525-r3-eb15fe4ac0a3.png region 40,440,1200,105
Evidence: image: .context/reviews/evidence/T-5525/24-approvals-palette-console-mode-dark-judge-t-5525-r3-eb15fe4ac0a3.png region 40,440,1200,105
Location: .context/reviews/evidence/T-5525/24-approvals-palette-console-mode-dark-judge-t-5525-r3-eb15fe4ac0a3.png region 40,440,1200,105
Evidence: image: .context/reviews/evidence/T-5525/pending-card@1440-judge-t-5525-r3-eb15fe4ac0a3.png region 138,230,1164,36
Location: .context/reviews/evidence/T-5525/pending-card@1440-judge-t-5525-r3-eb15fe4ac0a3.png region 138,230,1164,36
Evidence: "0 Tier 0 · 40 GO/NO-GO"
Location: .context/reviews/evidence/T-5525/02-approvals-palette-slate-mode-light-judge-t-5525-r3-eb15fe4ac0a3.png region 60,515,150,18
Rule: criterion: "All of that text reads without effort in every palette; Approve is a solid green button with white text, Reject a red outlined button; console dark mode looks as before."
Conclusion: The PENDING badges and summary-bar numbers read clearly in all six light palettes and console dark keeps its green-on-dark look, but the Approve and Reject buttons appear only in the fw ux shots crop (stone palette), because the judge captures had 0 pending Tier 0 cards, so the button half of the criterion is unseen in slate, linen, paper, bone and console.
Guidance: Capture one pending Tier 0 approval card (.approval-card.pending) in slate, linen, paper, bone and console in light mode, and in console in dark mode, for example by running fw ux shots with a pending Tier 0 request present under each palette. Then re-review the Approve and Reject buttons. The badge and stat-number parts already pass on the current captures.

## Counter-search
Searched: all 12 approvals captures (light and dark, 16,000 px each), scanned by pixel for any solid green button row; measured contrast of the stat numbers and PENDING badges in each capture; viewed all six fw ux shots crops
Found: no Approve or Reject button in any judge capture (the scan found only a one-pixel border line at y=3850 in console); light-mode stat numbers measure 4.6:1 to 6.7:1 and badges 4.35:1 to 6.0:1; console dark measures 8.2:1 to 12.9:1 in green and cyan on near-black; the stone crop shows a solid green #446b2a Approve button with white text beside a red #a44a2d outlined Reject button

## Change-my-mind
Captures of a pending Tier 0 card in slate, linen, paper, bone and console light, and in console dark, each showing a solid green Approve button with readable white text next to a red outlined Reject button.
===END===
Notes (outside the criterion's literal scope; for the operator's information):
- Dark mode in slate, linen, stone, paper and bone (not asked by the criterion, which names only console dark): some summary-bar numbers measure below 3:1 against their card (stone dark 2.66, paper dark 2.75, slate dark WAITING/VERIFICATIONS 2.88, bone dark 3.0, linen dark 3.21). They look dim in the montage. Consider a follow-up.
- Paper light PENDING badge: the most contrasting pixel measures about 4.35:1 against the badge fill. It reads fine by eye but sits just under 4.5:1.
- The settings/appearance captures highlight the Stone swatch whatever the palette applied (the page colours do change). This does not bear on this criterion.
- cannot reproduce: I did not re-run the app. Judged on the supplied images only.
