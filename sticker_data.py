"""Totals for the Sticker survey tab, from the field team's Google Sheet.

build_dashboard.py calls build(). Run on its own it writes a scratch copy, previews/sticker/data.json.

Only totals leave this file -- never staff names (PIC_*) or photo links. The sheet's address is
in data/sticker_source.txt (not in git), because the sheet itself holds both.
Raw rows are used for every month: duplicates are only marked 4 May - 12 Aug.
"""
import io
import json
import os
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
NAMES = {"PassApp": "PassApp", "Grab": "Grab", "Tada": "TADA", "Non-Sticker": "No sticker"}   # the rest = Other
SHOW = ["PassApp", "Grab", "TADA", "No sticker"]
# Group by Sub_Location, not Sub_Location_Category: that column files Battambang under "Office Building".
# Canadia Bank and Preah Norodom are 17 m apart, one junction: one pin.
MONUMENT = "Independence Monument"
PLACES = {
    MONUMENT: ("Phnom Penh", [11.552690, 104.928762]),
    "Pochentong Airport": ("Phnom Penh", [11.557260, 104.848620]),
    "Phsa Lue Market": ("Sihanoukville", [10.623001, 103.529372]),
    "Old Market": ("Siem Reap", [13.353527, 103.855955]),
    "National Road 5": ("Poipet", [13.655874, 102.559128]),
    "Durian Circle": ("Kampot", [10.610977, 104.181463]),
    "Market": ("Battambang", [13.103581, 103.197802]),
}


def split(rows):
    k = rows["op"].value_counts()
    total = int(len(rows))
    counts = {o: int(k.get(o, 0)) for o in [*SHOW, "Other"]}
    return {"n": total, "counts": counts, "share": {o: round(v / total * 100, 1) for o, v in counts.items()}}


def build():
    # Google can take minutes: STICKER_CSV=<file> uses a copy already downloaded, and a stalled
    # download gives up after 60 s without data (build_dashboard.py then keeps the last totals)
    src = os.environ.get("STICKER_CSV")
    if not src:
        url = (ROOT / "data" / "sticker_source.txt").read_text().strip()
        src = io.BytesIO(urllib.request.urlopen(url, timeout=60).read())
    d = pd.read_csv(src, usecols=["Date Record", "Sticker_Category", "Sub_Location"])
    d["date"] = pd.to_datetime(d["Date Record"], format="%m/%d/%Y")
    d["place"] = d["Sub_Location"].replace(
        {"Canadia Bank Vimean Ekareach": MONUMENT, "Preah Norodom Blvd 41": MONUMENT})
    new = set(d["place"]) - set(PLACES)
    if new:
        raise SystemExit(f"new place in the sheet, add it to PLACES: {new}")
    d["op"] = d["Sticker_Category"].map(NAMES).fillna("Other")
    d["month"] = d["date"].dt.to_period("M")
    pp = d[d["place"].map(lambda p: PLACES[p][0]) == "Phnom Penh"]
    last = d["date"].max()
    months = []
    for m in pd.period_range(d["month"].min(), d["month"].max(), freq="M"):   # keeps April 2026 as a gap
        rows, every = pp[pp["month"] == m], d[d["month"] == m]
        name, first = m.strftime("%B"), d["date"].min()
        partial = m == last.to_period("M") and last.day < m.days_in_month
        period = (f"1–{last.day} {name} {m.year}" if partial else
                  f"from {first.day} {name} {m.year}" if m == first.to_period("M") else f"{name} {m.year}")
        months.append({"key": str(m), "label": m.strftime("%b"), "name": name, "year": m.year, "period": period, "partial": bool(partial),
                       "places": [{"name": p, "city": city, "ll": ll, **split(every[every["place"] == p])}
                                  for p, (city, ll) in PLACES.items() if (every["place"] == p).any()],
                       "missing": [city for p, (city, _) in PLACES.items() if len(every) and not (every["place"] == p).any()],
                       **(split(rows) if len(rows) else {"n": 0, "counts": None, "share": None})})
    return {"to": f"{last.day} {last.strftime('%b %Y')}", "ops": SHOW, "months": months}


if __name__ == "__main__":
    s = build()
    data = json.loads((ROOT / "docs" / "data.json").read_text(encoding="utf-8"))
    out = ROOT / "previews" / "sticker"
    out.mkdir(parents=True, exist_ok=True)
    (out / "data.json").write_text(json.dumps({**data, "sticker": s}, ensure_ascii=False), encoding="utf-8")
    for m in s["months"]:
        print(m["label"], m["year"], m["n"], m["share"])
