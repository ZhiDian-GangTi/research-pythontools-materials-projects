from __future__ import annotations

from pathlib import Path
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import curve_fit


SQRT_2_LN_2 = float(np.sqrt(2.0 * np.log(2.0)))
GAUSSIAN_FWHM_FACTOR = float(2.0 * SQRT_2_LN_2)


def gaussian_with_baseline(
    x: np.ndarray,
    amplitude: float,
    center: float,
    sigma: float,
    baseline: float,
) -> np.ndarray:
    return baseline + amplitude * np.exp(-((x - center) ** 2) / (2.0 * sigma**2))


def pseudo_voigt_with_baseline(
    x: np.ndarray,
    amplitude: float,
    center: float,
    fwhm: float,
    eta: float,
    baseline: float,
) -> np.ndarray:
    dx = x - center
    gaussian = np.exp(-4.0 * np.log(2.0) * (dx / fwhm) ** 2)
    lorentz = 1.0 / (1.0 + 4.0 * (dx / fwhm) ** 2)
    return baseline + amplitude * (eta * lorentz + (1.0 - eta) * gaussian)


def find_peak_window(df: pd.DataFrame, target_center: float = 25.0, search_half_width: float = 1.5) -> pd.DataFrame:
    coarse = df[(df["two_theta"] >= target_center - search_half_width) & (df["two_theta"] <= target_center + search_half_width)].copy()
    if coarse.empty:
        raise ValueError("No data points were found near the target peak.")

    x = coarse["two_theta"].to_numpy(dtype=float)
    y = coarse["intensity"].to_numpy(dtype=float)
    peak_idx = int(np.argmax(y))

    left_bound = max(0, peak_idx - 1)
    for i in range(peak_idx - 1, 1, -1):
        if y[i] <= y[i - 1] and y[i] <= y[i + 1]:
            left_bound = i
            break

    right_bound = min(len(coarse) - 1, peak_idx + 1)
    for i in range(peak_idx + 1, len(coarse) - 1):
        if y[i] <= y[i - 1] and y[i] <= y[i + 1]:
            right_bound = i
            break

    if right_bound - left_bound < 6:
        left_bound = max(0, peak_idx - 8)
        right_bound = min(len(coarse) - 1, peak_idx + 8)

    return coarse.iloc[left_bound : right_bound + 1].reset_index(drop=True)


def build_fit_result(
    model: str,
    x: np.ndarray,
    y: np.ndarray,
    y_fit: np.ndarray,
    center: float,
    baseline: float,
    amplitude: float,
    fwhm: float,
    left_cross: float,
    right_cross: float,
    half_level: float,
    params: dict,
    fwhm_std: float,
) -> dict:
    residuals = y - y_fit
    ss_res = float(np.sum(residuals**2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r_squared = float(1.0 - ss_res / ss_tot) if ss_tot > 0 else float("nan")
    n = len(y)
    k = len(params)
    mse = max(ss_res / max(n, 1), 1e-12)
    aic = float(n * np.log(mse) + 2.0 * k)
    bic = float(n * np.log(mse) + k * np.log(max(n, 1)))

    return {
        "model": model,
        "params": params,
        "center": float(center),
        "baseline": float(baseline),
        "amplitude": float(amplitude),
        "fwhm": float(fwhm),
        "fwhm_rad": float(np.deg2rad(fwhm)),
        "fwhm_std": float(fwhm_std),
        "left_cross": float(left_cross),
        "right_cross": float(right_cross),
        "half_level": float(half_level),
        "r_squared": r_squared,
        "ss_res": ss_res,
        "aic": aic,
        "bic": bic,
    }


def fit_gaussian(x: np.ndarray, y: np.ndarray) -> dict:
    peak_idx = int(np.argmax(y))
    observed_peak_x = float(x[peak_idx])
    observed_peak_y = float(y[peak_idx])

    baseline_guess = float(np.median(np.r_[y[:4], y[-4:]]))
    amplitude_guess = float(max(observed_peak_y - baseline_guess, 1.0))
    center_guess = observed_peak_x
    sigma_guess = max((x[-1] - x[0]) / 8.0, 0.01)

    popt, pcov = curve_fit(
        gaussian_with_baseline,
        x,
        y,
        p0=[amplitude_guess, center_guess, sigma_guess, baseline_guess],
        bounds=([0.0, x[0], 0.001, 0.0], [observed_peak_y * 5.0, x[-1], 1.0, observed_peak_y]),
        maxfev=20000,
    )

    amplitude, center, sigma, baseline = [float(v) for v in popt]
    sigma = abs(sigma)
    fwhm = GAUSSIAN_FWHM_FACTOR * sigma
    half_level = baseline + amplitude / 2.0
    half_offset = SQRT_2_LN_2 * sigma
    left_cross = center - half_offset
    right_cross = center + half_offset
    y_fit = gaussian_with_baseline(x, *popt)

    perr = np.sqrt(np.diag(pcov))
    fwhm_std = float(GAUSSIAN_FWHM_FACTOR * perr[2]) if np.isfinite(perr[2]) else float("nan")

    return build_fit_result(
        model="gaussian",
        x=x,
        y=y,
        y_fit=y_fit,
        center=center,
        baseline=baseline,
        amplitude=amplitude,
        fwhm=fwhm,
        left_cross=left_cross,
        right_cross=right_cross,
        half_level=half_level,
        params={
            "amplitude": amplitude,
            "center": center,
            "sigma": sigma,
            "baseline": baseline,
        },
        fwhm_std=fwhm_std,
    )


def fit_pseudo_voigt(x: np.ndarray, y: np.ndarray) -> dict:
    peak_idx = int(np.argmax(y))
    observed_peak_x = float(x[peak_idx])
    observed_peak_y = float(y[peak_idx])

    baseline_guess = float(np.median(np.r_[y[:4], y[-4:]]))
    amplitude_guess = float(max(observed_peak_y - baseline_guess, 1.0))
    center_guess = observed_peak_x
    fwhm_guess = max((x[-1] - x[0]) / 6.0, 0.02)

    popt, pcov = curve_fit(
        pseudo_voigt_with_baseline,
        x,
        y,
        p0=[amplitude_guess, center_guess, fwhm_guess, 0.5, baseline_guess],
        bounds=([0.0, x[0], 0.001, 0.0, 0.0], [observed_peak_y * 5.0, x[-1], 1.0, 1.0, observed_peak_y]),
        maxfev=30000,
    )

    amplitude, center, fwhm, eta, baseline = [float(v) for v in popt]
    y_fit = pseudo_voigt_with_baseline(x, *popt)
    half_level = baseline + amplitude / 2.0

    dense_x = np.linspace(x[0], x[-1], 5000)
    dense_y = pseudo_voigt_with_baseline(dense_x, *popt)
    dense_half_idx = np.where((dense_y - baseline) >= amplitude / 2.0)[0]
    left_cross = float(dense_x[dense_half_idx[0]]) if len(dense_half_idx) else float("nan")
    right_cross = float(dense_x[dense_half_idx[-1]]) if len(dense_half_idx) else float("nan")

    perr = np.sqrt(np.diag(pcov))
    fwhm_std = float(perr[2]) if np.isfinite(perr[2]) else float("nan")

    return build_fit_result(
        model="pseudo_voigt",
        x=x,
        y=y,
        y_fit=y_fit,
        center=center,
        baseline=baseline,
        amplitude=amplitude,
        fwhm=fwhm,
        left_cross=left_cross,
        right_cross=right_cross,
        half_level=half_level,
        params={
            "amplitude": amplitude,
            "center": center,
            "fwhm": fwhm,
            "eta": eta,
            "baseline": baseline,
        },
        fwhm_std=fwhm_std,
    )


def analyze_peak(data_path: Path) -> dict:
    df = pd.read_excel(data_path)
    if df.shape[1] < 2:
        raise ValueError("Input workbook must contain at least two columns: 2theta and intensity.")

    df = df.iloc[:, :2].copy()
    df.columns = ["two_theta", "intensity"]
    df["two_theta"] = pd.to_numeric(df["two_theta"], errors="coerce")
    df["intensity"] = pd.to_numeric(df["intensity"], errors="coerce")
    df = df.dropna().reset_index(drop=True)

    peak_window = find_peak_window(df)
    x = peak_window["two_theta"].to_numpy(dtype=float)
    y = peak_window["intensity"].to_numpy(dtype=float)

    observed_peak_idx = int(np.argmax(y))
    observed_peak_x = float(x[observed_peak_idx])
    observed_peak_y = float(y[observed_peak_idx])

    gaussian = fit_gaussian(x, y)
    pseudo_voigt = fit_pseudo_voigt(x, y)
    best_fit = min([gaussian, pseudo_voigt], key=lambda item: item["aic"])

    dense_x = np.linspace(x[0], x[-1], 2000)
    gp = gaussian["params"]
    gaussian_dense = gaussian_with_baseline(dense_x, gp["amplitude"], gp["center"], gp["sigma"], gp["baseline"])

    pp = pseudo_voigt["params"]
    pseudo_voigt_dense = pseudo_voigt_with_baseline(
        dense_x,
        pp["amplitude"],
        pp["center"],
        pp["fwhm"],
        pp["eta"],
        pp["baseline"],
    )

    best_dense = gaussian_dense if best_fit["model"] == "gaussian" else pseudo_voigt_dense

    return {
        "data": df,
        "peak_window": peak_window,
        "observed_peak_x": observed_peak_x,
        "observed_peak_y": observed_peak_y,
        "gaussian": gaussian,
        "pseudo_voigt": pseudo_voigt,
        "best_fit": best_fit,
        "dense_x": dense_x,
        "gaussian_dense": gaussian_dense,
        "pseudo_voigt_dense": pseudo_voigt_dense,
        "best_dense": best_dense,
    }


def plot_results(result: dict, output_png: Path) -> None:
    plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    df = result["data"]
    peak_window = result["peak_window"]
    best = result["best_fit"]
    gaussian = result["gaussian"]
    pseudo_voigt = result["pseudo_voigt"]

    fig, axes = plt.subplots(2, 1, figsize=(11, 9), constrained_layout=True)

    axes[0].plot(df["two_theta"], df["intensity"], color="#1f4e79", linewidth=1.2)
    axes[0].axvspan(float(peak_window["two_theta"].min()), float(peak_window["two_theta"].max()), color="#d9e8fb", alpha=0.45, label="Fit window")
    axes[0].scatter([result["observed_peak_x"]], [result["observed_peak_y"]], color="#c00000", zorder=3, label="Observed peak")
    axes[0].set_title("XRD Full Pattern")
    axes[0].set_xlabel("2theta (degree)")
    axes[0].set_ylabel("Intensity")
    axes[0].legend()
    axes[0].grid(alpha=0.25)

    axes[1].scatter(peak_window["two_theta"], peak_window["intensity"], s=24, color="#1f4e79", label="Raw data")
    axes[1].plot(result["dense_x"], result["gaussian_dense"], color="#2e8b57", linewidth=1.8, label=f"Gaussian fit (R^2={gaussian['r_squared']:.4f})")
    axes[1].plot(result["dense_x"], result["pseudo_voigt_dense"], color="#c00000", linewidth=1.8, label=f"Pseudo-Voigt fit (R^2={pseudo_voigt['r_squared']:.4f})")
    axes[1].axhline(best["half_level"], color="#e67e22", linestyle="--", linewidth=1.1, label="Half height of selected model")
    axes[1].axvline(best["left_cross"], color="#e67e22", linestyle=":", linewidth=1.1)
    axes[1].axvline(best["right_cross"], color="#e67e22", linestyle=":", linewidth=1.1)
    axes[1].axvline(best["center"], color="#7f8c8d", linestyle="-.", linewidth=1.1, label=f"Selected center ({best['model']})")
    axes[1].annotate(
        f"Selected model: {best['model']}\nCenter = {best['center']:.5f} deg\nFWHM = {best['fwhm']:.5f} deg\nR^2 = {best['r_squared']:.5f}\nAIC = {best['aic']:.2f}",
        xy=(best["center"], best["baseline"] + best["amplitude"]),
        xytext=(float(peak_window["two_theta"].min()) + 0.60, result["observed_peak_y"] * 0.72),
        arrowprops={"arrowstyle": "->", "color": "#555555"},
        bbox={"boxstyle": "round,pad=0.3", "facecolor": "white", "edgecolor": "#aaaaaa"},
    )
    axes[1].set_title("Peak Near 25 Degrees: Smooth Fits and Model Comparison")
    axes[1].set_xlabel("2theta (degree)")
    axes[1].set_ylabel("Intensity")
    axes[1].legend()
    axes[1].grid(alpha=0.25)

    fig.savefig(output_png, dpi=300, bbox_inches="tight")
    plt.close(fig)


def write_summary(result: dict, output_json: Path, output_txt: Path, data_path: Path) -> None:
    gaussian = result["gaussian"]
    pseudo_voigt = result["pseudo_voigt"]
    best = result["best_fit"]

    summary = {
        "selected_model": best["model"],
        "observed_peak_position_2theta_deg": result["observed_peak_x"],
        "observed_peak_intensity": result["observed_peak_y"],
        "fit_window_deg": [
            float(result["peak_window"]["two_theta"].min()),
            float(result["peak_window"]["two_theta"].max()),
        ],
        "gaussian": gaussian,
        "pseudo_voigt": pseudo_voigt,
    }
    output_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        f"Data file: {data_path}",
        f"Observed peak position (2theta): {result['observed_peak_x']:.4f} deg",
        f"Observed peak intensity: {result['observed_peak_y']:.0f}",
        f"Fit window: {float(result['peak_window']['two_theta'].min()):.4f} to {float(result['peak_window']['two_theta'].max()):.4f} deg",
        f"Selected model: {best['model']}",
        "",
        "[Gaussian fit]",
        f"Center: {gaussian['center']:.5f} deg",
        f"FWHM: {gaussian['fwhm']:.5f} deg",
        f"FWHM: {gaussian['fwhm_rad']:.6f} rad",
        f"FWHM uncertainty: {gaussian['fwhm_std']:.6f} deg",
        f"R^2: {gaussian['r_squared']:.6f}",
        f"AIC: {gaussian['aic']:.3f}",
        "",
        "[Pseudo-Voigt fit]",
        f"Center: {pseudo_voigt['center']:.5f} deg",
        f"FWHM: {pseudo_voigt['fwhm']:.5f} deg",
        f"FWHM: {pseudo_voigt['fwhm_rad']:.6f} rad",
        f"FWHM uncertainty: {pseudo_voigt['fwhm_std']:.6f} deg",
        f"R^2: {pseudo_voigt['r_squared']:.6f}",
        f"AIC: {pseudo_voigt['aic']:.3f}",
    ]
    output_txt.write_text("\n".join(lines), encoding="utf-8")


def export_fit_data(result: dict, output_csv: Path) -> None:
    peak_window = result["peak_window"]
    gaussian = result["gaussian"]
    pseudo_voigt = result["pseudo_voigt"]

    gp = gaussian["params"]
    pp = pseudo_voigt["params"]

    dense_df = pd.DataFrame(
        {
            "two_theta_deg": result["dense_x"],
            "gaussian_fit_intensity": result["gaussian_dense"],
            "pseudo_voigt_fit_intensity": result["pseudo_voigt_dense"],
            "selected_model_fit_intensity": result["best_dense"],
        }
    )

    raw_x = peak_window["two_theta"].to_numpy(dtype=float)
    raw_df = pd.DataFrame(
        {
            "raw_two_theta_deg": raw_x,
            "raw_intensity": peak_window["intensity"].to_numpy(dtype=float),
            "gaussian_fit_on_raw_x": gaussian_with_baseline(
                raw_x,
                gp["amplitude"],
                gp["center"],
                gp["sigma"],
                gp["baseline"],
            ),
            "pseudo_voigt_fit_on_raw_x": pseudo_voigt_with_baseline(
                raw_x,
                pp["amplitude"],
                pp["center"],
                pp["fwhm"],
                pp["eta"],
                pp["baseline"],
            ),
        }
    )

    max_len = max(len(dense_df), len(raw_df))
    dense_df = dense_df.reindex(range(max_len))
    raw_df = raw_df.reindex(range(max_len))
    export_df = pd.concat([dense_df, raw_df], axis=1)
    export_df.to_csv(output_csv, index=False, encoding="utf-8-sig")


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    data_path = base_dir / "xrd原始数据.xlsx"
    if not data_path.exists():
        raise FileNotFoundError(f"Data file not found: {data_path}")

    result = analyze_peak(data_path)

    output_png = base_dir / "xrd_peak_fwhm.png"
    output_json = base_dir / "xrd_peak_fwhm_results.json"
    output_txt = base_dir / "xrd_peak_fwhm_summary.txt"
    output_csv = base_dir / "xrd_peak_fit_curves.csv"

    plot_results(result, output_png)
    write_summary(result, output_json, output_txt, data_path)
    export_fit_data(result, output_csv)

    best = result["best_fit"]
    print(f"Selected model: {best['model']}")
    print(f"Center: {best['center']:.5f} deg")
    print(f"FWHM: {best['fwhm']:.5f} deg")
    print(f"R^2: {best['r_squared']:.6f}")
    print(f"AIC: {best['aic']:.3f}")
    print(f"Plot saved to: {output_png}")
    print(f"Summary saved to: {output_txt}")
    print(f"JSON saved to: {output_json}")
    print(f"Fit curves CSV saved to: {output_csv}")


if __name__ == "__main__":
    main()
