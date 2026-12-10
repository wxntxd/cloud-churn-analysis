"""Стиль графиков."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt

BLUE = "#257de0"
ORANGE = "#f47230"
AQUA = "#00b894"
SERIES = [BLUE, ORANGE, AQUA]
TEXT = "#191919"
TEXT_MUTED = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"

FIG_DIR = Path(__file__).resolve().parents[1] / "reports" / "figures"


def setup() -> None:
    plt.rcParams.update(
        {
            "figure.figsize": (9, 4.5),
            "figure.dpi": 110,
            "savefig.dpi": 150,
            "savefig.bbox": "tight",
            "font.size": 10.5,
            "axes.titlesize": 13,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "axes.titlepad": 12,
            "axes.edgecolor": AXIS,
            "axes.labelcolor": TEXT_MUTED,
            "axes.grid": True,
            "axes.grid.axis": "y",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.prop_cycle": plt.cycler(color=SERIES),
            "grid.color": GRID,
            "grid.linewidth": 0.8,
            "xtick.color": TEXT_MUTED,
            "ytick.color": TEXT_MUTED,
            "ytick.left": False,
            "text.color": TEXT,
            "lines.linewidth": 2,
            "legend.frameon": False,
        }
    )


def save(fig: plt.Figure, name: str) -> Path:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    path = FIG_DIR / f"{name}.png"
    fig.savefig(path, facecolor="white")
    return path
