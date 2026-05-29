"""
2b Raman 手写 SVG 实验版

核心思路：
1. 不使用 matplotlib 导出 SVG。
2. 直接用 Python 写 SVG XML。
3. 只使用最基础的 SVG 元素：
   - <line>
   - <path>
   - <text>
4. 故意不使用 <g> 分组，尽量让 AI 导入后对象层级更“平”。

如果这个版本在 Adobe Illustrator 中表现更好，
就可以用同样方法继续做 1d / 2a / 2c。
"""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd


# ======================================================================
# 配置区：后续改图时优先改这里
# ======================================================================
CONFIG = {
    "input_suffix": ".xlsx",
    "output_svg": "raman_manual_svg_experiment.svg",
    # 画布尺寸，单位 pt。5:3、4:3、10:7.5 这些都能直接改。
    "canvas_width": 720,
    "canvas_height": 540,
    # 主图区域边距
    "margin_left": 95,
    "margin_right": 25,
    "margin_top": 25,
    "margin_bottom": 78,
    # 坐标范围
    "xlim": (60, 240),
    "y_pad_bottom": 50,
    "y_pad_top": 80,
    # 轴和刻度样式
    "axis_color": "#000000",
    "axis_width": 1.2,
    "tick_width": 1.2,
    "tick_length": 7,
    "tick_font_size": 16,
    "tick_font_family": "Times New Roman",
    # 标题样式
    "label_font_size": 22,
    "label_font_family": "Times New Roman",
    "label_font_weight": "700",
    # 主曲线样式
    "line_color": "#000000",
    "line_width": 2.0,
    # 是否开启曲线下方渐变填充
    "use_gradient_fill": True,
    # 渐变上端颜色：靠近曲线的位置
    "gradient_top": "#5f86bd",
    # 渐变下端颜色：靠近底部的位置
    "gradient_bottom": "#dbe8f7",
    # 渐变填充透明度
    "gradient_opacity": 1.0,
    # 需要显示的 x 轴刻度
    "xticks": [60, 80, 100, 120, 140, 160, 180, 200, 220, 240],
    # y 轴刻度数量，自动等间距
    "y_tick_count": 5,
    # SVG 背景色
    "background": "#ffffff",
}


SCRIPT_DIR = Path(__file__).resolve().parent


def load_raman_data(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """读取 Raman 数据，并按横坐标升序排序。"""
    df = pd.read_excel(path)
    x = pd.to_numeric(df.iloc[:, 0], errors="coerce")
    y = pd.to_numeric(df.iloc[:, 1], errors="coerce")
    clean = pd.DataFrame({"x": x, "y": y}).dropna().sort_values("x")
    return clean["x"].to_numpy(), clean["y"].to_numpy()


def build_plot_data(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray, float, float]:
    """
    根据配置裁剪 Raman 数据，并计算绘图上下边界。
    """
    x_min, x_max = CONFIG["xlim"]
    mask = (x >= x_min) & (x <= x_max)
    x_crop = x[mask]
    y_crop = y[mask]
    y_min = max(0.0, float(y_crop.min()) - CONFIG["y_pad_bottom"])
    y_max = float(y_crop.max()) + CONFIG["y_pad_top"]
    return x_crop, y_crop, y_min, y_max


def map_x(x_value: float) -> float:
    """把数据坐标 x 映射到 SVG 画布坐标。"""
    plot_w = CONFIG["canvas_width"] - CONFIG["margin_left"] - CONFIG["margin_right"]
    x0, x1 = CONFIG["xlim"]
    return CONFIG["margin_left"] + (x_value - x0) / (x1 - x0) * plot_w


def map_y(y_value: float, y_min: float, y_max: float) -> float:
    """把数据坐标 y 映射到 SVG 画布坐标。注意 SVG 的 y 轴朝下。"""
    plot_h = CONFIG["canvas_height"] - CONFIG["margin_top"] - CONFIG["margin_bottom"]
    return CONFIG["canvas_height"] - CONFIG["margin_bottom"] - (y_value - y_min) / (y_max - y_min) * plot_h


def build_path_d(x: np.ndarray, y: np.ndarray, y_min: float, y_max: float) -> str:
    """把整条曲线转换成 SVG path 的 d 字符串。"""
    coords = []
    for i, (xv, yv) in enumerate(zip(x, y)):
        px = map_x(float(xv))
        py = map_y(float(yv), y_min, y_max)
        prefix = "M" if i == 0 else "L"
        coords.append(f"{prefix} {px:.3f} {py:.3f}")
    return " ".join(coords)


def build_fill_path_d(x: np.ndarray, y: np.ndarray, y_min: float, y_max: float) -> str:
    """
    生成“曲线到底部基线”的闭合填充路径。

    这个路径用于承载 SVG 渐变填充。
    """
    curve_points = []
    for i, (xv, yv) in enumerate(zip(x, y)):
        px = map_x(float(xv))
        py = map_y(float(yv), y_min, y_max)
        prefix = "M" if i == 0 else "L"
        curve_points.append(f"{prefix} {px:.3f} {py:.3f}")

    x_last = map_x(float(x[-1]))
    x_first = map_x(float(x[0]))
    y_base_svg = map_y(y_min, y_min, y_max)
    curve_points.append(f"L {x_last:.3f} {y_base_svg:.3f}")
    curve_points.append(f"L {x_first:.3f} {y_base_svg:.3f}")
    curve_points.append("Z")
    return " ".join(curve_points)


def svg_line(x1: float, y1: float, x2: float, y2: float, stroke: str, width: float) -> str:
    return (
        f'<line x1="{x1:.3f}" y1="{y1:.3f}" x2="{x2:.3f}" y2="{y2:.3f}" '
        f'stroke="{stroke}" stroke-width="{width}" />'
    )


def svg_text(
    x: float,
    y: float,
    text: str,
    font_size: float,
    font_family: str,
    anchor: str = "middle",
    weight: str = "400",
    rotate: float | None = None,
) -> str:
    safe_text = escape(text)
    transform = f' transform="rotate({rotate:.3f} {x:.3f} {y:.3f})"' if rotate is not None else ""
    return (
        f'<text x="{x:.3f}" y="{y:.3f}" font-size="{font_size}" '
        f'font-family="{font_family}" font-weight="{weight}" text-anchor="{anchor}"{transform}>'
        f"{safe_text}</text>"
    )


def build_svg(x: np.ndarray, y: np.ndarray, y_min: float, y_max: float) -> str:
    """
    组装最终 SVG 文本。

    这里故意不使用任何 <g> 标签。
    """
    width = CONFIG["canvas_width"]
    height = CONFIG["canvas_height"]
    left = CONFIG["margin_left"]
    right = CONFIG["canvas_width"] - CONFIG["margin_right"]
    top = CONFIG["margin_top"]
    bottom = CONFIG["canvas_height"] - CONFIG["margin_bottom"]

    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
    )
    parts.append(f'<rect x="0" y="0" width="{width}" height="{height}" fill="{CONFIG["background"]}" />')

    # 定义一个非常基础的线性渐变。
    # 注意：
    # - 这里虽然用了 <defs>，但没有使用 <g> 分组。
    # - Illustrator 导入时通常会把渐变保留下来。
    if CONFIG["use_gradient_fill"]:
        parts.append("<defs>")
        parts.append(
            f'<linearGradient id="curveFillGradient" x1="0%" y1="100%" x2="0%" y2="0%">'
        )
        parts.append(
            f'<stop offset="0%" stop-color="{CONFIG["gradient_bottom"]}" stop-opacity="{CONFIG["gradient_opacity"]}" />'
        )
        parts.append(
            f'<stop offset="100%" stop-color="{CONFIG["gradient_top"]}" stop-opacity="{CONFIG["gradient_opacity"]}" />'
        )
        parts.append("</linearGradient>")
        parts.append("</defs>")

    # 外框四条边
    parts.append(svg_line(left, bottom, right, bottom, CONFIG["axis_color"], CONFIG["axis_width"]))
    parts.append(svg_line(left, top, left, bottom, CONFIG["axis_color"], CONFIG["axis_width"]))
    parts.append(svg_line(left, top, right, top, CONFIG["axis_color"], CONFIG["axis_width"]))
    parts.append(svg_line(right, top, right, bottom, CONFIG["axis_color"], CONFIG["axis_width"]))

    # x 轴刻度和文字
    for tick in CONFIG["xticks"]:
        px = map_x(float(tick))
        parts.append(svg_line(px, bottom, px, bottom - CONFIG["tick_length"], CONFIG["axis_color"], CONFIG["tick_width"]))
        parts.append(
            svg_text(
                px,
                bottom + 28,
                str(tick),
                CONFIG["tick_font_size"],
                CONFIG["tick_font_family"],
                anchor="middle",
            )
        )

    # y 轴刻度和文字
    y_ticks = np.linspace(y_min, y_max, CONFIG["y_tick_count"])
    for tick in y_ticks:
        py = map_y(float(tick), y_min, y_max)
        parts.append(svg_line(left, py, left + CONFIG["tick_length"], py, CONFIG["axis_color"], CONFIG["tick_width"]))
        parts.append(
            svg_text(
                left - 12,
                py + 5,
                f"{int(round(tick))}",
                CONFIG["tick_font_size"],
                CONFIG["tick_font_family"],
                anchor="end",
            )
        )

    # 曲线下方渐变填充
    if CONFIG["use_gradient_fill"]:
        fill_path_d = build_fill_path_d(x, y, y_min, y_max)
        parts.append(f'<path d="{fill_path_d}" fill="url(#curveFillGradient)" stroke="none" />')

    # 主曲线
    path_d = build_path_d(x, y, y_min, y_max)
    parts.append(
        f'<path d="{path_d}" fill="none" stroke="{CONFIG["line_color"]}" stroke-width="{CONFIG["line_width"]}" />'
    )

    # 横坐标标题
    parts.append(
        svg_text(
            (left + right) / 2,
            height - 16,
            "Raman shift (cm^-1)",
            CONFIG["label_font_size"],
            CONFIG["label_font_family"],
            anchor="middle",
            weight=CONFIG["label_font_weight"],
        )
    )
    # 纵坐标标题
    parts.append(
        svg_text(
            28,
            (top + bottom) / 2,
            "Intensity (a.u.)",
            CONFIG["label_font_size"],
            CONFIG["label_font_family"],
            anchor="middle",
            weight=CONFIG["label_font_weight"],
            rotate=-90,
        )
    )

    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    """主入口。"""
    data_file = next(path for path in SCRIPT_DIR.iterdir() if path.is_file() and path.suffix.lower() == CONFIG["input_suffix"])
    x_raw, y_raw = load_raman_data(data_file)
    x, y, y_min, y_max = build_plot_data(x_raw, y_raw)
    svg_text_content = build_svg(x, y, y_min, y_max)
    (SCRIPT_DIR / CONFIG["output_svg"]).write_text(svg_text_content, encoding="utf-8")


if __name__ == "__main__":
    main()
