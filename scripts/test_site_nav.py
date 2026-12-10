"""Site header (spec 15): shared markup, idempotent apply, no unlisted links, hand-built pages up to date."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_nav as N
from unlisted import is_unlisted

ROOT = N.ROOT
total = len(json.load(open(os.path.join(ROOT, "data", "institutions.json")))["rows"])
prof = N.read_profiles(ROOT)
h = N.header(total, prof)
hrefs = re.findall(r'href="([^"]+)"', h)
assert hrefs and not [u for u in hrefs if is_unlisted(u)], "header links an unlisted page"
assert h.count("<details") == 3 and 'class="sitemenu"' in h and h.count('class="dd"') == 2
assert h.count("data-fi-search") == 2 and 'action="/fi/"' in h and "search.json" not in h  # index loads on focus only
for _, p_, _ in prof:
    assert p_ in h and re.fullmatch(r"/fi/[a-z]{2}/[a-z0-9-]+/", p_)
old = ('<html><head>\n</head><body><header class="site"><div class="wrap"><nav><a href="#board">Board</a></nav>\n</div></header>'
       '<script src="js/nav.js?v=1" defer></script></body></html>')
once = N.apply(old, total, prof)
assert N.apply(once, total, prof) == once, "apply is not idempotent"
assert once.count("site-nav.css") == 1 and once.count("site-nav.js") == 1 and "nav.js?v=1" not in once
for page in ("index.html", "about.html", "vendor-changes/index.html"):
    s = open(os.path.join(ROOT, page), encoding="utf-8").read()
    assert h in s and N.head_tag(N.version(ROOT)) in s and N.script_tag(N.version(ROOT)) in s, f"{page}: stale site header (rebuild)"
print("site nav tests passed")
