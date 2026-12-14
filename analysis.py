"""
Analysis: the BFP → Gauteng 10C gap model and next-month projection.

Gap (per month) = Gauteng 10C at month end − average BFP Diesel 0.05% over the month.

Two gap measures are kept:
  historical   mean / median / std over all months (EXCLUDED_MONTHS left out); used as reference
  recent       average of the last GAP_WINDOW complete months; used for the projection

The projection adds the recent gap to three BFP levels, giving next month's implied
Gauteng 10C price for each scenario:
  High   highest BFP of the last 30 days
  Mid    average BFP month-to-date (the current month so far)
  Low    lowest BFP of the last 30 days
"""
import pandas as pd

BFP_05  = 'DIESEL 0.05%'
BFP_005 = 'DIESEL 0.005%'
G10C    = 'Diesel Gauteng 10C'
WS_005  = 'Wholesale DIESEL 0.005%'

GAP_WINDOW = 3                  # months in the recent-gap average
EXCLUDED_MONTHS = ['2026-03']   # abnormal months left out of every gap average (Mar 2026 conflict spike)
BFP_LOOKBACK_DAYS = 30          # BFP window for the high / mid / low scenarios


def load_data(path):
    df = pd.read_excel(path, sheet_name='Sheet1')
    df['Date'] = pd.to_datetime(df['Date'])
    df = df.sort_values('Date').reset_index(drop=True)
    df['Year'] = df['Date'].dt.year
    df['DOY'] = df['Date'].dt.day_of_year
    df['YearMonth'] = df['Date'].dt.to_period('M')
    return df


def gap_model(df, window=GAP_WINDOW):
    """Monthly gaps plus historical and recent gap statistics."""
    monthly = df.groupby('YearMonth').agg(
        BFP_avg=(BFP_05, 'mean'),
        BFP_last=(BFP_05, 'last'),
        G10C=(G10C, 'last'),
        Date_mid=('Date', 'median'),
    ).reset_index()
    monthly['Gap'] = monthly['G10C'] - monthly['BFP_avg']
    monthly['Label'] = monthly['YearMonth'].dt.strftime('%b\n%Y')

    excluded = monthly['YearMonth'].astype(str).isin(EXCLUDED_MONTHS)
    # The month of the latest data point is still in progress: its average BFP is partial.
    complete = monthly['YearMonth'] < df['Date'].max().to_period('M')
    baseline = monthly[~excluded]
    recent = monthly[complete & ~excluded].tail(window)

    return {
        'monthly': monthly,
        'excluded': excluded,
        'mean': baseline['Gap'].mean(),
        'median': baseline['Gap'].median(),
        'std': baseline['Gap'].std(),
        'recent': recent['Gap'].mean(),
        'recent_months': list(recent['YearMonth']),
        'window': window,
    }


def projection(df, gm, gap=None):
    """Next month's implied Gauteng 10C: BFP high / MTD average / low + gap.

    gap defaults to the recent (GAP_WINDOW-month) average.
    """
    gap = gm['recent'] if gap is None else gap
    last_date = df['Date'].max()
    bfp = df[df['Date'] > last_date - pd.Timedelta(days=BFP_LOOKBACK_DAYS)][BFP_05]
    mtd = df[df['YearMonth'] == last_date.to_period('M')][BFP_05]

    start = (last_date + pd.offsets.MonthBegin(1)).normalize()
    end = (start + pd.offsets.MonthEnd(1)).normalize()
    return {
        'last_date': last_date,
        'start': start,
        'end': end,
        'mid_date': start + (end - start) / 2,
        'label': start.strftime('%b %Y'),
        'gap': gap,
        'std': gm['std'],
        'mtd_label': f"{last_date:%b} MTD",
        'mtd_days': len(mtd),
        'scenarios': [
            {'name': 'High', 'basis': f'{BFP_LOOKBACK_DAYS}-day high',
             'bfp': bfp.max(), 'value': bfp.max() + gap},
            {'name': 'Mid', 'basis': f"{last_date:%b} MTD avg",
             'bfp': mtd.mean(), 'value': mtd.mean() + gap},
            {'name': 'Low', 'basis': f'{BFP_LOOKBACK_DAYS}-day low',
             'bfp': bfp.min(), 'value': bfp.min() + gap},
        ],
    }


def months_label(months):
    """'Sep–Nov 2026' style label for a run of periods."""
    if not months:
        return 'n/a'
    a, b = months[0], months[-1]
    if a == b:
        return a.strftime('%b %Y')
    return f"{a.strftime('%b')}–{b.strftime('%b %Y')}" if a.year == b.year \
        else f"{a.strftime('%b %Y')}–{b.strftime('%b %Y')}"


def summary(df, gm, proj):
    """Plain-text summary for the console."""
    lines = [
        f"Data to {proj['last_date']:%d %b %Y}",
        f"Historical gap: {gm['mean']:,.0f} c/L (±1 std {gm['std']:,.0f})",
        f"{gm['window']}-month gap ({months_label(gm['recent_months'])}): {gm['recent']:,.0f} c/L",
        f"{proj['label']} implied Gauteng 10C:",
    ]
    for s in proj['scenarios']:
        lines.append(f"  {s['name']:<4} BFP {s['bfp']:,.0f} ({s['basis']}) + gap {proj['gap']:,.0f}"
                     f" = {s['value']:,.0f} c/L")
    return lines


def run(path):
    """Load the workbook, build the gap model and projection, print the summary."""
    df = load_data(path)
    gm = gap_model(df)
    proj = projection(df, gm)
    for line in summary(df, gm, proj):
        print(f'        {line}')
    return df, gm, proj
