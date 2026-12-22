# -*- coding: utf-8 -*-
r"""
===============================================================================
SOP: RADIUS AND DOMAIN SIZE PLOTS  (PL/Brus R_eff and GIWAXS/Scherrer D_hkl)
===============================================================================
Author / contact : Matthew Dailey, University of Arizona
Last updated     : 2026-12-22

1. PURPOSE
-------------------------------------------------------------------------------
Plots two measurements against time for each sample (Control, 3-APA, 4-ABA,
5-AVA, 7-AHA):
  - Brus:     effective radius, R_eff, from PL (optical)
  - Scherrer: domain size, D_hkl, from GIWAXS (structural)
You choose Brus, Scherrer, or Both when you run it. The script makes a plot
for each sample, plus one master plot with every sample overlaid.
All plots share the same canvas size, fonts, and square plot box.
The script only reads your data files. It never changes them.

2. WHAT YOU NEED
-------------------------------------------------------------------------------
  - Python 3 with these packages (run once in a terminal):
        pip install pandas numpy "matplotlib>=3.3" openpyxl
  - The master data file (260717_Master_Data.xlsx)
  - One Scherrer results CSV for each sample
A sample needs BOTH its CSV and the Excel file, even if you only plot one type.

3. HOW THE DATA FILES MUST BE SET UP
-------------------------------------------------------------------------------
Excel file (Brus data)
  - Sheet name: RadiusResults_All
  - Row 1 holds the column headers. Data starts in row 2.
  - Each sample needs these two columns (shown for 3-APA):
        PL_FitResults_3apa__time_s         time in seconds
        PL_FitResults_3apa__radius_nm      radius in nm
    Sample IDs:  control   3apa   4aba   5ava   7aha
    Capitalization does not matter. Note the TWO underscores after the ID.
  - WARNING: if a header does not match, the script may use another sample's
    column without telling you. Check the headers before you run.

Scherrer CSV files (one per sample)
  - Time column: header contains "time_value", "time", or "frame"
  - Size column: header contains "scherrer_domain_size", "size", "scherrer",
    or "length"
  - The script tries these words in the order listed and uses the first match.
  - Time must be in seconds and size in nm. The script does not convert units.

4. BEFORE YOU RUN: EDIT THESE LINES
-------------------------------------------------------------------------------
    MASTER_BRUS_EXCEL    full path to the Excel file on your computer
    SAMPLE_CONFIGS       "scherrer_csv": full path to each sample's CSV
                         "time_shift":   seconds added to that sample's
                                         Scherrer time (see Section 7)
    SAMPLE_TIME_BOUNDS   t0 and tf for each sample, in seconds. These only set
                         where the dots go.
    Output folder        set in TWO places. Search for "Downloads" and change
                         both the filename and master_filename lines. The
                         folder must already exist.
Keep the r before the quotes in the paths. Windows paths need it.

5. HOW TO RUN
-------------------------------------------------------------------------------
  1. Close the Excel file, so the script reads your last saved version.
  2. Run the script from your editor, or in a terminal:
         python your_script_name.py
  3. When asked, type a word: Scherrer, Brus, or Both. Then press Enter.
     Typing 1, 2, or 3 does not work. Pressing Enter alone picks Both.
  4. Look for an "Exported standardized square plot" message for each file.
     Plots are saved straight to files. No plot windows open.

6. WHAT YOU GET
-------------------------------------------------------------------------------
Square PNG files (300 dpi, transparent background) in the output folder:

    Choice      Files    Names
    Scherrer    6        sample_<ID>_square_ppt_scherrer.png
                         master_comparison_square_ppt_scherrer.png
    Both        6        sample_<ID>_square_ppt_both.png
                         master_comparison_square_ppt_both.png
    Brus        24       sample_<ID>_square_ppt_brus_<style>.png
                         master_comparison_square_ppt_brus_<style>.png

Brus makes 4 styles of every plot:
    dashed_nodots    dash-dot line, no t0/tf dots
    dashed_dots      dash-dot line, with t0/tf dots
    solid_nodots     solid line, no t0/tf dots
    solid_dots       solid line, with t0/tf dots
WARNING: running the script again overwrites files with these names.

7. WHAT THE SCRIPT DOES TO THE DATA
-------------------------------------------------------------------------------
Scherrer data
  1. Drops rows with a missing time or size, then sorts by time.
  2. Shifts the time axis later, in two steps:
       a. Adds the time between the 1st and 16th data points. This is
          skipped if there are 15 points or fewer.
       b. Adds the sample's "time_shift":
              Control 4.5 s     5-AVA 1.5 s     all others 0 s
Brus data
  1. Drops rows with a missing time or radius, then sorts by time.
  2. The time axis is NOT shifted.
Both
  - Keeps only 45 to 275 s (after any shift).
  - No smoothing or fitting is done here.

t0/tf dots (Brus only)
  - Each dot sits on the line at the t0 or tf time you entered. Its radius is
    interpolated between the two nearest data points.
  - The script does not calculate t0 or tf.

Axis limits (points outside these are cut off):
    Plot                             Time axis (s)    Y-axis (nm)
    Brus, individual and master      75 to 115        4 to 14
    Scherrer or Both, individual     75 to 115        scales to each sample
    Scherrer or Both, master         75 to 115        0 to 60
The individual Scherrer and Both plots scale to the largest value from 45 to
275 s, which may be outside the time shown. Do not compare line heights
between them by eye.

8. COMMON CHANGES
-------------------------------------------------------------------------------
    Add a sample            add a block to SAMPLE_CONFIGS and a line to
                            SAMPLE_TIME_BOUNDS
    Colors, legend names    "master_color" and "label" in SAMPLE_CONFIGS. If
                            you change a label, change it in
                            SAMPLE_TIME_BOUNDS too, or its dots disappear.
    Scherrer time shift     "time_shift" in SAMPLE_CONFIGS, and time_offset in
                            load_and_clean_sample()
    Axis ranges, ticks      ax.set_xlim, ax.set_ylim, ax.set_xticks, and
                            ax.set_yticks in BOTH render_single_... functions
    Line thickness          linewidth in the ax.plot(...) calls

9. TROUBLESHOOTING
-------------------------------------------------------------------------------
    "Paths unreachable"           The CSV or Excel path for that sample is
                                  wrong. The sample is skipped.
    "Processing broke down"       Read the end of the message. Common causes:
                                  wrong sheet name, missing columns, openpyxl
                                  not installed, or no output folder.
    "Could not map ..."           A column header was not recognized (see
                                  Section 3).
    Two samples look identical    A header is probably misspelled, so the
                                  script used the wrong column (see Section 3).
    Part of a line is missing     Those points are outside the axis limits
                                  (see Section 7).
    "invalid escape sequence"     Harmless warning in newer Python versions.
    Font warning (Arial)          Arial is not installed. A backup font is used.
===============================================================================
"""

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.transforms import Bbox

# Global typography & export setup
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['Arial', 'Helvetica', 'DejaVu Sans']
plt.rcParams['savefig.transparent'] = True

# =============================================================================
# EXPLICIT FILE PATH & TRANSITION MARKER CONFIGURATION
# =============================================================================
MASTER_BRUS_EXCEL = r"C:\Users\matth\OneDrive\Desktop\Manuscript data\260717_Data\260717_Master_Data.xlsx"

# Sample-specific time bounds for t0 and tf (seconds)
SAMPLE_TIME_BOUNDS = {
    "Control": {"t0": 83.0, "tf": 99.0},
    "3-APA":   {"t0": 83.0, "tf": 101.0},
    "4-ABA":   {"t0": 84.0, "tf": 100.0},
    "5-AVA":   {"t0": 84.0, "tf": 100.0},
    "7-AHA":   {"t0": 83.0, "tf": 100.0}
}

SAMPLE_CONFIGS = [
    {
        "label": "Control",
        "lookup_key": "control",
        "scherrer_csv": r"C:\Users\matth\OneDrive\Desktop\Manuscript data\MAPI_Control_tube_S1_36_5min\processed_data\redo on this - better data\scherrer_kinetics_output-Control.csv",
        "brus_excel": MASTER_BRUS_EXCEL,
        "master_color": "#232323",  # Deep Charcoal / Black
        "time_shift": 4.5
    },
    {
        "label": "3-APA",
        "lookup_key": "3apa",
        "scherrer_csv": r"C:\Users\matth\OneDrive\Desktop\Manuscript data\MAPI_1pct_APA_S1_30_tube_5min\processed_data\scherrer_kinetics_automated_output.csv",
        "brus_excel": MASTER_BRUS_EXCEL,
        "master_color": "#E07A5F",  # Coral / Terracotta
        "time_shift": 0.0
    },
    {
        "label": "4-ABA",
        "lookup_key": "4aba",
        "scherrer_csv": r"C:\Users\matth\OneDrive\Desktop\Manuscript data\MAPI_1pct_ABA_S1_30_tube_5min\processed_data_v2\scherrer_kinetics_automated_output.csv",
        "brus_excel": MASTER_BRUS_EXCEL,
        "master_color": "#38B000",  # Kelly Green
        "time_shift": 0.0
    },
    {
        "label": "5-AVA",
        "lookup_key": "5ava",
        "scherrer_csv": r"C:\Users\matth\OneDrive\Desktop\Manuscript data\MAPI_1pct_AVA_S1_18_5min -done\processed_data\scherrer_v2\scherrer_kinetics_output_AVA.csv",
        "brus_excel": MASTER_BRUS_EXCEL,
        "master_color": "#A381C6",  # Muted Purple
        "time_shift": 1.5
    },
    {
        "label": "7-AHA",
        "lookup_key": "7aha",
        "scherrer_csv": r"C:\Users\matth\OneDrive\Desktop\Manuscript data\MAPI_1pct_AHA_S1_30_tube_5min\processed_data_v2\scherrer_kinetics_automated_output.csv",
        "brus_excel": MASTER_BRUS_EXCEL,
        "master_color": "#70E4BC",  # Mint / Soft Teal
        "time_shift": 0.0
    }
]

# =============================================================================
# COLUMN SEARCH & INTERPOLATION UTILITIES
# =============================================================================
def _find_col(df, *keywords):
    for kw in keywords:
        for col in df.columns:
            if kw.lower() in str(col).lower():
                return col
    return None

def extract_value_at_exact_time(x_arr, y_arr, target_time):
    """Interpolates y-value at exact target_time."""
    if len(x_arr) == 0:
        return None
    return np.interp(target_time, x_arr, y_arr)

# =============================================================================
# DATA PIPELINE EXTRACTION
# =============================================================================
def load_and_clean_sample(config):
    # 1. Scherrer / GIWAXS Processing
    df_sch = pd.read_csv(config["scherrer_csv"])
    t_sch_col = _find_col(df_sch, 'time_value', 'time', 'frame')
    size_col = _find_col(df_sch, 'scherrer_domain_size', 'size', 'scherrer', 'length')

    if t_sch_col is None or size_col is None:
        raise ValueError(f"Could not map Scherrer columns in: {config['scherrer_csv']}")

    df_sch['time_clean'] = pd.to_numeric(df_sch[t_sch_col], errors='coerce')
    df_sch['scherrer_clean'] = pd.to_numeric(df_sch[size_col], errors='coerce')
    df_sch = df_sch.dropna(subset=['time_clean', 'scherrer_clean']).sort_values('time_clean')

    if len(df_sch) > 15:
        time_offset = df_sch['time_clean'].iloc[15] - df_sch['time_clean'].iloc[0]
        df_sch['time_clean'] = df_sch['time_clean'] + time_offset

    df_sch['time_clean'] = df_sch['time_clean'] + config["time_shift"]

    # 2. Brus/PL Processing
    df_brus = pd.read_excel(config["brus_excel"], sheet_name="RadiusResults_All")

    key = config["lookup_key"]
    t_brus_col = _find_col(df_brus, f'PL_FitResults_{key}__time_s', f'_{key}__time')
    rad_col = _find_col(df_brus, f'PL_FitResults_{key}__radius_nm', f'_{key}__radius')

    if t_brus_col is None:
        t_brus_col = _find_col(df_brus, 'time', key)
    if rad_col is None:
        rad_col = _find_col(df_brus, 'radius', 'nm', key)

    if t_brus_col is None or rad_col is None:
        raise ValueError(f"Could not map 3-header pattern for modifier '{key}' in 'RadiusResults_All'")

    df_brus['time_clean'] = pd.to_numeric(df_brus[t_brus_col], errors='coerce')
    df_brus['radius_clean'] = pd.to_numeric(df_brus[rad_col], errors='coerce')
    df_brus = df_brus.dropna(subset=['time_clean', 'radius_clean']).sort_values('time_clean')

    df_sch_vis = df_sch[(df_sch['time_clean'] >= 45) & (df_sch['time_clean'] <= 275)]
    df_brus_vis = df_brus[(df_brus['time_clean'] >= 45) & (df_brus['time_clean'] <= 275)]

    return df_sch_vis, df_brus_vis

# =============================================================================
# EXPLICIT 1:1 STANDARDIZED SQUARE SAVING ENGINE
# =============================================================================
def format_standard_square_axes(ax):
    """Enforces strict standardized inner plot box dimensions across all figures."""
    ax.set_box_aspect(1)
    ax.figure.subplots_adjust(left=0.20, right=0.94, bottom=0.20, top=0.94)

def save_square_plot(fig, filename):
    """Forces the exported figure file to have a strict 1:1 square aspect ratio."""
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    tight_bbox = fig.get_tightbbox(renderer).padded(0.04)

    content_w, content_h = tight_bbox.width, tight_bbox.height
    side = max(content_w, content_h)

    x0 = tight_bbox.x0 - (side - content_w) / 2.0
    y0 = tight_bbox.y0 - (side - content_h) / 2.0
    square_bbox = Bbox.from_bounds(x0, y0, side, side)

    plt.savefig(
        filename,
        dpi=300,
        transparent=True,
        facecolor='none',
        bbox_inches=square_bbox
    )
    print(f"[✓] Exported standardized square plot: {filename}")

# =============================================================================
# CORE RENDERING ENGINES FOR EXPORT VARIATIONS
# =============================================================================
def render_single_individual_plot(config, df_sch_vis, df_brus_vis, plot_choice, linestyle='-.', show_dots=False, suffix=""):
    """Renders a single individual plot instance matching the standardized suite formatting."""
    fig, ax = plt.subplots(figsize=(5, 5), dpi=300)

    fig.patch.set_alpha(0.0)
    ax.set_facecolor('none')

    color = config["master_color"]
    label = config["label"]

    # 1. Scherrer Track
    if plot_choice in ['scherrer', 'both']:
        ax.plot(df_sch_vis['time_clean'], df_sch_vis['scherrer_clean'],
                color=color, linestyle='-.', linewidth=1.0, alpha=0.35, zorder=2,
                label='$D_{hkl}$')

    # 2. Brus Track
    if plot_choice in ['brus', 'both']:
        line_style_to_use = linestyle if plot_choice == 'brus' else '-.'
        ax.plot(df_brus_vis['time_clean'], df_brus_vis['radius_clean'],
                color=color, linestyle=line_style_to_use, linewidth=1.0, alpha=1.0, zorder=3,
                label='$R_{\mathrm{eff}}$')

        # Scatter dots at t0 and tf if requested
        if plot_choice == 'brus' and show_dots and (label in SAMPLE_TIME_BOUNDS):
            t0 = SAMPLE_TIME_BOUNDS[label]["t0"]
            tf = SAMPLE_TIME_BOUNDS[label]["tf"]

            r_t0 = extract_value_at_exact_time(df_brus_vis['time_clean'].values, df_brus_vis['radius_clean'].values, t0)
            r_tf = extract_value_at_exact_time(df_brus_vis['time_clean'].values, df_brus_vis['radius_clean'].values, tf)

            if r_t0 is not None:
                ax.scatter(t0, r_t0, color=color, s=30, zorder=5, edgecolor='none')
            if r_tf is not None:
                ax.scatter(tf, r_tf, color=color, s=30, zorder=5, edgecolor='none')

    # Standardized Typography & Limits
    ax.set_xlabel('Time (s)', fontsize=16, labelpad=8)
    ax.set_ylabel('Characteristic Radius (nm)', fontsize=16, labelpad=8)

    ax.set_xlim(75, 115)
    ax.set_xticks([80, 90, 100, 110])

    if plot_choice == 'brus':
        ax.set_ylim(4, 14)
        ax.set_yticks([6, 8, 10, 12, 14])
    else:
        max_val = 10.0
        if plot_choice in ['scherrer', 'both'] and len(df_sch_vis) > 0:
            max_val = max(max_val, df_sch_vis['scherrer_clean'].max())
        if plot_choice in ['brus', 'both'] and len(df_brus_vis) > 0:
            max_val = max(max_val, df_brus_vis['radius_clean'].max())

        raw_ceiling = max_val * 1.15
        if raw_ceiling <= 12:
            y_ceiling = 12
        elif raw_ceiling <= 30:
            y_ceiling = int(3 * np.ceil(raw_ceiling / 3))
        else:
            y_ceiling = int(15 * np.ceil(raw_ceiling / 15))

        ax.set_ylim(0, y_ceiling)
        ax.set_yticks(np.linspace(0, y_ceiling, 4, dtype=int))

    ax.tick_params(axis='both', direction='in', bottom=True, left=True, top=False, right=False, labelsize=14, width=1.0, length=5)
    for spine in ax.spines.values():
        spine.set_linewidth(1.0)
        spine.set_zorder(10)

    ax.legend(loc='upper right', frameon=False, fontsize=16)

    format_standard_square_axes(ax)
    filename = r"C:\Users\matth\Downloads\sample_" + config['lookup_key'] + f"_square_ppt_{plot_choice}{suffix}.png"
    save_square_plot(fig, filename)
    plt.close(fig)


def render_single_master_plot(all_data, plot_choice, linestyle='-.', show_dots=False, suffix=""):
    """Renders a single master comparison plot instance matching the standardized suite formatting."""
    fig, ax = plt.subplots(figsize=(5, 5), dpi=300)

    fig.patch.set_alpha(0.0)
    ax.set_facecolor('none')

    for label, info in all_data.items():
        df_sch = info["sch"]
        df_brus = info["brus"]
        color = info["color"]

        # Master Structural Track
        if plot_choice in ['scherrer', 'both']:
            sch_label = f'{label} — ' + r'$D_{hkl}$' if plot_choice == 'both' else label
            ax.plot(df_sch['time_clean'], df_sch['scherrer_clean'],
                    color=color, linestyle='-.', linewidth=1.0, alpha=0.35, zorder=2,
                    label=sch_label)

        # Master Optical Track
        if plot_choice in ['brus', 'both']:
            brus_label = f'{label} — ' + r'$R_{\mathrm{eff}}$ (nm)' if plot_choice == 'both' else label
            line_style_to_use = linestyle if plot_choice == 'brus' else '-.'

            ax.plot(df_brus['time_clean'], df_brus['radius_clean'],
                    color=color, linestyle=line_style_to_use, linewidth=1.0, alpha=1.0, zorder=3,
                    label=brus_label)

            # Scatter dots at t0 and tf if requested
            if plot_choice == 'brus' and show_dots and (label in SAMPLE_TIME_BOUNDS):
                t0 = SAMPLE_TIME_BOUNDS[label]["t0"]
                tf = SAMPLE_TIME_BOUNDS[label]["tf"]

                r_t0 = extract_value_at_exact_time(df_brus['time_clean'].values, df_brus['radius_clean'].values, t0)
                r_tf = extract_value_at_exact_time(df_brus['time_clean'].values, df_brus['radius_clean'].values, tf)

                if r_t0 is not None:
                    ax.scatter(t0, r_t0, color=color, s=30, zorder=5, edgecolor='none')
                if r_tf is not None:
                    ax.scatter(tf, r_tf, color=color, s=30, zorder=5, edgecolor='none')

    # Standardized Typography & Limits
    ax.set_xlabel('Time (s)', fontsize=16, labelpad=8)
    ax.set_ylabel('$R_{\mathrm{eff}}$ (nm)', fontsize=16, labelpad=8)

    ax.set_xlim(75, 115)
    ax.set_xticks([80, 90, 100, 110])

    if plot_choice == 'brus':
        ax.set_ylim(4, 14)
        ax.set_yticks([6, 8, 10, 12, 14])
    else:
        ax.set_ylim(0, 60)
        ax.set_yticks([0, 20, 40, 60])

    ax.tick_params(axis='both', direction='in', bottom=True, left=True, top=False, right=False, labelsize=14, width=1.0, length=5)
    for spine in ax.spines.values():
        spine.set_linewidth(1.0)
        spine.set_zorder(10)

    leg_fontsize = 11 if plot_choice == 'both' else 13
    ax.legend(
        loc='lower right',
        frameon=False,
        fontsize=leg_fontsize,
        labelspacing=0.3,
        handletextpad=0.4,
        ncol=1
    )

    format_standard_square_axes(ax)
    master_filename = r"C:\Users\matth\Downloads\master_comparison_square_ppt_" + plot_choice + f"{suffix}.png"
    save_square_plot(fig, master_filename)
    plt.close(fig)

# =============================================================================
# EXPORT MANAGERS
# =============================================================================
def plot_individual_sample(config, df_sch_vis, df_brus_vis, plot_choice):
    """Executes the 4 export variations for individual samples if Brus is chosen."""
    if plot_choice == 'brus':
        render_single_individual_plot(config, df_sch_vis, df_brus_vis, plot_choice, linestyle='-.', show_dots=False, suffix="_dashed_nodots")
        render_single_individual_plot(config, df_sch_vis, df_brus_vis, plot_choice, linestyle='-.', show_dots=True, suffix="_dashed_dots")
        render_single_individual_plot(config, df_sch_vis, df_brus_vis, plot_choice, linestyle='-', show_dots=False, suffix="_solid_nodots")
        render_single_individual_plot(config, df_sch_vis, df_brus_vis, plot_choice, linestyle='-', show_dots=True, suffix="_solid_dots")
    else:
        render_single_individual_plot(config, df_sch_vis, df_brus_vis, plot_choice, linestyle='-.', show_dots=False, suffix="")


def plot_master_comparison(all_data, plot_choice):
    """Executes the 4 export variations for the master plot if Brus is chosen."""
    if plot_choice == 'brus':
        print("  --> Exporting 1/4: Dashed line, No dots...")
        render_single_master_plot(all_data, plot_choice, linestyle='-.', show_dots=False, suffix="_dashed_nodots")
        print("  --> Exporting 2/4: Dashed line, With dots...")
        render_single_master_plot(all_data, plot_choice, linestyle='-.', show_dots=True, suffix="_dashed_dots")
        print("  --> Exporting 3/4: Solid line, No dots...")
        render_single_master_plot(all_data, plot_choice, linestyle='-', show_dots=False, suffix="_solid_nodots")
        print("  --> Exporting 4/4: Solid line, With dots...")
        render_single_master_plot(all_data, plot_choice, linestyle='-', show_dots=True, suffix="_solid_dots")
    else:
        render_single_master_plot(all_data, plot_choice, linestyle='-.', show_dots=False, suffix="")

# =============================================================================
# MAIN RUNNER EXECUTION
# =============================================================================
def main():
    print("Which data would you like to plot?")
    print("1. Scherrer (Only Structural)")
    print("2. Brus (Only Optical)")
    print("3. Both")

    while True:
        choice = input("Enter your choice (Scherrer/Brus/Both) [Default: Both]: ").strip().lower()
        if choice in ['scherrer', 'brus', 'both']:
            break
        elif choice == '':
            choice = 'both'
            break
        else:
            print("Invalid input. Please type 'Scherrer', 'Brus', or 'Both'.")

    compiled_datasets = {}

    # Stage 1: Individual Iterative Runs
    for config in SAMPLE_CONFIGS:
        if not os.path.exists(config["scherrer_csv"]) or not os.path.exists(config["brus_excel"]):
            print(f"[!] Paths unreachable for sample: {config['label']}. Skipping.")
            continue

        try:
            df_sch_vis, df_brus_vis = load_and_clean_sample(config)

            plot_individual_sample(config, df_sch_vis, df_brus_vis, choice)

            compiled_datasets[config["label"]] = {
                "sch": df_sch_vis,
                "brus": df_brus_vis,
                "color": config["master_color"]
            }
        except Exception as e:
            print(f"[!] Processing broke down on {config['label']}: {e}")

    # Stage 2: Combined Master Plot Execution
    if compiled_datasets:
        print("\n--> Generating Master Combined Comparison Overlay exports...")
        plot_master_comparison(compiled_datasets, choice)

if __name__ == "__main__":
    main()
