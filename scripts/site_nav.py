"""Site header (spec 15 option A): phone Menu and desktop Signals / Directory dropdowns, both native <details>,
plus a find-an-institution search whose index (fi/search.json) loads only when the field is focused (js/site-nav.js).

One header for every page that uses it: scripts/build_directory.py writes it into the generated /fi/ pages and into
index.html and about.html; scripts/build_vendor_changes.py writes it into /vendor-changes/. Unlisted pages keep their own
header and are never linked from here (scripts/unlisted.py)."""
import hashlib, html, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILES_JSON = "fi/full-profiles.json"  # written by build_directory.py: [[name, path, place], ...]
e = lambda s: html.escape(str(s), quote=True)

CHEV = ('<svg class="chev" width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M6 9l6 6 6-6" '
        'fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>')
BURG = ('<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M4 7h16M4 12h16M4 17h16" '
        'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>')
SRCH = ('<svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" stroke-width="2"/>'
        '<path d="M20 20l-4-4" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>')
XSVG = ('<svg class="x-icon" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false"><path fill="currentColor" '
        'd="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/></svg>')


def version(root=ROOT):
    h = hashlib.sha1()
    for p in ("css/site-nav.css", "js/site-nav.js"):
        with open(os.path.join(root, p), "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:10]


def read_profiles(root=ROOT):
    p = os.path.join(root, PROFILES_JSON)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []


def _search(idp, total):
    return (f'<form class="m-search" role="search" action="/fi/" method="get" data-fi-search>'
            f'<label for="{idp}">Find a bank or credit union</label>'
            f'<div class="row"><input id="{idp}" type="search" name="q" autocomplete="off" enterkeyhint="search" '
            f'placeholder="Name, city or state" aria-describedby="{idp}-st"><button type="submit">Search</button></div>'
            f'<p class="ta-st" id="{idp}-st" aria-live="polite"></p><ul class="fi-list ta" hidden></ul></form>')


def _groups(total, profiles):
    sig = ('<li><a href="/#latest">Latest added<span class="sub">last 7 days</span></a></li>'
           '<li><a href="/#board">Board</a></li>'
           '<li><a href="/vendor-changes/">Vendor platform changes</a></li>')
    dr = (f'<li><a href="/fi/">All banks &amp; credit unions<span class="sub">{total:,}</span></a></li>'
          '<li><a href="/fi/#by-state">By state</a></li>'
          '<li><a href="/fi/#by-assets">By asset size</a></li>')
    fp = ""
    if profiles:
        fp = ('<li class="m-sub"><span class="m-sub-h">Full profiles</span><ul>' +
              "".join(f'<li><a href="{e(p)}">{e(n)}<span class="sub">{e(pl)}</span></a></li>' for n, p, pl in profiles) +
              "</ul></li>")
    ab = ('<li><a href="/about.html">About</a></li><li><a href="/#subscribe">Friday digest</a></li><li><a href="/#sponsor">Sponsor</a></li>'
          f'<li><a class="follow-x" href="https://x.com/FISignalWeekly" target="_blank" rel="noopener">{XSVG}Follow @FISignalWeekly</a></li>')
    return sig, dr + fp, ab


def header(total, profiles):
    sig, dr, ab = _groups(total, profiles)
    menu = (f'<details class="sitemenu"><summary aria-label="Menu">{BURG}<span class="l-open" aria-hidden="true">Menu</span>'
            f'<span class="l-close" aria-hidden="true">Close</span></summary>'
            f'<div class="menu-panel" role="region" aria-label="Site menu">{_search("mq", total)}'
            f'<div class="m-grp"><h2>Signals</h2><ul class="m-list">{sig}</ul></div>'
            f'<div class="m-grp"><h2>Directory</h2><ul class="m-list">{dr}</ul></div>'
            f'<div class="m-grp"><h2>About</h2><ul class="m-list">{ab}</ul></div></div></details>')
    nav = (f'<nav class="mnav" aria-label="Main">'
           f'<details class="dd"><summary>Signals {CHEV}</summary><div class="dd-panel"><ul class="m-list">{sig}</ul></div></details>'
           f'<details class="dd"><summary>Directory {CHEV}</summary><div class="dd-panel wide">{_search("dq", total)}'
           f'<p class="dd-h">Browse</p><ul class="m-list">{dr}</ul></div></details>'
           f'<a href="/about.html">About</a><a class="follow-x" href="https://x.com/FISignalWeekly" target="_blank" rel="noopener" '
           f'aria-label="Follow @FISignalWeekly on X">{XSVG}<span class="fx-text">Follow @FISignalWeekly</span></a></nav>')
    return (f'<header class="site sn"><div class="wrap">\n  <a class="logo" href="/"><img class="mark" src="/img/mark-64.png" width="32" height="32" '
            f'alt="">FI Signal <span>Weekly</span></a>\n  <div class="hdr-r">{nav}<a class="icon-btn srch" href="/fi/#fs-q" aria-label="Search banks and credit unions">{SRCH}</a>{menu}</div>\n</div></header>')


def head_tag(v):
    return f'<link rel="stylesheet" href="/css/site-nav.css?v={v}">'


def script_tag(v):
    return f'<script src="/js/site-nav.js?v={v}" defer></script>'


def apply(page, total, profiles, root=ROOT):
    """Put the shared header, stylesheet and script into a hand-built page. Idempotent."""
    v = version(root)
    page, n = re.subn(r'<header class="site[^"]*"><div class="wrap">.*?</div></header>', lambda m: header(total, profiles), page, count=1, flags=re.S)
    if n != 1:
        raise ValueError("site header not found")
    page = re.sub(r'\n?<link rel="stylesheet" href="/css/site-nav\.css\?v=[^"]*">', "", page)
    page = page.replace("</head>", head_tag(v) + "\n</head>", 1)
    page = re.sub(r'<script src="/?js/(?:nav|site-nav)\.js\?v=[^"]*" defer></script>', lambda m: script_tag(v), page, count=1)
    if script_tag(v) not in page:
        raise ValueError("nav script tag not found")
    return page
