#!/usr/bin/env python3
"""Give every content paragraph a linkable anchor (Steve, 2026-12-17).

Steve wants to link directly to a paragraph / bold lead-in section of a
digest, e.g. the summary paragraph starting "Decision models arrive as a
category." So each content <p> gets an id slugified from its bold lead-in
(or its first words when there is no lead-in) plus a faint paragraph-mark
permalink at the end that brightens on hover. A :target rule highlights
the paragraph a link lands on.

Skipped: chrome paragraphs (backlink, muted meta lines, toc-sources) and
near-empty paragraphs. Ids are deduped against every id already on the
page. Idempotent: a paragraph that already carries a para-link is left
alone, and the CSS block is injected only once.

Usage: python3 tools/add_para_anchors.py page.html [page2.html ...]
Also imported by publish_digest.py, which applies it to every published
digest. Hosted pages only -- the emailed copy is built separately and
never passes through here.
"""

import html as html_mod
import re
import sys
from pathlib import Path

CSS_MARKER = "/* para anchors */"
ANCHOR_CSS = CSS_MARKER + """
.para-link{opacity:.25;text-decoration:none;margin-left:.35em;font-size:.85em}
p:hover>.para-link{opacity:1}
p:target{background:var(--hover,#eef4fe);border-radius:4px}"""

SKIP_CLASSES = {"backlink", "muted", "toc-sources"}
P_RE = re.compile(r"<p(?P<attrs>\s[^>]*)?>(?P<body>.*?)</p>", re.DOTALL)
STRONG_LEAD_RE = re.compile(r"\s*<strong>(?P<text>.*?)</strong>", re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")
ID_RE = re.compile(r'\bid="([^"]+)"')
CLASS_RE = re.compile(r'\bclass="([^"]*)"')


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if len(slug) > 60:  # cap at a word boundary
        slug = slug[:60].rsplit("-", 1)[0]
    return slug


def para_slug(body: str) -> str:
    lead = STRONG_LEAD_RE.match(body)
    if lead:
        text = html_mod.unescape(TAG_RE.sub("", lead.group("text"))).strip()
        slug = slugify(text.rstrip("."))
        if slug:
            return slug
    text = html_mod.unescape(TAG_RE.sub(" ", body))
    words = text.split()
    return slugify(" ".join(words[:8]))


def add_para_anchors(page: str) -> str:
    used = set(ID_RE.findall(page))

    def repl(m: re.Match) -> str:
        attrs = m.group("attrs") or ""
        body = m.group("body")
        classes = set()
        cm = CLASS_RE.search(attrs)
        if cm:
            classes = set(cm.group(1).split())
        if classes & SKIP_CLASSES or 'class="para-link"' in body:
            return m.group(0)
        text = html_mod.unescape(TAG_RE.sub(" ", body)).strip()
        if len(text) < 10 or not any(c.isalnum() for c in text):
            return m.group(0)
        idm = ID_RE.search(attrs)
        if idm:
            pid = idm.group(1)
        else:
            base = para_slug(body)
            if not base:
                return m.group(0)
            pid, n = base, 2
            while pid in used:
                pid = f"{base}-{n}"
                n += 1
            used.add(pid)
            attrs = f'{attrs} id="{pid}"'
        link = (f'<a class="para-link" href="#{pid}" '
                f'aria-label="Link to this paragraph" '
                f'title="Link to this paragraph">&para;</a>')
        return f"<p{attrs}>{body}{link}</p>"

    page = P_RE.sub(repl, page)
    if CSS_MARKER not in page and "</style>" in page:
        page = page.replace("</style>", ANCHOR_CSS + "\n</style>", 1)
    return page


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    for name in sys.argv[1:]:
        path = Path(name)
        before = path.read_text(encoding="utf-8")
        after = add_para_anchors(before)
        if after != before:
            path.write_text(after, encoding="utf-8")
        print(f"{name}: {after.count('class=\"para-link\"')} paragraph anchors")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
