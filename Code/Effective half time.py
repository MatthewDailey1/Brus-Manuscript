# -*- coding: utf-8 -*-
r"""
===============================================================================
SOP: PL ONSET, GROWTH RATE BARS, AND RATE-EXTENT TRADEOFF
===============================================================================
Author / contact : Matthew Dailey, University of Arizona
Last updated     : 2026-12-22

1. PURPOSE
-------------------------------------------------------------------------------
Runs three separate analyses on the same samples (Control, 3-APA, 4-ABA,
5-AVA, 7-AHA), one after the other:

    Part                     Question it answers            Data it reads
    A. PL onset              When does PL first appear?     Word reports
    B. Growth rate bars      How fast is growth at t0       Excel, rate sheet
                             and at tf?
    C. Rate-extent tradeoff  How much does the radius       Excel, radius
                             grow, and how quickly?         sheet

The script only reads your data files. It never changes them.
All plots share the same canvas size, fonts, and square plot box.

2. WHAT YOU NEED
-------------------------------------------------------------------------------
  - Python 3 with these packages (run once in a terminal):
        pip install pandas numpy "matplotlib>=3.3" openpyxl python-docx
    The Word package is called python-docx, not docx.
  - The master data file (260717_Master_Data.xlsx)
  - One PL fit report (.docx) for each sample

3. HOW THE DATA FILES MUST BE SET UP
-------------------------------------------------------------------------------
Part A: Word reports (one per sample)
  - Each must contain the Region 1 time range, written like this:
        Region 1: 48.0 to 80.0
  - The first number is used as the PL onset time, in seconds.
  - Do not put units between the numbers. "48.0 s to 80.0 s" is not read.
  - WARNING: if the range is not found, the onset is set to 0 with no error.
    Check the "Onset @" messages when you run.

Part B: Excel sheet GrowthRate_All
  - Row 1 holds the column headers. Data starts in row 2.
  - Each sample's columns must be in pairs: time (s), then rate (nm/s).
  - Every header must contain the sample ID, spelled exactly like this
    (capitalization matters):
        control    3APA    4ABA    5AVA    7AHA
  - WARNING: a sample with no matching columns gets a bar of 0, with no error.

Part C: Excel sheet RadiusResults_All
  - Each sample needs these two columns (shown for 3-APA):
        PL_FitResults_3apa__time_s         time in seconds
        PL_FitResults_3apa__radius_nm      radius in nm
    Sample IDs:  control   3apa   4aba   5ava   7aha
    Capitalization does not matter. Note the TWO underscores after the ID.
  - WARNING: if a header does not match, the script may use another sample's
    column without telling you.

4. BEFORE YOU RUN: EDIT THESE LINES
-------------------------------------------------------------------------------
In the GLOBAL EXPERIMENTAL CONFIGURATION section below:
    OUTPUT_DIR           folder for the plots (created if it does not exist)
    MASTER_EXCEL_PATH    full path to the Excel file on your computer
    RATE_SHEET           sheet name for Part B, if yours is different
    RADIUS_SHEET         sheet name for Part C, if yours is different
    PL_SAMPLES           "docx_path": full path to each sample's Word report
    SAMPLE_TIME_BOUNDS   t0 and tf for each sample, in seconds. These change
                         the RESULTS of Parts B and C.
Keep the r before the quotes in the paths. Windows paths need it.

5. HOW TO RUN
-------------------------------------------------------------------------------
  1. Close the Excel file and Word reports, so the script reads your last
     saved versions.
  2. Run the script from your editor, or in a terminal:
         python your_script_name.py
     All three parts run every time.
  3. Check that each "Onset @" time matches the Word report.
  4. Each plot may open in its own window. If so, close it to move on to the
     next one.
  5. Look for an "Exported standardized square figure" message for each of the
     6 files, and for any lines marked [!]. The last line says all figures
     were saved even if a part failed.

6. WHAT YOU GET
-------------------------------------------------------------------------------
Six square PNG files (300 dpi, transparent background) in OUTPUT_DIR:
    Part A   fig_a_pl_onset_bar_chart.png       onset time for each sample
             fig_a_pl_onset_point_to_point.png  onset vs. carbon number, points
                                                joined by lines
             fig_a_pl_onset_least_squares.png   same points, with a straight
                                                line fit and R^2
    Part B   pub_square_t0_rates.png            growth rate at t0
             pub_square_side_by_side_rates.png  growth rate at t0 and tf
    Part C   fig_c_rate_extent_tradeoff.png     change in radius vs. half-time
WARNING: running the script again overwrites files with these names.
The calculated rates, half-times, and radius changes are only plotted. They
are not printed or saved.

7. WHAT THE SCRIPT DOES TO THE DATA
-------------------------------------------------------------------------------
Part A: PL onset
  - Onset is the start of Region 1 in the Word report. It is not calculated
    from the spectra here.
  - The fit is an unweighted straight line through all samples. Control is
    included, at carbon number 0.

Part B: Growth rate bars
  1. Combines all of a sample's time/rate column pairs and sorts by time.
     Segments are NOT trimmed to time windows. If they overlap in time, their
     points are mixed together.
  2. Reads the rate at t0 and tf by interpolating between the two nearest
     points.

Part C: Rate-extent tradeoff
  1. Reads the radius at t0 and tf by interpolation.
  2. Change in radius  =  radius at tf  -  radius at t0
  3. Half-time  =  time after t0 for the radius to reach half of that change
  - WARNING: the half-time is only reliable if the radius rises steadily from
    t0 to tf. If the data is noisy or dips, the half-time can be wrong, with
    no error. Check it against the radius plot.

In Parts B and C, if t0 or tf is outside the data, the first or last value is
used instead.

Axis limits:
  - Onset vs. carbon number plots: 38 to 58 s. Points outside are not shown.
  - Onset bar chart: 0 to 60 s. Taller bars are cut off.
  - Paired rate bars (t0 and tf): 0 to 1.5 nm/s. Taller bars are cut off, and
    negative rates are not shown.
  - All other axes scale to the data.

8. COMMON CHANGES
-------------------------------------------------------------------------------
    Add a sample            add a block to PL_SAMPLES and a line to
                            SAMPLE_TIME_BOUNDS. For Part A, also update
                            x_labels and set_xticks (in two places) in
                            plot_pl_onset_connected_line(), and ordered_keys
                            in plot_pl_onset_bar_chart()
    Colors, legend names    "color" and "label" in PL_SAMPLES. If you change a
                            label, change it in SAMPLE_TIME_BOUNDS and
                            ordered_keys too.
    t0 and tf               SAMPLE_TIME_BOUNDS
    Onset axis range        set_ylim and set_yticks (in two places) in
                            plot_pl_onset_connected_line()
    Bar chart axis ranges   set_ylim and set_yticks in
                            plot_pl_onset_bar_chart() and
                            generate_growth_rate_charts()
    Legend temperatures     t0_patch and tf_patch in
                            generate_growth_rate_charts(). The 25 and 100 C
                            labels are typed in, not read from the data.
    Sample name positions   ax.annotate(...) in plot_rate_extent_tradeoff()

9. TROUBLESHOOTING
-------------------------------------------------------------------------------
    "No module named 'docx'"      Run: pip install python-docx
    "Could not parse .docx"       The Word path is wrong or the file will not
                                  open. The sample is left out of Part A.
    "Onset @ 0.0s"                The Region 1 range was not found (see
                                  Section 3). Do not use the Part A plots.
    A point is missing (Part A)   Its onset is outside 38 to 58 s.
    A bar reaches the top edge    It may be cut off. Raise the axis limit (see
                                  Section 8).
    A rate bar is missing         Check the sample's headers in
                                  GrowthRate_All (see Section 3).
    "Failed to process Master     Read the end of the message. Usually a wrong
    Excel data"                   path or sheet name. Parts B and C stop here.
    Half-time looks wrong         The radius may not rise steadily from t0 to
                                  tf (see Section 7, Part C).
    "invalid escape sequence"     Harmless warning in newer Python versions.
    Font warning (Arial)          Arial is not installed. A backup font is used.
===============================================================================
"""

import os
import re
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.transforms import Bbox
from docx import Document

# Global typography setup
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['Arial', 'Helvetica', 'DejaVu Sans']
plt.rcParams['savefig.transparent'] = True

# =============================================================================
# GLOBAL EXPERIMENTAL CONFIGURATION
# =============================================================================
OUTPUT_DIR = r"C:\Users\matth\Downloads"
MASTER_EXCEL_PATH = r"C:\Users\matth\OneDrive\Desktop\Manuscript data\260717_Data\260717_Master_Data.xlsx"
RATE_SHEET = 'GrowthRate_All'
RADIUS_SHEET = 'RadiusResults_All'

PL_SAMPLES = [
    {
        "label": "Control",
        "header_key": "control",
        "lookup_key": "control",
        "docx_path": r"C:\Users\matth\OneDrive\Desktop\Manuscript data\260717_Data\Reports\260717_PL_FitResults_control.docx",
        "color": "#232323",  # Deep Charcoal / Black
        "carbon_num": 0
    },
    {
        "label": "3-APA",
        "header_key": "3APA",
        "lookup_key": "3apa",
        "docx_path": r"C:\Users\matth\OneDrive\Desktop\Manuscript data\260717_Data\Reports\260717_PL_FitResults_3APA.docx",
        "color": "#E07A5F",  # Coral / Terracotta
        "carbon_num": 3
    },
    {
        "label": "4-ABA",
        "header_key": "4ABA",
        "lookup_key": "4aba",
        "docx_path": r"C:\Users\matth\OneDrive\Desktop\Manuscript data\260717_Data\Reports\260717_PL_FitResults_4ABA.docx",
        "color": "#38B000",  # Kelly Green
        "carbon_num": 4
    },
    {
        "label": "5-AVA",
        "header_key": "5AVA",
        "lookup_key": "5ava",
        "docx_path": r"C:\Users\matth\OneDrive\Desktop\Manuscript data\260717_Data\Reports\260717_PL_FitResults_5AVA.docx",
        "color": "#A381C6",  # Muted Purple
        "carbon_num": 5
    },
    {
        "label": "7-AHA",
        "header_key": "7AHA",
        "lookup_key": "7aha",
        "docx_path": r"C:\Users\matth\OneDrive\Desktop\Manuscript data\260717_Data\Reports\260717_PL_FitResults_7AHA.docx",
        "color": "#70E4BC",  # Mint / Soft Teal
        "carbon_num": 7
    }
]

# Sample-specific time bounds for growth rates & Brus radius (seconds)
SAMPLE_TIME_BOUNDS = {
    "Control": {"t0": 83.0, "tf": 99.0},
    "3-APA":   {"t0": 83.0, "tf": 101.0},
    "4-ABA":   {"t0": 84.0, "tf": 100.0},
    "5-AVA":   {"t0": 84.0, "tf": 100.0},
    "7-AHA":   {"t0": 83.0, "tf": 100.0}
}

# =============================================================================
# EXPLICIT 1:1 STANDARDIZED SQUARE SAVING ENGINE
# =============================================================================
def format_standard_square_axes(ax):
    """Enforces strict standardized inner plot box dimensions across all figures."""
    ax.set_box_aspect(1)
    ax.figure.subplots_adjust(left=0.20, right=0.94, bottom=0.20, top=0.94)

def save_square_plot(fig, filepath):
    """Forces the exported figure file to have a strict 1:1 square aspect ratio."""
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    tight_bbox = fig.get_tightbbox(renderer)

    pad = 0.04
    tight_bbox = tight_bbox.padded(pad)

    content_w, content_h = tight_bbox.width, tight_bbox.height
    side = max(content_w, content_h)

    x0 = tight_bbox.x0 - (side - content_w) / 2.0
    y0 = tight_bbox.y0 - (side - content_h) / 2.0
    square_bbox = Bbox.from_bounds(x0, y0, side, side)

    plt.savefig(
        filepath,
        dpi=300,
        transparent=True,
        facecolor='none',
        bbox_inches=square_bbox
    )
    print(f"  [✓] Exported standardized square figure: {filepath}")

# =============================================================================
# DATA EXTRACTION HELPERS (.DOCX & EXCEL)
# =============================================================================
def _find_col(df, *keywords):
    """Utility to map flexible column names in Excel sheets."""
    for kw in keywords:
        for col in df.columns:
            if kw.lower() in str(col).lower():
                return col
    return None

def parse_docx_region_bounds(docx_path):
    """Parses a Word document (.docx) to extract Region 1 start timestamps."""
    doc = Document(docx_path)
    all_lines = []

    for p in doc.paragraphs:
        if p.text.strip():
            all_lines.append(p.text.strip())

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    all_lines.append(cell.text.strip())

    full_text = "\n".join(all_lines)

    def find_region_range(region_num):
        pattern = rf"Region\s*{region_num}[:\s|-]*([\d\.]+)\s*to\s*([\d\.]+)"
        match = re.search(pattern, full_text, re.IGNORECASE)
        if match:
            return float(match.group(1)), float(match.group(2))
        return 0.0, 0.0

    r1_start, _ = find_region_range(1)
    return {'r1_start': r1_start}

def batch_process_docx_files():
    """Loops through sample configs and reads Region 1 start bounds from .docx files."""
    results = []
    for cfg in PL_SAMPLES:
        try:
            bounds = parse_docx_region_bounds(cfg['docx_path'])
            bounds['label'] = cfg['label']
            bounds['color'] = cfg['color']
            bounds['carbon_num'] = cfg['carbon_num']
            results.append(bounds)
            print(f"  ✓ Parsed {cfg['label']}: Onset @ {bounds['r1_start']}s")
        except Exception as e:
            print(f"  [!] Could not parse .docx for {cfg['label']} ({cfg['docx_path']}): {e}")

    return pd.DataFrame(results)

def get_sample_xy_rate_data(df_rates, header_key):
    """Extracts rate data from the Master Excel GrowthRate_All sheet."""
    sample_cols = [col for col in df_rates.columns if header_key in str(col)]
    if len(sample_cols) < 2:
        return np.array([]), np.array([])

    df_sample = df_rates[sample_cols]

    x_list, y_list = [], []
    for i in range(0, len(sample_cols), 2):
        if i + 1 < len(sample_cols):
            plot_data = df_sample.iloc[:, [i, i+1]].dropna()
            if not plot_data.empty:
                x_list.append(plot_data.iloc[:, 0])
                y_list.append(plot_data.iloc[:, 1])

    if not x_list:
        return np.array([]), np.array([])

    all_x = pd.concat(x_list).values
    all_y = pd.concat(y_list).values

    sort_idx = np.argsort(all_x)
    return all_x[sort_idx], all_y[sort_idx]

def get_sample_brus_radius_data(df_brus, lookup_key):
    """Extracts Brus effective radius data from RadiusResults_All sheet."""
    key = lookup_key
    t_col = _find_col(df_brus, f'PL_FitResults_{key}__time_s', f'_{key}__time', 'time', key)
    r_col = _find_col(df_brus, f'PL_FitResults_{key}__radius_nm', f'_{key}__radius', 'radius', 'nm', key)

    if t_col is None or r_col is None:
        return np.array([]), np.array([])

    df_clean = df_brus.copy()
    df_clean['t'] = pd.to_numeric(df_clean[t_col], errors='coerce')
    df_clean['r'] = pd.to_numeric(df_clean[r_col], errors='coerce')
    df_clean = df_clean.dropna(subset=['t', 'r']).sort_values('t')

    return df_clean['t'].values, df_clean['r'].values

def extract_value_at_exact_time(x_arr, y_arr, target_time):
    """Interpolates value at a specific timestamp."""
    if len(x_arr) == 0: return 0.0
    return np.interp(target_time, x_arr, y_arr)

# =============================================================================
# FIGURE A: PL ONSET (LINE PLOTS & CATEGORICAL BAR CHART)
# =============================================================================
def plot_pl_onset_bar_chart(df_results, save_filename="fig_a_pl_onset_bar_chart.png"):
    """
    Generates the PL Emission Onset Categorical Bar Chart:
    - Y-axis range: 0 to 60s.
    - Y-axis ticks stop at 50s (0, 10, 20, 30, 40, 50).
    - Legend formatted into 2 columns (Col 1: Control, 3-APA, 4-ABA | Col 2: 5-AVA, 7-AHA).
    """
    print("--> Generating Square PL Emission Onset Bar Chart...")
    df_sorted = df_results.sort_values(by='carbon_num').reset_index(drop=True)

    labels = df_sorted['label'].values
    y_vals = df_sorted['r1_start'].values
    colors = df_sorted['color'].values
    x_coords = np.arange(len(labels))

    fig, ax = plt.subplots(figsize=(5, 5), dpi=300)

    # Render bars
    ax.bar(x_coords, y_vals, width=0.55, color=colors, edgecolor='none')

    ax.set_xticks(x_coords)
    ax.set_xticklabels(labels, fontsize=14)

    # Inward ticks on both left and right axes
    ax.tick_params(axis='both', direction='in', bottom=True, left=True, top=False, right=True, labelsize=14, width=1.0, length=5)

    # Y-axis range goes to 60, but tick marks stop at 50
    ax.set_ylim(0, 60)
    ax.set_yticks([0, 10, 20, 30, 40, 50])
    ax.set_ylabel("PL Emission Onset Time (s)", fontsize=16)

    # Map patches for 2-column layout
    patch_map = {l: mpatches.Patch(color=c, label=l) for l, c in zip(labels, colors)}
    ordered_keys = ["Control", "3-APA", "4-ABA", "5-AVA", "7-AHA"]
    legend_patches = [patch_map[k] for k in ordered_keys if k in patch_map]

    ax.legend(
        handles=legend_patches,
        loc='upper left',
        bbox_to_anchor=(0.01, 1.03),
        ncol=2,
        columnspacing=1.0,
        frameon=False,
        fontsize=13,
        handlelength=1.2,
        handleheight=0.8
    )

    format_standard_square_axes(ax)
    save_square_plot(fig, os.path.join(OUTPUT_DIR, save_filename))
    plt.show()
    plt.close(fig)

def plot_pl_onset_connected_line(df_results):
    """
    Generates two versions of Figure a line plots:
    1. Direct point-to-point connected lines
    2. Global least-squares linear fit
    """
    print("--> Generating Square PL Emission Onset Line Graphs (Figure a)...")
    df_sorted = df_results.sort_values(by='carbon_num').reset_index(drop=True)

    x_vals = df_sorted['carbon_num'].values
    y_vals = df_sorted['r1_start'].values
    x_labels = ["0\nControl", "3\nAPA", "4\nABA", "5\nAVA", "7\nAHA"]

    # --- VERSION 1: POINT-TO-POINT CONNECTED LINES ---
    fig1, ax1 = plt.subplots(figsize=(5, 5), dpi=300)
    ax1.plot(x_vals, y_vals, color="#000000", linewidth=1.0, zorder=1)
    for idx, row in df_sorted.iterrows():
        ax1.scatter(row['carbon_num'], row['r1_start'], color=row['color'],
                    s=90, zorder=2, edgecolor='none')

    ax1.set_xlim(-0.5, 7.5)
    ax1.set_xticks([0, 3, 4, 5, 7])
    ax1.set_xticklabels(x_labels, fontsize=14)

    ax1.set_ylim(38, 58)
    ax1.set_yticks([38, 42, 46, 50, 54, 58])

    ax1.tick_params(axis='both', direction='in', bottom=True, left=True, top=False, right=False, labelsize=14, width=1.0, length=5)
    ax1.set_xlabel("Nominal amino-acid carbon number", fontsize=16, labelpad=8)
    ax1.set_ylabel("PL Emission Onset Time (s)", fontsize=16)

    format_standard_square_axes(ax1)
    save_square_plot(fig1, os.path.join(OUTPUT_DIR, "fig_a_pl_onset_point_to_point.png"))
    plt.show()
    plt.close(fig1)

    # --- VERSION 2: LEAST SQUARES LINEAR REGRESSION ---
    fig2, ax2 = plt.subplots(figsize=(5, 5), dpi=300)

    slope, intercept = np.polyfit(x_vals, y_vals, 1)
    x_fit = np.linspace(0, 7.05, 100)
    y_fit = slope * x_fit + intercept

    ax2.plot(x_fit, y_fit, color='#000000', linestyle='--', linewidth=1, zorder=1,
             label=f'$R^2$ = {np.corrcoef(x_vals, y_vals)[0,1]**2:.2f}')

    for idx, row in df_sorted.iterrows():
        ax2.scatter(row['carbon_num'], row['r1_start'], color=row['color'],
                    s=90, zorder=2, edgecolor='none')

    ax2.set_xlim(-0.5, 7.5)
    ax2.set_xticks([0, 3, 4, 5, 7])
    ax2.set_xticklabels(x_labels, fontsize=14)

    ax2.set_ylim(38, 58)
    ax2.set_yticks([38, 42, 46, 50, 54, 58])

    ax2.tick_params(axis='both', direction='in', bottom=True, left=True, top=False, right=False, labelsize=14, width=1.0, length=5)
    ax2.set_xlabel("Nominal amino-acid carbon number", fontsize=16, labelpad=8)
    ax2.set_ylabel("PL Emission Onset Time (s)", fontsize=16)
    ax2.legend(loc='upper right', frameon=False, fontsize=16)

    format_standard_square_axes(ax2)
    save_square_plot(fig2, os.path.join(OUTPUT_DIR, "fig_a_pl_onset_least_squares.png"))
    plt.show()
    plt.close(fig2)

# =============================================================================
# RATE BAR CHARTS (INITIAL & SIDE-BY-SIDE)
# =============================================================================
def generate_growth_rate_charts(df_rates):
    """Generates rate bar charts with standardized typography and top-left legend."""
    sample_data = {}
    for cfg in PL_SAMPLES:
        x, y = get_sample_xy_rate_data(df_rates, cfg['header_key'])
        sample_data[cfg['label']] = (x, y)

    labels = [cfg['label'] for cfg in PL_SAMPLES]
    colors = [cfg['color'] for cfg in PL_SAMPLES]
    x_coords = np.arange(len(labels))

    bar_width = 0.32
    bar_offset = 0.16

    early_rates = []
    late_rates = []

    for cfg in PL_SAMPLES:
        lbl = cfg['label']
        x, y = sample_data[lbl]
        t0 = SAMPLE_TIME_BOUNDS[lbl]["t0"]
        tf = SAMPLE_TIME_BOUNDS[lbl]["tf"]

        early_rates.append(extract_value_at_exact_time(x, y, target_time=t0))
        late_rates.append(extract_value_at_exact_time(x, y, target_time=tf))

    # --- INITIAL RATE CHART (t0) ---
    print("--> Generating Square Initial Growth Rate Graph (t0)...")
    fig, ax = plt.subplots(figsize=(5, 5), dpi=300)
    ax.bar(x_coords, early_rates, width=0.6, color=colors, edgecolor='none')
    ax.set_xticks(x_coords)
    ax.set_xticklabels(labels, fontsize=14)
    ax.tick_params(axis='both', direction='in', bottom=True, left=True, top=False, right=False, labelsize=14, width=1.0, length=5)

    ax.set_ylabel("$\mathrm{d}R_{\mathrm{eff}}/\mathrm{dt}$ (nm s$^{-1}$) @ $t_0$", fontsize=16)

    format_standard_square_axes(ax)
    save_square_plot(fig, os.path.join(OUTPUT_DIR, "pub_square_t0_rates.png"))
    plt.show()
    plt.close(fig)

    # --- GROUPED SIDE-BY-SIDE CHART (t0 vs tf) ---
    print("--> Generating Square Side-by-Side Growth Rate Graph (t0 vs tf)...")
    fig, ax = plt.subplots(figsize=(5, 5), dpi=300)

    ax.bar(x_coords - bar_offset, early_rates, bar_width, color=colors, edgecolor='none')
    ax.bar(x_coords + bar_offset, late_rates, bar_width, color=colors, alpha=0.6, hatch='//', edgecolor='white', linewidth=0)

    ax.set_xticks(x_coords)
    ax.set_xticklabels(labels, fontsize=14)
    ax.tick_params(axis='both', direction='in', bottom=True, left=True, top=False, right=False, labelsize=14, width=1.0, length=5)

    ax.set_ylabel("$\mathrm{d}R_{\mathrm{eff}}/\mathrm{dt}$ (nm s$^{-1}$)", fontsize=16)

    # Y-axis range goes to 1.5, but tick markers stop at 1.4
    ax.set_ylim(0, 1.5)
    ax.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.4])

    t0_patch = mpatches.Patch(facecolor='white', edgecolor='black', linewidth=1.0, label='$t_0$ @ 25 °C')
    tf_patch = mpatches.Patch(facecolor='white', edgecolor='black', hatch='//', linewidth=1.0, label='$t_f$ @ 100 °C')

    ax.legend(
        handles=[t0_patch, tf_patch],
        loc='upper left',
        bbox_to_anchor=(-0.001, 1.01),
        borderaxespad=0,
        frameon=False,
        fontsize=16
    )

    format_standard_square_axes(ax)
    save_square_plot(fig, os.path.join(OUTPUT_DIR, "pub_square_side_by_side_rates.png"))
    plt.show()
    plt.close(fig)

# =============================================================================
# FIGURE C: RATE-EXTENT TRADEOFF (EFFECTIVE HALF-TIME ANALYSIS)
# =============================================================================
def plot_rate_extent_tradeoff(df_radius, save_filename="fig_c_rate_extent_tradeoff.png"):
    """
    Generates Figure c (Rate-Extent Tradeoff from Brus Reff):
    - Axis labels: 16pt | Ticks: 14pt | Sample scatter labels: 14pt
    - 4-ABA label offset shifted downward to clear 5-AVA wording.
    """
    print("--> Generating Square Rate-Extent Tradeoff Graph from Brus Reff (Figure c)...")
    fig, ax = plt.subplots(figsize=(5, 5), dpi=300)

    points_data = []

    for cfg in PL_SAMPLES:
        lbl = cfg['label']
        col = cfg['color']

        t0 = SAMPLE_TIME_BOUNDS[lbl]["t0"]
        tf = SAMPLE_TIME_BOUNDS[lbl]["tf"]

        x_arr, y_arr = get_sample_brus_radius_data(df_radius, cfg['lookup_key'])
        if len(x_arr) == 0:
            print(f"  [!] Missing Brus radius data for {lbl}. Skipping.")
            continue

        r_t0 = extract_value_at_exact_time(x_arr, y_arr, t0)
        r_tf = extract_value_at_exact_time(x_arr, y_arr, tf)

        delta_reff = r_tf - r_t0
        r_half_target = r_t0 + 0.5 * delta_reff

        mask = (x_arr >= t0) & (x_arr <= tf)
        x_win, y_win = x_arr[mask], y_arr[mask]

        if len(x_win) > 1:
            t_half_abs = np.interp(r_half_target, y_win, x_win)
            t_half = t_half_abs - t0
        else:
            t_half = 0.0

        points_data.append({
            'label': lbl,
            'color': col,
            'x': t_half,
            'y': delta_reff
        })

    x_points = [p['x'] for p in points_data]
    y_points = [p['y'] for p in points_data]

    # --- RENDER DATA POINTS & ANNOTATIONS ---
    for item in points_data:
        lbl = item['label']
        col = item['color']
        px = item['x']
        py = item['y']

        ax.scatter(px, py, color=col, s=100, zorder=3, edgecolor='none')

        if lbl == "Control":
            ax.annotate(lbl, (px, py), xytext=(-8, 2),
                        textcoords='offset points', ha='right', fontsize=14, fontname='Arial')
        elif lbl == "4-ABA":
            ax.annotate(lbl, (px, py), xytext=(6, -6),
                        textcoords='offset points', ha='left', fontsize=14, fontname='Arial')
        else:
            ax.annotate(lbl, (px, py), xytext=(6, 2),
                        textcoords='offset points', ha='left', fontsize=14, fontname='Arial')

    # Organic auto-scaling padding
    if x_points and y_points:
        x_min, x_max = min(x_points), max(x_points)
        y_min, y_max = min(y_points), max(y_points)

        x_pad = (x_max - x_min) * 0.14 if x_max != x_min else 1.0
        y_pad = (y_max - y_min) * 0.14 if y_max != y_min else 0.5

        ax.set_xlim(x_min - x_pad, x_max + x_pad)
        ax.set_ylim(y_min - y_pad, y_max + y_pad)

    ax.set_xlabel("Effective half-time, $t_{1/2}$ (s)", fontsize=16)
    ax.set_ylabel("$\Delta R_{\mathrm{eff}}$, $t_0$–$t_f$ (nm)", fontsize=16)

    ax.tick_params(axis='both', direction='in', bottom=True, left=True, top=False, right=False, labelsize=14, width=1.0, length=5)

    format_standard_square_axes(ax)
    save_square_plot(fig, os.path.join(OUTPUT_DIR, save_filename))
    plt.show()
    plt.close(fig)

# =============================================================================
# MASTER EXECUTION PIPELINE
# =============================================================================
if __name__ == "__main__":
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # --- TASK 1: FIGURE A (PL ONSET BAR CHART & LINE PLOTS) ---
    print("=== TASK 1: Processing PL Emission Onset Files (.docx) ===")
    df_detections = batch_process_docx_files()

    if not df_detections.empty:
        # Generates the Categorical Onset Bar Chart (0-60s Y-axis, ticks to 50s, 3x2 legend)
        plot_pl_onset_bar_chart(df_detections, save_filename="fig_a_pl_onset_bar_chart.png")

        # Generates the Point-to-Point and Least Squares Line Plots
        plot_pl_onset_connected_line(df_detections)

    # --- TASK 2 & 3: RATE CHARTS & FIGURE C ---
    print("\n=== TASK 2 & 3: Processing Master Kinetic Excel Data ===")
    try:
        xls = pd.ExcelFile(MASTER_EXCEL_PATH, engine='openpyxl')
        df_rates = pd.read_excel(xls, sheet_name=RATE_SHEET)
        df_radius = pd.read_excel(xls, sheet_name=RADIUS_SHEET)

        # Generate t0 initial & paired rate bar charts
        generate_growth_rate_charts(df_rates)

        # Generate Figure c Rate-Extent Tradeoff scatter plot
        plot_rate_extent_tradeoff(df_radius, save_filename="fig_c_rate_extent_tradeoff.png")

    except Exception as e:
        print(f"[!] Failed to process Master Excel data: {e}")

    print("\n✓ Pipeline execution complete. All figures saved to:", OUTPUT_DIR)
