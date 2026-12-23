"""Mode 6: Vector Calculator Mode (2D & 3D) for PyClassWiz Pro.

Features:
- Storage & editor for VctA, VctB, VctC, VctD in 2D or 3D
- Addition, subtraction, scalar multiplication, dot product, cross product,
  magnitude, unit vector, projection, and angle between vectors (respecting DEG/RAD/GRAD)
- Natural Textbook LaTeX result + Store Result back to VctA–VctD
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import sympy as sp
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ui.widgets import ErrorBanner, LatexLabel

if TYPE_CHECKING:
    from ui.main_window import AppContext

VECTOR_NAMES: tuple[str, ...] = ("VctA", "VctB", "VctC", "VctD")


class VectorModeWidget(QWidget):
    """Mode 6: 2D / 3D Vector Calculator."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._active_vec: str = "VctA"
        self._last_result_vec: sp.Matrix | None = None
        self._build_ui()
        self._load_vector_into_editor("VctA")
        self._refresh_summary_table()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 6, 12, 12)
        outer.setSpacing(8)

        self.error_banner = ErrorBanner(self)
        outer.addWidget(self.error_banner)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # ---- Left Panel: Vector Editor + Stored Vectors Overview ----
        left_card = QFrame()
        left_card.setProperty("role", "card")
        ll = QVBoxLayout(left_card)
        ll.setSpacing(10)

        hdr = QLabel("Vector Storage Editor (2D / 3D)")
        hdr.setProperty("role", "section-title")
        ll.addWidget(hdr)

        pill_row = QHBoxLayout()
        self.vec_group = QButtonGroup(self)
        self.vec_group.setExclusive(True)
        for vname in VECTOR_NAMES:
            b = QPushButton(vname)
            b.setCheckable(True)
            b.setProperty("role", "pill")
            b.setChecked(vname == "VctA")
            b.clicked.connect(lambda checked=False, n=vname: self._switch_editor_vector(n))
            self.vec_group.addButton(b)
            pill_row.addWidget(b)
        ll.addLayout(pill_row)

        dim_row = QHBoxLayout()
        dim_row.addWidget(QLabel("Dimension:"))
        self.dim_group = QButtonGroup(self)
        self.dim_group.setExclusive(True)
        self.btn_2d = QPushButton("2D (x, y)")
        self.btn_2d.setCheckable(True)
        self.btn_2d.setProperty("role", "pill")
        self.btn_3d = QPushButton("3D (x, y, z)")
        self.btn_3d.setCheckable(True)
        self.btn_3d.setProperty("role", "pill")
        self.btn_3d.setChecked(True)
        self.dim_group.addButton(self.btn_2d)
        self.dim_group.addButton(self.btn_3d)
        self.btn_2d.clicked.connect(lambda: self._set_dim_fields(2))
        self.btn_3d.clicked.connect(lambda: self._set_dim_fields(3))
        dim_row.addWidget(self.btn_2d)
        dim_row.addWidget(self.btn_3d)
        dim_row.addStretch()
        ll.addLayout(dim_row)

        comp_grid = QGridLayout()
        self.ed_vx = QLineEdit("1")
        self.ed_vy = QLineEdit("0")
        self.ed_vz = QLineEdit("0")
        self.lbl_vz = QLabel("z (k̂):")
        comp_grid.addWidget(QLabel("x (î):"), 0, 0)
        comp_grid.addWidget(self.ed_vx, 0, 1)
        comp_grid.addWidget(QLabel("y (ĵ):"), 1, 0)
        comp_grid.addWidget(self.ed_vy, 1, 1)
        comp_grid.addWidget(self.lbl_vz, 2, 0)
        comp_grid.addWidget(self.ed_vz, 2, 1)
        ll.addLayout(comp_grid)

        btn_save = QPushButton("Save Vector")
        btn_save.setProperty("role", "primary")
        btn_save.clicked.connect(self._save_active_vector)
        ll.addWidget(btn_save)

        ll.addWidget(QLabel("Stored Vectors:"))
        self.tbl_vecs = QTableWidget(4, 3)
        self.tbl_vecs.setHorizontalHeaderLabels(["Vector", "Dim", "Components"])
        self.tbl_vecs.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_vecs.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_vecs.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tbl_vecs.verticalHeader().setVisible(False)
        self.tbl_vecs.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_vecs.setAlternatingRowColors(True)
        ll.addWidget(self.tbl_vecs, stretch=1)

        splitter.addWidget(left_card)

        # ---- Right Panel: Vector Operations ----
        right_card = QFrame()
        right_card.setProperty("role", "card")
        rl = QVBoxLayout(right_card)
        rl.setSpacing(10)

        rl.addWidget(QLabel("Vector Operations"))

        sel_row = QHBoxLayout()
        self.cb_v1 = QComboBox()
        self.cb_v1.addItems(list(VECTOR_NAMES))
        self.cb_v2 = QComboBox()
        self.cb_v2.addItems(list(VECTOR_NAMES))
        self.cb_v2.setCurrentText("VctB")
        self.ed_k = QLineEdit("2")
        self.ed_k.setFixedWidth(90)
        sel_row.addWidget(QLabel("A:"))
        sel_row.addWidget(self.cb_v1)
        sel_row.addWidget(QLabel("B:"))
        sel_row.addWidget(self.cb_v2)
        sel_row.addWidget(QLabel("Scalar k:"))
        sel_row.addWidget(self.ed_k)
        sel_row.addStretch()
        rl.addLayout(sel_row)

        ops_grid = QGridLayout()
        ops_grid.setSpacing(6)
        ops = [
            (0, 0, "A + B", "add"),
            (0, 1, "A − B", "sub"),
            (0, 2, "k · A", "scalar"),
            (1, 0, "Dot  A · B", "dot"),
            (1, 1, "Cross  A × B", "cross"),
            (1, 2, "Angle  ∠(A, B)", "angle"),
            (2, 0, "Magnitude  ‖A‖", "mag"),
            (2, 1, "Unit Vector  Â", "unit"),
            (2, 2, "Proj_B(A)", "proj"),
        ]
        for r, c, label, op_key in ops:
            b = QPushButton(label)
            b.setProperty("keyrole", "op" if r == 0 else "func")
            b.clicked.connect(lambda checked=False, ok=op_key: self._run_operation(ok))
            ops_grid.addWidget(b, r, c)
        rl.addLayout(ops_grid)

        res_box = QFrame()
        res_box.setProperty("role", "display-lcd")
        rbl = QVBoxLayout(res_box)
        rbl.setSpacing(8)
        self.lbl_op_badge = QLabel("Result")
        self.lbl_op_badge.setProperty("role", "badge")
        self.lbl_res_latex = LatexLabel(self.ctx, font_size=16)
        self.lbl_res_latex.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_res_dec = QLabel("Select vectors and click an operation.")
        self.lbl_res_dec.setProperty("role", "mono")
        self.lbl_res_dec.setWordWrap(True)
        self.lbl_res_dec.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        rbl.addWidget(self.lbl_op_badge, alignment=Qt.AlignmentFlag.AlignLeft)
        rbl.addWidget(self.lbl_res_latex, stretch=1)
        rbl.addWidget(self.lbl_res_dec)
        rl.addWidget(res_box, stretch=1)

        sto_row = QHBoxLayout()
        self.cb_dest = QComboBox()
        self.cb_dest.addItems(list(VECTOR_NAMES))
        self.cb_dest.setCurrentText("VctC")
        self.btn_store = QPushButton("Store Result Vector →")
        self.btn_store.setProperty("role", "accent-green")
        self.btn_store.setEnabled(False)
        self.btn_store.clicked.connect(self._store_result)
        sto_row.addStretch()
        sto_row.addWidget(self.btn_store)
        sto_row.addWidget(self.cb_dest)
        rl.addLayout(sto_row)

        splitter.addWidget(right_card)
        splitter.setSizes([470, 650])
        outer.addWidget(splitter, stretch=1)

    def _set_dim_fields(self, dim: int) -> None:
        is_3d = dim == 3
        self.lbl_vz.setVisible(is_3d)
        self.ed_vz.setVisible(is_3d)

    def _switch_editor_vector(self, name: str) -> None:
        if name == self._active_vec:
            return
        if not self._save_active_vector(silent=False):
            return
        self._active_vec = name
        self._load_vector_into_editor(name)

    def _load_vector_into_editor(self, name: str) -> None:
        vec = self.ctx.math_engine.vectors[name]
        dim = vec.rows
        self.btn_2d.setChecked(dim == 2)
        self.btn_3d.setChecked(dim == 3)
        self._set_dim_fields(dim)
        self.ed_vx.setText(str(vec[0]))
        self.ed_vy.setText(str(vec[1]))
        self.ed_vz.setText(str(vec[2]) if dim == 3 else "0")

    def _save_active_vector(self, silent: bool = False) -> bool:
        comps = [self.ed_vx.text().strip() or "0", self.ed_vy.text().strip() or "0"]
        if self.btn_3d.isChecked():
            comps.append(self.ed_vz.text().strip() or "0")
        ok, msg = self.ctx.math_engine.set_vector(self._active_vec, comps)
        if not ok:
            if not silent:
                self.error_banner.show_error("Vector Input Error", msg)
            return False
        self.error_banner.clear_error()
        self._refresh_summary_table()
        return True

    def _refresh_summary_table(self) -> None:
        for idx, name in enumerate(VECTOR_NAMES):
            vec = self.ctx.math_engine.vectors[name]
            comps_s = ", ".join(str(vec[i]) for i in range(vec.rows))
            self.tbl_vecs.setItem(idx, 0, QTableWidgetItem(name))
            self.tbl_vecs.setItem(idx, 1, QTableWidgetItem(f"{vec.rows}D"))
            self.tbl_vecs.setItem(idx, 2, QTableWidgetItem(f"⟨ {comps_s} ⟩"))

    def _run_operation(self, op: str) -> None:
        if not self._save_active_vector():
            return
        v1 = self.cb_v1.currentText()
        v2 = self.cb_v2.currentText()
        res: dict[str, Any] = self.ctx.math_engine.vector_operation(op, v1, v2, scalar_str=self.ed_k.text())
        if not res["ok"]:
            self.error_banner.show_error("Vector Error", res["error"])
            return
        self.error_banner.clear_error()

        titles = {
            "add": f"{v1} + {v2}",
            "sub": f"{v1} − {v2}",
            "scalar": f"({self.ed_k.text()}) · {v1}",
            "dot": f"{v1} · {v2}",
            "cross": f"{v1} × {v2}",
            "mag": f"‖{v1}‖",
            "unit": f"Unit({v1})",
            "angle": f"∠({v1}, {v2}) [{self.ctx.settings.angle_unit.value}]",
            "proj": f"proj_{v2}({v1})",
        }
        self.lbl_op_badge.setText(titles.get(op, op))

        if res["kind"] == "scalar":
            mres = res["result"]
            self._last_result_vec = None
            self.btn_store.setEnabled(False)
            unit_suf = mres.extra.get("unit", "")
            self.lbl_res_latex.set_latex(mres.exact_latex, mres.decimal_str)
            self.lbl_res_dec.setText(f"Decimal: {mres.decimal_str}{unit_suf}")
            self.ctx.result_published.emit(mres)
        else:
            vec: sp.Matrix = res["vector"]
            self._last_result_vec = vec
            self.btn_store.setEnabled(True)
            self.lbl_res_latex.set_latex(res["latex"], str(vec))
            flat = [row[0] for row in res["components"]]
            self.lbl_res_dec.setText("Decimal Components: ⟨ " + " ,  ".join(flat) + " ⟩")

    def _store_result(self) -> None:
        if self._last_result_vec is None:
            return
        dest = self.cb_dest.currentText()
        self.ctx.math_engine.vectors[dest] = self._last_result_vec.copy()
        self._refresh_summary_table()
        if dest == self._active_vec:
            self._load_vector_into_editor(dest)