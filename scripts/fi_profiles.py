"""Institution profile sections for /fi/ pages: Leadership (current C-level roster), Treasury team, Earnings.

Data: data/fi-profiles/<fi_id>.json, one file per institution, from public sources only. Shape:

  {"fi_id": "fdic-123",
   "leadership": [{"name", "title", "source_url", "date_seen"?, "verified", "reports_to"?}],
   "treasury": {"head": {"name", "title", "source_url", "date_seen"?, "verified"} | null,
                "team": [{"name", "title"?, "function"?, "source_url", "date_seen"?, "verified"}]},
   "earnings": {"period", "figures": [{"id", "label", "value", "period"?, "source_url"}],
                "takeaways": [{"figure_id", "text"}],            # shown inside that figure's tile, no own link
                "mgmt": [{"text", "speaker"?, "source_url"}]}}   # "What management said", 2+ items or omitted

Render rules: a record renders only with a name (or label + value), an http(s) source_url and verified: true.
Leadership drops records without a title; the Treasury team keeps them (the group and source carry the role).
Values are shown exactly as given. A section with nothing valid renders "" (no heading, no empty note), so a page
without a profile is unchanged. Nothing here fetches, estimates or fills in.
"""
import hashlib, html, json, os, re
from urllib.parse import urlsplit

e = lambda s: html.escape(str(s), quote=True)

# Section labels (placeholders until the copy is approved; change them here only).
LABELS = {"leadership": "Leadership", "treasury": "Treasury team", "earnings": "Earnings",
          "takeaways": "What this means for you", "mgmt": "What management said", "other": "Other"}
LEAD_VISIBLE, GROUP_VISIBLE, FIGS_VISIBLE, FIGS_PHONE_VISIBLE, MGMT_VISIBLE, MGMT_MIN = 8, 5, 6, 3, 4, 2
FIRST_FUNCTIONS = ["sales", "operations", "product"]  # then any other function A to Z, then Other
_ALIAS = {"ops": "operations", "operation": "operations"}


def _s(v):
    return re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else ""


# Personal contact details never render: a record whose text carries an email address or phone number is dropped.
CONTACT_RE = re.compile(r"mailto:|tel:|[\w.+-]+@[\w-]+\.[\w.-]+|\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b", re.I)


def _contact(*vals):
    return any(CONTACT_RE.search(v or "") for v in vals)


def is_linkedin(url):
    h = domain(url)
    return h == "linkedin.com" or h.endswith(".linkedin.com") or h == "lnkd.in"


def _url(v):
    v = _s(v)
    if is_linkedin(v):
        return ""
    try:
        u = urlsplit(v)
    except ValueError:
        return ""
    return v if u.scheme in ("http", "https") and u.hostname and " " not in v else ""


def domain(url):
    h = (urlsplit(url).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def clean_person(p, need_title=True):
    """{name, title, source_url, date_seen, reports_to} or None (missing name/source, unverified, or title rule)."""
    if not isinstance(p, dict) or p.get("verified") is not True:
        return None
    out = {"name": _s(p.get("name")), "title": _s(p.get("title")), "source_url": _url(p.get("source_url")),
           "date_seen": _s(p.get("date_seen")), "reports_to": _s(p.get("reports_to")), "function": _s(p.get("function"))}
    if not out["name"] or not out["source_url"] or (need_title and not out["title"]):
        return None
    if _contact(out["name"], out["title"], out["reports_to"], out["function"]):
        return None
    return out


def _dedupe(ps):
    seen, out = set(), []
    for p in ps:
        k = (p["name"].lower(), domain(p["source_url"]))
        if k not in seen:
            seen.add(k)
            out.append(p)
    return out


def _fkey(f):
    f = _s(f).lower()
    return _ALIAS.get(f, f)


def clean_profile(d):
    """Validated copy of one profile. Invalid records are dropped; empty sections come back empty."""
    d = d if isinstance(d, dict) else {}
    lst = lambda v: v if isinstance(v, list) else []
    out = {"fi_id": _s(d.get("fi_id")), "leadership": [], "treasury": {}, "earnings": {}}
    out["leadership"] = _dedupe([c for c in (clean_person(p) for p in lst(d.get("leadership"))) if c])
    t = d.get("treasury") if isinstance(d.get("treasury"), dict) else {}
    head = clean_person(t.get("head"))
    groups = {}
    for p in _dedupe([c for c in (clean_person(p, need_title=False) for p in lst(t.get("team"))) if c]):
        k = _fkey(p["function"]) or "other"
        g = groups.setdefault(k, {"function": k, "label": p["function"] if k != "other" and p["function"] else LABELS["other"], "people": []})
        g["people"].append(p)
    order = lambda k: (0, FIRST_FUNCTIONS.index(k), "") if k in FIRST_FUNCTIONS else ((2, 0, "") if k == "other" else (1, 0, k))
    team = [groups[k] for k in sorted(groups, key=order)]
    if head or team:
        out["treasury"] = {"head": head, "team": team}
    en = d.get("earnings") if isinstance(d.get("earnings"), dict) else {}
    period = _s(en.get("period"))
    figs = []
    for f in lst(en.get("figures")):
        if not isinstance(f, dict):
            continue
        c = {"id": _s(f.get("id")), "headline": _s(f.get("headline")), "label": _s(f.get("label")), "value": _s(f.get("value")),
             "period": _s(f.get("period")),
             "source_url": _url(f.get("source_url")), "takeaways": []}
        if c["label"] and c["value"] and c["source_url"] and (c["period"] or period) and not _contact(c["label"], c["value"], c["headline"]):
            figs.append(c)
    by_id = {f["id"]: f for f in figs if f["id"]}
    for x in lst(en.get("takeaways")):  # paired by figure_id; unmatched or unpaired takeaways are dropped
        if isinstance(x, dict) and _s(x.get("text")) and _s(x.get("figure_id")) in by_id and not _contact(_s(x.get("text"))):
            by_id[_s(x.get("figure_id"))]["takeaways"].append(_s(x.get("text")))
    mgmt = []
    for x in lst(en.get("mgmt")):
        if isinstance(x, dict) and _s(x.get("text")) and _url(x.get("source_url")) and not _contact(_s(x.get("text")), _s(x.get("speaker"))):
            mgmt.append({"text": _s(x.get("text")), "speaker": _s(x.get("speaker")), "source_url": _url(x.get("source_url"))})
    if figs:
        out["earnings"] = {"period": period, "figures": figs, "mgmt": mgmt if len(mgmt) >= MGMT_MIN else []}
    return out


def load_profiles(root, known=None):
    """fi_id -> cleaned profile, from data/fi-profiles/*.json. The file name must be the fi_id."""
    d = os.path.join(root, "data", "fi-profiles")
    out = {}
    if not os.path.isdir(d):
        return out
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".json"):
            continue
        with open(os.path.join(d, fn), encoding="utf-8") as f:
            p = clean_profile(json.load(f))
        if p["fi_id"] != fn[:-5]:
            raise ValueError(f"data/fi-profiles/{fn}: fi_id must match the file name")
        if known is not None and p["fi_id"] not in known:
            print("fi-profiles: no directory page for", p["fi_id"])
            continue
        out[p["fi_id"]] = p
    return out


def src(url, subject):
    dm = domain(url)
    return (f'<a class="src" href="{e(url)}" target="_blank" rel="noopener nofollow" '
            f'aria-label="Source for {e(subject)}: {e(dm)}, opens in a new tab">{e(dm)} <span aria-hidden="true">↗</span></a>')


def _person(p, top=False):
    t = f'<p class="p-title">{e(p["title"])}</p>' if p["title"] else ""
    return (f'<li class="person{" p-top" if top else ""}"><div class="p-txt"><p class="p-name">{e(p["name"])}</p>{t}</div>'
            f'{src(p["source_url"], p["name"])}</li>')


def _list(ps, cls="person-list"):
    return f'<ul class="{cls}">{"".join(_person(p) for p in ps)}</ul>'


def _more(ps, visible, summary, render, slack=0):
    """First `visible` items, the rest in one native <details>. slack=1: one extra item shows instead of collapsing."""
    if len(ps) <= visible + slack:
        return render(ps)
    return render(ps[:visible]) + f'<details class="more"><summary>{e(summary.format(n=len(ps) - visible))}</summary>{render(ps[visible:])}</details>'


C_LEVEL_RE = re.compile(r"\bchief\b[^,;/]*\bofficer\b|\b(ceo|cfo|coo|cco|cro|cio|cto|clo|cmo|cpo|chro|ciso)\b", re.I)


def is_c_level(title):
    """C-level: 'Chief ... Officer' (CEO, CFO, COO, CCO, CRO, CIO, CTO, CLO and similar), or the institution President
    (a title segment that is just 'President'; 'President of <division>' is not)."""
    t = _s(title)
    if C_LEVEL_RE.search(t):
        return True
    return any(seg.strip().lower() == "president"
               for seg in re.split(r"[,;/]", t))


def leadership_section(prof):
    """Main list: the CEO (or first C-level person) on top, then the other C-level people. Everyone else goes in one
    native <details>. With no C-level person, the list is flat and the count rule applies."""
    ps = (prof or {}).get("leadership") or []
    if not ps:
        return ""
    cs = [p for p in ps if is_c_level(p["title"])]
    others = [p for p in ps if not is_c_level(p["title"])]
    if not cs:
        body = _more(ps, LEAD_VISIBLE, "Show {n} more", lambda xs: _list(xs))
    else:
        ti = next((i for i, p in enumerate(cs) if re.search(r"chief executive|\bceo\b", p["title"], re.I)), 0)
        top, rest_c = cs[ti], cs[:ti] + cs[ti + 1:]
        below = (f'<div class="org-reports">{_list(rest_c)}</div>' if rest_c else "")
        more = (f'<details class="more"><summary>Show {len(others)} more</summary>{_list(others)}</details>' if others else "")
        body = f'<ul class="person-list org-top">{_person(top, top=True)}</ul>{below}{more}'
    return (f'<section class="org" aria-labelledby="org-h"><h2 id="org-h">{e(LABELS["leadership"])} <span class="count-pill">{len(ps)}</span></h2>'
            f'{body}</section>')


def treasury_section(prof):
    t = (prof or {}).get("treasury") or {}
    head, team = t.get("head"), t.get("team") or []
    if not head and not team:
        return ""
    h = f'<ul class="person-list tre-head">{_person(head, top=True)}</ul>' if head else ""
    gs = "".join(f'<h3>{e(g["label"])} <span class="count-pill">{len(g["people"])}</span></h3>' +
                 _more(g["people"], GROUP_VISIBLE, "Show {n} more in " + g["label"].replace("{", "").replace("}", ""), lambda xs: _list(xs), slack=1)
                 for g in team)
    return f'<section class="tre" aria-labelledby="tre-h"><h2 id="tre-h">{e(LABELS["treasury"])}</h2>{h}{gs}</section>'


def _figs(fs, period):
    def tile(f):
        pd = f["period"] or period
        tk = ""
        if f["takeaways"]:
            tk = (f'<div class="fig-take"><p class="tk-label">{e(LABELS["takeaways"])}</p>' +
                  "".join(f'<p class="tk">{e(t)}</p>' for t in f["takeaways"]) + "</div>")
        hl = f'<dd class="v">{e(f["headline"])}</dd>' if f.get("headline") else ""
        det = f'<dd class="{"vd" if hl else "vd vd-only"}">{e(f["value"])}</dd>' if f["value"] else ""
        return (f'<li class="{"fig has-take" if tk else "fig"}"><div class="fig-facts"><dl><dt>{e(f["label"])}</dt>{hl}{det}'
                + (f'<dd class="pd">{e(pd)}</dd>' if pd else "") + f'</dl>{src(f["source_url"], f["label"])}</div>{tk}</li>')
    return f'<ul class="figs">{"".join(tile(f) for f in fs)}</ul>'


def _quotes(qs):
    li = "".join(f'<li><figure><blockquote><p>{e(q["text"])}</p></blockquote>' +
                 (f'<figcaption>{e(q["speaker"])}</figcaption>' if q["speaker"] else "") +
                 src(q["source_url"], q["speaker"] or " ".join(q["text"].split()[:6])) + "</figure></li>" for q in qs)
    return f'<ul class="quotes">{li}</ul>'


def _figs_fold(figs, period):
    """Spec 14 section 6.2 phone fold. Under 600px: first 3 tiles, the rest in one <details>. 600px and up: first 6.
    When the two cuts differ, both layouts are in the static HTML inside <div class="figs-sm"> / <div class="figs-lg">
    and CSS shows exactly one (display:none removes the other from view and from the accessibility tree), so nothing is
    announced twice. When they agree (3 or fewer, or exactly 7 figures) there is one copy."""
    render = lambda xs: _figs(xs, period)
    sm = _more(figs, FIGS_PHONE_VISIBLE, "Show {n} more figures", render)
    lg = _more(figs, FIGS_VISIBLE, "Show {n} more figures", render)
    if sm == lg:
        return sm
    return f'<div class="figs-sm">{sm}</div><div class="figs-lg">{lg}</div>'


def earnings_section(prof):
    en = (prof or {}).get("earnings") or {}
    figs = en.get("figures") or []
    if not figs:
        return ""
    per = f'<p class="note earn-pd">{e(en["period"])}</p>' if en.get("period") else ""
    body = _figs_fold(figs, en.get("period", ""))
    qs = en.get("mgmt") or []
    mg = (f'<h3>{e(LABELS["mgmt"])}</h3>' + _more(qs, MGMT_VISIBLE, "Show {n} more", _quotes)) if len(qs) >= MGMT_MIN else ""
    return f'<section class="earn" aria-labelledby="earn-h"><h2 id="earn-h">{e(LABELS["earnings"])}</h2>{per}{body}{mg}</section>'


def profile_sections(prof):
    return leadership_section(prof) + treasury_section(prof) + earnings_section(prof)


def css_hash(root):
    """Cache-buster for css/fi-profile.css (only pages with a profile link it, so edits don't touch every page)."""
    with open(os.path.join(root, "css", "fi-profile.css"), "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()[:10]


# ---------------------------------------------------------------- overview snapshot cards (spec 15 option A)
def lead_order(prof):
    """Leadership in main-list order: the CEO (or first C-level person), the other C-level people, then everyone else."""
    ps = (prof or {}).get("leadership") or []
    cs = [p for p in ps if is_c_level(p["title"])]
    if not cs:
        return list(ps)
    ti = next((i for i, p in enumerate(cs) if re.search(r"chief executive|\bceo\b", p["title"], re.I)), 0)
    return [cs[ti]] + cs[:ti] + cs[ti + 1:] + [p for p in ps if not is_c_level(p["title"])]


def treasury_people(prof):
    t = (prof or {}).get("treasury") or {}
    return ([t["head"]] if t.get("head") else []) + [p for g in t.get("team") or [] for p in g["people"]]


def _mini(ps):
    return "".join(f'<li><p class="p-name">{e(p["name"])}</p>' + (f'<p class="p-title">{e(p["title"])}</p>' if p["title"] else "") + "</li>" for p in ps)


def people_snap(prof, href):
    """Overview card: one-line summary, top 3 of Leadership, first 2 of the Treasury team, then a link to the People page."""
    lead, tre = lead_order(prof), treasury_people(prof)
    if not lead and not tre:
        return ""
    tot = len(lead) + len(tre)
    first = (lead or tre)[0]
    summary = f'{tot} {"person" if tot == 1 else "people"} · {first["name"]}' + (f', {first["title"]}' if first["title"] else "")
    h = (f'{e(LABELS["leadership"])} <span class="count-pill">{len(lead)}</span>' if lead else e(LABELS["treasury"]))
    tre_html = (f'<li class="mini-h"><h3>{e(LABELS["treasury"])}</h3></li>' + _mini(tre[:2])) if lead and tre else _mini(tre[:3]) if tre else ""
    return (f'<section class="snap" aria-labelledby="s-org"><h2 id="s-org">{h}</h2><p class="snap-sum">{e(summary)}</p>'
            f'<ul class="mini-ppl">{_mini(lead[:3])}{tre_html}</ul>'
            f'<a class="see-all" href="{e(href)}">See all {tot} {"person" if tot == 1 else "people"} <span aria-hidden="true">›</span></a></section>')


def earnings_snap(prof, href):
    """Overview card: one-line summary (period, figures, quotes), the first 3 figures, then a link to Financials."""
    en = (prof or {}).get("earnings") or {}
    figs = en.get("figures") or []
    if not figs:
        return ""
    qs = en.get("mgmt") or []
    bits = [en["period"]] if en.get("period") else []
    bits.append(f'{len(figs)} figure{"s" if len(figs) != 1 else ""}')
    if len(qs) >= MGMT_MIN:
        bits.append(f'{len(qs)} quote{"s" if len(qs) != 1 else ""}')
    li = "".join(f'<li><dl><dt>{e(f["label"])}</dt><dd>{e(f.get("headline") or f["value"])}</dd></dl></li>' for f in figs[:3])
    return (f'<section class="snap" aria-labelledby="s-earn"><h2 id="s-earn">{e(LABELS["earnings"])}</h2><p class="snap-sum">{e(" · ".join(bits))}</p>'
            f'<ul class="mini-figs">{li}</ul><a class="see-all" href="{e(href)}">See all {len(figs)} figure{"s" if len(figs) != 1 else ""} <span aria-hidden="true">›</span></a></section>')
