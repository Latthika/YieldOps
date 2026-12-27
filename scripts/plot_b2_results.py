"""Render B2 figures from the checked-in aggregate data (requires Matplotlib)."""

import json
from pathlib import Path


def save_svg(figure, path):
    figure.savefig(path, metadata={"Date": None})
    svg = path.read_text(encoding="utf-8")
    path.write_text(
        "\n".join(line.rstrip() for line in svg.splitlines()) + "\n", encoding="utf-8"
    )


def main():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter, StrMethodFormatter

    docs = Path(__file__).resolve().parents[1] / "docs"
    data = json.loads((docs / "b2-aggregates.json").read_bytes())
    primary = data["primary"]
    figures = docs / "figures"
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "svg.fonttype": "none",
            "svg.hashsalt": "yieldops-b2",
        }
    )

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.1), layout="constrained")
    caps = (1, 5, 10, 20, 40, 70, "all")
    for ax, metric, title in zip(
        axes, ("accuracy", "macro_f1"), ("Accuracy", "Macro-F1"), strict=True
    ):
        for df, color in ((2, "#155d8a"), (1, "#ad4a19")):
            groups = [data["curve"][f"{cap}-df{df}"] for cap in caps]
            x = [group["training_count"]["mean"] for group in groups]
            center = [group[metric]["mean"] for group in groups]
            ax.plot(
                x, center, "o-", color=color, label=f"Logistic regression, min_df={df}"
            )
            ax.fill_between(
                x,
                [g[metric]["min"] for g in groups],
                [g[metric]["max"] for g in groups],
                color=color,
                alpha=0.15,
            )
        ax.axhline(
            primary["claude"][metric],
            color="#39444d",
            ls="--",
            label="Claude Haiku 4.5 zero-shot",
        )
        ax.set(
            xscale="log",
            ylim=(0.1, 0.97),
            title=title,
            xlabel="Labeled training examples (log scale)",
        )
        ax.set_xticks([77, 385, 1540, 3061, 8030])
        ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
        ax.yaxis.set_major_formatter(PercentFormatter(1.0))
        ax.grid(axis="y", alpha=0.25)
    axes[0].legend(loc="upper left", fontsize=8, frameon=False)
    fig.suptitle("BANKING77 held-out learning curves  |  2,995 examples")
    fig.supxlabel(
        "Shading shows the minimum to maximum over five fixed seeds. Full fits use one run.",
        fontsize=9,
    )
    save_svg(fig, figures / "b2-learning-curve.svg")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.5, 3.3), layout="constrained")
    for y, metric, label, color in (
        (1, "accuracy", "Accuracy", "#155d8a"),
        (0, "macro_f1", "Macro-F1 × 100", "#ad4a19"),
    ):
        point = primary[f"{metric}_difference_pp"]
        lower, upper = primary[f"{metric}_interval_pp"]
        ax.errorbar(
            point,
            y,
            xerr=[[point - lower], [upper - point]],
            fmt="o",
            capsize=5,
            color=color,
        )
        ax.text(
            upper + 0.22, y, f"{point:+.2f} [{lower:+.2f}, {upper:+.2f}]", va="center"
        )
    ax.axvline(0, color="#39444d", ls="--", lw=1)
    ax.axvline(-2, color="#7d838a", ls=":", lw=1)
    ax.set(
        yticks=[1, 0],
        yticklabels=["Accuracy", "Macro-F1 × 100"],
        ylim=(-0.55, 1.55),
        xlim=(-3, 18),
        xlabel="Logistic regression minus Claude (points)",
        title="Primary models  |  Paired differences with 95% bootstrap intervals",
    )
    save_svg(fig, figures / "b2-primary-comparison.svg")
    plt.close(fig)


if __name__ == "__main__":
    main()
