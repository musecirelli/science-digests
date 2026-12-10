#!/usr/bin/env python3
"""Inject the dark-default theme + CSS-only light/dark toggle into a page.

Steve's rules (2026-12-08): hosted digest pages and the index default to a
dark theme, with a toggle at the top that switches to light. The toggle is
pure CSS: a checkbox + :root:has(#theme-toggle:checked) variable swap, no
JavaScript. (CSS-only means the choice does not persist across pages --
every page loads dark, which is the default Steve asked for.)

The page's own stylesheet uses hard-coded light colors; this tool appends a
second <style> block whose variable-driven rules override them, plus the
toggle markup at the top of .wrap. Idempotent: a page that already carries
id="theme-toggle" is returned unchanged.

Usage: python3 tools/apply_theme.py page.html [page2.html ...]
Also imported by publish_digest.py, which applies it to every published
digest and to the regenerated index.
"""

import sys
from pathlib import Path

THEME_CSS = """/* theme: dark default, CSS-only light toggle */
:root{--bg:#17191c;--fg:#e6e6e6;--muted:#9aa0a6;--border:#3c4043;--accent:#8ab4f8;--visited:#d7a1e8;--card:#1f2226;--hover:#26292e}
:root:has(#theme-toggle:checked){--bg:#ffffff;--fg:#222222;--muted:#666666;--border:#dddddd;--accent:#1a73e8;--visited:#7b1fa2;--card:#ffffff;--hover:#eef4fe}
body{background:var(--bg);color:var(--fg);overflow-wrap:anywhere}
pre{white-space:pre-wrap;overflow-wrap:anywhere}
a{color:var(--accent)}
a:visited{color:var(--visited)}
.muted{color:var(--muted)}
h3.month{color:var(--muted)}
h2{border-bottom-color:var(--accent)}
.fulltext{border-top-color:var(--accent)}
hr.year-sep{border-top-color:var(--accent)}
hr.sep{border-top-color:var(--border)}
.issue{border-color:var(--border);background:var(--card)}
.popout{color:var(--accent);background:var(--card);border-color:var(--border)}
.popout:hover{background:var(--hover)}
.themebar{text-align:right;margin:0 0 6px}
#theme-toggle{position:absolute;opacity:0;pointer-events:none}
.theme-toggle{display:inline-block;padding:2px 10px;font-size:12.5px;line-height:1.6;border:1px solid var(--border);border-radius:999px;cursor:pointer;color:var(--fg);background:var(--card);user-select:none}
.theme-toggle .lbl-dark{display:none}
:root:has(#theme-toggle:checked) .theme-toggle .lbl-light{display:none}
:root:has(#theme-toggle:checked) .theme-toggle .lbl-dark{display:inline}"""

THEME_BAR = (
    '<div class="themebar"><input type="checkbox" id="theme-toggle">'
    '<label class="theme-toggle" for="theme-toggle">'
    '<span class="lbl-light">&#9728; Light</span>'
    '<span class="lbl-dark">&#9790; Dark</span></label></div>'
)


def apply_theme(html: str) -> str:
    if 'id="theme-toggle"' in html:
        # Already themed: refresh the theme <style> block in place so CSS
        # fixes (e.g. the long-URL wrap rule) reach published pages.
        import re

        return re.sub(
            r"<style>\n/\* theme:.*?\n</style>",
            "<style>\n" + THEME_CSS + "\n</style>",
            html,
            count=1,
            flags=re.DOTALL,
        )
    if "</head>" in html:
        html = html.replace("</head>", "<style>\n" + THEME_CSS + "\n</style>\n</head>", 1)
    marker = '<div class="wrap">'
    if marker in html:
        html = html.replace(marker, marker + "\n" + THEME_BAR, 1)
    return html


def main() -> int:
    for name in sys.argv[1:]:
        p = Path(name)
        old = p.read_text(encoding="utf-8")
        new = apply_theme(old)
        if new != old:
            p.write_text(new, encoding="utf-8")
            print(f"themed: {name}")
        else:
            print(f"unchanged: {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
