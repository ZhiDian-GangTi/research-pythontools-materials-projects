from __future__ import annotations

from pathlib import Path
import re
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
    peaks = []
    for token in value.split(";"):
        token = token.strip()
        if not token:
            continue
        m = re.search(r"-?\d+(?:\.\d+)?", token)
        if m:
            peaks.append(float(m.group(0)))
    return peaks


def normalize(y: np.ndarray) -> np.ndarray:
    y = np.asarray(y, dtype=float)
    ymin = float(y.min())
    ymax = float(y.max())
    if ymax <= ymin:
        return np.zeros_like(y)
    return (y - ymin) / (ymax - ymin)


def synthetic_reference(x: np.ndarray, peaks: list[float], sigma: float = 7.5) -> np.ndarray:
    y = np.zeros_like(x, dtype=float)
    for peak in peaks:
        y += np.exp(-0.5 * ((x - peak) / sigma) ** 2)
    return normalize(y)


def safe_name(name: str) -> str:
    return "".join(ch if ch not in '<>:"/\\|?*' else "_" for ch in name)


def main() -> None:
    root = Path(r"D:\Software2\codex\元素Ramann\元素Raman\原始")
    rematch_csv = root / "扩展相空间重匹配_v1_20260507.csv"
    out_root = root / "扩展相空间对比图_v1_20260507"
    out_root.mkdir(exist_ok=True)
    for level in ("high", "medium", "low"):
        (out_root / level).mkdir(exist_ok=True)

    df = pd.read_csv(rematch_csv)
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    index_rows = []
    for row in df.to_dict(orient="records"):
        sample = str(row["sample"])
        txt = root / f"{sample}.txt"
        if not txt.exists():
            continue
        ref_peaks = parse_peaks(str(row["best_reference_peaks_cm-1"]))
        if not ref_peaks:
            continue
        conf = str(row["confidence"]).strip().lower()
        if conf not in {"high", "medium", "low"}:
            conf = "low"
        x, y = read_spectrum(txt)
        ym = normalize(y)
        yr = synthetic_reference(x, ref_peaks)

        fig = plt.figure(figsize=(10, 7.2), dpi=180)
        ax = fig.add_axes([0.09, 0.24, 0.88, 0.70])
        ax.plot(x, ym, color="#124e78", lw=1.5, label="Measured spectrum (normalized)")
        ax.plot(x, yr, color="#c43c39", lw=1.7, label="Expanded candidate reference")
        ax.set_xlim(float(x.min()), float(x.max()))
        ax.set_ylim(-0.02, 1.12)
        ax.set_xlabel("Raman shift (cm$^{-1}$)")
        ax.set_ylabel("Normalized intensity")
        ax.grid(alpha=0.18)
        ax.legend(loc="upper right", fontsize=8)
        ax.set_title(sample, fontsize=13)

        for peak in ref_peaks:
            ax.axvline(peak, color="#c43c39", lw=0.9, ls="--", alpha=0.5)
            ax.text(peak, 1.03, f"{peak:.1f}", rotation=90, va="bottom", ha="center", fontsize=7, color="#c43c39")

        conf_color = {"high": "#1a7f37", "medium": "#b26a00", "low": "#b42318"}[conf]
        lines = [
            f"文件名: {sample}.txt",
            f"最佳候选: {row['best_formula']}",
            f"相/结构: {row['best_phase_or_structure']}",
            f"家族: {row['best_family']}",
            f"实测主峰(cm^-1): {row['observed_peaks_cm-1']}",
            f"参考峰位(cm^-1): {row['best_reference_peaks_cm-1']}",
            f"可信度: {conf} | 匹配分数: {row['score_cm-1']} | 匹配峰数: {row['match_count']}",
            f"文献: {row['source_citation']}",
            f"DOI: {row['source_doi']}",
        ]
        fig.text(0.09, 0.17, fill(lines[0], 120), fontsize=9, color="#222")
        fig.text(0.09, 0.145, fill(lines[1], 120), fontsize=9, color="#222")
        fig.text(0.09, 0.12, fill(lines[2], 120), fontsize=9, color="#222")
        fig.text(0.09, 0.095, fill(lines[3], 120), fontsize=9, color="#222")
        fig.text(0.09, 0.07, fill(lines[4], 120), fontsize=8.6, color="#222")
        fig.text(0.09, 0.045, fill(lines[5], 120), fontsize=8.6, color="#222")
        fig.text(0.09, 0.02, fill(lines[6], 120), fontsize=8.4, color=conf_color, fontweight="bold")
        fig.text(0.55, 0.045, fill(lines[7], 85), fontsize=8.0, color="#222")
        fig.text(0.55, 0.02, fill(lines[8], 85), fontsize=8.0, color="#222")

        out_path = out_root / conf / f"{safe_name(sample)}.png"
        fig.savefig(out_path, bbox_inches="tight")
        plt.close(fig)

        index_rows.append(
            {
                "sample": sample,
                "confidence": conf,
                "best_formula": row["best_formula"],
                "best_phase_or_structure": row["best_phase_or_structure"],
                "output_png": str(out_path),
            }
        )

    pd.DataFrame(index_rows).to_csv(out_root / "扩展相空间对比图索引_v1_20260507.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
