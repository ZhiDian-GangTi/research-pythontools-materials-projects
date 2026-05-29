from __future__ import annotations

from pathlib import Path
from textwrap import fill

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT1 = Path(r"D:\Software2\codex\元素Ramann\元素Raman\原始")
ROOT2 = Path(r"D:\Software2\codex\元素Ramann\20265.7")
OUT_DIR = Path(r"D:\Software2\codex\元素Ramann\Ti-Te专题_20260508")


def read_spectrum(path: Path) -> tuple[np.ndarray, np.ndarray]:
    df = pd.read_csv(path, sep=r"\s+", engine="python")
    x = df.iloc[:, 0].to_numpy(dtype=float)
    y = df.iloc[:, 1].to_numpy(dtype=float)
    order = np.argsort(x)
    return x[order], y[order]


def normalize(y: np.ndarray) -> np.ndarray:
    ymin = float(np.min(y))
    ymax = float(np.max(y))
    if ymax <= ymin:
        return np.zeros_like(y)
    return (y - ymin) / (ymax - ymin)


def pick_file(sample: str) -> Path | None:
    p1 = ROOT1 / f"{sample}.txt"
    if p1.exists():
        return p1
    p2 = ROOT2 / f"{sample}.txt"
    if p2.exists():
        return p2
    return None


def family_from_peaks(peaks: list[float]) -> str:
    if sum(1 for p in peaks if 118 <= p <= 145) >= 2:
        return "A: Te-rich 120/140 family"
    if any(80 <= p <= 90 for p in peaks) and any(170 <= p <= 190 for p in peaks):
        return "B: TiTe2-related family"
    if any(165 <= p <= 185 for p in peaks) and any(285 <= p <= 310 for p in peaks):
        return "C: Ti-Te complex family"
    if any(220 <= p <= 260 for p in peaks) and any(390 <= p <= 430 for p in peaks):
        return "D: broad high-frequency complex family"
    if any(280 <= p <= 340 for p in peaks):
        return "E: 300 cm^-1-bearing complex family"
    return "F: unresolved low-frequency family"


def parse_peaks(value: str) -> list[float]:
    if not isinstance(value, str) or not value.strip():
        return []
    vals = []
    for token in value.split(";"):
        token = token.strip()
        try:
            vals.append(float(token))
        except ValueError:
            pass
    return vals


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    src1 = pd.read_csv(ROOT1 / "峰位优先重做_v2_20260507" / "峰位优先重匹配_v2.csv")
    src2 = pd.read_csv(ROOT2 / "峰位优先重做_v2_20260507" / "峰位优先重匹配_v2.csv")
    df = pd.concat([src1, src2], ignore_index=True)
    df = df[df["system"] == "Ti-Te"].copy()
    df["peak_list"] = df["observed_peaks_cm-1"].map(parse_peaks)
    df["family_group"] = df["peak_list"].map(family_from_peaks)
    df["source_folder"] = df["sample"].map(lambda s: "原始" if (ROOT1 / f"{s}.txt").exists() else "20265.7")
    df = df.sort_values(["family_group", "sample"])
    df.drop(columns=["peak_list"], inplace=True)

    df.to_csv(OUT_DIR / "Ti-Te专题汇总_20260508.csv", index=False, encoding="utf-8-sig")

    overview = (
        df.groupby(["family_group", "best_formula", "best_phase_or_structure"], dropna=False)
        .size()
        .reset_index(name="sample_count")
        .sort_values(["family_group", "sample_count"], ascending=[True, False])
    )
    overview.to_csv(OUT_DIR / "Ti-Te专题分组概览_20260508.csv", index=False, encoding="utf-8-sig")

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    families = df["family_group"].unique().tolist()
    for fam in families:
        fam_df = df[df["family_group"] == fam].copy()
        fig, axes = plt.subplots(len(fam_df), 1, figsize=(10, 2.7 * len(fam_df)), dpi=140, squeeze=False)
        for ax, (_, row) in zip(axes[:, 0], fam_df.iterrows(), strict=False):
            txt = pick_file(str(row["sample"]))
            if txt is None:
                continue
            x, y = read_spectrum(txt)
            mask = (x >= 50) & (x <= 450)
            x = x[mask]
            y = normalize(y[mask])
            ax.plot(x, y, color="#124e78", lw=1.2)
            ax.set_xlim(50, 450)
            ax.set_ylim(-0.02, 1.05)
            ax.grid(alpha=0.16)
            title = f"{row['sample']} | {row['best_formula']} | {row['confidence']}"
            ax.set_title(title, fontsize=10, loc="left")
            peak_text = str(row["observed_peaks_cm-1"])
            ax.text(0.99, 0.92, peak_text, ha="right", va="top", transform=ax.transAxes, fontsize=8, color="#333")
            ax.set_ylabel("Norm.")
        axes[-1, 0].set_xlabel("Raman shift (cm$^{-1}$)")
        fig.suptitle(fam, fontsize=13, y=0.995)
        fig.tight_layout()
        safe = fam.replace(":", "").replace("/", "-")
        fig.savefig(OUT_DIR / f"{safe}.png", bbox_inches="tight")
        plt.close(fig)

    # master overlay for selected representative complex-family spectra
    complex_samples = [
        "Ti-Te-1-2",
        "Ti-Te-10-2",
        "Ti-Te-10-6",
        "Ti-Te-50-6",
        "ti-te-1-2",
        "ti-te-5-2",
        "Ti-Te-5-3-",
    ]
    fig, ax = plt.subplots(figsize=(10, 6), dpi=150)
    plotted = 0
    for sample in complex_samples:
        txt = pick_file(sample)
        if txt is None:
            continue
        x, y = read_spectrum(txt)
        mask = (x >= 50) & (x <= 450)
        x = x[mask]
        y = normalize(y[mask])
        ax.plot(x, y + plotted * 1.1, lw=1.1, label=sample)
        plotted += 1
    ax.set_xlim(50, 450)
    ax.set_xlabel("Raman shift (cm$^{-1}$)")
    ax.set_ylabel("Offset normalized intensity")
    ax.grid(alpha=0.16)
    ax.legend(fontsize=8, ncol=2)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "Ti-Te复杂谱族并排总览_20260508.png", bbox_inches="tight")
    plt.close(fig)

    note_lines = [
        "# Ti-Te 专题说明",
        "",
        "- 目的：把 Ti-Te 样品从整批分析中单独抽出，先按谱型分族，再讨论可能相。",
        "- 当前分族逻辑：",
        "A 族：120/140 cm^-1 主导，优先视作 Te-rich。",
        "B 族：同时带 ~84-85 和 ~182 cm^-1，优先视作 TiTe2-related。",
        "C 族：同时出现 ~170-180 和 ~290-310 cm^-1，优先视作复杂 Ti-Te telluride family。",
        "D 族：包含 ~230-260 和 ~390-430 cm^-1 的高频复杂族。",
        "E 族：含 ~300 cm^-1 但不落入前几类。",
        "F 族：其余低频未决样品。",
        "",
        "- 现阶段最重要结论：Ti-Te 不止一类谱，至少分成 Te-rich 家族和复杂非 1:2 telluride 家族。",
        "- TiTe2 现在有 Raman 直接证据：10.1088/1674-1056/ac306a，核心线索是 K mode ~84.5 cm^-1 和 Eu mode ~182.5 cm^-1。",
        "- 对 Ti-Te-50-6，当前不建议继续写成简单 Te-rich；更合理的是复杂 Ti-Te telluride candidate。",
    ]
    (OUT_DIR / "README.md").write_text("\n".join(note_lines), encoding="utf-8")


if __name__ == "__main__":
    main()
