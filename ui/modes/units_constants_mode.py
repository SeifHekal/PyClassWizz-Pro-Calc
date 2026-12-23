"""Mode 11: Unit Converter (Pint) & CODATA Scientific Constants Library for PyClassWiz Pro."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.math_engine import VARIABLE_NAMES, ScientificConstant, format_number
from ui.widgets import ErrorBanner

if TYPE_CHECKING:
    from ui.main_window import AppContext


class UnitsConstantsModeWidget(QWidget):
    """Mode 11: Categorized Pint Unit Converter & Searchable CODATA Constants."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._syncing_units: bool = False
        default_favs: list[tuple[str, str, str, str, str]] = [
            ("Length", "Meter (m)", "meter", "Foot (ft)", "foot"),
            ("Temperature", "Celsius (°C)", "degC", "Fahrenheit (°F)", "degF"),
            ("Digital Data", "Megabyte (MB, 10⁶)", "megabyte", "Mebibyte (MiB, 2²⁰)", "mebibyte"),
            ("Electrical", "Microfarad (µF)", "microfarad", "Nanofarad (nF)", "nanofarad"),
        ]
        self._favorites: list[tuple[str, str, str, str, str]] = self.ctx.store.load_unit_favorites(default_favs)
        self._filtered_constants: list[ScientificConstant] = []
        self._fwd_timer = QTimer(self)
        self._fwd_timer.setSingleShot(True)
        self._fwd_timer.setInterval(150)
        self._fwd_timer.timeout.connect(self._convert_forward)
        self._bwd_timer = QTimer(self)
        self._bwd_timer.setSingleShot(True)
        self._bwd_timer.setInterval(150)
        self._bwd_timer.timeout.connect(self._convert_backward)
        self._build_ui()
        self._populate_category_units()
        self._refresh_favorites_list()
        self._refresh_constants_table()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 8, 12, 12)
        outer.setSpacing(8)

        self.error_banner = ErrorBanner(self)
        outer.addWidget(self.error_banner)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_converter_tab(), "Unit Converter")
        self.tabs.addTab(self._build_constants_tab(), "CODATA Constants")
        outer.addWidget(self.tabs, stretch=1)

        self.ctx.settings_changed.connect(self._convert_forward)

    def _build_converter_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setSpacing(10)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        left_w = QWidget()
        ll = QVBoxLayout(left_w)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(10)

        conv_card = QFrame()
        conv_card.setProperty("role", "card")
        cg = QGridLayout(conv_card)
        cg.setSpacing(8)

        self.cb_cat = QComboBox()
        self.cb_cat.addItems(self.ctx.math_engine.unit_converter.categories())
        self.cb_cat.currentTextChanged.connect(self._populate_category_units)

        self.ed_val_from = QLineEdit("1")
        self.ed_val_from.setProperty("role", "mono-input")
        self.ed_val_from.textEdited.connect(lambda _t: self._fwd_timer.start())

        self.cb_unit_from = QComboBox()
        self.cb_unit_from.currentIndexChanged.connect(self._convert_forward)

        self.ed_val_to = QLineEdit("")
        self.ed_val_to.setProperty("role", "mono-input")
        self.ed_val_to.textEdited.connect(lambda _t: self._bwd_timer.start())

        self.cb_unit_to = QComboBox()
        self.cb_unit_to.currentIndexChanged.connect(self._convert_forward)

        btn_swap = QPushButton("⇄ Swap")
        btn_swap.setProperty("role", "primary")
        btn_swap.clicked.connect(self._swap_units)

        btn_pin = QPushButton("★ Pin Favorite")
        btn_pin.setProperty("role", "pill")
        btn_pin.clicked.connect(self._pin_favorite)

        btn_send_calc = QPushButton("Insert Result → Calculate")
        btn_send_calc.setProperty("role", "accent-green")
        btn_send_calc.clicked.connect(self._insert_converted_to_calc)

        cg.addWidget(QLabel("Category:"), 0, 0)
        cg.addWidget(self.cb_cat, 0, 1, 1, 2)
        cg.addWidget(btn_pin, 0, 3)

        cg.addWidget(QLabel("From:"), 1, 0)
        cg.addWidget(self.ed_val_from, 1, 1)
        cg.addWidget(self.cb_unit_from, 1, 2, 1, 2)

        cg.addWidget(QLabel("To:"), 2, 0)
        cg.addWidget(self.ed_val_to, 2, 1)
        cg.addWidget(self.cb_unit_to, 2, 2, 1, 2)

        act_row = QHBoxLayout()
        act_row.addWidget(btn_swap)
        act_row.addWidget(btn_send_calc)
        act_row.addStretch()
        cg.addLayout(act_row, 3, 0, 1, 4)

        self.lbl_conv_summary = QLabel("")
        self.lbl_conv_summary.setProperty("role", "mono")
        self.lbl_conv_summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        cg.addWidget(self.lbl_conv_summary, 4, 0, 1, 4)
        ll.addWidget(conv_card)

        ref_card = QFrame()
        ref_card.setProperty("role", "card")
        rl = QVBoxLayout(ref_card)
        rl.addWidget(QLabel("All Units in Selected Category"))
        self.tbl_all_units = QTableWidget(0, 2)
        self.tbl_all_units.setHorizontalHeaderLabels(["Unit", "Converted Value"])
        self.tbl_all_units.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_all_units.verticalHeader().setVisible(False)
        self.tbl_all_units.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_all_units.setAlternatingRowColors(True)
        rl.addWidget(self.tbl_all_units, stretch=1)
        ll.addWidget(ref_card, stretch=1)

        splitter.addWidget(left_w)

        fav_card = QFrame()
        fav_card.setProperty("role", "card")
        fl = QVBoxLayout(fav_card)
        fl.setSpacing(6)

        fhdr = QHBoxLayout()
        lbl_f = QLabel("★ Pinned Conversions")
        lbl_f.setProperty("role", "section-title")
        btn_unpin = QPushButton("Remove")
        btn_unpin.setProperty("role", "pill")
        btn_unpin.clicked.connect(self._remove_favorite)
        fhdr.addWidget(lbl_f)
        fhdr.addStretch()
        fhdr.addWidget(btn_unpin)
        fl.addLayout(fhdr)

        self.list_favs = QListWidget()
        self.list_favs.setAlternatingRowColors(True)
        self.list_favs.itemClicked.connect(self._apply_favorite)
        fl.addWidget(self.list_favs, stretch=1)

        splitter.addWidget(fav_card)
        splitter.setSizes([760, 340])
        lay.addWidget(splitter, stretch=1)
        return tab

    def _populate_category_units(self) -> None:
        cat = self.cb_cat.currentText()
        units = self.ctx.math_engine.unit_converter.units_for_category(cat)
        self._syncing_units = True
        try:
            self.cb_unit_from.clear()
            self.cb_unit_to.clear()
            for label, pint_expr in units:
                self.cb_unit_from.addItem(label, pint_expr)
                self.cb_unit_to.addItem(label, pint_expr)
            if len(units) > 1:
                self.cb_unit_to.setCurrentIndex(1)
        finally:
            self._syncing_units = False
        self._convert_forward()

    def _convert_forward(self) -> None:
        if self._syncing_units or self.cb_unit_from.count() == 0:
            return
        raw = self.ed_val_from.text().strip()
        if not raw:
            return
        try:
            try:
                val = float(raw)
            except ValueError:
                val = float(self.ctx.math_engine.parse_safe(raw, use_memory=True).evalf())
            if not math.isfinite(val):
                self.error_banner.show_error("Unit Conversion", "Value must be finite.")
                return
        except Exception as exc:
            self.error_banner.show_error("Unit Conversion", f"Invalid expression: {exc}")
            return

        src_u = self.cb_unit_from.currentData()
        dst_u = self.cb_unit_to.currentData()
        ok, res_val, pretty = self.ctx.math_engine.unit_converter.convert(val, src_u, dst_u)
        if not ok:
            self.error_banner.show_error("Unit Conversion", pretty)
            return
        self.error_banner.clear_error()
        self._syncing_units = True
        try:
            self.ed_val_to.setText(f"{res_val:.10g}")
        finally:
            self._syncing_units = False
        self.lbl_conv_summary.setText(
            f"{format_number(val, self.ctx.settings)} {self.cb_unit_from.currentText()}  =  "
            f"{format_number(res_val, self.ctx.settings)} {self.cb_unit_to.currentText()}"
        )
        self._update_all_units_table(val, src_u)

    def _convert_backward(self) -> None:
        if self._syncing_units or self.cb_unit_to.count() == 0:
            return
        raw = self.ed_val_to.text().strip()
        if not raw:
            return
        try:
            try:
                val = float(raw)
            except ValueError:
                val = float(self.ctx.math_engine.parse_safe(raw, use_memory=True).evalf())
            if not math.isfinite(val):
                self.error_banner.show_error("Unit Conversion", "Value must be finite.")
                return
        except Exception as exc:
            self.error_banner.show_error("Unit Conversion", f"Invalid expression: {exc}")
            return

        src_u = self.cb_unit_to.currentData()
        dst_u = self.cb_unit_from.currentData()
        ok, res_val, pretty = self.ctx.math_engine.unit_converter.convert(val, src_u, dst_u)
        if not ok:
            self.error_banner.show_error("Unit Conversion", pretty)
            return
        self.error_banner.clear_error()
        self._syncing_units = True
        try:
            self.ed_val_from.setText(f"{res_val:.10g}")
        finally:
            self._syncing_units = False
        self.lbl_conv_summary.setText(
            f"{format_number(res_val, self.ctx.settings)} {self.cb_unit_from.currentText()}  =  "
            f"{format_number(val, self.ctx.settings)} {self.cb_unit_to.currentText()}"
        )
        self._update_all_units_table(res_val, dst_u)

    def _update_all_units_table(self, base_val: float, base_unit: str) -> None:
        units = self.ctx.math_engine.unit_converter.units_for_category(self.cb_cat.currentText())
        self.tbl_all_units.setRowCount(len(units))
        for idx, (label, pint_u) in enumerate(units):
            ok, cval, _ = self.ctx.math_engine.unit_converter.convert(base_val, base_unit, pint_u)
            self.tbl_all_units.setItem(idx, 0, QTableWidgetItem(label))
            val_s = format_number(cval, self.ctx.settings) if ok else "Error"
            it = QTableWidgetItem(val_s)
            it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.tbl_all_units.setItem(idx, 1, it)

    def _swap_units(self) -> None:
        i_from = self.cb_unit_from.currentIndex()
        i_to = self.cb_unit_to.currentIndex()
        self._syncing_units = True
        try:
            self.cb_unit_from.setCurrentIndex(i_to)
            self.cb_unit_to.setCurrentIndex(i_from)
        finally:
            self._syncing_units = False
        self._convert_forward()

    def _pin_favorite(self) -> None:
        entry = (
            self.cb_cat.currentText(),
            self.cb_unit_from.currentText(),
            str(self.cb_unit_from.currentData()),
            self.cb_unit_to.currentText(),
            str(self.cb_unit_to.currentData()),
        )
        if entry not in self._favorites:
            self._favorites.append(entry)
            self.ctx.store.save_unit_favorites(self._favorites)
            self._refresh_favorites_list()

    def _remove_favorite(self) -> None:
        row = self.list_favs.currentRow()
        if 0 <= row < len(self._favorites):
            self._favorites.pop(row)
            self.ctx.store.save_unit_favorites(self._favorites)
            self._refresh_favorites_list()

    def _refresh_favorites_list(self) -> None:
        self.list_favs.clear()
        for cat, f_lbl, _, t_lbl, _ in self._favorites:
            self.list_favs.addItem(QListWidgetItem(f"[{cat}]\n{f_lbl}  →  {t_lbl}"))

    def _apply_favorite(self, _item: QListWidgetItem) -> None:
        row = self.list_favs.currentRow()
        if not (0 <= row < len(self._favorites)):
            return
        cat, f_lbl, _, t_lbl, _ = self._favorites[row]
        self.cb_cat.setCurrentText(cat)
        self._syncing_units = True
        try:
            self.cb_unit_from.setCurrentText(f_lbl)
            self.cb_unit_to.setCurrentText(t_lbl)
        finally:
            self._syncing_units = False
        self._convert_forward()

    def _insert_converted_to_calc(self) -> None:
        val_txt = self.ed_val_to.text().strip()
        if val_txt:
            self.ctx.insert_expression_requested.emit(val_txt)
            self.ctx.navigate_to_mode.emit("calc")

    def _build_constants_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setSpacing(8)

        filter_card = QFrame()
        filter_card.setProperty("role", "card")
        fl = QHBoxLayout(filter_card)
        fl.setContentsMargins(10, 6, 10, 6)

        self.ed_const_search = QLineEdit()
        self.ed_const_search.setPlaceholderText("Search 48 CODATA constants by name, symbol, or category (e.g. Planck, Boltzmann, c, ε0)...")
        self.ed_const_search.textChanged.connect(self._refresh_constants_table)

        self.cb_const_cat = QComboBox()
        self.cb_const_cat.addItems(self.ctx.math_engine.constant_categories())
        self.cb_const_cat.currentTextChanged.connect(self._refresh_constants_table)

        fl.addWidget(QLabel("Search:"))
        fl.addWidget(self.ed_const_search, stretch=1)
        fl.addWidget(QLabel("Category:"))
        fl.addWidget(self.cb_const_cat)
        lay.addWidget(filter_card)

        self.tbl_consts = QTableWidget(0, 5)
        self.tbl_consts.setHorizontalHeaderLabels(["Symbol", "Constant Name", "Value", "SI Unit", "Category"])
        self.tbl_consts.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_consts.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tbl_consts.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tbl_consts.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_consts.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_consts.verticalHeader().setVisible(False)
        self.tbl_consts.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_consts.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_consts.setAlternatingRowColors(True)
        self.tbl_consts.cellDoubleClicked.connect(lambda _r, _c: self._insert_selected_constant())
        lay.addWidget(self.tbl_consts, stretch=1)

        act_card = QFrame()
        act_card.setProperty("role", "card")
        al = QHBoxLayout(act_card)
        al.setContentsMargins(10, 6, 10, 6)

        btn_ins = QPushButton("Insert into Calculate")
        btn_ins.setProperty("role", "primary")
        btn_ins.clicked.connect(self._insert_selected_constant)

        btn_copy = QPushButton("Copy Value")
        btn_copy.setProperty("role", "pill")
        btn_copy.clicked.connect(self._copy_selected_constant)

        self.cb_sto_var = QComboBox()
        self.cb_sto_var.addItems(list(VARIABLE_NAMES))
        btn_sto = QPushButton("Store → Variable")
        btn_sto.setProperty("role", "accent-green")
        btn_sto.clicked.connect(self._store_selected_constant)

        self.lbl_const_status = QLabel("Double-click any constant to insert it into Calculate.")
        self.lbl_const_status.setProperty("role", "subtitle")

        al.addWidget(btn_ins)
        al.addWidget(btn_copy)
        al.addSpacing(10)
        al.addWidget(QLabel("Target Var:"))
        al.addWidget(self.cb_sto_var)
        al.addWidget(btn_sto)
        al.addStretch()
        al.addWidget(self.lbl_const_status)
        lay.addWidget(act_card)
        return tab

    def _refresh_constants_table(self) -> None:
        self._filtered_constants = self.ctx.math_engine.search_constants(
            query=self.ed_const_search.text(),
            category=self.cb_const_cat.currentText(),
        )
        self.tbl_consts.setRowCount(len(self._filtered_constants))
        for idx, c in enumerate(self._filtered_constants):
            sym_it = QTableWidgetItem(c.symbol)
            sym_it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tbl_consts.setItem(idx, 0, sym_it)
            self.tbl_consts.setItem(idx, 1, QTableWidgetItem(c.name))
            self.tbl_consts.setItem(idx, 2, QTableWidgetItem(c.insert_value))
            self.tbl_consts.setItem(idx, 3, QTableWidgetItem(c.unit))
            self.tbl_consts.setItem(idx, 4, QTableWidgetItem(c.category))

    def _selected_constant(self) -> ScientificConstant | None:
        row = self.tbl_consts.currentRow()
        if 0 <= row < len(self._filtered_constants):
            return self._filtered_constants[row]
        return None

    def _insert_selected_constant(self) -> None:
        c = self._selected_constant()
        if c is None:
            self.error_banner.show_error("Constants", "Select a constant from the table first.")
            return
        self.error_banner.clear_error()
        self.ctx.insert_expression_requested.emit(c.insert_value)
        self.ctx.navigate_to_mode.emit("calc")

    def _copy_selected_constant(self) -> None:
        c = self._selected_constant()
        if c is None:
            return
        app = QApplication.instance()
        if app is not None:
            app.clipboard().setText(c.insert_value)
        self.lbl_const_status.setText(f"Copied {c.symbol} = {c.insert_value} {c.unit}")

    def _store_selected_constant(self) -> None:
        c = self._selected_constant()
        if c is None:
            self.error_banner.show_error("Constants", "Select a constant from the table first.")
            return
        vname = self.cb_sto_var.currentText()
        res = self.ctx.math_engine.set_variable(vname, c.insert_value)
        if not res.ok:
            self.error_banner.show_error("Store Constant", res.error_message)
            return
        self.error_banner.clear_error()
        self.ctx.variables_changed.emit()
        self.lbl_const_status.setText(f"Stored {c.symbol} ({c.insert_value}) → Variable {vname}")