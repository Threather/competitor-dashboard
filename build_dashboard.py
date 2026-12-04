"""Build the promotions dashboard from data/ci.db into docs/ (served by GitHub Pages).

    python build_promotions.py   # first, if new images were read
    python build_dashboard.py

Writes docs/index.html and docs/img/<operator>-<key>.jpg (artwork, 640px).
Only public promo artwork and derived text go into docs/ -- never the db.
"""
import html, json, re, sqlite3, sys
from datetime import date, timedelta
from pathlib import Path
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT / "docs"
IMG = OUT / "img"
TODAY = date.today()
NEW_DAYS, ENDED_DAYS, SOON_DAYS = 7, 30, 5

ORDER = ["PassApp", "Grab", "TADA", "WOWNOW", "Moove", "Limi"]
COLOR = {"PassApp": "#E0910F", "Grab": "#3FB950", "TADA": "#F2C230", "WOWNOW": "#D94F4F",
         "Moove": "#5B8DEF", "Limi": "#A78BFA"}
NOTE = {"Limi": "Sihanoukville only"}

c = sqlite3.connect(DATA / "ci.db")
c.row_factory = sqlite3.Row
latest_post = c.execute("select max(posted_date) from posts").fetchone()[0]


def esc(s):
    return html.escape(str(s)) if s not in (None, "") else ""


def fmt_date(s):
    d = date.fromisoformat(s)
    return f"{d.day} {d.strftime('%b')}" + ("" if d.year == TODAY.year else f" {d.year}")


def riel(n):
    return f"{int(n):,} riel"


def offer_line(p):
    if p["discount_pct"] and p["cap_riel"]:
        return f"{p['discount_pct']:g}% off, up to {riel(p['cap_riel'])}"
    if p["discount_pct"]:
        return f"{p['discount_pct']:g}% off"
    if p["discount_riel"]:
        return f"{riel(p['discount_riel'])} off"
    return ""


def tiers(t):
    t = (t or "").lower()
    out = [k for k, pat in (("tuk-tuk", r"tuk|tricycle|three"), ("car", r"car"), ("bike", r"bike"))
           if re.search(pat, t)]
    return out or ["all"]


def audience(a):
    a = (a or "").lower()
    return "new" if "new" in a and "existing" not in a else "all"


def save_img(p):
    row = c.execute("""select po.page_slug, ltrim(m.ext,'.') from media m join post_media pm using(sha256)
                       join posts po using(post_uid) where m.sha256=? limit 1""", (p["hero_sha256"],)).fetchone()
    if not row:
        return None
    src = DATA / "media" / row[0] / p["hero_sha256"][:2] / f"{p['hero_sha256']}.{row[1]}"
    if not src.exists():
        return None
    name = re.sub(r"[^a-z0-9]+", "-", f"{p['operator']}-{p['promo_key']}".lower()).strip("-") + ".jpg"
    dst = IMG / name
    if not dst.exists():
        im = Image.open(src).convert("RGB")
        im.thumbnail((640, 640))
        im.save(dst, quality=82)
    return f"img/{name}"


def post_link(p):
    r = c.execute("""select po.post_url from promotion_images pi join post_media pm using(sha256)
                     join posts po using(post_uid) where pi.promo_key=? and pi.operator=?
                     order by po.posted_date desc limit 1""", (p["promo_key"], p["operator"])).fetchone()
    return r[0] if r else None


def card(p, state):
    op = p["operator"]
    img = save_img(p)
    end = date.fromisoformat(p["end_date"])
    days_left = (end - TODAY).days
    if state == "ended":
        end_txt = f"Ended {fmt_date(p['end_date'])}"
    elif p["end_estimated"]:
        end_txt = f"No end date published · last posted {fmt_date(p['last_seen'])}"
    elif days_left <= SOON_DAYS:
        end_txt = f"Ends {fmt_date(p['end_date'])} · {days_left} day{'s' if days_left != 1 else ''} left"
    else:
        end_txt = f"Ends {fmt_date(p['end_date'])}"
    facts = [("Offer", offer_line(p)), ("Uses", p["uses"]), ("Days", p["days"]),
             ("Tier", p["tier"]), ("Who", p["audience"]), ("Paid by", p["funded_by"])]
    facts = "".join(f"<dt>{k}</dt><dd>{esc(v)}</dd>" for k, v in facts if v)
    partners = ""
    if p["partners"]:
        names = p["partners"].split("; ")
        partners = (f"<details><summary>{len(names)} partner locations</summary>"
                    f"<p class='partners'>{esc(', '.join(names))}</p></details>")
    link = post_link(p)
    code = p["promo_key"] if p["title"] == p["promo_key"] else p["title"]
    is_code = p["title"] == p["promo_key"]
    soon = " soon" if state == "live" and not p["end_estimated"] and days_left <= SOON_DAYS else ""
    return f"""<article class="card{soon}" data-op="{esc(op)}" data-tier="{' '.join(tiers(p['tier']))}" data-aud="{audience(p['audience'])}">
  {f'<a class="art" href="{img}" target="_blank"><img src="{img}" alt="{esc(code)} artwork" loading="lazy"></a>' if img else '<div class="art none">No artwork (video post)</div>'}
  <div class="body">
    <div class="code{' mono' if is_code else ''}">{esc(code)}</div>
    <dl>{facts}</dl>{partners}
    <div class="end">{esc(end_txt)}</div>
    {f'<a class="src" href="{esc(link)}" target="_blank" rel="noopener">Source post ↗</a>' if link else ''}
  </div>
</article>"""


promos = [dict(r) for r in c.execute("select * from promotions")]
live = [p for p in promos if p["end_date"] >= TODAY.isoformat()]
ended = [p for p in promos if (TODAY - timedelta(days=ENDED_DAYS)).isoformat() <= p["end_date"] < TODAY.isoformat()]
new_cut = (TODAY - timedelta(days=NEW_DAYS)).isoformat()
ops = [o for o in ORDER if any(p["operator"] == o for p in promos)]

IMG.mkdir(parents=True, exist_ok=True)


def columns(items, state):
    cols = []
    for o in ops:
        mine = sorted([p for p in items if p["operator"] == o],
                      key=lambda p: (p["end_estimated"], p["end_date"]) if state == "live" else p["end_date"],
                      reverse=state == "ended")
        body = "".join(card(p, state) for p in mine) or '<p class="empty">Nothing running</p>'
        sub = f'<span class="sub">{NOTE[o]}</span>' if o in NOTE else ""
        cols.append(f"""<section class="col" data-op="{o}"><h3><i style="background:{COLOR[o]}"></i>{o}
<span class="n">{len(mine)}</span>{sub}</h3>{body}</section>""")
    return "".join(cols)


# New this week: promotions first seen in the window, plus launches and driver moves
new_rows = []
for p in promos:
    if p["first_seen"] >= new_cut:
        new_rows.append((p["first_seen"], p["operator"], "Promotion",
                         f"{p['promo_key'] if p['title'] == p['promo_key'] else p['title']} — {offer_line(p) or p['summary'] or ''}"))
for r in c.execute("""select po.posted_date d, p.competitor op, r.category cat, r.notes n
                      from image_reads r join post_media pm using(sha256) join posts po using(post_uid)
                      join pages p using(page_slug)
                      where po.posted_date >= ? and r.category in ('ride other','driver')
                        and (r.notes like 'LAUNCH%' or r.notes like 'RECRUITMENT%' or r.notes like 'DRIVER COST%'
                             or r.notes like 'PAID TASK%' or r.notes like 'PRICE%')
                      group by po.post_uid""", (new_cut,)):
    kind = "Driver" if r["cat"] == "driver" else "Launch"
    new_rows.append((r["d"], r["op"], kind, re.sub(r"^[A-Z ]+:\s*", "", r["n"])))
new_rows.sort(key=lambda x: (x[0], ORDER.index(x[1]) if x[1] in ORDER else 9), reverse=True)
new_html = "".join(f"""<li data-op="{esc(o)}"><span class="d">{fmt_date(d)}</span>
<span class="op"><i style="background:{COLOR.get(o, '#71717a')}"></i>{esc(o)}</span>
<span class="k">{esc(k)}</span><span class="t">{esc(t)}</span></li>""" for d, o, k, t in new_rows) \
    or '<li class="empty">Nothing new in the last 7 days.</li>'

chips = "".join(f'<button class="chip on" data-op="{o}"><i style="background:{COLOR[o]}"></i>{o}</button>' for o in ops)
counts = {o: sum(1 for p in live if p["operator"] == o) for o in ops}
est = sum(1 for p in live if p["end_estimated"])

page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Ride-hailing promotions</title>
<style>
:root{{--bg:#09090b;--card:#111114;--line:#27272a;--mut:#a1a1aa;--dim:#71717a;--fg:#fafafa}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}}
.wrap{{max-width:1500px;margin:0 auto;padding:28px 24px 60px}}
header h1{{font-size:22px;font-weight:600;margin:0}}
header p{{color:var(--mut);margin:4px 0 0}}
.bar{{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:20px 0 8px;padding:12px;border:1px solid var(--line);border-radius:8px}}
.bar .lbl{{color:var(--dim);font-size:12px;margin:0 4px 0 8px}}
.chip,.seg{{background:transparent;color:var(--mut);border:1px solid var(--line);border-radius:6px;padding:5px 10px;font:inherit;font-size:13px;cursor:pointer;display:inline-flex;align-items:center;gap:6px}}
.chip.on,.seg.on{{color:var(--fg);border-color:#52525b;background:#18181b}}
i{{width:8px;height:8px;border-radius:50%;display:inline-block;flex:none}}
h2{{font-size:16px;font-weight:600;margin:32px 0 4px}}
.lead{{color:var(--mut);margin:0 0 14px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:14px;align-items:start}}
.col h3{{font-size:14px;font-weight:600;margin:0 0 10px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}}
.col h3 .n{{color:var(--dim);font-weight:400}}
.col h3 .sub{{color:var(--dim);font-weight:400;font-size:12px;width:100%}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:8px;overflow:hidden;margin-bottom:12px}}
.card.soon{{border-color:#713f12}}
.art img{{width:100%;display:block;aspect-ratio:1/1;object-fit:cover;background:#18181b}}
.art.none{{aspect-ratio:3/1;display:flex;align-items:center;justify-content:center;color:var(--dim);font-size:12px;background:#18181b}}
.body{{padding:12px 14px 14px}}
.code{{font-size:15px;font-weight:600;margin-bottom:8px}}
.code.mono{{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;letter-spacing:0}}
dl{{display:grid;grid-template-columns:auto 1fr;gap:3px 10px;margin:0;font-size:13px}}
dt{{color:var(--dim)}} dd{{margin:0;color:#e4e4e7}}
details{{margin-top:8px;font-size:13px}} summary{{color:var(--mut);cursor:pointer}}
.partners{{color:var(--mut);margin:6px 0 0}}
.end{{margin-top:10px;font-size:12px;color:var(--mut)}}
.soon .end{{color:#fbbf24}}
.src{{display:inline-block;margin-top:6px;font-size:12px;color:var(--dim);text-decoration:none}}
.src:hover{{color:var(--fg)}}
.empty{{color:var(--dim);font-size:13px;border:1px dashed var(--line);border-radius:8px;padding:14px;margin:0}}
ul.feed{{list-style:none;margin:0;padding:0;border:1px solid var(--line);border-radius:8px}}
ul.feed li{{display:grid;grid-template-columns:64px 100px 80px 1fr;gap:12px;padding:10px 14px;border-top:1px solid var(--line);font-size:13px}}
ul.feed li:first-child{{border-top:0}}
ul.feed .d,ul.feed .k{{color:var(--dim)}} ul.feed .op{{display:flex;align-items:center;gap:6px}}
.ended .card{{opacity:.6}}
footer{{color:var(--dim);font-size:12px;margin-top:40px;border-top:1px solid var(--line);padding-top:14px}}
@media (max-width:700px){{ul.feed li{{grid-template-columns:56px 1fr;}} ul.feed .k{{display:none}} ul.feed .t{{grid-column:1/-1}}}}
</style></head><body><div class="wrap">
<header><h1>Ride-hailing promotions</h1>
<p>Updated {TODAY.day} {TODAY.strftime('%B %Y')} · latest post collected {fmt_date(latest_post)} · Facebook pages of {len(ops)} operators, read from each post's artwork</p></header>

<div class="bar"><span class="lbl">Operator</span>{chips}
<span class="lbl">Tier</span><button class="seg on" data-tier="all">All</button><button class="seg" data-tier="tuk-tuk">Tuk-tuk</button><button class="seg" data-tier="car">Car</button><button class="seg" data-tier="bike">Bike</button>
<span class="lbl">Riders</span><button class="seg on" data-aud="all">All</button><button class="seg" data-aud="new">New riders only</button></div>

<h2>Running now</h2>
<p class="lead">{len(live)} promotions still valid today. {', '.join(f'{o} {counts[o]}' for o in ops)}.
Where an operator printed no end date ({est} of {len(live)}), it stays listed for 30 days after it was last posted.</p>
<div class="grid live">{columns(live, "live")}</div>

<h2>New in the last 7 days</h2>
<p class="lead">Promotions first posted since {fmt_date(new_cut)}, plus service launches and driver-side moves.</p>
<ul class="feed">{new_html}</ul>

<h2>Ended in the last 30 days</h2>
<p class="lead">Check whether each one was replaced. A code that ends with no successor is a gap.</p>
<div class="grid ended">{columns(ended, "ended")}</div>

<footer>Source: public Facebook posts. Discounts, caps and dates are as printed on each post's artwork; "no end date published" means the operator did not state one. Organic posts only — paid ads, Telegram and in-app offers are not covered.</footer>
</div>
<script>
const st={{ops:new Set({json.dumps(ops)}),tier:'all',aud:'all'}};
function apply(){{
  document.querySelectorAll('[data-op]').forEach(el=>{{
    if(el.classList.contains('chip'))return;
    let show=st.ops.has(el.dataset.op);
    if(show&&el.classList.contains('card')){{
      const t=el.dataset.tier.split(' ');
      if(st.tier!=='all'&&!t.includes(st.tier)&&!t.includes('all'))show=false;
      if(st.aud==='new'&&el.dataset.aud!=='new')show=false;
    }}
    el.style.display=show?'':'none';
  }});
}}
document.querySelectorAll('.chip').forEach(b=>b.onclick=()=>{{
  const o=b.dataset.op; st.ops.has(o)?st.ops.delete(o):st.ops.add(o); b.classList.toggle('on'); apply();}});
document.querySelectorAll('.seg').forEach(b=>b.onclick=()=>{{
  const k=b.dataset.tier?'tier':'aud';
  document.querySelectorAll(`.seg[data-${{k}}]`).forEach(x=>x.classList.remove('on'));
  b.classList.add('on'); st[k]=b.dataset[k]; apply();}});
</script>
</body></html>"""

(OUT / "index.html").write_text(page, encoding="utf-8")
(OUT / ".nojekyll").write_text("")
print(f"wrote docs/index.html  live {len(live)}  new {len(new_rows)}  ended {len(ended)}  "
      f"images {len(list(IMG.glob('*.jpg')))}")
