# Reviewer evidence — T-4458 AC#1

- dispatch: `judge-t-4458-r5-antigravity-b57600009057`
- worker kind: `antigravity` (vendor `google`, model `worker default`)
- seat: `antigravity`
- reviewed revision: `2afc25d12df7edad09f951b101d09f9b8e40aa1e`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `f2858b2e39e6bb6cbde10b7b6345f8a22563b3862c5228c13e79923ee9606384`
- result.md sha256: `42778a513214e429019c982f5d4cf230d295631819dcecb7158c313bebdc512e`

## The worker's verdict block

```
## AC1 Degraded-search notice reads clearly and the page stays usable
Vote: green
Evidence: "VECTOR_DEADLINE_SECONDS = 10.0"
Location: web/blueprints/discovery.py:209
Evidence: "search_results, vec_stats = future.result(timeout=VECTOR_DEADLINE_SECONDS)"
Location: web/blueprints/discovery.py:277
Evidence: "Semantic search timed out after {:.0f} s; showing keyword results "
Location: web/blueprints/discovery.py:284
Evidence: "search-degraded-notice"
Location: web/templates/_partials/search_results.html:4
Evidence: "with _build_lock:"
Location: web/search.py:92
Evidence: "fw-search-rebuild"
Location: web/search.py:177
Evidence: "app.run(host=host, port=port, debug=args.debug, threaded=True)"
Location: web/app.py:670
Evidence: "Semantic search timed out"
Location: tests/unit/test_t4458_search_degrade.py:152
Evidence: "The dashboard finished while the search was still running."
Location: .tasks/active/T-4458-watchtower-semantichybrid-search-takes-3.md:219
Evidence: image: .context/reviews/evidence/blobs/bb8d2e4574e03c62d28fb5c6da8b12a75a0b4e3385d3f3506b5f63d431e948bd.webp region 30,410,600,50
Location: .context/reviews/evidence/blobs/bb8d2e4574e03c62d28fb5c6da8b12a75a0b4e3385d3f3506b5f63d431e948bd.webp region 30,410,600,50
Evidence: image: .context/reviews/evidence/blobs/8c038abeb75f25605d1f134f4c85573c90efa3d62640bd55a7e052b936ace15b.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/8c038abeb75f25605d1f134f4c85573c90efa3d62640bd55a7e052b936ace15b.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/0d1f131a4a6a26eab2300f43ca30ffbf4c9e31ffd2d1679c75f84ec6525a617f.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/0d1f131a4a6a26eab2300f43ca30ffbf4c9e31ffd2d1679c75f84ec6525a617f.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/b42acec6425420e0928457366d1fbd84f384cc112c459e6ecd16ea92e1e9b950.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/b42acec6425420e0928457366d1fbd84f384cc112c459e6ecd16ea92e1e9b950.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/ae94423ca3365221bfcebdf01240668d46223fc2f94364927b6b21a692dc4cd5.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/ae94423ca3365221bfcebdf01240668d46223fc2f94364927b6b21a692dc4cd5.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/a239f34a0a8677b8e997193b1294837419ca1a12f227b4b3772ff7614c3d056a.webp region 110,310,620,60
Location: .context/reviews/evidence/blobs/a239f34a0a8677b8e997193b1294837419ca1a12f227b4b3772ff7614c3d056a.webp region 110,310,620,60
Evidence: image: .context/reviews/evidence/blobs/27020111a033726360c70733605dbfe7e4298445b8ca39e9092f9ad80148114f.webp region 220,310,640,60
Location: .context/reviews/evidence/blobs/27020111a033726360c70733605dbfe7e4298445b8ca39e9092f9ad80148114f.webp region 220,310,640,60
Evidence: image: .context/reviews/evidence/blobs/6e8d6b53b10d7bb7cfd58f34b6f9351b96e159f5594b2a3c76a804f2259fc833.webp region 30,380,960,200
Location: .context/reviews/evidence/blobs/6e8d6b53b10d7bb7cfd58f34b6f9351b96e159f5594b2a3c76a804f2259fc833.webp region 30,380,960,200
Evidence: image: .context/reviews/evidence/blobs/ae184825184d4ab7ac13e1c3fe896e3f5f822f2eb2e8966fca77d038f12b9919.webp region 110,280,1200,200
Location: .context/reviews/evidence/blobs/ae184825184d4ab7ac13e1c3fe896e3f5f822f2eb2e8966fca77d038f12b9919.webp region 110,280,1200,200
Evidence: image: .context/reviews/evidence/blobs/a594aa6e8b4c5d5dd5576d076522a4cc9c49ebd92d4c46a9962808824e29d4f7.webp region 220,280,1200,200
Location: .context/reviews/evidence/blobs/a594aa6e8b4c5d5dd5576d076522a4cc9c49ebd92d4c46a9962808824e29d4f7.webp region 220,280,1200,200
Evidence: image: .context/reviews/evidence/blobs/689906d5a6989f1b72bcb95f8f3be3ef72cf60b8393499f3e2812107b56ee11f.webp region 30,240,960,200
Location: .context/reviews/evidence/blobs/689906d5a6989f1b72bcb95f8f3be3ef72cf60b8393499f3e2812107b56ee11f.webp region 30,240,960,200
Evidence: image: .context/reviews/evidence/blobs/ec77db48df7ec402b169a81eaeb61b354ef8a0048a8e5489718027499dd70c9f.webp region 30,240,960,200
Location: .context/reviews/evidence/blobs/ec77db48df7ec402b169a81eaeb61b354ef8a0048a8e5489718027499dd70c9f.webp region 30,240,960,200
Evidence: image: .context/reviews/evidence/blobs/057891cc2b1803d896f8ef4a512d1440a9fb3febee59790c0474a9ee2d45e92e.webp region 30,100,960,200
Location: .context/reviews/evidence/blobs/057891cc2b1803d896f8ef4a512d1440a9fb3febee59790c0474a9ee2d45e92e.webp region 30,100,960,200
Evidence: image: .context/reviews/evidence/blobs/9e16869f10057df49d0c2bfbb545e31a9d8e52ab4ce3987adbe76c2eb7ab701d.webp region 20,100,960,200
Location: .context/reviews/evidence/blobs/9e16869f10057df49d0c2bfbb545e31a9d8e52ab4ce3987adbe76c2eb7ab701d.webp region 20,100,960,200
Evidence: image: .context/reviews/evidence/blobs/9eaa38a89c8757e8cb50d1af1de9425e81a66eca88dac6aa5bd80e119ba29d0d.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/9eaa38a89c8757e8cb50d1af1de9425e81a66eca88dac6aa5bd80e119ba29d0d.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/f425c42b0ec07824f3db7e24f02a85313d1704780e3add6c40479743ffbeab3d.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/f425c42b0ec07824f3db7e24f02a85313d1704780e3add6c40479743ffbeab3d.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/0d5d82fcca5aeccd1028aa5f3a7475651629a8bfd81a82585c5be0fe729065a5.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/0d5d82fcca5aeccd1028aa5f3a7475651629a8bfd81a82585c5be0fe729065a5.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/0e6908c990f9345d7ca3ea95825e7b65fde0cf02f22aae9eed872f51ceb2eade.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/0e6908c990f9345d7ca3ea95825e7b65fde0cf02f22aae9eed872f51ceb2eade.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/e82ef2104ac5bc9baf120846d1f581ac46f39b29efdd3aae767c3f48f9c18fa8.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/e82ef2104ac5bc9baf120846d1f581ac46f39b29efdd3aae767c3f48f9c18fa8.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/d788836e2fd3f76c3d972555df6b509489f9071bb7807bf29c12b681301d41aa.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/d788836e2fd3f76c3d972555df6b509489f9071bb7807bf29c12b681301d41aa.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/183f5d11fb183b52c78edba38ac7a5be4169ba0bb0c600b9098cb29242749993.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/183f5d11fb183b52c78edba38ac7a5be4169ba0bb0c600b9098cb29242749993.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/c12c7eaef825d1c6fc7515cae8cc4104f70ce56afe21d0cce6ee294999c8f1cf.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/c12c7eaef825d1c6fc7515cae8cc4104f70ce56afe21d0cce6ee294999c8f1cf.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/54d02442b23767496d31ed090b627ad256e2719befc8eeeea8154102e8908a81.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/54d02442b23767496d31ed090b627ad256e2719befc8eeeea8154102e8908a81.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/005ff0445eb7a02cbd42e21d96460f867282c124c922e619ad8fcdca739449c8.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/005ff0445eb7a02cbd42e21d96460f867282c124c922e619ad8fcdca739449c8.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/11759cef5201babd95246f910b543fa53ec3e26ac2e0cf9303b36521d322b5ea.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/11759cef5201babd95246f910b543fa53ec3e26ac2e0cf9303b36521d322b5ea.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/668227f7a3e51270f8cca70d3e1f0233957b40c49bdca679369d46b27e0fffea.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/668227f7a3e51270f8cca70d3e1f0233957b40c49bdca679369d46b27e0fffea.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/9138209f7da0f053a4e851f2adc0682174a941d06a842595363e43251856526b.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/9138209f7da0f053a4e851f2adc0682174a941d06a842595363e43251856526b.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/9d7f43a0c9afbd3adee589a1fd70b838e3ad5d0ebebf710468e3a83c7e97b6e3.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/9d7f43a0c9afbd3adee589a1fd70b838e3ad5d0ebebf710468e3a83c7e97b6e3.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/09903703437de065bfaf7157b183d410fb151fb01c719156f0020d6220132f18.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/09903703437de065bfaf7157b183d410fb151fb01c719156f0020d6220132f18.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/3a46c638f882aa1d91c00d57461f1365d2ab5f27174ee2c1d32a4ba8b81208be.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/3a46c638f882aa1d91c00d57461f1365d2ab5f27174ee2c1d32a4ba8b81208be.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/8aae62b25067015a4ddf0b7e52909df7637c9a2f5182e8d2c0e3e3090bdfa1bf.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/8aae62b25067015a4ddf0b7e52909df7637c9a2f5182e8d2c0e3e3090bdfa1bf.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/cfef7697c5cb782fb0f2da4aeaf4d51a0526384b86013a303c33e2f0880604de.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/cfef7697c5cb782fb0f2da4aeaf4d51a0526384b86013a303c33e2f0880604de.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/69c542f8b0886751c8884700b2ca4b9e215d64580c10ac17d6102d96e944976a.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/69c542f8b0886751c8884700b2ca4b9e215d64580c10ac17d6102d96e944976a.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/123a64b1bbbf9696804f4f5f89a5e78c5378ce8ba5a1dbeaae540d3b2c8b4e7f.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/123a64b1bbbf9696804f4f5f89a5e78c5378ce8ba5a1dbeaae540d3b2c8b4e7f.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/c02ecd75242ffc848209ba12570b2d1c96f37bd02337a76bb75b56bf51535d42.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/c02ecd75242ffc848209ba12570b2d1c96f37bd02337a76bb75b56bf51535d42.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/483a3da101acc1b83e9d5bc64d873de1bdd46953686aa98558df6016960429cc.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/483a3da101acc1b83e9d5bc64d873de1bdd46953686aa98558df6016960429cc.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/0d116a219a300c6605b34bac69936857fb6939a15ad7f76d52965dc922101fb0.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/0d116a219a300c6605b34bac69936857fb6939a15ad7f76d52965dc922101fb0.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/6454dadec668fa5648c62f570da79222b103f4c4527115c47badee4afd03de14.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/6454dadec668fa5648c62f570da79222b103f4c4527115c47badee4afd03de14.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/1892f7f0ca7928e968168ed5d433ebeda5bad6ea7e68f159f4c115c20a5f627b.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/1892f7f0ca7928e968168ed5d433ebeda5bad6ea7e68f159f4c115c20a5f627b.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/868dc5eb2d915beb78542da18f8389217545ff1aafa15a16be314ed37f21f768.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/868dc5eb2d915beb78542da18f8389217545ff1aafa15a16be314ed37f21f768.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/8f91166e2d977809470d0a955e20525b9d1a9cf515e2645c281191a020964966.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/8f91166e2d977809470d0a955e20525b9d1a9cf515e2645c281191a020964966.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/930eff5daa7943b18a3e050c6f19300456ff14101faa559b441fdd048e98d1c8.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/930eff5daa7943b18a3e050c6f19300456ff14101faa559b441fdd048e98d1c8.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/5790da3b8cca0ce9b221d0f2a7fbe75f70132a38eced98ae45f7a9e8b1e2611f.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/5790da3b8cca0ce9b221d0f2a7fbe75f70132a38eced98ae45f7a9e8b1e2611f.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/b3cd2b3ef0211433d20e999e199a8ddec25bcf165a8a6149e7a4211e1a8f5ba5.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/b3cd2b3ef0211433d20e999e199a8ddec25bcf165a8a6149e7a4211e1a8f5ba5.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/76fadcda00eadbd92736673f5e3716150f62948488f9f3ab47738cb7d9da792a.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/76fadcda00eadbd92736673f5e3716150f62948488f9f3ab47738cb7d9da792a.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/341a04c5722a440784f9620a032136a1812206626c9dc24ae1cdcfe6cdf1632d.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/341a04c5722a440784f9620a032136a1812206626c9dc24ae1cdcfe6cdf1632d.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/74a51cab4f2bcd556d7036cab7addd2c763052c8bc2f0449aa0958c061f158e9.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/74a51cab4f2bcd556d7036cab7addd2c763052c8bc2f0449aa0958c061f158e9.webp region 20,10,960,180
Rule: criterion: "no blank \"500 Internal Server Error\" page; the notice (when shown) is visible and understandable; the dashboard is not held for the full duration of the search"
Conclusion: All captured search, degraded-search (at 1024/1440/1920 px), dashboard, and discovery screenshots render cleanly with no 500 error page, the degraded-search notice reads clearly above keyword results with no clipping or overlap, and the threaded server, bounded vector pool, and recorded Watchtower werkzeug completion log confirm `/` finishes while a semantic search is still running (cannot reproduce live probe in this reading-only seat).
```

## The worker's full output (result.md)

```
### Review Notes — T-4458 (Seat: `antigravity`, Revision `2afc25d12df7edad09f951b101d09f9b8e40aa1e`)

- **Scope & Verification:** Inspected [discovery.py](file:///tmp/tl-dispatch/judge-t-4458-r5-antigravity-b57600009057/tree/web/blueprints/discovery.py), [search_results.html](file:///tmp/tl-dispatch/judge-t-4458-r5-antigravity-b57600009057/tree/web/templates/_partials/search_results.html), [search.py](file:///tmp/tl-dispatch/judge-t-4458-r5-antigravity-b57600009057/tree/web/search.py), [warmup.py](file:///tmp/tl-dispatch/judge-t-4458-r5-antigravity-b57600009057/tree/web/warmup.py), [app.py](file:///tmp/tl-dispatch/judge-t-4458-r5-antigravity-b57600009057/tree/web/app.py), [core.py](file:///tmp/tl-dispatch/judge-t-4458-r5-antigravity-b57600009057/tree/web/blueprints/core.py), [test_t4458_search_degrade.py](file:///tmp/tl-dispatch/judge-t-4458-r5-antigravity-b57600009057/tree/tests/unit/test_t4458_search_degrade.py), the task file [T-4458-watchtower-semantichybrid-search-takes-3.md](file:///tmp/tl-dispatch/judge-t-4458-r5-antigravity-b57600009057/tree/.tasks/active/T-4458-watchtower-semantichybrid-search-takes-3.md), and all 47 rendered-page and visual-verification screenshots.
- **Cannot reproduce (reading-only seat):** Live HTTP concurrency probes and pytest execution cannot be re-run in this read-only seat; judged on the supplied screenshots, source code, unit tests, and the recorded Watchtower werkzeug request log in the task file.
- **Partial-capture note (`/fd/2`):** `/fd/2` is not a Watchtower web page; it was extracted from the Linux stderr path `/proc/$(cat .../watchtower.pid)/fd/2` in the criterion's `If not:` shell command. Every Watchtower page Criterion 1 depends on (`/search`, `/search?q=release+decision`, `/search?q=release+decision&mode=semantic`, `/`, and the `search-degraded` visual states) was captured with zero console/page errors and inspected.
- **Visual Verification checklist:**
  - `search-results` (1024 / 1440 / 1920 px): hybrid results for `"release decision"` render 20 results with header line, filter chips, and result cards visible, reachable, unclipped, and without overlap; no 500 error page; no timeout notice on the fast path. (Pre-existing unrelated chip `(16)` with empty category label in hybrid mode is noted by the producer and does not affect usability.)
  - `search-degraded` (1024 px segments 1–5 / 1440 px / 1920 px): the red-left-bordered notice `"Semantic search timed out after 1 s; showing keyword results instead."` (`role="status"`) renders clearly above `"Found 30 results for release decision (hybrid) — 16863 docs indexed × Clear"`, category filter chips, and 30 keyword results — visible, understandable, unclipped, and without overlap at all three widths.
  - All other touched discovery pages (`/decisions`, `/learnings`, `/gaps`, `/search/feedback/analytics`, `/patterns`, `/graduation`) and `/` rendered cleanly with zero console or page errors.

```
===VERDICT===
format: verdict/1
task: T-4458
reviewer: antigravity
round: 2
vote: green
failed: []

## AC1 Degraded-search notice reads clearly and the page stays usable
Vote: green
Evidence: "VECTOR_DEADLINE_SECONDS = 10.0"
Location: web/blueprints/discovery.py:209
Evidence: "search_results, vec_stats = future.result(timeout=VECTOR_DEADLINE_SECONDS)"
Location: web/blueprints/discovery.py:277
Evidence: "Semantic search timed out after {:.0f} s; showing keyword results "
Location: web/blueprints/discovery.py:284
Evidence: "search-degraded-notice"
Location: web/templates/_partials/search_results.html:4
Evidence: "with _build_lock:"
Location: web/search.py:92
Evidence: "fw-search-rebuild"
Location: web/search.py:177
Evidence: "app.run(host=host, port=port, debug=args.debug, threaded=True)"
Location: web/app.py:670
Evidence: "Semantic search timed out"
Location: tests/unit/test_t4458_search_degrade.py:152
Evidence: "The dashboard finished while the search was still running."
Location: .tasks/active/T-4458-watchtower-semantichybrid-search-takes-3.md:219
Evidence: image: .context/reviews/evidence/blobs/bb8d2e4574e03c62d28fb5c6da8b12a75a0b4e3385d3f3506b5f63d431e948bd.webp region 30,410,600,50
Location: .context/reviews/evidence/blobs/bb8d2e4574e03c62d28fb5c6da8b12a75a0b4e3385d3f3506b5f63d431e948bd.webp region 30,410,600,50
Evidence: image: .context/reviews/evidence/blobs/8c038abeb75f25605d1f134f4c85573c90efa3d62640bd55a7e052b936ace15b.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/8c038abeb75f25605d1f134f4c85573c90efa3d62640bd55a7e052b936ace15b.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/0d1f131a4a6a26eab2300f43ca30ffbf4c9e31ffd2d1679c75f84ec6525a617f.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/0d1f131a4a6a26eab2300f43ca30ffbf4c9e31ffd2d1679c75f84ec6525a617f.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/b42acec6425420e0928457366d1fbd84f384cc112c459e6ecd16ea92e1e9b950.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/b42acec6425420e0928457366d1fbd84f384cc112c459e6ecd16ea92e1e9b950.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/ae94423ca3365221bfcebdf01240668d46223fc2f94364927b6b21a692dc4cd5.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/ae94423ca3365221bfcebdf01240668d46223fc2f94364927b6b21a692dc4cd5.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/a239f34a0a8677b8e997193b1294837419ca1a12f227b4b3772ff7614c3d056a.webp region 110,310,620,60
Location: .context/reviews/evidence/blobs/a239f34a0a8677b8e997193b1294837419ca1a12f227b4b3772ff7614c3d056a.webp region 110,310,620,60
Evidence: image: .context/reviews/evidence/blobs/27020111a033726360c70733605dbfe7e4298445b8ca39e9092f9ad80148114f.webp region 220,310,640,60
Location: .context/reviews/evidence/blobs/27020111a033726360c70733605dbfe7e4298445b8ca39e9092f9ad80148114f.webp region 220,310,640,60
Evidence: image: .context/reviews/evidence/blobs/6e8d6b53b10d7bb7cfd58f34b6f9351b96e159f5594b2a3c76a804f2259fc833.webp region 30,380,960,200
Location: .context/reviews/evidence/blobs/6e8d6b53b10d7bb7cfd58f34b6f9351b96e159f5594b2a3c76a804f2259fc833.webp region 30,380,960,200
Evidence: image: .context/reviews/evidence/blobs/ae184825184d4ab7ac13e1c3fe896e3f5f822f2eb2e8966fca77d038f12b9919.webp region 110,280,1200,200
Location: .context/reviews/evidence/blobs/ae184825184d4ab7ac13e1c3fe896e3f5f822f2eb2e8966fca77d038f12b9919.webp region 110,280,1200,200
Evidence: image: .context/reviews/evidence/blobs/a594aa6e8b4c5d5dd5576d076522a4cc9c49ebd92d4c46a9962808824e29d4f7.webp region 220,280,1200,200
Location: .context/reviews/evidence/blobs/a594aa6e8b4c5d5dd5576d076522a4cc9c49ebd92d4c46a9962808824e29d4f7.webp region 220,280,1200,200
Evidence: image: .context/reviews/evidence/blobs/689906d5a6989f1b72bcb95f8f3be3ef72cf60b8393499f3e2812107b56ee11f.webp region 30,240,960,200
Location: .context/reviews/evidence/blobs/689906d5a6989f1b72bcb95f8f3be3ef72cf60b8393499f3e2812107b56ee11f.webp region 30,240,960,200
Evidence: image: .context/reviews/evidence/blobs/ec77db48df7ec402b169a81eaeb61b354ef8a0048a8e5489718027499dd70c9f.webp region 30,240,960,200
Location: .context/reviews/evidence/blobs/ec77db48df7ec402b169a81eaeb61b354ef8a0048a8e5489718027499dd70c9f.webp region 30,240,960,200
Evidence: image: .context/reviews/evidence/blobs/057891cc2b1803d896f8ef4a512d1440a9fb3febee59790c0474a9ee2d45e92e.webp region 30,100,960,200
Location: .context/reviews/evidence/blobs/057891cc2b1803d896f8ef4a512d1440a9fb3febee59790c0474a9ee2d45e92e.webp region 30,100,960,200
Evidence: image: .context/reviews/evidence/blobs/9e16869f10057df49d0c2bfbb545e31a9d8e52ab4ce3987adbe76c2eb7ab701d.webp region 20,100,960,200
Location: .context/reviews/evidence/blobs/9e16869f10057df49d0c2bfbb545e31a9d8e52ab4ce3987adbe76c2eb7ab701d.webp region 20,100,960,200
Evidence: image: .context/reviews/evidence/blobs/9eaa38a89c8757e8cb50d1af1de9425e81a66eca88dac6aa5bd80e119ba29d0d.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/9eaa38a89c8757e8cb50d1af1de9425e81a66eca88dac6aa5bd80e119ba29d0d.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/f425c42b0ec07824f3db7e24f02a85313d1704780e3add6c40479743ffbeab3d.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/f425c42b0ec07824f3db7e24f02a85313d1704780e3add6c40479743ffbeab3d.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/0d5d82fcca5aeccd1028aa5f3a7475651629a8bfd81a82585c5be0fe729065a5.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/0d5d82fcca5aeccd1028aa5f3a7475651629a8bfd81a82585c5be0fe729065a5.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/0e6908c990f9345d7ca3ea95825e7b65fde0cf02f22aae9eed872f51ceb2eade.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/0e6908c990f9345d7ca3ea95825e7b65fde0cf02f22aae9eed872f51ceb2eade.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/e82ef2104ac5bc9baf120846d1f581ac46f39b29efdd3aae767c3f48f9c18fa8.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/e82ef2104ac5bc9baf120846d1f581ac46f39b29efdd3aae767c3f48f9c18fa8.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/d788836e2fd3f76c3d972555df6b509489f9071bb7807bf29c12b681301d41aa.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/d788836e2fd3f76c3d972555df6b509489f9071bb7807bf29c12b681301d41aa.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/183f5d11fb183b52c78edba38ac7a5be4169ba0bb0c600b9098cb29242749993.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/183f5d11fb183b52c78edba38ac7a5be4169ba0bb0c600b9098cb29242749993.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/c12c7eaef825d1c6fc7515cae8cc4104f70ce56afe21d0cce6ee294999c8f1cf.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/c12c7eaef825d1c6fc7515cae8cc4104f70ce56afe21d0cce6ee294999c8f1cf.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/54d02442b23767496d31ed090b627ad256e2719befc8eeeea8154102e8908a81.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/54d02442b23767496d31ed090b627ad256e2719befc8eeeea8154102e8908a81.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/005ff0445eb7a02cbd42e21d96460f867282c124c922e619ad8fcdca739449c8.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/005ff0445eb7a02cbd42e21d96460f867282c124c922e619ad8fcdca739449c8.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/11759cef5201babd95246f910b543fa53ec3e26ac2e0cf9303b36521d322b5ea.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/11759cef5201babd95246f910b543fa53ec3e26ac2e0cf9303b36521d322b5ea.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/668227f7a3e51270f8cca70d3e1f0233957b40c49bdca679369d46b27e0fffea.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/668227f7a3e51270f8cca70d3e1f0233957b40c49bdca679369d46b27e0fffea.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/9138209f7da0f053a4e851f2adc0682174a941d06a842595363e43251856526b.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/9138209f7da0f053a4e851f2adc0682174a941d06a842595363e43251856526b.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/9d7f43a0c9afbd3adee589a1fd70b838e3ad5d0ebebf710468e3a83c7e97b6e3.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/9d7f43a0c9afbd3adee589a1fd70b838e3ad5d0ebebf710468e3a83c7e97b6e3.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/09903703437de065bfaf7157b183d410fb151fb01c719156f0020d6220132f18.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/09903703437de065bfaf7157b183d410fb151fb01c719156f0020d6220132f18.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/3a46c638f882aa1d91c00d57461f1365d2ab5f27174ee2c1d32a4ba8b81208be.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/3a46c638f882aa1d91c00d57461f1365d2ab5f27174ee2c1d32a4ba8b81208be.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/8aae62b25067015a4ddf0b7e52909df7637c9a2f5182e8d2c0e3e3090bdfa1bf.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/8aae62b25067015a4ddf0b7e52909df7637c9a2f5182e8d2c0e3e3090bdfa1bf.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/cfef7697c5cb782fb0f2da4aeaf4d51a0526384b86013a303c33e2f0880604de.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/cfef7697c5cb782fb0f2da4aeaf4d51a0526384b86013a303c33e2f0880604de.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/69c542f8b0886751c8884700b2ca4b9e215d64580c10ac17d6102d96e944976a.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/69c542f8b0886751c8884700b2ca4b9e215d64580c10ac17d6102d96e944976a.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/123a64b1bbbf9696804f4f5f89a5e78c5378ce8ba5a1dbeaae540d3b2c8b4e7f.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/123a64b1bbbf9696804f4f5f89a5e78c5378ce8ba5a1dbeaae540d3b2c8b4e7f.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/c02ecd75242ffc848209ba12570b2d1c96f37bd02337a76bb75b56bf51535d42.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/c02ecd75242ffc848209ba12570b2d1c96f37bd02337a76bb75b56bf51535d42.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/483a3da101acc1b83e9d5bc64d873de1bdd46953686aa98558df6016960429cc.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/483a3da101acc1b83e9d5bc64d873de1bdd46953686aa98558df6016960429cc.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/0d116a219a300c6605b34bac69936857fb6939a15ad7f76d52965dc922101fb0.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/0d116a219a300c6605b34bac69936857fb6939a15ad7f76d52965dc922101fb0.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/6454dadec668fa5648c62f570da79222b103f4c4527115c47badee4afd03de14.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/6454dadec668fa5648c62f570da79222b103f4c4527115c47badee4afd03de14.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/1892f7f0ca7928e968168ed5d433ebeda5bad6ea7e68f159f4c115c20a5f627b.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/1892f7f0ca7928e968168ed5d433ebeda5bad6ea7e68f159f4c115c20a5f627b.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/868dc5eb2d915beb78542da18f8389217545ff1aafa15a16be314ed37f21f768.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/868dc5eb2d915beb78542da18f8389217545ff1aafa15a16be314ed37f21f768.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/8f91166e2d977809470d0a955e20525b9d1a9cf515e2645c281191a020964966.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/8f91166e2d977809470d0a955e20525b9d1a9cf515e2645c281191a020964966.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/930eff5daa7943b18a3e050c6f19300456ff14101faa559b441fdd048e98d1c8.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/930eff5daa7943b18a3e050c6f19300456ff14101faa559b441fdd048e98d1c8.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/5790da3b8cca0ce9b221d0f2a7fbe75f70132a38eced98ae45f7a9e8b1e2611f.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/5790da3b8cca0ce9b221d0f2a7fbe75f70132a38eced98ae45f7a9e8b1e2611f.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/b3cd2b3ef0211433d20e999e199a8ddec25bcf165a8a6149e7a4211e1a8f5ba5.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/b3cd2b3ef0211433d20e999e199a8ddec25bcf165a8a6149e7a4211e1a8f5ba5.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/76fadcda00eadbd92736673f5e3716150f62948488f9f3ab47738cb7d9da792a.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/76fadcda00eadbd92736673f5e3716150f62948488f9f3ab47738cb7d9da792a.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/341a04c5722a440784f9620a032136a1812206626c9dc24ae1cdcfe6cdf1632d.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/341a04c5722a440784f9620a032136a1812206626c9dc24ae1cdcfe6cdf1632d.webp region 20,10,960,180
Evidence: image: .context/reviews/evidence/blobs/74a51cab4f2bcd556d7036cab7addd2c763052c8bc2f0449aa0958c061f158e9.webp region 20,10,960,180
Location: .context/reviews/evidence/blobs/74a51cab4f2bcd556d7036cab7addd2c763052c8bc2f0449aa0958c061f158e9.webp region 20,10,960,180
Rule: criterion: "no blank \"500 Internal Server Error\" page; the notice (when shown) is visible and understandable; the dashboard is not held for the full duration of the search"
Conclusion: All captured search, degraded-search (at 1024/1440/1920 px), dashboard, and discovery screenshots render cleanly with no 500 error page, the degraded-search notice reads clearly above keyword results with no clipping or overlap, and the threaded server, bounded vector pool, and recorded Watchtower werkzeug completion log confirm `/` finishes while a semantic search is still running (cannot reproduce live probe in this reading-only seat).

## Counter-search
Searched: web/blueprints/discovery.py, web/search.py, web/templates/_partials/search_results.html, web/app.py, web/blueprints/core.py, tests/unit/test_t4458_search_degrade.py, and all 47 screenshots at 1024/1440/1920 px for unhandled exception paths, clipping/overlap of the notice or result cards, shared locks blocking `/`, or missing required page captures
Found: no unhandled 500 path in `_execute_search` or keyword rebuilds, no shared lock between `/search` and `/`, no clipping or overlap in `search-results` or `search-degraded` at any width (only a pre-existing unrelated empty-label `(16)` hybrid category chip and global navbar moon-icon wrap at 1024 px), and the partial-capture item `/fd/2` is a false-positive path scraped from `/proc/.../fd/2` in the `If not:` shell command rather than a Watchtower page

## Change-my-mind
A screenshot or live Watchtower log showing `/search?q=release+decision` returning HTTP 500, the `.search-degraded-notice` banner clipped/hidden/overlapping at 1024/1440/1920 px, or `GET /` waiting for an in-flight `GET /search?mode=semantic` to finish before responding.
===END===
```

Summary: 1 green, 0 amber, 0 red, 0 escalate, 0 not-evaluated
```
