# Reviewer evidence — T-3773 AC#1

- dispatch: `judge-t-3773-r5-antigravity-35ce80d3119d`
- worker kind: `antigravity` (vendor `google`, model `worker default`)
- seat: `antigravity`
- reviewed revision: `6fb74956322fe4ae90e9822231a9d0c2c6cca02f`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `1cf2896528f1944dd918285e1f16040d97195387a30a7a5ab237278530be26d3`
- result.md sha256: `5d310aa0236e7b182d03fdd960decdd690600f610e6dda7c5e121adf5a14f5e7`

## The worker's verdict block

```
## AC1 The Watchtower configuration page shows the estate setting with readable help text
Vote: green
Evidence: "ESTATE: ring20"
Location: .framework.yaml:52
Evidence: "Estate this project belongs to (T-3773): review backends in the project's committed, non-vendored .context/estate/review-backends.yaml carry estate: <id> and are refused at use (fw review credential, isolated-run, review dispatch) unless this matches. Empty = no estate: only the shipped generic backends. An id: lowercase letters, digits, dashes."
Location: web/blueprints/config.py:17
Evidence: "ESTATE||Estate this project belongs to (T-3773): review backends in the project's committed, non-vendored .context/estate/review-backends.yaml carry estate: <id> and are refused at use (fw review credential, isolated-run, review dispatch) unless this matches. Empty = no estate: only the shipped generic backends. An id: lowercase letters, digits, dashes."
Location: lib/config.sh:283
Evidence: image: .context/reviews/evidence/blobs/20165b56f7fb5349d359c6797f78e745b450e2b133b27319077f5045496f0cb5.webp region 40,10,940,315
Location: .context/reviews/evidence/blobs/20165b56f7fb5349d359c6797f78e745b450e2b133b27319077f5045496f0cb5.webp region 40,10,940,315
Evidence: image: .context/reviews/evidence/blobs/0ce1265ce0560d15bee966aedb6677917d362b771da814ac80576dff8eb85a0b.webp region 120,10,1200,165
Location: .context/reviews/evidence/blobs/0ce1265ce0560d15bee966aedb6677917d362b771da814ac80576dff8eb85a0b.webp region 120,10,1200,165
Evidence: image: .context/reviews/evidence/blobs/2bfff705b456a333c4865b653d3ea357e428619204e2da95375af65cd72d7c09.webp region 250,10,1430,120
Location: .context/reviews/evidence/blobs/2bfff705b456a333c4865b653d3ea357e428619204e2da95375af65cd72d7c09.webp region 250,10,1430,120
Evidence: image: .context/reviews/evidence/blobs/194ffa57b6487df64a158603cd91308f6a8112f1d3f7b91ebf3cef40eb28379f.webp region 40,450,1200,490
Location: .context/reviews/evidence/blobs/194ffa57b6487df64a158603cd91308f6a8112f1d3f7b91ebf3cef40eb28379f.webp region 40,450,1200,490
Evidence: image: .context/reviews/evidence/blobs/4232a0012c089a85060911b8b383fb3c1f7f9ee14a332760e63889bb36852b0d.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/4232a0012c089a85060911b8b383fb3c1f7f9ee14a332760e63889bb36852b0d.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/5518e0aa2f4dd468ab1e430ea750d76b244f531654f1a9b120dcbec3a4ac6375.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/5518e0aa2f4dd468ab1e430ea750d76b244f531654f1a9b120dcbec3a4ac6375.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/be7bee1b55a29d7f979eab75c86b0708084d53d37f6ec9e6da573e4a40da2f2a.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/be7bee1b55a29d7f979eab75c86b0708084d53d37f6ec9e6da573e4a40da2f2a.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/bb3f685763ce8d85a3f2365b425e2cf59809e0cfde34b332745beb0fa274b5fe.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/bb3f685763ce8d85a3f2365b425e2cf59809e0cfde34b332745beb0fa274b5fe.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/18d89f05418f67ff735249bf7888f5de2a5529398b53561ac6f455571eae3c02.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/18d89f05418f67ff735249bf7888f5de2a5529398b53561ac6f455571eae3c02.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/c0a92321253ceb20b8932f64b1be0cd7e7c94cc1b7803682492199bfa1420e70.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/c0a92321253ceb20b8932f64b1be0cd7e7c94cc1b7803682492199bfa1420e70.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/951c6a7aa4503b49bc22ddc3e96e74af0b335f69d18ad3186662c5221f95a4aa.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/951c6a7aa4503b49bc22ddc3e96e74af0b335f69d18ad3186662c5221f95a4aa.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/e094555ed29c8348f0bf66e0e49d7e10e084c40d4480ca1d6cc55b420701a8b8.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/e094555ed29c8348f0bf66e0e49d7e10e084c40d4480ca1d6cc55b420701a8b8.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/b68a47feb840ae4c2e0207424718dc15838356cacc4a810f0c8c4285eff4aab2.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/b68a47feb840ae4c2e0207424718dc15838356cacc4a810f0c8c4285eff4aab2.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/fddaa113df7b75905fa19880d2bd1489182fa1a0ecaff6258be5b39e52ef660f.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/fddaa113df7b75905fa19880d2bd1489182fa1a0ecaff6258be5b39e52ef660f.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/7ae79dbdffa96afd11c21b3714a8c33272a45904627b62a4ee0fdf0845a30ce8.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/7ae79dbdffa96afd11c21b3714a8c33272a45904627b62a4ee0fdf0845a30ce8.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/a39d4bf4c699eeca73f49590d9c16783533b062d3406ca8509d605592f5e956b.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/a39d4bf4c699eeca73f49590d9c16783533b062d3406ca8509d605592f5e956b.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/78fe834c16dc4f334b24b4c9f7af023a9e2ea6a2632e15d22a8296e3d4c2ea28.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/78fe834c16dc4f334b24b4c9f7af023a9e2ea6a2632e15d22a8296e3d4c2ea28.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/31a8dccb8850d0d0f991239136c5df8093ab3dfe94685a39bb44bb0f9052d4ff.webp region 40,150,1200,250
Location: .context/reviews/evidence/blobs/31a8dccb8850d0d0f991239136c5df8093ab3dfe94685a39bb44bb0f9052d4ff.webp region 40,150,1200,250
Rule: criterion: "The row is present with this project's value (`ring20`, source file); its help text says review backends in the committed, non-vendored estate file are refused at use unless this matches, and that empty means only the shipped generic backends; nothing is cut off and the row matches its neighbours."
Conclusion: Across all three viewport widths (1024, 1440, 1920 px) and the full `/config` capture (cannot reproduce live fetch in this read-only seat), the `FW_ESTATE` row renders `ring20` with green `FILE` badge, displays the exact required help text matching `web/blueprints/config.py:17` and `lib/config.sh:283` without clipping or overlap, and matches its neighbouring rows.
```

## The worker's full output (result.md)

```
### Evidence Report — T-3773 (Seat: `antigravity`, Revision `6fb74956322fe4ae90e9822231a9d0c2c6cca02f`)

Note: cannot reproduce a live HTTP request against `http://192.168.10.107:3000/config` in this read-only seat; Criterion 1 is judged on all 18 supplied screenshots (3 width-cropped visual captures plus all 15 full-page `/config` segments) and the checked-in source files ([config.py](file:///tmp/tl-dispatch/judge-t-3773-r5-antigravity-35ce80d3119d/tree/web/blueprints/config.py#L17), [config.sh](file:///tmp/tl-dispatch/judge-t-3773-r5-antigravity-35ce80d3119d/tree/lib/config.sh#L283), [.framework.yaml](file:///tmp/tl-dispatch/judge-t-3773-r5-antigravity-35ce80d3119d/tree/.framework.yaml#L52), [config.html](file:///tmp/tl-dispatch/judge-t-3773-r5-antigravity-35ce80d3119d/tree/web/templates/config.html#L116-L144), and [config.capture.json](file:///tmp/tl-dispatch/judge-t-3773-r5-antigravity-35ce80d3119d/tree/.context/visual/T-3773/config.capture.json#L1-L100)).

#### Visual Verification Checklist (Control by Control, Every Width)

- **1024 px crop** (`.context/reviews/evidence/blobs/20165b56f7fb5349d359c6797f78e745b450e2b133b27319077f5045496f0cb5.webp`, 1024×329): `FW_ESTATE` monospace pill, bold `ring20`, empty Default pill, green `FILE` source badge, and 13-line wrapped Description are all visible, reachable, unclipped on all four edges, and free of overlap.
- **1440 px crop** (`.context/reviews/evidence/blobs/0ce1265ce0560d15bee966aedb6677917d362b771da814ac80576dff8eb85a0b.webp`, 1440×185): `FW_ESTATE`, `ring20`, empty Default, green `FILE` badge, and 7-line wrapped Description are all visible, unclipped, and cleanly spaced.
- **1920 px crop** (`.context/reviews/evidence/blobs/2bfff705b456a333c4865b653d3ea357e428619204e2da95375af65cd72d7c09.webp`, 1920×137): `FW_ESTATE`, `ring20`, empty Default, green `FILE` badge, and 5-line wrapped Description are all visible, unclipped, and cleanly spaced.
- **Full-page `/config` segments 1–15** (rows 0–14851, zero browser console/page errors):
  - Segment 1 shows `125 SETTINGS`, `26 OVERRIDES`, `0 WARNINGS`, and the `FW_ESTATE` row directly between `FW_PORT` and `FW_WATCHTOWER_ENSURE`, matching its neighbours in alignment, typography, borders, and `FILE` badge styling.
  - Segments 2–14 render the remaining registered settings cleanly with consistent row layout and empty Default pills matching `FW_ESTATE`.
  - Segment 15 confirms `ESTATE` is not duplicated under `Custom Settings (.framework.yaml)` (only `PROTECT_MASTER` and `project_id` appear there).

===VERDICT===
format: verdict/1
task: T-3773
reviewer: antigravity
round: 1
vote: green
failed: []

## AC1 The Watchtower configuration page shows the estate setting with readable help text
Vote: green
Evidence: "ESTATE: ring20"
Location: .framework.yaml:52
Evidence: "Estate this project belongs to (T-3773): review backends in the project's committed, non-vendored .context/estate/review-backends.yaml carry estate: <id> and are refused at use (fw review credential, isolated-run, review dispatch) unless this matches. Empty = no estate: only the shipped generic backends. An id: lowercase letters, digits, dashes."
Location: web/blueprints/config.py:17
Evidence: "ESTATE||Estate this project belongs to (T-3773): review backends in the project's committed, non-vendored .context/estate/review-backends.yaml carry estate: <id> and are refused at use (fw review credential, isolated-run, review dispatch) unless this matches. Empty = no estate: only the shipped generic backends. An id: lowercase letters, digits, dashes."
Location: lib/config.sh:283
Evidence: image: .context/reviews/evidence/blobs/20165b56f7fb5349d359c6797f78e745b450e2b133b27319077f5045496f0cb5.webp region 40,10,940,315
Location: .context/reviews/evidence/blobs/20165b56f7fb5349d359c6797f78e745b450e2b133b27319077f5045496f0cb5.webp region 40,10,940,315
Evidence: image: .context/reviews/evidence/blobs/0ce1265ce0560d15bee966aedb6677917d362b771da814ac80576dff8eb85a0b.webp region 120,10,1200,165
Location: .context/reviews/evidence/blobs/0ce1265ce0560d15bee966aedb6677917d362b771da814ac80576dff8eb85a0b.webp region 120,10,1200,165
Evidence: image: .context/reviews/evidence/blobs/2bfff705b456a333c4865b653d3ea357e428619204e2da95375af65cd72d7c09.webp region 250,10,1430,120
Location: .context/reviews/evidence/blobs/2bfff705b456a333c4865b653d3ea357e428619204e2da95375af65cd72d7c09.webp region 250,10,1430,120
Evidence: image: .context/reviews/evidence/blobs/194ffa57b6487df64a158603cd91308f6a8112f1d3f7b91ebf3cef40eb28379f.webp region 40,450,1200,490
Location: .context/reviews/evidence/blobs/194ffa57b6487df64a158603cd91308f6a8112f1d3f7b91ebf3cef40eb28379f.webp region 40,450,1200,490
Evidence: image: .context/reviews/evidence/blobs/4232a0012c089a85060911b8b383fb3c1f7f9ee14a332760e63889bb36852b0d.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/4232a0012c089a85060911b8b383fb3c1f7f9ee14a332760e63889bb36852b0d.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/5518e0aa2f4dd468ab1e430ea750d76b244f531654f1a9b120dcbec3a4ac6375.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/5518e0aa2f4dd468ab1e430ea750d76b244f531654f1a9b120dcbec3a4ac6375.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/be7bee1b55a29d7f979eab75c86b0708084d53d37f6ec9e6da573e4a40da2f2a.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/be7bee1b55a29d7f979eab75c86b0708084d53d37f6ec9e6da573e4a40da2f2a.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/bb3f685763ce8d85a3f2365b425e2cf59809e0cfde34b332745beb0fa274b5fe.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/bb3f685763ce8d85a3f2365b425e2cf59809e0cfde34b332745beb0fa274b5fe.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/18d89f05418f67ff735249bf7888f5de2a5529398b53561ac6f455571eae3c02.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/18d89f05418f67ff735249bf7888f5de2a5529398b53561ac6f455571eae3c02.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/c0a92321253ceb20b8932f64b1be0cd7e7c94cc1b7803682492199bfa1420e70.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/c0a92321253ceb20b8932f64b1be0cd7e7c94cc1b7803682492199bfa1420e70.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/951c6a7aa4503b49bc22ddc3e96e74af0b335f69d18ad3186662c5221f95a4aa.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/951c6a7aa4503b49bc22ddc3e96e74af0b335f69d18ad3186662c5221f95a4aa.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/e094555ed29c8348f0bf66e0e49d7e10e084c40d4480ca1d6cc55b420701a8b8.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/e094555ed29c8348f0bf66e0e49d7e10e084c40d4480ca1d6cc55b420701a8b8.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/b68a47feb840ae4c2e0207424718dc15838356cacc4a810f0c8c4285eff4aab2.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/b68a47feb840ae4c2e0207424718dc15838356cacc4a810f0c8c4285eff4aab2.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/fddaa113df7b75905fa19880d2bd1489182fa1a0ecaff6258be5b39e52ef660f.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/fddaa113df7b75905fa19880d2bd1489182fa1a0ecaff6258be5b39e52ef660f.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/7ae79dbdffa96afd11c21b3714a8c33272a45904627b62a4ee0fdf0845a30ce8.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/7ae79dbdffa96afd11c21b3714a8c33272a45904627b62a4ee0fdf0845a30ce8.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/a39d4bf4c699eeca73f49590d9c16783533b062d3406ca8509d605592f5e956b.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/a39d4bf4c699eeca73f49590d9c16783533b062d3406ca8509d605592f5e956b.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/78fe834c16dc4f334b24b4c9f7af023a9e2ea6a2632e15d22a8296e3d4c2ea28.webp region 40,20,1200,960
Location: .context/reviews/evidence/blobs/78fe834c16dc4f334b24b4c9f7af023a9e2ea6a2632e15d22a8296e3d4c2ea28.webp region 40,20,1200,960
Evidence: image: .context/reviews/evidence/blobs/31a8dccb8850d0d0f991239136c5df8093ab3dfe94685a39bb44bb0f9052d4ff.webp region 40,150,1200,250
Location: .context/reviews/evidence/blobs/31a8dccb8850d0d0f991239136c5df8093ab3dfe94685a39bb44bb0f9052d4ff.webp region 40,150,1200,250
Rule: criterion: "The row is present with this project's value (`ring20`, source file); its help text says review backends in the committed, non-vendored estate file are refused at use unless this matches, and that empty means only the shipped generic backends; nothing is cut off and the row matches its neighbours."
Conclusion: Across all three viewport widths (1024, 1440, 1920 px) and the full `/config` capture (cannot reproduce live fetch in this read-only seat), the `FW_ESTATE` row renders `ring20` with green `FILE` badge, displays the exact required help text matching `web/blueprints/config.py:17` and `lib/config.sh:283` without clipping or overlap, and matches its neighbouring rows.

## Counter-search
Searched: all 15 full-page `/config` segments (including the Custom Settings table in segment 15), all three width crops (1024, 1440, 1920 px), `web/blueprints/config.py`, `lib/config.sh`, `web/templates/config.html`, and `.framework.yaml` for clipping, overlap, missing clauses, registry parity drift, warnings, or duplicate custom-setting entries
Found: zero defects; `ESTATE` matches between `web/blueprints/config.py:17` and `lib/config.sh:283`, counts match (`125` settings, `26` overrides, `0` warnings), `ESTATE` is absent from Custom Settings, and no column or text line clips or overlaps at any captured width

## Change-my-mind
A capture at 1024, 1440, or 1920 px where the `FW_ESTATE` row shows a value other than `ring20`, a source badge other than `FILE`, missing or truncated help text, column overlap, or styling inconsistent with neighbouring `/config` rows.
===END===

Summary: 1 green, 0 amber, 0 red, 0 escalate, 0 not-evaluated
```
