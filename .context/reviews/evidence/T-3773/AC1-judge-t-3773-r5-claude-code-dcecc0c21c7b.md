===VERDICT===
format: verdict/1
task: T-3773
reviewer: reviewer-judge-t-3773-r5-claude-code-dcecc0c21c7b:claude-code
round: 1
vote: green
failed: []

## AC1 Watchtower config page shows the estate setting with readable help text
Vote: green
Evidence: image: .context/reviews/evidence/blobs/194ffa57b6487df64a158603cd91308f6a8112f1d3f7b91ebf3cef40eb28379f.webp region 40,585,1200,183
Location: .context/reviews/evidence/blobs/194ffa57b6487df64a158603cd91308f6a8112f1d3f7b91ebf3cef40eb28379f.webp region 40,585,1200,183
Evidence: image: .context/reviews/evidence/blobs/20165b56f7fb5349d359c6797f78e745b450e2b133b27319077f5045496f0cb5.webp region 0,0,1024,328
Location: .context/reviews/evidence/blobs/20165b56f7fb5349d359c6797f78e745b450e2b133b27319077f5045496f0cb5.webp region 0,0,1024,328
Evidence: image: .context/reviews/evidence/blobs/0ce1265ce0560d15bee966aedb6677917d362b771da814ac80576dff8eb85a0b.webp region 0,0,1440,184
Location: .context/reviews/evidence/blobs/0ce1265ce0560d15bee966aedb6677917d362b771da814ac80576dff8eb85a0b.webp region 0,0,1440,184
Evidence: image: .context/reviews/evidence/blobs/2bfff705b456a333c4865b653d3ea357e428619204e2da95375af65cd72d7c09.webp region 0,0,1920,136
Location: .context/reviews/evidence/blobs/2bfff705b456a333c4865b653d3ea357e428619204e2da95375af65cd72d7c09.webp region 0,0,1920,136
Evidence: "review backends in the project's committed, non-vendored .context/estate/review-backends.yaml carry estate: <id> and are refused at use (fw review credential, isolated-run, review dispatch) unless this matches. Empty = no estate: only the shipped generic backends."
Location: web/blueprints/config.py:17
Rule: criterion: "The row is present with this project's value (ring20, source file); its help text says review backends in the committed, non-vendored estate file are refused at use unless this matches, and that empty means only the shipped generic backends; nothing is cut off and the row matches its neighbours."
Conclusion: At 1024, 1440 and 1920 px and in the full-page capture, the FW_ESTATE row shows ring20 with a green FILE badge and the full help text with both required clauses, wraps without clipping, and uses the same columns, fonts, badge and divider as FW_PORT and FW_WATCHTOWER_ENSURE beside it.

## Counter-search
Searched: all 15 full-page /config segments and the three crops, looking for a clipped or overlapping description, a missing value or badge, or column misalignment. Also checked config.py and lib/config.sh to confirm the key is ESTATE, shown with the same FW_ prefix as every other row
Found: no clipping or overlap at any width; the Default cell is blank because the default is empty, as for other empty-default rows such as FW_RAIL_PROJECT_LABEL; every row uses the FW_ prefix, so FW_ESTATE is the ESTATE row

## Change-my-mind
A capture in which the FW_ESTATE description is cut off or overlaps the badge column, or in which the value is not ring20 or the badge is not FILE.
===END===
Notes: I did not re-run the capture; I judged the supplied images.
