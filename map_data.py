"""Map + "cheapest if I ride now" data for the dashboard. Called by build_dashboard.py.

Python decides every rule here; the app only does price - discount for the distance picked.

Prices: least-squares fit on the MINIMUM quoted fare at each distance, Phnom Penh routes only,
before discount, no fees. Source: All City Pricing Study.xlsx, sheet All Province, last WINDOW_DAYS
days. 3W = PassApp Rickshaw / Grab Tuk Tuk / TADA Tuk Tuk; 4W = PassApp Standard / Grab Standard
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
STUDY = WF + r"\All City Pricing Study.xlsx"   # Product Ops > Fare_Study_List, saved locally
WINDOW_DAYS = 8                    # the last week of collection
PRICED = ["PassApp", "Grab", "TADA"]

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
PROVINCES = {"Siem Reap": [13.3633, 103.8564], "Sihanoukville": [10.627, 103.522]}
DAYS = {"mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6, "sun": 0}


def _fit(df, dcol, fcol):
    m = df.groupby(dcol)[fcol].min().reset_index()
    x, y = m[dcol].to_numpy(float), m[fcol].to_numpy(float)
    b, a = np.polyfit(x, y, 1)
    return {"base": int(round(a)), "perKm": int(round(b))}


def fares():
    """Latest week of the pricing study (All Province sheet), Phnom Penh only."""
    tmp = Path(tempfile.gettempdir()) / "all_city_pricing_copy.xlsx"
    try:
        shutil.copyfile(STUDY, tmp)
    except PermissionError:                # Excel holds it open; Windows' own copy still works
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"Copy-Item -LiteralPath '{STUDY}' -Destination '{tmp}' -Force"], check=True)
    d = pd.read_excel(tmp, sheet_name="All Province")
    d.columns = [str(c).strip() for c in d.columns]
    d["Report Date"] = pd.to_datetime(d["Report Date"], errors="coerce")
    d = d[(d["Location"] == "PP") & (d["Report Date"] > d["Report Date"].max() - pd.Timedelta(days=WINDOW_DAYS))]
    # the slider may only cover distances we measured -- beyond them the line is a guess
    out = {"3W": {}, "4W": {}, "km": [float(d["Distance (KM)"].min()), float(d["Distance (KM)"].max())]}
    for tier, pa_service in (("3W", "Rickshaw"), ("4W", "Standard")):
        s = d[d["Service type Passapp"] == pa_service]
        for op, col in (("PassApp", "PA Fare"), ("Grab", "Grab Fare"), ("TADA", "Tada Fare")):
            t = s.assign(**{col: pd.to_numeric(s[col], errors="coerce")}).dropna(subset=[col])
            if t["Distance (KM)"].nunique() >= 3:
                out[tier][op] = _fit(t, "Distance (KM)", col) | {
                    "src": f"{t['Report Date'].min().day} {t['Report Date'].min():%b}–{t['Report Date'].max().day} {t['Report Date'].max():%b}"}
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


def build(promos, today, draws, paid, fmt_date):
    """promos: rows of the promotions table (dicts). Returns the 'map' block of data.json."""
    _load_links()
    live = [p for p in promos if p["end_date"] >= today and (p["start_date"] or p["first_seen"]) <= today]
    rules, pins, circles, unplaced = [], {}, {}, []
    for p in live:
        op, key = p["operator"], p["promo_key"]
        aud = (p["audience"] or "").lower()
        txt = ("%d%% off, max %s" % (p["discount_pct"], f"{int(p['cap_riel']):,}") if p["discount_pct"] and p["cap_riel"]
               else f"{int(p['discount_riel']):,} off" if p["discount_riel"] else None)
        where = None
        if p["scope"] == "destination":
            if p["partners"]:
                where = "kind:partner"
                for n in p["partners"].split("; "):
                    if n in PLACES:
                        pins.setdefault(n, []).append(f"{op} {p['title']} · {txt}")
            elif (p["place"] or "") in GROUPS:
                where = "kind:" + GROUPS[p["place"]]
                for n, v in PLACES.items():
                    if v.get("kind") == GROUPS[p["place"]]:
                        pins.setdefault(n, []).append(f"{op} {key} · {txt}")
            elif (p["place"] or "") in PLACES:
                where = p["place"]
                pins.setdefault(where, []).append(f"{op} {key} · {txt}")
            else:
                unplaced.append(f"{p['place']} ({op} {key})")
                continue                       # destination we cannot place
        elif p["scope"] == "province":
            for prov in PROVINCES:
                if prov in (p["place"] or ""):
                    circles.setdefault(prov, []).append({"op": op, "text": f"{key} · {txt or p['title']}"})
            continue                           # no province prices, so no calculator rule
        if op not in PRICED or not txt or key in draws or key in paid:
            continue
        if not (aud.startswith("all") or aud.startswith("existing") or ("new" in aud and "existing" not in aud)):
            continue                           # card holders, Telegram sign-ups...
        t = _tiers(p["tier"])
        if not t:
            continue
        rules.append({"op": op, "code": key if p["promo_key"] == key and not p["partners"] else p["title"],
                      "tiers": t, "pct": p["discount_pct"], "cap": p["cap_riel"], "flat": p["discount_riel"],
                      "days": _days(p["days"]), "newOnly": "new" in aud and "existing" not in aud,
                      "where": where, "uses": _uses(p["uses"]), "ends": fmt_date(p["end_date"])})
    places = [{"name": n, "ll": PLACES[n]["ll"], "kind": PLACES[n].get("kind"),
               "province": PLACES[n].get("province", False),
               "ops": sorted({s.split(" ")[0] for s in lines}), "lines": lines} for n, lines in pins.items()]
    partners = next((p["partners"].split("; ") for p in live if p["partners"]), [])
    return {
        "fares": fares(),
        "rules": rules,
        "places": places,
        "provinces": [{"name": n, "ll": PROVINCES[n], "promos": v} for n, v in circles.items()],
        "unmapped": [n for n in partners if n not in PLACES],
        "unplaced": unplaced,
    }
