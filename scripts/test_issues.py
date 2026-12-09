#!/usr/bin/env python3
"""Issues pages: link counts and rules, stripped items, hygiene, states. Run: python3 scripts/test_issues.py"""
import json, os, re, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import build_issues as B
from unlisted import UNLISTED_PAGES

files, report = B.build()

# committed output matches the generator
for rel, content in files.items():
    assert open(os.path.join(ROOT, rel), encoding="utf-8").read() == content, f"{rel} is stale: run scripts/build_issues.py"
assert sorted(files) == ["issues/2026-11-13/index.html", "issues/2026-11-20/index.html", "issues/index.html"], sorted(files)

n13, n20, idx_page = (files[f"issues/{d}index.html"] for d in ("2026-11-13/", "2026-11-20/", ""))
links = lambda s: re.findall(r'<a class="fi-link" href="([^"]+)">([^<]+)</a>', s)

# link counts (spec 13 section 6)
EXPECT_13 = ["Colony Bank", "GECU", "Bank of the Southwest", "Ion Bank", "The Cooperative Bank", "Equity Bank",
             "Lincoln Savings Bank", "Mechanics &amp; Farmers Bank", "Optus Bank", "Isabella Bank", "Relyance Bank",
             "Superior National Bank", "Range Bank", "Rhinebeck Bank", "Bank of Hazlehurst", "BNC National Bank",
             "First New Mexico Bank of Silver City", "Third Coast Bank", "VyStar Credit Union", "Bank of Utah",
             "First Harrison Bank", "CCB Community Bank", "First American State Bank"]
assert [t for _, t in links(n13)] == EXPECT_13, links(n13)
assert len(links(n13)) == 23 and len(links(n20)) == 0
assert len({h for h, _ in links(n13)}) == 23, "an institution was linked twice"
for h, _ in links(n13):
    assert os.path.exists(os.path.join(ROOT, h.lstrip("/"), "index.html")), f"no /fi/ page at {h}"
# Nov 20 board links unchanged
src20 = open(os.path.join(ROOT, "issues-src/2026-11-20.html"), encoding="utf-8").read()
board = lambda s: re.findall(r'<a href="(https://fisignalweekly\.com/#t\d+)">', s)
assert board(n20) == board(src20) and len(board(n20)) == 12, (len(board(n20)), len(board(src20)))
for page in (n13, n20, idx_page):
    assert not re.search(r"<a\b[^>]*>(?:(?!</a>).)*<a\b", page, re.S), "nested link"
    for h in ("h1", "h2", "h3"):
        assert not re.search(rf"<{h}\b[^>]*>(?:(?!</{h}>).)*<a\b", page, re.S), f"link inside {h}"

# rules on synthetic input: first mention, ambiguity, existing links, date labels, headings, no match
idx = {"alpha bank": {"/fi/aa/alpha-bank/"}, "beta bank": {"/fi/bb/beta-bank/"},
       "first state bank": {"/fi/il/first-state-bank/", "/fi/tx/first-state-bank/"}}
html_in = ("<ol><li><p><strong>Alpha Bank / Beta Bank (Omaha, NE)</strong> text Alpha Bank</p></li>"
           "<li><p><strong>Alpha Bank</strong> again</p></li>"
           "<li><p><strong>First State Bank</strong> two matches</p></li>"
           "<li><p><strong><a href=\"https://fisignalweekly.com/#t1\">Beta Bank</a></strong></p></li>"
           "<li><p><strong>Dec 3:</strong> Alpha Bank vote</p></li>"
           "<li><p><strong>Gamma Holdings (merging into Beta Bank)</strong></p></li></ol>"
           "<h2><strong>Beta Bank</strong></h2><p><strong>Beta Bank</strong> prose</p>")
out, st = B.render_body(html_in, idx)
assert links(out) == [("/fi/aa/alpha-bank/", "Alpha Bank"), ("/fi/bb/beta-bank/", "Beta Bank")], links(out)
assert "<strong>Alpha Bank</strong> again" in out, "second mention must stay plain"
assert "<strong>First State Bank</strong>" in out and st["ambiguous"] == 1
assert '<strong><a href="https://fisignalweekly.com/#t1">Beta Bank</a></strong>' in out
assert "<strong>Gamma Holdings (merging into Beta Bank)</strong>" in out
assert "(Omaha, NE)" in out

# stripped items (spec 13 section 7) never reach the output
dirty = ("<!DOCTYPE html><html><head><title>x</title><style>p{color:red}</style></head><body>"
         "<!-- Subject: internal --><p>Status: DRAFT do not send</p><p>FROZEN for review</p>"
         "<p>Kept sentence. Supersedes held sc-261102-29 (no dated close then). <a href=\"https://example.org/\" style=\"x\">Source</a></p>"
         "<table border=\"1\" width=\"100%\"><thead><tr><th>Institution</th><th>Source</th></tr></thead>"
         "<tbody><tr><td>X</td><td><a href=\"javascript:alert(1)\">bad</a></td></tr></tbody></table></body></html>")
out, _ = B.render_body(dirty, {})
for bad in ("<!--", "Subject: internal", "Status:", "FROZEN", "<style", "color:red", "<title", "<html", "<body",
            "doctype", "Supersedes", "sc-26110", "style=", "border=", "width=", "javascript:"):
    assert bad.lower() not in out.lower(), f"{bad!r} reached the output"
assert "<p>Kept sentence. <a href=\"https://example.org/\">Source</a></p>" in out, out
assert '<div class="issue-table"><table>' in out and '<td data-label="Institution">X</td>' in out
for page in (n13, n20):
    for s in B.STRIP_SENTENCES:
        assert s not in page
    assert "<!--" not in page and "sc-2611" not in page
assert "Distinct from Pinnacle Financial Partners / SouthStar (t096)." in n13
assert "— FI Signal Weekly" in n20 and "Know a rep who" in n20

# tables: Nov 20 has 10 + 9 body rows, every body cell labelled
assert n20.count('<div class="issue-table">') == 2
tb = re.findall(r"<tbody>(.*?)</tbody>", n20, re.S)
assert [t.count("<tr>") for t in tb] == [10, 9], [t.count("<tr>") for t in tb]
assert n20.count("<td>") == 0 and n20.count("<td data-label=") == sum(t.count("<td") for t in tb)

# page shell: subscribe block, prev/next, labels, canonical, nav and footer
for d, page in (("2026-11-13", n13), ("2026-11-20", n20)):
    assert page.count('id="subscribe"') == 1 and 'class="subscribe fi-sub"' in page
    assert f'<link rel="canonical" href="https://fisignalweekly.com/issues/{d}/">' in page
    assert '<a href="/issues/">All issues</a>' in page
assert "← Previous issue" in n20 and "Next issue →" not in n20 and "/issues/2026-11-13/" in n20
assert "Next issue →" in n13 and "← Previous issue" not in n13
assert idx_page.index("/issues/2026-11-20/") < idx_page.index("/issues/2026-11-13/")
assert "<title>Issues — FI Signal Weekly</title>" in idx_page
for page in (n13, n20, idx_page):
    assert '<a class="nav-opt" href="/issues/">Issues</a>' in page and '· <a href="/issues/">Issues</a> ·' in page

# hygiene: no internal names, no unlisted URLs
for rel, page in files.items():
    for bad in ("Kyle", "Bazzy", "Rowan", "Grok", "Autobooks", "krbazzy", "beehiiv.com/archive", "Verifier", "Publisher", "routine"):
        assert bad.lower() not in page.lower(), f"{bad!r} in {rel}"
    for u in UNLISTED_PAGES:
        assert not re.search(r'(href|src)="(https://fisignalweekly\.com)?' + re.escape(u), page), f"{u} linked from {rel}"

# jump list (spec 13 3a, check 17)
import html as H
toc = lambda page: re.search(r'<nav class="issue-toc" aria-label="In this issue">(.*?)</nav>', page, re.S)
for page, n in ((n13, 5), (n20, 3)):
    m = toc(page)
    assert m, "jump list missing"
    rows = re.findall(r'<li><a href="#([^"]+)"><span class="nm">(.*?)</span></a></li>', m.group(1))
    assert len(rows) == n, len(rows)
    assert page.index('<h1>') < page.index('class="issue-toc"') < page.index('<div class="issue-body">')
    body = page.split('<div class="issue-body">', 1)[1]
    body = body[:body.index('\n</div>\n')]
    h2s = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body, re.S)
    assert [i for i, _ in rows] == [i for i, _ in h2s], (rows, h2s)
    assert [t for _, t in rows] == [re.sub(r"<[^>]+>", "", t) for _, t in h2s], "heading text must be verbatim"
    ids = re.findall(r'\sid="([^"]+)"', page)
    assert len(ids) == len(set(ids)), "duplicate ids"
    for i in ids:
        assert re.fullmatch(r"[a-z0-9-]+", i), i

# ids: stable across rebuilds, -2 on collision, nav omitted under 3 h2s
r1 = B.render_body("<h2>What to watch</h2><h2>What to watch!</h2><h2>Café &amp; Co.</h2>", {})[0]
r2 = B.render_body("<h2>What to watch</h2><h2>What to watch!</h2><h2>Café &amp; Co.</h2>", {})[0]
assert r1 == r2
assert re.findall(r'<h2 id="([^"]+)"', r1) == ["s-what-to-watch", "s-what-to-watch-2", "s-cafe-co"], r1
assert B.toc_html([("a", "A"), ("b", "B")]) == ""
assert B.toc_html([("a", "A"), ("b", "B"), ("c", "C")]).count("<li>") == 3

# states: empty manifest, missing source file
tmp = tempfile.mkdtemp()
try:
    for p in ("data/institutions.json",) + B.ASSETS:
        os.makedirs(os.path.dirname(os.path.join(tmp, p)), exist_ok=True)
        shutil.copy(os.path.join(ROOT, p), os.path.join(tmp, p))
    json.dump([{"date": "2026-12-04", "subject": "s", "preview": "p", "file": "issues-src/2026-12-04.html", "status": "draft"}],
              open(os.path.join(tmp, B.MANIFEST), "w"))
    f, _ = B.build(tmp)
    assert list(f) == ["issues/index.html"] and "No issues yet." in f["issues/index.html"]
    assert B.published_paths(tmp) == ["/issues/"]
    json.dump([{"date": "2026-12-04", "subject": "s", "preview": "p", "file": "issues-src/2026-12-04.html", "status": "published"}],
              open(os.path.join(tmp, B.MANIFEST), "w"))
    try:
        B.build(tmp)
        raise AssertionError("missing source file must fail the build")
    except B.BuildError as ex:
        assert "2026-12-04" in str(ex) and "missing" in str(ex)
finally:
    shutil.rmtree(tmp)

# sitemap: exactly the 3 issue URLs
sm = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
assert re.findall(r"<loc>https://fisignalweekly\.com(/issues/[^<]*)</loc>", sm) == ["/issues/", "/issues/2026-11-20/", "/issues/2026-11-13/"]
print(f"ok: issues {sorted(report)}; Nov 13 links {len(links(n13))}, Nov 20 links {len(links(n20))}")
