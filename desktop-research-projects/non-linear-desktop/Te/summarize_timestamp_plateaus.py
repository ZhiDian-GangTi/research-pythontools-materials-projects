from io import StringIO
from pathlib import Path
import math

import matplotlib.pyplot as plt
import pandas as pd


HEADER_MARKER = "Field_"
X_PREFIX = "Timestamp_"
Y_PREFIXES = ["Rxy_", "NonlinearRxy_"]
ENCODINGS = ["utf-8", "gb18030", "gbk", "latin-1"]

TOLERANCE_MULTIPLIER = 3.0
MIN_TOLERANCE = {
    "Rxy": 1e-8,
    "NonlinearRxy": 1e-8,
}
MIN_PLATFORM_SPAN = 20.0
MAX_PLATFORM_SPAN = 50.0
SIMILAR_MERGE_STD_FACTOR = 2.0
SIMILAR_MERGE_TOL_FACTOR = 3.0
SIMILAR_MERGE_SPAN_FACTOR = 1.35
ANNOTATION_FONT_SIZE = 8
ANNOTATION_OFFSET_SCALE = 0.03


def read_text_with_fallback(path: Path) -> str:
    for encoding in ENCODINGS:
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("unknown", b"", 0, 1, f"Could not decode {path.name}")


def load_measurement_table(path: Path) -> pd.DataFrame:
    text = read_text_with_fallback(path)
    lines = text.splitlines()
    header_idx = next((idx for idx, line in enumerate(lines) if line.startswith(HEADER_MARKER)), None)
    if header_idx is None:
        raise ValueError(f"Could not find data header in {path.name}")

    data_text = "\n".join(lines[header_idx:])
    df = pd.read_csv(StringIO(data_text), sep="\t")

    x_col = next((col for col in df.columns if col.startswith(X_PREFIX)), None)
    y_cols = [next((col for col in df.columns if col.startswith(prefix)), None) for prefix in Y_PREFIXES]
    if x_col is None or any(col is None for col in y_cols):
        raise ValueError(f"Missing required columns in {path.name}")

    keep_cols = [x_col, *y_cols]
    df = df.loc[:, keep_cols].apply(pd.to_numeric, errors="coerce").dropna()
    if df.empty:
        raise ValueError(f"No valid rows found in {path.name}")
    return df.reset_index(drop=True)


def signal_name(column_name: str) -> str:
    return column_name.rsplit("_", 1)[0]


def compute_tolerance(y_values: pd.Series, name: str) -> float:
    diffs = y_values.diff().abs().dropna()
    median_abs_diff = float(diffs.median()) if not diffs.empty else 0.0
    return max(median_abs_diff * TOLERANCE_MULTIPLIER, MIN_TOLERANCE[name])


def segment_span(segment: dict, x_values: pd.Series) -> float:
    return float(x_values.iloc[segment["end_idx"]] - x_values.iloc[segment["start_idx"]])


def segment_mean(segment: dict, y_values: pd.Series) -> float:
    return float(y_values.iloc[segment["start_idx"] : segment["end_idx"] + 1].mean())


def segment_std(segment: dict, y_values: pd.Series) -> float:
    values = y_values.iloc[segment["start_idx"] : segment["end_idx"] + 1]
    return float(values.std(ddof=0))


def initial_segments(x_values: pd.Series, y_values: pd.Series, tolerance: float) -> list[dict]:
    segments: list[dict] = []
    start_idx = 0
    sum_y = float(y_values.iloc[0])
    count = 1
    current_mean = sum_y

    for idx in range(1, len(y_values)):
        y_val = float(y_values.iloc[idx])
        if abs(y_val - current_mean) <= tolerance:
            sum_y += y_val
            count += 1
            current_mean = sum_y / count
            continue

        segments.append({"start_idx": start_idx, "end_idx": idx - 1})
        start_idx = idx
        sum_y = y_val
        count = 1
        current_mean = y_val

    segments.append({"start_idx": start_idx, "end_idx": len(y_values) - 1})
    return segments


def merge_short_segments(segments: list[dict], x_values: pd.Series, y_values: pd.Series) -> list[dict]:
    if len(segments) <= 1:
        return segments

    changed = True
    while changed and len(segments) > 1:
        changed = False
        for idx, segment in enumerate(segments):
            if segment_span(segment, x_values) >= MIN_PLATFORM_SPAN:
                continue

            if idx == 0:
                segments[1]["start_idx"] = segments[0]["start_idx"]
                segments.pop(0)
            elif idx == len(segments) - 1:
                segments[-2]["end_idx"] = segments[-1]["end_idx"]
                segments.pop()
            else:
                mean = segment_mean(segment, y_values)
                left_mean = segment_mean(segments[idx - 1], y_values)
                right_mean = segment_mean(segments[idx + 1], y_values)
                if abs(mean - left_mean) <= abs(mean - right_mean):
                    segments[idx - 1]["end_idx"] = segments[idx]["end_idx"]
                    segments.pop(idx)
                else:
                    segments[idx + 1]["start_idx"] = segments[idx]["start_idx"]
                    segments.pop(idx)

            changed = True
            break

    return segments


def split_long_segments(segments: list[dict], x_values: pd.Series) -> list[dict]:
    split_segments: list[dict] = []

    for segment in segments:
        start_idx = segment["start_idx"]
        end_idx = segment["end_idx"]
        total_span = float(x_values.iloc[end_idx] - x_values.iloc[start_idx])
        if total_span <= MAX_PLATFORM_SPAN:
            split_segments.append(segment)
            continue

        point_count = end_idx - start_idx + 1
        chunk_count = min(point_count, max(2, math.ceil(total_span / MAX_PLATFORM_SPAN)))
        x_segment = x_values.iloc[start_idx : end_idx + 1].to_numpy()

        split_points = [0]
        previous_rel_start = 0
        for chunk_idx in range(1, chunk_count):
            threshold = float(x_segment[0]) + total_span * chunk_idx / chunk_count
            candidate_rel_start = int(x_segment.searchsorted(threshold, side="left"))

            min_rel_start = previous_rel_start + 1
            remaining_chunks = chunk_count - chunk_idx
            max_rel_start = len(x_segment) - remaining_chunks
            candidate_rel_start = min(max(candidate_rel_start, min_rel_start), max_rel_start)

            split_points.append(candidate_rel_start)
            previous_rel_start = candidate_rel_start

        split_points.append(len(x_segment))

        for left_rel, right_rel in zip(split_points[:-1], split_points[1:]):
            split_segments.append(
                {
                    "start_idx": start_idx + left_rel,
                    "end_idx": start_idx + right_rel - 1,
                }
            )

    return split_segments


def merge_similar_adjacent_segments(
    segments: list[dict], x_values: pd.Series, y_values: pd.Series, tolerance: float
) -> list[dict]:
    if len(segments) <= 1:
        return segments

    merged_segments = [segment.copy() for segment in segments]
    changed = True

    while changed and len(merged_segments) > 1:
        changed = False
        for idx in range(len(merged_segments) - 1):
            left = merged_segments[idx]
            right = merged_segments[idx + 1]
            combined_span = float(x_values.iloc[right["end_idx"]] - x_values.iloc[left["start_idx"]])
            if combined_span > MAX_PLATFORM_SPAN * SIMILAR_MERGE_SPAN_FACTOR:
                continue

            left_mean = segment_mean(left, y_values)
            right_mean = segment_mean(right, y_values)
            diff = abs(left_mean - right_mean)
            left_std = segment_std(left, y_values)
            right_std = segment_std(right, y_values)
            diff_limit = max(
                tolerance * SIMILAR_MERGE_TOL_FACTOR,
                max(left_std, right_std) * SIMILAR_MERGE_STD_FACTOR,
            )

            if diff <= diff_limit:
                merged_segments[idx]["end_idx"] = right["end_idx"]
                merged_segments.pop(idx + 1)
                changed = True
                break

    return merged_segments


def build_group_outputs(
    segments: list[dict], x_values: pd.Series, y_values: pd.Series
) -> tuple[pd.DataFrame, pd.DataFrame]:
    records: list[dict] = []
    point_records: list[dict] = []

    for platform_id, segment in enumerate(segments, start=1):
        start_idx = segment["start_idx"]
        end_idx = segment["end_idx"]
        group_x = x_values.iloc[start_idx : end_idx + 1]
        group_y = y_values.iloc[start_idx : end_idx + 1]

        y_mean = float(group_y.mean())
        y_var = float(group_y.var(ddof=0))

        records.append(
            {
                "platform_id": platform_id,
                "start_row": start_idx + 1,
                "end_row": end_idx + 1,
                "point_count": len(group_y),
                "x_start": float(group_x.iloc[0]),
                "x_end": float(group_x.iloc[-1]),
                "x_mean": float(group_x.mean()),
                "x_span": float(group_x.iloc[-1] - group_x.iloc[0]),
                "y_mean": y_mean,
                "y_std": float(group_y.std(ddof=0)),
                "y_var": y_var,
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
                    "platform_y_var": y_var,
                }
            )

    return pd.DataFrame(records), pd.DataFrame(point_records)


def group_plateaus(
    x_values: pd.Series,
    y_values: pd.Series,
    tolerance: float,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    segments = initial_segments(x_values, y_values, tolerance)
    segments = merge_short_segments(segments, x_values, y_values)
    segments = split_long_segments(segments, x_values)
    segments = merge_similar_adjacent_segments(segments, x_values, y_values, tolerance)
    return build_group_outputs(segments, x_values, y_values)


def plot_overlay(
    df: pd.DataFrame,
    x_col: str,
    summaries: dict[str, pd.DataFrame],
    source_path: Path,
    output_path: Path,
) -> None:
    fig, axes = plt.subplots(len(summaries), 1, figsize=(12, 5 * len(summaries)), squeeze=False)

    for idx, (y_col, summary_df) in enumerate(summaries.items()):
        ax = axes[idx][0]
        name = signal_name(y_col)
        ax.plot(df[x_col], df[y_col], color="#9db2bf", linewidth=0.8, alpha=0.9)
        y_range = float(df[y_col].max() - df[y_col].min())
        y_offset = y_range * ANNOTATION_OFFSET_SCALE if y_range > 0 else 1e-9
        y_min = float(df[y_col].min())
        y_max = float(df[y_col].max())

        for row in summary_df.itertuples(index=False):
            ax.hlines(
                y=row.y_mean,
                xmin=row.x_start,
                xmax=row.x_end,
                color="#c1121f",
                linewidth=1.5,
            )
            x_mid = (row.x_start + row.x_end) / 2
            label = f"ID {row.platform_id}\nmean={row.y_mean:.3e}\nvar={row.y_var:.3e}"
            text_y = row.y_mean + y_offset
            vertical_alignment = "bottom"
            if text_y > y_max - y_offset:
                text_y = row.y_mean - y_offset
                vertical_alignment = "top"
            if text_y < y_min + y_offset:
                text_y = row.y_mean + y_offset
                vertical_alignment = "bottom"
            ax.text(
                x_mid,
                text_y,
                label,
                fontsize=ANNOTATION_FONT_SIZE,
                ha="center",
                va=vertical_alignment,
                color="#1d3557",
                fontname="Microsoft YaHei",
                fontweight="bold",
                bbox={
                    "boxstyle": "round,pad=0.2",
                    "facecolor": "white",
                    "alpha": 0.75,
                    "edgecolor": "none",
                },
            )

        ax.set_title(f"{source_path.stem}: {name} plateaus={len(summary_df)}")
        ax.set_xlabel("Timestamp")
        ax.set_ylabel(name)
        ax.grid(True, alpha=0.25)

    fig.tight_layout()
    fig.savefig(output_path, dpi=220)
    plt.close(fig)


def process_file(path: Path, output_dir: Path) -> None:
    df = load_measurement_table(path)
    x_col = next(col for col in df.columns if col.startswith(X_PREFIX))
    y_cols = [col for col in df.columns if any(col.startswith(prefix) for prefix in Y_PREFIXES)]

    workbook_path = output_dir / f"{path.stem}_timestamp_plateaus.xlsx"
    points_path = output_dir / f"{path.stem}_timestamp_plateau_points.csv"
    plot_path = output_dir / f"{path.stem}_timestamp_plateau_overlay.png"

    overview_rows: list[dict] = []
    all_points: list[pd.DataFrame] = []
    summaries: dict[str, pd.DataFrame] = {}

    for y_col in y_cols:
        name = signal_name(y_col)
        tolerance = compute_tolerance(df[y_col], name)
        summary_df, points_df = group_plateaus(df[x_col], df[y_col], tolerance)

        summaries[y_col] = summary_df
        points_df.insert(0, "signal", name)
        all_points.append(points_df)

        overview_rows.append(
            {
                "signal": name,
                "point_count": len(df),
                "platform_count": len(summary_df),
                "tolerance": tolerance,
                "x_min": float(df[x_col].min()),
                "x_max": float(df[x_col].max()),
                "y_min": float(df[y_col].min()),
                "y_max": float(df[y_col].max()),
            }
        )

    plot_overlay(df, x_col, summaries, path, plot_path)
    pd.concat(all_points, ignore_index=True).to_csv(points_path, index=False)

    with pd.ExcelWriter(workbook_path, engine="openpyxl") as writer:
        for y_col, summary_df in summaries.items():
            summary_df.to_excel(writer, sheet_name=signal_name(y_col), index=False)
        pd.DataFrame(overview_rows).to_excel(writer, sheet_name="Overview", index=False)

    print(workbook_path)
    print(points_path)
    print(plot_path)


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    output_dir = base_dir / "timestamp_plateaus"
    output_dir.mkdir(exist_ok=True)

    txt_files = sorted(base_dir.glob("*.txt"))
    if not txt_files:
        raise FileNotFoundError("No .txt files found in the Te directory.")

    for txt_file in txt_files:
        process_file(txt_file, output_dir)


if __name__ == "__main__":
    main()
