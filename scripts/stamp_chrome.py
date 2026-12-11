"""Write the shared header and footer (site_chrome.py) into every hand-made page.

Learn pages get theirs from build_learn.py. Pages without a header yet (404, the Waddle
invite and referral pages) get one before <main> and the footer after </main>.
Run after changing site_chrome.py:  python3 scripts/stamp_chrome.py
"""
from pathlib import Path

import site_chrome

SITE = Path(__file__).resolve().parent.parent / "public"
# Page -> the nav link marked as the current page.
PAGES = {
    "index.html": "/",
    "404.html": None,
    "creators/index.html": "/creators/",
    "creators/brief/index.html": "/creators/",
    "privacy/index.html": None,
    "terms/index.html": None,
    "support/index.html": "/support/",
    "join/index.html": None,
    "r/index.html": None,
    "learn/editorial-policy/index.html": "/learn/",
}


def stamp(text, current):
    head, foot = site_chrome.header(current), site_chrome.footer()
    if site_chrome.HEADER_RE.search(text):
        text = site_chrome.HEADER_RE.sub(lambda m: head, text, count=1)
    else:
        i = text.index("<main")
        text = text[:i] + head + "\n" + text[i:]
    if site_chrome.FOOTER_RE.search(text):
        text = site_chrome.FOOTER_RE.sub(lambda m: foot, text, count=1)
    else:
        i = text.index("</main>") + len("</main>")
        text = text[:i] + "\n" + foot + text[i:]
    return text


if __name__ == "__main__":
    changed = 0
    for rel, current in PAGES.items():
        page = SITE / rel
        old = page.read_text(encoding="utf-8")
        new = stamp(old, current)
        if new != old:
            page.write_text(new, encoding="utf-8")
            changed += 1
    print(f"header and footer: updated {changed} pages")
