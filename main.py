"""
BFP Diesel routine — run this.

Step by step; every function lives in its own module:
  scraper.py   scraping the CEF PDFs and writing to the workbook   (steps 1–3)
  analysis.py  gap model and next month's projection               (step 4)
  graphs.py    charts                                              (step 5)

Usage:
    python main.py                 # full routine
    python main.py --dry-run       # scrape and print, don't write the workbook
    python main.py --graphs-only   # skip scraping, just redo analysis and charts
    python main.py --no-graphs     # update the workbook and print the analysis only
    python main.py --styles        # also save a sheet comparing the projection styles
    python main.py --end 2026-10-31
"""
import argparse
import os
from datetime import date, datetime

import scraper
import analysis
import graphs

# ── Settings ─────────────────────────────────────────────────────────────────
HERE = os.path.dirname(os.path.abspath(__file__))
WORKBOOK = os.path.join(HERE, 'BFP - Diesel.xlsx')
BACKUP_DIR = os.path.join(HERE, 'backups')
GRAPH_DIR = os.path.join(HERE, 'Graph')

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--end', help='last date to scrape, YYYY-MM-DD (default: today)')
ap.add_argument('--dry-run', action='store_true', help="scrape and print, don't write")
ap.add_argument('--graphs-only', action='store_true', help='skip scraping')
ap.add_argument('--no-graphs', action='store_true', help='skip chart generation')
ap.add_argument('--styles', action='store_true', help='save the projection styles sheet')
args = ap.parse_args()

END = datetime.strptime(args.end, '%Y-%m-%d').date() if args.end else date.today()
os.chdir(HERE)

if not args.graphs_only:
    # ── Step 1  Where the workbook stops ─────────────────────────────────────
    last = scraper.last_row(WORKBOOK)
    print(f"Step 1  Workbook last row: {last['row']} ({last['date']})")

    # ── Step 2  Scrape the missing weekdays from CEF ─────────────────────────
    print('Step 2  Scraping CEF daily prices')
    records = scraper.scrape_since(last, END)

    # ── Step 3  Append the new rows to the workbook ──────────────────────────
    print('Step 3  Updating the workbook')
    scraper.save_records(WORKBOOK, records, BACKUP_DIR, dry_run=args.dry_run)

# ── Step 4  Analysis: gap model and next month's projection ──────────────────
print('Step 4  Analysis')
df, gm, proj = analysis.run(WORKBOOK)

# ── Step 5  Charts into Graph/ (file names start with today's date) ──────────
if not args.no_graphs:
    print('Step 5  Generating charts')
    graphs.generate_all(df, gm, proj, GRAPH_DIR, styles_sheet=args.styles)

print('\nDone.')
