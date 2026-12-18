#!/usr/bin/env python3
"""Build per-category Atom feeds from the digest pages in this repo.

One feed file per digest category (feed-<category>.xml), plus
feed-via-rss.xml for the "Via RSS" section and feed-all.xml with every
item. Each item is one newsletter issue's summary, with a source link
(the newsletter's site) and a full-text link to the issue's section on
the hosted digest page. Items older than RETENTION_DAYS relative to the
newest digest fall off; each feed is capped at MAX_ITEMS.

Regenerated from the digest HTML pages on disk — no feed state is kept,
so rerunning is always safe. publish_digest.py calls build_feeds()
after every publish; standalone use just rewrites the feed files.

Usage: python3 tools/build_feeds.py
"""

import datetime
import html as html_lib
import re
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

REPO_ROOT = Path(__file__).resolve().parent.parent
SITE = "https://musecirelli.github.io/science-digests"
RETENTION_DAYS = 7
MAX_ITEMS = 100

# Category display-name prefix -> feed slug. All eight feeds are always
# emitted (empty is valid Atom) so subscription URLs never 404.
CATEGORIES = [
    ("General Science", "general-science"),
    ("Math", "math"),
    ("Computer Science", "computer-science"),
    ("Security", "security"),
    ("Physics/Space", "physics-space"),
    ("Biology/Medicine", "biology-medicine"),
    ("Engineering/Hardware", "engineering-hardware"),
    ("AI/Tech", "ai-tech"),
]
RSS_SLUG = "via-rss"
RSS_NAME = "Via RSS (no email edition)"


def category_slug(name: str) -> str | None:
    for prefix, slug in CATEGORIES:
        if name.startswith(prefix):
            return slug
    return None


def strip_tags(fragment: str) -> str:
    return html_lib.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def issue_divs(page: str):
    """Yield (category_slug, issue_id, inner_html) in document order."""
    tokens = re.finditer(
        r'<h2 id="(?P<h2>[^"]*)"[^>]*>(?P<h2text>.*?)</h2>'
        r'|<div class="issue"(?: id="(?P<issue>[^"]*)")?>',
        page,
        flags=re.DOTALL,
    )
    current: str | None = None
    for m in tokens:
        if m.group("h2") is not None:
            hid = m.group("h2")
            if hid == "rss":
                current = RSS_SLUG
            elif hid.startswith("cat-"):
                current = category_slug(strip_tags(m.group("h2text")))
            else:  # Sources appendix etc. — stop collecting
                current = None
            continue
        if current is None:
            continue
        start = m.end()
        depth, end = 1, None
        for d in re.finditer(r"<div\b|</div>", page[start:]):
            depth += 1 if d.group() == "<div" else -1
            if depth == 0:
                end = start + d.start()
                break
        if end is not None:
            inner = page[start:end]
            issue_id = m.group("issue")
            if not issue_id:  # older pages: derive from the full-text link
                fl = re.search(r'href="#full-([^"]+)"', inner)
                issue_id = "issue-" + fl.group(1) if fl else "issue-unknown"
            yield current, issue_id, inner


def rss_blocks(page: str):
    """Yield (source_name, block_html) for each h3 source in the RSS section."""
    m = re.search(r'<h2 id="rss"[^>]*>.*?</h2>(.*?)(?=<h2 |\Z)', page, flags=re.DOTALL)
    if not m:
        return
    section = m.group(1)
    for b in re.finditer(r"<h3>(.*?)</h3>\s*(<ul>.*?</ul>)", section, flags=re.DOTALL):
        yield strip_tags(b.group(1)), b.group(2)


def make_item(date: datetime.date, seq: int, category: str, title: str,
              link: str, content_html: str) -> dict:
    # Same-day items get incrementing seconds so readers keep digest order.
    published = f"{date.isoformat()}T12:{seq // 60:02d}:{seq % 60:02d}Z"
    return {
        "seq": seq,
        "date": date.isoformat(),
        "category": category,
        "title": title,
        "link": link,
        "published": published,
        "content": content_html,
    }


def items_for_page(date: datetime.date, page: str) -> list[dict]:
    page_url = f"{SITE}/{date.isoformat()}.html"
    items: list[dict] = []
    seq = 0
    for slug, issue_id, inner in issue_divs(page):
        h3 = re.search(r"<h3>(.*?)</h3>", inner, flags=re.DOTALL)
        title = strip_tags(h3.group(1)) if h3 else issue_id
        source = None
        if h3:
            a = re.search(r'<a href="([^"]+)"[^>]*>(.*?)</a>', h3.group(1), flags=re.DOTALL)
            if a:
                source = (a.group(1), strip_tags(a.group(2)))
        body = re.sub(r"<h3>.*?</h3>", "", inner, count=1, flags=re.DOTALL)
        body = re.sub(r'<p class="muted">.*?</p>', "", body, count=1, flags=re.DOTALL)
        # Paragraph permalinks are hosted-page chrome, not feed content.
        body = re.sub(r'<a class="para-link"[^>]*>.*?</a>', "", body, flags=re.DOTALL)
        # Local anchors (full-text links) become absolute hosted URLs.
        body = body.replace('href="#', f'href="{page_url}#')
        full_id = "full-" + issue_id.removeprefix("issue-")
        footer = []
        if source:
            footer.append(f'Source: <a href="{source[0]}">{html_lib.escape(source[1])}</a>')
        footer.append(f'<a href="{page_url}#{full_id}">Full text in digest</a>')
        content = body.strip() + "\n<p>" + " &middot; ".join(footer) + "</p>"
        cat_name = next((n for n, s in CATEGORIES if s == slug), slug)
        items.append(make_item(date, seq, cat_name, title,
                               f"{page_url}#{issue_id}", content))
        seq += 1
    for name, block in rss_blocks(page):
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        content = block + f'\n<p><a href="{page_url}#rss">In digest</a></p>'
        items.append(make_item(date, seq, RSS_NAME, name,
                               f"{page_url}#rss-{slug}", content))
        seq += 1
    return items


def feed_xml(title: str, self_url: str, items: list[dict], updated: str) -> str:
    entries = []
    for it in items:
        entries.append(
            "<entry>\n"
            f"<title>{xml_escape(it['title'])}</title>\n"
            f'<link href="{xml_escape(it["link"])}"/>\n'
            f"<id>{xml_escape(it['link'])}</id>\n"
            f"<published>{it['published']}</published>\n"
            f"<updated>{it['published']}</updated>\n"
            f'<category term="{xml_escape(it["category"])}"/>\n'
            f'<content type="html">{xml_escape(it["content"])}</content>\n'
            "</entry>"
        )
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<feed xmlns="http://www.w3.org/2005/Atom">\n'
        f"<title>{xml_escape(title)}</title>\n"
        f'<link href="{SITE}/"/>\n'
        f'<link rel="self" href="{self_url}"/>\n'
        f"<id>{self_url}</id>\n"
        f"<updated>{updated}</updated>\n"
        "<author><name>Muse Cirelli</name></author>\n"
        + "\n".join(entries)
        + "\n</feed>\n"
    )


def build_feeds() -> list[str]:
    """Regenerate all feed files; return their filenames."""
    pages = []
    for p in REPO_ROOT.glob("????-??-??.html"):
        try:
            pages.append((datetime.date.fromisoformat(p.stem), p))
        except ValueError:
            pass
    pages.sort(reverse=True)
    if not pages:
        return []
    newest = pages[0][0]
    cutoff = newest - datetime.timedelta(days=RETENTION_DAYS)

    by_slug: dict[str, list[dict]] = {slug: [] for _, slug in CATEGORIES}
    by_slug[RSS_SLUG] = []
    for date, path in pages:
        if date < cutoff:
            continue
        for item in items_for_page(date, path.read_text(encoding="utf-8")):
            slug = category_slug(item["category"]) or RSS_SLUG
            by_slug[slug].append(item)

    updated = f"{newest.isoformat()}T12:00:00Z"
    written = []
    all_items: list[dict] = []
    for name, slug in CATEGORIES + [(RSS_NAME, RSS_SLUG)]:
        items = by_slug[slug][:MAX_ITEMS]
        all_items.extend(items)
        fname = f"feed-{slug}.xml"
        (REPO_ROOT / fname).write_text(
            feed_xml(f"Science Digest — {name}", f"{SITE}/{fname}", items, updated),
            encoding="utf-8",
        )
        written.append(fname)
    all_items.sort(key=lambda it: (it["date"], -it["seq"]), reverse=True)
    (REPO_ROOT / "feed-all.xml").write_text(
        feed_xml("Science Digest — All categories", f"{SITE}/feed-all.xml",
                 all_items[:MAX_ITEMS], updated),
        encoding="utf-8",
    )
    written.append("feed-all.xml")
    return written


if __name__ == "__main__":
    for fname in build_feeds():
        print(f"wrote {fname}")
