#!/usr/bin/env python3
"""Profile sections (scripts/fi_profiles.py, spec 14): only sourced + verified records render, each with a source
link; empty sections render nothing. Synthetic fixtures live only in this file. Run: python3 scripts/test_fi_profiles.py"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fi_profiles as P

U = "https://www.example.org/src"
V = {"verified": True}
per = lambda n, t, u=U, **k: dict(name=n, title=t, source_url=u, **V, **k)
raw = {"fi_id": "test-1",
       "leadership": [per("Test CFO", "Chief Financial Officer"), per("Test Chief", "President and Chief Executive Officer"),
                      per("Test CFO", "Chief Financial Officer"),  # duplicate
                      {"name": "No Source", "title": "Chief Missing Officer", "verified": True},
                      per("Unverified", "COO") | {"verified": False}, {"name": "No Flag", "title": "CIO", "source_url": U},
                      per("Bad Source", "CTO", "javascript:alert(1)"), per("No Title", "")],
       "treasury": {"head": per("Test Head", "Head of Treasury Management"),
                    "team": [per("P1", "Product Lead", function="product"), per("O1", "Ops Lead", function="ops"),
                             per("Z1", "Zeta", function="zeta"), per("N1", "", function=""), per("A1", "Alpha", function="analytics")] +
                            [per(f"S{i}", "Sales", function="Sales") for i in range(8)] + [{"name": "S9", "title": "Sales", "function": "sales"}]},
       "earnings": {"period": "Q9 2099",
                    "figures": [{"id": "m1", "label": "Test metric", "value": "1.0%", "source_url": U},
                                {"id": "m2", "label": "Own period", "value": "$1", "period": "FY 2099", "source_url": U},
                                {"id": "m3", "label": "Unsourced metric", "value": "2.0%"}],
                    "takeaways": [{"figure_id": "m1", "text": "Paired takeaway one.", "source_url": "https://ignored.example/x"},
                                  {"figure_id": "m1", "text": "Paired takeaway two."}, {"figure_id": "m3", "text": "On a dropped figure."},
                                  {"figure_id": "nope", "text": "Unmatched takeaway."}, {"text": "Unpaired takeaway."}],
                    "mgmt": [{"text": "Quote one.", "speaker": "Speaker A, CEO", "source_url": U}, {"text": "Quote two.", "source_url": U},
                             {"text": "No source quote.", "speaker": "B"}] + [{"text": f"Q{i}.", "source_url": U} for i in range(3, 6)]}}

p = P.clean_profile(raw)
assert [x["name"] for x in p["leadership"]] == ["Test CFO", "Test Chief"], p["leadership"]
assert [g["label"] for g in p["treasury"]["team"]] == ["Sales", "ops", "product", "analytics", "zeta", "Other"], [g["label"] for g in p["treasury"]["team"]]
assert len(p["treasury"]["team"][0]["people"]) == 8 and p["treasury"]["team"][-1]["people"][0]["name"] == "N1"

h = P.profile_sections(p)
for bad in ("No Source", "Unverified", "No Flag", "Bad Source", "No Title", "javascript:", "Unsourced metric", "S9", "www.example",
            "On a dropped figure", "Unmatched takeaway", "Unpaired takeaway", "ignored.example", "No source quote", "Key executives"):
    assert bad not in h.replace(U, ""), bad
# order: leadership, treasury, earnings; CEO is the top card even though listed second
assert h.index('class="org"') < h.index('class="tre"') < h.index('class="earn"')
assert re.search(r'p-top"><div class="p-txt"><p class="p-name">Test Chief', h)
# treasury: head first, group of 8 -> 5 shown + details "Show 3 more in Sales"
assert h.index("Test Head") < h.index("<h3>Sales")
assert "Show 3 more in Sales" in h
# every person and figure has a source link with domain text and aria-label
cards = re.findall(r'<li class="person.*?</li>', h) + re.findall(r'<li><dl>.*?</li>', h)
assert len(cards) == 2 + 1 + 13, len(cards)
cards += re.findall(r'<li class="fig.*?</li>', h) + re.findall(r'<li><figure>.*?</li>', h)
assert len(cards) == 16 + 2 + 5, len(cards)
# takeaways inside their figure's tile, no link of their own; mgmt: 5 valid -> 4 shown + details
m1 = re.search(r'<li class="fig has-take">.*?</li>', h).group(0)
assert "Test metric" in m1 and "Paired takeaway one." in m1 and "Paired takeaway two." in m1 and m1.count('class="src"') == 1
assert "What management said" in h and "<blockquote><p>Quote one.</p></blockquote><figcaption>Speaker A, CEO</figcaption>" in h
assert "Show 1 more</summary>" in h and h.count("<details") == 2
for c in cards:
    assert re.search(r'<a class="src" href="https://[^"]+" target="_blank" rel="noopener nofollow" aria-label="Source for [^"]+: example\.org, opens in a new tab">example\.org ', c), c
assert h.index("Test metric") < h.index("1.0%") < h.index("Q9 2099</dd>") < h.index("Paired takeaway one")
assert '<dd class="pd">Q9 2099</dd>' in h and '<dd class="pd">FY 2099</dd>' in h
assert "&lt;b&gt;" in P.leadership_section(P.clean_profile({"leadership": [per("<b>", "CEO")]}))
# one valid mgmt item: no "What management said"
one = P.earnings_section(P.clean_profile({"earnings": {"period": "Q1", "figures": [{"label": "L", "value": "V", "source_url": U}],
                                                       "mgmt": [{"text": "Only one.", "source_url": U}]}}))
assert one and "What management said" not in one and "Only one." not in one and "What this means" not in one
# group of 6 shows all, no details
six = P.treasury_section(P.clean_profile({"treasury": {"team": [per(f"x{i}", "t", function="sales") for i in range(6)]}}))
assert "<details" not in six and six.count('class="person"') == 6
# empty / invalid data: no section at all
for empty in (None, {}, {"fi_id": "x"}, {"leadership": [], "treasury": {"head": None, "team": []}, "earnings": {"figures": []}},
              {"leadership": [{"name": "A", "title": "B", "source_url": U}]}, {"treasury": {"head": per("H", "")}},
              {"earnings": {"period": "Q1", "figures": [{"label": "L", "value": "V"}]}},
              {"earnings": {"figures": [{"label": "L", "value": "V", "source_url": U}]}}):  # no period anywhere
    assert P.profile_sections(P.clean_profile(empty)) == "", empty
# personal contact details never render: synthetic records carrying them are dropped
leak = P.clean_profile({"leadership": [per("Mail Person", "CEO, jane.doe@example.org"), per("Phone Person", "CFO (616) 555-0100"),
                                       per("Tel Person", "COO", "tel:+16165550100"), per("Mailto Person", "CIO", "mailto:a@example.org")],
                        "treasury": {"team": [per("T1", "Sales, call 616.555.0100", function="sales")]},
                        "earnings": {"period": "Q1", "figures": [{"label": "L", "value": "V", "source_url": U}],
                                     "mgmt": [{"text": "Email me at x@example.org", "source_url": U}, {"text": "ok", "source_url": U}]}})
assert not leak["leadership"] and not leak["treasury"] and len(leak["earnings"]["mgmt"]) == 0
CONTACT = re.compile(r"tel:|mailto:|[\w.+-]+@[\w-]+\.[a-z]{2,}|\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b", re.I)
assert not CONTACT.search(P.profile_sections(p))
# the real profile files: no contact pattern in rendered sections, every person/figure/quote has an http(s) source
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for fid, prof in P.load_profiles(ROOT).items():
    out = P.profile_sections(prof)
    m = CONTACT.search(out)
    assert not m, (fid, m and out[max(0, m.start() - 80):m.end() + 20])
    items = re.findall(r'<li class="person.*?</li>|<li class="fig.*?</li>|<li><figure>.*?</li>', out)
    assert all(re.search(r'class="src" href="https?://', x) for x in items), fid
    print(f"  {fid}: {len(items)} rendered items, all sourced, no contact details")
print("ok: fi_profiles sections render sourced, verified records only and hide when empty")

# Lead calls (Dec 9): LinkedIn-only records are dropped; C-level main list; figure headline
LI = "https://www.linkedin.com/in/someone"
li = P.clean_profile({"leadership": [per("LI Only", "CFO", LI), per("Ok", "CEO", U + "/a")],
                      "treasury": {"head": per("Head LI", "Head", "https://linkedin.com/posts/x"),
                                   "team": [per("T LI", "Sales", LI, function="sales"), per("T Ok", "Ops", U + "/o", function="ops")]},
                      "earnings": {"period": "Q1", "figures": [{"label": "LI fig", "value": "1", "source_url": LI},
                                                               {"label": "Ok fig", "value": "2", "source_url": U}],
                                   "mgmt": [{"text": "q", "source_url": LI}, {"text": "r", "source_url": U}]}})
assert [x["name"] for x in li["leadership"]] == ["Ok"] and not li["treasury"].get("head")
assert [x["name"] for g in li["treasury"]["team"] for x in g["people"]] == ["T Ok"]
assert [f["label"] for f in li["earnings"]["figures"]] == ["Ok fig"] and li["earnings"]["mgmt"] == []
assert "linkedin" not in P.profile_sections(li)
assert P.earnings_section(P.clean_profile({"earnings": {"period": "Q1", "figures": [{"label": "L", "value": "V", "source_url": LI}]}})) == ""
import import_fi_profile as IMP
assert IMP.pick_source({"sources": [LI, U + "/b"]}) == U + "/b" and IMP.pick_source({"sources": [LI]}) == ""
assert IMP.person({"name": "X", "title": "CFO", "sources": [LI], "status": "verified"}, "") is None

for t, want in [("President and Chief Executive Officer", True), ("President", True), ("EVP / Chief Financial Officer", True),
                ("Chief Retail Officer - Michigan", True), ("Chief Information Security Officer", True),
                ("Senior EVP, President of Wealth Management", False), ("EVP, President of New York", False),
                ("SVP, Chief Audit Executive", False), ("General Counsel", False), ("Vice President, Sales", False)]:
    assert P.is_c_level(t) == want, t
cl = P.clean_profile({"leadership": [per("SVP One", "SVP, Head of Lending"), per("CEO Person", "President and Chief Executive Officer"),
                                     per("CFO Person", "EVP, Chief Financial Officer"), per("Pres Div", "EVP, President of New York")]})
lh = P.leadership_section(cl)
vis, det = lh.split("<details", 1)
assert "CEO Person" in vis and "CFO Person" in vis and "SVP One" not in vis and "Pres Div" not in vis
assert "Show 2 more" in det and "SVP One" in det and "Pres Div" in det
assert vis.index("CEO Person") < vis.index("CFO Person") and 'p-top' in vis

hl = P.earnings_section(P.clean_profile({"earnings": {"period": "Q1", "figures": [
    {"label": "With headline", "value": "$1.556B (Q2 $1.624B); +18% YoY", "headline": "$1.56B", "source_url": U},
    {"label": "No headline", "value": "$7.36B; +$301M QoQ", "source_url": U}]}}))
assert '<dd class="v">$1.56B</dd><dd class="vd">$1.556B (Q2 $1.624B); +18% YoY</dd>' in hl
assert '<dd class="v">' not in hl.split("No headline")[1] and '<dd class="vd vd-only">$7.36B; +$301M QoQ</dd>' in hl
imp = IMP.map_earnings({"latest_quarter": "Q3 2026 (x)", "key_numbers": [{"metric": "M", "value": "long", "headline": "$1B", "source": U}],
                        "takeaways": [{"figure_id": "n1", "text": "t"}], "management_quotes": [{"quote": "q", "speaker": "s", "source": U}]})
assert imp["figures"][0]["headline"] == "$1B" and imp["takeaways"] == [{"figure_id": "n1", "text": "t"}] and imp["mgmt"][0]["text"] == "q"
print("ok: LinkedIn-only dropped, C-level main list, figure headline")

# Editor copy pass (Dec 9): a key_numbers-shaped earnings block keeps headlines and takeaways; each takeaway renders
# in the tile of its figure_id
U2 = "https://www.sec.gov/example"
research = {"fi": {"fi_id": "test-kn"},
            "earnings": {"latest_quarter": "Q3 2099 (quarter ended ...)",
                         "key_numbers": [{"metric": "Metric one", "value": "$1.0B (long detail one)", "headline": "$1.0B", "source": U2},
                                         {"metric": "Metric two", "value": "2.0% (long detail two)", "headline": "2.0%", "source": [U2]}],
                         "takeaways": [{"figure_id": "n2", "text": "Takeaway for two."}, {"figure_id": "n1", "text": "Takeaway for one."},
                                       {"figure_id": "zz", "text": "Unmatched takeaway."}],
                         "management_quotes": [{"quote": f"Quote {i}.", "speaker": "Speaker", "source": U2} for i in range(4)]}}
prof = IMP.convert(research)
assert [f["headline"] for f in prof["earnings"]["figures"]] == ["$1.0B", "2.0%"], prof["earnings"]["figures"]
assert [t["figure_id"] for t in prof["earnings"]["takeaways"]] == ["n2", "n1", "zz"]
out = P.earnings_section(P.clean_profile(prof))
tiles = out.split('<li class="fig')[1:]
assert len(tiles) == 2
assert '<dd class="v">$1.0B</dd>' in tiles[0] and '<dd class="vd">$1.0B (long detail one)</dd>' in tiles[0] and "Takeaway for one." in tiles[0] and "Takeaway for two." not in tiles[0]
assert '<dd class="v">2.0%</dd>' in tiles[1] and "Takeaway for two." in tiles[1] and "Takeaway for one." not in tiles[1]
assert "Unmatched takeaway." not in out
assert out.count("<blockquote>") == 4 and "<details" not in out.split("What management said")[1]
print("ok: key_numbers import keeps headlines and takeaways; takeaways render in their figure's tile")

# Spec 14 section 6.2 phone fold: 16 figures -> under 600px 3 visible + "Show 13 more figures"; 600px and up 6 + 10
import import_fi_profile as _I  # noqa: F401
fx = [dict(id=f"n{i}", label=f"Metric {i}", value=f"detail {i}", headline=f"${i}B", source_url=U) for i in range(1, 17)]
eh = P.earnings_section(P.clean_profile({"earnings": {"period": "Q1", "figures": fx}}))
sm, lg = eh.split('<div class="figs-lg">')
assert '<div class="figs-sm">' in sm
cnt = lambda x: (x.split("<details")[0].count('<li class="fig'), x.split("<details")[1].count('<li class="fig') if "<details" in x else 0, re.findall(r"<summary>([^<]+)", x))
assert cnt(sm) == (3, 13, ["Show 13 more figures"]), cnt(sm)
assert cnt(lg) == (6, 10, ["Show 10 more figures"]), cnt(lg)
for n, want_two in ((3, False), (4, True), (6, True), (7, True), (8, True)):
    o = P.earnings_section(P.clean_profile({"earnings": {"period": "Q1", "figures": fx[:n]}}))
    assert ('figs-sm' in o) == want_two, n
css = open(os.path.join(ROOT, "css", "fi-profile.css")).read()
assert ".figs-lg{display:none}" in css and "@media(min-width:600px){.figs-sm{display:none}.figs-lg{display:block}}" in css
print("ok: earnings phone fold 3 / wide 6")

# Spec 14 section 6A jump list, built by scripts/build_directory.toc_nav
import build_directory as BD
body = ('<h1>X</h1><p class="fi-sub">s</p><h2 id="fin-h">Assets, deposits &amp; loans</h2><h2 id="org-h">Leadership <span class="count-pill">21</span></h2>'
        '<h2 id="sig-h">Signals <span class="count-pill">2</span></h2><h2 id="sim-h">Similar institutions</h2>')
nav = BD.toc_nav(body)
assert nav.startswith('<nav class="fi-toc" aria-label="On this page">') and "On this page</p>" in nav
assert re.findall(r'href="#([^"]+)"', nav) == ["fin-h", "org-h", "sig-h", "sim-h"]
assert re.findall(r'<span class="nm">(.*?)</span>', nav) == ["Assets, deposits &amp; loans", "Leadership", "Signals", "Similar institutions"]
assert BD.toc_nav('<h2 id="a">A</h2><h2 id="b">B</h2><h2 id="c">C</h2>') == ""
assert BD.toc_nav('<h2 id="a">A</h2><h2 id="b">B</h2><h2 id="c">C</h2><h2>No id</h2>') == ""
import glob
pages = [p for p in glob.glob(os.path.join(ROOT, "fi", "*", "*", "*", "index.html")) if '<article class="fi-page sec">' in open(p, encoding="utf-8").read()]
overviews = [p for p in glob.glob(os.path.join(ROOT, "fi", "*", "*", "index.html")) if '<article class="fi-page ov">' in open(p, encoding="utf-8").read()]
bad = sum(1 for p in overviews if "fi-toc" in open(p, encoding="utf-8").read())  # spec 15: overviews are short, no jump list
for p in pages:  # section pages (spec 15): jump list when 4+ sections, right after the section tabs
    h = open(p, encoding="utf-8").read()
    art = h[h.index("<article"):h.index("</article>")]
    ids = [m.group(1) for m in re.finditer(r'<h2\b[^>]*\bid="([^"]+)"', art)]
    n_h2 = len(re.findall(r"<h2\b", art))
    m = re.search(r'<nav class="fi-toc".*?</nav>', h, re.S)
    if (m is not None) != (n_h2 >= 4) or (m and re.findall(r'href="#([^"]+)"', m.group(0)) != ids) or len(ids) != n_h2:
        bad += 1
    if m and not (h.index('<nav class="sec-tabs"') < m.start() < h.index("<h2", h.index("<article"))):
        bad += 1
assert pages and bad == 0, bad
for f in ("sitemap.xml", "llms.txt"):
    fp = os.path.join(ROOT, f)
    if os.path.exists(fp):
        assert "fi-toc" not in open(fp, encoding="utf-8").read() and "#sig-h" not in open(fp, encoding="utf-8").read()
print(f"ok: jump list on {len(pages)} section pages, links match h2 ids in order, placed after the tabs; none on {len(overviews)} overviews")

# Strict verified rule (Editor, Dec 9): no field may mark a record unverified
for rec, want in (({"status": "verified"}, True), ({"verified": True}, True), ({"status": "verified", "verified": True}, True),
                  ({"status": "verified", "verified": False}, False), ({"status": "unverified", "verified": True}, False),
                  ({"status": "unverified"}, False), ({"verified": False}, False), ({}, False),
                  ({"status": "verified (third-party only)"}, False), ({"status": "unverified (LinkedIn post)"}, False)):
    assert IMP.is_verified(rec) == want, rec
conf = IMP.person({"name": "Conflict", "title": "CFO", "sources": [U], "status": "verified", "verified": False}, "")
assert conf["verified"] is False
assert not P.clean_profile({"leadership": [conf]})["leadership"]
print("ok: strict verified rule, conflicting fields are unverified")
