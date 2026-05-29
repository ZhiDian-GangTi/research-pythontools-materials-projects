"""
2b Raman 的 AI-flat 版

目标：
1. 尽量减少 Illustrator 里导入后的复杂编组。
2. 不使用渐变、imshow、clip path、多层 fill 等复杂对象。
3. 只保留最基础、最容易编辑的元素：
   - 一条谱线
   - 坐标轴
   - 坐标文字

适用场景：
- 后续主要想在 Adobe Illustrator 里手动精修
- 希望导入后对象结构尽可能简单
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


# ======================================================================
# 配置区：后续如需改图，优先改这里
# ======================================================================
CONFIG = {
    # 自动读取当前目录下第一份 xlsx 作为输入
    "input_suffix": ".xlsx",
    # 输出文件名
    "output_png": "raman_ai_flat.png",
    "output_pdf": "raman_ai_flat.pdf",
    "output_svg": "raman_ai_flat.svg",
    "output_eps": "raman_ai_flat.eps",
    # 画布大小与分辨率
    "figure_size": (10, 7.5),
    "dpi": 240,
    "save_dpi": 600,
    # 字体与轴样式
    "font_family": "Times New Roman",
    "axis_linewidth": 1.0,
    "tick_length": 6,
    "tick_labelsize": 18,
    "axis_title_size": 22,
    # 谱线样式
    "line_color": "black",
    "line_width": 2.0,
    # 数据显示范围
    "main_xlim": (60, 240),
    "y_pad_bottom": 50,
    "y_pad_top": 80,
    # 图边距
    "figure_margins": {"left": 0.13, "right": 0.98, "top": 0.97, "bottom": 0.14},
}


SCRIPT_DIR = Path(__file__).resolve().parent


def apply_global_style() -> None:
    """
    设置全局导出参数。

    这里重点是：
    - svg.fonttype = none
      尽量让 SVG 里的文字保留为文字对象
    - pdf.fonttype / ps.fonttype = 42
      提高 PDF 在 AI 里的文本兼容性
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
    """读取 Raman 数据，并按横坐标升序排序。"""
    df = pd.read_excel(path)
    x = pd.to_numeric(df.iloc[:, 0], errors="coerce")
    y = pd.to_numeric(df.iloc[:, 1], errors="coerce")
    clean = pd.DataFrame({"x": x, "y": y}).dropna().sort_values("x")
    return clean["x"].to_numpy(), clean["y"].to_numpy()


def plot_raman_flat(x: np.ndarray, y: np.ndarray) -> None:
    """
    绘制 AI-flat 版 Raman 图。

    这个版本故意保持最小元素集：
    - 不加渐变
    - 不加阴影
    - 不加填充
    - 不加额外标记
    """
    apply_global_style()

    x_min, x_max = CONFIG["main_xlim"]
    mask = (x >= x_min) & (x <= x_max)
    x = x[mask]
    y = y[mask]

    y_min = max(0, float(y.min()) - CONFIG["y_pad_bottom"])
    y_max = float(y.max()) + CONFIG["y_pad_top"]

    fig, ax = plt.subplots(figsize=CONFIG["figure_size"], dpi=CONFIG["dpi"])

    ax.plot(x, y, color=CONFIG["line_color"], linewidth=CONFIG["line_width"])
    ax.set_xlim(*CONFIG["main_xlim"])
    ax.set_ylim(y_min, y_max)
    ax.set_xlabel("Raman shift (cm$^{-1}$)", fontsize=CONFIG["axis_title_size"], fontweight="bold")
    ax.set_ylabel("Intensity (a.u.)", fontsize=CONFIG["axis_title_size"], fontweight="bold")
    ax.tick_params(top=True, right=True, length=CONFIG["tick_length"], labelsize=CONFIG["tick_labelsize"])

    fig.subplots_adjust(**CONFIG["figure_margins"])
    fig.savefig(SCRIPT_DIR / CONFIG["output_png"], dpi=CONFIG["save_dpi"], bbox_inches="tight", facecolor="white")
    fig.savefig(SCRIPT_DIR / CONFIG["output_pdf"], bbox_inches="tight", facecolor="white")
    fig.savefig(SCRIPT_DIR / CONFIG["output_svg"], bbox_inches="tight", facecolor="white")
    fig.savefig(SCRIPT_DIR / CONFIG["output_eps"], bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    """主入口。"""
    data_file = next(path for path in SCRIPT_DIR.iterdir() if path.is_file() and path.suffix.lower() == CONFIG["input_suffix"])
    x, y = load_raman_data(data_file)
    plot_raman_flat(x, y)


if __name__ == "__main__":
    main()
