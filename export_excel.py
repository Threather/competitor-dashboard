"""Export ci.db to social_posts.xlsx -- one row per post, newest first.

Image links are relative (data/media/...), so they open as long as the
workbook stays in this folder next to data/. Rerun after every scrape.
"""
import sqlite3
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT / "social_posts.xlsx"
ORDER = ["PassApp", "Grab", "TADA", "WOWNOW", "Moove", "Limi"]

c = sqlite3.connect(DATA / "ci.db")
rows = c.execute("""
  select po.posted_date, p.competitor, po.page_slug, po.type, po.text, po.post_url,
         po.video_url, po.disappeared_at, po.post_uid
  from posts po join pages p using(page_slug)
  order by po.posted_date desc, p.competitor""").fetchall()

imgs = {}
for uid, page, sha, ext, size in c.execute("""
  select pm.post_uid, po.page_slug, m.sha256, ltrim(m.ext,'.'), m.bytes
  from post_media pm join media m using(sha256) join posts po using(post_uid)
  order by pm.post_uid, m.bytes desc"""):
    p = DATA / "media" / page / sha[:2] / f"{sha}.{ext}"
    if p.exists():
        imgs.setdefault(uid, []).append(p.relative_to(ROOT).as_posix())

wb = Workbook()
ws = wb.active
ws.title = "Posts"
head = ["Date", "Operator", "Page", "Type", "Caption", "Post link",
        "Image 1", "Image 2", "Image 3", "Images", "Video", "Removed from page"]
ws.append(head)
link = Font(color="0563C1", underline="single")
for date, comp, page, typ, text, url, video, gone, uid in rows:
    im = imgs.get(uid, [])
    ws.append([date, comp, page, typ, (text or "").strip(), None,
               None, None, None, len(im), None, gone])
    r = ws.max_row
    if url:
        ws.cell(r, 6, "Open post").hyperlink = url
        ws.cell(r, 6).font = link
    for i, p in enumerate(im[:3]):
        cell = ws.cell(r, 7 + i, "Open image")
        cell.hyperlink = p
        cell.font = link
    if video:
        ws.cell(r, 11, "Open video").hyperlink = video
        ws.cell(r, 11).font = link

widths = [11, 10, 20, 9, 80, 11, 11, 11, 11, 8, 11, 12]
for i, w in enumerate(widths, 1):
    ws.column_dimensions[get_column_letter(i)].width = w
for cell in ws[1]:
    cell.font = Font(bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="27272A")
wrap = Alignment(wrap_text=True, vertical="top")
top = Alignment(vertical="top")
for row in ws.iter_rows(min_row=2):
    for cell in row:
        cell.alignment = wrap if cell.column == 5 else top
for r in range(2, ws.max_row + 1):
    ws.row_dimensions[r].height = 60
ws.freeze_panes = "A2"
ws.auto_filter.ref = ws.dimensions

# Summary: posts per operator per month
s = wb.create_sheet("Summary")
months = [m for (m,) in c.execute(
    "select distinct substr(posted_date,1,7) from posts where posted_date is not null order by 1")]
counts = {(o, m): n for o, m, n in c.execute("""
  select p.competitor, substr(posted_date,1,7), count(*)
  from posts po join pages p using(page_slug) group by 1,2""")}
ops = [o for o in ORDER if any(k[0] == o for k in counts)] + \
      sorted({k[0] for k in counts} - set(ORDER))
s.append(["Posts per month"] + months + ["Total"])
for o in ops:
    vals = [counts.get((o, m), 0) for m in months]
    s.append([o] + vals + [sum(vals)])
for cell in s[1]:
    cell.font = Font(bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="27272A")
s.column_dimensions["A"].width = 18
s.append([])
s.append(["Note: count of Facebook posts on each operator's pages. Image links open files in data/media, so keep this workbook in the Competitor Social folder."])

# Image reads: one row per read image, ride-related only (not-ride rows stay in the db)
ir = wb.create_sheet("Image reads")
ir_head = ["Date", "Operator", "Category", "Promo code", "Discount %", "Discount riel",
           "Cap riel", "Uses", "Days", "Tier", "Audience", "Start", "End", "Funded by",
           "Notes", "Text in image", "Image", "Post link", "How read"]
ir.append(ir_head)
for (d, comp, cat, code, pct, riel, cap, uses, days, tier, aud, st, en, fund, notes, txt,
     page, sha, ext, url, how) in c.execute("""
  select po.posted_date, p.competitor, r.category, r.promo_code, r.discount_pct, r.discount_riel,
         r.cap_riel, r.uses, r.days, r.tier, r.audience, r.start_date, r.end_date, r.funded_by,
         r.notes, r.image_text, po.page_slug, r.sha256, ltrim(m.ext,'.'), po.post_url, r.read_by
  from image_reads r join media m using(sha256)
  join post_media pm using(sha256) join posts po using(post_uid) join pages p using(page_slug)
  where r.category != 'not ride'
  group by r.sha256
  order by po.posted_date desc, p.competitor"""):
    how = {"claude": "image read", "claude-caption": "from caption"}.get(how, how)
    ir.append([d, comp, cat, code, pct, riel, cap, uses, days, tier, aud, st, en, fund,
               notes, txt, None, None, how])
    r = ir.max_row
    p = DATA / "media" / page / sha[:2] / f"{sha}.{ext}"
    if p.exists():
        ir.cell(r, 17, "Open image").hyperlink = p.relative_to(ROOT).as_posix()
        ir.cell(r, 17).font = link
    if url:
        ir.cell(r, 18, "Open post").hyperlink = url
        ir.cell(r, 18).font = link
for i, w in enumerate([11, 10, 12, 14, 10, 12, 10, 14, 14, 18, 18, 11, 11, 18, 50, 50, 11, 11, 12], 1):
    ir.column_dimensions[get_column_letter(i)].width = w
for cell in ir[1]:
    cell.font = Font(bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="27272A")
for row in ir.iter_rows(min_row=2):
    for cell in row:
        cell.alignment = wrap if cell.column in (15, 16) else top
ir.freeze_panes = "A2"
ir.auto_filter.ref = ir.dimensions

wb._sheets = [wb["Summary"], wb["Image reads"], wb["Posts"]]
wb.save(OUT)
print(f"wrote {OUT.name}: {len(rows)} posts, {sum(len(v) for v in imgs.values())} image links")
