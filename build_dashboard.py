"""Export the promotions dashboard data from data/ci.db to docs/data.json.

The page itself is the React app in web/ (Vite + shadcn/ui), built into docs/.
All judgement (grouping, monthly value, successors, sorting) stays here in
Python; the app only displays what this file writes.

    python build_promotions.py   # first, if new images were read
    python build_dashboard.py

Writes docs/index.html (text only) plus docs/logo.png (PassApp logo, kept in the repo). Only derived text goes into docs/ -- never the db.
Minimal layout: tuk-tuk strip -> running now (cards) -> ended without a replacement.
"""
import html, json, re, sqlite3, sys
import fare_compare
import map_data
import sticker_data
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
NOTE = {"Limi": "Sihanoukville; Phnom Penh taxi announced 27 Dec"}   # 27 Dec video: food delivery and taxi in Phnom Penh
LOGO = {"PassApp": "logo-passapp.png", "Grab": "logo-grab.png", "TADA": "logo-tada.png",
        "WOWNOW": "logo-wownow.png", "Moove": "logo-moove.png", "Limi": "logo-limi.png"}   # files in web/public/, copied to docs/ by the build


def dot(o):
    if o in LOGO:
        return f'<img class="lg" src="{LOGO[o]}" alt="">'
    return f'<i style="background:{COLOR.get(o, "#85858e")}"></i>'
DRAWS = {"MOVE-GIVEAWAY", "RIDEWIN", "LUCKY", "TADAWIN2", "XANADU"}
PAID = {"MOVE-PACK": "$0.99 a month for 20 coupons"}   # bought, not a discount code
PACK_NAME = {"MOVE-PACK": "Monthly Savings Pack"}       # the pack's own name (Moove artwork); carries the link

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


# Offers whose printed wording the plain "% off" / "riel off" line would get wrong.
OFFER_TEXT = {"PASSAPP": "Up to 15,000 riel off",                    # total, split per ride not printed
              "MOVE-TELEGRAM": "10% off tuk-tuk · 20% off car",
              "MOVE-NEWUSER": "Up to 60% off, coupon bundle",
              "COMFORTSR": "30% off · max 3,000 · Comfort, Siem Reap only",
              "2AIRPORT": "$2 off",
              "KTI20": "20% off · max 8,000 · Standard, Economy",
              "KTI50": "50% off · max 8,000 · Standard XL, Comfort",
              "WING-BOX": "Up to 50% off, by chance",
              "LIMI-YEAREND": "Up to 50% off · tuk-tuk max 3,000 · car max 4,000",
              "ECO2SR": "50% off · max 5,000 · Eco-Friendly, Siem Reap only",
              "GOGREEN": "40% off · max 4,000 · Eco-Friendly only",
              "SAFERIDE": "50% off · max 3,000 · Comfort only",
              "ORIENTAL": "8,000 riel off · fares from 12,000",
              "FLYTADA": "$3 off",
              "WOWDAY11": "Up to 60% off · max 2,500",
              "LIMI-NEWUSER": "Up to 32,000 riel off",
              "LIMI-UMALL": "Free rides",
              "LIMI-STARBUCKS": "Free or half-price drink",
              "TADA-CAPS": "Free cap, 50 to win"}
# Conditions printed on the post that the fields cannot hold (22 Dec audit). Shown under "···".
EXTRA = {
    "ORIENTAL": ["6 rides and 5 food orders per person"],
    "SMARTVIP-GRAB": ["Costs SmartVIP points; membership needs a $6 top-up a month", "Works on food or rides"],
    "GRABXABA": ["One use in total across rides, food, delivery and mart", "Also enters a $2,500 draw"],
    "SAFERIDE": ["Hours from the latest post, 28 Nov (14 Nov post said 5pm–6am)"],
    "WEEKEND": ["31 Oct artwork also printed 6am–8pm; later posts print no hours"],
    "FLYTADA": ["To or from Techo, Siem Reap-Angkor and Sihanoukville airports", "Number of uses not printed"],
    "2AIRPORT": ["Rides to Techo and Siem Reap-Angkor airports only, not from", "Uses and vehicle type not printed; artwork shows cars"],
    "MOVE-GIVEAWAY": ["Facebook game: like, share, tag 3 friends and comment the answer; no ride needed", "40 winners on 5 Jan: 10 umbrellas, 10 tumblers, 20 pairs of 50% coupons"],
    "COMFORTSR": ["Comfort has just arrived in Siem Reap"],
    "KTI20": ["Rides to Techo airport, with Airport Transfer in the app"],
    "KTI50": ["Rides to Techo airport, with Airport Transfer in the app"],
    "NEWYEAR": ["29 Dec video says max 4,000; the 24 Dec picture said 3,000", "Latest app version only"],
    "BIKE": ["Limited number, first come, first served", "Latest app version only"],
    "NIGHTRIDE": ["Not for SaveLuy Car or GrabExecutive"],
    "MERRYVILLE": ["Rides to Smart MerryVille, posted by Smart", "Ends with the event, 31 Dec; the code's own end is not printed"],
    "WING-BOX": ["Pay with the Wing Bank app, then open a Surprise Box to win it", "Cap, uses and end not printed"],
    "DDDANCHOR": ["Christmas post, 25 Dec, prints no days or end; earlier posts said every Friday"],
    "TADAWIN2": ["Final month, per 10 Dec post", "Car trip = 2 entries, bike or tuk-tuk = 1"],
    "MOVE-NEWUSER": ["No code: coupons arrive on sign-up", "Number of coupons and cap not printed"],
    "MOVE-TELEGRAM": ["No limit on rides or on the discount"],
    "PASSAPP": ["Total for new customers; the amount per ride is not printed"],
    "TADA-SURVEY": ["Voucher after completing the survey; phone number must be registered in the TADA app"],
    "LIMI-NEWUSER": ["Last posted 1 Dec. Since 16 Dec Limi offers a $9.50 sign-up coupon in food posts instead; it does not say if rides count"],
    "WOWNOW-NEWRIDER": ["2 × 3,000 off, 1 × 70% and 3 × 30%, each max 3,000"],
    "LIMI-STARBUCKS": ["100 free-drink and 400 half-price vouchers for riding there"],
    "MANULIFE": ["Artwork says 4 rides, caption says 2"],
}
# Best post to open when the newest one carries narrower terms (e.g. GRABBIKE's 6 Dec post is Siem Reap only).
_G = "https://www.facebook.com/GrabKH/posts/"
LINK = {
    "NEWYEAR": "https://www.facebook.com/reel/1559279456261131/",   # 29 Dec, the latest cap
    "SAFERIDE": "https://www.facebook.com/reel/1511581407495574/",   # 28 Nov, the latest hours
    "GRABFIRST": _G + "pfbid02qeT5HVRsu4XC9t8htS1SNzwmWq2zrTMiVHXBJukChcu7FpbQXGh32B7Bhjrdn1aLl",
    "GRABBIKE": _G + "pfbid0xcCkA9nLiD6aq5gkMqPDV7Tt21MUWSC4EC6xXFfggG6WaAu1v9qYQyf4RrrVtajQl",
    "GRABBIKE-NEW": _G + "pfbid0xcCkA9nLiD6aq5gkMqPDV7Tt21MUWSC4EC6xXFfggG6WaAu1v9qYQyf4RrrVtajQl",
    "GRABNEW26": _G + "pfbid0XQK7289GzsXWy54nUanrsvBo3cba8bUeSrtTNKMexLpjVkMwAwdhBrdtNb5EHViml",   # posted 16 Oct, so not "ad only"
}


def offer_line(p):
    if p["promo_key"] in OFFER_TEXT:
        return OFFER_TEXT[p["promo_key"]]
    if p["promo_key"] in PAID:
        return PAID[p["promo_key"]]
    if p["promo_key"] in DRAWS:
        return "Prize draw"
    if p["discount_pct"] == 100:
        n = f"{p['uses']} free rides" if p["uses"] else "Free rides"
        return f"{n} · max {num(p['cap_riel'])} each" if p["cap_riel"] else n
    if p["partners"]:
        t = map_data.partner_terms().values()
        pcts, caps = sorted({x["pct"] for x in t}), sorted({x["cap"] for x in t})
        return f"{pcts[0]:g}–{pcts[-1]:g}% off · max {num(caps[0])}–{num(caps[-1])}"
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


def who(a):
    """Short 'For' label for the details table: (label, restricted?)."""
    t = (a or "").strip()
    l = t.lower()
    if not t or l.startswith("all"):
        return "All riders", False
    if "new" in l and "existing" not in l:
        return "New riders", True
    short = {"oriental bank mastercard holders": "Oriental Bank cardholders",
             "riders who register on telegram": "Telegram sign-ups"}
    if l in short:
        return short[l], True
    if l.startswith("existing"):
        return "Existing riders", True
    return t[0].upper() + t[1:], True


# How the rider gets the discount (Kevin, 9 Dec). Order = order of the sub-headings on the page.
KINDS = [("code", "Code, any day"), ("code-days", "Code, set days or hours"), ("new", "New rider"), ("destination", "Destination"),
         ("payment", "Payment method"), ("loyalty", "Loyalty, other company"), ("signup", "Sign-up or task"),
         ("draw", "Prize draw"), ("pack", "Paid pack")]


def kind(p):
    a = (p["audience"] or "").lower()
    f = (p["funded_by"] or "").lower()
    k = p["promo_key"]
    if k in DRAWS:
        return "draw"
    if k in PAID:
        return "pack"
    if p["scope"] == "destination":
        return "destination"
    if "new" in a and "existing" not in a:
        return "new"
    if any(w in a for w in ("aba pay", "card", "mastercard", "visa", "wallet", "payment")):
        return "payment"
    if any(w in a for w in ("member", "smartvip", "points")):
        return "loyalty"
    if "telegram" in a or "register" in a or "survey" in (p["title"] or "").lower() or k.endswith("-SURVEY"):
        return "signup"
    return "code-days" if p["days"] else "code"


def when(d):
    """'Mon-Thu 6am-10pm' -> 'Mon–Thu 6am–10pm'; 'weekend' -> 'Sat–Sun'."""
    if not d:
        return None
    d = "Sat-Sun" if d.strip().lower() == "weekend" else d
    return d.replace("-", "–")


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
    if p["promo_key"] in LINK:
        return LINK[p["promo_key"]]
    r = c.execute("""select po.post_url from promotion_images pi join post_media pm using(sha256)
                     join posts po using(post_uid) where pi.promo_key=? and pi.operator=?
                     order by po.posted_date desc limit 1""", (p["promo_key"], p["operator"])).fetchone()
    if r:
        return r[0]
    # ad-only promotions link to their ad in the Meta Ad Library
    r = c.execute("select library_id from ad_library where promo_key=? and operator=? order by last_seen desc, started desc limit 1",
                  (p["promo_key"], p["operator"])).fetchone()
    return f"https://www.facebook.com/ads/library/?id={r[0]}" if r else None


promos = [dict(r) for r in c.execute("select * from promotions")]
# announced but not started yet: kept off the page until its first day
for p in [p for p in promos if (p["start_date"] or "") > TODAY.isoformat()]:
    print(f"NOT STARTED, hidden until {p['start_date']}: {p['operator']} {p['promo_key']}")
    promos.remove(p)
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
    if p["partners"]:
        return None                   # every place has its own cap and uses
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
    known = sorted([(monthly(p), p) for p in cands if monthly(p)], key=lambda x: x[0][0], reverse=True)
    if known:
        (val, how), p = known[0]
        strip_cells.append({"op": o, "value": val, "code": label(p), "how": how})
    elif cands:
        no_cap.append(f"{o} ({label(cands[0])}, {offer_line(cands[0]).lower()})")
    else:
        no_code.append(o)
strip_note = " · ".join(x for x in (
    no_code and f"No standing tuk-tuk code: {', '.join(no_code)}",
    no_cap and f"Cap not printed: {', '.join(no_cap)}",
    "Event codes of a week or less are left out") if x)


def promo(p):
    since = bool(p["start_date"] and p["start_date"] < p["first_seen"])
    more = [x for x in (p["uses"] and p["uses"] not in ("total", "bundle") and f"Uses: {p['uses']}", p["days"] and f"Days: {p['days']}",
                        p["audience"] and f"For: {p['audience']}",
                        p["end_estimated"] and f"No end date printed · last posted {fmt_date(p['last_seen'])}") if x]
    more += EXTRA.get(p["promo_key"], [])
    if p["partners"]:
        t = map_data.partner_terms(); usual = (50, 3000, 2)
        odd = [f"{n} {x['pct']:g}% ×{x['uses']} max {num(x['cap'])}" for n, x in sorted(t.items()) if (x["pct"], x["cap"], x["uses"]) != usual]
        more = [m for m in more if not m.startswith("Uses")] + [f"Most places: 50%, max 3,000, 2 uses", "Different: " + " · ".join(odd)]
        more.append("All partners: " + p["partners"].replace("; ", ", "))
    return {
        "offer": offer_line(p),
        "name": label(p) if p["promo_key"] not in PAID else PACK_NAME.get(p["promo_key"], p["title"]),
        "isCode": p["title"] == p["promo_key"] and p["promo_key"] not in PAID,
        "link": post_link(p),
        "tiers": tiers(p["tier"]),
        "ends": None if p["end_estimated"] else fmt_date(p["end_date"]),
        "isNew": p["first_seen"] >= new_cut,
        "kind": kind(p),
        "when": when(p["days"]),
        "who": who(p["audience"])[0],
        "whoLimited": who(p["audience"])[1],
        "isAd": "ads/library" in (post_link(p) or ""),   # seen only in the Meta Ad Library
        "date": fmt_date(p["start_date"] if since else p["first_seen"]),
        "since": since,
        "sortDate": min(p["start_date"] or p["first_seen"], p["first_seen"]),
        "more": more,
        "scope": p["scope"],
        "place": p["place"],
        "startISO": min(p["start_date"] or p["first_seen"], p["first_seen"]),
        "endISO": p["end_date"],
        "ended": p["end_date"] < TODAY.isoformat(),
        "endedOn": fmt_date(p["end_date"]),
        # for the saving strip: most one rider can save in a month, and whether it counts
        "month": (monthly(p) or (None, None))[0],
        "monthHow": (monthly(p) or (None, None))[1],
        "stripOk": (p["promo_key"] not in DRAWS and p["promo_key"] not in PAID
                    and not (p["funded_by"] or p["partners"]) and audience(p["audience"]) == "all"
                    and not is_event(p)
                    # destination- or province-limited codes aren't comparable with ones that work
                    # anywhere; a province list that includes Phnom Penh still counts
                    and (p["scope"] == "anywhere" or (p["scope"] == "province" and "Phnom Penh" in (p["place"] or "")))),
    }


operators = []
for o in ops:
    # every promotion since 1 Nov, running and ended; the app filters by date
    mine = sorted((promo(p) for p in promos if p["operator"] == o), key=lambda x: x["sortDate"], reverse=True)
    operators.append({"name": o, "color": COLOR[o], "logo": LOGO.get(o), "note": NOTE.get(o), "promos": mine})

res = [(p, *successor(p)) for p in ended]
gaps = sorted([p for p, k, _ in res if k == "gap"], key=lambda p: (ORDER.index(p["operator"]), p["end_date"]))

def sticker():
    """Sticker survey totals; if the Google Sheet can't be read, keep the last ones and say so."""
    try:
        return sticker_data.build()
    except Exception as e:
        print(f"WARNING: sticker sheet not read, keeping the previous totals ({type(e).__name__}: {e})")
        old = OUT / "data.json"
        return json.loads(old.read_text(encoding="utf-8")).get("sticker") if old.exists() else None


data = {
    "build": BUILD,
    "updated": (lambda n: f"{n.day} {n.strftime('%b %Y')}, {n.strftime('%I:%M %p').lstrip('0').lower()}")(datetime.now()),
    "latestPost": fmt_date(latest_post),
    "running": len(live),
    "strip": {"cells": strip_cells, "note": strip_note},
    "operators": operators,
    "today": TODAY.isoformat(),
    "kinds": [{"key": k, "label": l} for k, l in KINDS],
    "historyFrom": min(p["first_seen"] for p in promos),
    "fare": map_data.fare_rates(),
    "fareDaily": fare_compare.build(),   # daily survey files in data/fares/; a bad file stops the build
    "sticker": sticker(),
    "map": map_data.build(promos, TODAY.isoformat(), DRAWS, PAID, fmt_date),
    "footer": ("Facebook posts, terms as printed. Value = cap × uses. Post date is the first post since "
               "1 Nov, when collection of the artwork began. Codes with no printed end date stay listed "
               "30 days after their last post."),
}
OUT.mkdir(exist_ok=True)
for d in (OUT, ROOT / "web" / "public"):          # docs/ is live; web/public/ is for `npm run dev`
    (d / "data.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
(OUT / "version.json").write_text(json.dumps({"build": BUILD}))
(OUT / ".nojekyll").write_text("")
print(f"wrote docs/data.json  live {len(live)}  gaps {len(gaps)}  build {BUILD}")
