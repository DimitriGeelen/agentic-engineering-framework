#!/usr/bin/env python3
"""Component Reference Doc Generator — generates markdown from fabric cards."""

import functools
import yaml
import os
import re
import glob
import sys


def extract_source_header(src_path, max_lines=10):
    """Extract description from source file header comments."""
    if not src_path or not os.path.isfile(src_path):
        return ""
    with open(src_path) as f:
        lines = f.readlines()[:40]
    header_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#!"):
            continue
        if stripped.startswith("# ====") or stripped.startswith("# ---"):
            continue
        if stripped.startswith("# ") and not stripped.startswith("# shellcheck"):
            header_lines.append(stripped.lstrip("# ").rstrip())
        elif header_lines and not stripped.startswith("#"):
            break
    return "\n".join(header_lines[:max_lines])


def extract_claude_section(claude_md_path, name, location):
    """Find matching section in CLAUDE.md for this component."""
    if not os.path.isfile(claude_md_path):
        return ""
    with open(claude_md_path) as f:
        content = f.read()

    search_terms = [name]
    if location:
        search_terms.append(os.path.basename(location))

    for term in search_terms:
        pattern = re.compile(
            r"^###?\s+.*" + re.escape(term) + r".*$",
            re.MULTILINE | re.IGNORECASE,
        )
        match = pattern.search(content)
        if not match:
            continue

        heading_level = len(match.group().split()[0])
        rest = content[match.end():]
        end_pattern = re.compile(r"^#{1," + str(heading_level) + r"}\s", re.MULTILINE)
        end_match = end_pattern.search(rest)
        section = rest[: end_match.start()].strip() if end_match else rest[:500].strip()

        # Ensure code fences are balanced
        fence_count = section.count("```")
        if fence_count % 2 != 0:
            last_fence = section.rfind("```")
            section = section[:last_fence].strip()

        # Trim to reasonable size
        if len(section) > 600:
            cut = section[:600].rfind("\n\n")
            if cut > 300:
                section = section[:cut].strip()
            else:
                section = section[:600].strip()
            fence_count = section.count("```")
            if fence_count % 2 != 0:
                last_fence = section.rfind("```")
                section = section[:last_fence].strip()
            section += "\n\n*(truncated — see CLAUDE.md for full section)*"

        return section
    return ""


@functools.lru_cache(maxsize=None)
def _load_episodic(episodic_dir):
    """Parse the last 200 episodic files ONCE per process (T-4522).

    Returns a tuple of (task_id, task_name, artifacts). `--all` calls
    find_related_tasks once per card; re-parsing 200 YAML files per card made
    a 1602-card run take ~40 min of CPU and hang the bats suite to its cap.
    """
    entries = []
    if not os.path.isdir(episodic_dir):
        return tuple(entries)
    for ep_file in sorted(glob.glob(os.path.join(episodic_dir, "T-*.yaml")))[-200:]:
        # T-2228 (T-2225 Slice 3): skip T-Test-NNN test-sentinel fixtures.
        if os.path.basename(ep_file).startswith("T-Test-"):
            continue
        try:
            with open(ep_file) as f:
                ep = yaml.safe_load(f)
            if not ep:
                continue
            artifacts = ep.get("artifacts", []) or []
            if isinstance(artifacts, dict):
                artifacts = list(artifacts.keys())
            entries.append((ep.get("task_id", ""), ep.get("task_name", ""), tuple(artifacts)))
        except Exception:
            continue
    return tuple(entries)


def find_related_tasks(episodic_dir, location, limit=5):
    """Find episodic entries mentioning this component's location."""
    related = []
    for tid, tname, artifacts in _load_episodic(episodic_dir):
        for art in artifacts:
            if isinstance(art, str) and location and location in art:
                related.append(f"{tid}: {tname}")
                break
    return related[-limit:]


@functools.lru_cache(maxsize=None)
def _load_learnings(learnings_file):
    """Parse learnings.yaml ONCE per process (T-4522; see _load_episodic)."""
    if not os.path.isfile(learnings_file):
        return ()
    try:
        with open(learnings_file) as f:
            data = yaml.safe_load(f)
    except Exception:
        return ()
    return tuple(le for le in (data or []) if isinstance(le, dict))


def find_related_learnings(learnings_file, tags, name, limit=5):
    """Find learnings matching this component's tags or name."""
    related = []
    try:
        for learning in _load_learnings(learnings_file):
            ltags = learning.get("tags", []) or []
            ldesc = str(learning.get("description", ""))
            lid = learning.get("id", "")
            if any(t in ltags for t in tags) or name.lower() in ldesc.lower():
                related.append(f"{lid}: {ldesc[:80]}")
    except Exception:
        pass
    return related[:limit]


def build_card_index(framework_root):
    """Index every fabric card by BOTH its id (C-NNN) and its location (path).

    Returns {key: {"name", "slug", "purpose"}} where slug is the card filename
    stem (the `/docs/generated/<slug>` route). Used to resolve dependency
    targets — which may be either a fabric id or a path — to a human name +
    description + cross-link. (T-2049; mirrors the fabric detail page, T-251.)
    """
    index = {}
    components_dir = os.path.join(framework_root, ".fabric", "components")
    for card_path in sorted(glob.glob(os.path.join(components_dir, "*.yaml"))):
        try:
            with open(card_path) as f:
                card = yaml.safe_load(f)
        except Exception:
            continue
        if not card:
            continue
        slug = os.path.basename(card_path).replace(".yaml", "")
        entry = {
            "name": card.get("name", slug),
            "slug": slug,
            "purpose": card.get("purpose", ""),
        }
        cid = card.get("id")
        loc = card.get("location")
        if cid:
            index[str(cid)] = entry
        if loc:
            index[str(loc)] = entry
    return index


def _esc_cell(text):
    """Escape a value for a Markdown table cell: pipes break the table; newlines
    collapse rows. (T-2049 — notes like `Write|Edit|Bash` would otherwise split
    a cell into phantom columns.)"""
    return str(text).replace("|", "\\|").replace("\n", " ").strip()


def _resolve_target(target, card_index):
    """Resolve a dependency target (fabric id OR path) to (display, description).

    display: a Markdown cross-link `[name](/docs/generated/<slug>)` when the
    target is in the index, else the raw target as inline code (graceful
    fallback — unknown targets never crash the generator).
    description: the resolved card's purpose, else "".
    """
    entry = card_index.get(str(target)) if card_index else None
    if entry:
        return (
            f"[{_esc_cell(entry['name'])}](/docs/generated/{entry['slug']})",
            _esc_cell(entry["purpose"]),
        )
    return f"`{_esc_cell(target)}`", ""


def generate_doc(card_path, framework_root, output_dir, card_index=None):
    """Generate a reference doc for a single component card."""
    if card_index is None:
        card_index = build_card_index(framework_root)
    with open(card_path) as f:
        card = yaml.safe_load(f)

    if not card:
        return None

    card_name = os.path.basename(card_path).replace(".yaml", "")
    name = card.get("name", "Unknown")
    ctype = card.get("type", "unknown")
    subsystem = card.get("subsystem", "unknown")
    location = card.get("location", "")
    purpose = card.get("purpose", "No purpose documented")
    tags = card.get("tags", []) or []
    depends_on = card.get("depends_on", []) or []
    depended_by = card.get("depended_by", []) or []
    docs = card.get("docs", []) or []
    last_verified = card.get("last_verified", "")

    claude_md = os.path.join(framework_root, "CLAUDE.md")
    episodic_dir = os.path.join(framework_root, ".context", "episodic")
    learnings_file = os.path.join(framework_root, ".context", "project", "learnings.yaml")
    src_path = os.path.join(framework_root, location) if location else ""

    source_header = extract_source_header(src_path)
    claude_section = extract_claude_section(claude_md, name, location)
    related_tasks = find_related_tasks(episodic_dir, location)
    related_learnings = find_related_learnings(learnings_file, tags, name)

    # Build markdown
    out = []
    out.append(f"# {name}")
    out.append("")
    out.append(f"> {purpose}")
    out.append("")
    out.append(f"**Type:** {ctype} | **Subsystem:** {subsystem} | **Location:** `{location}`")
    out.append("")
    if tags:
        out.append("**Tags:** " + ", ".join(f"`{t}`" for t in tags))
        out.append("")

    # What It Does
    out.append("## What It Does")
    out.append("")
    if source_header:
        out.append(source_header)
        out.append("")
    if claude_section:
        out.append("### Framework Reference")
        out.append("")
        out.append(claude_section)
        out.append("")

    # Dependencies — resolve each target to a cross-link + description (T-2049)
    if depends_on:
        out.append(f"## Dependencies ({len(depends_on)})")
        out.append("")
        out.append("| Component | Relationship | Description |")
        out.append("|-----------|--------------|-------------|")
        for dep in depends_on:
            if isinstance(dep, dict):
                target = dep.get("target", "?")
                dtype = dep.get("type", "imports")
                note = dep.get("note", "")
                display, desc = _resolve_target(target, card_index)
                # Prefer the resolved card purpose; fall back to the edge note.
                detail = desc or _esc_cell(note)
                if desc and note:
                    detail = f"{desc} — _{_esc_cell(note)}_"
                out.append(f"| {display} | {_esc_cell(dtype)} | {detail or '—'} |")
        out.append("")

    if depended_by:
        out.append(f"## Used By ({len(depended_by)})")
        out.append("")
        out.append("| Component | Relationship | Description |")
        out.append("|-----------|--------------|-------------|")
        for dep in depended_by:
            if isinstance(dep, dict):
                target = dep.get("target", "?")
                dtype = dep.get("type", "used_by")
                note = dep.get("note", "")
                display, desc = _resolve_target(target, card_index)
                detail = desc or _esc_cell(note)
                if desc and note:
                    detail = f"{desc} — _{_esc_cell(note)}_"
                out.append(f"| {display} | {_esc_cell(dtype)} | {detail or '—'} |")
        out.append("")

    # Documentation
    if docs:
        out.append("## Documentation")
        out.append("")
        for doc in docs:
            title = doc.get("title", doc.get("path", ""))
            path = doc.get("path", "")
            dtype = doc.get("type", "")
            out.append(f"- [{title}]({path})" + (f" ({dtype})" if dtype else ""))
        out.append("")

    # Related
    if related_tasks or related_learnings:
        out.append("## Related")
        out.append("")
        if related_tasks:
            out.append("### Tasks")
            for t in related_tasks:
                out.append(f"- {t}")
            out.append("")
        if related_learnings:
            out.append("### Learnings")
            for le in related_learnings:
                out.append(f"- {le}")
            out.append("")

    # Footer
    out.append("---")
    out.append(f"*Auto-generated from Component Fabric. Card: `{card_name}.yaml`*")
    if last_verified:
        out.append(f"*Last verified: {last_verified}*")

    output_path = os.path.join(output_dir, f"{card_name}.md")
    with open(output_path, "w") as of:
        of.write("\n".join(out) + "\n")

    return card_name


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: generate_component.py <card_path|--all> <framework_root> <output_dir>")
        sys.exit(1)

    # Batch mode: build the card index ONCE, then loop over every card (T-2049 —
    # the per-card subprocess loop in generate-component.sh would otherwise
    # rebuild the 768-card index 768 times, O(n²)).
    if sys.argv[1] == "--all":
        framework_root = sys.argv[2]
        output_dir = sys.argv[3]
        index = build_card_index(framework_root)
        components_dir = os.path.join(framework_root, ".fabric", "components")
        count = 0
        for card_path in sorted(glob.glob(os.path.join(components_dir, "*.yaml"))):
            if generate_doc(card_path, framework_root, output_dir, index):
                count += 1
        print(f"  {count} component docs generated")
        sys.exit(0)

    card_path = sys.argv[1]
    framework_root = sys.argv[2]
    output_dir = sys.argv[3]

    result = generate_doc(card_path, framework_root, output_dir)
    if result:
        print(f"  {result}.md")
