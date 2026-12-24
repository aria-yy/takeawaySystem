"""生成调度策略实测对比图（供报告与演示使用）。

用法：python -m scripts.gen_benchmark_chart --out ../docs/benchmark-chart.png
数据：与 benchmark_dispatch 同口径（24 单 × 5 骑手 × 8 种子，深圳福田真实路网）。
"""
import argparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from scripts.benchmark_dispatch import run_benchmark

# 分类色板（dataviz 校验通过）：规则=蓝 / 贪心=橙 / GA=青
COLORS = {"rules": "#257de0", "greedy": "#f47230", "ga": "#00b894"}
LABELS = {"rules": "规则保底", "greedy": "贪心基线", "ga": "遗传算法 GA"}
ORDER = ["rules", "greedy", "ga"]

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=8)
    parser.add_argument("--orders", type=int, default=24)
    parser.add_argument("--riders", type=int, default=5)
    parser.add_argument("--out", default="../docs/benchmark-chart.png")
    args = parser.parse_args()

    summary = {row["strategy"]: row for row in run_benchmark(
        seeds=args.seeds, order_count=args.orders,
        rider_count=args.riders, ga_generations=80,
    )}

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Hiragino Sans GB", "Arial Unicode MS"]
    plt.rcParams["axes.unicode_minus"] = False

    panels = [
        ("平均超时单数", "avg_overtime", "{:.2f}"),
        ("批次完成跨度（分钟）", "avg_total_minutes", "{:.1f}"),
        ("平均每单配送时长（分钟）", "avg_per_order_minutes", "{:.1f}"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.2))
    fig.suptitle(
        f"调度策略实测对比（{args.orders} 单 × {args.riders} 骑手 × {args.seeds} 种子，深圳福田真实路网）",
        fontsize=14, fontweight="bold", y=1.02,
    )
    for ax, (title, key, fmt) in zip(axes, panels):
        values = [summary[s][key] for s in ORDER]
        bars = ax.barh(
            [LABELS[s] for s in ORDER][::-1],
            values[::-1],
            color=[COLORS[s] for s in ORDER][::-1],
            height=0.55,
        )
        for bar, v in zip(bars, values[::-1]):
            ax.text(bar.get_width() * 1.02, bar.get_y() + bar.get_height() / 2,
                    fmt.format(v), va="center", fontsize=11, color="#191919")
        ax.set_title(title, fontsize=12)
        ax.set_xlim(0, max(values) * 1.22)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=11)
        ax.grid(axis="x", alpha=0.25)
    fig.text(0.01, -0.04,
             "口径：超时 = 送达晚于承诺时限；批次完成跨度 = 模拟开始到最后一个骑手完成最后一单（makespan）；"
             "每单配送时长 = 各单送达时刻均值（含出餐等待）",
             fontsize=9, color="#666666")
    fig.tight_layout()
    fig.savefig(args.out, dpi=150, bbox_inches="tight", facecolor="white")
    print(f"已生成 {args.out}")

if __name__ == "__main__":
    main()
