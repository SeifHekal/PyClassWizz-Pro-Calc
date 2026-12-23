"""Mode 3: Computer Science & Digital Logic Mode for PyClassWiz Pro."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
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
    QRadioButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.cs_engine import BaseType, CSError, ProgrammerReadout
from ui.theme import colors, repolish
from ui.widgets import ErrorBanner, LatexLabel

if TYPE_CHECKING:
    from ui.main_window import AppContext


class CSModeWidget(QWidget):
    """Mode 3: Computer Science & Digital Logic Mode."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._active_base: BaseType = BaseType.DEC
        self._pending_op: str | None = None
        self._acc_raw: int | None = None
        self._clear_on_next_digit: bool = False
        self._bit_buttons: dict[int, QPushButton] = {}
        self._hex_digit_buttons: dict[str, QPushButton] = {}

        self._build_ui()
        self._rebuild_bit_strip()
        self._sync_programmer_readout(self.ctx.cs_engine.programmer.readout())
        self._analyze_boolean()
        self._decode_ieee_from_float()
        self._encode_text_to_bytes()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 8, 12, 12)
        outer.setSpacing(8)

        self.error_banner = ErrorBanner(self)
        outer.addWidget(self.error_banner)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_programmer_tab(), "Programmer")
        self.tabs.addTab(self._build_boolean_tab(), "Boolean Logic && Truth Tables")
        self.tabs.addTab(self._build_converters_tab(), "IEEE-754 && Text Encoding")
        outer.addWidget(self.tabs, stretch=1)

    def _build_programmer_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setSpacing(8)

        cfg_card = QFrame()
        cfg_card.setProperty("role", "card")
        cfg_lay = QHBoxLayout(cfg_card)
        cfg_lay.setContentsMargins(10, 6, 10, 6)

        cfg_lay.addWidget(QLabel("Word Size:"))
        self.width_group = QButtonGroup(self)
        self.width_group.setExclusive(True)
        for w in (8, 16, 32, 64):
            b = QPushButton(f"{w}-bit")
            b.setCheckable(True)
            b.setProperty("role", "pill")
            b.setChecked(w == self.ctx.cs_engine.programmer.bit_width)
            b.clicked.connect(lambda checked=False, bw=w: self._set_bit_width(bw))
            self.width_group.addButton(b)
            cfg_lay.addWidget(b)

        cfg_lay.addSpacing(12)
        self.signed_group = QButtonGroup(self)
        self.signed_group.setExclusive(True)
        self.btn_signed = QPushButton("Signed (2's Comp)")
        self.btn_signed.setCheckable(True)
        self.btn_signed.setProperty("role", "pill")
        self.btn_signed.setChecked(True)
        self.btn_signed.clicked.connect(lambda: self._set_signed_mode(True))

        self.btn_unsigned = QPushButton("Unsigned")
        self.btn_unsigned.setCheckable(True)
        self.btn_unsigned.setProperty("role", "pill")
        self.btn_unsigned.clicked.connect(lambda: self._set_signed_mode(False))

        self.signed_group.addButton(self.btn_signed)
        self.signed_group.addButton(self.btn_unsigned)
        cfg_lay.addWidget(self.btn_signed)
        cfg_lay.addWidget(self.btn_unsigned)
        cfg_lay.addStretch()

        self.lbl_pending = QLabel("OP: —")
        self.lbl_pending.setProperty("role", "badge")
        self.lbl_ovf = QLabel("OVF: 0")
        self.lbl_ovf.setProperty("role", "badge")
        self.lbl_carry = QLabel("CY: 0")
        self.lbl_carry.setProperty("role", "badge")
        cfg_lay.addWidget(self.lbl_pending)
        cfg_lay.addWidget(self.lbl_ovf)
        cfg_lay.addWidget(self.lbl_carry)
        lay.addWidget(cfg_card)

        readout_card = QFrame()
        readout_card.setProperty("role", "display-lcd")
        rg = QGridLayout(readout_card)
        rg.setSpacing(6)

        self._base_radios: dict[BaseType, QRadioButton] = {}
        self._base_edits: dict[BaseType, QLineEdit] = {}
        base_rows = [
            (0, BaseType.HEX, "HEX (16)"),
            (1, BaseType.DEC, "DEC (10)"),
            (2, BaseType.OCT, "OCT (8)"),
            (3, BaseType.BIN, "BIN (2)"),
        ]
        for row_idx, base, label in base_rows:
            rb = QRadioButton(label)
            rb.setChecked(base == self._active_base)
            rb.toggled.connect(lambda checked, b=base: checked and self._set_active_base(b))
            ed = QLineEdit("0")
            ed.setProperty("role", "mono-input")
            ed.returnPressed.connect(lambda b=base, e=ed: self._commit_base_edit(b, e.text()))
            btn_apply = QPushButton("Set")
            btn_apply.setProperty("role", "pill")
            btn_apply.clicked.connect(lambda checked=False, b=base, e=ed: self._commit_base_edit(b, e.text()))

            self._base_radios[base] = rb
            self._base_edits[base] = ed
            rg.addWidget(rb, row_idx, 0)
            rg.addWidget(ed, row_idx, 1)
            rg.addWidget(btn_apply, row_idx, 2)
        lay.addWidget(readout_card)

        bit_card = QFrame()
        bit_card.setProperty("role", "card")
        bit_outer = QVBoxLayout(bit_card)
        bit_outer.setContentsMargins(8, 6, 8, 6)
        bit_outer.setSpacing(4)

        bit_hdr = QHBoxLayout()
        bit_lbl = QLabel("Interactive Bit-Toggle Strip (click any bit to flip)")
        bit_lbl.setProperty("role", "section-title")
        btn_all_zeros = QPushButton("All 0")
        btn_all_zeros.setProperty("role", "pill")
        btn_all_zeros.clicked.connect(self._clear_all)
        btn_all_ones = QPushButton("All 1")
        btn_all_ones.setProperty("role", "pill")
        btn_all_ones.clicked.connect(lambda: self._sync_programmer_readout(self.ctx.cs_engine.programmer.set_value(-1)))
        bit_hdr.addWidget(bit_lbl)
        bit_hdr.addStretch()
        bit_hdr.addWidget(btn_all_zeros)
        bit_hdr.addWidget(btn_all_ones)
        bit_outer.addLayout(bit_hdr)

        self.bit_scroll = QScrollArea()
        self.bit_scroll.setWidgetResizable(True)
        self.bit_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.bit_scroll.setMaximumHeight(125)
        self.bit_container = QWidget()
        self.bit_grid = QGridLayout(self.bit_container)
        self.bit_grid.setSpacing(4)
        self.bit_scroll.setWidget(self.bit_container)
        bit_outer.addWidget(self.bit_scroll)
        lay.addWidget(bit_card)

        kp_card = QFrame()
        kp_card.setProperty("role", "card")
        kp_grid = QGridLayout(kp_card)
        kp_grid.setSpacing(5)

        bit_ops: list[tuple[int, int, str, str]] = [
            (0, 0, "AND", "AND"), (0, 1, "OR", "OR"), (0, 2, "XOR", "XOR"),
            (0, 3, "XNOR", "XNOR"), (0, 4, "NAND", "NAND"), (0, 5, "NOR", "NOR"),
            (1, 0, "NOT (~)", "__UNARY_NOT__"), (1, 1, "NEG (-x)", "__UNARY_NEG__"),
            (1, 2, "<< LSL", "<<"), (1, 3, ">> ASR", ">>"),
            (1, 4, ">>> LSR", ">>>"), (1, 5, "ROL", "ROL"),
            (2, 0, "ROR", "ROR"), (2, 1, "BSWAP", "__UNARY_BSWAP__"),
            (2, 2, "BITREV", "__UNARY_REV__"), (2, 3, "MOD", "%"),
            (2, 4, "DEL", "__DEL__"), (2, 5, "AC", "__AC__"),
        ]
        for r, c, label, op_code in bit_ops:
            b = QPushButton(label)
            b.setProperty("keyrole", "clear" if op_code in ("__DEL__", "__AC__") else "func")
            if op_code == "__UNARY_NOT__":
                b.clicked.connect(lambda: self._run_unary("NOT"))
            elif op_code == "__UNARY_NEG__":
                b.clicked.connect(lambda: self._run_unary("NEG"))
            elif op_code == "__UNARY_BSWAP__":
                b.clicked.connect(lambda: self._run_unary("BSWAP"))
            elif op_code == "__UNARY_REV__":
                b.clicked.connect(lambda: self._run_unary("REV"))
            elif op_code == "__DEL__":
                b.clicked.connect(self._backspace_active_base)
            elif op_code == "__AC__":
                b.clicked.connect(self._clear_all)
            else:
                b.clicked.connect(lambda checked=False, o=op_code: self._queue_binary_op(o))
            kp_grid.addWidget(b, r, c)

        hex_layout: list[tuple[int, int, str, str, str]] = [
            (0, 6, "D", "D", "num"), (0, 7, "E", "E", "num"), (0, 8, "F", "F", "num"), (0, 9, "÷", "/", "op"),
            (1, 6, "A", "A", "num"), (1, 7, "B", "B", "num"), (1, 8, "C", "C", "num"), (1, 9, "×", "*", "op"),
            (2, 6, "7", "7", "num"), (2, 7, "8", "8", "num"), (2, 8, "9", "9", "num"), (2, 9, "−", "-", "op"),
            (3, 6, "4", "4", "num"), (3, 7, "5", "5", "num"), (3, 8, "6", "6", "num"), (3, 9, "+", "+", "op"),
            (4, 6, "1", "1", "num"), (4, 7, "2", "2", "num"), (4, 8, "3", "3", "num"), (4, 9, "=", "__EQ__", "eq"),
            (4, 0, "0", "0", "num"), (4, 1, "FF", "FF", "func"), (4, 2, "0x55", "55", "func"), (4, 3, "0xAA", "AA", "func"),
            (4, 4, "+/-", "__UNARY_NEG__", "op"), (4, 5, "SHL 1", "__SHL1__", "func"),
        ]
        for r, c, label, tok, role in hex_layout:
            b = QPushButton(label)
            b.setProperty("keyrole", role)
            if tok == "__EQ__":
                b.clicked.connect(self._execute_pending_op)
            elif tok == "__UNARY_NEG__":
                b.clicked.connect(lambda: self._run_unary("NEG"))
            elif tok == "__SHL1__":
                b.clicked.connect(self._shift_left_one)
            elif tok in ("FF", "55", "AA"):
                b.clicked.connect(lambda checked=False, h=tok: self._commit_base_edit(BaseType.HEX, h))
            else:
                self._hex_digit_buttons[tok] = b
                b.clicked.connect(lambda checked=False, d=tok: self._append_digit(d))
            kp_grid.addWidget(b, r, c)

        lay.addWidget(kp_card)
        self._update_digit_button_states()
        return tab

    def _rebuild_bit_strip(self) -> None:
        while self.bit_grid.count():
            item = self.bit_grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._bit_buttons.clear()

        width = self.ctx.cs_engine.programmer.bit_width
        bits_per_row = 32 if width == 64 else width
        rows_needed = max(1, width // bits_per_row)

        for row_block in range(rows_needed):
            msb_bit = width - 1 - row_block * bits_per_row
            lsb_bit = msb_bit - bits_per_row + 1
            col_cursor = 0
            for bit_idx in range(msb_bit, lsb_bit - 1, -1):
                if col_cursor > 0 and (bit_idx + 1) % 4 == 0:
                    spacer = QLabel(" ")
                    spacer.setFixedWidth(6)
                    self.bit_grid.addWidget(spacer, row_block * 2 + 1, col_cursor)
                    col_cursor += 1
                if (bit_idx + 1) % 4 == 0 or bit_idx == lsb_bit:
                    idx_lbl = QLabel(str(bit_idx))
                    idx_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    idx_lbl.setProperty("role", "caption")
                    self.bit_grid.addWidget(idx_lbl, row_block * 2, col_cursor)

                b = QPushButton("0")
                b.setCheckable(True)
                b.setProperty("role", "bit-btn")
                b.setAccessibleName(f"Bit {bit_idx}")
                b.setToolTip(f"Bit {bit_idx}")
                b.clicked.connect(lambda checked=False, bi=bit_idx: self._on_bit_clicked(bi))
                self._bit_buttons[bit_idx] = b
                self.bit_grid.addWidget(b, row_block * 2 + 1, col_cursor)
                col_cursor += 1

    def _on_bit_clicked(self, bit_index: int) -> None:
        ro = self.ctx.cs_engine.programmer.toggle_bit(bit_index)
        self.error_banner.clear_error()
        self._sync_programmer_readout(ro)

    def _set_bit_width(self, width: int) -> None:
        ro = self.ctx.cs_engine.programmer.set_config(bit_width=width)
        self._rebuild_bit_strip()
        self._sync_programmer_readout(ro)

    def _set_signed_mode(self, signed: bool) -> None:
        ro = self.ctx.cs_engine.programmer.set_config(signed=signed)
        self._sync_programmer_readout(ro)

    def _set_active_base(self, base: BaseType) -> None:
        self._active_base = base
        self._update_digit_button_states()

    def _update_digit_button_states(self) -> None:
        valid_digits = {
            BaseType.BIN: set("01"),
            BaseType.OCT: set("01234567"),
            BaseType.DEC: set("0123456789"),
            BaseType.HEX: set("0123456789ABCDEF"),
        }[self._active_base]
        for d, btn in self._hex_digit_buttons.items():
            btn.setEnabled(d in valid_digits)

    def _commit_base_edit(self, base: BaseType, text: str) -> None:
        try:
            ro = self.ctx.cs_engine.programmer.parse_string(text, base)
            self.error_banner.clear_error()
            self._sync_programmer_readout(ro)
        except CSError as exc:
            self.error_banner.show_error(exc.error_type, exc.message)

    def _append_digit(self, digit: str) -> None:
        ed = self._base_edits[self._active_base]
        if self._clear_on_next_digit:
            cur = ""
            self._clear_on_next_digit = False
        else:
            cur = ed.text().replace(" ", "").replace(",", "")
            if cur == "0":
                cur = ""
        self._commit_base_edit(self._active_base, cur + digit)

    def _backspace_active_base(self) -> None:
        ed = self._base_edits[self._active_base]
        cur = ed.text().replace(" ", "").replace(",", "")
        self._commit_base_edit(self._active_base, cur[:-1] if len(cur) > 1 else "0")

    def _clear_all(self) -> None:
        self._pending_op = None
        self._acc_raw = None
        self._clear_on_next_digit = False
        self.lbl_pending.setText("OP: —")
        self.error_banner.clear_error()
        self._sync_programmer_readout(self.ctx.cs_engine.programmer.clear())

    def _run_unary(self, op: str) -> None:
        try:
            ro = self.ctx.cs_engine.programmer.unary_op(op)
            self.error_banner.clear_error()
            self._sync_programmer_readout(ro)
        except CSError as exc:
            self.error_banner.show_error(exc.error_type, exc.message)

    def _shift_left_one(self) -> None:
        try:
            cur = self.ctx.cs_engine.programmer.readout().raw_unsigned
            self.error_banner.clear_error()
            self._sync_programmer_readout(self.ctx.cs_engine.programmer.binary_op("<<", cur, 1))
        except CSError as exc:
            self.error_banner.show_error(exc.error_type, exc.message)

    def _queue_binary_op(self, op: str) -> None:
        if self._pending_op is not None and self._acc_raw is not None and not self._clear_on_next_digit:
            self._execute_pending_op()
        self._acc_raw = self.ctx.cs_engine.programmer.readout().raw_unsigned
        self._pending_op = op
        self._clear_on_next_digit = True
        self.lbl_pending.setText(f"OP: {op}")

    def _execute_pending_op(self) -> None:
        if self._pending_op is None or self._acc_raw is None:
            return
        b_raw = self.ctx.cs_engine.programmer.readout().raw_unsigned
        try:
            ro = self.ctx.cs_engine.programmer.binary_op(self._pending_op, self._acc_raw, b_raw)
            self.error_banner.clear_error()
            self._sync_programmer_readout(ro)
            self._clear_on_next_digit = True
        except CSError as exc:
            self.error_banner.show_error(exc.error_type, exc.message)
        finally:
            self._pending_op = None
            self._acc_raw = None
            self.lbl_pending.setText("OP: —")

    def _sync_programmer_readout(self, ro: ProgrammerReadout) -> None:
        self._base_edits[BaseType.DEC].setText(ro.dec_str)
        self._base_edits[BaseType.HEX].setText(ro.hex_str)
        self._base_edits[BaseType.OCT].setText(ro.oct_str)
        self._base_edits[BaseType.BIN].setText(ro.bin_str)

        self.lbl_ovf.setText(f"OVF: {1 if ro.overflow else 0}")
        self.lbl_ovf.setProperty("state", "error" if ro.overflow else "")
        repolish(self.lbl_ovf)
        self.lbl_carry.setText(f"CY: {1 if ro.carry else 0}")

        width = ro.bit_width
        for pos, bit_val in enumerate(ro.bits_msb_to_lsb):
            btn = self._bit_buttons.get(width - 1 - pos)
            if btn is not None:
                btn.setChecked(bool(bit_val))
                btn.setText("1" if bit_val else "0")

    def _build_boolean_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setSpacing(8)

        in_card = QFrame()
        in_card.setProperty("role", "card")
        ic_lay = QVBoxLayout(in_card)
        ic_lay.setSpacing(6)

        row1 = QHBoxLayout()
        self.ed_bool = QLineEdit("(A AND B) OR (NOT C)")
        self.ed_bool.setPlaceholderText("e.g. (A AND B) OR (NOT C), (A ^ B) -> C, AB + A'C")
        self.ed_bool.returnPressed.connect(self._analyze_boolean)
        btn_analyze = QPushButton("Analyze && Simplify")
        btn_analyze.setProperty("role", "primary")
        btn_analyze.clicked.connect(self._analyze_boolean)
        row1.addWidget(QLabel("F ="))
        row1.addWidget(self.ed_bool, stretch=1)
        row1.addWidget(btn_analyze)
        ic_lay.addLayout(row1)

        btn_strip = QHBoxLayout()
        for tok in ("A", "B", "C", "D", "AND", "OR", "NOT", "XOR", "NAND", "NOR", "XNOR", "->", "<->", "(", ")"):
            b = QPushButton(tok)
            b.setProperty("role", "pill")
            ins = f" {tok} " if tok.isalpha() and len(tok) > 1 else tok
            b.clicked.connect(lambda checked=False, t=ins: self._insert_bool_token(t))
            btn_strip.addWidget(b)
        ic_lay.addLayout(btn_strip)
        lay.addWidget(in_card)

        res_card = QFrame()
        res_card.setProperty("role", "display-lcd")
        rc_grid = QGridLayout(res_card)
        rc_grid.setSpacing(6)

        self.lbl_sop_latex = LatexLabel(self.ctx, font_size=14)
        self.lbl_pos_latex = LatexLabel(self.ctx, font_size=14)
        self.lbl_sop_txt = QLabel("")
        self.lbl_pos_txt = QLabel("")
        self.lbl_minterms = QLabel("")
        self.lbl_bool_prop = QLabel("")
        self.lbl_bool_prop.setProperty("role", "badge")
        for w in (self.lbl_sop_txt, self.lbl_pos_txt, self.lbl_minterms):
            w.setProperty("role", "mono")
            w.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        rc_grid.addWidget(QLabel("Simplified SOP (DNF):"), 0, 0)
        rc_grid.addWidget(self.lbl_sop_latex, 0, 1)
        rc_grid.addWidget(self.lbl_sop_txt, 0, 2)
        rc_grid.addWidget(QLabel("Simplified POS (CNF):"), 1, 0)
        rc_grid.addWidget(self.lbl_pos_latex, 1, 1)
        rc_grid.addWidget(self.lbl_pos_txt, 1, 2)
        rc_grid.addWidget(QLabel("Canonical Terms:"), 2, 0)
        rc_grid.addWidget(self.lbl_minterms, 2, 1)
        rc_grid.addWidget(self.lbl_bool_prop, 2, 2, alignment=Qt.AlignmentFlag.AlignRight)
        lay.addWidget(res_card)

        self.tbl_truth = QTableWidget(0, 0)
        self.tbl_truth.setAlternatingRowColors(True)
        self.tbl_truth.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        lay.addWidget(self.tbl_truth, stretch=1)
        return tab

    def _insert_bool_token(self, token: str) -> None:
        self.ed_bool.insert(token)
        self.ed_bool.setFocus()

    def _analyze_boolean(self) -> None:
        res = self.ctx.cs_engine.boolean_logic.analyze(self.ed_bool.text())
        if not res.ok:
            self.error_banner.show_error("Boolean Logic Error", res.error)
            return
        self.error_banner.clear_error()

        self.lbl_sop_latex.set_latex(res.sop_latex, res.sop_text)
        self.lbl_pos_latex.set_latex(res.pos_latex, res.pos_text)
        self.lbl_sop_txt.setText(res.sop_text)
        self.lbl_pos_txt.setText(res.pos_text)
        m_str = ", ".join(str(m) for m in res.minterms) or "∅"
        M_str = ", ".join(str(m) for m in res.maxterms) or "∅"
        self.lbl_minterms.setText(f"Σm({m_str})   |   ΠM({M_str})")

        if res.is_tautology:
            self.lbl_bool_prop.setText("TAUTOLOGY (Always 1)")
        elif res.is_contradiction:
            self.lbl_bool_prop.setText("CONTRADICTION (Always 0)")
        else:
            self.lbl_bool_prop.setText(f"SATISFIABLE ({len(res.minterms)}/{len(res.truth_table)} true)")

        cols = res.variables + ["OUT"]
        self.tbl_truth.setColumnCount(len(cols))
        self.tbl_truth.setHorizontalHeaderLabels(cols)
        self.tbl_truth.setRowCount(len(res.truth_table))
        self.tbl_truth.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

        c = colors(self.ctx.theme)
        for r_idx, row_dict in enumerate(res.truth_table):
            for c_idx, cname in enumerate(cols):
                val = row_dict[cname]
                item = QTableWidgetItem(str(val))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if cname == "OUT":
                    item.setForeground(QColor(c["green"] if val == 1 else c["red"]))
                self.tbl_truth.setItem(r_idx, c_idx, item)

    def _build_converters_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setSpacing(10)

        ieee_card = QFrame()
        ieee_card.setProperty("role", "card")
        il = QVBoxLayout(ieee_card)
        il.setSpacing(8)

        hdr = QHBoxLayout()
        lbl_i = QLabel("IEEE-754 Floating-Point Breakdown")
        lbl_i.setProperty("role", "section-title")
        self.combo_ieee_prec = QComboBox()
        self.combo_ieee_prec.addItems(["Single Precision (32-bit float)", "Double Precision (64-bit double)"])
        self.combo_ieee_prec.currentIndexChanged.connect(self._decode_ieee_from_float)
        hdr.addWidget(lbl_i)
        hdr.addStretch()
        hdr.addWidget(self.combo_ieee_prec)
        il.addLayout(hdr)

        in_grid = QGridLayout()
        self.ed_ieee_float = QLineEdit("-13.625")
        self.ed_ieee_hex = QLineEdit("0xC15A0000")
        self.ed_ieee_bin = QLineEdit("")
        btn_from_f = QPushButton("Encode Float")
        btn_from_f.setProperty("role", "primary")
        btn_from_f.clicked.connect(self._decode_ieee_from_float)
        btn_from_h = QPushButton("Decode Hex")
        btn_from_h.clicked.connect(self._decode_ieee_from_hex)
        btn_from_b = QPushButton("Decode Bin")
        btn_from_b.clicked.connect(self._decode_ieee_from_bin)

        in_grid.addWidget(QLabel("Decimal Float:"), 0, 0)
        in_grid.addWidget(self.ed_ieee_float, 0, 1)
        in_grid.addWidget(btn_from_f, 0, 2)
        in_grid.addWidget(QLabel("Hexadecimal:"), 1, 0)
        in_grid.addWidget(self.ed_ieee_hex, 1, 1)
        in_grid.addWidget(btn_from_h, 1, 2)
        in_grid.addWidget(QLabel("Raw Binary:"), 2, 0)
        in_grid.addWidget(self.ed_ieee_bin, 2, 1)
        in_grid.addWidget(btn_from_b, 2, 2)
        il.addLayout(in_grid)

        box_row = QHBoxLayout()
        self.lbl_ieee_sign = QLabel("Sign: 0")
        self.lbl_ieee_exp = QLabel("Exponent: 00000000")
        self.lbl_ieee_mant = QLabel("Mantissa: 000...")
        for lbl_b, bg_col in [
            (self.lbl_ieee_sign, "rgba(255, 69, 58, 0.16)"),
            (self.lbl_ieee_exp, "rgba(10, 132, 255, 0.16)"),
            (self.lbl_ieee_mant, "rgba(48, 209, 88, 0.16)"),
        ]:
            lbl_b.setProperty("role", "mono")
            lbl_b.setWordWrap(True)
            lbl_b.setStyleSheet(f"background-color: {bg_col}; border-radius: 10px; padding: 8px;")
        box_row.addWidget(self.lbl_ieee_sign, 1)
        box_row.addWidget(self.lbl_ieee_exp, 2)
        box_row.addWidget(self.lbl_ieee_mant, 4)
        il.addLayout(box_row)

        self.lbl_ieee_summary = QLabel("")
        self.lbl_ieee_summary.setProperty("role", "mono")
        self.lbl_ieee_summary.setWordWrap(True)
        il.addWidget(self.lbl_ieee_summary)
        lay.addWidget(ieee_card)

        enc_card = QFrame()
        enc_card.setProperty("role", "card")
        el = QVBoxLayout(enc_card)
        el.setSpacing(8)

        lbl_e = QLabel("ASCII / UTF-8 Text ↔ Hexadecimal & Binary Converter")
        lbl_e.setProperty("role", "section-title")
        el.addWidget(lbl_e)

        eg = QGridLayout()
        self.ed_enc_text = QLineEdit("ClassWiz Pro!")
        self.ed_enc_hex = QLineEdit("")
        self.ed_enc_bin = QLineEdit("")

        btn_enc_t = QPushButton("Encode Text")
        btn_enc_t.setProperty("role", "primary")
        btn_enc_t.clicked.connect(self._encode_text_to_bytes)
        btn_dec_h = QPushButton("Decode Hex")
        btn_dec_h.clicked.connect(self._decode_hex_to_text)
        btn_dec_b = QPushButton("Decode Bin")
        btn_dec_b.clicked.connect(self._decode_bin_to_text)

        eg.addWidget(QLabel("Text (UTF-8):"), 0, 0)
        eg.addWidget(self.ed_enc_text, 0, 1)
        eg.addWidget(btn_enc_t, 0, 2)
        eg.addWidget(QLabel("Hex Bytes:"), 1, 0)
        eg.addWidget(self.ed_enc_hex, 1, 1)
        eg.addWidget(btn_dec_h, 1, 2)
        eg.addWidget(QLabel("Binary Bits:"), 2, 0)
        eg.addWidget(self.ed_enc_bin, 2, 1)
        eg.addWidget(btn_dec_b, 2, 2)
        el.addLayout(eg)

        self.tbl_chars = QTableWidget(0, 6)
        self.tbl_chars.setHorizontalHeaderLabels(["Char", "Codepoint", "Decimal", "UTF-8 Hex", "UTF-8 Binary", "ASCII?"])
        self.tbl_chars.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_chars.setAlternatingRowColors(True)
        el.addWidget(self.tbl_chars, stretch=1)

        lay.addWidget(enc_card, stretch=1)
        return tab

    def _is_double(self) -> bool:
        return self.combo_ieee_prec.currentIndex() == 1

    def _decode_ieee_from_float(self) -> None:
        raw = self.ed_ieee_float.text().strip().lower()
        try:
            val = float(raw)
        except ValueError:
            self.error_banner.show_error("Syntax Error", f"Invalid floating-point number '{raw}'.")
            return
        bd = self.ctx.cs_engine.ieee754.from_float(val, double=self._is_double())
        self._apply_ieee_breakdown(bd)

    def _decode_ieee_from_hex(self) -> None:
        bd = self.ctx.cs_engine.ieee754.from_hex(self.ed_ieee_hex.text(), double=self._is_double())
        self._apply_ieee_breakdown(bd)

    def _decode_ieee_from_bin(self) -> None:
        bd = self.ctx.cs_engine.ieee754.from_binary(self.ed_ieee_bin.text(), double=self._is_double())
        self._apply_ieee_breakdown(bd)

    def _apply_ieee_breakdown(self, bd: Any) -> None:
        if not bd.ok:
            self.error_banner.show_error("IEEE-754 Error", bd.error)
            return
        self.error_banner.clear_error()
        self.ed_ieee_float.setText(f"{bd.value:.15g}" if self._is_double() else f"{bd.value:.9g}")
        self.ed_ieee_hex.setText(bd.hex_str)
        self.ed_ieee_bin.setText(bd.bin_grouped)

        self.lbl_ieee_sign.setText(f"Sign (1b)\n{bd.sign_bit} ({'-' if bd.sign_bit == '1' else '+'})")
        self.lbl_ieee_exp.setText(
            f"Exponent ({len(bd.exponent_bits)}b)\n{bd.exponent_bits}\n"
            f"Biased: {bd.biased_exponent} | Unbiased: {bd.unbiased_exponent} (bias {bd.bias})"
        )
        self.lbl_ieee_mant.setText(f"Mantissa / Fraction ({len(bd.mantissa_bits)}b)\n{bd.mantissa_bits}")
        self.lbl_ieee_summary.setText(f"Class: {bd.classification}   |   Value = {bd.formula_str}")

    def _encode_text_to_bytes(self) -> None:
        text = self.ed_enc_text.text()
        if len(text) > 2000:
            self.error_banner.show_error("Encoding Error", "Input too long: limit is 2,000 characters.")
            return
        res = self.ctx.cs_engine.text_encoding.encode_text(text)
        self.error_banner.clear_error()
        self.ed_enc_hex.setText(res["hex"])
        self.ed_enc_bin.setText(res["binary"])
        self._populate_char_table(res["chars"])

    def _decode_hex_to_text(self) -> None:
        res = self.ctx.cs_engine.text_encoding.decode_hex(self.ed_enc_hex.text())
        if not res["ok"]:
            self.error_banner.show_error("Encoding Error", res["error"])
            return
        self.error_banner.clear_error()
        self.ed_enc_text.setText(res["text"])
        self.ed_enc_hex.setText(res["hex"])
        self.ed_enc_bin.setText(res["binary"])
        enc = self.ctx.cs_engine.text_encoding.encode_text(res["text"])
        self._populate_char_table(enc["chars"])

    def _decode_bin_to_text(self) -> None:
        res = self.ctx.cs_engine.text_encoding.decode_binary(self.ed_enc_bin.text())
        if not res["ok"]:
            self.error_banner.show_error("Encoding Error", res["error"])
            return
        self.error_banner.clear_error()
        self.ed_enc_text.setText(res["text"])
        self.ed_enc_hex.setText(res["hex"])
        self.ed_enc_bin.setText(res["binary"])
        enc = self.ctx.cs_engine.text_encoding.encode_text(res["text"])
        self._populate_char_table(enc["chars"])

    def _populate_char_table(self, chars: list[dict[str, str]]) -> None:
        self.tbl_chars.setRowCount(len(chars))
        for r_idx, ch_info in enumerate(chars):
            for c_idx, key in enumerate(("char", "codepoint", "dec", "utf8_hex", "utf8_bin", "ascii")):
                item = QTableWidgetItem(ch_info[key])
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tbl_chars.setItem(r_idx, c_idx, item)