"""Mode 4: Electrical & Electronic Circuits Engineering Toolkit for PyClassWiz Pro.

Sub-tabs wired directly to core/circuit_engine.py (all inputs support SI prefixes p, n, u, m, k, M, G):
1. Ohm's Law & DC / AC Power (respects active DEG/RAD/GRAD setting)
2. Voltage Divider (Forward, Reverse R2 + E24, Loaded RL||R2) & Current Divider
3. Equivalent Networks (Series/Parallel R, L, C + Real/Complex Delta <-> Wye)
4. AC Reactance (Xc, Xl), RC/RL 1st-Order Filters & Series/Parallel RLC Resonance (+ impedance curve)
5. Decibel (dB), RF (dBm <-> W/Vrms at 50/75 Ohm), Visual 4/5-Band Color Code & SMD/EIA-96 Decoders
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.circuit_engine import COLOR_BY_NAME, RESISTOR_COLOR_BANDS, parse_eng_value
from core.math_engine import AngleUnit
from ui.theme import colors, current_theme, style_axes, style_legend
from ui.widgets import ErrorBanner

if TYPE_CHECKING:
    from ui.main_window import AppContext


class ResistorVisualWidget(QWidget):
    """Custom QPainter axial resistor preview rendering live 4-band or 5-band colors."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(74)
        self.setMaximumHeight(84)
        self._bands: list[str] = ["Yellow", "Violet", "Red", "Gold"]

    def set_bands(self, bands: list[str]) -> None:
        self._bands = list(bands)
        self.update()

    def paintEvent(self, _event: Any) -> None:
        c = colors(current_theme())
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cy = h // 2

        # Wire leads
        painter.setPen(QPen(QColor(c["label3"]), 4))
        painter.drawLine(14, cy, w - 14, cy)

        # Resistor body (tan for 4-band carbon film, steel-blue for 5-band metal film)
        bx = int(w * 0.16)
        bw = int(w * 0.68)
        bh = 44
        by = cy - bh // 2
        body_col = QColor("#E2C699") if len(self._bands) == 4 else QColor(c["blue"])
        painter.setPen(QPen(QColor(c["separator"]), 1.5))
        painter.setBrush(QBrush(body_col))
        painter.drawRoundedRect(bx, by, bw, bh, 12, 12)

        # Color bands
        n = len(self._bands)
        if n == 4:
            positions = [0.16, 0.34, 0.52, 0.80]
        else:
            positions = [0.14, 0.29, 0.44, 0.59, 0.82]

        band_w = max(10, int(bw * 0.075))
        for pos, name in zip(positions, self._bands):
            spec = COLOR_BY_NAME.get(name.lower())
            col = QColor(spec.hex_color) if spec else QColor(c["bg"])
            x_band = bx + int(bw * pos) - band_w // 2
            painter.setPen(QPen(QColor(c["separator"]), 0.8))
            painter.setBrush(QBrush(col))
            painter.drawRect(x_band, by + 1, band_w, bh - 2)


class CircuitsModeWidget(QWidget):
    """Mode 4: Electrical & Electronic Circuits Toolkit."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._last_rlc_sweep: tuple[Any, Any, float] | None = None
        self._build_ui()
        self._connect_signals()
        self._sync_angle_labels()
        # Run initial live examples so every tab looks active immediately
        self._solve_ac_power()
        self._solve_vdiv()
        self._solve_idiv()
        self._solve_equiv()
        self._solve_delta_to_wye()
        self._solve_reactance()
        self._solve_filter()
        self._solve_rlc()
        self._solve_rf()
        self._decode_resistor_bands()
        self._decode_smd()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 8, 12, 12)
        outer.setSpacing(8)

        self.error_banner = ErrorBanner(self)
        outer.addWidget(self.error_banner)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._wrap_scroll(self._build_ohms_ac_tab()), "Ohm's Law && AC Power")
        self.tabs.addTab(self._wrap_scroll(self._build_dividers_tab()), "Voltage && Current Dividers")
        self.tabs.addTab(self._wrap_scroll(self._build_networks_tab()), "Series/Parallel && Δ↔Y")
        self.tabs.addTab(self._wrap_scroll(self._build_ac_filters_rlc_tab()), "Reactance, Filters && RLC")
        self.tabs.addTab(self._wrap_scroll(self._build_db_rf_decoders_tab()), "dB / RF && Resistors")
        outer.addWidget(self.tabs, stretch=1)

    @staticmethod
    def _wrap_scroll(content: QWidget) -> QScrollArea:
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.Shape.NoFrame)
        sc.setWidget(content)
        return sc

    def _connect_signals(self) -> None:
        self.ctx.settings_changed.connect(self._sync_angle_labels)
        self.ctx.theme_changed.connect(self._redraw_rlc_plot)

    def _sync_angle_labels(self) -> None:
        u = self.ctx.settings.angle_unit.value
        self.lbl_ac_va.setText(f"∠θ_V ({u}):")
        self.lbl_ac_ia.setText(f"∠θ_I ({u}):")

    def _to_degrees(self, raw_angle: str) -> float:
        val = parse_eng_value(raw_angle)
        if self.ctx.settings.angle_unit == AngleUnit.RAD:
            return math.degrees(val)
        if self.ctx.settings.angle_unit == AngleUnit.GRAD:
            return val * 0.9
        return val

    # ==================================================================
    # Tab 1: Ohm's Law & DC / AC Power
    # ==================================================================
    def _build_ohms_ac_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setSpacing(12)

        # ---- Left Card: DC Ohm's Law & Power ----
        dc_card = QFrame()
        dc_card.setProperty("role", "card")
        dl = QVBoxLayout(dc_card)
        dl.setSpacing(10)

        lbl_dc = QLabel("Ohm's Law & DC Power")
        lbl_dc.setToolTip("Enter any 2 of V, I, R, P")
        lbl_dc.setProperty("role", "section-title")
        dl.addWidget(lbl_dc)

        dg = QGridLayout()
        self.ed_ohm_v = QLineEdit("12")
        self.ed_ohm_i = QLineEdit("")
        self.ed_ohm_r = QLineEdit("4.7k")
        self.ed_ohm_p = QLineEdit("")
        for ed, ph in [
            (self.ed_ohm_v, "e.g. 12, 5V, 3.3"),
            (self.ed_ohm_i, "e.g. 20m, 1.5A"),
            (self.ed_ohm_r, "e.g. 4.7k, 220Ω"),
            (self.ed_ohm_p, "e.g. 250mW, 5W"),
        ]:
            ed.setPlaceholderText(ph)
            ed.returnPressed.connect(self._solve_ohms_law)

        dg.addWidget(QLabel("Voltage V:"), 0, 0)
        dg.addWidget(self.ed_ohm_v, 0, 1)
        dg.addWidget(QLabel("Current I:"), 1, 0)
        dg.addWidget(self.ed_ohm_i, 1, 1)
        dg.addWidget(QLabel("Resistance R:"), 2, 0)
        dg.addWidget(self.ed_ohm_r, 2, 1)
        dg.addWidget(QLabel("Power P:"), 3, 0)
        dg.addWidget(self.ed_ohm_p, 3, 1)
        dl.addLayout(dg)

        dc_btns = QHBoxLayout()
        btn_solve_dc = QPushButton("Solve V, I, R, P")
        btn_solve_dc.setProperty("role", "primary")
        btn_solve_dc.clicked.connect(self._solve_ohms_law)
        btn_clr_dc = QPushButton("Clear")
        btn_clr_dc.setProperty("role", "pill")
        btn_clr_dc.clicked.connect(self._clear_ohms_law)
        dc_btns.addWidget(btn_solve_dc)
        dc_btns.addWidget(btn_clr_dc)
        dl.addLayout(dc_btns)

        self.lbl_ohm_out = QLabel("Enter any 2 parameters and click Solve.")
        self.lbl_ohm_out.setProperty("role", "mono")
        self.lbl_ohm_out.setWordWrap(True)
        self.lbl_ohm_out.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        out_frame = QFrame()
        out_frame.setProperty("role", "display-lcd")
        of_lay = QVBoxLayout(out_frame)
        of_lay.addWidget(self.lbl_ohm_out)
        dl.addWidget(out_frame)
        dl.addStretch()
        lay.addWidget(dc_card, 1)

        # ---- Right Card: AC Complex Power ----
        ac_card = QFrame()
        ac_card.setProperty("role", "card")
        al = QVBoxLayout(ac_card)
        al.setSpacing(10)

        lbl_ac = QLabel("AC Power & Power Factor (Phasor V, I)")
        lbl_ac.setProperty("role", "section-title")
        al.addWidget(lbl_ac)

        ag = QGridLayout()
        self.ed_ac_vm = QLineEdit("120")
        self.ed_ac_va = QLineEdit("0")
        self.ed_ac_im = QLineEdit("5")
        self.ed_ac_ia = QLineEdit("-30")
        self.chk_ac_peak = QCheckBox("Inputs are Peak amplitudes (divide by √2 for RMS)")

        self.lbl_ac_va = QLabel("∠θ_V (DEG):")
        self.lbl_ac_ia = QLabel("∠θ_I (DEG):")

        ag.addWidget(QLabel("|V| Magnitude:"), 0, 0)
        ag.addWidget(self.ed_ac_vm, 0, 1)
        ag.addWidget(self.lbl_ac_va, 0, 2)
        ag.addWidget(self.ed_ac_va, 0, 3)

        ag.addWidget(QLabel("|I| Magnitude:"), 1, 0)
        ag.addWidget(self.ed_ac_im, 1, 1)
        ag.addWidget(self.lbl_ac_ia, 1, 2)
        ag.addWidget(self.ed_ac_ia, 1, 3)

        ag.addWidget(self.chk_ac_peak, 2, 0, 1, 4)
        al.addLayout(ag)

        btn_solve_ac = QPushButton("Compute AC Power (S, P, Q, PF)")
        btn_solve_ac.setProperty("role", "primary")
        btn_solve_ac.clicked.connect(self._solve_ac_power)
        al.addWidget(btn_solve_ac)

        ac_out_frame = QFrame()
        ac_out_frame.setProperty("role", "display-lcd")
        aol = QVBoxLayout(ac_out_frame)
        self.lbl_ac_out = QLabel("")
        self.lbl_ac_out.setProperty("role", "mono")
        self.lbl_ac_out.setWordWrap(True)
        self.lbl_ac_out.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        aol.addWidget(self.lbl_ac_out)
        al.addWidget(ac_out_frame)
        al.addStretch()
        lay.addWidget(ac_card, 1)

        self._solve_ohms_law()
        return w

    def _clear_ohms_law(self) -> None:
        for ed in (self.ed_ohm_v, self.ed_ohm_i, self.ed_ohm_r, self.ed_ohm_p):
            ed.clear()
        self.lbl_ohm_out.setText("Cleared — enter any 2 of V, I, R, P.")
        self.error_banner.clear_error()

    def _solve_ohms_law(self) -> None:
        res = self.ctx.circuit_engine.solve_ohms_law(
            voltage=self.ed_ohm_v.text(),
            current=self.ed_ohm_i.text(),
            resistance=self.ed_ohm_r.text(),
            power=self.ed_ohm_p.text(),
        )
        if not res["ok"]:
            self.error_banner.show_error("Ohm's Law", res["error"])
            return
        self.error_banner.clear_error()
        self.lbl_ohm_out.setText(
            f"Voltage (V)    : {res['V_fmt']}\n"
            f"Current (I)    : {res['I_fmt']}\n"
            f"Resistance (R) : {res['R_fmt']}\n"
            f"Power (P)      : {res['P_fmt']}\n"
            f"Formulas       : {' ,  '.join(res['formulas'])}"
        )

    def _solve_ac_power(self) -> None:
        try:
            va_deg = self._to_degrees(self.ed_ac_va.text())
            ia_deg = self._to_degrees(self.ed_ac_ia.text())
        except Exception as exc:
            self.error_banner.show_error("AC Power", str(exc))
            return
        res = self.ctx.circuit_engine.solve_ac_power(
            self.ed_ac_vm.text(),
            va_deg,
            self.ed_ac_im.text(),
            ia_deg,
            values_are_peak=self.chk_ac_peak.isChecked(),
        )
        if not res["ok"]:
            self.error_banner.show_error("AC Power", res["error"])
            return
        self.error_banner.clear_error()
        self.lbl_ac_out.setText(
            f"Apparent Power |S| : {res['S_fmt']}\n"
            f"Active Power   P   : {res['P_fmt']}\n"
            f"Reactive Power Q   : {res['Q_fmt']}\n"
            f"Power Factor cos φ : {res['pf']:.5f}  ({res['pf_type']})\n"
            f"Phase Angle φ      : {res['phase_deg']:.3f}°\n"
            f"Load Impedance Z   : {res['Z_rect_fmt']}  ({res['Z_polar_fmt']})"
        )

    # ==================================================================
    # Tab 2: Voltage & Current Dividers
    # ==================================================================
    def _build_dividers_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setSpacing(12)

        # ---- Left Card: Voltage Divider (Forward / Reverse + Loaded) ----
        vd_card = QFrame()
        vd_card.setProperty("role", "card")
        vl = QVBoxLayout(vd_card)
        vl.setSpacing(8)

        lbl_vd = QLabel("Voltage Divider (Forward, Reverse R₂ & Loaded)")
        lbl_vd.setProperty("role", "section-title")
        vl.addWidget(lbl_vd)

        self.combo_vdiv_mode = QComboBox()
        self.combo_vdiv_mode.addItems(["Forward: Solve V_out from R₁, R₂", "Reverse: Solve R₂ for Target V_out"])
        self.combo_vdiv_mode.currentIndexChanged.connect(self._on_vdiv_mode_changed)
        vl.addWidget(self.combo_vdiv_mode)

        vg = QGridLayout()
        self.ed_vd_vin = QLineEdit("12")
        self.ed_vd_r1 = QLineEdit("10k")
        self.ed_vd_r2_or_vout = QLineEdit("4.7k")
        self.lbl_vd_r2_or_vout = QLabel("R₂:")
        self.chk_vd_loaded = QCheckBox("Loaded Voltage Divider (R_L ∥ R₂)")
        self.ed_vd_rl = QLineEdit("100k")
        self.ed_vd_rl.setEnabled(False)
        self.chk_vd_loaded.toggled.connect(self.ed_vd_rl.setEnabled)

        vg.addWidget(QLabel("Input V_in:"), 0, 0)
        vg.addWidget(self.ed_vd_vin, 0, 1)
        vg.addWidget(QLabel("Top R₁:"), 1, 0)
        vg.addWidget(self.ed_vd_r1, 1, 1)
        vg.addWidget(self.lbl_vd_r2_or_vout, 2, 0)
        vg.addWidget(self.ed_vd_r2_or_vout, 2, 1)
        vg.addWidget(self.chk_vd_loaded, 3, 0, 1, 2)
        vg.addWidget(QLabel("Load R_L:"), 4, 0)
        vg.addWidget(self.ed_vd_rl, 4, 1)
        vl.addLayout(vg)

        btn_vdiv = QPushButton("Calculate Voltage Divider")
        btn_vdiv.setProperty("role", "primary")
        btn_vdiv.clicked.connect(self._solve_vdiv)
        vl.addWidget(btn_vdiv)

        vd_out_box = QFrame()
        vd_out_box.setProperty("role", "display-lcd")
        vdol = QVBoxLayout(vd_out_box)
        self.lbl_vdiv_out = QLabel("")
        self.lbl_vdiv_out.setProperty("role", "mono")
        self.lbl_vdiv_out.setWordWrap(True)
        self.lbl_vdiv_out.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        vdol.addWidget(self.lbl_vdiv_out)
        vl.addWidget(vd_out_box)
        vl.addStretch()
        lay.addWidget(vd_card, 1)

        # ---- Right Card: Current Divider ----
        cd_card = QFrame()
        cd_card.setProperty("role", "card")
        cl = QVBoxLayout(cd_card)
        cl.setSpacing(8)

        lbl_cd = QLabel("Current Divider")
        lbl_cd.setProperty("role", "section-title")
        cl.addWidget(lbl_cd)

        cg = QHBoxLayout()
        self.ed_cd_iin = QLineEdit("100m")
        self.ed_cd_branches = QLineEdit("1k, 2.2k")
        self.ed_cd_branches.setPlaceholderText("Comma-separated branch resistors e.g. 1k, 2.2k, 4.7k")
        cg.addWidget(QLabel("I_in:"))
        cg.addWidget(self.ed_cd_iin, 1)
        cg.addWidget(QLabel("Resistors:"))
        cg.addWidget(self.ed_cd_branches, 2)
        cl.addLayout(cg)

        btn_cd = QPushButton("Calculate Branch Currents")
        btn_cd.setProperty("role", "primary")
        btn_cd.clicked.connect(self._solve_idiv)
        cl.addWidget(btn_cd)

        self.lbl_idiv_hdr = QLabel("")
        self.lbl_idiv_hdr.setProperty("role", "mono")
        cl.addWidget(self.lbl_idiv_hdr)

        self.tbl_idiv = QTableWidget(0, 5)
        self.tbl_idiv.setHorizontalHeaderLabels(["Branch", "R", "Current I", "Share %", "Power P"])
        self.tbl_idiv.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_idiv.setAlternatingRowColors(True)
        cl.addWidget(self.tbl_idiv, stretch=1)
        lay.addWidget(cd_card, 1)
        return w

    def _on_vdiv_mode_changed(self, idx: int) -> None:
        cur = self.ed_vd_r2_or_vout.text().strip()
        if idx == 0:
            self.lbl_vd_r2_or_vout.setText("Bottom R₂:")
            if cur in ("", "3.3"):
                self.ed_vd_r2_or_vout.setText("4.7k")
        else:
            self.lbl_vd_r2_or_vout.setText("Target V_out:")
            if cur in ("", "4.7k"):
                self.ed_vd_r2_or_vout.setText("3.3")

    def _solve_vdiv(self) -> None:
        rl = self.ed_vd_rl.text() if self.chk_vd_loaded.isChecked() else None
        if self.combo_vdiv_mode.currentIndex() == 0:
            res = self.ctx.circuit_engine.voltage_divider_forward(
                self.ed_vd_vin.text(), self.ed_vd_r1.text(), self.ed_vd_r2_or_vout.text(), rl
            )
            if not res["ok"]:
                self.error_banner.show_error("Voltage Divider", res["error"])
                return
            self.error_banner.clear_error()
            txt = (
                f"Output V_out   : {res['V_out_fmt']}\n"
                f"Total Current  : {res['I_total_fmt']}\n"
                f"Power in R₁    : {res['P_R1_fmt']}\n"
                f"Power in R₂    : {res['P_R2_fmt']}"
            )
            if res["loaded"]:
                txt += (
                    f"\nLoad Current   : {res['I_load_fmt']}"
                    f"\nPower in R_L   : {res['P_RL_fmt']}"
                    f"\nLoading Drop   : {res['loading_error_pct']:+.2f}% vs unloaded"
                )
            self.lbl_vdiv_out.setText(txt)
        else:
            res = self.ctx.circuit_engine.voltage_divider_reverse_r2(
                self.ed_vd_vin.text(), self.ed_vd_r2_or_vout.text(), self.ed_vd_r1.text(), rl
            )
            if not res["ok"]:
                self.error_banner.show_error("Reverse Voltage Divider", res["error"])
                return
            self.error_banner.clear_error()
            self.lbl_vdiv_out.setText(
                f"Exact R₂ Needed    : {res['R2_exact_fmt']}\n"
                f"Nearest E24 Value  : {res['R2_e24_fmt']}\n"
                f"Actual V_out (E24) : {res['V_out_with_e24_fmt']}"
            )

    def _solve_idiv(self) -> None:
        parts = [p.strip() for p in self.ed_cd_branches.text().split(",") if p.strip()]
        res = self.ctx.circuit_engine.current_divider(self.ed_cd_iin.text(), parts)
        if not res["ok"]:
            self.error_banner.show_error("Current Divider", res["error"])
            return
        self.error_banner.clear_error()
        self.lbl_idiv_hdr.setText(f"Equivalent R_eq = {res['R_eq_fmt']}    |    Bus Voltage V = {res['V_bus_fmt']}")
        branches = res["branches"]
        self.tbl_idiv.setRowCount(len(branches))
        for r_idx, br in enumerate(branches):
            vals = [br["branch"], br["R_fmt"], br["I_fmt"], f"{br['share_pct']:.2f}%", br["P_fmt"]]
            for c_idx, v in enumerate(vals):
                item = QTableWidgetItem(v)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tbl_idiv.setItem(r_idx, c_idx, item)

    # ==================================================================
    # Tab 3: Equivalent Networks (Series/Parallel R, L, C + Delta <-> Wye)
    # ==================================================================
    def _build_networks_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setSpacing(12)

        # ---- Left Card: Series & Parallel R / L / C ----
        sp_card = QFrame()
        sp_card.setProperty("role", "card")
        sl = QVBoxLayout(sp_card)
        sl.setSpacing(8)

        lbl_sp = QLabel("Series & Parallel Equivalent (R, L, C)")
        lbl_sp.setProperty("role", "section-title")
        sl.addWidget(lbl_sp)

        type_row = QHBoxLayout()
        self.combo_eq_type = QComboBox()
        self.combo_eq_type.addItems(["Resistors (R — Ω)", "Inductors (L — H)", "Capacitors (C — F)"])
        self.combo_eq_type.currentIndexChanged.connect(self._on_eq_type_changed)
        type_row.addWidget(QLabel("Component:"))
        type_row.addWidget(self.combo_eq_type, 1)
        sl.addLayout(type_row)

        self.tbl_eq = QTableWidget(3, 1)
        self.tbl_eq.setHorizontalHeaderLabels(["Component Value (SI prefix supported)"])
        self.tbl_eq.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for idx, val in enumerate(("1k", "2.2k", "4.7k")):
            self.tbl_eq.setItem(idx, 0, QTableWidgetItem(val))
        sl.addWidget(self.tbl_eq, stretch=1)

        btn_row = QHBoxLayout()
        btn_add = QPushButton("+ Add")
        btn_add.setProperty("role", "pill")
        btn_add.clicked.connect(lambda: self.tbl_eq.insertRow(self.tbl_eq.rowCount()))
        btn_rem = QPushButton("− Remove")
        btn_rem.setProperty("role", "pill")
        btn_rem.clicked.connect(lambda: self.tbl_eq.rowCount() > 1 and self.tbl_eq.removeRow(self.tbl_eq.rowCount() - 1))
        btn_calc_eq = QPushButton("Compute Equivalent")
        btn_calc_eq.setProperty("role", "primary")
        btn_calc_eq.clicked.connect(self._solve_equiv)
        btn_row.addWidget(btn_add)
        btn_row.addWidget(btn_rem)
        btn_row.addStretch()
        btn_row.addWidget(btn_calc_eq)
        sl.addLayout(btn_row)

        eq_out = QFrame()
        eq_out.setProperty("role", "display-lcd")
        eol = QVBoxLayout(eq_out)
        self.lbl_eq_out = QLabel("")
        self.lbl_eq_out.setProperty("role", "mono")
        eol.addWidget(self.lbl_eq_out)
        sl.addWidget(eq_out)
        lay.addWidget(sp_card, 1)

        # ---- Right Card: Delta-Wye (Δ <-> Y) Converter ----
        dy_card = QFrame()
        dy_card.setProperty("role", "card")
        dyl = QVBoxLayout(dy_card)
        dyl.setSpacing(10)

        lbl_dy = QLabel("Delta ↔ Wye (Δ ↔ Y) Real or Complex Impedance")
        lbl_dy.setProperty("role", "section-title")
        dyl.addWidget(lbl_dy)

        lbl_hint = QLabel("Accepts resistors (e.g. 100, 4.7k) or complex impedances (e.g. 100+j50, 200∠30)")
        lbl_hint.setProperty("role", "subtitle")
        lbl_hint.setWordWrap(True)
        dyl.addWidget(lbl_hint)

        dyg = QGridLayout()
        self.ed_za = QLineEdit("100")
        self.ed_zb = QLineEdit("200")
        self.ed_zc = QLineEdit("300")
        self.ed_z1 = QLineEdit("")
        self.ed_z2 = QLineEdit("")
        self.ed_z3 = QLineEdit("")

        dyg.addWidget(QLabel("Delta (Δ) Branches"), 0, 0, 1, 2)
        dyg.addWidget(QLabel("Wye (Y) Branches"), 0, 2, 1, 2)
        dyg.addWidget(QLabel("Za:"), 1, 0)
        dyg.addWidget(self.ed_za, 1, 1)
        dyg.addWidget(QLabel("Z1:"), 1, 2)
        dyg.addWidget(self.ed_z1, 1, 3)
        dyg.addWidget(QLabel("Zb:"), 2, 0)
        dyg.addWidget(self.ed_zb, 2, 1)
        dyg.addWidget(QLabel("Z2:"), 2, 2)
        dyg.addWidget(self.ed_z2, 2, 3)
        dyg.addWidget(QLabel("Zc:"), 3, 0)
        dyg.addWidget(self.ed_zc, 3, 1)
        dyg.addWidget(QLabel("Z3:"), 3, 2)
        dyg.addWidget(self.ed_z3, 3, 3)
        dyl.addLayout(dyg)

        dy_btns = QHBoxLayout()
        btn_d2y = QPushButton("Convert  Δ → Y")
        btn_d2y.setProperty("role", "primary")
        btn_d2y.clicked.connect(self._solve_delta_to_wye)
        btn_y2d = QPushButton("Convert  Y → Δ")
        btn_y2d.setProperty("role", "accent-green")
        btn_y2d.clicked.connect(self._solve_wye_to_delta)
        dy_btns.addWidget(btn_d2y)
        dy_btns.addWidget(btn_y2d)
        dyl.addLayout(dy_btns)

        dy_out = QFrame()
        dy_out.setProperty("role", "display-lcd")
        dyol = QVBoxLayout(dy_out)
        self.lbl_dy_out = QLabel("")
        self.lbl_dy_out.setProperty("role", "mono")
        self.lbl_dy_out.setWordWrap(True)
        dyol.addWidget(self.lbl_dy_out)
        dyl.addWidget(dy_out)
        dyl.addStretch()
        lay.addWidget(dy_card, 1)
        return w

    def _on_eq_type_changed(self, idx: int) -> None:
        samples = [("1k", "2.2k", "4.7k"), ("10m", "22m", "47m"), ("100n", "220n", "470n")][idx]
        self.tbl_eq.setRowCount(len(samples))
        for r, val in enumerate(samples):
            self.tbl_eq.setItem(r, 0, QTableWidgetItem(val))
        self._solve_equiv()

    def _solve_equiv(self) -> None:
        ctype = ("R", "L", "C")[self.combo_eq_type.currentIndex()]
        vals = []
        for r in range(self.tbl_eq.rowCount()):
            it = self.tbl_eq.item(r, 0)
            if it and it.text().strip():
                vals.append(it.text().strip())
        res = self.ctx.circuit_engine.combine_components(ctype, vals)
        if not res["ok"]:
            self.error_banner.show_error("Equivalent Network", res["error"])
            return
        self.error_banner.clear_error()
        self.lbl_eq_out.setText(
            f"Series Equivalent   ({res['count']}× {ctype}): {res['series_fmt']}\n"
            f"Parallel Equivalent ({res['count']}× {ctype}): {res['parallel_fmt']}"
        )

    def _solve_delta_to_wye(self) -> None:
        res = self.ctx.circuit_engine.delta_to_wye(self.ed_za.text(), self.ed_zb.text(), self.ed_zc.text())
        if not res["ok"]:
            self.error_banner.show_error("Delta → Wye", res["error"])
            return
        self.error_banner.clear_error()
        self.ed_z1.setText(res["Z1_fmt"].replace(" Ω", ""))
        self.ed_z2.setText(res["Z2_fmt"].replace(" Ω", ""))
        self.ed_z3.setText(res["Z3_fmt"].replace(" Ω", ""))
        self.lbl_dy_out.setText(f"Δ → Y Result:\nZ1 = {res['Z1_fmt']}\nZ2 = {res['Z2_fmt']}\nZ3 = {res['Z3_fmt']}")

    def _solve_wye_to_delta(self) -> None:
        res = self.ctx.circuit_engine.wye_to_delta(self.ed_z1.text(), self.ed_z2.text(), self.ed_z3.text())
        if not res["ok"]:
            self.error_banner.show_error("Wye → Delta", res["error"])
            return
        self.error_banner.clear_error()
        self.ed_za.setText(res["Za_fmt"].replace(" Ω", ""))
        self.ed_zb.setText(res["Zb_fmt"].replace(" Ω", ""))
        self.ed_zc.setText(res["Zc_fmt"].replace(" Ω", ""))
        self.lbl_dy_out.setText(f"Y → Δ Result:\nZa = {res['Za_fmt']}\nZb = {res['Zb_fmt']}\nZc = {res['Zc_fmt']}")

    # ==================================================================
    # Tab 4: AC Reactance, RC/RL Filters & Series/Parallel RLC Resonance
    # ==================================================================
    def _build_ac_filters_rlc_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(10)

        top_row = QHBoxLayout()
        top_row.setSpacing(10)

        # ---- Reactance Card ----
        x_card = QFrame()
        x_card.setProperty("role", "card")
        xl = QVBoxLayout(x_card)
        xl.addWidget(QLabel("AC Reactance (X_C & X_L)"))
        xg = QGridLayout()
        self.ed_xf = QLineEdit("1k")
        self.ed_xc = QLineEdit("100n")
        self.ed_xl = QLineEdit("10m")
        xg.addWidget(QLabel("Frequency f:"), 0, 0)
        xg.addWidget(self.ed_xf, 0, 1)
        xg.addWidget(QLabel("Capacitance C:"), 1, 0)
        xg.addWidget(self.ed_xc, 1, 1)
        xg.addWidget(QLabel("Inductance L:"), 2, 0)
        xg.addWidget(self.ed_xl, 2, 1)
        xl.addLayout(xg)
        btn_x = QPushButton("Compute Xc && Xl")
        btn_x.setProperty("role", "primary")
        btn_x.clicked.connect(self._solve_reactance)
        xl.addWidget(btn_x)
        self.lbl_x_out = QLabel("")
        self.lbl_x_out.setProperty("role", "mono")
        xl.addWidget(self.lbl_x_out)
        top_row.addWidget(x_card, 1)

        # ---- RC/RL Filter Card ----
        f_card = QFrame()
        f_card.setProperty("role", "card")
        fl = QVBoxLayout(f_card)
        fl.addWidget(QLabel("1st-Order RC / RL Filter (τ & -3dB Cutoff f_c)"))
        fg = QGridLayout()
        self.combo_flt_fam = QComboBox()
        self.combo_flt_fam.addItems(["RC", "RL"])
        self.combo_flt_type = QComboBox()
        self.combo_flt_type.addItems(["LPF", "HPF"])
        self.ed_flt_r = QLineEdit("10k")
        self.ed_flt_x = QLineEdit("10n")
        self.ed_flt_tf = QLineEdit("1k")
        self.lbl_flt_x = QLabel("C (or L):")
        fg.addWidget(QLabel("Family / Type:"), 0, 0)
        hl_ft = QHBoxLayout()
        hl_ft.addWidget(self.combo_flt_fam)
        hl_ft.addWidget(self.combo_flt_type)
        fg.addLayout(hl_ft, 0, 1)
        fg.addWidget(QLabel("Resistance R:"), 1, 0)
        fg.addWidget(self.ed_flt_r, 1, 1)
        fg.addWidget(self.lbl_flt_x, 2, 0)
        fg.addWidget(self.ed_flt_x, 2, 1)
        fg.addWidget(QLabel("Test Freq f (opt):"), 3, 0)
        fg.addWidget(self.ed_flt_tf, 3, 1)
        fl.addLayout(fg)
        btn_flt = QPushButton("Analyze Filter")
        btn_flt.setProperty("role", "primary")
        btn_flt.clicked.connect(self._solve_filter)
        fl.addWidget(btn_flt)
        self.lbl_flt_out = QLabel("")
        self.lbl_flt_out.setProperty("role", "mono")
        fl.addWidget(self.lbl_flt_out)
        top_row.addWidget(f_card, 1)
        lay.addLayout(top_row)

        # ---- RLC Resonance Card + Impedance Sweep Plot ----
        rlc_card = QFrame()
        rlc_card.setProperty("role", "card")
        rlc_lay = QHBoxLayout(rlc_card)
        rlc_lay.setSpacing(12)

        rlc_left = QVBoxLayout()
        rlc_left.addWidget(QLabel("Series / Parallel RLC Resonance & Impedance"))
        rg = QGridLayout()
        self.combo_rlc_topo = QComboBox()
        self.combo_rlc_topo.addItems(["Series RLC", "Parallel RLC"])
        self.ed_rlc_r = QLineEdit("100")
        self.ed_rlc_l = QLineEdit("10m")
        self.ed_rlc_c = QLineEdit("100n")
        self.ed_rlc_f = QLineEdit("")
        self.ed_rlc_f.setPlaceholderText("Blank = evaluate at f₀")
        rg.addWidget(QLabel("Topology:"), 0, 0)
        rg.addWidget(self.combo_rlc_topo, 0, 1)
        rg.addWidget(QLabel("R:"), 1, 0)
        rg.addWidget(self.ed_rlc_r, 1, 1)
        rg.addWidget(QLabel("L:"), 2, 0)
        rg.addWidget(self.ed_rlc_l, 2, 1)
        rg.addWidget(QLabel("C:"), 3, 0)
        rg.addWidget(self.ed_rlc_c, 3, 1)
        rg.addWidget(QLabel("Test Freq f:"), 4, 0)
        rg.addWidget(self.ed_rlc_f, 4, 1)
        rlc_left.addLayout(rg)

        btn_rlc = QPushButton("Solve RLC Resonance")
        btn_rlc.setProperty("role", "primary")
        btn_rlc.clicked.connect(self._solve_rlc)
        rlc_left.addWidget(btn_rlc)

        self.lbl_rlc_out = QLabel("")
        self.lbl_rlc_out.setProperty("role", "mono")
        self.lbl_rlc_out.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        rlc_left.addWidget(self.lbl_rlc_out)
        rlc_lay.addLayout(rlc_left, 1)

        self.rlc_fig = Figure(figsize=(4.5, 2.8), dpi=96)
        self.rlc_canvas = FigureCanvasQTAgg(self.rlc_fig)
        self.rlc_canvas.setMinimumHeight(230)
        rlc_lay.addWidget(self.rlc_canvas, 1)

        lay.addWidget(rlc_card)
        return w

    def _solve_reactance(self) -> None:
        res = self.ctx.circuit_engine.reactance_calculator(
            self.ed_xf.text(), self.ed_xc.text(), self.ed_xl.text()
        )
        if not res["ok"]:
            self.error_banner.show_error("Reactance", res["error"])
            return
        self.error_banner.clear_error()
        lines = [f"ω = 2πf : {res['omega_fmt']}"]
        if "Xc_fmt" in res:
            lines.append(f"X_C     : {res['Xc_fmt']}  (Z_C = {res['Zc_fmt']})")
        if "Xl_fmt" in res:
            lines.append(f"X_L     : {res['Xl_fmt']}  (Z_L = {res['Zl_fmt']})")
        self.lbl_x_out.setText("\n".join(lines))

    def _solve_filter(self) -> None:
        res = self.ctx.circuit_engine.rc_rl_filter(
            self.combo_flt_fam.currentText(),
            self.combo_flt_type.currentText(),
            self.ed_flt_r.text(),
            self.ed_flt_x.text(),
            self.ed_flt_tf.text(),
        )
        if not res["ok"]:
            self.error_banner.show_error("Filter", res["error"])
            return
        self.error_banner.clear_error()
        txt = (
            f"Time Const τ : {res['tau_fmt']}  (5τ = {res['t_5tau_fmt']})\n"
            f"-3dB Cutoff  : {res['fc_fmt']}"
        )
        if "H_db" in res:
            txt += f"\nAt test f    : |H| = {res['H_mag']:.4f} ({res['H_db']:+.2f} dB), ∠ = {res['H_phase_deg']:+.2f}°"
        self.lbl_flt_out.setText(txt)

    def _solve_rlc(self) -> None:
        topo = "series" if self.combo_rlc_topo.currentIndex() == 0 else "parallel"
        res = self.ctx.circuit_engine.rlc_resonance(
            topo, self.ed_rlc_r.text(), self.ed_rlc_l.text(), self.ed_rlc_c.text(), self.ed_rlc_f.text()
        )
        if not res["ok"]:
            self.error_banner.show_error("RLC Resonance", res["error"])
            return
        self.error_banner.clear_error()
        self.lbl_rlc_out.setText(
            f"Resonant f₀  : {res['f0_fmt']}  (ω₀ = {res['omega0_fmt']})\n"
            f"Quality Q    : {res['Q']:.4f}    |    BW = {res['BW_fmt']}\n"
            f"-3dB Edges   : f_L = {res['f_low_fmt']} ,  f_H = {res['f_high_fmt']}\n"
            f"Damping ζ    : {res['zeta']:.4f}  — {res['damping']}\n"
            f"Z(f)         : {res['Z_mag_fmt']} ∠ {res['Z_phase_deg']:+.2f}°  ({res['Z_rect_fmt']})"
        )
        self._last_rlc_sweep = (res["sweep_freq"], res["sweep_z_mag"], res["f0"])
        self._redraw_rlc_plot()

    def _redraw_rlc_plot(self, *_args: Any) -> None:
        if self._last_rlc_sweep is None:
            return
        freqs, zmag, f0 = self._last_rlc_sweep
        self.rlc_fig.clear()
        ax = self.rlc_fig.add_subplot(111)
        m = style_axes(self.rlc_fig, ax, self.ctx.theme)
        ax.semilogx(freqs, zmag, color=m["teal"], linewidth=2.0)
        ax.axvline(f0, color=m["orange"], linestyle="--", linewidth=1.2, label="f₀")
        ax.grid(True, which="both", linestyle="-", linewidth=0.5, alpha=0.55, color=m["grid"])
        ax.set_xlabel("Frequency (Hz)", fontsize=8.5)
        ax.set_ylabel("|Z(f)| (Ω)", fontsize=8.5)
        ax.set_title("RLC Impedance Magnitude vs. Frequency", fontsize=9.5, fontweight="bold")
        style_legend(ax, self.ctx.theme, fontsize=8)
        self.rlc_fig.tight_layout()
        self.rlc_canvas.draw()

    # ==================================================================
    # Tab 5: Decibels, RF Utilities & Resistor/SMD Decoders
    # ==================================================================
    def _build_db_rf_decoders_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setSpacing(12)

        # ---- Left Column: dB & RF ----
        left_col = QVBoxLayout()
        left_col.setSpacing(10)

        db_card = QFrame()
        db_card.setProperty("role", "card")
        dbl = QVBoxLayout(db_card)
        dbl.addWidget(QLabel("Decibel (dB) Ratio Converter"))
        dbg = QGridLayout()
        self.combo_db_kind = QComboBox()
        self.combo_db_kind.addItems(["Voltage / Current (20·log₁₀)", "Power (10·log₁₀)"])
        self.ed_db_ratio = QLineEdit("10")
        self.ed_db_val = QLineEdit("20")
        btn_r2db = QPushButton("Ratio → dB")
        btn_r2db.setProperty("role", "primary")
        btn_r2db.clicked.connect(self._calc_ratio_to_db)
        btn_db2r = QPushButton("dB → Ratio")
        btn_db2r.clicked.connect(self._calc_db_to_ratio)

        dbg.addWidget(self.combo_db_kind, 0, 0, 1, 3)
        dbg.addWidget(QLabel("Linear Ratio:"), 1, 0)
        dbg.addWidget(self.ed_db_ratio, 1, 1)
        dbg.addWidget(btn_r2db, 1, 2)
        dbg.addWidget(QLabel("Decibels (dB):"), 2, 0)
        dbg.addWidget(self.ed_db_val, 2, 1)
        dbg.addWidget(btn_db2r, 2, 2)
        dbl.addLayout(dbg)
        self.lbl_db_out = QLabel("20·log₁₀(10) = 20.000 dB")
        self.lbl_db_out.setProperty("role", "mono")
        dbl.addWidget(self.lbl_db_out)
        left_col.addWidget(db_card)

        rf_card = QFrame()
        rf_card.setProperty("role", "card")
        rfl = QVBoxLayout(rf_card)
        rfl.addWidget(QLabel("RF Power & Voltage (dBm ↔ W ↔ V_rms ↔ dBµV)"))
        rfg = QGridLayout()
        self.ed_rf_val = QLineEdit("0")
        self.combo_rf_unit = QComboBox()
        self.combo_rf_unit.addItems(["dBm", "Watts", "Vrms", "dBuV"])
        self.combo_rf_z0 = QComboBox()
        self.combo_rf_z0.addItems(["50 Ω", "75 Ω", "600 Ω"])
        btn_rf = QPushButton("Convert RF Units")
        btn_rf.setProperty("role", "primary")
        btn_rf.clicked.connect(self._solve_rf)

        rfg.addWidget(QLabel("Input Value:"), 0, 0)
        rfg.addWidget(self.ed_rf_val, 0, 1)
        rfg.addWidget(self.combo_rf_unit, 0, 2)
        rfg.addWidget(QLabel("Reference Z₀:"), 1, 0)
        rfg.addWidget(self.combo_rf_z0, 1, 1)
        rfg.addWidget(btn_rf, 1, 2)
        rfl.addLayout(rfg)

        rf_out_box = QFrame()
        rf_out_box.setProperty("role", "display-lcd")
        rfol = QVBoxLayout(rf_out_box)
        self.lbl_rf_out = QLabel("")
        self.lbl_rf_out.setProperty("role", "mono")
        self.lbl_rf_out.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        rfol.addWidget(self.lbl_rf_out)
        rfl.addWidget(rf_out_box)
        left_col.addWidget(rf_card)
        left_col.addStretch()
        lay.addLayout(left_col, 1)

        # ---- Right Column: 4/5-Band Color Code + SMD Decoder ----
        right_col = QVBoxLayout()
        right_col.setSpacing(10)

        col_card = QFrame()
        col_card.setProperty("role", "card")
        cl = QVBoxLayout(col_card)
        hdr_c = QHBoxLayout()
        hdr_c.addWidget(QLabel("Resistor Color Code Decoder (4-Band / 5-Band)"))
        self.band_mode_group = QButtonGroup(self)
        self.btn_4band = QPushButton("4-Band")
        self.btn_4band.setCheckable(True)
        self.btn_4band.setChecked(True)
        self.btn_4band.setProperty("role", "pill")
        self.btn_5band = QPushButton("5-Band")
        self.btn_5band.setCheckable(True)
        self.btn_5band.setProperty("role", "pill")
        self.band_mode_group.addButton(self.btn_4band)
        self.band_mode_group.addButton(self.btn_5band)
        self.btn_4band.clicked.connect(lambda: self._set_band_count(4))
        self.btn_5band.clicked.connect(lambda: self._set_band_count(5))
        hdr_c.addStretch()
        hdr_c.addWidget(self.btn_4band)
        hdr_c.addWidget(self.btn_5band)
        cl.addLayout(hdr_c)

        self.resistor_visual = ResistorVisualWidget(self)
        cl.addWidget(self.resistor_visual)

        digit_colors = [c.name for c in RESISTOR_COLOR_BANDS if c.digit is not None]
        mult_colors = [c.name for c in RESISTOR_COLOR_BANDS if c.multiplier is not None]
        tol_colors = [c.name for c in RESISTOR_COLOR_BANDS if c.tolerance is not None]

        band_row = QHBoxLayout()
        self.cb_b1 = QComboBox()
        self.cb_b1.addItems(digit_colors)
        self.cb_b1.setCurrentText("Yellow")
        self.cb_b2 = QComboBox()
        self.cb_b2.addItems(digit_colors)
        self.cb_b2.setCurrentText("Violet")
        self.cb_b3 = QComboBox()
        self.cb_b3.addItems(digit_colors)
        self.cb_b3.setCurrentText("Black")
        self.cb_b3.hide()
        self.cb_mult = QComboBox()
        self.cb_mult.addItems(mult_colors)
        self.cb_mult.setCurrentText("Red")
        self.cb_tol = QComboBox()
        self.cb_tol.addItems(tol_colors)
        self.cb_tol.setCurrentText("Gold")

        for cb in (self.cb_b1, self.cb_b2, self.cb_b3, self.cb_mult, self.cb_tol):
            cb.currentTextChanged.connect(self._decode_resistor_bands)
            band_row.addWidget(cb)
        cl.addLayout(band_row)

        self.lbl_band_out = QLabel("")
        self.lbl_band_out.setProperty("role", "mono")
        cl.addWidget(self.lbl_band_out)

        # Reverse value -> color encoder
        rev_row = QHBoxLayout()
        self.ed_rev_ohm = QLineEdit("4.7k")
        btn_rev_enc = QPushButton("Encode Ω → Colors")
        btn_rev_enc.setProperty("role", "pill")
        btn_rev_enc.clicked.connect(self._encode_resistor_bands)
        rev_row.addWidget(QLabel("Reverse Value:"))
        rev_row.addWidget(self.ed_rev_ohm, 1)
        rev_row.addWidget(btn_rev_enc)
        cl.addLayout(rev_row)
        right_col.addWidget(col_card)

        # SMD Resistor Decoder
        smd_card = QFrame()
        smd_card.setProperty("role", "card")
        smdl = QVBoxLayout(smd_card)
        smdl.addWidget(QLabel("SMD Resistor Code Decoder (3-Digit, 4-Digit, R-Code, EIA-96)"))
        smd_in = QHBoxLayout()
        self.ed_smd = QLineEdit("472")
        self.ed_smd.setPlaceholderText("e.g. 472, 4701, 4R7, R22, 01C")
        self.ed_smd.returnPressed.connect(self._decode_smd)
        btn_smd = QPushButton("Decode SMD")
        btn_smd.setProperty("role", "primary")
        btn_smd.clicked.connect(self._decode_smd)
        smd_in.addWidget(self.ed_smd, 1)
        smd_in.addWidget(btn_smd)
        smdl.addLayout(smd_in)

        ex_row = QHBoxLayout()
        ex_row.addWidget(QLabel("Examples:"))
        for sample in ("472", "4701", "4R7", "R22", "01C", "000"):
            b = QPushButton(sample)
            b.setProperty("role", "pill")
            b.clicked.connect(lambda checked=False, s=sample: (self.ed_smd.setText(s), self._decode_smd()))
            ex_row.addWidget(b)
        ex_row.addStretch()
        smdl.addLayout(ex_row)

        self.lbl_smd_out = QLabel("")
        self.lbl_smd_out.setProperty("role", "mono")
        smdl.addWidget(self.lbl_smd_out)
        right_col.addWidget(smd_card)
        right_col.addStretch()
        lay.addLayout(right_col, 1)
        return w

    def _calc_ratio_to_db(self) -> None:
        is_p = self.combo_db_kind.currentIndex() == 1
        res = self.ctx.circuit_engine.ratio_to_db(self.ed_db_ratio.text(), is_power=is_p)
        if not res["ok"]:
            self.error_banner.show_error("Decibel", res["error"])
            return
        self.error_banner.clear_error()
        self.ed_db_val.setText(f"{res['db']:.6g}")
        self.lbl_db_out.setText(f"{res['formula']} = {res['db']:.4f} dB")

    def _calc_db_to_ratio(self) -> None:
        is_p = self.combo_db_kind.currentIndex() == 1
        res = self.ctx.circuit_engine.db_to_ratio(self.ed_db_val.text(), is_power=is_p)
        if not res["ok"]:
            self.error_banner.show_error("Decibel", res["error"])
            return
        self.error_banner.clear_error()
        self.ed_db_ratio.setText(f"{res['ratio']:.6g}")
        self.lbl_db_out.setText(f"{res['formula']} = {res['ratio']:.6g}×")

    def _solve_rf(self) -> None:
        z0 = (50.0, 75.0, 600.0)[self.combo_rf_z0.currentIndex()]
        res = self.ctx.circuit_engine.rf_convert(
            self.ed_rf_val.text(), self.combo_rf_unit.currentText(), z0=z0
        )
        if not res["ok"]:
            self.error_banner.show_error("RF Converter", res["error"])
            return
        self.error_banner.clear_error()
        self.lbl_rf_out.setText(
            f"Power (dBm) : {res['dBm']:+.3f} dBm\n"
            f"Power (W)   : {res['Watts_fmt']}\n"
            f"V_rms       : {res['Vrms_fmt']}   (at Z₀ = {int(z0)} Ω)\n"
            f"V_peak      : {res['Vpeak_fmt']}   |   V_pp = {res['Vpp_fmt']}\n"
            f"dBµV        : {res['dBuV']:+.2f} dBµV"
        )

    def _set_band_count(self, count: int) -> None:
        self.cb_b3.setVisible(count == 5)
        self._decode_resistor_bands()

    def _decode_resistor_bands(self) -> None:
        if self.btn_5band.isChecked():
            bands = [
                self.cb_b1.currentText(),
                self.cb_b2.currentText(),
                self.cb_b3.currentText(),
                self.cb_mult.currentText(),
                self.cb_tol.currentText(),
            ]
        else:
            bands = [
                self.cb_b1.currentText(),
                self.cb_b2.currentText(),
                self.cb_mult.currentText(),
                self.cb_tol.currentText(),
            ]
        res = self.ctx.circuit_engine.decode_resistor_bands(bands)
        if not res["ok"]:
            self.error_banner.show_error("Resistor Decoder", res["error"])
            return
        self.error_banner.clear_error()
        self.resistor_visual.set_bands(bands)
        self.lbl_band_out.setText(
            f"Resistance : {res['ohms_fmt']} ± {res['tolerance_pct']}%\n"
            f"Range      : {res['range_fmt']}"
        )

    def _encode_resistor_bands(self) -> None:
        count = 5 if self.btn_5band.isChecked() else 4
        res = self.ctx.circuit_engine.encode_resistor_bands(
            self.ed_rev_ohm.text(), bands=count, tolerance_color=self.cb_tol.currentText()
        )
        if not res["ok"]:
            self.error_banner.show_error("Resistor Encoder", res["error"])
            return
        self.error_banner.clear_error()
        cols = res["colors"]
        blockers = [
            QSignalBlocker(self.cb_b1),
            QSignalBlocker(self.cb_b2),
            QSignalBlocker(self.cb_b3),
            QSignalBlocker(self.cb_mult),
            QSignalBlocker(self.cb_tol),
        ]
        try:
            if count == 4:
                self.cb_b1.setCurrentText(cols[0])
                self.cb_b2.setCurrentText(cols[1])
                self.cb_mult.setCurrentText(cols[2])
                self.cb_tol.setCurrentText(cols[3])
            else:
                self.cb_b1.setCurrentText(cols[0])
                self.cb_b2.setCurrentText(cols[1])
                self.cb_b3.setCurrentText(cols[2])
                self.cb_mult.setCurrentText(cols[3])
                self.cb_tol.setCurrentText(cols[4])
        finally:
            del blockers
        self._decode_resistor_bands()

    def _decode_smd(self) -> None:
        res = self.ctx.circuit_engine.decode_smd_code(self.ed_smd.text())
        if not res["ok"]:
            self.error_banner.show_error("SMD Decoder", res["error"])
            return
        self.error_banner.clear_error()
        self.lbl_smd_out.setText(
            f"Value    : {res['ohms_fmt']}\n"
            f"Standard : {res['standard']}   |   Tolerance: {res['tolerance']}"
        )