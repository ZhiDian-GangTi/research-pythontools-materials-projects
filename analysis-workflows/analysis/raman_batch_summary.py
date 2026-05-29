from __future__ import annotations

import argparse
import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter1d, minimum_filter1d
from scipy.signal import find_peaks, savgol_filter


TXT_GLOB = "*.txt"
WAVE_MIN = 50.0
WAVE_MAX = 450.0


@dataclass
class Peak:
    position: float
    intensity: float
    prominence: float


def normalize_system_token(token: str) -> str:
    parts = [p for p in token.split("-") if p]
    if len(parts) < 2:
        return token
    metal = parts[0].capitalize()
    chalcogen = parts[1].capitalize()
    return f"{metal}-{chalcogen}"


def infer_system(stem: str) -> str:
    match = re.match(r"([A-Za-z]+-+[A-Za-z]+)", stem)
    if match:
        return normalize_system_token(match.group(1))
    tokens = stem.split("-")
    if len(tokens) >= 2:
        return normalize_system_token("-".join(tokens[:2]))
    return stem


def read_spectrum(path: Path) -> tuple[np.ndarray, np.ndarray]:
    df = pd.read_csv(path, sep=r"\s+", engine="python")
    x = df.iloc[:, 0].to_numpy(dtype=float)
    y = df.iloc[:, 1].to_numpy(dtype=float)
    order = np.argsort(x)
    return x[order], y[order]


def baseline_correct(y: np.ndarray) -> np.ndarray:
    base = gaussian_filter1d(minimum_filter1d(y, size=61, mode="nearest"), sigma=12)
    corrected = y - base
    corrected[corrected < 0] = 0
    smoothed = savgol_filter(corrected, 11, 3)
    smoothed[smoothed < 0] = 0
    return smoothed


def pick_peaks(x: np.ndarray, y: np.ndarray) -> list[Peak]:
    peak_floor = max(float(y.max()) * 0.08, float(np.percentile(y, 90)) * 0.4)
    indices, props = find_peaks(y, prominence=peak_floor, distance=8)
    peaks = [
        Peak(
            position=float(x[idx]),
            intensity=float(y[idx]),
            prominence=float(prom),
        )
        for idx, prom in zip(indices, props["prominences"], strict=False)
    ]
    return sorted(peaks, key=lambda p: p.prominence, reverse=True)


def summarize_system(peaks_by_file: dict[str, list[Peak]]) -> dict[str, str]:
    bucket: list[float] = []
    for peaks in peaks_by_file.values():
        bucket.extend(p.position for p in peaks[:3])
    if not bucket:
        return {
            "dominant_peak_cluster_cm-1": "",
            "note": "No robust peaks found in 50-450 cm-1 window.",
        }

    rounded = [round(p / 5) * 5 for p in bucket]
    counts: dict[float, int] = defaultdict(int)
    for value in rounded:
        counts[value] += 1
    top = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:4]
    cluster_text = ", ".join(f"{int(center)}({count})" for center, count in top)
    note = "Repeated strong peaks across replicates suggest the same dominant Raman-active phase family."
    return {
        "dominant_peak_cluster_cm-1": cluster_text,
        "note": note,
    }


def format_peaks(peaks: list[Peak], limit: int = 5) -> str:
    return "; ".join(f"{p.position:.1f}" for p in peaks[:limit])


def build_report(
    rows: list[dict[str, object]],
    system_rows: list[dict[str, object]],
    out_path: Path,
) -> None:
    top_systems = sorted(system_rows, key=lambda row: str(row["system"]))
    lines = [
        "# Raman Batch Summary",
        "",
        f"- Samples processed: {len(rows)}",
        f"- Analysis window: {WAVE_MIN:.0f}-{WAVE_MAX:.0f} cm^-1",
        "- Processing: baseline suppression with rolling minimum + Gaussian smoothing, then Savitzky-Golay smoothing and prominence-based peak picking.",
        "",
        "## System overview",
        "",
    ]
    for row in top_systems:
        lines.append(
            f"- {row['system']}: {row['sample_count']} samples, peak clusters {row['dominant_peak_cluster_cm-1'] or 'none'}"
        )
    lines.extend(
        [
            "",
            "## Strongest individual spectra",
            "",
        ]
    )
    strongest = sorted(rows, key=lambda row: float(row["max_corrected_intensity"]), reverse=True)[:12]
    for row in strongest:
        lines.append(
            f"- {row['sample']}: peaks {row['top_peaks_cm-1']} | max corrected intensity {float(row['max_corrected_intensity']):.1f}"
        )
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()

    input_dir = args.input_dir
    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, object]] = []
    peaks_by_system: dict[str, dict[str, list[Peak]]] = defaultdict(dict)

    for path in sorted(input_dir.glob(TXT_GLOB)):
        x, y = read_spectrum(path)
        mask = (x >= WAVE_MIN) & (x <= WAVE_MAX)
        xw = x[mask]
        yw = y[mask]
        if len(xw) < 20:
            continue

        corrected = baseline_correct(yw)
        peaks = pick_peaks(xw, corrected)
        system = infer_system(path.stem)
        peaks_by_system[system][path.name] = peaks

        rows.append(
            {
                "sample": path.stem,
                "file_name": path.name,
                "system": system,
                "n_points_window": len(xw),
                "wave_min_cm-1": float(xw.min()),
                "wave_max_cm-1": float(xw.max()),
                "max_raw_intensity": float(yw.max()),
                "max_corrected_intensity": float(corrected.max()),
                "peak_count": len(peaks),
                "top_peaks_cm-1": format_peaks(peaks),
                "top_peak_prominences": "; ".join(f"{p.prominence:.1f}" for p in peaks[:5]),
            }
        )

    system_rows: list[dict[str, object]] = []
    for system, file_map in sorted(peaks_by_system.items()):
        info = summarize_system(file_map)
        system_rows.append(
            {
                "system": system,
                "sample_count": len(file_map),
                **info,
            }
        )

    pd.DataFrame(rows).to_csv(output_dir / "raman_sample_summary.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(system_rows).to_csv(output_dir / "raman_system_summary.csv", index=False, encoding="utf-8-sig")
    build_report(rows, system_rows, output_dir / "raman_summary.md")


if __name__ == "__main__":
    main()
