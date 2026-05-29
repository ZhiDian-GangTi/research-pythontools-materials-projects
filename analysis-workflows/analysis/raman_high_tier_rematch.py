from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import pandas as pd


def write_excel_with_fallback(df: pd.DataFrame, path: Path, fallback_suffix: str) -> Path:
    try:
        df.to_excel(path, index=False)
        return path
    except PermissionError:
        fallback = path.with_name(f"{path.stem}_{fallback_suffix}{path.suffix}")
        df.to_excel(fallback, index=False)
        return fallback


@dataclass(frozen=True)
class Ref:
    key: str
    material: str
    peaks: tuple[float, ...]
    citation: str
    doi: str
    url: str
    tier: str
    note: str = ""


REFS = {
    "Te": Ref(
        key="Te",
        material="trigonal Te",
        peaks=(92.0, 121.0, 141.0),
        citation="Lattice dynamics in chiral tellurium by linear and circularly polarized Raman spectroscopy, J. Mater. Chem. C 12, 2544 (2024)",
        doi="10.1039/D3TC04333A",
        url="https://doi.org/10.1039/D3TC04333A",
        tier="A",
        note="Strong 121/141 cm^-1 pair is the clearest Te-rich marker in this batch.",
    ),
    "Se": Ref(
        key="Se",
        material="selenium-like / Se-rich precipitation",
        peaks=(237.0, 250.0, 256.0),
        citation="Sahota et al., ACS Appl. Nano Mater. 8, 7608 (2025); oxidation-driven Se formation in HfSe2",
        doi="10.1021/acsanm.5c00308",
        url="https://doi.org/10.1021/acsanm.5c00308",
        tier="B",
        note="Used as a degradation / segregation marker rather than a target compound assignment.",
    ),
    "MoS2": Ref(
        key="MoS2",
        material="MoS2",
        peaks=(383.0, 408.0),
        citation="Lee et al., ACS Nano 4, 2695 (2010)",
        doi="10.1021/nn1003937",
        url="https://doi.org/10.1021/nn1003937",
        tier="A",
    ),
    "WS2": Ref(
        key="WS2",
        material="WS2",
        peaks=(176.0, 356.0, 418.0),
        citation="Berkdemir et al., Sci. Rep. 3, 1755 (2013)",
        doi="10.1038/srep01755",
        url="https://www.nature.com/articles/srep01755",
        tier="B",
    ),
    "WSe2": Ref(
        key="WSe2",
        material="WSe2",
        peaks=(250.0, 261.0),
        citation="Li et al., ACS Nano 10, 6836 (2016)",
        doi="10.1021/acsnano.6b02488",
        url="https://doi.org/10.1021/acsnano.6b02488",
        tier="A",
    ),
    "MoSe2": Ref(
        key="MoSe2",
        material="MoSe2",
        peaks=(242.0, 285.0),
        citation="Nam et al., Sci. Rep. 5, 17113 (2015)",
        doi="10.1038/srep17113",
        url="https://www.nature.com/articles/srep17113",
        tier="B",
    ),
    "WTe2": Ref(
        key="WTe2",
        material="WTe2",
        peaks=(109.8, 119.6, 130.4, 139.1, 162.5, 208.4),
        citation="Jiang et al., Sci. Rep. 6, 19624 (2016)",
        doi="10.1038/srep19624",
        url="https://www.nature.com/articles/srep19624",
        tier="B",
    ),
    "NbTe2": Ref(
        key="NbTe2",
        material="NbTe2",
        peaks=(60.5, 84.0, 100.5, 109.8),
        citation="Barajas-Aguilar et al., Sci. Rep. 8, 16984 (2018)",
        doi="10.1038/s41598-018-35308-4",
        url="https://www.nature.com/articles/s41598-018-35308-4",
        tier="B",
    ),
    "VSe2": Ref(
        key="VSe2",
        material="1T-VSe2",
        peaks=(206.0, 257.0, 332.0),
        citation="Pandey et al., Phys. Rev. Research 2, 033118 (2020)",
        doi="10.1103/PhysRevResearch.2.033118",
        url="https://doi.org/10.1103/PhysRevResearch.2.033118",
        tier="A",
    ),
    "TiSe2": Ref(
        key="TiSe2",
        material="1T-TiSe2",
        peaks=(134.0, 201.0),
        citation="Duong et al., ACS Nano 11, 1034 (2017)",
        doi="10.1021/acsnano.6b07737",
        url="https://doi.org/10.1021/acsnano.6b07737",
        tier="A",
        note="CDW-folded low-frequency features are not used here as primary matching peaks.",
    ),
    "TiS2": Ref(
        key="TiS2",
        material="TiS2",
        peaks=(219.0, 333.0),
        citation="Wilczyński et al., J. Phys. Chem. C 127, 19098 (2023); classic modes around 219/333 cm^-1",
        doi="10.1021/acs.jpcc.3c04701",
        url="https://doi.org/10.1021/acs.jpcc.3c04701",
        tier="A",
    ),
    "Sb2Se3": Ref(
        key="Sb2Se3",
        material="Sb2Se3",
        peaks=(117.0, 155.0, 185.0, 192.0, 205.0, 212.0),
        citation="Fleck et al., J. Mater. Chem. A 8, 8337 (2020)",
        doi="10.1039/D0TA01783C",
        url="https://doi.org/10.1039/D0TA01783C",
        tier="A",
    ),
    "Sb2Te3": Ref(
        key="Sb2Te3",
        material="Sb2Te3",
        peaks=(69.7, 112.7, 166.7),
        citation="Ma et al., Commun. Mater. 3, 68 (2022)",
        doi="10.1038/s43246-022-00292-w",
        url="https://www.nature.com/articles/s43246-022-00292-w",
        tier="A",
    ),
    "TaSe2": Ref(
        key="TaSe2",
        material="2H-TaSe2",
        peaks=(137.0, 208.0, 235.0),
        citation="Tsang et al., Phys. Rev. B 16, 4239 (1977)",
        doi="10.1103/PhysRevB.16.4239",
        url="https://research.ibm.com/publications/raman-spectroscopy-of-the-charge-density-wave-state-in-1t-and-2h-tase2",
        tier="A",
    ),
    "ZrSe2": Ref(
        key="ZrSe2",
        material="ZrSe2",
        peaks=(145.8, 195.5, 243.1, 267.6),
        citation="Mañas-Valero et al., Appl. Sci. 6, 264 (2016)",
        doi="10.3390/app6090264",
        url="https://www.mdpi.com/2076-3417/6/9/264",
        tier="C",
        note="Retained as fallback because a stronger direct Raman primary source was not found in this pass.",
    ),
    "HfSe2": Ref(
        key="HfSe2",
        material="HfSe2",
        peaks=(150.0, 200.0),
        citation="Cruz et al., MRS Commun. 8, 1108 (2018) plus recent ACS oxidation work for Se-rich degradation context",
        doi="10.1557/mrc.2018.185; 10.1021/acsanm.5c00308",
        url="https://doi.org/10.1557/mrc.2018.185 ; https://doi.org/10.1021/acsanm.5c00308",
        tier="C",
    ),
}


def parse_peaks(value: str) -> list[float]:
    if not isinstance(value, str) or not value.strip():
        return []
    return [float(part.strip()) for part in value.split(";") if part.strip()]


def has_peak(obs: list[float], target: float, tol: float) -> bool:
    return any(abs(p - target) <= tol for p in obs)


def nearest_score(obs: list[float], ref: Ref) -> float:
    if not obs:
        return math.inf
    o = obs[: min(4, len(obs))]
    r = ref.peaks[: min(4, len(ref.peaks))]
    d1 = sum(min(abs(x - y) for y in ref.peaks) for x in o) / len(o)
    d2 = sum(min(abs(y - x) for x in o) for y in r) / len(r)
    return 0.6 * d1 + 0.4 * d2


def classify(system: str, obs: list[float]) -> tuple[str, str]:
    if not obs:
        return "No reliable high-tier match", "low"

    if has_peak(obs, 121, 8) and has_peak(obs, 141, 8):
        return "Te-rich / trigonal Te-like", "high"
    if any(232 <= p <= 258 for p in obs):
        if system.endswith("-Se"):
            if has_peak(obs, 250, 12) and system == "W-Se":
                return "WSe2-like", "medium"
            if has_peak(obs, 242, 12) and system == "Mo-Se":
                return "MoSe2-like", "medium"
            if system in {"Zr-Se", "Hf-Se"} and (has_peak(obs, 195, 12) or has_peak(obs, 150, 12)):
                return f"{system.replace('-', '')}-like", "medium"
            return "Se-rich / selenium-like", "medium"

    if system == "W-S" and has_peak(obs, 356, 18) and has_peak(obs, 418, 18):
        return "WS2-like", "high"
    if system == "Mo-S" and has_peak(obs, 383, 20) and has_peak(obs, 408, 20):
        return "MoS2-like", "high"
    if system == "Nb-Te" and has_peak(obs, 60.5, 8) and (has_peak(obs, 84, 10) or has_peak(obs, 100.5, 10) or has_peak(obs, 109.8, 10)):
        return "NbTe2-like", "high"
    if system == "Sb-Te" and has_peak(obs, 69.7, 8) and (has_peak(obs, 112.7, 10) or has_peak(obs, 166.7, 12)):
        return "Sb2Te3-like", "medium"
    if system == "Sb-Se" and (has_peak(obs, 155, 10) or has_peak(obs, 185, 10) or has_peak(obs, 192, 10) or has_peak(obs, 205, 10)):
        return "Sb2Se3-like", "medium"
    if system == "V-Se" and has_peak(obs, 206, 15) and has_peak(obs, 257, 15):
        return "VSe2-like", "medium"
    if system == "Ti-Se" and has_peak(obs, 134, 12) and has_peak(obs, 201, 12):
        return "TiSe2-like", "medium"
    if system == "Ta-Se" and (has_peak(obs, 208, 14) or has_peak(obs, 235, 14)):
        return "TaSe2-like", "medium"
    if system == "Zr-Se" and (has_peak(obs, 195.5, 12) or has_peak(obs, 243.1, 12)):
        return "ZrSe2-like", "medium"
    if system == "Hf-Se" and has_peak(obs, 200, 12):
        return "HfSe2-like", "medium"

    if system.endswith("-Te") and (has_peak(obs, 121, 10) or has_peak(obs, 141, 10)):
        return "Te-rich / trigonal Te-like", "medium"
    return "No reliable high-tier match", "low"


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


def main() -> None:
    root = Path(r"D:\Software2\codex\元素Ramann\元素Raman\原始")
    input_csv = root / "拉曼文献匹配表_20260507.csv"
    out_prefix = "拉曼高水平文献重匹配_20260507"

    df = pd.read_csv(input_csv)
    rows = []
    for rec in df.to_dict(orient="records"):
        obs = parse_peaks(str(rec["observed_peaks_cm-1"]))
        system = str(rec["system"])
        assignment, confidence = classify(system, obs)
        ref_key = ASSIGN_TO_REFKEY.get(assignment)

        nearest_ref = None
        if ref_key:
            nearest_ref = REFS[ref_key]
        else:
            # Still report best high-tier proximity for traceability
            scored = sorted(
                ((k, nearest_score(obs, ref)) for k, ref in REFS.items()),
                key=lambda kv: kv[1],
            )
            nearest_ref = REFS[scored[0][0]]

        rows.append(
            {
                "sample": rec["sample"],
                "system": system,
                "observed_peaks_cm-1": rec["observed_peaks_cm-1"],
                "updated_assignment": assignment,
                "confidence": confidence,
                "reference_material": nearest_ref.material,
                "reference_peaks_cm-1": "; ".join(f"{p:.1f}" for p in nearest_ref.peaks),
                "journal_tier": nearest_ref.tier,
                "source_citation": nearest_ref.citation,
                "source_doi": nearest_ref.doi,
                "source_url": nearest_ref.url,
                "reference_note": nearest_ref.note,
            }
        )

    out_df = pd.DataFrame(rows)
    out_df.to_csv(root / f"{out_prefix}.csv", index=False, encoding="utf-8-sig")
    excel_path = write_excel_with_fallback(out_df, root / f"{out_prefix}.xlsx", "te2024ref")

    overview = (
        out_df.groupby(["updated_assignment", "confidence"], dropna=False)
        .size()
        .reset_index(name="sample_count")
        .sort_values(["confidence", "sample_count", "updated_assignment"], ascending=[True, False, True])
    )
    overview.to_csv(root / f"{out_prefix}_概览.csv", index=False, encoding="utf-8-sig")

    md_lines = [
        "# 高水平文献重匹配说明",
        "",
        "- 日期：2026-05-07",
        "- 目标：优先使用更高水平期刊或更直接的一手 Raman 文献，对原始样品重新比对。",
        "- 规则：宁可降为 `No reliable high-tier match`，也不使用支撑不足的文献强行判相。",
        "- 期刊分级说明：`A` = APS / ACS Nano / Nature 系 / J. Mater. Chem. A / Phys. Rev. Research 等；`B` = Scientific Reports / ACS Applied 子刊等；`C` = 本轮未找到更强一手 Raman 来源，只保留次优参考。",
        "",
        "## 主要变化",
        "",
        "- Te-rich 判据被强化：凡是稳定出现 ~121 和 ~141 cm^-1 双峰的样品，优先判为 `Te-rich / trigonal Te-like`。",
        f"- Excel 输出文件：`{excel_path.name}`",
        "- Se-rich 判据被强化：在 Se 体系中，若主峰集中在 ~237-256 cm^-1 但缺少目标相核心峰，则优先判为 `Se-rich / selenium-like`。",
        "- 对 Co-Te、Cr-Se、Mn-Se、部分 Ti-Te / Zr-Te 等无法被高水平文献充分支持的样品，直接降级为 `No reliable high-tier match` 或元素析出型判读。",
        "",
        "## 本轮采用的核心高水平来源",
        "",
    ]
    for key in ["Te", "MoS2", "WS2", "WSe2", "MoSe2", "WTe2", "NbTe2", "VSe2", "TiSe2", "TiS2", "Sb2Se3", "Sb2Te3", "TaSe2", "Se", "ZrSe2", "HfSe2"]:
        ref = REFS[key]
        md_lines.append(f"- {ref.material} [{ref.tier}]: {ref.citation}; DOI {ref.doi}; {ref.url}")

    (root / f"{out_prefix}.md").write_text("\n".join(md_lines), encoding="utf-8")


if __name__ == "__main__":
    main()
