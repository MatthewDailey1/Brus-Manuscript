"""
Brus model sensitivity to the carrier effective masses, with measured control data.

Makes three figures in the same style as brus_energy_vs_radius.py:
  1. brus_sensitivity_pm10.png   - our DFT masses with a +/-10% reduced-mass band
  2. brus_sensitivity_miyata.png - our DFT masses vs. the Miyata 2015 reduced mass
  3. brus_sensitivity_all.png    - all three together

How it works
------------
* Only the kinetic (confinement) term depends on the masses, and only through
  the reduced mass mu: 1/me + 1/mh = 1/mu. So each "model" is just a value of mu.
* For each model, the measured PL peak energies of the control sample are
  converted to R_eff by solving the Brus equation (same as the notebook), so the
  data points move along the x-axis when mu changes. The energies do not change.
* Regimes are shown by point color only (no shaded bands), because the radius
  range of each regime is different for each mass.
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.constants import h, e, epsilon_0, m_e

# ---------------------------------------------------------------------------
# 1. Inputs
# ---------------------------------------------------------------------------
EXCEL_PATH = r"C:\Users\matth\OneDrive\Desktop\Manuscript data\250830_Master_Data_all.xlsx"
SAMPLE = "PL_FitResults_control"

ME_STAR, MH_STAR = 0.118, 0.138          # DFT effective masses (m*/m0)
EPS_PVK, EPS_ENV, N_TERMS = 7.5, 40.0, 20

MU_DFT = 1 / (1 / ME_STAR + 1 / MH_STAR)  # 0.064 m0 (this work)
MU_MIYATA = 0.104                          # magnetoabsorption, Miyata et al. 2015

REGIMES = [  # (t_start, t_end, label, description, band color, point color)
    (38, 84,      "Regime I",   "early emissive domains", "#cfe3f3", "#1f6fb2"),
    (84, 104,     "Regime II",  "rapid growth on heating", "#fbe6b3", "#c98a00"),
    (104, np.inf, "Regime III", "bulk-like emission",      "#f6d3d3", "#b3262d"),
]

# ---------------------------------------------------------------------------
# 2. Brus model, written in terms of the reduced mass
# ---------------------------------------------------------------------------
eps_ratio = EPS_PVK / EPS_ENV
POL_INTEGRAL, _ = quad(
    lambda x: np.sin(np.pi * x) ** 2 * sum((k + 1) / ((eps_ratio + 1) * k + 1) * x ** (2 * k)
                                           for k in range(1, N_TERMS + 1)), 0, 1)

def brus_shift_eV(R, mu):
    """Confinement shift above the reference (eV); R in meters, mu in units of m0."""
    kinetic = h ** 2 / (8 * R ** 2) / (mu * m_e)
    coulomb = -1.786 * e ** 2 / (4 * np.pi * EPS_PVK * epsilon_0 * R)
    polarization = e ** 2 * (eps_ratio - 1) / (2 * np.pi * R ** 2 * EPS_PVK * epsilon_0) * R * POL_INTEGRAL
    return (kinetic + coulomb + polarization) / e

def r_limit_nm(mu):
    """Largest resolvable radius: where the shift reaches zero."""
    return brentq(lambda r: brus_shift_eV(r * 1e-9, mu), 1, 100)

def radius_from_shift_nm(dE, mu):
    """Invert the model (Brent's method, as in the notebook). NaN if dE <= 0."""
    if dE <= 0:
        return np.nan
    return brentq(lambda r: brus_shift_eV(r * 1e-9, mu) - dE, 0.2, r_limit_nm(mu) - 1e-9)

# ---------------------------------------------------------------------------
# 3. Data: measured peak energies of the control sample
# ---------------------------------------------------------------------------
df = pd.read_excel(EXCEL_PATH, sheet_name="RadiusResults_All")
data = df[[f"{SAMPLE}__time_s", f"{SAMPLE}__peak_energy_eV", f"{SAMPLE}__radius_nm"]].dropna()
data.columns = ["t", "E", "R_notebook"]
data = data[data["t"] >= REGIMES[0][0]].reset_index(drop=True)

# Reference energy used by the notebook (recovered from its radii and the DFT mass)
E_REF = np.median(data["E"] - [brus_shift_eV(r * 1e-9, MU_DFT) for r in data["R_notebook"]])

def data_radii(mu):
    return np.array([radius_from_shift_nm(E - E_REF, mu) for E in data["E"]])

# ---------------------------------------------------------------------------
# 4. Shared plotting helpers (same look as brus_energy_vs_radius.py)
# ---------------------------------------------------------------------------
plt.rcParams.update({"font.family": "Arial", "font.size": 17})
NAVY, RED, INK = "#0C234B", "#AB0520", "#374151"
R_NM = np.linspace(2.5, 18, 800)

def model_E(mu):
    return E_REF + np.array([brus_shift_eV(r * 1e-9, mu) for r in R_NM])

def new_axes(marker_note=True):
    fig, ax = plt.subplots(figsize=(11, 6))
    # regime key (point colors); regimes are not shaded because their radius
    # range differs for each mass
    for i, (*_, title, desc, band_color, point_color) in enumerate(REGIMES):
        y = 1.885 - i * 0.022
        ax.scatter([12.2], [y], s=70, color=point_color, edgecolor="white", zorder=5)
        ax.text(12.45, y, f"{title}: {desc}", va="center", fontsize=14, color=INK)
    if marker_note:
        ax.text(12.05, 1.885 + 0.024, "circles: DFT masses   squares: Miyata",
                va="center", fontsize=12, color="#6b7280")
    ax.axhline(E_REF, color=INK, lw=1.2, ls=(0, (4, 3)), zorder=1)
    ax.text(2.65, E_REF - 0.004, f"reference: final PL peak ({E_REF:.3f} eV)",
            ha="left", va="top", fontsize=12, color=INK)
    ax.set_xlim(2.5, 18)
    ax.set_ylim(1.565, 1.92)
    ax.set_xticks([4, 6, 8, 10, 12, 14, 16, 18])
    ax.set_xlabel("Effective confinement radius, R$_{eff}$ (nm)")
    ax.set_ylabel("PL peak energy (eV)")
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    for side in ["left", "bottom"]:
        ax.spines[side].set_color(INK)
    ax.tick_params(colors=INK, length=5)
    return fig, ax

def plot_data(ax, mu, marker="o", size=42):
    radii = data_radii(mu)
    for t0, t1, *_, point_color in REGIMES:
        mask = ((data.t >= t0) & (data.t < t1)).to_numpy()
        ax.scatter(radii[mask], data["E"][mask], s=size, marker=marker, color=point_color,
                   edgecolor="white", linewidth=0.8, zorder=5)

def mark_limit(ax, mu, color, y_text_offset=-0.004):
    rz = r_limit_nm(mu)
    ax.plot([rz], [E_REF], "o", ms=10, mfc="white", mec=color, mew=2.5, zorder=6)
    ax.text(rz, E_REF + 0.006, f"{rz:.1f} nm", ha="center", va="bottom",
            fontsize=13, fontweight="bold", color=color)

def save(fig, name):
    fig.tight_layout()
    fig.savefig(f"{name}.png", dpi=600, facecolor="white")
    fig.savefig(f"{name}.pdf", facecolor="white")

def summary(label, mu):
    r = data_radii(mu)
    rI = r[(data.t < 84).to_numpy()]
    rII = r[((data.t >= 84) & (data.t < 104)).to_numpy()]
    print(f"{label:22s} mu = {mu:.4f} m0 | limit {r_limit_nm(mu):5.2f} nm | "
          f"Regime I {np.nanmin(rI):.2f}-{np.nanmax(rI):.2f} nm | "
          f"Regime II {np.nanmin(rII):.2f}-{np.nanmax(rII):.2f} nm")

# ---------------------------------------------------------------------------
# 5. Figure 1: DFT masses with a +/-10% reduced-mass band
# ---------------------------------------------------------------------------
fig, ax = new_axes(marker_note=False)
E_lo, E_hi = model_E(MU_DFT * 0.9), model_E(MU_DFT * 1.1)
ax.fill_between(R_NM, E_lo, E_hi, color=NAVY, alpha=0.18, lw=0, zorder=2)
ax.plot(R_NM, model_E(MU_DFT), color=NAVY, lw=3.2, zorder=3)
plot_data(ax, MU_DFT)
mark_limit(ax, MU_DFT, NAVY)
ax.text(5.4, 1.80, "DFT masses (this work)\nμ = 0.064 m$_0$, shaded ±10%",
        fontsize=14, color=NAVY, fontweight="bold", va="center")
save(fig, "brus_sensitivity_pm10")

# ---------------------------------------------------------------------------
# 6. Figure 2: DFT vs. Miyata reduced mass (data converted with each)
# ---------------------------------------------------------------------------
fig, ax = new_axes()
ax.plot(R_NM, model_E(MU_DFT), color=NAVY, lw=3.2, zorder=3)
ax.plot(R_NM, model_E(MU_MIYATA), color=RED, lw=3.2, zorder=3)
plot_data(ax, MU_DFT, marker="o")
plot_data(ax, MU_MIYATA, marker="s", size=36)
mark_limit(ax, MU_DFT, NAVY)
mark_limit(ax, MU_MIYATA, RED)
ax.text(5.4, 1.80, "DFT (this work), μ = 0.064 m$_0$", fontsize=14, color=NAVY, fontweight="bold")
ax.text(2.7, 1.615, "Miyata 2015\nμ = 0.104 m$_0$", fontsize=14, color=RED, fontweight="bold", va="center")
save(fig, "brus_sensitivity_miyata")

# ---------------------------------------------------------------------------
# 7. Figure 3: all three
# ---------------------------------------------------------------------------
fig, ax = new_axes()
ax.fill_between(R_NM, E_lo, E_hi, color=NAVY, alpha=0.18, lw=0, zorder=2)
ax.plot(R_NM, model_E(MU_DFT), color=NAVY, lw=3.2, zorder=3)
ax.plot(R_NM, model_E(MU_MIYATA), color=RED, lw=3.2, zorder=3)
plot_data(ax, MU_DFT, marker="o")
plot_data(ax, MU_MIYATA, marker="s", size=36)
mark_limit(ax, MU_DFT, NAVY)
mark_limit(ax, MU_MIYATA, RED)
ax.text(5.4, 1.80, "DFT (this work), μ = 0.064 m$_0$\nshaded ±10%", fontsize=14,
        color=NAVY, fontweight="bold", va="center")
ax.text(2.7, 1.615, "Miyata 2015\nμ = 0.104 m$_0$", fontsize=14, color=RED, fontweight="bold", va="center")
save(fig, "brus_sensitivity_all")

# ---------------------------------------------------------------------------
# 8. Numbers for the text
# ---------------------------------------------------------------------------
print(f"Reference energy: {E_REF:.4f} eV")
summary("DFT (this work)", MU_DFT)
summary("DFT -10%", MU_DFT * 0.9)
summary("DFT +10%", MU_DFT * 1.1)
summary("Miyata 2015", MU_MIYATA)
plt.show()
