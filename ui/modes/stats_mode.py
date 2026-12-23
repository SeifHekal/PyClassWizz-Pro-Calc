"""Mode 7: Statistics & Regression Mode for PyClassWiz Pro."""

from __future__ import annotations

import csv
import math
from typing import TYPE_CHECKING, Any

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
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
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.math_engine import format_number
from ui.theme import style_axes, style_legend
from ui.widgets import ErrorBanner

if TYPE_CHECKING:
    from ui.main_window import AppContext


class StatsModeWidget(QWidget):
    """Mode 7: 1-Variable Statistics & 2-Variable Regression Workspace."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._last_reg: dict[str, Any] | None = None
        self._last_xy: tuple[list[float], list[float]] | None = None
        self._build_ui()
        self._seed_sample_data()
        self._compute_1var()
        self._compute_regression()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 8, 12, 12)
        outer.setSpacing(8)

        self.error_banner = ErrorBanner(self)
        outer.addWidget(self.error_banner)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        data_card = QFrame()
        data_card.setProperty("role", "card")
        dl = QVBoxLayout(data_card)
        dl.setSpacing(8)

        hdr_row = QHBoxLayout()
        lbl = QLabel("Data List Editor (X, Y, Freq)")
        lbl.setProperty("role", "section-title")
        self.chk_use_freq = QCheckBox("Use Freq (1-Var)")
        self.chk_use_freq.setChecked(False)
        self.chk_use_freq.toggled.connect(self._toggle_freq_col)
        hdr_row.addWidget(lbl)
        hdr_row.addStretch()
        hdr_row.addWidget(self.chk_use_freq)
        dl.addLayout(hdr_row)

        self.tbl_data = QTableWidget(8, 3)
        self.tbl_data.setHorizontalHeaderLabels(["X", "Y", "Freq"])
        self.tbl_data.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_data.setAlternatingRowColors(True)
        self.tbl_data.setColumnHidden(2, True)
        dl.addWidget(self.tbl_data, stretch=1)

        row_btns = QHBoxLayout()
        btn_add = QPushButton("+ Row")
        btn_add.setProperty("role", "pill")
        btn_add.clicked.connect(self._add_row)
        btn_del = QPushButton("− Row")
        btn_del.setProperty("role", "pill")
        btn_del.clicked.connect(self._delete_row)
        btn_clr = QPushButton("Clear")
        btn_clr.setProperty("role", "danger")
        btn_clr.clicked.connect(self._clear_data)
        row_btns.addWidget(btn_add)
        row_btns.addWidget(btn_del)
        row_btns.addWidget(btn_clr)
        dl.addLayout(row_btns)

        csv_btns = QHBoxLayout()
        btn_imp = QPushButton("Import CSV")
        btn_imp.setProperty("role", "pill")
        btn_imp.clicked.connect(self._import_csv)
        btn_exp = QPushButton("Export CSV")
        btn_exp.setProperty("role", "pill")
        btn_exp.clicked.connect(self._export_csv)
        csv_btns.addWidget(btn_imp)
        csv_btns.addWidget(btn_exp)
        dl.addLayout(csv_btns)

        splitter.addWidget(data_card)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_1var_tab(), "1-Variable Statistics")
        self.tabs.addTab(self._build_2var_tab(), "2-Variable Regression && Plot")
        splitter.addWidget(self.tabs)
        splitter.setSizes([380, 780])
        outer.addWidget(splitter, stretch=1)

        self.ctx.theme_changed.connect(self._redraw_plot)
        self.ctx.settings_changed.connect(self._refresh_outputs)

    def _build_1var_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(10)

        ctrl = QHBoxLayout()
        self.cb_1var_col = QComboBox()
        self.cb_1var_col.addItems(["Analyze Column X", "Analyze Column Y"])
        btn_run = QPushButton("Compute 1-Variable Statistics")
        btn_run.setProperty("role", "primary")
        btn_run.clicked.connect(self._compute_1var)
        ctrl.addWidget(self.cb_1var_col)
        ctrl.addStretch()
        ctrl.addWidget(btn_run)
        lay.addLayout(ctrl)

        self.tbl_1var = QTableWidget(14, 3)
        self.tbl_1var.setHorizontalHeaderLabels(["Statistic", "Symbol", "Value"])
        self.tbl_1var.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tbl_1var.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_1var.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tbl_1var.verticalHeader().setVisible(False)
        self.tbl_1var.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_1var.setAlternatingRowColors(True)
        lay.addWidget(self.tbl_1var, stretch=1)
        return w

    def _build_2var_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(8)

        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("Regression Model:"))
        self.cb_reg_model = QComboBox()
        self.cb_reg_model.addItems([
            "Linear  (y = a + bx)",
            "Quadratic  (y = a + bx + cx²)",
            "Logarithmic  (y = a + b·ln x)",
            "Exponential  (y = a·e^(bx))",
            "Exponential  (y = a·b^x)",
            "Power  (y = a·x^b)",
        ])
        self.cb_reg_model.currentIndexChanged.connect(self._compute_regression)
        btn_fit = QPushButton("Fit Regression")
        btn_fit.setProperty("role", "primary")
        btn_fit.clicked.connect(self._compute_regression)
        ctrl.addWidget(self.cb_reg_model, 1)
        ctrl.addWidget(btn_fit)
        lay.addLayout(ctrl)

        res_card = QFrame()
        res_card.setProperty("role", "display-lcd")
        rl = QVBoxLayout(res_card)
        rl.setSpacing(4)
        self.lbl_reg_out = QLabel("Enter (X, Y) pairs and click Fit Regression.")
        self.lbl_reg_out.setProperty("role", "mono")
        self.lbl_reg_out.setWordWrap(True)
        self.lbl_reg_out.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        rl.addWidget(self.lbl_reg_out)
        lay.addWidget(res_card)

        est_card = QFrame()
        est_card.setProperty("role", "card")
        eg = QGridLayout(est_card)
        eg.setSpacing(6)
        self.ed_est_x = QLineEdit("6")
        self.lbl_est_y_out = QLabel("ŷ = —")
        self.lbl_est_y_out.setProperty("role", "mono")
        btn_est_y = QPushButton("Estimate ŷ(x)")
        btn_est_y.setProperty("role", "pill")
        btn_est_y.clicked.connect(self._estimate_y)

        self.ed_est_y = QLineEdit("15")
        self.lbl_est_x_out = QLabel("x̂ = —")
        self.lbl_est_x_out.setProperty("role", "mono")
        btn_est_x = QPushButton("Estimate x̂(y)")
        btn_est_x.setProperty("role", "pill")
        btn_est_x.clicked.connect(self._estimate_x)

        eg.addWidget(QLabel("Given x ="), 0, 0)
        eg.addWidget(self.ed_est_x, 0, 1)
        eg.addWidget(btn_est_y, 0, 2)
        eg.addWidget(self.lbl_est_y_out, 0, 3)

        eg.addWidget(QLabel("Given y ="), 1, 0)
        eg.addWidget(self.ed_est_y, 1, 1)
        eg.addWidget(btn_est_x, 1, 2)
        eg.addWidget(self.lbl_est_x_out, 1, 3)
        lay.addWidget(est_card)

        plot_card = QFrame()
        plot_card.setProperty("role", "card")
        pl = QVBoxLayout(plot_card)
        pl.setContentsMargins(6, 6, 6, 6)
        self.fig = Figure(figsize=(5.5, 3.2), dpi=96)
        self.canvas = FigureCanvasQTAgg(self.fig)
        self.toolbar = NavigationToolbar2QT(self.canvas, self)
        pl.addWidget(self.toolbar)
        pl.addWidget(self.canvas, stretch=1)
        lay.addWidget(plot_card, stretch=1)
        return w

    def _seed_sample_data(self) -> None:
        sample = [
            ("1", "2.3", "1"), ("2", "4.1", "1"), ("3", "6.2", "1"), ("4", "7.9", "1"),
            ("5", "10.5", "1"), ("6", "12.1", "1"), ("7", "14.4", "1"), ("8", "16.0", "1"),
        ]
        self.tbl_data.setRowCount(len(sample))
        for r, (x_s, y_s, f_s) in enumerate(sample):
            self.tbl_data.setItem(r, 0, QTableWidgetItem(x_s))
            self.tbl_data.setItem(r, 1, QTableWidgetItem(y_s))
            self.tbl_data.setItem(r, 2, QTableWidgetItem(f_s))

    def _toggle_freq_col(self, checked: bool) -> None:
        self.tbl_data.setColumnHidden(2, not checked)

    def _add_row(self) -> None:
        r = self.tbl_data.rowCount()
        self.tbl_data.insertRow(r)
        self.tbl_data.setItem(r, 2, QTableWidgetItem("1"))

    def _delete_row(self) -> None:
        row = self.tbl_data.currentRow()
        if row >= 0:
            self.tbl_data.removeRow(row)
        elif self.tbl_data.rowCount() > 1:
            self.tbl_data.removeRow(self.tbl_data.rowCount() - 1)

    def _clear_data(self) -> None:
        self.tbl_data.clearContents()
        self.tbl_data.setRowCount(8)
        self.error_banner.clear_error()

    def _import_csv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import CSV Data", "", "CSV Files (*.csv);;All Files (*)")
        if not path:
            return
        try:
            rows: list[list[str]] = []
            truncated = False
            max_rows = 10_000
            with open(path, "r", encoding="utf-8-sig", newline="") as fh:
                reader = csv.reader(fh)
                for row in reader:
                    cleaned = [c.strip() for c in row if c.strip() != ""]
                    if not cleaned:
                        continue
                    try:
                        float(cleaned[0])
                    except ValueError:
                        continue
                    if len(rows) >= max_rows:
                        truncated = True
                        break
                    rows.append(row)
            if not rows:
                self.error_banner.show_error("CSV Import", "No numeric rows found in the selected CSV file.")
                return
            self.tbl_data.setUpdatesEnabled(False)
            try:
                self.tbl_data.clearContents()
                self.tbl_data.setRowCount(len(rows))
                for r_idx, row in enumerate(rows):
                    for c_idx in range(min(3, len(row))):
                        self.tbl_data.setItem(r_idx, c_idx, QTableWidgetItem(row[c_idx].strip()))
            finally:
                self.tbl_data.setUpdatesEnabled(True)
            self.error_banner.clear_error()
            self._compute_1var()
            self._compute_regression()
            if truncated:
                self.error_banner.show_error("CSV Import", f"Imported first {max_rows:,} rows (file exceeded limit).")
        except Exception as exc:
            self.error_banner.show_error("CSV Import Error", str(exc))

    def _export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV Data", "stats_data.csv", "CSV Files (*.csv)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["X", "Y", "Freq"])
                for r in range(self.tbl_data.rowCount()):
                    vals = [
                        self.tbl_data.item(r, c).text().strip() if self.tbl_data.item(r, c) else ""
                        for c in range(3)
                    ]
                    if any(vals[:2]):
                        writer.writerow(vals)
            self.error_banner.clear_error()
        except Exception as exc:
            self.error_banner.show_error("CSV Export Error", str(exc))

    def _read_columns(self) -> tuple[list[float], list[float], list[float]]:
        xs, ys, fs = [], [], []
        for r in range(self.tbl_data.rowCount()):
            ix, iy, if_ = self.tbl_data.item(r, 0), self.tbl_data.item(r, 1), self.tbl_data.item(r, 2)
            x_txt = ix.text().strip() if ix else ""
            y_txt = iy.text().strip() if iy else ""
            f_txt = if_.text().strip() if if_ else "1"
            if x_txt:
                xs.append(float(x_txt))
                fs.append(float(f_txt) if f_txt else 1.0)
            if y_txt:
                ys.append(float(y_txt))
        return xs, ys, fs

    def _read_xy_pairs(self) -> tuple[list[float], list[float]]:
        xs, ys = [], []
        for r in range(self.tbl_data.rowCount()):
            ix, iy = self.tbl_data.item(r, 0), self.tbl_data.item(r, 1)
            x_txt = ix.text().strip() if ix else ""
            y_txt = iy.text().strip() if iy else ""
            if x_txt and y_txt:
                xs.append(float(x_txt))
                ys.append(float(y_txt))
        return xs, ys

    def _refresh_outputs(self) -> None:
        self._compute_1var()
        if self._last_reg is not None:
            self._compute_regression()

    def _compute_1var(self) -> None:
        try:
            xs, ys, fs = self._read_columns()
        except ValueError as exc:
            self.error_banner.show_error("Data Error", f"Non-numeric entry in data table: {exc}")
            return
        use_y = self.cb_1var_col.currentIndex() == 1
        vals = ys if use_y else xs
        freqs = fs[: len(vals)] if (self.chk_use_freq.isChecked() and not use_y) else None
        res = self.ctx.math_engine.compute_1var_stats(vals, freqs=freqs)
        if not res["ok"]:
            self.error_banner.show_error("Statistics Error", res["error"])
            return
        self.error_banner.clear_error()

        s = self.ctx.settings
        fmt = lambda v: "N/A" if (isinstance(v, float) and math.isnan(v)) else format_number(v, s)
        rows = [
            ("Sample Size", "n", fmt(res["n"])),
            ("Mean", "x̄", fmt(res["mean"])),
            ("Sum of Values", "Σx", fmt(res["sum_x"])),
            ("Sum of Squares", "Σx²", fmt(res["sum_x2"])),
            ("Population Variance", "σ²", fmt(res["pop_var"])),
            ("Population Std Dev", "σ", fmt(res["pop_sd"])),
            ("Sample Variance", "s²", fmt(res["sample_var"])),
            ("Sample Std Dev", "s", fmt(res["sample_sd"])),
            ("Minimum", "min(x)", fmt(res["min"])),
            ("First Quartile (25%)", "Q₁", fmt(res["q1"])),
            ("Median (50%)", "Med", fmt(res["median"])),
            ("Third Quartile (75%)", "Q₃", fmt(res["q3"])),
            ("Maximum", "max(x)", fmt(res["max"])),
            ("Interquartile Range", "IQR", fmt(res["iqr"])),
        ]
        self.tbl_1var.setRowCount(len(rows))
        for idx, (label, sym, val_s) in enumerate(rows):
            self.tbl_1var.setItem(idx, 0, QTableWidgetItem(label))
            it_sym = QTableWidgetItem(sym)
            it_sym.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tbl_1var.setItem(idx, 1, it_sym)
            it_val = QTableWidgetItem(val_s)
            it_val.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.tbl_1var.setItem(idx, 2, it_val)

    def _compute_regression(self) -> None:
        try:
            xs, ys = self._read_xy_pairs()
        except ValueError as exc:
            self.error_banner.show_error("Data Error", f"Non-numeric (X, Y) entry: {exc}")
            return
        idx = self.cb_reg_model.currentIndex()
        model_map = {0: "linear", 1: "quadratic", 2: "logarithmic", 3: "exponential", 4: "exponential", 5: "power"}
        is_abx = idx == 4
        res = self.ctx.math_engine.compute_regression(xs, ys, model=model_map[idx])
        if not res["ok"]:
            self.error_banner.show_error("Regression Error", res["error"])
            return
        self.error_banner.clear_error()

        self._last_reg = res
        self._last_xy = (xs, ys)
        s = self.ctx.settings
        coeffs = res["coeffs"]

        if is_abx:
            a_val = coeffs["a"]
            b_base = math.exp(coeffs["b"])
            eq_txt = f"y = {format_number(a_val, s)} · ({format_number(b_base, s)})^x"
            coeff_txt = f"a = {format_number(a_val, s)}   |   b = {format_number(b_base, s)}"
        else:
            eq_txt = res["equation"]
            coeff_txt = "   |   ".join(f"{k} = {format_number(v, s)}" for k, v in coeffs.items())

        r_txt = f"r = {res['r']:.6f}   |   " if res["r"] is not None else ""
        self.lbl_reg_out.setText(
            f"Best-Fit Equation : {eq_txt}\n"
            f"Parameters        : {coeff_txt}\n"
            f"Goodness of Fit   : {r_txt}R² = {res['r2']:.6f}   (n = {res['summary']['n']})"
        )
        self._estimate_y()
        self._estimate_x()
        self._redraw_plot()

    def _estimate_y(self) -> None:
        if not self._last_reg:
            return
        try:
            xv = float(self.ed_est_x.text().strip())
            yv = self._last_reg["predict_y"](xv)
            self.lbl_est_y_out.setText(f"ŷ = {format_number(yv, self.ctx.settings)}")
        except Exception as exc:
            self.lbl_est_y_out.setText(f"ŷ Error: {exc}")

    def _estimate_x(self) -> None:
        if not self._last_reg:
            return
        try:
            yv = float(self.ed_est_y.text().strip())
            x_sols = self._last_reg["predict_x"](yv)
            if not x_sols:
                self.lbl_est_x_out.setText("x̂ = No real solution")
            else:
                formatted = ", ".join(format_number(v, self.ctx.settings) for v in x_sols)
                self.lbl_est_x_out.setText(f"x̂ = {formatted}")
        except Exception as exc:
            self.lbl_est_x_out.setText(f"x̂ Error: {exc}")

    def _redraw_plot(self, *_args: Any) -> None:
        if not self._last_reg or not self._last_xy:
            return
        xs, ys = self._last_xy
        self.fig.clear()
        ax = self.fig.add_subplot(111)
        m = style_axes(self.fig, ax, self.ctx.theme)

        ax.scatter(xs, ys, color=m["blue"], s=44, zorder=4, label="Data Points")

        x_lo, x_hi = min(xs), max(xs)
        pad = max(0.5, (x_hi - x_lo) * 0.12)
        x_start = max(1e-6, x_lo - pad) if self._last_reg["model"] in ("logarithmic", "power") else (x_lo - pad)
        x_grid = np.linspace(x_start, x_hi + pad, 250)
        y_grid = []
        for xv in x_grid:
            try:
                y_grid.append(self._last_reg["predict_y"](float(xv)))
            except Exception:
                y_grid.append(float("nan"))
        ax.plot(x_grid, y_grid, color=m["green"], linewidth=2.2, zorder=3, label=f"Fit (R²={self._last_reg['r2']:.4f})")

        ax.set_xlabel("X", fontsize=9)
        ax.set_ylabel("Y", fontsize=9)
        ax.set_title("Scatter Plot & Regression Curve", fontsize=10, fontweight="bold")
        style_legend(ax, self.ctx.theme, fontsize=8.5)
        self.fig.tight_layout()
        self.canvas.draw()