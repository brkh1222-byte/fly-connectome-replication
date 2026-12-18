"""Render the six figures of src/make_figures.py, and the Amendment 4 figure of src/a4_report.py (fig7),
as vector PDFs into paper/figures/.

The drawing code is src/make_figures.py, unchanged; it reads only committed result files. This wrapper
(1) sends every saved figure to paper/figures/<name>.pdf instead of results/figures/<name>.png, and
(2) drops the figure-level title (suptitle), because the LaTeX caption carries that text.
Panel titles, labels and the FROZEN / EXPLORATORY markers drawn inside the axes are kept.

Usage: python paper/make_paper_figures.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.figure  # noqa: E402

PAPER = Path(__file__).resolve().parent
OUT = PAPER / "figures"
sys.path.insert(0, str(PAPER.parent / "src"))
import make_figures as mf  # noqa: E402
import a4_report  # noqa: E402

_save = matplotlib.figure.Figure.savefig


def savefig(self, fname, *args, **kw):
    name = Path(fname).with_suffix(".pdf").name
    kw.pop("dpi", None)
    return _save(self, OUT / name, *args, bbox_inches="tight", pad_inches=0.04, **kw)


matplotlib.figure.Figure.savefig = savefig
matplotlib.figure.Figure.suptitle = lambda self, *a, **k: None
matplotlib.rcParams.update({"pdf.fonttype": 42, "font.family": "DejaVu Sans"})

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for fn in (mf.fig1, mf.fig2, mf.fig3, mf.fig4, mf.fig5, mf.fig6):
        fn()
        print("done", fn.__name__)
    # fig7: Amendment 4 re-run, drawn by src/a4_report.figure() from the committed summary files
    first = a4_report.pd.read_csv(a4_report.FIRST / "summary_replication.csv").rename(columns={"scales": "variant"})
    first["norm"] = a4_report.norm_of(first.variant)
    a4 = a4_report.pd.read_csv(a4_report.ROOT / "results/sweep_a4/summary_replication.csv").rename(
        columns={"scales": "variant"})
    a4["norm"] = a4_report.norm_of(a4.variant)
    a4_report.figure(first, a4[a4.norm == "input_fraction"], OUT / "fig7_sweep_a4.pdf")
    print("done fig7")
