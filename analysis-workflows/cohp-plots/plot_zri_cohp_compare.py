#!/usr/bin/env python
from __future__ import annotations

import argparse
import getpass
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

import matplotlib.pyplot as plt
import numpy as np
import paramiko


DEFAULT_HOST = "172.19.128.49"
DEFAULT_USER = "customer"
DEFAULT_ORI_COHPCAR = "/home/customer/zy/jacs-si-zri4/ori-zri4/cohp_zri_opt/COHPCAR.lobster"
DEFAULT_ORI_ICOHP = "/home/customer/zy/jacs-si-zri4/ori-zri4/cohp_zri_opt/ICOHPLIST.lobster"
DEFAULT_AD_COHPCAR = "/home/customer/zy/jacs-si-zri4/ad-lob/cohp_zri/COHPCAR.lobster"
DEFAULT_AD_ICOHP = "/home/customer/zy/jacs-si-zri4/ad-lob/cohp_zri/ICOHPLIST.lobster"


@dataclass
class BondMeta:
    index: int
    atom_mu: str
    atom_nu: str
    distance: float
    icohp_at_ef: float

    @property
    def pair(self) -> str:
        return f"{self.atom_mu}-{self.atom_nu}"


@dataclass
class Curve:
    energy: np.ndarray
    cohp: np.ndarray
    icohp: np.ndarray


@dataclass
class LobsterDataset:
    name: str
    average: Curve
    bonds: Dict[int, Curve]
    meta: Dict[int, BondMeta]

    def weakest_bond_index(self) -> int:
        return max(self.meta, key=lambda idx: self.meta[idx].icohp_at_ef)

    def strongest_bond_indices(self) -> List[int]:
        weak = self.weakest_bond_index()
        return [idx for idx in sorted(self.meta) if idx != weak]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Plot Zr-I COHP comparison for free ZrI4 and ad-lob."
    )
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--user", default=DEFAULT_USER)
    parser.add_argument("--password", default=None)
    parser.add_argument("--refresh", action="store_true", help="Refetch remote files into cache.")
    parser.add_argument("--emin", type=float, default=-8.0, help="Minimum energy window in eV.")
    parser.add_argument("--emax", type=float, default=4.0, help="Maximum energy window in eV.")
    parser.add_argument(
        "--output-prefix",
        default="zri_cohp_compare",
        help="Output file prefix written next to this script.",
    )
    return parser.parse_args()


def _looks_like_data(line: str) -> bool:
    return bool(re.match(r"^\s*[-+]?\d", line))


def fetch_remote_text(
    client: paramiko.SSHClient,
    remote_path: str,
) -> str:
    command = f"bash -lc 'cat {remote_path}'"
    stdin, stdout, stderr = client.exec_command(command, timeout=120)
    text = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace").strip()
    if err:
        raise RuntimeError(f"Failed to read {remote_path}: {err}")
    return text


def ensure_cache(
    script_dir: Path,
    args: argparse.Namespace,
) -> Dict[str, Path]:
    cache_dir = script_dir / "_cache"
    cache_dir.mkdir(exist_ok=True)
    paths = {
        "ori_cohpcar": cache_dir / "ori_COHPCAR.lobster",
        "ori_icohp": cache_dir / "ori_ICOHPLIST.lobster",
        "ad_cohpcar": cache_dir / "ad_COHPCAR.lobster",
        "ad_icohp": cache_dir / "ad_ICOHPLIST.lobster",
    }

    needs_fetch = args.refresh or any(not path.exists() for path in paths.values())
    if not needs_fetch:
        return paths

    password = args.password or getpass.getpass(f"{args.user}@{args.host} password: ")
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        hostname=args.host,
        username=args.user,
        password=password,
        timeout=20,
        banner_timeout=20,
        auth_timeout=20,
    )
    try:
        remote_map = {
            "ori_cohpcar": DEFAULT_ORI_COHPCAR,
            "ori_icohp": DEFAULT_ORI_ICOHP,
            "ad_cohpcar": DEFAULT_AD_COHPCAR,
            "ad_icohp": DEFAULT_AD_ICOHP,
        }
        for key, remote_path in remote_map.items():
            paths[key].write_text(fetch_remote_text(client, remote_path), encoding="utf-8")
    finally:
        client.close()
    return paths


def parse_icohplist(text: str) -> Dict[int, BondMeta]:
    meta: Dict[int, BondMeta] = {}
    pattern = re.compile(
        r"^\s*(\d+)\s+(\S+)\s+(\S+)\s+([-+0-9.Ee]+)\s+[-+0-9]+\s+[-+0-9]+\s+[-+0-9]+\s+([-+0-9.Ee]+)\s*$"
    )
    for line in text.splitlines():
        match = pattern.match(line)
        if not match:
            continue
        idx = int(match.group(1))
        meta[idx] = BondMeta(
            index=idx,
            atom_mu=match.group(2),
            atom_nu=match.group(3),
            distance=float(match.group(4)),
            icohp_at_ef=float(match.group(5)),
        )
    if not meta:
        raise ValueError("No bond entries found in ICOHPLIST.lobster.")
    return meta


def parse_cohpcar(text: str, meta: Dict[int, BondMeta], name: str) -> LobsterDataset:
    lines = [line.rstrip() for line in text.splitlines() if line.strip()]
    if len(lines) < 5:
        raise ValueError("COHPCAR.lobster looks too short.")

    header_tokens = lines[1].split()
    n_curves = int(header_tokens[0])
    expected_bonds = n_curves - 1
    if expected_bonds != len(meta):
        raise ValueError(
            f"Curve/bond mismatch for {name}: COHPCAR says {expected_bonds} bonds, ICOHP says {len(meta)}."
        )

    bond_labels: List[int] = []
    idx = 2
    while idx < len(lines) and not _looks_like_data(lines[idx]):
        line = lines[idx]
        if line.startswith("Average"):
            idx += 1
            continue
        match = re.match(r"^No\.(\d+):", line)
        if match:
            bond_labels.append(int(match.group(1)))
        idx += 1

    data_rows: List[np.ndarray] = []
    while idx < len(lines):
        row = np.fromstring(lines[idx], sep=" ")
        if row.size:
            data_rows.append(row)
        idx += 1
    data = np.vstack(data_rows)

    expected_columns = 1 + 2 * n_curves
    if data.shape[1] != expected_columns:
        raise ValueError(
            f"Unexpected COHPCAR column count for {name}: got {data.shape[1]}, expected {expected_columns}."
        )

    energy = data[:, 0]
    average = Curve(energy=energy, cohp=data[:, 1], icohp=data[:, 2])
    bonds: Dict[int, Curve] = {}
    for curve_offset, bond_index in enumerate(bond_labels, start=1):
        cohp_col = 1 + 2 * curve_offset
        icohp_col = cohp_col + 1
        bonds[bond_index] = Curve(
            energy=energy,
            cohp=data[:, cohp_col],
            icohp=data[:, icohp_col],
        )

    return LobsterDataset(name=name, average=average, bonds=bonds, meta=meta)


def average_curves(curves: List[Curve]) -> Curve:
    return Curve(
        energy=curves[0].energy,
        cohp=np.mean([curve.cohp for curve in curves], axis=0),
        icohp=np.mean([curve.icohp for curve in curves], axis=0),
    )


def summarize_dataset(dataset: LobsterDataset) -> str:
    lines = [f"[{dataset.name}]"]
    for idx in sorted(dataset.meta):
        meta = dataset.meta[idx]
        lines.append(
            f"{idx:>2d}  {meta.pair:<14}  {meta.distance:7.4f} A  ICOHP(EF) = {meta.icohp_at_ef:8.5f}"
        )
    weak = dataset.weakest_bond_index()
    lines.append(f"Weakest bond: {dataset.meta[weak].pair} ({dataset.meta[weak].distance:.4f} A)")
    return "\n".join(lines)


def plot_comparison(
    ori: LobsterDataset,
    ad: LobsterDataset,
    output_prefix: Path,
    emin: float,
    emax: float,
) -> None:
    weak_idx = ad.weakest_bond_index()
    strong_indices = ad.strongest_bond_indices()

    ori_curve = ori.average
    ad_strong_avg = average_curves([ad.bonds[idx] for idx in strong_indices])
    ad_weak = ad.bonds[weak_idx]

    fig, axes = plt.subplots(1, 2, figsize=(13, 7), sharey=True)
    styles = [
        (axes[0], "cohp", r"$-$COHP", "COHP Energy Comparison"),
        (axes[1], "icohp", r"$-$ICOHP", "Integrated COHP Comparison"),
    ]

    for ax, attr, xlabel, title in styles:
        ax.plot(-getattr(ori_curve, attr), ori_curve.energy, color="black", lw=2.4, label="free ZrI4 average")
        ax.plot(
            -getattr(ad_strong_avg, attr),
            ad_strong_avg.energy,
            color="#1f77b4",
            lw=2.2,
            label="ad-lob strong Zr-I average",
        )
        ax.plot(
            -getattr(ad_weak, attr),
            ad_weak.energy,
            color="#d62728",
            lw=2.2,
            label=f"ad-lob weak bond {ad.meta[weak_idx].pair}",
        )

        for idx in strong_indices:
            curve = ad.bonds[idx]
            meta = ad.meta[idx]
            ax.plot(
                -getattr(curve, attr),
                curve.energy,
                lw=1.0,
                alpha=0.55,
                label=f"{meta.pair} ({meta.distance:.3f} A)",
            )

        ax.axhline(0.0, color="0.45", ls="--", lw=1.0)
        ax.axvline(0.0, color="0.75", ls=":", lw=1.0)
        ax.set_ylim(emin, emax)
        ax.set_xlabel(xlabel)
        ax.set_title(title)
        ax.grid(alpha=0.18, lw=0.5)

    axes[0].set_ylabel(r"$E - E_F$ (eV)")
    axes[1].legend(loc="best", fontsize=9, frameon=False)

    fig.suptitle("Zr-I COHP Comparison: free ZrI4 vs ad-lob", fontsize=14)
    fig.tight_layout()
    fig.savefig(output_prefix.with_suffix(".png"), dpi=300, bbox_inches="tight")
    fig.savefig(output_prefix.with_suffix(".svg"), bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 5))
    labels = ["free avg"] + [ad.meta[idx].pair for idx in sorted(ad.meta)]
    values = [-np.mean([meta.icohp_at_ef for meta in ori.meta.values()])] + [
        -ad.meta[idx].icohp_at_ef for idx in sorted(ad.meta)
    ]
    colors = ["black"] + ["#d62728" if idx == weak_idx else "#1f77b4" for idx in sorted(ad.meta)]
    ax.bar(labels, values, color=colors)
    ax.set_ylabel(r"$-$ICOHP at $E_F$")
    ax.set_title("Zr-I Bond Strength Summary")
    ax.grid(axis="y", alpha=0.18, lw=0.5)
    for tick in ax.get_xticklabels():
        tick.set_rotation(18)
        tick.set_ha("right")
    fig.tight_layout()
    fig.savefig(output_prefix.with_name(output_prefix.name + "_bar").with_suffix(".png"), dpi=300, bbox_inches="tight")
    plt.close(fig)


def write_summary(
    output_prefix: Path,
    ori: LobsterDataset,
    ad: LobsterDataset,
) -> None:
    text = "\n\n".join([summarize_dataset(ori), summarize_dataset(ad)])
    text += "\n\nComparison\n"
    ori_avg = np.mean([meta.icohp_at_ef for meta in ori.meta.values()])
    weak = ad.weakest_bond_index()
    text += f"free ZrI4 average ICOHP(EF) = {ori_avg:.5f}\n"
    text += f"ad-lob weakest bond = {ad.meta[weak].pair}, ICOHP(EF) = {ad.meta[weak].icohp_at_ef:.5f}\n"
    text += "Note: plots are rendered as -COHP / -ICOHP so bonding states appear on the positive x-axis.\n"
    output_prefix.with_suffix(".txt").write_text(text, encoding="utf-8")


def main() -> None:
    args = parse_args()
    script_dir = Path(__file__).resolve().parent
    cache = ensure_cache(script_dir, args)

    ori = LobsterDataset(
        name="free ZrI4",
        average=Curve(np.array([]), np.array([]), np.array([])),
        bonds={},
        meta={},
    )
    ad = LobsterDataset(
        name="ad-lob",
        average=Curve(np.array([]), np.array([]), np.array([])),
        bonds={},
        meta={},
    )

    ori_meta = parse_icohplist(cache["ori_icohp"].read_text(encoding="utf-8"))
    ad_meta = parse_icohplist(cache["ad_icohp"].read_text(encoding="utf-8"))
    ori = parse_cohpcar(cache["ori_cohpcar"].read_text(encoding="utf-8"), ori_meta, "free ZrI4")
    ad = parse_cohpcar(cache["ad_cohpcar"].read_text(encoding="utf-8"), ad_meta, "ad-lob")

    output_prefix = script_dir / args.output_prefix
    plot_comparison(ori, ad, output_prefix, args.emin, args.emax)
    write_summary(output_prefix, ori, ad)

    print(f"Saved: {output_prefix.with_suffix('.png')}")
    print(f"Saved: {output_prefix.with_suffix('.svg')}")
    print(f"Saved: {output_prefix.with_name(output_prefix.name + '_bar').with_suffix('.png')}")
    print(f"Saved: {output_prefix.with_suffix('.txt')}")


if __name__ == "__main__":
    main()
