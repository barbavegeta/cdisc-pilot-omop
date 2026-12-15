# /// script
# requires-python = "==3.12.*"
# dependencies = ["matplotlib==3.10.8", "pandas==3.1.2"]
# ///
"""Draw the side-by-side figure of the two step 5 analyses from reports/step5/*.csv.

Usage: uv run scripts/make_figures.py OUT_DIR
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

root = Path(__file__).resolve().parents[1]
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
TEAL, ORANGE, INK = "#00897b", "#c2410c", "#4b4b4b"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.8, "axes.axisbelow": True})
ARMS = {"Xanomeline High Dose": "High dose", "Xanomeline Low Dose": "Low dose", "Placebo": "Placebo"}

teae = pd.read_csv(root / "reports/step5/teae_by_arm.csv")
adas = pd.read_csv(root / "reports/step5/adas_week24_by_arm.csv")
panels = [
    (teae, "pct", ["ADaM (ADAE)", "OMOP", "OMOP + ADaM rules"], "{:.1f}%",
     "Subjects with a treatment-emergent adverse event", "Percent of the safety population", (64, 96.5)),
    (adas, "mean_change", ["ADaM (ADQSADAS, LOCF)", "OMOP", "OMOP + SAP rules"], "{:.2f}",
     "ADAS-Cog (11) change at week 24", "Mean change from baseline (points), higher is worse", (-0.45, 2.95)),
]

fig, axes = plt.subplots(1, 2, figsize=(11, 3.3), sharey=True)
for ax, (df, col, names, fmt, title, xlabel, xlim) in zip(axes, panels):
    v = df.pivot(index="arm", columns="analysis", values=col).loc[list(ARMS), names]
    y = range(len(v))
    adam, query, rules = (v[n] for n in names)
    ax.hlines(y, query, adam, color="#bdbdbd", lw=2, zorder=1)
    ax.scatter(rules, y, s=230, facecolor="none", edgecolor=ORANGE, linewidth=1.6, zorder=2,
               label="OMOP with the analysis rules")
    ax.scatter(query, y, s=80, color=ORANGE, edgecolor="white", linewidth=1.5, zorder=3, label="OMOP query")
    ax.scatter(adam, y, s=80, color=TEAL, edgecolor="white", linewidth=1.5, zorder=3, label="ADaM")
    for i in y:
        # Labels sit outside each pair; the OMOP query is the lower value in every arm.
        for s, dx, ha in ((query, -8, "right"), (adam, 12, "left")):
            ax.annotate(fmt.format(s.iloc[i]).replace("-", "−"), (s.iloc[i], i), (dx, 0), textcoords="offset points",
                        ha=ha, va="center", fontsize=9.5, color=INK)
    ax.set_yticks(list(y), list(ARMS.values()))
    ax.set_ylim(-0.5, len(v) - 0.4)
    ax.set_xlim(*xlim)
    ax.grid(axis="y", visible=False)
    ax.set_title(title, fontsize=11.5, loc="left")
    ax.set_xlabel(xlabel)
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles[::-1], labels[::-1], loc="lower center", bbox_to_anchor=(0.5, 0.98), ncols=3, frameon=False,
           handletextpad=0.3, columnspacing=1.8)
fig.tight_layout(w_pad=3)
fig.savefig(out / "cdisc-omop-analyses.png", dpi=200, facecolor="white", bbox_inches="tight")
fig.savefig(out / "cdisc-omop-analyses.webp", dpi=200, transparent=True, bbox_inches="tight")
