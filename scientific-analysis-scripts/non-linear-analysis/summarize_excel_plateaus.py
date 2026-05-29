from pathlib import Path
import math

import matplotlib.pyplot as plt
import pandas as pd


PLATEAU_TOLERANCE = 2e-4


def excel_col_name(index: int) -> str:
    name = ""
    index += 1
    while index:
        index, rem = divmod(index - 1, 26)
        name = chr(65 + rem) + name
    return name


def resolve_writable_path(path: Path) -> Path:
    candidate = path
    counter = 1
    while True:
        try:
            with candidate.open("ab"):
                pass
            return candidate
        except PermissionError:
            candidate = path.with_name(f"{path.stem}_{counter}{path.suffix}")
            counter += 1


def group_plateaus(x_values: pd.Series, y_values: pd.Series, tolerance: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    records: list[dict] = []
    point_records: list[dict] = []

    start_idx = 0
    sum_x = float(x_values.iloc[0])
    sum_y = float(y_values.iloc[0])
    count = 1

    def flush_group(end_idx: int, platform_id: int) -> None:
        nonlocal start_idx, sum_x, sum_y, count

        group_x = x_values.iloc[start_idx : end_idx + 1]
        group_y = y_values.iloc[start_idx : end_idx + 1]
        x_mean = sum_x / count
        y_mean = sum_y / count

        records.append(
            {
                "platform_id": platform_id,
                "start_row": start_idx + 1,
                "end_row": end_idx + 1,
                "point_count": count,
                "x_start": float(group_x.iloc[0]),
                "x_end": float(group_x.iloc[-1]),
                "x_mean": x_mean,
                "y_mean": y_mean,
                "y_std": float(group_y.std(ddof=0)),
                "y_min": float(group_y.min()),
                "y_max": float(group_y.max()),
            }
        )

        for row_idx in range(start_idx, end_idx + 1):
            point_records.append(
                {
                    "row": row_idx + 1,
                    "x": float(x_values.iloc[row_idx]),
                    "y": float(y_values.iloc[row_idx]),
                    "platform_id": platform_id,
                    "platform_y_mean": y_mean,
                }
            )

    platform_id = 1
    current_mean = sum_y / count

    for idx in range(1, len(y_values)):
        y_val = float(y_values.iloc[idx])
        if abs(y_val - current_mean) <= tolerance:
            sum_x += float(x_values.iloc[idx])
            sum_y += y_val
            count += 1
            current_mean = sum_y / count
            continue

        flush_group(idx - 1, platform_id)
        platform_id += 1
        start_idx = idx
        sum_x = float(x_values.iloc[idx])
        sum_y = y_val
        count = 1
        current_mean = y_val

    flush_group(len(y_values) - 1, platform_id)
    return pd.DataFrame(records), pd.DataFrame(point_records)


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    input_path = base_dir / "1.xlsx"
    summary_path = resolve_writable_path(base_dir / "1_plateau_summary.xlsx")
    points_path = resolve_writable_path(base_dir / "1_plateau_points.csv")
    plot_path = resolve_writable_path(base_dir / "1_plateau_overlay.png")

    df = pd.read_excel(input_path, header=None)
    pair_count = df.shape[1] // 2

    overview_rows: list[dict] = []
    all_points: list[pd.DataFrame] = []

    cols = 3
    rows = math.ceil(pair_count / cols)
    fig, axes = plt.subplots(rows, cols, figsize=(18, 4.8 * rows), squeeze=False)

    with pd.ExcelWriter(summary_path, engine="openpyxl") as writer:
        for pair_idx in range(pair_count):
            x_col = pair_idx * 2
            y_col = x_col + 1
            pair_label = f"{excel_col_name(x_col)}/{excel_col_name(y_col)}"
            sheet_label = f"{excel_col_name(x_col)}_{excel_col_name(y_col)}"

            pair_df = df.iloc[:, [x_col, y_col]].copy()
            pair_df.columns = ["x", "y"]
            pair_df = pair_df.apply(pd.to_numeric, errors="coerce").dropna().reset_index(drop=True)
            if pair_df.empty:
                continue

            summary_df, points_df = group_plateaus(
                pair_df["x"],
                pair_df["y"],
                tolerance=PLATEAU_TOLERANCE,
            )

            summary_df.to_excel(writer, sheet_name=sheet_label, index=False)

            points_df.insert(0, "pair", pair_label)
            all_points.append(points_df)

            overview_rows.append(
                {
                    "pair": pair_label,
                    "x_col": excel_col_name(x_col),
                    "y_col": excel_col_name(y_col),
                    "point_count": len(pair_df),
                    "platform_count": len(summary_df),
                    "tolerance": PLATEAU_TOLERANCE,
                    "x_min": float(pair_df["x"].min()),
                    "x_max": float(pair_df["x"].max()),
                    "y_min": float(pair_df["y"].min()),
                    "y_max": float(pair_df["y"].max()),
                }
            )

            ax = axes[pair_idx // cols][pair_idx % cols]
            ax.plot(pair_df["x"], pair_df["y"], color="#9db2bf", linewidth=0.8, alpha=0.9)
            for row in summary_df.itertuples(index=False):
                ax.hlines(
                    y=row.y_mean,
                    xmin=row.x_start,
                    xmax=row.x_end,
                    color="#c1121f",
                    linewidth=1.5,
                )
                offset = 4 if row.platform_id % 2 else -6
                valign = "bottom" if offset > 0 else "top"
                ax.annotate(
                    str(row.platform_id),
                    xy=(row.x_mean, row.y_mean),
                    xytext=(0, 4),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=5,
                    color="#780000",
                    clip_on=True,
                )
            ax.set_title(f"{pair_label}  platforms={len(summary_df)}")
            ax.set_xlabel("x")
            ax.set_ylabel("y")
            ax.grid(True, alpha=0.25)

        overview_df = pd.DataFrame(overview_rows)
        overview_df.to_excel(writer, sheet_name="Overview", index=False)

    total_axes = rows * cols
    for idx in range(pair_count, total_axes):
        axes[idx // cols][idx % cols].set_visible(False)

    fig.suptitle(
        f"Plateau Mean Overlay (tolerance={PLATEAU_TOLERANCE:g})",
        fontsize=16,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.98))
    fig.savefig(plot_path, dpi=220)

    pd.concat(all_points, ignore_index=True).to_csv(points_path, index=False)

    print(summary_path)
    print(points_path)
    print(plot_path)


if __name__ == "__main__":
    main()
