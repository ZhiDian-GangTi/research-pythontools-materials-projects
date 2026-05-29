from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd
import yaml
from matplotlib.ticker import AutoMinorLocator
from scipy.signal import savgol_filter


def load_config(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def resolve_path(raw_path: str, config_path: Path) -> Path:
    path = Path(raw_path)
    if path.is_absolute():
        return path
    return (config_path.parent / path).resolve()


def resolve_data_file(data_cfg: dict[str, Any], config_path: Path) -> Path:
    base_path = resolve_path(data_cfg["path"], config_path)
    pattern = data_cfg.get("filename_pattern", "*.xlsx")

    if base_path.is_dir():
        matches = sorted(base_path.glob(pattern))
        if not matches:
            raise FileNotFoundError(f"No data files matching {pattern!r} found in {base_path}")
        return matches[0]

    if base_path.exists():
        return base_path

    if base_path.parent.exists():
        matches = sorted(base_path.parent.glob(pattern))
        if matches:
            return matches[0]

    raise FileNotFoundError(f"Could not resolve data file from {base_path}")


def load_spectrum(config: dict[str, Any], config_path: Path) -> pd.DataFrame:
    data_cfg = config["data"]
    data_path = resolve_data_file(data_cfg, config_path)
    sheet_name = data_cfg.get("sheet_name", 0)
    header = data_cfg.get("header")

    if data_path.suffix.lower() in {".xlsx", ".xls"}:
        df = pd.read_excel(data_path, sheet_name=sheet_name, header=header)
    elif data_path.suffix.lower() == ".csv":
        df = pd.read_csv(data_path, header=header)
    elif data_path.suffix.lower() == ".txt":
        df = pd.read_csv(data_path, header=header, sep=data_cfg.get("sep", r"\s+"))
    else:
        raise ValueError(f"Unsupported data file: {data_path}")

    x_col = data_cfg.get("x_col", 0)
    y_col = data_cfg.get("y_col", 1)
    x_name = data_cfg.get("x_name", "energy_keV")
    y_name = data_cfg.get("y_name", "counts")

    spectrum = df.iloc[:, [x_col, y_col]].copy()
    spectrum.columns = [x_name, y_name]
    spectrum[x_name] = pd.to_numeric(spectrum[x_name], errors="coerce")
    spectrum[y_name] = pd.to_numeric(spectrum[y_name], errors="coerce")
    spectrum = spectrum.dropna().sort_values(x_name).reset_index(drop=True)
    return spectrum


def smooth_counts(counts: pd.Series, cfg: dict[str, Any]) -> pd.Series:
    if not cfg.get("enabled", False):
        return counts.copy()

    window = int(cfg.get("window_length", 9))
    polyorder = int(cfg.get("polyorder", 2))

    if window % 2 == 0:
        window += 1
    if window <= polyorder:
        window = polyorder + 3
    if window % 2 == 0:
        window += 1
    if window >= len(counts):
        window = len(counts) - 1 if len(counts) % 2 == 0 else len(counts)
    if window <= polyorder or window < 3:
        return counts.copy()

    return pd.Series(savgol_filter(counts.to_numpy(), window, polyorder), index=counts.index)


def style_axes(ax: plt.Axes, cfg: dict[str, Any]) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_linewidth(cfg.get("spine_width", 1.4))
    ax.spines["bottom"].set_linewidth(cfg.get("spine_width", 1.4))

    ax.tick_params(
        axis="both",
        which="major",
        direction="out",
        length=6,
        width=1.2,
        labelsize=cfg.get("tick_label_size", 11),
    )
    ax.tick_params(axis="both", which="minor", direction="out", length=3.5, width=0.9)
    ax.xaxis.set_minor_locator(AutoMinorLocator(2))
    ax.yaxis.set_minor_locator(AutoMinorLocator(2))

    if cfg.get("grid", False):
        ax.grid(True, axis="y", color="#d9d9d9", linewidth=0.7, alpha=0.6)


def find_peak_near(df: pd.DataFrame, x_name: str, y_name: str, energy: float, window: float) -> tuple[float, float]:
    nearby = df[(df[x_name] >= energy - window) & (df[x_name] <= energy + window)]
    if nearby.empty:
        idx = (df[x_name] - energy).abs().idxmin()
        return float(df.loc[idx, x_name]), float(df.loc[idx, y_name])

    idx = nearby[y_name].idxmax()
    return float(df.loc[idx, x_name]), float(df.loc[idx, y_name])


def annotate_peaks(ax: plt.Axes, df: pd.DataFrame, config: dict[str, Any]) -> None:
    anno_cfg = config.get("annotations", {})
    x_name = config["data"].get("x_name", "energy_keV")
    y_name = config["data"].get("y_name", "counts")
    peak_window = float(anno_cfg.get("peak_search_window_keV", 0.06))
    y_offset = float(anno_cfg.get("y_offset_fraction", 0.08))
    ymax = float(df[y_name].max())

    for item in anno_cfg.get("peaks", []):
        actual_x, actual_y = find_peak_near(df, x_name, y_name, float(item["energy_keV"]), peak_window)
        dx = float(item.get("text_dx", 0.0))
        dy = float(item.get("text_dy", y_offset * ymax))

        ax.annotate(
            item["label"],
            xy=(actual_x, actual_y),
            xytext=(actual_x + dx, actual_y + dy),
            fontsize=item.get("fontsize", anno_cfg.get("font_size", 10)),
            ha=item.get("ha", "center"),
            va=item.get("va", "bottom"),
            color=item.get("color", "#222222"),
            arrowprops={
                "arrowstyle": "-",
                "lw": item.get("arrow_lw", 1.0),
                "color": item.get("color", "#222222"),
                "shrinkA": 2,
                "shrinkB": 3,
            },
        )


def plot_spectrum(df: pd.DataFrame, config: dict[str, Any], output_path: Path) -> None:
    figure_cfg = config["figure"]
    style_cfg = config.get("style", {})
    x_name = config["data"].get("x_name", "energy_keV")
    y_name = config["data"].get("y_name", "counts")

    plt.rcParams.update(
        {
            "font.family": style_cfg.get("font_family", "DejaVu Sans"),
            "axes.labelsize": style_cfg.get("label_size", 13),
            "axes.titlesize": style_cfg.get("title_size", 13),
            "xtick.labelsize": style_cfg.get("tick_label_size", 11),
            "ytick.labelsize": style_cfg.get("tick_label_size", 11),
            "figure.dpi": figure_cfg.get("dpi", 300),
            "savefig.dpi": figure_cfg.get("dpi", 300),
        }
    )

    fig, ax = plt.subplots(
        figsize=(figure_cfg.get("width_in", 7.2), figure_cfg.get("height_in", 4.6)),
        constrained_layout=True,
    )

    ax.plot(
        df[x_name],
        df[y_name],
        color=style_cfg.get("line_color", "#0f4c81"),
        linewidth=style_cfg.get("line_width", 2.1),
    )
    ax.fill_between(
        df[x_name],
        df[y_name],
        color=style_cfg.get("fill_color", "#7aa6d1"),
        alpha=style_cfg.get("fill_alpha", 0.22),
    )

    ax.set_xlabel(figure_cfg.get("xlabel", "Energy (keV)"))
    ax.set_ylabel(figure_cfg.get("ylabel", "Counts (a.u.)"))

    if figure_cfg.get("title"):
        ax.set_title(figure_cfg["title"], pad=10)

    xlim = figure_cfg.get("xlim")
    ylim = figure_cfg.get("ylim")
    if xlim:
        ax.set_xlim(xlim[0], xlim[1])
    if ylim:
        ax.set_ylim(ylim[0], ylim[1])

    style_axes(ax, style_cfg)
    annotate_peaks(ax, df, config)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, transparent=False, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot a publication-quality EDX spectrum from a config file.")
    parser.add_argument(
        "--config",
        default="edx_config.yaml",
        help="Path to YAML config file.",
    )
    args = parser.parse_args()

    config_path = Path(args.config).resolve()
    config = load_config(config_path)

    spectrum = load_spectrum(config, config_path)
    y_name = config["data"].get("y_name", "counts")
    spectrum[y_name] = smooth_counts(spectrum[y_name], config.get("smoothing", {}))

    outputs = config.get("outputs", ["edx_spectrum.png"])
    for raw_output in outputs:
        output_path = resolve_path(raw_output, config_path)
        plot_spectrum(spectrum, config, output_path)
        print(f"Saved: {output_path}")


if __name__ == "__main__":
    main()
