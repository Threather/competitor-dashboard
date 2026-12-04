"""Build the promotions dashboard from data/ci.db into docs/ (served by GitHub Pages).

    python build_promotions.py   # first, if new images were read
    python build_dashboard.py

Writes docs/index.html (text only) plus docs/logo.png (PassApp logo, kept in the repo). Only derived text goes into docs/ -- never the db.
Minimal layout: tuk-tuk strip -> running now (cards) -> ended without a replacement.
"""
import html, json, re, sqlite3, sys
from datetime import date, timedelta
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT / "docs"
TODAY = date.today()
from datetime import datetime
BUILD = datetime.now().strftime("%Y%m%d%H%M%S")
NEW_DAYS, ENDED_DAYS, SOON_DAYS, ONE_OFF_DAYS = 7, 30, 5, 7

ORDER = ["PassApp", "Grab", "TADA", "WOWNOW", "Moove", "Limi"]
COLOR = {"PassApp": "#E0910F", "Grab": "#3FB950", "TADA": "#F2C230", "WOWNOW": "#D94F4F",
         "Moove": "#5B8DEF", "Limi": "#A78BFA"}
NOTE = {"Limi": "Sihanoukville only"}
LOGO = {"PassApp": "logo-passapp.png", "Grab": "logo-grab.png", "TADA": "logo-tada.png",
        "WOWNOW": "logo-wownow.png", "Moove": "logo-moove.png"}   # files in docs/


def dot(o):
    if o in LOGO:
        return f'<img class="lg" src="{LOGO[o]}" alt="">'
    return f'<i style="background:{COLOR.get(o, "#85858e")}"></i>'
DRAWS = {"RIDEWIN", "LUCKY", "TADAWIN2", "XANADU"}
PAID = {"MOVE-PACK": "$0.99 a month for 20 coupons"}   # bought, not a discount code

c = sqlite3.connect(DATA / "ci.db")
c.row_factory = sqlite3.Row
latest_post = c.execute("select max(posted_date) from posts").fetchone()[0]


def esc(s):
    return html.escape(str(s)) if s not in (None, "") else ""


def fmt_date(s):
    d = date.fromisoformat(s)
    return f"{d.day} {d.strftime('%b')}" + ("" if d.year == TODAY.year else f" {d.year}")


def num(n):
    return f"{int(n):,}"


def label(p):
    return p["promo_key"] if p["title"] == p["promo_key"] else p["title"]


def offer_line(p):
    if p["promo_key"] in PAID:
        return PAID[p["promo_key"]]
    if p["promo_key"] in DRAWS:
        return "Prize draw"
    if p["discount_pct"] and p["cap_riel"]:
        return f"{p['discount_pct']:g}% off · max {num(p['cap_riel'])}"
    if p["discount_pct"]:
        return f"{p['discount_pct']:g}% off"
    if p["discount_riel"]:
        return f"{num(p['discount_riel'])} riel off"
    return "Terms not published"


def tiers(t):
    t = (t or "").lower()
    out = [k for k, pat in (("tuk-tuk", r"tuk|tricycle|three"), ("car", r"car"), ("bike", r"bike"))
           if re.search(pat, t)]
    return out or ["all"]


def audience(a):
    a = (a or "").lower()
    return "new" if "new" in a and "existing" not in a else "all"


def uses_n(u):
    m = re.match(r"\s*(\d+)", u or "")
    return int(m.group(1)) if m else None


def period(u):
    u = (u or "").lower()
    return "/wk" if "week" in u else "/mo" if "month" in u else ""


def rider_value(p):
    """(total riel, short sum) or None when the cap or use count is not published."""
    if p["discount_riel"] and not p["discount_pct"] and not p["uses"]:
        return p["discount_riel"], "one-off"          # lump sum, e.g. a sign-up bundle
    per = p["cap_riel"] or (p["discount_riel"] if not p["discount_pct"] else None)
    n = uses_n(p["uses"])
    if not per or not n:
        return None
    return per * n, f"{num(per)} × {n}{period(p['uses'])}"


def post_link(p):
    r = c.execute("""select po.post_url from promotion_images pi join post_media pm using(sha256)
                     join posts po using(post_uid) where pi.promo_key=? and pi.operator=?
                     order by po.posted_date desc limit 1""", (p["promo_key"], p["operator"])).fetchone()
    return r[0] if r else None


promos = [dict(r) for r in c.execute("select * from promotions")]
live = [p for p in promos if p["end_date"] >= TODAY.isoformat()]
ended = [p for p in promos if (TODAY - timedelta(days=ENDED_DAYS)).isoformat() <= p["end_date"] < TODAY.isoformat()]
new_cut = (TODAY - timedelta(days=NEW_DAYS)).isoformat()
ops = [o for o in ORDER if any(p["operator"] == o for p in promos)]


def successor(p):
    days = (date.fromisoformat(p["end_date"]) - date.fromisoformat(p["start_date"])).days
    if days <= ONE_OFF_DAYS and p["promo_key"] not in DRAWS:
        return "oneoff", None
    mine = set(tiers(p["tier"]))
    sponsored = lambda x: bool(x["funded_by"] or x["partners"])
    cands = [q for q in live
             if q["operator"] == p["operator"] and q["promo_key"] != p["promo_key"]
             and q["first_seen"] >= p["first_seen"]
             and (mine & set(tiers(q["tier"])) or "all" in mine or "all" in tiers(q["tier"]))
             and (q["promo_key"] in DRAWS) == (p["promo_key"] in DRAWS)
             and audience(q["audience"]) == audience(p["audience"])
             and sponsored(q) == sponsored(p)]
    if cands:
        end = date.fromisoformat(p["end_date"])
        return "replaced", min(cands, key=lambda q: abs((date.fromisoformat(q["first_seen"]) - end).days))
    return "gap", None


# ---------- strip ----------
def strip_candidates(o, aud):
    return [p for p in live
            if p["operator"] == o and ({"tuk-tuk", "all"} & set(tiers(p["tier"])))
            and p["promo_key"] not in DRAWS and p["promo_key"] not in PAID
            and not (p["funded_by"] or p["partners"]) and audience(p["audience"]) == aud
            and not is_event(p)]


def is_event(p):
    """Short event codes (a week or less, printed end date) are left out of the monthly strip."""
    if p["end_estimated"]:
        return False
    return (date.fromisoformat(p["end_date"]) - date.fromisoformat(p["start_date"])).days <= ONE_OFF_DAYS


def monthly(p):
    """Most one rider can save with this code in a month: (riel, sum as text) or None.
    Weekly limits are multiplied by 4 weeks and the sum says so."""
    per = p["cap_riel"] or (p["discount_riel"] if not p["discount_pct"] else None)
    n = uses_n(p["uses"])
    if not per or not n:
        return None
    u = (p["uses"] or "").lower()
    if "week" in u:
        return per * n * 4, f"{num(per)} × {n} a week × 4 weeks"
    return per * n, f"{num(per)} × {n} uses"


strip_cells, no_code, no_cap = [], [], []
for o in ops:
    cands = strip_candidates(o, "all")
    scored = [(monthly(p), p) for p in cands]
    known = sorted([x for x in scored if x[0]], key=lambda x: x[0][0], reverse=True)
    if known:
        (val, how), p = known[0]
        strip_cells.append(
            f'<div class="cell" data-op="{o}"><div class="ch">{dot(o)}{o}</div>'
            f'<div class="big">{num(val)}<small> riel</small></div>'
            f'<div class="how">{esc(label(p))} · {esc(how)}</div></div>')
    elif cands:
        no_cap.append(f"{o} ({label(cands[0])}, {offer_line(cands[0]).lower()})")
    else:
        no_code.append(o)
strip_note = " · ".join(x for x in (
    no_code and f"No standing tuk-tuk code: {', '.join(no_code)}",
    no_cap and f"Cap not printed: {', '.join(no_cap)}",
    "Event codes of a week or less are left out") if x)


# ---------- cards ----------
def card(p):
    tag = '<span class="tag new">New</span>' if p["first_seen"] >= new_cut else ""
    if p["start_date"] and p["start_date"] < p["first_seen"]:
        when = f"<small>since</small><br>{fmt_date(p['start_date'])}"   # printed start, before our first post
    else:
        when = fmt_date(p["first_seen"])
    tt = tiers(p["tier"])
    tier_txt = " · ".join(f'<span class="{"tt" if t == "tuk-tuk" else ""}">{"all" if t == "all" else t}</span>' for t in tt)
    link = post_link(p)
    is_code = p["title"] == p["promo_key"] and p["promo_key"] not in PAID
    name = esc(label(p)) if p["promo_key"] not in PAID else ""
    if name and not is_code:
        name = f'<span class="nm">{name}</span>'
    elif name and link:
        name = f'<a class="code" href="{esc(link)}" target="_blank" rel="noopener">{name}</a>'
    elif name:
        name = f'<span class="code">{name}</span>'
    end = f'Ends {fmt_date(p["end_date"])}' if not p["end_estimated"] else ""
    more = [x for x in (p["uses"] and f"Uses: {p['uses']}", p["days"] and f"Days: {p['days']}",
                        p["audience"] and f"For: {p['audience']}",
                        p["end_estimated"] and f"No end date printed · last posted {fmt_date(p['last_seen'])}") if x]
    if p["partners"]:
        more.append("Partners: " + p["partners"].replace("; ", ", "))
    det = f'<details><summary></summary><p>{"<br>".join(esc(m) for m in more)}</p></details>' if more else ""
    return f"""<article class="card" data-op="{p['operator']}" data-tier="{' '.join(tt)}">
<div class="dt">{when}</div><div class="bd">
<div class="val">{esc(offer_line(p))}{tag}</div>
<div class="meta">{name}{' · ' if name else ''}{tier_txt}{f' · {end}' if end else ''}{det}</div></div></article>"""


def columns(items):
    cols = []
    for o in ops:
        mine = sorted([p for p in items if p["operator"] == o],               # newest first, by the date shown
                      key=lambda p: min(p["start_date"] or p["first_seen"], p["first_seen"]), reverse=True)
        body = f'<div class="list">{"".join(card(p) for p in mine)}</div>' if mine else '<p class="empty">Nothing running</p>'
        sub = f' <span class="sub">{NOTE[o]}</span>' if o in NOTE else ""
        cols.append(f'<section class="col" data-op="{o}"><h3>{dot(o)}{o}'
                    f'<span class="n">{len(mine)}</span>{sub}</h3>{body}</section>')
    return "".join(cols)


# ---------- ended without a replacement ----------
res = [(p, *successor(p)) for p in ended]
gaps = sorted([p for p, k, _ in res if k == "gap"], key=lambda p: (ORDER.index(p["operator"]), p["end_date"]))
others = len(ended) - len(gaps)
gap_rows = "".join(f'<li data-op="{p["operator"]}"><span class="op">{dot(p["operator"])}{p["operator"]}</span>'
                   f'<span class="code">{esc(label(p))}</span><span class="o"></span>'
                   f'<span class="d">Ended {fmt_date(p["end_date"])}</span></li>' for p in gaps) \
    or '<li class="empty">Every code that ended has been replaced.</li>'

chips = "".join(f'<button class="chip on" data-op="{o}">{dot(o)}{o}</button>' for o in ops)
tabs = "".join(f'<button class="tab{" on" if o == ops[0] else ""}" data-op="{o}">{o}</button>' for o in ops)
assumed = sum(1 for p in live if p["end_estimated"])

page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Ride-hailing promotions</title>
<link rel="icon" href="logo-passapp.png">
<style>
:root{{--bg:#09090b;--card:#0f0f12;--line:#232327;--mut:#b4b4bc;--dim:#85858e;--fg:#fafafa;--pa:#E0910F}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}}
.wrap{{max-width:1400px;margin:0 auto;padding:40px 28px 72px}}
h1{{font-size:20px;font-weight:600;margin:0}}
.brand{{display:flex;align-items:center;gap:14px}} .brand img{{border-radius:10px;flex:none}}
.upd{{color:var(--dim);font-size:13px;margin:2px 0 0}}
h2{{font-size:13px;font-weight:500;color:var(--dim);margin:44px 0 12px}}
i{{width:7px;height:7px;border-radius:50%;display:inline-block;flex:none}}
.lg{{width:16px;height:16px;border-radius:4px;flex:none;display:inline-block}}
.sub{{color:var(--dim);font-weight:400;font-size:12px}}
.strip{{display:grid;width:max-content;max-width:100%;border:1px solid var(--line);border-radius:8px}}
.cell{{padding:16px 18px;border-left:1px solid var(--line)}}
.cell:first-child{{border-left:0}}
.ch{{display:flex;align-items:center;gap:8px;font-size:13px;color:var(--mut)}}
.big{{font-size:26px;font-weight:600;margin:6px 0 2px;letter-spacing:-.01em}}
.big small{{font-size:13px;font-weight:400;color:var(--dim)}}
.np{{font-size:15px;font-weight:500;color:var(--dim)}}
.snote{{color:var(--dim);font-size:12px;margin:10px 0 0}}
.how,.nr{{font-size:12px;color:var(--dim)}}
.nr{{margin-top:6px}}
.cell[data-op="PassApp"] .big{{color:var(--pa)}}
.hrow{{display:flex;align-items:flex-end;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:44px 0 12px}} .hrow h2{{margin:0}}
.bar{{display:flex;gap:2px;align-items:center}}
.chip,.seg,.tab{{background:transparent;color:var(--dim);border:1px solid transparent;border-radius:6px;padding:0 10px;min-height:34px;font:inherit;font-size:13px;cursor:pointer;display:inline-flex;align-items:center;gap:6px}}
.chip.on,.seg.on,.tab.on{{color:var(--fg);border-color:var(--line);background:#161619}}
.sep{{width:1px;height:20px;background:var(--line);margin:0 6px}}
.tabs{{display:none}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:20px;align-items:start}}
.col h3{{font-size:13px;font-weight:500;color:var(--mut);margin:0 0 10px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}}
.col h3 .n{{color:var(--dim)}}
.list{{border:1px solid var(--line);border-radius:8px;background:var(--card)}}
.card{{padding:10px 14px;border-top:1px solid var(--line);display:grid;grid-template-columns:1fr}}
.dt{{display:none;font-size:12px;color:var(--dim);line-height:1.3;padding-top:2px}} .dt small{{font-size:10px}}
body.dates .card{{grid-template-columns:44px 1fr;column-gap:10px}} body.dates .dt{{display:block;border-right:1px solid var(--line)}}
.dtog{{background:transparent;color:var(--dim);border:1px solid var(--line);border-radius:6px;padding:0 10px;min-height:30px;font:inherit;font-size:12px;cursor:pointer}} .dtog.on{{color:var(--fg);background:#161619}} .card:first-child{{border-top:0}}
.val{{font-size:14px;font-weight:600;display:flex;justify-content:space-between;gap:8px;align-items:baseline}}
.meta,.det,.end{{font-size:12px;color:var(--dim);margin-top:2px}}
.code{{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;color:var(--mut)}}
.tt{{color:var(--pa)}}
.src{{color:var(--dim);text-decoration:none}} .src:hover{{color:var(--fg)}}
.tag{{font-size:11px;font-weight:500;white-space:nowrap}}
.tag.new{{color:#86efac;font-size:12px;font-weight:500}}
details{{display:inline;font-size:12px;color:var(--dim)}} summary{{display:inline;cursor:pointer;list-style:none;margin-left:6px}} summary::-webkit-details-marker{{display:none}} summary::after{{content:"···";letter-spacing:1px}} details[open] p{{display:block}} details p{{margin:6px 0 0;line-height:1.6}}
.nm{{color:var(--mut)}} a.code{{text-decoration:none}} a.code:hover{{color:var(--fg)}}
.empty{{color:var(--dim);font-size:13px;margin:0;padding:4px 0}}
ul.gaps{{list-style:none;margin:0;padding:0;border-top:1px solid var(--line)}}
ul.gaps li{{display:grid;grid-template-columns:110px 160px 1fr auto;gap:12px;padding:10px 0;border-bottom:1px solid var(--line);font-size:13px}}
ul.gaps .op{{display:flex;align-items:center;gap:8px;color:var(--mut)}} ul.gaps .o,ul.gaps .d{{color:var(--dim)}}
.note{{color:var(--dim);font-size:12px;margin:10px 0 0}}
.toast{{position:fixed;left:50%;bottom:24px;transform:translate(-50%,20px);opacity:0;pointer-events:none;transition:all .25s;display:flex;align-items:center;gap:14px;background:#18181b;border:1px solid #3f3f46;border-radius:8px;padding:10px 12px 10px 16px;font-size:13px;box-shadow:0 8px 24px rgba(0,0,0,.5);z-index:20}}
.toast.show{{opacity:1;transform:translate(-50%,0);pointer-events:auto}}
.toast button{{background:var(--fg);color:#09090b;border:0;border-radius:6px;padding:6px 12px;font:inherit;font-size:13px;font-weight:500;cursor:pointer}}
footer{{color:var(--dim);font-size:12px;margin-top:56px}}
@media (max-width:900px){{.strip{{grid-template-columns:repeat(3,1fr)}} .cell:nth-child(4){{border-left:0}} .cell:nth-child(n+4){{border-top:1px solid var(--line)}}}}
@media (max-width:700px){{
  .wrap{{padding:24px 16px 56px}}
  .strip{{grid-template-columns:1fr 1fr}} .cell{{border-left:0;border-top:1px solid var(--line)}}
  .cell:nth-child(-n+2){{border-top:0}} .cell:nth-child(even){{border-left:1px solid var(--line)}}
  .big{{font-size:22px}}
  .bar .chip,.bar .sep.op{{display:none}}
  .chip,.seg,.tab{{min-height:40px}}
  .tabs{{display:flex;overflow-x:auto;gap:4px;margin:0 0 12px}} .tab{{flex:none}}
  .grid{{display:block}} body.m .grid .col:not(.act){{display:none}} body.m .col h3{{display:none}}
  ul.gaps li{{grid-template-columns:1fr auto}} ul.gaps .o{{grid-column:1/-1}}
}}
</style></head><body><div class="wrap">
<div class="brand"><img src="logo-passapp.png" alt="PassApp" width="40" height="40"><div><h1>Ride-hailing promotions</h1>
<p class="upd">Updated {TODAY.day} {TODAY.strftime('%b %Y')} · posts collected to {fmt_date(latest_post)}</p></div></div>

<h2>Tuk-tuk · the most one code saves a rider in a month</h2>
<div class="strip" style="grid-template-columns:repeat({len(strip_cells)},minmax(0,260px))">{"".join(strip_cells)}</div>
<p class="snote">{esc(strip_note)}</p>

<button class="dtog" id="dtog" style="margin-top:40px">Show post dates</button>
<div class="hrow" style="margin-top:14px"><h2>Running now · {len(live)}</h2>
<div class="bar"><button class="seg on" data-tier="all">All</button><button class="seg" data-tier="tuk-tuk">Tuk-tuk</button><button class="seg" data-tier="car">Car</button><button class="seg" data-tier="bike">Bike</button></div></div>
<div class="tabs">{tabs}</div>
<div class="grid">{columns(live)}</div>

<h2>Ended, not replaced</h2>
<ul class="gaps">{gap_rows}</ul>

<footer>Facebook posts, terms as printed. Value = cap × uses. Post date is the first post since 1 Nov, when collection of the artwork began. Codes with no printed end date stay listed 30 days after their last post.</footer>
</div>
<div id="upd" class="toast"><span>New update available</span><button onclick="location.href=location.pathname+'?v='+latest">Refresh</button></div>
<script>
const st={{ops:new Set({json.dumps(ops)}),tier:'all',tab:{json.dumps(ops[0])}}};
const mq=matchMedia('(max-width:700px)');
function apply(){{
  const m=mq.matches; document.body.classList.toggle('m',m);
  document.querySelectorAll('.col').forEach(col=>{{
    col.classList.toggle('act',col.dataset.op===st.tab);
    col.style.display=(!m&&!st.ops.has(col.dataset.op))?'none':'';}});
  document.querySelectorAll('.card').forEach(el=>{{
    const t=el.dataset.tier.split(' ');
    el.style.display=(st.tier==='all'||t.includes(st.tier)||t.includes('all'))?'':'none';}});
  document.querySelectorAll('ul.gaps li[data-op]').forEach(el=>{{
    el.style.display=(m||st.ops.has(el.dataset.op))?'':'none';}});
}}
document.querySelectorAll('.seg').forEach(b=>b.onclick=()=>{{
  document.querySelectorAll('.seg').forEach(x=>x.classList.remove('on')); b.classList.add('on'); st.tier=b.dataset.tier; apply();}});
document.querySelectorAll('.tab').forEach(b=>b.onclick=()=>{{
  st.tab=b.dataset.op; document.querySelectorAll('.tab').forEach(x=>x.classList.toggle('on',x.dataset.op===st.tab)); apply();}});
document.getElementById('dtog').onclick=e=>{{const on=document.body.classList.toggle('dates');
  e.target.classList.toggle('on',on); e.target.textContent=on?'Hide post dates':'Show post dates';}};
mq.addEventListener('change',apply); apply();
const BUILD={json.dumps(BUILD)}; let latest=BUILD;
async function checkUpdate(){{
  try{{const r=await fetch('version.json?t='+Date.now(),{{cache:'no-store'}});
    const v=await r.json(); if(v.build&&v.build!==BUILD){{latest=v.build;document.getElementById('upd').classList.add('show');}}}}catch(e){{}}
}}
setInterval(checkUpdate,5*60*1000);
document.addEventListener('visibilitychange',()=>{{if(!document.hidden)checkUpdate();}});
</script>
</body></html>"""

(OUT / "index.html").write_text(page, encoding="utf-8")
(OUT / ".nojekyll").write_text("")
(OUT / "version.json").write_text(json.dumps({"build": BUILD}))
print(f"wrote docs/index.html  live {len(live)} ({assumed} no end date)  ended {len(ended)} ({len(gaps)} no replacement)")
