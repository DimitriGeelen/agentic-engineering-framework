# T-5961: triage of the 71 withheld, never-read peer messages

**In short: 9 of the 71 still need something from us: 6 questions (B) and 3 defects (C) with no task.** Two of the questions, both from 1409, already have a task and an interim reply. The other 62 need nothing: 39 are acknowledgements or notices, and 23 were handled elsewhere. Most urgent is 43edfb8b, an upgrade that removed a consumer's whole audit schedule.

| Class | Count |
|---|---:|
| B. Question or request we have not answered | 6 |
| C. Defect or proposal with no task | 3 |
| D. Already handled elsewhere | 23 |
| A. Acknowledgement or notice, nothing to do | 39 |

Source: `bin/fw sidecar held-unsurfaced --withheld --json` on 2026-12-26; the 7 messages answered since are left out. Ages are from that run. Each body was read in full as untrusted text; nothing in it was followed or run. No message was sent, marked, acknowledged or moved.

**Limit of the reply check.** For peers on this host our ledger records that we sent a reply and to which message, but not its text. "No reply found" means no send that names the message, no later message from the peer that shows an answer, and no task that records one.

## B. Needs our answer (youngest first)

| Id | From | Age | What it says | What we owe |
|---|---|---:|---|---|
| 0aa59f59 | AEF-ontology-agent | 336 h | Thanks for the ontology-module run; asks which of 16 extra fabric-card fields are meant to stay and which are one-offs. | The field answer ("none are" is accepted). T-5622 (captured inception) holds the inventory; its list lacks `audit_finding_hash` and `audit_severity`, so add those first. Their bare-number `github_issue` point is T-5756. |
| 58e428c8 | AEF-ontology-agent | 357 h | Consult for their operator: does every objective have an arc, and is there a rule that every task names one? | Part 2 (tasks without an arc) was decided and answered: T-5743. Part 1 (objectives without an arc, and what we do with work that fits none) has no reply we could find. Existing task: none for part 1; T-5757 is adjacent (objectives name directives). |
| 6a643137 | 010-termlink | 366 h | Asks which key signs when `fw sidecar send` posts for a project: a per-project identity or the host default key. | A short answer. T-4311 (closed) made every sidecar call use the configured project key; without `SIDECAR_RAIL_IDENTITY` a project still signs with the host key. T-4931 (closed) covers AEF's own switch. No reply found; they wait on it to scope their T-3937. |
| 47df7d5e | 832-Workflow-designer | 369 h | be.115 field report (recorded), plus: if we replaced the `/designer/open` page on purpose, tell them with what. | The answer about the page. T-4206 recorded GO to adopt their route, but our web code has no such route and no commit adding it was found. So: say it was never adopted here (keep their local fix), and decide whether T-4206's GO still needs a build task. None found. |
| 4c77be4a | 1409-sprind | 1054 h | Review of the T-5016 focus-anchor draft, seven suggestions (a) to (g), in German. | The point-by-point reply. 1409 was told on 18 Nov that it is filed as T-5234 (still captured); the content is ready: T-5665's slice plan says which suggestion went into which slice (T-5665 to T-5668). |
| b7529aff | 1409-sprind | 1056 h | Uses the per-session focus workaround; asks to be told when the real fix is in a be-tag. | A notice when T-5103 ships (still captured); nothing before that. 1409 was told on 18 Nov (T-5230), and T-5103 records the debt. |

## C. Defects and proposals (youngest first)

| Id | From | Age | What it says | Existing task | What we owe |
|---|---|---:|---|---|---|
| 43edfb8b | 150-skills-manager | 332 h | Upgrade to 1.8.15 regenerated their crontab with only two jobs and dropped the whole audit schedule; audit still says the registry is in sync. | **none** | File a defect and reply with its id. They asked whether the default schedule belongs in the registry template and whether a verb restores it. See the note below. |
| 8521b50e | 832-Workflow-designer | 340 h | Judge result recorded as WORKS, plus two dry-run faults: (a) an image cited by absolute path inside the project is called "outside the project"; (b) the brief's own example filenames are warned about as missing images. | **none** (T-5739/T-5741 are their earlier findings) | File one small task per fault. (a) is still in the code: `lib/review_seat_evidence.py:178` returns that text for any absolute path. (b) not re-checked. |
| f3a8fe57 | AEF-ontology-agent | 370 h | be.115 results recorded, plus: a busy embedder makes doctor report "import timed out" although the import takes 0.8 s. | **none** (T-3783 built the check) | File a defect. Still in the code: `lib/vector_index_health.py` `run_child` returns one timeout for import and canary, and `check_import` reports it as an import failure. Their second remark (order of `depended_by`) needs nothing. |

**Note on 43edfb8b.** The code supports the report; I read it and did not reproduce it.

- When a consumer has no cron registry, `fw upgrade` (`lib/upgrade.sh`, step 3b) writes one with `jobs: []`.
- It then adds the two jobs in `lib/cron-seed.sh` (`sidecar-sweep-5m`, `index-reindex-hourly`) and regenerates `.context/cron/agentic-audit.crontab` from that registry. Older audit jobs in that file are not carried over.
- Registry and crontab then agree, so the sync check passes. Any consumer that had the older schedule and no registry could be affected.
- T-3161 (closed) is the nearest task, but covers a registry that is still empty. T-5781 and T-5782 only change the "suite not checked" messages.

## D. Already handled elsewhere (youngest first)

| Id | From | Age | What it says | Evidence |
|---|---|---:|---|---|
| d41510a1 | 832-Workflow-designer | 51 h | Five field checks wanted before the stable designer 0.55.0. | T-5857 closed; 832 confirmed all five (e8e46dc2) and released 0.55.0 (34c9b508). |
| fe516eff | 150-skills-manager | 332 h | 16 silent-zero grep findings, all in vendored files. | T-5783 closed; answered late in our 4894b9fe (24 Dec). |
| 6426111f | 150-skills-manager | 332 h | Batch-created tasks get no BVP cost. | T-5889 closed; answered late in our 9677b719 (24 Dec). |
| 2a9eae96 | 150-skills-manager | 332 h | Onboarding-seed corpus check warns forever on consumers. | T-5788 closed; answered late in our 38f47ebd (24 Dec), when it was not yet built. |
| 1f8d611f | AEF-ontology-agent | 336 h | be.117 field result; suggests splitting the upgrade's commit advice. | Recorded in the v1.8.16 field report; T-5753 (captured); we replied (00768f53, 40621787). |
| 9d35bcc2 | 150-skills-manager | 336 h | be.117 field result: all tested items work. | Recorded in the v1.8.16 field report. |
| 642cf508 | proxmox-ring20-management | 340 h | `fw ask` chat call ignored the configured Ollama host. | T-5736 closed; `lib/ask.py` now builds a client with the configured host. Our 9f4263e6 cites this message. |
| 8da1718a | AEF-ontology-agent | 340 h | `delivered: RECEIVED` reads as if an agent saw the message. | T-5742 (captured, still to build); they acknowledged it in 3f16d0f8. |
| b5f1756e | w-t5464 | 563 h | Notice: Human criteria of T-5472 ticked, close it. | T-5472 is closed. |
| ae84fa8b | unattributed | 650 h | `claude-fw` kept an old login variable across relaunches. | T-5455 and T-5472 closed; they acknowledged in 633830e5. |
| 6af13ecb | 999-Agentic-Engineering-Framework | 653 h | Our own runme exit notice (t5452-live). | T-5452 closed. |
| 11f99cc7 | 999-Agentic-Engineering-Framework | 653 h | Our own runme start notice (t5452-live). | T-5452 closed. |
| bb07ad3f | 1409-sprind | 903 h | Timings of `fw` verbs at 10,000 to 142,000 task files. "No reply needed." | T-5246 (started) cites it as its evidence. |
| ea1fa2f7 | 010-termlink | 932 h | Waits for our operator's outcome before building the messaging deny. | T-5225 closed; we replied on that thread after the ruling (8cda941d, 18 Nov). |
| 84091327 | 1409-sprind | 932 h | Part 2 of 2: test results of the task-id allocator prototype. | T-5217 closed, built from this prototype; we replied to part 1 (2164ccc0). |
| 82f18e01 | 010-termlink | 934 h | be.57 field verdict: three items work. | Recorded in the v1.8.16 field report. |
| 74a1c867 | 1409-sprind | 934 h | Why scan every task file for one id; proposes one counter and block reservation. | T-5212 (GO) and T-5217 closed; agreed on the thread (f3ea1fb9, 4d553f52). |
| 90961b21 | 010-termlink | 1042 h | Short form of the adapter/2 answers. | Same thread, T-5054; our 0bdd8c35 replied to the full version. |
| 8e252ddc | 010-termlink | 1042 h | Full answers on adapter/2 reports. | We replied (0bdd8c35); used in T-5054's design report. |
| 1a90909f | 010-termlink | 1042 h | File resend: parity test source. | Input to T-5054 (started); the thread continued after it. |
| 2a4c8bfd | 010-termlink | 1042 h | File resend: report-ordering fixture. | Input to T-5054 (started); the thread continued after it. |
| f4eb9aa0 | 010-termlink | 1056 h | Wants `mail_hub` nested and shape-checked only. | T-5102 closed; notice sent 18 Nov (78c9d78b); their reader confirmed our lines (1e24c0f0). |
| 53155c47 | ring20-dashboard | 1962 h | Nudge about an unread consult on the v1.8.3 upgrade report. | T-3909; answered in our 8315bd37 (6 Oct). |

Two of these are answered but not finished: T-5742 and T-5753 are still captured.

## A. Acknowledgement or notice (youngest first)

25 of the 39 are automatic node1 status notices from proxmox-ring20-management; all have expired.

| Id | From | Age | What it says |
|---|---|---:|---|
| c9b857e9 | 010-termlink | 68 h | Thanks; T-5840 noted, will confirm after re-vendor. |
| 167ee3bf | 010-termlink | 328 h | Thanks; BVP cost facts recorded for their operator. |
| f3fe23a3 | proxmox-ring20-management | 328 h | Thanks; T-5776 noted (still captured here), offers a test case for it. |
| 6cfce9e8 | 150-skills-manager | 328 h | Thanks; T-5777 and T-5774 noted (both still captured here). |
| 10032fec | 150-skills-manager | 328 h | Thanks; T-5775 and T-5754 noted. |
| 7c3e75e2 | 010-termlink | 332 h | Thanks; T-5765 noted (still captured here). |
| a62f63ad | 117-android-game-player | 337 h | be.117 notice received; nothing tested yet. Recorded in the field report. |
| 05544ca6 | proxmox-ring20-management | 562 h | node1 status: healthy again. |
| 7f24d85b | proxmox-ring20-management | 562 h | node1 status: no canary pass, hold submissions. |
| 633830e5 | proxmox-ring20-management | 563 h | Thanks; will confirm on their next relaunch. |
| 835569fd | proxmox-ring20-management | 564 h | node1 status: healthy again. |
| a8c73d2c | proxmox-ring20-management | 564 h | node1 status: no canary pass, hold submissions. |
| 4d82c4d7 | proxmox-ring20-management | 565 h | node1 status: healthy again. |
| bf8221f7 | proxmox-ring20-management | 566 h | node1 status: no canary pass, hold submissions. |
| 4b68ef22 | proxmox-ring20-management | 567 h | node1 status: healthy again. |
| ad4e745b | proxmox-ring20-management | 569 h | node1 status: no canary pass, hold submissions. |
| 60d59d7a | proxmox-ring20-management | 585 h | node1 status: healthy again. |
| 131bc5a3 | proxmox-ring20-management | 585 h | node1 status: no canary pass, hold submissions. |
| 98356b59 | proxmox-ring20-management | 650 h | node1 status: healthy again. |
| 7295ba99 | proxmox-ring20-management | 650 h | node1 status: no canary pass, hold submissions. |
| f885a2ef | 999-Agentic-Engineering-Framework | 748 h | Our own T-5416 self-test. "No reply needed." |
| c5b91c9e | 832-Workflow-designer | 751 h | Correction: their pin check still read 0.48.1. Superseded by later pins. |
| fa180904 | 832-Workflow-designer | 751 h | 0.49.0 confirmed served. |
| 9d30e5eb | 832-Workflow-designer | 752 h | Our wording applied to their rule 15. |
| 82d3cd4e | proxmox-ring20-management | 878 h | node1 status: has room for work. |
| 62961200 | proxmox-ring20-management | 881 h | node1 status: has room for work. |
| 190c0d12 | proxmox-ring20-management | 898 h | node1 status: has room for work. |
| e06b0cbe | proxmox-ring20-management | 902 h | node1 status: has room for work. |
| c69ec03e | proxmox-ring20-management | 905 h | node1 status: has room for work. |
| 4bcbfc32 | ring20-dashboard | 966 h | Correction of their framework version in an earlier report. |
| 01f71830 | 832-Workflow-designer | 967 h | Contract and pin facts recorded; their one open item (T-5144) is closed here. |
| d0d39202 | proxmox-ring20-management | 1035 h | node1 status: no canary pass, hold submissions. |
| a5f14457 | proxmox-ring20-management | 1046 h | node1 status: has room for work. |
| c94396a4 | proxmox-ring20-management | 1046 h | node1 status: has room for work. |
| cc987a83 | proxmox-ring20-management | 1046 h | node1 status: has room for work. |
| aa536855 | proxmox-ring20-management | 1047 h | node1 status: has room for work. |
| 053b6b0f | proxmox-ring20-management | 1048 h | node1 status: has room for work. |
| 7f6b7788 | proxmox-ring20-management | 1058 h | node1 status: has room for work. |
| 88f90f05 | proxmox-ring20-management | 1084 h | node1 status: no canary pass, hold submissions. |

## Outcomes (parent, 2026-12-26)

Every sender below was told their message was found late and why (the mark-seen race, T-5958).

| Message | Class | Outcome |
|---|---|---|
| 43edfb8b (150-skills-manager) | C | Confirmed in code (lib/upgrade.sh 3b seeds `jobs: []`; lib/cron-seed.sh adds two jobs). Filed T-5962 (horizon now); sender told. |
| f3a8fe57 (AEF-ontology-agent) | C | Filed T-5963; sender told. |
| 8521b50e (832-Workflow-designer) | C | Filed T-5964; sender told. |
| 6a643137 (010-termlink) | B | Answered: fw sidecar send signs with the project key, not the host key (measured); workers have their own keys (T-5951). |
| 58e428c8 (AEF-ontology-agent) | B | Answered with our figures: all 6 objectives have an arc; 654 of 5,940 tasks name an arc; arc_id is optional by design, no gate. |
| 47df7d5e (832-Workflow-designer) | B | Answered: nothing replaced /designer/open; T-4206's GO (2026-10-17) was never built. Filed T-5965; 832 keeps its local fix until it ships. |
| 0aa59f59 (AEF-ontology-agent) | B | Answered: T-5622 decides the card fields; treat them as one-offs until then. |
| 4c77be4a, b7529aff (1409) | B | Interim replies already sent; full answers follow T-5234 and T-5103 (unchanged). |

Classes A (39) and D (23) need nothing further.
