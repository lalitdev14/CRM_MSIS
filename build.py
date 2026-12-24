#!/usr/bin/env python3
"""Build Django CMS-ready snippets of the MSIS and ITP pages.

Run from the MSIS_Redesign repo, with this folder placed at cms-ready/:  python3 cms-ready/build.py

Reads the main pages (../index.html, ../itp.html) and assets, and writes:
  msis-snippet.html, itp-snippet.html   paste into a Django CMS Snippet plugin
  assets/msis-cms.css, assets/itp-cms.css   all rules scoped under .msis-page
  assets/msis-cms.js, assets/itp-cms.js     page scripts, safe without our header/menu
  assets/images/...                         copied images
  preview/*.html                            local test pages inside a fake CMS layout

The snippets keep only page content (no Courant header, side menu or footer, which
the CMS site provides) and use placeholder tokens for URLs:
  __ASSET_BASE__   where you upload the assets folder, e.g. /static/msis
  __MSIS_URL__     the CMS page URL of the MSIS page, e.g. /msis/
  __ITP_URL__      the CMS page URL of the ITP page, e.g. /msis/itp/
  __STUDENTS_URL__ the CMS page URL of the student profiles page
"""
import base64
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
OUT_ASSETS = os.path.join(HERE, "assets")
SCOPE = ".msis-page"


def read(path):
    with open(os.path.join(SRC, path), encoding="utf-8") as f:
        return f.read()


def read_out(path):
    with open(os.path.join(HERE, path), encoding="utf-8") as f:
        return f.read()


def write(path, text):
    full = os.path.join(HERE, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(text)


# ---------------------------------------------------------------- CSS scoping
def split_top(s, sep=","):
    """Split on sep, ignoring separators inside parentheses or brackets."""
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == sep and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return out


def scope_selector(sel):
    sel = sel.strip()
    if not sel:
        return []
    if sel.startswith(":root"):
        if "data-theme" in sel:
            return []                      # dark-theme toggles: CMS pages stay light
        return [SCOPE + sel[len(":root"):]]
    for root in ("html", "body"):
        if sel == root or sel.startswith(root + " ") or sel.startswith(root + ":") or sel.startswith(root + "::"):
            rest = sel[len(root):]
            return [SCOPE + rest]
    if sel == "*":
        return [SCOPE, SCOPE + " *"]
    return [SCOPE + " " + sel]


def parse_blocks(css):
    """Yield (prelude, body) for each top-level block."""
    i, n = 0, len(css)
    while i < n:
        j = css.find("{", i)
        if j == -1:
            break
        prelude = css[i:j].strip()
        depth, k = 1, j + 1
        while k < n and depth:
            if css[k] == "{":
                depth += 1
            elif css[k] == "}":
                depth -= 1
            k += 1
        yield prelude, css[j + 1:k - 1]
        i = k


def scope_css(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = []
    for prelude, body in parse_blocks(css):
        low = prelude.lower()
        if low.startswith("@media"):
            if "prefers-color-scheme" in low:
                continue                   # drop dark-mode overrides
            inner = scope_css(body)
            if inner.strip():
                out.append(prelude + "{" + inner + "}")
        elif low.startswith("@supports"):
            out.append(prelude + "{" + scope_css(body) + "}")
        elif low.startswith("@"):
            out.append(prelude + "{" + body + "}")   # @keyframes, @font-face: unchanged
        else:
            if prelude.strip() == "html" and "scroll" in body:
                continue
            sels = []
            for s in split_top(prelude):
                sels += scope_selector(s)
            if sels:
                out.append(",".join(sels) + "{" + body.strip() + "}")
    return "\n".join(out)


def fit_column(css):
    """Make the styles follow the CMS content column, not the browser window or root font.

    rem -> px: the site may set a small root font size, which would shrink rem values.
    vw -> cqi and @media width -> @container: layouts switch on the column's width.
    """
    css = re.sub(r"(?<![\w.])(\d*\.?\d+)rem\b", lambda m: "%gpx" % round(float(m.group(1)) * 16, 2), css)
    css = re.sub(r"(?<![\w.])(\d*\.?\d+)vw\b", r"\1cqi", css)
    css = re.sub(r"@media\s*\(((?:max|min)-width:\s*\d+px)\)", r"@container msis (\1)", css)
    return css


# ---------------------------------------------------------------- HTML
def content_of(page):
    """Banner + in-page tabs + hero + main, without header, side menu or footer."""
    banner = re.search(r'<div class="banner".*?\n</div>\n', page, re.S).group(0)
    body = re.search(r'(<nav class="ptabs".*?</main>)', page, re.S).group(1)
    body = re.sub(r"<!-- Hero photo:.*?-->\n", "", body)
    return banner + "\n" + body


def whole_of(page):
    """Header, side menu, banner, tabs, hero, main and footer: the whole redesigned page."""
    html = re.search(r'(<header class="site-head">.*?\n</footer>)', page, re.S).group(1)
    return re.sub(r"<!-- Hero photo:.*?-->\n", "", html)


# Page addresses relative to each other. On cs.nyu.edu both pages sit side by side under MSIS:
#   .../masters-of-science-in-information-systems-msis/program-overview/   (MSIS page)
#   .../masters-of-science-in-information-systems-msis/itp/                (ITP page)
# Django CMS page URLs end in "/".
LINKS = {"msis": {"index.html": "./", "itp.html": "../itp/"},
         "itp": {"index.html": "../program-overview/", "itp.html": "./"}}


def tokenize_links(html, page):
    html = html.replace('src="assets/', 'src="__ASSET_BASE__/')
    for file, url in LINKS[page].items():
        html = re.sub(r'href="%s(#[^"]*)?"' % re.escape(file), lambda m: 'href="' + url + (m.group(1) or "") + '"', html)
    # The student profiles page has no CMS version: drop links to it.
    html = re.sub(r' *<a href="students\.html[^"]*"[^>]*>.*?</a>', "", html)
    return html


FONT = ('<link rel="stylesheet" href="https://courant.nyu.edu/static/cims/ui/css/fonts.css">\n'
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@500;700;800;900&family=Inter:wght@400;500;600;700&display=swap">')


def snippet(page, css_files, js_files, label, kind, full=False):
    links = "\n".join('<link rel="stylesheet" href="__ASSET_BASE__/%s">' % c for c in css_files)
    scripts = "\n".join('<script src="__ASSET_BASE__/%s"></script>' % j for j in js_files)
    return (
        "<!-- %s for a Django CMS Snippet. Set __ASSET_BASE__ to the URL of the uploaded assets folder. -->\n"
        "%s\n%s\n<div class=\"msis-page%s\" data-asset-base=\"__ASSET_BASE__\" data-itp-url=\"%s\">\n%s\n</div>\n%s\n"
        % (label, FONT, links, " msis-full" if full else "", LINKS[kind]["itp.html"],
           tokenize_links(whole_of(page) if full else content_of(page), kind), scripts)
    )


# ---------------------------------------------------------------- JS
def site_js_for_cms():
    """site.js without the side and mobile menus: a CMS page uses the site's own navigation."""
    js = read("assets/site.js")
    start = js.index("  // ---------- Side menu")
    end = js.index("  // ---------- Hero:")
    return js[:start] + js[end:]


def site_js_full(kind):
    """Complete site.js (side and mobile menus included), with CMS page links."""
    js = read("assets/site.js")
    js = js.replace('const M = page === "msis" ? "" : "index.html";', 'const M = page === "msis" ? "" : "%s";' % LINKS["itp"]["index.html"])
    js = js.replace('const I = page === "itp" ? "" : "itp.html";', 'const I = page === "itp" ? "" : MSIS_ITP_URL;')
    js = js.replace('["ITP course page", "itp.html", page === "itp"]', '["ITP course page", MSIS_ITP_URL, page === "itp"]')
    js = re.sub(r'\n *\["Student profiles", "students\.html"[^\n]*', "", js)
    assert "index.html" not in js and "itp.html" not in js and "students.html" not in js, "page link left in site.js"
    return js


# Full-page mode: hide the CMS template around the page but keep the Django CMS toolbar.
TAKEOVER = r"""// Full-page mode: show only this page. Everything the site template draws around it
// (header, menus, sidebar, footer) is hidden; the Django CMS toolbar stays.
(function () {
  const root = document.querySelector(".msis-page.msis-full");
  if (!root) return;
  const cms = el => /^cms/i.test(el.id) || /(^| )cms-(toolbar|structure|modal|sideframe|messages|tooltip)/.test(el.className);
  const skip = /^(SCRIPT|STYLE|LINK|TEMPLATE|NOSCRIPT)$/;
  const reset = "display:block!important;width:auto!important;max-width:none!important;min-width:0!important;" +
    "height:auto!important;margin:0!important;padding:0!important;border:0!important;float:none!important;" +
    "position:static!important;transform:none!important;overflow:visible!important;box-shadow:none!important;background:none!important";
  /** Hide every sibling of the page and of each wrapper above it; make the wrappers full width. */
  const hide = () => {
    for (let el = root; el !== document.body && el.parentElement; el = el.parentElement) {
      const up = el.parentElement;
      for (const sib of up.children)
        if (sib !== el && !cms(sib) && !skip.test(sib.tagName)) sib.style.setProperty("display", "none", "important");
      if (up !== document.body) up.style.cssText += ";" + reset;
    }
    document.body.style.background = "#fff";
    // Keep the sticky side menu below the CMS toolbar (shown only to editors).
    const bar = document.querySelector(".cms-toolbar") || document.getElementById("cms-top");
    root.style.setProperty("--cms-top", (bar && bar.offsetHeight ? bar.getBoundingClientRect().bottom : 0) + "px");
  };
  hide();                                               // now, for what is already on the page
  document.addEventListener("DOMContentLoaded", hide);  // again, for what the template adds below it
  addEventListener("resize", hide);
})();
"""


JS_SETTINGS = (
    "// Settings come from the snippet's wrapper: <div class=\"msis-page\" data-asset-base=... data-itp-url=...>\n"
    "var MSIS_ROOT=document.querySelector('.msis-page')||document.body;\n"
    "var MSIS_ASSET_BASE=(MSIS_ROOT.getAttribute('data-asset-base')||'assets').replace(/\\/$/,'');\n"
    "var MSIS_ITP_URL=MSIS_ROOT.getAttribute('data-itp-url')||'../itp/';\n"
)


def tokenize_js(js):
    js = js.replace('"assets/images/', 'MSIS_ASSET_BASE+"/images/')
    js = js.replace('var ITP_URL = "itp.html";', 'var ITP_URL = MSIS_ITP_URL;')
    return js


PASTE = "PASTE-IMAGE-URL-HERE"
PHOTO_NOTE = "PHOTO: upload the image in the CMS, then paste its URL"


def initials(name):
    """'Professor Jean-Claude Franchitti' -> 'JF' (title words skipped)."""
    words = [w for w in name.split() if w.rstrip(".") not in ("Prof", "Professor", "Dr")]
    return (words[0][0] + words[-1][0]).upper() if words else "?"


def no_photos(text):
    """Swap every photo for initials, with a comment above saying where its URL goes."""
    # HTML cards: <img class="contact-photo" ...> becomes an initials box.
    note = ('%s<!-- ' + PHOTO_NOTE + ' into src, and use this line instead of the initials box below it:\n'
            '%s     <img class="contact-photo" src="' + PASTE + '" alt="%s"> -->\n')

    def card(m):
        pad, alt = m.group(1), m.group(2)
        return (note % (pad, pad, alt) + '%s<div class="contact-photo ini" aria-hidden="true">%s</div>'
                % (pad, initials(alt.replace("Photo of ", ""))))

    def old(m):   # earlier "add assets/images/..." notes on cards without a photo
        return note % (m.group(1), m.group(1), m.group(2))
    text = re.sub(r'( *)<!-- Photo: add assets/images/.*? alt="([^"]+)"> -->\n', old, text)
    text = re.sub(r'( *)<img class="contact-photo" src="[^"]*images/[^"]+" alt="([^"]+)">', card, text)
    # JS lists: photo:MSIS_ASSET_BASE+"/images/..." becomes photo:"" (shows initials).
    out = []
    for line in text.split("\n"):
        if line.lstrip().startswith("//"):
            line = re.sub(r'MSIS_ASSET_BASE\+"/images/[\w./-]+"', '"%s"' % PASTE, line)
        elif 'MSIS_ASSET_BASE+"/images/' in line:
            pad = line[:len(line) - len(line.lstrip())]
            who = re.search(r'name:"([^"]+)"', line)
            out.append('%s// %s between the quotes of photo:"" for %s' % (pad, PHOTO_NOTE, who.group(1) if who else "this entry"))
            line = re.sub(r'MSIS_ASSET_BASE\+"/images/[\w./-]+"', '""', line)
        out.append(line)
    return "\n".join(out)


def embed_brand(html):
    """Put the two small torch logos inside the HTML as data URIs."""
    for name in ("torch-white.png", "torch-violet.png"):
        with open(os.path.join(SRC, "assets", "images", "brand", name), "rb") as f:
            uri = "data:image/png;base64," + base64.b64encode(f.read()).decode()
        html = html.replace("__ASSET_BASE__/images/brand/" + name, uri)
    assert "__ASSET_BASE__" not in html, "asset link left in full-page snippet"
    return html


def standalone(snip, css, js):
    """All-in-one snippet: styles and scripts inside the HTML; photos left as URL placeholders."""
    snip = re.sub(r'<link rel="stylesheet" href="__ASSET_BASE__/[^"]+">\n', "", snip)
    snip = re.sub(r'<script src="__ASSET_BASE__/[^"]+"></script>\n', "", snip)
    snip = snip.replace(' data-asset-base="__ASSET_BASE__"', "")
    snip = snip.replace(" Set __ASSET_BASE__ to the URL of the uploaded assets folder.", " Styles and scripts are built in.")
    snip = snip.replace('<div class="msis-page', "<style>\n" + css + "\n</style>\n<div class=\"msis-page", 1)
    out = no_photos(snip.rstrip("\n")) + "\n<script>\n" + no_photos(js) + "\n</script>\n"
    # djangocms-snippet renders the HTML as a Django template: make sure nothing looks like a tag.
    assert "{{" not in out and "{%" not in out, "template syntax found"
    return out


def main():
    if os.path.isdir(OUT_ASSETS):
        shutil.rmtree(OUT_ASSETS)
    os.makedirs(OUT_ASSETS)

    base = (
        "\n/* CMS: keep our own heading colours and fonts even if the site theme styles h1-h4 */\n"
        + SCOPE + " h1," + SCOPE + " h2," + SCOPE + " h3," + SCOPE + " h4{color:inherit;font-family:var(--display);margin:0}\n"
        "/* CMS: always fit the content column, never force it wider (grid/flex layouts) */\n"
        + SCOPE + "{container:msis/inline-size;width:100%;max-width:100%;overflow-x:clip;font-size:16px;line-height:1.55}\n"
        + SCOPE + " p," + SCOPE + " ul," + SCOPE + " ol{margin-top:0}\n"
    )
    extra = (
        "\n/* CMS: no side menu here, so keep the in-page tabs visible at every width */\n"
        + SCOPE + " .ptabs{display:block}\n"
        + SCOPE + " .ptabs{top:0}\n"
    )
    # .concept is the "design concept" bar used only in demo previews.
    site_css = re.sub(r"\n[^\n]*\.concept\b[^\n]*", "", scope_css(read("assets/site.css")))
    write("assets/msis-cms.css", "/* MSIS page styles for Django CMS: every rule is scoped to .msis-page. Generated by build.py. */\n" + fit_column(base + site_css + extra))
    full_guard = (
        "\n/* CMS full page: keep the side menu and content at their own widths if the site theme sizes .side or main */\n"
        + SCOPE + " .layout>.side," + SCOPE + " .layout>main{width:auto;max-width:none;min-width:0;float:none;flex:none;margin:0}\n"
        + SCOPE + " .layout>.side{top:var(--cms-top,0px);max-height:calc(100vh - var(--cms-top,0px))}\n"
    )
    write("assets/msis-full.css", "/* MSIS full-page styles for Django CMS. Generated by build.py. */\n" + fit_column(base + site_css + full_guard))
    write("assets/itp-cms.css", "/* ITP page styles for Django CMS (load after msis-cms.css). Generated by build.py. */\n" + fit_column(scope_css(read("assets/itp.css"))))

    site = site_js_for_cms()
    write("assets/msis-cms.js", "/* MSIS page scripts for Django CMS. Generated by build.py. */\n"
          + JS_SETTINGS + tokenize_js(read("assets/msis-data.js")) + "\n" + site + "\n" + read("assets/msis.js"))
    write("assets/itp-cms.js", "/* ITP page scripts for Django CMS. Generated by build.py. */\n" + site + "\n" + read("assets/itp.js"))

    shutil.copytree(os.path.join(SRC, "assets", "images"), os.path.join(OUT_ASSETS, "images"),
                    ignore=shutil.ignore_patterns(".gitkeep", "README.md"))

    write("assets/msis-full.js", "/* MSIS full-page scripts for Django CMS. Generated by build.py. */\n" + TAKEOVER
          + JS_SETTINGS + tokenize_js(read("assets/msis-data.js")) + "\n" + site_js_full("msis") + "\n" + read("assets/msis.js"))
    write("assets/itp-full.js", "/* ITP full-page scripts for Django CMS. Generated by build.py. */\n" + TAKEOVER
          + JS_SETTINGS + site_js_full("itp") + "\n" + read("assets/itp.js"))

    msis = snippet(read("index.html"), ["msis-cms.css"], ["msis-cms.js"], "MSIS landing page", "msis")
    itp = snippet(read("itp.html"), ["msis-cms.css", "itp-cms.css"], ["itp-cms.js"], "ITP course page", "itp")
    write("msis-snippet.html", msis)
    write("itp-snippet.html", itp)

    # Self-contained versions for sites without a media library: paste and go.
    msis_css = read_out("assets/msis-cms.css")
    write("standalone/msis-snippet.html", standalone(msis, msis_css, read_out("assets/msis-cms.js")))
    write("standalone/itp-snippet.html", standalone(itp, msis_css + "\n" + read_out("assets/itp-cms.css"), read_out("assets/itp-cms.js")))

    # Full-page versions: the whole redesign (header, side menu, footer), template hidden.
    full_css = read_out("assets/msis-full.css")
    write("standalone/msis-fullpage-snippet.html", embed_brand(standalone(
        snippet(read("index.html"), [], [], "MSIS landing page, full page,", "msis", True), full_css, read_out("assets/msis-full.js"))))
    write("standalone/itp-fullpage-snippet.html", embed_brand(standalone(
        snippet(read("itp.html"), [], [], "ITP course page, full page,", "itp", True), full_css + "\n" + read_out("assets/itp-cms.css"), read_out("assets/itp-full.js"))))

    # Local previews: the snippet inside a deliberately conflicting fake CMS page
    shell = read_preview_shell()
    for name, snip in (("msis", msis), ("itp", itp)):
        filled = (snip.replace("__ASSET_BASE__", "../assets")
                      .replace("__MSIS_URL__", "msis.html")
                      .replace("__ITP_URL__", "itp.html")
                      .replace("__STUDENTS_URL__", "#"))
        write("preview/%s.html" % name, shell.replace("<!--SNIPPET-->", filled))
    print("Built CMS-ready files in", HERE)


def read_preview_shell():
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Preview inside a CMS-style page</title>
<style>
/* Stand-in for a Django CMS theme, with deliberately conflicting global styles */
body{margin:0;font:16px/1.5 Georgia,serif;color:#222;background:#fff}
a{color:#0a7d3e}
h1,h2,h3{font-family:Georgia,serif;color:#1a3d8f}
header.cms{background:#57068c;color:#fff;padding:18px 24px;font:700 20px Arial,sans-serif}
nav.cms{background:#f0f0f0;padding:10px 24px;font:14px Arial,sans-serif}
nav.cms a{margin-right:18px}
.cms-body{display:grid;grid-template-columns:220px minmax(0,1fr)}
.cms-side{padding:24px;border-right:1px solid #ddd;font:14px Arial,sans-serif}
.cms-side li{margin:8px 0}
footer.cms{background:#333;color:#ccc;padding:24px;font:14px Arial,sans-serif}
@media (max-width:800px){.cms-body{grid-template-columns:1fr}.cms-side{display:none}}
</style>
</head>
<body>
<header class="cms">CMS site header (stand-in)</header>
<nav class="cms"><a href="#">About</a><a href="#">Research</a><a href="#">Masters</a></nav>
<div class="cms-body">
<aside class="cms-side"><strong>MSIS (soft root menu)</strong><ul><li><a href="msis.html">MSIS</a></li><li><a href="itp.html">ITP Capstone</a></li></ul></aside>
<div>
<!--SNIPPET-->
</div>
</div>
<footer class="cms">CMS site footer (stand-in)</footer>
</body>
</html>
"""


if __name__ == "__main__":
    main()
