# -*- coding: utf-8 -*-
"""
Peak Energy / Reff + Temperature vs Time Dual-Axis Suite ("RadiusResults_All" Sheet)
=============================================================================
1. Reads Peak Energy + Radius + time for each sample from the master sheet.
2. Loads the pyrometer trace from the 12.3.2 scan file (JSON header, then a
   tab-delimited table after the "DATA" line) and interpolates it onto the
   PL time axis.
3. For each sample and each time window in WINDOWS, makes two 1:1 square
   dual Y-axis plots vs time:
     - Peak Energy (left) + Temperature (right)
     - Radius (left)      + Temperature (right)
   plus one Peak Energy + Radius (left) / Temperature (right) plot for 100-150 s.
4. Prints and saves a summary CSV of the linear slopes (dE/dT, dReff/dT)
   and Pearson r in each window.
"""

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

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

SAMPLES = ["control", "3-APA", "4-ABA", "5-AVA", "7-AHA"]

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
TIME_OFFSET_S = {s: 0.0 for s in SAMPLES}

# Time windows (s): name -> (start, end)
WINDOWS = {
    "0to150s": (0.0, 150.0),
    "100to150s": (100.0, 150.0),
}
ENERGY_RADIUS_WINDOW = (100.0, 150.0)   # window for the Energy + Radius + Temp plot
TEMP_UNIT_LABEL = "Temperature (\u00b0C)"

# --- Thermal-shift analysis -------------------------------------------------
# Regression in this window:  E(t) = E0 + alpha*(T(t) - FIT_T_CENTER_C) + growth(t)
# growth(t) is a polynomial in time of degree GROWTH_POLY_DEG (1 = constant rate,
# 2 = rate allowed to speed up / slow down). alpha is also reported for every
# degree in COMPARE_POLY_DEGS so you can check it doesn't depend on that choice.
THERMAL_FIT_WINDOW = (100.0, 150.0)
GROWTH_POLY_DEG = 2
COMPARE_POLY_DEGS = (1, 2, 3)
FIT_T_CENTER_C = 100.0       # only sets where the grey "growth only" line is drawn

# Temperature at which the bulk band gap (Eg) used in your Brus calculation is
# valid. The correction converts every frame's peak energy to this temperature
# using the REAL pyrometer temperature of that frame, so R_corr is computed with
# the right band gap. Removing the sawtooth does not depend on this value; the
# absolute radius does (~alpha*(T_film - this) of band-gap error otherwise).
BRUS_EG_REF_TEMP_C = 100.0

# Apply the correction to frames from this time onward (s). alpha is measured
# near 100 C (cubic phase), so it is not applied to the cold/ramp frames.
CORRECT_FROM_S = 100.0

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
    sub = sub.apply(pd.to_numeric, errors='coerce').dropna().reset_index(drop=True)
    print(f"  [{sample_name}] time='{time_col}', energy='{energy_col}', radius='{radius_col}'")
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


def _style_axes(ax1, ax2):
    for ax in (ax1, ax2):
        ax.set_facecolor('none')
        for spine in ax.spines.values():
            spine.set_visible(True)
            spine.set_linewidth(1.2)
            spine.set_color('black')
    for t in ax1.get_xticklabels() + ax1.get_yticklabels() + ax2.get_yticklabels():
        t.set_fontname('Arial')


def _save_and_show(fig, stem):
    """Saves to OUTPUT_DIR, then opens the plot in a window (close it to continue)."""
    fn = os.path.join(OUTPUT_DIR, stem + ".png")
    fig.savefig(fn, dpi=300, transparent=True, bbox_inches=None)
    print(f"  \u2713 {fn}")
    plt.rcParams['savefig.directory'] = OUTPUT_DIR
    fig.canvas.manager.set_window_title(stem)
    plt.show()  # blocks until the window is closed, then the next plot opens
    plt.close(fig)


AXES_RECT = [0.15, 0.15, 0.70, 0.75]   # starting layout; _fit_square_layout refines it
FIG_MARGIN_IN = 0.10                     # min gap between any text and the image edge (in)


def _fit_square_layout(fig, axes, margin_in=FIG_MARGIN_IN, passes=3):
    """Resizes/centers the square plot box so all tick labels, axis titles and
    the title fit inside the figure (nothing cut off on export)."""
    W, H = fig.get_size_inches() * fig.dpi
    m = margin_in * fig.dpi
    for _ in range(passes):
        fig.canvas.draw()
        r = fig.canvas.get_renderer()
        bbs = [ax.get_tightbbox(r) for ax in axes]
        x0 = min(b.x0 for b in bbs); x1 = max(b.x1 for b in bbs)
        y0 = min(b.y0 for b in bbs); y1 = max(b.y1 for b in bbs)
        box = axes[0].get_window_extent(r)
        dl, dr = box.x0 - x0, x1 - box.x1
        db, dt = box.y0 - y0, y1 - box.y1
        side = min(W - 2 * m - dl - dr, H - 2 * m - db - dt)
        left = m + dl + (W - 2 * m - dl - dr - side) / 2
        bottom = m + db + (H - 2 * m - db - dt - side) / 2
        for ax in axes:
            ax.set_position([left / W, bottom / H, side / W, side / H])


def _setup_axis(ax, label, color):
    ax.set_ylabel(label, color=color, fontsize=18, fontname='Arial', labelpad=10)
    ax.tick_params(axis='y', labelcolor=color, direction='in', width=1.0,
                   length=5, labelsize=12)
    ax.ticklabel_format(axis='y', useOffset=False)   # plain values, no "+1.62" offset


def plot_dual_vs_time(sample_name, sub, pyro_t, pyro_T, left, right,
                      window_name, window):
    """Dual Y-axis vs time.
    left:  'energy' or 'radius'  (PL data, markers)
    right: 'temp' (pyrometer trace) or 'energy'/'radius' (PL data, markers)"""
    lo, hi = window
    d = sub[(sub["time"] >= lo) & (sub["time"] <= hi)]
    if len(d) < 2:
        print(f"  [!] {sample_name} / {window_name}: <2 PL points in window, skipped.")
        return

    fig = plt.figure(figsize=(6.0, 6.0), dpi=100)  # screen dpi; saved at 300
    fig.patch.set_alpha(0.0)
    ax1 = fig.add_axes(AXES_RECT)
    ax1.set_box_aspect(1.0)

    # Left axis
    sL = SERIES[left]
    ax1.plot(d["time"], d[left], color=sL["color"], marker=sL["marker"],
             linewidth=1.0, markersize=3.0)
    _setup_axis(ax1, sL["label"], sL["color"])
    ax1.tick_params(axis='x', direction='in', width=1.0, length=5, labelsize=12, pad=9)

    # Right axis
    ax2 = ax1.twinx()
    if right == "temp":
        off = TIME_OFFSET_S.get(sample_name, 0.0)   # pyrometer trace in PL time
        tp = pyro_t - off
        mp = (tp >= lo) & (tp <= hi)
        ax2.plot(tp[mp], pyro_T[mp], color=TEMP_COLOR, linewidth=1.0)
        _setup_axis(ax2, TEMP_UNIT_LABEL, TEMP_COLOR)
    else:
        sR = SERIES[right]
        ax2.plot(d["time"], d[right], color=sR["color"], marker=sR["marker"],
                 linewidth=1.0, markersize=3.0)
        _setup_axis(ax2, sR["label"], sR["color"])

    ax1.set_xlim(lo, hi)
    ax1.set_xlabel('Time (s)', fontsize=18, fontname='Arial', labelpad=10)
    title = "Control" if sample_name.lower() == "control" else sample_name
    ax1.set_title(title, fontsize=18, fontname='Arial', pad=10)
    _style_axes(ax1, ax2)
    _fit_square_layout(fig, [ax1, ax2])

    safe = sample_name.replace('-', '_')
    _save_and_show(fig, f"dual_axis_{left}_{right}_vs_time_{safe}_{window_name}_square")


def plot_energy_radius_temp_vs_time(sample_name, sub, pyro_t, pyro_T,
                                    window_name, window):
    """Peak Energy (inner left axis) + Radius (outer left axis) + Temperature (right) vs time."""
    lo, hi = window
    d = sub[(sub["time"] >= lo) & (sub["time"] <= hi)]
    if len(d) < 2:
        print(f"  [!] {sample_name} / {window_name}: <2 PL points in window, skipped.")
        return

    fig = plt.figure(figsize=(6.0, 6.0), dpi=100)  # screen dpi; saved at 300
    fig.patch.set_alpha(0.0)
    ax1 = fig.add_axes(AXES_RECT)
    ax1.set_box_aspect(1.0)

    # Inner left: Peak Energy
    sE = SERIES["energy"]
    ax1.plot(d["time"], d["energy"], color=sE["color"], marker=sE["marker"],
             linewidth=1.0, markersize=3.0)
    _setup_axis(ax1, sE["label"], sE["color"])
    ax1.tick_params(axis='x', direction='in', width=1.0, length=5, labelsize=12, pad=9)

    # Outer left: Radius (second axis whose spine is moved out to the left)
    ax3 = ax1.twinx()
    sR = SERIES["radius"]
    ax3.plot(d["time"], d["radius"], color=sR["color"], marker=sR["marker"],
             linewidth=1.0, markersize=3.0)
    ax3.yaxis.set_label_position('left')
    ax3.yaxis.set_ticks_position('left')
    _setup_axis(ax3, sR["label"], sR["color"])
    ax3.spines['left'].set_visible(True)
    ax3.spines['right'].set_visible(False)
    ax3.spines['top'].set_visible(False)
    ax3.spines['bottom'].set_visible(False)

    # Right: Temperature
    ax2 = ax1.twinx()
    off = TIME_OFFSET_S.get(sample_name, 0.0)
    tp = pyro_t - off
    mp = (tp >= lo) & (tp <= hi)
    ax2.plot(tp[mp], pyro_T[mp], color=TEMP_COLOR, linewidth=1.0)
    _setup_axis(ax2, TEMP_UNIT_LABEL, TEMP_COLOR)

    ax1.set_xlim(lo, hi)
    ax1.set_xlabel('Time (s)', fontsize=18, fontname='Arial', labelpad=10)
    title = "Control" if sample_name.lower() == "control" else sample_name
    ax1.set_title(title, fontsize=18, fontname='Arial', pad=10)
    _style_axes(ax1, ax2)
    for t in ax3.get_yticklabels():
        t.set_fontname('Arial')
    for sp in ('left',):
        ax3.spines[sp].set_linewidth(1.2)
        ax3.spines[sp].set_color('black')

    # Push the Radius spine out just past the Peak Energy tick labels + title
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    gap_px = ax1.get_window_extent(r).x0 - ax1.get_tightbbox(r).x0
    ax3.spines['left'].set_position(('outward', gap_px * 72.0 / fig.dpi + 8))

    _fit_square_layout(fig, [ax1, ax2, ax3])

    safe = sample_name.replace('-', '_')
    _save_and_show(fig, f"triple_axis_energy_radius_temp_vs_time_{safe}_{window_name}_square")


def window_stats(sample_name, sub, window_name, window):
    lo, hi = window
    d = sub[(sub["time"] >= lo) & (sub["time"] <= hi)]
    if len(d) < 3:
        return None
    T = d["temp"].to_numpy()
    mE, _, rE = linfit(T, d["energy"].to_numpy())
    mR, _, rR = linfit(T, d["radius"].to_numpy())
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
    d = sub[(sub["time"] >= lo) & (sub["time"] <= hi)]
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
    xg = 1.0 / R_guess
    x = np.where(np.abs(x1 - xg) <= np.abs(x2 - xg), x1, x2)
    x = np.where(disc < 0, np.nan, x)
    with np.errstate(divide='ignore', invalid='ignore'):
        return np.where(x > 0, 1.0 / x, np.nan)


def correct_for_temperature(sub, alpha, brus):
    """E_corr = E - alpha*(T_real - BRUS_EG_REF_TEMP_C) for t >= CORRECT_FROM_S, i.e. the peak
    energy referred to the temperature your Eg belongs to; R_corr from the same Brus relation."""
    Eg, A, B, _ = brus
    out = sub.copy()
    apply = out["time"] >= CORRECT_FROM_S
    out["energy_corr"] = out["energy"]
    out.loc[apply, "energy_corr"] = out.loc[apply, "energy"] - alpha * (out.loc[apply, "temp"] - BRUS_EG_REF_TEMP_C)
    out["radius_corr"] = out["radius"]
    out.loc[apply, "radius_corr"] = radius_from_energy(
        out.loc[apply, "energy_corr"].to_numpy(), Eg, A, B, out.loc[apply, "radius"].to_numpy())
    return out


def _new_square_fig():
    fig = plt.figure(figsize=(6.0, 6.0), dpi=100)
    fig.patch.set_alpha(0.0)
    ax1 = fig.add_axes(AXES_RECT)
    ax1.set_box_aspect(1.0)
    ax1.tick_params(axis='x', direction='in', width=1.0, length=5, labelsize=12, pad=9)
    return fig, ax1


def _title(sample_name):
    return "Control" if sample_name.lower() == "control" else sample_name


def plot_thermal_fit(sample_name, fit):
    """Measured Peak Energy vs the fitted model, with the growth-only part, vs time."""
    fig, ax1 = _new_square_fig()
    sE = SERIES["energy"]
    ax1.plot(fit["t"], fit["E"], color=sE["color"], marker=sE["marker"], linestyle='none',
             markersize=3.0, label="Measured")
    ax1.plot(fit["t"], fit["model"], color='black', linewidth=1.2, label="Fit: thermal + growth")
    ax1.plot(fit["t"], fit["E0"] + fit["growth_part"], color='gray', linewidth=1.2,
             linestyle='--', label=f"Growth only (T = {FIT_T_CENTER_C:.0f} \u00b0C)")
    _setup_axis(ax1, sE["label"], sE["color"])
    ax1.set_xlim(*THERMAL_FIT_WINDOW)
    ax1.set_xlabel('Time (s)', fontsize=18, fontname='Arial', labelpad=10)
    ax1.set_title(_title(sample_name), fontsize=18, fontname='Arial', pad=10)
    ax1.legend(frameon=False, fontsize=10, loc='best', prop={'family': 'Arial', 'size': 10})
    ax1.text(0.03, 0.03,
             f"\u03b1 = {fit['alpha']*1e3:.3f} \u00b1 {fit['alpha_se']*1e3:.3f} meV/K\n"
             f"R\u00b2 = {fit['r2']:.3f}   (growth poly. deg. {GROWTH_POLY_DEG})",
             transform=ax1.transAxes, fontsize=11, fontname='Arial', va='bottom')
    for sp in ax1.spines.values():
        sp.set_linewidth(1.2)
    ax1.set_facecolor('none')
    for t in ax1.get_xticklabels() + ax1.get_yticklabels():
        t.set_fontname('Arial')
    _fit_square_layout(fig, [ax1])
    safe = sample_name.replace('-', '_')
    _save_and_show(fig, f"thermal_fit_energy_vs_time_{safe}_100to150s_square")


def plot_corrected_radius(sample_name, corr, pyro_t, pyro_T, window):
    """Original vs temperature-corrected Reff (left) with Temperature (right) vs time."""
    lo, hi = window
    d = corr[(corr["time"] >= lo) & (corr["time"] <= hi)]
    fig, ax1 = _new_square_fig()
    sR = SERIES["radius"]
    ax1.plot(d["time"], d["radius"], color=sR["color"], marker=sR["marker"], markersize=3.0,
             linewidth=0.8, alpha=0.30, markerfacecolor='none', label="Original")
    ax1.plot(d["time"], d["radius_corr"], color=sR["color"], marker=sR["marker"], markersize=3.0,
             linewidth=1.0, label=f"T-corrected (E$_g$ at {BRUS_EG_REF_TEMP_C:.0f} \u00b0C)")
    _setup_axis(ax1, sR["label"], sR["color"])

    ax2 = ax1.twinx()
    tp = pyro_t - TIME_OFFSET_S.get(sample_name, 0.0)
    mp = (tp >= lo) & (tp <= hi)
    ax2.plot(tp[mp], pyro_T[mp], color=TEMP_COLOR, linewidth=1.0)
    _setup_axis(ax2, TEMP_UNIT_LABEL, TEMP_COLOR)

    ax1.set_xlim(lo, hi)
    ax1.set_xlabel('Time (s)', fontsize=18, fontname='Arial', labelpad=10)
    ax1.set_title(_title(sample_name), fontsize=18, fontname='Arial', pad=10)
    ax1.legend(frameon=False, loc='lower right', prop={'family': 'Arial', 'size': 10})
    _style_axes(ax1, ax2)
    _fit_square_layout(fig, [ax1, ax2])
    safe = sample_name.replace('-', '_')
    _save_and_show(fig, f"corrected_radius_temp_vs_time_{safe}_100to150s_square")


def plot_alpha_summary(thermal_rows):
    """alpha +/- standard error for each condition."""
    df = pd.DataFrame(thermal_rows)
    fig, ax1 = _new_square_fig()
    x = np.arange(len(df))
    ax1.errorbar(x, df["alpha_meV_per_K"], yerr=df["alpha_se_meV_per_K"], fmt='s',
                 color=SERIES["energy"]["color"], markersize=6, capsize=4, linewidth=1.2)
    ax1.set_xticks(x)
    ax1.set_xticklabels([_title(s) for s in df["sample"]], fontsize=12)
    ax1.set_xlim(-0.6, len(df) - 0.4)
    top = np.nanmax(df["alpha_meV_per_K"] + df["alpha_se_meV_per_K"])
    if top > 0:
        ax1.set_ylim(0, top * 1.25)   # start at zero so small differences aren't exaggerated
    ax1.set_ylabel("d$E$/d$T$ (meV/K)", fontsize=18, fontname='Arial', labelpad=10)
    ax1.tick_params(axis='y', direction='in', width=1.0, length=5, labelsize=12)
    ax1.set_title("Thermal coefficient of peak energy", fontsize=16, fontname='Arial', pad=10)
    for sp in ax1.spines.values():
        sp.set_linewidth(1.2)
    ax1.set_facecolor('none')
    for t in ax1.get_xticklabels() + ax1.get_yticklabels():
        t.set_fontname('Arial')
    _fit_square_layout(fig, [ax1])
    _save_and_show(fig, "thermal_coefficient_alpha_by_condition_square")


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
    fig, ax1 = _new_square_fig()
    colors = ['#000000', '#1f77b4', '#2ca02c', '#d93838', '#9467bd']
    for k, (sample, (offs, r2s)) in enumerate(scans.items()):
        c = colors[k % len(colors)]
        ax1.plot(offs, r2s, color=c, marker='o', markersize=3.0, linewidth=1.0, label=_title(sample))
        b = np.argmax(r2s)
        ax1.plot(offs[b], r2s[b], marker='*', color=c, markersize=10, linestyle='none')
    ax1.axvline(0, color='gray', linewidth=0.8, linestyle=':')
    ax1.set_xlabel('Time offset (s)', fontsize=18, fontname='Arial', labelpad=10)
    ax1.set_ylabel('Fit R$^2$', fontsize=18, fontname='Arial', labelpad=10)
    ax1.tick_params(axis='y', direction='in', width=1.0, length=5, labelsize=12)
    ax1.set_title("PL vs pyrometer time alignment", fontsize=16, fontname='Arial', pad=10)
    ax1.legend(frameon=False, loc='lower center', prop={'family': 'Arial', 'size': 10})
    for sp in ax1.spines.values():
        sp.set_linewidth(1.2)
    ax1.set_facecolor('none')
    for t in ax1.get_xticklabels() + ax1.get_yticklabels():
        t.set_fontname('Arial')
    _fit_square_layout(fig, [ax1])
    _save_and_show(fig, "time_offset_scan_R2_square")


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
            # 5th plot: Peak Energy + Radius (left) with Temperature (right)
            plot_energy_radius_temp_vs_time(sample, sub, pyro_t, pyro_T,
                                            "100to150s", ENERGY_RADIUS_WINDOW)

            # --- Thermal-shift analysis ---
            r2s, alphas = scan_time_offset(sub, pyro_t, pyro_T)
            b = int(np.argmax(r2s))
            best_off = float(OFFSET_SCAN_S[b])
            offset_scans[sample] = (OFFSET_SCAN_S, r2s)
            print(f"  best time offset = {best_off:+.2f} s (R^2 {r2s[b]:.3f} vs {r2s[np.argmin(np.abs(OFFSET_SCAN_S))]:.3f} at 0 s)")
            if APPLY_BEST_OFFSET:
                sub = sub.copy()
                sub["temp"] = np.interp(sub["time"].to_numpy() + best_off, pyro_t, pyro_T)
            deg_fits = {d: fit_thermal_and_growth(sub, deg=d) for d in COMPARE_POLY_DEGS}
            fit = fit_thermal_and_growth(sub)
            brus = fit_brus_relation(sub)
            corr = correct_for_temperature(sub, fit["alpha"], brus)
            plot_thermal_fit(sample, fit)
            plot_corrected_radius(sample, corr, pyro_t, pyro_T, THERMAL_FIT_WINDOW)

            safe = sample.replace('-', '_')
            corr.rename(columns={"time": "time_s", "temp": "temp_C", "energy": "peak_energy_eV",
                                 "radius": "radius_nm", "energy_corr": "peak_energy_Tcorr_eV",
                                 "radius_corr": "radius_Tcorr_nm"}) \
                .to_csv(os.path.join(OUTPUT_DIR, f"Tcorrected_{safe}.csv"), index=False)

            w = (corr["time"] >= THERMAL_FIT_WINDOW[0]) & (corr["time"] <= THERMAL_FIT_WINDOW[1])
            # Sawtooth size: std of radius about a smooth (quadratic-in-time) trend
            def _jitter(col):
                tt = corr.loc[w, "time"].to_numpy(); yy = corr.loc[w, col].to_numpy()
                ok = np.isfinite(yy)
                p = np.polyfit(tt[ok], yy[ok], 2)
                return np.std(yy[ok] - np.polyval(p, tt[ok]))
            Eg, A, B, brus_rms = brus
            row = {
                "sample": sample, "pyrometer_file": os.path.basename(PYRO_PATHS[sample]),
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
                "growth_rate_at_end_meV_per_s": (sum(k * fit["beta"][k - 1] * (THERMAL_FIT_WINDOW[1] - fit["t0"]) ** (k - 1)
                                                     for k in range(1, len(fit["beta"]) + 1)) * 1e3),
                "fit_R2": fit["r2"], "fit_rms_meV": fit["rms"] * 1e3,
                "total_shift_meV": fit["net_total_shift"] * 1e3,
                "growth_shift_meV": fit["net_growth_shift"] * 1e3,
                "thermal_swing_meV": fit["range_thermal"] * 1e3,
                "R_start_nm": corr.loc[w, "radius"].iloc[0], "R_end_nm": corr.loc[w, "radius"].iloc[-1],
                "Rcorr_start_nm": corr.loc[w, "radius_corr"].iloc[0],
                "Rcorr_end_nm": corr.loc[w, "radius_corr"].iloc[-1],
                "R_sawtooth_nm": _jitter("radius"), "Rcorr_sawtooth_nm": _jitter("radius_corr"),
                "brus_Eg_eV": Eg, "brus_A_eV_nm2": A, "brus_B_eV_nm": B,
                "brus_fit_rms_ueV": brus_rms * 1e6,
            }
            thermal_rows.append(row)
            print(f"  alpha = {row['alpha_meV_per_K']:.3f} +/- {row['alpha_se_meV_per_K']:.3f} meV/K, "
                  f"R^2 = {fit['r2']:.3f}  |  by growth degree: " +
                  ", ".join(f"deg{d}: {f_['alpha']*1e3:.3f}" for d, f_ in deg_fits.items()))
            print(f"  Brus Eg recovered from your data = {brus[0]:.4f} eV "
                  f"(BRUS_EG_REF_TEMP_C = {BRUS_EG_REF_TEMP_C:.0f} C - should be the temperature this Eg is for)")
            if brus_rms > 1e-4:
                print(f"  [!] Brus relation recovered with RMS {brus_rms*1e3:.3f} meV - the Radius "
                      f"column may not follow E = Eg + A/R^2 - B/R exactly; check R_corr.")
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
        plot_alpha_summary(thermal_rows)
    if offset_scans:
        plot_offset_scan(offset_scans)
