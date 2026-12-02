"""Stamp every page's site.css link with a hash of the stylesheet (?v=xxxxxxxx).

The CDN and browsers cache /assets/css/site.css, so a CSS change can reach a visitor
after the HTML that needs it. A new ?v= on each change makes every page fetch the new file.
Run after editing site.css:  python3 scripts/css_version.py
"""
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / "public/assets/css/site.css"
LINK = re.compile(r'/assets/css/site\.css(?:\?v=\w+)?"')


def css_version():
    return hashlib.md5(CSS.read_bytes()).hexdigest()[:8]


def css_href():
    return f"/assets/css/site.css?v={css_version()}"


if __name__ == "__main__":
    href = css_href()
    changed = 0
    for page in (ROOT / "public").rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        new = LINK.sub(href + '"', text)
        if new != text:
            page.write_text(new, encoding="utf-8")
            changed += 1
    print(f"{href}: updated {changed} pages")
