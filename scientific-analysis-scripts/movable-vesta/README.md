# Movable VESTA — 可移动原子的晶体结构编辑器

基于 PyQt5 + VTK/PyVista 的交互式晶体结构查看/编辑工具。支持模式化视图操作、点选、拖拽和键盘微调原子位置，读写 POSCAR / CONTCAR / CIF / XYZ 格式。

## 功能

- **3D 可视化**：VTK/PyVista 实时渲染原子球、晶胞线框和坐标轴
- **交互操作**：
  - `旋转` 模式：左键拖拽 = 旋转视角
  - `选择` 模式：左键单击 = 选中原子
  - `移动原子` 模式：选择 `X / Y / Z` 约束后左键拖拽 = 沿约束方向移动原子
  - 滚轮上滑 = 放大，反向 = 缩小
  - 中键拖拽 = 平移
  - 点击原子 = 选中，右侧面板显示坐标
- **键盘微调**：
  - ↑↓←→ 键微调 XY 位置（Shift = 细调 0.01 Å，Ctrl = 粗调 0.5 Å）
  - PgUp/PgDn 或 W/S 键微调 Z 位置
  - A 键 = 添加原子
  - Del 键 = 删除选中原子
  - Esc 键 = 取消选中
- **文件格式支持**：
  - 打开：POSCAR, CONTCAR, .vasp, .cif, .xyz
  - 保存：VASP POSCAR 格式（.vasp）
- **坐标表格**：右侧面板显示所有原子的分数坐标，双击单元格可直接编辑
- **拖拽文件**：支持拖拽结构文件到窗口直接打开

## 安装

```bash
# 安装依赖
pip install PyQt5 pyvista pyvistaqt vtk numpy
```

如果本机 OpenGL/显卡驱动较旧，建议在桌面环境中运行，不建议通过受限远程图形环境使用。

## 运行

```bash
cd movable_vesta
python movable_vesta.py

# 或直接打开文件
python movable_vesta.py path/to/POSCAR
```

## 文件结构

```
movable_vesta/
├── movable_vesta.py   # 主程序（PyQt5 GUI + VTK/PyVista 3D 视图）
├── structure_io.py    # 结构读写模块（POSCAR/CIF/XYZ 解析与保存）
└── README.md
```

## 依赖

| 依赖 | 说明 |
|------|------|
| Python 3.8+ | |
| PyQt5 | GUI 框架 |
| pyvista / pyvistaqt / vtk | 3D 渲染与交互 |
| numpy | 数值计算 |

`structure_io.py` 为纯 Python 实现，无需 pymatgen 或 ASE。

## 键盘快捷键

| 快捷键 | 功能 |
|--------|------|
| ↑↓←→ | 移动选中原子（XY 平面） |
| Shift + 方向键 | 细调（0.01 Å） |
| Ctrl + 方向键 | 粗调（0.5 Å） |
| PgUp / W | Z 轴正向移动 |
| PgDn / S | Z 轴负向移动 |
| A | 添加原子 |
| Del | 删除选中原子 |
| Esc | 取消选中 |
| R | 重置视角 |
| Ctrl+O | 打开文件 |
| Ctrl+S | 保存 POSCAR |
| Ctrl+Shift+S | 另存为 POSCAR |
| Ctrl+Q | 退出 |

## 许可证

MIT
