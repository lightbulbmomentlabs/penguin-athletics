#!/usr/bin/env python3
"""Checks for the Penguin website. Standard library only, nothing to install.

  python3 scripts/check.py                    check every page
  python3 scripts/check.py --only index.html  check one page (path inside public/)
  python3 scripts/check.py --launch           also fail on unfilled {{PLACEHOLDERS}}
"""
import argparse
import json
import os
import gzip
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "public"
PAGES = ["index.html", "404.html", "privacy/index.html", "terms/index.html", "support/index.html"]
HOME_FIRST_LOAD_BUDGET = 600 * 1024  # bytes, from the spec
HOME_FULL_SCROLL_WARN = 1200 * 1024
EXTERNAL = re.compile(r"^\s*(https?:)?//", re.I)
# Pages allowed one inline script (no src): the Waddle invite page opens the app; /r/ shows and copies a referral code.
# The one JavaScript file on the site: the home page's talking hero, reel, pop-ins and lazy clips.
# Deferred, small, and optional: without it the page shows every section's finished state.
SCRIPT_SRC_OK = {"index.html": "/assets/js/home.js"}
SCRIPT_FILE_OK = "assets/js/home.js"
SCRIPT_FILE_MAX = 8 * 1024
SCRIPT_OK = {"join/index.html", "r/index.html", "review/onboarding/index.html", "creators/brief/index.html"}
# Password-locked private pages (built by scripts/lock_page.mjs): a password form unlocks the page.
FORM_OK = {"review/onboarding/index.html", "creators/brief/index.html"}
# The creators page embeds one TikTok video (TikTok's embedded player, lazy-loaded). Disclosed in the privacy policy.
EMBED_OK = {"creators/index.html": "https://www.tiktok.com/player/"}
PLACEHOLDER = re.compile(r"\{\{[A-Z0-9_]+\}\}")
CSS_URL = re.compile(r"url\(\s*['\"]?([^'\")]+)")
SITE_URL = "https://penguinathletics.com"  # absolute URLs here must map to files in public/
BANNED_TAGS = {"iframe", "embed", "object", "audio", "form", "base"}


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.title = ""
        self._in_title = False
        self.description = None
        self.h1 = 0
        self.banned = []
        self.handlers = []
        self.imgs = []
        self.anchors = []
        self.links = []
        self.ids = set()
        self.label_fors = []
        self.videos = []  # (video attrs, [source attrs])
        self.scripts = []  # (attrs, text); only JSON-LD is allowed
        self.metas = {}  # property/name -> content
        self.summaries = []
        self._in_script = None
        self._in_summary = None

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if "id" in a:
            self.ids.add(a["id"])
        self.handlers += [f"<{tag} {k}>" for k in a if k.startswith("on")]
        if tag in BANNED_TAGS:
            self.banned.append((tag, a))
        if tag == "script":
            self._in_script = [a, ""]
        if tag == "summary":
            self._in_summary = ""
        if tag == "meta" and (a.get("property") or a.get("name")):
            self.metas[a.get("property") or a.get("name")] = a.get("content", "")
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "title":
            self._in_title = True
        elif tag == "meta" and a.get("name") == "description":
            self.description = a.get("content")
        elif tag == "h1":
            self.h1 += 1
        elif tag == "img":
            self.imgs.append(a)
        elif tag == "a" and "href" in a:
            self.anchors.append(a["href"])
        elif tag == "link":
            self.links.append(a)
        elif tag == "label" and "for" in a:
            self.label_fors.append(a["for"])
        elif tag == "video":
            self.videos.append((a, []))
        elif tag == "source" and self.videos:
            self.videos[-1][1].append(a)

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag == "script" and self._in_script:
            self.scripts.append(tuple(self._in_script))
            self._in_script = None
        if tag == "summary" and self._in_summary is not None:
            self.summaries.append(" ".join(self._in_summary.split()))
            self._in_summary = None

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_script:
            self._in_script[1] += data
        if self._in_summary is not None:
            self._in_summary += data


def resolve(url, base):
    """Map a site URL to a file inside public/. None for in-page anchors."""
    url = url.split("#")[0].split("?")[0]
    if not url:
        return None
    target = SITE / url.lstrip("/") if url.startswith("/") else base.parent / url
    if url.endswith("/") or target.is_dir():
        target = target / "index.html"
    return target


def exists_exact(path):
    """True if path is a file inside public/ and every component matches case exactly.

    macOS is case-insensitive but the deploy host is Linux, so Img/A.png must not
    pass for img/a.png. Anything that resolves outside public/ counts as missing.
    """
    path = Path(os.path.abspath(path))
    if not path.exists():
        return False
    try:
        path.resolve().relative_to(SITE.resolve())
        parts = path.relative_to(SITE).parts
    except ValueError:
        return False
    here = SITE
    for part in parts:
        if part not in os.listdir(here):
            return False
        here = here / part
    return True


def urls_of(img):
    """Every URL an <img> may load: all srcset entries plus the fallback src."""
    urls = [c.strip().split()[0] for c in img.get("srcset", "").split(",") if c.strip()]
    if img.get("src"):
        urls.append(img["src"])
    return urls


def site_path(url):
    """For an absolute URL on SITE_URL, the root-relative path; otherwise None."""
    if url == SITE_URL or url.startswith(SITE_URL + "/"):
        return url[len(SITE_URL):] or "/"
    return None


def video_urls(video, sources):
    """Every URL a <video> may load: its poster and each <source>."""
    return [u for u in [video.get("poster", ""), video.get("src", "")] + [s.get("src", "") or s.get("data-src", "") for s in sources] if u]


def file_key(url, base):
    """Resolved path of an existing, exact-case site file, or None."""
    f = resolve(url, base)
    return Path(os.path.abspath(f)) if f and exists_exact(f) else None


def css_urls(text):
    """url() targets in CSS that point at files (no #fragments, no data:)."""
    out = (u.strip() for u in CSS_URL.findall(text))
    return [u for u in out if u and not u.startswith(("#", "data:"))]


ITALIC_TAGS = re.compile(r"<(em|i|cite|var|dfn|address)\b|font-style:\s*italic", re.I)


def wire(data):
    """Bytes on the wire for text files: the host serves HTML and CSS compressed (brotli), so count
    them gzipped, a slightly pessimistic stand-in. Images, video, and woff2 are already compressed."""
    return len(gzip.compress(data, 9))


def report_weight(path, raw, page, errors, warnings):
    first = wire(raw.encode("utf-8"))
    sheets, assets = set(), set()
    for link in page.links:
        if "stylesheet" in link.get("rel", ""):
            f = file_key(link.get("href", ""), path)
            if f and f not in sheets:
                sheets.add(f)
                first += wire(f.read_bytes())
                css = f.read_text(encoding="utf-8")
                # Browsers only fetch an italic face when italic text renders, so skip those on pages without any.
                skip = set()
                if not ITALIC_TAGS.search(raw):
                    for face in re.findall(r"@font-face\s*\{[^}]*\}", css):
                        if re.search(r"font-style:\s*italic", face):
                            skip.update(css_urls(face))
                for u in css_urls(css):
                    a = file_key(u, f)
                    if u in skip:
                        continue
                    if a and a not in assets:
                        assets.add(a)
                        first += a.stat().st_size
    eager = {}  # file -> True if any occurrence is not lazy
    for img in page.imgs:
        files = [f for f in (file_key(u, path) for u in urls_of(img)) if f]
        if not files:
            continue
        biggest = max(files, key=lambda f: f.stat().st_size)
        eager[biggest] = eager.get(biggest, False) or img.get("loading") != "lazy"
    for video, sources in page.videos:  # autoplay loads now; count the biggest source plus the poster
        poster = file_key(video.get("poster", ""), path) if video.get("poster") else None
        if poster:
            eager[poster] = True
        # A data-lazy clip (no autoplay) only loads near the viewport, so it counts toward full scroll.
        lazy_clip = "data-lazy" in video and "autoplay" not in video
        files = [f for f in (file_key(s.get("src", "") or s.get("data-src", ""), path) for s in sources) if f]
        if files:
            biggest = max(files, key=lambda f: f.stat().st_size)
            eager[biggest] = eager.get(biggest, False) or not lazy_clip
    lazy = 0
    for f, is_eager in eager.items():
        if is_eager:
            first += f.stat().st_size
        else:
            lazy += f.stat().st_size
    full = first + lazy
    print(f"Home page: first load {first / 1024:.0f} KB, full scroll {full / 1024:.0f} KB "
          "(worst case: largest image of every srcset, the larger hero video, and the fonts "
          "it uses; italic faces count only where the page has italic text)")
    if first > HOME_FIRST_LOAD_BUDGET:
        errors.append(f"index.html: first load {first // 1024} KB is over the 600 KB budget")
    if full > HOME_FULL_SCROLL_WARN:
        warnings.append(f"index.html: full scroll {full // 1024} KB is over 1200 KB")


def check_page(rel, errors, warnings, launch):
    path = SITE / rel
    if not exists_exact(path):
        errors.append(f"{rel}: page is missing")
        return
    raw = path.read_text(encoding="utf-8")
    page = Page()
    page.feed(raw)

    if page.lang != "en":
        errors.append(f'{rel}: <html> needs lang="en"')
    if not page.title.strip():
        errors.append(f"{rel}: missing <title>")
    if not page.description:
        errors.append(f"{rel}: missing meta description")
    if page.h1 != 1:
        errors.append(f"{rel}: needs exactly one <h1>, found {page.h1}")
    for tag, attrs in page.banned:
        ok_src = EMBED_OK.get(rel)
        if tag == "iframe" and ok_src and attrs.get("src", "").startswith(ok_src) and attrs.get("loading") == "lazy":
            continue
        if tag == "form" and rel in FORM_OK:
            continue
        errors.append(f"{rel}: <{tag}> is not allowed (no JS, no embeds)")
    graph = []
    for attrs, text in page.scripts:
        # The Waddle invite page needs one small inline script to build the penguin:// link.
        if rel in SCRIPT_OK and not attrs.get("src") and attrs.get("type") in (None, "", "text/javascript"):
            continue
        if attrs.get("src") and SCRIPT_SRC_OK.get(rel) == attrs.get("src") and "defer" in attrs and not text.strip():
            continue
        if attrs.get("type") != "application/ld+json" or attrs.get("src"):
            errors.append(f"{rel}: <script> is not allowed (only inline application/ld+json)")
            continue
        try:
            data = json.loads(text)
        except ValueError as e:
            errors.append(f"{rel}: structured data is not valid JSON ({e})")
            continue
        if data.get("@context") != "https://schema.org":
            errors.append(f"{rel}: structured data needs @context https://schema.org")
        graph += data.get("@graph", [data])
    for node in graph:
        if node.get("@type") == "FAQPage":
            for q in node.get("mainEntity", []):
                if " ".join(q.get("name", "").split()) not in page.summaries:
                    errors.append(f"{rel}: FAQ structured data question not on the page: {q.get('name', '')[:60]}")
    indexable = "noindex" not in page.metas.get("robots", "")
    if indexable:
        canon = [l.get("href", "") for l in page.links if "canonical" in l.get("rel", "")]
        if len(canon) != 1:
            errors.append(f"{rel}: needs exactly one canonical link")
        if not graph:
            errors.append(f"{rel}: missing JSON-LD structured data")
        for key in ("og:title", "og:description", "og:url", "og:image", "twitter:card"):
            if not page.metas.get(key):
                errors.append(f"{rel}: missing {key}")
    for key in ("og:image", "twitter:image", "og:url"):
        u = page.metas.get(key)
        if not u:
            continue
        sp = site_path(u)
        if sp is None:
            errors.append(f"{rel}: {key} must be an absolute {SITE_URL} URL, got {u}")
        elif not exists_exact(resolve(sp, path)):
            errors.append(f"{rel}: {key} points at a missing file {u}")
    for handler in page.handlers:
        errors.append(f"{rel}: inline JS handler {handler}")
    for target in page.label_fors:
        if target not in page.ids:
            errors.append(f'{rel}: <label for="{target}"> has no matching id')
    for u in css_urls(raw):
        if EXTERNAL.match(u):
            errors.append(f"{rel}: external url() {u}")

    for img in page.imgs:
        name = img.get("src", "?")
        if "alt" not in img:
            errors.append(f"{rel}: <img {name}> missing alt")
        if not img.get("width") or not img.get("height"):
            errors.append(f"{rel}: <img {name}> missing width/height")
        for u in urls_of(img):
            if EXTERNAL.match(u):
                errors.append(f"{rel}: external image {u}")
                continue
            target = resolve(u, path)
            if target and not exists_exact(target):
                errors.append(f"{rel}: missing image {u}")

    for video, sources in page.videos:
        for need in ("muted", "playsinline"):
            if need not in video:
                errors.append(f"{rel}: <video> needs {need} (autoplay rules)")
        if not video.get("width") or not video.get("height"):
            errors.append(f"{rel}: <video> missing width/height")
        for u in video_urls(video, sources):
            if EXTERNAL.match(u):
                errors.append(f"{rel}: external video {u}")
                continue
            target = resolve(u, path)
            if target and not exists_exact(target):
                errors.append(f"{rel}: missing video file {u}")

    for link in page.links:
        href = link.get("href", "")
        if "canonical" in link.get("rel", ""):
            sp = site_path(href)
            if sp is None or not exists_exact(resolve(sp, path)):
                errors.append(f"{rel}: canonical must be an existing {SITE_URL} page, got {href}")
            continue
        if EXTERNAL.match(href):
            errors.append(f"{rel}: external <link> {href}")
            continue
        target = resolve(href, path) if href else None
        if target and not exists_exact(target):
            errors.append(f"{rel}: missing <link> target {href}")

    for href in page.anchors:
        if href.startswith("#"):
            if len(href) > 1 and href[1:] not in page.ids:
                errors.append(f"{rel}: broken in-page anchor {href}")
            continue
        if href.startswith(("mailto:", "tel:", "penguin:")) or EXTERNAL.match(href):
            continue
        target = resolve(href, path)
        if target and not exists_exact(target):
            errors.append(f"{rel}: broken link {href}")

    if rel == "404.html":  # served at any depth, so internal URLs must start with /
        urls = list(page.anchors) + [l.get("href", "") for l in page.links]
        for img in page.imgs:
            urls += urls_of(img)
        for video, sources in page.videos:
            urls += video_urls(video, sources)
        for u in urls:
            if u and not u.startswith(("/", "#", "mailto:", "tel:", "data:")) and not EXTERNAL.match(u):
                errors.append(f"{rel}: internal URL must be root-absolute: {u}")

    for ph in sorted(set(PLACEHOLDER.findall(raw))):
        (errors if launch else warnings).append(f"{rel}: unfilled {ph}")

    if rel == "index.html":
        report_weight(path, raw, page, errors, warnings)


def check_crawl_files(errors):
    robots, sitemap = SITE / "robots.txt", SITE / "sitemap.xml"
    if not robots.exists() or f"Sitemap: {SITE_URL}/sitemap.xml" not in robots.read_text(encoding="utf-8"):
        errors.append("robots.txt: missing, or doesn't point at the sitemap")
    if not sitemap.exists():
        errors.append("sitemap.xml: missing")
        return
    for loc in re.findall(r"<loc>(.*?)</loc>", sitemap.read_text(encoding="utf-8")):
        sp = site_path(loc)
        if sp is None or not exists_exact(resolve(sp, sitemap)):
            errors.append(f"sitemap.xml: {loc} is not a page on the site")


def check_app_yaml(errors, warnings, launch):
    f = SITE.parent / ".do" / "app.yaml"
    if f.exists():
        for ph in sorted(set(PLACEHOLDER.findall(f.read_text(encoding="utf-8")))):
            (errors if launch else warnings).append(f".do/app.yaml: unfilled {ph}")


def check_learn(errors):
    """Learn sources are valid, generated pages are current, and every page is in the sitemap."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_learn
    out, problems = build_learn.build()
    errors += [f"content/learn: {p}" for p in problems]
    for path, text in out.items():
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            errors.append(f"{path.relative_to(SITE.parent)}: out of date; run python3 scripts/build_learn.py")
    for d in build_learn.stale_dirs(out):
        errors.append(f"{d.relative_to(SITE.parent)}: source was deleted; run python3 scripts/build_learn.py")
    sitemap = (SITE / "sitemap.xml").read_text(encoding="utf-8") if (SITE / "sitemap.xml").exists() else ""
    for page in sorted(SITE.glob("learn/**/index.html")):
        loc = SITE_URL + "/" + page.parent.relative_to(SITE).as_posix() + "/"
        if f"<loc>{loc}</loc>" not in sitemap:
            errors.append(f"sitemap.xml: missing {loc}")
        raw = page.read_text(encoding="utf-8")
        if build_learn.GENERATED in raw and '<article class="learn-article">' in raw and '"@type": "Article"' not in raw:
            errors.append(f"{page.relative_to(SITE)}: article page is missing Article structured data")


def check_assets(errors):
    for css in sorted(SITE.glob("assets/css/*.css")):
        text = css.read_text(encoding="utf-8")
        if "@import" in text:
            errors.append(f"{css.name}: @import adds a request; put everything in one file")
        for u in css_urls(text):
            if EXTERNAL.match(u):
                errors.append(f"{css.name}: external url() {u}")
                continue
            target = resolve(u, css)
            if target and not exists_exact(target):
                errors.append(f"{css.name}: missing file {u}")
    for js in SITE.rglob("*.js"):
        rel = js.relative_to(SITE).as_posix()
        if rel != SCRIPT_FILE_OK:
            errors.append(f"{rel}: no JavaScript files allowed (only {SCRIPT_FILE_OK})")
        elif js.stat().st_size > SCRIPT_FILE_MAX:
            errors.append(f"{rel}: {js.stat().st_size} bytes, keep it under {SCRIPT_FILE_MAX}")


CHROME_SKIP = {"review/onboarding/index.html"}  # private internal board, not part of the site


def check_chrome(errors):
    """Every page carries the one shared header and footer from site_chrome.py."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import site_chrome
    want_h, want_f = site_chrome.normalize(site_chrome.header()), site_chrome.normalize(site_chrome.footer())
    for page in sorted(SITE.rglob("*.html")):
        rel = page.relative_to(SITE).as_posix()
        if rel in CHROME_SKIP:
            continue
        text = page.read_text(encoding="utf-8")
        h, f = site_chrome.HEADER_RE.search(text), site_chrome.FOOTER_RE.search(text)
        if not h or site_chrome.normalize(h.group(0)) != want_h:
            errors.append(f"{rel}: header differs from site_chrome.py, run python3 scripts/stamp_chrome.py")
        if not f or site_chrome.normalize(f.group(0)) != want_f:
            errors.append(f"{rel}: footer differs from site_chrome.py, run python3 scripts/stamp_chrome.py")


def check_css_version(errors):
    """Every page must link site.css with the current ?v= hash, so a CSS change is never served stale."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from css_version import css_href
    want = css_href()
    for page in sorted(SITE.rglob("*.html")):
        for href in re.findall(r'href="(/assets/css/site\.css[^"]*)"', page.read_text(encoding="utf-8")):
            if href != want:
                errors.append(f"{page.relative_to(SITE)}: links {href}, run python3 scripts/css_version.py")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", action="append", help="page path inside public/")
    parser.add_argument("--launch", action="store_true", help="fail on unfilled placeholders")
    args = parser.parse_args()

    errors, warnings = [], []
    pages = args.only or PAGES + sorted(
        p.relative_to(SITE).as_posix() for p in SITE.rglob("*.html")
        if p.relative_to(SITE).as_posix() not in PAGES)
    for rel in pages:
        check_page(rel, errors, warnings, args.launch)
    check_app_yaml(errors, warnings, args.launch)
    check_crawl_files(errors)
    check_learn(errors)
    check_assets(errors)
    check_css_version(errors)
    check_chrome(errors)

    for w in warnings:
        print("warn:", w)
    for e in errors:
        print("FAIL:", e)
    if errors:
        sys.exit(1)
    print("All checks passed.")


if __name__ == "__main__":
    main()
