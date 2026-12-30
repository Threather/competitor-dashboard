"""Map + "cheapest if I ride now" data for the dashboard. Called by build_dashboard.py.

Python decides every rule here; the app only does price - discount for the distance picked.

Prices: least-squares fit on the MINIMUM quoted fare at each distance, Phnom Penh routes only,
before discount, no fees. Source: Fare Study Working V3.xlsx, sheet Result (holds only the latest day)
only (WINDOW_DAYS = 1). 3W = PassApp Rickshaw / Grab Tuk Tuk / TADA Tuk Tuk; 4W = PassApp Standard / Grab Standard
Car 4 seater / TADA Car.
"""
import re
import numpy as np
import pandas as pd

import shutil, subprocess, tempfile
from pathlib import Path
WF = r"C:\Users\user\OneDrive - PASSAPP TECHNOLOGIES CO LTD\My Files\Working file"
V2 = WF + r"\Fare Fee Tracking\New search\competitor_fare_collection_v2.xlsx"
COMBINED = r"C:\Kevin\Connection_working file\fare_combined.xlsx"
STUDY = WF + r"\Fare Fee Tracking\Fare Study Working V4.xlsx"   # sheet Result = the latest day only (Kevin, 8 Dec); V4 from 17 Dec
SHEET = "Result"
WINDOW_DAYS = 1                    # latest collection day only (Kevin, 8 Dec)
PRICED = ["PassApp", "Grab", "TADA"]
# Real offers the calculator must not use, because its price is a normal tuk-tuk / standard car, 0.5-10 km:
NO_CALC = {"ECO2SR", "GOGREEN",   # GrabCar Eco-Friendly only, a different price from Grab Standard
           "PASSAPP",   # "up to 15,000" in total; the amount per ride is not printed
           "NIGHTRIDE",   # 10pm-5am only
           "2AIRPORT", "KTI20", "KTI50", "FLYTADA"}   # airport trips are longer than the distances measured

# Pins. Coordinates from OpenStreetMap; add partner places here as they are located.
PLACES = {
    "Vue Aston": dict(ll=[11.5463, 104.9465], kind="partner"),
    "JD Polman Hotel & Residence": dict(ll=[11.5991, 104.8631], kind="partner"),
    "Sokha Beach Sihanouk": dict(ll=[10.6083, 103.5133], kind="partner", province=True),
    "Koh Norea": dict(ll=[11.5438, 104.9636]),
}
LINKS = Path(__file__).parent / "partner_places_to_locate.xlsx"   # Kevin pastes Google Maps links here
CACHE = Path(__file__).parent / "data" / "place_coords.json"       # link -> [lat, lng], resolved once


def _resolve(link):
    """Google Maps link -> {"ll": [lat, lng], "name": Google's place name}. Followed once, then cached."""
    import json, urllib.parse, urllib.request
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    if isinstance(cache.get(link), dict):
        return cache[link]
    try:
        url = urllib.request.urlopen(urllib.request.Request(link, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).geturl()
    except Exception:
        url = link
    m = (re.search(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", url) or re.search(r"@(-?\d+\.\d+),(-?\d+\.\d+)", url)
         or re.search(r"[?&](?:q|query|ll)=(-?\d+\.\d+),\s*(-?\d+\.\d+)", url))
    if not m:
        return None
    n = re.search(r"/place/([^/]+)", url)
    cache[link] = {"ll": [round(float(m[1]), 6), round(float(m[2]), 6)],
                   "name": urllib.parse.unquote_plus(n[1]) if n else None}
    CACHE.write_text(json.dumps(cache, indent=1, ensure_ascii=False), encoding="utf-8")
    return cache[link]


def _load_links():
    """Add every row of partner_places_to_locate.xlsx that has a link to PLACES.
    Rows with no name (the emart24 stores Kevin added under the emart24 row) take Google's name
    and the group of the last named row above them."""
    if not LINKS.exists():
        return
    import openpyxl
    tmp = Path(tempfile.gettempdir()) / "partner_places_copy.xlsx"
    try:
        shutil.copyfile(LINKS, tmp)
    except PermissionError:                # open in Excel
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"Copy-Item -LiteralPath '{LINKS}' -Destination '{tmp}' -Force"], check=True)
    group = "partner"
    for row in openpyxl.load_workbook(tmp, read_only=True).active.iter_rows(min_row=2, values_only=True):
        name, promo, link = (list(row) + [None] * 4)[1:4]
        if name:
            group = "emart24" if "emart" in f"{name} {promo}".lower() else "partner"
        if not (link and str(link).strip().startswith("http")):
            continue
        r = _resolve(str(link).strip())
        if not r:
            continue
        label = r["name"] if (group == "emart24" or not name) else name
        lat = r["ll"][0]
        PLACES[label] = dict(ll=r["ll"], kind=group, province=lat < 11.3 or lat > 11.8)


GROUPS = {"emart24 stores": "emart24"}   # SCOPE place -> every pin of that kind
PROVINCES = {"Phnom Penh": [11.5564, 104.9282], "Siem Reap": [13.3633, 103.8564], "Sihanoukville": [10.627, 103.522]}
DAYS = {"mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6, "sun": 0}


def _fit(df, dcol, fcol):
    m = df.groupby(dcol)[fcol].min().reset_index()
    x, y = m[dcol].to_numpy(float), m[fcol].to_numpy(float)
    b, a = np.polyfit(x, y, 1)
    return {"base": int(round(a)), "perKm": int(round(b))}


def _study():
    """Today's sheet (Fare Study Working V3.xlsx / Result). 0 means not collected -> NaN."""
    tmp = Path(tempfile.gettempdir()) / "fare_study_copy.xlsx"
    try:
        shutil.copyfile(STUDY, tmp)
    except PermissionError:                # Excel holds it open; Windows' own copy still works
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"Copy-Item -LiteralPath '{STUDY}' -Destination '{tmp}' -Force"], check=True)
    d = pd.read_excel(tmp, sheet_name=SHEET)
    d.columns = [str(c).strip() for c in d.columns]
    d["Report Date"] = pd.to_datetime(d["Report Date"], errors="coerce")
    for col in FARE_COLS.values():
        d[col] = pd.to_numeric(d[col], errors="coerce").where(lambda x: x > 0)
    return d


FARE_COLS = {"PassApp": "PA Fare", "Grab": "Grab Fare", "TADA": "Tada Fare", "WOWNOW": "Wownow Fare", "Limi": "Limi Fare"}
SERVICE_COLS = {"PassApp": "Service type Passapp", "Grab": "Service type Grab", "TADA": "Service type Tada",
                "WOWNOW": "Service type Wownow", "Limi": "Service type Limi"}
LOCATIONS = {"PP": "Phnom Penh", "KTI": "Techo Airport", "SR": "Siem Reap", "SHV": "Sihanoukville", "KP": "Kampot",
             "BTB": "Battambang", "PPT": "Poipet", "BV": "Bavet"}
TIER_ORDER = ["Rickshaw", "Economy", "Standard", "Comfort", "Standard XL", "Premium"]
TIER_NAME = {"Rickshaw": "Tuk-tuk", "Standard XL": "XL"}


SECTIONS = [("airport", "Airport", ["KTI"]), ("pp", "Phnom Penh", ["PP"]),
            ("province", "Province", ["SR", "SHV", "KP", "BTB", "PPT", "BV"])]
# Each operator's own vehicles. PassApp and TADA come from fare_combined.xlsx (their V3 sheets are
# formulas onto it), Grab / WOWNOW / Limi from their V3 sheets. Bikes are left out (3W and 4W only).
OWN_SHEETS = {"Grab": "GRAB", "WOWNOW": "WOWNOW", "Limi": "Limi"}
FROM_COMBINED = {"PassApp": "PassApp", "TADA": "TADA"}
ORDER = {"PassApp": ["Rickshaw", "Rormork", "Economy", "Standard", "Comfort", "Standard XL", "SUV", "Premium"],
         "TADA": ["Tuk Tuk", "TukTuk", "TukTuk Pro", "TukTuk Large", "ONiON T1 (E-tuktuk)", "Remorque", "Car", "TADA Saver", "TADA Fast", "EV Car", "TADA EV", "SUV"]}
BIKES = {"Bike", "TADA Bike", "Standard Bike", "Bike Saver", "Bike Fast", "Motordub"}
# Kevin, 8 Dec: fare = max(minimum fare, base + per km x km) + platform fee, fee assumed 200 riel for
# every operator. Minimum = the under-1 km quote minus the fee; base = the line's 0-km price minus the fee. The calculator still uses
# the full fitted price (fee included), so its totals do not change.
PLATFORM_FEE = 200
# TADA charges riders no platform fee -- it takes its commission when the driver cashes out (Kevin, 8 Dec).
FEE = {"TADA": 0}
SHORT = {"Standard Car 4 seater": "Standard 4-seat", "Standard Car 6 seater": "Standard 6-seat",
         "Premium Car 4 Seater": "Premium 4-seat", "Premium Car Executive": "Premium Executive",
         "Premium EV ( Electric Vehicle)": "Premium EV", "Tuk Tuk pet friendly": "Tuk Tuk pet",
         "ONiON T1 (E-tuktuk)": "ONiON e-tuktuk", "Standard XL": "XL"}
THREE_W = {"Rickshaw", "Rormork", "Tuk Tuk", "Tuk Tuk more space", "Tuk Tuk pet friendly", "TukTuk Large",
           "ONiON T1 (E-tuktuk)", "Remorque", "Tuktuk", "TukTuk", "TukTuk Pro"}


def _copy(src, name):
    tmp = Path(tempfile.gettempdir()) / name
    try:
        shutil.copyfile(src, tmp)
    except PermissionError:
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"Copy-Item -LiteralPath '{src}' -Destination '{tmp}' -Force"], check=True)
    return tmp


def _long(bikes=False):
    """Every quote today as rows: op, service, location, route, km, fare. bikes=True: bikes only (2W tab)."""
    keep = (lambda sv: sv in BIKES) if bikes else (lambda sv: sv not in BIKES)
    v3 = _copy(STUDY, "fare_study_copy.xlsx")
    out, where, kms = [], {}, {}
    for op, sheet in OWN_SHEETS.items():
        d = pd.read_excel(v3, sheet_name=sheet)
        d.columns = [str(c).strip() for c in d.columns]
        where.update(zip(d["route id"], d["Location"]))
        kms.update(zip(d["route id"], d["KM"]))     # fare_combined leaves Distance blank on many routes
        svcs = [c for c in d.columns[list(d.columns).index("KM range") + 1:]
                if not c.startswith(("Unnamed", "checker", "Remark")) and keep(c)]
        for _, r in d.iterrows():
            for sv in svcs:
                f = pd.to_numeric(r[sv], errors="coerce")
                if f and f > 0:
                    out.append((op, sv, r["Location"], r["route id"], float(r["KM"]), int(f), r["Date"]))
    day = max(x[6] for x in out)
    c = pd.read_excel(_copy(COMBINED, "fare_combined_copy.xlsx"), sheet_name="Combined")
    c = c[pd.to_datetime(c["Date"]) == pd.to_datetime(day)]
    if c.empty:
        # fare_combined not updated for this day (18 Dec): read PassApp and TADA from their own V4 sheets
        for op, sheet in (("PassApp", "PA"), ("TADA", "TADA")):
            d = pd.read_excel(v3, sheet_name=sheet)
            d.columns = [str(c_).strip() for c_ in d.columns]
            d = d[pd.to_datetime(d["Date"]) == pd.to_datetime(day)]
            svcs = [c_ for c_ in d.columns[list(d.columns).index("KM range") + 1:]
                    if not c_.startswith(("Unnamed", "checker", "Remark")) and keep(c_)]
            for _, r in d.iterrows():
                if pd.isna(r["Location"]):
                    continue
                for sv in svcs:
                    f = pd.to_numeric(r[sv], errors="coerce")
                    if f and f > 0:
                        out.append((op, sv, r["Location"], r["route id"], float(r["KM"]), int(f), r["Date"]))
    for _, r in c.iterrows():
        op = FROM_COMBINED.get(r["Company"])
        loc = where.get(r["route_id2"])
        f = pd.to_numeric(r["total_before_discount"], errors="coerce")
        if op and loc and keep(r["Service"]) and f and f > 0:
            out.append((op, r["Service"], loc, r["route_id2"], float(kms[r["route_id2"]]), int(f), day))
    df = pd.DataFrame(out, columns=["op", "service", "loc", "route", "km", "fare", "date"])
    return _drop_typos(df), pd.to_datetime(day)


def _drop_typos(df):
    """Leave out typing slips. A trip should never cost over twice a longer trip in the same vehicle and
    place; where it does, one of the two is wrong, and it is the quote that clashes with the most others.
    Works both ways: too low (22 Dec: Premium Executive 10 km = 16,200) and too high (23 Dec:
    Eco-friendly 2 km = 67,600). Printed so it gets fixed in V4."""
    bad = []
    for _, g in df.groupby(["op", "service", "loc"]):
        rows = list(g.itertuples())
        while True:
            clash = {r.Index: 0 for r in rows}
            for a in rows:
                for b in rows:
                    if a.km < b.km and a.fare > 2 * b.fare:
                        clash[a.Index] += 1
                        clash[b.Index] += 1
            worst = max(rows, key=lambda r: (clash[r.Index], r.km))   # a tie drops the longer trip
            if not clash[worst.Index]:
                break
            bad.append(worst.Index)
            rows.remove(worst)
            print(f"WARNING fare left out, check V4: {worst.op} {worst.service} {worst.loc} {worst.km} km = {worst.fare:,}")
    return df.drop(index=bad)


def fare_rates():
    """Per location, each operator's own list of vehicles with base + per km (least squares on the
    cheapest quote per distance). Base is only shown where short routes were measured."""
    d, day = _long()
    blocks = {}
    for loc, g in d.groupby("loc"):
        lists = {}
        for op in FARE_COLS:
            u = g[g["op"] == op]
            order = ORDER.get(op) or list(dict.fromkeys(u["service"]))
            items = []
            for sv in sorted(u["service"].unique(), key=lambda x: order.index(x) if x in order else 99):
                t = u[u["service"] == sv]
                # Kevin's model: fare = max(minimum, base + per km x km) + platform fee.
                # Routes under 1 km sit on the minimum, so the line is fitted on 1 km and longer only.
                short, long = t[t["km"] < 1], t[t["km"] >= 1]
                if long["km"].nunique() >= 2:
                    ft = _fit(long, "km", "fare")
                    items.append({"service": SHORT.get(sv, sv), "full": sv, "n": int(len(t)),
                                  "kind": "3W" if sv in THREE_W else "4W",
                                  "min": int(short["fare"].min()) - FEE.get(op, PLATFORM_FEE) if len(short) else None,
                                  "base": ft["base"] - FEE.get(op, PLATFORM_FEE), "perKm": ft["perKm"],
                                  "fee": FEE.get(op, PLATFORM_FEE)})
            # tuk-tuks first, then cars; cheapest minimum fare first (Kevin, 8 Dec), per km where no minimum
            short_ok = g["km"].min() <= 1
            items.sort(key=lambda i: (i["kind"], i["min"] if short_ok and i["min"] is not None else i["perKm"], i["base"], i["perKm"]))
            lists[op] = items
        quotes = [{"op": r.op, "service": SHORT.get(r.service, r.service), "route": r.route, "km": r.km, "fare": int(r.fare)}
                  for r in g.assign(o=g["op"].map(list(FARE_COLS).index)).sort_values(["o", "service", "km"]).itertuples()]
        blocks[loc] = {"code": loc, "name": LOCATIONS.get(loc, loc), "km": [g["km"].min(), g["km"].max()], "quotes": quotes,
                       "routes": int(g["route"].nunique()), "baseOk": bool(g["km"].min() <= 1), "lists": lists}
    return {"date": f"{day.day} {day:%b %Y}", "operators": list(FARE_COLS), "fee": PLATFORM_FEE,
            "sections": [{"key": k, "name": n, "blocks": [blocks[c] for c in codes if c in blocks]}
                         for k, n, codes in SECTIONS]}


def fares():
    """Rate lines for the calculator: latest day, Phnom Penh only."""
    d = _study()
    d = d[(d["Location"] == "PP") & (d["Report Date"] > d["Report Date"].max() - pd.Timedelta(days=WINDOW_DAYS))]
    # the slider may only cover distances we measured -- beyond them the line is a guess
    out = {"3W": {}, "4W": {}, "km": [float(d["Distance (KM)"].min()), float(d["Distance (KM)"].max())]}
    for tier, pa_service in (("3W", "Rickshaw"), ("4W", "Standard")):
        s = d[d["Service type Passapp"] == pa_service]
        for op, col in (("PassApp", "PA Fare"), ("Grab", "Grab Fare"), ("TADA", "Tada Fare")):
            t = s.dropna(subset=[col])
            if t["Distance (KM)"].nunique() >= 3:
                lo, hi = t["Report Date"].min(), t["Report Date"].max()
                day = lambda x: f"{x.day} {x:%b}"
                out[tier][op] = _fit(t, "Distance (KM)", col) | {
                    "src": day(hi) if lo == hi else f"{day(lo)}–{day(hi)}"}
    return out


def _days(txt):
    t = (txt or "").lower()
    if "weekend" in t:
        return [6, 0]
    m = re.match(r"\s*(mon|tue|wed|thu|fri|sat|sun)[a-z]*\s*-\s*(mon|tue|wed|thu|fri|sat|sun)", t)
    if m:
        a, b = DAYS[m[1]], DAYS[m[2]]
        out, d = [], a
        while True:
            out.append(d)
            if d == b:
                break
            d = (d + 1) % 7
        return out
    m = re.match(r"\s*(mon|tue|wed|thu|fri|sat|sun)", t)
    return [DAYS[m[1]]] if m else None


def _uses(u):
    u = (u or "").strip()
    if not u:
        return ""
    u = u.replace(" per ", " a ")
    return re.sub(r"^(\d+)(?=$|,)", lambda m: m[1] + (" use" if m[1] == "1" else " uses"), u)


def _tiers(tier):
    t = (tier or "").lower()
    if "(" in t and "%" not in t:          # names one product, e.g. "car (PassApp Comfort)" -- not comparable
        return []
    if "all ride" in t:
        return ["3W", "4W"]
    return [k for k, w in (("3W", "tuk-tuk"), ("4W", "car")) if w in t]


# Event venues for one-off place codes (OpenStreetMap coordinates, checked 8 Dec).
VENUES = {
    "Coconut Park, Koh Norea": [11.546848, 104.957182],
    "Hun Sen Park": [11.55663, 104.936692],
    "Koh Pich Exhibition Center": [11.552344, 104.941851],
    "AEON Mall Sen Sok City": [11.600216, 104.885368],
    "CJCC": [11.569071, 104.893764],
    "Koh Pich City Hall": [11.55036, 104.941161],
    "Koh Pich (Night Runners HQ)": [11.5452, 104.9402],   # island centre; exact HQ not published
    "Techo International Airport": [11.356261, 104.931733],
    "Siem Reap-Angkor International Airport": [13.367825, 104.215507],
    "Sihanouk International Airport": [10.5797, 103.6368],
    "Royal Gardens, Siem Reap": [13.363172, 103.859114],
    "UMALL, Sihanoukville": [10.612022, 103.515688],
    "Independence Beach, Sihanoukville": [10.61478, 103.497625],
}
# SCOPE place -> venues above. Places with no entry here and no pin show under "Not on the map yet".
EVENT_PLACES = {
    "Coconut Park, Koh Norea": ["Coconut Park, Koh Norea"],
    "Francophonie venues": ["Hun Sen Park", "Koh Pich Exhibition Center"],
    "Koh Pich expo": ["Koh Pich Exhibition Center"],
    "Koh Pich (Night Runners HQ)": ["Koh Pich (Night Runners HQ)"],
    "Koh Pich City Hall": ["Koh Pich City Hall"],
    "CJCC, Phnom Penh": ["CJCC"],
    "AEON Mall Sen Sok City": ["AEON Mall Sen Sok City"],
    "Techo Airport": ["Techo International Airport"],
    "Airports": ["Techo International Airport", "Siem Reap-Angkor International Airport"],
    "3 airports": ["Techo International Airport", "Siem Reap-Angkor International Airport", "Sihanouk International Airport"],
    "Royal Palace park, Siem Reap": ["Royal Gardens, Siem Reap"],
    "UMALL, Sihanoukville": ["UMALL, Sihanoukville"],
    "Starbucks, Sihanoukville": ["Independence Beach, Sihanoukville"],
}


def _off(p):
    if p["discount_pct"] and p["cap_riel"]:
        return "%d%% off, max %s" % (p["discount_pct"], f"{int(p['cap_riel']):,}")
    if p["discount_pct"]:
        return "%d%% off" % p["discount_pct"]
    if p["discount_riel"]:
        return f"{int(p['discount_riel']):,} off"
    return None


def partner_terms():
    """Each PassApp partner's own %, cap and uses, as read off its artwork (they are not all 50% x2)."""
    import sqlite3
    c = sqlite3.connect(Path(__file__).parent / "data" / "ci.db")
    return {n: {"pct": pct, "cap": cap, "uses": int(u)} for n, pct, cap, u in c.execute(
        """select funded_by, discount_pct, cap_riel, uses from promotion_images join image_reads r using(sha256)
           where promotion_images.promo_key = 'PASSAPP-PARTNERS' and funded_by is not null""")}


def build(promos, today, draws, paid, fmt_date):
    """promos: rows of the promotions table (dicts). Returns the 'map' block of data.json.
    Pins carry every place-limited promotion since history began; ended ones are marked so the
    page draws them darker. Only running ones feed the calculator."""
    _load_links()
    for n, ll in VENUES.items():
        PLACES.setdefault(n, dict(ll=ll, kind="event", province=ll[0] < 11.3 or ll[0] > 11.8))
    started = [p for p in promos if (p["start_date"] or p["first_seen"]) <= today]
    rules, pins, circles, unplaced = [], {}, {}, []
    own = {n: f"{t['pct']:g}% off ×{t['uses']}, max {t['cap']:,}" for n, t in partner_terms().items()}

    def pin(name, p, label):
        active = p["end_date"] >= today
        when = ("no end date printed" if p["end_estimated"] else f"to {fmt_date(p['end_date'])}") if active else f"ended {fmt_date(p['end_date'])}"
        pins.setdefault(name, []).append({"op": p["operator"], "active": active,
                                          "text": f"{p['operator']} {label} · {own.get(name) or _off(p) or p['title']} · {when}"})

    for p in started:
        op, key = p["operator"], p["promo_key"]
        live = p["end_date"] >= today
        aud = (p["audience"] or "").lower()
        txt = _off(p)
        where = None
        if p["scope"] == "destination":
            if p["partners"]:
                where = "kind:partner"
                for n in p["partners"].split("; "):
                    if n in PLACES:
                        pin(n, p, p["title"])
            elif (p["place"] or "") in GROUPS:
                where = "kind:" + GROUPS[p["place"]]
                for n, v in PLACES.items():
                    if v.get("kind") == GROUPS[p["place"]]:
                        pin(n, p, p["title"] or key)
            elif (p["place"] or "") in EVENT_PLACES or (p["place"] or "") in PLACES:
                names = EVENT_PLACES.get(p["place"], [p["place"]])
                where = "names:" + "|".join(names)
                for n in names:
                    pin(n, p, p["title"] or key)
            else:
                unplaced.append(f"{p['place']} ({op} {key}{'' if live else ', ended'})")
                continue                       # destination we cannot place
        elif p["scope"] == "province":
            for prov in PROVINCES:
                if prov in (p["place"] or ""):
                    circles.setdefault(prov, []).append({"op": op, "active": live,
                        "text": f"{op} {p['title'] or key} · {txt or p['title']} · {('no end date printed' if p['end_estimated'] else 'to ' + fmt_date(p['end_date'])) if live else 'ended ' + fmt_date(p['end_date'])}"})
            continue                           # no province prices, so no calculator rule
        if not live or op not in PRICED or not txt or key in draws or key in paid or key in NO_CALC:
            continue
        if not (aud.startswith("all") or aud.startswith("existing") or ("new" in aud and "existing" not in aud)):
            continue                           # card holders, Telegram sign-ups...
        t = _tiers(p["tier"])
        if not t:
            continue
        rules.append({"op": op, "code": key if not p["partners"] else p["title"], "byPlace": partner_terms() if p["partners"] else None,
                      "tiers": t, "pct": p["discount_pct"], "cap": p["cap_riel"], "flat": p["discount_riel"],
                      "days": _days(p["days"]), "newOnly": "new" in aud and "existing" not in aud,
                      "where": where, "uses": _uses(p["uses"]), "ends": None if p["end_estimated"] else fmt_date(p["end_date"])})

    def lead(lines):                           # colour = an operator with something running, else the first
        act = [l for l in lines if l["active"]]
        return (act or lines)[0]["op"]
    places = [{"name": n, "ll": PLACES[n]["ll"], "kind": PLACES[n].get("kind"),
               "province": PLACES[n].get("province", False), "active": any(l["active"] for l in lines),
               "op": lead(lines), "lines": sorted(lines, key=lambda l: not l["active"])} for n, lines in pins.items()]
    partners = next((p["partners"].split("; ") for p in started if p["partners"] and p["end_date"] >= today), [])
    return {
        "fares": fares(),
        "rules": rules,
        "places": places,
        "provinces": [{"name": n, "ll": PROVINCES[n], "active": any(x["active"] for x in v), "op": lead(v),
                       "promos": sorted(v, key=lambda x: not x["active"])} for n, v in circles.items()],
        "unmapped": [n for n in partners if n not in PLACES],
        "unplaced": unplaced,
    }


# ---- 2W tab (Kevin, 14 Dec) ---------------------------------------------------------------
# Where each operator's bike can be ordered, as checked in the apps by Kevin's team on 14 Dec.
# "no" = app offers no bike there; "nc" = not collected (app does not work there).
ZONES_2W = {
    "cols": ["Phnom Penh", "Airport", "Siem Reap", "Other provinces"],
    "rows": [
        {"op": "PassApp", "cells": ["no", "no", "no", "no"], "note": "No bike service"},
        {"op": "Grab", "cells": ["yes", "no", "some", "no"],
         "note": "Siem Reap: offered in some areas only (seen in the app 17 Dec). Launch announced on Facebook 20 Nov",
         "link": "https://www.facebook.com/GrabKH/posts/pfbid02QbBw8QyQtHfNKqBejTbog4XoehpeGmvCnrf8xkSgyGCb5Fppq4C5SyydTgadfaQjl"},
        {"op": "TADA", "cells": ["yes", "yes", "nc", "no"],
         "note": "Siem Reap not collected: the TADA app gives no quote there. TADA Bike launch there posted 2 Nov",
         "link": "https://www.facebook.com/TADAKHM/posts/pfbid023cG6Y5xk4kGLG2SKawsJfSSEtsAe1CyAvXcrtGbG8Yf6gr6kzJqQj2NG6xadaaJWl"},
    ],
}


# Bike vehicles read straight from each operator's V4 sheet. Matched on time + km, not route id:
# the 11:00 rows (added 17 Dec for 1/5/7 km) have no or repeated route ids. TADA has two bike tiers
# in its newer app: Bike Saver and Bike Fast; Kevin (17 Dec): the "TADA Bike" column is Fast.
BIKE_COLS = [("Grab", "GRAB", "Standard Bike", "GrabBike"),
             # ("TADA", "TADA", "Bike Saver", "Bike Saver"),   # removed from the page (Kevin, 17 Dec)
             ("TADA", "TADA", ("Bike Fast", "TADA Bike"), "Bike Fast")]   # V4 renamed the column to "Bike Fast" on 18 Dec
FIT_TIME = "09:00"   # fit on the full 9:00 route set; other slots are listed, not fitted (Grab ran higher at 11:00 on 17 Dec)


def bike():
    """Bike fares per location (same model as the Fare tab), the zone table, and today's quotes by time slot."""
    v4 = _copy(STUDY, "fare_study_copy.xlsx")
    rows_ = []
    for op, sheet, col, label in BIKE_COLS:
        d = pd.read_excel(v4, sheet_name=sheet)
        d.columns = [str(c).strip() for c in d.columns]
        col = next((c for c in (col if isinstance(col, tuple) else (col,)) if c in d.columns), None)
        if col is None:
            continue
        for r in d.itertuples(index=False):
            r = dict(zip(d.columns, r))
            f = pd.to_numeric(r[col], errors="coerce")
            if pd.isna(r["Location"]) or pd.isna(f) or f <= 0:
                continue
            t = r["Time"].strftime("%H:%M") if hasattr(r["Time"], "strftime") else str(r["Time"])[:5]
            rows_.append((op, label, r["Location"], float(r["KM"]), t, int(f), pd.to_datetime(r["Date"])))
    d = pd.DataFrame(rows_, columns=["op", "service", "loc", "km", "time", "fare", "date"])
    day = d["date"].max()
    d = d[d["date"] == day]
    blocks = []
    for loc in ["PP", "KTI", "SR", "SHV", "KP", "BTB", "PPT", "BV"]:
        g = d[d["loc"] == loc]
        if g.empty:
            continue
        rows = []
        for op, _, _, label in BIKE_COLS:
            t = g[g["service"] == label]
            if t.empty:
                continue
            slot = FIT_TIME if (t["time"] == FIT_TIME).any() else t["time"].min()
            f = t[t["time"] == slot]
            short, long = f[f["km"] < 1], f[f["km"] >= 1]
            if long["km"].nunique() < 2:
                continue
            ft = _fit(long, "km", "fare")
            x, y = long["km"].to_numpy(float), long["fare"].to_numpy(float)
            pred = ft["perKm"] * x + ft["base"]
            r2 = 1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum()
            fee = FEE.get(op, PLATFORM_FEE)
            rows.append({"op": op, "key": label, "service": label, "fee": fee, "time": slot,
                         "min": int(short["fare"].min()) - fee if len(short) else None,
                         "base": ft["base"] - fee, "perKm": ft["perKm"], "r2": round(float(r2), 3),
                         "n": int(len(long) + len(short))})
        keys = [lbl for _, _, _, lbl in BIKE_COLS if (g["service"] == lbl).any()]
        table = []
        for (tm, km), q in g.groupby(["time", "km"]):
            table.append({"time": tm, "km": km, **{r.service: int(r.fare) for r in q.itertuples()}})
        table.sort(key=lambda r: (r["km"], r["time"]))
        blocks.append({"code": loc, "name": LOCATIONS.get(loc, loc), "baseOk": bool(g["km"].min() <= 1),
                       "rows": rows, "cols": [{"key": k, "op": next(o for o, _, _, l in BIKE_COLS if l == k)} for k in keys],
                       "quotes": table, "fitTime": FIT_TIME})
    return {"date": f"{day.day} {day:%b %Y}", "zones": ZONES_2W, "blocks": blocks}
