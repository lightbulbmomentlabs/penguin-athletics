// Builds a password-locked page from a static folder (an index.html plus the images it loads).
// The page, with every image inlined, is encrypted with AES-GCM using a key derived from the
// password (PBKDF2-SHA256). Only the encrypted blob is published, so the repo and the server
// never hold the readable page or the screenshots. The browser decrypts it after the password.
//
// Usage: LOCK_PASSWORD=... node scripts/lock_page.mjs <source-folder> <output.html> "<title>"
// The source folder's index.html must load images as `shots/${name}.jpg` (template literals)
// or as plain "shots/name.jpg" / "shots/name.webp" / "shots/name.mp4" strings. Pages should turn video data URIs
// into blob URLs before playing them (iOS Safari won't play a data: video).
import { readFileSync, readdirSync, writeFileSync, mkdirSync } from "node:fs";
import { join, dirname } from "node:path";
import { webcrypto as crypto, createHash } from "node:crypto";

const [src, out, title = "Private"] = process.argv.slice(2);
const password = process.env.LOCK_PASSWORD;
// Same ?v= stamp as scripts/css_version.py, so the stylesheet is never served stale.
const cssHref = "/assets/css/site.css?v=" + createHash("md5").update(readFileSync(new URL("../public/assets/css/site.css", import.meta.url))).digest("hex").slice(0, 8);
// LOCK_SITE=1 wraps the password screen in the site's own header, footer and stylesheet.
const siteChrome = process.env.LOCK_SITE === "1";
const chromeFrom = readFileSync(new URL("../public/creators/index.html", import.meta.url), "utf8").replace(/ aria-current="page"/g, "");
const siteHeader = siteChrome ? chromeFrom.match(/<header class="site-header">[\s\S]*?<\/header>/)[0] : "";
const siteFooter = siteChrome ? chromeFrom.match(/<footer class="site-footer">[\s\S]*?<\/footer>/)[0] : "";
if (!src || !out || !password) {
  console.error('Usage: LOCK_PASSWORD=... node scripts/lock_page.mjs <source-folder> <output.html> "<title>"');
  process.exit(1);
}

// Inline every screenshot as a data URI, then point the page's image paths at that map.
const shots = {};
const TYPES = { jpg: "image/jpeg", webp: "image/webp", mp4: "video/mp4" };
for (const f of readdirSync(join(src, "shots")).sort()) {
  const ext = f.split(".").pop();
  if (!TYPES[ext]) continue;
  // JPEGs use the bare name; other files keep their extension in the key (name.mp4, name.webp).
  const name = ext === "jpg" ? f.slice(0, -4) : f;
  shots[name] = `data:${TYPES[ext]};base64,` + readFileSync(join(src, "shots", f)).toString("base64");
}
let html = readFileSync(join(src, "index.html"), "utf8");
const before = html;
html = html.replace(/shots\/\$\{([^}]+)\}\.jpg/g, "${__SHOTS[$1]}");
html = html.replace(/(["'])shots\/([\w-]+)\.(jpg|webp|mp4)\1/g, (_, q, name, ext) => {
  const key = ext === "jpg" ? name : `${name}.${ext}`;
  if (!shots[key]) throw new Error(`Missing file: shots/${name}.${ext}`);
  return q + shots[key] + q;
});
if (html === before) throw new Error("No shots/ references were rewritten; check the source page.");
html = html.replace(/\/assets\/css\/site\.css(\?v=\w+)?"/g, cssHref + '"');
const images = Object.fromEntries(Object.entries(shots).filter(([k]) => !k.includes(".")));
html = html.replace("<head>", `<head>\n<script>window.__SHOTS=${JSON.stringify(images)};</script>`);

const enc = new TextEncoder();
const salt = crypto.getRandomValues(new Uint8Array(16));
const iv = crypto.getRandomValues(new Uint8Array(12));
const ITER = 600000;
const base = await crypto.subtle.importKey("raw", enc.encode(password), "PBKDF2", false, ["deriveKey"]);
const key = await crypto.subtle.deriveKey({ name: "PBKDF2", salt, iterations: ITER, hash: "SHA-256" }, base,
  { name: "AES-GCM", length: 256 }, false, ["encrypt"]);
const ct = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv }, key, enc.encode(html)));
const b64 = (u) => Buffer.from(u).toString("base64");

const page = `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow, noarchive">
<meta name="description" content="A private page. Password required.">
<title>${title}</title>${siteChrome ? `
<link rel="icon" href="/assets/favicon-32.png" sizes="32x32" type="image/png">
<link rel="stylesheet" href="${cssHref}">` : ""}
<style>
:root { --g-bg: #fff5e0; --g-card: #ffffff; --g-ink: #1c2440; --g-muted: #5b6380; --g-accent: #c8382c; --g-line: #e8dcc4; }
@media (prefers-color-scheme: dark) { :root:not(:has(body.site)) { --g-bg: #0f1429; --g-card: #1c2440; --g-ink: #fff5e0; --g-muted: #b9bfd3; --g-accent: #ff8a7d; --g-line: #2e3858; } }
* { box-sizing: border-box; }
body:not(.site) { margin: 0; min-height: 100vh; display: grid; place-items: center; padding: 24px 16px; background: var(--g-bg); color: var(--g-ink);
  font: 16px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
main.gate { width: 100%; max-width: 380px; padding: 28px; border-radius: 24px; background: var(--g-card); box-shadow: 0 10px 0 rgba(15, 20, 41, 0.12); }
.gate h1 { margin: 0 0 6px; font-size: 1.5rem; line-height: 1.2; }
.gate p { margin: 0 0 20px; color: var(--g-muted); }
.gate label { display: block; margin-bottom: 6px; font-weight: 600; }
.gate input { width: 100%; padding: 12px 14px; border: 2px solid var(--g-line); border-radius: 12px; background: transparent; color: inherit; font: inherit; }
.gate input:focus { outline: 3px solid var(--g-accent); outline-offset: 1px; border-color: transparent; }
.gate button { width: 100%; margin-top: 14px; padding: 12px; border: 0; border-radius: 999px; background: var(--g-ink); color: var(--g-bg); font: inherit; font-weight: 700; cursor: pointer; }
.gate button:disabled { opacity: 0.6; cursor: progress; }
.gate .err { min-height: 1.5em; margin: 12px 0 0; color: var(--g-accent); font-weight: 600; }${siteChrome ? `
body.site { display: flex; flex-direction: column; min-height: 100vh; background: var(--yellow); }
body.site main.gate { margin: clamp(40px, 10vh, 96px) auto; width: calc(100% - 32px); max-width: 420px; border: 3px solid var(--ink); border-radius: var(--radius); background: #fff; box-shadow: 8px 8px 0 var(--ink); rotate: -0.6deg; }
body.site .gate h1 { font: 800 clamp(2.4rem, 9vw, 3.2rem)/0.9 var(--display); text-transform: uppercase; margin-bottom: 10px; }
body.site .gate p { color: var(--ink); font-weight: 500; }
body.site .gate input { border: 3px solid var(--ink); border-radius: 10px; }
body.site .gate input:focus { outline: 3px solid var(--coral); border-color: var(--ink); }
body.site .gate button { border: 3px solid var(--ink); background: var(--coral); color: var(--ink); font: 800 1.35rem/1 var(--display); text-transform: uppercase; letter-spacing: 0.03em; box-shadow: 4px 4px 0 var(--ink); }
body.site .gate button:active { translate: 2px 2px; box-shadow: 2px 2px 0 var(--ink); }
body.site .site-footer { margin-top: auto; }` : ""}
</style>
</head>
<body${siteChrome ? ' class="site"' : ""}>
${siteHeader}
<main class="gate">
  <h1>${title}</h1>
  <p>Creators only. Enter the password Gary sent you.</p>
  <form id="f">
    <label for="pw">Password</label>
    <input id="pw" type="password" autocomplete="current-password" autofocus required>
    <button id="go" type="submit">View the page</button>
    <p class="err" id="err" role="alert"></p>
  </form>
</main>
${siteFooter}
<script>
const D = { salt: "${b64(salt)}", iv: "${b64(iv)}", iter: ${ITER}, ct: "${b64(ct)}" };
const bytes = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
async function unlock(pw) {
  const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(pw), "PBKDF2", false, ["deriveKey"]);
  const key = await crypto.subtle.deriveKey({ name: "PBKDF2", salt: bytes(D.salt), iterations: D.iter, hash: "SHA-256" }, base,
    { name: "AES-GCM", length: 256 }, false, ["decrypt"]);
  return new TextDecoder().decode(await crypto.subtle.decrypt({ name: "AES-GCM", iv: bytes(D.iv) }, key, bytes(D.ct)));
}
function show(html) { document.open(); document.write(html); document.close(); }
let saved = null;
try { saved = sessionStorage.getItem("lockpw"); } catch (e) {}
if (saved) unlock(saved).then(show).catch(() => { try { sessionStorage.removeItem("lockpw"); } catch (e) {} });
document.getElementById("f").addEventListener("submit", async (e) => {
  e.preventDefault();
  const pw = document.getElementById("pw").value, go = document.getElementById("go"), err = document.getElementById("err");
  go.disabled = true; go.textContent = "Unlocking…"; err.textContent = "";
  try {
    const html = await unlock(pw);
    try { sessionStorage.setItem("lockpw", pw); } catch (e) {}
    show(html);
  } catch (x) {
    err.textContent = "That password didn't work. Try again.";
    go.disabled = false; go.textContent = "View the page";
  }
});
</script>
</body>
</html>
`;
mkdirSync(dirname(out), { recursive: true });
writeFileSync(out, page);
console.log(`Wrote ${out}: ${(page.length / 1024 / 1024).toFixed(1)} MB, ${Object.keys(shots).length} screenshots inlined`);
