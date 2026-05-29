#!/usr/bin/env python3
"""Randomize atomic positions in a VASP/POSCAR file.

The script keeps the lattice, species, and atom counts unchanged, and
regenerates atomic positions as random fractional coordinates. A minimum
interatomic distance in angstroms can be enforced under periodic boundary
conditions to avoid severe overlaps.
"""

from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Randomize atomic positions in a VASP/POSCAR file."
    )
    parser.add_argument("input", help="Input POSCAR/vasp file path")
    parser.add_argument(
        "-o",
        "--output",
        help="Output file path (default: <input>.randomized.vasp)",
    )
    parser.add_argument(
        "--min-distance",
        type=float,
        default=1.8,
        help="Minimum atom-atom distance in angstroms (default: 1.8)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        help="Random seed for reproducible structures",
    )
    parser.add_argument(
        "--max-attempts",
        type=int,
        default=20000,
        help="Maximum placement attempts per atom (default: 20000)",
    )
    return parser.parse_args()


def is_int_list(tokens: list[str]) -> bool:
    if not tokens:
        return False
    try:
        for token in tokens:
            int(token)
    except ValueError:
        return False
    return True


def parse_poscar(lines: list[str]) -> dict:
    if len(lines) < 9:
        raise ValueError("File is too short to be a valid POSCAR/vasp file.")

    scale = float(lines[1].split()[0])
    lattice = []
    for idx in range(2, 5):
        tokens = lines[idx].split()
        if len(tokens) < 3:
            raise ValueError(f"Invalid lattice vector on line {idx + 1}.")
        lattice.append([float(tokens[0]), float(tokens[1]), float(tokens[2])])

    species_line = 5
    counts_line = 6
    species_tokens = lines[species_line].split()
    if is_int_list(species_tokens):
        species = None
        counts = [int(token) for token in species_tokens]
        coord_header_idx = 6
    else:
        species = species_tokens
        counts_tokens = lines[counts_line].split()
        if not is_int_list(counts_tokens):
            raise ValueError("Could not parse atom counts line.")
        counts = [int(token) for token in counts_tokens]
        coord_header_idx = 7

    selective_dynamics = False
    coord_mode_line = lines[coord_header_idx].strip().lower()
    if coord_mode_line.startswith("s"):
        selective_dynamics = True
        coord_header_idx += 1
        coord_mode_line = lines[coord_header_idx].strip().lower()

    if not coord_mode_line or coord_mode_line[0] not in {"d", "c", "k"}:
        raise ValueError("Could not find coordinate mode line (Direct/Cartesian).")

    atom_count = sum(counts)
    coords_start = coord_header_idx + 1
    coords_end = coords_start + atom_count
    if len(lines) < coords_end:
        raise ValueError("File does not contain enough atomic coordinate lines.")

    suffixes = []
    for line in lines[coords_start:coords_end]:
        tokens = line.split()
        suffixes.append(tokens[3:])

    return {
        "scale": scale,
        "lattice": lattice,
        "species": species,
        "counts": counts,
        "selective_dynamics": selective_dynamics,
        "coord_mode_line_index": coord_header_idx,
        "coords_start": coords_start,
        "coords_end": coords_end,
        "atom_count": atom_count,
        "suffixes": suffixes,
    }


def scaled_lattice(lattice: list[list[float]], scale: float) -> list[list[float]]:
    return [[scale * value for value in row] for row in lattice]


def minimum_image_fractional(delta: list[float]) -> list[float]:
    return [value - round(value) for value in delta]


def frac_to_cart(frac: list[float], lattice: list[list[float]]) -> list[float]:
    x = frac[0] * lattice[0][0] + frac[1] * lattice[1][0] + frac[2] * lattice[2][0]
    y = frac[0] * lattice[0][1] + frac[1] * lattice[1][1] + frac[2] * lattice[2][1]
    z = frac[0] * lattice[0][2] + frac[1] * lattice[1][2] + frac[2] * lattice[2][2]
    return [x, y, z]


def distance_pbc_frac(a: list[float], b: list[float], lattice: list[list[float]]) -> float:
    delta_frac = minimum_image_fractional([a[i] - b[i] for i in range(3)])
    delta_cart = frac_to_cart(delta_frac, lattice)
    return math.sqrt(sum(value * value for value in delta_cart))


def generate_random_positions(
    atom_count: int,
    lattice: list[list[float]],
    min_distance: float,
    max_attempts: int,
    rng: random.Random,
) -> list[list[float]]:
    positions: list[list[float]] = []
    for atom_idx in range(atom_count):
        placed = False
        for _ in range(max_attempts):
            candidate = [rng.random(), rng.random(), rng.random()]
            if all(
                distance_pbc_frac(candidate, existing, lattice) >= min_distance
                for existing in positions
            ):
                positions.append(candidate)
                placed = True
                break
        if not placed:
            raise RuntimeError(
                "Failed to place all atoms. Reduce --min-distance or increase "
                f"--max-attempts. Stopped at atom {atom_idx + 1}/{atom_count}."
            )
    return positions


def format_coord(position: list[float], suffix: list[str]) -> str:
    base = f"{position[0]:18.9f} {position[1]:18.9f} {position[2]:18.9f}"
    if suffix:
        return f"{base} {' '.join(suffix)}"
    return base


def main() -> int:
    args = parse_args()
    input_path = Path(args.input)
    output_path = (
        Path(args.output)
        if args.output
        else input_path.with_name(f"{input_path.stem}.randomized{input_path.suffix or '.vasp'}")
    )

    lines = input_path.read_text(encoding="utf-8").splitlines()
    info = parse_poscar(lines)
    lattice = scaled_lattice(info["lattice"], info["scale"])
    rng = random.Random(args.seed)

    positions = generate_random_positions(
        atom_count=info["atom_count"],
        lattice=lattice,
        min_distance=args.min_distance,
        max_attempts=args.max_attempts,
        rng=rng,
    )

    new_coord_lines = [
        format_coord(position, suffix)
        for position, suffix in zip(positions, info["suffixes"], strict=True)
    ]
    new_lines = (
        lines[: info["coords_start"]]
        + new_coord_lines
        + lines[info["coords_end"] :]
    )
    output_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")

    print(f"Input: {input_path}")
    print(f"Output: {output_path}")
    print(f"Atoms: {info['atom_count']}")
    print(f"Minimum distance: {args.min_distance} A")
    if args.seed is not None:
        print(f"Seed: {args.seed}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # pragma: no cover
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)
