from __future__ import annotations

import argparse
import math
import re
from pathlib import Path
from textwrap import fill

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter1d, minimum_filter1d
from scipy.signal import find_peaks, savgol_filter


WAVE_MIN = 50.0
WAVE_MAX = 450.0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("input_dir", type=Path)
    p.add_argument("candidate_csv", type=Path)
    p.add_argument("output_dir", type=Path)
    return p.parse_args()


def read_spectrum(path: Path) -> tuple[np.ndarray, np.ndarray]:
    df = pd.read_csv(path, sep=r"\s+", engine="python")
    x = df.iloc[:, 0].to_numpy(dtype=float)
    y = df.iloc[:, 1].to_numpy(dtype=float)
    order = np.argsort(x)
    return x[order], y[order]


def normalize_system(stem: str) -> str:
    m = re.match(r"([A-Za-z]+)-*([A-Za-z]+)", stem)
    if not m:
        return stem
    return f"{m.group(1).capitalize()}-{m.group(2).capitalize()}"


def baseline_correct(y: np.ndarray) -> np.ndarray:
    base = gaussian_filter1d(minimum_filter1d(y, size=61, mode="nearest"), sigma=12)
    corrected = y - base
    corrected[corrected < 0] = 0
    smoothed = savgol_filter(corrected, 11, 3)
    smoothed[smoothed < 0] = 0
    return smoothed


def pick_peaks(x: np.ndarray, y: np.ndarray) -> list[float]:
    prom = max(float(y.max()) * 0.08, float(np.percentile(y, 90)) * 0.4)
    idx, props = find_peaks(y, prominence=prom, distance=8)
    order = np.argsort(props["prominences"])[::-1]
    return [float(x[idx[i]]) for i in order[:5]]


def parse_peaks(value: str) -> list[float]:
    if not isinstance(value, str) or not value.strip():
        return []
    out = []
    for token in value.split(";"):
        token = token.strip()
        m = re.search(r"-?\d+(?:\.\d+)?", token)
        if m:
            out.append(float(m.group(0)))
    return out


def mean_nearest_distance(observed: list[float], reference: list[float]) -> float:
    if not observed or not reference:
        return math.inf
    obs = observed[: min(5, len(observed))]
    ref = reference[: min(8, len(reference))]
    d1 = sum(min(abs(o - r) for r in reference) for o in obs) / len(obs)
    ref_to_obs = sorted(min(abs(r - o) for o in obs) for r in ref)
    k = min(len(obs), len(ref_to_obs), 4)
    d2 = sum(ref_to_obs[:k]) / k
    return 0.65 * d1 + 0.35 * d2


def match_count(observed: list[float], reference: list[float], tol: float = 12.0) -> int:
    return sum(1 for o in observed[:5] if any(abs(o - r) <= tol for r in reference))


def confidence(score: float, matches: int, phase: str) -> str:
    if matches >= 4 and score <= 16:
        return "high"
    if matches >= 3 and score <= 12:
        return "high"
    if matches >= 3 and score <= 40:
        return "medium"
    if matches >= 2 and score <= 28:
        return "medium"
    if matches >= 1 and score <= 18:
        return "medium"
    if any(tag in phase.lower() for tag in ["chain", "quasi-1d", "linear"]) and matches >= 2 and score <= 45:
        return "medium"
    return "low"


def synthetic_reference(x: np.ndarray, peaks: list[float], sigma: float = 7.5) -> np.ndarray:
    y = np.zeros_like(x, dtype=float)
    for peak in peaks:
        y += np.exp(-0.5 * ((x - peak) / sigma) ** 2)
    if y.max() <= 0:
        return y
    return y / y.max()


def normalize(y: np.ndarray) -> np.ndarray:
    ymin = float(y.min())
    ymax = float(y.max())
    if ymax <= ymin:
        return np.zeros_like(y)
    return (y - ymin) / (ymax - ymin)


def safe_name(name: str) -> str:
    return "".join(ch if ch not in '<>:"/\\|?*' else "_" for ch in name)


def main() -> None:
    args = parse_args()
    input_dir = args.input_dir
    candidate_csv = args.candidate_csv
    out_dir = args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    plot_dir = out_dir / "对比图"
    for level in ("high", "medium", "low"):
        (plot_dir / level).mkdir(parents=True, exist_ok=True)

    candidates = pd.read_csv(candidate_csv)
    candidates = candidates[candidates["representative_raman_peaks_cm1"].fillna("").astype(str).str.strip() != ""].copy()
    candidates["ref_peaks"] = candidates["representative_raman_peaks_cm1"].map(parse_peaks)

    rows = []
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    for txt_path in sorted(input_dir.glob("*.txt")):
        x, y = read_spectrum(txt_path)
        mask = (x >= WAVE_MIN) & (x <= WAVE_MAX)
        xw = x[mask]
        yw = y[mask]
        corrected = baseline_correct(yw)
        observed = pick_peaks(xw, corrected)
        system = normalize_system(txt_path.stem)
        pool = candidates[candidates["system"] == system].copy()

        best = None
        scored = []
        for cand in pool.to_dict(orient="records"):
            ref = cand["ref_peaks"]
            score = mean_nearest_distance(observed, ref)
            mc = match_count(observed, ref)
            scored.append((score, -mc, cand))
        scored.sort(key=lambda t: (t[0], t[1], t[2]["formula"] if t else ""))
        if scored:
            score, neg_mc, cand = scored[0]
            mc = -neg_mc
            conf = confidence(score, mc, str(cand["phase_or_structure"]))
            best = (score, mc, conf, cand)
            top_candidates = " || ".join(
                f"{c['formula']} | {c['phase_or_structure']} ({s:.1f}, m={-m})" for s, m, c in scored[:5]
            )
        else:
            best = (math.inf, 0, "low", {"formula": "", "phase_or_structure": "", "family": "", "representative_raman_peaks_cm1": "", "source_citation": "", "source_doi": "", "source_url": "", "evidence_level": ""})
            top_candidates = ""

        score, mc, conf, cand = best
        rows.append(
            {
                "sample": txt_path.stem,
                "system": system,
                "observed_peaks_cm-1": "; ".join(f"{p:.1f}" for p in observed),
                "best_formula": cand["formula"],
                "best_phase_or_structure": cand["phase_or_structure"],
                "best_family": cand["family"],
                "best_reference_peaks_cm-1": cand["representative_raman_peaks_cm1"],
                "score_cm-1": "" if math.isinf(score) else round(score, 2),
                "match_count": mc,
                "confidence": conf,
                "top_candidates": top_candidates,
                "source_citation": cand["source_citation"],
                "source_doi": cand["source_doi"],
                "source_url": cand["source_url"],
                "evidence_level": cand["evidence_level"],
            }
        )

        ref_peaks = parse_peaks(str(cand["representative_raman_peaks_cm1"]))
        if ref_peaks:
            ym = normalize(yw)
            yr = synthetic_reference(xw, ref_peaks)
            fig = plt.figure(figsize=(10, 7.2), dpi=140)
            ax = fig.add_axes([0.09, 0.24, 0.88, 0.70])
            ax.plot(xw, ym, color="#124e78", lw=1.5, label="Measured spectrum (normalized)")
            ax.plot(xw, yr, color="#c43c39", lw=1.7, label="Expanded candidate reference")
            ax.set_xlim(float(xw.min()), float(xw.max()))
            ax.set_ylim(-0.02, 1.12)
            ax.set_xlabel("Raman shift (cm$^{-1}$)")
            ax.set_ylabel("Normalized intensity")
            ax.grid(alpha=0.18)
            ax.legend(loc="upper right", fontsize=8)
            ax.set_title(txt_path.stem, fontsize=13)
            for peak in ref_peaks:
                ax.axvline(peak, color="#c43c39", lw=0.9, ls="--", alpha=0.5)
                ax.text(peak, 1.03, f"{peak:.1f}", rotation=90, va="bottom", ha="center", fontsize=7, color="#c43c39")
            conf_color = {"high": "#1a7f37", "medium": "#b26a00", "low": "#b42318"}[conf]
            lines = [
                f"文件名: {txt_path.name}",
                f"最佳候选: {cand['formula']}",
                f"相/结构: {cand['phase_or_structure']}",
                f"实测主峰(cm^-1): {'; '.join(f'{p:.1f}' for p in observed)}",
                f"参考峰位(cm^-1): {cand['representative_raman_peaks_cm1']}",
                f"可信度: {conf} | 匹配分数: {'' if math.isinf(score) else round(score,2)} | 匹配峰数: {mc}",
                f"文献: {cand['source_citation']}",
                f"DOI: {cand['source_doi']}",
            ]
            fig.text(0.09, 0.17, fill(lines[0], 120), fontsize=9, color="#222")
            fig.text(0.09, 0.145, fill(lines[1], 120), fontsize=9, color="#222")
            fig.text(0.09, 0.12, fill(lines[2], 120), fontsize=9, color="#222")
            fig.text(0.09, 0.095, fill(lines[3], 120), fontsize=8.6, color="#222")
            fig.text(0.09, 0.07, fill(lines[4], 120), fontsize=8.6, color="#222")
            fig.text(0.09, 0.045, fill(lines[5], 120), fontsize=8.4, color=conf_color, fontweight="bold")
            fig.text(0.09, 0.02, fill(lines[6], 120), fontsize=8.0, color="#222")
            fig.text(0.55, 0.02, fill(lines[7], 85), fontsize=8.0, color="#222")
            fig.savefig(plot_dir / conf / f"{safe_name(txt_path.stem)}.png", bbox_inches="tight")
            plt.close(fig)

    out_df = pd.DataFrame(rows)
    out_df.to_csv(out_dir / "扩展相空间重匹配.csv", index=False, encoding="utf-8-sig")
    overview = (
        out_df.groupby(["best_formula", "best_phase_or_structure", "confidence"], dropna=False)
        .size()
        .reset_index(name="sample_count")
        .sort_values(["confidence", "sample_count"], ascending=[True, False])
    )
    overview.to_csv(out_dir / "扩展相空间重匹配概览.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
