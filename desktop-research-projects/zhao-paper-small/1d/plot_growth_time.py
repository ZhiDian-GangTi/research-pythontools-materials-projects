"""
1d 生长时间对比图脚本

这个脚本的设计目标是：
1. 所有“后续最常改”的内容都集中放在顶部 CONFIG 里。
2. 代码主体尽量稳定，后续只改参数，不需要频繁改逻辑。
3. 所有关键步骤都写中文注释，方便后续自己维护。
"""

from io import StringIO
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import to_rgba
from matplotlib.ticker import LogFormatterMathtext, LogLocator, NullFormatter


SCRIPT_DIR = Path(__file__).resolve().parent


# ======================================================================
# 配置区：后续改图时优先改这里
# ======================================================================
CONFIG = {
    # 数据文件名。这里不直接写死中文路径，而是通过遍历目录寻找名字为“数据”的文件。
    "data_filename": "数据",
    # 输出图片文件名。
    "output_filename": "growth_time_comparison.png",
    # 输出 SVG 矢量图文件名。
    "output_svg_filename": "growth_time_comparison.svg",
    # “This Work” 对应的时间，单位是小时。
    "this_work_time_h": 4.0,
    # 全图字体设置。
    "font": {
        "family": "serif",
        "serif": ["Times New Roman", "Times", "DejaVu Serif"],
        "math_fontset": "stix",
    },
    # 画布尺寸和输出分辨率。
    "figure": {
        "size": (2.18, 2.30),
        "dpi": 200,
        "save_dpi": 500,
        # 主图四周边距，数值越大，图内内容离边界越远。
        "margins": {"left": 0.22, "right": 0.96, "bottom": 0.19, "top": 0.97},
    },
    # 三根柱子的横坐标位置。
    "bar_positions": [0.0, 1.32, 2.84],
    # 柱宽。
    "bar_width": 0.46,
    # 横坐标标签文字。
    "bar_labels": ["CVT", "Flux", "This Work"],
    # 每根柱子的渐变色：格式是 (上深色, 下浅色)。
    "bar_gradients": [
        ("#4f82e6", "#d8e6ff"),
        ("#4957dc", "#d0d5ff"),
        ("#e2436d", "#ffd1da"),
    ],
    # 每个文献数据点在柱子左右的轻微错开量，避免完全重叠。
    "marker_offsets": {
        "CVT-short": [-0.11, 0.00, 0.11],
        "Flux-short": [-0.15, -0.05, 0.05, 0.15],
    },
    # 每组文献点的符号。
    "marker_symbols": {
        "CVT-short": ["o", "s", "^"],
        "Flux-short": ["D", "v", "P", "X"],
    },
    # 每组文献点的颜色。
    "marker_colors": {
        "CVT-short": ["#2f6fdb", "#4f87ea", "#78a7ff"],
        "Flux-short": ["#5d5fd6", "#7b78de", "#9a74e8", "#bf64f2"],
    },
    # 文献点样式。
    "reference_marker_style": {
        "size": 4.3,
        "alpha": 1.0,
    },
    # “This Work” 红色五角星样式。
    "this_work_marker": {
        "symbol": "*",
        "size": 7.4,
        "color": "#ff1f1f",
    },
    # 误差棒样式。
    "errorbar": {
        "color": "#3f3f3f",
        "line_width": 1.35,
        "cap_size": 4.6,
        "cap_thickness": 1.35,
    },
    # 坐标轴相关设置。
    "axes": {
        "xlim": (-0.86, 3.42),
        "ylim": (1, 1000),
        "ylabel": "Growth Time (hours)",
        "ylabel_size": 9.5,
        "xtick_labelsize": 8.5,
        "ytick_labelsize": 8.0,
        "major_tick_length": 6.5,
        "minor_tick_length": 4.0,
        "major_tick_width": 0.85,
        "minor_tick_width": 0.75,
        "spine_width": 0.85,
        "spine_color": "#666666",
        "major_tick_color": "#555555",
        "minor_tick_color": "#777777",
        "facecolor": "white",
    },
    # 箭头设置，用于强调 This Work。
    "arrow": {
        "xy": (2.85, 4.0 * 1.05),
        "xytext": (2.18, 46),
        "line_width": 0.68,
        "color": "black",
    },
}


def find_data_file(base_dir: Path, target_name: str) -> Path:
    """在当前脚本目录里寻找名为 target_name 的文件。"""
    return next(path for path in base_dir.iterdir() if path.name == target_name)


def load_data(path: Path) -> pd.DataFrame:
    """
    读取原始文本数据。

    这里的数据文件不是 csv，而是“多空格分隔”的纯文本，
    所以用正则分隔读取。
    """
    text = path.read_text(encoding="utf-8")
    return pd.read_csv(StringIO(text), sep=r"\s{2,}", engine="python")


def build_summary(df: pd.DataFrame, this_work_time_h: float) -> pd.DataFrame:
    """
    计算各组平均值和标准差。

    当前逻辑：
    - CVT-short 和 Flux-short 从原始文献数据直接聚合。
    - This Work 直接使用配置区给定的固定值。
    """
    summary = (
        df.groupby("Group")["Total_Time_h"]
        .agg(mean="mean", std="std")
        .reindex(["CVT-short", "Flux-short"])
    )
    summary.loc["This Work"] = {"mean": this_work_time_h, "std": 0.0}
    return summary


def add_gradient_bar(ax: plt.Axes, x_center: float, height: float, width: float, top_color: str, bottom_color: str) -> None:
    """
    绘制单个渐变柱子。

    注意：
    - 这里不是用 ax.bar 画，而是用 imshow 铺一块渐变色区域。
    - 纵轴是对数轴，因此柱子底部从 1 开始，而不是 0。
    """
    top_rgba = np.array(to_rgba(top_color))
    bottom_rgba = np.array(to_rgba(bottom_color))
    gradient = np.linspace(bottom_rgba, top_rgba, 256).reshape(256, 1, 4)
    ax.imshow(
        gradient,
        extent=(x_center - width / 2, x_center + width / 2, 1, height),
        origin="lower",
        aspect="auto",
        interpolation="bicubic",
        zorder=2,
    )


def add_reference_markers(ax: plt.Axes, df: pd.DataFrame, x_positions: dict[str, float]) -> None:
    """
    把每篇文献的原始时间点画到对应柱子附近。

    这样平均值、误差棒和原始点会同时展示：
    - 柱子表示平均值
    - error bar 表示离散度
    - 彩色点表示单篇文献数据
    """
    marker_style = dict(
        linestyle="None",
        markersize=CONFIG["reference_marker_style"]["size"],
        markeredgecolor="none",
        markeredgewidth=0.0,
        alpha=CONFIG["reference_marker_style"]["alpha"],
        zorder=4,
    )

    for group in ["CVT-short", "Flux-short"]:
        times = df.loc[df["Group"] == group, "Total_Time_h"].to_numpy(dtype=float)
        offsets = CONFIG["marker_offsets"][group]
        markers = CONFIG["marker_symbols"][group]
        colors = CONFIG["marker_colors"][group]
        for x_offset, time_value, marker_symbol, marker_color in zip(offsets, times, markers, colors):
            ax.plot(
                x_positions[group] + x_offset,
                time_value,
                marker=marker_symbol,
                markerfacecolor=marker_color,
                **marker_style,
            )

    ax.plot(
        x_positions["This Work"],
        CONFIG["this_work_time_h"],
        linestyle="None",
        marker=CONFIG["this_work_marker"]["symbol"],
        markersize=CONFIG["this_work_marker"]["size"],
        markerfacecolor=CONFIG["this_work_marker"]["color"],
        markeredgecolor="none",
        markeredgewidth=0.0,
        zorder=5,
    )


def apply_global_style() -> None:
    """应用全局字体风格。"""
    plt.rcParams.update(
        {
            "font.family": CONFIG["font"]["family"],
            "font.serif": CONFIG["font"]["serif"],
            "mathtext.fontset": CONFIG["font"]["math_fontset"],
        }
    )


def main() -> None:
    """主函数：负责串起读取数据、计算统计量、绘图和保存。"""
    apply_global_style()

    data_file = find_data_file(SCRIPT_DIR, CONFIG["data_filename"])
    output_file = SCRIPT_DIR / CONFIG["output_filename"]
    output_svg_file = SCRIPT_DIR / CONFIG["output_svg_filename"]

    df = load_data(data_file)
    summary = build_summary(df, CONFIG["this_work_time_h"])

    groups = ["CVT-short", "Flux-short", "This Work"]
    means = summary["mean"].to_numpy(dtype=float)
    stds = summary["std"].fillna(0.0).to_numpy(dtype=float)
    x = np.array(CONFIG["bar_positions"], dtype=float)
    x_positions = dict(zip(groups, x))

    fig, ax = plt.subplots(figsize=CONFIG["figure"]["size"], dpi=CONFIG["figure"]["dpi"])

    # 依次绘制三根渐变柱子。
    for x_center, height, (top_color, bottom_color) in zip(x, means, CONFIG["bar_gradients"]):
        add_gradient_bar(ax, x_center, height, CONFIG["bar_width"], top_color, bottom_color)

    add_reference_markers(ax, df, x_positions)

    # 这里仅对前两个组画 error bar，因为 This Work 当前没有误差范围。
    ax.errorbar(
        x[:2],
        means[:2],
        yerr=stds[:2],
        fmt="none",
        ecolor=CONFIG["errorbar"]["color"],
        elinewidth=CONFIG["errorbar"]["line_width"],
        capsize=CONFIG["errorbar"]["cap_size"],
        capthick=CONFIG["errorbar"]["cap_thickness"],
        zorder=6,
    )

    # 对数坐标的好处是能同时展示 10^0 和 10^2 量级的数据。
    ax.set_yscale("log")
    ax.set_ylim(*CONFIG["axes"]["ylim"])
    ax.set_xlim(*CONFIG["axes"]["xlim"])
    ax.set_ylabel(CONFIG["axes"]["ylabel"], fontsize=CONFIG["axes"]["ylabel_size"])
    ax.set_xticks(x)
    ax.set_xticklabels(CONFIG["bar_labels"], fontsize=CONFIG["axes"]["xtick_labelsize"])

    # 主刻度显示成 10^0、10^1、10^2、10^3 这种论文常见形式。
    ax.yaxis.set_major_locator(LogLocator(base=10, numticks=4))
    ax.yaxis.set_major_formatter(LogFormatterMathtext(base=10))
    ax.yaxis.set_minor_locator(LogLocator(base=10, subs=np.arange(2, 10) * 0.1, numticks=100))
    ax.yaxis.set_minor_formatter(NullFormatter())

    ax.tick_params(
        axis="y",
        which="major",
        direction="in",
        length=CONFIG["axes"]["major_tick_length"],
        width=CONFIG["axes"]["major_tick_width"],
        color=CONFIG["axes"]["major_tick_color"],
        labelsize=CONFIG["axes"]["ytick_labelsize"],
        pad=4,
    )
    ax.tick_params(
        axis="y",
        which="minor",
        direction="in",
        length=CONFIG["axes"]["minor_tick_length"],
        width=CONFIG["axes"]["minor_tick_width"],
        color=CONFIG["axes"]["minor_tick_color"],
    )
    ax.tick_params(axis="x", length=0, pad=1.2)

    for spine in ax.spines.values():
        spine.set_linewidth(CONFIG["axes"]["spine_width"])
        spine.set_color(CONFIG["axes"]["spine_color"])

    ax.grid(False)
    ax.set_facecolor(CONFIG["axes"]["facecolor"])

    # 斜箭头用于强调 This Work 的低时间优势。
    ax.annotate(
        "",
        xy=CONFIG["arrow"]["xy"],
        xytext=CONFIG["arrow"]["xytext"],
        arrowprops={"arrowstyle": "->", "lw": CONFIG["arrow"]["line_width"], "color": CONFIG["arrow"]["color"]},
        annotation_clip=False,
        zorder=3,
    )

    fig.subplots_adjust(**CONFIG["figure"]["margins"])
    fig.savefig(output_file, dpi=CONFIG["figure"]["save_dpi"], bbox_inches="tight", facecolor="white")
    # SVG 是矢量图，适合后续在 AI / Inkscape 里继续编辑。
    fig.savefig(output_svg_file, bbox_inches="tight", facecolor="white")


if __name__ == "__main__":
    main()
