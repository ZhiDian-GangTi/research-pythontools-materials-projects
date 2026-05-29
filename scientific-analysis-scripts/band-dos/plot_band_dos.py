# Band + DOS 绘图脚本说明
#
# 这个脚本会自动扫描当前目录中的以下文件，并生成适合论文风格的 band + DOS 图：
# - BAND.dat
# - TDOS.dat
# - PDOS_*.dat
# - KLABLES / KLABELS
#
# 主要特性：
# - 自动识别 band、TDOS、PDOS 和高对称点标签文件
# - 自旋向下 DOS 自动镜像到左半边
# - 自旋向下 band 默认用虚线，避免两套能带重叠时看不清
# - band 与 DOS 面板支持零间隔拼接，并共用中间分界轴
# - 支持通过 JSON 配置文件自由调整坐标范围、字体、线宽、线型、图例位置、文字位置
#
# 基本用法：
#   python plot_band_dos.py
#
# 如果当前目录存在 band_dos_config.json，
# 脚本会自动加载它作为默认配置。
#
# 常用命令行覆盖示例：
#   python plot_band_dos.py --emin -4 --emax 4
#   python plot_band_dos.py --band-xmin 0 --band-xmax 3.5 --dos-xmin -12 --dos-xmax 12
#   python plot_band_dos.py --font-family "Times New Roman" --font-size 13
#   python plot_band_dos.py --klabels-position bottom
#   python plot_band_dos.py --basename my_band_dos --formats png,pdf,svg
#
# 推荐优先编辑 band_dos_config.json。
# 你最常会改到这些字段：
# - axes.band_xlim：控制 band 横坐标范围，例如 [0.0, 3.5]
# - axes.band_ylim：控制 band 纵坐标范围
# - axes.dos_xlim：控制 DOS 横坐标范围，例如 [-12.0, 12.0]
# - axes.dos_ylim：控制 DOS 纵坐标范围
# - axes.energy_window：当 band 和 DOS 共用一套能量范围时，可以直接改这里
# - styles.spin_up / styles.spin_down：改能带颜色、线宽、线型、透明度
# - styles.tdos / styles.pdos：改 DOS 线型、线宽和填充风格
# - labels.band_legend.anchor：改 band 图例位置，例如 [0.02, 0.98]
# - labels.dos_legend.anchor：改 DOS 图例位置
# - labels.spin_up_text.position / labels.spin_down_text.position：改 DOS 面板里的自旋文字位置
# - fonts.family：改全局字体，例如 "Times New Roman"
# - labels.manual_klabels：手动指定高对称点标签数组；如果为 null，脚本会优先读取 KLABLES/KLABELS
#
# 一个常见配置思路：
# - 如果想画得更紧凑，可以把 axes.energy_window 改成 [-3.0, 3.0]
# - 如果想限制 DOS 宽度，可以把 axes.dos_xlim 改成 [-10.0, 10.0]
# - 如果想增强线条辨识度，可以增大 styles.spin_up.linewidth 和 styles.spin_down.linewidth
# - 如果想让虚线更明显，可以修改 styles.spin_down.dash_pattern
# - 如果想整体更像论文图，可以把 fonts.family 改成 Times New Roman，并适当提高字号

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.ticker import AutoMinorLocator, MaxNLocator


UP_COLOR = "#244c7c"
DOWN_COLOR = "#b03a2e"
TDOS_COLOR = "#111111"
DOWN_LINESTYLE = (0, (5.0, 2.6))
PALETTE = [
    "#0077b6",
    "#2a9d8f",
    "#e76f51",
    "#6d597a",
    "#bc6c25",
    "#577590",
    "#7f5539",
    "#9c6644",
]

SPIN_UP_TOKENS = {"UP", "U", "SPINUP", "ALPHA"}
SPIN_DOWN_TOKENS = {"DW", "DN", "DOWN", "SPINDOWN", "BETA"}
DEFAULT_CONFIG_FILENAMES = (
    "band_dos_config.jsonc",
    "band_dos_config.json",
    "plot_band_dos_config.jsonc",
    "plot_band_dos_config.json",
)

DEFAULT_CONFIG: dict[str, object] = {
    "fermi": 0.0,
    "figure": {
        "figsize": [10.6, 6.6],
        "dpi": 500,
        "formats": ["png", "pdf"],
        "basename": "band_dos",
        "show": False,
        "title": None,
        "title_y": 1.01,
    },
    "layout": {
        "band_ratio": 3.8,
        "dos_ratio": 1.6,
        "panel_gap": 0.0,
        "share_y": True,
        "share_center_axis": True,
    },
    "axes": {
        # 这里是脚本内置的默认 band 横坐标范围。
        # 但要注意：
        # 1. 如果当前目录存在 band_dos_config.json，那么那个文件里的设置优先生效。
        # 2. 如果 band_dos_config.json 里写的是 null，那么这里的值会被覆盖掉。
        # 3. 真正的优先级是：命令行参数 > 当前目录配置文件 > 这里的 DEFAULT_CONFIG > 自动识别范围。
        # 所以你平时如果想改“当前这个文件夹”的 band 横坐标范围，最应该改的是 band_dos_config.json。
        "band_xlim": [1.852, 3.197],
        "band_ylim": None,
        "dos_xlim": None,
        "dos_ylim": None,
        "energy_window": [-6.0, 6.0],
        "dos_margin_ratio": 1.08,
        "klabels_position": "top",
        "klabel_pad": 4.0,
        "show_numeric_klabels_when_missing": True,
    },
    "fonts": {
        "family": "DejaVu Serif",
        "mathtext_fontset": "dejavuserif",
        "axes_label_size": 12,
        "tick_label_size": 10,
        "legend_size": 10,
        "title_size": 13,
    },
    "styles": {
        "spin_up": {
            "color": UP_COLOR,
            "linewidth": 1.05,
            "linestyle": "-",
            "alpha": 0.98,
        },
        "spin_down": {
            "color": DOWN_COLOR,
            "linewidth": 1.0,
            "linestyle": "--",
            "alpha": 0.95,
            "dash_pattern": [5.0, 2.6],
        },
        "tdos": {
            "color": TDOS_COLOR,
            "linewidth": 1.5,
            "linestyle": "-",
            "alpha": 1.0,
            "fill_color": "0.88",
            "fill_alpha": 0.55,
        },
        "pdos": {
            "linewidth": 1.2,
            "linestyle": "-",
            "alpha": 0.98,
        },
        "fermi_line": {
            "color": "0.25",
            "linewidth": 1.0,
            "linestyle": "--",
            "dash_pattern": [5.0, 3.0],
        },
        "kline": {
            "color": "0.82",
            "linewidth": 0.9,
            "linestyle": "-",
        },
        "dos_zero_line": {
            "color": "0.55",
            "linewidth": 0.9,
            "linestyle": "-",
        },
        "center_axis": {
            "color": "0.15",
            "linewidth": 1.1,
        },
        "axes": {
            "linewidth": 1.1,
        },
    },
    "labels": {
        "energy": "Energy (eV)",
        "band": "k-path",
        "dos": "DOS (states/eV)",
        "manual_klabels": None,
        "band_legend": {
            "enabled": True,
            "loc": "upper left",
            "anchor": None,
        },
        "dos_legend": {
            "enabled": True,
            "loc": "center right",
            "anchor": [1.0, 0.5],
        },
        "spin_up_text": {
            "enabled": True,
            "text": "Spin up",
            "position": [0.94, 0.98],
            "ha": "right",
            "va": "top",
        },
        "spin_down_text": {
            "enabled": True,
            "text": "Spin down",
            "position": [0.06, 0.98],
            "ha": "left",
            "va": "top",
        },
    },
}


@dataclass
class BandData:
    path: Path
    bands: list[np.ndarray]
    k_path: np.ndarray
    special_k: list[float]
    spin_polarized: bool
    nkpts: int | None
    nbands: int | None


@dataclass
class KLabelSet:
    positions: list[float]
    labels: list[str]
    path: Path


@dataclass
class DosData:
    path: Path
    energy: np.ndarray
    up: np.ndarray
    down: np.ndarray | None


@dataclass
class PdosEntry:
    path: Path
    label: str
    energy: np.ndarray
    total: np.ndarray
    spin: str | None


def deep_merge_dicts(base: dict[str, object], updates: dict[str, object]) -> dict[str, object]:
    merged = copy.deepcopy(base)
    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge_dicts(merged[key], value)  # type: ignore[arg-type]
        else:
            merged[key] = value
    return merged


def find_project_config(directory: Path) -> Path | None:
    for name in DEFAULT_CONFIG_FILENAMES:
        candidate = directory / name
        if candidate.is_file():
            return candidate
    return None


def strip_json_comments(text: str) -> str:
    result: list[str] = []
    in_string = False
    escape = False
    index = 0

    while index < len(text):
        char = text[index]
        next_char = text[index + 1] if index + 1 < len(text) else ""

        if in_string:
            result.append(char)
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            index += 1
            continue

        if char == '"':
            in_string = True
            result.append(char)
            index += 1
            continue

        if char == "/" and next_char == "/":
            index += 2
            while index < len(text) and text[index] not in "\r\n":
                index += 1
            continue

        if char == "/" and next_char == "*":
            index += 2
            while index + 1 < len(text) and not (text[index] == "*" and text[index + 1] == "/"):
                index += 1
            index += 2
            continue

        result.append(char)
        index += 1

    return "".join(result)


def load_project_config(directory: Path, explicit_path: Path | None) -> tuple[dict[str, object], Path | None]:
    config = copy.deepcopy(DEFAULT_CONFIG)
    config_path = explicit_path.resolve() if explicit_path is not None else find_project_config(directory)
    if config_path is None:
        return config, None

    # 只要当前目录里存在 band_dos_config.json（或你手动用 --config 指定了配置文件），
    # 这个配置文件就会覆盖 DEFAULT_CONFIG 里的对应字段。
    # 因此如果你发现“明明改了脚本里的默认值却不生效”，
    # 最常见原因就是：外部 JSON 配置把它覆盖回去了。
    with config_path.open("r", encoding="utf-8") as handle:
        raw_text = handle.read()
    loaded = json.loads(strip_json_comments(raw_text))

    if not isinstance(loaded, dict):
        raise ValueError(f"Configuration file {config_path.name} must contain a JSON object.")
    return deep_merge_dicts(config, loaded), config_path


def config_section(config: dict[str, object], key: str) -> dict[str, object]:
    value = config.get(key, {})
    if not isinstance(value, dict):
        raise ValueError(f"Configuration section '{key}' must be a JSON object.")
    return value


def anchor_from_config(value: object) -> tuple[float, float] | None:
    if value is None:
        return None
    if isinstance(value, (list, tuple)) and len(value) == 2:
        return float(value[0]), float(value[1])
    raise ValueError("Anchor values must be a two-element array, for example [1.0, 0.5].")


def window_from_config(value: object, key: str) -> tuple[float, float] | None:
    if value is None:
        return None
    if isinstance(value, (list, tuple)) and len(value) == 2:
        lower = float(value[0])
        upper = float(value[1])
        if lower >= upper:
            raise ValueError(f"Configuration window '{key}' must satisfy lower < upper.")
        return lower, upper
    raise ValueError(f"Configuration window '{key}' must be a two-element array.")


def normalize_manual_klabels(value: object) -> list[str] | None:
    if value is None:
        return None
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return [prettify_klabel(item) for item in value]
    raise ValueError("labels.manual_klabels must be an array of strings.")


def style_kwargs(style: dict[str, object]) -> dict[str, object]:
    kwargs: dict[str, object] = {}
    if "color" in style:
        kwargs["color"] = style["color"]
    if "linewidth" in style:
        kwargs["linewidth"] = float(style["linewidth"])
    if "alpha" in style:
        kwargs["alpha"] = float(style["alpha"])
    if "linestyle" in style:
        kwargs["linestyle"] = style["linestyle"]
    dash_pattern = style.get("dash_pattern")
    if dash_pattern is not None:
        if not isinstance(dash_pattern, (list, tuple)) or len(dash_pattern) == 0:
            raise ValueError("dash_pattern must be an array of positive numbers.")
        kwargs["linestyle"] = (0, tuple(float(item) for item in dash_pattern))
    return kwargs


def configure_style(config: dict[str, object]) -> None:
    fonts = config_section(config, "fonts")
    styles = config_section(config, "styles")
    axes_style = config_section(styles, "axes")
    plt.rcParams.update(
        {
            "font.family": fonts.get("family", "DejaVu Serif"),
            "mathtext.fontset": fonts.get("mathtext_fontset", "dejavuserif"),
            "axes.linewidth": float(axes_style.get("linewidth", 1.1)),
            "axes.labelsize": float(fonts.get("axes_label_size", 12)),
            "axes.titlesize": float(fonts.get("title_size", 13)),
            "xtick.direction": "in",
            "ytick.direction": "in",
            "xtick.major.size": 5,
            "ytick.major.size": 5,
            "xtick.minor.size": 3,
            "ytick.minor.size": 3,
            "xtick.major.width": 1.0,
            "ytick.major.width": 1.0,
            "xtick.minor.width": 0.8,
            "ytick.minor.width": 0.8,
            "xtick.labelsize": float(fonts.get("tick_label_size", 10)),
            "ytick.labelsize": float(fonts.get("tick_label_size", 10)),
            "legend.fontsize": float(fonts.get("legend_size", 10)),
            "legend.frameon": False,
            "savefig.bbox": "tight",
        }
    )


def natural_key(text: str) -> list[object]:
    return [int(token) if token.isdigit() else token.lower() for token in re.split(r"(\d+)", text)]


def read_preview(path: Path, line_limit: int = 8) -> list[str]:
    preview: list[str] = []
    with path.open("r", encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            stripped = line.strip()
            if not stripped:
                continue
            preview.append(stripped)
            if len(preview) >= line_limit:
                break
    return preview


def detect_file_type(path: Path) -> str | None:
    preview = "\n".join(read_preview(path))
    upper_preview = preview.upper()
    if "BAND-INDEX" in upper_preview or "K-PATH" in upper_preview:
        return "band"
    if "TDOS" in upper_preview:
        return "tdos"
    if "#ENERGY" in upper_preview and "TOT" in upper_preview:
        return "pdos"
    return None


def discover_data_files(directory: Path) -> tuple[Path | None, Path | None, list[Path]]:
    candidates = [
        path
        for path in directory.iterdir()
        if path.is_file() and path.suffix.lower() in {".dat", ".txt"}
    ]

    band_files: list[Path] = []
    tdos_files: list[Path] = []
    pdos_files: list[Path] = []

    for path in sorted(candidates, key=lambda item: natural_key(item.name)):
        file_type = detect_file_type(path)
        if file_type == "band":
            band_files.append(path)
        elif file_type == "tdos":
            tdos_files.append(path)
        elif file_type == "pdos":
            pdos_files.append(path)

    def pick_preferred(files: list[Path], preferred_name: str) -> Path | None:
        if not files:
            return None
        for path in files:
            if path.name.lower() == preferred_name.lower():
                return path
        return files[0]

    return pick_preferred(band_files, "BAND.dat"), pick_preferred(tdos_files, "TDOS.dat"), pdos_files


def find_klabel_file(directory: Path) -> Path | None:
    for name in ("KLABLES", "KLABELS"):
        candidate = directory / name
        if candidate.is_file() and candidate.stat().st_size > 0:
            return candidate
    return None


def parse_numeric_table(path: Path) -> np.ndarray:
    data = np.loadtxt(path, comments="#")
    if data.ndim == 1:
        data = data[np.newaxis, :]
    return data


def detect_special_kpoints(k_path: np.ndarray, tolerance: float = 1e-7) -> list[float]:
    points = [float(k_path[0])]
    for idx in range(1, len(k_path)):
        if abs(k_path[idx] - k_path[idx - 1]) <= tolerance:
            if abs(points[-1] - k_path[idx]) > tolerance:
                points.append(float(k_path[idx]))
    if abs(points[-1] - k_path[-1]) > tolerance:
        points.append(float(k_path[-1]))
    return points


def parse_band_file(path: Path, fermi: float) -> BandData:
    bands: list[np.ndarray] = []
    current_band: list[tuple[float, float, float]] = []
    nkpts = None
    nbands = None
    spin_polarized = False

    with path.open("r", encoding="utf-8", errors="ignore") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line:
                continue

            if line.startswith("#"):
                match = re.search(r"NKPTS\s*&\s*NBANDS:\s*(\d+)\s+(\d+)", line, flags=re.IGNORECASE)
                if match:
                    nkpts = int(match.group(1))
                    nbands = int(match.group(2))

                if "Band-Index" in line:
                    if current_band:
                        bands.append(np.asarray(current_band, dtype=float))
                        current_band = []
                continue

            parts = line.split()
            if len(parts) < 2:
                continue

            k_value = float(parts[0])
            up_value = float(parts[1]) - fermi
            down_value = float(parts[2]) - fermi if len(parts) >= 3 else np.nan
            spin_polarized = spin_polarized or len(parts) >= 3
            current_band.append((k_value, up_value, down_value))

    if current_band:
        bands.append(np.asarray(current_band, dtype=float))

    if not bands:
        raise ValueError(f"Failed to read band data from {path.name}.")

    k_path = bands[0][:, 0]
    special_k = detect_special_kpoints(k_path)
    return BandData(
        path=path,
        bands=bands,
        k_path=k_path,
        special_k=special_k,
        spin_polarized=spin_polarized,
        nkpts=nkpts,
        nbands=nbands,
    )


def parse_tdos_file(path: Path, fermi: float) -> DosData:
    data = parse_numeric_table(path)
    if data.shape[1] < 2:
        raise ValueError(f"TDOS file {path.name} does not contain enough columns.")

    energy = data[:, 0] - fermi
    # Some DOS exporters write spin-down values as negative numbers so they
    # can be mirrored directly. We store magnitudes here and handle the
    # left/right placement only during plotting.
    up = np.abs(data[:, 1])
    down = np.abs(data[:, 2]) if data.shape[1] >= 3 else None
    return DosData(path=path, energy=energy, up=up, down=down)


def parse_pdos_label(path: Path) -> tuple[str, str | None]:
    tokens = re.split(r"[_\-\s]+", path.stem)
    if tokens and tokens[0].upper() == "PDOS":
        tokens = tokens[1:]

    spin: str | None = None
    if tokens:
        last = tokens[-1].upper()
        if last in SPIN_UP_TOKENS:
            spin = "up"
            tokens = tokens[:-1]
        elif last in SPIN_DOWN_TOKENS:
            spin = "down"
            tokens = tokens[:-1]

    label = "_".join(tokens).strip("_") or path.stem
    return label, spin


def parse_pdos_file(path: Path, fermi: float) -> PdosEntry:
    data = parse_numeric_table(path)
    if data.shape[1] < 2:
        raise ValueError(f"PDOS file {path.name} does not contain enough columns.")

    label, spin = parse_pdos_label(path)
    energy = data[:, 0] - fermi
    # Normalize signed DOS exports to positive magnitudes.
    total = np.abs(data[:, -1])
    return PdosEntry(path=path, label=label, energy=energy, total=total, spin=spin)


def aggregate_pdos(entries: Iterable[PdosEntry]) -> OrderedDict[str, dict[str, np.ndarray | str | None]]:
    grouped: OrderedDict[str, dict[str, np.ndarray | str | None]] = OrderedDict()

    for entry in sorted(entries, key=lambda item: natural_key(item.label)):
        if entry.label not in grouped:
            grouped[entry.label] = {
                "energy": entry.energy,
                "up": np.zeros_like(entry.total),
                "down": np.zeros_like(entry.total),
                "has_up": False,
                "has_down": False,
            }
        else:
            reference_energy = grouped[entry.label]["energy"]
            if not np.allclose(reference_energy, entry.energy, atol=1e-6):
                raise ValueError(f"Energy grids for {entry.label} PDOS files do not match.")

        group = grouped[entry.label]
        if entry.spin == "down":
            group["down"] = np.asarray(group["down"]) + entry.total
            group["has_down"] = True
        else:
            group["up"] = np.asarray(group["up"]) + entry.total
            group["has_up"] = True

    return grouped


def infer_energy_window(
    band_data: BandData | None,
    tdos_data: DosData | None,
    pdos_groups: OrderedDict[str, dict[str, np.ndarray | str | None]],
    emin: float | None,
    emax: float | None,
) -> tuple[float, float]:
    if emin is not None and emax is not None:
        return emin, emax

    energy_values: list[np.ndarray] = []
    if band_data is not None:
        band_energies = [band[:, 1] for band in band_data.bands]
        if band_data.spin_polarized:
            band_energies.extend(band[:, 2] for band in band_data.bands if not np.isnan(band[:, 2]).all())
        energy_values.extend(band_energies)

    if tdos_data is not None:
        energy_values.append(tdos_data.energy)

    for group in pdos_groups.values():
        energy_values.append(np.asarray(group["energy"]))

    if not energy_values:
        raise ValueError("No energy data were found for plotting.")

    global_min = min(float(np.min(values)) for values in energy_values)
    global_max = max(float(np.max(values)) for values in energy_values)

    if emin is None and emax is None:
        if global_min <= 0.0 <= global_max:
            default_min = max(global_min, -6.0)
            default_max = min(global_max, 6.0)
            if default_max - default_min >= 2.0:
                return default_min, default_max
        return global_min, global_max

    return (
        emin if emin is not None else global_min,
        emax if emax is not None else global_max,
    )


def format_klabels(raw: str | None, count: int) -> list[str] | None:
    if raw is None:
        return None

    labels = [label.strip() for label in raw.split(",")]
    if len(labels) != count:
        raise ValueError(
            f"Received {len(labels)} k-point labels, but detected {count} high-symmetry positions."
        )
    return labels


def prettify_klabel(label: str) -> str:
    replacements = {
        "GAMMA": r"$\Gamma$",
        "DELTA": r"$\Delta$",
        "SIGMA": r"$\Sigma$",
        "LAMBDA": r"$\Lambda$",
    }

    parts = [part.strip() for part in label.split("|")]
    pretty_parts = [replacements.get(part.upper(), part) for part in parts]
    return "|".join(pretty_parts)


def parse_klabel_file(path: Path) -> KLabelSet:
    positions: list[float] = []
    labels: list[str] = []

    with path.open("r", encoding="utf-8", errors="ignore") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line or line.startswith("*") or line.upper().startswith("K-LABEL"):
                continue

            parts = line.split()
            if len(parts) < 2:
                continue

            label = parts[0]
            try:
                coordinate = float(parts[-1])
            except ValueError:
                continue

            labels.append(prettify_klabel(label))
            positions.append(coordinate)

    if not positions:
        raise ValueError(f"No valid k-label entries were found in {path.name}.")

    return KLabelSet(positions=positions, labels=labels, path=path)


def visible_mask(energy: np.ndarray, emin: float, emax: float) -> np.ndarray:
    return (energy >= emin) & (energy <= emax)


def compute_dos_extent(
    tdos_data: DosData | None,
    pdos_groups: OrderedDict[str, dict[str, np.ndarray | str | None]],
    emin: float,
    emax: float,
    margin_ratio: float,
) -> float:
    maxima: list[float] = []

    if tdos_data is not None:
        mask = visible_mask(tdos_data.energy, emin, emax)
        if np.any(mask):
            maxima.append(float(np.max(np.abs(tdos_data.up[mask]))))
            if tdos_data.down is not None:
                maxima.append(float(np.max(np.abs(tdos_data.down[mask]))))

    for group in pdos_groups.values():
        energy = np.asarray(group["energy"])
        mask = visible_mask(energy, emin, emax)
        if not np.any(mask):
            continue
        maxima.append(float(np.max(np.abs(np.asarray(group["up"])[mask]))))
        maxima.append(float(np.max(np.abs(np.asarray(group["down"])[mask]))))

    max_value = max(maxima, default=1.0)
    return max_value * margin_ratio if max_value > 0 else 1.0


def resolve_y_limits(
    band_data: BandData | None,
    tdos_data: DosData | None,
    pdos_groups: OrderedDict[str, dict[str, np.ndarray | str | None]],
    axes_config: dict[str, object],
    share_y: bool,
) -> tuple[tuple[float, float] | None, tuple[float, float] | None]:
    energy_window = window_from_config(axes_config.get("energy_window"), "axes.energy_window")
    band_ylim = window_from_config(axes_config.get("band_ylim"), "axes.band_ylim")
    dos_ylim = window_from_config(axes_config.get("dos_ylim"), "axes.dos_ylim")

    auto_window = infer_energy_window(
        band_data,
        tdos_data,
        pdos_groups,
        energy_window[0] if energy_window is not None else None,
        energy_window[1] if energy_window is not None else None,
    )

    resolved_band_ylim = band_ylim if band_ylim is not None else auto_window
    resolved_dos_ylim = dos_ylim if dos_ylim is not None else auto_window

    if share_y:
        if band_ylim is not None and dos_ylim is not None and not np.allclose(band_ylim, dos_ylim, atol=1e-8):
            raise ValueError("When layout.share_y is true, axes.band_ylim and axes.dos_ylim must match.")
        shared_ylim = band_ylim or dos_ylim or auto_window
        return shared_ylim, shared_ylim

    return resolved_band_ylim, resolved_dos_ylim


def resolve_band_xlim(band_data: BandData | None, axes_config: dict[str, object]) -> tuple[float, float] | None:
    if band_data is None:
        return None

    # band 横坐标范围的读取逻辑：
    # 1. 优先看配置里的 axes.band_xlim
    # 2. 如果它是 null，就自动使用整条 band 路径的最小值和最大值
    # 3. 后面 main() 里还会再用命令行参数 --band-xmin / --band-xmax 做最后覆盖
    # 所以如果想让 band 横坐标范围真正改变，必须保证：
    # - band_dos_config.json 里的 axes.band_xlim 不是 null
    #   或者
    # - 运行时明确传入 --band-xmin / --band-xmax
    configured = window_from_config(axes_config.get("band_xlim"), "axes.band_xlim")
    if configured is not None:
        return configured
    return float(band_data.k_path[0]), float(band_data.k_path[-1])


def resolve_dos_xlim(
    tdos_data: DosData | None,
    pdos_groups: OrderedDict[str, dict[str, np.ndarray | str | None]],
    axes_config: dict[str, object],
    dos_ylim: tuple[float, float] | None,
) -> tuple[float, float] | None:
    configured = window_from_config(axes_config.get("dos_xlim"), "axes.dos_xlim")
    if configured is not None:
        return configured
    if tdos_data is None and not pdos_groups:
        return None
    if dos_ylim is None:
        raise ValueError("DOS y-limits must be resolved before DOS x-limits.")

    margin_ratio = float(axes_config.get("dos_margin_ratio", 1.08))
    extent = compute_dos_extent(tdos_data, pdos_groups, dos_ylim[0], dos_ylim[1], margin_ratio)
    return -extent, extent


def apply_spine_style(axis: plt.Axes, side: str, style: dict[str, object], visible: bool = True) -> None:
    spine = axis.spines[side]
    spine.set_visible(visible)
    if visible:
        spine.set_linewidth(float(style.get("linewidth", 1.1)))
        if "color" in style:
            spine.set_color(style["color"])


def legend_kwargs(section: dict[str, object]) -> dict[str, object]:
    kwargs: dict[str, object] = {"loc": section.get("loc", "best")}
    anchor = anchor_from_config(section.get("anchor"))
    if anchor is not None:
        kwargs["bbox_to_anchor"] = anchor
    return kwargs


def position_from_text_config(section: dict[str, object], fallback: tuple[float, float]) -> tuple[float, float]:
    position = section.get("position")
    anchor = anchor_from_config(position)
    return fallback if anchor is None else anchor


def override_window(
    current: tuple[float, float] | None,
    lower: float | None,
    upper: float | None,
    label: str,
) -> tuple[float, float] | None:
    if lower is None and upper is None:
        return current
    if current is None:
        raise ValueError(f"Cannot override {label} because its automatic range could not be determined.")
    updated = (
        float(lower) if lower is not None else current[0],
        float(upper) if upper is not None else current[1],
    )
    if updated[0] >= updated[1]:
        raise ValueError(f"{label} requires lower < upper.")
    return updated


def plot_band_panel(
    axis: plt.Axes,
    band_data: BandData,
    y_limits: tuple[float, float],
    x_limits: tuple[float, float],
    tick_positions: list[float] | None,
    klabels: list[str] | None,
    config: dict[str, object],
) -> None:
    styles = config_section(config, "styles")
    labels_config = config_section(config, "labels")
    axes_config = config_section(config, "axes")
    fonts = config_section(config, "fonts")
    kline_style = config_section(styles, "kline")
    up_style = config_section(styles, "spin_up")
    down_style = config_section(styles, "spin_down")
    fermi_style = config_section(styles, "fermi_line")
    legend_config = config_section(labels_config, "band_legend")

    k_positions = tick_positions if tick_positions is not None else band_data.special_k

    for position in k_positions[1:-1]:
        if x_limits[0] <= position <= x_limits[1]:
            axis.axvline(position, zorder=0, **style_kwargs(kline_style))

    for band in band_data.bands:
        axis.plot(band[:, 0], band[:, 1], **style_kwargs(up_style))
        if band_data.spin_polarized and not np.isnan(band[:, 2]).all():
            axis.plot(band[:, 0], band[:, 2], **style_kwargs(down_style))

    axis.axhline(0.0, **style_kwargs(fermi_style))
    axis.set_xlim(*x_limits)
    axis.set_ylim(*y_limits)
    axis.set_ylabel(str(labels_config.get("energy", "Energy (eV)")))
    axis.set_xlabel(str(labels_config.get("band", "k-path")))
    klabels_position = str(axes_config.get("klabels_position", "top")).lower()
    if klabels_position not in {"top", "bottom"}:
        raise ValueError("axes.klabels_position must be 'top' or 'bottom'.")
    axis.xaxis.set_label_position(klabels_position)
    axis.yaxis.set_major_locator(MaxNLocator(nbins=7))
    axis.yaxis.set_minor_locator(AutoMinorLocator(2))

    show_numeric = bool(axes_config.get("show_numeric_klabels_when_missing", True))
    all_labels = (
        klabels
        if klabels is not None
        else ([f"{value:.2f}" for value in k_positions] if show_numeric else [""] * len(k_positions))
    )

    # 关键说明：
    # matplotlib 在调用 set_xticks(...) 时，可能会自动把 x 轴范围扩展到包含全部刻度。
    # 这会导致即使前面设置了 band_xlim，图还是被“撑回”整条 k 路径。
    # 所以这里必须只保留当前显示范围内的 k 点刻度，并在最后再强制一次 set_xlim。
    visible_tick_pairs = [
        (position, label)
        for position, label in zip(k_positions, all_labels)
        if x_limits[0] - 1e-8 <= position <= x_limits[1] + 1e-8
    ]
    visible_positions = [item[0] for item in visible_tick_pairs]
    visible_labels = [item[1] for item in visible_tick_pairs]

    axis.set_xticks(visible_positions)
    axis.set_xticklabels(visible_labels, fontsize=float(fonts.get("tick_label_size", 10)))
    label_top = klabels_position == "top"
    axis.tick_params(
        axis="x",
        which="both",
        top=True,
        labeltop=label_top,
        bottom=True,
        labelbottom=not label_top,
        pad=float(axes_config.get("klabel_pad", 4.0)),
    )
    axis.set_xlim(*x_limits)

    if band_data.spin_polarized and bool(legend_config.get("enabled", True)):
        handles = [
            Line2D([0], [0], label="Spin up", **style_kwargs(up_style)),
            Line2D([0], [0], label="Spin down", **style_kwargs(down_style)),
        ]
        axis.legend(
            handles=handles,
            handlelength=2.2,
            fontsize=float(fonts.get("legend_size", 10)),
            **legend_kwargs(legend_config),
        )


def plot_dos_panel(
    axis: plt.Axes,
    tdos_data: DosData | None,
    pdos_groups: OrderedDict[str, dict[str, np.ndarray | str | None]],
    y_limits: tuple[float, float],
    x_limits: tuple[float, float],
    config: dict[str, object],
) -> None:
    styles = config_section(config, "styles")
    labels_config = config_section(config, "labels")
    fonts = config_section(config, "fonts")
    tdos_style = config_section(styles, "tdos")
    pdos_style = config_section(styles, "pdos")
    fermi_style = config_section(styles, "fermi_line")
    zero_style = config_section(styles, "dos_zero_line")
    legend_config = config_section(labels_config, "dos_legend")

    if tdos_data is not None:
        axis.fill_betweenx(
            tdos_data.energy,
            0.0,
            tdos_data.up,
            color=tdos_style.get("fill_color", "0.88"),
            alpha=float(tdos_style.get("fill_alpha", 0.55)),
            linewidth=0,
            zorder=1,
        )
        axis.plot(tdos_data.up, tdos_data.energy, zorder=4, **style_kwargs(tdos_style))
        if tdos_data.down is not None:
            axis.fill_betweenx(
                tdos_data.energy,
                0.0,
                -tdos_data.down,
                color=tdos_style.get("fill_color", "0.88"),
                alpha=float(tdos_style.get("fill_alpha", 0.55)),
                linewidth=0,
                zorder=1,
            )
            axis.plot(-tdos_data.down, tdos_data.energy, zorder=4, **style_kwargs(tdos_style))

    legend_handles = [Line2D([0], [0], label="TDOS", **style_kwargs(tdos_style))] if tdos_data is not None else []

    for idx, (label, group) in enumerate(pdos_groups.items()):
        color = PALETTE[idx % len(PALETTE)]
        energy = np.asarray(group["energy"])
        up_values = np.asarray(group["up"])
        down_values = np.asarray(group["down"])
        has_up = bool(group["has_up"])
        has_down = bool(group["has_down"])
        current_style = dict(pdos_style)
        current_style["color"] = color

        if has_up:
            axis.plot(up_values, energy, zorder=3, **style_kwargs(current_style))
        if has_down:
            axis.plot(-down_values, energy, zorder=3, **style_kwargs(current_style))
        legend_handles.append(Line2D([0], [0], label=label, **style_kwargs(current_style)))

    axis.axhline(0.0, **style_kwargs(fermi_style))
    axis.axvline(0.0, **style_kwargs(zero_style))
    axis.set_ylim(*y_limits)
    axis.set_xlim(*x_limits)
    axis.set_xlabel(str(labels_config.get("dos", "DOS (states/eV)")))
    axis.tick_params(axis="y", labelleft=False)
    axis.yaxis.set_minor_locator(AutoMinorLocator(2))
    axis.xaxis.set_major_locator(MaxNLocator(nbins=5))
    axis.xaxis.set_minor_locator(AutoMinorLocator(2))

    if legend_handles and bool(legend_config.get("enabled", True)):
        axis.legend(
            handles=legend_handles,
            handlelength=2.2,
            fontsize=float(fonts.get("legend_size", 10)),
            **legend_kwargs(legend_config),
        )

    spin_down_text = config_section(labels_config, "spin_down_text")
    spin_up_text = config_section(labels_config, "spin_up_text")
    if bool(spin_down_text.get("enabled", True)):
        down_position = position_from_text_config(spin_down_text, (0.06, 0.98))
        axis.text(
            down_position[0],
            down_position[1],
            str(spin_down_text.get("text", "Spin down")),
            transform=axis.transAxes,
            ha=str(spin_down_text.get("ha", "left")),
            va=str(spin_down_text.get("va", "top")),
            fontsize=float(fonts.get("legend_size", 10)),
        )
    if bool(spin_up_text.get("enabled", True)):
        up_position = position_from_text_config(spin_up_text, (0.94, 0.98))
        axis.text(
            up_position[0],
            up_position[1],
            str(spin_up_text.get("text", "Spin up")),
            transform=axis.transAxes,
            ha=str(spin_up_text.get("ha", "right")),
            va=str(spin_up_text.get("va", "top")),
            fontsize=float(fonts.get("legend_size", 10)),
        )


def build_figure(
    band_data: BandData | None,
    tdos_data: DosData | None,
    pdos_groups: OrderedDict[str, dict[str, np.ndarray | str | None]],
    band_xlim: tuple[float, float] | None,
    band_ylim: tuple[float, float] | None,
    dos_xlim: tuple[float, float] | None,
    dos_ylim: tuple[float, float] | None,
    tick_positions: list[float] | None,
    klabels: list[str] | None,
    config: dict[str, object],
) -> plt.Figure:
    figure_config = config_section(config, "figure")
    layout_config = config_section(config, "layout")
    styles = config_section(config, "styles")
    center_style = config_section(styles, "center_axis")
    title = figure_config.get("title")
    has_band = band_data is not None
    has_dos = tdos_data is not None or bool(pdos_groups)

    if has_band and has_dos:
        fig = plt.figure(figsize=tuple(float(item) for item in figure_config.get("figsize", [10.6, 6.6])))
        grid = fig.add_gridspec(
            1,
            2,
            width_ratios=[float(layout_config.get("band_ratio", 3.8)), float(layout_config.get("dos_ratio", 1.6))],
            wspace=float(layout_config.get("panel_gap", 0.0)),
        )
        band_ax = fig.add_subplot(grid[0, 0])
        dos_ax = fig.add_subplot(grid[0, 1], sharey=band_ax if bool(layout_config.get("share_y", True)) else None)
        if band_xlim is None or band_ylim is None or dos_xlim is None or dos_ylim is None:
            raise ValueError("Band/DOS axis limits must be resolved before plotting.")

        plot_band_panel(band_ax, band_data, band_ylim, band_xlim, tick_positions, klabels, config)
        plot_dos_panel(dos_ax, tdos_data, pdos_groups, dos_ylim, dos_xlim, config)

        if bool(layout_config.get("share_center_axis", True)):
            apply_spine_style(band_ax, "right", center_style, visible=False)
            apply_spine_style(dos_ax, "left", center_style, visible=True)
        else:
            apply_spine_style(band_ax, "right", center_style, visible=True)
            apply_spine_style(dos_ax, "left", center_style, visible=True)
        fig.subplots_adjust(wspace=float(layout_config.get("panel_gap", 0.0)))
    elif has_band:
        fig, band_ax = plt.subplots(1, 1, figsize=tuple(float(item) for item in figure_config.get("figsize", [7.8, 6.4])))
        if band_xlim is None or band_ylim is None:
            raise ValueError("Band axis limits must be resolved before plotting.")
        plot_band_panel(band_ax, band_data, band_ylim, band_xlim, tick_positions, klabels, config)
    elif has_dos:
        fig, dos_ax = plt.subplots(1, 1, figsize=tuple(float(item) for item in figure_config.get("figsize", [5.6, 6.4])))
        if dos_xlim is None or dos_ylim is None:
            raise ValueError("DOS axis limits must be resolved before plotting.")
        plot_dos_panel(dos_ax, tdos_data, pdos_groups, dos_ylim, dos_xlim, config)
        dos_ax.set_ylabel(str(config_section(config, "labels").get("energy", "Energy (eV)")))
        dos_ax.tick_params(axis="y", labelleft=True)
    else:
        raise ValueError("No band or DOS data were detected.")

    if title:
        fig.suptitle(
            str(title),
            y=float(figure_config.get("title_y", 1.01)),
            fontsize=float(config_section(config, "fonts").get("title_size", 13)),
        )
    return fig


def apply_cli_overrides(config: dict[str, object], args: argparse.Namespace) -> dict[str, object]:
    merged = copy.deepcopy(config)
    figure_config = config_section(merged, "figure")
    axes_config = config_section(merged, "axes")
    fonts = config_section(merged, "fonts")

    if args.fermi is not None:
        merged["fermi"] = float(args.fermi)
    if args.basename is not None:
        figure_config["basename"] = args.basename
    if args.formats is not None:
        figure_config["formats"] = [item.strip().lower() for item in args.formats.split(",") if item.strip()]
    if args.dpi is not None:
        figure_config["dpi"] = int(args.dpi)
    if args.title is not None:
        figure_config["title"] = args.title
    if args.emin is not None or args.emax is not None:
        current = window_from_config(axes_config.get("energy_window"), "axes.energy_window") or (-6.0, 6.0)
        axes_config["energy_window"] = [
            float(args.emin) if args.emin is not None else current[0],
            float(args.emax) if args.emax is not None else current[1],
        ]
    if args.font_family is not None:
        fonts["family"] = args.font_family
    if args.font_size is not None:
        font_size = float(args.font_size)
        fonts["axes_label_size"] = font_size
        fonts["tick_label_size"] = max(font_size - 2.0, 1.0)
        fonts["legend_size"] = max(font_size - 2.0, 1.0)
        fonts["title_size"] = font_size + 1.0
    if args.klabels_position is not None:
        axes_config["klabels_position"] = args.klabels_position
    if args.show is not None:
        figure_config["show"] = bool(args.show)

    return merged


def resolve_klabel_data(
    directory: Path,
    band_data: BandData | None,
    config: dict[str, object],
    cli_klabels: str | None,
) -> tuple[list[float] | None, list[str] | None, Path | None]:
    if band_data is None:
        return None, None, None

    labels_config = config_section(config, "labels")
    manual_klabels = normalize_manual_klabels(labels_config.get("manual_klabels"))
    if cli_klabels is not None:
        parsed_labels = format_klabels(cli_klabels, len(band_data.special_k))
        return band_data.special_k, parsed_labels, None
    if manual_klabels is not None:
        if len(manual_klabels) != len(band_data.special_k):
            raise ValueError(
                f"labels.manual_klabels contains {len(manual_klabels)} labels, but {len(band_data.special_k)} high-symmetry points were detected."
            )
        return band_data.special_k, manual_klabels, None

    klabel_path = find_klabel_file(directory)
    if klabel_path is not None:
        klabel_set = parse_klabel_file(klabel_path)
        if len(klabel_set.labels) != len(band_data.special_k):
            raise ValueError(
                f"{klabel_set.path.name} contains {len(klabel_set.labels)} labels, but {len(band_data.special_k)} high-symmetry points were detected."
            )
        if not np.allclose(klabel_set.positions, band_data.special_k, atol=5e-3):
            raise ValueError(f"{klabel_set.path.name} coordinates do not match the detected band-path boundaries.")
        return klabel_set.positions, klabel_set.labels, klabel_set.path

    return band_data.special_k, None, None


def save_figure(fig: plt.Figure, output_base: Path, formats: list[str], dpi: int) -> list[Path]:
    saved_paths: list[Path] = []
    for file_format in formats:
        suffix = "." + file_format.lower().lstrip(".")
        output_path = output_base.with_suffix(suffix)
        save_kwargs = {"dpi": dpi} if suffix == ".png" else {}
        fig.savefig(output_path, **save_kwargs)
        saved_paths.append(output_path)
    return saved_paths


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Automatically detect BAND/TDOS/PDOS files in the current folder and plot a configurable publication-style band + DOS figure."
    )
    parser.add_argument(
        "-d",
        "--directory",
        type=Path,
        default=Path.cwd(),
        # 这里的 . 表示“当前文件夹”。
        # 例如：
        #   python plot_band_dos.py --directory .
        # 意思就是让脚本识别你当前所在目录的数据文件，
        # 并优先读取这个目录下的 band_dos_config.json。
        help="Folder containing BAND/DOS data files. Default: current working directory.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Optional JSON configuration file. If omitted, the script will auto-load band_dos_config.json when present.",
    )
    parser.add_argument(
        "--fermi",
        type=float,
        default=None,
        help="Fermi energy to subtract from all energies. Overrides the config file.",
    )
    parser.add_argument("--emin", type=float, default=None, help="Lower shared energy bound in eV.")
    parser.add_argument("--emax", type=float, default=None, help="Upper shared energy bound in eV.")
    parser.add_argument("--band-xmin", type=float, default=None, help="Lower x-limit for the band panel.")
    parser.add_argument("--band-xmax", type=float, default=None, help="Upper x-limit for the band panel.")
    parser.add_argument("--dos-xmin", type=float, default=None, help="Lower x-limit for the DOS panel.")
    parser.add_argument("--dos-xmax", type=float, default=None, help="Upper x-limit for the DOS panel.")
    parser.add_argument(
        "--formats",
        default=None,
        help="Comma-separated output formats. Example: png,pdf,svg. Overrides the config file.",
    )
    parser.add_argument(
        "--basename",
        default=None,
        help="Base name of the saved figure files, without suffix. Overrides the config file.",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=None,
        help="Output DPI for raster formats such as PNG. Overrides the config file.",
    )
    parser.add_argument(
        "--show",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Display the figure window after saving. Use --no-show to force headless output.",
    )
    parser.add_argument(
        "--title",
        default=None,
        help="Optional figure title. Overrides the config file.",
    )
    parser.add_argument(
        "--klabels",
        default=None,
        help="Comma-separated labels for the detected high-symmetry points, for example: G,X,M,G",
    )
    parser.add_argument(
        "--klabels-position",
        choices=("top", "bottom"),
        default=None,
        help="Place the k-point labels on the top or bottom of the band panel.",
    )
    parser.add_argument(
        "--font-family",
        default=None,
        help="Override the global font family, for example 'Times New Roman'.",
    )
    parser.add_argument(
        "--font-size",
        type=float,
        default=None,
        help="Override the base font size used for labels and legends.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    directory = args.directory.resolve()

    if not directory.is_dir():
        print(f"Directory not found: {directory}", file=sys.stderr)
        return 1

    try:
        config, config_path = load_project_config(directory, args.config)
        config = apply_cli_overrides(config, args)
        configure_style(config)
    except Exception as exc:  # noqa: BLE001
        print(f"Configuration failed: {exc}", file=sys.stderr)
        return 1

    band_path, tdos_path, pdos_paths = discover_data_files(directory)

    if band_path is None and tdos_path is None and not pdos_paths:
        print(f"No BAND/TDOS/PDOS files were detected in {directory}.", file=sys.stderr)
        return 1

    try:
        fermi = float(config.get("fermi", 0.0))
        band_data = parse_band_file(band_path, fermi) if band_path is not None else None
        tdos_data = parse_tdos_file(tdos_path, fermi) if tdos_path is not None else None
        pdos_entries = [parse_pdos_file(path, fermi) for path in pdos_paths]
        pdos_groups = aggregate_pdos(pdos_entries)
        axes_config = config_section(config, "axes")
        layout_config = config_section(config, "layout")
        band_ylim, dos_ylim = resolve_y_limits(
            band_data,
            tdos_data,
            pdos_groups,
            axes_config,
            bool(layout_config.get("share_y", True)),
        )
        band_xlim = resolve_band_xlim(band_data, axes_config)
        dos_xlim = resolve_dos_xlim(tdos_data, pdos_groups, axes_config, dos_ylim)
        band_xlim = override_window(band_xlim, args.band_xmin, args.band_xmax, "band x-range")
        dos_xlim = override_window(dos_xlim, args.dos_xmin, args.dos_xmax, "DOS x-range")
        tick_positions, klabels, detected_klabel_path = resolve_klabel_data(directory, band_data, config, args.klabels)
        fig = build_figure(
            band_data,
            tdos_data,
            pdos_groups,
            band_xlim,
            band_ylim,
            dos_xlim,
            dos_ylim,
            tick_positions,
            klabels,
            config,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"Plotting failed: {exc}", file=sys.stderr)
        return 1

    figure_config = config_section(config, "figure")
    formats_raw = figure_config.get("formats", ["png", "pdf"])
    if not isinstance(formats_raw, list):
        print("Configuration failed: figure.formats must be an array of strings.", file=sys.stderr)
        return 1
    formats = [str(item).lower() for item in formats_raw]
    output_base = directory / str(figure_config.get("basename", "band_dos"))
    saved_paths = save_figure(fig, output_base, formats, int(figure_config.get("dpi", 500)))

    print(f"Directory: {directory}")
    if config_path is not None:
        print(f"Config file: {config_path}")
    if band_path is not None:
        print(f"Band file: {band_path.name}")
    if tdos_path is not None:
        print(f"TDOS file: {tdos_path.name}")
    if pdos_paths:
        print("PDOS files: " + ", ".join(path.name for path in pdos_paths))
    if band_ylim is not None:
        print(f"Band y-range: {band_ylim[0]:.3f} to {band_ylim[1]:.3f} eV")
    if dos_ylim is not None:
        print(f"DOS y-range: {dos_ylim[0]:.3f} to {dos_ylim[1]:.3f} eV")
    if band_xlim is not None:
        print(f"Band x-range: {band_xlim[0]:.3f} to {band_xlim[1]:.3f}")
    if dos_xlim is not None:
        print(f"DOS x-range: {dos_xlim[0]:.3f} to {dos_xlim[1]:.3f}")
    if saved_paths:
        print("Saved: " + ", ".join(str(path) for path in saved_paths))
    if detected_klabel_path is not None:
        print(f"K-labels: {detected_klabel_path.name}")

    if bool(figure_config.get("show", False)):
        plt.show()
    plt.close(fig)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
