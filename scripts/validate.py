#!/usr/bin/env python3
import json,sys,re,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from trigger_types import TYPES, FI_ONLY_TYPES, is_board_row  # the one list of board types
d=json.load(open("data/triggers.json"));ok=True
# every board type needs its label, filter option and colors on the site
_app,_idx,_css=(open(p).read() for p in ("js/app.js","index.html","css/style.css"))
_fiv2=open("css/fi-v2.css").read() if os.path.exists("css/fi-v2.css") else ""
for t,label in TYPES.items():
    if t in FI_ONLY_TYPES:  # /fi/ pages only: needs a badge color, must NOT be a board filter option
        if 'value="'+t+'"' in _idx: print("fi-only type must not be a board filter option in index.html:",t);ok=False
        if ".badge."+t not in _css+_fiv2: print("fi-only type missing badge color in css:",t);ok=False
        continue
    if not re.search(r"\b"+t+r':"'+re.escape(label)+'"',_app): print("type missing from js/app.js TYPE_LABEL:",t);ok=False
    if 'value="'+t+'"' not in _idx: print("type missing from #f-type in index.html:",t);ok=False
    if ".badge."+t not in _css or ".card."+t not in _css: print("type missing colors in css/style.css:",t);ok=False
for r in d["rows"]:
    for k in ("id","type","institution","state","date","summary","source_url"):
        if not r.get(k): print("missing",k,r.get("id"));ok=False
    if r["type"] not in TYPES: print("bad type",r["id"],r["type"]);ok=False
    if "fi_only" in r and r["fi_only"] is not True and r["fi_only"] is not False: print("bad fi_only",r["id"]);ok=False
    if r["type"] in FI_ONLY_TYPES and r.get("fi_only") is not True: print("branch_opening (fi-only type) rows need fi_only: true",r["id"]);ok=False
    if not re.match(r"\d{4}-\d{2}-\d{2}$",r["date"]): print("bad date",r["id"]);ok=False
    if not r["source_url"].startswith("http"): print("bad url",r["id"]);ok=False
    # "added" = date the row went live on the board (drives the "New" tag and Latest added: 7 ET calendar days including that day, js/newtag.js); set it with scripts/stamp_added.py
    # "backfill": true = historical site-only row; never gets a "New" tag; added should be the row's own date
    if "backfill" in r and r["backfill"] is not True and r["backfill"] is not False:
        print("bad backfill",r["id"]);ok=False
    if "added" not in r:
        if r.get("backfill") is True: print("warning: backfill row missing added (set added to the row's own date)",r["id"])
        else: print("warning: missing added (run scripts/stamp_added.py)",r["id"])
    elif not re.match(r"\d{4}-\d{2}-\d{2}$",str(r["added"])): print("bad added",r["id"]);ok=False
if not re.match(r"\d{4}-\d{2}-\d{2}$",str(d.get("updated",""))): print("bad top-level updated");ok=False
# institution database + links written by scripts/build_fi_db.py and scripts/link_institutions.py
import os
inst={}
if os.path.exists("data/institutions.json"):
    db=json.load(open("data/institutions.json"));cols=db["columns"]
    for x in db["rows"]:
        x=dict(zip(cols,x))
        if x["charter_type"] not in ("bank","cu") or not re.match(r"(fdic|ncua)-\d+$",x["id"]): print("bad institution",x["id"]);ok=False
        if x["total_assets"]!="" and not re.match(r"\d{4}Q[1-4]$",x["assets_as_of"]): print("bad assets_as_of",x["id"]);ok=False
        inst[x["id"]]=x
    if len(inst)!=len(db["rows"]): print("duplicate institution ids");ok=False
linked=0
for r in d["rows"]:
    if "fi_id" not in r:
        if "charter_type" in r: print("charter_type without fi_id",r["id"]);ok=False
        continue
    linked+=1
    if inst and r["fi_id"] not in inst: print("fi_id not in institutions.json",r["id"],r["fi_id"]);ok=False
    if r.get("charter_type") not in ("bank","cu"): print("bad charter_type",r["id"]);ok=False
    if r.get("fi_assets_usd") is not None and not isinstance(r["fi_assets_usd"],int): print("bad fi_assets_usd",r["id"]);ok=False
    if r.get("fi_assets_usd") is not None and not re.match(r"\d{4}Q[1-4]$",str(r.get("fi_assets_as_of"))): print("bad fi_assets_as_of",r["id"]);ok=False
# provider evidence for /fi/ pages (data/providers.csv; see data/README-providers.md)
import csv
PROV_COLS=["fi_id","field","value","status","source_type","source_url","last_updated","note"]
PROV_SOURCES={"App listing","Login page scan","Vendor press release","FI announcement","Press release","Regulator filing"}
if os.path.exists("data/providers.csv"):
    with open("data/providers.csv",newline="",encoding="utf-8") as f:
        rd=csv.DictReader(f); prov=list(rd)
    if rd.fieldnames!=PROV_COLS: print("providers.csv columns must be",",".join(PROV_COLS));ok=False
    seen=set();pc={"core":set(),"digital":set(),"digital_business":set(),"mobile":set(),"billpay":set()}
    for i,r in enumerate(prov,2):
        tag=f"providers.csv line {i}"
        if inst and r["fi_id"] not in inst: print(tag,"fi_id not in institutions.json",r["fi_id"]);ok=False
        if r["field"] not in ("core","digital","digital_business","mobile","billpay"): print(tag,"bad field",r["field"]);ok=False
        if (r["source_type"]=="App listing")!=(r["field"]=="mobile"): print(tag,"an app listing fills only the mobile field, and mobile comes only from an app listing");ok=False
        if r["source_type"]=="App listing" and not r["source_url"].startswith("https://play.google.com/store/apps/details?id="): print(tag,"app listing source_url must be the Google Play listing");ok=False
        if not r["value"].strip() or r["value"].strip().lower() in ("not yet identified","unknown","n/a"): print(tag,"empty value (leave the row out instead)");ok=False
        if r["status"] not in ("current","announced"): print(tag,"bad status",r["status"]);ok=False
        if r["source_type"] not in PROV_SOURCES: print(tag,"bad source_type",r["source_type"]);ok=False
        if not r["source_url"].startswith("http"): print(tag,"bad source_url");ok=False
        if not re.match(r"\d{4}-\d{2}-\d{2}$",r["last_updated"]): print(tag,"bad last_updated");ok=False
        if r["field"] in ("core","billpay") and r["source_type"]=="Login page scan": print(tag,r["field"],"can't come from a login page scan (leads only)");ok=False
        if r["status"]=="announced" and r["source_type"]=="Login page scan": print(tag,"a login page scan can't announce a change");ok=False
        k=(r["fi_id"],r["field"],r["value"],r["status"],r["source_url"])
        if k in seen: print(tag,"duplicate row");ok=False
        seen.add(k)
        if r["field"] in pc: pc[r["field"]].add(r["fi_id"])
    print(f"providers.csv: {len(prov)} rows; institutions with digital (retail) {len(pc['digital'])}, digital (business) {len(pc['digital_business'])}, mobile {len(pc['mobile'])}, core {len(pc['core'])}, bill pay {len(pc['billpay'])}")
# call report history (scripts/fetch_callreports.py), social links, pinned pages
if os.path.exists("data/callreports.json"):
    cr=json.load(open("data/callreports.json"));qs=cr["quarters"];n=len(qs)
    if not all(re.match(r"\d{4}Q[1-4]$",q) for q in qs) or qs!=sorted(qs) or cr["as_of"]!=qs[-1]: print("callreports.json: bad quarters/as_of");ok=False
    if inst and set(cr["fi"])!=set(inst): print("callreports.json: institutions differ from institutions.json",len(set(cr["fi"])^set(inst)));ok=False
    for i,v in cr["fi"].items():
        for k in ("a","d","l")+(("m",) if "m" in v else ()):
            if len(v.get(k) or [])!=n or any(x is not None and (not isinstance(x,int) or x<0) for x in v[k]): print("callreports.json: bad series",i,k);ok=False;break
        if "off" in v and not (isinstance(v["off"],int) and v["off"]>=0): print("callreports.json: bad offices",i);ok=False
        if "rssd" in v and not re.match(r"\d*$",v["rssd"]): print("callreports.json: bad rssd",i);ok=False
        for h in v.get("hist",[]):
            if not re.match(r"\d{4}-\d{2}-\d{2}$",h.get("date","")) or not isinstance(h.get("code"),int): print("callreports.json: bad history event",i);ok=False;break
    if os.path.exists("data/benchmarks.json"):
        bm=json.load(open("data/benchmarks.json"))
        if bm["quarters"]!=qs: print("benchmarks.json: quarters differ from callreports.json (run scripts/build_benchmarks.py)");ok=False
        if len(bm["cpi"])!=n or any(c is None or c<=0 for c in bm["cpi"]): print("benchmarks.json: bad CPI series");ok=False
        for ct in ("bank","cu"):
            b=bm[ct]
            if len(b["total"])!=n or len(b["n"])!=n or any(t<=0 for t in b["total"]): print("benchmarks.json: bad totals",ct);ok=False
            for s0,row in b["med"].items():
                j=qs.index(s0) if s0 in qs else -1
                if j<0 or len(row)!=n or abs(row[j]-1)>1e-9 or any(v is not None and v<=0 for v in row[j:]): print("benchmarks.json: bad median row",ct,s0);ok=False;break
    print(f"callreports.json: {len(cr['fi'])} institutions, {n} quarters {qs[0]}..{qs[-1]}, latest assets for {sum(1 for v in cr['fi'].values() if v['a'][-1] is not None)}")
if os.path.exists("data/social.csv"):
    with open("data/social.csv",newline="",encoding="utf-8") as f:
        rd=csv.DictReader(f);soc=list(rd)
    if rd.fieldnames!=["fi_id","network","url","found_on","checked"]: print("social.csv: bad columns");ok=False
    ids=set()
    for r in soc:
        if inst and r["fi_id"] not in inst: print("social.csv: unknown fi_id",r["fi_id"]);ok=False
        if r["network"]!="linkedin" or not re.match(r"https://www\.linkedin\.com/company/[A-Za-z0-9_\-%.]+$",r["url"]): print("social.csv: bad linkedin url",r["fi_id"]);ok=False
        if not r["found_on"].startswith("http") or "linkedin.com" in r["found_on"]: print("social.csv: found_on must be the FI's own site",r["fi_id"]);ok=False
        if not re.match(r"\d{4}-\d{2}-\d{2}$",r["checked"]): print("social.csv: bad checked",r["fi_id"]);ok=False
        if (r["fi_id"],r["network"]) in ids: print("social.csv: duplicate",r["fi_id"]);ok=False
        ids.add((r["fi_id"],r["network"]))
    print(f"social.csv: {len(soc)} LinkedIn links")
if os.path.exists("data/contract_windows.csv"):
    with open("data/contract_windows.csv",newline="",encoding="utf-8") as f:
        rd=csv.DictReader(f);cw=list(rd)
    if rd.fieldnames!=["fi_id","field","text","source_url","public_display","approved"]: print("contract_windows.csv: bad columns");ok=False
    for r in cw:
        t=r["text"]
        if inst and r["fi_id"] not in inst: print("contract_windows.csv: unknown fi_id",r["fi_id"]);ok=False
        if r["field"] not in ("core","digital","digital_business","billpay"): print("contract_windows.csv: bad field",r["fi_id"]);ok=False
        if not t.startswith("Estimated renewal window:") or "estimate" not in t[25:].lower(): print("contract_windows.csv: text must say it is an estimate",r["fi_id"]);ok=False
        if re.search(r"contract ends|renewal due",t,re.I): print("contract_windows.csv: banned wording",r["fi_id"]);ok=False
        if r["public_display"] not in ("true","false"): print("contract_windows.csv: public_display must be true/false",r["fi_id"]);ok=False
        if r["public_display"]=="true" and not re.match(r"\d{4}-\d{2}-\d{2}$",r["approved"]): print("contract_windows.csv: shown rows need an approval date",r["fi_id"]);ok=False
        if not r["source_url"].startswith("http"): print("contract_windows.csv: bad source_url",r["fi_id"]);ok=False
if os.path.exists("data/showcase.txt"):
    for ln in open("data/showcase.txt"):
        i=ln.split("#")[0].strip()
        if i and inst and i not in inst: print("showcase.txt: unknown fi_id",i);ok=False
if os.path.exists("data/strategic_priorities.csv"):
    from fi_sections import STRATEGY_TICKERS, strategy_page_ids
    with open("data/strategic_priorities.csv",newline="",encoding="utf-8") as f:
        sp=list(csv.DictReader(f))
    for ticker, fids in STRATEGY_TICKERS.items():
        for fid in fids:
            if inst and fid not in inst:
                print("STRATEGY_TICKERS: unknown fi_id",fid,"for",ticker);ok=False
    sp_pages=set(); sp_unmapped=[]
    for r in sp:
        for fid in (x.strip() for x in (r.get("fi_ids") or "").split("|") if x.strip()):
            if inst and fid not in inst:
                print("strategic_priorities.csv: unknown fi_id",fid,r.get("row_id"));ok=False
        pages=strategy_page_ids(r, inst)
        if not pages:
            print("strategic_priorities.csv: no directory page for", r.get("row_id") or r.get("ticker") or "?");ok=False
            sp_unmapped.append(r.get("row_id"))
        sp_pages.update(pages)
    print(f"strategic_priorities.csv: {len(sp)} rows on {len(sp_pages)} directory pages" + (f", {len(sp_unmapped)} unmapped" if sp_unmapped else ""))
if os.path.exists("data/fi-pinned.txt"):
    for ln in open("data/fi-pinned.txt"):
        ln=ln.strip()
        if ln and not ln.startswith("#") and not os.path.exists(ln): print("fi-pinned.txt: missing page",ln);ok=False
print(f"{linked} rows linked to institutions.json ({len(inst)} institutions)")
_bb=[r["id"] for r in d["rows"] if is_board_row(r) and (r["type"] in FI_ONLY_TYPES or r.get("fi_only"))]
if _bb: print("branch_opening / fi_only rows on the board:",_bb);ok=False
if 'value="branch_opening"' in open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"index.html")).read(): print("index.html: branch_opening must not be a board filter");ok=False
print(f"{sum(1 for r in d['rows'] if is_board_row(r))} board rows, {sum(1 for r in d['rows'] if not is_board_row(r))} fi-only rows")
# sitemap.xml must list the hand-built top-level pages (scripts/build_directory.py STATIC_PAGES)
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
try:
    from build_directory import STATIC_PAGES, SITE
    _sm=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"sitemap.xml")
    sm=open(_sm,encoding="utf-8").read() if os.path.exists(_sm) else ""
    miss=[u for u in ("/","/about.html","/fi/")+tuple(STATIC_PAGES) if f"<loc>{SITE}{u}</loc>" not in sm]
    if miss: print("sitemap.xml: missing",", ".join(miss));ok=False
    else: print(f"sitemap.xml: lists /, /about.html, /fi/{''.join(', '+u for u in STATIC_PAGES)}")
except ImportError as ex:
    print("sitemap check: cannot import build_directory:",ex);ok=False
# Unlisted bookmarkable roadmap: never in sitemap.xml, never linked from other HTML, never in STATIC_PAGES.
# Items flagged unlisted_only in data/roadmap.json must not appear on /roadmap/ or /whats-new/.
_ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_UNLISTED_PATH="/r/le4idsoyeldffb"
try:
    from build_directory import STATIC_PAGES as _SP_UNLISTED
    if any(u.startswith("/r/") or _UNLISTED_PATH in u for u in _SP_UNLISTED):
        print("STATIC_PAGES must not include unlisted /r/ paths");ok=False
except ImportError:
    pass
_sm_u=os.path.join(_ROOT,"sitemap.xml")
if os.path.exists(_sm_u) and _UNLISTED_PATH in open(_sm_u,encoding="utf-8").read():
    print("sitemap.xml must not include the unlisted roadmap path");ok=False
_self_u=os.path.abspath(os.path.join(_ROOT,"r","le4idsoyeldffb","index.html"))
_leaks=[]
for dirpath,dirnames,filenames in os.walk(_ROOT):
    dirnames[:]=[x for x in dirnames if x!=".git"]
    for fn in filenames:
        if not fn.endswith(".html"):
            continue
        path=os.path.join(dirpath,fn)
        if os.path.abspath(path)==_self_u:
            continue
        html=open(path,encoding="utf-8").read()
        if _UNLISTED_PATH in html or "le4idsoyeldffb" in html:
            _leaks.append(os.path.relpath(path,_ROOT))
if _leaks:
    print("unlisted roadmap path appears in other HTML pages:", ", ".join(_leaks));ok=False
else:
    print("unlisted roadmap: not in sitemap.xml, not linked from other HTML pages")
_rm=os.path.join(_ROOT,"data","roadmap.json")
if os.path.exists(_rm):
    _rdata=json.load(open(_rm,encoding="utf-8"))
    for it in _rdata.get("items") or []:
        if "unlisted_only" in it and it.get("unlisted_only") is not True and it.get("unlisted_only") is not False:
            print("bad unlisted_only",it.get("id"));ok=False
    _only=[it for it in _rdata.get("items") or [] if it.get("unlisted_only") is True]
    _pub_rm=os.path.join(_ROOT,"roadmap","index.html")
    _wn=os.path.join(_ROOT,"whats-new","index.html")
    _leaked_items=False
    for it in _only:
        for label,path in (("public /roadmap/",_pub_rm),("/whats-new/",_wn)):
            if not os.path.exists(path):
                continue
            html=open(path,encoding="utf-8").read()
            hits=[]
            iid=it.get("id") or ""
            name=it.get("name") or ""
            if iid and (('id="%s"' % iid) in html or ("id='%s'" % iid) in html):
                hits.append("id="+iid)
            if name and name in html:
                hits.append("name="+name)
            if hits:
                print("unlisted_only item must not appear in "+label+":", ", ".join(hits));ok=False;_leaked_items=True
    if _only and not _leaked_items:
        print("unlisted_only items: %d kept off /roadmap/ and /whats-new/" % len(_only))
# Unlisted pages (scripts/unlisted.py): live at their URLs, but noindex,nofollow, never in sitemap.xml,
# STATIC_PAGES, llms/AI index files or feeds, never in robots.txt, and never linked or named as a URL from any other file.
from unlisted import UNLISTED_PAGES, ROBOTS_META, is_unlisted
_un_err=[]
try:
    from build_directory import STATIC_PAGES as _SP2
    for u in _SP2:
        if is_unlisted(u): _un_err.append("STATIC_PAGES lists unlisted page "+u)
except ImportError:
    pass
_SKIP_DIRS={".git","scripts"}  # scripts/ holds the generators and this check, which must name the paths
_TEXT_EXT=(".html",".htm",".xml",".txt",".js",".css",".json",".md",".rss",".atom",".webmanifest",".csv")
_pages={p:os.path.join(_ROOT,p.strip("/"),"index.html") for p in UNLISTED_PAGES}
_href_re=re.compile(r"""\b(?:href|action|data-href)\s*=\s*["']([^"']*)["']""",re.I)
_href_hits=0
for dirpath,dirnames,filenames in os.walk(_ROOT):
    dirnames[:]=[x for x in dirnames if x not in _SKIP_DIRS]
    for fn in filenames:
        if not fn.lower().endswith(_TEXT_EXT): continue
        path=os.path.join(dirpath,fn); rel=os.path.relpath(path,_ROOT)
        try: txt=open(path,encoding="utf-8").read()
        except UnicodeDecodeError: continue
        if fn.lower().endswith(".css"): txt=re.sub(r"/\*.*?\*/","",txt,flags=re.S)  # section comments in CSS are not URLs
        own=next((p for p,f in _pages.items() if os.path.abspath(f)==os.path.abspath(path)),None)
        for p in UNLISTED_PAGES:
            if p==own: continue  # a page may name itself (canonical / og:url)
            if p in txt or p.rstrip("/").split("/")[-1]+"/" in txt and p.startswith("/r/"):
                _un_err.append(f"{rel} names unlisted page {p}")
        if fn.lower().endswith((".html",".htm")):
            for h in _href_re.findall(txt):
                if h.startswith(("http://","https://")) and "fisignalweekly.com" not in h: continue
                if h.startswith(("#","mailto:","data:","javascript:")) or h.endswith((".js",".css",".png",".ico",".jpg",".svg",".json")) or "?" in h and h.split("?")[0].endswith((".js",".css")): continue
                if not h.startswith(("/","http")):  # relative href: resolve against this file's directory
                    h="/"+os.path.normpath(os.path.join(os.path.relpath(dirpath,_ROOT),h)).replace(os.sep,"/").lstrip("./")
                    if h=="/.": h="/"
                if is_unlisted(h) and not (own and is_unlisted(h) and h.split("fisignalweekly.com")[-1].rstrip("/")+"/"==own):
                    _un_err.append(f"{rel} links unlisted page {h}");_href_hits+=1
for fname in ("robots.txt","sitemap.xml","llms.txt","llms-full.txt","ai.txt"):
    fp=os.path.join(_ROOT,fname)
    if not os.path.exists(fp): continue
    t=open(fp,encoding="utf-8").read()
    for p in UNLISTED_PAGES:
        if p in t or p.rstrip("/") in t: _un_err.append(f"{fname} names unlisted page {p}")
for p,f in _pages.items():
    if not os.path.exists(f): _un_err.append(f"unlisted page missing (must stay live): {p}"); continue
    h=open(f,encoding="utf-8").read()
    if ROBOTS_META not in h: _un_err.append(f"{p} missing {ROBOTS_META}")
    for m in re.finditer(r'<(?:link rel="canonical" href|meta property="og:url" content)="([^"]*)"',h):
        if not m.group(1).endswith(p): _un_err.append(f"{p} canonical/og:url points elsewhere: {m.group(1)}")
# institution profiles (data/fi-profiles/<fi_id>.json, scripts/fi_profiles.py): file name = a directory fi_id;
# records without a name, an http(s) source_url or verified: true are dropped at build time (counted here)
import fi_profiles as _FP
_pd="data/fi-profiles"
if os.path.isdir(_pd):
    _known=set(inst) if inst else None
    for _fn in sorted(os.listdir(_pd)):
        if not _fn.endswith(".json"): continue
        try: _raw=json.load(open(os.path.join(_pd,_fn),encoding="utf-8"))
        except ValueError as _ex: print("fi-profiles: bad JSON",_fn,_ex);ok=False;continue
        _c=_FP.clean_profile(_raw)
        if _c["fi_id"]!=_fn[:-5]: print("fi-profiles: fi_id must match file name",_fn);ok=False;continue
        if _known is not None and _c["fi_id"] not in _known: print("fi-profiles: no directory institution",_fn);ok=False
        _t=_raw.get("treasury") or {}
        _rawn=len(_raw.get("leadership") or [])+(1 if _t.get("head") else 0)+len(_t.get("team") or [])+len((_raw.get("earnings") or {}).get("figures") or [])
        _tr=_c["treasury"] or {}
        _n=len(_c["leadership"])+(1 if _tr.get("head") else 0)+sum(len(g["people"]) for g in _tr.get("team") or [])+len((_c["earnings"] or {}).get("figures") or [])
        print(f"fi-profiles: {_fn}: {_n} of {_rawn} records render" + (f" ({_rawn-_n} dropped: unsourced, unverified or incomplete)" if _rawn-_n else ""))
# public contact: hello@fisignalweekly.com only; no internal mail host in any tracked file (pattern split so this file passes)
import subprocess as _sp
_bad=[f for f in _sp.run(["git","grep","-l","-i","grok"+"bot","--","."],capture_output=True,text=True).stdout.split()]
if _bad: print("internal mail host found (use hello@fisignalweekly.com):",", ".join(_bad));ok=False
if _un_err:
    for x in _un_err: print("unlisted:",x)
    ok=False
else:
    print(f"unlisted pages ({', '.join(UNLISTED_PAGES)}): noindex present, not in sitemap/robots/llms/feeds, 0 links from other files")
print(len(d["rows"]),"rows","OK" if ok else "ERRORS");sys.exit(0 if ok else 1)
