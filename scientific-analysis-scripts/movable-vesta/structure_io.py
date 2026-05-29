#!/usr/bin/env python3
"""
structure_io.py — 结构文件读写（POSCAR / CONTCAR / CIF / XYZ）
纯 Python 实现，不依赖 pymatgen。
"""
from __future__ import annotations

import math
import re
import shlex
from pathlib import Path

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------
ELEMENT_RE = re.compile(r"[A-Za-z]{1,2}")
INT_RE = re.compile(r"^[+-]?\d+$")

CELL_TAGS = {
    "_cell_length_a": "a",
    "_cell_length_b": "b",
    "_cell_length_c": "c",
    "_cell_angle_alpha": "alpha",
    "_cell_angle_beta": "beta",
    "_cell_angle_gamma": "gamma",
}

ATOM_LOOP_REQUIRED = {
    "_atom_site_label",
    "_atom_site_fract_x",
    "_atom_site_fract_y",
    "_atom_site_fract_z",
}

VESTA_COLORS = {
    "H": (1.0, 0.8, 0.8), "He": (0.988, 0.91, 0.808),
    "Li": (0.525, 0.875, 0.451), "Be": (0.369, 0.843, 0.482),
    "B": (0.122, 0.635, 0.059), "C": (0.298, 0.298, 0.298),
    "N": (0.69, 0.725, 0.902), "O": (0.996, 0.012, 0.0),
    "F": (0.69, 0.725, 0.902), "Ne": (0.996, 0.216, 0.71),
    "Na": (0.976, 0.863, 0.235), "Mg": (0.984, 0.482, 0.082),
    "Al": (0.506, 0.698, 0.839), "Si": (0.106, 0.231, 0.98),
    "P": (0.753, 0.612, 0.761), "S": (1.0, 0.98, 0.0),
    "Cl": (0.192, 0.988, 0.008), "Ar": (0.812, 0.996, 0.769),
    "K": (0.631, 0.129, 0.965), "Ca": (0.353, 0.588, 0.741),
    "Sc": (0.71, 0.388, 0.671), "Ti": (0.471, 0.792, 1.0),
    "V": (0.898, 0.098, 0.0), "Cr": (0.0, 0.0, 0.62),
    "Mn": (0.655, 0.031, 0.616), "Fe": (0.71, 0.443, 0.0),
    "Co": (0.0, 0.0, 0.686), "Ni": (0.718, 0.733, 0.741),
    "Cu": (0.133, 0.278, 0.863), "Zn": (0.561, 0.561, 0.506),
    "Ga": (0.62, 0.89, 0.451), "Ge": (0.494, 0.431, 0.651),
    "As": (0.455, 0.816, 0.341), "Se": (0.604, 0.937, 0.059),
    "Br": (0.494, 0.192, 0.008), "Kr": (0.98, 0.757, 0.953),
    "Rb": (0.439, 0.18, 0.69), "Sr": (0.0, 1.0, 0.0),
    "Y": (0.58, 1.0, 1.0), "Zr": (0.0, 1.0, 0.0),
    "Nb": (0.451, 0.761, 0.788), "Mo": (0.329, 0.71, 0.71),
    "Tc": (0.231, 0.62, 0.62), "Ru": (0.141, 0.561, 0.561),
    "Rh": (0.039, 0.49, 0.549), "Pd": (0.0, 0.412, 0.522),
    "Ag": (0.753, 0.753, 0.753), "Cd": (1.0, 0.851, 0.561),
    "In": (0.651, 0.459, 0.451), "Sn": (0.604, 0.557, 0.725),
    "Sb": (0.62, 0.388, 0.71), "Te": (0.831, 0.478, 0.0),
    "I": (0.58, 0.0, 0.58), "Xe": (0.259, 0.62, 0.69),
    "Cs": (0.341, 0.09, 0.561), "Ba": (0.0, 0.788, 0.0),
    "La": (0.353, 0.769, 0.286), "Ce": (1.0, 1.0, 0.78),
    "Pr": (0.851, 1.0, 0.78), "Nd": (0.78, 1.0, 0.78),
    "Pm": (0.639, 1.0, 0.78), "Sm": (0.561, 1.0, 0.78),
    "Eu": (0.38, 1.0, 0.78), "Gd": (0.271, 1.0, 0.78),
    "Tb": (0.188, 1.0, 0.78), "Dy": (0.122, 1.0, 0.78),
    "Ho": (0.0, 1.0, 0.612), "Er": (0.0, 0.902, 0.459),
    "Tm": (0.0, 0.831, 0.322), "Yb": (0.0, 0.749, 0.22),
    "Lu": (0.0, 0.671, 0.141), "Hf": (0.302, 0.761, 1.0),
    "Ta": (0.302, 0.651, 1.0), "W": (0.129, 0.58, 0.839),
    "Re": (0.149, 0.49, 0.671), "Os": (0.149, 0.4, 0.588),
    "Ir": (0.09, 0.329, 0.529), "Pt": (0.816, 0.816, 0.878),
    "Au": (1.0, 0.82, 0.137), "Hg": (0.722, 0.722, 0.816),
    "Tl": (0.651, 0.329, 0.302), "Pb": (0.341, 0.349, 0.38),
    "Bi": (0.62, 0.31, 0.71), "Po": (0.671, 0.361, 0.0),
    "At": (0.459, 0.31, 0.271), "Rn": (0.259, 0.51, 0.588),
    "Fr": (0.259, 0.0, 0.4), "Ra": (0.0, 0.49, 0.0),
    "Ac": (0.439, 0.671, 0.98), "Th": (0.0, 0.729, 1.0),
    "Pa": (0.0, 0.631, 1.0), "U": (0.0, 0.561, 1.0),
    "Np": (0.0, 0.502, 1.0), "Pu": (0.0, 0.42, 1.0),
    "Am": (0.329, 0.361, 0.949), "Cm": (0.471, 0.361, 0.89),
    "Bk": (0.541, 0.31, 0.89), "Cf": (0.631, 0.212, 0.831),
    "Es": (0.702, 0.122, 0.831), "Fm": (0.702, 0.122, 0.729),
    "Md": (0.702, 0.051, 0.651), "No": (0.741, 0.051, 0.529),
    "Lr": (0.78, 0.0, 0.4), "Rf": (0.8, 0.0, 0.349),
    "Db": (0.82, 0.0, 0.31), "Sg": (0.851, 0.0, 0.271),
    "Bh": (0.878, 0.0, 0.22), "Hs": (0.902, 0.0, 0.18),
    "Mt": (0.922, 0.0, 0.149),
}


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------
def dot(v1, v2):
    return v1[0] * v2[0] + v1[1] * v2[1] + v1[2] * v2[2]


def cross(v1, v2):
    return [
        v1[1] * v2[2] - v1[2] * v2[1],
        v1[2] * v2[0] - v1[0] * v2[2],
        v1[0] * v2[1] - v1[1] * v2[0],
    ]


def vector_length(v):
    return math.sqrt(dot(v, v))


def matvec(matrix, vector):
    return [
        matrix[0][0] * vector[0] + matrix[0][1] * vector[1] + matrix[0][2] * vector[2],
        matrix[1][0] * vector[0] + matrix[1][1] * vector[1] + matrix[1][2] * vector[2],
        matrix[2][0] * vector[0] + matrix[2][1] * vector[1] + matrix[2][2] * vector[2],
    ]


def determinant_from_vectors(a_vec, b_vec, c_vec):
    return dot(a_vec, cross(b_vec, c_vec))


def invert_lattice(a_vec, b_vec, c_vec):
    """返回晶格矩阵的逆矩阵"""
    m = [
        [a_vec[0], b_vec[0], c_vec[0]],
        [a_vec[1], b_vec[1], c_vec[1]],
        [a_vec[2], b_vec[2], c_vec[2]],
    ]
    det = (
        m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
        - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
        + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
    )
    if abs(det) < 1e-12:
        raise ValueError("晶格矢量奇异，无法求逆")
    inv_det = 1.0 / det
    return [
        [
            (m[1][1] * m[2][2] - m[1][2] * m[2][1]) * inv_det,
            (m[0][2] * m[2][1] - m[0][1] * m[2][2]) * inv_det,
            (m[0][1] * m[1][2] - m[0][2] * m[1][1]) * inv_det,
        ],
        [
            (m[1][2] * m[2][0] - m[1][0] * m[2][2]) * inv_det,
            (m[0][0] * m[2][2] - m[0][2] * m[2][0]) * inv_det,
            (m[0][2] * m[1][0] - m[0][0] * m[1][2]) * inv_det,
        ],
        [
            (m[1][0] * m[2][1] - m[1][1] * m[2][0]) * inv_det,
            (m[0][1] * m[2][0] - m[0][0] * m[2][1]) * inv_det,
            (m[0][0] * m[1][1] - m[0][1] * m[1][0]) * inv_det,
        ],
    ]


def normalize_element(raw_symbol, label=""):
    for candidate in (raw_symbol, label):
        if not candidate or candidate in {"?", "."}:
            continue
        match = ELEMENT_RE.search(candidate)
        if match:
            symbol = match.group(0)
            return symbol[0].upper() + symbol[1:].lower()
    return "X"


def is_int_token(token):
    return bool(INT_RE.fullmatch(token.strip()))


def parse_float_triplet(line):
    tokens = line.split()
    if len(tokens) < 3:
        raise ValueError(f"需要至少三个数值: {line!r}")
    return [float(tokens[0]), float(tokens[1]), float(tokens[2])]


def cell_from_vectors(a_vec, b_vec, c_vec):
    a = vector_length(a_vec)
    b = vector_length(b_vec)
    c = vector_length(c_vec)

    def safe_angle(v1, v2):
        cos_val = dot(v1, v2) / (vector_length(v1) * vector_length(v2))
        cos_val = max(-1.0, min(1.0, cos_val))
        return math.degrees(math.acos(cos_val))

    return {
        "a": a, "b": b, "c": c,
        "alpha": safe_angle(b_vec, c_vec),
        "beta": safe_angle(a_vec, c_vec),
        "gamma": safe_angle(a_vec, b_vec),
    }


def build_labels(elements):
    counts = {}
    labels = []
    for elem in elements:
        counts[elem] = counts.get(elem, 0) + 1
        labels.append(f"{elem}{counts[elem]}")
    return labels


def frac_to_cart(frac, vectors):
    return matvec(vectors, frac)


def cart_to_frac(cart, inv_vectors):
    return matvec(inv_vectors, cart)


# ---------------------------------------------------------------------------
# Structure 数据类
# ---------------------------------------------------------------------------
class Structure:
    """晶体结构数据容器"""
    def __init__(self, vectors, elements, frac_coords, title="Unknown"):
        self.vectors = vectors  # [a_vec, b_vec, c_vec] 笛卡尔坐标
        self.elements = list(elements)  # 元素符号列表
        self.frac_coords = [list(fc) for fc in frac_coords]  # 分数坐标
        self.title = title
        self.labels = build_labels(self.elements)
        self.inv_vectors = invert_lattice(*self.vectors)

    @property
    def num_atoms(self):
        return len(self.elements)

    def cart_coord(self, i):
        return frac_to_cart(self.frac_coords[i], self.vectors)

    def set_cart_coord(self, i, cart):
        self.frac_coords[i] = cart_to_frac(cart, self.inv_vectors)

    def set_frac_coord(self, i, frac):
        self.frac_coords[i] = list(frac)

    def move_atom_cart(self, i, delta_cart):
        """按笛卡尔位移移动原子，自动更新分数坐标"""
        cart = self.cart_coord(i)
        new_cart = [cart[j] + delta_cart[j] for j in range(3)]
        self.set_cart_coord(i, new_cart)

    def add_atom(self, element, frac):
        self.elements.append(element)
        self.frac_coords.append(list(frac))
        self.labels = build_labels(self.elements)

    def delete_atom(self, i):
        if 0 <= i < self.num_atoms:
            del self.elements[i]
            del self.frac_coords[i]
            self.labels = build_labels(self.elements)

    def rebuild_labels(self):
        self.labels = build_labels(self.elements)

    def to_poscar_lines(self):
        """导出为 POSCAR 格式的行列表"""
        lines = [self.title, "1.0"]
        for vec in self.vectors:
            lines.append(f"  {vec[0]:.16f}  {vec[1]:.16f}  {vec[2]:.16f}")

        # 统计每种元素数量
        elem_order = list(dict.fromkeys(self.elements))
        elem_counts = [self.elements.count(e) for e in elem_order]

        lines.append("  " + "  ".join(elem_order))
        lines.append("  " + "  ".join(str(c) for c in elem_counts))
        lines.append("Direct")

        # 按原子类型分组输出
        for elem in elem_order:
            for e, fc in zip(self.elements, self.frac_coords):
                if e == elem:
                    lines.append(
                        f"  {fc[0]:.16f}  {fc[1]:.16f}  {fc[2]:.16f}"
                    )
        return lines

    def to_poscar_text(self):
        return "\n".join(self.to_poscar_lines()) + "\n"


# ---------------------------------------------------------------------------
# POSCAR / CONTCAR 解析
# ---------------------------------------------------------------------------
def parse_poscar(path: Path | str) -> Structure:
    if isinstance(path, str):
        path = Path(path)
    lines = [line.rstrip() for line in path.read_text(
        encoding="utf-8", errors="replace").splitlines()]
    lines = [line for line in lines if line.strip()]
    if len(lines) < 8:
        raise ValueError("POSCAR 文件太短")

    title = lines[0].strip() or path.stem
    scale_tokens = lines[1].split()
    raw_vectors = [
        parse_float_triplet(lines[2]),
        parse_float_triplet(lines[3]),
        parse_float_triplet(lines[4]),
    ]

    if len(scale_tokens) == 1:
        scale_val = float(scale_tokens[0])
        if scale_val < 0:
            raw_vol = abs(determinant_from_vectors(*raw_vectors))
            if raw_vol <= 0:
                raise ValueError("晶格体积必须为正")
            scale_factor = (abs(scale_val) / raw_vol) ** (1.0 / 3.0)
        else:
            scale_factor = scale_val
        vectors = [[c * scale_factor for c in v] for v in raw_vectors]
    elif len(scale_tokens) == 3:
        scale_factors = [float(t) for t in scale_tokens]
        vectors = [
            [raw_vectors[r][c] * scale_factors[c] for c in range(3)]
            for r in range(3)
        ]
    else:
        raise ValueError("缩放行必须包含 1 或 3 个数字")

    line_idx = 5
    species_tokens = lines[line_idx].split()
    if species_tokens and all(is_int_token(t) for t in species_tokens):
        species = []
        counts = [int(t) for t in species_tokens]
        line_idx += 1
    else:
        species = [normalize_element(t, t) for t in species_tokens]
        line_idx += 1
        if line_idx >= len(lines):
            raise ValueError("无法解析原子数行")
        counts = [int(t) for t in lines[line_idx].split()]
        line_idx += 1
        if len(species) != len(counts):
            raise ValueError("元素类型与计数不匹配")

    if line_idx >= len(lines):
        raise ValueError("缺少坐标模式行")
    if lines[line_idx].strip().lower().startswith("s"):
        line_idx += 1
        if line_idx >= len(lines):
            raise ValueError("缺少坐标模式行")

    coord_mode = lines[line_idx].strip().lower()
    direct_mode = coord_mode[0] == "d"
    cartesian_mode = coord_mode[0] in {"c", "k"}
    if not direct_mode and not cartesian_mode:
        raise ValueError(f"坐标模式必须为 Direct 或 Cartesian: {coord_mode}")
    line_idx += 1

    total_atoms = sum(counts)
    if len(lines) < line_idx + total_atoms:
        raise ValueError("原子坐标行不足")

    if species:
        elements = []
        for idx, count in enumerate(counts):
            elements.extend([species[idx]] * count)
    else:
        elements = []

    inv_vecs = invert_lattice(*vectors) if cartesian_mode else None
    frac_coords = []

    for i in range(total_atoms):
        tokens = lines[line_idx + i].split()
        if len(tokens) < 3:
            raise ValueError(f"无效原子行: {lines[line_idx + i]}")
        coords = [float(tokens[0]), float(tokens[1]), float(tokens[2])]
        if cartesian_mode:
            frac = matvec(inv_vecs, coords)
        else:
            frac = coords
        frac_coords.append(frac)

        if not elements:
            raw_sym = next(
                (t for t in tokens[3:]
                 if t and t[0].isalpha() and t[0].upper() not in {"T", "F"}),
                "X",
            )
            elements.append(normalize_element(raw_sym, raw_sym)
                            if raw_sym != "X" else "X")

    return Structure(vectors, elements, frac_coords, title)


# ---------------------------------------------------------------------------
# CIF 解析
# ---------------------------------------------------------------------------
def tokenize_line(line):
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return []
    return shlex.split(stripped, posix=True)


def parse_cif_number(value):
    value = value.strip()
    match = re.match(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", value)
    if not match:
        raise ValueError(f"无法解析 CIF 数字: {value!r}")
    return float(match.group(0))


def parse_cif(path: Path | str) -> Structure:
    if isinstance(path, str):
        path = Path(path)
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    scalar_values = {}
    atom_rows = None

    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue

        if stripped.lower() == "loop_":
            i += 1
            columns = []
            while i < len(lines):
                tokens = tokenize_line(lines[i])
                if not tokens:
                    i += 1
                    continue
                if tokens[0].startswith("_"):
                    columns.append(tokens[0])
                    i += 1
                    continue
                break

            data_tokens = []
            while i < len(lines):
                ns = lines[i].strip()
                if not ns or ns.startswith("#"):
                    i += 1
                    continue
                lowered = ns.lower()
                if (
                    ns.startswith("_")
                    or lowered == "loop_"
                    or lowered.startswith("data_")
                    or lowered.startswith("save_")
                ):
                    break
                data_tokens.extend(tokenize_line(lines[i]))
                i += 1

            if columns and ATOM_LOOP_REQUIRED.issubset(columns):
                if len(data_tokens) % len(columns) != 0:
                    raise ValueError("CIF 原子循环 token 数与列数不匹配")
                index = {col: idx for idx, col in enumerate(columns)}
                atom_rows = []
                for row_start in range(0, len(data_tokens), len(columns)):
                    row = data_tokens[row_start:row_start + len(columns)]
                    label = row[index["_atom_site_label"]]
                    raw_symbol = (
                        row[index["_atom_site_type_symbol"]]
                        if "_atom_site_type_symbol" in index else None
                    )
                    atom_rows.append({
                        "label": label,
                        "elem": normalize_element(raw_symbol, label),
                        "frac": [
                            parse_cif_number(row[index["_atom_site_fract_x"]]),
                            parse_cif_number(row[index["_atom_site_fract_y"]]),
                            parse_cif_number(row[index["_atom_site_fract_z"]]),
                        ],
                    })
            continue

        tokens = tokenize_line(lines[i])
        if tokens and tokens[0].startswith("_") and len(tokens) >= 2:
            scalar_values[tokens[0]] = tokens[1]
        i += 1

    if atom_rows is None:
        raise ValueError("CIF 中未找到原子坐标循环")

    # 构建晶格参数
    cell = {}
    for cif_tag, short in CELL_TAGS.items():
        if cif_tag not in scalar_values:
            raise ValueError(f"CIF 缺少必需标签: {cif_tag}")
        cell[short] = parse_cif_number(scalar_values[cif_tag])

    # 晶格矢量
    alpha = math.radians(cell["alpha"])
    beta = math.radians(cell["beta"])
    gamma = math.radians(cell["gamma"])

    a_vec = [cell["a"], 0.0, 0.0]
    b_vec = [cell["b"] * math.cos(gamma), cell["b"] * math.sin(gamma), 0.0]
    c_x = cell["c"] * math.cos(beta)
    c_y = cell["c"] * (math.cos(alpha) - math.cos(beta) * math.cos(gamma)) / math.sin(gamma)
    c_z_sq = max(cell["c"] ** 2 - c_x ** 2 - c_y ** 2, 0.0)
    c_vec = [c_x, c_y, math.sqrt(c_z_sq)]
    vectors = [a_vec, b_vec, c_vec]

    elements = [a["elem"] for a in atom_rows]
    frac_coords = [a["frac"] for a in atom_rows]

    return Structure(vectors, elements, frac_coords, path.stem)


# ---------------------------------------------------------------------------
# XYZ 解析
# ---------------------------------------------------------------------------
def parse_xyz(path: Path | str) -> Structure:
    if isinstance(path, str):
        path = Path(path)
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    if len(lines) < 2:
        raise ValueError("XYZ 文件太短")

    header_tokens = lines[0].split()
    if not header_tokens or not is_int_token(header_tokens[0]):
        raise ValueError("XYZ 第一行必须以原子数开头")
    atom_count = int(header_tokens[0])
    if atom_count <= 0:
        raise ValueError("原子数必须为正")
    if len(lines) < atom_count + 2:
        raise ValueError("XYZ 文件原子行不足")

    title = lines[1].strip() or path.stem
    elements = []
    positions = []
    for line in lines[2:2 + atom_count]:
        tokens = line.split()
        if len(tokens) < 4:
            raise ValueError(f"无效 XYZ 原子行: {line!r}")
        elements.append(normalize_element(tokens[0], tokens[0]))
        positions.append([float(tokens[1]), float(tokens[2]), float(tokens[3])])

    minima = [min(p[idx] for p in positions) for idx in range(3)]
    maxima = [max(p[idx] for p in positions) for idx in range(3)]
    padding = 2.0
    lengths = [max(maxima[idx] - minima[idx] + 2 * padding, 5.0) for idx in range(3)]
    origin = [minima[idx] - padding for idx in range(3)]
    vectors = [
        [lengths[0], 0.0, 0.0],
        [0.0, lengths[1], 0.0],
        [0.0, 0.0, lengths[2]],
    ]

    frac_coords = []
    for pos in positions:
        frac = [(pos[idx] - origin[idx]) / lengths[idx] for idx in range(3)]
        frac_coords.append(frac)

    return Structure(vectors, elements, frac_coords, title)


# ---------------------------------------------------------------------------
# 统一接口
# ---------------------------------------------------------------------------
def load_structure(path: Path | str) -> Structure:
    if isinstance(path, str):
        path = Path(path)
    suffix = path.suffix.lower()
    name = path.name.lower()

    if suffix == ".cif":
        return parse_cif(path)
    if suffix == ".xyz":
        return parse_xyz(path)
    if suffix in {".vasp", ".poscar", ".contcar"} or name in {"poscar", "contcar"}:
        return parse_poscar(path)

    raise ValueError(
        f"不支持的文件格式: {suffix}。支持 .cif / .xyz / POSCAR / CONTCAR / .vasp"
    )


def save_poscar(structure: Structure, path: Path | str):
    if isinstance(path, str):
        path = Path(path)
    path.write_text(structure.to_poscar_text(), encoding="utf-8")


# ---------------------------------------------------------------------------
# 超胞展开
# ---------------------------------------------------------------------------
def make_supercell(structure: Structure, na: int, nb: int, nc: int) -> Structure:
    """生成 na×nb×nc 超胞"""
    if na < 1 or nb < 1 or nc < 1:
        raise ValueError("超胞维度必须 ≥ 1")

    new_vectors = [
        [structure.vectors[0][j] * na for j in range(3)],
        [structure.vectors[1][j] * nb for j in range(3)],
        [structure.vectors[2][j] * nc for j in range(3)],
    ]

    new_elements = []
    new_frac = []
    for a in range(na):
        for b in range(nb):
            for c in range(nc):
                for elem, frac in zip(structure.elements, structure.frac_coords):
                    new_frac.append([
                        (frac[0] + a) / na,
                        (frac[1] + b) / nb,
                        (frac[2] + c) / nc,
                    ])
                    new_elements.append(elem)

    return Structure(
        new_vectors, new_elements, new_frac,
        f"{structure.title}_{na}x{nb}x{nc}"
    )