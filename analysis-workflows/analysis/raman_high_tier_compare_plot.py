from __future__ import annotations

from pathlib import Path
from textwrap import fill

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from raman_high_tier_rematch import REFS


ASSIGN_TO_REFKEY = {
    "Te-rich / trigonal Te-like": "Te",
    "Se-rich / selenium-like": "Se",
    "WS2-like": "WS2",
    "MoS2-like": "MoS2",
    "WSe2-like": "WSe2",
    "MoSe2-like": "MoSe2",
    "NbTe2-like": "NbTe2",
    "Sb2Te3-like": "Sb2Te3",
    "Sb2Se3-like": "Sb2Se3",
    "VSe2-like": "VSe2",
    "TiSe2-like": "TiSe2",
    "TaSe2-like": "TaSe2",
    "ZrSe2-like": "ZrSe2",
    "HfSe2-like": "HfSe2",
}


def read_spectrum(path: Path) -> tuple[np.ndarray, np.ndarray]:
    df = pd.read_csv(path, sep=r"\s+", engine="python")
    x = df.iloc[:, 0].to_numpy(dtype=float)
    y = df.iloc[:, 1].to_numpy(dtype=float)
    order = np.argsort(x)
    return x[order], y[order]


def normalize(y: np.ndarray) -> np.ndarray:
    y = np.asarray(y, dtype=float)
    ymin = float(y.min())
    ymax = float(y.max())
    if ymax <= ymin:
        return np.zeros_like(y)
    return (y - ymin) / (ymax - ymin)


def synthetic_reference(x: np.ndarray, peaks: tuple[float, ...], sigma: float = 7.5) -> np.ndarray:
    y = np.zeros_like(x, dtype=float)
    for peak in peaks:
        y += np.exp(-0.5 * ((x - peak) / sigma) ** 2)
    return normalize(y)


def safe_name(name: str) -> str:
    return "".join(ch if ch not in '<>:"/\\|?*' else "_" for ch in name)


def main() -> None:
    root = Path(r"D:\Software2\codex\元素Ramann\元素Raman\原始")
    match_csv = root / "拉曼高水平文献重匹配_20260507.csv"
    out_root = root / "拉曼高水平文献对比图_20260507"
    out_root.mkdir(exist_ok=True)
    for level in ("high", "medium", "low"):
        (out_root / level).mkdir(exist_ok=True)

    df = pd.read_csv(match_csv)

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    records = []

    for row in df.to_dict(orient="records"):
        sample = str(row["sample"])
        confidence = str(row["confidence"]).strip().lower()
        if confidence not in {"high", "medium", "low"}:
            confidence = "low"

        assignment = str(row["updated_assignment"]).strip()
        ref_key = ASSIGN_TO_REFKEY.get(assignment)
        if ref_key is None:
            continue

        ref = REFS[ref_key]
        txt_path = root / f"{sample}.txt"
        if not txt_path.exists():
            continue

        x, y = read_spectrum(txt_path)
        y_meas = normalize(y)
        y_ref = synthetic_reference(x, ref.peaks)

        fig = plt.figure(figsize=(10, 7.2), dpi=180)
        ax = fig.add_axes([0.09, 0.24, 0.88, 0.70])

        ax.plot(x, y_meas, color="#124e78", lw=1.5, label="Measured spectrum (normalized)")
        ax.plot(x, y_ref, color="#c43c39", lw=1.7, label="High-tier literature reference")
        ax.set_xlim(float(x.min()), float(x.max()))
        ax.set_ylim(-0.02, 1.12)
        ax.set_xlabel("Raman shift (cm$^{-1}$)")
        ax.set_ylabel("Normalized intensity")
        ax.grid(alpha=0.18)
        ax.legend(loc="upper right", fontsize=8)
        ax.set_title(sample, fontsize=13)

        for peak in ref.peaks:
            ax.axvline(peak, color="#c43c39", lw=0.9, ls="--", alpha=0.5)
            ax.text(
                peak,
                1.03,
                f"{peak:.1f}",
                rotation=90,
                va="bottom",
                ha="center",
                fontsize=7,
                color="#c43c39",
            )

        conf_color = {"high": "#1a7f37", "medium": "#b26a00", "low": "#b42318"}[confidence]
        lines = [
            f"文件名: {sample}.txt",
            f"新版推测物质: {assignment}",
            f"用于对比的文献材料: {ref.material}",
            f"可信度: {confidence}",
            f"期刊级别: {ref.tier}",
            f"文献峰位(cm^-1): {', '.join(f'{p:.1f}' for p in ref.peaks)}",
            f"文献来源: {ref.citation}",
            f"DOI: {ref.doi}",
        ]
        note = str(row.get("reference_note", "")).strip()
        if note and note.lower() != "nan":
            lines.append(f"备注: {note}")

        fig.text(0.09, 0.17, fill(lines[0], 120), fontsize=9, color="#222")
        fig.text(0.09, 0.145, fill(lines[1], 120), fontsize=9, color="#222")
        fig.text(0.09, 0.12, fill(lines[2], 120), fontsize=9, color="#222")
        fig.text(0.09, 0.095, fill(lines[3], 120), fontsize=9, color=conf_color, fontweight="bold")
        fig.text(0.09, 0.07, fill(lines[4], 120), fontsize=9, color="#222")
        fig.text(0.09, 0.045, fill(lines[5], 120), fontsize=8.5, color="#222")
        fig.text(0.09, 0.02, fill(lines[6], 120), fontsize=8.3, color="#222")
        fig.text(0.55, 0.02, fill(lines[7], 85), fontsize=8.1, color="#222")
        if len(lines) > 8:
            fig.text(0.55, 0.0, fill(lines[8], 85), fontsize=7.8, color="#444")

        out_path = out_root / confidence / f"{safe_name(sample)}.png"
        fig.savefig(out_path, bbox_inches="tight")
        plt.close(fig)

        records.append(
            {
                "sample": sample,
                "confidence": confidence,
                "assignment": assignment,
                "reference_material": ref.material,
                "journal_tier": ref.tier,
                "reference_peaks_cm-1": "; ".join(f"{p:.1f}" for p in ref.peaks),
                "source_citation": ref.citation,
                "source_doi": ref.doi,
                "output_png": str(out_path),
            }
        )

    pd.DataFrame(records).to_csv(out_root / "高水平对比图索引_20260507.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
