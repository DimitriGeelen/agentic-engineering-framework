===VERDICT===
format: verdict/1
task: T-2768
reviewer: reviewer-judge-t-2768-r3-5ec3fc06f16d
round: 1
vote: green
failed: []

## AC1 Designer not-yet-synced placeholder reads as a usable next step
Vote: green
Evidence: image: .context/reviews/evidence/blobs/c271c2e44d794bc98948c88a640f5dc007efe8ff2182516fac7115142e24fc51.webp region 192,215,640,165
Location: .context/reviews/evidence/blobs/c271c2e44d794bc98948c88a640f5dc007efe8ff2182516fac7115142e24fc51.webp region 192,215,640,165
Evidence: image: .context/reviews/evidence/blobs/63629721056913af32050ca8512f981a3677245005e79e192f2ee82ee14f2cbb.webp region 400,215,640,210
Location: .context/reviews/evidence/blobs/63629721056913af32050ca8512f981a3677245005e79e192f2ee82ee14f2cbb.webp region 400,215,640,210
Evidence: image: .context/reviews/evidence/blobs/a021ad6a963bb553734fd3758f09fea089ed220d9f34e5f17ef3e21c8117f38e.webp region 640,215,640,210
Location: .context/reviews/evidence/blobs/a021ad6a963bb553734fd3758f09fea089ed220d9f34e5f17ef3e21c8117f38e.webp region 640,215,640,210
Evidence: "<code>{origin}</code>. <strong>Precondition:</strong> that origin is a LAN repo; it"
Location: web/blueprints/designer.py:60
Evidence: "PRECONDITION: that origin is a LAN repo; it must be reachable from this host"
Location: agents/designer/designer.sh:129
Rule: criterion: "three numbered sources (fw designer install, fw designer sync --from-tag with the pin's origin and a bold Precondition: ..., fw designer sync --from <file>), and the sha256 line; nothing clipped or running off the right edge at any width; you would know which command to run"
Conclusion: At 1024, 1440 and 1920 px the page shows the three numbered sources with the ssh origin and a bold "Precondition:" LAN-reachability note, plus the sha256 line, all within a centred 40rem column with no clipping, and the text matches the CLI's _not_synced_guidance.

## Counter-search
Searched: all three width captures for text past the right edge, truncated lines or overlap; the /designer page blob d058159e (vendored editor, the framework repo has the build so it is not the placeholder); designer.sh _not_synced_guidance for drift from _placeholder()
Found: no clipping at any width (longest line, the ssh origin, wraps inside the column); the d058159e capture shows the vendored editor as expected; CLI and page list the same three sources in the same order with the same precondition

## Change-my-mind
A capture at any of the three widths where a source line or the ssh origin runs past the right edge, or a pin where the origin renders as the unset fallback while the pin defines source_origin.
===END===

Notes: blob d058159e (/designer in the framework repo) shows the vendored editor with an Open project map dialog, not the placeholder; consistent with the criterion's step 2 note. The two 404 console errors on /designer belong to that editor page, not the placeholder. Live run not attempted (images judged as supplied).
