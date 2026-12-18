#!/usr/bin/env python3
"""Publish one built digest HTML page to this repo and rebuild the index.

Usage:
    python3 tools/publish_digest.py --file /path/to/digest.html \
        --date 2026-12-06 [--title "Sunday, December 6, 2026"]

What it does:
  1. Copies the HTML to <repo-root>/<date>.html (overwrites if present),
     injecting a "← All digests" back link at the top if the page lacks one.
  2. Regenerates index.html from the digest pages present in the repo:
     grouped by year (with an <hr> divider), then by month, most recent
     first. Each entry's link opens in a new tab, and a pop-out button
     next to it opens the digest in a reduced-chrome popup window.
  3. Commits and pushes to origin main.

The digest build itself (fetching newsletters, summarizing, writing the
HTML) happens in the science-newsletter-digest job on Muse's VM; this
script is only the publishing step, and it lives here so the whole
hosted-copy workflow is in the repo it publishes to.
"""

import argparse
import datetime
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_para_anchors import add_para_anchors  # noqa: E402
from apply_theme import apply_theme  # noqa: E402
from build_feeds import build_feeds  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
INDEX = REPO_ROOT / "index.html"

BACKLINK = '<p class="backlink"><a href="index.html">&larr; All digests</a></p>'
BACKLINK_CSS = ".backlink{font-size:13px;margin:0 0 10px}"

INDEX_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Science Newsletter Digests</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="alternate" type="application/atom+xml" title="Science Digest — All categories" href="feed-all.xml">
<link rel="alternate" type="application/atom+xml" title="Science Digest — General Science" href="feed-general-science.xml">
<link rel="alternate" type="application/atom+xml" title="Science Digest — Math" href="feed-math.xml">
<link rel="alternate" type="application/atom+xml" title="Science Digest — Computer Science" href="feed-computer-science.xml">
<link rel="alternate" type="application/atom+xml" title="Science Digest — Security" href="feed-security.xml">
<link rel="alternate" type="application/atom+xml" title="Science Digest — Physics/Space" href="feed-physics-space.xml">
<link rel="alternate" type="application/atom+xml" title="Science Digest — Biology/Medicine" href="feed-biology-medicine.xml">
<link rel="alternate" type="application/atom+xml" title="Science Digest — Engineering/Hardware" href="feed-engineering-hardware.xml">
<link rel="alternate" type="application/atom+xml" title="Science Digest — AI/Tech" href="feed-ai-tech.xml">
<link rel="alternate" type="application/atom+xml" title="Science Digest — Via RSS" href="feed-via-rss.xml">
<style>
body{{font-family:-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;color:#222;background:#fff;margin:0;padding:0;}}
.wrap{{max-width:1008px;margin:0 auto;padding:16px;}}
h1{{font-size:22px;line-height:1.3;margin:0 0 4px;}}
h2.year{{font-size:20px;margin:26px 0 6px;}}
h3.month{{font-size:16px;margin:18px 0 6px;color:#444;}}
hr.year-sep{{border:none;border-top:2px solid #1a73e8;margin:4px 0 10px;}}
p{{font-size:14px;line-height:1.55;margin:8px 0;}}
ul{{font-size:15px;line-height:1.6;padding-left:20px;list-style:none;}}
li{{margin:5px 0;display:flex;align-items:center;}}
li a{{flex:0 0 17.5em;}}
a{{color:#1a73e8;text-decoration:none;}}
a:visited{{color:#7b1fa2;}}
a:hover{{text-decoration:underline;}}
.muted{{color:#666;font-size:13px;}}
.popout{{margin-left:8px;padding:1px 7px;font-size:12px;line-height:1.5;color:#1a73e8;background:#fff;border:1px solid #c9d8f5;border-radius:4px;cursor:pointer;vertical-align:middle;}}
.popout:hover{{background:#eef4fe;}}
</style>
</head>
<body>
<div class="wrap">
<h1>Science Newsletter Digests</h1>
<p>Daily digests of the science, math, computer science, security, physics/space, biology/medicine, engineering and AI newsletters.</p>
{sections}
</div>
<script>
document.querySelectorAll('button.popout').forEach(function (b) {{
  b.addEventListener('click', function () {{
    window.open(b.getAttribute('data-url'), '_blank',
      'popup=yes,width=1150,height=900,toolbar=no,menubar=no,location=yes,status=no,scrollbars=yes,resizable=yes');
  }});
}});
</script>
</body>
</html>
"""

POPOUT_SVG = (
    '<svg width="11" height="11" viewBox="0 0 12 12" fill="none" '
    'stroke="currentColor" stroke-width="1.5" aria-hidden="true">'
    '<path d="M4 2H2v8h8V8M7 1h4v4M11 1L6.5 5.5"/></svg> Pop out'
)


def digest_dates() -> list[datetime.date]:
    dates = []
    for p in REPO_ROOT.glob("????-??-??.html"):
        try:
            dates.append(datetime.date.fromisoformat(p.stem))
        except ValueError:
            pass
    return sorted(dates, reverse=True)


def build_index() -> str:
    sections: list[str] = []
    current_year: int | None = None
    current_month: int | None = None
    for d in digest_dates():
        if d.year != current_year:
            if current_month is not None:
                sections.append("</ul>")
            sections.append(f'<h2 class="year">{d.year}</h2>\n<hr class="year-sep">')
            current_year, current_month = d.year, None
        if d.month != current_month:
            if current_month is not None:
                sections.append("</ul>")
            sections.append(f'<h3 class="month">{d.strftime("%B %Y")}</h3>\n<ul>')
            current_month = d.month
        fname = f"{d.isoformat()}.html"
        title = d.strftime("%A, %B ") + str(d.day) + d.strftime(", %Y")
        sections.append(
            f'<li><a href="{fname}">{title}</a> '
            f'<button type="button" class="popout" data-url="{fname}" '
            f'title="Open in a pop-out window">{POPOUT_SVG}</button></li>'
        )
    if current_month is not None:
        sections.append("</ul>")
    return INDEX_TEMPLATE.format(sections="\n".join(sections))


def inject_backlink(html: str) -> str:
    """Add the back-to-index link (and its CSS) to a digest page if missing."""
    if 'class="backlink"' in html:
        return html
    if BACKLINK_CSS not in html and "</style>" in html:
        html = html.replace("</style>", BACKLINK_CSS + "\n</style>", 1)
    marker = '<div class="wrap">'
    if marker in html:
        html = html.replace(marker, marker + "\n" + BACKLINK, 1)
    return html


def run(*args: str) -> None:
    subprocess.run(args, cwd=REPO_ROOT, check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", help="Built digest HTML to publish")
    ap.add_argument("--date", help="Issue date, YYYY-MM-DD")
    ap.add_argument("--title", help="Accepted for compatibility; the index derives titles from dates")
    args = ap.parse_args()

    changed: list[str] = []
    if args.file:
        if not args.date or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.date):
            ap.error("--date (YYYY-MM-DD) is required with --file")
        src = Path(args.file)
        if not src.is_file():
            print(f"error: no such file: {src}", file=sys.stderr)
            return 1
        dest = REPO_ROOT / f"{args.date}.html"
        shutil.copyfile(src, dest)
        dest.write_text(
            apply_theme(add_para_anchors(
                inject_backlink(dest.read_text(encoding="utf-8")))),
            encoding="utf-8",
        )
        changed.append(dest.name)

    INDEX.write_text(apply_theme(build_index()), encoding="utf-8")
    changed.append("index.html")
    changed.extend(build_feeds())

    run("git", "add", *changed)
    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=REPO_ROOT,
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    if status:
        msg = f"Publish digest {args.date}" if args.date else "Rebuild index"
        run("git", "-c", "user.name=Muse Cirelli",
            "-c", "user.email=musecirelli@gmail.com", "commit", "-m", msg)
        run("git", "push", "origin", "main")
        print(f"published: https://musecirelli.github.io/science-digests/{args.date}.html" if args.date
              else "index rebuilt and pushed")
    else:
        print("no changes (already up to date)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
