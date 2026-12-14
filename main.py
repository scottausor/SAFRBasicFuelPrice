"""
BFP Diesel routine — run this.

  Step 1  Find the last date in 'BFP - Diesel.xlsx'
  Step 2  Scrape CEF daily prices from the next weekday up to today
  Step 3  Append the new rows to the workbook
  Step 4  Generate the charts into Graph/ (file names start with today's date)

Usage:
    python main.py                 # full routine
    python main.py --dry-run       # scrape and print, don't write the workbook
    python main.py --graphs-only   # skip scraping, just redraw the charts
    python main.py --no-graphs     # update the workbook only
    python main.py --end 2026-10-31
"""
import argparse
import os
import sys
from datetime import date, datetime, timedelta

import scraper
import graphs

HERE = os.path.dirname(os.path.abspath(__file__))
WORKBOOK = os.path.join(HERE, 'BFP - Diesel.xlsx')
BACKUP_DIR = os.path.join(HERE, 'backups')
GRAPH_DIR = os.path.join(HERE, 'Graph')


def update_workbook(end, dry_run):
    # Step 1 — where the workbook stops
    last = scraper.last_row(WORKBOOK)
    start = last['date'] + timedelta(days=1)
    print(f"Step 1  Workbook last row: {last['row']} ({last['date']})")
    if start > end:
        print('        Already up to date.')
        return

    # Step 2 — scrape the missing days
    print(f'Step 2  Scraping weekdays {start} → {end}')
    records = scraper.scrape_range(start, end, last['wholesale_05'], last['wholesale_005'])
    if not records:
        print('        Nothing new to add.')
        return

    # Step 3 — append to the workbook
    if dry_run:
        print(f'Step 3  Dry run: {len(records)} row(s) would be appended. Nothing written.')
        return
    try:
        first, lastrow, backup = scraper.append_rows(WORKBOOK, records, BACKUP_DIR)
    except PermissionError:
        sys.exit("Step 3  Can't write the workbook: close 'BFP - Diesel.xlsx' in Excel and run again.")
    print(f'Step 3  Appended {len(records)} row(s) → rows {first}-{lastrow}  '
          f'(backup: {os.path.relpath(backup, HERE)})')


def make_graphs():
    print(f'Step 4  Generating charts → {os.path.relpath(GRAPH_DIR, HERE)}/')
    graphs.generate_all(WORKBOOK, GRAPH_DIR)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--end', help='last date to scrape, YYYY-MM-DD (default: today)')
    ap.add_argument('--dry-run', action='store_true', help="scrape and print, don't write")
    ap.add_argument('--graphs-only', action='store_true', help='skip scraping')
    ap.add_argument('--no-graphs', action='store_true', help='skip chart generation')
    args = ap.parse_args()

    os.chdir(HERE)
    end = datetime.strptime(args.end, '%Y-%m-%d').date() if args.end else date.today()

    if not args.graphs_only:
        update_workbook(end, args.dry_run)
    if not args.no_graphs:
        make_graphs()
    print('\nDone.')


if __name__ == '__main__':
    main()
