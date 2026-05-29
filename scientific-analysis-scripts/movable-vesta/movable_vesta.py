#!/usr/bin/env python3
"""
movable_vesta.py — 可移动原子的晶体结构查看/编辑工具
基于 PyQt5 + VTK/PyVista，支持模式化视图操作、点选与原子移动，读写 POSCAR/CIF/XYZ。
"""
from __future__ import annotations

import sys
import math
from pathlib import Path

import numpy as np
from PyQt5 import QtCore, QtWidgets
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QKeySequence
import pyvista as pv
from pyvistaqt import QtInteractor
import vtk

from structure_io import (
    Structure,
    load_structure,
    normalize_element,
    save_poscar,
    make_supercell,
    VESTA_COLORS,
)


class VTKStructureWidget(QtInteractor):
    atom_selected = pyqtSignal(int)
    atom_deselected = pyqtSignal()
    atom_moved = pyqtSignal(int, list)
    atom_dragged = pyqtSignal(int, list)
    atom_added = pyqtSignal(int)
    atom_deleted = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.structure: Structure | None = None
        self.selected_atom: int | None = None
        self.interaction_mode = "rotate"
        self.move_constraint = "x"
        self.atom_actors = []
        self.actor_to_index = {}
        self.cell_actor = None
        self.axes_actor = None
        self.gizmo_actors = []
        self.dragging_atom = False
        self.drag_origin_world = None
        self.drag_origin_mouse = None
        self.drag_axis_world = None
        self.drag_axis_screen_dir = None
        self.drag_axis_screen_step = None
        self._press_pos = None
        self._mouse_dragged = False
        self._vtk_interactor = None
        self._vtk_left_press_id = None
        self._vtk_mouse_move_id = None
        self._vtk_left_release_id = None
        self.setMinimumSize(400, 300)
        self.set_background("white")
        self.enable_trackball_style()
        self.show_axes()
        self._install_vtk_move_observers()

    def set_interaction_mode(self, mode: str):
        self.interaction_mode = mode
        self.dragging_atom = False
        self.drag_origin_world = None
        self.drag_origin_mouse = None
        self.drag_axis_world = None
        self.drag_axis_screen_dir = None
        self.drag_axis_screen_step = None
        self.enable_trackball_style()
        self._update_move_gizmo()

    def set_move_constraint(self, constraint: str):
        self.move_constraint = constraint
        self._update_move_gizmo()

    def _install_vtk_move_observers(self):
        try:
            self._vtk_interactor = self.render_window.GetInteractor()
        except Exception:
            self._vtk_interactor = None
            return
        if self._vtk_interactor is None:
            return
        if self._vtk_left_press_id is None:
            self._vtk_left_press_id = self._vtk_interactor.AddObserver(
                vtk.vtkCommand.LeftButtonPressEvent, self._on_vtk_left_press
            )
            self._vtk_mouse_move_id = self._vtk_interactor.AddObserver(
                vtk.vtkCommand.MouseMoveEvent, self._on_vtk_mouse_move
            )
            self._vtk_left_release_id = self._vtk_interactor.AddObserver(
                vtk.vtkCommand.LeftButtonReleaseEvent, self._on_vtk_left_release
            )

    def schedule_render(self):
        self.render()

    def _cell_center(self, structure: Structure):
        return np.array(
            [
                0.5 * (
                    structure.vectors[0][i]
                    + structure.vectors[1][i]
                    + structure.vectors[2][i]
                )
                for i in range(3)
            ],
            dtype=np.float64,
        )

    def _cell_corners(self, structure: Structure):
        a, b, c = [np.array(v, dtype=np.float64) for v in structure.vectors]
        o = np.zeros(3, dtype=np.float64)
        return np.array([o, a, b, c, a + b, a + c, b + c, a + b + c], dtype=np.float64)

    def _reset_camera_to_structure(self):
        if self.structure is None:
            return
        center = self._cell_center(self.structure)
        corners = self._cell_corners(self.structure)
        extent = max(float(np.linalg.norm(corners - center, axis=1).max()), 1.0)
        eye = center + np.array([extent * 1.8, extent * 1.5, extent * 1.8], dtype=np.float64)
        self.camera_position = [tuple(eye), tuple(center), (0.0, 1.0, 0.0)]
        self.reset_camera_clipping_range()
        self.render()

    def _build_cell_mesh(self, structure: Structure):
        corners = self._cell_corners(structure)
        edges = [
            (0, 1), (0, 2), (0, 3),
            (1, 4), (1, 5),
            (2, 4), (2, 6),
            (3, 5), (3, 6),
            (4, 7), (5, 7), (6, 7),
        ]
        line_cells = []
        for s, e in edges:
            line_cells.extend([2, s, e])
        return pv.PolyData(corners, lines=np.array(line_cells, dtype=np.int64))

    def _atom_radius(self, structure: Structure):
        center = self._cell_center(structure)
        corners = self._cell_corners(structure)
        extent = max(float(np.linalg.norm(corners - center, axis=1).max()), 1.0)
        return max(0.18, extent * 0.025)

    def _gizmo_length(self):
        if self.structure is None:
            return 1.0
        center = self._cell_center(self.structure)
        corners = self._cell_corners(self.structure)
        extent = max(float(np.linalg.norm(corners - center, axis=1).max()), 1.0)
        return max(1.0, extent * 0.18)

    def set_structure(self, structure: Structure):
        self.structure = structure
        self.selected_atom = None
        self.dragging_atom = False
        self.drag_origin_world = None
        self.drag_origin_mouse = None
        self.drag_axis_world = None
        self.drag_axis_screen_dir = None
        self.drag_axis_screen_step = None
        self.clear()
        self.actor_to_index = {}
        self.atom_actors = []
        self.gizmo_actors = []

        cell_mesh = self._build_cell_mesh(structure)
        self.cell_actor = self.add_mesh(
            cell_mesh, color=(0.25, 0.25, 0.25), line_width=1.5, render_lines_as_tubes=False
        )

        radius = self._atom_radius(structure)
        for i, elem in enumerate(structure.elements):
            center = np.array(structure.cart_coord(i), dtype=np.float64)
            sphere = pv.Sphere(radius=radius, center=(0.0, 0.0, 0.0), theta_resolution=20, phi_resolution=20)
            color = VESTA_COLORS.get(elem, (0.6, 0.6, 0.6))
            actor = self.add_mesh(sphere, color=color, smooth_shading=True, pickable=True)
            actor.SetPosition(*center)
            self.atom_actors.append(actor)
            self.actor_to_index[actor] = i

        self._reset_camera_to_structure()
        self._update_move_gizmo()

    def select_atom(self, index: int | None):
        if self.structure is None:
            self.selected_atom = None
            return
        self.selected_atom = index
        for i, actor in enumerate(self.atom_actors):
            color = VESTA_COLORS.get(self.structure.elements[i], (0.6, 0.6, 0.6))
            prop = actor.GetProperty()
            if i == index:
                prop.SetColor(1.0, 1.0, 0.0)
                prop.SetAmbient(0.35)
            else:
                prop.SetColor(*color)
                prop.SetAmbient(0.0)
        self._update_move_gizmo()
        self.render()

    def _clear_move_gizmo(self):
        while self.gizmo_actors:
            actor = self.gizmo_actors.pop()
            try:
                self.remove_actor(actor, render=False)
            except Exception:
                pass

    def _update_move_gizmo(self):
        self._clear_move_gizmo()
        if (
            self.structure is None
            or self.selected_atom is None
            or self.interaction_mode != "move_atom"
        ):
            self.render()
            return
        center = np.array(self.structure.cart_coord(self.selected_atom), dtype=np.float64)
        length = self._gizmo_length()
        axes = [
            (np.array([1.0, 0.0, 0.0]), (1.0, 0.2, 0.2)),
            (np.array([0.0, 1.0, 0.0]), (0.2, 0.8, 0.2)),
            (np.array([0.0, 0.0, 1.0]), (0.2, 0.4, 1.0)),
        ]
        for vec, color in axes:
            pts = np.array([center - vec * length, center + vec * length], dtype=np.float64)
            line = pv.Line(pts[0], pts[1])
            actor = self.add_mesh(line, color=color, line_width=4, render_lines_as_tubes=True, pickable=False)
            self.gizmo_actors.append(actor)
        self.render()

    def _pick_atom_actor(self, x, y):
        dx, dy = self._qt_to_display(x, y)
        picker = vtk.vtkPropPicker()
        picker.Pick(float(dx), float(dy), 0.0, self.renderer)
        actor = picker.GetActor()
        return actor if actor in self.actor_to_index else None

    def _pick_atom_actor_display(self, x, y):
        picker = vtk.vtkPropPicker()
        picker.Pick(float(x), float(y), 0.0, self.renderer)
        actor = picker.GetActor()
        return actor if actor in self.actor_to_index else None

    def _qt_to_display(self, x, y):
        win_w, win_h = self.render_window.GetSize()
        widget_w = max(self.width(), 1)
        widget_h = max(self.height(), 1)
        scale_x = win_w / widget_w if win_w > 0 else self.devicePixelRatioF()
        scale_y = win_h / widget_h if win_h > 0 else self.devicePixelRatioF()
        return x * scale_x, (widget_h - y) * scale_y

    def _world_to_display(self, world_point):
        self.renderer.SetWorldPoint(float(world_point[0]), float(world_point[1]), float(world_point[2]), 1.0)
        self.renderer.WorldToDisplay()
        return np.array(self.renderer.GetDisplayPoint(), dtype=np.float64)

    def _begin_axis_drag(self, index: int, display_x: float, display_y: float):
        axis_map = {
            "x": np.array([1.0, 0.0, 0.0], dtype=np.float64),
            "y": np.array([0.0, 1.0, 0.0], dtype=np.float64),
            "z": np.array([0.0, 0.0, 1.0], dtype=np.float64),
        }
        axis = axis_map.get(self.move_constraint)
        atom_world = np.array(self.structure.cart_coord(index), dtype=np.float64)
        self.drag_origin_world = atom_world
        self.drag_origin_mouse = np.array([display_x, display_y], dtype=np.float64)
        self.drag_axis_world = axis
        if axis is not None:
            step = self._gizmo_length()
            start_screen = self._world_to_display(atom_world)[:2]
            end_screen = self._world_to_display(atom_world + axis * step)[:2]
            axis_screen = end_screen - start_screen
            axis_screen_norm = float(np.linalg.norm(axis_screen))
            if axis_screen_norm >= 1e-6:
                self.drag_axis_screen_dir = axis_screen / axis_screen_norm
                self.drag_axis_screen_step = axis_screen_norm / step
            else:
                self.drag_axis_screen_dir = None
                self.drag_axis_screen_step = None
        else:
            self.drag_axis_screen_dir = None
            self.drag_axis_screen_step = None

    def _update_axis_drag(self, display_x: float, display_y: float):
        if (
            self.structure is None
            or self.selected_atom is None
            or self.drag_origin_world is None
            or self.drag_origin_mouse is None
            or self.drag_axis_world is None
            or self.drag_axis_screen_dir is None
            or not self.drag_axis_screen_step
        ):
            return
        mouse_delta = np.array(
            [display_x - self.drag_origin_mouse[0], display_y - self.drag_origin_mouse[1]],
            dtype=np.float64,
        )
        pixels_along_axis = float(np.dot(mouse_delta, self.drag_axis_screen_dir))
        scalar = pixels_along_axis / self.drag_axis_screen_step
        new_world = self.drag_origin_world + self.drag_axis_world * scalar
        self.structure.set_cart_coord(self.selected_atom, list(new_world))
        self._update_atom_actor(self.selected_atom)
        self._update_move_gizmo()
        self.atom_dragged.emit(
            self.selected_atom,
            list(self.structure.frac_coords[self.selected_atom]),
        )

    def _display_to_qt(self, display_point):
        win_w, win_h = self.render_window.GetSize()
        widget_w = max(self.width(), 1)
        widget_h = max(self.height(), 1)
        scale_x = widget_w / win_w if win_w > 0 else 1.0 / max(self.devicePixelRatioF(), 1e-6)
        scale_y = widget_h / win_h if win_h > 0 else 1.0 / max(self.devicePixelRatioF(), 1e-6)
        return np.array(
            [
                display_point[0] * scale_x,
                widget_h - display_point[1] * scale_y,
            ],
            dtype=np.float64,
        )

    def _update_atom_actor(self, index):
        if self.structure is None or not (0 <= index < len(self.atom_actors)):
            return
        actor = self.atom_actors[index]
        center = np.array(self.structure.cart_coord(index), dtype=np.float64)
        actor.SetPosition(*center)
        self.render()

    def _axis_drag_target_world(self, atom_world, target_mouse_x, target_mouse_y):
        if self.structure is None or self.drag_origin_world is None:
            return np.array(atom_world, dtype=np.float64)
        if self.drag_axis_world is None or self.drag_axis_screen_dir is None:
            return np.array(self.drag_origin_world, dtype=np.float64)
        if self.drag_origin_mouse is None or not self.drag_axis_screen_step:
            return np.array(self.drag_origin_world, dtype=np.float64)

        mouse_delta = np.array(
            [
                target_mouse_x - self.drag_origin_mouse[0],
                target_mouse_y - self.drag_origin_mouse[1],
            ],
            dtype=np.float64,
        )
        pixels_along_axis = float(np.dot(mouse_delta, self.drag_axis_screen_dir))
        scalar = pixels_along_axis / self.drag_axis_screen_step
        return self.drag_origin_world + self.drag_axis_world * scalar

    def _on_vtk_left_press(self, obj, _event):
        if self.interaction_mode != "move_atom" or self.structure is None:
            return
        x, y = self._vtk_interactor.GetEventPosition()
        actor = self._pick_atom_actor_display(x, y)
        if actor is None:
            return
        index = self.actor_to_index[actor]
        self.select_atom(index)
        self.atom_selected.emit(index)
        self.dragging_atom = True
        self._mouse_dragged = False
        self._begin_axis_drag(index, x, y)

    def _on_vtk_mouse_move(self, obj, _event):
        if not self.dragging_atom or self.interaction_mode != "move_atom":
            return
        x, y = self._vtk_interactor.GetEventPosition()
        self._update_axis_drag(x, y)
        self._mouse_dragged = True

    def _on_vtk_left_release(self, obj, _event):
        if not self.dragging_atom:
            return
        self.dragging_atom = False
        self.drag_origin_world = None
        self.drag_origin_mouse = None
        self.drag_axis_world = None
        self.drag_axis_screen_dir = None
        self.drag_axis_screen_step = None
        if self.selected_atom is not None and self.structure is not None:
            self.atom_moved.emit(
                self.selected_atom,
                list(self.structure.frac_coords[self.selected_atom]),
            )

    def refresh_atom_positions(self):
        if self.structure is None:
            return
        for i in range(min(self.structure.num_atoms, len(self.atom_actors))):
            actor = self.atom_actors[i]
            center = np.array(self.structure.cart_coord(i), dtype=np.float64)
            actor.SetPosition(*center)
        self.render()

    def refresh_atom_colors(self):
        if self.structure is None:
            return
        for i in range(min(self.structure.num_atoms, len(self.atom_actors))):
            actor = self.atom_actors[i]
            color = VESTA_COLORS.get(self.structure.elements[i], (0.6, 0.6, 0.6))
            if i == self.selected_atom:
                actor.GetProperty().SetColor(1.0, 1.0, 0.0)
            else:
                actor.GetProperty().SetColor(*color)
        self.render()

    def mousePressEvent(self, event):
        self._press_pos = (event.x(), event.y())
        self._mouse_dragged = False
        if event.button() == Qt.LeftButton and self.interaction_mode == "move_atom":
            super().mousePressEvent(event)
            return
        if event.button() == Qt.LeftButton and self.interaction_mode == "select":
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.interaction_mode == "move_atom":
            super().mouseMoveEvent(event)
            return
        if self._press_pos is not None:
            dx = event.x() - self._press_pos[0]
            dy = event.y() - self._press_pos[1]
            if abs(dx) > 2 or abs(dy) > 2:
                self._mouse_dragged = True
        if self.interaction_mode == "select" and event.buttons() & Qt.LeftButton:
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.interaction_mode == "move_atom":
            super().mouseReleaseEvent(event)
            return

        super().mouseReleaseEvent(event)

        if event.button() == Qt.LeftButton and not self._mouse_dragged and self.structure is not None:
            actor = self._pick_atom_actor(event.x(), event.y())
            if actor is not None:
                index = self.actor_to_index[actor]
                self.select_atom(index)
                self.atom_selected.emit(index)
            else:
                self.select_atom(None)
                self.atom_deselected.emit()
        self._press_pos = None
        self._mouse_dragged = False

    def wheelEvent(self, event):
        super().wheelEvent(event)
        self.render()


# ---------------------------------------------------------------------------
# 坐标表格面板
# ---------------------------------------------------------------------------
class CoordTable(QtWidgets.QWidget):
    atom_coord_changed = pyqtSignal(int, list)  # index, [fx, fy, fz]
    atom_selection_changed = pyqtSignal(int)
    atom_added = pyqtSignal(int)
    atom_deleted = pyqtSignal()
    atom_element_changed = pyqtSignal(int, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.structure: Structure | None = None
        self._selected_row = -1

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # 工具栏
        tb = QtWidgets.QHBoxLayout()
        self._label_elem = QtWidgets.QLabel("元素:")
        self._edit_elem = QtWidgets.QLineEdit()
        self._edit_elem.setPlaceholderText("如 Bi, S, O")
        self._edit_elem.setMaximumWidth(80)
        self._btn_add = QtWidgets.QPushButton("+添加原子")
        self._btn_add.clicked.connect(self._on_add)
        self._btn_del = QtWidgets.QPushButton("删除选中")
        self._btn_del.clicked.connect(self._on_delete)
        tb.addWidget(self._label_elem)
        tb.addWidget(self._edit_elem)
        tb.addWidget(self._btn_add)
        tb.addWidget(self._btn_del)
        tb.addStretch()
        layout.addLayout(tb)

        # 表格
        self._table = QtWidgets.QTableWidget()
        self._table.setColumnCount(5)
        self._table.setHorizontalHeaderLabels(
            ["#", "标签", "元素", "Frac X", "Frac Y", "Frac Z"]
        )
        self._table.setColumnCount(6)
        self._table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self._table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self._table.setEditTriggers(
            QtWidgets.QAbstractItemView.DoubleClicked
            | QtWidgets.QAbstractItemView.EditKeyPressed
        )
        self._table.cellChanged.connect(self._on_cell_changed)
        self._table.itemSelectionChanged.connect(self._on_selection_changed)
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        header.setSectionResizeMode(4, QtWidgets.QHeaderView.Stretch)
        header.setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        layout.addWidget(self._table)

        self.setMinimumWidth(500)

    def set_structure(self, structure: Structure):
        self.structure = structure
        self._rebuild()

    def select_row(self, index: int):
        if 0 <= index < self._table.rowCount():
            self._table.blockSignals(True)
            self._table.selectRow(index)
            self._table.blockSignals(False)
            self._selected_row = index

    def _rebuild(self):
        self._table.blockSignals(True)
        self._table.setRowCount(0)
        if self.structure is None:
            self._table.blockSignals(False)
            return

        selected_row = self._selected_row
        self._table.setRowCount(self.structure.num_atoms)
        for i in range(self.structure.num_atoms):
            # #
            item_idx = QtWidgets.QTableWidgetItem(str(i + 1))
            item_idx.setFlags(item_idx.flags() & ~Qt.ItemIsEditable)
            self._table.setItem(i, 0, item_idx)
            # 标签
            item_label = QtWidgets.QTableWidgetItem(self.structure.labels[i])
            item_label.setFlags(item_label.flags() & ~Qt.ItemIsEditable)
            self._table.setItem(i, 1, item_label)
            # 元素
            item_elem = QtWidgets.QTableWidgetItem(self.structure.elements[i])
            self._table.setItem(i, 2, item_elem)
            # Frac X/Y/Z
            for j in range(3):
                item = QtWidgets.QTableWidgetItem(
                    f"{self.structure.frac_coords[i][j]:.8f}"
                )
                self._table.setItem(i, 3 + j, item)
        if 0 <= selected_row < self.structure.num_atoms:
            self._table.selectRow(selected_row)
            self._selected_row = selected_row
        else:
            self._selected_row = -1
        self._table.blockSignals(False)

    def _on_cell_changed(self, row, col):
        if self.structure is None or row < 0 or row >= self.structure.num_atoms:
            return
        if col < 2 or col > 5:
            return
        item = self._table.item(row, col)
        if item is None:
            return
        if col == 2:
            elem = normalize_element(item.text().strip(), item.text().strip())
            self.structure.elements[row] = elem
            self.structure.rebuild_labels()
            self._selected_row = row
            self._rebuild()
            self.atom_element_changed.emit(row, elem)
            return
        try:
            val = float(item.text().strip())
        except ValueError:
            self._rebuild()
            return
        frac = list(self.structure.frac_coords[row])
        frac[col - 3] = val
        self.structure.set_frac_coord(row, frac)
        self.atom_coord_changed.emit(row, frac)

    def _on_selection_changed(self):
        rows = self._table.selectionModel().selectedRows()
        if rows:
            self._selected_row = rows[0].row()
            self.atom_selection_changed.emit(self._selected_row)
        else:
            self._selected_row = -1

    def _on_add(self):
        if self.structure is None:
            return
        elem = self._edit_elem.text().strip()
        if not elem:
            return
        self.structure.add_atom(normalize_element(elem, elem), [0.5, 0.5, 0.5])
        self._selected_row = self.structure.num_atoms - 1
        self._rebuild()
        self.atom_added.emit(self.structure.num_atoms - 1)
        self.atom_selection_changed.emit(self.structure.num_atoms - 1)

    def _on_delete(self):
        if (self.structure is None
                or self._selected_row < 0
                or self._selected_row >= self.structure.num_atoms):
            return
        self.structure.delete_atom(self._selected_row)
        self._selected_row = -1
        self._rebuild()
        self.atom_deleted.emit()

    def clear_selection(self):
        self._selected_row = -1
        self._table.blockSignals(True)
        self._table.clearSelection()
        self._table.blockSignals(False)


# ---------------------------------------------------------------------------
# 信息面板
# ---------------------------------------------------------------------------
class InfoPanel(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._label = QtWidgets.QLabel()
        self._label.setWordWrap(True)
        self._label.setStyleSheet("font-family: Consolas, monospace; font-size: 12px;")
        layout.addWidget(self._label)

    def set_structure(self, structure: Structure | None):
        if structure is None:
            self._label.setText("未加载结构")
            return
        info = (
            f"<b>{structure.title}</b><br>"
            f"原子数: {structure.num_atoms}<br>"
            f"元素: {', '.join(dict.fromkeys(structure.elements))}<br>"
            f"a = {np.linalg.norm(structure.vectors[0]):.4f} Å, "
            f"b = {np.linalg.norm(structure.vectors[1]):.4f} Å, "
            f"c = {np.linalg.norm(structure.vectors[2]):.4f} Å<br>"
        )
        self._label.setText(info)

    def show_atom(self, structure: Structure, index: int):
        if structure is None:
            return
        frac = structure.frac_coords[index]
        cart = structure.cart_coord(index)
        text = (
            f"<b>选中: {structure.labels[index]} "
            f"({structure.elements[index]})</b><br>"
            f"分数坐标: {frac[0]:.6f} {frac[1]:.6f} {frac[2]:.6f}<br>"
            f"笛卡尔坐标: {cart[0]:.4f} {cart[1]:.4f} {cart[2]:.4f} Å"
        )
        self._label.setText(text)


# ---------------------------------------------------------------------------
# 主窗口
# ---------------------------------------------------------------------------
class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Movable VESTA — 可移动原子的结构编辑器")
        self.setMinimumSize(1200, 700)
        self._current_file: Path | None = None
        self._last_save_path: Path | None = None
        self._dirty = False
        self.setAcceptDrops(True)

        # --- 中央 ---
        central = QtWidgets.QSplitter(Qt.Horizontal)
        self.setCentralWidget(central)

        # 左侧：3D 视图
        self._gl = VTKStructureWidget()
        central.addWidget(self._gl)

        # 右侧面板
        right_panel = QtWidgets.QWidget()
        right_layout = QtWidgets.QVBoxLayout(right_panel)
        right_layout.setContentsMargins(8, 8, 8, 8)

        self._info = InfoPanel()
        right_layout.addWidget(self._info)

        self._coord_table = CoordTable()
        right_layout.addWidget(self._coord_table, stretch=1)

        # 底部按钮
        btn_layout = QtWidgets.QHBoxLayout()
        self._btn_save = QtWidgets.QPushButton("💾 导出 POSCAR")
        self._btn_save.clicked.connect(self._on_save)
        self._btn_save_as = QtWidgets.QPushButton("📁 另存为...")
        self._btn_save_as.clicked.connect(self._on_save_as)
        self._btn_reset = QtWidgets.QPushButton("🔄 重置视图")
        self._btn_reset.clicked.connect(self._on_reset_view)
        self._mode_combo = QtWidgets.QComboBox()
        self._mode_combo.addItem("旋转", "rotate")
        self._mode_combo.addItem("选择", "select")
        self._mode_combo.addItem("移动原子", "move_atom")
        self._mode_combo.currentIndexChanged.connect(self._on_interaction_mode_changed)
        self._move_constraint_combo = QtWidgets.QComboBox()
        self._move_constraint_combo.addItem("X 轴", "x")
        self._move_constraint_combo.addItem("Y 轴", "y")
        self._move_constraint_combo.addItem("Z 轴", "z")
        self._move_constraint_combo.currentIndexChanged.connect(
            self._on_move_constraint_changed
        )
        btn_layout.addWidget(self._btn_save)
        btn_layout.addWidget(self._btn_save_as)
        btn_layout.addWidget(self._btn_reset)
        btn_layout.addWidget(self._mode_combo)
        btn_layout.addWidget(self._move_constraint_combo)
        right_layout.addLayout(btn_layout)

        central.addWidget(right_panel)
        central.setSizes([700, 400])

        # --- 信号 ---
        self._gl.atom_selected.connect(self._on_atom_selected)
        self._gl.atom_deselected.connect(self._on_atom_deselected)
        self._gl.atom_moved.connect(self._on_atom_moved)
        self._gl.atom_dragged.connect(self._on_atom_dragged)
        self._gl.atom_added.connect(self._on_atom_added)
        self._gl.atom_deleted.connect(self._on_atom_deleted)
        self._coord_table.atom_coord_changed.connect(self._on_table_coord_changed)
        self._coord_table.atom_selection_changed.connect(self._on_table_selection_changed)
        self._coord_table.atom_added.connect(self._on_atom_added)
        self._coord_table.atom_deleted.connect(self._on_atom_deleted)
        self._coord_table.atom_element_changed.connect(self._on_atom_element_changed)

        # --- 菜单 ---
        self._build_menu()
        self._refresh_window_title()

        # --- 快捷键提示 ---
        self.statusBar().showMessage(
            "模式=旋转/选择/移动原子 | 滚轮上滑=放大 下滑=缩小 | 中键=平移 | "
            "移动原子模式可切换 X/Y/Z 约束 | ↑↓←→ 微调 (Shift=细 Ctrl=粗) | "
            "PgUp/PgDn=Z 轴 | A=添加原子 | Del=删除 | Esc=取消选中"
        )

    # ------------------------------------------------------------------
    # 菜单
    # ------------------------------------------------------------------
    def _build_menu(self):
        menu = self.menuBar()
        file_menu = menu.addMenu("文件(&F)")

        act_open = QtWidgets.QAction("打开(&O)...", self)
        act_open.setShortcut(QKeySequence.Open)
        act_open.triggered.connect(self._on_open)
        file_menu.addAction(act_open)

        act_save = QtWidgets.QAction("保存 POSCAR(&S)", self)
        act_save.setShortcut(QKeySequence.Save)
        act_save.triggered.connect(self._on_save)
        file_menu.addAction(act_save)

        act_save_as = QtWidgets.QAction("另存为 POSCAR...", self)
        act_save_as.setShortcut(QKeySequence("Ctrl+Shift+S"))
        act_save_as.triggered.connect(self._on_save_as)
        file_menu.addAction(act_save_as)

        file_menu.addSeparator()

        act_exit = QtWidgets.QAction("退出(&Q)", self)
        act_exit.setShortcut(QKeySequence("Ctrl+Q"))
        act_exit.triggered.connect(self.close)
        file_menu.addAction(act_exit)

        edit_menu = menu.addMenu("编辑(&E)")
        act_undo = QtWidgets.QAction("无操作", self)
        act_undo.setEnabled(False)
        edit_menu.addAction(act_undo)
        self._act_rotate_mode = QtWidgets.QAction("旋转模式", self)
        self._act_rotate_mode.triggered.connect(lambda: self._set_mode_from_name("rotate"))
        edit_menu.addAction(self._act_rotate_mode)
        self._act_select_mode = QtWidgets.QAction("选择模式", self)
        self._act_select_mode.triggered.connect(lambda: self._set_mode_from_name("select"))
        edit_menu.addAction(self._act_select_mode)
        self._act_move_mode = QtWidgets.QAction("移动原子模式", self)
        self._act_move_mode.triggered.connect(lambda: self._set_mode_from_name("move_atom"))
        edit_menu.addAction(self._act_move_mode)
        act_supercell = QtWidgets.QAction("生成超胞...", self)
        act_supercell.triggered.connect(self._on_make_supercell)
        edit_menu.addAction(act_supercell)

        view_menu = menu.addMenu("视图(&V)")
        act_reset = QtWidgets.QAction("重置视角(&R)", self)
        act_reset.setShortcut(QKeySequence("R"))
        act_reset.triggered.connect(self._on_reset_view)
        view_menu.addAction(act_reset)

        help_menu = menu.addMenu("帮助(&H)")
        act_about = QtWidgets.QAction("关于", self)
        act_about.triggered.connect(self._on_about)
        help_menu.addAction(act_about)

    # ------------------------------------------------------------------
    # 槽
    # ------------------------------------------------------------------
    def _on_open(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "打开结构文件", "",
            "结构文件 (*.cif *.xyz POSCAR CONTCAR *.vasp);;所有文件 (*)"
        )
        if not path:
            return
        self._load_file(Path(path))

    def _on_save(self):
        if self._gl.structure is None:
            QtWidgets.QMessageBox.warning(self, "无数据", "请先加载一个结构文件")
            return
        self._save_to_path(self._default_save_path())

    def _on_save_as(self):
        if self._gl.structure is None:
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "导出 POSCAR", "POSCAR_edited.vasp",
            "VASP 文件 (*.vasp);;所有文件 (*)"
        )
        if not path:
            return
        self._save_to_path(Path(path))

    def _set_mode_from_name(self, mode_name: str):
        index = self._mode_combo.findData(mode_name)
        if index >= 0 and self._mode_combo.currentIndex() != index:
            self._mode_combo.blockSignals(True)
            self._mode_combo.setCurrentIndex(index)
            self._mode_combo.blockSignals(False)
        self._on_interaction_mode_changed(index)

    def _on_interaction_mode_changed(self, index):
        if index < 0:
            return
        mode_name = self._mode_combo.itemData(index)
        self._gl.set_interaction_mode(mode_name)
        if mode_name == "move_atom":
            constraint = self._move_constraint_combo.currentText()
            msg = f"移动原子模式：当前约束 {constraint}，原子沿约束方向移动"
        elif mode_name == "select":
            msg = "选择模式：左键单击选中原子"
        else:
            msg = "旋转模式：左键拖动视图，左键单击选中原子"
        self.statusBar().showMessage(msg, 4000)

    def _on_move_constraint_changed(self, index):
        if index < 0:
            return
        constraint = self._move_constraint_combo.itemData(index)
        self._gl.set_move_constraint(constraint)
        if self._gl.interaction_mode == "move_atom":
            text = self._move_constraint_combo.currentText()
            msg = f"移动原子模式：当前约束 {text}，原子沿约束方向移动"
            self.statusBar().showMessage(msg, 4000)

    def _on_reset_view(self):
        if self._gl.structure is not None:
            self._gl._reset_camera_to_structure()

    def _on_about(self):
        QtWidgets.QMessageBox.about(
            self, "关于 Movable VESTA",
            "Movable VESTA — 基于 PyQt5 + VTK/PyVista 的晶体结构编辑器\n\n"
            "支持打开 POSCAR / CONTCAR / CIF / XYZ\n"
            "导出为 VASP POSCAR 格式\n\n"
            "操作：\n"
            "• 旋转模式: 左键拖动视图\n"
            "• 选择模式: 左键单击原子\n"
            "• 移动原子模式: 选择 X/Y/Z 约束后左键拖动原子\n"
            "• 滚轮上滑 = 放大, 下滑 = 缩小\n"
            "• 中键拖拽 = 平移\n"
            "• ↑↓←→ = 微调 (Shift=细, Ctrl=粗)\n"
            "• PgUp/PgDn = Z 轴移动\n"
            "• A = 添加原子\n"
            "• Del = 删除选中原子\n"
            "• Esc = 取消选中"
        )

    def _on_make_supercell(self):
        if self._gl.structure is None:
            QtWidgets.QMessageBox.warning(self, "无数据", "请先加载结构文件")
            return

        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle("生成超胞")
        layout = QtWidgets.QFormLayout(dialog)
        spin_a = QtWidgets.QSpinBox()
        spin_b = QtWidgets.QSpinBox()
        spin_c = QtWidgets.QSpinBox()
        for spin in (spin_a, spin_b, spin_c):
            spin.setRange(1, 12)
            spin.setValue(1)
        layout.addRow("a 方向", spin_a)
        layout.addRow("b 方向", spin_b)
        layout.addRow("c 方向", spin_c)
        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)

        if dialog.exec_() != QtWidgets.QDialog.Accepted:
            return

        structure = make_supercell(
            self._gl.structure,
            spin_a.value(),
            spin_b.value(),
            spin_c.value(),
        )
        self._gl.set_structure(structure)
        self._coord_table.set_structure(structure)
        self._info.set_structure(structure)
        self._mark_dirty()
        self.statusBar().showMessage(
            f"已生成超胞: {spin_a.value()}x{spin_b.value()}x{spin_c.value()}",
            5000,
        )

    def _load_file(self, path: Path):
        if not path.exists():
            QtWidgets.QMessageBox.critical(
                self, "加载失败",
                f"文件不存在:\n{path}"
            )
            return
        try:
            structure = load_structure(path)
        except FileNotFoundError:
            QtWidgets.QMessageBox.critical(
                self, "加载失败",
                f"文件不存在:\n{path}\n\n"
                "请确认文件未被移动或删除。"
            )
            return
        except PermissionError:
            QtWidgets.QMessageBox.critical(
                self, "加载失败",
                f"没有权限读取文件:\n{path}"
            )
            return
        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self, "加载失败",
                f"无法解析文件:\n{path}\n\n"
                f"错误类型: {type(e).__name__}\n"
                f"详细信息: {e}"
            )
            return
        self._current_file = path
        self._last_save_path = None
        self._dirty = False
        self._refresh_window_title()
        self._gl.set_structure(structure)
        self._info.set_structure(structure)
        self._coord_table.set_structure(structure)
        self.statusBar().showMessage(
            f"已加载: {path.name} | {structure.num_atoms} 个原子", 5000
        )

    def _on_atom_selected(self, index):
        self._coord_table.select_row(index)
        self._info.show_atom(self._gl.structure, index)

    def _on_atom_deselected(self):
        self._coord_table.clear_selection()
        self._info.set_structure(self._gl.structure)

    def _on_atom_moved(self, index, frac):
        self._coord_table._rebuild()
        self._coord_table.select_row(index)
        self._info.show_atom(self._gl.structure, index)
        self._mark_dirty()

    def _on_atom_dragged(self, index, frac):
        """拖拽中实时更新表格（节流由 GL 的 timer 处理）"""
        self._coord_table._rebuild()
        self._info.show_atom(self._gl.structure, index)

    def _on_table_coord_changed(self, index, frac):
        self._gl.refresh_atom_positions()
        self._info.show_atom(self._gl.structure, index)
        self._mark_dirty()

    def _on_table_selection_changed(self, index):
        self._gl.select_atom(index)
        self._info.show_atom(self._gl.structure, index)

    def _on_atom_added(self, index):
        self._coord_table.set_structure(self._gl.structure)
        self._coord_table.select_row(index)
        self._gl.select_atom(index)
        self._info.show_atom(self._gl.structure, index)
        self._gl.schedule_render()
        self._mark_dirty()

    def _on_atom_deleted(self):
        self._coord_table.set_structure(self._gl.structure)
        self._coord_table.clear_selection()
        self._info.set_structure(self._gl.structure)
        self._gl.schedule_render()
        self._mark_dirty()

    def _on_atom_element_changed(self, index, element):
        self._coord_table.set_structure(self._gl.structure)
        self._coord_table.select_row(index)
        self._gl.refresh_atom_colors()
        self._info.show_atom(self._gl.structure, index)
        self._mark_dirty()

    def _default_save_path(self) -> Path:
        if self._last_save_path is not None:
            return self._last_save_path
        if self._current_file is not None:
            return self._current_file.parent / f"{self._current_file.stem}_edited.vasp"
        return Path.cwd() / "POSCAR_edited.vasp"

    def _save_to_path(self, path: Path):
        save_poscar(self._gl.structure, path)
        self._last_save_path = path
        self._dirty = False
        self._refresh_window_title()
        self.statusBar().showMessage(f"已保存: {path}", 3000)

    def _mark_dirty(self):
        self._dirty = True
        self._refresh_window_title()

    def _refresh_window_title(self):
        current = self._current_file.name if self._current_file is not None else "未加载结构"
        suffix = " *" if self._dirty else ""
        self.setWindowTitle(f"Movable VESTA — {current}{suffix}")

    # ------------------------------------------------------------------
    # 拖拽文件
    # ------------------------------------------------------------------
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            path = Path(url.toLocalFile())
            if path.is_file():
                self._load_file(path)
                break


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName("Movable VESTA")

    # 若传递了命令行参数，直接打开文件
    window = MainWindow()
    window.show()

    if len(sys.argv) > 1:
        filepath = Path(sys.argv[1])
        if filepath.exists():
            window._load_file(filepath)

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
