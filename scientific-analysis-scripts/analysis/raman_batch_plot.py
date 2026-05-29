from __future__ import annotations

import math
from pathlib import Path
from textwrap import fill

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def read_spectrum(path: Path) -> tuple[np.ndarray, np.ndarray]:
    df = pd.read_csv(path, sep=r"\s+", engine="python")
    x = df.iloc[:, 0].to_numpy(dtype=float)
    y = df.iloc[:, 1].to_numpy(dtype=float)
    order = np.argsort(x)
    return x[order], y[order]


def parse_peaks(value: str) -> list[float]:
    if not isinstance(value, str) or not value.strip():
        return []
    return [float(part.strip()) for part in value.split(";") if part.strip()]


def safe_name(name: str) -> str:
    return "".join(ch if ch not in '<>:"/\\|?*' else "_" for ch in name)


def main() -> None:
    root = Path(r"D:\Software2\codex\元素Ramann\元素Raman\原始")
    match_csv = root / "拉曼文献匹配表_20260507.csv"
    out_dir = root / "拉曼匹配图_20260507"
    out_dir.mkdir(exist_ok=True)

    match_df = pd.read_csv(match_csv)

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    for row in match_df.to_dict(orient="records"):
        sample = str(row["sample"])
        txt_path = root / f"{sample}.txt"
        if not txt_path.exists():
            continue

        x, y = read_spectrum(txt_path)
        lit_peaks = parse_peaks(str(row["literature_peaks_cm-1"]))
        obs_peaks = parse_peaks(str(row["observed_peaks_cm-1"]))
        confidence = str(row["confidence"])
        predicted = str(row["recommended_assignment"])
        nearest = str(row["nearest_reference_material"])
        citation = str(row["source_citation"])
        doi = str(row["source_doi"])

        fig = plt.figure(figsize=(10, 7.2), dpi=180)
        ax = fig.add_axes([0.09, 0.26, 0.88, 0.68])

        ax.plot(x, y, color="#1f4e79", lw=1.4, label="Measured Raman spectrum")
        ax.set_xlim(float(x.min()), float(x.max()))
        ymin = float(np.min(y))
        ymax = float(np.max(y))
        pad = 0.08 * (ymax - ymin if ymax > ymin else 1.0)
        ax.set_ylim(ymin - 0.02 * pad, ymax + pad)
        ax.set_xlabel("Raman shift (cm$^{-1}$)")
        ax.set_ylabel("Intensity (a.u.)")
        ax.grid(alpha=0.18)
        ax.set_title(sample, fontsize=13)

        for peak in lit_peaks:
            ax.axvline(peak, color="#c43c39", lw=1.0, ls="--", alpha=0.75)
            ax.text(
                peak,
                ymax + pad * 0.08,
                f"{peak:.1f}",
                rotation=90,
                va="bottom",
                ha="center",
                fontsize=7,
                color="#c43c39",
            )

        if obs_peaks:
            label_n = min(len(obs_peaks), 5)
            for peak in obs_peaks[:label_n]:
                idx = int(np.argmin(np.abs(x - peak)))
                ax.plot(x[idx], y[idx], "o", ms=3.2, color="#1a7f37")
                ax.text(
                    x[idx],
                    y[idx] + 0.02 * (ymax - ymin if ymax > ymin else 1.0),
                    f"{peak:.1f}",
                    fontsize=7,
                    color="#1a7f37",
                    ha="center",
                    va="bottom",
                )

        conf_color = {"high": "#1a7f37", "medium": "#b26a00", "low": "#b42318"}.get(confidence, "#444")
        bottom_lines = [
            f"文件名: {sample}.txt",
            f"推测物质: {predicted}",
            f"最近文献参考: {nearest}",
            f"文献峰位(cm^-1): {', '.join(f'{p:.1f}' for p in lit_peaks) if lit_peaks else 'N/A'}",
            f"实测主峰(cm^-1): {', '.join(f'{p:.1f}' for p in obs_peaks) if obs_peaks else 'N/A'}",
            f"可信度: {confidence}",
            f"文献来源: {citation}",
            f"DOI: {doi}",
        ]
        note = str(row.get("note", "")).strip()
        if note and note.lower() != "nan":
            bottom_lines.append(f"备注: {note}")

        fig.text(0.09, 0.18, fill(bottom_lines[0], 120), fontsize=9, color="#222")
        fig.text(0.09, 0.155, fill(bottom_lines[1], 120), fontsize=9, color="#222")
        fig.text(0.09, 0.13, fill(bottom_lines[2], 120), fontsize=9, color="#222")
        fig.text(0.09, 0.105, fill(bottom_lines[3], 120), fontsize=9, color="#222")
        fig.text(0.09, 0.08, fill(bottom_lines[4], 120), fontsize=9, color="#222")
        fig.text(0.09, 0.055, fill(bottom_lines[5], 120), fontsize=9, color=conf_color, fontweight="bold")
        fig.text(0.09, 0.03, fill(bottom_lines[6], 120), fontsize=8.5, color="#222")
        fig.text(0.09, 0.012, fill(bottom_lines[7], 120), fontsize=8.5, color="#222")
        if len(bottom_lines) > 8:
            fig.text(0.55, 0.012, fill(bottom_lines[8], 90), fontsize=8.2, color="#444")

        out_path = out_dir / f"{safe_name(sample)}.png"
        fig.savefig(out_path, bbox_inches="tight")
        plt.close(fig)


if __name__ == "__main__":
    main()
