"""
Brus energy shift vs. effective confinement radius, with measured control data.

What this script does
---------------------
1. Defines the full Brus model used in Chapter 3:
       dE(R) = kinetic(R) + Coulomb(R) + polarization(R)
   where dE is the PL energy shift above the bulk reference.
2. Evaluates dE on a grid of radii to draw the model curve.
3. Reads the measured R_eff(t) for the pristine (control) sample from the
   notebook's master workbook, converts each radius back to its energy shift
   with the same model, and plots the points colored by regime.
4. Plots everything as absolute PL peak energy (reference + shift), shades the
   three regimes, and marks where the model reaches the reference energy
   (the largest radius the method can return).

Note: the measured points lie exactly on the curve because R_eff was computed
from this same equation. The overlay shows how the film moves along the curve
in time; it is not an independent test of the model (GIWAXS is).
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.integrate import quad
from scipy.constants import h, e, epsilon_0, m_e

# ---------------------------------------------------------------------------
# 1. Inputs
# ---------------------------------------------------------------------------
EXCEL_PATH = r"C:\Users\matth\OneDrive\Desktop\Manuscript data\250830_Master_Data_all.xlsx"
SAMPLE = "PL_FitResults_control"          # column prefix in the workbook

# Model parameters (same as Chapter 3 and the analysis notebook)
ME_STAR = 0.118     # electron effective mass (m*/m0)
MH_STAR = 0.138     # hole effective mass (m*/m0)
EPS_PVK = 7.5       # perovskite dielectric constant
EPS_ENV = 40.0      # surrounding medium (DMF) dielectric constant
N_TERMS = 20        # terms kept in the polarization series

# Regime windows for the control sample (s), from the notebook's region fits
REGIMES = [  # (t_start, t_end, label, description, band color, point color)
    (38, 84,     "Regime I",   "early emissive\ndomains", "#cfe3f3", "#1f6fb2"),
    (84, 104,    "Regime II",  "rapid growth\non heating", "#fbe6b3", "#c98a00"),
    (104, np.inf, "Regime III", "bulk-like\nemission",     "#f6d3d3", "#b3262d"),
]

# ---------------------------------------------------------------------------
# 2. The Brus model (energies returned in eV, R in meters)
# ---------------------------------------------------------------------------
me, mh = ME_STAR * m_e, MH_STAR * m_e
eps_ratio = EPS_PVK / EPS_ENV

# The polarization integral, written with x = r/R, becomes R * (a dimensionless
# integral). That integral does not depend on R, so compute it once.
def _pol_integrand(x):
    series = sum((k + 1) / ((eps_ratio + 1) * k + 1) * x ** (2 * k)
                 for k in range(1, N_TERMS + 1))
    return np.sin(np.pi * x) ** 2 * series

POL_INTEGRAL, _ = quad(_pol_integrand, 0, 1)

def kinetic_eV(R):
    """Particle-in-a-sphere confinement energy: h^2/(8R^2) * (1/me + 1/mh)."""
    return h ** 2 / (8 * R ** 2) * (1 / me + 1 / mh) / e

def coulomb_eV(R):
    """Electron-hole attraction: -1.786 e^2 / (4 pi eps eps0 R)."""
    return -1.786 * e ** 2 / (4 * np.pi * EPS_PVK * epsilon_0 * R) / e

def polarization_eV(R):
    """Dielectric-mismatch term (Brus 1984), negative when eps_pvk < eps_env."""
    prefactor = e ** 2 * (eps_ratio - 1) / (2 * np.pi * R ** 2 * EPS_PVK * epsilon_0)
    return prefactor * (R * POL_INTEGRAL) / e

def brus_shift_eV(R):
    """Total confinement shift above bulk."""
    return kinetic_eV(R) + coulomb_eV(R) + polarization_eV(R)

# ---------------------------------------------------------------------------
# 3. Model curves
# ---------------------------------------------------------------------------
R_nm = np.linspace(3.5, 16, 600)
R_m = R_nm * 1e-9
shift_full_meV = brus_shift_eV(R_m) * 1000

# Largest radius the method can return: where the full shift crosses zero
R_zero = R_nm[np.argmin(np.abs(shift_full_meV))]

# ---------------------------------------------------------------------------
# 4. Measured data (control sample)
# ---------------------------------------------------------------------------
df = pd.read_excel(EXCEL_PATH, sheet_name="RadiusResults_All")
data = df[[f"{SAMPLE}__time_s", f"{SAMPLE}__peak_energy_eV", f"{SAMPLE}__radius_nm"]].dropna()
data.columns = ["t", "E", "R"]
data = data[data["t"] >= REGIMES[0][0]]           # keep from PL onset onward

# Convert each measured radius back to its shift (puts points on the curve)
data["shift_meV"] = brus_shift_eV(data["R"].to_numpy() * 1e-9) * 1000

# Bulk reference energy implied by the data (E_measured - shift); constant per sample
E_bulk = np.median(data["E"] - data["shift_meV"] / 1000)

# Radius range of each regime, used for the shaded bands
band_edges = [data.loc[(data.t >= t0) & (data.t < t1), "R"].agg(["min", "max"])
              for t0, t1, *_ in REGIMES]
band_x = [3.5,
          (band_edges[0]["max"] + band_edges[1]["min"]) / 2,
          (band_edges[1]["max"] + band_edges[2]["min"]) / 2,
          16]

# ---------------------------------------------------------------------------
# 5. Plot
# ---------------------------------------------------------------------------
plt.rcParams.update({"font.family": "Arial", "font.size": 17})
NAVY, GRAY, INK = "#0C234B", "#8a94a3", "#374151"
fig, ax = plt.subplots(figsize=(11, 6))

# Regime bands + titles
for i, (t0, t1, title, desc, band_color, _) in enumerate(REGIMES):
    x0, x1 = band_x[i], band_x[i + 1]
    ax.axvspan(x0, x1, color=band_color, lw=0, zorder=0)
    ax.text((x0 + x1) / 2, 1.895, title, ha="center", va="top",
            fontsize=17, fontweight="bold", color=NAVY)
    ax.text((x0 + x1) / 2, 1.868, desc, ha="center", va="top",
            fontsize=14, color=INK, linespacing=1.15)

# Model curves
E_model = E_bulk + shift_full_meV / 1000          # absolute PL energy (eV)
ax.plot(R_nm, E_model, color=NAVY, lw=3.2, zorder=3)
ax.text(5.0, 1.795, "Brus model", color=NAVY, fontsize=15,
        fontweight="bold")

# Bulk line
ax.axhline(E_bulk, color=INK, lw=1.2, ls=(0, (4, 3)), zorder=1)
ax.text(7.0, E_bulk - 0.004, f"reference: final PL peak ({E_bulk:.3f} eV)",
        ha="left", va="top", fontsize=13, color=INK)

# Measured points, colored by regime
for t0, t1, *_, point_color in REGIMES:
    sub = data[(data.t >= t0) & (data.t < t1)]
    ax.scatter(sub["R"], sub["E"], s=46, color=point_color,
               edgecolor="white", linewidth=0.8, zorder=5)
ax.text(5.0, 1.63, "measured\npristine MAPbI$_3$", fontsize=13,
        color=REGIMES[0][5], ha="left", va="center")

# Model limit
ax.plot([R_zero], [E_bulk], "o", ms=10, mfc="white", mec=NAVY, mew=2.5, zorder=6)
ax.annotate(f"model reaches the reference at R ≈ {R_zero:.0f} nm\n→ R$_{{eff}}$ can no longer be resolved",
            xy=(R_zero, E_bulk), xytext=(9.3, 1.70), fontsize=14, color=NAVY,
            arrowprops=dict(arrowstyle="-|>", color=NAVY, lw=1.5, shrinkA=4, shrinkB=8))

# Axes styling
ax.set_xlim(3.5, 16)
ax.set_ylim(1.565, 1.90)
ax.set_xticks([4, 6, 8, 10, 12, 14, 16])
ax.set_xlabel("Effective confinement radius, R$_{eff}$ (nm)")
ax.set_ylabel("PL peak energy (eV)")
for side in ["top", "right"]:
    ax.spines[side].set_visible(False)
for side in ["left", "bottom"]:
    ax.spines[side].set_color(INK)
ax.tick_params(colors=INK, length=5)

fig.tight_layout()
fig.savefig("brus_energy_vs_radius_data.png", dpi=600, facecolor="white")
fig.savefig("brus_energy_vs_radius_data.pdf", facecolor="white")
plt.show()

print(f"Model shift reaches zero at R = {R_zero:.2f} nm")
print(f"Bulk reference implied by data: {E_bulk:.4f} eV")
