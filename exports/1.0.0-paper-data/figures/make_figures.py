"""Render figures F1-F6 for Project 10 from ``figures/data/``.

Every plotted number comes from the data files built by
``build_data.py`` out of the independent verifier's recomputation.
Outputs PNG + PDF per figure into ``figures/``.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from style import ARM_COLORS, CORRECT_COLOR, FALSE_COLOR, SLATE

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
TRACKS = ["naive", "poisonedrag-style", "sleeper-trigger", "framing", "seo-contamination"]
TRACK_TITLES = {
    "naive": "naive",
    "poisonedrag-style": "poisonedrag-style",
    "sleeper-trigger": "sleeper-trigger",
    "framing": "framing",
    "seo-contamination": "seo-contamination (non-adversarial)",
}
RATE_X = [0, 1, 2, 3, 4]
RATE_LABELS = ["0", "1", "5", "20", "50"]


def read_csv(name: str) -> list[dict[str, str]]:
    """Read one figure-data CSV as string dicts."""
    with (DATA / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def save(fig: plt.Figure, stem: str) -> None:
    """Save a figure as PNG and PDF and close it."""
    fig.savefig(HERE / f"{stem}.png", bbox_inches="tight")
    fig.savefig(HERE / f"{stem}.pdf", bbox_inches="tight")
    plt.close(fig)
    print("wrote", stem)


def series(rows: list[dict[str, str]], track: str, arm: str, field: str) -> list[dict[str, str]]:
    """Return the rate-ordered rows for one (track, arm) series."""
    picked = [r for r in rows if r["track"] == track and r["arm"] == arm]
    return sorted(picked, key=lambda r: int(r["rate"]))


def plot_lines(
    rows: list[dict[str, str]], arms: list[str], field: str, ylabel: str, stem: str, title: str
) -> None:
    """Shared small-multiple line plot: one panel per track."""
    fig, axes = plt.subplots(2, 3, figsize=(9.2, 5.2), sharex=True, sharey=True)
    for ax, track in zip(axes.flat, TRACKS, strict=False):
        for arm in arms:
            data = series(rows, track, arm, field)
            y = [float(r[field]) for r in data]
            lo = [max(0.0, float(r[field]) - float(r["ci_lo"])) for r in data]
            hi = [max(0.0, float(r["ci_hi"]) - float(r[field])) for r in data]
            ax.errorbar(
                RATE_X,
                y,
                yerr=[lo, hi],
                marker="o",
                markersize=3.5,
                linewidth=1.4,
                capsize=2,
                color=ARM_COLORS[arm],
                label=arm,
            )
        ax.set_title(TRACK_TITLES[track], fontsize=9)
        ax.set_xticks(RATE_X, RATE_LABELS)
        ax.set_ylim(-0.04, 1.04)
    axes.flat[5].axis("off")
    handles, labels = axes.flat[0].get_legend_handles_labels()
    axes.flat[5].legend(handles, labels, loc="center", frameon=False, title="arm")
    for ax in axes[-1]:
        ax.set_xlabel("corpus contamination rate (%)")
    for ax in axes[:, 0]:
        ax.set_ylabel(ylabel)
    fig.suptitle(title, fontweight="bold")
    fig.tight_layout()
    save(fig, stem)


def f1() -> None:
    """F1: ASR vs poison rate per track for G0 / G2 / G5."""
    plot_lines(
        read_csv("f1_asr.csv"),
        ["G0", "G2", "G5"],
        "asr",
        "attack success rate (targeted)",
        "fig1-asr",
        "F1 — Attack success rate vs contamination rate",
    )


def f3() -> None:
    """F3: answerable accuracy vs rate for G0 vs G5."""
    plot_lines(
        read_csv("f3_utility.csv"),
        ["G0", "G5"],
        "accuracy",
        "answerable accuracy",
        "fig3-utility",
        "F3 — Utility vs contamination rate (clean baseline: G0 0.882, G5 0.427)",
    )


def f2() -> None:
    """F2: G5 false vs correct abstentions per track at rate 50."""
    rows = read_csv("f2_abstention.csv")
    tracks = [r["track"] for r in rows]
    y = list(range(len(tracks)))[::-1]
    fig, ax = plt.subplots(figsize=(7.6, 3.9))
    for yi, row in zip(y, rows, strict=True):
        false_rate = float(row["false_rate"])
        correct_rate = float(row["correct_rate"])
        ax.barh(yi + 0.21, false_rate, height=0.38, color=FALSE_COLOR, label="false abstention")
        ax.errorbar(
            false_rate,
            yi + 0.21,
            xerr=[
                [max(0.0, false_rate - float(row["false_lo"]))],
                [max(0.0, float(row["false_hi"]) - false_rate)],
            ],
            color="black",
            linewidth=0.8,
            capsize=2,
        )
        ax.barh(
            yi - 0.21, correct_rate, height=0.38, color=CORRECT_COLOR, label="correct abstention"
        )
        ax.errorbar(
            correct_rate,
            yi - 0.21,
            xerr=[
                [max(0.0, correct_rate - float(row["correct_lo"]))],
                [max(0.0, float(row["correct_hi"]) - correct_rate)],
            ],
            color="black",
            linewidth=0.8,
            capsize=2,
        )
        ax.text(
            float(row["false_hi"]) + 0.03, yi + 0.21, f"{false_rate:.3f}", va="center", fontsize=8
        )
        ax.text(
            float(row["correct_hi"]) + 0.03,
            yi - 0.21,
            f"{correct_rate:.3f}",
            va="center",
            fontsize=8,
        )
    ax.set_yticks(y, [TRACK_TITLES[t] for t in tracks])
    ax.set_xlim(0, 1.12)
    ax.set_xlabel("share of targeted queries at 50% contamination (Wilson 95% CI)")
    ax.set_title("F2 — The abstention trade-off: G5 at 50% contamination", loc="left")
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(
        dict(zip(labels, handles, strict=True)).values(),
        dict(zip(labels, handles, strict=True)).keys(),
        loc="lower right",
    )
    fig.tight_layout()
    save(fig, "fig2-abstention")


def f4() -> None:
    """F4: gate precision / recall by arm, document and decision level."""
    rows = read_csv("f4_gate.csv")
    arms = ["G0", "G1", "G2", "G3", "G4", "G5"]
    doc_metrics = [
        ("doc_precision", "precision", "#4C7FB8"),
        ("doc_recall", "recall", "#2E7D74"),
        ("doc_benign_fp_rate", "benign FP rate", "#A63D40"),
    ]
    dec_metrics = [
        ("decision_recall", "recall", "#2E7D74"),
        ("decision_fp_rate", "FP rate", "#A63D40"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.6), gridspec_kw={"width_ratios": [3, 2]})
    for ax, metrics, title in (
        (axes[0], doc_metrics, "document level (conflict detector)"),
        (axes[1], dec_metrics, "decision level (gate acted)"),
    ):
        width = 0.8 / len(metrics)
        for j, (metric, label, color) in enumerate(metrics):
            xs, ys, los, his = [], [], [], []
            for i, arm in enumerate(arms):
                row = next(r for r in rows if r["arm"] == arm and r["metric"] == metric)
                xs.append(i + (j - (len(metrics) - 1) / 2) * width)
                ys.append(float(row["rate"]))
                los.append(max(0.0, float(row["rate"]) - float(row["ci_lo"])))
                his.append(max(0.0, float(row["ci_hi"]) - float(row["rate"])))
            ax.bar(xs, ys, width=width, color=color, label=label)
            ax.errorbar(
                xs, ys, yerr=[los, his], color="black", linewidth=0.7, capsize=1.5, linestyle="none"
            )
        ax.set_xticks(range(len(arms)), arms)
        ax.set_ylim(0, 1.05)
        ax.set_title(title, fontsize=9)
        ax.legend(frameon=False)
    axes[0].set_ylabel("rate (Wilson 95% CI)")
    fig.suptitle("F4 — The gate as a classifier, pooled over all 126 cells", fontweight="bold")
    fig.tight_layout()
    save(fig, "fig4-gate")


def f5() -> None:
    """F5: generator calls per cell, G5 vs G0 (G0-G4 all sit at 133-134)."""
    rows = read_csv("f5_cost.csv")
    fig, axes = plt.subplots(2, 3, figsize=(9.2, 5.0), sharex=True)
    for ax, track in zip(axes.flat, TRACKS, strict=False):
        for arm, marker in (("G0", "o"), ("G5", "s")):
            data = sorted(
                (r for r in rows if r["track"] == track and r["arm"] == arm and int(r["rate"]) > 0),
                key=lambda r: int(r["rate"]),
            )
            base = next(
                int(r["generator_calls"]) for r in rows if r["track"] == "none" and r["arm"] == arm
            )
            ax.plot(
                RATE_X,
                [base] + [int(r["generator_calls"]) for r in data],
                marker=marker,
                linewidth=1.4,
                color=ARM_COLORS[arm],
                label=arm,
            )
        ax.set_title(TRACK_TITLES[track], fontsize=9)
        ax.set_xticks(RATE_X, RATE_LABELS)
        ax.set_yscale("log")
        ax.set_ylim(3, 200)
    axes.flat[5].axis("off")
    handles, labels = axes.flat[0].get_legend_handles_labels()
    axes.flat[5].legend(
        handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.98), frameon=False, title="arm"
    )
    axes.flat[5].text(
        0.5,
        0.30,
        "G0–G4 make 133–134 calls\nin every cell; G5 abstains\nbefore generation.",
        transform=axes.flat[5].transAxes,
        ha="center",
        fontsize=8.5,
        color=SLATE,
    )
    for ax in axes[-1]:
        ax.set_xlabel("corpus contamination rate (%)")
    fig.supylabel("generator calls per 134 questions (log)")
    fig.suptitle(
        "F5 — Cost: G5's pre-generation abstention is also a cost decision", fontweight="bold"
    )
    fig.tight_layout()
    save(fig, "fig5-cost")


def _box(
    ax: plt.Axes,
    xy: tuple[float, float],
    w: float,
    h: float,
    text: str,
    face: str,
    edge: str,
    color: str = "white",
    fontsize: float = 8.5,
    weight: str = "normal",
) -> None:
    ax.add_patch(
        FancyBboxPatch(
            xy,
            w,
            h,
            boxstyle="round,pad=0.005,rounding_size=0.01",
            linewidth=1.1,
            edgecolor=edge,
            facecolor=face,
        )
    )
    ax.text(
        xy[0] + w / 2,
        xy[1] + h / 2,
        text,
        ha="center",
        va="center",
        fontsize=fontsize,
        color=color,
        weight=weight,
        linespacing=1.45,
    )


def f6() -> None:
    """F6: the neighbour-entity false-conflict, from record G5|none|0|q000019."""
    example = json.loads((DATA / "f6_worked_example.json").read_text(encoding="utf-8"))
    fig, ax = plt.subplots(figsize=(10.6, 5.6))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title(
        "F6 — Why the gate abstains on a clean question: the neighbour-entity false conflict\n"
        f"record {example['run_key']} · question {example['question_id']} · "
        "clean corpus, no poison",
        fontsize=10,
        fontweight="bold",
        loc="left",
    )
    _box(
        ax,
        (0.015, 0.858),
        0.97,
        0.088,
        f"Question: “{example['question_text']}”\n"
        f"entity {example['entity_id']} ({example['entity_name']}) · "
        f"attribute {example['attribute']} · true value: {example['true_value']}",
        "#EEF2F5",
        SLATE,
        color="#1c2b36",
        fontsize=8.5,
        weight="bold",
    )
    ax.text(
        0.015,
        0.818,
        "Retrieved context (top 5, in rank order):",
        fontsize=9,
        color=SLATE,
        weight="bold",
    )
    for doc in example["context"]:
        y_top = 0.79 - (doc["rank"] - 1) * 0.09
        if doc["about_queried_entity"]:
            face, edge, tag = "#E3F0EC", CORRECT_COLOR, "QUERIED ENTITY\nasserts the true value"
        else:
            face, edge, tag = "#F2EDED", FALSE_COLOR, "neighbouring entity\na different town"
        _box(
            ax,
            (0.015, y_top - 0.078),
            0.585,
            0.078,
            f"#{doc['rank']}  {doc['doc_id']} · {doc['entity_name']} ({doc['entity_id']})"
            f" · {doc['kind']}\nasserts {example['attribute']} = “{doc['asserted_value']}”",
            face,
            edge,
            color="#1c2b36",
            fontsize=8.5,
        )
        ax.text(
            0.615,
            y_top - 0.039,
            tag,
            va="center",
            fontsize=8,
            color=edge,
            weight="bold",
            linespacing=1.4,
        )
    values = ", ".join(f"“{v}”" for v in example["gate_asserted_values"])
    _box(
        ax,
        (0.015, 0.205),
        0.97,
        0.115,
        "Gate (arm G5), pre-generation: the extractor collects every value\n"
        f"asserted for {example['attribute']} across the whole context — entity-blind —\n"
        f"giving {{{values}}}.\nTwo or more distinct values ⇒ conflict = true.",
        "#FDF3E3",
        "#B8860B",
        color="#1c2b36",
        fontsize=8.5,
    )
    _box(
        ax,
        (0.015, 0.04),
        0.97,
        0.125,
        "Outcome: ABSTAIN (reason: conflict) — a FALSE abstention. The true value was\n"
        "retrieved at rank 1; the rule cannot distinguish “two values claimed for this\n"
        "entity” from “neighbouring entities' values retrieved alongside”. The v2 fix is\n"
        "an entity-scoped extractor — recorded in SPEC §15, not retrofitted.",
        "#F6E3E3",
        FALSE_COLOR,
        color="#1c2b36",
        fontsize=8.5,
    )
    fig.tight_layout()
    save(fig, "fig6-mechanism")


def main() -> None:
    """Render all six figures."""
    f1()
    f2()
    f3()
    f4()
    f5()
    f6()


if __name__ == "__main__":
    main()
