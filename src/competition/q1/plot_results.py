"""Generate figures and a short report from the first-question baseline outputs."""

import argparse
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mcm-matplotlib-cache")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import pandas as pd


ROOT = Path(__file__).resolve().parents[3]
COLORS = {"is_mc": "#3676b6", "bayes": "#de8249"}
LABELS = {"is_mc": "IS-MC", "bayes": "约束贝叶斯"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=ROOT / "outputs/q1")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/coding-report/q1/results")
    parser.add_argument("--season", type=int, default=27)
    parser.add_argument("--week", type=int, default=6)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    fonts = {f.name for f in font_manager.fontManager.ttflist}
    for name in ["Arial Unicode MS", "Noto Sans CJK SC", "Microsoft YaHei", "SimHei"]:
        if name in fonts:
            plt.rcParams["font.family"] = name
            break
    plt.rcParams.update({"axes.unicode_minus": False, "figure.dpi": 150})
    votes = pd.read_csv(args.input / "vote_shares.csv")
    audit = pd.read_csv(args.input / "week_diagnostics.csv")
    eligible = votes[(votes.is_mc_status == "conditioned") & (votes.bayes_status == "conditioned")].copy()
    example = eligible[(eligible.season == args.season) & (eligible.week == args.week)].sort_values("bayes_share")
    if example.empty:
        raise SystemExit("所选赛季周次没有两个模型都已约束的结果")

    fig, ax = plt.subplots(figsize=(11, 4.6))
    for status, label, color in [("conditioned", "淘汰约束", "#3676b6"), ("prior_only", "仅先验", "#efb962"), ("no_vote", "无投票", "#b3bbc5"), ("low_ess", "有效样本少", "#cc5860"), ("no_support", "无可行样本", "#703c60")]:
        rows = audit[audit.bayes_status == status]
        ax.scatter(rows.week, rows.season, s=20, c=color, label=f"{label} {len(rows)}", marker="s")
    ax.set(xlabel="投票周", ylabel="赛季", title="各赛季各周的贝叶斯估计状态")
    ax.set_xticks(range(1, 12))
    ax.set_yticks(range(1, 35, 2))
    ax.legend(ncol=3, frameon=False, loc="upper center", bbox_to_anchor=(.5, -0.16))
    ax.grid(alpha=.15)
    fig.tight_layout()
    fig.savefig(args.output / "01-coverage.png", bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(12, max(4, len(example) * .45)), sharey=True)
    positions = range(len(example))
    xmax = max(55, example[["is_mc_p975", "bayes_p975"]].max().max() * 108)
    for ax, model in zip(axes, ["is_mc", "bayes"]):
        mean = example[model + "_share"] * 100
        low = example[model + "_p025"] * 100
        high = example[model + "_p975"] * 100
        ax.hlines(positions, low, high, color=COLORS[model], linewidth=3, alpha=.65)
        ax.scatter(mean, positions, color=COLORS[model], zorder=3)
        ax.set_title(LABELS[model])
        ax.set_xlabel("估计观众票占比（%）")
        ax.set_xlim(0, xmax)
        ax.grid(axis="x", alpha=.2)
    axes[0].set_yticks(list(positions), example.celebrity_name)
    fig.suptitle(f"第 {args.season} 季第 {args.week} 周 · 两种模型的估计及 95% 区间")
    fig.tight_layout()
    fig.savefig(args.output / "02-example-intervals.png", bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    widths = []
    for m in ["is_mc", "bayes"]:
        widths.append((eligible[m + "_p975"] - eligible[m + "_p025"]) * 100)
    ax.boxplot(widths, tick_labels=[LABELS[m] for m in ["is_mc", "bayes"]], showfliers=False)
    for i, vals in enumerate(widths, 1):
        ax.scatter(i, vals.mean(), c=COLORS[list(LABELS)[i - 1]], s=45, zorder=3)
        ax.annotate(f"均值 {vals.mean():.1f} 个百分点", (i, vals.mean()), xytext=(10, 3), textcoords="offset points", fontsize=9)
    ax.set(ylabel="95% 区间宽度（百分点）", title=f"两种模型的估计区间宽度分布（{len(eligible)} 条选手周记录）")
    ax.grid(axis="y", alpha=.2)
    fig.tight_layout()
    fig.savefig(args.output / "03-interval-widths.png", bbox_inches="tight")
    plt.close(fig)

    certainty_section = ""
    if {"is_mc_certainty", "bayes_certainty"} <= set(eligible.columns):
        fig, ax = plt.subplots(figsize=(8, 4.8))
        for model, linestyle in [("is_mc", "-"), ("bayes", "--")]:
            values = eligible[model + "_certainty"].dropna().sort_values()
            cumulative_pct = [100 * i / len(values) for i in range(1, len(values) + 1)]
            ax.step([0, *values, 1], [0, *cumulative_pct, 100], where="post",
                    color=COLORS[model], linestyle=linestyle, linewidth=2.2,
                    label=f"{LABELS[model]}（均值 {values.mean():.3f}）")
        ax.set(xlim=(0, 1), ylim=(0, 100), xlabel="基于香农熵的确定性",
               ylabel="累计记录占比（%）",
               title=f"两种模型的确定性分布（{len(eligible)} 条选手周记录）")
        ax.legend(loc="lower right", frameon=False)
        ax.grid(alpha=.2)
        fig.tight_layout()
        fig.savefig(args.output / "04-entropy-certainty.png", bbox_inches="tight")
        plt.close(fig)
        certainty_section = (
            "## 香农熵确定性\n\n"
            "![香农熵确定性的累计分布](04-entropy-certainty.png)\n\n"
            "纵轴表示确定性不高于横轴值的选手周记录比例。"
            "计算方法和逐周复查结果见[一致性与确定性报告](evaluation.md)。\n\n"
        )

    lines = [f"| {row.celebrity_name} | {row.is_mc_share:.1%} | {row.bayes_share:.1%} | {row.bayes_p025:.1%}–{row.bayes_p975:.1%} |" for row in example.sort_values("bayes_share", ascending=False).itertuples()]
    conditioned = (audit.bayes_status == "conditioned").sum()
    prior = (audit.bayes_status == "prior_only").sum()
    no_vote = (audit.bayes_status == "no_vote").sum()
    (args.output / "README.md").write_text(f"""# 第一问 Baseline 结果

基于 [vote_shares.csv](../../../../outputs/q1/vote_shares.csv) 和 [week_diagnostics.csv](../../../../outputs/q1/week_diagnostics.csv) 的现有计算结果。运行设置为每周每个模型初始抽样 10 万次。图中仅展示观众票占比估计，真实投票未公开。

## 各赛季哪些周有淘汰约束

![各赛季每周估计状态](01-coverage.png)

共 {len(audit)} 个投票周。{conditioned} 周使用了淘汰约束，{prior} 周只有先验，{no_vote} 周未投票。仅先验意味着没有根据该周淘汰结果区分选手人气。

## 第 {args.season} 季第 {args.week} 周示例

![示例投票估计及区间](02-example-intervals.png)

点表示估计均值，横线表示模型给出的 95% 区间。这里选择第 {args.season} 季第 {args.week} 周，方便观察第 27 季选手，完整结果请看 CSV。

| 选手 | IS-MC 均值 | 贝叶斯均值 | 贝叶斯 95% 区间 |
|---|---:|---:|---:|
{chr(10).join(lines)}

两种模型采用不同的先验和救人假设。区间宽且重叠时，不能仅凭均值断定谁的真实票更多。

## 不确定性有多大

![两个模型区间宽度](03-interval-widths.png)

只统计两个模型均有淘汰约束的 {len(eligible)} 条选手周记录。IS-MC 和贝叶斯的平均区间宽度分别为 {widths[0].mean():.1f} 和 {widths[1].mean():.1f} 个百分点。图中的箱体表示中间一半记录，横线表示中位数，点表示平均值。区间更窄不自动意味着更准确。

两种模型在 {conditioned} 个约束周的均值代回规则后都符合记录的淘汰条件。淘汰结果本身参与了估计，因此这不是独立预测准确率。多轮淘汰、投票窗口不明等场次目前多以先验单列，规则假设与详情见[模型说明](../README.md)。

{certainty_section}## 重新生成

```bash
python src/competition/q1/plot_results.py
```

可用 `--season 27 --week 6` 选择其他双方均有约束的周次。安装依赖请参阅模型说明。为了显示中文，环境需要安装 Arial Unicode MS、Noto Sans CJK SC、微软雅黑或黑体之一。
""", encoding="utf-8")
    print(f"图表和报告已生成到 {args.output}")


if __name__ == "__main__":
    main()
