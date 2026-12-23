"""Mode 12: Common Formulas Library & Interactive Evaluator for PyClassWiz Pro."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from core.formulas import FORMULA_CATEGORIES, FORMULAS, FormulaEntry
from ui.widgets import ErrorBanner, LatexLabel

if TYPE_CHECKING:
    from ui.main_window import AppContext


class FormulasModeWidget(QWidget):
    """Searchable reference and interactive evaluator for Geometry, Trigonometry,
    Algebra, Calculus, Physics/Electrical, and Probability/Statistics formulas.
    """

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._filtered: list[FormulaEntry] = []
        self._current_entry: FormulaEntry | None = None
        self._var_inputs: dict[str, QLineEdit] = {}
        self._build_ui()
        self._refresh_list()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 8, 12, 12)
        outer.setSpacing(8)

        self.error_banner = ErrorBanner(self)
        outer.addWidget(self.error_banner)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # ---- Left pane: Category filter + search + list ----
        left_card = QFrame()
        left_card.setProperty("role", "card")
        left_lay = QVBoxLayout(left_card)
        left_lay.setContentsMargins(10, 10, 10, 10)
        left_lay.setSpacing(8)

        hdr = QLabel("Formulas Library")
        hdr.setProperty("role", "section-title")
        left_lay.addWidget(hdr)

        self.cb_category = QComboBox()
        self.cb_category.addItem("All Categories")
        for cat in FORMULA_CATEGORIES:
            self.cb_category.addItem(cat)
        self.cb_category.currentIndexChanged.connect(self._refresh_list)
        left_lay.addWidget(self.cb_category)

        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("Search formulas (e.g. sphere, cosine, integral, ohm)…")
        self.ed_search.textChanged.connect(self._refresh_list)
        left_lay.addWidget(self.ed_search)

        self.list_formulas = QListWidget()
        self.list_formulas.setAlternatingRowColors(True)
        self.list_formulas.currentRowChanged.connect(self._on_formula_selected)
        left_lay.addWidget(self.list_formulas, stretch=1)

        splitter.addWidget(left_card)

        # ---- Right pane: Formula detail + LaTeX + interactive evaluator ----
        right_card = QFrame()
        right_card.setProperty("role", "card")
        right_lay = QVBoxLayout(right_card)
        right_lay.setContentsMargins(14, 14, 14, 14)
        right_lay.setSpacing(10)

        title_row = QHBoxLayout()
        self.lbl_name = QLabel("")
        self.lbl_name.setProperty("role", "title")
        self.lbl_cat_badge = QLabel("")
        self.lbl_cat_badge.setProperty("role", "badge")
        self.lbl_cat_badge.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        title_row.addWidget(self.lbl_name, stretch=1)
        title_row.addWidget(self.lbl_cat_badge)
        right_lay.addLayout(title_row)

        # Rendered LaTeX formula display
        latex_frame = QFrame()
        latex_frame.setProperty("role", "display-lcd")
        lf_lay = QVBoxLayout(latex_frame)
        lf_lay.setContentsMargins(12, 14, 12, 14)

        self.latex_scroll = QScrollArea()
        self.latex_scroll.setWidgetResizable(True)
        self.latex_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.latex_scroll.setFixedHeight(84)
        self.latex_scroll.setProperty("transparent", True)

        self.lbl_formula_latex = LatexLabel(self.ctx, font_size=18)
        self.lbl_formula_latex.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.latex_scroll.setWidget(self.lbl_formula_latex)
        lf_lay.addWidget(self.latex_scroll)
        right_lay.addWidget(latex_frame)

        self.lbl_notes = QLabel("")
        self.lbl_notes.setProperty("role", "subtitle")
        self.lbl_notes.setWordWrap(True)
        right_lay.addWidget(self.lbl_notes)

        # Interactive variable substitution form
        self.eval_section = QFrame()
        self.eval_section.setProperty("role", "display-lcd")
        eval_lay = QVBoxLayout(self.eval_section)
        eval_lay.setContentsMargins(12, 10, 12, 10)
        eval_lay.setSpacing(8)

        eval_hdr = QLabel("Quick Evaluate")
        eval_hdr.setProperty("role", "section-title")
        eval_lay.addWidget(eval_hdr)

        self.vars_form = QFormLayout()
        self.vars_form.setSpacing(8)
        eval_lay.addLayout(self.vars_form)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.btn_eval = QPushButton("Evaluate")
        self.btn_eval.setProperty("role", "primary")
        self.btn_eval.clicked.connect(self.evaluate_selected)

        self.btn_send = QPushButton("Send to Calculator")
        self.btn_send.setProperty("role", "pill")
        self.btn_send.clicked.connect(self._send_to_calculator)

        self.btn_copy_latex = QPushButton("Copy LaTeX")
        self.btn_copy_latex.setProperty("role", "pill")
        self.btn_copy_latex.clicked.connect(self._copy_latex)

        btn_row.addWidget(self.btn_eval)
        btn_row.addWidget(self.btn_send)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_copy_latex)
        eval_lay.addLayout(btn_row)

        right_lay.addWidget(self.eval_section)

        # Standalone copy button for reference-only formulas
        self.ref_action_row = QWidget()
        ra_lay = QHBoxLayout(self.ref_action_row)
        ra_lay.setContentsMargins(0, 0, 0, 0)
        self.lbl_ref_hint = QLabel("Symbolic reference identity — use Copy LaTeX to reuse.")
        self.lbl_ref_hint.setProperty("role", "subtitle")
        btn_ref_copy = QPushButton("Copy LaTeX")
        btn_ref_copy.setProperty("role", "pill")
        btn_ref_copy.clicked.connect(self._copy_latex)
        ra_lay.addWidget(self.lbl_ref_hint, stretch=1)
        ra_lay.addWidget(btn_ref_copy)
        right_lay.addWidget(self.ref_action_row)

        # Result readout card
        self.result_card = QFrame()
        self.result_card.setProperty("role", "display-lcd")
        rc_lay = QVBoxLayout(self.result_card)
        rc_lay.setContentsMargins(12, 10, 12, 10)
        rc_lay.setSpacing(4)

        res_hdr = QLabel("Result")
        res_hdr.setProperty("role", "caption")
        self.lbl_res_latex = LatexLabel(self.ctx, font_size=16)
        self.lbl_res_dec = QLabel("")
        self.lbl_res_dec.setProperty("role", "mono")
        self.lbl_res_dec.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.lbl_res_dec.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        rc_lay.addWidget(res_hdr)
        rc_lay.addWidget(self.lbl_res_latex)
        rc_lay.addWidget(self.lbl_res_dec)
        right_lay.addWidget(self.result_card)
        right_lay.addStretch()

        splitter.addWidget(right_card)
        splitter.setSizes([380, 740])
        outer.addWidget(splitter, stretch=1)

        self.ctx.settings_changed.connect(self._re_evaluate_if_visible)

    def _refresh_list(self) -> None:
        cat = self.cb_category.currentText()
        q = self.ed_search.text().strip().lower()
        self._filtered = [
            f
            for f in FORMULAS
            if (cat == "All Categories" or f.category == cat)
            and (
                not q
                or q in f.name.lower()
                or q in f.category.lower()
                or q in f.notes.lower()
                or q in f.latex.lower()
            )
        ]
        self.list_formulas.blockSignals(True)
        self.list_formulas.clear()
        for entry in self._filtered:
            item = QListWidgetItem(f"{entry.name}\n  {entry.category}")
            self.list_formulas.addItem(item)
        self.list_formulas.blockSignals(False)

        if self._filtered:
            self.list_formulas.setCurrentRow(0)
            self._on_formula_selected(0)
        else:
            self._current_entry = None
            self.lbl_name.setText("No matching formulas")
            self.lbl_cat_badge.setText("")
            self.lbl_formula_latex.clear_display()
            self.lbl_notes.setText("Try another search term or select All Categories.")
            self.eval_section.hide()
            self.ref_action_row.hide()
            self.result_card.hide()

    def _clear_vars_form(self) -> None:
        while self.vars_form.rowCount() > 0:
            self.vars_form.removeRow(0)
        self._var_inputs.clear()

    def _on_formula_selected(self, row: int) -> None:
        if row < 0 or row >= len(self._filtered):
            return
        entry = self._filtered[row]
        self._current_entry = entry
        self.error_banner.clear_error()

        self.lbl_name.setText(entry.name)
        self.lbl_cat_badge.setText(entry.category)
        self.lbl_formula_latex.set_latex(entry.latex, entry.latex)
        self.lbl_notes.setText(entry.notes)

        self._clear_vars_form()
        has_eval = bool(entry.expr_template)
        self.eval_section.setVisible(has_eval)
        self.ref_action_row.setVisible(not has_eval)
        self.result_card.setVisible(has_eval)

        if has_eval:
            for var in entry.variables:
                ed = QLineEdit(var.default)
                ed.setProperty("role", "mono-input")
                ed.returnPressed.connect(self.evaluate_selected)
                self._var_inputs[var.symbol] = ed
                self.vars_form.addRow(f"{var.label}:", ed)
            self.evaluate_selected()

    def _build_substituted_expr(self) -> str:
        entry = self._current_entry
        if entry is None or not entry.expr_template:
            return ""
        expr = entry.expr_template
        for var in entry.variables:
            ed = self._var_inputs.get(var.symbol)
            val = ed.text().strip() if ed is not None else var.default
            val = val or "0"
            expr = re.sub(rf"\b{re.escape(var.symbol)}\b", f"({val})", expr)
        return expr

    def _re_evaluate_if_visible(self) -> None:
        if self.isVisible() and self._current_entry is not None and self._current_entry.expr_template:
            self.evaluate_selected()

    def evaluate_selected(self) -> None:
        entry = self._current_entry
        if entry is None or not entry.expr_template:
            return
        expr = self._build_substituted_expr()
        res = self.ctx.math_engine._eval_pure(expr)
        if not res.ok:
            self.error_banner.show_error(res.error_type or "Error", res.error_message)
            self.lbl_res_latex.clear_display()
            self.lbl_res_dec.setText("")
            return
        self.error_banner.clear_error()
        self.lbl_res_latex.set_latex(res.exact_latex or res.decimal_str, res.decimal_str)
        self.lbl_res_dec.setText(f"≈ {res.decimal_str}")

    def _send_to_calculator(self) -> None:
        expr = self._build_substituted_expr()
        if not expr:
            return
        self.ctx.navigate_to_mode.emit("calc")
        self.ctx.insert_expression_requested.emit(expr)

    def _copy_latex(self) -> None:
        if self._current_entry is None:
            return
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(self._current_entry.latex)
