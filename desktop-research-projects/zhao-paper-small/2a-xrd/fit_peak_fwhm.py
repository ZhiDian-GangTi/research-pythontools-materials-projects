from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import curve_fit


TARGET_PEAK = 12.86517
WINDOW_HALF_WIDTH = 0.2


def gaussian_with_linear_bg(
    x: np.ndarray,
    amplitude: float,
    center: float,
    sigma: float,
    slope: float,
    intercept: float,
) -> np.ndarray:
    return amplitude * np.exp(-((x - center) ** 2) / (2 * sigma**2)) + slope * x + intercept


def load_data() -> pd.DataFrame:
    xlsx_files = sorted(Path(".").glob("*.xlsx"))
    if not xlsx_files:
        raise FileNotFoundError("No .xlsx file found in the current directory.")

    df = pd.read_excel(xlsx_files[0], header=None, names=["two_theta", "intensity"]).dropna()
    df["two_theta"] = pd.to_numeric(df["two_theta"], errors="coerce")
    df["intensity"] = pd.to_numeric(df["intensity"], errors="coerce")
    return df.dropna().sort_values("two_theta").reset_index(drop=True)


def select_window(df: pd.DataFrame, center: float, half_width: float) -> pd.DataFrame:
    window = df[(df["two_theta"] >= center - half_width) & (df["two_theta"] <= center + half_width)].copy()
    if len(window) < 7:
        raise ValueError("Too few points in the fitting window.")
    return window.reset_index(drop=True)


def fit_peak(window: pd.DataFrame) -> dict[str, float]:
    x = window["two_theta"].to_numpy(dtype=float)
    y = window["intensity"].to_numpy(dtype=float)

    edge_values = np.r_[y[:3], y[-3:]]
    baseline0 = float(np.median(edge_values))
    amplitude0 = float(y.max() - baseline0)
    center0 = float(x[np.argmax(y)])
    sigma0 = 0.03
    slope0 = float((y[-1] - y[0]) / (x[-1] - x[0]))
    intercept0 = baseline0 - slope0 * center0

    p0 = [amplitude0, center0, sigma0, slope0, intercept0]
    bounds = (
        [0.0, center0 - 0.08, 0.001, -50000.0, -100000.0],
        [y.max() * 2.0, center0 + 0.08, 0.15, 50000.0, 100000.0],
    )
    popt, _ = curve_fit(gaussian_with_linear_bg, x, y, p0=p0, bounds=bounds, maxfev=30000)

    amplitude, center, sigma, slope, intercept = [float(v) for v in popt]
    fwhm = float(2.354820045 * abs(sigma))
    background_at_center = float(slope * center + intercept)
    half_height = float(background_at_center + amplitude / 2.0)
    left_x = float(center - fwhm / 2.0)
    right_x = float(center + fwhm / 2.0)

    return {
        "amplitude": amplitude,
        "center": center,
        "sigma": abs(sigma),
        "slope": slope,
        "intercept": intercept,
        "fwhm_deg": fwhm,
        "background_at_center": background_at_center,
        "half_height": half_height,
        "left_x": left_x,
        "right_x": right_x,
    }


def save_outputs(window: pd.DataFrame, fit: dict[str, float]) -> None:
    x = window["two_theta"].to_numpy(dtype=float)
    y = window["intensity"].to_numpy(dtype=float)
    fit_x = np.linspace(x.min(), x.max(), 500)
    fit_y = gaussian_with_linear_bg(
        fit_x,
        fit["amplitude"],
        fit["center"],
        fit["sigma"],
        fit["slope"],
        fit["intercept"],
    )
    bg_y = fit["slope"] * fit_x + fit["intercept"]

    output_table = window.copy()
    output_table.to_csv("peak_12p86517_window_data_origin.csv", index=False, encoding="utf-8-sig")

    fit_curve = pd.DataFrame(
        {
            "two_theta": fit_x,
            "fit_intensity": fit_y,
            "background": bg_y,
        }
    )
    fit_curve.to_csv("peak_12p86517_fit_curve_origin.csv", index=False, encoding="utf-8-sig")

    fwhm_curve = pd.DataFrame(
        {
            "two_theta": [fit["left_x"], fit["right_x"]],
            "fwhm_y": [fit["half_height"], fit["half_height"]],
        }
    )
    fwhm_curve.to_csv("peak_12p86517_fwhm_line_origin.csv", index=False, encoding="utf-8-sig")

    origin_table = pd.DataFrame(
        {
            "raw_x": x,
            "raw_y": y,
        }
    )
    fit_table = pd.DataFrame(
        {
            "fit_x": fit_x,
            "fit_y": fit_y,
            "background_y": bg_y,
        }
    )
    max_len = max(len(origin_table), len(fit_table))
    origin_table = origin_table.reindex(range(max_len))
    fit_table = fit_table.reindex(range(max_len))
    origin_table = pd.concat([origin_table, fit_table], axis=1)
    origin_table["fwhm_x1"] = np.nan
    origin_table["fwhm_y1"] = np.nan
    origin_table["fwhm_x2"] = np.nan
    origin_table["fwhm_y2"] = np.nan
    origin_table.loc[0, ["fwhm_x1", "fwhm_y1"]] = [fit["left_x"], fit["half_height"]]
    origin_table.loc[1, ["fwhm_x1", "fwhm_y1"]] = [fit["right_x"], fit["half_height"]]
    origin_table.loc[0, ["fwhm_x2", "fwhm_y2"]] = [fit["left_x"], bg_y.min()]
    origin_table.loc[1, ["fwhm_x2", "fwhm_y2"]] = [fit["left_x"], fit["half_height"]]
    origin_table.loc[2, ["fwhm_x2", "fwhm_y2"]] = [fit["right_x"], bg_y.min()]
    origin_table.loc[3, ["fwhm_x2", "fwhm_y2"]] = [fit["right_x"], fit["half_height"]]
    origin_table.to_csv("peak_12p86517_origin_plot_data.csv", index=False, encoding="utf-8-sig")

    with open("peak_12p86517_fwhm_result.txt", "w", encoding="utf-8") as f:
        f.write(f"target_peak_deg = {TARGET_PEAK:.5f}\n")
        f.write(f"fit_center_deg = {fit['center']:.6f}\n")
        f.write(f"fwhm_deg = {fit['fwhm_deg']:.6f}\n")
        f.write(f"left_half_max_deg = {fit['left_x']:.6f}\n")
        f.write(f"right_half_max_deg = {fit['right_x']:.6f}\n")
        f.write(f"half_height_intensity = {fit['half_height']:.3f}\n")
        f.write(f"background_at_center = {fit['background_at_center']:.3f}\n")

    plt.rcParams.update(
        {
            "font.family": "Times New Roman",
            "axes.linewidth": 1.0,
            "xtick.direction": "in",
            "ytick.direction": "in",
        }
    )
    fig, ax = plt.subplots(figsize=(8, 6), dpi=220)
    ax.scatter(x, y, color="black", s=34, label="Raw data", zorder=3)
    ax.plot(fit_x, fit_y, color="#c02626", linewidth=1.8, label="Gaussian fit")
    ax.plot(fit_x, bg_y, color="#2563eb", linewidth=1.2, linestyle="--", label="Linear background")
    ax.hlines(fit["half_height"], fit["left_x"], fit["right_x"], color="#0891b2", linewidth=1.6, label="FWHM")
    ax.vlines([fit["left_x"], fit["right_x"]], bg_y.min(), fit["half_height"], color="#0891b2", linewidth=1.2)

    ax.text(
        0.04,
        0.96,
        f"Center = {fit['center']:.4f}°\nFWHM = {fit['fwhm_deg']:.4f}°",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=14,
        bbox={"boxstyle": "round,pad=0.25", "facecolor": "white", "edgecolor": "#808080", "alpha": 0.95},
    )
    ax.set_xlabel(r"2$\theta$ (degree)", fontsize=16)
    ax.set_ylabel("Intensity (a.u.)", fontsize=16)
    ax.set_xlim(float(x.min()), float(x.max()))
    ax.tick_params(labelsize=13, top=True, right=True)
    ax.legend(frameon=False, fontsize=12, loc="upper right")
    fig.tight_layout()
    fig.savefig("peak_12p86517_fwhm_fit.png", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    df = load_data()
    window = select_window(df, TARGET_PEAK, WINDOW_HALF_WIDTH)
    fit = fit_peak(window)
    save_outputs(window, fit)

    print(window.to_string(index=False))
    print(f"\nFit center (deg): {fit['center']:.6f}")
    print(f"FWHM (deg): {fit['fwhm_deg']:.6f}")
    print(f"Left half max (deg): {fit['left_x']:.6f}")
    print(f"Right half max (deg): {fit['right_x']:.6f}")


if __name__ == "__main__":
    main()
