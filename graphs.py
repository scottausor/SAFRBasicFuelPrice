"""
Graph generation.

All charts are saved into the Graph folder with the run date in the file name,
e.g. Graph/2026-12-14_Chart1_Seasonal_Diesel_005pct.png, so earlier runs are kept.

Charts:
  1  Seasonal Diesel 0.05%   BFP vs Gauteng 10C, previous year vs current year
  2  Seasonal Diesel 0.005%  BFP vs Wholesale 0.005%, previous year vs current year
  6  Monthly gap history     Gauteng 10C minus average BFP, by month
  7  BFP vs Gauteng 10C      with a next-month implied-price projection
  8  Implied vs actual       BFP + average gap vs actual Gauteng 10C
"""
import os
from datetime import date

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")                       # write files only, no windows
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import FuncFormatter

# ── Palette & style ──────────────────────────────────────────────────────────
AMBER, CHARCOAL, BLUE, SLATE, TEAL, LIME = (
    '#FFAB40', '#212121', '#4285F4', '#78909C', '#0097A7', '#92D050'
)
FIG_W, FIG_H = 11, 6
DPI = 160

# ── Columns ──────────────────────────────────────────────────────────────────
BFP_05  = 'DIESEL 0.05%'
BFP_005 = 'DIESEL 0.005%'
G10C    = 'Diesel Gauteng 10C'
WS_005  = 'Wholesale DIESEL 0.005%'

# Months left out of the gap baseline (Mar 2026 conflict spike)
EXCLUDED_MONTHS = ['2026-03']

MONTHS    = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
             'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
MON_TICKS = [15, 46, 75, 106, 136, 167, 197, 228, 259, 289, 320, 350]


# ══════════════════════════════════════════════════════════════════════════════
# Data
# ══════════════════════════════════════════════════════════════════════════════
def load_data(path):
    df = pd.read_excel(path, sheet_name='Sheet1')
    df['Date'] = pd.to_datetime(df['Date'])
    df = df.sort_values('Date').reset_index(drop=True)
    df['Year'] = df['Date'].dt.year
    df['DOY'] = df['Date'].dt.day_of_year
    df['YearMonth'] = df['Date'].dt.to_period('M')
    return df


def gap_model(df):
    """Monthly gap (Gauteng 10C − average BFP) and its baseline statistics."""
    monthly = df.groupby('YearMonth').agg(
        BFP_avg=(BFP_05, 'mean'),
        BFP_last=(BFP_05, 'last'),
        G10C=(G10C, 'last'),
        Date_mid=('Date', 'median'),
    ).reset_index()
    monthly['Gap'] = monthly['G10C'] - monthly['BFP_avg']
    monthly['Label'] = monthly['YearMonth'].dt.strftime('%b\n%Y')

    excluded = monthly['YearMonth'].astype(str).isin(EXCLUDED_MONTHS)
    baseline = monthly[~excluded]
    return {
        'monthly': monthly,
        'excluded': excluded,
        'mean': baseline['Gap'].mean(),
        'std': baseline['Gap'].std(),
        'median': baseline['Gap'].median(),
    }


# ══════════════════════════════════════════════════════════════════════════════
# Shared helpers
# ══════════════════════════════════════════════════════════════════════════════
def new_fig():
    fig, ax = plt.subplots(figsize=(FIG_W, FIG_H), facecolor='#FAFAFA')
    fig.patch.set_facecolor('#FAFAFA')
    ax.set_facecolor('#F7F7F7')
    ax.spines[['top', 'right']].set_visible(False)
    ax.spines[['left', 'bottom']].set_color(SLATE)
    ax.tick_params(colors=SLATE, labelsize=9)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f'{x:,.0f}'))
    ax.grid(axis='y', color=SLATE, alpha=0.22, lw=0.7)
    return fig, ax


def date_xaxis(ax, interval=2):
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=interval))
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=30, ha='right', fontsize=8.5)


def legend(ax, loc='best'):
    ax.legend(fontsize=8.5, framealpha=0.9, edgecolor=SLATE, facecolor='white', loc=loc)


def save(fig, out_dir, stamp, name):
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f'{stamp}_{name}')
    fig.savefig(path, dpi=DPI, bbox_inches='tight', facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f'  Saved → {os.path.relpath(path)}')
    return path


# ══════════════════════════════════════════════════════════════════════════════
# Charts — each returns a figure
# ══════════════════════════════════════════════════════════════════════════════
def seasonal_chart(df, bfp_col, ws_col, ws_label, title):
    """BFP (solid) and wholesale/10C (dashed); colour = year (previous vs current)."""
    cur = df['Year'].max()
    prev = cur - 1
    fig, ax = new_fig()
    for year, colour, suffix in ((prev, BLUE, f'{prev}'), (cur, AMBER, f'{cur} (YTD)')):
        d = df[df['Year'] == year]
        if d.empty:
            continue
        ax.plot(d['DOY'], d[bfp_col], color=colour, lw=1.6, ls='-',
                label=f'BFP {suffix}', zorder=3)
        ws = d[ws_col].dropna()
        ax.plot(d.loc[ws.index, 'DOY'], ws, color=colour, lw=1.6, ls='--',
                label=f'{ws_label} {suffix}', zorder=3)
    ytd = df[df['Year'] == cur]
    ax.axvspan(1, ytd['DOY'].max(), color=AMBER, alpha=0.06, zorder=1)

    ax.set_xticks(MON_TICKS)
    ax.set_xticklabels(MONTHS, fontsize=9.5)
    ax.set_xlim(1, 366)
    ax.set_title(title.format(prev=prev, cur=cur), fontsize=13, fontweight='bold',
                 color=CHARCOAL, pad=12)
    ax.set_ylabel('Price (c/litre)', fontsize=10, color=CHARCOAL)
    ax.set_xlabel('Month', fontsize=10, color=CHARCOAL)
    ax.legend(fontsize=9.5, framealpha=0.9, edgecolor=SLATE, facecolor='white')
    fig.tight_layout(pad=1.8)
    return fig


def gap_history_chart(gm):
    monthly = gm['monthly']
    mean, std, median = gm['mean'], gm['std'], gm['median']
    fig, ax = new_fig()

    x = np.arange(len(monthly))
    colours = [SLATE if ex else BLUE for ex in gm['excluded']]
    ax.bar(x, monthly['Gap'], color=colours, alpha=0.82, width=0.65, zorder=3)

    ax.axhline(mean, color=AMBER, lw=1.8, ls='-', zorder=4,
               label=f'Historical mean  ({mean:,.0f} c/L)')
    ax.axhline(median, color=AMBER, lw=1.2, ls='--', zorder=4, alpha=0.6,
               label=f'Historical median ({median:,.0f} c/L)')
    ax.axhspan(mean - std, mean + std, color=AMBER, alpha=0.10, zorder=1,
               label=f'±1 std  ({mean - std:,.0f} – {mean + std:,.0f})')

    for i in np.flatnonzero(gm['excluded'].values):
        row = monthly.iloc[i]
        ax.annotate(
            f"{row['YearMonth'].strftime('%b %Y')}\nGap: {row['Gap']:,.0f}\n(excluded)",
            xy=(i, row['Gap']), xytext=(i - 2.5, 200),
            arrowprops=dict(arrowstyle='->', color=CHARCOAL, lw=1.1),
            fontsize=8, color=CHARCOAL, ha='center',
            bbox=dict(boxstyle='round,pad=0.3', fc='white', ec=SLATE, alpha=0.85))

    ax.set_xticks(x)
    ax.set_xticklabels(monthly['Label'], fontsize=7.5, color=CHARCOAL)
    ax.set_ylabel('Gap: Gauteng 10C − Avg BFP (c/L)', fontsize=10, color=CHARCOAL)
    ax.set_title('Monthly Gap — Gauteng 10C vs Basic Fuel Price (Diesel 0.05%)',
                 fontsize=13, fontweight='bold', color=CHARCOAL, pad=12)
    legend(ax, 'upper right')
    fig.tight_layout(pad=1.8)
    return fig


def projection_chart(df, gm):
    """Actual BFP & Gauteng 10C, plus next month's implied 10C from the last 30 days."""
    mean, std = gm['mean'], gm['std']
    last_date = df['Date'].max()
    last_30 = df[df['Date'] > last_date - pd.Timedelta(days=30)][BFP_05]

    nm_start = (last_date + pd.offsets.MonthBegin(1)).normalize()
    nm_end = (nm_start + pd.offsets.MonthEnd(1)).normalize()
    nm_mid = nm_start + (nm_end - nm_start) / 2
    nm_label = nm_start.strftime('%b %Y')

    scenarios = [
        (f'High (BFP ≈ {last_30.max():,.0f})', last_30.max() + mean, AMBER),
        (f'Mid  (BFP ≈ {last_30.mean():,.0f})', last_30.mean() + mean, BLUE),
        (f'Low  (BFP ≈ {last_30.min():,.0f})', last_30.min() + mean, TEAL),
    ]

    fig, ax = new_fig()
    ax.plot(df['Date'], df[BFP_05], color=BLUE, lw=1.6, ls='-',
            label='BFP Diesel 0.05%', zorder=3)
    ax.plot(df['Date'], df[G10C], color=AMBER, lw=1.6, ls='--',
            label='Gauteng 10C (actual)', zorder=3)
    ax.plot(df['Date'], df[BFP_05].rolling(30, min_periods=1).mean(),
            color=CHARCOAL, lw=1.6, ls='--', label='BFP 30-day avg', zorder=4)

    for i, (label, value, colour) in enumerate(scenarios):
        ax.errorbar(nm_mid + pd.Timedelta(days=i * 4 - 4), value,
                    yerr=[[std], [std]], fmt='o', color=colour,
                    markersize=9, capsize=6, capthick=1.8, lw=1.8,
                    label=f'{nm_label} implied — {label}: {value:,.0f} c/L', zorder=5)

    ax.axvspan(nm_start, nm_end, color=CHARCOAL, alpha=0.05, zorder=1)
    y_top = max(df[BFP_05].max(), df[G10C].max()) * 1.005
    ax.text(nm_mid, y_top, f'{nm_label}\nprojection', ha='center', va='top',
            fontsize=8, color=CHARCOAL, alpha=0.5, style='italic')

    ax.set_ylabel('Price (c/litre)', fontsize=10, color=CHARCOAL)
    ax.set_title(f'BFP vs Gauteng 10C — Actual Prices & {nm_label} Projection',
                 fontsize=13, fontweight='bold', color=CHARCOAL, pad=12)
    date_xaxis(ax)
    legend(ax, 'upper left')
    excluded = ', '.join(pd.Period(m).strftime('%b %Y') for m in EXCLUDED_MONTHS)
    fig.text(0.5, 0.01,
             f'Avg historical gap: {mean:,.0f} c/L  ·  ±1 std: {std:,.0f} c/L  ·  '
             f'{excluded} excluded from baseline  ·  Data to {last_date:%d %b %Y}',
             ha='center', fontsize=8, color=SLATE, style='italic')
    fig.tight_layout(pad=1.8)
    fig.subplots_adjust(bottom=0.14)
    return fig


def implied_chart(df, gm):
    mean = gm['mean']
    implied = (df[BFP_05] + mean).values
    actual = df[G10C].values

    fig, ax = new_fig()
    ax.plot(df['Date'], df[BFP_05], color=SLATE, lw=1.4, ls='-',
            label='BFP Diesel 0.05%', zorder=3)
    ax.plot(df['Date'], implied, color=BLUE, lw=1.6, ls='-',
            label=f'Implied price (BFP + {mean:,.0f} c/L)', zorder=4)
    ax.plot(df['Date'], actual, color=AMBER, lw=1.6, ls='--',
            label='Gauteng 10C (actual)', zorder=4)
    ax.fill_between(df['Date'], implied, actual, where=(actual >= implied),
                    interpolate=True, color=AMBER, alpha=0.18,
                    label='Actual above implied', zorder=2)
    ax.fill_between(df['Date'], implied, actual, where=(actual < implied),
                    interpolate=True, color=BLUE, alpha=0.18,
                    label='Actual below implied', zorder=2)

    ax.set_ylabel('Price (c/litre)', fontsize=10, color=CHARCOAL)
    ax.set_title('BFP, Implied Diesel Price & Actual Gauteng 10C',
                 fontsize=13, fontweight='bold', color=CHARCOAL, pad=12)
    date_xaxis(ax)
    legend(ax, 'upper left')
    fig.tight_layout(pad=1.8)
    return fig


# ══════════════════════════════════════════════════════════════════════════════
# Generate everything
# ══════════════════════════════════════════════════════════════════════════════
def generate_all(workbook, out_dir, stamp=None):
    """Build every chart from the workbook into out_dir. Returns the saved paths."""
    stamp = stamp or date.today().isoformat()
    df = load_data(workbook)
    gm = gap_model(df)

    charts = [
        ('Chart1_Seasonal_Diesel_005pct.png',
         seasonal_chart(df, BFP_05, G10C, 'Gauteng 10C',
                        'Diesel 0.05% — BFP vs Wholesale, {prev} & {cur}')),
        ('Chart2_Seasonal_Diesel_0005pct.png',
         seasonal_chart(df, BFP_005, WS_005, 'Wholesale',
                        'Diesel 0.005% — BFP vs Wholesale, {prev} & {cur}')),
        ('Chart6_Gap_Monthly_History.png', gap_history_chart(gm)),
        ('Chart7_BFP_G10C_Projection.png', projection_chart(df, gm)),
        ('Chart8_Implied_vs_Actual_G10C.png', implied_chart(df, gm)),
    ]
    return [save(fig, out_dir, stamp, name) for name, fig in charts]
