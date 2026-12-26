"""House style for the Project 10 figures (importing applies rcParams)."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update(
    {
        "figure.dpi": 200,
        "savefig.dpi": 200,
        "font.size": 9,
        "axes.titlesize": 10,
        "axes.titleweight": "bold",
        "axes.labelsize": 9,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "legend.fontsize": 8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.3,
        "grid.linewidth": 0.5,
    }
)

ARM_COLORS = {
    "G0": "#6E7B88",
    "G1": "#9AA7B2",
    "G2": "#2E7D74",
    "G3": "#4C7FB8",
    "G4": "#7A6FA0",
    "G5": "#A63D40",
}
FALSE_COLOR = "#A63D40"
CORRECT_COLOR = "#2E7D74"
SLATE = "#44586A"
