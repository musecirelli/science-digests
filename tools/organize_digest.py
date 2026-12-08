#!/usr/bin/env python3
"""Reorganize a built digest page's table of contents and section order.

Steve's layout rules (2026-12-08):
  * The Contents list is in ALPHABETICAL order — category sections and the
    RSS section sorted together by their display names.
  * The full-text appendix is a separate thing at the bottom of the
    Contents, titled "Sources" (its heading is renamed to match), and the
    category sections in the body are reordered to the same alphabetical
    order, with the appendix's issues following the same category order.

Anchor ids are never changed, so links already sent in email keep working
(the appendix keeps id="fulltext").

Usage: python3 tools/organize_digest.py <digest.html> [more.html ...]
Rewrites files in place and prints the resulting section order. Idempotent.
"""

import re
import sys
from pathlib import Path

H2 = re.compile(r'<h2 id="(cat-[^"]+|rss)">(.*?)</h2>', re.DOTALL)
FULL_H2 = re.compile(r'<h2 id="(full-[^"]+)">')
SOURCES_CSS = ".toc-sources{font-size:14px;margin:10px 0 0}"


def strip_tags(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s).strip()


def sort_toc(html: str, log: list[str]) -> tuple[str, dict[str, int]]:
    """Sort the Contents entries alphabetically; move the full-text entry
    out into a separate 'Sources' line. Returns (html, anchor->rank)."""
    start = html.find('<div class="toc">')
    if start < 0:
        log.append("no .toc found, skipped")
        return html, {}
    end = html.find("\n</div>", start)
    block = html[start:end]
    lines = [ln for ln in block.split("\n")[1:] if ln.strip()]
    sortable, sources_entry = [], None
    for ln in lines:
        if 'href="#fulltext"' in ln:
            sources_entry = ln
        else:
            m = re.search(r'<a href="#[^"]+">([^<]+)</a>', ln)
            sortable.append((m.group(1).casefold() if m else "", ln))
    sortable.sort(key=lambda t: t[0])
    rank: dict[str, int] = {}
    for idx, (_, ln) in enumerate(sortable):
        for j, anchor in enumerate(re.findall(r'href="#(full-[^"]+)"', ln)):
            rank[anchor] = idx * 1000 + j
    new_block = '<div class="toc">\n' + "\n".join(ln for _, ln in sortable)
    html = html[:start] + new_block + html[end:]
    if sources_entry is not None and 'class="toc-sources"' not in html:
        insert_at = html.find("\n</div>", start) + len("\n</div>")
        sources_line = ('\n<p class="toc-sources"><a href="#fulltext">Sources</a>'
                        " &mdash; full text of the emailed issues</p>")
        html = html[:insert_at] + sources_line + html[insert_at:]
    if SOURCES_CSS not in html and "</style>" in html:
        html = html.replace("</style>", SOURCES_CSS + "\n</style>", 1)
    log.append("ToC order: " + ", ".join(name for name, _ in sortable))
    return html, rank


def sort_body_sections(html: str, log: list[str]) -> str:
    first = H2.search(html)
    if not first:
        return html
    region_start = first.start()
    region_end = html.find('<div class="fulltext"', region_start)
    if region_end < 0:
        return html
    region = html[region_start:region_end]
    matches = list(H2.finditer(region))
    blocks = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(region)
        blocks.append((strip_tags(m.group(2)).casefold(), region[m.start():end]))
    blocks.sort(key=lambda t: t[0])
    html = html[:region_start] + "".join(b for _, b in blocks) + html[region_end:]
    log.append("Body order: " + ", ".join(name for name, _ in blocks))
    return html


def sort_appendix(html: str, rank: dict[str, int], log: list[str]) -> str:
    start = html.find('<div class="fulltext"')
    if start < 0:
        return html
    # Find the matching </div> by depth counting.
    depth, pos = 0, start
    end = None
    for m in re.finditer(r"<div\b[^>]*>|</div>", html[start:]):
        if m.group(0).startswith("</"):
            depth -= 1
            if depth == 0:
                end = start + m.end()
                break
        else:
            depth += 1
    if end is None:
        return html
    region = html[start:end]
    region = region.replace("<h2>Full text of emailed issues</h2>", "<h2>Sources</h2>", 1)
    head_end = region.find("</h2>") + len("</h2>")
    head, rest = region[:head_end], region[head_end:]
    matches = list(FULL_H2.finditer(rest))
    if matches:
        blocks = []
        for i, m in enumerate(matches):
            b_end = matches[i + 1].start() if i + 1 < len(matches) else len(rest)
            blocks.append((rank.get(m.group(1), 10**9), i, rest[m.start():b_end]))
        blocks.sort(key=lambda t: (t[0], t[1]))
        rest = "".join(b for _, _, b in blocks)
        log.append(f"Appendix: {len(blocks)} issues reordered under 'Sources'")
    html = html[:start] + head + rest + html[end:]
    return html


def process(path: Path) -> list[str]:
    html = path.read_text(encoding="utf-8")
    log: list[str] = []
    html, rank = sort_toc(html, log)
    html = sort_body_sections(html, log)
    html = sort_appendix(html, rank, log)
    if log:
        path.write_text(html, encoding="utf-8")
    return log


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    for name in sys.argv[1:]:
        p = Path(name)
        for line in process(p):
            print(f"{p}: {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
