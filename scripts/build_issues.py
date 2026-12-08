#!/usr/bin/env python3
"""Build /issues/ and /issues/YYYY-MM-DD/ from data/issues.json and issues-src/*.html.

    python3 scripts/build_issues.py           # write issues/ (re-runnable, deterministic)
    python3 scripts/build_issues.py --check   # exit 3 if issues/ is out of date

Only manifest entries with status "published" get pages. A published entry whose source file
is missing or empty fails the build and nothing is written. Pages for entries that are no
longer published are removed. Run scripts/build_directory.py afterwards (sitemap.xml).

Source HTML is sanitized (tag and attribute allowlist, no comments, no document wrapper,
internal note sentences removed). Bank and credit union names are linked to their /fi/ page
only in name positions (the leading <strong> of a list item), only on the first mention, and
only when the name matches exactly one institution in data/institutions.json.
"""
from __future__ import annotations

import argparse
import unicodedata
import unicodedata
import hashlib
import html
import json
import os
import re
import sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from build_directory import CF_BEACON, FI_SUBSCRIBE as SUBSCRIBE_BLOCK, assign_paths  # noqa: E402

SITE = "https://fisignalweekly.com"
OUT = "issues"
MANIFEST = os.path.join("data", "issues.json")
ASSETS = ("css/style.css", "css/fi-v2.css", "css/issues.css", "js/nav.js", "js/fi-sub.js")
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# Internal note sentences and status headers that never reach readers.
STRIP_SENTENCES = (
    "Supersedes rejected-duplicate sc-261102-27 (prospective only).",
    "Supersedes held sc-261102-29 (no dated close then).",
)
STATUS_RE = re.compile(r"^\s*(status\s*:|draft\b|frozen\b)", re.I)

ALLOWED = {"h2", "h3", "p", "ul", "ol", "li", "strong", "em", "br", "table", "thead", "tbody", "tr", "th", "td", "a"}
DROP_WITH_CONTENT = {"head", "style", "script", "title", "noscript", "template"}
VOID = {"br"}
NO_LINK_ANCESTORS = {"a", "h1", "h2", "h3"}

e = lambda s: html.escape(str(s), quote=True)
et = lambda s: html.escape(str(s), quote=False)


class BuildError(ValueError):
    pass


# ---------------------------------------------------------------- tiny DOM
class Node:
    __slots__ = ("tag", "attrs", "children")

    def __init__(self, tag, attrs=None):
        self.tag, self.attrs, self.children = tag, list(attrs or []), []


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root")
        self.stack = [self.root]
        self.drop = 0

    def handle_starttag(self, tag, attrs):
        if self.drop or tag in DROP_WITH_CONTENT:
            if tag in DROP_WITH_CONTENT:
                self.drop += 1
            return
        n = Node(tag, attrs)
        self.stack[-1].children.append(n)
        if tag not in VOID:
            self.stack.append(n)

    def handle_startendtag(self, tag, attrs):
        if not self.drop and tag not in DROP_WITH_CONTENT:
            self.stack[-1].children.append(Node(tag, attrs))

    def handle_endtag(self, tag):
        if tag in DROP_WITH_CONTENT:
            self.drop = max(0, self.drop - 1)
            return
        if self.drop or tag in VOID:
            return
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        if not self.drop:
            self.stack[-1].children.append(data)

    # comments, doctype, processing instructions: dropped (S1, S2)
    def handle_comment(self, data):
        pass

    def handle_decl(self, decl):
        pass


def parse(src):
    p = _Parser()
    p.feed(src)
    p.close()
    return p.root


def text_of(n):
    return n if isinstance(n, str) else "".join(text_of(c) for c in n.children)


def clean_attrs(tag, attrs):
    if tag != "a":
        return []
    out = []
    for k, v in attrs:
        if k == "href" and v and (v.startswith("https://") or v.startswith("http://") or v.startswith("/")):
            out.append((k, v))
        elif k in ("target", "rel") and v:
            out.append((k, v))
    return out


def sanitize(n):
    """Return a list of allowed nodes: unknown tags unwrap, internal notes and status lines drop."""
    if isinstance(n, str):
        for s in STRIP_SENTENCES:
            n = n.replace(" " + s, "").replace(s, "")
        return [n] if n else []
    kids = []
    for c in n.children:
        kids.extend(sanitize(c))
    if n.tag not in ALLOWED:
        return kids
    if n.tag in ("p", "h2", "h3", "li") and STATUS_RE.match("".join(text_of(k) for k in kids)):
        return []
    m = Node(n.tag, clean_attrs(n.tag, n.attrs))
    m.children = kids
    return [m]


# ---------------------------------------------------------------- FI names
def norm(s):
    s = html.unescape(s).replace("\u2019", "'").replace("\u2018", "'")
    return re.sub(r"\s+", " ", s).strip().lower()


def load_index(root=ROOT):
    db = json.load(open(os.path.join(root, "data", "institutions.json"), encoding="utf-8"))
    cols = db["columns"]
    inst = sorted((dict(zip(cols, r)) for r in db["rows"]),
                  key=lambda x: (x["charter_type"], int(x["id"].split("-")[1])))
    assign_paths(inst)
    idx = {}
    for x in inst:
        names = {x["name"]} | {a for a in (x.get("also_known_as") or "").split("|") if a.strip()}
        for nm in names:
            idx.setdefault(norm(nm), set()).add(x["_path"])
    return idx


DATE_LABEL_RE = re.compile(r"^(early |mid-|mid |late )?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|q[1-4]|\d)[^:]*:\s*$", re.I)
STATE_SEG_RE = re.compile(r"^([A-Z]{2}|[^,]+, [A-Z]{2})$")
DROP_PREFIX = ("acquired by", "merging into", "to be acquired by", "merged into")


def split_label(text):
    """Split on top-level ' / ' and top-level parentheses. Returns [(kind, str)], kind 'seg' or 'sep'."""
    parts, buf, depth = [], "", 0
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "(" and depth == 0:
            if buf:
                parts.append(("seg", buf))
            parts.append(("sep", ch))
            buf, depth = "", 1
        elif ch == "(":
            depth += 1
            buf += ch
        elif ch == ")" and depth == 1:
            if buf:
                parts.append(("seg", buf))
            parts.append(("sep", ch))
            buf, depth = "", 0
        elif ch == ")" and depth > 1:
            depth -= 1
            buf += ch
        elif depth == 0 and text.startswith(" / ", i):
            if buf:
                parts.append(("seg", buf))
            parts.append(("sep", " / "))
            buf = ""
            i += 3
            continue
        else:
            buf += ch
        i += 1
    if buf:
        parts.append(("seg", buf))
    # move leading/trailing spaces of a segment into separators so link text is the bare name
    out = []
    for kind, s in parts:
        if kind == "seg":
            lead = s[: len(s) - len(s.lstrip())]
            trail = s[len(s.rstrip()):]
            core = s.strip()
            if lead:
                out.append(("sep", lead))
            if core:
                out.append(("seg", core))
            if trail:
                out.append(("sep", trail))
        else:
            out.append((kind, s))
    return out


def link_strong(strong, idx, linked, stats):
    if any(not isinstance(c, str) for c in strong.children):
        return
    label = "".join(strong.children)
    if not label.strip() or DATE_LABEL_RE.match(label.strip()):
        return
    stats["labels"] += 1
    new = []
    for kind, s in split_label(label):
        if kind == "sep":
            new.append(s)
            continue
        low = s.lower()
        if STATE_SEG_RE.match(s) or any(low.startswith(p) for p in DROP_PREFIX):
            new.append(s)
            continue
        hits = idx.get(norm(s), set())
        if len(hits) == 1:
            path = next(iter(hits))
            if path in linked:
                stats["repeat"] += 1
                new.append(s)
            else:
                linked.add(path)
                a = Node("a", [("class", "fi-link"), ("href", path)])
                a.children = [s]
                new.append(a)
                stats["links"].append((s, path))
        elif len(hits) > 1:
            stats["ambiguous"] += 1
            new.append(s)
        else:
            stats["nomatch"] += 1
            new.append(s)
    strong.children = new


def leading_strong(li):
    """The <strong> that opens a list item (directly or inside its first <p>), else None."""
    node = li
    for _ in range(2):
        first = next((c for c in node.children if not (isinstance(c, str) and not c.strip())), None)
        if isinstance(first, Node) and first.tag == "strong":
            return first
        if isinstance(first, Node) and first.tag == "p":
            node = first
            continue
        return None
    return None


def walk_link(n, idx, linked, stats, blocked=False):
    if isinstance(n, str):
        return
    blocked = blocked or n.tag in NO_LINK_ANCESTORS
    if n.tag == "li" and not blocked:
        st = leading_strong(n)
        if st is not None:
            link_strong(st, idx, linked, stats)
    for c in n.children:
        walk_link(c, idx, linked, stats, blocked)


def label_tables(n):
    """Add data-label to body cells from the header row, wrap each table in div.issue-table."""
    if isinstance(n, str):
        return n
    kids = []
    for c in n.children:
        c = label_tables(c)
        if isinstance(c, Node) and c.tag == "table":
            heads = []
            for t in c.children:
                if isinstance(t, Node) and t.tag == "thead":
                    for tr in t.children:
                        if isinstance(tr, Node) and tr.tag == "tr":
                            heads = [re.sub(r"\s+", " ", text_of(th)).strip() for th in tr.children if isinstance(th, Node) and th.tag == "th"]
                            break
            for t in c.children:
                if isinstance(t, Node) and t.tag == "tbody":
                    for tr in t.children:
                        if isinstance(tr, Node) and tr.tag == "tr":
                            tds = [td for td in tr.children if isinstance(td, Node) and td.tag == "td"]
                            for i, td in enumerate(tds):
                                if i < len(heads) and heads[i]:
                                    td.attrs = [("data-label", heads[i])]
            w = Node("div", [("class", "issue-table")])
            w.children = [c]
            c = w
        kids.append(c)
    n.children = kids
    return n


def serialize(n):
    if isinstance(n, str):
        return et(n)
    if n.tag == "#root":
        return "".join(serialize(c) for c in n.children)
    attrs = "".join(f' {k}="{e(v)}"' for k, v in n.attrs)
    if n.tag in VOID:
        return f"<{n.tag}{attrs}>"
    return f"<{n.tag}{attrs}>" + "".join(serialize(c) for c in n.children) + f"</{n.tag}>"


def render_body(src, idx):
    root = Node("#root")
    root.children = sanitize(parse(src))  # #root is not allowlisted, so this returns its cleaned children
    stats = {"labels": 0, "links": [], "ambiguous": 0, "nomatch": 0, "repeat": 0}
    walk_link(root, idx, set(), stats)
    label_tables(root)
    headings = add_heading_ids(root)
    stats["headings"] = [(hid, re.sub(r"\s+", " ", text_of(h)).strip()) for hid, h in headings]
    out = serialize(root)
    out = re.sub(r"\n{3,}", "\n\n", out).strip() + "\n"
    return out, stats



# ---------------------------------------------------------------- in-issue jump list
def heading_slug(text):
    t = unicodedata.normalize("NFKD", html.unescape(text)).encode("ascii", "ignore").decode("ascii")
    return "s-" + (re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-") or "section")


def add_heading_ids(root):
    """Give each body h2 a stable id, 's-' + slug of its text ('-2' on collision). Returns [(id, text)]."""
    out, used = [], {}

    def walk(n):
        if isinstance(n, str):
            return
        if n.tag == "h2":
            text = re.sub(r"\s+", " ", text_of(n)).strip()
            base = heading_slug(text)
            used[base] = used.get(base, 0) + 1
            hid = base if used[base] == 1 else f"{base}-{used[base]}"
            n.attrs = [(k, v) for k, v in n.attrs if k != "id"] + [("id", hid)]
            out.append((hid, n))
        for c in n.children:
            walk(c)
    walk(root)
    return out


def toc_html(headings):
    if len(headings) < 3:
        return ""
    rows = "".join(f'<li><a href="#{hid}"><span class="nm">{e(t)}</span></a></li>\n' for hid, t in headings)
    return ('<nav class="issue-toc" aria-label="In this issue">\n<p class="issue-toc-label">In this issue</p>\n'
            f'<ul class="fi-list">\n{rows}</ul>\n</nav>\n')

# ---------------------------------------------------------------- page shell
def fmt_date(d):
    y, m, dd = d.split("-")
    return f"{MONTHS[int(m) - 1]} {int(dd)}, {y}"


def asset_hash(root=ROOT):
    h = hashlib.sha1()
    for p in ASSETS:
        with open(os.path.join(root, p), "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:10]


X_SVG = ('<svg class="x-icon" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false"><path fill="currentColor" '
         'd="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/></svg>')
MENU_BTN = ('<button class="nav-toggle" id="nav-toggle" type="button" aria-expanded="false" aria-controls="site-menu" aria-label="Menu" hidden>'
            '<svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M4 7h16M4 12h16M4 17h16" fill="none" '
            'stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></button>')


def shell(title, desc, path, body, v, og_type="website"):
    url = SITE + path
    d = f'<meta name="description" content="{e(desc)}">\n' if desc else ""
    od = f'<meta property="og:description" content="{e(desc)}">\n' if desc else ""
    td = f'<meta name="twitter:description" content="{e(desc)}">\n' if desc else ""
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{e(title)}</title>
{d}<link rel="canonical" href="{e(url)}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="FI Signal Weekly">
<meta property="og:title" content="{e(title)}">
{od}<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{SITE}/img/og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="FI Signal Weekly: buying-window signals at US banks &amp; credit unions">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@FISignalWeekly">
<meta name="twitter:title" content="{e(title)}">
{td}<meta name="twitter:image" content="{SITE}/img/og-image.png">
<meta name="theme-color" content="#000F26">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="/img/favicon-32.png">
<link rel="apple-touch-icon" sizes="180x180" href="/img/apple-touch-icon.png">
<link rel="preconnect" href="https://subscribe-forms.beehiiv.com">
<link rel="stylesheet" href="/css/style.css?v={v}">
<link rel="stylesheet" href="/css/fi-v2.css?v={v}">
<link rel="stylesheet" href="/css/issues.css?v={v}">
</head><body>
<header class="site"><div class="wrap">
  <a class="logo" href="/"><img class="mark" src="/img/mark-64.png" width="32" height="32" alt="">FI Signal <span>Weekly</span></a>
  <nav><a href="/#board">Board</a><a class="nav-opt" href="/#sponsor">Sponsor</a><a class="nav-dir" href="/fi/">Directory</a><a class="nav-opt" href="/issues/">Issues</a><a class="nav-opt" href="/about.html">About</a><a class="follow-x" href="https://x.com/FISignalWeekly" target="_blank" rel="noopener" aria-label="Follow @FISignalWeekly on X">{X_SVG}<span class="fx-text">Follow @FISignalWeekly</span></a>{MENU_BTN}</nav>
</div></header>
<main class="wrap">
{body}
</main>
<footer><div class="wrap">FI Signal Weekly · Issue text as sent; signals from public sources. Verify before acting. Not affiliated with any regulator or vendor. · <a href="/">Board</a> · <a href="/fi/">Directory</a> · <a href="/issues/">Issues</a> · <a href="/about.html">About</a> · <a href="/#subscribe">Friday digest</a> · <a class="follow-x" href="https://x.com/FISignalWeekly" target="_blank" rel="noopener">Follow @FISignalWeekly</a></div></footer>
<script src="/js/nav.js?v={v}" defer></script>
<script src="/js/fi-sub.js?v={v}" defer></script>
{CF_BEACON}</body></html>
"""


def load_manifest(root=ROOT):
    entries = json.load(open(os.path.join(root, MANIFEST), encoding="utf-8"))
    for x in entries:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", x.get("date", "")):
            raise BuildError(f"data/issues.json: bad date {x.get('date')!r}")
        if x.get("status") not in ("published", "draft", "dropped"):
            raise BuildError(f"data/issues.json: {x['date']}: status must be published, draft or dropped")
    pub = sorted((x for x in entries if x["status"] == "published"), key=lambda x: x["date"], reverse=True)
    if len({x["date"] for x in pub}) != len(pub):
        raise BuildError("data/issues.json: duplicate published date")
    return pub


def build(root=ROOT):
    """Return ({relpath: content}, {date: stats}). Raises BuildError on bad input."""
    pub = load_manifest(root)
    idx = load_index(root)
    v = asset_hash(root)
    files, report = {}, {}
    for i, x in enumerate(pub):
        sp = os.path.join(root, x["file"])
        try:
            src = open(sp, encoding="utf-8").read()
        except FileNotFoundError:
            raise BuildError(f"issue {x['date']}: source file {x['file']} is missing")
        if not src.strip():
            raise BuildError(f"issue {x['date']}: source file {x['file']} is empty")
        body, stats = render_body(src, idx)
        toc = toc_html(stats["headings"])
        report[x["date"]] = stats
        newer = pub[i - 1] if i > 0 else None
        older = pub[i + 1] if i + 1 < len(pub) else None
        nav = ""
        if newer or older:
            nav = '<nav class="issue-nav" aria-label="Other issues">'
            if older:
                nav += f'<a class="older" href="/issues/{older["date"]}/"><span class="lbl">← Previous issue</span><span>{fmt_date(older["date"])}</span></a>'
            if newer:
                nav += f'<a class="next" href="/issues/{newer["date"]}/"><span class="lbl">Next issue →</span><span>{fmt_date(newer["date"])}</span></a>'
            nav += "</nav>\n"
        art = (f'<article class="issue-page">\n<nav class="crumbs" aria-label="Breadcrumb"><a href="/issues/">All issues</a></nav>\n'
               f'<p class="issue-date"><time datetime="{x["date"]}">{fmt_date(x["date"])}</time></p>\n'
               f'<h1>{e(x["subject"])}</h1>\n{toc}<div class="issue-body">\n{body}</div>\n{nav}{SUBSCRIBE_BLOCK}\n</article>')
        path = f"/issues/{x['date']}/"
        files[f"{OUT}/{x['date']}/index.html"] = shell(f"{x['subject']} — FI Signal Weekly", x.get("preview", ""), path, art, v, "article")
    if pub:
        rows = "".join(f'<li><a href="/issues/{x["date"]}/"><span class="sub"><time datetime="{x["date"]}">{fmt_date(x["date"])}</time></span>'
                       f'<span class="nm">{e(x["subject"])}</span></a></li>\n' for x in pub)
        lst = f'<ul class="fi-list">\n{rows}</ul>'
    else:
        lst = '<p class="issues-empty">No issues yet.</p>'
    files[f"{OUT}/index.html"] = shell("Issues — FI Signal Weekly", pub[0].get("preview", "") if pub else "", "/issues/",
                                       f'<div class="issues">\n<h1>Issues</h1>\n{lst}\n</div>', v)
    return files, report


def published_paths(root=ROOT):
    """Sitemap paths: /issues/ plus each published issue (newest first). Used by build_directory.py."""
    try:
        pub = load_manifest(root)
    except FileNotFoundError:
        return []
    return ["/issues/"] + [f"/issues/{x['date']}/" for x in pub]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    try:
        files, report = build()
    except (BuildError, OSError, KeyError, ValueError) as ex:
        print("error:", ex, file=sys.stderr)
        return 1
    existing = set()
    for d, _, fs in os.walk(os.path.join(ROOT, OUT)):
        for f in fs:
            existing.add(os.path.relpath(os.path.join(d, f), ROOT))
    removed = sorted(existing - set(files))
    changed = []
    for rel, content in sorted(files.items()):
        p = os.path.join(ROOT, rel)
        try:
            if open(p, encoding="utf-8").read() == content:
                continue
        except FileNotFoundError:
            pass
        changed.append(rel)
    if a.check:
        print(f"{len(changed)} files would change, {len(removed)} would be removed")
        return 3 if changed or removed else 0
    for rel in changed:
        p = os.path.join(ROOT, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(files[rel])
    for rel in removed:
        os.remove(os.path.join(ROOT, rel))
    for d, ds, fs in sorted(os.walk(os.path.join(ROOT, OUT)), reverse=True):
        if not ds and not fs:
            os.rmdir(d)
    for date, s in sorted(report.items(), reverse=True):
        print(f"issue {date}: {s['labels']} name labels, {len(s['links'])} links, {s['ambiguous']} ambiguous, {s['nomatch']} no match")
    print(f"issues: {len(report)} published, {len(changed)} files written, {len(removed)} removed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
