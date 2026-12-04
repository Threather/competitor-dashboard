"""Build the promotions dashboard from data/ci.db into docs/ (served by GitHub Pages).

    python build_promotions.py   # first, if new images were read
    python build_dashboard.py

Writes docs/index.html (text only). Only derived text goes into docs/ -- never the db.

Layout (from the 4 Dec UX council):
  1. Tuk-tuk comparison strip: the biggest code a rider can use, per operator,
     with the sum printed (cap x uses). Partner / sponsored codes excluded.
  2. Running now: confirmed (end date printed) vs assumed (kept 30 days after last post).
  3. Cards lead with the value; tier badges, tuk-tuk highlighted.
  4. Ended codes say "replaced by X" or "no successor".
  5. Phones: operator tabs, 40px tap targets, brighter secondary text, sticky filters.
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


def offer_line(p):
    if p["promo_key"] in DRAWS:
        return "Prize draw"
    if p["discount_pct"] and p["cap_riel"]:
        return f"{p['discount_pct']:g}% off · up to {num(p['cap_riel'])} riel"
    if p["discount_pct"]:
        return f"{p['discount_pct']:g}% off · cap not published"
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
    return "a week" if "week" in u else "a month" if "month" in u else "in total"


def rider_value(p):
    """(total riel, printed sum) or None if cap or uses not published."""
    per = p["cap_riel"] or (p["discount_riel"] if not p["discount_pct"] else None)
    n = uses_n(p["uses"])
    if not per or not n:
        return None
    return per * n, f"{num(per)} × {n} = {num(per * n)} riel {period(p['uses'])}"


def post_link(p):
    r = c.execute("""select po.post_url from promotion_images pi join post_media pm using(sha256)
                     join posts po using(post_uid) where pi.promo_key=? and pi.operator=?
                     order by po.posted_date desc limit 1""", (p["promo_key"], p["operator"])).fetchone()
    return r[0] if r else None


def label(p):
    return p["promo_key"] if p["title"] == p["promo_key"] else p["title"]


promos = [dict(r) for r in c.execute("select * from promotions")]
live = [p for p in promos if p["end_date"] >= TODAY.isoformat()]
ended = [p for p in promos if (TODAY - timedelta(days=ENDED_DAYS)).isoformat() <= p["end_date"] < TODAY.isoformat()]
new_cut = (TODAY - timedelta(days=NEW_DAYS)).isoformat()
ops = [o for o in ORDER if any(p["operator"] == o for p in promos)]


# ---------- 4. successor for ended codes ----------
def successor(p):
    days = (date.fromisoformat(p["end_date"]) - date.fromisoformat(p["start_date"])).days
    if days <= ONE_OFF_DAYS and p["promo_key"] not in DRAWS:
        return "oneoff", "One-off event code"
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
        q = min(cands, key=lambda q: abs((date.fromisoformat(q["first_seen"]) - end).days))
        return "replaced", f"Replaced by {label(q)}"
    return "gap", "No successor"


# ---------- 3. cards ----------
def card(p, state):
    op = p["operator"]
    end = date.fromisoformat(p["end_date"])
    days_left = (end - TODAY).days
    badges = []
    if state == "live":
        if p["first_seen"] >= new_cut:
            badges.append('<span class="b new">New</span>')
        if p["end_estimated"]:
            badges.append('<span class="b est">Assumed live</span>')
            end_txt = f"No end date published · last posted {fmt_date(p['last_seen'])}"
        elif days_left <= SOON_DAYS:
            badges.append(f'<span class="b soon">Ends in {days_left} day{"s" if days_left != 1 else ""}</span>')
            end_txt = f"Ends {fmt_date(p['end_date'])}"
        else:
            end_txt = f"Ends {fmt_date(p['end_date'])}"
    else:
        kind, txt = successor(p)
        badges.append(f'<span class="b {kind}">{esc(txt)}</span>')
        end_txt = f"Ended {fmt_date(p['end_date'])}"
    tb = "".join(f'<span class="tier{" tt" if t == "tuk-tuk" else ""}">{"all tiers" if t == "all" else t}</span>'
                 for t in tiers(p["tier"]))
    val = rider_value(p)
    facts = [("Uses", p["uses"]), ("Days", p["days"]), ("Who", p["audience"]),
             ("Paid by", p["funded_by"]), ("Worth", val[1] if val else None)]
    facts = "".join(f"<dt>{k}</dt><dd>{esc(v)}</dd>" for k, v in facts if v)
    partners = ""
    if p["partners"]:
        names = p["partners"].split("; ")
        partners = (f"<details><summary>{len(names)} partner locations</summary>"
                    f"<p class='partners'>{esc(', '.join(names))}</p></details>")
    link = post_link(p)
    return f"""<article class="card" data-op="{esc(op)}" data-tier="{' '.join(tiers(p['tier']))}" data-aud="{audience(p['audience'])}">
  <div class="val">{esc(offer_line(p))}</div>
  <div class="meta"><span class="code">{esc(label(p))}</span>{tb}</div>
  {f'<dl>{facts}</dl>' if facts else ''}{partners}
  <div class="foot"><span class="end">{esc(end_txt)}</span>{''.join(badges)}</div>
  {f'<a class="src" href="{esc(link)}" target="_blank" rel="noopener">Source post ↗</a>' if link else ''}
</article>"""


def columns(items, state):
    cols = []
    for o in ops:
        mine = [p for p in items if p["operator"] == o]
        if state == "live":
            mine.sort(key=lambda p: (p["end_estimated"], p["end_date"]))
        else:
            mine.sort(key=lambda p: ({"gap": 0, "replaced": 1, "oneoff": 2}[successor(p)[0]], p["end_date"]))
        body = "".join(card(p, state) for p in mine) or \
            f'<p class="empty">{"Nothing running" if state == "live" else "Nothing ended"}</p>'
        sub = f'<span class="sub">{NOTE[o]}</span>' if o in NOTE else ""
        cols.append(f"""<section class="col" data-op="{o}"><h3><i style="background:{COLOR[o]}"></i>{o}
<span class="n">{len(mine)}</span>{sub}</h3>{body}</section>""")
    return "".join(cols)


# ---------- 1. tuk-tuk strip ----------
def best_for(o, aud):
    cands = []
    for p in live:
        if p["operator"] != o or not ({"tuk-tuk", "all"} & set(tiers(p["tier"]))) or p["promo_key"] in DRAWS:
            continue
        if p["funded_by"] or p["partners"]:   # sponsored / venue-limited codes don't count
            continue
        if audience(p["audience"]) != aud:
            continue
        cands.append(p)
    if not cands:
        return None, 0
    scored = sorted(cands, key=lambda p: (rider_value(p) or (0, ""))[0], reverse=True)
    return scored[0], len(cands)


def strip_cell(o):
    rows = []
    for aud, title in (("all", "Every rider"), ("new", "New riders")):
        p, n = best_for(o, aud)
        if not p:
            rows.append(f'<div class="sr"><span class="sl">{title}</span><span class="none">No tuk-tuk code running</span></div>')
            continue
        v = rider_value(p)
        big = f"{num(v[0])} riel" if v else "Not published"
        how = (v[1] if v else offer_line(p)) + f" · {label(p)}"
        more = f" · +{n - 1} more" if n > 1 else ""
        rows.append(f'<div class="sr"><span class="sl">{title}</span><span class="big">{big}</span>'
                    f'<span class="how">{esc(how)}{more}</span></div>')
    return (f'<div class="cell" data-op="{o}"><div class="ch"><i style="background:{COLOR[o]}"></i>{o}'
            f'{f"<span class=sub>{NOTE[o]}</span>" if o in NOTE else ""}</div>{"".join(rows)}</div>')


strip = "".join(strip_cell(o) for o in ops)

# ---------- new feed ----------
new_rows = []
for p in promos:
    if p["first_seen"] >= new_cut:
        new_rows.append((p["first_seen"], p["operator"], "Promotion", f"{label(p)} — {offer_line(p)}"))
for r in c.execute("""select po.posted_date d, p.competitor op, r.category cat, r.notes n
                      from image_reads r join post_media pm using(sha256) join posts po using(post_uid)
                      join pages p using(page_slug)
                      where po.posted_date >= ? and r.category in ('ride other','driver')
                        and (r.notes like 'LAUNCH%' or r.notes like 'RECRUITMENT%' or r.notes like 'DRIVER COST%'
                             or r.notes like 'PAID TASK%' or r.notes like 'PRICE%')
                      group by po.post_uid""", (new_cut,)):
    kind = "Driver" if r["cat"] == "driver" else "Launch"
    new_rows.append((r["d"], r["op"], kind, re.sub(r"^[A-Z ]+:\s*", "", r["n"])))
new_rows.sort(key=lambda x: (x[0], -(ORDER.index(x[1]) if x[1] in ORDER else 9)), reverse=True)
new_html = "".join(f"""<li data-op="{esc(o)}"><span class="d">{fmt_date(d)}</span>
<span class="op"><i style="background:{COLOR.get(o, '#8b8b94')}"></i>{esc(o)}</span>
<span class="k">{esc(k)}</span><span class="t">{esc(t)}</span></li>""" for d, o, k, t in new_rows) \
    or '<li class="empty">Nothing new in the last 7 days.</li>'

chips = "".join(f'<button class="chip on" data-op="{o}"><i style="background:{COLOR[o]}"></i>{o}</button>' for o in ops)
tabs = "".join(f'<button class="tab{" on" if o == ops[0] else ""}" data-op="{o}"><i style="background:{COLOR[o]}"></i>{o}'
               f'<span class="n">{sum(1 for p in live if p["operator"] == o)}</span></button>' for o in ops)
confirmed = sum(1 for p in live if not p["end_estimated"])
assumed = len(live) - confirmed
gaps = sum(1 for p in ended if successor(p)[0] == "gap")

page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Ride-hailing promotions</title>
<style>
:root{{--bg:#09090b;--card:#111114;--line:#27272a;--mut:#b4b4bc;--dim:#8b8b94;--fg:#fafafa;--pa:#E0910F}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}}
.wrap{{max-width:1500px;margin:0 auto;padding:28px 24px 60px}}
header h1{{font-size:22px;font-weight:600;margin:0}}
header p{{color:var(--mut);margin:4px 0 0}}
h2{{font-size:16px;font-weight:600;margin:34px 0 4px}}
.lead{{color:var(--mut);margin:0 0 14px;max-width:900px}}
i{{width:8px;height:8px;border-radius:50%;display:inline-block;flex:none}}
.sub{{color:var(--dim);font-weight:400;font-size:12px}}
/* strip */
.strip{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}}
.cell{{border:1px solid var(--line);border-radius:8px;padding:12px 14px;background:var(--card)}}
.cell[data-op="PassApp"]{{border-color:#5c3d08}}
.ch{{display:flex;align-items:center;gap:8px;font-weight:600;margin-bottom:8px;flex-wrap:wrap}}
.sr{{display:flex;flex-direction:column;padding:6px 0;border-top:1px solid var(--line)}}
.sr:first-of-type{{border-top:0}}
.sl{{color:var(--dim);font-size:12px}}
.big{{font-size:20px;font-weight:600;line-height:1.3}}
.how{{color:var(--mut);font-size:12px}}
.none{{color:var(--mut);font-size:13px;padding:2px 0}}
/* filters */
.bar{{position:sticky;top:0;z-index:5;display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:20px 0 0;padding:10px 12px;border:1px solid var(--line);border-radius:8px;background:rgba(9,9,11,.94);backdrop-filter:blur(6px)}}
.bar .lbl{{color:var(--dim);font-size:12px;margin:0 2px 0 8px}}
.chip,.seg,.tab{{background:transparent;color:var(--mut);border:1px solid var(--line);border-radius:6px;padding:0 12px;min-height:36px;font:inherit;font-size:13px;cursor:pointer;display:inline-flex;align-items:center;gap:6px}}
.chip.on,.seg.on,.tab.on{{color:var(--fg);border-color:#52525b;background:#1c1c20}}
.tabs{{display:none}}
.shown{{color:var(--dim);font-size:12px;margin-left:auto}}
/* columns + cards */
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:14px;align-items:start}}
.col h3{{font-size:14px;font-weight:600;margin:0 0 10px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}}
.col h3 .n{{color:var(--dim);font-weight:400}}
.col h3 .sub{{width:100%}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 14px 12px;margin-bottom:12px}}
.val{{font-size:16px;font-weight:600;line-height:1.35}}
.meta{{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:6px 0 8px}}
.code{{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:12px;color:var(--mut);margin-right:2px}}
.tier{{font-size:11px;color:var(--mut);border:1px solid var(--line);border-radius:999px;padding:1px 8px}}
.tier.tt{{color:#fde7c0;background:#3a2606;border-color:#5c3d08}}
dl{{display:grid;grid-template-columns:auto 1fr;gap:3px 10px;margin:0;font-size:13px}}
dt{{color:var(--dim)}} dd{{margin:0;color:#e4e4e7}}
details{{margin-top:8px;font-size:13px}} summary{{color:var(--mut);cursor:pointer;min-height:28px}}
.partners{{color:var(--mut);margin:6px 0 0}}
.foot{{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:10px}}
.end{{font-size:12px;color:var(--mut);margin-right:auto}}
.b{{font-size:11px;border-radius:999px;padding:1px 8px;border:1px solid var(--line);color:var(--mut)}}
.b.new{{color:#bbf7d0;border-color:#14532d;background:#0b2615}}
.b.est{{color:var(--dim);border-style:dashed}}
.b.soon{{color:#fde68a;border-color:#713f12;background:#2a1a05}}
.b.gap{{color:#fecaca;border-color:#7f1d1d;background:#2a0b0b}}
.b.replaced{{color:var(--mut)}}
.b.oneoff{{color:var(--dim)}}
.src{{display:inline-flex;align-items:center;min-height:32px;margin-top:4px;font-size:12px;color:var(--dim);text-decoration:none}}
.src:hover{{color:var(--fg)}}
.empty{{color:var(--dim);font-size:13px;border:1px dashed var(--line);border-radius:8px;padding:14px;margin:0}}
.ended .card .val,.ended .card .meta,.ended .card dl,.ended .card .end{{opacity:.6}}
ul.feed{{list-style:none;margin:0;padding:0;border:1px solid var(--line);border-radius:8px}}
ul.feed li{{display:grid;grid-template-columns:64px 100px 80px 1fr;gap:12px;padding:10px 14px;border-top:1px solid var(--line);font-size:13px}}
ul.feed li:first-child{{border-top:0}}
ul.feed .d,ul.feed .k{{color:var(--dim)}} ul.feed .op{{display:flex;align-items:center;gap:6px}}
footer{{color:var(--dim);font-size:12px;margin-top:40px;border-top:1px solid var(--line);padding-top:14px}}
/* phones: one operator at a time */
@media (max-width:700px){{
  .wrap{{padding:18px 14px 50px}}
  .strip{{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;gap:10px;padding-bottom:4px}}
  .strip .cell{{min-width:78%;scroll-snap-align:start}}
  .bar{{gap:6px}} .bar .chip,.bar .lbl.op{{display:none}}
  .chip,.seg,.tab{{min-height:40px}}
  .tabs{{display:flex;overflow-x:auto;gap:6px;margin:0 0 12px;padding-bottom:2px}}
  .tab{{flex:none}} .tab .n{{color:var(--dim)}}
  .grid{{display:block}}
  body.m .grid .col:not(.act){{display:none}}
  ul.feed li{{grid-template-columns:56px 1fr}} ul.feed .k{{display:none}} ul.feed .t{{grid-column:1/-1}}
}}
</style></head><body><div class="wrap">
<header><h1>Ride-hailing promotions</h1>
<p>Updated {TODAY.day} {TODAY.strftime('%B %Y')} · latest post collected {fmt_date(latest_post)} · Facebook pages of {len(ops)} operators, terms as printed on each post</p></header>

<h2>Tuk-tuk riders: the biggest discount each operator offers</h2>
<p class="lead">The single largest tuk-tuk code running today, worth the cap times the uses allowed, as printed. Codes do not stack, so this is the most one code gives a rider. Partner-location and sponsor-funded codes are left out. "Not published" means the operator printed no cap or no use count.</p>
<div class="strip">{strip}</div>

<div class="bar"><span class="lbl op">Operator</span>{chips}
<span class="lbl">Tier</span><button class="seg on" data-tier="all">All</button><button class="seg" data-tier="tuk-tuk">Tuk-tuk</button><button class="seg" data-tier="car">Car</button><button class="seg" data-tier="bike">Bike</button>
<span class="lbl">Who</span><button class="seg on" data-aud="all">Everyone</button><button class="seg" data-aud="new">New riders</button>
<span class="shown" id="shown"></span></div>

<h2>Running now</h2>
<p class="lead">{len(live)} promotions: <b>{confirmed} confirmed</b> with a printed end date, and <b>{assumed} assumed live</b> because the operator printed no end date. Those stay listed for 30 days after they were last posted.</p>
<div class="tabs">{tabs}</div>
<div class="grid live">{columns(live, "live")}</div>

<h2>New in the last 7 days</h2>
<p class="lead">Promotions first posted since {fmt_date(new_cut)}, plus service launches and driver-side moves.</p>
<ul class="feed">{new_html}</ul>

<h2>Ended in the last 30 days</h2>
<p class="lead">{len(ended)} ended. {gaps} have no successor: no code of the same operator and tier has started since. One-off event codes (a week or shorter) are marked as such.</p>
<div class="tabs">{tabs}</div>
<div class="grid ended">{columns(ended, "ended")}</div>

<footer>Source: public Facebook posts. Discounts, caps and dates are as printed on each post's artwork. Organic posts only — paid ads, Telegram and in-app offers are not covered.</footer>
</div>
<script>
const st={{ops:new Set({json.dumps(ops)}),tier:'all',aud:'all',tab:{json.dumps(ops[0])}}};
const mq=matchMedia('(max-width:700px)');
function apply(){{
  const mobile=mq.matches; document.body.classList.toggle('m',mobile);
  let shown=0;
  document.querySelectorAll('.col').forEach(col=>{{
    col.classList.toggle('act',col.dataset.op===st.tab);
    col.style.display=(!mobile&&!st.ops.has(col.dataset.op))?'none':'';
  }});
  document.querySelectorAll('.card').forEach(el=>{{
    const t=el.dataset.tier.split(' ');
    let show=mobile||st.ops.has(el.dataset.op);
    if(st.tier!=='all'&&!t.includes(st.tier)&&!t.includes('all'))show=false;
    if(st.aud==='new'&&el.dataset.aud!=='new')show=false;
    el.style.display=show?'':'none';
    if(show&&el.closest('.live')&&(!mobile||el.dataset.op===st.tab))shown++;
  }});
  document.querySelectorAll('.strip .cell,ul.feed li[data-op]').forEach(el=>{{
    el.style.display=(mobile||st.ops.has(el.dataset.op))?'':'none';}});
  document.getElementById('shown').textContent=shown+' running shown';
}}
document.querySelectorAll('.chip').forEach(b=>b.onclick=()=>{{
  const o=b.dataset.op; st.ops.has(o)?st.ops.delete(o):st.ops.add(o); b.classList.toggle('on'); apply();}});
document.querySelectorAll('.seg').forEach(b=>b.onclick=()=>{{
  const k=b.dataset.tier?'tier':'aud';
  document.querySelectorAll(`.seg[data-${{k}}]`).forEach(x=>x.classList.remove('on'));
  b.classList.add('on'); st[k]=b.dataset[k]; apply();}});
document.querySelectorAll('.tab').forEach(b=>b.onclick=()=>{{
  st.tab=b.dataset.op;
  document.querySelectorAll('.tab').forEach(x=>x.classList.toggle('on',x.dataset.op===st.tab)); apply();}});
mq.addEventListener('change',apply); apply();
</script>
</body></html>"""

(OUT / "index.html").write_text(page, encoding="utf-8")
(OUT / ".nojekyll").write_text("")
print(f"wrote docs/index.html  live {len(live)} ({confirmed} confirmed, {assumed} assumed)  "
      f"new {len(new_rows)}  ended {len(ended)} ({gaps} no successor)")
for o in ops:
    for aud in ("all", "new"):
        p, n = best_for(o, aud)
        v = rider_value(p) if p else None
        print(f"  {o:8} {aud:4} {label(p) if p else '-':12} {v[1] if v else ('not published' if p else 'none')}")
