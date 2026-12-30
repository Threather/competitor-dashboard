"""Group image_reads into one row per promotion. Rebuilds `promotions` and
`promotion_images` from scratch every run (safe to rerun after new reads).

Grouping key (image_reads.promo_key):
  - the promo code when there is one
  - otherwise a fixed key from KEYLESS below (matched on notes / funded_by)
  - PassApp partner-destination coupons all share PASSAPP-PARTNERS
Second codes that only appear in notes ("Same image: GRABFIRST ...") are
pulled out by EXTRA_CODES so they become promotions of their own.

End date rule: the latest printed end date across the promotion's images.
If none was printed: last time it was seen + 30 days, flagged end_estimated=1.

    python build_promotions.py
"""
import json, re, sqlite3, sys, unicodedata
from datetime import date, timedelta
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
DB = Path(__file__).resolve().parent / "data" / "ci.db"
GRACE_DAYS = 30

KEYLESS = [  # (operator, regex on notes/funded_by/image_text, key)
    ("PassApp", r"partner-destination coupon", "PASSAPP-PARTNERS"),
    ("PassApp", r"First-time ABA PAY link", "PASSAPP-ABAPAY"),
    ("Grab", r"Blood-drive vouchers", "DONATION"),
    ("Limi", r"Year-End Offer", "LIMI-YEAREND"),
    ("Limi", r"UMALL", "LIMI-UMALL"),
    ("Limi", r"Starbucks", "LIMI-STARBUCKS"),
    ("Limi", r"new.?(user|rider)|\$8|\$20|weekend coupons", "LIMI-NEWUSER"),
    ("Moove", r"Move Giveaway", "MOVE-GIVEAWAY"),
    ("Moove", r"XANADU", "XANADU"),
    ("Moove", r"0\.99|Monthly Savings|subscription", "MOVE-PACK"),
    ("Moove", r"Telegram", "MOVE-TELEGRAM"),
    ("TADA", r"caps", "TADA-CAPS"),
    ("TADA", r"Survey", "TADA-SURVEY"),
    ("WOWNOW", r"new-rider pack", "WOWNOW-NEWRIDER"),
]
TITLES = {
    "SMARTVIP-GRAB": "SmartVIP Grab code",
    "PASSAPP-ABAPAY": "Link ABA PAY, first time",
    "TADA-NEWRIDER": "New-rider free rides",
    "TADA-NEWRIDER-AIRPORT": "New-rider airport rides",
    "GRABBIKE-NEW": "GrabBike new-rider offer",
    "PASSAPP-PARTNERS": "Partner locations",
    "LIMI-NEWUSER": "New-user bundle",
    "LIMI-UMALL": "Free rides to UMALL prize booth",
    "LIMI-STARBUCKS": "Starbucks drink vouchers",
    "MOVE-PACK": "$0.99 monthly coupon pack",
    "MOVE-TELEGRAM": "Telegram sign-up",
    "MOVE-NEWUSER": "New-customer coupons",
    "MOVE-GIVEAWAY": "Christmas giveaway",
    "LIMI-YEAREND": "Year-End Offer",
    "WING-BOX": "Wing Surprise Box",
    "TADA-CAPS": "Free TADA cap, Siem Reap",
    "TADA-SURVEY": "Heineken survey",
    "WOWNOW-NEWRIDER": "New-rider tuk-tuk pack",
}
# Code-less new-rider offers printed on another code's artwork (found 8 Dec checking the "For"
# column): key -> (operator, text that marks the artwork, terms). Built like EXTRA_CODES.
NEW_RIDER = {
    # marker = text printed on that artwork only (not every image of the main code)
    # TADA 16 Nov caption (re-checked 9 Dec): new users 70% off up to 10,000 x2 to/from KTI & SAI
    # airports; new users 2 free rides to/from any other destination; TADACAR80 for everyone.
    "TADA-NEWRIDER-AIRPORT": ("TADA", "ជិះឥតគិតថ្លៃចំនួន 2", dict(discount_pct=70, cap_riel=10000, uses="2", tier="car",
                              audience="new riders",
                              notes="New users: 70% off up to 10,000 riel, 2 trips to or from Techo (KTI) and "
                                    "Siem Reap-Angkor (SAI) airports. TADA post 16 Nov, no code.")),
    "TADA-NEWRIDER": ("TADA", "ជិះឥតគិតថ្លៃចំនួន 2", dict(discount_pct=100, uses="2", tier="car", audience="new riders",
                      notes="New users: 2 free rides to or from any destination other than the airports. "
                            "No cap printed. TADA post 16 Nov, no code.")),
    # PassApp's new-rider code, first shown publicly on the MEGA1212 artwork (12 Dec). Terms beyond
    # "up to 15,000 riel, new customers only" are not printed.
    "PASSAPP": ("PassApp", "15,000៛ ប្រើកូដ PASSAPP", dict(discount_riel=15000, uses="total", tier="tuk-tuk, car",
                audience="new riders",
                notes="Code PASSAPP: up to 15,000 riel for new customers only (MEGA1212 artwork, 12 Dec). "
                      "Split per ride not printed.")),
    "MOVE-NEWUSER": ("Moove", "កាដូអតិថិជនថ្មី 60% OFF", dict(discount_pct=60, uses="bundle", tier="tuk-tuk, car",
                     audience="new riders",
                     notes="Move new-customer coupon bundle, up to 60% off rides on sign-up (16 Dec artwork). Split not printed.")),
    "GRABBIKE-NEW": ("Grab", "4,000៛ x4", dict(discount_riel=4000, uses="4", tier="bike", audience="new riders",
                     end_date="2026-12-31",
                     notes="New customers 4,000 riel off x4 on GrabBike (printed on the GRABBIKE artwork, no code).")),
}
EXTRA_CODES = {  # code seen only in notes -> its terms
    "KTI20": dict(discount_pct=20, cap_riel=8000, uses="2", tier="car (Standard, Economy)", audience="all riders",
                  start_date="2026-12-29", end_date="2027-01-31",
                  notes="PassApp Airport Transfer to Techo, printed beside KTI50 (29 Dec)."),
    # cap: 24 Dec artwork 3,000; the 29 Dec video says 4,000 in Khmer and English -> latest post
    "NEWYEAR": dict(discount_pct=80, cap_riel=4000, uses="3", tier="tuk-tuk, car", audience="all riders",
                    start_date="2026-12-29", end_date="2027-01-03",
                    notes="PassApp New Year code, printed beside XMAS26 (24 Dec artwork and caption). Latest app version only."),
    "GRABFIRST": dict(discount_pct=70, cap_riel=7000, uses="2", tier="tuk-tuk, bike, car",
                      audience="new riders", end_date="2026-12-31",
                      notes="New-rider code shown beside NOVEMBER, DAYOFF, GRABXMAS, OMTUK26 and the Kampot launch."),
}
# Where a promotion can be used. Anything not listed is "anywhere".
#   destination = only trips to or from a named place
#   province    = only inside a province or city
# Read off each promotion's artwork and caption, 4 Dec 2026.
SCOPE = {
    ("Grab", "CJCC2026"): ("destination", "CJCC, Phnom Penh"),
    ("Grab", "DONATION"): ("destination", "Orchid de Royale"),
    ("Grab", "FRANCOPHONIE"): ("destination", "Francophonie venues"),
    ("Grab", "IFLF2026"): ("destination", "Coconut Park, Koh Norea"),
    ("Grab", "KPSFMIN"): ("destination", "WEE-DC"),
    ("Grab", "MANULIFE"): ("destination", "Royal Palace park, Siem Reap"),
    ("Grab", "WELCOMEKH"): ("destination", "Airports"),
    ("Grab", "RUNWITHGRAB"): ("province", "Siem Reap"),
    ("Grab", "2AIRPORT"): ("destination", "Airports"),
    ("Grab", "XMASRIDE"): ("destination", "AEON Mall Sen Sok City"),
    ("Grab", "MERRYVILLE"): ("destination", "Coconut Park, Koh Norea"),
    ("PassApp", "KTI20"): ("destination", "Techo Airport"),
    ("PassApp", "KTI50"): ("destination", "Techo Airport"),
    ("Limi", "LIMI-YEAREND"): ("province", "Sihanoukville"),
    ("PassApp", "COMFORTSR"): ("province", "Siem Reap"),
    ("Grab", "ECO2SR"): ("province", "Siem Reap"),
    ("Grab", "OMTUK26"): ("province", "Provinces only"),
    ("PassApp", "EMART24"): ("destination", "emart24 stores"),
    ("PassApp", "PASSAPPABA"): ("destination", "ABA Bank branches"),
    ("PassApp", "FRANCOPHONIE"): ("destination", "Koh Pich expo"),
    ("PassApp", "GO2BUS"): ("destination", "Bus stations"),
    ("PassApp", "KHEXPO"): ("destination", "Koh Pich expo"),
    ("PassApp", "PASSAPP-PARTNERS"): ("destination", "Partner places"),
    ("PassApp", "LOVESR"): ("province", "Siem Reap"),
    ("Moove", "MOVE-TELEGRAM"): ("province", "Phnom Penh"),   # 30 Nov: "Phnom Penh only". DDDANCHOR has no place limit (6 Nov reel).
    ("Grab", "SKIPTHEJAM"): ("destination", "Koh Pich (Night Runners HQ)"),
    ("TADA", "SEAFEST"): ("province", "Sihanoukville"),
    ("PassApp", "GO2SEA"): ("province", "Sihanoukville"),
    ("TADA", "FLYTADA"): ("destination", "3 airports"),
    ("Grab", "TIGERKLAHAN"): ("destination", "Tiger Bridge, Walk Street"),
    ("PassApp", "HANUMANXGMZ"): ("destination", "Koh Pich City Hall"),
    ("PassApp", "KENZ"): ("destination", "Chip Mong 271 Mega Mall"),
    ("TADA", "TADA-NEWRIDER-AIRPORT"): ("destination", "Airports"),
    ("TADA", "GLOWINGNIGHT"): ("province", "Siem Reap"),
    ("TADA", "HELLOBIKE"): ("province", "Siem Reap"),
    ("TADA", "TADA-CAPS"): ("province", "Siem Reap"),
    ("TADA", "BIKEDEC"): ("province", "Phnom Penh, Siem Reap"),
    ("Limi", "LIMI-STARBUCKS"): ("destination", "Starbucks, Sihanoukville"),
    ("Limi", "LIMI-UMALL"): ("destination", "UMALL, Sihanoukville"),
    ("Limi", "LIMI-NEWUSER"): ("province", "Sihanoukville"),
}
FIELDS = ["discount_pct", "discount_riel", "cap_riel", "uses", "days", "tier", "audience", "funded_by"]

c = sqlite3.connect(DB)
cols = [r[1] for r in c.execute("pragma table_info(image_reads)")]
if "promo_key" not in cols:
    c.execute("alter table image_reads add column promo_key text")

rows = c.execute("""
  select r.sha256, p.competitor, r.promo_code, r.funded_by, coalesce(r.notes,'') || ' ' || coalesce(r.image_text,'')
  from image_reads r join post_media pm using(sha256) join posts po using(post_uid) join pages p using(page_slug)
  where r.category = 'rider promo' group by r.sha256""").fetchall()
unkeyed = []
for sha, op, code, fund, text in rows:
    key = code
    if not key:
        for kop, pat, k in KEYLESS:
            if op == kop and re.search(pat, f"{fund or ''} {text}", re.I):
                key = k
                break
    if not key:
        unkeyed.append((op, sha[:8], text[:60]))
    c.execute("update image_reads set promo_key=? where sha256=?", (key, sha))

c.executescript("""
drop table if exists promotion_images;
drop table if exists promotions;
create table promotions (
  promo_key TEXT, operator TEXT, title TEXT,
  discount_pct REAL, discount_riel INTEGER, cap_riel INTEGER, uses TEXT, days TEXT,
  tier TEXT, audience TEXT, funded_by TEXT, partners TEXT,
  start_date TEXT, end_date TEXT, end_estimated INTEGER,
  first_seen TEXT, last_seen TEXT, n_images INTEGER, n_posts INTEGER,
  hero_sha256 TEXT, summary TEXT, scope TEXT, place TEXT, PRIMARY KEY (promo_key, operator));
create table promotion_images (promo_key TEXT, operator TEXT, sha256 TEXT, PRIMARY KEY (promo_key, operator, sha256));
""")

def build(key, op, imgs, extra=None):
    """imgs: list of dicts for the images in this promotion."""
    seen = sorted(i["posted"] for i in imgs)
    def pick(f):  # most common non-null value, ties -> latest post
        vals = [i[f] for i in sorted(imgs, key=lambda i: i["posted"], reverse=True) if i[f] not in (None, "")]
        return max(dict.fromkeys(vals), key=vals.count) if vals else None   # not set(): its order is random, so ties flipped between runs
    rec = {f: pick(f) for f in FIELDS}
    # days: keep the most detailed version (one WEEKDAY post omits the 6am-10pm hours)
    dvals = [i["days"] for i in imgs if i["days"]]
    if dvals:
        rec["days"] = max(dvals, key=len)
    if extra:
        rec.update({k: v for k, v in extra.items() if k in FIELDS})
    starts = [i["start_date"] for i in imgs if i["start_date"]]
    ends = [i["end_date"] for i in imgs if i["end_date"]]
    if extra and extra.get("end_date"):
        ends.append(extra["end_date"])
    if extra and extra.get("start_date"):
        starts.append(extra["start_date"])
    end = max(ends) if ends else None
    est = 0
    if not end:
        end = (date.fromisoformat(seen[-1]) + timedelta(days=GRACE_DAYS)).isoformat()
        est = 1
    partners = None
    if key == "PASSAPP-PARTNERS":
        partners = "; ".join(sorted({i["funded_by"] for i in imgs if i["funded_by"]}))
        rec["funded_by"] = "Destination partners"
    hero = max(imgs, key=lambda i: (i["category"] == "rider promo", bool(i["code"]), len(i["image_text"] or ""), i["bytes"]))
    summary = (extra or {}).get("notes") or max((i["notes"] or "" for i in imgs), key=len)
    scope, place = SCOPE.get((op, key), ("anywhere", None))
    c.execute("insert into promotions values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
        key, op, TITLES.get(key, key), rec["discount_pct"], rec["discount_riel"], rec["cap_riel"],
        rec["uses"], rec["days"], rec["tier"], rec["audience"], rec["funded_by"], partners,
        min(starts) if starts else seen[0], end, est, seen[0], seen[-1],
        len(imgs), len({i["post"] for i in imgs}), hero["sha"], summary, scope, place))
    c.executemany("insert or ignore into promotion_images values (?,?,?)", [(key, op, i["sha"]) for i in imgs])

q = """select r.sha256, r.promo_key, p.competitor, po.posted_date, po.post_uid, r.category, r.promo_code,
          r.discount_pct, r.discount_riel, r.cap_riel, r.uses, r.days, r.tier, r.audience, r.funded_by,
          r.start_date, r.end_date, r.notes, r.image_text, m.bytes
   from image_reads r join media m using(sha256) join post_media pm using(sha256)
   join posts po using(post_uid) join pages p using(page_slug)
   where {} group by r.sha256"""
names = ["sha", "key", "op", "posted", "post", "category", "code", "discount_pct", "discount_riel",
         "cap_riel", "uses", "days", "tier", "audience", "funded_by", "start_date", "end_date",
         "notes", "image_text", "bytes"]
groups = {}
for r in c.execute(q.format("r.promo_key is not null")):
    i = dict(zip(names, r))
    groups.setdefault((i["key"], i["op"]), []).append(i)
for (key, op), imgs in groups.items():
    build(key, op, imgs)

# Promotions seen only in the Meta Ad Library (ad-only, never on the page): their terms are read
# onto ad_library rows (category = 'rider promo', promo_key set). If the same code also has posts,
# it is already built above and the ads are left out.
# An advertiser often stops an ad and relaunches the same text under a new library_id; those
# copies (duplicate_of) take the terms read on the original, so the promotion follows the live ad.
_inherit = ("operator", "category", "discount_pct", "discount_riel", "cap_riel", "uses", "days", "tier",
            "audience", "funded_by", "start_date", "end_date", "notes", "promo_key")   # promo_key last: it is the guard
for col in _inherit:
    c.execute(f"""update ad_library set {col} = (select o.{col} from ad_library o where o.library_id = ad_library.duplicate_of)
                  where duplicate_of is not null and promo_key is null""")
built = {(k, o) for k, o in groups}
ad_cols = ["library_id", "promo_key", "operator", "started", "category", "discount_pct", "discount_riel", "cap_riel",
           "uses", "days", "tier", "audience", "funded_by", "start_date", "end_date", "notes", "body", "images"]
ad_groups = {}
for r in c.execute(f"select {', '.join(ad_cols)} from ad_library where category = 'rider promo' and promo_key is not null"):
    a = dict(zip(ad_cols, r))
    ad_groups.setdefault((a["promo_key"], a["operator"]), []).append(a)
for (key, op), ads in ad_groups.items():
    if (key, op) in built:
        continue
    imgs = []
    for a in ads:
        pics = json.loads(a["images"] or "[]")
        imgs.append({"sha": (pics[0].replace("\\", "/").split("/")[-1].split(".")[0] if pics else "ad-" + a["library_id"]),
                     "key": key, "op": op, "posted": a["started"], "post": "ad-" + a["library_id"],
                     "category": "rider promo", "code": key, "image_text": a["body"], "bytes": 0,
                     **{f: a[f] for f in FIELDS + ["start_date", "end_date", "notes"]}})
    TITLES.setdefault(key, key)
    build(key, op, imgs)

for key, (op_, mark, terms) in NEW_RIDER.items():
    imgs = [dict(zip(names, r)) for r in c.execute(
        q.format("r.image_text like ? and p.competitor = ?"), (f"%{mark}%", op_))]
    for i in imgs:  # artwork belongs to the main code; take the new-rider terms instead
        for f in FIELDS + ["end_date"]:
            i[f] = None
    if imgs:
        TITLES.setdefault(key, key)
        build(key, op_, imgs, terms)

for code, terms in EXTRA_CODES.items():
    imgs = [dict(zip(names, r)) for r in c.execute(
        q.format("(r.notes like ? or r.image_text like ?)"), (f"%{code}%", f"%{code}%"))]
    for i in imgs:  # these images belong to another code; use EXTRA terms, not theirs
        for f in FIELDS + ["start_date", "end_date"]:
            i[f] = None
    if imgs:
        build(code, imgs[0]["op"], imgs, terms)

# A guessed end date counts from the last post naming the code, videos included (they have no image, so
# they are not in the groups above). 22 Dec: HELLOBIKE was ended on a guess though a 4 Dec reel still sold it.
WORDS = {"PASSAPP", "BIKE", "WEEKEND", "LUCKY", "NOVEMBER"}   # codes that are also ordinary words
_posts = [(o, d, unicodedata.normalize("NFKC", t or "").upper()) for o, d, t in c.execute(
    "select competitor, posted_date, text from posts join pages using(page_slug)")]
for op, key, seen_ in c.execute("select operator, promo_key, last_seen from promotions where end_estimated = 1").fetchall():
    if key in WORDS or "-" in key:
        continue
    last = max([d for o, d, t in _posts if o == op and re.search(rf"(?<![#\w]){re.escape(key)}(?!\w)", t)] + [seen_])
    c.execute("update promotions set last_seen = ?, end_date = ? where operator = ? and promo_key = ?",
              (last, (date.fromisoformat(last) + timedelta(days=GRACE_DAYS)).isoformat(), op, key))

# Corrections from re-reading the artwork and captions (9 Dec). Each says what the source says.
CORRECTIONS = {
    ("PassApp", "WEEKEND"): dict(days="Fri-Sun"),        # caption: every Friday, Saturday & Sunday
    ("TADA", "TADACAR80"): dict(days=None, audience="all riders"),
    ("PassApp", "PASSAPPABA"): dict(start_date="2026-10-13", end_date="2027-04-12", end_estimated=0),
    ("Grab", "SKIPTHEJAM"): dict(tier="bike", days="Tue 5:30pm-10:30pm"),   # caption 14 Dec: GrabBike, 5:30-10:30pm
    ("PassApp", "PASSAPP"): dict(end_date="2026-12-31", end_estimated=1),   # Kevin 14 Dec: no end printed; 12-13 Dec on the artwork is MEGA1212's. Assume December.
    # 22 Dec audit: real first post of long-running offers
    ("Grab", "GRABXABA"): dict(start_date="2026-08-04"),
    ("Grab", "GRABNEW26"): dict(start_date="2026-10-16"),
    ("TADA", "DDDANCHOR"): dict(start_date="2026-10-16"),   # first posted 16 Oct; back on 25 Dec
    ("TADA", "TADAWIN2"): dict(start_date="2026-10-14"),
    # Limi: every sign-up post since 16 Dec offers a $9.50 coupon in food adverts; the ride bundle was last posted 1 Dec
    ("Limi", "LIMI-NEWUSER"): dict(last_seen="2026-12-01", end_date="2026-12-15", end_estimated=1),
    ("PassApp", "SAFERIDE"): dict(days="Fri-Sun 8pm-5am"),   # Kevin 22 Dec: use the latest post (28 Nov reel, 8pm-5am); 14 Nov said 5pm-6am
    ("Grab", "LUCKY"): dict(end_date="2026-11-30", end_estimated=0, tier="tuk-tuk, bike, car (SaveLuy)"),
                                                         # caption 18 Nov: valid until 30 Nov; GrabBike, Standard TukTuk, SaveLuy Car only
                                                         # PassApp's own ad (Ad Library, 4 Dec) prints 13 Oct 2026 - 12 Apr 2027  # 16 Nov: new & existing users, no day limit;
                                                         # the 5 Dec repost only headlines "weekend"
}
# Standing codes (14 Dec): reposted roughly monthly since August with no end date ever printed,
# so "30 days after the last post" wrongly ends them. They stay running ("open") until a post or
# Kevin says they ended. Evidence: WEEKEND ad started 10 Dec; SAFERIDE video 28 Nov; WEEKDAY Aug-Nov.
STANDING = [("PassApp", "WEEKDAY"), ("PassApp", "WEEKEND"), ("PassApp", "SAFERIDE")]
for op, key in STANDING:
    CORRECTIONS.setdefault((op, key), {}).update(end_date="2099-12-31", end_estimated=1)

for (op, key), fix in CORRECTIONS.items():
    for f, v in fix.items():
        c.execute(f"update promotions set {f} = ? where operator = ? and promo_key = ?", (v, op, key))

c.commit()
today = date.today().isoformat()
print(f"promotions {c.execute('select count(*) from promotions').fetchone()[0]}  "
      f"(from {len(rows)} promo images)")
print(f"active on {today}: {c.execute('select count(*) from promotions where end_date >= ?', (today,)).fetchone()[0]}  "
      f"of which end estimated: {c.execute('select count(*) from promotions where end_date >= ? and end_estimated=1', (today,)).fetchone()[0]}")
for op, n in c.execute("select operator, count(*) from promotions group by 1 order by 2 desc"):
    print(f"  {op:8} {n}")
if unkeyed:
    print("NOT GROUPED (no code, no rule):")
    for u in unkeyed:
        print("  ", u)
