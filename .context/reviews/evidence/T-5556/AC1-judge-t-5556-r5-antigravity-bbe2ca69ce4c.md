# Reviewer evidence — T-5556 AC#1

- dispatch: `judge-t-5556-r5-antigravity-bbe2ca69ce4c`
- worker kind: `antigravity` (vendor `google`, model `worker default`)
- seat: `antigravity`
- reviewed revision: `c1e17a5e4cf46bd89c975827d65f7ba25a795680`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `538221439da29c0d831c552b982cd9464124f15ca63c18295e7e3bda38edfeff`
- result.md sha256: `2329cb68d10dd9c63697d409812587676c9308e1df27a55119ae172ffcf75a6a`

## The worker's verdict block

```
## AC1 Dark-mode verdict pills and green buttons on the approvals page read clearly in your palette
Vote: green
Evidence: "--wt-success-solid: #047857; --wt-danger-solid: #b91c1c; --wt-info-solid: #0369a1; --wt-muted-solid: #64748b; --wt-on-solid: #ffffff;"
Location: web/static/css/foundations.css:38
Evidence: "--wt-success-solid: #3f6b3e; --wt-danger-solid: #9a3f2f; --wt-info-solid: #2f5f74; --wt-muted-solid: #7a7163; --wt-on-solid: #ffffff;"
Location: web/static/css/foundations.css:46
Evidence: "--wt-success-solid: #446b2a; --wt-danger-solid: #a44a2d; --wt-info-solid: #36647a; --wt-muted-solid: #6b685e; --wt-on-solid: #ffffff;"
Location: web/static/css/foundations.css:54
Evidence: "--wt-success-solid: #0b7343; --wt-danger-solid: #b42828; --wt-info-solid: #1f4ed8; --wt-muted-solid: #6b6b6b; --wt-on-solid: #ffffff;"
Location: web/static/css/foundations.css:62
Evidence: "--wt-success-solid: #46702c; --wt-danger-solid: #a8442e; --wt-info-solid: #3a6a82; --wt-muted-solid: #7a7160; --wt-on-solid: #ffffff;"
Location: web/static/css/foundations.css:70
Evidence: "--wt-success-solid: #166534; --wt-danger-solid: #b91c1c; --wt-info-solid: #0e7490; --wt-muted-solid: #5a6270; --wt-on-solid: #ffffff;"
Location: web/static/css/foundations.css:80
Evidence: "background: var(--wt-success-solid);"
Location: web/templates/approvals.html:72
Evidence: "color: var(--wt-on-solid);"
Location: web/templates/approvals.html:74
Evidence: "margin:0; background: var(--wt-success-solid); color: var(--wt-on-solid); padding: 0.2rem 0.6rem; border: 0; font-size:0.78rem;"
Location: web/templates/_approvals_content.html:469
Evidence: "margin:0; background: var(--wt-danger-solid); color: var(--wt-on-solid); padding: 0.2rem 0.6rem; border: 0; font-size:0.78rem;"
Location: web/templates/_approvals_content.html:478
Evidence: "background:var(--wt-success-solid); border-color:var(--wt-success-solid); color:var(--wt-on-solid);"
Location: web/templates/_approvals_content.html:646
Evidence: "{% if _v == 'GO' %}background:var(--wt-success-solid); color:var(--wt-on-solid);"
Location: web/templates/_approvals_content.html:792
Evidence: "{% elif _v == 'NO-GO' %}background:var(--wt-danger-solid); color:var(--wt-on-solid);"
Location: web/templates/_approvals_content.html:794
Evidence: "{% else %}background:var(--wt-muted-solid); color:var(--wt-on-solid);{% endif %}"
Location: web/templates/_approvals_content.html:796
Evidence: "{% if _bad %}background:var(--wt-danger-solid); color:var(--wt-on-solid);{% else %}background:var(--wt-success-solid); color:var(--wt-on-solid);{% endif %}"
Location: web/templates/_approvals_content.html:804
Evidence: image: .context/working/judge-evidence/T-5556/01-settings-appearance-palette-slate-mode-light.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/01-settings-appearance-palette-slate-mode-light.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/02-approvals-palette-slate-mode-light.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/02-approvals-palette-slate-mode-light.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/03-settings-appearance-palette-slate-mode-dark.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/03-settings-appearance-palette-slate-mode-dark.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/04-approvals-palette-slate-mode-dark.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/04-approvals-palette-slate-mode-dark.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/05-settings-appearance-palette-linen-mode-light.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/05-settings-appearance-palette-linen-mode-light.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/06-approvals-palette-linen-mode-light.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/06-approvals-palette-linen-mode-light.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/07-settings-appearance-palette-linen-mode-dark.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/07-settings-appearance-palette-linen-mode-dark.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/08-approvals-palette-linen-mode-dark.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/08-approvals-palette-linen-mode-dark.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/09-settings-appearance-palette-stone-mode-light.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/09-settings-appearance-palette-stone-mode-light.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/10-approvals-palette-stone-mode-light.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/10-approvals-palette-stone-mode-light.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/11-settings-appearance-palette-stone-mode-dark.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/11-settings-appearance-palette-stone-mode-dark.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/12-approvals-palette-stone-mode-dark.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/12-approvals-palette-stone-mode-dark.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/13-settings-appearance-palette-paper-mode-light.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/13-settings-appearance-palette-paper-mode-light.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/14-approvals-palette-paper-mode-light.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/14-approvals-palette-paper-mode-light.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/15-settings-appearance-palette-paper-mode-dark.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/15-settings-appearance-palette-paper-mode-dark.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/16-approvals-palette-paper-mode-dark.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/16-approvals-palette-paper-mode-dark.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/17-settings-appearance-palette-bone-mode-light.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/17-settings-appearance-palette-bone-mode-light.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/18-approvals-palette-bone-mode-light.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/18-approvals-palette-bone-mode-light.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/19-settings-appearance-palette-bone-mode-dark.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/19-settings-appearance-palette-bone-mode-dark.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/20-approvals-palette-bone-mode-dark.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/20-approvals-palette-bone-mode-dark.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/21-settings-appearance-palette-console-mode-light.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/21-settings-appearance-palette-console-mode-light.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/22-approvals-palette-console-mode-light.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/22-approvals-palette-console-mode-light.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/23-settings-appearance-palette-console-mode-dark.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/23-settings-appearance-palette-console-mode-dark.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/24-approvals-palette-console-mode-dark.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/24-approvals-palette-console-mode-dark.png selector .verdict-badge
Evidence: image: .context/visual/T-5556/pills-slate-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-slate-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-slate-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-slate-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-slate-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-slate-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-linen-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-linen-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-linen-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-linen-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-linen-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-linen-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-stone-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-stone-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-stone-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-stone-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-stone-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-stone-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-paper-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-paper-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-paper-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-paper-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-paper-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-paper-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-bone-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-bone-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-bone-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-bone-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-bone-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-bone-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-console-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-console-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-console-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-console-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-console-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-console-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/bvp-slate-dark@1024.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-slate-dark@1024.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-slate-dark@1440.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-slate-dark@1440.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-slate-dark@1920.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-slate-dark@1920.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-linen-dark@1024.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-linen-dark@1024.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-linen-dark@1440.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-linen-dark@1440.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-linen-dark@1920.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-linen-dark@1920.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-stone-dark@1024.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-stone-dark@1024.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-stone-dark@1440.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-stone-dark@1440.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-stone-dark@1920.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-stone-dark@1920.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-paper-dark@1024.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-paper-dark@1024.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-paper-dark@1440.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-paper-dark@1440.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-paper-dark@1920.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-paper-dark@1920.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-bone-dark@1024.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-bone-dark@1024.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-bone-dark@1440.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-bone-dark@1440.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-bone-dark@1920.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-bone-dark@1920.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-console-dark@1024.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-console-dark@1024.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-console-dark@1440.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-console-dark@1440.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-console-dark@1920.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-console-dark@1920.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/batch-slate-dark@1024.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-slate-dark@1024.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-slate-dark@1440.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-slate-dark@1440.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-slate-dark@1920.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-slate-dark@1920.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-linen-dark@1024.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-linen-dark@1024.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-linen-dark@1440.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-linen-dark@1440.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-linen-dark@1920.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-linen-dark@1920.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-stone-dark@1024.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-stone-dark@1024.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-stone-dark@1440.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-stone-dark@1440.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-stone-dark@1920.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-stone-dark@1920.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-paper-dark@1024.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-paper-dark@1024.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-paper-dark@1440.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-paper-dark@1440.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-paper-dark@1920.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-paper-dark@1920.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-bone-dark@1024.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-bone-dark@1024.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-bone-dark@1440.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-bone-dark@1440.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-bone-dark@1920.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-bone-dark@1920.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-console-dark@1024.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-console-dark@1024.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-console-dark@1440.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-console-dark@1440.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-console-dark@1920.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-console-dark@1920.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/unknown-slate-dark@1024.png selector .verdict-badge[data-verdict="?"]
Location: .context/visual/T-5556/unknown-slate-dark@1024.png selector .verdict-badge[data-verdict="?"]
Evidence: image: .context/visual/T-5556/unknown-slate-dark@1440.png selector .verdict-badge[data-verdict="?"]
Location: .context/visual/T-5556/unknown-slate-dark@1440.png selector .verdict-badge[data-verdict="?"]
Evidence: image: .context/visual/T-5556/unknown-slate-dark@1920.png selector .verdict-badge[data-verdict="?"]
Location: .context/visual/T-5556/unknown-slate-dark@1920.png selector .verdict-badge[data-verdict="?"]
Evidence: image: .context/visual/T-5556/unknown-console-dark@1024.png selector .verdict-badge[data-verdict="?"]
Location: .context/visual/T-5556/unknown-console-dark@1024.png selector .verdict-badge[data-verdict="?"]
Evidence: image: .context/visual/T-5556/unknown-console-dark@1440.png selector .verdict-badge[data-verdict="?"]
Location: .context/visual/T-5556/unknown-console-dark@1440.png selector .verdict-badge[data-verdict="?"]
Evidence: image: .context/visual/T-5556/unknown-console-dark@1920.png selector .verdict-badge[data-verdict="?"]
Location: .context/visual/T-5556/unknown-console-dark@1920.png selector .verdict-badge[data-verdict="?"]
Rule: criterion: "Each pill and button is a dark solid fill with white text that reads without effort; GO/PASS still read as green, NO-GO/FAIL as red, `?` as grey"
Conclusion: Cannot reproduce live browser or pytest execution in this read-only seat, but every inspected dark-mode crop across all six palettes and all three widths (1024, 1440, 1920 px), every full-page light/dark capture, and the `--wt-*-solid` token definitions in foundations.css (all >= 4.76:1 against `#ffffff` and left unchanged by the dark-mode rules) show legible dark solid fills with crisp white text and preserved green/red/grey semantics with no clipping or overlap.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-5556
reviewer: antigravity
round: 1
vote: green
failed: []

## AC1 Dark-mode verdict pills and green buttons on the approvals page read clearly in your palette
Vote: green
Evidence: "--wt-success-solid: #047857; --wt-danger-solid: #b91c1c; --wt-info-solid: #0369a1; --wt-muted-solid: #64748b; --wt-on-solid: #ffffff;"
Location: web/static/css/foundations.css:38
Evidence: "--wt-success-solid: #3f6b3e; --wt-danger-solid: #9a3f2f; --wt-info-solid: #2f5f74; --wt-muted-solid: #7a7163; --wt-on-solid: #ffffff;"
Location: web/static/css/foundations.css:46
Evidence: "--wt-success-solid: #446b2a; --wt-danger-solid: #a44a2d; --wt-info-solid: #36647a; --wt-muted-solid: #6b685e; --wt-on-solid: #ffffff;"
Location: web/static/css/foundations.css:54
Evidence: "--wt-success-solid: #0b7343; --wt-danger-solid: #b42828; --wt-info-solid: #1f4ed8; --wt-muted-solid: #6b6b6b; --wt-on-solid: #ffffff;"
Location: web/static/css/foundations.css:62
Evidence: "--wt-success-solid: #46702c; --wt-danger-solid: #a8442e; --wt-info-solid: #3a6a82; --wt-muted-solid: #7a7160; --wt-on-solid: #ffffff;"
Location: web/static/css/foundations.css:70
Evidence: "--wt-success-solid: #166534; --wt-danger-solid: #b91c1c; --wt-info-solid: #0e7490; --wt-muted-solid: #5a6270; --wt-on-solid: #ffffff;"
Location: web/static/css/foundations.css:80
Evidence: "background: var(--wt-success-solid);"
Location: web/templates/approvals.html:72
Evidence: "color: var(--wt-on-solid);"
Location: web/templates/approvals.html:74
Evidence: "margin:0; background: var(--wt-success-solid); color: var(--wt-on-solid); padding: 0.2rem 0.6rem; border: 0; font-size:0.78rem;"
Location: web/templates/_approvals_content.html:469
Evidence: "margin:0; background: var(--wt-danger-solid); color: var(--wt-on-solid); padding: 0.2rem 0.6rem; border: 0; font-size:0.78rem;"
Location: web/templates/_approvals_content.html:478
Evidence: "background:var(--wt-success-solid); border-color:var(--wt-success-solid); color:var(--wt-on-solid);"
Location: web/templates/_approvals_content.html:646
Evidence: "{% if _v == 'GO' %}background:var(--wt-success-solid); color:var(--wt-on-solid);"
Location: web/templates/_approvals_content.html:792
Evidence: "{% elif _v == 'NO-GO' %}background:var(--wt-danger-solid); color:var(--wt-on-solid);"
Location: web/templates/_approvals_content.html:794
Evidence: "{% else %}background:var(--wt-muted-solid); color:var(--wt-on-solid);{% endif %}"
Location: web/templates/_approvals_content.html:796
Evidence: "{% if _bad %}background:var(--wt-danger-solid); color:var(--wt-on-solid);{% else %}background:var(--wt-success-solid); color:var(--wt-on-solid);{% endif %}"
Location: web/templates/_approvals_content.html:804
Evidence: image: .context/working/judge-evidence/T-5556/01-settings-appearance-palette-slate-mode-light.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/01-settings-appearance-palette-slate-mode-light.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/02-approvals-palette-slate-mode-light.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/02-approvals-palette-slate-mode-light.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/03-settings-appearance-palette-slate-mode-dark.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/03-settings-appearance-palette-slate-mode-dark.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/04-approvals-palette-slate-mode-dark.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/04-approvals-palette-slate-mode-dark.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/05-settings-appearance-palette-linen-mode-light.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/05-settings-appearance-palette-linen-mode-light.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/06-approvals-palette-linen-mode-light.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/06-approvals-palette-linen-mode-light.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/07-settings-appearance-palette-linen-mode-dark.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/07-settings-appearance-palette-linen-mode-dark.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/08-approvals-palette-linen-mode-dark.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/08-approvals-palette-linen-mode-dark.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/09-settings-appearance-palette-stone-mode-light.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/09-settings-appearance-palette-stone-mode-light.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/10-approvals-palette-stone-mode-light.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/10-approvals-palette-stone-mode-light.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/11-settings-appearance-palette-stone-mode-dark.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/11-settings-appearance-palette-stone-mode-dark.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/12-approvals-palette-stone-mode-dark.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/12-approvals-palette-stone-mode-dark.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/13-settings-appearance-palette-paper-mode-light.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/13-settings-appearance-palette-paper-mode-light.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/14-approvals-palette-paper-mode-light.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/14-approvals-palette-paper-mode-light.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/15-settings-appearance-palette-paper-mode-dark.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/15-settings-appearance-palette-paper-mode-dark.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/16-approvals-palette-paper-mode-dark.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/16-approvals-palette-paper-mode-dark.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/17-settings-appearance-palette-bone-mode-light.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/17-settings-appearance-palette-bone-mode-light.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/18-approvals-palette-bone-mode-light.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/18-approvals-palette-bone-mode-light.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/19-settings-appearance-palette-bone-mode-dark.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/19-settings-appearance-palette-bone-mode-dark.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/20-approvals-palette-bone-mode-dark.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/20-approvals-palette-bone-mode-dark.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/21-settings-appearance-palette-console-mode-light.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/21-settings-appearance-palette-console-mode-light.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/22-approvals-palette-console-mode-light.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/22-approvals-palette-console-mode-light.png selector .verdict-badge
Evidence: image: .context/working/judge-evidence/T-5556/23-settings-appearance-palette-console-mode-dark.png selector #wt-mode
Location: .context/working/judge-evidence/T-5556/23-settings-appearance-palette-console-mode-dark.png selector #wt-mode
Evidence: image: .context/working/judge-evidence/T-5556/24-approvals-palette-console-mode-dark.png selector .verdict-badge
Location: .context/working/judge-evidence/T-5556/24-approvals-palette-console-mode-dark.png selector .verdict-badge
Evidence: image: .context/visual/T-5556/pills-slate-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-slate-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-slate-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-slate-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-slate-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-slate-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-linen-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-linen-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-linen-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-linen-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-linen-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-linen-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-stone-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-stone-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-stone-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-stone-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-stone-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-stone-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-paper-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-paper-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-paper-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-paper-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-paper-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-paper-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-bone-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-bone-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-bone-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-bone-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-bone-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-bone-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-console-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-console-dark@1024.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-console-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-console-dark@1440.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/pills-console-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Location: .context/visual/T-5556/pills-console-dark@1920.png selector .verdict-badge[data-verdict="GO"]
Evidence: image: .context/visual/T-5556/bvp-slate-dark@1024.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-slate-dark@1024.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-slate-dark@1440.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-slate-dark@1440.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-slate-dark@1920.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-slate-dark@1920.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-linen-dark@1024.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-linen-dark@1024.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-linen-dark@1440.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-linen-dark@1440.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-linen-dark@1920.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-linen-dark@1920.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-stone-dark@1024.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-stone-dark@1024.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-stone-dark@1440.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-stone-dark@1440.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-stone-dark@1920.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-stone-dark@1920.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-paper-dark@1024.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-paper-dark@1024.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-paper-dark@1440.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-paper-dark@1440.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-paper-dark@1920.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-paper-dark@1920.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-bone-dark@1024.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-bone-dark@1024.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-bone-dark@1440.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-bone-dark@1440.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-bone-dark@1920.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-bone-dark@1920.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-console-dark@1024.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-console-dark@1024.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-console-dark@1440.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-console-dark@1440.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/bvp-console-dark@1920.png selector .approval-card.bvp-proposal
Location: .context/visual/T-5556/bvp-console-dark@1920.png selector .approval-card.bvp-proposal
Evidence: image: .context/visual/T-5556/batch-slate-dark@1024.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-slate-dark@1024.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-slate-dark@1440.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-slate-dark@1440.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-slate-dark@1920.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-slate-dark@1920.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-linen-dark@1024.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-linen-dark@1024.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-linen-dark@1440.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-linen-dark@1440.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-linen-dark@1920.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-linen-dark@1920.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-stone-dark@1024.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-stone-dark@1024.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-stone-dark@1440.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-stone-dark@1440.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-stone-dark@1920.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-stone-dark@1920.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-paper-dark@1024.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-paper-dark@1024.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-paper-dark@1440.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-paper-dark@1440.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-paper-dark@1920.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-paper-dark@1920.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-bone-dark@1024.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-bone-dark@1024.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-bone-dark@1440.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-bone-dark@1440.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-bone-dark@1920.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-bone-dark@1920.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-console-dark@1024.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-console-dark@1024.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-console-dark@1440.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-console-dark@1440.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/batch-console-dark@1920.png selector #batch-complete-result
Location: .context/visual/T-5556/batch-console-dark@1920.png selector #batch-complete-result
Evidence: image: .context/visual/T-5556/unknown-slate-dark@1024.png selector .verdict-badge[data-verdict="?"]
Location: .context/visual/T-5556/unknown-slate-dark@1024.png selector .verdict-badge[data-verdict="?"]
Evidence: image: .context/visual/T-5556/unknown-slate-dark@1440.png selector .verdict-badge[data-verdict="?"]
Location: .context/visual/T-5556/unknown-slate-dark@1440.png selector .verdict-badge[data-verdict="?"]
Evidence: image: .context/visual/T-5556/unknown-slate-dark@1920.png selector .verdict-badge[data-verdict="?"]
Location: .context/visual/T-5556/unknown-slate-dark@1920.png selector .verdict-badge[data-verdict="?"]
Evidence: image: .context/visual/T-5556/unknown-console-dark@1024.png selector .verdict-badge[data-verdict="?"]
Location: .context/visual/T-5556/unknown-console-dark@1024.png selector .verdict-badge[data-verdict="?"]
Evidence: image: .context/visual/T-5556/unknown-console-dark@1440.png selector .verdict-badge[data-verdict="?"]
Location: .context/visual/T-5556/unknown-console-dark@1440.png selector .verdict-badge[data-verdict="?"]
Evidence: image: .context/visual/T-5556/unknown-console-dark@1920.png selector .verdict-badge[data-verdict="?"]
Location: .context/visual/T-5556/unknown-console-dark@1920.png selector .verdict-badge[data-verdict="?"]
Rule: criterion: "Each pill and button is a dark solid fill with white text that reads without effort; GO/PASS still read as green, NO-GO/FAIL as red, `?` as grey"
Conclusion: Cannot reproduce live browser or pytest execution in this read-only seat, but every inspected dark-mode crop across all six palettes and all three widths (1024, 1440, 1920 px), every full-page light/dark capture, and the `--wt-*-solid` token definitions in foundations.css (all >= 4.76:1 against `#ffffff` and left unchanged by the dark-mode rules) show legible dark solid fills with crisp white text and preserved green/red/grey semantics with no clipping or overlap.

## Counter-search
Searched: all 24 rendered light/dark screenshots, all 60 dark-mode crops across slate/linen/stone/paper/bone/console at 1024/1440/1920 px, dark-mode overrides in web/static/css/foundations.css:85-123, every inline style and class in web/templates/approvals.html and web/templates/_approvals_content.html, and tests/unit/test_approvals_state_contrast.py for any remaining `--wt-*-text` or `--wt-muted` fills under white text, low contrast (<4.5:1), clipping, overlap, or colour-role regression.
Found: no dark-mode override resets any `--wt-*-solid` or `--wt-on-solid` token; every GO/R:PASS/Approve/Complete-N-Ready-Tasks control uses `--wt-success-solid` (5.48:1–7.13:1), every NO-GO/R:FAIL/R:CONCERN/Reject control uses `--wt-danger-solid` (5.84:1–6.71:1), and every `?` pill uses `--wt-muted-solid` (4.76:1–6.15:1) over `#ffffff` ink; note that the overflow `<summary>` bar at _approvals_content.html:774 still uses `color:#fff; background:var(--wt-accent)` (bright green `#22c55e` in console dark), which is outside Criterion 1's named verdict pills, BVP buttons, and batch-complete button, and `unknown-*-dark` crops were only captured for slate and console while the other four palettes are verified via their full-page dark `/approvals` renders and foundations.css token math.

## Change-my-mind
A dark-mode screenshot or foundations.css rule in which any GO, R:PASS, NO-GO, R:FAIL, `?` verdict pill, BVP Approve/Reject button, or "Complete N Ready Tasks" button renders with a bright fill (<4.5:1 against white text), loses its green/red/grey hue, or clips/overlaps at 1024, 1440, or 1920 px.
===END===

Summary: 1 green, 0 amber, 0 red, 0 escalate, 0 not-evaluated
```
