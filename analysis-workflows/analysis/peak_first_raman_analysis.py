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


def baseline_correct_telluride_relaxed(y: np.ndarray) -> np.ndarray:
    base = gaussian_filter1d(minimum_filter1d(y, size=81, mode="nearest"), sigma=10)
    corrected = y - base
    corrected[corrected < 0] = 0
    smoothed = savgol_filter(corrected, 9, 2)
    smoothed[smoothed < 0] = 0
    return smoothed


def pick_peaks(x: np.ndarray, y: np.ndarray) -> list[float]:
    prom = max(float(y.max()) * 0.08, float(np.percentile(y, 90)) * 0.4)
    idx, props = find_peaks(y, prominence=prom, distance=8)
    order = np.argsort(props["prominences"])[::-1]
    return [float(x[idx[i]]) for i in order[:6]]


def pick_peaks_relaxed(x: np.ndarray, y: np.ndarray) -> list[float]:
    prom = max(float(y.max()) * 0.03, float(np.percentile(y, 85)) * 0.18)
    idx, props = find_peaks(y, prominence=prom, distance=6)
    order = np.argsort(props["prominences"])[::-1]
    return [float(x[idx[i]]) for i in order[:10]]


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


def has_peak(peaks: list[float], target: float, tol: float = 10.0) -> bool:
    return any(abs(p - target) <= tol for p in peaks)


def count_in_range(peaks: list[float], lo: float, hi: float) -> int:
    return sum(1 for p in peaks if lo <= p <= hi)


def normalize(y: np.ndarray) -> np.ndarray:
    ymin = float(y.min())
    ymax = float(y.max())
    if ymax <= ymin:
        return np.zeros_like(y)
    return (y - ymin) / (ymax - ymin)


def synthetic_reference(x: np.ndarray, peaks: list[float], sigma: float = 7.5) -> np.ndarray:
    y = np.zeros_like(x, dtype=float)
    for peak in peaks:
        y += np.exp(-0.5 * ((x - peak) / sigma) ** 2)
    if y.max() <= 0:
        return y
    return y / y.max()


def mean_nearest_distance(observed: list[float], reference: list[float]) -> float:
    if not observed or not reference:
        return math.inf
    obs = observed[: min(6, len(observed))]
    d1 = sum(min(abs(o - r) for r in reference) for o in obs) / len(obs)
    ref_to_obs = sorted(min(abs(r - o) for o in obs) for r in reference[: min(8, len(reference))])
    k = min(len(obs), len(ref_to_obs), 4)
    d2 = sum(ref_to_obs[:k]) / k
    return 0.65 * d1 + 0.35 * d2


def match_count(observed: list[float], reference: list[float], tol: float = 12.0) -> int:
    return sum(1 for o in observed[:6] if any(abs(o - r) <= tol for r in reference))


def make_ref(formula: str, phase: str, family: str, peaks: list[float], citation: str, doi: str, url: str, confidence: str, note: str = "") -> dict[str, object]:
    return {
        "best_formula": formula,
        "best_phase_or_structure": phase,
        "best_family": family,
        "best_reference_peaks_cm-1": "; ".join(f"{p:.1f}" for p in peaks),
        "source_citation": citation,
        "source_doi": doi,
        "source_url": url,
        "confidence": confidence,
        "note": note,
    }


def rule_based_match(system: str, peaks: list[float]) -> dict[str, object] | None:
    # Tellurium-dominated family first: if 120/140 controls the spectrum,
    # do not drift to chemically plausible but Raman-incompatible phases.
    if system.endswith("-Te"):
        if (has_peak(peaks, 121, 8) and has_peak(peaks, 141, 8)) or (
            count_in_range(peaks, 118, 145) >= 2 and not has_peak(peaks, 208, 12)
        ):
            return make_ref(
                "Te-rich",
                "trigonal Te / Te-dominant mixed spectrum",
                "elemental chalcogen or precipitate-dominant",
                [92.0, 121.0, 141.0],
                "Lattice dynamics in chiral tellurium by linear and circularly polarized Raman spectroscopy, J. Mater. Chem. C 12, 2544 (2024)",
                "10.1039/D3TC04333A",
                "https://doi.org/10.1039/D3TC04333A",
                "high",
                "120/140 cm^-1 dominates the spectrum, so Te-rich is prioritized over metal tellurides with incompatible Raman peaks.",
            )

    if system == "Nb-Te":
        if has_peak(peaks, 60.5, 8) and (has_peak(peaks, 84, 10) or has_peak(peaks, 100.5, 10) or has_peak(peaks, 109, 10)):
            conf = "high" if count_in_range(peaks, 55, 112) >= 3 else "medium"
            return make_ref(
                "NbTe2",
                "distorted 1T-like",
                "distorted TMD",
                [60.5, 84.0, 100.5, 109.8],
                "Barajas-Aguilar et al., Sci. Rep. 8, 16984 (2018)",
                "10.1038/s41598-018-35308-4",
                "https://www.nature.com/articles/s41598-018-35308-4",
                conf,
            )
        if count_in_range(peaks, 120, 170) >= 2 and (has_peak(peaks, 198, 12) or has_peak(peaks, 215, 12) or has_peak(peaks, 236, 14)):
            return make_ref(
                "NbTe4",
                "quasi-1D chain-like",
                "tetrachalcogenide / quasi-1D",
                [126.3, 138.8, 146.1, 157.5, 165.8, 197.9, 215.5],
                "Thompson et al., Inorg. Chem. 63, 16815 (2024)",
                "10.1021/acs.inorgchem.4c02547",
                "https://doi.org/10.1021/acs.inorgchem.4c02547",
                "medium",
            )

    if system == "W-Te":
        if count_in_range(peaks, 108, 145) >= 2 and (has_peak(peaks, 162, 12) or has_peak(peaks, 208, 12)):
            return make_ref(
                "WTe2",
                "Td / 1T'",
                "distorted TMD",
                [109.8, 119.6, 130.4, 139.1, 162.5, 208.4],
                "Song et al., Sci. Rep. 6, 29254 (2016)",
                "10.1038/srep29254",
                "https://www.nature.com/articles/srep29254",
                "medium",
            )

    if system == "Sb-Te":
        if has_peak(peaks, 69.7, 8) and (has_peak(peaks, 112.7, 10) or has_peak(peaks, 166.7, 12)):
            conf = "high" if sum([has_peak(peaks, 69.7, 8), has_peak(peaks, 112.7, 10), has_peak(peaks, 166.7, 12)]) >= 2 else "medium"
            return make_ref(
                "Sb2Te3",
                "rhombohedral",
                "binary chalcogenide",
                [69.7, 112.7, 166.7],
                "Ma et al., Commun. Mater. 3, 68 (2022)",
                "10.1038/s43246-022-00292-w",
                "https://www.nature.com/articles/s43246-022-00292-w",
                conf,
            )

    if system == "Nb-S":
        if has_peak(peaks, 148, 10) and (has_peak(peaks, 353, 12) or has_peak(peaks, 383, 12)):
            conf = "high" if sum([has_peak(peaks, 148, 10), has_peak(peaks, 353, 12), has_peak(peaks, 383, 12)]) >= 3 else "medium"
            return make_ref(
                "NbS3",
                "triclinic / monoclinic chain-like",
                "TMTC / quasi-1D",
                [106, 151, 195, 255, 299, 391, 571],
                "Pressure-Induced Re-entrant transition in NbS3 Phases: Combined Raman Scattering and X-ray Diffraction Study (2019)",
                "10.48550/arXiv.1909.06555",
                "https://arxiv.org/abs/1909.06555",
                conf,
            )

    if system == "Ti-S":
        if has_peak(peaks, 299, 12) and has_peak(peaks, 370, 12):
            conf = "high" if has_peak(peaks, 176, 12) else "medium"
            return make_ref(
                "TiS3",
                "monoclinic chain-like",
                "TMTC / quasi-1D",
                [176, 298, 370, 556],
                "Wu et al., Nat. Commun. 7, 12952 (2016)",
                "10.1038/ncomms12952",
                "https://www.nature.com/articles/ncomms12952",
                conf,
            )

    if system == "Ti-Te":
        if count_in_range(peaks, 118, 145) >= 2:
            return make_ref(
                "Te-rich",
                "trigonal Te / Te-dominant mixed spectrum",
                "elemental chalcogen or precipitate-dominant",
                [92.0, 121.0, 141.0],
                "Lattice dynamics in chiral tellurium by linear and circularly polarized Raman spectroscopy, J. Mater. Chem. C 12, 2544 (2024)",
                "10.1039/D3TC04333A",
                "https://doi.org/10.1039/D3TC04333A",
                "high",
                "120/140 cm^-1 dominates the spectrum, so Te-rich is prioritized.",
            )
        if len(peaks) >= 4 and (has_peak(peaks, 173, 15) or has_peak(peaks, 203, 15) or has_peak(peaks, 219, 15) or has_peak(peaks, 293, 15)):
            return make_ref(
                "Ti-Te complex telluride candidate",
                "unresolved non-Te-rich multiplet; possible TiTe3/Ti-Te chain-family or mixed phase",
                "telluride candidate / unresolved",
                peaks[:6],
                "Stabilization of NbTe3, VTe3, and TiTe3 via Nanotube Encapsulation, J. Am. Chem. Soc. 143, 4563 (2021)",
                "10.1021/jacs.0c10175",
                "https://doi.org/10.1021/jacs.0c10175",
                "medium",
                "Used as a conservative placeholder because the spectrum is clearly multi-peak and not consistent with a simple Te-rich assignment, but a direct Ti-Te Raman reference set is still missing.",
            )

    if system == "W-Se":
        if count_in_range(peaks, 245, 252) >= 1 and (has_peak(peaks, 364, 14) or has_peak(peaks, 378, 14) or has_peak(peaks, 395, 14)):
            mc = sum([count_in_range(peaks, 245, 252) >= 1, has_peak(peaks, 364, 14) or has_peak(peaks, 378, 14) or has_peak(peaks, 395, 14), has_peak(peaks, 132, 12) or has_peak(peaks, 168, 12)])
            conf = "high" if mc >= 2 and (has_peak(peaks, 364, 14) and count_in_range(peaks, 245, 252) >= 1) else "medium"
            return make_ref(
                "WSe2",
                "bulk / multilayer 2H",
                "TMD",
                [132, 223, 240, 250, 264, 351, 378, 401],
                "Commun. Phys. 3, 198 (2020)",
                "10.1038/s42005-019-0277-7",
                "https://www.nature.com/articles/s42005-019-0277-7",
                conf,
            )

    if system == "Ta-Se":
        if (has_peak(peaks, 205, 15) and has_peak(peaks, 245, 15)) or (has_peak(peaks, 117, 12) and has_peak(peaks, 237, 15)):
            conf = "high" if has_peak(peaks, 205, 15) and has_peak(peaks, 245, 15) and has_peak(peaks, 117, 15) else "medium"
            return make_ref(
                "TaSe3",
                "quasi-1D chain-like",
                "TMTC / quasi-1D",
                [128, 141, 164, 177, 186, 217, 237],
                "Thickness-Dependence Electrical Characterization of the One-Dimensional van der Waals TaSe3 Crystal (2019)",
                "10.3390/ma12152462",
                "https://www.mdpi.com/1996-1944/12/15/2462",
                conf,
            )
        if has_peak(peaks, 208, 14) or has_peak(peaks, 235, 14):
            return make_ref(
                "2H-TaSe2",
                "2H",
                "TMD",
                [137, 208, 235],
                "Tsang et al., Phys. Rev. B 16, 4239 (1977)",
                "10.1103/PhysRevB.16.4239",
                "https://doi.org/10.1103/PhysRevB.16.4239",
                "medium",
            )

    if system == "Zr-Se":
        if has_peak(peaks, 178, 14) and has_peak(peaks, 235, 14):
            return make_ref(
                "ZrSe3",
                "quasi-1D chain-like",
                "TMTC / quasi-1D",
                [178, 235, 302],
                "Osada et al., J. Phys. Chem. C 120, 4653 (2016)",
                "10.1021/acs.jpcc.5b12441",
                "https://doi.org/10.1021/acs.jpcc.5b12441",
                "medium",
            )
        if has_peak(peaks, 194, 12) or has_peak(peaks, 245, 12):
            conf = "medium"
            if has_peak(peaks, 194, 12) and has_peak(peaks, 245, 12):
                conf = "high"
            return make_ref(
                "ZrSe2",
                "1T",
                "TMD",
                [145.8, 195.5, 243.1, 267.6],
                "Mañas-Valero et al., Appl. Sci. 6, 264 (2016)",
                "10.3390/app6090264",
                "https://www.mdpi.com/2076-3417/6/9/264",
                conf,
            )

    if system == "Mo-Se":
        if has_peak(peaks, 242, 12) and has_peak(peaks, 285, 14):
            return make_ref(
                "MoSe2",
                "2H / 3R / 1T polymorphs",
                "TMD",
                [242, 285],
                "Nam et al., Sci. Rep. 5, 17113 (2015)",
                "10.1038/srep17113",
                "https://www.nature.com/articles/srep17113",
                "medium",
            )
        if has_peak(peaks, 237, 12) or has_peak(peaks, 250, 12):
            return make_ref(
                "Se-rich",
                "selenium-like / Se precipitate dominated",
                "elemental chalcogen or precipitate-dominant",
                [237, 250, 256],
                "Sahota et al., ACS Appl. Nano Mater. 8, 7608 (2025)",
                "10.1021/acsanm.5c00308",
                "https://doi.org/10.1021/acsanm.5c00308",
                "medium",
            )

    if system == "V-Se":
        if has_peak(peaks, 206, 15) and has_peak(peaks, 257, 15):
            return make_ref(
                "VSe2",
                "1T",
                "TMD",
                [206, 257, 332],
                "Pandey et al., Phys. Rev. Research 2, 033118 (2020)",
                "10.1103/PhysRevResearch.2.033118",
                "https://doi.org/10.1103/PhysRevResearch.2.033118",
                "medium",
            )

    if system == "Mn-Se":
        if has_peak(peaks, 267, 12):
            return make_ref(
                "MnSe2",
                "pyrite-type",
                "binary selenide",
                [267],
                "Mueller & Lutz, Solid State Commun. 78, 469 (1991)",
                "10.1016/0038-1098(91)90706-2",
                "https://doi.org/10.1016/0038-1098(91)90706-2",
                "medium",
            )

    if system == "Mn-Te":
        if has_peak(peaks, 174, 10):
            return make_ref(
                "MnTe2",
                "pyrite-type",
                "binary telluride",
                [175, 179],
                "Mueller & Lutz, Solid State Commun. 78, 469 (1991)",
                "10.1016/0038-1098(91)90706-2",
                "https://doi.org/10.1016/0038-1098(91)90706-2",
                "medium",
            )

    if system == "Co-Te":
        if count_in_range(peaks, 118, 145) >= 2:
            return make_ref(
                "Te-rich",
                "trigonal Te / Te-dominant mixed spectrum",
                "elemental chalcogen or precipitate-dominant",
                [92.0, 121.0, 141.0],
                "Lattice dynamics in chiral tellurium by linear and circularly polarized Raman spectroscopy, J. Mater. Chem. C 12, 2544 (2024)",
                "10.1039/D3TC04333A",
                "https://doi.org/10.1039/D3TC04333A",
                "high",
                "120/140 cm^-1 dominates this Co-Te-like spectrum, so Te-rich is preferred over Co tellurides with non-overlapping Raman peaks.",
            )

    return None


def fallback_candidate_match(system: str, peaks: list[float], candidates: pd.DataFrame) -> dict[str, object]:
    pool = candidates[candidates["system"] == system].copy()
    if pool.empty:
        return make_ref("", "", "", [], "", "", "", "low")
    scored = []
    for cand in pool.to_dict(orient="records"):
        ref = cand["ref_peaks"]
        score = mean_nearest_distance(peaks, ref)
        mc = match_count(peaks, ref)
        scored.append((score, -mc, cand))
    scored.sort(key=lambda t: (t[0], t[1], t[2]["formula"]))
    score, neg_mc, cand = scored[0]
    mc = -neg_mc
    conf = "high" if mc >= 4 and score <= 16 else "medium" if (mc >= 2 and score <= 28) else "low"
    return {
        "best_formula": cand["formula"],
        "best_phase_or_structure": cand["phase_or_structure"],
        "best_family": cand["family"],
        "best_reference_peaks_cm-1": cand["representative_raman_peaks_cm1"],
        "source_citation": cand["source_citation"],
        "source_doi": cand["source_doi"],
        "source_url": cand["source_url"],
        "confidence": conf,
        "note": "Fallback candidate match; review manually if chemistry and Raman region disagree.",
        "score_cm-1": round(score, 2),
        "match_count": mc,
        "top_candidates": " || ".join(
            f"{c['formula']} | {c['phase_or_structure']} ({s:.1f}, m={-m})" for s, m, c in scored[:5]
        ),
    }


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
        if system.endswith("-Te") and len(observed) <= 2:
            corrected_relaxed = baseline_correct_telluride_relaxed(yw)
            relaxed = pick_peaks_relaxed(xw, corrected_relaxed)
            if len(relaxed) > len(observed):
                observed = relaxed

        hit = rule_based_match(system, observed)
        if hit is None:
            hit = fallback_candidate_match(system, observed, candidates)
        else:
            ref_peaks = parse_peaks(str(hit["best_reference_peaks_cm-1"]))
            hit["score_cm-1"] = round(mean_nearest_distance(observed, ref_peaks), 2) if ref_peaks else ""
            hit["match_count"] = match_count(observed, ref_peaks) if ref_peaks else 0
            hit["top_candidates"] = f"{hit['best_formula']} | {hit['best_phase_or_structure']} (rule-based)"

        rows.append(
            {
                "sample": txt_path.stem,
                "system": system,
                "observed_peaks_cm-1": "; ".join(f"{p:.1f}" for p in observed),
                **hit,
            }
        )

        ref_peaks = parse_peaks(str(hit["best_reference_peaks_cm-1"]))
        if ref_peaks:
            ym = normalize(yw)
            yr = synthetic_reference(xw, ref_peaks)
            fig = plt.figure(figsize=(10, 7.0), dpi=110)
            ax = fig.add_axes([0.09, 0.24, 0.88, 0.70])
            ax.plot(xw, ym, color="#124e78", lw=1.5, label="Measured spectrum (normalized)")
            ax.plot(xw, yr, color="#c43c39", lw=1.7, label="Peak-first reference")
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
            conf = str(hit["confidence"])
            conf_color = {"high": "#1a7f37", "medium": "#b26a00", "low": "#b42318"}[conf]
            lines = [
                f"文件名: {txt_path.name}",
                f"峰位优先最佳候选: {hit['best_formula']}",
                f"相/结构: {hit['best_phase_or_structure']}",
                f"实测主峰(cm^-1): {'; '.join(f'{p:.1f}' for p in observed)}",
                f"参考峰位(cm^-1): {hit['best_reference_peaks_cm-1']}",
                f"可信度: {conf} | 匹配分数: {hit['score_cm-1']} | 匹配峰数: {hit['match_count']}",
                f"文献: {hit['source_citation']}",
                f"DOI: {hit['source_doi']}",
            ]
            fig.text(0.09, 0.17, fill(lines[0], 120), fontsize=9, color="#222")
            fig.text(0.09, 0.145, fill(lines[1], 120), fontsize=9, color="#222")
            fig.text(0.09, 0.12, fill(lines[2], 120), fontsize=9, color="#222")
            fig.text(0.09, 0.095, fill(lines[3], 120), fontsize=8.6, color="#222")
            fig.text(0.09, 0.07, fill(lines[4], 120), fontsize=8.6, color="#222")
            fig.text(0.09, 0.045, fill(lines[5], 120), fontsize=8.4, color=conf_color, fontweight="bold")
            fig.text(0.09, 0.02, fill(lines[6], 120), fontsize=8.0, color="#222")
            fig.text(0.55, 0.02, fill(lines[7], 85), fontsize=8.0, color="#222")
            fig.savefig(plot_dir / conf / f"{txt_path.stem}.png", bbox_inches="tight")
            plt.close(fig)

    out_df = pd.DataFrame(rows)
    out_df.to_csv(out_dir / "峰位优先重匹配_v2.csv", index=False, encoding="utf-8-sig")
    overview = (
        out_df.groupby(["best_formula", "best_phase_or_structure", "confidence"], dropna=False)
        .size()
        .reset_index(name="sample_count")
        .sort_values(["confidence", "sample_count"], ascending=[True, False])
    )
    overview.to_csv(out_dir / "峰位优先重匹配概览_v2.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
