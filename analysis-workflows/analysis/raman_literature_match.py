from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd


@dataclass(frozen=True)
class Reference:
    material: str
    peaks: tuple[float, ...]
    citation: str
    doi: str
    url: str
    note: str = ""


REFERENCES: dict[str, Reference] = {
    "Te": Reference(
        material="trigonal Te",
        peaks=(92.0, 121.0, 141.0),
        citation="Lattice dynamics in chiral tellurium by linear and circularly polarized Raman spectroscopy, J. Mater. Chem. C 12, 2544 (2024)",
        doi="10.1039/D3TC04333A",
        url="https://doi.org/10.1039/D3TC04333A",
        note="Elemental tellurium usually gives strong bands near 121 and 141 cm^-1; this 2024 study uses 532 nm excitation and is the preferred Te reference for this batch.",
    ),
    "Se": Reference(
        material="trigonal / Se-rich selenium",
        peaks=(237.0, 250.0, 256.0),
        citation="Lucovsky et al., Solid State Commun. 5, 113 (1967); Savenije et al., J. Phys. Chem. C 121, 27946 (2017)",
        doi="10.1016/0038-1098(67)90006-3; 10.1021/acs.jpcc.7b05183",
        url="https://doi.org/10.1016/0038-1098(67)90006-3 ; https://doi.org/10.1021/acs.jpcc.7b05183",
        note="Trigonal Se is characterized by a strong peak near 237 cm^-1; Se-rich or amorphous/nanocrystalline selenium often gives intensity around 250-256 cm^-1.",
    ),
    "WS2": Reference(
        material="WS2",
        peaks=(176.0, 356.0, 418.0),
        citation="Berkdemir et al., Sci. Rep. 3, 1755 (2013)",
        doi="10.1038/srep01755",
        url="https://www.nature.com/articles/srep01755",
        note="Reference uses visible excitation; 176 cm^-1 is LA(M), 356 cm^-1 E2g^1, 418 cm^-1 A1g.",
    ),
    "WSe2": Reference(
        material="WSe2",
        peaks=(176.0, 250.0, 261.0, 309.0),
        citation="Sahin et al., Phys. Rev. B 87, 165409 (2013); recent 532 nm summaries corroborate 250/261 cm^-1",
        doi="10.1103/PhysRevB.87.165409",
        url="https://doi.org/10.1103/PhysRevB.87.165409",
        note="The dominant WSe2 first-order band is near 250 cm^-1; a 2LA band near 261 cm^-1 is common under visible excitation.",
    ),
    "WTe2": Reference(
        material="WTe2",
        peaks=(109.8, 119.6, 130.4, 139.1, 162.5, 208.4),
        citation="Jiang et al., Sci. Rep. 6, 19624 (2016)",
        doi="10.1038/srep19624",
        url="https://www.nature.com/articles/srep19624",
    ),
    "MoSe2": Reference(
        material="MoSe2",
        peaks=(242.0, 285.0),
        citation="Nam et al., Sci. Rep. 5, 17113 (2015)",
        doi="10.1038/srep17113",
        url="https://www.nature.com/articles/srep17113",
    ),
    "MoS2": Reference(
        material="MoS2",
        peaks=(383.0, 408.0),
        citation="Lee et al., ACS Nano 4, 2695 (2010)",
        doi="10.1021/nn1003937",
        url="https://doi.org/10.1021/nn1003937",
    ),
    "NbS2": Reference(
        material="3R-NbS2",
        peaks=(281.0, 325.0, 382.0),
        citation="Starnberg et al., Solid State Commun. 31, 577 (1979)",
        doi="10.1016/0038-1098(79)90256-4",
        url="https://doi.org/10.1016/0038-1098(79)90256-4",
    ),
    "NbTe2": Reference(
        material="NbTe2",
        peaks=(60.5, 84.0, 100.5, 109.8),
        citation="Barajas-Aguilar et al., Sci. Rep. 8, 16984 (2018)",
        doi="10.1038/s41598-018-35308-4",
        url="https://www.nature.com/articles/s41598-018-35308-4",
        note="Modern summary paper reports a strong peak at 84 cm^-1 plus weaker modes near 60.5 and 100.5 cm^-1.",
    ),
    "TaSe2": Reference(
        material="2H-TaSe2",
        peaks=(137.0, 140.0, 208.0, 235.0),
        citation="Hajiyev et al., Sci. Rep. 3, 2593 (2013)",
        doi="10.1038/srep02593",
        url="https://www.nature.com/articles/srep02593",
        note="137 cm^-1 is E1g in thin supported flakes; 208 and 235 cm^-1 are the main E2g/A1g features; ~140 cm^-1 broad two-phonon band is common.",
    ),
    "ZrSe2": Reference(
        material="ZrSe2",
        peaks=(145.8, 195.5, 243.1, 267.6),
        citation="Mañas-Valero et al., Appl. Sci. 6, 264 (2016)",
        doi="10.3390/app6090264",
        url="https://www.mdpi.com/2076-3417/6/9/264",
        note="145.8 and 195.5 cm^-1 are the main Eg/A1g modes; ~243 and ~268 cm^-1 are reported higher-energy features.",
    ),
    "ZrTe2": Reference(
        material="ZrTe2",
        peaks=(109.3, 145.2),
        citation="Muhammad et al., Mater. Chem. Phys. 276, 125302 (2022)",
        doi="10.1016/j.matchemphys.2021.125302",
        url="https://doi.org/10.1016/j.matchemphys.2021.125302",
    ),
    "HfSe2": Reference(
        material="HfSe2",
        peaks=(150.0, 200.0),
        citation="Recent atomically thin HfX2 Raman summary; values consistent with Hf_xTi_1-xSe2 mixed-crystal work",
        doi="10.48550/arXiv.2408.12989",
        url="https://www.researchgate.net/publication/383259862_Raman_spectroscopy_of_atomically_thin_HfX2_XS_Se",
        note="HfSe2 is commonly reported near ~150 cm^-1 (Eg) and ~200 cm^-1 (A1g).",
    ),
    "VSe2": Reference(
        material="1T-VSe2",
        peaks=(206.0, 257.0, 332.0),
        citation="Pandey et al., Phys. Rev. Research 2, 033118 (2020)",
        doi="10.1103/PhysRevResearch.2.033118",
        url="https://doi.org/10.1103/PhysRevResearch.2.033118",
    ),
    "Sb2Se3": Reference(
        material="Sb2Se3",
        peaks=(117.0, 155.0, 185.0, 192.0, 205.0, 212.0, 213.0),
        citation="Fleck et al., J. Mater. Chem. A 8, 8337 (2020)",
        doi="10.1039/D0TA01783C",
        url="https://doi.org/10.1039/D0TA01783C",
    ),
    "Sb2Te3": Reference(
        material="Sb2Te3",
        peaks=(69.7, 112.7, 166.7),
        citation="Ma et al., Commun. Mater. 3, 68 (2022)",
        doi="10.1038/s43246-022-00292-w",
        url="https://www.nature.com/articles/s43246-022-00292-w",
    ),
    "TiS2": Reference(
        material="1T-TiS2",
        peaks=(232.0, 336.0),
        citation="Chattopadhyay et al., Solid State Commun. 28, 109 (1978)",
        doi="10.1016/0038-1098(78)90338-1",
        url="https://doi.org/10.1016/0038-1098(78)90338-1",
    ),
    "TiSe2": Reference(
        material="1T-TiSe2 / CDW-related TiSe2",
        peaks=(78.0, 119.0, 134.0, 201.0, 250.0),
        citation="Sugai et al., Solid State Commun. 35, 433 (1980); laser-induced Se migration in TiSe2 also adds ~250 cm^-1 features",
        doi="10.1016/0038-1098(80)90175-1; 10.1063/1.4976745",
        url="https://doi.org/10.1016/0038-1098(80)90175-1 ; https://doi.org/10.1063/1.4976745",
        note="Room-temperature pristine TiSe2 is better known for higher-frequency A1g/Eg modes, while low-temperature CDW-folded modes and Se segregation can add lower or ~250 cm^-1 features.",
    ),
}


SYSTEM_CANDIDATES: dict[str, tuple[str, ...]] = {
    "Co-Te": ("Te", "Sb2Te3", "WTe2"),
    "Cr-Se": ("Se", "VSe2", "ZrSe2"),
    "Cr-Te": ("Te", "NbTe2", "WTe2"),
    "Ha-Te": ("Te", "WTe2"),
    "Hf-Se": ("HfSe2", "Se", "ZrSe2"),
    "Hf-Te": ("Te", "WTe2", "ZrTe2"),
    "Mn-Se": ("Se", "VSe2", "TiSe2"),
    "Mn-Te": ("Te", "Sb2Te3", "WTe2"),
    "Mo-S": ("MoS2", "WS2", "TiS2"),
    "Mo-Se": ("MoSe2", "Se", "WSe2"),
    "Mo-Te": ("Te", "WTe2", "NbTe2"),
    "Nb-S": ("NbS2", "TiS2", "MoS2"),
    "Nb-Te": ("NbTe2", "Te", "WTe2"),
    "Sb-Se": ("Sb2Se3", "Se", "VSe2"),
    "Sb-Te": ("Sb2Te3", "Te", "WTe2"),
    "Ta-Se": ("TaSe2", "Se", "VSe2"),
    "Ti-S": ("TiS2", "MoS2", "NbS2"),
    "Ti-Se": ("TiSe2", "Se", "HfSe2"),
    "Ti-Te": ("Te", "WTe2", "ZrTe2"),
    "V-Se": ("VSe2", "Se", "TaSe2"),
    "V-Te": ("Te", "WTe2", "NbTe2"),
    "W-S": ("WS2", "MoS2", "NbS2"),
    "W-Se": ("WSe2", "Se", "VSe2"),
    "W-Te": ("Te", "WTe2", "ZrTe2"),
    "Zr-Se": ("ZrSe2", "Se", "HfSe2"),
    "Zr-Te": ("ZrTe2", "Te", "WTe2"),
}


def parse_peaks(value: str) -> list[float]:
    if not isinstance(value, str) or not value.strip():
        return []
    return [float(part.strip()) for part in value.split(";") if part.strip()]


def system_from_sample(sample: str) -> str:
    match = re.match(r"([A-Za-z]+-+[A-Za-z]+)", sample)
    if not match:
        return sample
    parts = [p for p in match.group(1).split("-") if p]
    if len(parts) < 2:
        return sample
    return f"{parts[0].capitalize()}-{parts[1].capitalize()}"


def mean_nearest_distance(observed: list[float], reference: tuple[float, ...]) -> float:
    if not observed:
        return math.inf
    # average distance from the most informative observed peaks to literature peaks
    obs = observed[: min(len(observed), 4)]
    d1 = sum(min(abs(o - r) for r in reference) for o in obs) / len(obs)
    # require literature main peaks to also be represented
    ref_main = reference[: min(len(reference), 4)]
    d2 = sum(min(abs(r - o) for o in obs) for r in ref_main) / len(ref_main)
    return 0.55 * d1 + 0.45 * d2


def confidence_from_score(score: float, peak_count: int) -> str:
    if peak_count < 2:
        return "low"
    if score <= 10:
        return "high"
    if score <= 22:
        return "medium"
    return "low"


def has_peak(observed: list[float], target: float, tol: float) -> bool:
    return any(abs(p - target) <= tol for p in observed)


def classify_override(system: str, observed: list[float], best_key: str, best_score: float) -> tuple[str, str]:
    if not observed:
        return "No confident literature match", "low"

    if system.endswith("-Te"):
        if has_peak(observed, 121, 8) and has_peak(observed, 141, 8):
            return "Te-rich / trigonal Te-like", "high" if best_score <= 14 else "medium"
        if system == "Nb-Te" and has_peak(observed, 60.5, 8) and (has_peak(observed, 84, 10) or has_peak(observed, 100.5, 10) or has_peak(observed, 109.8, 10)):
            return "NbTe2-like", "high" if best_score <= 14 else "medium"
        if system == "Sb-Te" and has_peak(observed, 69.7, 8) and has_peak(observed, 112.7, 10):
            return "Sb2Te3-like", "medium"

    if system == "W-S" and has_peak(observed, 356, 18) and has_peak(observed, 418, 18):
        return "WS2-like", "high"
    if system == "W-Se" and has_peak(observed, 250, 15):
        return "WSe2-like", "medium" if best_score > 10 else "high"
    if system == "Zr-Se" and (has_peak(observed, 195.5, 12) or has_peak(observed, 243.1, 12)):
        return "ZrSe2-like", "medium"
    if system == "Hf-Se" and has_peak(observed, 200, 12):
        return "HfSe2-like", "medium"
    if system == "V-Se" and has_peak(observed, 206, 15) and has_peak(observed, 257, 15):
        return "VSe2-like", "medium"
    if system == "Sb-Se" and (has_peak(observed, 192, 12) or has_peak(observed, 205, 12) or has_peak(observed, 212, 12)):
        return "Sb2Se3-like", "medium"
    if system == "Nb-S" and has_peak(observed, 148, 12) and has_peak(observed, 382, 15):
        return "NbS2-like", "medium"

    if best_key == "Se" and any(230 <= p <= 260 for p in observed):
        return "Se-rich / selenium-like", "medium"
    if best_score > 35:
        return "No confident literature match", "low"

    return REFERENCES[best_key].material, confidence_from_score(best_score, len(observed))


def main() -> None:
    root = Path(r"D:\Software2\codex\元素Ramann\元素Raman\原始")
    summary_path = Path(r"D:\Software2\codex\analysis\raman_batch_20260507\raman_sample_summary.csv")
    out_dir = root

    df = pd.read_csv(summary_path)
    results: list[dict[str, object]] = []

    for row in df.to_dict(orient="records"):
        sample = str(row["sample"])
        system = system_from_sample(sample)
        observed = parse_peaks(str(row["top_peaks_cm-1"]))
        candidates = SYSTEM_CANDIDATES.get(system, tuple(REFERENCES))

        scored: list[tuple[str, float]] = []
        for key in candidates:
            ref = REFERENCES[key]
            score = mean_nearest_distance(observed, ref.peaks)
            scored.append((key, score))
        scored.sort(key=lambda item: item[1])
        best_key, best_score = scored[0]
        best_ref = REFERENCES[best_key]
        nearest_confidence = confidence_from_score(best_score, len(observed))
        recommended_assignment, confidence = classify_override(system, observed, best_key, best_score)

        note_parts: list[str] = []
        if best_key in {"Te", "Se"} and system not in {"Te", "Se"}:
            note_parts.append("Observed peaks are closer to elemental chalcogen / precipitation signatures than to a clean target compound.")
        if confidence == "low":
            note_parts.append("Match is tentative; recommended to inspect the raw spectrum and, if possible, cross-check with XRD/EDS.")
        if best_ref.note:
            note_parts.append(best_ref.note)

        top3 = scored[:3]
        results.append(
            {
                "sample": sample,
                "system": system,
                "observed_peaks_cm-1": "; ".join(f"{p:.1f}" for p in observed),
                "nearest_reference_material": best_ref.material,
                "recommended_assignment": recommended_assignment,
                "literature_peaks_cm-1": "; ".join(f"{p:.1f}" for p in best_ref.peaks),
                "match_score_cm-1": round(best_score, 2),
                "confidence": confidence,
                "nearest_reference_confidence": nearest_confidence,
                "top3_candidates": " | ".join(f"{REFERENCES[k].material} ({s:.1f})" for k, s in top3),
                "source_citation": best_ref.citation,
                "source_doi": best_ref.doi,
                "source_url": best_ref.url,
                "note": " ".join(note_parts),
            }
        )

    out_df = pd.DataFrame(results)
    out_df.to_csv(out_dir / "拉曼文献匹配表_20260507.csv", index=False, encoding="utf-8-sig")
    out_df.to_excel(out_dir / "拉曼文献匹配表_20260507.xlsx", index=False)

    # System overview
    overview = (
        out_df.groupby(["system", "recommended_assignment", "confidence"], dropna=False)
        .size()
        .reset_index(name="sample_count")
        .sort_values(["system", "sample_count"], ascending=[True, False])
    )
    overview.to_csv(out_dir / "拉曼文献匹配概览_20260507.csv", index=False, encoding="utf-8-sig")

    lines = [
        "# 拉曼文献匹配说明",
        "",
        "- 数据源：`原始` 目录下 104 个 `.txt` 拉曼谱。",
        "- 激光条件：按你的说明，按 532 nm 激光背景理解并优先采用可对应的可见光 Raman 文献。",
        "- 匹配逻辑：先做本地自动找峰，再与人工整理的文献峰位库比较，输出最近邻材料、文献峰位、DOI 和原始链接。",
        "- 重要限制：拉曼只能做“最接近的谱学匹配”，不能单独替代 XRD / EDS / XPS。低置信度样品我没有强行判相。",
        "",
        "## 高风险误判提醒",
        "",
        "- 多个 Te 体系样品更接近元素 Te 的 121/141 cm^-1 指纹，而不是干净的金属碲化物本征谱。",
        "- 多个 Se 体系样品存在接近 Se-rich / selenium precipitation 的峰位，尤其在 237-256 cm^-1 区间时需要警惕表面析硒。",
        "- 若同一体系不同样品给出不同匹配，优先怀疑混相、表面析出、氧化或测试功率引起的局部变化。",
        "",
        "## 主要输出文件",
        "",
        "- `拉曼文献匹配表_20260507.xlsx`：逐样品匹配表。",
        "- `拉曼文献匹配表_20260507.csv`：同内容 CSV 版本。",
        "- `拉曼文献匹配概览_20260507.csv`：按体系汇总。",
        "",
        "## 文献库范围",
        "",
    ]
    seen = set()
    for ref in REFERENCES.values():
        if ref.material in seen:
            continue
        seen.add(ref.material)
        lines.append(f"- {ref.material}: {ref.citation}; DOI {ref.doi}; {ref.url}")

    (out_dir / "拉曼文献匹配说明_20260507.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
