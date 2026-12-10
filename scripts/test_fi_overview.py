"""Spec 15 option A on the built pages: overview + section pages, tabs only for pages that exist, indexing matches sitemap.xml."""
import glob, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://fisignalweekly.com"
rd = lambda p: open(p, encoding="utf-8").read()
sm = set(re.findall(r"<loc>https://fisignalweekly\.com([^<]+)</loc>", rd(os.path.join(ROOT, "sitemap.xml"))))
ov = sorted(glob.glob(os.path.join(ROOT, "fi", "*", "*", "index.html")))
n_ov = n_sec = n_idx = 0
for p in ov:
    h = rd(p)
    if '<article class="fi-page ov">' not in h:
        continue
    n_ov += 1
    d = os.path.dirname(p)
    path = "/" + os.path.relpath(d, ROOT) + "/"
    secs = sorted(k for k in ("signals", "people", "financials", "tech") if os.path.exists(os.path.join(d, k, "index.html")))
    tabs = re.search(r'<nav class="sec-tabs" aria-label="Sections"><ul>(.*?)</ul></nav>', h)
    tab_k = sorted(re.findall(r'href="' + re.escape(path) + r'([a-z]+)/"', tabs.group(1))) if tabs else []
    assert tab_k == sorted(k for k in secs if k != "tech"), (path, tab_k, secs)
    assert bool(tabs) == bool([k for k in secs if k != "tech"]), path
    noidx = 'name="robots" content="noindex' in h
    n_idx += not noidx
    assert (path in sm) != noidx, ("sitemap vs noindex", path)
    has_sig = '<ul class="sig-list">' in h
    assert ("signals" in secs) >= has_sig, path
    if "people" in secs:
        assert 'href="' + path + 'people/"' in h and 'class="mini-ppl"' in h, path
    for k in secs:
        sh = rd(os.path.join(d, k, "index.html"))
        n_sec += 1
        assert ('name="robots" content="noindex' in sh) == noidx and ((path + k + "/") in sm) != noidx, (path, k)
        assert f'<link rel="canonical" href="{SITE}{path}{k}/">' in sh and f'<a href="{path}">' in sh, (path, k)
        if k != "tech":
            assert f'href="{path}{k}/" aria-current="page"' in sh, (path, k)
    assert not [u for u in sm if u.startswith(path) and u != path and u[len(path):].rstrip("/") not in secs], path
assert n_ov == 8507 and n_idx == len([u for u in sm if re.fullmatch(r"/fi/[a-z]{2}/[^/]+/", u)]), (n_ov, n_idx)
# pilot profiles keep every #78 section, now on People and Financials
pea = os.path.join(ROOT, "fi", "nj", "peapack-private-bank-and-trust")
assert 'id="org-h"' in rd(os.path.join(pea, "people", "index.html")) and 'id="tre-h"' in rd(os.path.join(pea, "people", "index.html"))
assert 'id="earn-h"' in rd(os.path.join(pea, "financials", "index.html")) and "fi-chart.js" in rd(os.path.join(pea, "financials", "index.html"))
assert 'id="org-h"' not in rd(os.path.join(pea, "index.html")) and "fi-chart.js" not in rd(os.path.join(pea, "index.html"))
print(f"ok: {n_ov} overviews, {n_sec} section pages, tabs match pages, {n_idx} indexed overviews and their section pages match sitemap.xml")
