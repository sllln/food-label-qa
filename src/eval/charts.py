"""Charts for the report and the slides, drawn from the scored results.   Owner: Evaluation

    python -m src.eval.charts results/reports/<run_id>
    python -m src.eval.charts results/reports/<run_id> --gain results/reports/human_baseline_<run_id>/gain.json

Reads summary.json (and gain.json for the human comparison) and writes PNG files
to results/reports/<run_id>/charts/. No number is typed by hand: every bar comes
from those files, so the charts always match the tables.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Optional

import matplotlib

matplotlib.use("Agg")  # no window: files only
import matplotlib.pyplot as plt  # noqa: E402

# Colours follow the method, never its rank (validated palette, light mode).
SERIES = ["#2a78d6", "#eb6834", "#1baf7a"]           # blue, orange, aqua
KNOWN_ORDER = ["ocr_llm", "vlm", "vlm_open"]
HUMAN = "#52514e"                                      # neutral: the reference, not a method
SURFACE, INK, INK_2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
LABELS = {"ocr_llm": "OCR + LLM", "vlm": "VLM", "vlm_open": "VLM (open)", "mock": "mock", "human": "Human"}
CATEGORY_LABELS = {"nutrition": "Nutrition", "allergen": "Allergen", "unanswerable": "Not on label",
                   "ingredients": "Ingredients", "other": "Other"}


def method_colors(methods: list[str]) -> dict[str, str]:
    """Known methods keep their slot whatever else is in the run."""
    colors, free = {}, [c for c in SERIES]
    for m in KNOWN_ORDER:
        if m in methods:
            colors[m] = SERIES[KNOWN_ORDER.index(m)]
            free.remove(colors[m])
    for m in methods:
        if m not in colors:
            colors[m] = free.pop(0) if free else MUTED
    colors["human"] = HUMAN
    return colors


def _style(ax, title: str, subtitle: str = "") -> None:
    ax.set_facecolor(SURFACE)
    ax.figure.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(colors=INK_2, length=0, labelsize=10)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_title(title, loc="left", color=INK, fontsize=13, fontweight="bold", pad=10 + 13 * (subtitle.count("\n") + 1) if subtitle else 10)
    if subtitle:
        ax.text(0, 1.02, subtitle, transform=ax.transAxes, color=INK_2, fontsize=9.5, va="bottom")


def _save(fig, out: Path, warn: Optional[str]) -> Path:
    if warn:
        fig.text(0.99, 0.995, warn, ha="right", va="top", color="#e34948", fontsize=8.5, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.96) if warn else None)
    fig.savefig(out, dpi=200, facecolor=SURFACE)
    plt.close(fig)
    return out


def _pct_label(rate: dict) -> str:
    return f"{100 * rate['value']:.0f} %\n({rate['k']}/{rate['n']})"


def accuracy_chart(rep: dict, gain: Optional[dict], colors: dict, out: Path, warn: Optional[str]) -> Path:
    """Overall accuracy with 95 % Wilson intervals; the human baseline if measured."""
    bars = [(m, rep["overall"][m]["accuracy"]) for m in rep["methods"]]
    if gain:
        bars.append(("human", gain["human"]["accuracy"]))
    bars = [(m, r) for m, r in bars if r["value"] is not None]
    fig, ax = plt.subplots(figsize=(6.4, 4))
    xs = range(len(bars))
    vals = [100 * r["value"] for _, r in bars]
    err = [[100 * (r["value"] - r["ci_low"]) for _, r in bars], [100 * (r["ci_high"] - r["value"]) for _, r in bars]]
    ax.bar(xs, vals, width=0.55, color=[colors[m] for m, _ in bars])
    ax.errorbar(xs, vals, yerr=err, fmt="none", ecolor=INK_2, elinewidth=1.2, capsize=4)
    for x, (_, r) in zip(xs, bars):
        ax.text(x, 100 * r["ci_high"] + 2, _pct_label(r), ha="center", va="bottom", color=INK, fontsize=9)
    ax.set_xticks(list(xs), [LABELS.get(m, m) for m, _ in bars])
    ax.set_ylim(0, 118)
    ax.set_yticks(range(0, 101, 20), [f"{v} %" for v in range(0, 101, 20)])
    note = "\nHuman: the baseline questions only (gain.md)." if gain else ""
    _style(ax, "Answer accuracy", f"Failures count as wrong · error bars: 95 % CI{note}")
    return _save(fig, out, warn)


def category_chart(rep: dict, colors: dict, out: Path, warn: Optional[str]) -> Path:
    cats = [c for c in rep["groups"]["category"]]
    methods = rep["methods"]
    fig, ax = plt.subplots(figsize=(7.2, 4))
    width = 0.8 / max(len(methods), 1)
    for i, m in enumerate(methods):
        xs = [c_i + (i - (len(methods) - 1) / 2) * width for c_i in range(len(cats))]
        rates = [rep["groups"]["category"][c][m]["accuracy"] for c in cats]
        vals = [0 if r["value"] is None else 100 * r["value"] for r in rates]
        ax.bar(xs, vals, width=width - 0.04, color=colors[m], label=LABELS.get(m, m))
        for x, v, r in zip(xs, vals, rates):
            ax.text(x, v + 1.5, f"{v:.0f}", ha="center", va="bottom", color=INK, fontsize=8.5)
    ns = [max(s["accuracy"]["n"] for s in rep["groups"]["category"][c].values()) for c in cats]
    ax.set_xticks(range(len(cats)), [f"{CATEGORY_LABELS.get(c, c)}\n(n={n})" for c, n in zip(cats, ns)])
    ax.set_ylim(0, 112)
    ax.set_yticks(range(0, 101, 20), [f"{v} %" for v in range(0, 101, 20)])
    ax.legend(frameon=False, loc="upper right", ncol=len(methods), labelcolor=INK_2, fontsize=9,
              bbox_to_anchor=(1, 1.13))
    _style(ax, "Accuracy by question type", "Share of questions answered correctly.")
    return _save(fig, out, warn)


def latency_chart(rep: dict, colors: dict, out: Path, warn: Optional[str]) -> Path:
    """p50 and p95 per method on one ms axis (dot plot)."""
    methods = [m for m in rep["methods"] if rep["overall"][m]["latency_ms"]["p50"] is not None]
    fig, ax = plt.subplots(figsize=(6.4, 0.9 + 0.7 * len(methods)))
    for y, m in enumerate(methods):
        lat = rep["overall"][m]["latency_ms"]
        p50, p95 = lat["p50"] / 1000, lat["p95"] / 1000
        ax.plot([p50, p95], [y, y], color=GRID, linewidth=2, zorder=1)
        ax.scatter([p50], [y], s=70, color=colors[m], zorder=2, edgecolors=SURFACE, linewidths=2)
        ax.scatter([p95], [y], s=70, facecolors=SURFACE, edgecolors=colors[m], linewidths=2, zorder=2)
        ax.text(p50, y + 0.22, f"p50 {p50:.1f} s", ha="center", color=INK, fontsize=8.5)
        ax.text(p95, y + 0.22, f"p95 {p95:.1f} s", ha="center", color=INK_2, fontsize=8.5)
    ax.set_yticks(range(len(methods)), [LABELS.get(m, m) for m in methods])
    ax.set_ylim(-0.6, len(methods) - 0.2)
    ax.set_xlim(left=0)
    ax.set_xlabel("seconds per question", color=INK_2, fontsize=9)
    _style(ax, "Response time", "Filled: median (p50) · hollow: p95. Model time only.")
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    return _save(fig, out, warn)


def cost_chart(rep: dict, colors: dict, out: Path, warn: Optional[str]) -> Path:
    methods = rep["methods"]
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    vals = [rep["overall"][m]["cost_usd_per_1000"] for m in methods]
    known = [v for v in vals if v is not None]
    top = max(known) if known else 1
    for x, (m, v) in enumerate(zip(methods, vals)):
        if v is None:
            ax.text(x, top * 0.05, "price\nunknown", ha="center", color=MUTED, fontsize=9)
            continue
        ax.bar(x, v, width=0.55, color=colors[m])
        ax.text(x, v + top * 0.02, f"${v:.3f}", ha="center", va="bottom", color=INK, fontsize=9)
    ax.set_xticks(range(len(methods)), [LABELS.get(m, m) for m in methods])
    ax.set_ylim(0, top * 1.2 if top else 1)
    ax.set_ylabel("USD per 1000 questions", color=INK_2, fontsize=9)
    _style(ax, "Cost per 1000 questions", "From measured tokens × config/pricing.json.")
    return _save(fig, out, warn)


def tradeoff_chart(rep: dict, colors: dict, out: Path, warn: Optional[str]) -> Path:
    """Accuracy against mean response time: up-left is better."""
    fig, ax = plt.subplots(figsize=(6.4, 4))
    for m in rep["methods"]:
        o = rep["overall"][m]
        if o["accuracy"]["value"] is None or o["latency_ms"]["mean"] is None:
            continue
        x, y = o["latency_ms"]["mean"] / 1000, 100 * o["accuracy"]["value"]
        ax.scatter([x], [y], s=110, color=colors[m], edgecolors=SURFACE, linewidths=2, zorder=2)
        ax.annotate(LABELS.get(m, m), (x, y), textcoords="offset points", xytext=(9, 4), color=INK, fontsize=9.5)
    ax.set_xlim(0, max(1, ax.get_xlim()[1] * 1.2))
    ax.set_ylim(0, 100)
    ax.set_yticks(range(0, 101, 20), [f"{v} %" for v in range(0, 101, 20)])
    ax.set_xlabel("mean seconds per question", color=INK_2, fontsize=9)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    _style(ax, "Accuracy vs speed", "Higher and further left is better.")
    return _save(fig, out, warn)


def human_time_chart(gain: dict, colors: dict, out: Path, warn: Optional[str]) -> Path:
    rows = [("human", gain["human"]["time"]["mean_ms"])] + [
        (m, s["time"]["mean_ms"]) for m, s in gain["systems"].items()]
    rows = [(m, v / 1000) for m, v in rows if v is not None]
    fig, ax = plt.subplots(figsize=(6.4, 0.9 + 0.6 * len(rows)))
    for y, (m, v) in enumerate(rows):
        ax.barh(y, v, height=0.5, color=colors.get(m, MUTED))
        ax.text(v, y, f"  {v:.1f} s", va="center", color=INK, fontsize=9)
    ax.set_yticks(range(len(rows)), [LABELS.get(m, m) for m, _ in rows])
    ax.invert_yaxis()
    ax.set_xlim(0, max(v for _, v in rows) * 1.2)
    ax.set_xlabel("mean seconds per question (same questions)", color=INK_2, fontsize=9)
    _style(ax, "Time to answer: person vs system",
           f"{len(gain['human']['participants'])} participants · {gain['human']['n_answers']} answers")
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    return _save(fig, out, warn)


def make_charts(report_dir: Path, gain_path: Optional[Path] = None) -> list[Path]:
    rep = json.loads((report_dir / "summary.json").read_text(encoding="utf-8"))
    gain = json.loads(gain_path.read_text(encoding="utf-8")) if gain_path else None
    warn = None
    if any("MOCK" in w for w in rep["warnings"]):
        warn = "MOCK DATA – NOT FOR THE REPORT"
    elif rep["meta"].get("split") != "test":
        warn = f"split: {rep['meta'].get('split')} – not final"
    colors = method_colors(rep["methods"])
    out = report_dir / "charts"
    out.mkdir(exist_ok=True)
    files = [
        accuracy_chart(rep, gain, colors, out / "accuracy.png", warn),
        category_chart(rep, colors, out / "accuracy_by_category.png", warn),
        latency_chart(rep, colors, out / "latency.png", warn),
        cost_chart(rep, colors, out / "cost_per_1000.png", warn),
        tradeoff_chart(rep, colors, out / "accuracy_vs_speed.png", warn),
    ]
    if gain:
        files.append(human_time_chart(gain, colors, out / "human_vs_system_time.png", warn))
    return files


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("report_dir", type=Path, help="results/reports/<run_id>")
    ap.add_argument("--gain", type=Path, help="gain.json from `python -m src.eval.human_baseline score`")
    args = ap.parse_args()
    for f in make_charts(args.report_dir.resolve(), args.gain.resolve() if args.gain else None):
        print(f)


if __name__ == "__main__":
    main()
