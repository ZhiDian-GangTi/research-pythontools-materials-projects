"""
2b Raman 绘图脚本

脚本特点：
1. 文件顶部自带完整配置区。
2. 支持主曲线 + 曲线下方渐变填充。
3. 后续改颜色、线宽、坐标范围，只改 CONFIG 即可。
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
    "output_png": "raman_nature_style.png",
    "output_svg": "raman_nature_style.svg",
    # 画布尺寸。这里目前沿用之前版本。
    "figure_size": (10, 7.5),
    "dpi": 240,
    "save_dpi": 600,
    # 字体和坐标轴样式
    "font_family": "Times New Roman",
    "axis_linewidth": 1.0,
    "tick_length": 6,
    "tick_labelsize": 18,
    "axis_title_size": 22,
    # Raman 数据显示区间
    "main_xlim": (60, 240),
    # 底部往下留出的额外空间，用于让渐变填充更自然
    "y_offset": 50,
    # 顶部额外留白
    "y_pad_top": 80,
    # 主曲线颜色和线宽
    "line_color": "#173f7a",
    "line_width": 2.0,
    # 渐变填充颜色：靠近曲线深，靠近底部浅
    "gradient_top": "#1d4e89",
    "gradient_bottom": "#c8dbf3",
    # 画布边距
    "figure_margins": {"left": 0.13, "right": 0.98, "top": 0.97, "bottom": 0.14},
}


def load_raman_data(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """
    读取 Raman 原始数据。

    默认约定：
    - 第一列是 Raman shift
    - 第二列是 intensity
    """
    df = pd.read_excel(path)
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
    在曲线下方铺渐变色。

    实现思路：
    1. 先生成一个闭合多边形，形状就是“曲线到基线之间的区域”。
    2. 再放一块渐变图像。
    3. 用多边形去裁切渐变图像，只保留曲线下方区域。
    """
    vertices = np.vstack([np.column_stack([x, y]), [x[-1], y_base], [x[0], y_base]])
    clip_patch = Polygon(vertices, closed=True, facecolor="none", edgecolor="none")
    ax.add_patch(clip_patch)

    cmap = LinearSegmentedColormap.from_list("raman_fill", [bottom_color, top_color])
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
    """统一应用字体和刻度方向。"""
    plt.rcParams.update(
        {
            "font.family": CONFIG["font_family"],
            "axes.linewidth": CONFIG["axis_linewidth"],
            "xtick.direction": "in",
            "ytick.direction": "in",
            "font.weight": "normal",
        }
    )


def plot_raman(x: np.ndarray, y: np.ndarray) -> None:
    """
    绘制最终 Raman 图。

    当前图面元素：
    - 深色主曲线
    - 曲线下方蓝色渐变
    - 四边框 + inward ticks
    """
    apply_global_style()

    x_min, x_max = CONFIG["main_xlim"]
    mask = (x >= x_min) & (x <= x_max)
    x = x[mask]
    y = y[mask]
    y_base = max(0, float(y.min()) - CONFIG["y_offset"])

    fig, ax = plt.subplots(figsize=CONFIG["figure_size"], dpi=CONFIG["dpi"])

    add_gradient_fill(
        ax,
        x,
        y,
        y_base,
        top_color=CONFIG["gradient_top"],
        bottom_color=CONFIG["gradient_bottom"],
    )
    ax.plot(x, y, color=CONFIG["line_color"], linewidth=CONFIG["line_width"], zorder=2)

    ax.set_xlim(*CONFIG["main_xlim"])
    ax.set_ylim(y_base, float(y.max()) + CONFIG["y_pad_top"])
    ax.set_xlabel("Raman shift (cm$^{-1}$)", fontsize=CONFIG["axis_title_size"], fontweight="bold")
    ax.set_ylabel("Intensity (a.u.)", fontsize=CONFIG["axis_title_size"], fontweight="bold")
    ax.tick_params(top=True, right=True, length=CONFIG["tick_length"], labelsize=CONFIG["tick_labelsize"])

    fig.subplots_adjust(**CONFIG["figure_margins"])
    fig.savefig(Path(__file__).parent / CONFIG["output_png"], dpi=CONFIG["save_dpi"], bbox_inches="tight", facecolor="white")
    fig.savefig(Path(__file__).parent / CONFIG["output_svg"], bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    """主入口。"""
    data_file = next(path for path in SCRIPT_DIR.iterdir() if path.is_file() and path.suffix.lower() == ".xlsx")
    x, y = load_raman_data(data_file)
    plot_raman(x, y)


if __name__ == "__main__":
    main()
