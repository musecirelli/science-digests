#!/usr/bin/env python3
"""Strip email-routing info from digest full-text header blocks and format them.

The email export each issue's full text comes from starts with a run-together
header line:

    <h3>Message</h3>
    <p>From: X To: "addr" <addr> Subject: S Sent: D Gmail message: ID</p>

The hosted pages are public, so the recipient address and the Gmail message
id must not be published. This rewrites each such block to:

    <div class="msg-meta">
    <p><strong>From:</strong> X</p>
    <p><strong>Subject:</strong> S</p>
    <p><strong>Sent:</strong> D</p>
    </div>

Two header variants exist (the export format changed between the Dec 4 and
Dec 5 builds; the older one also carries Reply to / Sent (UTC) /
Sent (America/New_York) / Account / Thread / Message-ID fields — all of it
is stripped). After the header blocks, any remaining recipient address in
the page (source emails print "This message was sent to <address>" in
their footers) is replaced with "[email address removed]".

Usage: python3 tools/format_msg_headers.py <digest.html> [more.html ...]
Rewrites files in place and prints how many blocks were changed per file.
Safe to re-run: already-formatted blocks are left alone.
"""

import re
import sys
from pathlib import Path

BLOCK = re.compile(
    r"<h3>Message</h3>\s*<p>From: (.*?) To: .*? Subject: (.*?) Sent: (.*?)"
    r"(?: Sent \(UTC\):| Gmail message:).*?</p>",
    re.DOTALL,
)

ADDRESS = re.compile(r"musecirelli\\?\+[A-Za-z0-9.\-]+@gmail\.com|musecirelli@gmail\.com")

REPLACEMENT = (
    '<div class="msg-meta">\n'
    "<p><strong>From:</strong> \\1</p>\n"
    "<p><strong>Subject:</strong> \\2</p>\n"
    "<p><strong>Sent:</strong> \\3</p>\n"
    "</div>"
)

STYLE_RULE = ".msg-meta p{margin:2px 0}"


def format_file(path: Path) -> tuple[int, int]:
    html = path.read_text(encoding="utf-8")
    html, n = BLOCK.subn(REPLACEMENT, html)
    html, scrubbed = ADDRESS.subn("[email address removed]", html)
    if (n or scrubbed) and STYLE_RULE not in html and "</style>" in html:
        html = html.replace("</style>", STYLE_RULE + "\n</style>", 1)
    if n or scrubbed:
        path.write_text(html, encoding="utf-8")
    return n, scrubbed


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    for name in sys.argv[1:]:
        p = Path(name)
        n, scrubbed = format_file(p)
        print(f"{p}: {n} header block(s) formatted, {scrubbed} address(es) scrubbed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
