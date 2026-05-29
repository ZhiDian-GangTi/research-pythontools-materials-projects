from pathlib import Path
from io import StringIO

import matplotlib.pyplot as plt
import pandas as pd


HEADER_MARKER = "Field_"
X_PREFIX = "Timestamp_"
Y_PREFIXES = ["Rxy_", "NonlinearRxy_"]
ENCODINGS = ["utf-8", "gb18030", "gbk", "latin-1"]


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


def plot_series(df: pd.DataFrame, source_path: Path, output_dir: Path) -> None:
    stem = source_path.stem
    x_col = next(col for col in df.columns if col.startswith(X_PREFIX))
    y_cols = [col for col in df.columns if any(col.startswith(prefix) for prefix in Y_PREFIXES)]

    for y_col in y_cols:
        fig, ax = plt.subplots(figsize=(10, 5))
        ax.plot(df[x_col], df[y_col], linewidth=0.9)
        ax.set_title(f"{stem}: {y_col} vs {x_col}")
        ax.set_xlabel("Timestamp")
        ax.set_ylabel(y_col.rsplit("_", 1)[0])
        ax.grid(True, alpha=0.3)
        fig.tight_layout()

        out_path = output_dir / f"{stem}_{y_col.rsplit('_', 1)[0]}_vs_Timestamp.png"
        fig.savefig(out_path, dpi=220)
        plt.close(fig)
        print(out_path)


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    output_dir = base_dir / "timestamp_plots"
    output_dir.mkdir(exist_ok=True)

    txt_files = sorted(base_dir.glob("*.txt"))
    if not txt_files:
        raise FileNotFoundError("No .txt files found in the Te directory.")

    for txt_file in txt_files:
        df = load_measurement_table(txt_file)
        plot_series(df, txt_file, output_dir)


if __name__ == "__main__":
    main()
