"""Build the promotions dashboard from data/ci.db into docs/ (served by GitHub Pages).

    python build_promotions.py   # first, if new images were read
    python build_dashboard.py

Writes docs/index.html (text only). Only derived text goes into docs/ -- never the db.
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
NEW_DAYS, ENDED_DAYS, SOON_DAYS, ONE_OFF_DAYS = 7, 30, 5, 7

ORDER = ["PassApp", "Grab", "TADA", "WOWNOW", "Moove", "Limi"]
COLOR = {"PassApp": "#E0910F", "Grab": "#3FB950", "TADA": "#F2C230", "WOWNOW": "#D94F4F",
         "Moove": "#5B8DEF", "Limi": "#A78BFA"}
NOTE = {"Limi": "Sihanoukville only"}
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
        return f"{p['discount_pct']:g}% off, up to {num(p['cap_riel'])} riel"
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
    return "a week" if "week" in u else "a month" if "month" in u else ""


def rider_value(p):
    """(total riel, short sum) or None when the cap or use count is not published."""
    if p["discount_riel"] and not p["discount_pct"] and not p["uses"]:
        return p["discount_riel"], "one-off credit"          # lump sum, e.g. a sign-up bundle
    per = p["cap_riel"] or (p["discount_riel"] if not p["discount_pct"] else None)
    n = uses_n(p["uses"])
    if not per or not n:
        return None
    return per * n, f"{num(per)} × {n}" + (f" {period(p['uses'])}" if period(p["uses"]) else "")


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
            and not (p["funded_by"] or p["partners"]) and audience(p["audience"]) == aud]


def strip_cell(o):
    best = {}
    for aud in ("all", "new"):
        cands = sorted(strip_candidates(o, aud), key=lambda p: (rider_value(p) or (0,))[0], reverse=True)
        best[aud] = cands
    main = best["all"]
    if main:
        p = main[0]
        v = rider_value(p)
        big = f'{num(v[0])}<small> riel</small>' if v else '<span class="np">Not published</span>'
        how = f"{label(p)} · {v[1] if v else offer_line(p)}"
        if len(main) > 1:
            how += f" · also {', '.join(label(q) for q in main[1:])}"
    else:
        big, how = '<span class="np">None</span>', "No tuk-tuk code running"
    newline = ""
    if best["new"]:
        p = best["new"][0]
        v = rider_value(p)
        newline = f'<div class="nr">New riders: {f"{num(v[0])} riel" if v else offer_line(p)} · {esc(label(p))}</div>'
    sub = f' <span class="sub">{NOTE[o]}</span>' if o in NOTE else ""
    return (f'<div class="cell" data-op="{o}"><div class="ch"><i style="background:{COLOR[o]}"></i>{o}{sub}</div>'
            f'<div class="big">{big}</div><div class="how">{esc(how)}</div>{newline}</div>')


# ---------- cards ----------
def card(p):
    end = date.fromisoformat(p["end_date"])
    left = (end - TODAY).days
    if p["end_estimated"]:
        end_txt = f"No end date · last posted {fmt_date(p['last_seen'])}"
    else:
        end_txt = f"Ends {fmt_date(p['end_date'])}"
    tag = ""
    if p["first_seen"] >= new_cut:
        tag = '<span class="tag new">New</span>'
    elif not p["end_estimated"] and left <= SOON_DAYS:
        tag = f'<span class="tag soon">{left}d left</span>'
    tt = tiers(p["tier"])
    tier_txt = " · ".join(f'<span class="{"tt" if t == "tuk-tuk" else ""}">{"all tiers" if t == "all" else t}</span>' for t in tt)
    detail = " · ".join(esc(x) for x in (p["uses"] and f"{p['uses']} uses".replace("uses uses", "uses"),
                                          p["days"], p["audience"]) if x)
    extra = ""
    if p["partners"]:
        names = p["partners"].split("; ")
        extra = f"<details><summary>{len(names)} partner locations</summary><p>{esc(', '.join(names))}</p></details>"
    link = post_link(p)
    src = f' <a class="src" href="{esc(link)}" target="_blank" rel="noopener" title="Source post">↗</a>' if link else ""
    return f"""<article class="card" data-op="{p['operator']}" data-tier="{' '.join(tt)}">
<div class="val">{esc(offer_line(p))}{tag}</div>
<div class="meta"><span class="code">{esc(label(p))}</span>{src} · {tier_txt}</div>
{f'<div class="det">{detail}</div>' if detail else ''}{extra}
<div class="end">{esc(end_txt)}</div></article>"""


def columns(items):
    cols = []
    for o in ops:
        mine = sorted([p for p in items if p["operator"] == o], key=lambda p: (p["end_estimated"], p["end_date"]))
        body = "".join(card(p) for p in mine) or '<p class="empty">Nothing running</p>'
        sub = f' <span class="sub">{NOTE[o]}</span>' if o in NOTE else ""
        cols.append(f'<section class="col" data-op="{o}"><h3><i style="background:{COLOR[o]}"></i>{o}'
                    f'<span class="n">{len(mine)}</span>{sub}</h3>{body}</section>')
    return "".join(cols)


# ---------- ended without a replacement ----------
res = [(p, *successor(p)) for p in ended]
gaps = sorted([p for p, k, _ in res if k == "gap"], key=lambda p: (ORDER.index(p["operator"]), p["end_date"]))
others = len(ended) - len(gaps)
gap_rows = "".join(f'<li data-op="{p["operator"]}"><span class="op"><i style="background:{COLOR[p["operator"]]}"></i>{p["operator"]}</span>'
                   f'<span class="code">{esc(label(p))}</span><span class="o">{esc(offer_line(p))}</span>'
                   f'<span class="d">Ended {fmt_date(p["end_date"])}</span></li>' for p in gaps) \
    or '<li class="empty">Every code that ended has been replaced.</li>'

strip = "".join(strip_cell(o) for o in ops)
chips = "".join(f'<button class="chip on" data-op="{o}"><i style="background:{COLOR[o]}"></i>{o}</button>' for o in ops)
tabs = "".join(f'<button class="tab{" on" if o == ops[0] else ""}" data-op="{o}">{o}</button>' for o in ops)
assumed = sum(1 for p in live if p["end_estimated"])

page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Ride-hailing promotions</title>
<style>
:root{{--bg:#09090b;--card:#0f0f12;--line:#232327;--mut:#b4b4bc;--dim:#85858e;--fg:#fafafa;--pa:#E0910F}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}}
.wrap{{max-width:1400px;margin:0 auto;padding:40px 28px 72px}}
h1{{font-size:20px;font-weight:600;margin:0}}
.upd{{color:var(--dim);font-size:13px;margin:2px 0 0}}
h2{{font-size:13px;font-weight:500;color:var(--dim);margin:44px 0 12px}}
i{{width:7px;height:7px;border-radius:50%;display:inline-block;flex:none}}
.sub{{color:var(--dim);font-weight:400;font-size:12px}}
.strip{{display:grid;grid-template-columns:repeat(6,1fr);border:1px solid var(--line);border-radius:8px}}
.cell{{padding:16px 18px;border-left:1px solid var(--line)}}
.cell:first-child{{border-left:0}}
.ch{{display:flex;align-items:center;gap:8px;font-size:13px;color:var(--mut)}}
.big{{font-size:26px;font-weight:600;margin:6px 0 2px;letter-spacing:-.01em}}
.big small{{font-size:13px;font-weight:400;color:var(--dim)}}
.np{{font-size:15px;font-weight:500;color:var(--dim)}}
.how,.nr{{font-size:12px;color:var(--dim)}}
.nr{{margin-top:6px}}
.cell[data-op="PassApp"] .big{{color:var(--pa)}}
.bar{{position:sticky;top:0;z-index:5;display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:10px 0;background:var(--bg)}}
.chip,.seg,.tab{{background:transparent;color:var(--dim);border:1px solid transparent;border-radius:6px;padding:0 10px;min-height:34px;font:inherit;font-size:13px;cursor:pointer;display:inline-flex;align-items:center;gap:6px}}
.chip.on,.seg.on,.tab.on{{color:var(--fg);border-color:var(--line);background:#161619}}
.sep{{width:1px;height:20px;background:var(--line);margin:0 6px}}
.tabs{{display:none}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:20px;align-items:start}}
.col h3{{font-size:13px;font-weight:500;color:var(--mut);margin:0 0 10px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}}
.col h3 .n{{color:var(--dim)}}
.card{{border:1px solid var(--line);border-radius:8px;padding:12px 14px;margin-bottom:10px;background:var(--card)}}
.val{{font-size:15px;font-weight:600;display:flex;justify-content:space-between;gap:8px;align-items:baseline}}
.meta,.det,.end{{font-size:12px;color:var(--dim);margin-top:4px}}
.code{{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;color:var(--mut)}}
.tt{{color:var(--pa)}}
.src{{color:var(--dim);text-decoration:none}} .src:hover{{color:var(--fg)}}
.tag{{font-size:11px;font-weight:500;white-space:nowrap}}
.tag.new{{color:#86efac}} .tag.soon{{color:#fcd34d}}
details{{font-size:12px;color:var(--dim);margin-top:4px}} summary{{cursor:pointer}} details p{{margin:4px 0 0}}
.empty{{color:var(--dim);font-size:13px;margin:0;padding:4px 0}}
ul.gaps{{list-style:none;margin:0;padding:0;border-top:1px solid var(--line)}}
ul.gaps li{{display:grid;grid-template-columns:110px 160px 1fr auto;gap:12px;padding:10px 0;border-bottom:1px solid var(--line);font-size:13px}}
ul.gaps .op{{display:flex;align-items:center;gap:8px;color:var(--mut)}} ul.gaps .o,ul.gaps .d{{color:var(--dim)}}
.note{{color:var(--dim);font-size:12px;margin:10px 0 0}}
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
<h1>Ride-hailing promotions</h1>
<p class="upd">Updated {TODAY.day} {TODAY.strftime('%b %Y')} · posts collected to {fmt_date(latest_post)}</p>

<h2>Tuk-tuk · the most one code gives a rider (cap × uses, as printed)</h2>
<div class="strip">{strip}</div>

<h2>Running now · {len(live)} promotions · {assumed} have no printed end date and stay listed 30 days after their last post</h2>
<div class="bar">{chips}<span class="sep op"></span>
<button class="seg on" data-tier="all">All tiers</button><button class="seg" data-tier="tuk-tuk">Tuk-tuk</button><button class="seg" data-tier="car">Car</button><button class="seg" data-tier="bike">Bike</button></div>
<div class="tabs">{tabs}</div>
<div class="grid">{columns(live)}</div>

<h2>Ended in the last 30 days with no replacement</h2>
<ul class="gaps">{gap_rows}</ul>
<p class="note">{others} other codes ended and were replaced, or were one-off event codes.</p>

<footer>Source: public Facebook posts; terms as printed on each post's artwork. Organic posts only — not paid ads, Telegram or in-app offers.</footer>
</div>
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
  document.querySelectorAll('.strip .cell,ul.gaps li[data-op]').forEach(el=>{{
    el.style.display=(m||st.ops.has(el.dataset.op))?'':'none';}});
}}
document.querySelectorAll('.chip').forEach(b=>b.onclick=()=>{{
  const o=b.dataset.op; st.ops.has(o)?st.ops.delete(o):st.ops.add(o); b.classList.toggle('on'); apply();}});
document.querySelectorAll('.seg').forEach(b=>b.onclick=()=>{{
  document.querySelectorAll('.seg').forEach(x=>x.classList.remove('on')); b.classList.add('on'); st.tier=b.dataset.tier; apply();}});
document.querySelectorAll('.tab').forEach(b=>b.onclick=()=>{{
  st.tab=b.dataset.op; document.querySelectorAll('.tab').forEach(x=>x.classList.toggle('on',x.dataset.op===st.tab)); apply();}});
mq.addEventListener('change',apply); apply();
</script>
</body></html>"""

(OUT / "index.html").write_text(page, encoding="utf-8")
(OUT / ".nojekyll").write_text("")
print(f"wrote docs/index.html  live {len(live)} ({assumed} no end date)  ended {len(ended)} ({len(gaps)} no replacement)")
