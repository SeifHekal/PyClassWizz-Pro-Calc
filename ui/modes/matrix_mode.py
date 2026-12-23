"""Mode 5: Matrix Calculator Mode for PyClassWiz Pro.

Features:
- Storage & dynamic editors for MatA, MatB, MatC, MatD (1x1 up to 4x4)
- Full support for real, exact fractional, symbolic, and complex entries
- One-click operations: A+B, A-B, A*B, k*A, det(A), A^T, A^H, A^-1, RREF(A), tr(A), rank(A)
- Natural Textbook LaTeX rendering + numeric grid readout + Store Result back into MatA–MatD
"""

from __future__ import annotations

import re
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
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ui.widgets import ErrorBanner, LatexLabel

if TYPE_CHECKING:
    from ui.main_window import AppContext

MATRIX_NAMES: tuple[str, ...] = ("MatA", "MatB", "MatC", "MatD")


class MatrixModeWidget(QWidget):
    """Mode 5: Symbolic & Complex Matrix Calculator (up to 4x4)."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._active_edit_name: str = "MatA"
        self._last_result_matrix: sp.Matrix | None = None
        self._build_ui()
        self._load_matrix_into_editor("MatA")

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 6, 12, 12)
        outer.setSpacing(8)

        self.error_banner = ErrorBanner(self)
        outer.addWidget(self.error_banner)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # ---- Left Panel: Matrix Storage Editor (MatA – MatD) ----
        editor_card = QFrame()
        editor_card.setProperty("role", "card")
        el = QVBoxLayout(editor_card)
        el.setSpacing(8)

        hdr = QLabel("Matrix Memory Editor (Real, Fractions & Complex)")
        hdr.setProperty("role", "section-title")
        el.addWidget(hdr)

        # Selector pills MatA–MatD
        pill_row = QHBoxLayout()
        self.mat_group = QButtonGroup(self)
        self.mat_group.setExclusive(True)
        for name in MATRIX_NAMES:
            b = QPushButton(name)
            b.setCheckable(True)
            b.setProperty("role", "pill")
            b.setChecked(name == "MatA")
            b.clicked.connect(lambda checked=False, n=name: self._switch_editor_matrix(n))
            self.mat_group.addButton(b)
            pill_row.addWidget(b)
        el.addLayout(pill_row)

        # Dimension selectors (1..4 x 1..4)
        dim_row = QHBoxLayout()
        self.spin_rows = QSpinBox()
        self.spin_rows.setRange(1, 4)
        self.spin_rows.setValue(2)
        self.spin_cols = QSpinBox()
        self.spin_cols.setRange(1, 4)
        self.spin_cols.setValue(2)
        self.spin_rows.valueChanged.connect(self._resize_editor_grid)
        self.spin_cols.valueChanged.connect(self._resize_editor_grid)

        dim_row.addWidget(QLabel("Rows:"))
        dim_row.addWidget(self.spin_rows)
        dim_row.addWidget(QLabel("×  Cols:"))
        dim_row.addWidget(self.spin_cols)
        dim_row.addStretch()

        btn_eye = QPushButton("Identity")
        btn_eye.setProperty("role", "pill")
        btn_eye.clicked.connect(self._fill_identity)
        btn_zero = QPushButton("Zeros")
        btn_zero.setProperty("role", "pill")
        btn_zero.clicked.connect(self._fill_zeros)
        dim_row.addWidget(btn_eye)
        dim_row.addWidget(btn_zero)
        el.addLayout(dim_row)

        self.tbl_editor = QTableWidget(2, 2)
        self.tbl_editor.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_editor.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_editor.setMinimumHeight(180)
        el.addWidget(self.tbl_editor, stretch=1)

        save_row = QHBoxLayout()
        lbl_tip = QLabel("Tip: cells accept fractions (1/3), roots (sqrt(2)), and complex (2+3j).")
        lbl_tip.setProperty("role", "subtitle")
        lbl_tip.setWordWrap(True)
        btn_save = QPushButton("Save Matrix")
        btn_save.setProperty("role", "primary")
        btn_save.clicked.connect(self._save_active_matrix)
        save_row.addWidget(lbl_tip, 1)
        save_row.addWidget(btn_save)
        el.addLayout(save_row)

        self.lbl_saved_status = QLabel("MatA: 2×2  |  MatB: 2×2  |  MatC: 2×2  |  MatD: 2×2")
        self.lbl_saved_status.setProperty("role", "mono")
        el.addWidget(self.lbl_saved_status)

        splitter.addWidget(editor_card)

        # ---- Right Panel: Operations & LaTeX Result ----
        op_card = QFrame()
        op_card.setProperty("role", "card")
        ol = QVBoxLayout(op_card)
        ol.setSpacing(10)

        ol.addWidget(QLabel("Matrix Operations"))

        sel_row = QHBoxLayout()
        self.cb_mat_a = QComboBox()
        self.cb_mat_a.addItems(list(MATRIX_NAMES))
        self.cb_mat_b = QComboBox()
        self.cb_mat_b.addItems(list(MATRIX_NAMES))
        self.cb_mat_b.setCurrentText("MatB")
        self.ed_scalar = QLineEdit("2")
        self.ed_scalar.setFixedWidth(90)

        sel_row.addWidget(QLabel("A:"))
        sel_row.addWidget(self.cb_mat_a)
        sel_row.addWidget(QLabel("B:"))
        sel_row.addWidget(self.cb_mat_b)
        sel_row.addWidget(QLabel("Scalar k:"))
        sel_row.addWidget(self.ed_scalar)
        sel_row.addStretch()
        ol.addLayout(sel_row)

        ops_grid = QGridLayout()
        ops_grid.setSpacing(6)
        ops = [
            (0, 0, "A + B", "add"),
            (0, 1, "A − B", "sub"),
            (0, 2, "A × B", "mul"),
            (0, 3, "k × A", "scalar"),
            (1, 0, "det(A)", "det"),
            (1, 1, "Transpose Aᵀ", "transpose"),
            (1, 2, "Inverse A⁻¹", "inv"),
            (1, 3, "RREF(A)", "rref"),
            (2, 0, "Trace tr(A)", "trace"),
            (2, 1, "Rank(A)", "rank"),
            (2, 2, "Conj. Transp Aᴴ", "conj_transpose"),
        ]
        for r, c, label, op_key in ops:
            b = QPushButton(label)
            b.setProperty("keyrole", "op" if r == 0 else "func")
            b.clicked.connect(lambda checked=False, ok=op_key: self._run_operation(ok))
            ops_grid.addWidget(b, r, c)
        ol.addLayout(ops_grid)

        # Result Display Area (LaTeX + Numeric Table)
        res_frame = QFrame()
        res_frame.setProperty("role", "display-lcd")
        rl = QVBoxLayout(res_frame)
        rl.setSpacing(6)

        self.lbl_op_title = QLabel("Result")
        self.lbl_op_title.setProperty("role", "badge")
        rl.addWidget(self.lbl_op_title, alignment=Qt.AlignmentFlag.AlignLeft)

        scroll_ltx = QScrollArea()
        scroll_ltx.setWidgetResizable(True)
        scroll_ltx.setFrameShape(QFrame.Shape.NoFrame)
        scroll_ltx.setMinimumHeight(130)
        scroll_ltx.setProperty("transparent", True)
        self.lbl_res_latex = LatexLabel(self.ctx, font_size=15)
        self.lbl_res_latex.setAlignment(Qt.AlignmentFlag.AlignCenter)
        scroll_ltx.setWidget(self.lbl_res_latex)
        rl.addWidget(scroll_ltx, stretch=1)

        self.lbl_res_text = QLabel("Select matrices and run any operation above.")
        self.lbl_res_text.setProperty("role", "mono")
        self.lbl_res_text.setWordWrap(True)
        self.lbl_res_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        rl.addWidget(self.lbl_res_text)
        ol.addWidget(res_frame, stretch=1)

        # Store Result Back into MatA–MatD
        sto_row = QHBoxLayout()
        self.cb_store_dest = QComboBox()
        self.cb_store_dest.addItems(list(MATRIX_NAMES))
        self.cb_store_dest.setCurrentText("MatC")
        self.btn_store_res = QPushButton("Store Result Matrix →")
        self.btn_store_res.setProperty("role", "accent-green")
        self.btn_store_res.setEnabled(False)
        self.btn_store_res.clicked.connect(self._store_last_result)
        sto_row.addStretch()
        sto_row.addWidget(self.btn_store_res)
        sto_row.addWidget(self.cb_store_dest)
        ol.addLayout(sto_row)

        splitter.addWidget(op_card)
        splitter.setSizes([520, 620])
        outer.addWidget(splitter, stretch=1)

    def _switch_editor_matrix(self, name: str) -> None:
        if name == self._active_edit_name:
            return
        if not self._save_active_matrix(silent=False):
            return
        self._active_edit_name = name
        self._load_matrix_into_editor(name)

    def _load_matrix_into_editor(self, name: str) -> None:
        mat = self.ctx.math_engine.matrices[name]
        self.spin_rows.blockSignals(True)
        self.spin_cols.blockSignals(True)
        self.spin_rows.setValue(mat.rows)
        self.spin_cols.setValue(mat.cols)
        self.spin_rows.blockSignals(False)
        self.spin_cols.blockSignals(False)

        self.tbl_editor.setRowCount(mat.rows)
        self.tbl_editor.setColumnCount(mat.cols)
        self.tbl_editor.setHorizontalHeaderLabels([f"C{c + 1}" for c in range(mat.cols)])
        self.tbl_editor.setVerticalHeaderLabels([f"R{r + 1}" for r in range(mat.rows)])
        im_s = self.ctx.settings.imag_unit.value
        for r in range(mat.rows):
            for c in range(mat.cols):
                txt = re.sub(r"\bI\b", im_s, str(mat[r, c]))
                item = QTableWidgetItem(txt)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tbl_editor.setItem(r, c, item)
        self._update_shape_summary()

    def _resize_editor_grid(self) -> None:
        rows = self.spin_rows.value()
        cols = self.spin_cols.value()
        old_r, old_c = self.tbl_editor.rowCount(), self.tbl_editor.columnCount()
        self.tbl_editor.setRowCount(rows)
        self.tbl_editor.setColumnCount(cols)
        self.tbl_editor.setHorizontalHeaderLabels([f"C{c + 1}" for c in range(cols)])
        self.tbl_editor.setVerticalHeaderLabels([f"R{r + 1}" for r in range(rows)])
        for r in range(rows):
            for c in range(cols):
                if r >= old_r or c >= old_c or self.tbl_editor.item(r, c) is None:
                    it = QTableWidgetItem("0")
                    it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    self.tbl_editor.setItem(r, c, it)

    def _fill_identity(self) -> None:
        n = self.spin_rows.value()
        self.spin_cols.setValue(n)
        for r in range(n):
            for c in range(n):
                it = QTableWidgetItem("1" if r == c else "0")
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tbl_editor.setItem(r, c, it)
        self._save_active_matrix()

    def _fill_zeros(self) -> None:
        for r in range(self.tbl_editor.rowCount()):
            for c in range(self.tbl_editor.columnCount()):
                it = QTableWidgetItem("0")
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tbl_editor.setItem(r, c, it)
        self._save_active_matrix()

    def _save_active_matrix(self, silent: bool = False) -> bool:
        rows_data: list[list[str]] = []
        for r in range(self.tbl_editor.rowCount()):
            row: list[str] = []
            for c in range(self.tbl_editor.columnCount()):
                it = self.tbl_editor.item(r, c)
                row.append(it.text().strip() if it and it.text().strip() else "0")
            rows_data.append(row)
        ok, msg = self.ctx.math_engine.set_matrix(self._active_edit_name, rows_data)
        if not ok:
            if not silent:
                self.error_banner.show_error("Matrix Input Error", msg)
            return False
        self.error_banner.clear_error()
        self._update_shape_summary()
        return True

    def _update_shape_summary(self) -> None:
        parts = [f"{n}: {m.rows}×{m.cols}" for n, m in self.ctx.math_engine.matrices.items()]
        self.lbl_saved_status.setText("   |   ".join(parts))

    def _run_operation(self, op: str) -> None:
        if not self._save_active_matrix():
            return
        ma = self.cb_mat_a.currentText()
        mb = self.cb_mat_b.currentText()
        res: dict[str, Any] = self.ctx.math_engine.matrix_operation(
            op, ma, mb, scalar_str=self.ed_scalar.text()
        )
        if not res["ok"]:
            self.error_banner.show_error("Matrix Error", res["error"])
            return
        self.error_banner.clear_error()

        label_map = {
            "add": f"{ma} + {mb}",
            "sub": f"{ma} − {mb}",
            "mul": f"{ma} × {mb}",
            "scalar": f"({self.ed_scalar.text()}) × {ma}",
            "det": f"det({ma})",
            "transpose": f"{ma}ᵀ",
            "conj_transpose": f"{ma}ᴴ",
            "inv": f"{ma}⁻¹",
            "rref": f"RREF({ma})",
            "trace": f"tr({ma})",
            "rank": f"rank({ma})",
        }
        self.lbl_op_title.setText(label_map.get(op, op))

        if res["kind"] == "scalar":
            mres = res["result"]
            self._last_result_matrix = None
            self.btn_store_res.setEnabled(False)
            self.lbl_res_latex.set_latex(mres.exact_latex, mres.decimal_str)
            self.lbl_res_text.setText(f"Decimal: {mres.decimal_str}")
            self.ctx.result_published.emit(mres)
        else:
            mat: sp.Matrix = res["matrix"]
            self._last_result_matrix = mat
            self.btn_store_res.setEnabled(True)
            self.lbl_res_latex.set_latex(res["latex"], str(mat))
            grid_lines = ["  [ " + " ,  ".join(row) + " ]" for row in res["numeric_grid"]]
            extra_info = f"\nPivot columns: {res['pivots']}" if "pivots" in res else ""
            self.lbl_res_text.setText("Decimal Preview:\n" + "\n".join(grid_lines) + extra_info)

    def _store_last_result(self) -> None:
        if self._last_result_matrix is None:
            return
        dest = self.cb_store_dest.currentText()
        self.ctx.math_engine.matrices[dest] = self._last_result_matrix.copy()
        self._update_shape_summary()
        if dest == self._active_edit_name:
            self._load_matrix_into_editor(dest)
        self.error_banner.clear_error()