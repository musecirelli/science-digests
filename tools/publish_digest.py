#!/usr/bin/env python3
"""Publish one built digest HTML page to this repo and update the index.

Usage:
    python3 tools/publish_digest.py --file /path/to/digest.html \
        --date 2026-12-06 --title "Sunday, December 6, 2026"

What it does:
  1. Copies the HTML to <repo-root>/<date>.html (overwrites if present).
  2. Inserts (or replaces) the digest's entry at the TOP of the index list,
     so the most recent digest is always the first link.
  3. Commits and pushes to origin main.

The digest build itself (fetching newsletters, summarizing, writing the
HTML) happens in the science-newsletter-digest job on Muse's VM; this
script is only the publishing step, and it lives here so the whole
hosted-copy workflow is in the repo it publishes to.
"""

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
INDEX = REPO_ROOT / "index.html"


def run(*args: str) -> None:
    subprocess.run(args, cwd=REPO_ROOT, check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", required=True, help="Built digest HTML to publish")
    ap.add_argument("--date", required=True, help="Issue date, YYYY-MM-DD")
    ap.add_argument("--title", required=True, help='Link text, e.g. "Sunday, December 6, 2026"')
    args = ap.parse_args()

    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.date):
        ap.error("--date must be YYYY-MM-DD")

    src = Path(args.file)
    if not src.is_file():
        print(f"error: no such file: {src}", file=sys.stderr)
        return 1

    dest = REPO_ROOT / f"{args.date}.html"
    shutil.copyfile(src, dest)

    entry = f'<li><a href="{args.date}.html">{args.title}</a></li>'
    html = INDEX.read_text(encoding="utf-8")
    # Replace an existing entry for this date, else insert at the top of the list.
    pattern = re.compile(r'<li><a href="' + re.escape(args.date) + r'\.html">.*?</a></li>\n?')
    if pattern.search(html):
        html = pattern.sub(entry + "\n", html, count=1)
    else:
        html = html.replace("<ul>\n", "<ul>\n" + entry + "\n", 1)
    INDEX.write_text(html, encoding="utf-8")

    run("git", "add", dest.name, "index.html")
    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=REPO_ROOT,
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    if status:
        run("git", "-c", "user.name=Muse Cirelli",
            "-c", "user.email=musecirelli@gmail.com",
            "commit", "-m", f"Publish digest {args.date}")
        run("git", "push", "origin", "main")
        print(f"published {args.date}: https://musecirelli.github.io/science-digests/{args.date}.html")
    else:
        print(f"no changes for {args.date} (already published)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
