"""
Scraping and Excel output.

Scraping:  CEF daily PDFs -> BASIC FUEL PRICE row + WHOLESALE PRICE row.
Excel:     read the last row of 'BFP - Diesel.xlsx' and append new rows.

Rows are written straight into the sheet XML, so the chart, styles and
everything else in the workbook stay exactly as they were. A backup copy is
saved in backups/ before every write.

Sheet1 columns:
A Date | B PETROL 95 ULP | C PETROL 93 ULP & LRP | D DIESEL 0.05% | E DIESEL 0.005%
F ILL. PAR. | G Wholesale DIESEL 0.05% | H Diesel Gauteng 10C (formula) | I Wholesale DIESEL 0.005%
"""
import io
import os
import re
import shutil
import time
import zipfile
from datetime import date, datetime, timedelta
from xml.sax.saxutils import escape

import requests
import pdfplumber

SHEET_XML = "xl/worksheets/sheet1.xml"          # Sheet1
BASE_URL = "https://cefgroup.co.za/wp-content/uploads"
NUM = re.compile(r"[0-9,]+\.[0-9]{3}")


# ══════════════════════════════════════════════════════════════════════════════
# Scraping
# ══════════════════════════════════════════════════════════════════════════════
def fetch_pdf_text(day):
    """Text of page 1 of the CEF daily PDF for a day, or None if not published.

    Month-end files are often uploaded the next morning, so they sit in the
    following month's folder: try the day's own folder first, then the next one.
    """
    name = f"Daily-{day:%d}-{day:%m}-{day:%Y}.pdf"
    nxt = (day.replace(day=1) + timedelta(days=32)).replace(day=1)
    for folder in (f"{day:%Y}/{day:%m}", f"{nxt:%Y}/{nxt:%m}"):
        try:
            r = requests.get(f"{BASE_URL}/{folder}/{name}",
                             headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
            if r.status_code != 200:
                continue
            with pdfplumber.open(io.BytesIO(r.content)) as pdf:
                return pdf.pages[0].extract_text() or None
        except Exception as e:
            print(f"        ! {day}: {e}")
    return None


def parse_row(text, label, min_values):
    """Numbers (3 decimals) on the first line containing `label`."""
    for line in text.split("\n"):
        if label in line.upper():
            vals = NUM.findall(line)
            if len(vals) >= min_values:
                return [float(v.replace(",", "")) for v in vals]
    return None


def scrape_day(day):
    """(bfp[5], wholesale[2+]) for a day; either may be None."""
    text = fetch_pdf_text(day)
    if not text:
        return None, None
    bfp = parse_row(text, "BASIC FUEL PRICE", 5)
    wholesale = parse_row(text, "WHOLESALE PRICE AS FROM", 2)
    return (bfp[:5] if bfp else None), wholesale


def weekdays(start, end):
    d = start
    while d <= end:
        if d.weekday() < 5:
            yield d
        d += timedelta(days=1)


def scrape_range(start, end, wholesale_05=None, wholesale_005=None, pause=0.2):
    """Scrape every weekday from start to end; returns a list of row records.

    The wholesale price changes about once a month, so when a day's PDF has no
    wholesale row the last known price is carried forward (seeded from the
    workbook's last row).
    """
    records = []
    for day in weekdays(start, end):
        bfp, wholesale = scrape_day(day)
        if wholesale:
            wholesale_05, wholesale_005 = wholesale[0], wholesale[1]
        if not bfp:
            print(f"        {day}  no BFP published")
            continue
        note = "" if wholesale else "  (wholesale carried forward)"
        records.append({
            "Date": day.isoformat(),
            "P95": bfp[0], "P93": bfp[1], "D005": bfp[2], "D0005": bfp[3], "ILL": bfp[4],
            "WD005": wholesale_05, "WD0005": wholesale_005,
        })
        print(f"        {day}  D0.05% {bfp[2]:>9.3f}  D0.005% {bfp[3]:>9.3f}  "
              f"Wholesale {wholesale_05} / {wholesale_005}{note}")
        time.sleep(pause)
    return records


# ══════════════════════════════════════════════════════════════════════════════
# Excel output (direct XML, keeps the chart and formatting intact)
# ══════════════════════════════════════════════════════════════════════════════
def _read_book(path):
    with zipfile.ZipFile(path) as z:
        files = {n: z.read(n) for n in z.namelist()}
        infos = {i.filename: i for i in z.infolist()}
    return files, infos


def _shared_strings(files):
    xml = files.get("xl/sharedStrings.xml", b"").decode("utf-8")
    return ["".join(re.findall(r"<t[^>]*>([^<]*)</t>", si))
            for si in re.findall(r"<si>(.*?)</si>", xml, re.S)]


def _cell_value(cell_xml, sst):
    v = re.search(r"<v>([^<]*)</v>", cell_xml)
    if 't="s"' in cell_xml and v:
        return sst[int(v.group(1))]
    t = re.search(r"<is>.*?<t[^>]*>([^<]*)</t>", cell_xml, re.S)
    if t:
        return t.group(1)
    return v.group(1) if v else None


def _last_row(sheet, sst):
    num, body = re.findall(r'<row r="(\d+)"[^>]*>(.*?)</row>', sheet, re.S)[-1]
    cells = dict(re.findall(r'<c r="([A-Z]+)\d+"([^>]*>.*?</c>|[^>]*/>)', body, re.S))
    get = lambda col: _cell_value(cells.get(col, ""), sst)
    last_date = get("A")
    if re.fullmatch(r"\d+(\.0+)?", str(last_date)):          # Excel serial date
        last_date = (date(1899, 12, 30) + timedelta(days=int(float(last_date)))).isoformat()
    return {
        "row": int(num),
        "date": datetime.strptime(str(last_date)[:10], "%Y-%m-%d").date(),
        "wholesale_05": float(get("G")) if get("G") else None,
        "wholesale_005": float(get("I")) if get("I") else None,
    }


def last_row(path):
    """Row number, date and wholesale prices of the workbook's last row."""
    files, _ = _read_book(path)
    return _last_row(files[SHEET_XML].decode("utf-8"), _shared_strings(files))


def _h_formula_template(sheet):
    """The Gauteng 10C formula, taken from the last explicit formula in column H."""
    found = re.findall(r'<c r="H(\d+)"[^>]*><f[^>]*>([^<]+)</f>', sheet)
    if not found:
        return "G{r}-87.1+107.5"
    row, f = found[-1]
    return re.sub(rf"([A-Z]+){row}\b", r"\g<1>{r}", f)


def _h_value(template, g):
    expr = template.replace("G{r}", repr(g))
    return eval(expr, {"__builtins__": {}}) if re.fullmatch(r"[0-9.+\-*/() ]+", expr) else None


def _row_xml(r, rec, h_tmpl):
    num = lambda col, v: f'<c r="{col}{r}"><v>{v!r}</v></c>' if v is not None else ""
    cells = [f'<c r="A{r}" t="inlineStr"><is><t>{escape(rec["Date"])}</t></is></c>']
    for col, key in zip("BCDEFG", ["P95", "P93", "D005", "D0005", "ILL", "WD005"]):
        cells.append(num(col, rec[key]))
    hv = _h_value(h_tmpl, rec["WD005"]) if rec["WD005"] is not None else None
    cached = f"<v>{round(hv, 6)!r}</v>" if hv is not None else ""
    cells.append(f'<c r="H{r}"><f>{escape(h_tmpl.format(r=r))}</f>{cached}</c>')
    cells.append(num("I", rec["WD0005"]))
    return f'<row r="{r}" spans="1:9">{"".join(cells)}</row>'


def append_rows(path, records, backup_dir):
    """Append records to Sheet1. Returns (first_row, last_row, backup_path).

    Raises PermissionError if the workbook is open in Excel.
    """
    files, infos = _read_book(path)
    sheet = files[SHEET_XML].decode("utf-8")
    last = _last_row(sheet, _shared_strings(files))
    tmpl = _h_formula_template(sheet)

    new_xml, r = [], last["row"]
    for rec in records:
        r += 1
        new_xml.append(_row_xml(r, rec, tmpl))
    sheet = sheet.replace("</sheetData>", "".join(new_xml) + "</sheetData>", 1)
    sheet = re.sub(r'<dimension ref="A1:([A-Z]+)\d+"/>', rf'<dimension ref="A1:\g<1>{r}"/>',
                   sheet, count=1)
    files[SHEET_XML] = sheet.encode("utf-8")

    # Ask Excel to recalculate the new formulas when the file is opened.
    wb = files["xl/workbook.xml"].decode("utf-8")
    if "fullCalcOnLoad" not in wb:
        wb = re.sub(r"<calcPr([^>]*?)/>", r'<calcPr\1 fullCalcOnLoad="1"/>', wb, count=1)
        files["xl/workbook.xml"] = wb.encode("utf-8")

    os.makedirs(backup_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(path))[0]
    backup = os.path.join(backup_dir, f"{stem} {datetime.now():%Y%m%d-%H%M%S}.xlsx")
    shutil.copy2(path, backup)

    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            zi = zipfile.ZipInfo(name, date_time=infos[name].date_time)
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, data)
    try:
        os.replace(tmp, path)
    except PermissionError:
        os.remove(tmp)
        raise
    return last["row"] + 1, r, backup


# ══════════════════════════════════════════════════════════════════════════════
# Routine steps (called by main.py)
# ══════════════════════════════════════════════════════════════════════════════
def scrape_since(last, end):
    """Scrape every weekday after the workbook's last date up to `end`."""
    start = last['date'] + timedelta(days=1)
    if start > end:
        print('        Already up to date.')
        return []
    print(f'        Weekdays {start} → {end}')
    records = scrape_range(start, end, last['wholesale_05'], last['wholesale_005'])
    if not records:
        print('        Nothing new to add.')
    return records


def save_records(path, records, backup_dir, dry_run=False):
    """Append the scraped rows to the workbook (or just report them on a dry run)."""
    if not records:
        print('        Nothing to append.')
        return
    if dry_run:
        print(f'        Dry run: {len(records)} row(s) would be appended. Nothing written.')
        return
    try:
        first, lastrow, backup = append_rows(path, records, backup_dir)
    except PermissionError:
        raise SystemExit(f"        Can't write the workbook: close '{os.path.basename(path)}' "
                         f"in Excel and run again.")
    print(f'        Appended {len(records)} row(s) → rows {first}-{lastrow}  '
          f'(backup: {os.path.basename(backup)})')
