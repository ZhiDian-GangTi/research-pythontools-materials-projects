from __future__ import annotations

import shutil
from pathlib import Path

import pandas as pd


TMCS_ASSIGNMENTS = {
    "WS2-like",
    "MoS2-like",
    "WSe2-like",
    "MoSe2-like",
    "NbTe2-like",
    "VSe2-like",
    "TiSe2-like",
    "TaSe2-like",
    "ZrSe2-like",
    "HfSe2-like",
}


def main() -> None:
    root = Path(r"D:\Software2\codex\元素Ramann\元素Raman\原始")
    match_csv = root / "拉曼高水平文献重匹配_20260507.csv"
    compare_root = root / "拉曼高水平文献对比图_20260507"
    out_root = root / "TMCs_medium_high_20260507"
    out_root.mkdir(exist_ok=True)
    (out_root / "high").mkdir(exist_ok=True)
    (out_root / "medium").mkdir(exist_ok=True)

    df = pd.read_csv(match_csv)
    sub = df[df["updated_assignment"].isin(TMCS_ASSIGNMENTS) & df["confidence"].isin(["high", "medium"])].copy()
    sub = sub.sort_values(["confidence", "updated_assignment", "sample"], ascending=[True, True, True])

    sub.to_csv(out_root / "TMCs_medium_high_20260507.csv", index=False, encoding="utf-8-sig")
    sub.to_excel(out_root / "TMCs_medium_high_20260507.xlsx", index=False)

    overview = (
        sub.groupby(["updated_assignment", "confidence"], dropna=False)
        .size()
        .reset_index(name="sample_count")
        .sort_values(["confidence", "sample_count", "updated_assignment"], ascending=[True, False, True])
    )
    overview.to_csv(out_root / "TMCs_medium_high_overview_20260507.csv", index=False, encoding="utf-8-sig")

    copied = []
    for row in sub.to_dict(orient="records"):
        sample = str(row["sample"])
        confidence = str(row["confidence"])
        src = compare_root / confidence / f"{sample}.png"
        if src.exists():
            dst = out_root / confidence / src.name
            shutil.copy2(src, dst)
            copied.append({"sample": sample, "confidence": confidence, "png": str(dst)})

    pd.DataFrame(copied).to_csv(out_root / "TMCs_medium_high_image_index_20260507.csv", index=False, encoding="utf-8-sig")

    md = [
        "# TMCs Medium/High 筛选说明",
        "",
        "- 数据源：`拉曼高水平文献重匹配_20260507.csv`",
        "- 仅保留 TMC-like 判读，且置信度为 `medium` 或 `high`。",
        "- 已排除 `Te-rich / trigonal Te-like`、`Se-rich / selenium-like`、`No reliable high-tier match` 以及 Sb 化合物。",
        "",
        "## 纳入的 TMC 类别",
        "",
    ]
    for name in sorted(TMCS_ASSIGNMENTS):
        md.append(f"- {name}")
    (out_root / "README.md").write_text("\n".join(md), encoding="utf-8")


if __name__ == "__main__":
    main()
