# -*- coding: utf-8 -*-
"""
Peak Energy / Reff + Temperature vs Time Dual-Axis Suite ("RadiusResults_All" Sheet)
=============================================================================
1. Reads Peak Energy + Radius + time for each sample from the master sheet.
2. Loads the pyrometer trace from the 12.3.2 scan file (JSON header, then a
   tab-delimited table after the "DATA" line) and interpolates it onto the
   PL time axis.
3. For each sample and each time window in WINDOWS, makes three plots vs time:
     - Peak Energy (left) + Temperature (right)
     - Radius (left)      + Temperature (right)
     - Temperature (left) + Peak Energy & Radius (two right axes)
   plus the thermal-fit and temperature-corrected Reff plots (100-150 s).
4. Every exported figure has the SAME canvas size, plot-box size/position and
   font sizes, so they can be tiled into 2x2 (etc.) panels directly.
5. Prints and saves summary CSVs.
"""

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg

plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['Arial', 'Helvetica', 'DejaVu Sans']
plt.rcParams['savefig.transparent'] = True
plt.rcParams['savefig.dpi'] = 300          # toolbar Save button also exports at 300 dpi
plt.rcParams['savefig.format'] = 'png'

# =============================================================================
# CONFIGURATION
# =============================================================================
EXCEL_PATH = r"C:\Users\matth\OneDrive\Desktop\Manuscript data\260717_Data\260717_Master_Data.xlsx"
SHEET_NAME = "RadiusResults_All"
OUTPUT_DIR = r"C:\Users\matth\Downloads"

ALL_SAMPLES = ["control", "3-APA", "4-ABA", "5-AVA", "7-AHA"]
# Conditions to process/plot this run (any subset of ALL_SAMPLES)
SAMPLES = ["control", "4-ABA", "7-AHA"]

# Pyrometer scan file for each condition (each run has its own heating trace)
PYRO_PATHS = {
    "control": r"G:\MAPI_sean\MAPI_sean_control_S1_30_tube_5min\Logfile\MAPI_sean_control_S1_30_tube_5min 003305.txt",
    "3-APA":   r"G:\MAPI_sean\MAPI_1pct_APA_S1_30_tube_5min\LogFile\MAPI_1pct_APA_S1_30_tube_5min 003292.txt",
    "4-ABA":   r"G:\MAPI_sean\MAPI_1pct_ABA_S1_30_tube_5min\Logfile\MAPI_1pct_ABA_S1_30_tube_5min 003294.txt",
    "5-AVA":   r"G:\MAPI_sean\MAPI_1pct_AVA_S1_20_5min\LogFile\MAPI_1pct_AVA_S1_18_30min 003233.txt",
    "7-AHA":   r"G:\MAPI_sean\MAPI_1pct_AHA_S1_30_tube_5min\LogFile\MAPI_1pct_AHA_S1_30_tube_5min 003296.txt",
}
PYRO_TIME_COL = "Time (s)"
PYRO_TEMP_COL = "Pyrometer"

# Shift (s) added to PL time before looking up T: T_lookup = T_pyro(t_PL + offset)
TIME_OFFSET_S = {s: 0.0 for s in ALL_SAMPLES}

# Time windows (s): name -> (start, end). Every vs-time plot is made for each.
WINDOWS = {
    "0to150s": (0.0, 150.0),
    "90to150s": (90.0, 150.0),
    "100to150s": (100.0, 150.0),
    "0to300s": (0.0, 300.0),
    "90to300s": (90.0, 300.0),
}
# Optional fixed x-axis tick positions per window (others use automatic ticks)
WINDOW_XTICKS = {
    "90to150s": [90, 105, 120, 135, 150],
    "90to300s": [100, 150, 200, 250, 300],
}
TEMP_UNIT_LABEL = "Temperature (\u00b0C)"

# --- Figure appearance (applies to EVERY exported figure) --------------------
# All figures are exported on one common canvas: the square plot box is BOX_IN
# inches wide at the same position in every image, and the canvas is just big
# enough for the widest labels of any figure. Fonts are in points at that size.
BOX_IN = 4.0
FS_LABEL = 22        # axis titles
FS_TICK = 18         # tick numbers
FS_TITLE = 22        # sample name above the plot
FS_LEGEND = 15       # legends on the thermal-fit and corrected-Reff plots
FS_NOTE = 16         # alpha / R^2 text on the thermal-fit plot
LINE_W = 1.5
MARKER_SIZE = 5.0
SPINE_W = 1.5
TICK_LEN = 6
FIG_MARGIN_IN = 0.10   # gap between the outermost text and the image edge
SAVE_DPI = 300
SHOW_PLOTS = True      # after saving, open each exported image (close to see the next)

# --- Thermal-shift analysis -------------------------------------------------
# Regression in this window:  E(t) = E0 + alpha*(T(t) - FIT_T_CENTER_C) + growth(t)
# growth(t) is a polynomial in time of degree GROWTH_POLY_DEG (1 = constant rate,
# 2 = rate allowed to speed up / slow down). alpha is also reported for every
# degree in COMPARE_POLY_DEGS so you can check it doesn't depend on that choice.
# The fit, the radius correction and their plots are made for EACH window here.
# Note: 90-150 s includes the end of the heating ramp (~30 C rise), so its alpha
# is dominated by the ramp and may mix in earlier-stage growth; 100-150 s uses
# only the hold-temperature overshoots.
THERMAL_FIT_WINDOWS = {
    "100to150s": (100.0, 150.0),
    "90to150s": (90.0, 150.0),
}
# Where the legend + alpha/R^2 text go on the thermal-fit plot, per window:
#   "split"        -> legend upper right, alpha/R^2 lower left
#   "stacked_lower" -> legend and alpha/R^2 stacked in the lower right
THERMAL_FIT_LEGEND_LAYOUT = {
    "100to150s": "split",
    "90to150s": "stacked_lower",
}
# Window used for the time-offset scan and the alpha-by-condition summary plot
THERMAL_FIT_WINDOW = THERMAL_FIT_WINDOWS["100to150s"]
GROWTH_POLY_DEG = 2
COMPARE_POLY_DEGS = (1, 2, 3)
FIT_T_CENTER_C = 100.0       # only sets where the grey "growth only" line is drawn

# Temperature at which the bulk band gap (Eg) used in your Brus calculation is
# valid. The correction converts every frame's peak energy to this temperature
# using the REAL pyrometer temperature of that frame, so R_corr is computed with
# the right band gap. Removing the sawtooth does not depend on this value; the
# absolute radius does (~alpha*(T_film - this) of band-gap error otherwise).
BRUS_EG_REF_TEMP_C = 100.0

# The correction is applied from the START of each fit window onward (the alpha
# measured there is not extrapolated back to the cold/early frames).

# Time-offset scan between PL and pyrometer clocks (s). For each offset the fit is
# redone; the offset with the best R^2 is reported. Set APPLY_BEST_OFFSET = True to
# use it for that sample's temperature (otherwise TIME_OFFSET_S is used).
OFFSET_SCAN_S = np.arange(-3.0, 3.0001, 0.25)
APPLY_BEST_OFFSET = False


# =============================================================================
# DATA LOADING
# =============================================================================
def _norm(s):
    return str(s).lower().replace("-", "").replace("_", "").replace(" ", "")


def load_sample_series(sample_name, df):
    """Returns DataFrame with columns: time, energy, radius."""
    ns = _norm(sample_name)
    energy_col = radius_col = time_col = None

    for col in df.columns:
        col_str = str(col)
        cl = col_str.lower()
        if ns not in _norm(col_str):
            continue
        if ('energy' in cl or 'peak' in cl) and energy_col is None:
            energy_col = col_str
        elif ('radius' in cl or 'rad' in cl or 'reff' in cl) and radius_col is None:
            radius_col = col_str
        elif ('time' in cl or 'sec' in cl) and time_col is None:
            time_col = col_str

    if not energy_col or not radius_col or not time_col:
        raise ValueError(f"Missing energy/radius/time column for {sample_name} "
                         f"(found: {energy_col}, {radius_col}, {time_col})")

    sub = df[[time_col, energy_col, radius_col]].copy()
    sub.columns = ["time", "energy", "radius"]
    sub = sub.apply(pd.to_numeric, errors='coerce')
    # Keep a frame if it has a time and EITHER an energy or a radius. Energy and
    # radius are used independently, so a missing radius never drops an energy.
    sub = sub.dropna(subset=["time"])
    sub = sub[sub["energy"].notna() | sub["radius"].notna()].reset_index(drop=True)
    print(f"  [{sample_name}] time='{time_col}', energy='{energy_col}', radius='{radius_col}'")

    def _rng(col):
        t = sub.loc[sub[col].notna(), "time"]
        return f"{len(t)} frames, t = {t.min():.1f}-{t.max():.1f} s" if len(t) else "no data"
    print(f"    peak energy: {_rng('energy')}")
    print(f"    radius:      {_rng('radius')}")
    return sub


def load_pyrometer(path):
    """Reads the tab-delimited table that follows the 'DATA' line."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Pyrometer file not found: {path}")

    with open(path, encoding='utf-8', errors='replace') as f:
        for i, line in enumerate(f):
            if line.strip() == "DATA":
                header_row = i + 1
                break
        else:
            raise ValueError(f"No 'DATA' line found in {path}")

    log = pd.read_csv(path, sep="\t", skiprows=header_row,
                      usecols=[PYRO_TIME_COL, PYRO_TEMP_COL])
    log = log.apply(pd.to_numeric, errors='coerce').dropna()
    log = log.sort_values(PYRO_TIME_COL).drop_duplicates(PYRO_TIME_COL)
    t = log[PYRO_TIME_COL].to_numpy()
    T = log[PYRO_TEMP_COL].to_numpy()
    print(f"Pyrometer: {len(t)} pts, t = {t.min():.1f}-{t.max():.1f} s, "
          f"T = {T.min():.1f}-{T.max():.1f} C")
    return t, T


def attach_temperature(sample_name, sub, pyro_t, pyro_T):
    t_query = sub["time"].to_numpy() + TIME_OFFSET_S.get(sample_name, 0.0)
    outside = (t_query < pyro_t.min()) | (t_query > pyro_t.max())
    if outside.any():
        print(f"  [!] {outside.sum()} of {len(t_query)} PL frames outside pyrometer "
              f"time range; dropped.")
    sub = sub.copy()
    sub["temp"] = np.interp(t_query, pyro_t, pyro_T)
    return sub.loc[~outside].reset_index(drop=True)


# =============================================================================
# STATS
# =============================================================================
def linfit(x, y):
    if len(x) < 3 or np.ptp(x) == 0:
        return np.nan, np.nan, np.nan
    m, b = np.polyfit(x, y, 1)
    r = np.corrcoef(x, y)[0, 1]
    return m, b, r


# =============================================================================
# PLOTTING
# =============================================================================
SERIES = {
    "energy": dict(label="Peak Energy (eV)", color="#1f77b4", marker="s"),
    "radius": dict(label="Radius (nm)",      color="#d93838", marker="o"),
}
TEMP_COLOR = "black"

_FIGS = []   # (fig, [axes], file stem, layout group) - laid out and saved at the end
_MEASURE_CANVAS_IN = (10.0, 8.0)


def _title(sample_name):
    return "Control" if sample_name.lower() == "control" else sample_name


def _make_fig():
    """New off-screen figure with a BOX_IN x BOX_IN plot box (final size)."""
    W, H = _MEASURE_CANVAS_IN
    fig = Figure(figsize=(W, H), dpi=72)
    FigureCanvasAgg(fig)
    fig.patch.set_alpha(0.0)
    ax = fig.add_axes([(W - BOX_IN) / 2 / W, (H - BOX_IN) / 2 / H, BOX_IN / W, BOX_IN / H])
    ax.tick_params(axis='x', direction='in', width=SPINE_W, length=TICK_LEN,
                   labelsize=FS_TICK, pad=0.5 * FS_TICK)
    ax.set_facecolor('none')
    return fig, ax


def _setup_axis(ax, label, color):
    ax.set_ylabel(label, color=color, fontsize=FS_LABEL, labelpad=8)
    ax.tick_params(axis='y', labelcolor=color, direction='in', width=SPINE_W,
                   length=TICK_LEN, labelsize=FS_TICK)
    ax.ticklabel_format(axis='y', useOffset=False)   # plain values, no "+1.62" offset


def _legend(ax, loc='best'):
    """Legend on a translucent white patch so it stays readable over data."""
    leg = ax.legend(loc=loc, fontsize=FS_LEGEND, handlelength=1.4, borderpad=0.3,
                    labelspacing=0.3, frameon=True, fancybox=False)
    leg.get_frame().set_facecolor('white')
    leg.get_frame().set_edgecolor('none')
    leg.get_frame().set_alpha(0.85)
    return leg


def _pad_y_symmetric(fig, data_axes, ref_ax, artists, extra=0.03):
    """Adds the SAME empty margin above and below the data on every y-axis in
    `data_axes`, so the data stays centred. The margin is sized from the tallest
    of `artists` (legend, text) so they fit without covering data."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    box_h = ref_ax.get_window_extent(r).height
    f = max(a.get_window_extent(r).height for a in artists) / box_h + extra
    f = min(f, 0.30)
    for ax in data_axes:
        y0, y1 = ax.get_ylim()
        c, half = (y0 + y1) / 2, (y1 - y0) / 2 / (1 - 2 * f)
        ax.set_ylim(c - half, c + half)


def _finish(fig, axes, xlim, xlabel, title, stem, group="panels", xticks=None):
    ax1 = axes[0]
    if xlim is not None:
        ax1.set_xlim(*xlim)
    if xticks is not None:
        ax1.set_xticks(xticks)
    ax1.set_xlabel(xlabel, fontsize=FS_LABEL, labelpad=8)
    ax1.set_title(title, fontsize=FS_TITLE, pad=12)
    for ax in axes:
        ax.set_facecolor('none')
        for name, sp in ax.spines.items():
            sp.set_linewidth(SPINE_W)
            sp.set_color('black')
    _FIGS.append((fig, axes, stem, group))


def _pyro_in_window(sample_name, pyro_t, pyro_T, lo, hi):
    tp = pyro_t - TIME_OFFSET_S.get(sample_name, 0.0)   # pyrometer trace in PL time
    m = (tp >= lo) & (tp <= hi)
    return tp[m], pyro_T[m]


def _plot_series(ax, d, key, **kw):
    s = SERIES[key]
    d = d[d[key].notna()]
    ax.plot(d["time"], d[key], color=s["color"], marker=s["marker"],
            linewidth=LINE_W, markersize=MARKER_SIZE, **kw)


def plot_dual_vs_time(sample_name, sub, pyro_t, pyro_T, left, right,
                      window_name, window):
    """Dual Y-axis vs time. left: 'energy'/'radius'; right: 'temp' or 'energy'/'radius'."""
    lo, hi = window
    d = sub[(sub["time"] >= lo) & (sub["time"] <= hi)]
    if len(d) < 2:
        print(f"  [!] {sample_name} / {window_name}: <2 PL points in window, skipped.")
        return
    fig, ax1 = _make_fig()
    _plot_series(ax1, d, left)
    _setup_axis(ax1, SERIES[left]["label"], SERIES[left]["color"])

    ax2 = ax1.twinx()
    if right == "temp":
        tp, Tp = _pyro_in_window(sample_name, pyro_t, pyro_T, lo, hi)
        ax2.plot(tp, Tp, color=TEMP_COLOR, linewidth=LINE_W)
        _setup_axis(ax2, TEMP_UNIT_LABEL, TEMP_COLOR)
    else:
        _plot_series(ax2, d, right)
        _setup_axis(ax2, SERIES[right]["label"], SERIES[right]["color"])

    safe = sample_name.replace('-', '_')
    _finish(fig, [ax1, ax2], (lo, hi), 'Time (s)', _title(sample_name),
            f"dual_axis_{left}_{right}_vs_time_{safe}_{window_name}",
            xticks=WINDOW_XTICKS.get(window_name))


def plot_temp_energy_radius_vs_time(sample_name, sub, pyro_t, pyro_T,
                                    window_name, window):
    """Temperature (left) + Peak Energy (inner right) + Radius (outer right) vs time."""
    lo, hi = window
    d = sub[(sub["time"] >= lo) & (sub["time"] <= hi)]
    if len(d) < 2:
        print(f"  [!] {sample_name} / {window_name}: <2 PL points in window, skipped.")
        return
    fig, ax1 = _make_fig()

    # Left: Temperature
    tp, Tp = _pyro_in_window(sample_name, pyro_t, pyro_T, lo, hi)
    ax1.plot(tp, Tp, color=TEMP_COLOR, linewidth=LINE_W)
    _setup_axis(ax1, TEMP_UNIT_LABEL, TEMP_COLOR)

    # Inner right: Peak Energy
    ax2 = ax1.twinx()
    _plot_series(ax2, d, "energy")
    _setup_axis(ax2, SERIES["energy"]["label"], SERIES["energy"]["color"])

    # Outer right: Radius (its own axis line pushed out past the energy labels)
    ax3 = ax1.twinx()
    _plot_series(ax3, d, "radius")
    _setup_axis(ax3, SERIES["radius"]["label"], SERIES["radius"]["color"])
    for name in ('left', 'top', 'bottom'):
        ax3.spines[name].set_visible(False)

    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    gap_px = ax2.get_tightbbox(r).x1 - ax2.get_window_extent(r).x1
    ax3.spines['right'].set_position(('outward', gap_px * 72.0 / fig.dpi + 6))

    safe = sample_name.replace('-', '_')
    _finish(fig, [ax1, ax2, ax3], (lo, hi), 'Time (s)', _title(sample_name),
            f"triple_axis_temp_energy_radius_vs_time_{safe}_{window_name}",
            xticks=WINDOW_XTICKS.get(window_name))


def _layout_and_save(figs):
    """Gives every figure in `figs` the same canvas and plot-box position, then saves."""
    # 1) Measure how much room each figure's labels need around the plot box
    L = R = B = T = 0.0
    for fig, axes, _, _ in figs:
        fig.canvas.draw()
        r = fig.canvas.get_renderer()
        bbs = [ax.get_tightbbox(r) for ax in axes]
        box = axes[0].get_window_extent(r)
        L = max(L, (box.x0 - min(b.x0 for b in bbs)) / fig.dpi)
        R = max(R, (max(b.x1 for b in bbs) - box.x1) / fig.dpi)
        B = max(B, (box.y0 - min(b.y0 for b in bbs)) / fig.dpi)
        T = max(T, (max(b.y1 for b in bbs) - box.y1) / fig.dpi)
        try:                                   # free the measuring buffer
            fig.canvas.renderer = None
            fig.canvas._lastKey = None
        except Exception:
            pass

    m = FIG_MARGIN_IN
    W = m + L + BOX_IN + R + m
    H = m + B + BOX_IN + T + m
    pos = [(m + L) / W, (m + B) / H, BOX_IN / W, BOX_IN / H]
    print(f"  common size {W:.2f} x {H:.2f} in ({W*SAVE_DPI:.0f} x {H*SAVE_DPI:.0f} px), "
          f"plot box {BOX_IN:.2f} in")

    # 2) Apply the common layout and save
    saved = []
    for fig, axes, stem, _ in figs:
        fig.set_size_inches(W, H)
        for ax in axes:
            ax.set_position(pos)
        fn = os.path.join(OUTPUT_DIR, stem + ".png")
        fig.savefig(fn, dpi=SAVE_DPI, transparent=True)
        print(f"  \u2713 {fn}")
        saved.append((stem, fn, W, H))
    return saved


def save_all_figures():
    """Lays out and saves every figure. All per-sample plots ("panels") share one
    canvas size and plot-box position; the two summary plots share their own.
    Then (optionally) shows each exported image."""
    if not _FIGS:
        return
    saved = []
    for group in dict.fromkeys(g for *_, g in _FIGS):
        figs = [f for f in _FIGS if f[3] == group]
        print(f"\nSaving {len(figs)} '{group}' figures:")
        saved += _layout_and_save(figs)
    _FIGS.clear()

    if SHOW_PLOTS:
        print(f"\nShowing {len(saved)} figures - close each window to see the next.")
        for stem, fn, W, H in saved:
            img = plt.imread(fn)
            f = plt.figure(figsize=(W, H), dpi=100)
            a = f.add_axes([0, 0, 1, 1])
            a.imshow(img)
            a.axis('off')
            f.canvas.manager.set_window_title(stem)
            plt.show()
            plt.close(f)


def window_stats(sample_name, sub, window_name, window):
    lo, hi = window
    d = sub[(sub["time"] >= lo) & (sub["time"] <= hi)]
    if len(d) < 3:
        return None
    T = d["temp"].to_numpy()
    def _lf(col):
        y = d[col].to_numpy(); ok = np.isfinite(y)
        return linfit(T[ok], y[ok])
    mE, _, rE = _lf("energy")
    mR, _, rR = _lf("radius")
    return {
        "sample": sample_name, "window": window_name, "n_points": len(d),
        "T_min_C": T.min(), "T_max_C": T.max(),
        "dE_dT_meV_per_K": mE * 1e3, "r_E_T": rE,
        "dReff_dT_nm_per_K": mR, "r_Reff_T": rR,
    }


# =============================================================================
# THERMAL-SHIFT ANALYSIS
# =============================================================================
def fit_thermal_and_growth(sub, window=THERMAL_FIT_WINDOW, deg=GROWTH_POLY_DEG):
    """Least-squares fit of E = E0 + alpha*(T - FIT_T_CENTER_C) + sum_k beta_k*(t - t0)^k.
    Returns dict with alpha (eV/K), its standard error, growth coefficients,
    R^2, RMS residual, and the model curves for plotting."""
    lo, hi = window
    d = sub[(sub["time"] >= lo) & (sub["time"] <= hi) & sub["energy"].notna()]
    t = d["time"].to_numpy(); T = d["temp"].to_numpy(); E = d["energy"].to_numpy()
    if len(d) < deg + 4:
        raise ValueError("too few points in the thermal-fit window")
    t0 = lo
    cols = [np.ones_like(t), T - FIT_T_CENTER_C] + [(t - t0) ** k for k in range(1, deg + 1)]
    X = np.column_stack(cols)
    coef, *_ = np.linalg.lstsq(X, E, rcond=None)
    resid = E - X @ coef
    dof = len(E) - X.shape[1]
    s2 = resid @ resid / dof
    cov = s2 * np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(cov))
    r2 = 1 - (resid @ resid) / np.sum((E - E.mean()) ** 2)

    thermal_part = coef[1] * (T - FIT_T_CENTER_C)
    growth_part = X[:, 2:] @ coef[2:]
    return {
        "E0": coef[0], "alpha": coef[1], "alpha_se": se[1],
        "beta": coef[2:], "beta_se": se[2:], "t0": t0,
        "r2": r2, "rms": np.sqrt(s2), "n": len(E),
        "t": t, "E": E, "model": X @ coef,
        "thermal_part": thermal_part, "growth_part": growth_part,
        "range_thermal": np.ptp(thermal_part), "net_growth_shift": growth_part[-1] - growth_part[0],
        "net_total_shift": E[-1] - E[0] if len(E) else np.nan,
    }


def fit_brus_relation(sub):
    """Recovers the E(R) relation used to make the Radius column:
       E = Eg + A/R^2 - B/R   (Brus: confinement term A, Coulomb term B).
    Since R was computed from E, this fit should be essentially exact."""
    E = sub["energy"].to_numpy(); R = sub["radius"].to_numpy()
    ok = np.isfinite(E) & np.isfinite(R) & (R > 0)
    x = 1.0 / R[ok]
    X = np.column_stack([np.ones_like(x), x ** 2, -x])
    (Eg, A, B), *_ = np.linalg.lstsq(X, E[ok], rcond=None)
    rms = np.sqrt(np.mean((E[ok] - X @ np.array([Eg, A, B])) ** 2))
    return Eg, A, B, rms


def radius_from_energy(E, Eg, A, B, R_guess):
    """Inverts E = Eg + A x^2 - B x (x = 1/R); picks the root nearest the original R."""
    disc = B ** 2 + 4 * A * (E - Eg)
    with np.errstate(invalid='ignore'):
        sq = np.sqrt(disc)
        x1 = (B + sq) / (2 * A)
        x2 = (B - sq) / (2 * A)
    with np.errstate(divide='ignore', invalid='ignore'):
        xg = 1.0 / np.asarray(R_guess, dtype=float)
    pick1 = np.abs(x1 - xg) <= np.abs(x2 - xg)
    # Frames with no original radius: use the root branch most frames use
    known = np.isfinite(xg) & np.isfinite(x1)
    use1_default = (pick1[known].mean() >= 0.5) if known.any() else True
    pick1 = np.where(np.isfinite(xg), pick1, use1_default)
    x = np.where(pick1, x1, x2)
    x = np.where(disc < 0, np.nan, x)
    with np.errstate(divide='ignore', invalid='ignore'):
        return np.where(x > 0, 1.0 / x, np.nan)


def correct_for_temperature(sub, alpha, brus, from_s):
    """E_corr = E - alpha*(T_real - BRUS_EG_REF_TEMP_C) for t >= from_s, i.e. the peak
    energy referred to the temperature your Eg belongs to; R_corr from the same Brus relation."""
    Eg, A, B, _ = brus
    out = sub.copy()
    apply = out["time"] >= from_s
    out["energy_corr"] = out["energy"]
    out.loc[apply, "energy_corr"] = out.loc[apply, "energy"] - alpha * (out.loc[apply, "temp"] - BRUS_EG_REF_TEMP_C)
    out["radius_corr"] = out["radius"]
    out.loc[apply, "radius_corr"] = radius_from_energy(
        out.loc[apply, "energy_corr"].to_numpy(), Eg, A, B, out.loc[apply, "radius"].to_numpy())
    return out


def plot_thermal_fit(sample_name, fit, window):
    """Measured Peak Energy vs the fitted model, with the growth-only part, vs time."""
    fig, ax1 = _make_fig()
    sE = SERIES["energy"]
    ax1.plot(fit["t"], fit["E"], color=sE["color"], marker=sE["marker"], linestyle='none',
             markersize=MARKER_SIZE, label="Measured")
    ax1.plot(fit["t"], fit["model"], color='black', linewidth=LINE_W, label="Thermal + growth")
    ax1.plot(fit["t"], fit["E0"] + fit["growth_part"], color='gray', linewidth=LINE_W,
             linestyle='--', label=f"Growth only ({FIT_T_CENTER_C:.0f} \u00b0C)")
    _setup_axis(ax1, sE["label"], sE["color"])
    lo, hi = window
    ax1.set_xlim(lo, hi)
    note_txt = (f"\u03b1 = {fit['alpha']*1e3:.3f} \u00b1 {fit['alpha_se']*1e3:.3f} meV/K\n"
                f"R\u00b2 = {fit['r2']:.3f}")
    layout = THERMAL_FIT_LEGEND_LAYOUT.get(f"{lo:.0f}to{hi:.0f}s", "split")
    if layout == "stacked_lower":
        note = ax1.text(0.97, 0.03, note_txt, transform=ax1.transAxes, fontsize=FS_NOTE,
                        va='bottom', ha='right', multialignment='left')
        fig.canvas.draw()
        r = fig.canvas.get_renderer()
        top = ax1.transAxes.inverted().transform(
            (0, note.get_window_extent(r).y1))[1]
        ax1.legend(loc='lower right', bbox_to_anchor=(1.0, top + 0.01),
                   bbox_transform=ax1.transAxes, fontsize=FS_LEGEND, frameon=False,
                   handlelength=1.4, labelspacing=0.3, borderaxespad=0.4)
    else:
        ax1.text(0.03, 0.03, note_txt, transform=ax1.transAxes, fontsize=FS_NOTE,
                 va='bottom', ha='left')
        ax1.legend(loc='upper right', fontsize=FS_LEGEND, frameon=False, handlelength=1.4,
                   labelspacing=0.3, borderaxespad=0.4)
    safe = sample_name.replace('-', '_')
    _finish(fig, [ax1], (lo, hi), 'Time (s)', _title(sample_name),
            f"thermal_fit_energy_vs_time_{safe}_{lo:.0f}to{hi:.0f}s",
            xticks=WINDOW_XTICKS.get(f"{lo:.0f}to{hi:.0f}s"))


def plot_corrected_radius(sample_name, corr, pyro_t, pyro_T, window):
    """Original vs temperature-corrected Reff (left) with Temperature (right) vs time."""
    lo, hi = window
    d = corr[(corr["time"] >= lo) & (corr["time"] <= hi)]
    fig, ax1 = _make_fig()
    sR = SERIES["radius"]
    ax1.plot(d["time"], d["radius"], color=sR["color"], marker=sR["marker"],
             markersize=MARKER_SIZE, linewidth=LINE_W * 0.7, alpha=0.30,
             markerfacecolor='none', label="Original")
    ax1.plot(d["time"], d["radius_corr"], color=sR["color"], marker=sR["marker"],
             markersize=MARKER_SIZE, linewidth=LINE_W,
             label=f"T-corrected (E$_g$ at {BRUS_EG_REF_TEMP_C:.0f} \u00b0C)")
    _setup_axis(ax1, sR["label"], sR["color"])

    ax2 = ax1.twinx()
    tp, Tp = _pyro_in_window(sample_name, pyro_t, pyro_T, lo, hi)
    ax2.plot(tp, Tp, color=TEMP_COLOR, linewidth=LINE_W)
    _setup_axis(ax2, TEMP_UNIT_LABEL, TEMP_COLOR)
    ax1.set_xlim(lo, hi)
    h, l = ax1.get_legend_handles_labels()
    leg = ax2.legend(h, l, loc='lower right', fontsize=FS_LEGEND, frameon=False, handlelength=1.4,
                     labelspacing=0.3, borderaxespad=0.4)   # on the top axes, above the T line
    _pad_y_symmetric(fig, [ax1, ax2], ax1, [leg])

    safe = sample_name.replace('-', '_')
    _finish(fig, [ax1, ax2], (lo, hi), 'Time (s)', _title(sample_name),
            f"corrected_radius_temp_vs_time_{safe}_{lo:.0f}to{hi:.0f}s",
            xticks=WINDOW_XTICKS.get(f"{lo:.0f}to{hi:.0f}s"))


def plot_alpha_summary(thermal_rows):
    """alpha +/- standard error for each condition."""
    df = pd.DataFrame(thermal_rows)
    fig, ax1 = _make_fig()
    x = np.arange(len(df))
    ax1.errorbar(x, df["alpha_meV_per_K"], yerr=df["alpha_se_meV_per_K"], fmt='s',
                 color=SERIES["energy"]["color"], markersize=MARKER_SIZE * 1.4,
                 capsize=5, linewidth=LINE_W)
    ax1.set_xticks(x)
    ax1.set_xticklabels([_title(s) for s in df["sample"]], rotation=45, ha='right',
                        rotation_mode='anchor')
    ax1.set_xlim(-0.6, len(df) - 0.4)
    top = np.nanmax(df["alpha_meV_per_K"] + df["alpha_se_meV_per_K"])
    if top > 0:
        ax1.set_ylim(0, top * 1.25)   # start at zero so small differences aren't exaggerated
    _setup_axis(ax1, "d$E$/d$T$ (meV/K)", "black")
    _finish(fig, [ax1], None, '', "Thermal coefficient", "thermal_coefficient_alpha_by_condition",
            group="summary")


def scan_time_offset(sub, pyro_t, pyro_T, offsets=OFFSET_SCAN_S, deg=GROWTH_POLY_DEG):
    """Refits with T looked up at (t_PL + offset) for each offset. Returns arrays of R^2 and alpha."""
    r2s, alphas = [], []
    for o in offsets:
        tmp = sub.copy()
        tmp["temp"] = np.interp(tmp["time"].to_numpy() + o, pyro_t, pyro_T)
        f = fit_thermal_and_growth(tmp, deg=deg)
        r2s.append(f["r2"]); alphas.append(f["alpha"])
    return np.array(r2s), np.array(alphas)


def plot_offset_scan(scans):
    """R^2 vs PL-pyrometer time offset for every condition."""
    fig, ax1 = _make_fig()
    colors = ['#000000', '#1f77b4', '#2ca02c', '#d93838', '#9467bd']
    for k, (sample, (offs, r2s)) in enumerate(scans.items()):
        c = colors[k % len(colors)]
        ax1.plot(offs, r2s, color=c, marker='o', markersize=MARKER_SIZE * 0.8,
                 linewidth=LINE_W, label=_title(sample))
        b = np.argmax(r2s)
        ax1.plot(offs[b], r2s[b], marker='*', color=c, markersize=MARKER_SIZE * 3, linestyle='none')
    ax1.axvline(0, color='gray', linewidth=1.0, linestyle=':')
    _setup_axis(ax1, 'Fit R$^2$', 'black')
    _legend(ax1)
    _finish(fig, [ax1], None, 'Time offset (s)', "Time alignment", "time_offset_scan_R2",
            group="summary")


# =============================================================================
# MAIN
# =============================================================================
if __name__ == "__main__":
    if not os.path.exists(EXCEL_PATH):
        raise FileNotFoundError(f"Could not locate spreadsheet at: {EXCEL_PATH}")
    master = pd.read_excel(EXCEL_PATH, sheet_name=SHEET_NAME)

    rows = []
    thermal_rows = []
    offset_scans = {}
    for sample in SAMPLES:
        print(f"\n== {sample} ==")
        try:
            print(f"  pyrometer file: {PYRO_PATHS[sample]}")
            pyro_t, pyro_T = load_pyrometer(PYRO_PATHS[sample])
            sub = load_sample_series(sample, master)
            print(f"  PL t = {sub['time'].min():.1f}-{sub['time'].max():.1f} s")
            sub = attach_temperature(sample, sub, pyro_t, pyro_T)
            for wname, w in WINDOWS.items():
                for q in ("energy", "radius"):
                    plot_dual_vs_time(sample, sub, pyro_t, pyro_T, q, "temp", wname, w)
                res = window_stats(sample, sub, wname, w)
                if res:
                    rows.append(res)
                plot_temp_energy_radius_vs_time(sample, sub, pyro_t, pyro_T, wname, w)

            # --- Thermal-shift analysis ---
            r2s, alphas = scan_time_offset(sub, pyro_t, pyro_T)
            b = int(np.argmax(r2s))
            best_off = float(OFFSET_SCAN_S[b])
            offset_scans[sample] = (OFFSET_SCAN_S, r2s)
            print(f"  best time offset = {best_off:+.2f} s (R^2 {r2s[b]:.3f} vs {r2s[np.argmin(np.abs(OFFSET_SCAN_S))]:.3f} at 0 s)")
            if APPLY_BEST_OFFSET:
                sub = sub.copy()
                sub["temp"] = np.interp(sub["time"].to_numpy() + best_off, pyro_t, pyro_T)
            brus = fit_brus_relation(sub)
            Eg, A, B, brus_rms = brus
            print(f"  Brus Eg recovered from your data = {Eg:.4f} eV "
                  f"(BRUS_EG_REF_TEMP_C = {BRUS_EG_REF_TEMP_C:.0f} C - should be the temperature this Eg is for)")
            if brus_rms > 1e-4:
                print(f"  [!] Brus relation recovered with RMS {brus_rms*1e3:.3f} meV - the Radius "
                      f"column may not follow E = Eg + A/R^2 - B/R exactly; check R_corr.")
            safe = sample.replace('-', '_')

            for fw_name, fw in THERMAL_FIT_WINDOWS.items():
                try:
                    deg_fits = {d: fit_thermal_and_growth(sub, window=fw, deg=d) for d in COMPARE_POLY_DEGS}
                    fit = fit_thermal_and_growth(sub, window=fw)
                except ValueError as e:
                    print(f"  [!] {fw_name}: {e}")
                    continue
                corr = correct_for_temperature(sub, fit["alpha"], brus, from_s=fw[0])
                plot_thermal_fit(sample, fit, fw)
                plot_corrected_radius(sample, corr, pyro_t, pyro_T, fw)

                corr.rename(columns={"time": "time_s", "temp": "temp_C", "energy": "peak_energy_eV",
                                     "radius": "radius_nm", "energy_corr": "peak_energy_Tcorr_eV",
                                     "radius_corr": "radius_Tcorr_nm"}) \
                    .to_csv(os.path.join(OUTPUT_DIR, f"Tcorrected_{safe}_{fw_name}.csv"), index=False)

                w = (corr["time"] >= fw[0]) & (corr["time"] <= fw[1])
                # Sawtooth size: std of radius about a smooth (quadratic-in-time) trend
                def _jitter(col):
                    tt = corr.loc[w, "time"].to_numpy(); yy = corr.loc[w, col].to_numpy()
                    ok = np.isfinite(yy)
                    if ok.sum() < 4:
                        return np.nan
                    p = np.polyfit(tt[ok], yy[ok], 2)
                    return np.std(yy[ok] - np.polyval(p, tt[ok]))

                def _first_last(col):
                    v = corr.loc[w, col].dropna()
                    return (v.iloc[0], v.iloc[-1]) if len(v) else (np.nan, np.nan)
                R0, R1 = _first_last("radius")
                Rc0, Rc1 = _first_last("radius_corr")
                row = {
                    "sample": sample, "fit_window": fw_name,
                    "pyrometer_file": os.path.basename(PYRO_PATHS[sample]),
                    "pyro_T_max_C": float(np.max(pyro_T)), "n_points": fit["n"],
                    "alpha_meV_per_K": fit["alpha"] * 1e3, "alpha_se_meV_per_K": fit["alpha_se"] * 1e3,
                    "growth_poly_deg": GROWTH_POLY_DEG,
                    **{f"alpha_deg{d}_meV_per_K": f_["alpha"] * 1e3 for d, f_ in deg_fits.items()},
                    **{f"alpha_deg{d}_se_meV_per_K": f_["alpha_se"] * 1e3 for d, f_ in deg_fits.items()},
                    **{f"R2_deg{d}": f_["r2"] for d, f_ in deg_fits.items()},
                    "best_time_offset_s": best_off, "R2_at_best_offset": r2s[b],
                    "alpha_at_best_offset_meV_per_K": alphas[b] * 1e3,
                    "offset_applied": APPLY_BEST_OFFSET,
                    "Eg_ref_temp_C": BRUS_EG_REF_TEMP_C,
                    "growth_rate_at_start_meV_per_s": fit["beta"][0] * 1e3,
                    "growth_rate_at_end_meV_per_s": (sum(k * fit["beta"][k - 1] * (fw[1] - fit["t0"]) ** (k - 1)
                                                         for k in range(1, len(fit["beta"]) + 1)) * 1e3),
                    "fit_R2": fit["r2"], "fit_rms_meV": fit["rms"] * 1e3,
                    "total_shift_meV": fit["net_total_shift"] * 1e3,
                    "growth_shift_meV": fit["net_growth_shift"] * 1e3,
                    "thermal_swing_meV": fit["range_thermal"] * 1e3,
                    "R_start_nm": R0, "R_end_nm": R1, "Rcorr_start_nm": Rc0, "Rcorr_end_nm": Rc1,
                    "R_sawtooth_nm": _jitter("radius"), "Rcorr_sawtooth_nm": _jitter("radius_corr"),
                    "brus_Eg_eV": Eg, "brus_A_eV_nm2": A, "brus_B_eV_nm": B,
                    "brus_fit_rms_ueV": brus_rms * 1e6,
                }
                thermal_rows.append(row)
                print(f"  [{fw_name}] alpha = {row['alpha_meV_per_K']:.3f} +/- {row['alpha_se_meV_per_K']:.3f} meV/K, "
                      f"R^2 = {fit['r2']:.3f}  |  by growth degree: " +
                      ", ".join(f"deg{d}: {f_['alpha']*1e3:.3f}" for d, f_ in deg_fits.items()))
        except Exception as e:
            print(f"[!] Error processing {sample}: {e}")

    if rows:
        summary = pd.DataFrame(rows)
        out = os.path.join(OUTPUT_DIR, "peakE_Reff_vs_T_fits.csv")
        summary.to_csv(out, index=False)
        with pd.option_context('display.width', 200, 'display.max_columns', 20):
            print("\n", summary.round(4).to_string(index=False))
        print(f"\nFit summary -> {out}")

    if thermal_rows:
        tdf = pd.DataFrame(thermal_rows)
        out = os.path.join(OUTPUT_DIR, "thermal_shift_summary.csv")
        tdf.to_csv(out, index=False)
        with pd.option_context('display.width', 250, 'display.max_columns', 30):
            print("\n", tdf.round(4).to_string(index=False))
        print(f"\nThermal-shift summary -> {out}")
        primary = [r for r in thermal_rows
                   if THERMAL_FIT_WINDOWS.get(r["fit_window"]) == THERMAL_FIT_WINDOW]
        if primary:
            plot_alpha_summary(primary)
    if offset_scans:
        plot_offset_scan(offset_scans)

    save_all_figures()
