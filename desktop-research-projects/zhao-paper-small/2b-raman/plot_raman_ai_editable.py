"""
2b Raman 的 Adobe Illustrator 友好实验版

目标：
1. 尽量保持矢量可编辑性。
2. 避免使用 imshow 这类容易在 SVG/PDF 中变成位图的绘制方式。
3. 用“多层 fill_between 叠加”的方法模拟渐变，这样导入 AI 后通常仍然是路径。

建议：
- 如果这个版本在 AI 里编辑体验明显更好，可以把同样方法推广到 1d / 2c。
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import to_rgba


# ======================================================================
# 配置区：后续想改风格时优先改这里
# ======================================================================
CONFIG = {
    "input_glob": "*.xlsx",
    "output_png": "raman_ai_editable_experiment.png",
    "output_pdf": "raman_ai_editable_experiment.pdf",
    "output_svg": "raman_ai_editable_experiment.svg",
    # 画布尺寸
    "figure_size": (10, 7.5),
    "dpi": 240,
    "save_dpi": 600,
    # 字体与坐标轴
    "font_family": "Times New Roman",
    "axis_linewidth": 1.0,
    "tick_length": 6,
    "tick_labelsize": 18,
    "axis_title_size": 22,
    # 谱线和颜色
    "line_color": "#173f7a",
    "line_width": 2.0,
    # 渐变颜色：靠近曲线深，靠近底部浅
    "gradient_top": "#1d4e89",
    "gradient_bottom": "#d6e4f5",
    # 用多少层矢量带状区域去模拟渐变
    "gradient_steps": 36,
    # 显示区间
    "main_xlim": (60, 240),
    "y_offset": 50,
    "y_pad_top": 80,
    # 版面边距
    "figure_margins": {"left": 0.13, "right": 0.98, "top": 0.97, "bottom": 0.14},
}


SCRIPT_DIR = Path(__file__).resolve().parent


def apply_global_style() -> None:
    """
    设置全局绘图参数。

    这里最重要的是这三个导出参数：
    - svg.fonttype = none：尽量让 SVG 里的文字保留为“文字”，而不是转路径。
    - pdf.fonttype = 42：让 PDF 里的字体更容易被 AI/Acrobat 识别。
    - ps.fonttype = 42：和 PDF 同理。
    """
    plt.rcParams.update(
        {
            "font.family": CONFIG["font_family"],
            "axes.linewidth": CONFIG["axis_linewidth"],
            "xtick.direction": "in",
            "ytick.direction": "in",
            "font.weight": "normal",
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def load_raman_data(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """读取 Raman 数据并按横坐标升序排序。"""
    df = pd.read_excel(path)
    x = pd.to_numeric(df.iloc[:, 0], errors="coerce")
    y = pd.to_numeric(df.iloc[:, 1], errors="coerce")
    clean = pd.DataFrame({"x": x, "y": y}).dropna().sort_values("x")
    return clean["x"].to_numpy(), clean["y"].to_numpy()


def interpolate_color(color_a: str, color_b: str, t: float) -> tuple[float, float, float, float]:
    """在两种颜色之间做线性插值，t=0 对应 a，t=1 对应 b。"""
    rgba_a = np.array(to_rgba(color_a))
    rgba_b = np.array(to_rgba(color_b))
    return tuple((1 - t) * rgba_a + t * rgba_b)


def add_vector_gradient_fill(ax: plt.Axes, x: np.ndarray, y: np.ndarray, y_base: float) -> None:
    """
    用多层 fill_between 叠加来模拟渐变。

    这样每一层都是矢量路径，通常比 imshow 更适合 Illustrator 编辑。
    """
    y_top = y
    steps = CONFIG["gradient_steps"]
    # 从底部向顶部逐层铺色
    for i in range(steps):
        t0 = i / steps
        t1 = (i + 1) / steps
        lower = y_base + (y_top - y_base) * t0
        upper = y_base + (y_top - y_base) * t1
        # 颜色也从浅到深渐变
        band_color = interpolate_color(CONFIG["gradient_bottom"], CONFIG["gradient_top"], t1)
        ax.fill_between(x, lower, upper, color=band_color, linewidth=0, zorder=1)


def plot_raman(x: np.ndarray, y: np.ndarray) -> None:
    """绘制 Raman 图并导出 PNG / PDF / SVG。"""
    apply_global_style()

    x_min, x_max = CONFIG["main_xlim"]
    mask = (x >= x_min) & (x <= x_max)
    x = x[mask]
    y = y[mask]
    y_base = max(0, float(y.min()) - CONFIG["y_offset"])

    fig, ax = plt.subplots(figsize=CONFIG["figure_size"], dpi=CONFIG["dpi"])

    add_vector_gradient_fill(ax, x, y, y_base)
    ax.plot(x, y, color=CONFIG["line_color"], linewidth=CONFIG["line_width"], zorder=2)

    ax.set_xlim(*CONFIG["main_xlim"])
    ax.set_ylim(y_base, float(y.max()) + CONFIG["y_pad_top"])
    ax.set_xlabel("Raman shift (cm$^{-1}$)", fontsize=CONFIG["axis_title_size"], fontweight="bold")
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
    x, y = load_raman_data(data_file)
    plot_raman(x, y)


if __name__ == "__main__":
    main()
