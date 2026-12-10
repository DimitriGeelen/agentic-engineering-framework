# Reviewer evidence — T-4458 AC#1

- dispatch: `judge-t-4458-r5-codex-6fc4aa800b27`
- worker kind: `codex` (vendor `openai`, model `gpt-6-astra`)
- seat: `codex`
- reviewed revision: `3462f7cc748571786177f36b8edc01049f962bde`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `d808b387c7389af14ec89de0e77f5aea11017187d4c69f446f1707d28a060c7e`
- result.md sha256: `1aa6c2d1fe2b53c9254c47550e387644de5c3b82dfd87aa79290def942d1cff4`

## The worker's verdict block

```
## AC1 Degraded-search notice reads clearly and the page stays usable
Vote: green
Evidence: image: .context/reviews/evidence/blobs/bb8d2e4574e03c62d28fb5c6da8b12a75a0b4e3385d3f3506b5f63d431e948bd.webp region 37,305,951,376
Location: .context/reviews/evidence/blobs/bb8d2e4574e03c62d28fb5c6da8b12a75a0b4e3385d3f3506b5f63d431e948bd.webp region 37,305,951,376
Evidence: image: .context/reviews/evidence/blobs/8c038abeb75f25605d1f134f4c85573c90efa3d62640bd55a7e052b936ace15b.webp region 0,0,1024,1000
Location: .context/reviews/evidence/blobs/8c038abeb75f25605d1f134f4c85573c90efa3d62640bd55a7e052b936ace15b.webp region 0,0,1024,1000
Evidence: image: .context/reviews/evidence/blobs/0d1f131a4a6a26eab2300f43ca30ffbf4c9e31ffd2d1679c75f84ec6525a617f.webp region 0,0,1024,1000
Location: .context/reviews/evidence/blobs/0d1f131a4a6a26eab2300f43ca30ffbf4c9e31ffd2d1679c75f84ec6525a617f.webp region 0,0,1024,1000
Evidence: image: .context/reviews/evidence/blobs/b42acec6425420e0928457366d1fbd84f384cc112c459e6ecd16ea92e1e9b950.webp region 0,0,1024,1000
Location: .context/reviews/evidence/blobs/b42acec6425420e0928457366d1fbd84f384cc112c459e6ecd16ea92e1e9b950.webp region 0,0,1024,1000
Evidence: image: .context/reviews/evidence/blobs/ae94423ca3365221bfcebdf01240668d46223fc2f94364927b6b21a692dc4cd5.webp region 0,0,1024,352
Location: .context/reviews/evidence/blobs/ae94423ca3365221bfcebdf01240668d46223fc2f94364927b6b21a692dc4cd5.webp region 0,0,1024,352
Evidence: image: .context/reviews/evidence/blobs/a239f34a0a8677b8e997193b1294837419ca1a12f227b4b3772ff7614c3d056a.webp region 0,0,1440,3762
Location: .context/reviews/evidence/blobs/a239f34a0a8677b8e997193b1294837419ca1a12f227b4b3772ff7614c3d056a.webp region 0,0,1440,3762
Evidence: image: .context/reviews/evidence/blobs/27020111a033726360c70733605dbfe7e4298445b8ca39e9092f9ad80148114f.webp region 0,0,1920,3762
Location: .context/reviews/evidence/blobs/27020111a033726360c70733605dbfe7e4298445b8ca39e9092f9ad80148114f.webp region 0,0,1920,3762
Evidence: image: .context/reviews/evidence/blobs/6e8d6b53b10d7bb7cfd58f34b6f9351b96e159f5594b2a3c76a804f2259fc833.webp region 0,0,1024,2999
Location: .context/reviews/evidence/blobs/6e8d6b53b10d7bb7cfd58f34b6f9351b96e159f5594b2a3c76a804f2259fc833.webp region 0,0,1024,2999
Evidence: image: .context/reviews/evidence/blobs/ae184825184d4ab7ac13e1c3fe896e3f5f822f2eb2e8966fca77d038f12b9919.webp region 0,0,1440,2670
Location: .context/reviews/evidence/blobs/ae184825184d4ab7ac13e1c3fe896e3f5f822f2eb2e8966fca77d038f12b9919.webp region 0,0,1440,2670
Evidence: image: .context/reviews/evidence/blobs/a594aa6e8b4c5d5dd5576d076522a4cc9c49ebd92d4c46a9962808824e29d4f7.webp region 0,0,1920,2670
Location: .context/reviews/evidence/blobs/a594aa6e8b4c5d5dd5576d076522a4cc9c49ebd92d4c46a9962808824e29d4f7.webp region 0,0,1920,2670
Evidence: image: .context/reviews/evidence/blobs/d118b27797e999d771cb58d5bf0e6a7f67b9b0309cb3ba3813437dbb98f4953c.webp region 0,0,1280,2670
Location: .context/reviews/evidence/blobs/d118b27797e999d771cb58d5bf0e6a7f67b9b0309cb3ba3813437dbb98f4953c.webp region 0,0,1280,2670
Evidence: image: .context/reviews/evidence/blobs/8cc1f282e93fdf949d70e53986738fbce88be9df977e301f55f313dfbb14bd9b.webp region 0,0,1280,1730
Location: .context/reviews/evidence/blobs/8cc1f282e93fdf949d70e53986738fbce88be9df977e301f55f313dfbb14bd9b.webp region 0,0,1280,1730
Evidence: image: .context/reviews/evidence/blobs/c0f37254db2202e00961aa8d5f44bcdf746a0749f1b0ce342141a8f04a70a8f5.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/c0f37254db2202e00961aa8d5f44bcdf746a0749f1b0ce342141a8f04a70a8f5.webp region 0,0,1280,900
Evidence: "[10/Dec/2026 17:31:07] \"GET /?probe=t4458-concurrency-probe-1796920264 HTTP/1.1\" 200"
Location: .tasks/active/T-4458-watchtower-semantichybrid-search-takes-3.md:219
Evidence: "[10/Dec/2026 17:31:09] \"GET /search?q=[redacted]&mode=semantic HTTP/1.1\" 200"
Location: .tasks/active/T-4458-watchtower-semantichybrid-search-takes-3.md:219
Evidence: image: .context/reviews/evidence/blobs/683fc92ea907bd59268d84d66298ebd51ba6800014ff2e3a4c7599b1750fe7c4.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/683fc92ea907bd59268d84d66298ebd51ba6800014ff2e3a4c7599b1750fe7c4.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/79ef688a9de8f7caaae1d38a275d167670b1f56fc4ca496624f5dc96eb498757.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/79ef688a9de8f7caaae1d38a275d167670b1f56fc4ca496624f5dc96eb498757.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/f425c42b0ec07824f3db7e24f02a85313d1704780e3add6c40479743ffbeab3d.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/f425c42b0ec07824f3db7e24f02a85313d1704780e3add6c40479743ffbeab3d.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/0d5d82fcca5aeccd1028aa5f3a7475651629a8bfd81a82585c5be0fe729065a5.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/0d5d82fcca5aeccd1028aa5f3a7475651629a8bfd81a82585c5be0fe729065a5.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/0e6908c990f9345d7ca3ea95825e7b65fde0cf02f22aae9eed872f51ceb2eade.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/0e6908c990f9345d7ca3ea95825e7b65fde0cf02f22aae9eed872f51ceb2eade.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/e82ef2104ac5bc9baf120846d1f581ac46f39b29efdd3aae767c3f48f9c18fa8.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/e82ef2104ac5bc9baf120846d1f581ac46f39b29efdd3aae767c3f48f9c18fa8.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/d788836e2fd3f76c3d972555df6b509489f9071bb7807bf29c12b681301d41aa.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/d788836e2fd3f76c3d972555df6b509489f9071bb7807bf29c12b681301d41aa.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/183f5d11fb183b52c78edba38ac7a5be4169ba0bb0c600b9098cb29242749993.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/183f5d11fb183b52c78edba38ac7a5be4169ba0bb0c600b9098cb29242749993.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/c12c7eaef825d1c6fc7515cae8cc4104f70ce56afe21d0cce6ee294999c8f1cf.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/c12c7eaef825d1c6fc7515cae8cc4104f70ce56afe21d0cce6ee294999c8f1cf.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/54d02442b23767496d31ed090b627ad256e2719befc8eeeea8154102e8908a81.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/54d02442b23767496d31ed090b627ad256e2719befc8eeeea8154102e8908a81.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/005ff0445eb7a02cbd42e21d96460f867282c124c922e619ad8fcdca739449c8.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/005ff0445eb7a02cbd42e21d96460f867282c124c922e619ad8fcdca739449c8.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/11759cef5201babd95246f910b543fa53ec3e26ac2e0cf9303b36521d322b5ea.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/11759cef5201babd95246f910b543fa53ec3e26ac2e0cf9303b36521d322b5ea.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/668227f7a3e51270f8cca70d3e1f0233957b40c49bdca679369d46b27e0fffea.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/668227f7a3e51270f8cca70d3e1f0233957b40c49bdca679369d46b27e0fffea.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/9138209f7da0f053a4e851f2adc0682174a941d06a842595363e43251856526b.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/9138209f7da0f053a4e851f2adc0682174a941d06a842595363e43251856526b.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/9d7f43a0c9afbd3adee589a1fd70b838e3ad5d0ebebf710468e3a83c7e97b6e3.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/9d7f43a0c9afbd3adee589a1fd70b838e3ad5d0ebebf710468e3a83c7e97b6e3.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/09903703437de065bfaf7157b183d410fb151fb01c719156f0020d6220132f18.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/09903703437de065bfaf7157b183d410fb151fb01c719156f0020d6220132f18.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/3a46c638f882aa1d91c00d57461f1365d2ab5f27174ee2c1d32a4ba8b81208be.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/3a46c638f882aa1d91c00d57461f1365d2ab5f27174ee2c1d32a4ba8b81208be.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/8aae62b25067015a4ddf0b7e52909df7637c9a2f5182e8d2c0e3e3090bdfa1bf.webp region 0,0,1280,700
Location: .context/reviews/evidence/blobs/8aae62b25067015a4ddf0b7e52909df7637c9a2f5182e8d2c0e3e3090bdfa1bf.webp region 0,0,1280,700
Evidence: image: .context/reviews/evidence/blobs/6133f584012610c71d588235c58494735ef479c907dc959f5e1496f3fd139e6c.webp region 0,0,1280,1169
Location: .context/reviews/evidence/blobs/6133f584012610c71d588235c58494735ef479c907dc959f5e1496f3fd139e6c.webp region 0,0,1280,1169
Evidence: image: .context/reviews/evidence/blobs/9e1b353d7596ff49337e0e82bfa7717f669fab7df87b5bbe7f9cba012dccf2ce.webp region 0,0,1280,1173
Location: .context/reviews/evidence/blobs/9e1b353d7596ff49337e0e82bfa7717f669fab7df87b5bbe7f9cba012dccf2ce.webp region 0,0,1280,1173
Evidence: image: .context/reviews/evidence/blobs/595a151fa5013540eec09beec590132a02bf7ec32f075ab92a91e89f70aada8c.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/595a151fa5013540eec09beec590132a02bf7ec32f075ab92a91e89f70aada8c.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/c02ecd75242ffc848209ba12570b2d1c96f37bd02337a76bb75b56bf51535d42.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/c02ecd75242ffc848209ba12570b2d1c96f37bd02337a76bb75b56bf51535d42.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/483a3da101acc1b83e9d5bc64d873de1bdd46953686aa98558df6016960429cc.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/483a3da101acc1b83e9d5bc64d873de1bdd46953686aa98558df6016960429cc.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/0d116a219a300c6605b34bac69936857fb6939a15ad7f76d52965dc922101fb0.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/0d116a219a300c6605b34bac69936857fb6939a15ad7f76d52965dc922101fb0.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/6454dadec668fa5648c62f570da79222b103f4c4527115c47badee4afd03de14.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/6454dadec668fa5648c62f570da79222b103f4c4527115c47badee4afd03de14.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/1892f7f0ca7928e968168ed5d433ebeda5bad6ea7e68f159f4c115c20a5f627b.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/1892f7f0ca7928e968168ed5d433ebeda5bad6ea7e68f159f4c115c20a5f627b.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/9e11e0a693b3b26132ae901a7bfe8c63431a78c34f2cfecf02dbb48f65298aac.webp region 0,0,1280,215
Location: .context/reviews/evidence/blobs/9e11e0a693b3b26132ae901a7bfe8c63431a78c34f2cfecf02dbb48f65298aac.webp region 0,0,1280,215
Evidence: image: .context/reviews/evidence/blobs/94da33f4dc6e811b7bbb355e28ee821900e794f339f692707d8bab56c10dc232.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/94da33f4dc6e811b7bbb355e28ee821900e794f339f692707d8bab56c10dc232.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/41d9314322bb9fc9b92b69a68b21830e60800b8f970485bf136cf12d9d4de977.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/41d9314322bb9fc9b92b69a68b21830e60800b8f970485bf136cf12d9d4de977.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/5790da3b8cca0ce9b221d0f2a7fbe75f70132a38eced98ae45f7a9e8b1e2611f.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/5790da3b8cca0ce9b221d0f2a7fbe75f70132a38eced98ae45f7a9e8b1e2611f.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/b3cd2b3ef0211433d20e999e199a8ddec25bcf165a8a6149e7a4211e1a8f5ba5.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/b3cd2b3ef0211433d20e999e199a8ddec25bcf165a8a6149e7a4211e1a8f5ba5.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/76fadcda00eadbd92736673f5e3716150f62948488f9f3ab47738cb7d9da792a.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/76fadcda00eadbd92736673f5e3716150f62948488f9f3ab47738cb7d9da792a.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/341a04c5722a440784f9620a032136a1812206626c9dc24ae1cdcfe6cdf1632d.webp region 0,0,1280,668
Location: .context/reviews/evidence/blobs/341a04c5722a440784f9620a032136a1812206626c9dc24ae1cdcfe6cdf1632d.webp region 0,0,1280,668
Evidence: image: .context/reviews/evidence/blobs/e0e5b03396623b8b6b3c20517328a0a06a0fcdf2fb23bb43e46400ddeaeceadb.webp region 0,0,1280,1272
Location: .context/reviews/evidence/blobs/e0e5b03396623b8b6b3c20517328a0a06a0fcdf2fb23bb43e46400ddeaeceadb.webp region 0,0,1280,1272
Rule: AC1 requires a readable timeout notice above keyword results when degraded, normal results otherwise, no blank 500 page, and the dashboard completing without waiting for the entire semantic search.
Conclusion: The supplied captures show normal results and a clear degraded notice with unobscured search controls, filter chips and result cards at 1024, 1440 and 1920 pixels, while the supplied completion-log excerpts place the dashboard response two seconds before the semantic-search response, satisfying AC1 on the provided evidence.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-4458
reviewer: codex
round: 1
vote: green
failed: []

## AC1 Degraded-search notice reads clearly and the page stays usable
Vote: green
Evidence: image: .context/reviews/evidence/blobs/bb8d2e4574e03c62d28fb5c6da8b12a75a0b4e3385d3f3506b5f63d431e948bd.webp region 37,305,951,376
Location: .context/reviews/evidence/blobs/bb8d2e4574e03c62d28fb5c6da8b12a75a0b4e3385d3f3506b5f63d431e948bd.webp region 37,305,951,376
Evidence: image: .context/reviews/evidence/blobs/8c038abeb75f25605d1f134f4c85573c90efa3d62640bd55a7e052b936ace15b.webp region 0,0,1024,1000
Location: .context/reviews/evidence/blobs/8c038abeb75f25605d1f134f4c85573c90efa3d62640bd55a7e052b936ace15b.webp region 0,0,1024,1000
Evidence: image: .context/reviews/evidence/blobs/0d1f131a4a6a26eab2300f43ca30ffbf4c9e31ffd2d1679c75f84ec6525a617f.webp region 0,0,1024,1000
Location: .context/reviews/evidence/blobs/0d1f131a4a6a26eab2300f43ca30ffbf4c9e31ffd2d1679c75f84ec6525a617f.webp region 0,0,1024,1000
Evidence: image: .context/reviews/evidence/blobs/b42acec6425420e0928457366d1fbd84f384cc112c459e6ecd16ea92e1e9b950.webp region 0,0,1024,1000
Location: .context/reviews/evidence/blobs/b42acec6425420e0928457366d1fbd84f384cc112c459e6ecd16ea92e1e9b950.webp region 0,0,1024,1000
Evidence: image: .context/reviews/evidence/blobs/ae94423ca3365221bfcebdf01240668d46223fc2f94364927b6b21a692dc4cd5.webp region 0,0,1024,352
Location: .context/reviews/evidence/blobs/ae94423ca3365221bfcebdf01240668d46223fc2f94364927b6b21a692dc4cd5.webp region 0,0,1024,352
Evidence: image: .context/reviews/evidence/blobs/a239f34a0a8677b8e997193b1294837419ca1a12f227b4b3772ff7614c3d056a.webp region 0,0,1440,3762
Location: .context/reviews/evidence/blobs/a239f34a0a8677b8e997193b1294837419ca1a12f227b4b3772ff7614c3d056a.webp region 0,0,1440,3762
Evidence: image: .context/reviews/evidence/blobs/27020111a033726360c70733605dbfe7e4298445b8ca39e9092f9ad80148114f.webp region 0,0,1920,3762
Location: .context/reviews/evidence/blobs/27020111a033726360c70733605dbfe7e4298445b8ca39e9092f9ad80148114f.webp region 0,0,1920,3762
Evidence: image: .context/reviews/evidence/blobs/6e8d6b53b10d7bb7cfd58f34b6f9351b96e159f5594b2a3c76a804f2259fc833.webp region 0,0,1024,2999
Location: .context/reviews/evidence/blobs/6e8d6b53b10d7bb7cfd58f34b6f9351b96e159f5594b2a3c76a804f2259fc833.webp region 0,0,1024,2999
Evidence: image: .context/reviews/evidence/blobs/ae184825184d4ab7ac13e1c3fe896e3f5f822f2eb2e8966fca77d038f12b9919.webp region 0,0,1440,2670
Location: .context/reviews/evidence/blobs/ae184825184d4ab7ac13e1c3fe896e3f5f822f2eb2e8966fca77d038f12b9919.webp region 0,0,1440,2670
Evidence: image: .context/reviews/evidence/blobs/a594aa6e8b4c5d5dd5576d076522a4cc9c49ebd92d4c46a9962808824e29d4f7.webp region 0,0,1920,2670
Location: .context/reviews/evidence/blobs/a594aa6e8b4c5d5dd5576d076522a4cc9c49ebd92d4c46a9962808824e29d4f7.webp region 0,0,1920,2670
Evidence: image: .context/reviews/evidence/blobs/d118b27797e999d771cb58d5bf0e6a7f67b9b0309cb3ba3813437dbb98f4953c.webp region 0,0,1280,2670
Location: .context/reviews/evidence/blobs/d118b27797e999d771cb58d5bf0e6a7f67b9b0309cb3ba3813437dbb98f4953c.webp region 0,0,1280,2670
Evidence: image: .context/reviews/evidence/blobs/8cc1f282e93fdf949d70e53986738fbce88be9df977e301f55f313dfbb14bd9b.webp region 0,0,1280,1730
Location: .context/reviews/evidence/blobs/8cc1f282e93fdf949d70e53986738fbce88be9df977e301f55f313dfbb14bd9b.webp region 0,0,1280,1730
Evidence: image: .context/reviews/evidence/blobs/c0f37254db2202e00961aa8d5f44bcdf746a0749f1b0ce342141a8f04a70a8f5.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/c0f37254db2202e00961aa8d5f44bcdf746a0749f1b0ce342141a8f04a70a8f5.webp region 0,0,1280,900
Evidence: "[10/Dec/2026 17:31:07] \"GET /?probe=t4458-concurrency-probe-1796920264 HTTP/1.1\" 200"
Location: .tasks/active/T-4458-watchtower-semantichybrid-search-takes-3.md:219
Evidence: "[10/Dec/2026 17:31:09] \"GET /search?q=[redacted]&mode=semantic HTTP/1.1\" 200"
Location: .tasks/active/T-4458-watchtower-semantichybrid-search-takes-3.md:219
Evidence: image: .context/reviews/evidence/blobs/683fc92ea907bd59268d84d66298ebd51ba6800014ff2e3a4c7599b1750fe7c4.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/683fc92ea907bd59268d84d66298ebd51ba6800014ff2e3a4c7599b1750fe7c4.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/79ef688a9de8f7caaae1d38a275d167670b1f56fc4ca496624f5dc96eb498757.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/79ef688a9de8f7caaae1d38a275d167670b1f56fc4ca496624f5dc96eb498757.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/f425c42b0ec07824f3db7e24f02a85313d1704780e3add6c40479743ffbeab3d.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/f425c42b0ec07824f3db7e24f02a85313d1704780e3add6c40479743ffbeab3d.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/0d5d82fcca5aeccd1028aa5f3a7475651629a8bfd81a82585c5be0fe729065a5.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/0d5d82fcca5aeccd1028aa5f3a7475651629a8bfd81a82585c5be0fe729065a5.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/0e6908c990f9345d7ca3ea95825e7b65fde0cf02f22aae9eed872f51ceb2eade.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/0e6908c990f9345d7ca3ea95825e7b65fde0cf02f22aae9eed872f51ceb2eade.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/e82ef2104ac5bc9baf120846d1f581ac46f39b29efdd3aae767c3f48f9c18fa8.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/e82ef2104ac5bc9baf120846d1f581ac46f39b29efdd3aae767c3f48f9c18fa8.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/d788836e2fd3f76c3d972555df6b509489f9071bb7807bf29c12b681301d41aa.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/d788836e2fd3f76c3d972555df6b509489f9071bb7807bf29c12b681301d41aa.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/183f5d11fb183b52c78edba38ac7a5be4169ba0bb0c600b9098cb29242749993.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/183f5d11fb183b52c78edba38ac7a5be4169ba0bb0c600b9098cb29242749993.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/c12c7eaef825d1c6fc7515cae8cc4104f70ce56afe21d0cce6ee294999c8f1cf.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/c12c7eaef825d1c6fc7515cae8cc4104f70ce56afe21d0cce6ee294999c8f1cf.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/54d02442b23767496d31ed090b627ad256e2719befc8eeeea8154102e8908a81.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/54d02442b23767496d31ed090b627ad256e2719befc8eeeea8154102e8908a81.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/005ff0445eb7a02cbd42e21d96460f867282c124c922e619ad8fcdca739449c8.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/005ff0445eb7a02cbd42e21d96460f867282c124c922e619ad8fcdca739449c8.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/11759cef5201babd95246f910b543fa53ec3e26ac2e0cf9303b36521d322b5ea.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/11759cef5201babd95246f910b543fa53ec3e26ac2e0cf9303b36521d322b5ea.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/668227f7a3e51270f8cca70d3e1f0233957b40c49bdca679369d46b27e0fffea.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/668227f7a3e51270f8cca70d3e1f0233957b40c49bdca679369d46b27e0fffea.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/9138209f7da0f053a4e851f2adc0682174a941d06a842595363e43251856526b.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/9138209f7da0f053a4e851f2adc0682174a941d06a842595363e43251856526b.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/9d7f43a0c9afbd3adee589a1fd70b838e3ad5d0ebebf710468e3a83c7e97b6e3.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/9d7f43a0c9afbd3adee589a1fd70b838e3ad5d0ebebf710468e3a83c7e97b6e3.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/09903703437de065bfaf7157b183d410fb151fb01c719156f0020d6220132f18.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/09903703437de065bfaf7157b183d410fb151fb01c719156f0020d6220132f18.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/3a46c638f882aa1d91c00d57461f1365d2ab5f27174ee2c1d32a4ba8b81208be.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/3a46c638f882aa1d91c00d57461f1365d2ab5f27174ee2c1d32a4ba8b81208be.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/8aae62b25067015a4ddf0b7e52909df7637c9a2f5182e8d2c0e3e3090bdfa1bf.webp region 0,0,1280,700
Location: .context/reviews/evidence/blobs/8aae62b25067015a4ddf0b7e52909df7637c9a2f5182e8d2c0e3e3090bdfa1bf.webp region 0,0,1280,700
Evidence: image: .context/reviews/evidence/blobs/6133f584012610c71d588235c58494735ef479c907dc959f5e1496f3fd139e6c.webp region 0,0,1280,1169
Location: .context/reviews/evidence/blobs/6133f584012610c71d588235c58494735ef479c907dc959f5e1496f3fd139e6c.webp region 0,0,1280,1169
Evidence: image: .context/reviews/evidence/blobs/9e1b353d7596ff49337e0e82bfa7717f669fab7df87b5bbe7f9cba012dccf2ce.webp region 0,0,1280,1173
Location: .context/reviews/evidence/blobs/9e1b353d7596ff49337e0e82bfa7717f669fab7df87b5bbe7f9cba012dccf2ce.webp region 0,0,1280,1173
Evidence: image: .context/reviews/evidence/blobs/595a151fa5013540eec09beec590132a02bf7ec32f075ab92a91e89f70aada8c.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/595a151fa5013540eec09beec590132a02bf7ec32f075ab92a91e89f70aada8c.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/c02ecd75242ffc848209ba12570b2d1c96f37bd02337a76bb75b56bf51535d42.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/c02ecd75242ffc848209ba12570b2d1c96f37bd02337a76bb75b56bf51535d42.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/483a3da101acc1b83e9d5bc64d873de1bdd46953686aa98558df6016960429cc.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/483a3da101acc1b83e9d5bc64d873de1bdd46953686aa98558df6016960429cc.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/0d116a219a300c6605b34bac69936857fb6939a15ad7f76d52965dc922101fb0.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/0d116a219a300c6605b34bac69936857fb6939a15ad7f76d52965dc922101fb0.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/6454dadec668fa5648c62f570da79222b103f4c4527115c47badee4afd03de14.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/6454dadec668fa5648c62f570da79222b103f4c4527115c47badee4afd03de14.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/1892f7f0ca7928e968168ed5d433ebeda5bad6ea7e68f159f4c115c20a5f627b.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/1892f7f0ca7928e968168ed5d433ebeda5bad6ea7e68f159f4c115c20a5f627b.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/9e11e0a693b3b26132ae901a7bfe8c63431a78c34f2cfecf02dbb48f65298aac.webp region 0,0,1280,215
Location: .context/reviews/evidence/blobs/9e11e0a693b3b26132ae901a7bfe8c63431a78c34f2cfecf02dbb48f65298aac.webp region 0,0,1280,215
Evidence: image: .context/reviews/evidence/blobs/94da33f4dc6e811b7bbb355e28ee821900e794f339f692707d8bab56c10dc232.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/94da33f4dc6e811b7bbb355e28ee821900e794f339f692707d8bab56c10dc232.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/41d9314322bb9fc9b92b69a68b21830e60800b8f970485bf136cf12d9d4de977.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/41d9314322bb9fc9b92b69a68b21830e60800b8f970485bf136cf12d9d4de977.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/5790da3b8cca0ce9b221d0f2a7fbe75f70132a38eced98ae45f7a9e8b1e2611f.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/5790da3b8cca0ce9b221d0f2a7fbe75f70132a38eced98ae45f7a9e8b1e2611f.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/b3cd2b3ef0211433d20e999e199a8ddec25bcf165a8a6149e7a4211e1a8f5ba5.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/b3cd2b3ef0211433d20e999e199a8ddec25bcf165a8a6149e7a4211e1a8f5ba5.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/76fadcda00eadbd92736673f5e3716150f62948488f9f3ab47738cb7d9da792a.webp region 0,0,1280,900
Location: .context/reviews/evidence/blobs/76fadcda00eadbd92736673f5e3716150f62948488f9f3ab47738cb7d9da792a.webp region 0,0,1280,900
Evidence: image: .context/reviews/evidence/blobs/341a04c5722a440784f9620a032136a1812206626c9dc24ae1cdcfe6cdf1632d.webp region 0,0,1280,668
Location: .context/reviews/evidence/blobs/341a04c5722a440784f9620a032136a1812206626c9dc24ae1cdcfe6cdf1632d.webp region 0,0,1280,668
Evidence: image: .context/reviews/evidence/blobs/e0e5b03396623b8b6b3c20517328a0a06a0fcdf2fb23bb43e46400ddeaeceadb.webp region 0,0,1280,1272
Location: .context/reviews/evidence/blobs/e0e5b03396623b8b6b3c20517328a0a06a0fcdf2fb23bb43e46400ddeaeceadb.webp region 0,0,1280,1272
Rule: AC1 requires a readable timeout notice above keyword results when degraded, normal results otherwise, no blank 500 page, and the dashboard completing without waiting for the entire semantic search.
Conclusion: The supplied captures show normal results and a clear degraded notice with unobscured search controls, filter chips and result cards at 1024, 1440 and 1920 pixels, while the supplied completion-log excerpts place the dashboard response two seconds before the semantic-search response, satisfying AC1 on the provided evidence.

## Counter-search
Searched: All 47 supplied screenshots, both Visual Verification states at every configured width, and the concurrency evidence recorded at task lines 218–219.
Found: No blank 500 page or obscured timeout notice; the 1024-pixel degraded filters wrap cleanly, and result cards continue through the final segment. Normal hybrid results have an unlabeled "(16)" category chip, also acknowledged in the checklist; this does not hide the timeout explanation or prevent reading results. Ancillary learning and graduation tables have narrow wrapped identifier columns. Dashboard coverage ends at row 16000, so unseen lower sections are not certified. Concurrency support is the supplied log transcription, not a fresh measurement or independently inspected raw server log; no app or capture harness was rerun.

## Change-my-mind
A supplied capture showing the timeout notice clipped or covered at a configured width, a blank 500 response for the reviewed search states, or a request trace showing the dashboard blocked until semantic search completed would change this vote.
===END===
```
