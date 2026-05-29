from __future__ import annotations

import math
import re
from pathlib import Path

import pandas as pd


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


def mean_nearest_distance(observed: list[float], reference: list[float]) -> float:
    if not observed or not reference:
        return math.inf
    obs = observed[: min(5, len(observed))]
    ref = reference[: min(8, len(reference))]
    d1 = sum(min(abs(o - r) for r in reference) for o in obs) / len(obs)
    ref_to_obs = sorted(min(abs(r - o) for o in obs) for r in ref)
    # Only compare the best-overlapping literature peaks so dense chain-compound spectra
    # are not over-penalized when the experiment shows a subset of modes.
    k = min(len(obs), len(ref_to_obs), 4)
    d2 = sum(ref_to_obs[:k]) / k
    return 0.65 * d1 + 0.35 * d2


def match_count(observed: list[float], reference: list[float], tol: float = 12.0) -> int:
    if not observed or not reference:
        return 0
    return sum(1 for o in observed[:5] if any(abs(o - r) <= tol for r in reference))


def confidence(score: float, matches: int) -> str:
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
    return "low"


def main() -> None:
    root = Path(r"D:\Software2\codex\元素Ramann\元素Raman\原始")
    sample_summary = Path(r"D:\Software2\codex\analysis\raman_batch_20260507\raman_sample_summary.csv")
    candidate_csv = root / "扩展相空间候选表_v1_20260507.csv"

    samples = pd.read_csv(sample_summary)
    candidates = pd.read_csv(candidate_csv)
    candidates = candidates[candidates["representative_raman_peaks_cm1"].fillna("").astype(str).str.strip() != ""].copy()
    candidates["ref_peaks"] = candidates["representative_raman_peaks_cm1"].map(parse_peaks)

    rows = []
    for rec in samples.to_dict(orient="records"):
        system = str(rec["system"])
        observed = parse_peaks(str(rec["top_peaks_cm-1"]))
        pool = candidates[candidates["system"] == system].copy()
        if pool.empty:
            rows.append(
                {
                    "sample": rec["sample"],
                    "system": system,
                    "observed_peaks_cm-1": rec["top_peaks_cm-1"],
                    "best_formula": "",
                    "best_phase_or_structure": "",
                    "best_family": "",
                    "best_reference_peaks_cm-1": "",
                    "score_cm-1": "",
                    "match_count": 0,
                    "confidence": "low",
                    "top_candidates": "",
                    "source_citation": "",
                    "source_doi": "",
                    "source_url": "",
                    "evidence_level": "",
                }
            )
            continue

        scored = []
        for cand in pool.to_dict(orient="records"):
            ref = cand["ref_peaks"]
            score = mean_nearest_distance(observed, ref)
            mc = match_count(observed, ref)
            scored.append((score, -mc, cand))
        scored.sort(key=lambda x: (x[0], x[1], x[2]["formula"]))
        best_score, neg_matches, best = scored[0]
        best_matches = -neg_matches
        conf = confidence(best_score, best_matches)
        if best["phase_or_structure"] and any(tag in str(best["phase_or_structure"]).lower() for tag in ["chain", "quasi-1d", "linear"]):
            if best_score <= 45 and best_matches >= 2:
                conf = "medium"

        top = []
        for score, neg_m, cand in scored[:5]:
            top.append(f"{cand['formula']} | {cand['phase_or_structure']} ({score:.1f}, m={-neg_m})")

        rows.append(
            {
                "sample": rec["sample"],
                "system": system,
                "observed_peaks_cm-1": rec["top_peaks_cm-1"],
                "best_formula": best["formula"],
                "best_phase_or_structure": best["phase_or_structure"],
                "best_family": best["family"],
                "best_reference_peaks_cm-1": best["representative_raman_peaks_cm1"],
                "score_cm-1": round(best_score, 2),
                "match_count": best_matches,
                "confidence": conf,
                "top_candidates": " || ".join(top),
                "source_citation": best["source_citation"],
                "source_doi": best["source_doi"],
                "source_url": best["source_url"],
                "evidence_level": best["evidence_level"],
            }
        )

    out_df = pd.DataFrame(rows)
    out_df.to_csv(root / "扩展相空间重匹配_v1_20260507.csv", index=False, encoding="utf-8-sig")

    overview = (
        out_df.groupby(["best_formula", "best_phase_or_structure", "confidence"], dropna=False)
        .size()
        .reset_index(name="sample_count")
        .sort_values(["confidence", "sample_count"], ascending=[True, False])
    )
    overview.to_csv(root / "扩展相空间重匹配概览_v1_20260507.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
