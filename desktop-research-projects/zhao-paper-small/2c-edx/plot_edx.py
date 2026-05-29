"""
2c EDX 绘图脚本

当前版本特点：
1. 纯图谱，不再显示元素峰标注。
2. 带暖色渐变填充。
3. 所有可调参数集中放在 CONFIG。
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Polygon


SCRIPT_DIR = Path(__file__).resolve().parent


# ======================================================================
# 配置区：后续改图时优先改这里
# ======================================================================
CONFIG = {
    "input_glob": "*.xlsx",
    "output_png": "edx_spectrum.png",
    "output_pdf": "edx_spectrum.pdf",
    "output_svg": "edx_spectrum.svg",
    # 画布尺寸。这里已经按 5:3 设成 (10, 6)。
    "figure_size": (10, 6),
    "dpi": 240,
    "save_dpi": 600,
    # 字体和坐标轴设置
    "font_family": "Times New Roman",
    "axis_linewidth": 1.0,
    "tick_length": 6,
    "tick_labelsize": 18,
    "axis_title_size": 22,
    # 主曲线样式
    "line_color": "#8a5e16",
    "line_width": 2.0,
    # 渐变填充样式
    "gradient_top": "#8b5e1a",
    "gradient_bottom": "#f2dfbf",
    # 横坐标范围
    "main_xlim": (0, 10),
    # 纵坐标顶部留白倍数。最终 ymax = 原始最大值 * ylim_pad
    "ylim_pad": 1.12,
    # 图边距
    "figure_margins": {"left": 0.13, "right": 0.98, "top": 0.97, "bottom": 0.14},
}


def load_edx_data(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """
    读取 EDX 原始数据。

    默认约定：
    - 第一列是 energy
    - 第二列是 intensity
    """
    df = pd.read_excel(path, header=None)
    x = pd.to_numeric(df.iloc[:, 0], errors="coerce")
    y = pd.to_numeric(df.iloc[:, 1], errors="coerce")
    clean = pd.DataFrame({"x": x, "y": y}).dropna().sort_values("x")
    return clean["x"].to_numpy(), clean["y"].to_numpy()


def add_gradient_fill(
    ax: plt.Axes,
    x: np.ndarray,
    y: np.ndarray,
    y_base: float,
    top_color: str,
    bottom_color: str,
    alpha: float = 1.0,
) -> None:
    """
    在 EDX 曲线下方添加渐变填充。

    上方使用较深颜色，下方使用较浅颜色，
    这样保留谱峰主体感，同时让画面更完整。
    """
    vertices = np.vstack([np.column_stack([x, y]), [x[-1], y_base], [x[0], y_base]])
    clip_patch = Polygon(vertices, closed=True, facecolor="none", edgecolor="none")
    ax.add_patch(clip_patch)

    cmap = LinearSegmentedColormap.from_list("edx_fill", [bottom_color, top_color])
    gradient = np.linspace(0, 1, 512).reshape(512, 1)
    image = ax.imshow(
        gradient,
        extent=[float(x.min()), float(x.max()), float(y_base), float(y.max())],
        origin="lower",
        aspect="auto",
        cmap=cmap,
        alpha=alpha,
        zorder=1,
    )
    image.set_clip_path(clip_patch)


def apply_global_style() -> None:
    """统一字体和坐标轴风格。"""
    plt.rcParams.update(
        {
            "font.family": CONFIG["font_family"],
            "axes.linewidth": CONFIG["axis_linewidth"],
            "xtick.direction": "in",
            "ytick.direction": "in",
            "font.weight": "normal",
        }
    )


def plot_edx(x: np.ndarray, y: np.ndarray) -> None:
    """
    绘制最终 EDX 图。

    当前版本只保留：
    - 主曲线
    - 渐变填充
    - 坐标轴和标题
    """
    apply_global_style()

    fig, ax = plt.subplots(figsize=CONFIG["figure_size"], dpi=CONFIG["dpi"])

    add_gradient_fill(
        ax,
        x,
        y,
        0.0,
        top_color=CONFIG["gradient_top"],
        bottom_color=CONFIG["gradient_bottom"],
    )
    ax.plot(x, y, color=CONFIG["line_color"], linewidth=CONFIG["line_width"], zorder=2)

    ax.set_xlim(*CONFIG["main_xlim"])
    ax.set_ylim(0, float(y.max()) * CONFIG["ylim_pad"])
    ax.set_xlabel("Energy (keV)", fontsize=CONFIG["axis_title_size"], fontweight="bold")
    ax.set_ylabel("Intensity (a.u.)", fontsize=CONFIG["axis_title_size"], fontweight="bold")
    ax.tick_params(top=True, right=True, length=CONFIG["tick_length"], labelsize=CONFIG["tick_labelsize"])

    fig.subplots_adjust(**CONFIG["figure_margins"])
    fig.savefig(SCRIPT_DIR / CONFIG["output_png"], dpi=CONFIG["save_dpi"], bbox_inches="tight", facecolor="white")
    fig.savefig(SCRIPT_DIR / CONFIG["output_pdf"], bbox_inches="tight", facecolor="white")
    fig.savefig(SCRIPT_DIR / CONFIG["output_svg"], bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    """主入口。"""
    data_file = next(path for path in SCRIPT_DIR.iterdir() if path.is_file() and path.suffix.lower() == ".xlsx")
    x, y = load_edx_data(data_file)
    plot_edx(x, y)


if __name__ == "__main__":
    main()
