"""Generate the README chart from the committed real report (optional matplotlib)."""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
report = json.loads((ROOT / "benchmarks/v03-real-realistic.json").read_text(encoding="utf-8"))
labels = {
    "word": "Word overlap",
    "char3": "Character trigrams",
    "text_fusion": "Text fusion",
    "semantic": "Qwen embeddings",
    "retrieval_hybrid": "Text + AI fusion",
}
methods = list(labels)
fig, ax = plt.subplots(figsize=(11, 6.2), dpi=170)
fig.patch.set_facecolor("#f8fafc")
ax.set_facecolor("#f8fafc")
y = np.arange(len(methods))
for offset, k, color in [(-.24, 1, "#9aacc4"), (0, 5, "#468bb7"), (.24, 10, "#087f72")]:
    vals = [100 * report["ranking"][m][f"hit_at_{k}"] for m in methods]
    bars = ax.barh(y+offset, vals, height=.21, color=color, label=f"Hit@{k}", zorder=3)
    for bar,v in zip(bars,vals):
        ax.text(v+1.1, bar.get_y()+bar.get_height()/2, f"{v:.2f}".rstrip("0").rstrip(".")+"%",
                va="center", fontsize=9, color="#172b43")
ax.set_yticks(y, [labels[m] for m in methods], fontsize=11)
ax.invert_yaxis()
ax.set_xticks(np.arange(0,101,20), [f"{n}%" for n in range(0,101,20)])
ax.set_xlim(0,111)
ax.grid(axis="x", color="#dbe3ee", linewidth=.7, zorder=0)
for spine in ax.spines.values():
    spine.set_visible(False)
ax.tick_params(axis="both", length=0, pad=8, colors="#334155")
ax.legend(loc="lower left", bbox_to_anchor=(0,1.015), frameon=False, ncol=3, fontsize=10)
fig.text(.06,.94,"Hybrid retrieval gets more relevant candidates",fontsize=20,fontweight="bold",color="#172b43")
fig.text(.06,.882,"Frozen synthetic challenge · 80 answerable queries · 5,000 catalog items",fontsize=11,color="#53657b")
fig.text(.06,.045,"Real local Qwen3 Embedding 0.6B  |  Hit@K = at least one relevant SKU in the first K results",fontsize=9,color="#53657b")
fig.subplots_adjust(left=.23, right=.965, top=.80, bottom=.13)
fig.savefig(ROOT/"docs/assets/retrieval-benchmark.png", facecolor=fig.get_facecolor())
