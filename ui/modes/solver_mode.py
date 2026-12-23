"""Mode 8: Equation & Inequality Solver Mode for PyClassWiz Pro.

Replicates the CASIO ClassWiz Equation/Func & Inequality menus:
1. Simultaneous Linear Equations (2 to 4 unknowns, real and complex coefficients,
   unique / infinite / no-solution detection)
2. Polynomial Equations (degree 2 to 4, exact symbolic radical & complex roots,
   plus quadratic vertex/extrema)
3. Polynomial Inequalities (degree 2 to 4, < / <= / > / >=, exact interval notation
   + custom QPainter 1D number-line visualization)
"""

from __future__ import annotations

import math
import re
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ui.theme import colors, current_theme
from ui.widgets import ErrorBanner, LatexLabel

if TYPE_CHECKING:
    from ui.main_window import AppContext


class NumberLineWidget(QWidget):
    """1D real number-line visualizer for polynomial inequality interval solutions."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(86)
        self.setMaximumHeight(96)
        self._interval_text = ""
        self._is_empty = False
        self._is_all_reals = False

    def set_solution(self, interval_text: str, is_empty: bool = False, is_all_reals: bool = False) -> None:
        self._interval_text = interval_text
        self._is_empty = is_empty
        self._is_all_reals = is_all_reals
        self.update()

    def _parse_intervals(self) -> list[tuple[float | None, bool, float | None, bool]]:
        """Parse formatted interval string e.g. '(-∞, -2) ∪ [3, ∞)' into numeric segments."""
        segs: list[tuple[float | None, bool, float | None, bool]] = []
        if self._is_empty:
            return segs
        if self._is_all_reals:
            return [(None, False, None, False)]
        for part in self._interval_text.split("∪"):
            p = part.strip()
            m_int = re.match(r"^([\[(])\s*([^,]+),\s*([^)\]]+)\s*([\])])$", p)
            if m_int:
                l_closed = m_int.group(1) == "["
                r_closed = m_int.group(4) == "]"
                lv_s, rv_s = m_int.group(2).strip(), m_int.group(3).strip()
                lv = None if "∞" in lv_s else float(lv_s)
                rv = None if "∞" in rv_s else float(rv_s)
                segs.append((lv, l_closed, rv, r_closed))
            elif p.startswith("{") and p.endswith("}"):
                for tok in p[1:-1].split(","):
                    try:
                        v = float(tok.strip())
                        segs.append((v, True, v, True))
                    except ValueError:
                        pass
        return segs

    def paintEvent(self, _event: Any) -> None:
        c = colors(current_theme())
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cy = h // 2 - 4
        margin = 44

        # Base real axis
        painter.setPen(QPen(QColor(c["label3"]), 2))
        painter.drawLine(margin, cy, w - margin, cy)
        # Axis arrowheads
        painter.drawLine(margin, cy, margin + 8, cy - 5)
        painter.drawLine(margin, cy, margin + 8, cy + 5)
        painter.drawLine(w - margin, cy, w - margin - 8, cy - 5)
        painter.drawLine(w - margin, cy, w - margin - 8, cy + 5)

        painter.setPen(QColor(c["label2"]))
        painter.drawText(8, cy + 5, "-∞")
        painter.drawText(w - 30, cy + 5, "+∞")

        try:
            segs = self._parse_intervals()
        except Exception:
            segs = []

        if self._is_empty:
            painter.setPen(QColor(c["red"]))
            painter.drawText(0, cy + 28, w, 20, Qt.AlignmentFlag.AlignCenter, "∅  No real solution")
            return

        finite_pts = [v for a, _, b, _ in segs for v in (a, b) if v is not None and math.isfinite(v)]
        if finite_pts:
            lo = min(finite_pts)
            hi = max(finite_pts)
            span = max(2.0, hi - lo)
            vmin = lo - span * 0.45
            vmax = hi + span * 0.45
        else:
            vmin, vmax = -5.0, 5.0

        def _x_of(val: float | None, is_right: bool) -> int:
            if val is None:
                return (w - margin - 4) if is_right else (margin + 4)
            ratio = (val - vmin) / (vmax - vmin)
            return int(margin + 18 + ratio * (w - 2 * margin - 36))

        accent = QColor(c["green"])
        for a, a_closed, b, b_closed in segs:
            x1 = _x_of(a, False)
            x2 = _x_of(b, True)
            painter.setPen(QPen(accent, 5))
            painter.drawLine(x1, cy, x2, cy)

            for val, closed, px in ((a, a_closed, x1), (b, b_closed, x2)):
                if val is None:
                    continue
                painter.setPen(QPen(accent, 2))
                painter.setBrush(QBrush(accent if closed else QColor(c["bg2"])))
                painter.drawEllipse(px - 6, cy - 6, 12, 12)
                painter.setPen(QColor(c["label"]))
                painter.drawText(px - 32, cy + 16, 64, 18, Qt.AlignmentFlag.AlignCenter, f"{val:.4g}")


class SolverModeWidget(QWidget):
    """Mode 8: Simultaneous Linear, Polynomial Equation, and Polynomial Inequality Solver."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._poly_edits: list[QLineEdit] = []
        self._ineq_edits: list[QLineEdit] = []
        self._build_ui()
        self._rebuild_linear_grid(2)
        self._rebuild_poly_inputs(2)
        self._rebuild_ineq_inputs(2)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 6, 12, 12)
        outer.setSpacing(8)

        self.error_banner = ErrorBanner(self)
        outer.addWidget(self.error_banner)

        # Top ClassWiz Equation / Inequality Mode Switcher
        nav_bar = QFrame()
        nav_bar.setProperty("role", "card")
        nl = QHBoxLayout(nav_bar)
        nl.setContentsMargins(10, 6, 10, 6)
        nl.addWidget(QLabel("Solver Type:"))

        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        for idx, label in enumerate((
            "1: Simultaneous Linear (2–4 Unknowns)",
            "2: Polynomial Equation (Deg 2–4)",
            "3: Polynomial Inequality (Deg 2–4)",
        )):
            b = QPushButton(label)
            b.setCheckable(True)
            b.setProperty("role", "pill")
            b.setChecked(idx == 0)
            b.clicked.connect(lambda checked=False, i=idx: self._switch_submode(i))
            self.mode_group.addButton(b)
            nl.addWidget(b)
        nl.addStretch()
        outer.addWidget(nav_bar)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_simultaneous_page())
        self.stack.addWidget(self._build_polynomial_page())
        self.stack.addWidget(self._build_inequality_page())
        outer.addWidget(self.stack, stretch=1)

    def _switch_submode(self, idx: int) -> None:
        self.error_banner.clear_error()
        self.stack.setCurrentIndex(idx)

    # ==================================================================
    # Page 1: Simultaneous Linear Equations (2 to 4 unknowns)
    # ==================================================================
    def _build_simultaneous_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(10)

        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("Number of Unknowns:"))
        self.cb_lin_n = QComboBox()
        self.cb_lin_n.addItems(["2 Unknowns (x, y)", "3 Unknowns (x, y, z)", "4 Unknowns (x, y, z, w)"])
        self.cb_lin_n.currentIndexChanged.connect(lambda idx: self._rebuild_linear_grid(idx + 2))
        ctrl.addWidget(self.cb_lin_n)
        ctrl.addWidget(QLabel("  (Supports real, fractional & complex coefficients e.g. 2+3j)"))
        ctrl.addStretch()

        btn_solve = QPushButton("Solve Linear System")
        btn_solve.setProperty("role", "primary")
        btn_solve.clicked.connect(self._solve_linear)
        ctrl.addWidget(btn_solve)
        lay.addLayout(ctrl)

        self.tbl_lin = QTableWidget(2, 3)
        self.tbl_lin.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_lin.setMaximumHeight(210)
        lay.addWidget(self.tbl_lin)

        res_card = QFrame()
        res_card.setProperty("role", "display-lcd")
        rl = QVBoxLayout(res_card)
        self.lbl_lin_status = QLabel("Enter coefficients for A·X = B and click Solve.")
        self.lbl_lin_status.setProperty("role", "badge")
        rl.addWidget(self.lbl_lin_status, alignment=Qt.AlignmentFlag.AlignLeft)

        self.tbl_lin_sol = QTableWidget(0, 3)
        self.tbl_lin_sol.setHorizontalHeaderLabels(["Variable", "Exact Solution", "Decimal Value"])
        self.tbl_lin_sol.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_lin_sol.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tbl_lin_sol.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tbl_lin_sol.setAlternatingRowColors(True)
        self.tbl_lin_sol.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        rl.addWidget(self.tbl_lin_sol, stretch=1)
        lay.addWidget(res_card, stretch=1)
        return page

    def _rebuild_linear_grid(self, n: int) -> None:
        vars_n = ["x", "y", "z", "w"][:n]
        self.tbl_lin.setRowCount(n)
        self.tbl_lin.setColumnCount(n + 1)
        self.tbl_lin.setHorizontalHeaderLabels([f"Coeff ({v})" for v in vars_n] + ["= RHS (c)"])
        self.tbl_lin.setVerticalHeaderLabels([f"Eq {i + 1}" for i in range(n)])

        # Seed a solvable example system
        defaults = {
            2: [["2", "3", "7"], ["1", "-1", "1"]],
            3: [["1", "1", "1", "6"], ["2", "-1", "1", "3"], ["1", "2", "-1", "2"]],
            4: [["1", "1", "0", "0", "3"], ["0", "1", "1", "0", "5"], ["0", "0", "1", "1", "7"], ["1", "0", "0", "1", "5"]],
        }[n]
        for r in range(n):
            for c in range(n + 1):
                it = QTableWidgetItem(defaults[r][c])
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tbl_lin.setItem(r, c, it)

    def _solve_linear(self) -> None:
        n = self.tbl_lin.rowCount()
        coeff_rows: list[list[str]] = []
        rhs_col: list[str] = []
        for r in range(n):
            row_vals = []
            for c in range(n):
                it = self.tbl_lin.item(r, c)
                row_vals.append(it.text().strip() if it and it.text().strip() else "0")
            coeff_rows.append(row_vals)
            it_rhs = self.tbl_lin.item(r, n)
            rhs_col.append(it_rhs.text().strip() if it_rhs and it_rhs.text().strip() else "0")

        res = self.ctx.math_engine.solve_linear_system(coeff_rows, rhs_col)
        if not res["ok"]:
            self.error_banner.show_error("Linear System Error", res["error"])
            return
        self.error_banner.clear_error()

        self.lbl_lin_status.setText(res["message"])
        sols = res["solutions"]
        self.tbl_lin_sol.setRowCount(len(sols))
        for idx, s in enumerate(sols):
            self.tbl_lin_sol.setItem(idx, 0, QTableWidgetItem(s["var"]))
            ltx_lbl = LatexLabel(self.ctx, font_size=13)
            ltx_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            ltx_lbl.set_latex(s["exact_latex"], s["decimal_str"])
            self.tbl_lin_sol.setCellWidget(idx, 1, ltx_lbl)
            self.tbl_lin_sol.setItem(idx, 2, QTableWidgetItem(s["decimal_str"]))
            self.tbl_lin_sol.setRowHeight(idx, 42)
        if sols:
            self.ctx.result_published.emit(sols[0]["result"])

    # ==================================================================
    # Page 2: Polynomial Equations (Degree 2 to 4)
    # ==================================================================
    def _build_polynomial_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(10)

        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("Polynomial Degree:"))
        self.cb_poly_deg = QComboBox()
        self.cb_poly_deg.addItems(["Degree 2  (ax² + bx + c = 0)", "Degree 3  (ax³ + bx² + cx + d = 0)", "Degree 4  (ax⁴ + bx³ + cx² + dx + e = 0)"])
        self.cb_poly_deg.currentIndexChanged.connect(lambda idx: self._rebuild_poly_inputs(idx + 2))
        ctrl.addWidget(self.cb_poly_deg)
        ctrl.addStretch()

        btn_solve = QPushButton("Find All Roots")
        btn_solve.setProperty("role", "primary")
        btn_solve.clicked.connect(self._solve_polynomial)
        ctrl.addWidget(btn_solve)
        lay.addLayout(ctrl)

        in_card = QFrame()
        in_card.setProperty("role", "card")
        self.poly_in_row = QHBoxLayout(in_card)
        lay.addWidget(in_card)

        res_card = QFrame()
        res_card.setProperty("role", "display-lcd")
        rl = QVBoxLayout(res_card)
        self.lbl_poly_eq = LatexLabel(self.ctx, font_size=15)
        self.lbl_poly_eq.setAlignment(Qt.AlignmentFlag.AlignCenter)
        rl.addWidget(self.lbl_poly_eq)

        self.tbl_poly_roots = QTableWidget(0, 3)
        self.tbl_poly_roots.setHorizontalHeaderLabels(["Root", "Exact Symbolic Form", "Decimal Approximation"])
        self.tbl_poly_roots.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_poly_roots.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tbl_poly_roots.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tbl_poly_roots.setAlternatingRowColors(True)
        self.tbl_poly_roots.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        rl.addWidget(self.tbl_poly_roots, stretch=1)

        self.lbl_poly_vertex = QLabel("")
        self.lbl_poly_vertex.setProperty("role", "mono")
        rl.addWidget(self.lbl_poly_vertex)
        lay.addWidget(res_card, stretch=1)
        return page

    def _rebuild_poly_inputs(self, deg: int) -> None:
        while self.poly_in_row.count():
            item = self.poly_in_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._poly_edits.clear()

        defaults = {2: ["1", "-3", "2"], 3: ["1", "-6", "11", "-6"], 4: ["1", "0", "-5", "0", "4"]}[deg]
        powers = [f"x^{p}" if p > 1 else ("x" if p == 1 else "") for p in range(deg, -1, -1)]
        for idx, (val, pwr) in enumerate(zip(defaults, powers)):
            ed = QLineEdit(val)
            ed.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ed.returnPressed.connect(self._solve_polynomial)
            self._poly_edits.append(ed)
            self.poly_in_row.addWidget(ed)
            if pwr:
                lbl = QLabel(f"{pwr}  +")
                self.poly_in_row.addWidget(lbl)
        self.poly_in_row.addWidget(QLabel(" =  0"))

    def _solve_polynomial(self) -> None:
        coeffs = [ed.text().strip() or "0" for ed in self._poly_edits]
        res = self.ctx.math_engine.solve_polynomial(coeffs)
        if not res["ok"]:
            self.error_banner.show_error("Polynomial Solver", res["error"])
            return
        self.error_banner.clear_error()

        self.lbl_poly_eq.set_latex(res["poly_latex"], "")
        roots = res["roots"]
        self.tbl_poly_roots.setRowCount(len(roots))
        for idx, rt in enumerate(roots):
            self.tbl_poly_roots.setItem(idx, 0, QTableWidgetItem(rt["label"]))
            ltx = LatexLabel(self.ctx, font_size=13)
            ltx.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            ltx.set_latex(rt["exact_latex"], rt["decimal_str"])
            self.tbl_poly_roots.setCellWidget(idx, 1, ltx)
            self.tbl_poly_roots.setItem(idx, 2, QTableWidgetItem(rt["decimal_str"]))
            self.tbl_poly_roots.setRowHeight(idx, 46)

        extra = res.get("extra", {})
        if "extrema_kind" in extra:
            vx = extra["vertex_x"].decimal_str
            vy = extra["vertex_y"].decimal_str
            self.lbl_poly_vertex.setText(f"Quadratic Vertex ({extra['extrema_kind']}):   x = {vx} ,   y = {vy}")
        else:
            self.lbl_poly_vertex.setText("")

        if roots:
            self.ctx.result_published.emit(roots[0]["result"])

    # ==================================================================
    # Page 3: Polynomial Inequalities (Degree 2 to 4)
    # ==================================================================
    def _build_inequality_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(10)

        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("Degree:"))
        self.cb_ineq_deg = QComboBox()
        self.cb_ineq_deg.addItems(["Degree 2", "Degree 3", "Degree 4"])
        self.cb_ineq_deg.currentIndexChanged.connect(lambda idx: self._rebuild_ineq_inputs(idx + 2))
        ctrl.addWidget(self.cb_ineq_deg)

        ctrl.addWidget(QLabel("  Relation:"))
        self.cb_ineq_rel = QComboBox()
        self.cb_ineq_rel.addItems(["< 0", "<= 0  (≤)", "> 0", ">= 0  (≥)"])
        self.cb_ineq_rel.setCurrentIndex(3)
        ctrl.addWidget(self.cb_ineq_rel)
        ctrl.addStretch()

        btn_solve = QPushButton("Solve Inequality")
        btn_solve.setProperty("role", "primary")
        btn_solve.clicked.connect(self._solve_inequality)
        ctrl.addWidget(btn_solve)
        lay.addLayout(ctrl)

        in_card = QFrame()
        in_card.setProperty("role", "card")
        self.ineq_in_row = QHBoxLayout(in_card)
        lay.addWidget(in_card)

        res_card = QFrame()
        res_card.setProperty("role", "display-lcd")
        rl = QVBoxLayout(res_card)
        rl.setSpacing(10)

        self.lbl_ineq_eq = LatexLabel(self.ctx, font_size=15)
        self.lbl_ineq_eq.setAlignment(Qt.AlignmentFlag.AlignCenter)
        rl.addWidget(self.lbl_ineq_eq)

        scroll_sol = QScrollArea()
        scroll_sol.setWidgetResizable(True)
        scroll_sol.setFrameShape(QFrame.Shape.NoFrame)
        scroll_sol.setMaximumHeight(74)
        scroll_sol.setProperty("transparent", True)
        self.lbl_ineq_interval_ltx = LatexLabel(self.ctx, font_size=16)
        self.lbl_ineq_interval_ltx.setAlignment(Qt.AlignmentFlag.AlignCenter)
        scroll_sol.setWidget(self.lbl_ineq_interval_ltx)
        rl.addWidget(scroll_sol)

        self.lbl_ineq_text = QLabel("Enter real coefficients and click Solve Inequality.")
        self.lbl_ineq_text.setProperty("role", "mono")
        self.lbl_ineq_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_ineq_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        rl.addWidget(self.lbl_ineq_text)

        self.number_line = NumberLineWidget(self)
        self.ctx.theme_changed.connect(lambda _t: self.number_line.update())
        rl.addWidget(self.number_line)
        lay.addWidget(res_card, stretch=1)
        return page

    def _rebuild_ineq_inputs(self, deg: int) -> None:
        while self.ineq_in_row.count():
            item = self.ineq_in_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._ineq_edits.clear()

        defaults = {2: ["1", "-1", "-6"], 3: ["1", "-2", "-5", "6"], 4: ["1", "0", "-5", "0", "4"]}[deg]
        powers = [f"x^{p}" if p > 1 else ("x" if p == 1 else "") for p in range(deg, -1, -1)]
        for val, pwr in zip(defaults, powers):
            ed = QLineEdit(val)
            ed.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ed.returnPressed.connect(self._solve_inequality)
            self._ineq_edits.append(ed)
            self.ineq_in_row.addWidget(ed)
            if pwr:
                self.ineq_in_row.addWidget(QLabel(f"{pwr}  +"))

    def _solve_inequality(self) -> None:
        coeffs = [ed.text().strip() or "0" for ed in self._ineq_edits]
        rel = ("<", "<=", ">", ">=")[self.cb_ineq_rel.currentIndex()]
        res = self.ctx.math_engine.solve_polynomial_inequality(coeffs, rel)
        if not res["ok"]:
            self.error_banner.show_error("Inequality Solver", res["error"])
            return
        self.error_banner.clear_error()

        self.lbl_ineq_eq.set_latex(res["inequality_latex"], "")
        self.lbl_ineq_interval_ltx.set_latex(res["interval_latex"], res["interval_text"])
        self.lbl_ineq_text.setText(f"Interval Notation:   x ∈ {res['interval_text']}")
        self.number_line.set_solution(
            res["interval_text"],
            is_empty=res["is_empty"],
            is_all_reals=res["is_all_reals"],
        )