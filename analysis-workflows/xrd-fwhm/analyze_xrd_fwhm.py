import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

DATA_FILE = Path(__file__).with_name("xrd????.xlsx")
OUTPUT_JSON = Path(__file__).with_name("xrd_fwhm_result.json")
OUTPUT_PNG = Path(__file__).with_name("xrd_fwhm_peak_25deg.png")
TARGET_TWO_THETA = 25.0
SEARCH_WINDOW = 2.0
ZOOM_WINDOW = 1.0


def find_crossing(x1, y1, x2, y2, level):
    if y2 == y1:
        return (x1 + x2) / 2.0
    return x1 + (level - y1) * (x2 - x1) / (y2 - y1)


def main():
    df = pd.read_excel(DATA_FILE)
    df.columns = [str(col).strip() for col in df.columns]

    if len(df.columns) < 2:
        raise ValueError("Input workbook must contain at least two columns: 2theta and intensity.")

    x = pd.to_numeric(df.iloc[:, 0], errors="coerce").to_numpy(dtype=float)
    y = pd.to_numeric(df.iloc[:, 1], errors="coerce").to_numpy(dtype=float)

    valid = np.isfinite(x) & np.isfinite(y)
    x = x[valid]
    y = y[valid]

    if x.size < 3:
        raise ValueError("Not enough valid XRD points for analysis.")

    order = np.argsort(x)
    x = x[order]
    y = y[order]

    peak_mask = (x >= TARGET_TWO_THETA - SEARCH_WINDOW) & (x <= TARGET_TWO_THETA + SEARCH_WINDOW)
    if not np.any(peak_mask):
        raise ValueError("No data points found in the search window around 25 degrees.")

    peak_indices = np.where(peak_mask)[0]
    peak_idx = peak_indices[np.argmax(y[peak_mask])]
    peak_x = float(x[peak_idx])
    peak_y = float(y[peak_idx])

    left_slice = y[max(0, peak_idx - 20):peak_idx]
    right_slice = y[peak_idx + 1:min(len(y), peak_idx + 21)]
    left_baseline = float(np.min(left_slice)) if left_slice.size else float(y[peak_idx])
    right_baseline = float(np.min(right_slice)) if right_slice.size else float(y[peak_idx])
    baseline = (left_baseline + right_baseline) / 2.0
    half_level = baseline + (peak_y - baseline) / 2.0

    left_cross = None
    for i in range(peak_idx - 1, -1, -1):
        if y[i] <= half_level:
            left_cross = find_crossing(x[i], y[i], x[i + 1], y[i + 1], half_level)
            break
    if left_cross is None:
        raise ValueError("Failed to find the left half-height crossing.")

    right_cross = None
    for i in range(peak_idx + 1, len(x)):
        if y[i] <= half_level:
            right_cross = find_crossing(x[i - 1], y[i - 1], x[i], y[i], half_level)
            break
    if right_cross is None:
        raise ValueError("Failed to find the right half-height crossing.")

    fwhm = float(right_cross - left_cross)

    zoom_mask = (x >= peak_x - ZOOM_WINDOW) & (x <= peak_x + ZOOM_WINDOW)
    x_zoom = x[zoom_mask]
    y_zoom = y[zoom_mask]

    plt.style.use("seaborn-v0_8-whitegrid")
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 9), constrained_layout=True)

    ax1.plot(x, y, color="#1f4e79", linewidth=1.3)
    ax1.axvline(peak_x, color="#d62728", linestyle="--", linewidth=1.2, label=f"Peak @ {peak_x:.4f}?")
    ax1.set_title("XRD Pattern")
    ax1.set_xlabel("2theta (deg)")
    ax1.set_ylabel("Intensity")
    ax1.legend(loc="upper right")

    ax2.plot(x_zoom, y_zoom, color="#1f4e79", marker="o", markersize=3, linewidth=1.2)
    ax2.axhline(half_level, color="#2ca02c", linestyle="--", linewidth=1.2, label=f"Half height = {half_level:.2f}")
    ax2.axvline(left_cross, color="#ff7f0e", linestyle="--", linewidth=1.2, label=f"Left = {left_cross:.4f}?")
    ax2.axvline(right_cross, color="#9467bd", linestyle="--", linewidth=1.2, label=f"Right = {right_cross:.4f}?")
    ax2.axvline(peak_x, color="#d62728", linestyle=":", linewidth=1.2, label=f"Peak = {peak_x:.4f}?")
    ax2.scatter([peak_x], [peak_y], color="#d62728", zorder=5)
    ax2.annotate(
        f"FWHM = {fwhm:.4f}?",
        xy=(peak_x, half_level),
        xytext=(peak_x + 0.12, half_level + 0.12 * max(1.0, peak_y - baseline)),
        arrowprops=dict(arrowstyle="->", color="black", linewidth=1.0),
        fontsize=10,
    )
    ax2.set_title("Peak Near 25 Degrees and FWHM")
    ax2.set_xlabel("2theta (deg)")
    ax2.set_ylabel("Intensity")
    ax2.legend(loc="upper right")

    fig.savefig(OUTPUT_PNG, dpi=300, bbox_inches="tight")
    plt.close(fig)

    result = {
        "data_file": str(DATA_FILE),
        "target_two_theta_deg": TARGET_TWO_THETA,
        "peak_two_theta_deg": peak_x,
        "peak_intensity": peak_y,
        "baseline_intensity": baseline,
        "half_height_intensity": half_level,
        "left_crossing_deg": float(left_cross),
        "right_crossing_deg": float(right_cross),
        "fwhm_deg": fwhm,
        "plot_file": str(OUTPUT_PNG),
    }

    OUTPUT_JSON.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
