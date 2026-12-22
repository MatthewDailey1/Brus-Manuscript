# -*- coding: utf-8 -*-
r"""
===============================================================================
SOP: GROWTH RATE PLOTS  (dR_eff/dt vs. time)
===============================================================================
Author / contact : Matthew Dailey, University of Arizona
Last updated     : 2026-12-22

1. PURPOSE
-------------------------------------------------------------------------------
Reads growth rate data from one sheet of the master Excel file and makes:
  - one square plot per sample (Control, 3-APA, 4-ABA, 5-AVA, 7-AHA)
  - one combined plot with every sample overlaid
  - one zoomed plot of the middle region (about 80 to 105 s), all samples
The script only reads the Excel file. It never changes it.

2. WHAT YOU NEED
-------------------------------------------------------------------------------
  - Python 3 with these packages (run once in a terminal):
        pip install pandas numpy "matplotlib>=3.3" openpyxl
  - The master data file (260717_Master_Data.xlsx)

3. HOW THE EXCEL SHEET MUST BE SET UP
-------------------------------------------------------------------------------
  - Sheet name: GrowthRate_All
  - Row 1 holds the column headers. Data starts in row 2.
  - Each sample needs 6 columns, in this left-to-right order:

        Column     1       2       3       4       5       6
        Holds      time    rate    time    rate    time    rate
        Segment    ---- 1 ----     ---- 2 ----     ---- 3 ----

    Time is in seconds. Growth rate is in nm/s.
  - ALL 6 headers must contain the sample's ID, spelled exactly like this
    (capitalization matters, no hyphens):
        control    3APA    4ABA    5AVA    7AHA
  - Any columns past the first 6 for a sample are ignored.

4. BEFORE YOU RUN: EDIT THESE LINES
-------------------------------------------------------------------------------
In the EXPERIMENTAL CONFIGURATION section below:
    MASTER_FILE_PATH   full path to the Excel file on your computer
    TARGET_SHEET       sheet name, if yours is different
    OUTPUT_DIR         folder for the plots (created if it does not exist)
Keep the r before the quotes in the paths. Windows paths need it.

5. HOW TO RUN
-------------------------------------------------------------------------------
  1. Close the Excel file, so the script reads your last saved version.
  2. Run the script from your editor, or in a terminal:
         python your_script_name.py
  3. Each plot may open in its own window. If so, close it to move on to the
     next one.
  4. Look for a "Exported standardized square figure" message for each file.

6. WHAT YOU GET
-------------------------------------------------------------------------------
Square PNG files (300 dpi, transparent background) in OUTPUT_DIR:
    growth_rate_control_square.png
    growth_rate_3-APA_square.png
    growth_rate_4-ABA_square.png
    growth_rate_5-AVA_square.png
    growth_rate_7-AHA_square.png
    growth_rate_master_combined_square.png
    growth_rate_middle_region_square.png
WARNING: running the script again overwrites files with these names.

7. WHAT THE SCRIPT DOES TO THE DATA
-------------------------------------------------------------------------------
  1. Finds each sample's columns by its ID in the header.
  2. Drops rows with a missing time or rate, then sorts by time.
  3. Removes everything before 83 s, in all segments and all plots.
  4. Trims each segment to a fixed time window. With the 83 s cutoff, this
     leaves:
         Segment 1:  nothing (its window is time <= 80 s)
         Segment 2:  83 s to 105 s
         Segment 3:  105 s and later
     Points outside a segment's window are NOT plotted.
  5. Draws each segment as a separate line, so there may be gaps between them.
No smoothing, fitting, or averaging is done here.

Axis limits (points outside these are cut off):
    Plot            Time axis (s)     Growth rate axis (nm/s)
    Individual      77.5 to 152.5     scales to each sample (maximum + 10%)
    Combined        77.5 to 152.5     about -0.05 to 1.2
    Middle region   79 to 105.5       -0.06 to 1.6
Do not compare line heights between individual plots by eye. Each one has its
own y-axis scale.

8. COMMON CHANGES
-------------------------------------------------------------------------------
    Add a sample            add it to SAMPLE_ORDER, SAMPLE_STYLES, and
                            SAMPLE_HEADER_KEYS
    Colors, legend names    SAMPLE_STYLES
    83 s start cutoff       master_mask line in plot_sample_lines()
    Segment time windows    valid_mask lines in plot_sample_lines()
    Time axis range, ticks  x_lim and x_ticks defaults in style_axis()
    Combined plot y-limit   y_max=1.2 in main()
    Middle region limits    style_axis(...) call in part 3 of main()
    Line style, thickness   ax.plot(...) in plot_sample_lines()

9. TROUBLESHOOTING
-------------------------------------------------------------------------------
    Nothing happens, no message   MASTER_FILE_PATH is wrong. The script does
                                  not warn you if the file is missing.
    "Error loading excel"         Check TARGET_SHEET, and that openpyxl is
                                  installed.
    One sample is missing         Fewer than 6 of its headers contain the
                                  sample ID. Check spelling and capitals.
    Part of a line is missing     Those points are outside the segment window
                                  or the axis limits (see Section 7).
    No data before 83 s           This is intended (see Section 7).
    Sample is in the legend twice Segment 1 has data at 83 s or later. The
                                  lines are still correct.
    Font warning (Arial)          Arial is not installed. A backup font is used.
===============================================================================
"""

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.transforms import Bbox
from pathlib import Path

# =========================================================================
# GLOBAL TYPOGRAPHY & EXPORT SETUP (LOCKED-IN SPECS)
# =========================================================================
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['Arial', 'Helvetica', 'DejaVu Sans']
plt.rcParams['savefig.transparent'] = True

# =========================================================================
# EXPERIMENTAL CONFIGURATION
# =========================================================================
SAMPLE_ORDER = ['control', '3-APA', '4-ABA', '5-AVA', '7-AHA']

SAMPLE_STYLES = {
    'control': {'color': '#232323', 'label': 'Control'},  # Deep Charcoal / Black
    '3-APA'  : {'color': '#E07A5F', 'label': '3-APA'},    # Coral / Terracotta
    '4-ABA'  : {'color': '#38B000', 'label': '4-ABA'},    # Kelly Green
    '5-AVA'  : {'color': '#A381C6', 'label': '5-AVA'},    # Muted Purple
    '7-AHA'  : {'color': '#70E4BC', 'label': '7-AHA'}     # Mint / Soft Teal
}

SAMPLE_HEADER_KEYS = {
    'control': 'control',
    '3-APA':   '3APA',
    '4-ABA':   '4ABA',
    '5-AVA':   '5AVA',
    '7-AHA':   '7AHA'
}

MASTER_FILE_PATH = r"C:\Users\matth\OneDrive\Desktop\Manuscript data\260717_Data\260717_Master_Data.xlsx"
TARGET_SHEET = 'GrowthRate_All'
OUTPUT_DIR = r"C:\Users\matth\Downloads"

master_summary_data = {}

# =========================================================================
# LOAD DATASET
# =========================================================================
path_obj = Path(MASTER_FILE_PATH)

if path_obj.exists():
    try:
        df_master = pd.read_excel(path_obj, sheet_name=TARGET_SHEET, engine='openpyxl')
        for sample_key in SAMPLE_ORDER:
            header_id = SAMPLE_HEADER_KEYS.get(sample_key)
            sample_cols = [col for col in df_master.columns if header_id in str(col)]
            if len(sample_cols) >= 6:
                master_summary_data[sample_key] = df_master[sample_cols].copy()
    except Exception as e:
        print(f"[!] Error loading excel: {e}")

# =========================================================================
# HELPER: STANDARDIZED INNER BOX & 1:1 SQUARE EXPORT ENGINE
# =========================================================================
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
    print(f"  [✓] Exported standardized square figure: {filename}")

# =========================================================================
# HELPER: APPLY AXIS & SPINE STYLING
# =========================================================================
def style_axis(ax, y_max=1.2, y_min=None, x_lim=(77.5, 152.5), x_ticks=(80, 100, 125, 150)):
    ax.set_xlabel("Time (s)", fontsize=16, labelpad=8)
    ax.set_ylabel(r"$\mathrm{d}R_{\mathrm{eff}}/\mathrm{dt}$ (nm s$^{-1}$)", fontsize=16)

    # Small bottom buffer (~4% of y_max) keeps 0.0 tick separated from the bottom-left corner
    if y_min is None:
        y_min = -0.04 * y_max

    ax.set_xlim(x_lim)
    ax.set_ylim(y_min, y_max)

    ax.set_xticks(x_ticks)

    if y_max == 1.6:
        y_ticks = [0.0, 0.4, 0.8, 1.2, 1.6]
    else:
        y_ticks = np.linspace(0.0, np.round(y_max, 2), 4)

    ax.set_yticks(np.round(y_ticks, 2))
    ax.grid(False)

    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_color('black')
        spine.set_linewidth(1.0)

    ax.tick_params(
        axis='both',
        direction='in',
        bottom=True,
        left=True,
        top=False,
        right=False,
        length=5,
        width=1.0,
        colors='black',
        labelsize=14,
        pad=6
    )

# =========================================================================
# PLOT A SINGLE SAMPLE
# =========================================================================
def plot_sample_lines(ax, df, style):
    legend_labeled = False
    max_y_value = 0.0

    for i in range(0, 6, 2):
        x_col_idx = i
        y_col_idx = i + 1

        plot_data = df.iloc[:, [x_col_idx, y_col_idx]].dropna()

        if not plot_data.empty:
            region_sorted = plot_data.sort_values(by=plot_data.columns[0])
            x_vals = region_sorted.iloc[:, 0].values
            y_vals = region_sorted.iloc[:, 1].values

            # Master filter: Strictly only plot data 83 seconds and beyond
            master_mask = x_vals >= 83
            x_vals = x_vals[master_mask]
            y_vals = y_vals[master_mask]

            if len(x_vals) == 0:
                continue

            # Segmented region logic applied on top of the 83s threshold
            if i == 0:
                valid_mask = x_vals <= 80
                x_vals = x_vals[valid_mask]
                y_vals = y_vals[valid_mask]

            elif i == 2:
                valid_mask = (x_vals > 80) & (x_vals <= 105)
                x_vals = x_vals[valid_mask]
                y_vals = y_vals[valid_mask]

            elif i == 4:
                valid_mask = x_vals >= 105
                x_vals = x_vals[valid_mask]
                y_vals = y_vals[valid_mask]

            if len(y_vals) > 0:
                max_y_value = max(max_y_value, y_vals.max())

            current_label = style['label'] if not legend_labeled else ""
            if current_label and len(x_vals) > 0:
                legend_labeled = True

            ax.plot(
                x_vals, y_vals,
                linestyle='-.',
                linewidth=2.0,
                color=style['color'],
                alpha=0.95,
                label=current_label
            )

    return max_y_value

# =========================================================================
# MAIN EXECUTION
# =========================================================================
def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # 1. GENERATE INDIVIDUAL PLOTS (With auto-tightened Y-limits)
    for sample_key in SAMPLE_ORDER:
        if sample_key in master_summary_data:
            print(f"--> Generating Individual Growth Rate Plot ({sample_key})...")
            fig, ax = plt.subplots(figsize=(5, 5), dpi=300)
            fig.patch.set_alpha(0.0)
            ax.set_facecolor('none')

            df = master_summary_data[sample_key]
            style = SAMPLE_STYLES[sample_key]

            max_y_val = plot_sample_lines(ax, df, style)
            tight_y_ceiling = max_y_val * 1.10 if max_y_val > 0 else 1.2

            style_axis(ax, y_max=tight_y_ceiling)
            ax.legend(loc='upper right', frameon=False, fontsize=16)

            format_standard_square_axes(ax)
            out_path = os.path.join(OUTPUT_DIR, f"growth_rate_{sample_key}_square.png")
            save_square_plot(fig, out_path)
            plt.show()
            plt.close(fig)

    # 2. GENERATE COMBINED SUMMARY PLOT (Standard 1.2 Y-limit)
    if master_summary_data:
        print("\n--> Generating Combined Master Growth Rate Plot...")
        fig, ax = plt.subplots(figsize=(5, 5), dpi=300)
        fig.patch.set_alpha(0.0)
        ax.set_facecolor('none')

        for sample_key in SAMPLE_ORDER:
            if sample_key in master_summary_data:
                df = master_summary_data[sample_key]
                style = SAMPLE_STYLES[sample_key]
                plot_sample_lines(ax, df, style)

        style_axis(ax, y_max=1.2)
        ax.legend(loc='upper right', frameon=False, fontsize=14)

        format_standard_square_axes(ax)
        master_out_path = os.path.join(OUTPUT_DIR, "growth_rate_master_combined_square.png")
        save_square_plot(fig, master_out_path)
        plt.show()
        plt.close(fig)

    # 3. GENERATE COMBINED MIDDLE REGION ZOOM PLOT (80-105s, 0-1.6)
    if master_summary_data:
        print("\n--> Generating Middle Region Zoom Plot...")
        fig, ax = plt.subplots(figsize=(5, 5), dpi=300)
        fig.patch.set_alpha(0.0)
        ax.set_facecolor('none')

        for sample_key in SAMPLE_ORDER:
            if sample_key in master_summary_data:
                df = master_summary_data[sample_key]
                style = SAMPLE_STYLES[sample_key]
                plot_sample_lines(ax, df, style)

        style_axis(
            ax,
            y_max=1.6,
            y_min=-0.06,
            x_lim=(79.0, 105.5),
            x_ticks=[80, 85, 90, 95, 100, 105]
        )
        ax.legend(loc='upper right', frameon=False, fontsize=14)

        format_standard_square_axes(ax)
        zoom_out_path = os.path.join(OUTPUT_DIR, "growth_rate_middle_region_square.png")
        save_square_plot(fig, zoom_out_path)
        plt.show()
        plt.close(fig)

if __name__ == "__main__":
    main()
