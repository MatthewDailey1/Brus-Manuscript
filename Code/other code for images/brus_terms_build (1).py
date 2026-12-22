"""
Term-by-term build of the Brus equation (four slide images).

What this script does
---------------------
The Brus equation from Chapter 3 is a sum of three terms:

    dE(R) = confinement(R) + Coulomb(R) + polarization(R)

This script evaluates each term separately over a range of radii, using the
same parameters as the Chapter 3 calculation, and plots them one at a time:

    1. confinement only
    2. + electron-hole (Coulomb) attraction
    3. + polarization
    4. + the total (sum of all three) = predicted PL shift above the reference

No measured data is used here; these curves come only from the equation and
its input parameters.

By default the four figures pop up in their own windows; use the save icon in
a window to keep one. Set SAVE_FILES = True to write all four automatically.
All four share identical axes and size so they can be stacked in PowerPoint
with "Appear" animations.
"""

import numpy as np
import matplotlib.pyplot as plt
from scipy.integrate import quad
from scipy.constants import h, e, epsilon_0, m_e

# ---------------------------------------------------------------------------
# 1. Inputs (same as Chapter 3 / the analysis notebook)
# ---------------------------------------------------------------------------
ME_STAR = 0.118     # electron effective mass (m*/m0), DFT
MH_STAR = 0.138     # hole effective mass (m*/m0), DFT
EPS_PVK = 7.5       # perovskite dielectric constant
EPS_ENV = 40.0      # surrounding medium (DMF) dielectric constant
N_TERMS = 20        # terms kept in the polarization series

R_MIN_NM, R_MAX_NM = 3, 16          # radius range to plot (nm)

SAVE_FILES = False   # False: just pop up the figures (use the window's save icon if you want one)
                     # True:  also write all four as 600 dpi PNG + PDF

me = ME_STAR * m_e                   # electron mass (kg)
mh = MH_STAR * m_e                   # hole mass (kg)
eps_ratio = EPS_PVK / EPS_ENV

# ---------------------------------------------------------------------------
# 2. The three Brus terms (each returns energy in meV for R in meters)
# ---------------------------------------------------------------------------
def confinement_meV(R):
    """Particle-in-a-sphere kinetic energy: h^2 / (8 R^2) * (1/me + 1/mh).
    Positive, scales as 1/R^2. The only term that contains the masses."""
    return h ** 2 / (8 * R ** 2) * (1 / me + 1 / mh) / e * 1000

def coulomb_meV(R):
    """Electron-hole attraction: -1.786 e^2 / (4 pi eps_pvk eps0 R).
    Negative, scales as 1/R. Set by the perovskite dielectric constant."""
    return -1.786 * e ** 2 / (4 * np.pi * EPS_PVK * epsilon_0 * R) / e * 1000

# The polarization integral, rewritten with x = r/R, equals R times a
# dimensionless integral that does not depend on R. Compute that once.
def _pol_integrand(x):
    series = sum((k + 1) / ((eps_ratio + 1) * k + 1) * x ** (2 * k)
                 for k in range(1, N_TERMS + 1))
    return np.sin(np.pi * x) ** 2 * series

POL_INTEGRAL, _ = quad(_pol_integrand, 0, 1)

def polarization_meV(R):
    """Dielectric-mismatch (image-charge) term between perovskite and solvent.
    Small; negative here because eps_pvk < eps_env."""
    prefactor = e ** 2 * (eps_ratio - 1) / (2 * np.pi * R ** 2 * EPS_PVK * epsilon_0)
    return prefactor * (R * POL_INTEGRAL) / e * 1000

# ---------------------------------------------------------------------------
# 3. Evaluate every term on a grid of radii
# ---------------------------------------------------------------------------
R_nm = np.linspace(R_MIN_NM, R_MAX_NM, 600)
R_m = R_nm * 1e-9

conf = confinement_meV(R_m)
coul = coulomb_meV(R_m)
pol = polarization_meV(R_m)
total = conf + coul + pol            # predicted PL shift above the reference

# Radius where the terms cancel (total = 0): the largest radius the model returns
search = R_nm > 8                    # avoid the steep small-R region
R_zero = R_nm[search][np.argmin(np.abs(total[search]))]
print(f"Terms cancel at R = {R_zero:.2f} nm")
print(f"At 5 nm: confinement {confinement_meV(5e-9):.0f} meV, "
      f"Coulomb {coulomb_meV(5e-9):.0f} meV, polarization {polarization_meV(5e-9):.0f} meV, "
      f"total {confinement_meV(5e-9) + coulomb_meV(5e-9) + polarization_meV(5e-9):.0f} meV")

# ---------------------------------------------------------------------------
# 4. Plot the build, one stage per image
# ---------------------------------------------------------------------------
plt.rcParams.update({"font.family": "Arial", "font.size": 17})
NAVY, RED, GOLD, BLUE, INK = "#0C234B", "#AB0520", "#c98a00", "#1f6fb2", "#374151"

def make_stage(stage, filename):
    fig, ax = plt.subplots(figsize=(11, 6))
    # fixed margins so every stage lines up exactly when stacked
    fig.subplots_adjust(left=0.1, right=0.98, bottom=0.13, top=0.97)
    ax.axhline(0, color=INK, lw=1.2)

    if stage >= 1:   # confinement
        ax.plot(R_nm, conf, color=RED, lw=2.8)
        ax.text(4.05, 470, "Confinement  (+, $\\propto$ 1/R$^2$)\nsqueezing raises the energy",
                color=RED, fontsize=15, fontweight="bold", va="top")
    if stage >= 2:   # Coulomb
        ax.plot(R_nm, coul, color=BLUE, lw=2.8)
        ax.text(10.5, -80, "Electron–hole attraction  (−, $\\propto$ 1/R)",
                color=BLUE, fontsize=15, fontweight="bold", va="top")
    if stage >= 3:   # polarization
        ax.plot(R_nm, pol, color=GOLD, lw=2.8)
        ax.annotate("Polarization  (small, −)", xy=(5.2, -15), xytext=(4.2, -160),
                    color=GOLD, fontsize=15, fontweight="bold",
                    arrowprops=dict(arrowstyle="-|>", color=GOLD, lw=1.5))
    if stage >= 4:   # total
        ax.plot(R_nm, total, color=NAVY, lw=4)
        ax.text(3.25, 35, "Total = net PL shift", color=NAVY, fontsize=16, fontweight="bold")
        ax.plot([R_zero], [0], "o", ms=10, mfc="white", mec=NAVY, mew=2.5, zorder=5)
        ax.annotate(f"terms cancel at R ≈ {R_zero:.0f} nm", xy=(R_zero, 0), xytext=(12.4, 60),
                    fontsize=14, color=NAVY,
                    arrowprops=dict(arrowstyle="-|>", color=NAVY, lw=1.5, shrinkB=8))

    ax.set_xlim(R_MIN_NM, R_MAX_NM)
    ax.set_ylim(-200, 500)
    ax.set_xlabel("Effective confinement radius, R (nm)")
    ax.set_ylabel("Energy contribution (meV)")
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)

    fig.canvas.manager.set_window_title(filename)   # window title = suggested file name
    if SAVE_FILES:
        fig.savefig(f"{filename}.png", dpi=600, facecolor="white")
        fig.savefig(f"{filename}.pdf", facecolor="white")
        print(f"Saved {filename}.png / .pdf")

for stage, name in [(1, "brus_terms_1_confinement"),
                    (2, "brus_terms_2_attraction"),
                    (3, "brus_terms_3_polarization"),
                    (4, "brus_terms_4_total")]:
    make_stage(stage, name)

plt.show()   # opens all four figures as pop-up windows
