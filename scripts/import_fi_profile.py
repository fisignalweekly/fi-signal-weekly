#!/usr/bin/env python3
"""Import one institution research file into data/fi-profiles/<fi_id>.json (the shape scripts/fi_profiles.py reads).

Usage: python3 scripts/import_fi_profile.py <research.json> [...]

Field mapping (research file -> profile):
  fi.ncua_charter / fi.fdic_cert / fi.fi_id   -> fi_id (ncua-N / fdic-N)
  org_chart.executives[]                      -> leadership[]  (board chair, other senior leaders, departures: not imported)
  treasury_lob.leader                         -> treasury.head
  treasury_lob.team[]                         -> treasury.team[]  (function bucketed: sales / operations / product, else as given)
  earnings.latest_quarter / key_numbers[] / management_quotes[] -> earnings.period / figures[] / mgmt[] (see map_earnings)
  person.status / person.verified              -> verified: true only if no field marks it unverified (is_verified)
  person.sources[]                            -> source_url: first non-LinkedIn http(s) source, else the first source
  research_meta.compiled                      -> date_seen
Notes, start dates, reports_to text, open roles, products, vendors and metrics are not imported. Values are copied
as given; nothing is filled in. Only the fields above are written, so the profile file carries no research notes.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fi_profiles as _FP

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FN_KEYS = [("sales", "Sales"), ("relationship", "Sales"), ("operation", "Operations"), ("ops", "Operations"), ("product", "Product")]


def fi_id(fi):
    if fi.get("fi_id"):
        return str(fi["fi_id"])
    if fi.get("ncua_charter"):
        return f'ncua-{int(fi["ncua_charter"])}'
    if fi.get("fdic_cert"):
        return f'fdic-{int(fi["fdic_cert"])}'
    raise ValueError("research file has no fi.fi_id, fi.ncua_charter or fi.fdic_cert")


def pick_source(p):
    srcs = [s for s in (p.get("sources") or ([p["source_url"]] if p.get("source_url") else [])) if isinstance(s, str) and re.match(r"https?://", s)]
    return next((s for s in srcs if not _FP.is_linkedin(s)), "")  # never a LinkedIn URL; "" drops the item at build


def is_verified(p):
    """Strict: verified only if at least one of the two fields marks it verified and neither marks it otherwise.
    `verified` must be true when present; `status` must be exactly "verified" when present (a note such as
    "verified (third-party ...)" does not count)."""
    marks = []
    if "verified" in p:
        marks.append(p["verified"] is True)
    if "status" in p:
        marks.append(isinstance(p["status"], str) and p["status"].strip().lower() == "verified")
    return bool(marks) and all(marks)


def bucket(fn):
    """First function keyword in the text wins: 'Sales leadership + product' -> Sales."""
    low = (fn or "").lower()
    hits = [(low.find(k), label) for k, label in FN_KEYS if k in low]
    return min(hits)[1] if hits else (fn or "").strip()


def person(p, seen, with_function=False):
    if not isinstance(p, dict):
        return None
    if not pick_source(p):
        return None  # LinkedIn-only or no source: not imported
    out = {"name": p.get("name") or "", "title": p.get("title") or "", "source_url": pick_source(p),
           "verified": is_verified(p)}
    if seen:
        out["date_seen"] = seen
    if with_function:
        out["function"] = bucket(p.get("function"))
    return out


def _first_url(v):
    return pick_source({"sources": v if isinstance(v, list) else [v]})


def map_earnings(en):
    """earnings.latest_quarter (leading "Qn YYYY") -> period; key_numbers[] {metric, value, source} -> figures[];
    management_quotes[] {quote, speaker, source} -> mgmt[]. Takeaways need a figure_id, so free-text seller notes
    (sell_to_peapack-style blocks, priorities) are not imported. Already-shaped blocks (period/figures/takeaways/mgmt)
    pass through."""
    if not isinstance(en, dict):
        return None
    pick = lambda d, ks: {k: d[k] for k in ks if isinstance(d, dict) and d.get(k) not in (None, "")}
    if "figures" in en:
        return {"period": en.get("period") or "", "figures": [pick(f, ("id", "headline", "label", "value", "period", "source_url")) for f in en["figures"]],
                "takeaways": [pick(t, ("figure_id", "text")) for t in en.get("takeaways") or []],
                "mgmt": [pick(m, ("text", "speaker", "source_url")) for m in en.get("mgmt") or []]}
    m = re.match(r"\s*(Q[1-4] \d{4})\b", en.get("latest_quarter") or "")
    figs = [{"id": k.get("id") or f"n{i + 1}", "headline": k.get("headline") or k.get("short_value") or "",
             "label": k.get("metric") or "", "value": k.get("value") or "", "source_url": _first_url(k.get("source"))}
            for i, k in enumerate(en.get("key_numbers") or []) if isinstance(k, dict)]
    mgmt = [{"text": q.get("quote") or "", "speaker": q.get("speaker") or "", "source_url": _first_url(q.get("source"))}
            for q in en.get("management_quotes") or [] if isinstance(q, dict)]
    takes = [{"figure_id": t.get("figure_id") or "", "text": t.get("text") or ""}
             for t in en.get("takeaways") or [] if isinstance(t, dict)]
    return {"period": m.group(1) if m else "", "figures": figs, "takeaways": takes, "mgmt": mgmt}


def convert(d):
    seen = (d.get("research_meta") or {}).get("compiled") or ""
    oc, tl = d.get("org_chart") or {}, d.get("treasury_lob") or {}
    prof = {"fi_id": fi_id(d.get("fi") or {}),
            "leadership": [x for x in (person(p, seen) for p in oc.get("executives") or []) if x],
            "treasury": {"head": person(tl.get("leader"), seen), "team": [x for x in (person(p, seen, True) for p in tl.get("team") or []) if x]}}
    en = map_earnings(d.get("earnings"))
    if en:
        prof["earnings"] = en
    return prof


def main(paths):
    for path in paths:
        with open(path, encoding="utf-8") as f:
            prof = convert(json.load(f))
        out = os.path.join(ROOT, "data", "fi-profiles", prof["fi_id"] + ".json")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            f.write(json.dumps(prof, ensure_ascii=False, indent=1) + "\n")
        print("wrote", os.path.relpath(out, ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]) if sys.argv[1:] else (print(__doc__) or 2))
