"""
plots.py
Plot helpers. Plotting is optional: if matplotlib is missing, functions
return None and the test still runs and saves its data.
"""
from __future__ import annotations

import os
from typing import Dict, List, Optional, Sequence, Tuple


def _plt():
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        return plt
    except ImportError:
        return None


def _finish(fig, ax, title: str, path: str, passed: Optional[bool]) -> str:
    if passed is not None:
        ax.text(1.0, 1.015, "PASS" if passed else "FAIL", transform=ax.transAxes,
                ha="right", va="bottom", fontsize=13, fontweight="bold",
                color="white", bbox=dict(boxstyle="round",
                                         fc="#2e7d32" if passed else "#c62828", ec="none"))
    ax.set_title(title)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, dpi=120)
    fig.clf()
    return path


def line_plot(series: Dict[str, Tuple[Sequence[float], Sequence[float]]], path: str,
              title: str, xlabel: str, ylabel: str,
              hlines: Sequence[Tuple[float, str]] = (), passed: Optional[bool] = None,
              markers: bool = True) -> Optional[str]:
    plt = _plt()
    if plt is None:
        return None
    fig, ax = plt.subplots(figsize=(9, 5))
    for name, (x, y) in series.items():
        ax.plot(x, y, marker="o" if markers else None, ms=4, label=name)
    for y, label in hlines:
        ax.axhline(y, ls="--", color="#c62828", lw=1)
        ax.annotate(label, (1.0, y), xycoords=("axes fraction", "data"),
                    ha="right", va="bottom", fontsize=8, color="#c62828")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    if len(series) > 1:
        ax.legend(fontsize=8)
    return _finish(fig, ax, title, path, passed)


def histogram(values: List[float], path: str, title: str, xlabel: str,
              lsl: Optional[float] = None, usl: Optional[float] = None,
              passed: Optional[bool] = None) -> Optional[str]:
    plt = _plt()
    if plt is None:
        return None
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(values, bins=max(6, min(30, int(len(values) ** 0.5))), color="#1565c0", alpha=0.8)
    for lim, name in ((lsl, "LSL"), (usl, "USL")):
        if lim is not None:
            ax.axvline(lim, color="#c62828", ls="--", label=f"{name} = {lim:g}")
    if lsl is not None or usl is not None:
        ax.legend(fontsize=8, loc="upper left")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("count")
    return _finish(fig, ax, title, path, passed)
