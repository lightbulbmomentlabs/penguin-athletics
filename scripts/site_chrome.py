"""The site's one header and one footer, shared by every page.

build_learn.py writes them into the Learn pages; stamp_chrome.py writes them into the
hand-made pages; check.py fails any page whose header or footer drifts from these.
"""
import re

APP_STORE = "https://apps.apple.com/us/app/penguin-step-counter-pedometer/id6831137240"
NAV = [("/learn/", "Learn"), ("/creators/", "Creators"), ("/support/", "Support")]
TIKTOK = "https://www.tiktok.com/@penguinathletics"
INSTAGRAM = "https://www.instagram.com/penguinathletics/"
DISCORD = "https://discord.gg/VuyhfnPrpf"
SVG = {
    "TikTok": '<path fill="currentColor" d="M12.53.02c1.31-.02 2.61-.01 3.91-.02.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.93-.01 2.92.01 5.84-.02 8.75-.08 1.4-.54 2.79-1.35 3.94-1.31 1.92-3.58 3.17-5.91 3.21-1.43.08-2.86-.31-4.08-1.03-2.02-1.19-3.44-3.37-3.65-5.71-.02-.5-.03-1-.01-1.49.18-1.9 1.12-3.72 2.58-4.96 1.66-1.44 3.98-2.13 6.15-1.72.02 1.48-.04 2.96-.04 4.44-.99-.32-2.15-.23-3.02.37-.63.41-1.11 1.04-1.36 1.75-.21.51-.15 1.07-.14 1.61.24 1.64 1.82 3.02 3.5 2.87 1.12-.01 2.19-.66 2.77-1.61.19-.33.4-.67.41-1.06.1-1.79.06-3.57.07-5.36.01-4.03-.01-8.05.02-12.07z"/>',
    "Instagram": '<rect x="2.5" y="2.5" width="19" height="19" rx="5.5" fill="none" stroke="currentColor" stroke-width="2.2"/><circle cx="12" cy="12" r="4.3" fill="none" stroke="currentColor" stroke-width="2.2"/><circle cx="17.6" cy="6.4" r="1.4" fill="currentColor"/>',
    "Discord": '<path fill="currentColor" d="M20.317 4.37a19.791 19.791 0 0 0-4.885-1.515.074.074 0 0 0-.079.037c-.21.375-.444.864-.608 1.25a18.27 18.27 0 0 0-5.487 0 12.64 12.64 0 0 0-.617-1.25.077.077 0 0 0-.079-.037A19.736 19.736 0 0 0 3.677 4.37a.07.07 0 0 0-.032.027C.533 9.046-.32 13.58.099 18.057a.082.082 0 0 0 .031.057 19.9 19.9 0 0 0 5.993 3.03.078.078 0 0 0 .084-.028 14.09 14.09 0 0 0 1.226-1.994.076.076 0 0 0-.041-.106 13.107 13.107 0 0 1-1.872-.892.077.077 0 0 1-.008-.128 10.2 10.2 0 0 0 .372-.292.074.074 0 0 1 .077-.01c3.928 1.793 8.18 1.793 12.062 0a.074.074 0 0 1 .078.01c.12.098.246.198.373.292a.077.077 0 0 1-.006.127 12.299 12.299 0 0 1-1.873.892.077.077 0 0 0-.041.107c.36.698.772 1.362 1.225 1.993a.076.076 0 0 0 .084.028 19.839 19.839 0 0 0 6.002-3.03.077.077 0 0 0 .032-.054c.5-5.177-.838-9.674-3.549-13.66a.061.061 0 0 0-.031-.03zM8.02 15.33c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.956-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.956 2.418-2.157 2.418zm7.975 0c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.955-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.946 2.418-2.157 2.418z"/>',
}


def _svg(name):
    return f'<svg viewBox="0 0 24 24" aria-hidden="true">{SVG[name]}</svg>'


def header(current=None):
    def link(p, name):
        cur = ' aria-current="page"' if p == current else ""
        return f'<a href="{p}"{cur}>{name}</a>'
    desktop = "\n      ".join(link(p, n) for p, n in NAV)
    menu = "\n        ".join(link(p, n) for p, n in [("/", "Home")] + NAV)
    return f"""<header class="site-header">
  <div class="wrap">
    <a class="logo" href="/"><img src="/assets/img/icon-80.webp" alt="" width="80" height="80"><img class="logo-word" src="/assets/logo/penguin-wordmark.svg?v=2" alt="Penguin" width="1608" height="712"></a>
    <nav class="site-nav" aria-label="Site">
      {desktop}
    </nav>
    <div class="header-social">
      <a href="{TIKTOK}" aria-label="Penguin on TikTok">{_svg("TikTok")}</a>
      <a href="{INSTAGRAM}" aria-label="Penguin on Instagram">{_svg("Instagram")}</a>
      <a href="{DISCORD}" aria-label="Penguin on Discord">{_svg("Discord")}</a>
    </div>
    <a class="get-app" href="{APP_STORE}">Get the app</a>
    <details class="menu">
      <summary><span class="menu-icon" aria-hidden="true"></span><span class="sr-only">Menu</span></summary>
      <nav class="menu-panel" aria-label="Site menu">
        {menu}
        <a href="{DISCORD}">Discord</a>
        <a class="menu-get" href="{APP_STORE}">Get the app</a>
      </nav>
    </details>
  </div>
</header>"""


def footer():
    return f"""<footer class="site-footer">
  <div class="wrap">
    <div class="footer-end">
      <p class="sign-off">Go<br> outside.</p>
      <div class="footer-peng"><img src="/assets/img/creator-hyped-poster-640.webp" alt="" width="640" height="640" loading="lazy"></div>
    </div>
    <div class="footer-badge">
      <a class="app-store-badge" href="{APP_STORE}"><img src="/assets/img/app-store-badge-white.svg" width="168" height="56" alt="Download on the App Store" loading="lazy"></a>
    </div>
    <div class="socials">
      <a class="social-tiktok" href="{TIKTOK}">{_svg("TikTok")}<span><small>TikTok</small>@penguinathletics</span></a>
      <a class="social-instagram" href="{INSTAGRAM}">{_svg("Instagram")}<span><small>Instagram</small>@penguinathletics</span></a>
      <a class="social-discord" href="{DISCORD}">{_svg("Discord")}<span><small>Discord</small>Join the waddle</span></a>
    </div>
    <nav aria-label="Footer">
      <a href="/learn/">Learn</a>
      <a href="/creators/">Creators</a>
      <a href="/support/">Support</a>
      <a href="/privacy/">Privacy Policy</a>
      <a href="/terms/">Terms of Service</a>
    </nav>
    <a class="footer-logo" href="/"><img src="/assets/logo/penguin-wordmark.svg?v=2" alt="Penguin home" width="1608" height="712" loading="lazy"></a>
    <p class="fine">© 2026 Lightbulb Moment Labs, Inc. Not affiliated with any actual penguins.</p>
  </div>
</footer>"""


HEADER_RE = re.compile(r'<header class="site-header">.*?</header>', re.S)
FOOTER_RE = re.compile(r'<footer class="site-footer">.*?</footer>', re.S)


def normalize(block):
    """A page's header or footer with the current-page marker taken out, for comparing."""
    return block.replace(' aria-current="page"', "")
