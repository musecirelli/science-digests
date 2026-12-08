#!/usr/bin/env python3
"""Remove sponsor/ad blocks from built digest pages.

The appended full text is cleaned from each source email, and sponsor
blocks sometimes survive that cleaning. This tool removes the ad formats
the roster's newsletters actually use, identified by their explicit
markers:

  * TLDR / TLDR AI — a "Together With" paragraph, the sponsor's pitch,
    up to the next real section heading.
  * Dive newsletters (Dark Reading, BioPharma Dive, …) — "Sponsored
    Content" + "by <sponsor>" + a linked headline + pitch paragraph,
    up to the next story headline.
  * Hacker Newsletter — a "**Sponsored Listing*" paragraph + headline +
    one pitch paragraph.
  * MIT Technology Review — an "ADVERTISEMENT" paragraph + sponsor
    block, and standalone "Sponsored by <X>" credit paragraphs.
  * Header chrome — one-link paragraphs reading Sign Up / Advertise /
    View Online at the top of an issue body.

Deliberately NOT touched: STAT's "Sponsored By" line, which in the
export is the author's byline (name + "News Editor"), not an ad.

Usage: python3 tools/strip_ads.py <digest.html> [more.html ...]
Rewrites files in place, prints what was removed. Idempotent.
"""

import re
import sys
from pathlib import Path

ELEM = re.compile(r"<(p|h3|h4|h5|h6|ul|ol|blockquote)\b[^>]*>.*?</\1>", re.DOTALL)


def text_of(el: str) -> str:
    return re.sub(r"<[^>]+>", "", el).strip()


def elements(html: str) -> list[tuple[re.Match, str, str]]:
    return [(m, m.group(1), text_of(m.group(0))) for m in ELEM.finditer(html)]


def cut(html: str, spans: list[tuple[int, int]]) -> str:
    for a, b in sorted(spans, reverse=True):
        html = html[:a] + html[b:]
    return html


def strip_together_with(html: str, log: list[str]) -> str:
    elems = elements(html)
    spans = []
    for i, (m, tag, text) in enumerate(elems):
        if tag == "p" and text == "Together With":
            block = [m.span()]
            n = 0
            for m2, tag2, text2 in elems[i + 1:]:
                if tag2 == "h3" and not text2.startswith("*"):
                    break
                block.append(m2.span())
                n += 1
                if n >= 14:
                    break
            spans.extend(block)
            log.append(f"Together With block ({n + 1} elements)")
    return cut(html, spans)


def strip_sponsored_content(html: str, log: list[str]) -> str:
    elems = elements(html)
    spans = []
    for i, (m, tag, text) in enumerate(elems):
        if tag == "p" and text == "Sponsored Content":
            block = [m.span()]
            seen_h5 = False
            n = 0
            for m2, tag2, _ in elems[i + 1:]:
                if tag2 in ("h3", "h4", "h6"):
                    break
                if tag2 == "h5":
                    if seen_h5:
                        break
                    seen_h5 = True
                block.append(m2.span())
                n += 1
                if n >= 6:
                    break
            spans.extend(block)
            log.append("Sponsored Content block")
    return cut(html, spans)


def strip_sponsored_listing(html: str, log: list[str]) -> str:
    elems = elements(html)
    spans = []
    for i, (m, tag, text) in enumerate(elems):
        if tag == "p" and "Sponsored Listing" in text:
            block = [m.span()]
            rest = elems[i + 1:i + 3]
            if rest and rest[0][1] == "h5":
                block.append(rest[0][0].span())
                if len(rest) > 1 and rest[1][1] == "p":
                    block.append(rest[1][0].span())
            spans.extend(block)
            log.append("Sponsored Listing block")
    return cut(html, spans)


def strip_advertisement(html: str, log: list[str]) -> str:
    elems = elements(html)
    spans = []
    for i, (m, tag, text) in enumerate(elems):
        if tag == "p" and text == "ADVERTISEMENT":
            block = [m.span()]
            n = 0
            for m2, tag2, el_text in elems[i + 1:]:
                if tag2 == "p" and "<a " not in m2.group(0) and len(el_text) < 60:
                    break
                block.append(m2.span())
                n += 1
                if n >= 8:
                    break
            spans.extend(block)
            log.append("ADVERTISEMENT block")
    return cut(html, spans)


def strip_sponsored_content_by(html: str, log: list[str]) -> str:
    """Older Dive export format: 'Sponsored Content by <X>' in one paragraph,
    then an h4/h5 headline and pitch, up to the next story headline."""
    elems = elements(html)
    spans = []
    for i, (m, tag, text) in enumerate(elems):
        if tag == "p" and text.startswith("Sponsored Content by "):
            block = [m.span()]
            seen_headline = False
            n = 0
            for m2, tag2, _ in elems[i + 1:]:
                if tag2 in ("h4", "h5"):
                    if seen_headline:
                        break
                    seen_headline = True
                elif tag2 in ("h3", "h6"):
                    break
                block.append(m2.span())
                n += 1
                if n >= 5:
                    break
            spans.extend(block)
            log.append("Sponsored Content by <sponsor> block")
    return cut(html, spans)


def strip_sponsor_story(html: str, log: list[str]) -> str:
    """TLDR secondary sponsor stories: a headline paragraph whose link text
    ends with '(Sponsor)', plus the one pitch paragraph that follows it."""
    elems = elements(html)
    spans = []
    for i, (m, tag, text) in enumerate(elems):
        if tag == "p" and text.endswith("(Sponsor)"):
            block = [m.span()]
            rest = elems[i + 1:i + 2]
            if rest and rest[0][1] == "p":
                block.append(rest[0][0].span())
            spans.extend(block)
            log.append("TLDR (Sponsor) story")
    return cut(html, spans)


BYLINE = re.compile(
    r"<p>(?:<strong>)?Sponsored by(?:</strong>)?\s*<a [^>]*>[^<]*</a></p>\n?"
)
NAV = re.compile(r"<p><a [^>]*>(?:Sign Up|Advertise|View Online)</a></p>\n?")


def process(path: Path) -> list[str]:
    html = path.read_text(encoding="utf-8")
    log: list[str] = []
    html = strip_together_with(html, log)
    html = strip_sponsored_content(html, log)
    html = strip_sponsored_content_by(html, log)
    html = strip_sponsored_listing(html, log)
    html = strip_sponsor_story(html, log)
    html = strip_advertisement(html, log)
    html, n = BYLINE.subn("", html)
    if n:
        log.append(f"{n} sponsor byline paragraph(s)")
    html, n = NAV.subn("", html)
    if n:
        log.append(f"{n} nav chrome paragraph(s)")
    if log:
        path.write_text(html, encoding="utf-8")
    return log


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    for name in sys.argv[1:]:
        p = Path(name)
        removed = process(p)
        print(f"{p}: {len(removed)} removal(s)" + (f" — {'; '.join(removed)}" if removed else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
