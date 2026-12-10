# Reviewer evidence — T-4458 AC#1

- dispatch: `judge-t-4458-r5-antigravity-ea0f3f91990a`
- worker kind: `antigravity` (vendor `google`, model `worker default`)
- seat: `antigravity`
- reviewed revision: `3462f7cc748571786177f36b8edc01049f962bde`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `1544baf93e8bc1420289f3bae486af5815ce688875cd28a9530e9155bc7f0006`
- result.md sha256: `689390bee6ccb1eb57d5a76a149d272dc22ed789d0181c0b81f28a954f529a21`

## The worker's verdict block

```
## AC1 Degraded-search notice reads clearly and the page stays usable
Vote: green
Evidence: image: .context/reviews/evidence/blobs/bb8d2e4574e03c62d28fb5c6da8b12a75a0b4e3385d3f3506b5f63d431e948bd.webp region 20,400,980,80
Location: .context/reviews/evidence/blobs/bb8d2e4574e03c62d28fb5c6da8b12a75a0b4e3385d3f3506b5f63d431e948bd.webp region 20,400,980,80
Evidence: image: .context/reviews/evidence/blobs/a239f34a0a8677b8e997193b1294837419ca1a12f227b4b3772ff7614c3d056a.webp region 80,310,1280,130
Location: .context/reviews/evidence/blobs/a239f34a0a8677b8e997193b1294837419ca1a12f227b4b3772ff7614c3d056a.webp region 80,310,1280,130
Evidence: image: .context/reviews/evidence/blobs/27020111a033726360c70733605dbfe7e4298445b8ca39e9092f9ad80148114f.webp region 180,310,1560,130
Location: .context/reviews/evidence/blobs/27020111a033726360c70733605dbfe7e4298445b8ca39e9092f9ad80148114f.webp region 180,310,1560,130
Evidence: image: .context/reviews/evidence/blobs/d118b27797e999d771cb58d5bf0e6a7f67b9b0309cb3ba3813437dbb98f4953c.webp region 20,100,980,380
Location: .context/reviews/evidence/blobs/d118b27797e999d771cb58d5bf0e6a7f67b9b0309cb3ba3813437dbb98f4953c.webp region 20,100,980,380
Evidence: image: .context/reviews/evidence/blobs/8cc1f282e93fdf949d70e53986738fbce88be9df977e301f55f313dfbb14bd9b.webp region 20,100,980,380
Location: .context/reviews/evidence/blobs/8cc1f282e93fdf949d70e53986738fbce88be9df977e301f55f313dfbb14bd9b.webp region 20,100,980,380
Evidence: image: .context/reviews/evidence/blobs/683fc92ea907bd59268d84d66298ebd51ba6800014ff2e3a4c7599b1750fe7c4.webp region 20,80,980,220
Location: .context/reviews/evidence/blobs/683fc92ea907bd59268d84d66298ebd51ba6800014ff2e3a4c7599b1750fe7c4.webp region 20,80,980,220
Evidence: "search_results, vec_stats = future.result(timeout=VECTOR_DEADLINE_SECONDS)"
Location: web/blueprints/discovery.py:277
Evidence: "Semantic search timed out after {:.0f} s; showing keyword results "
Location: web/blueprints/discovery.py:284
Evidence: "border-left: 3px solid var(--pico-del-color, #c62828); padding: 0.4rem 0.75rem; margin-bottom: 0.75rem;"
Location: web/templates/_partials/search_results.html:4
Evidence: "with _build_lock:"
Location: web/search.py:92
Evidence: "app.run(host=host, port=port, debug=args.debug, threaded=True)"
Location: web/app.py:670
Evidence: "def test_slow_vector_leg_degrades_to_keyword_after_deadline(web_client, monkeypatch):"
Location: tests/unit/test_t4458_search_degrade.py:129
Rule: criterion: "the notice (when shown) is visible and understandable; the dashboard is not held for the full duration of the search"
Conclusion: Cannot reproduce live timings or pytest on this read-only seat, but the supplied screenshots at 1024/1440/1920 px show the red-bordered degraded-search notice clearly rendered above 30 keyword results with no clipping, overlap, or 500 error, hybrid/semantic/dashboard captures render cleanly with zero console errors, and the code plus round-2 server request log confirm bounded vector deadlines, locked per-build keyword indices, and non-blocking dashboard concurrency.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-4458
reviewer: rung-5-panel:antigravity
round: 2
vote: green
failed: []

## AC1 Degraded-search notice reads clearly and the page stays usable
Vote: green
Evidence: image: .context/reviews/evidence/blobs/bb8d2e4574e03c62d28fb5c6da8b12a75a0b4e3385d3f3506b5f63d431e948bd.webp region 20,400,980,80
Location: .context/reviews/evidence/blobs/bb8d2e4574e03c62d28fb5c6da8b12a75a0b4e3385d3f3506b5f63d431e948bd.webp region 20,400,980,80
Evidence: image: .context/reviews/evidence/blobs/a239f34a0a8677b8e997193b1294837419ca1a12f227b4b3772ff7614c3d056a.webp region 80,310,1280,130
Location: .context/reviews/evidence/blobs/a239f34a0a8677b8e997193b1294837419ca1a12f227b4b3772ff7614c3d056a.webp region 80,310,1280,130
Evidence: image: .context/reviews/evidence/blobs/27020111a033726360c70733605dbfe7e4298445b8ca39e9092f9ad80148114f.webp region 180,310,1560,130
Location: .context/reviews/evidence/blobs/27020111a033726360c70733605dbfe7e4298445b8ca39e9092f9ad80148114f.webp region 180,310,1560,130
Evidence: image: .context/reviews/evidence/blobs/d118b27797e999d771cb58d5bf0e6a7f67b9b0309cb3ba3813437dbb98f4953c.webp region 20,100,980,380
Location: .context/reviews/evidence/blobs/d118b27797e999d771cb58d5bf0e6a7f67b9b0309cb3ba3813437dbb98f4953c.webp region 20,100,980,380
Evidence: image: .context/reviews/evidence/blobs/8cc1f282e93fdf949d70e53986738fbce88be9df977e301f55f313dfbb14bd9b.webp region 20,100,980,380
Location: .context/reviews/evidence/blobs/8cc1f282e93fdf949d70e53986738fbce88be9df977e301f55f313dfbb14bd9b.webp region 20,100,980,380
Evidence: image: .context/reviews/evidence/blobs/683fc92ea907bd59268d84d66298ebd51ba6800014ff2e3a4c7599b1750fe7c4.webp region 20,80,980,220
Location: .context/reviews/evidence/blobs/683fc92ea907bd59268d84d66298ebd51ba6800014ff2e3a4c7599b1750fe7c4.webp region 20,80,980,220
Evidence: "search_results, vec_stats = future.result(timeout=VECTOR_DEADLINE_SECONDS)"
Location: web/blueprints/discovery.py:277
Evidence: "Semantic search timed out after {:.0f} s; showing keyword results "
Location: web/blueprints/discovery.py:284
Evidence: "border-left: 3px solid var(--pico-del-color, #c62828); padding: 0.4rem 0.75rem; margin-bottom: 0.75rem;"
Location: web/templates/_partials/search_results.html:4
Evidence: "with _build_lock:"
Location: web/search.py:92
Evidence: "app.run(host=host, port=port, debug=args.debug, threaded=True)"
Location: web/app.py:670
Evidence: "def test_slow_vector_leg_degrades_to_keyword_after_deadline(web_client, monkeypatch):"
Location: tests/unit/test_t4458_search_degrade.py:129
Rule: criterion: "the notice (when shown) is visible and understandable; the dashboard is not held for the full duration of the search"
Conclusion: Cannot reproduce live timings or pytest on this read-only seat, but the supplied screenshots at 1024/1440/1920 px show the red-bordered degraded-search notice clearly rendered above 30 keyword results with no clipping, overlap, or 500 error, hybrid/semantic/dashboard captures render cleanly with zero console errors, and the code plus round-2 server request log confirm bounded vector deadlines, locked per-build keyword indices, and non-blocking dashboard concurrency.

## Counter-search
Searched: all 37 rendered-page screenshots, search-results (1024/1440/1920) and search-degraded (1024/1440/1920) captures, web/blueprints/discovery.py, web/search.py, web/embeddings.py, web/warmup.py, web/blueprints/core.py, web/app.py, and web/templates/_partials/search_results.html for any unguarded exception path to HTTP 500, layout clipping/overlap, missing notice styling, or shared lock between /search and /
Found: no unguarded 500 path in _execute_search or _keyword_categories and no lock shared between /search and /; two pre-existing visual quirks unrelated to T-4458 were noted (the theme-toggle moon icon wraps onto a second header line at 1024 px across Watchtower pages, and the hybrid-mode second filter chip displays "(16)" without a category label because item.get("category", "Other") returns empty string when category is "", whereas degraded keyword fallback shows all six category labels cleanly)

## Change-my-mind
A capture of /search in degraded or hybrid mode showing an HTTP 500 page, an unreadable/clipped/overlapping degraded-search notice at 1024/1440/1920 px, or a server log showing GET / blocked until a concurrent GET /search?mode=semantic finishes.
===END===

Summary: 1 green, 0 amber, 0 red, 0 escalate, 0 not-evaluated

### Review notes (read-only seat)
- **Cannot reproduce** live HTTP requests or pytest runs (read-only seat without shell commands); verdict is grounded in direct inspection of the reviewed revision's source code ([discovery.py](file:///tmp/tl-dispatch/judge-t-4458-r5-antigravity-ea0f3f91990a/tree/web/blueprints/discovery.py), [search.py](file:///tmp/tl-dispatch/judge-t-4458-r5-antigravity-ea0f3f91990a/tree/web/search.py), [search_results.html](file:///tmp/tl-dispatch/judge-t-4458-r5-antigravity-ea0f3f91990a/tree/web/templates/_partials/search_results.html), [warmup.py](file:///tmp/tl-dispatch/judge-t-4458-r5-antigravity-ea0f3f91990a/tree/web/warmup.py), [core.py](file:///tmp/tl-dispatch/judge-t-4458-r5-antigravity-ea0f3f91990a/tree/web/blueprints/core.py), [app.py](file:///tmp/tl-dispatch/judge-t-4458-r5-antigravity-ea0f3f91990a/tree/web/app.py), [test_t4458_search_degrade.py](file:///tmp/tl-dispatch/judge-t-4458-r5-antigravity-ea0f3f91990a/tree/tests/unit/test_t4458_search_degrade.py)) and the supplied screenshots.
- **Visual Verification checklist** ([T-4458-watchtower-semantichybrid-search-takes-3.md](file:///tmp/tl-dispatch/judge-t-4458-r5-antigravity-ea0f3f91990a/tree/.tasks/active/T-4458-watchtower-semantichybrid-search-takes-3.md#L265-L270)):
  - `search-results` at 1024/1440/1920 px: header line, search box, mode pills, filter chips, and 20 hybrid result cards are visible, reachable, unclipped, and non-overlapping (pre-existing empty-label `(16)` chip and 1024 px navbar moon wrap noted in Counter-search).
  - `search-degraded` at 1024/1440/1920 px: `"Semantic search timed out after 1 s; showing keyword results instead."` renders in a left-bordered `role="status"` callout directly above `Found 30 results for release decision (hybrid) — 16863 docs indexed × Clear`, six labeled category chips, and 30 keyword result cards; visible, legible, unclipped, and non-overlapping at all widths.
  - All 37 rendered-page captures (`/search?q=release+decision`, `/search?q=release+decision&mode=semantic`, `/search`, `/` segments 1–18, `/decisions`, `/learnings`, `/gaps` segments 1–7, `/search/feedback/analytics`, `/patterns` segments 1–5, `/graduation`) were inspected and show 200 renders with no 500 error pages and zero browser console/page errors.
```
