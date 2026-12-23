"""Mode 2: Complex Numbers & Phasors Mode for PyClassWiz Pro."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from matplotlib.patches import Arc, Circle
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.math_engine import VARIABLE_NAMES, AngleUnit, MathResult
from ui.theme import mpl_colors
from ui.widgets import ErrorBanner, LatexLabel, NaturalDisplayWidget

if TYPE_CHECKING:
    from ui.main_window import AppContext


class ArgandCanvas(QFrame):
    """Embedded interactive Matplotlib Complex Plane (Argand Diagram) + NavigationToolbar."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.setProperty("role", "card")
        self._last_vectors: list[dict[str, Any]] = []
        self._last_time_data: dict[str, Any] | None = None
        self._plot_mode: str = "argand"

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(4)

        self.figure = Figure(figsize=(5.5, 4.8), dpi=100)
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.toolbar = NavigationToolbar2QT(self.canvas, self)

        lay.addWidget(self.toolbar)
        lay.addWidget(self.canvas, stretch=1)

        self.ctx.theme_changed.connect(self._redraw_on_theme)
        self.ctx.settings_changed.connect(self._redraw_on_theme)
        self.plot_vectors([{"label": "Z", "value": complex(3, 4), "role": "result"}])

    def _redraw_on_theme(self, *_args: Any) -> None:
        if self._plot_mode == "time" and self._last_time_data:
            self.plot_time_waveform(self._last_time_data)
        else:
            self.plot_vectors(self._last_vectors)

    def _theme_colors(self) -> dict[str, str]:
        m = mpl_colors(self.ctx.theme)
        return {
            "bg": m["bg"], "axes_bg": m["axes_bg"], "fg": m["fg"], "grid": m["grid"],
            "axis": m["axis"], "op1": m["blue"], "op2": m["orange"], "res": m["green"],
        }

    def plot_vectors(self, vectors: list[dict[str, Any]]) -> None:
        self._plot_mode = "argand"
        self._last_vectors = vectors
        c = self._theme_colors()
        im_sym = self.ctx.settings.imag_unit.value

        self.figure.clear()
        self.figure.patch.set_facecolor(c["bg"])
        ax = self.figure.add_subplot(111)
        ax.set_facecolor(c["axes_bg"])

        max_r = max([abs(v["value"]) for v in vectors if math.isfinite(abs(v["value"]))] + [1.0])
        lim = max_r * 1.28

        ax.axhline(0, color=c["axis"], linewidth=1.1, zorder=1)
        ax.axvline(0, color=c["axis"], linewidth=1.1, zorder=1)
        ax.grid(True, linestyle="--", alpha=0.55, color=c["grid"], zorder=0)

        circle = Circle((0, 0), max_r, fill=False, linestyle=":", linewidth=1.0, edgecolor=c["axis"], alpha=0.6)
        ax.add_patch(circle)

        role_colors = {"operand1": c["op1"], "operand2": c["op2"], "result": c["res"]}
        for idx, item in enumerate(vectors):
            z: complex = item["value"]
            if not (math.isfinite(z.real) and math.isfinite(z.imag)):
                continue
            color = role_colors.get(item.get("role", "result"), c["res"])
            mag = abs(z)
            ang_rad = math.atan2(z.imag, z.real)
            ang_deg = math.degrees(ang_rad)
            if self.ctx.settings.angle_unit == AngleUnit.RAD:
                ang_txt = f"{ang_rad:.2f} rad"
            elif self.ctx.settings.angle_unit == AngleUnit.GRAD:
                ang_txt = f"{ang_rad * 200 / math.pi:.1f}ᵍ"
            else:
                ang_txt = f"{ang_deg:.1f}°"

            ax.annotate(
                "", xy=(z.real, z.imag), xytext=(0, 0),
                arrowprops=dict(arrowstyle="-|>,head_width=0.35,head_length=0.55", color=color, lw=2.3),
                zorder=3,
            )

            if mag > 1e-9 and len(vectors) <= 4:
                arc_r = max_r * (0.22 + 0.08 * idx)
                theta1, theta2 = (0.0, ang_deg) if ang_deg >= 0 else (ang_deg, 0.0)
                arc = Arc((0, 0), 2 * arc_r, 2 * arc_r, angle=0, theta1=theta1, theta2=theta2, color=color, lw=1.2, alpha=0.8)
                ax.add_patch(arc)

            lbl = item.get("label", "Z")
            ax.text(
                z.real * 1.05, z.imag * 1.05, f"{lbl}\n|{mag:.3g}|∠{ang_txt}",
                color=color, fontsize=8.5, fontweight="bold",
                ha="left" if z.real >= 0 else "right",
                va="bottom" if z.imag >= 0 else "top",
                zorder=4,
            )

        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("Real Axis (Re)", color=c["fg"], fontsize=9.5)
        ax.set_ylabel(f"Imaginary Axis ({im_sym}·Im)", color=c["fg"], fontsize=9.5)
        ax.set_title("Argand Complex Plane", color=c["fg"], fontsize=11, fontweight="bold")
        ax.tick_params(colors=c["fg"], labelsize=8.5)
        for spine in ax.spines.values():
            spine.set_color(c["grid"])

        self.figure.tight_layout()
        self.canvas.draw()

    def plot_time_waveform(self, td: dict[str, Any]) -> None:
        self._plot_mode = "time"
        self._last_time_data = td
        c = self._theme_colors()

        self.figure.clear()
        self.figure.patch.set_facecolor(c["bg"])
        ax = self.figure.add_subplot(111)
        ax.set_facecolor(c["axes_bg"])

        t = td["t"] * 1e3
        y = td["y"]
        ax.plot(t, y, color=c["res"], linewidth=2.2, label=td["expression_text"])
        ax.axhline(0, color=c["axis"], linewidth=1.0)
        ax.grid(True, linestyle="--", alpha=0.55, color=c["grid"])
        ax.set_xlabel("Time (ms)", color=c["fg"], fontsize=9.5)
        ax.set_ylabel("Amplitude", color=c["fg"], fontsize=9.5)
        ax.set_title("Time-Domain Sinusoid (2 Cycles)", color=c["fg"], fontsize=11, fontweight="bold")
        ax.tick_params(colors=c["fg"], labelsize=8.5)
        ax.legend(loc="upper right", fontsize=8.5)
        for spine in ax.spines.values():
            spine.set_color(c["grid"])

        self.figure.tight_layout()
        self.canvas.draw()


class ComplexModeWidget(QWidget):
    """Mode 2: Full Complex Calculator, Phasors, n-th Roots, Time-Domain & Interactive Argand Diagram."""

    _CHAIN_TOKENS = frozenset({"+", "−", "-", "×", "*", "÷", "/", "^", "²", "³", "⁻¹", "!", "%", "×10^(", "∠", "∥"})

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._current_z: complex = complex(3.0, 4.0)
        self._complex_history: list[MathResult] = []
        self._replay_idx: int = -1
        self._keypad_buttons: list[QPushButton] = []
        self._shift_bindings: list[tuple[QPushButton, dict[bool, tuple[str, str]]]] = []
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(140)
        self._preview_timer.timeout.connect(self._update_live_preview)
        self._build_ui()
        self._connect_signals()
        self._update_readouts(self._current_z)
        self.argand_canvas.plot_vectors([{"label": "Z", "value": self._current_z, "role": "result"}])

    def _display(self) -> NaturalDisplayWidget | None:
        win = self.window()
        disp = getattr(win, "natural_display", None)
        return disp if isinstance(disp, NaturalDisplayWidget) else None

    def is_display_interactive(self) -> bool:
        return self.tabs.currentIndex() == 0

    def _build_calculator_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(0, 6, 0, 0)
        lay.setSpacing(8)

        keypad_card = QFrame()
        keypad_card.setProperty("role", "card")
        kp_lay = QVBoxLayout(keypad_card)
        kp_lay.setContentsMargins(10, 10, 10, 10)
        kp_lay.setSpacing(6)

        def _make_key(label: str, role: str, *, checkable: bool = False) -> QPushButton:
            b = QPushButton(label)
            b.setProperty("keyrole", role)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            if checkable:
                b.setCheckable(True)
            self._keypad_buttons.append(b)
            return b

        im_sym = self.ctx.settings.imag_unit.value

        # Row 1: Complex & Phasor Tools (7 keys)
        tool_row = QHBoxLayout()
        tool_row.setSpacing(6)

        self.btn_imag_unit = _make_key(im_sym, "tool")
        self.btn_imag_unit.setToolTip("Imaginary unit (follows top-bar i / j setting)")
        self.btn_imag_unit.clicked.connect(lambda: self._insert_token(self.ctx.settings.imag_unit.value))
        tool_row.addWidget(self.btn_imag_unit)

        for lbl, tok, tip in [
            ("∠", "∠", "Phasor angle operator (e.g. 10∠30)"),
            ("∥", "∥", "Parallel impedance operator (Z₁ ∥ Z₂)"),
            ("conj", "conj(", "Complex conjugate z*"),
            ("arg", "arg(", "Argument / phase angle"),
            ("Re", "Re(", "Real part Re(z)"),
            ("Im", "Im(", "Imaginary part Im(z)"),
        ]:
            b = _make_key(lbl, "tool")
            b.setToolTip(tip)
            b.clicked.connect(lambda checked=False, t=tok: self._insert_token(t))
            tool_row.addWidget(b)
        kp_lay.addLayout(tool_row, stretch=1)

        # Rows 2-3: Complex Functions (2 x 7 grid with 2nd shift)
        func_grid = QGridLayout()
        func_grid.setSpacing(6)

        self.btn_c_2nd = _make_key("2nd", "func", checkable=True)
        self.btn_c_2nd.setToolTip("Toggle secondary / inverse complex functions")
        self.btn_c_2nd.toggled.connect(self._update_shift_labels)
        func_grid.addWidget(self.btn_c_2nd, 0, 0)

        shift_specs: list[tuple[int, int, dict[bool, tuple[str, str]]]] = [
            (0, 1, {False: ("|z|", "abs("), True: ("z*", "conj(")}),
            (0, 2, {False: ("sin", "sin("), True: ("sin⁻¹", "sin⁻¹(")}),
            (0, 3, {False: ("cos", "cos("), True: ("cos⁻¹", "cos⁻¹(")}),
            (0, 4, {False: ("tan", "tan("), True: ("tan⁻¹", "tan⁻¹(")}),
            (0, 5, {False: ("ln", "ln("), True: ("eˣ", "e^(")}),
            (0, 6, {False: ("xʸ", "^"), True: ("x⁻¹", "⁻¹")}),
            (1, 0, {False: ("x²", "²"), True: ("x³", "³")}),
            (1, 1, {False: ("√", "√("), True: ("³√", "³√(")}),
            (1, 2, {False: ("π", "π"), True: ("e", "e")}),
            (1, 3, {False: ("(", "("), True: ("Pol(", "Pol(")}),
            (1, 4, {False: (")", ")"), True: ("Rec(", "Rec(")}),
            (1, 5, {False: ("°", "°"), True: ("log₁₀", "log₁₀(")}),
        ]
        for r, c, mapping in shift_specs:
            b = _make_key(mapping[False][0], "func")
            self._shift_bindings.append((b, mapping))
            b.clicked.connect(lambda checked=False, btn=b: self._insert_shift_token(btn))
            func_grid.addWidget(b, r, c)

        self.btn_euler_shortcut = _make_key(f"e^({im_sym}·", "func")
        self.btn_euler_shortcut.setToolTip("Insert Euler exponential form e^(i·θ)")
        self.btn_euler_shortcut.clicked.connect(
            lambda: self._insert_token(f"e^({self.ctx.settings.imag_unit.value}×")
        )
        func_grid.addWidget(self.btn_euler_shortcut, 1, 6)
        kp_lay.addLayout(func_grid, stretch=2)

        # Rows 4-8: 5 x 5 Number, Operator & SI Prefix Grid
        num_grid = QGridLayout()
        num_grid.setSpacing(8)
        num_buttons: list[tuple[int, int, str, str, str]] = [
            (0, 0, "7", "7", "num"), (0, 1, "8", "8", "num"), (0, 2, "9", "9", "num"),
            (0, 3, "DEL", "__DEL__", "clear"), (0, 4, "AC", "__AC__", "clear"),
            (1, 0, "4", "4", "num"), (1, 1, "5", "5", "num"), (1, 2, "6", "6", "num"),
            (1, 3, "×", "×", "op"), (1, 4, "÷", "÷", "op"),
            (2, 0, "1", "1", "num"), (2, 1, "2", "2", "num"), (2, 2, "3", "3", "num"),
            (2, 3, "+", "+", "op"), (2, 4, "−", "−", "op"),
            (3, 0, "0", "0", "num"), (3, 1, ".", ".", "num"), (3, 2, "Ans", "Ans", "mem"),
            (3, 3, "STO →", "__STO__", "mem"), (3, 4, "=", "__EVAL__", "eq"),
            (4, 0, "k", "k", "func"), (4, 1, "M", "M", "func"), (4, 2, "m", "m", "func"),
            (4, 3, "µ", "µ", "func"), (4, 4, "×10ˣ", "×10^(", "func"),
        ]
        for r, c, label, token, role in num_buttons:
            b = _make_key(label, role)
            if token == "__DEL__":
                b.clicked.connect(self._backspace)
            elif token == "__AC__":
                b.clicked.connect(self._all_clear)
            elif token == "__STO__":
                b.clicked.connect(lambda checked=False, btn=b: self._open_sto_menu(btn))
            elif token == "__EVAL__":
                b.clicked.connect(self.evaluate_current)
            else:
                b.clicked.connect(lambda checked=False, t=token: self._insert_token(t))
            num_grid.addWidget(b, r, c)
        kp_lay.addLayout(num_grid, stretch=5)
        lay.addWidget(keypad_card, stretch=1)

        # Compact instant forms readout strip
        forms_card = QFrame()
        forms_card.setProperty("role", "display-lcd")
        fc_lay = QVBoxLayout(forms_card)
        fc_lay.setContentsMargins(10, 6, 10, 6)
        fc_lay.setSpacing(2)
        self.lbl_calc_forms = QLabel("")
        self.lbl_calc_forms.setProperty("role", "mono")
        self.lbl_calc_forms.setWordWrap(True)
        self.lbl_calc_forms.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        fc_lay.addWidget(self.lbl_calc_forms)
        lay.addWidget(forms_card)

        return tab

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 6, 12, 12)
        outer.setSpacing(8)

        self.error_banner = ErrorBanner(self)
        outer.addWidget(self.error_banner)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        left_panel = QWidget()
        left_lay = QVBoxLayout(left_panel)
        left_lay.setContentsMargins(0, 0, 0, 0)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_calculator_tab(), "Calculator")

        tab_conv = QWidget()
        tc_lay = QVBoxLayout(tab_conv)
        tc_lay.setSpacing(10)

        expr_row = QHBoxLayout()
        self.ed_c_expr = QLineEdit("3 + 4i")
        self.ed_c_expr.setPlaceholderText("e.g. 3+4j, 10∠30, 5*exp(i*pi/4), (10+j5)||(20-j10)")
        btn_eval_c = QPushButton("Evaluate && Convert")
        btn_eval_c.setProperty("role", "primary")
        btn_eval_c.clicked.connect(lambda: self._convert_from_expr(self.ed_c_expr.text()))
        expr_row.addWidget(self.ed_c_expr, stretch=1)
        expr_row.addWidget(btn_eval_c)
        tc_lay.addLayout(expr_row)

        form_card = QFrame()
        form_card.setProperty("role", "card")
        fg = QGridLayout(form_card)
        fg.setSpacing(8)

        self.lbl_rect_hdr = QLabel("Rectangular (a + jb)")
        self.lbl_rect_hdr.setProperty("role", "section-title")
        self.ed_a = QLineEdit("3")
        self.ed_b = QLineEdit("4")
        btn_from_rect = QPushButton("Apply Rect")
        btn_from_rect.clicked.connect(self._apply_rect)

        self.lbl_polar_hdr = QLabel("Polar / Phasor (r ∠ θ)")
        self.lbl_polar_hdr.setProperty("role", "section-title")
        self.ed_r = QLineEdit("5")
        self.ed_theta = QLineEdit("53.1301")
        btn_from_polar = QPushButton("Apply Polar")
        btn_from_polar.clicked.connect(self._apply_polar)

        self.lbl_euler_hdr = QLabel("Exponential (r · e^(jθ_rad))")
        self.lbl_euler_hdr.setProperty("role", "section-title")
        self.ed_er = QLineEdit("5")
        self.ed_ephi = QLineEdit("0.9273")
        btn_from_euler = QPushButton("Apply Euler")
        btn_from_euler.clicked.connect(self._apply_euler)

        fg.addWidget(self.lbl_rect_hdr, 0, 0, 1, 5)
        fg.addWidget(QLabel("Re (a):"), 1, 0)
        fg.addWidget(self.ed_a, 1, 1)
        fg.addWidget(QLabel("Im (b):"), 1, 2)
        fg.addWidget(self.ed_b, 1, 3)
        fg.addWidget(btn_from_rect, 1, 4)

        fg.addWidget(self.lbl_polar_hdr, 2, 0, 1, 5)
        fg.addWidget(QLabel("|Z| (r):"), 3, 0)
        fg.addWidget(self.ed_r, 3, 1)
        self.lbl_theta_unit = QLabel("∠ θ (DEG):")
        fg.addWidget(self.lbl_theta_unit, 3, 2)
        fg.addWidget(self.ed_theta, 3, 3)
        fg.addWidget(btn_from_polar, 3, 4)

        fg.addWidget(self.lbl_euler_hdr, 4, 0, 1, 5)
        fg.addWidget(QLabel("|Z| (r):"), 5, 0)
        fg.addWidget(self.ed_er, 5, 1)
        fg.addWidget(QLabel("θ (rad):"), 5, 2)
        fg.addWidget(self.ed_ephi, 5, 3)
        fg.addWidget(btn_from_euler, 5, 4)
        tc_lay.addWidget(form_card)

        u_row = QHBoxLayout()
        for lbl, fn in [
            ("Conjugate (z*)", self._op_conjugate),
            ("Modulus |z|", self._op_modulus),
            ("Argument ∠z", self._op_argument),
            ("Reciprocal 1/z", self._op_reciprocal),
        ]:
            b = QPushButton(lbl)
            b.setProperty("role", "pill")
            b.clicked.connect(fn)
            u_row.addWidget(b)
        tc_lay.addLayout(u_row)

        out_card = QFrame()
        out_card.setProperty("role", "display-lcd")
        oc_lay = QVBoxLayout(out_card)
        oc_lay.setSpacing(6)
        self.lbl_out_rect = QLabel("")
        self.lbl_out_polar = QLabel("")
        self.lbl_out_euler = QLabel("")
        self.lbl_out_conj = QLabel("")
        for lbl_w in (self.lbl_out_rect, self.lbl_out_polar, self.lbl_out_euler, self.lbl_out_conj):
            lbl_w.setProperty("role", "mono")
            lbl_w.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            oc_lay.addWidget(lbl_w)
        tc_lay.addWidget(out_card)
        tc_lay.addStretch()
        self.tabs.addTab(tab_conv, "Rect / Polar / Euler")

        tab_bin = QWidget()
        tb_lay = QVBoxLayout(tab_bin)
        tb_lay.setSpacing(10)

        bg = QGridLayout()
        self.ed_z1 = QLineEdit("10∠30")
        self.ed_z2 = QLineEdit("5 + 8j")
        bg.addWidget(QLabel("Z₁:"), 0, 0)
        bg.addWidget(self.ed_z1, 0, 1)
        bg.addWidget(QLabel("Z₂:"), 1, 0)
        bg.addWidget(self.ed_z2, 1, 1)
        tb_lay.addLayout(bg)

        op_row = QHBoxLayout()
        for label, op in [("Z₁ + Z₂", "+"), ("Z₁ − Z₂", "-"), ("Z₁ × Z₂", "*"), ("Z₁ ÷ Z₂", "/"), ("Z₁ ∥ Z₂", "||"), ("Z₁ ^ Z₂", "^")]:
            b = QPushButton(label)
            b.setProperty("role", "primary" if op == "||" else "pill")
            b.clicked.connect(lambda checked=False, o=op: self._run_binary_op(o))
            op_row.addWidget(b)
        tb_lay.addLayout(op_row)

        bin_out_card = QFrame()
        bin_out_card.setProperty("role", "display-lcd")
        bo_lay = QVBoxLayout(bin_out_card)
        self.lbl_bin_latex = LatexLabel(self.ctx, font_size=16)
        self.lbl_bin_forms = QLabel("Click an operation above to plot Z₁, Z₂, and resultant on the Argand plane.")
        self.lbl_bin_forms.setProperty("role", "mono")
        self.lbl_bin_forms.setWordWrap(True)
        bo_lay.addWidget(self.lbl_bin_latex)
        bo_lay.addWidget(self.lbl_bin_forms)
        tb_lay.addWidget(bin_out_card)
        tb_lay.addStretch()
        self.tabs.addTab(tab_bin, "Phasor && Impedance Ops")

        tab_roots = QWidget()
        tr_lay = QVBoxLayout(tab_roots)
        tr_lay.setSpacing(8)

        r_ctrl = QHBoxLayout()
        self.ed_root_z = QLineEdit("16∠60")
        self.spin_root_n = QSpinBox()
        self.spin_root_n.setRange(2, 24)
        self.spin_root_n.setValue(4)
        btn_calc_roots = QPushButton("Compute n-th Roots")
        btn_calc_roots.setProperty("role", "primary")
        btn_calc_roots.clicked.connect(self._compute_nth_roots)

        r_ctrl.addWidget(QLabel("z ="))
        r_ctrl.addWidget(self.ed_root_z, stretch=1)
        r_ctrl.addWidget(QLabel("n ="))
        r_ctrl.addWidget(self.spin_root_n)
        r_ctrl.addWidget(btn_calc_roots)
        tr_lay.addLayout(r_ctrl)

        self.tbl_roots = QTableWidget(0, 4)
        self.tbl_roots.setHorizontalHeaderLabels(["k", "Rectangular", "Polar / Phasor", "Exponential"])
        self.tbl_roots.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        for col in (1, 2, 3):
            self.tbl_roots.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)
        self.tbl_roots.setAlternatingRowColors(True)
        tr_lay.addWidget(self.tbl_roots, stretch=1)
        self.tabs.addTab(tab_roots, "n-th Roots (z¹/ⁿ)")

        tab_time = QWidget()
        tt_lay = QVBoxLayout(tab_time)
        tt_lay.setSpacing(10)

        td_form = QGridLayout()
        self.ed_td_phasor = QLineEdit("120∠30")
        self.ed_td_freq = QLineEdit("60")
        self.combo_td_fkind = QComboBox()
        self.combo_td_fkind.addItems(["Frequency f (Hz)", "Angular freq ω (rad/s)"])
        self.chk_td_rms = QCheckBox("Input phasor magnitude is RMS (multiply by √2 for peak)")
        self.chk_td_rms.setChecked(True)
        self.ed_td_sym = QLineEdit("v")

        td_form.addWidget(QLabel("Phasor:"), 0, 0)
        td_form.addWidget(self.ed_td_phasor, 0, 1, 1, 2)
        td_form.addWidget(QLabel("Signal Symbol:"), 1, 0)
        td_form.addWidget(self.ed_td_sym, 1, 1)
        td_form.addWidget(self.combo_td_fkind, 2, 0)
        td_form.addWidget(self.ed_td_freq, 2, 1)
        td_form.addWidget(self.chk_td_rms, 3, 0, 1, 3)
        tt_lay.addLayout(td_form)

        td_btns = QHBoxLayout()
        btn_td_conv = QPushButton("Convert && Plot Waveform")
        btn_td_conv.setProperty("role", "primary")
        btn_td_conv.clicked.connect(self._convert_time_domain)
        btn_td_argand = QPushButton("Show Phasor on Argand")
        btn_td_argand.setProperty("role", "pill")
        btn_td_argand.clicked.connect(lambda: self._convert_from_expr(self.ed_td_phasor.text()))
        td_btns.addWidget(btn_td_conv)
        td_btns.addWidget(btn_td_argand)
        tt_lay.addLayout(td_btns)

        td_out = QFrame()
        td_out.setProperty("role", "display-lcd")
        tdo_lay = QVBoxLayout(td_out)
        self.lbl_td_latex = LatexLabel(self.ctx, font_size=15)
        self.lbl_td_details = QLabel("")
        self.lbl_td_details.setProperty("role", "mono")
        self.lbl_td_details.setWordWrap(True)
        tdo_lay.addWidget(self.lbl_td_latex)
        tdo_lay.addWidget(self.lbl_td_details)
        tt_lay.addWidget(td_out)
        tt_lay.addStretch()
        self.tabs.addTab(tab_time, "Phasor → Time Domain")

        left_lay.addWidget(self.tabs)
        splitter.addWidget(left_panel)

        self.argand_canvas = ArgandCanvas(self.ctx, self)
        splitter.addWidget(self.argand_canvas)
        splitter.setSizes([640, 520])
        outer.addWidget(splitter, stretch=1)

    def _connect_signals(self) -> None:
        self.ed_c_expr.returnPressed.connect(lambda: self._convert_from_expr(self.ed_c_expr.text()))
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.ctx.settings_changed.connect(self._on_settings_changed)
        self.ctx.insert_expression_requested.connect(self._on_external_insert)

    def _on_tab_changed(self, idx: int) -> None:
        if self.isVisible():
            disp = self._display()
            if disp is not None:
                disp.set_interactive(idx == 0)
                if idx == 0:
                    disp.focus_input()

    def _on_external_insert(self, token: str) -> None:
        if self.isVisible() and self.tabs.currentIndex() == 0:
            self._insert_token(token)

    def _update_shift_labels(self) -> None:
        s2 = self.btn_c_2nd.isChecked()
        for btn, mapping in self._shift_bindings:
            btn.setText(mapping[s2][0])

    def _insert_shift_token(self, btn: QPushButton) -> None:
        s2 = self.btn_c_2nd.isChecked()
        for b, mapping in self._shift_bindings:
            if b is btn:
                self._insert_token(mapping[s2][1])
                return

    def _insert_token(self, token: str) -> None:
        disp = self._display()
        if disp is not None:
            disp.insert_token(token, is_operator=(token in self._CHAIN_TOKENS))

    def _backspace(self) -> None:
        disp = self._display()
        if disp is not None:
            disp.backspace()

    def _all_clear(self) -> None:
        self.error_banner.clear_error()
        disp = self._display()
        if disp is not None:
            disp.all_clear()

    def _open_sto_menu(self, anchor: QPushButton) -> None:
        menu = QMenu(self)
        for vname in VARIABLE_NAMES:
            act = menu.addAction(f"Store → {vname}")
            act.triggered.connect(lambda checked=False, v=vname: self._store_to_var(v))
        menu.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))

    def _store_to_var(self, var_name: str) -> None:
        disp = self._display()
        val = disp.expr_input.text().strip() if (disp is not None and disp.is_composing()) else ""
        res = self.ctx.math_engine.set_variable(var_name, val if val else self.ctx.math_engine.ans)
        if not res.ok:
            self.error_banner.show_error(res.error_type or "Error", res.error_message)
            return
        self.error_banner.clear_error()
        res.extra["assigned_var"] = var_name
        self.ctx.variables_changed.emit()
        self.ctx.result_published.emit(res)

    def on_display_evaluate(self) -> None:
        self.evaluate_current()

    def on_display_text_edited(self, _text: str) -> None:
        self._preview_timer.start()

    def on_display_clear(self) -> None:
        self._all_clear()

    def _update_live_preview(self) -> None:
        disp = self._display()
        if disp is None or not disp.is_composing() or not self.isVisible() or self.tabs.currentIndex() != 0:
            return
        raw = disp.expr_input.text().strip()
        if not raw or len(raw) > 80:
            disp.show_live_answer("")
            return
        res = self.ctx.math_engine.evaluate_complex_phasor(raw, update_ans=False)
        if res.ok and res.extra.get("rectangular_str"):
            disp.show_live_answer(f"{res.extra['rectangular_str']}   |   {res.extra['polar_str']}")
        else:
            disp.show_live_answer("")

    def evaluate_current(self) -> None:
        disp = self._display()
        raw = disp.expression_text().strip() if disp is not None else ""
        if not raw:
            return
        res = self.ctx.math_engine.evaluate_complex_phasor(raw, update_ans=True)
        if not res.ok:
            self.error_banner.show_error(res.error_type or "Error", res.error_message)
            self.ctx.result_published.emit(res)
            return
        self.error_banner.clear_error()
        self._current_z = res.extra["complex_value"]
        self._complex_history.append(res)
        if len(self._complex_history) > 200:
            del self._complex_history[: len(self._complex_history) - 200]
        self._replay_idx = len(self._complex_history) - 1
        self._update_readouts(self._current_z)
        self.argand_canvas.plot_vectors([{"label": "Z", "value": self._current_z, "role": "result"}])
        self.ctx.variables_changed.emit()
        self.ctx.result_published.emit(res)

    def step_replay(self, direction: int) -> None:
        if not self._complex_history:
            return
        if self._replay_idx < 0:
            self._replay_idx = len(self._complex_history) - 1
        else:
            self._replay_idx = max(0, min(len(self._complex_history) - 1, self._replay_idx + direction))
        item = self._complex_history[self._replay_idx]
        disp = self._display()
        if disp is not None:
            disp.expr_input.setText(item.input_str)
        if "complex_value" in item.extra:
            self._current_z = item.extra["complex_value"]
            self._update_readouts(self._current_z)
            self.argand_canvas.plot_vectors([{"label": "Z", "value": self._current_z, "role": "result"}])
        self.ctx.result_published.emit(item)

    def perform_undo(self) -> None:
        if self.ctx.math_engine.undo():
            self.ctx.variables_changed.emit()
            if self._complex_history:
                self._complex_history.pop()
            if self._complex_history:
                last = self._complex_history[-1]
                self.ctx.result_published.emit(last)
            else:
                self.ctx.result_published.emit(
                    self.ctx.math_engine.describe("0", self.ctx.math_engine.ans)
                )

    def _on_settings_changed(self) -> None:
        u = self.ctx.settings.angle_unit.value
        im_sym = self.ctx.settings.imag_unit.value
        self.lbl_theta_unit.setText(f"∠ θ ({u}):")
        self.btn_imag_unit.setText(im_sym)
        self.btn_euler_shortcut.setText(f"e^({im_sym}·")
        self._update_readouts(self._current_z)

    def _convert_from_expr(self, expr_str: str) -> None:
        res = self.ctx.math_engine.evaluate_complex_phasor(expr_str)
        if not res.ok:
            self.error_banner.show_error(res.error_type or "Error", res.error_message)
            return
        self.error_banner.clear_error()
        self._current_z = res.extra["complex_value"]
        self._update_readouts(self._current_z)
        self.argand_canvas.plot_vectors([{"label": "Z", "value": self._current_z, "role": "result"}])
        self.ctx.result_published.emit(res)

    def _apply_rect(self) -> None:
        try:
            a = float(self.ctx.math_engine.parse_safe(self.ed_a.text() or "0").evalf())
            b = float(self.ctx.math_engine.parse_safe(self.ed_b.text() or "0").evalf())
            z = complex(a, b)
            self.error_banner.clear_error()
            self._current_z = z
            self._update_readouts(z)
            self.argand_canvas.plot_vectors([{"label": "Z", "value": z, "role": "result"}])
        except Exception as exc:
            self.error_banner.show_error("Syntax Error", str(exc))

    def _apply_polar(self) -> None:
        try:
            r = float(self.ctx.math_engine.parse_safe(self.ed_r.text() or "0").evalf())
            th = float(self.ctx.math_engine.parse_safe(self.ed_theta.text() or "0").evalf())
            if self.ctx.settings.angle_unit == AngleUnit.DEG:
                rad = math.radians(th)
            elif self.ctx.settings.angle_unit == AngleUnit.GRAD:
                rad = th * math.pi / 200.0
            else:
                rad = th
            z = complex(r * math.cos(rad), r * math.sin(rad))
            self.error_banner.clear_error()
            self._current_z = z
            self._update_readouts(z)
            self.argand_canvas.plot_vectors([{"label": "Z", "value": z, "role": "result"}])
        except Exception as exc:
            self.error_banner.show_error("Syntax Error", str(exc))

    def _apply_euler(self) -> None:
        try:
            r = float(self.ctx.math_engine.parse_safe(self.ed_er.text() or "0").evalf())
            rad = float(self.ctx.math_engine.parse_safe(self.ed_ephi.text() or "0").evalf())
            z = complex(r * math.cos(rad), r * math.sin(rad))
            self.error_banner.clear_error()
            self._current_z = z
            self._update_readouts(z)
            self.argand_canvas.plot_vectors([{"label": "Z", "value": z, "role": "result"}])
        except Exception as exc:
            self.error_banner.show_error("Syntax Error", str(exc))

    def _update_readouts(self, z: complex) -> None:
        rep = self.ctx.math_engine.complex_representations(z)
        im_s = self.ctx.settings.imag_unit.value
        self.lbl_rect_hdr.setText(f"Rectangular (a + {im_s}b)")
        self.lbl_euler_hdr.setText(f"Exponential (r · e^({im_s}θ_rad))")

        self.ed_a.setText(f"{rep['real']:.8g}")
        self.ed_b.setText(f"{rep['imag']:.8g}")
        self.ed_r.setText(f"{rep['magnitude']:.8g}")
        self.ed_theta.setText(f"{rep['angle_display']:.8g}")
        self.ed_er.setText(f"{rep['magnitude']:.8g}")
        self.ed_ephi.setText(f"{rep['angle_rad']:.8g}")

        self.lbl_out_rect.setText(f"Rectangular : {rep['rectangular_str']}")
        self.lbl_out_polar.setText(f"Polar/Phasor: {rep['polar_str']}")
        self.lbl_out_euler.setText(f"Exponential : {rep['euler_str']}")
        self.lbl_out_conj.setText(f"Conjugate z*: {rep['conjugate_str']}")
        self.lbl_calc_forms.setText(
            f"Rect: {rep['rectangular_str']}   |   Polar: {rep['polar_str']}\n"
            f"Euler: {rep['euler_str']}   |   z*: {rep['conjugate_str']}"
        )

    def _op_conjugate(self) -> None:
        z_conj = self._current_z.conjugate()
        old = self._current_z
        self._current_z = z_conj
        self._update_readouts(z_conj)
        self.argand_canvas.plot_vectors([
            {"label": "z", "value": old, "role": "operand1"},
            {"label": "z*", "value": z_conj, "role": "result"},
        ])

    def _op_modulus(self) -> None:
        self.lbl_out_conj.setText(f"|z| = {abs(self._current_z):.10g}")

    def _op_argument(self) -> None:
        rep = self.ctx.math_engine.complex_representations(self._current_z)
        self.lbl_out_conj.setText(f"arg(z) = {rep['angle_display']:.8g}{rep['angle_unit']}  ({rep['angle_rad']:.8g} rad)")

    def _op_reciprocal(self) -> None:
        if abs(self._current_z) < 1e-18:
            self.error_banner.show_error("Math Error", "Cannot compute 1/z for z = 0.")
            return
        self.error_banner.clear_error()
        old = self._current_z
        inv_z = 1.0 / old
        self._current_z = inv_z
        self._update_readouts(inv_z)
        self.argand_canvas.plot_vectors([
            {"label": "z", "value": old, "role": "operand1"},
            {"label": "1/z", "value": inv_z, "role": "result"},
        ])

    def _run_binary_op(self, op: str) -> None:
        res = self.ctx.math_engine.complex_binary_operation(self.ed_z1.text(), self.ed_z2.text(), op)
        if not res.ok:
            self.error_banner.show_error(res.error_type or "Error", res.error_message)
            return
        self.error_banner.clear_error()
        self.lbl_bin_latex.set_latex(res.extra["polar_latex"], res.extra["polar_str"])
        self.lbl_bin_forms.setText(
            f"Rectangular : {res.extra['rectangular_str']}\n"
            f"Polar/Phasor: {res.extra['polar_str']}\n"
            f"Exponential : {res.extra['euler_str']}\n"
            f"Conjugate   : {res.extra['conjugate_str']}"
        )
        self.argand_canvas.plot_vectors(res.extra["argand_vectors"])
        self.ctx.result_published.emit(res)

    def _compute_nth_roots(self) -> None:
        res = self.ctx.math_engine.complex_nth_roots(self.ed_root_z.text(), self.spin_root_n.value())
        if not res.ok:
            self.error_banner.show_error(res.error_type or "Error", res.error_message)
            return
        self.error_banner.clear_error()
        roots = res.extra["roots"]
        self.tbl_roots.setRowCount(len(roots))
        for idx, r in enumerate(roots):
            self.tbl_roots.setItem(idx, 0, QTableWidgetItem(f"k={r['k']}"))
            self.tbl_roots.setItem(idx, 1, QTableWidgetItem(r["rectangular_str"]))
            self.tbl_roots.setItem(idx, 2, QTableWidgetItem(r["polar_str"]))
            self.tbl_roots.setItem(idx, 3, QTableWidgetItem(r["euler_str"]))
        self.argand_canvas.plot_vectors(res.extra["argand_vectors"])
        self.ctx.result_published.emit(res)

    def _convert_time_domain(self) -> None:
        try:
            fval = float(self.ctx.math_engine.parse_safe(self.ed_td_freq.text() or "60").evalf())
        except Exception as exc:
            self.error_banner.show_error("Syntax Error", f"Invalid frequency: {exc}")
            return
        is_omega = self.combo_td_fkind.currentIndex() == 1
        sym = self.ed_td_sym.text().strip() or "v"
        td = self.ctx.math_engine.phasor_to_time_domain(
            self.ed_td_phasor.text(), fval, is_omega=is_omega, input_is_rms=self.chk_td_rms.isChecked(), symbol_name=sym,
        )
        if not td.get("ok"):
            self.error_banner.show_error("Phasor Error", td.get("error", "Invalid phasor."))
            return
        self.error_banner.clear_error()
        self.lbl_td_latex.set_latex(td["expression_latex"], td["expression_text"])
        self.lbl_td_details.setText(
            f"Peak Amp (A) : {td['amplitude_peak']:.6g}\n"
            f"RMS Value    : {td['amplitude_rms']:.6g}\n"
            f"Frequency f  : {td['freq_hz']:.6g} Hz\n"
            f"Angular ω    : {td['omega_rad_s']:.6g} rad/s\n"
            f"Period T     : {td['period_s']:.6g} s\n"
            f"Phase φ      : {td['phase_deg']:.4f}° ({td['phase_rad']:.5f} rad)"
        )
        self.argand_canvas.plot_time_waveform(td)