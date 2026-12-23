"""Mode 10: Interactive 2D Graphing Canvas Mode for PyClassWiz Pro."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from core.math_engine import format_number
from ui.theme import SERIES, style_axes, style_legend
from ui.widgets import ErrorBanner

if TYPE_CHECKING:
    from ui.main_window import AppContext

DEFAULT_CURVE_COLORS: tuple[str, ...] = SERIES
LINE_STYLES: tuple[tuple[str, str], ...] = (
    ("Solid", "-"),
    ("Dashed", "--"),
    ("Dash-Dot", "-."),
    ("Dotted", ":"),
)


@dataclass
class _CurveRowWidgets:
    index: int
    chk_vis: QCheckBox
    cb_kind: QComboBox
    ed_expr: QLineEdit
    cb_style: QComboBox
    btn_color: QPushButton
    color_hex: str


class GraphingModeWidget(QWidget):
    """Mode 10: Interactive Multi-Curve 2D Graphing & Analysis Canvas."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._curve_rows: list[_CurveRowWidgets] = []
        self._crosshair_v: Any = None
        self._crosshair_h: Any = None
        self._active_ax: Any = None
        self._integral_spec: tuple[int, float, float] | None = None
        self._cached_integral: tuple[tuple[int, str, float, float], Any] | None = None
        self._replot_timer = QTimer(self)
        self._replot_timer.setSingleShot(True)
        self._replot_timer.setInterval(0)
        self._replot_timer.timeout.connect(self.plot_all)
        self._build_ui()
        self._connect_signals()
        self.plot_all()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 8, 12, 12)
        outer.setSpacing(8)

        self.error_banner = ErrorBanner(self)
        outer.addWidget(self.error_banner)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setFrameShape(QFrame.Shape.NoFrame)
        left_widget = QWidget()
        ll = QVBoxLayout(left_widget)
        ll.setContentsMargins(0, 0, 4, 0)
        ll.setSpacing(8)

        curves_card = QFrame()
        curves_card.setProperty("role", "card")
        cl = QVBoxLayout(curves_card)
        cl.setSpacing(6)

        chdr = QHBoxLayout()
        lbl_c = QLabel("Curves")
        lbl_c.setProperty("role", "section-title")
        btn_plot = QPushButton("Plot All")
        btn_plot.setProperty("role", "primary")
        btn_plot.clicked.connect(self.plot_all)
        chdr.addWidget(lbl_c)
        chdr.addStretch()
        chdr.addWidget(btn_plot)
        cl.addLayout(chdr)

        defaults = [
            (True, 0, "sin(x) * 3"),
            (True, 0, "0.25*x^2 - 2"),
            (False, 1, "2 + 2*cos(theta)"),
            (False, 2, "3*cos(t); 2*sin(t)"),
            (False, 0, ""),
            (False, 0, ""),
        ]
        for idx in range(6):
            vis, kind_i, expr_txt = defaults[idx]
            col_hex = DEFAULT_CURVE_COLORS[idx]
            row_lay = QHBoxLayout()
            row_lay.setSpacing(4)

            chk = QCheckBox(f"f{idx + 1}")
            chk.setChecked(vis)

            cb_kind = QComboBox()
            cb_kind.addItems(["y(x)", "r(θ)", "x(t);y(t)"])
            cb_kind.setCurrentIndex(kind_i)
            cb_kind.setFixedWidth(74)

            ed = QLineEdit(expr_txt)
            ed.setPlaceholderText("Expr (Param: x(t); y(t))")
            ed.returnPressed.connect(self.plot_all)

            cb_style = QComboBox()
            for sname, ssym in LINE_STYLES:
                cb_style.addItem(sname, ssym)
            cb_style.setFixedWidth(74)

            btn_col = QPushButton("")
            btn_col.setFixedSize(26, 26)
            btn_col.setStyleSheet(f"background-color: {col_hex}; border-radius: 9px; border: 1px solid rgba(128, 128, 128, 0.35);")

            rw = _CurveRowWidgets(idx, chk, cb_kind, ed, cb_style, btn_col, col_hex)
            btn_col.clicked.connect(lambda checked=False, r=rw: self._pick_color(r))
            self._curve_rows.append(rw)

            row_lay.addWidget(chk)
            row_lay.addWidget(cb_kind)
            row_lay.addWidget(ed, stretch=1)
            row_lay.addWidget(cb_style)
            row_lay.addWidget(btn_col)
            cl.addLayout(row_lay)
        ll.addWidget(curves_card)

        vp_card = QFrame()
        vp_card.setProperty("role", "card")
        vpg = QGridLayout(vp_card)
        vpg.setSpacing(6)

        self.ed_xmin = QLineEdit("-10")
        self.ed_xmax = QLineEdit("10")
        self.ed_ymin = QLineEdit("-6")
        self.ed_ymax = QLineEdit("6")
        self.ed_tmin = QLineEdit("0")
        self.ed_tmax = QLineEdit("2*pi")
        self.chk_auto_y = QCheckBox("Auto Y")
        self.chk_grid = QCheckBox("Grid")
        self.chk_grid.setChecked(True)
        self.chk_axes = QCheckBox("Axes")
        self.chk_axes.setChecked(True)

        vpg.addWidget(QLabel("Xmin:"), 0, 0)
        vpg.addWidget(self.ed_xmin, 0, 1)
        vpg.addWidget(QLabel("Xmax:"), 0, 2)
        vpg.addWidget(self.ed_xmax, 0, 3)

        vpg.addWidget(QLabel("Ymin:"), 1, 0)
        vpg.addWidget(self.ed_ymin, 1, 1)
        vpg.addWidget(QLabel("Ymax:"), 1, 2)
        vpg.addWidget(self.ed_ymax, 1, 3)

        vpg.addWidget(QLabel("t/θ min:"), 2, 0)
        vpg.addWidget(self.ed_tmin, 2, 1)
        vpg.addWidget(QLabel("t/θ max:"), 2, 2)
        vpg.addWidget(self.ed_tmax, 2, 3)

        chk_row = QHBoxLayout()
        chk_row.addWidget(self.chk_auto_y)
        chk_row.addWidget(self.chk_grid)
        chk_row.addWidget(self.chk_axes)
        chk_row.addStretch()
        vpg.addLayout(chk_row, 3, 0, 1, 4)
        ll.addWidget(vp_card)

        an_card = QFrame()
        an_card.setProperty("role", "card")
        al = QVBoxLayout(an_card)
        al.setSpacing(6)

        lbl_an = QLabel("Analysis & Integral")
        lbl_an.setProperty("role", "section-title")
        al.addWidget(lbl_an)

        feat_row = QHBoxLayout()
        self.chk_roots = QCheckBox("Roots")
        self.chk_roots.setChecked(True)
        self.chk_extrema = QCheckBox("Extrema")
        self.chk_extrema.setChecked(True)
        self.chk_inters = QCheckBox("Intersections")
        self.chk_inters.setChecked(True)
        for cb_f in (self.chk_roots, self.chk_extrema, self.chk_inters):
            cb_f.toggled.connect(self._schedule_replot)
            feat_row.addWidget(cb_f)
        al.addLayout(feat_row)

        int_row = QHBoxLayout()
        self.cb_int_curve = QComboBox()
        self.cb_int_curve.addItems([f"f{i + 1}" for i in range(6)])
        self.ed_int_a = QLineEdit("0")
        self.ed_int_a.setFixedWidth(56)
        self.ed_int_b = QLineEdit("pi")
        self.ed_int_b.setFixedWidth(56)
        btn_shade = QPushButton("Shade ∫[a,b]")
        btn_shade.setProperty("role", "accent-green")
        btn_shade.clicked.connect(self._apply_integral_shade)
        btn_clr_shade = QPushButton("Clear")
        btn_clr_shade.setProperty("role", "pill")
        btn_clr_shade.clicked.connect(self._clear_integral_shade)

        int_row.addWidget(self.cb_int_curve)
        int_row.addWidget(QLabel("a:"))
        int_row.addWidget(self.ed_int_a)
        int_row.addWidget(QLabel("b:"))
        int_row.addWidget(self.ed_int_b)
        int_row.addWidget(btn_shade)
        int_row.addWidget(btn_clr_shade)
        al.addLayout(int_row)

        self.txt_analysis = QPlainTextEdit()
        self.txt_analysis.setReadOnly(True)
        self.txt_analysis.setMaximumHeight(135)
        self.txt_analysis.setProperty("role", "mono-input")
        al.addWidget(self.txt_analysis)
        ll.addWidget(an_card)

        exp_row = QHBoxLayout()
        btn_png = QPushButton("Export PNG (300 DPI)")
        btn_png.setProperty("role", "pill")
        btn_png.clicked.connect(lambda: self._export_graph("png"))
        btn_svg = QPushButton("Export SVG (Vector)")
        btn_svg.setProperty("role", "pill")
        btn_svg.clicked.connect(lambda: self._export_graph("svg"))
        exp_row.addWidget(btn_png)
        exp_row.addWidget(btn_svg)
        ll.addLayout(exp_row)
        ll.addStretch()

        left_scroll.setWidget(left_widget)
        splitter.addWidget(left_scroll)

        canvas_card = QFrame()
        canvas_card.setProperty("role", "card")
        cvl = QVBoxLayout(canvas_card)
        cvl.setContentsMargins(8, 8, 8, 8)
        cvl.setSpacing(4)

        top_bar = QHBoxLayout()
        self.figure = Figure(figsize=(7.0, 5.4), dpi=100)
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.toolbar = NavigationToolbar2QT(self.canvas, self)

        self.lbl_cursor = QLabel("Cursor: x = — ,  y = —")
        self.lbl_cursor.setProperty("role", "badge")
        top_bar.addWidget(self.toolbar, stretch=1)
        top_bar.addWidget(self.lbl_cursor)
        cvl.addLayout(top_bar)
        cvl.addWidget(self.canvas, stretch=1)

        splitter.addWidget(canvas_card)
        splitter.setSizes([445, 740])
        outer.addWidget(splitter, stretch=1)

    def _schedule_replot(self, *_args: Any) -> None:
        self._replot_timer.start()

    def _connect_signals(self) -> None:
        self.canvas.mpl_connect("motion_notify_event", self._on_mouse_move)
        self.ctx.theme_changed.connect(self._schedule_replot)
        self.ctx.settings_changed.connect(self._schedule_replot)
        self.chk_auto_y.toggled.connect(self._schedule_replot)
        self.chk_grid.toggled.connect(self._schedule_replot)
        self.chk_axes.toggled.connect(self._schedule_replot)

    def load_from_table(self, f_expr: str, g_expr: str, x_min: float, x_max: float) -> None:
        for rw in self._curve_rows:
            rw.chk_vis.setChecked(False)
        if f_expr:
            self._curve_rows[0].cb_kind.setCurrentIndex(0)
            self._curve_rows[0].ed_expr.setText(f_expr)
            self._curve_rows[0].chk_vis.setChecked(True)
        if g_expr:
            self._curve_rows[1].cb_kind.setCurrentIndex(0)
            self._curve_rows[1].ed_expr.setText(g_expr)
            self._curve_rows[1].chk_vis.setChecked(True)
        self.ed_xmin.setText(f"{x_min:g}")
        self.ed_xmax.setText(f"{x_max:g}")
        self.chk_auto_y.setChecked(True)
        self.plot_all()

    def _pick_color(self, rw: _CurveRowWidgets) -> None:
        chosen = QColorDialog.getColor(QColor(rw.color_hex), self, f"Choose color for f{rw.index + 1}")
        if chosen.isValid():
            rw.color_hex = chosen.name()
            rw.btn_color.setStyleSheet(
                f"background-color: {rw.color_hex}; border-radius: 9px; border: 1px solid rgba(128, 128, 128, 0.35);"
            )
            self.plot_all()

    def _parse_bound(self, text: str, fallback: float) -> float:
        t = text.strip()
        if not t:
            return fallback
        val = float(self.ctx.math_engine.parse_safe(t, use_memory=True).evalf())
        if not math.isfinite(val):
            raise ValueError(f"Bound '{text}' must be a finite number.")
        return val

    def _apply_integral_shade(self) -> None:
        try:
            a = self._parse_bound(self.ed_int_a.text(), 0.0)
            b = self._parse_bound(self.ed_int_b.text(), math.pi)
        except Exception as exc:
            self.error_banner.show_error("Integral Bounds", str(exc))
            return
        c_idx = self.cb_int_curve.currentIndex()
        self._integral_spec = (c_idx, a, b)
        self._cached_integral = None
        if 0 <= c_idx < len(self._curve_rows):
            rw = self._curve_rows[c_idx]
            if rw.cb_kind.currentIndex() == 0 and rw.ed_expr.text().strip():
                expr_txt = rw.ed_expr.text().strip()
                int_res = self.ctx.math_engine.integrate(expr_txt, "x", str(a), str(b))
                self._cached_integral = ((c_idx, expr_txt, a, b), int_res)
        self.plot_all()

    def _clear_integral_shade(self) -> None:
        self._integral_spec = None
        self._cached_integral = None
        self.plot_all()

    def plot_all(self, *_args: Any) -> None:
        try:
            xmin = self._parse_bound(self.ed_xmin.text(), -10.0)
            xmax = self._parse_bound(self.ed_xmax.text(), 10.0)
            ymin = self._parse_bound(self.ed_ymin.text(), -6.0)
            ymax = self._parse_bound(self.ed_ymax.text(), 6.0)
            tmin = self._parse_bound(self.ed_tmin.text(), 0.0)
            tmax = self._parse_bound(self.ed_tmax.text(), 2.0 * math.pi)
            if xmax <= xmin or (not self.chk_auto_y.isChecked() and ymax <= ymin):
                self.error_banner.show_error("Viewport Error", "Ensure Xmax > Xmin and Ymax > Ymin.")
                return
        except Exception as exc:
            self.error_banner.show_error("Viewport Error", str(exc))
            return

        self.figure.clear()
        self.toolbar.update()
        ax = self.figure.add_subplot(111)
        m = style_axes(self.figure, ax, self.ctx.theme, grid=self.chk_grid.isChecked())
        self._active_ax = ax

        if self.chk_axes.isChecked():
            ax.axhline(0, color=m["axis"], linewidth=1.1, zorder=1)
            ax.axvline(0, color=m["axis"], linewidth=1.1, zorder=1)

        cartesian_curves: list[dict[str, Any]] = []
        cartesian_by_index: dict[int, tuple[_CurveRowWidgets, dict[str, Any]]] = {}
        errors: list[str] = []
        any_plotted = False

        for rw in self._curve_rows:
            if not rw.chk_vis.isChecked():
                continue
            expr = rw.ed_expr.text().strip()
            if not expr:
                continue
            kind = rw.cb_kind.currentIndex()
            ls = rw.cb_style.currentData() or "-"
            safe_expr = expr.replace("$", r"\$")
            lbl = f"f{rw.index + 1}: {safe_expr}"

            if kind == 0:
                sampled = self.ctx.math_engine.sample_cartesian(expr, xmin, xmax)
                if not sampled["ok"]:
                    errors.append(f"f{rw.index + 1}: {sampled['error']}")
                    continue
                sampled["label"] = f"f{rw.index + 1}"
                ax.plot(sampled["x"], sampled["y"], color=rw.color_hex, linestyle=ls, linewidth=2.0, label=lbl, zorder=3)
                cartesian_curves.append(sampled)
                cartesian_by_index[rw.index] = (rw, sampled)
                any_plotted = True
            elif kind == 1:
                sampled = self.ctx.math_engine.sample_polar(expr, tmin, tmax)
                if not sampled["ok"]:
                    errors.append(f"f{rw.index + 1}: {sampled['error']}")
                    continue
                ax.plot(sampled["x"], sampled["y"], color=rw.color_hex, linestyle=ls, linewidth=2.0, label=f"r={expr}", zorder=3)
                any_plotted = True
            else:
                sep = ";" if ";" in expr else ","
                if sep not in expr:
                    errors.append(f"f{rw.index + 1}: Parametric format requires 'x(t); y(t)'.")
                    continue
                x_s, y_s = expr.split(sep, 1)
                sampled = self.ctx.math_engine.sample_parametric(x_s.strip(), y_s.strip(), tmin, tmax)
                if not sampled["ok"]:
                    errors.append(f"f{rw.index + 1}: {sampled['error']}")
                    continue
                ax.plot(sampled["x"], sampled["y"], color=rw.color_hex, linestyle=ls, linewidth=2.0, label=f"({x_s.strip()}, {y_s.strip()})", zorder=3)
                any_plotted = True

        if errors:
            self.error_banner.show_error("Graphing Error", " | ".join(errors))
        else:
            self.error_banner.clear_error()

        analysis_lines: list[str] = []
        if cartesian_curves and (self.chk_roots.isChecked() or self.chk_extrema.isChecked() or self.chk_inters.isChecked()):
            feats = self.ctx.math_engine.find_graph_features(cartesian_curves, xmin, xmax)
            if self.chk_roots.isChecked() and feats["roots"]:
                rx, ry = zip(*[(p[0], p[1]) for p in feats["roots"]])
                ax.scatter(rx, ry, color=m["red"], marker="o", s=45, zorder=5, label="Roots")
                analysis_lines.append("Roots: " + ", ".join(f"({p[0]:.4g}, 0)" for p in feats["roots"][:8]))
            if self.chk_extrema.isChecked() and feats["extrema"]:
                ex, ey = zip(*[(p[0], p[1]) for p in feats["extrema"]])
                ax.scatter(ex, ey, color=m["orange"], marker="^", s=50, zorder=5, label="Extrema")
                analysis_lines.append("Extrema: " + ", ".join(f"{p[2]}({p[0]:.3g}, {p[1]:.3g})" for p in feats["extrema"][:6]))
            if self.chk_inters.isChecked() and feats["intersections"]:
                ix, iy = zip(*[(p[0], p[1]) for p in feats["intersections"]])
                ax.scatter(ix, iy, color=m["teal"], marker="D", s=48, zorder=6, label="Intersections")
                analysis_lines.append("Intersections: " + ", ".join(f"({p[0]:.4g}, {p[1]:.4g})" for p in feats["intersections"][:8]))

        if self._integral_spec is not None:
            c_idx, a, b = self._integral_spec
            if c_idx in cartesian_by_index:
                rw, samp = cartesian_by_index[c_idx]
                lo, hi = min(a, b), max(a, b)
                mask = (samp["x"] >= lo) & (samp["x"] <= hi) & np.isfinite(samp["y"])
                ax.fill_between(samp["x"][mask], 0, samp["y"][mask], color=rw.color_hex, alpha=0.28, zorder=2)
                expr_txt = rw.ed_expr.text().strip()
                cache_key = (c_idx, expr_txt, a, b)
                if self._cached_integral is not None and self._cached_integral[0] == cache_key:
                    int_res = self._cached_integral[1]
                else:
                    int_res = self.ctx.math_engine.integrate(expr_txt, "x", str(a), str(b))
                    self._cached_integral = (cache_key, int_res)
                if int_res.ok:
                    analysis_lines.insert(0, f"∫[{a:g}, {b:g}] f{c_idx + 1}(x) dx = {int_res.decimal_str}")
                else:
                    analysis_lines.insert(0, f"Integral Error: {int_res.error_message}")

        self.txt_analysis.setPlainText("\n".join(analysis_lines) if analysis_lines else "No analysis features detected in current viewport.")

        ax.set_xlim(xmin, xmax)
        if not self.chk_auto_y.isChecked():
            ax.set_ylim(ymin, ymax)

        self._crosshair_v = ax.axvline(xmin, color=m["fg2"], linestyle=":", linewidth=0.9, visible=False, zorder=7)
        self._crosshair_h = ax.axhline(0, color=m["fg2"], linestyle=":", linewidth=0.9, visible=False, zorder=7)

        ax.set_xlabel("x", fontsize=9.5)
        ax.set_ylabel("y", fontsize=9.5)
        if any_plotted:
            style_legend(ax, self.ctx.theme, loc="upper right", fontsize=8)

        self.figure.tight_layout()
        try:
            self.canvas.draw()
        except Exception as exc:
            self.error_banner.show_error("Plot Error", str(exc))

    def _on_mouse_move(self, event: Any) -> None:
        if self._active_ax is None or event.inaxes != self._active_ax or event.xdata is None or event.ydata is None:
            if self._crosshair_v is not None and self._crosshair_v.get_visible():
                self._crosshair_v.set_visible(False)
                self._crosshair_h.set_visible(False)
                self.canvas.draw_idle()
            return
        x_s = format_number(float(event.xdata), self.ctx.settings)
        y_s = format_number(float(event.ydata), self.ctx.settings)
        self.lbl_cursor.setText(f"Cursor: x = {x_s} ,  y = {y_s}")
        if self._crosshair_v is not None and self._crosshair_h is not None:
            self._crosshair_v.set_xdata([event.xdata, event.xdata])
            self._crosshair_h.set_ydata([event.ydata, event.ydata])
            self._crosshair_v.set_visible(True)
            self._crosshair_h.set_visible(True)
            self.canvas.draw_idle()

    def _export_graph(self, fmt: str) -> None:
        ext = "PNG Image (*.png)" if fmt == "png" else "SVG Vector (*.svg)"
        path, _ = QFileDialog.getSaveFileName(self, f"Export Graph as {fmt.upper()}", f"pyclasswiz_graph.{fmt}", ext)
        if not path:
            return
        try:
            if self._crosshair_v is not None:
                self._crosshair_v.set_visible(False)
                self._crosshair_h.set_visible(False)
            self.figure.savefig(path, format=fmt, dpi=300 if fmt == "png" else None, bbox_inches="tight")
            self.error_banner.clear_error()
        except Exception as exc:
            self.error_banner.show_error("Export Error", str(exc))