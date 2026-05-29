from __future__ import annotations

import shutil
from pathlib import Path

import pandas as pd


EXCLUDED = {
    "Te-rich / trigonal Te-like",
    "Se-rich / selenium-like",
    "No reliable high-tier match",
}


def main() -> None:
    root = Path(r"D:\Software2\codex\元素Ramann\元素Raman\原始")
    match_csv = root / "拉曼高水平文献重匹配_20260507.csv"
    compare_root = root / "拉曼高水平文献对比图_20260507"
    out_root = root / "中高可信度化合物_排除TeSe析出_20260507"
    out_root.mkdir(exist_ok=True)
    (out_root / "high").mkdir(exist_ok=True)
    (out_root / "medium").mkdir(exist_ok=True)

    df = pd.read_csv(match_csv)
    sub = df[~df["updated_assignment"].isin(EXCLUDED) & df["confidence"].isin(["high", "medium"])].copy()
    sub = sub.sort_values(["confidence", "updated_assignment", "sample"], ascending=[True, True, True])

    sub.to_csv(out_root / "中高可信度化合物_排除TeSe析出_20260507.csv", index=False, encoding="utf-8-sig")
    sub.to_excel(out_root / "中高可信度化合物_排除TeSe析出_20260507.xlsx", index=False)

    overview = (
        sub.groupby(["updated_assignment", "confidence"], dropna=False)
        .size()
        .reset_index(name="sample_count")
        .sort_values(["confidence", "sample_count", "updated_assignment"], ascending=[True, False, True])
    )
    overview.to_csv(out_root / "中高可信度化合物_概览_20260507.csv", index=False, encoding="utf-8-sig")

    copied = []
    for row in sub.to_dict(orient="records"):
        sample = str(row["sample"])
        confidence = str(row["confidence"])
        src = compare_root / confidence / f"{sample}.png"
        if src.exists():
            dst = out_root / confidence / src.name
            shutil.copy2(src, dst)
            copied.append({"sample": sample, "confidence": confidence, "png": str(dst)})

    pd.DataFrame(copied).to_csv(out_root / "中高可信度化合物_图片索引_20260507.csv", index=False, encoding="utf-8-sig")

    md = [
        "# 中高可信度化合物筛选说明",
        "",
        "- 数据源：`拉曼高水平文献重匹配_20260507.csv`",
        "- 保留：`medium` 和 `high`。",
        "- 排除：`Te-rich / trigonal Te-like`、`Se-rich / selenium-like`、`No reliable high-tier match`。",
        "- 说明：该版本不再局限于 TMCs，因此 Sb2Se3 / Sb2Te3 这类化合物会被保留。",
    ]
    (out_root / "README.md").write_text("\n".join(md), encoding="utf-8")


if __name__ == "__main__":
    main()
