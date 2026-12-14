"""
Graph generation.

All charts are saved into the Graph folder with the run date in the file name,
e.g. Graph/2026-12-14_Chart1_Seasonal_Diesel_005pct.png, so earlier runs are kept.
The numbers behind the gap and projection charts come from analysis.py.

Charts:
  1  Seasonal Diesel 0.05%   BFP vs Gauteng 10C, previous year vs current year
  2  Seasonal Diesel 0.005%  BFP vs Wholesale 0.005%, previous year vs current year
  6  Monthly gap history     Gauteng 10C minus average BFP, by month
  7  BFP vs Gauteng 10C      with next month's implied-price projection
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

import analysis
from analysis import BFP_05, BFP_005, G10C, WS_005

# ── Palette & style ──────────────────────────────────────────────────────────
AMBER, CHARCOAL, BLUE, SLATE, TEAL, LIME = (
    '#FFAB40', '#212121', '#4285F4', '#78909C', '#0097A7', '#92D050'
)
FIG_W, FIG_H = 11, 6
DPI = 160

# How the projection is drawn on chart 7 — see PROJECTION_STYLES below.
PROJECTION_STYLE = 'candle'
PROJECTION_HISTORY_MONTHS = 12      # months of history shown before the projection
SCENARIO_COLOURS = {'High': AMBER, 'Mid': BLUE, 'Low': TEAL}

MONTHS    = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
             'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
MON_TICKS = [15, 46, 75, 106, 136, 167, 197, 228, 259, 289, 320, 350]


# ══════════════════════════════════════════════════════════════════════════════
# Shared helpers
# ══════════════════════════════════════════════════════════════════════════════
def new_fig(figsize=(FIG_W, FIG_H)):
    fig, ax = plt.subplots(figsize=figsize, facecolor='#FAFAFA')
    fig.patch.set_facecolor('#FAFAFA')
    style_ax(ax)
    return fig, ax


def style_ax(ax):
    ax.set_facecolor('#F7F7F7')
    ax.spines[['top', 'right']].set_visible(False)
    ax.spines[['left', 'bottom']].set_color(SLATE)
    ax.tick_params(colors=SLATE, labelsize=9)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f'{x:,.0f}'))
    ax.grid(axis='y', color=SLATE, alpha=0.22, lw=0.7)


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
    print(f'        Saved → {os.path.relpath(path)}')
    return path


# ══════════════════════════════════════════════════════════════════════════════
# Projection styles — each draws next month's scenarios onto an axis
# ══════════════════════════════════════════════════════════════════════════════
def _label(proj, s):
    return f"{proj['label']} {s['name']} ({s['basis']} BFP {s['bfp']:,.0f}): {s['value']:,.0f} c/L"


def _proj_errorbar(ax, proj, df):
    """Dots with ±1 std error bars, side by side mid-month."""
    for i, s in enumerate(proj['scenarios']):
        ax.errorbar(proj['mid_date'] + pd.Timedelta(days=i * 4 - 4), s['value'],
                    yerr=[[proj['std']], [proj['std']]], fmt='o',
                    color=SCENARIO_COLOURS[s['name']], markersize=9, capsize=6,
                    capthick=1.8, lw=1.8, label=_label(proj, s), zorder=5)


def _proj_steps(ax, proj, df):
    """Flat price levels across the month, continuing the pump price's step shape."""
    for s in proj['scenarios']:
        c = SCENARIO_COLOURS[s['name']]
        ax.hlines(s['value'], proj['start'], proj['end'], colors=c, lw=2.4,
                  label=_label(proj, s), zorder=5)
        ax.text(proj['end'] + pd.Timedelta(days=3), s['value'], f"{s['value']:,.0f}",
                va='center', fontsize=8, color=c, fontweight='bold')


def _proj_range(ax, proj, df):
    """Shaded low–high band across the month, mid as a line, ±1 std as a faint band."""
    hi, mid, lo = (s['value'] for s in proj['scenarios'])
    ax.fill_between([proj['start'], proj['end']], lo - proj['std'], hi + proj['std'],
                    color=BLUE, alpha=0.08, lw=0, zorder=2, label='±1 std around range')
    ax.fill_between([proj['start'], proj['end']], lo, hi, color=BLUE, alpha=0.25, lw=0,
                    zorder=3, label=f"{proj['label']} range: {lo:,.0f} – {hi:,.0f} c/L")
    ax.hlines(mid, proj['start'], proj['end'], colors=BLUE, lw=2.4, zorder=5,
              label=f"{proj['label']} mid: {mid:,.0f} c/L")


def _proj_fan(ax, proj, df):
    """Dashed lines fanning out from the latest Gauteng 10C price to each scenario."""
    x0, y0 = df['Date'].iloc[-1], df[G10C].iloc[-1]
    for s in proj['scenarios']:
        c = SCENARIO_COLOURS[s['name']]
        ax.plot([x0, proj['mid_date']], [y0, s['value']], color=c, lw=1.6, ls=':', zorder=4)
        ax.plot(proj['mid_date'], s['value'], 'o', color=c, markersize=7,
                label=_label(proj, s), zorder=5)


def _proj_markers(ax, proj, df):
    """Shape per scenario (▲ high, ◆ mid, ▼ low) with the value written beside it."""
    shapes = {'High': '^', 'Mid': 'D', 'Low': 'v'}
    for s in proj['scenarios']:
        c = SCENARIO_COLOURS[s['name']]
        ax.plot(proj['mid_date'], s['value'], shapes[s['name']], color=c, markersize=11,
                markeredgecolor='white', label=_label(proj, s), zorder=5)
        ax.text(proj['mid_date'] + pd.Timedelta(days=6), s['value'], f"{s['value']:,.0f}",
                va='center', fontsize=8, color=c, fontweight='bold')


def _proj_candle(ax, proj, df):
    """One floating box from low to high, mid (MTD) tick, ±1 std whiskers, values labelled."""
    hi, mid, lo = proj['scenarios']
    x, w = proj['mid_date'], pd.Timedelta(days=8)
    ax.vlines(x, lo['value'] - proj['std'], hi['value'] + proj['std'], colors=SLATE, lw=1.2,
              zorder=4, label='±1 std')
    ax.bar(x, hi['value'] - lo['value'], bottom=lo['value'], width=w * 2, color=BLUE,
           alpha=0.35, edgecolor=BLUE, zorder=5,
           label=f"{proj['label']} range")
    ax.hlines(mid['value'], x - w, x + w, colors=CHARCOAL, lw=2.4, zorder=6,
              label=f"{proj['label']} mid")
    for s, weight in ((hi, 'normal'), (mid, 'bold'), (lo, 'normal')):
        ax.text(x + w + pd.Timedelta(days=2), s['value'], f"{s['value']:,.0f}",
                va='center', fontsize=8, color=CHARCOAL, fontweight=weight)


PROJECTION_STYLES = {
    'errorbar': _proj_errorbar,
    'steps':    _proj_steps,
    'range':    _proj_range,
    'fan':      _proj_fan,
    'markers':  _proj_markers,
    'candle':   _proj_candle,
}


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

    # Recent-gap average, drawn over the months it covers
    if gm['recent_months']:
        idx = monthly.index[monthly['YearMonth'].isin(gm['recent_months'])]
        ax.hlines(gm['recent'], idx.min() - 0.4, idx.max() + 0.4, colors=TEAL, lw=2.6,
                  zorder=5, label=f"{gm['window']}-month avg, "
                                  f"{analysis.months_label(gm['recent_months'])} "
                                  f"({gm['recent']:,.0f} c/L)")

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
    legend(ax, 'upper left')
    fig.tight_layout(pad=1.8)
    return fig


def recent_history(df, months):
    """The last `months` of data, with the BFP 30-day average worked out on the full
    history first so it is correct from the first point shown."""
    df = df.assign(BFP_30d=df[BFP_05].rolling(30, min_periods=1).mean())
    return df[df['Date'] > df['Date'].max() - pd.DateOffset(months=months)]


def draw_history(ax, df):
    ax.plot(df['Date'], df[BFP_05], color=BLUE, lw=1.6, ls='-',
            label='BFP Diesel 0.05%', zorder=3)
    ax.plot(df['Date'], df[G10C], color=AMBER, lw=1.6, ls='--',
            label='Gauteng 10C', zorder=3)
    ax.plot(df['Date'], df['BFP_30d'], color=CHARCOAL, lw=1.6, ls='--',
            label='BFP 30-day avg', zorder=4)


def projection_chart(df, gm, proj, style=None):
    """Actual BFP & Gauteng 10C, plus next month's implied 10C (see analysis.projection)."""
    df = recent_history(df, PROJECTION_HISTORY_MONTHS)
    fig, ax = new_fig()
    draw_history(ax, df)
    PROJECTION_STYLES[style or PROJECTION_STYLE](ax, proj, df)
    ax.set_xlim(df['Date'].min() - pd.Timedelta(days=5), proj['end'] + pd.Timedelta(days=20))

    ax.axvspan(proj['start'], proj['end'], color=CHARCOAL, alpha=0.05, zorder=1)
    proj_top = max(sc['value'] for sc in proj['scenarios']) + proj['std']
    y_top = max(df[BFP_05].max(), df[G10C].max(), proj_top) * 1.01
    ax.text(proj['mid_date'], y_top, f"{proj['label']}\nprojection", ha='center', va='bottom',
            fontsize=8, color=CHARCOAL, alpha=0.5, style='italic')

    ax.set_ylabel('Price (c/litre)', fontsize=10, color=CHARCOAL)
    ax.set_title(f"BFP vs Gauteng 10C — Actual Prices & {proj['label']} Projection",
                 fontsize=13, fontweight='bold', color=CHARCOAL, pad=12)
    date_xaxis(ax, interval=1)
    # Legend under the plot so it never covers the price lines
    ax.legend(fontsize=8.5, framealpha=0.9, edgecolor=SLATE, facecolor='white', ncol=6,
              loc='upper center', bbox_to_anchor=(0.5, -0.13))
    hi, mid, lo = proj['scenarios']
    fig.text(0.5, 0.01,
             f"Mid = {proj['mtd_label']} avg BFP {mid['bfp']:,.0f}  ·  "
             f"Range = {proj['mtd_label']} low – high BFP {lo['bfp']:,.0f} – {hi['bfp']:,.0f}  ·  "
             f"each + {gm['window']}-month avg gap "
             f"({analysis.months_label(gm['recent_months'])}) {proj['gap']:,.0f} c/L\n"
             f"Historical avg gap {gm['mean']:,.0f} c/L, ±1 std {gm['std']:,.0f} c/L  ·  "
             f"Data to {proj['last_date']:%d %b %Y}",
             ha='center', fontsize=8, color=SLATE, style='italic', linespacing=1.6)
    fig.set_size_inches(FIG_W, FIG_H + 0.6)
    fig.tight_layout(pad=1.8)
    fig.subplots_adjust(bottom=0.2)
    return fig


def projection_styles_sheet(df, gm, proj, months_shown=6):
    """Every projection style side by side, zoomed in on the recent months."""
    fig, axes = plt.subplots(2, 3, figsize=(18, 10), facecolor='#FAFAFA')
    recent = recent_history(df, months_shown)
    for ax, (name, draw) in zip(axes.flat, PROJECTION_STYLES.items()):
        style_ax(ax)
        draw_history(ax, recent)
        draw(ax, proj, recent)
        ax.axvspan(proj['start'], proj['end'], color=CHARCOAL, alpha=0.05, zorder=1)
        ax.set_xlim(recent['Date'].min(), proj['end'] + pd.Timedelta(days=14))
        ax.set_title(f"'{name}'", fontsize=13, fontweight='bold', color=CHARCOAL)
        date_xaxis(ax, interval=1)
        ax.legend(fontsize=6.5, framealpha=0.9, edgecolor=SLATE, facecolor='white',
                  loc='lower left')
    fig.suptitle(f"Projection styles — {proj['label']}  (set PROJECTION_STYLE in graphs.py)",
                 fontsize=15, fontweight='bold', color=CHARCOAL)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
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
def generate_all(df, gm, proj, out_dir, stamp=None, styles_sheet=False):
    """Build every chart into out_dir (plus the projection styles sheet if asked).

    Returns the saved paths.
    """
    stamp = stamp or date.today().isoformat()
    charts = [
        ('Chart1_Seasonal_Diesel_005pct.png',
         seasonal_chart(df, BFP_05, G10C, 'Gauteng 10C',
                        'Diesel 0.05% — BFP vs Wholesale, {prev} & {cur}')),
        ('Chart2_Seasonal_Diesel_0005pct.png',
         seasonal_chart(df, BFP_005, WS_005, 'Wholesale',
                        'Diesel 0.005% — BFP vs Wholesale, {prev} & {cur}')),
        ('Chart6_Gap_Monthly_History.png', gap_history_chart(gm)),
        ('Chart7_BFP_G10C_Projection.png', projection_chart(df, gm, proj)),
        ('Chart8_Implied_vs_Actual_G10C.png', implied_chart(df, gm)),
    ]
    if styles_sheet:
        charts.append(('Projection_Styles.png', projection_styles_sheet(df, gm, proj)))
    return [save(fig, out_dir, stamp, name) for name, fig in charts]
