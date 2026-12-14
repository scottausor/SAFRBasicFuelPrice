# South African Diesel — Basic Fuel Price tracker

Scrapes the daily Basic Fuel Price (BFP) and wholesale prices that the
[Central Energy Fund](https://cefgroup.co.za) publishes as PDFs, keeps a running
history in Excel, and charts how the regulated Gauteng pump price tracks the BFP.

![BFP vs Gauteng 10C with next-month projection](docs/chart7_projection.png)

## Run

```
pip install -r requirements.txt
python main.py
```

One run:

1. reads the last date in `BFP - Diesel.xlsx`,
2. scrapes every weekday from the next day up to today,
3. appends the new rows to the workbook,
4. draws the charts into `Graph/`, named with the run date (`2026-12-14_Chart7_….png`).

```
python main.py --dry-run       # scrape and print, don't write the workbook
python main.py --graphs-only   # just redraw the charts
python main.py --no-graphs     # update the workbook and print the analysis only
python main.py --styles        # also save a sheet comparing the projection styles
python main.py --end 2026-10-31
```

Close the workbook in Excel before running.

## Layout

| File | What it holds |
|---|---|
| `main.py` | The routine, step by step: find last row → scrape → append → analysis → charts |
| `scraper.py` | Scraping the CEF daily PDFs; reading the workbook's last row and appending rows |
| `analysis.py` | Gap model (historical and 3-month) and next month's projection |
| `graphs.py` | The charts and the projection drawing styles |
| `BFP - Diesel.xlsx` | Price history since July 2024 (Sheet1) |
| `Graph/` | Chart output, one dated set per run (not committed) |
| `backups/` | Copy of the workbook from before each append (not committed) |

## Data

Each CEF daily PDF has a **BASIC FUEL PRICE** row and a **WHOLESALE PRICE** row (c/litre).

| Column | Source |
|---|---|
| A Date | PDF date |
| B–F Petrol 95, Petrol 93, Diesel 0.05%, Diesel 0.005%, Illuminating paraffin | BASIC FUEL PRICE row |
| G Wholesale Diesel 0.05% | WHOLESALE PRICE row |
| H Diesel Gauteng 10C | formula on column G |
| I Wholesale Diesel 0.005% | WHOLESALE PRICE row |

- The wholesale price changes about once a month; when a day's PDF has no wholesale row the
  last known price is carried forward.
- Month-end PDFs are often uploaded into the next month's folder on the CEF site; the scraper
  tries both.
- New rows are written straight into the sheet XML rather than re-saving the workbook through a
  Python Excel library, so the chart and formatting in the workbook are left exactly as they were.

## Charts

| | |
|---|---|
| Chart 1 / 2 | Seasonal: BFP vs wholesale for Diesel 0.05% and 0.005%, previous year vs current year |
| Chart 6 | Monthly gap: Gauteng 10C minus the month's average BFP, with mean, median and ±1 std band |
| Chart 7 | BFP and Gauteng 10C over the last 12 months (`PROJECTION_HISTORY_MONTHS`), plus next month's implied pump price: the month-to-date high, average (mid) and low BFP, plus the average gap of the last 3 complete months. The look is set by `PROJECTION_STYLE` in `graphs.py`; `python main.py --styles` saves a sheet comparing them |
| Chart 8 | Implied price (BFP + average gap) against the actual Gauteng 10C |

Months with an abnormal gap are left out of the baseline via `EXCLUDED_MONTHS` in `analysis.py`
(currently March 2026).

![Monthly gap history](docs/chart6_gap.png)

## License

MIT. Price data is published by the Central Energy Fund.
