from pathlib import Path
import math

import matplotlib.pyplot as plt
import pandas as pd


def excel_col_name(index: int) -> str:
    name = ""
    index += 1
    while index:
        index, rem = divmod(index - 1, 26)
        name = chr(65 + rem) + name
    return name


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    excel_path = base_dir / "1.xlsx"
    output_path = base_dir / "1_pairs_plot.png"

    df = pd.read_excel(excel_path, header=None)
    if df.shape[1] < 2:
        raise ValueError("The workbook must contain at least two columns.")

    pair_count = df.shape[1] // 2
    cols = 3
    rows = math.ceil(pair_count / cols)
    fig, axes = plt.subplots(rows, cols, figsize=(18, 4.8 * rows), squeeze=False)

    for pair_idx in range(pair_count):
        x_col = pair_idx * 2
        y_col = x_col + 1
        ax = axes[pair_idx // cols][pair_idx % cols]

        pair_df = df.iloc[:, [x_col, y_col]].copy()
        pair_df.columns = ["x", "y"]
        pair_df = pair_df.dropna()

        if pair_df.empty:
            ax.set_visible(False)
            continue

        ax.plot(pair_df["x"], pair_df["y"], linewidth=1.0)
        ax.set_title(
            f"{excel_col_name(x_col)}/{excel_col_name(y_col)}  "
            f"(n={len(pair_df)})"
        )
        ax.set_xlabel("x")
        ax.set_ylabel("y")
        ax.grid(True, alpha=0.3)

    total_axes = rows * cols
    for idx in range(pair_count, total_axes):
        axes[idx // cols][idx % cols].set_visible(False)

    fig.suptitle("Excel Column Pairs Plot", fontsize=16)
    fig.tight_layout(rect=(0, 0, 1, 0.98))
    fig.savefig(output_path, dpi=200)
    print(output_path)


if __name__ == "__main__":
    main()
