"""
2a XRD 绘图与峰宽分析脚本

这个脚本做两件事：
1. 读取实验 XRD 数据并生成主图。
2. 对最强峰做局部拟合，并在 inset 小图中展示 FWHM。

维护建议：
- 想改样式，优先改顶部 CONFIG。
- 想改峰分析算法，再看后面的函数逻辑。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from mpl_toolkits.axes_grid1.inset_locator import inset_axes
from pymatgen.analysis.diffraction.xrd import XRDCalculator
from pymatgen.core import Lattice, Structure
from scipy.optimize import curve_fit
from scipy.signal import find_peaks, peak_widths


SCRIPT_DIR = Path(__file__).resolve().parent


# ======================================================================
# 配置区：后续改图时优先改这里
# ======================================================================
CONFIG = {
    # 输入输出文件设置
    "input_glob": r"C:\Users\Administrator\Desktop\Zhao-paper-small\2a-xrd\xrd数据.xlsx",
    "output_png": "zrte5_xrd_publication.png",
    "output_pdf": "zrte5_xrd_publication.pdf",
    "output_svg": "zrte5_xrd_publication.svg",
    "output_csv": "zrte5_fwhm_summary.csv",
    # 画布和字体
    "figure_size": (10, 6),
    "dpi": 240,
    "font_family": "Times New Roman",
    "axis_linewidth": 1.0,
    # 主谱线样式
    "main_line_color": "black",
    "main_line_width": 2.0,
    # 坐标范围
    "main_xlim": (10, 90),
    "main_ylim": (-0.02, 1.08),
    # 标题与刻度
    "axis_title_size": 22,
    "tick_labelsize": 18,
    "tick_length": 6,
    # 主图边距
    "figure_margins": {"left": 0.11, "right": 0.98, "top": 0.97, "bottom": 0.12},
    # 峰检测参数
    "peak_pick": {
        # prominence 越大，找到的峰越“显著”
        "relative_prominence_ratio": 0.03,
        # 至少保留的 prominence，防止数据太平时完全找不到峰
        "minimum_prominence": 20.0,
        # 峰与峰之间的最小点间距
        "distance": 15,
        # 最多保留多少个峰做统计表
        "top_n_peaks": 10,
    },
    # 峰拟合窗口设置
    "peak_fit": {
        # 以峰位为中心，在左右各取多少 2θ 范围来拟合
        "fit_half_window": 0.28,
        # 拟合时允许中心点左右漂移多少
        "center_tolerance": 0.08,
        # 拟合 sigma 的允许范围
        "sigma_min": 0.003,
        "sigma_max": 0.20,
    },
    # inset 小图设置
    "inset": {
        "width": "42%",
        "height": "48%",
        "loc": "upper right",
        "borderpad": 0.9,
        "zoom_half_window_plot": 0.28,
        "zoom_half_window_fit": 0.22,
        "data_line_width": 0.8,
        "data_marker_size": 2.5,
        "fit_line_width": 1.0,
        "fit_color": "#b22222",
        "guide_color": "#1f77b4",
        "guide_hline_width": 1.2,
        "guide_vline_width": 0.8,
        "guide_alpha": 0.85,
        "fwhm_text_size": 17,
        "label_size": 15,
        "tick_labelsize": 14,
        "tick_length": 4,
    },
    # ZrTe5 参考结构参数，用于生成理论衍射位置信息
    "reference_structure": {
        "spacegroup": "Cmcm",
        "lattice": (3.9875, 14.53, 13.724),
        "species": ["Zr", "Te", "Te", "Te"],
        "frac_coords": [
            [0.0, 0.316, 0.25],
            [0.0, 0.663, 0.25],
            [0.0, 0.933, 0.151],
            [0.0, 0.209, 0.434],
        ],
        "two_theta_range": (5, 90),
        "wavelength": "CuKa",
    },
}


@dataclass
class PeakFit:
    """保存单个峰拟合结果的数据结构。"""

    two_theta: float
    intensity: float
    fwhm_deg: float
    center_fit: float
    height_fit: float
    half_height: float
    left_x: float
    right_x: float
    ref_hkl: str
    ref_two_theta: float
    amp_fit: float
    sigma_fit: float
    slope_fit: float
    intercept_fit: float


def apply_global_style() -> None:
    """统一设置全图字体和坐标轴风格。"""
    plt.rcParams.update(
        {
            "font.family": CONFIG["font_family"],
            "axes.linewidth": CONFIG["axis_linewidth"],
            "xtick.direction": "in",
            "ytick.direction": "in",
            "font.weight": "normal",
        }
    )


def load_xrd_table() -> pd.DataFrame:
    """
    读取实验 XRD 数据。

    默认逻辑：
    - 读取当前目录下第一份 xlsx。
    - 把两列分别当成 two_theta 和 intensity。
    """
    files = sorted(path for path in SCRIPT_DIR.iterdir() if path.is_file() and path.suffix.lower() == ".xlsx")
    if not files:
        raise FileNotFoundError("当前目录下没有找到 XRD 的 .xlsx 数据文件。")

    df = pd.read_excel(files[0], header=None, names=["two_theta", "intensity"]).dropna()
    df["two_theta"] = pd.to_numeric(df["two_theta"], errors="coerce")
    df["intensity"] = pd.to_numeric(df["intensity"], errors="coerce")
    return df.dropna().sort_values("two_theta").reset_index(drop=True)


def build_zrte5_reference() -> pd.DataFrame:
    """
    基于配置区的晶体结构参数，生成理论 XRD 参考峰位置。

    当前主图没有直接把理论棒图画出来，
    但这里保留参考信息，方便后面扩展或做峰位对照。
    """
    ref_cfg = CONFIG["reference_structure"]
    lattice = Lattice.orthorhombic(*ref_cfg["lattice"])
    structure = Structure.from_spacegroup(
        ref_cfg["spacegroup"],
        lattice,
        ref_cfg["species"],
        ref_cfg["frac_coords"],
    )
    pattern = XRDCalculator(wavelength=ref_cfg["wavelength"]).get_pattern(
        structure,
        two_theta_range=ref_cfg["two_theta_range"],
    )

    rows: list[dict[str, object]] = []
    for two_theta, intensity, hkls, d_hkl in zip(pattern.x, pattern.y, pattern.hkls, pattern.d_hkls):
        labels = "/".join(str(item["hkl"]) for item in hkls[:3])
        rows.append(
            {
                "two_theta": float(two_theta),
                "intensity": float(intensity),
                "d_hkl": float(d_hkl),
                "hkl": labels,
            }
        )
    return pd.DataFrame(rows)


def gaussian_linear(x: np.ndarray, amp: float, center: float, sigma: float, slope: float, intercept: float) -> np.ndarray:
    """
    高斯峰 + 线性背景。

    这样能同时拟合：
    - 峰本身的形状
    - 峰附近可能存在的斜背景
    """
    return amp * np.exp(-((x - center) ** 2) / (2 * sigma**2)) + slope * x + intercept


def fit_peak_profile(x: np.ndarray, y: np.ndarray, peak_idx: int, ref_df: pd.DataFrame) -> PeakFit:
    """
    对单个峰做局部拟合。

    主流程：
    1. 以初始峰位为中心截取一小段窗口。
    2. 先尝试高斯 + 线性背景拟合。
    3. 如果拟合失败，则回退到 scipy 的半高宽估算。
    """
    fit_cfg = CONFIG["peak_fit"]

    x0 = float(x[peak_idx])
    y0 = float(y[peak_idx])
    mask = (x >= x0 - fit_cfg["fit_half_window"]) & (x <= x0 + fit_cfg["fit_half_window"])
    x_local = x[mask]
    y_local = y[mask]

    baseline = float(np.median(np.r_[y_local[:2], y_local[-2:]]))
    amp0 = max(y0 - baseline, 1.0)
    p0 = [amp0, x0, 0.03, 0.0, baseline]
    bounds = (
        [0.0, x0 - fit_cfg["center_tolerance"], fit_cfg["sigma_min"], -500.0, 0.0],
        [y0 * 2.0 + 10.0, x0 + fit_cfg["center_tolerance"], fit_cfg["sigma_max"], 500.0, y0],
    )

    try:
        popt, _ = curve_fit(gaussian_linear, x_local, y_local, p0=p0, bounds=bounds, maxfev=20000)
        amp, center, sigma, slope, intercept = popt
        fwhm_deg = float(2.354820045 * abs(sigma))
        height_fit = float(gaussian_linear(np.array([center]), *popt)[0])
        half_height = float(intercept + slope * center + amp / 2.0)
        left_x = float(center - fwhm_deg / 2.0)
        right_x = float(center + fwhm_deg / 2.0)
        amp_fit = float(amp)
        sigma_fit = float(abs(sigma))
        slope_fit = float(slope)
        intercept_fit = float(intercept)
    except Exception:
        widths, width_heights, left_ips, right_ips = peak_widths(y, [peak_idx], rel_height=0.5)
        step = float(np.median(np.diff(x)))
        fwhm_deg = float(widths[0] * step)
        half_height = float(width_heights[0])
        left_x = float(np.interp(left_ips[0], np.arange(len(x)), x))
        right_x = float(np.interp(right_ips[0], np.arange(len(x)), x))
        center = x0
        height_fit = y0
        amp_fit = max(y0 - half_height, 1.0)
        sigma_fit = max(fwhm_deg / 2.354820045, 1e-4)
        slope_fit = 0.0
        intercept_fit = max(half_height - amp_fit / 2.0, 0.0)

    ref_row = ref_df.iloc[(ref_df["two_theta"] - x0).abs().argsort().iloc[0]]
    return PeakFit(
        two_theta=x0,
        intensity=y0,
        fwhm_deg=fwhm_deg,
        center_fit=float(center),
        height_fit=float(height_fit),
        half_height=float(half_height),
        left_x=float(left_x),
        right_x=float(right_x),
        ref_hkl=str(ref_row["hkl"]),
        ref_two_theta=float(ref_row["two_theta"]),
        amp_fit=float(amp_fit),
        sigma_fit=float(sigma_fit),
        slope_fit=float(slope_fit),
        intercept_fit=float(intercept_fit),
    )


def analyze_peaks(df: pd.DataFrame, ref_df: pd.DataFrame) -> list[PeakFit]:
    """
    自动找峰，并取最强的若干个峰进入后续表格统计。
    """
    peak_cfg = CONFIG["peak_pick"]
    x = df["two_theta"].to_numpy(dtype=float)
    y = df["intensity"].to_numpy(dtype=float)
    peaks, _ = find_peaks(
        y,
        prominence=max(peak_cfg["minimum_prominence"], float(y.max()) * peak_cfg["relative_prominence_ratio"]),
        distance=peak_cfg["distance"],
    )
    order = np.argsort(y[peaks])[::-1]
    return [fit_peak_profile(x, y, int(peaks[idx]), ref_df) for idx in order[: peak_cfg["top_n_peaks"]]]


def save_peak_table(peak_fits: list[PeakFit], output: Path) -> pd.DataFrame:
    """
    导出峰宽统计表，方便后续写文稿或做补充分析。
    """
    peak_df = pd.DataFrame(
        [
            {
                "two_theta_deg": round(item.two_theta, 4),
                "intensity": round(item.intensity, 1),
                "fwhm_deg": round(item.fwhm_deg, 4),
                "ref_two_theta_deg": round(item.ref_two_theta, 4),
                "ref_hkl": item.ref_hkl,
            }
            for item in peak_fits
        ]
    )
    peak_df.to_csv(output, index=False, encoding="utf-8-sig")
    return peak_df


def make_publication_plot(
    df: pd.DataFrame,
    peak_fits: list[PeakFit],
    output_png: Path,
    output_pdf: Path,
    output_svg: Path,
) -> None:
    """
    绘制最终 XRD 图。

    图包含：
    - 主图：完整 XRD 谱线
    - inset：最强峰局部放大、拟合曲线和 FWHM 标记
    """
    apply_global_style()

    inset_cfg = CONFIG["inset"]
    x = df["two_theta"].to_numpy(dtype=float)
    y = df["intensity"].to_numpy(dtype=float)
    y_norm = y / y.max()
    main_peak = peak_fits[0]

    fig, ax = plt.subplots(figsize=CONFIG["figure_size"], dpi=CONFIG["dpi"])

    ax.plot(x, y_norm, color=CONFIG["main_line_color"], linewidth=CONFIG["main_line_width"])
    ax.set_xlim(*CONFIG["main_xlim"])
    ax.set_ylim(*CONFIG["main_ylim"])
    ax.set_ylabel("Intensity (a.u.)", fontsize=CONFIG["axis_title_size"], fontweight="bold")
    ax.set_xlabel(r"2$\theta$ (degree, Cu K$\alpha$)", fontsize=CONFIG["axis_title_size"], fontweight="bold")
    ax.tick_params(top=True, right=True, length=CONFIG["tick_length"], labelsize=CONFIG["tick_labelsize"])

    inset = inset_axes(
        ax,
        width=inset_cfg["width"],
        height=inset_cfg["height"],
        loc=inset_cfg["loc"],
        borderpad=inset_cfg["borderpad"],
    )
    zoom_mask = (
        (x >= main_peak.two_theta - inset_cfg["zoom_half_window_plot"])
        & (x <= main_peak.two_theta + inset_cfg["zoom_half_window_plot"])
    )
    x_zoom = x[zoom_mask]
    y_zoom = y_norm[zoom_mask]

    inset.plot(
        x_zoom,
        y_zoom,
        "o-",
        color="black",
        markersize=inset_cfg["data_marker_size"],
        linewidth=inset_cfg["data_line_width"],
    )

    fit_x = np.linspace(
        main_peak.two_theta - inset_cfg["zoom_half_window_fit"],
        main_peak.two_theta + inset_cfg["zoom_half_window_fit"],
        400,
    )
    fit_y = gaussian_linear(
        fit_x,
        main_peak.amp_fit,
        main_peak.center_fit,
        main_peak.sigma_fit,
        main_peak.slope_fit,
        main_peak.intercept_fit,
    ) / y.max()

    inset.plot(fit_x, fit_y, color=inset_cfg["fit_color"], linewidth=inset_cfg["fit_line_width"])
    inset.hlines(
        main_peak.half_height / y.max(),
        main_peak.left_x,
        main_peak.right_x,
        color=inset_cfg["guide_color"],
        linewidth=inset_cfg["guide_hline_width"],
    )
    inset.vlines(
        [main_peak.left_x, main_peak.right_x],
        0,
        main_peak.half_height / y.max(),
        color=inset_cfg["guide_color"],
        linewidth=inset_cfg["guide_vline_width"],
        alpha=inset_cfg["guide_alpha"],
    )
    inset.text(
        0.04,
        0.94,
        f"FWHM = {main_peak.fwhm_deg:.3f}°",
        transform=inset.transAxes,
        ha="left",
        va="top",
        fontsize=inset_cfg["fwhm_text_size"],
    )
    inset.set_xlim(
        main_peak.two_theta - inset_cfg["zoom_half_window_fit"],
        main_peak.two_theta + inset_cfg["zoom_half_window_fit"],
    )
    inset.set_ylim(0, 1.04)
    inset.set_xlabel(r"2$\theta$ (deg)", fontsize=inset_cfg["label_size"], fontweight="bold")
    inset.set_ylabel("Norm. I", fontsize=inset_cfg["label_size"], fontweight="bold")
    inset.tick_params(labelsize=inset_cfg["tick_labelsize"], length=inset_cfg["tick_length"], top=True, right=True)

    fig.subplots_adjust(**CONFIG["figure_margins"])
    fig.savefig(output_png, bbox_inches="tight")
    fig.savefig(output_pdf, bbox_inches="tight")
    fig.savefig(output_svg, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    """主入口。"""
    df = load_xrd_table()
    ref_df = build_zrte5_reference()
    peak_fits = analyze_peaks(df, ref_df)
    save_peak_table(peak_fits, SCRIPT_DIR / CONFIG["output_csv"])
    make_publication_plot(
        df,
        peak_fits,
        SCRIPT_DIR / CONFIG["output_png"],
        SCRIPT_DIR / CONFIG["output_pdf"],
        SCRIPT_DIR / CONFIG["output_svg"],
    )


if __name__ == "__main__":
    main()
