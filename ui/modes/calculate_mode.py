"""Mode 1: Calculate & Calculus Mode for PyClassWiz Pro."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from core.math_engine import VARIABLE_NAMES, MathResult
from core.worker import serialize_engine_state
from ui.widgets import AsyncTaskRunner, ErrorBanner, NaturalDisplayWidget

if TYPE_CHECKING:
    from ui.main_window import AppContext


class CalcPromptDialog(QDialog):
    """Interactive CALC dialog prompting user values for all free variables in an expression."""

    def __init__(self, expr_str: str, variables: list[str], ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("CALC — Substitute Variables")
        self.resize(420, 260)
        self.inputs: dict[str, QLineEdit] = {}

        lay = QVBoxLayout(self)
        lbl = QLabel(f"Expression:  {expr_str}")
        lbl.setProperty("role", "mono")
        lbl.setWordWrap(True)
        lay.addWidget(lbl)

        form = QFormLayout()
        for var in variables:
            default_val = "0"
            if var.upper() in ctx.math_engine.variables:
                default_val = str(ctx.math_engine.variables[var.upper()])
            ed = QLineEdit(default_val)
            self.inputs[var] = ed
            form.addRow(f"{var} =", ed)
        lay.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def values(self) -> dict[str, str]:
        return {k: w.text().strip() or "0" for k, w in self.inputs.items()}


class SolvePromptDialog(QDialog):
    """Interactive SOLVE dialog for numerical/exact root finding."""

    def __init__(self, initial_eq: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("SOLVE — Numerical Equation Solver")
        self.resize(440, 220)

        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.ed_eq = QLineEdit(initial_eq if "=" in initial_eq else (f"{initial_eq} = 0" if initial_eq else "x^2 - 2 = 0"))
        self.ed_var = QLineEdit("x")
        self.ed_guess = QLineEdit("1.0")
        form.addRow("Equation:", self.ed_eq)
        form.addRow("Solve for:", self.ed_var)
        form.addRow("Initial guess:", self.ed_guess)
        lay.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)


class CalculusPromptDialog(QDialog):
    """Prompt dialog for Derivative (d/dx), Integral (∫), or Summation (Σ)."""

    def __init__(self, kind: str, initial_expr: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.kind = kind
        titles = {
            "diff": "Differentiation  d/dx",
            "int": "Integration  ∫ f(x) dx",
            "sum": "Summation  Σ f(k)",
        }
        self.setWindowTitle(titles.get(kind, "Calculus"))
        self.resize(440, 250)

        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.ed_expr = QLineEdit(initial_expr or ("k^2" if kind == "sum" else "x^3 - 2*x"))
        self.ed_var = QLineEdit("k" if kind == "sum" else "x")
        form.addRow("Expression:", self.ed_expr)
        form.addRow("Variable:", self.ed_var)

        self.ed_lower = QLineEdit("1" if kind == "sum" else "0")
        self.ed_upper = QLineEdit("10" if kind == "sum" else "pi")
        self.ed_point = QLineEdit("")
        self.chk_definite = QCheckBox("Definite integral (with limits a, b)")
        self.chk_definite.setChecked(True)

        if kind == "diff":
            self.ed_point.setPlaceholderText("Optional evaluation point (blank = symbolic)")
            form.addRow("Evaluate at:", self.ed_point)
        elif kind == "int":
            form.addRow(self.chk_definite)
            form.addRow("Lower limit a:", self.ed_lower)
            form.addRow("Upper limit b:", self.ed_upper)
            self.chk_definite.toggled.connect(self.ed_lower.setEnabled)
            self.chk_definite.toggled.connect(self.ed_upper.setEnabled)
        elif kind == "sum":
            form.addRow("Start (a):", self.ed_lower)
            form.addRow("End (b):", self.ed_upper)

        lay.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)


class CalculateModeWidget(QWidget):
    """Mode 1: Full CASIO fx-991ARX ClassWiz Calculate, Calculus, CALC, SOLVE & History panel."""

    _CHAIN_TOKENS = frozenset({"+", "−", "-", "×", "*", "÷", "/", "^", "²", "³", "⁻¹", "!", "%", "×10^("})

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._replay_idx: int = -1
        self._active_runner: AsyncTaskRunner | None = None
        self._pending_task_meta: dict[str, Any] = {}
        self._keypad_buttons: list[QPushButton] = []
        self._shift_bindings: list[tuple[QPushButton, dict[tuple[bool, bool], tuple[str, str]]]] = []
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(140)
        self._preview_timer.timeout.connect(self._update_live_preview)
        self._build_ui()
        self._connect_signals()

    def _display(self) -> NaturalDisplayWidget | None:
        win = self.window()
        disp = getattr(win, "natural_display", None)
        return disp if isinstance(disp, NaturalDisplayWidget) else None

    @property
    def ed_expr(self) -> QLineEdit:
        disp = self._display()
        if disp is not None:
            return disp.expr_input
        raise RuntimeError("NaturalDisplayWidget not attached")

    def _expr_text(self) -> str:
        disp = self._display()
        return disp.expression_text().strip() if disp is not None else ""

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 4, 12, 12)
        outer.setSpacing(8)

        self.error_banner = ErrorBanner(self)
        outer.addWidget(self.error_banner)

        splitter = QSplitter(Qt.Orientation.Horizontal)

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

        row_calc = QHBoxLayout()
        row_calc.setSpacing(6)
        calc_actions = [
            ("∫dx", lambda: self._open_calculus_dialog("int")),
            ("d/dx", lambda: self._open_calculus_dialog("diff")),
            ("Σ", lambda: self._open_calculus_dialog("sum")),
            ("CALC", self._open_calc_dialog),
            ("SOLVE", self._open_solve_dialog),
            ("FACT", self._run_fact_and_publish),
            ("° ′ ″", self._insert_dms_template),
        ]
        for label, cb in calc_actions:
            b = _make_key(label, "tool")
            b.clicked.connect(cb)
            row_calc.addWidget(b)
        kp_lay.addLayout(row_calc, stretch=1)

        func_grid = QGridLayout()
        func_grid.setSpacing(6)

        self.btn_2nd = _make_key("2nd", "func", checkable=True)
        self.btn_2nd.setToolTip("Toggle secondary / inverse functions")
        self.btn_2nd.toggled.connect(self._update_shift_labels)
        func_grid.addWidget(self.btn_2nd, 0, 0)

        self.btn_hyp = _make_key("Hyp", "func", checkable=True)
        self.btn_hyp.setToolTip("Toggle hyperbolic functions")
        self.btn_hyp.toggled.connect(self._update_shift_labels)
        func_grid.addWidget(self.btn_hyp, 0, 1)

        shiftable_specs: list[tuple[int, int, dict[tuple[bool, bool], tuple[str, str]]]] = [
            (0, 2, {
                (False, False): ("sin", "sin("), (True, False): ("sin⁻¹", "sin⁻¹("),
                (False, True): ("sinh", "sinh("), (True, True): ("sinh⁻¹", "sinh⁻¹("),
            }),
            (0, 3, {
                (False, False): ("cos", "cos("), (True, False): ("cos⁻¹", "cos⁻¹("),
                (False, True): ("cosh", "cosh("), (True, True): ("cosh⁻¹", "cosh⁻¹("),
            }),
            (0, 4, {
                (False, False): ("tan", "tan("), (True, False): ("tan⁻¹", "tan⁻¹("),
                (False, True): ("tanh", "tanh("), (True, True): ("tanh⁻¹", "tanh⁻¹("),
            }),
            (0, 5, {(False, False): ("ln", "ln("), (True, False): ("eˣ", "e^(")}),
            (0, 6, {(False, False): ("log₁₀", "log₁₀("), (True, False): ("10ˣ", "10^(")}),
            (0, 7, {(False, False): ("xʸ", "^"), (True, False): ("ʸ√x", "root(")}),
            (1, 0, {(False, False): ("x²", "²"), (True, False): ("x³", "³")}),
            (1, 1, {(False, False): ("√", "√("), (True, False): ("³√", "³√(")}),
            (1, 2, {(False, False): ("x⁻¹", "⁻¹"), (True, False): ("x!", "!")}),
            (1, 3, {(False, False): ("|x|", "abs("), (True, False): ("Rnd(", "Rnd(")}),
            (1, 4, {(False, False): ("π", "π"), (True, False): ("e", "e")}),
            (1, 5, {(False, False): ("nCr", "nCr("), (True, False): ("nPr", "nPr(")}),
            (1, 6, {(False, False): ("(", "("), (True, False): ("Pol(", "Pol(")}),
            (1, 7, {(False, False): (")", ")"), (True, False): ("Rec(", "Rec(")}),
        ]
        for r, c, mapping in shiftable_specs:
            lbl0, _tok0 = mapping[(False, False)]
            b = _make_key(lbl0, "func")
            self._shift_bindings.append((b, mapping))
            b.clicked.connect(lambda checked=False, btn=b: self._insert_shift_token(btn))
            func_grid.addWidget(b, r, c)

        si_mem_row: list[tuple[int, str, str, str, str]] = [
            (0, "k", "k", "func", "kilo (10³)"),
            (1, "M", "M", "func", "mega (10⁶)"),
            (2, "m", "m", "func", "milli (10⁻³)"),
            (3, "µ", "µ", "func", "micro (10⁻⁶)"),
            (4, "n", "n", "func", "nano (10⁻⁹)"),
            (5, "p", "p", "func", "pico (10⁻¹²)"),
            (6, "M+", "__M_ADD__", "mem", "Add to memory M"),
            (7, "M-", "__M_SUB__", "mem", "Subtract from memory M"),
        ]
        for c, label, token, role, tip in si_mem_row:
            b = _make_key(label, role)
            b.setToolTip(tip)
            if token == "__M_ADD__":
                b.clicked.connect(self._memory_add)
            elif token == "__M_SUB__":
                b.clicked.connect(self._memory_sub)
            else:
                b.clicked.connect(lambda checked=False, t=token: self._insert_token(t))
            func_grid.addWidget(b, 2, c)
        kp_lay.addLayout(func_grid, stretch=3)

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
            (4, 0, "x", "x", "func"), (4, 1, "y", "y", "func"), (4, 2, "%", "%", "func"),
            (4, 3, ",", ",", "func"), (4, 4, "×10ˣ", "×10^(", "func"),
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

        splitter.addWidget(keypad_card)

        hist_card = QFrame()
        hist_card.setProperty("role", "card")
        hist_lay = QVBoxLayout(hist_card)
        hist_lay.setContentsMargins(10, 10, 10, 10)
        hist_lay.setSpacing(6)

        hist_hdr = QHBoxLayout()
        lbl_hist = QLabel("History")
        lbl_hist.setProperty("role", "section-title")
        btn_clear_hist = QPushButton("Clear")
        btn_clear_hist.setProperty("role", "pill")
        btn_clear_hist.clicked.connect(self._clear_history)
        hist_hdr.addWidget(lbl_hist)
        hist_hdr.addStretch()
        hist_hdr.addWidget(btn_clear_hist)
        hist_lay.addLayout(hist_hdr)

        self.history_list = QListWidget()
        self.history_list.setToolTip("Click to edit expression; double-click to insert result")
        self.history_list.setAlternatingRowColors(True)
        self.history_list.itemClicked.connect(self._on_history_clicked)
        self.history_list.itemDoubleClicked.connect(self._on_history_double_clicked)
        hist_lay.addWidget(self.history_list, stretch=1)

        splitter.addWidget(hist_card)
        splitter.setSizes([820, 340])
        outer.addWidget(splitter, stretch=1)

        undo_sc = QShortcut(QKeySequence("Ctrl+Shift+Z"), self)
        undo_sc.activated.connect(self.perform_undo)

    def _connect_signals(self) -> None:
        self.ctx.insert_expression_requested.connect(self._on_external_insert)
        self.ctx.settings_changed.connect(self._refresh_history_formatting)

    def _on_external_insert(self, token: str) -> None:
        if self.isVisible():
            self._insert_token(token)

    def on_display_evaluate(self) -> None:
        self.evaluate_current()

    def on_display_text_edited(self, _text: str) -> None:
        self._preview_timer.start()

    def on_display_clear(self) -> None:
        self._all_clear()

    def on_display_cancel(self) -> None:
        self._cancel_async_task()

    def _active_shift_entry(self, mapping: dict[tuple[bool, bool], tuple[str, str]]) -> tuple[str, str]:
        s2 = self.btn_2nd.isChecked()
        hyp = self.btn_hyp.isChecked()
        if (s2, hyp) in mapping:
            return mapping[(s2, hyp)]
        if (s2, False) in mapping:
            return mapping[(s2, False)]
        return mapping[(False, False)]

    def _update_shift_labels(self) -> None:
        for btn, mapping in self._shift_bindings:
            lbl, _tok = self._active_shift_entry(mapping)
            btn.setText(lbl)

    def _insert_shift_token(self, btn: QPushButton) -> None:
        for b, mapping in self._shift_bindings:
            if b is btn:
                _lbl, tok = self._active_shift_entry(mapping)
                self._insert_token(tok)
                return

    def _update_live_preview(self) -> None:
        disp = self._display()
        if disp is None or not disp.is_composing():
            return
        raw = disp.expr_input.text().strip()
        if not raw or len(raw) > 80 or self._is_heavy_expression(raw):
            disp.show_live_answer("")
            return
        if any(tok in raw for tok in ("=", "->", "→", ":", "Ran")):
            disp.show_live_answer("")
            return
        res = self.ctx.math_engine._eval_pure(raw)
        if res.ok and res.decimal_str:
            disp.show_live_answer(res.decimal_str)
        else:
            disp.show_live_answer("")

    def _insert_token(self, token: str) -> None:
        disp = self._display()
        if disp is not None:
            disp.insert_token(token, is_operator=(token in self._CHAIN_TOKENS))

    def _insert_dms_template(self) -> None:
        txt = self._expr_text()
        if "°" not in txt:
            self._insert_token("°")
        elif "'" not in txt:
            self._insert_token("'")
        else:
            self._insert_token('"')

    def _backspace(self) -> None:
        disp = self._display()
        if disp is not None:
            disp.backspace()

    def _all_clear(self) -> None:
        self.error_banner.clear_error()
        disp = self._display()
        if disp is not None:
            disp.all_clear()

    @staticmethod
    def _is_heavy_expression(raw: str) -> bool:
        return bool(re.search(r"\b(?:integrate|solve|Sum|sum|diff|simplify)\s*\(", raw))

    def _start_async_math(
        self,
        fn_name: str,
        payload: dict[str, Any],
        *,
        sync_state: bool = False,
        record_history: bool = True,
        set_expr: str | None = None,
    ) -> None:
        if self._active_runner is not None and self._active_runner.isRunning():
            return
        full_payload = dict(payload)
        full_payload["state"] = serialize_engine_state(self.ctx.math_engine)
        self._pending_task_meta = {
            "sync_state": sync_state,
            "record_history": record_history,
            "set_expr": set_expr,
        }
        disp = self._display()
        if disp is not None:
            disp.set_busy(True)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        runner = AsyncTaskRunner(fn_name, full_payload, timeout_s=5.0, parent=self)
        runner.finished_payload.connect(self._on_async_math_finished)
        runner.finished.connect(runner.deleteLater)
        self._active_runner = runner
        runner.start()

    def _cancel_async_task(self) -> None:
        if self._active_runner is not None and self._active_runner.isRunning():
            self._active_runner.cancel()

    def _on_async_math_finished(self, data: dict[str, Any]) -> None:
        QApplication.restoreOverrideCursor()
        disp = self._display()
        if disp is not None:
            disp.set_busy(False)
        self._active_runner = None
        meta = self._pending_task_meta
        self._pending_task_meta = {}

        res: MathResult = data.get("result") or MathResult(
            ok=False, error_type="Math Error", error_message="Empty worker response."
        )
        if res.ok:
            if meta.get("record_history"):
                self.ctx.math_engine._push_undo_state()
                self.ctx.math_engine.history.append(res)
            if meta.get("sync_state"):
                if "ans" in data and data["ans"] is not None:
                    self.ctx.math_engine.ans = data["ans"]
                if "variables" in data and isinstance(data["variables"], dict):
                    self.ctx.math_engine.variables.update(data["variables"])
            if meta.get("set_expr") and disp is not None:
                disp.expr_input.setText(meta["set_expr"])
        self._handle_math_result(res)

    def evaluate_current(self) -> None:
        raw = self._expr_text()
        if not raw:
            return
        if self._is_heavy_expression(raw):
            self._start_async_math("evaluate", {"raw_input": raw}, sync_state=True, record_history=True)
            return
        res = self.ctx.math_engine.evaluate(raw, record_history=True)
        self._handle_math_result(res)

    def _handle_math_result(self, res: MathResult) -> None:
        if not res.ok:
            self.error_banner.show_error(res.error_type or "Error", res.error_message)
            self.ctx.result_published.emit(res)
            return

        self.error_banner.clear_error()
        self._append_history_item(res)
        self._replay_idx = len(self.ctx.math_engine.history) - 1
        self.ctx.variables_changed.emit()
        self.ctx.result_published.emit(res)

    def _append_history_item(self, res: MathResult) -> None:
        item = QListWidgetItem(f"{res.input_str}\n  = {res.decimal_str}")
        item.setData(Qt.ItemDataRole.UserRole, res.input_str)
        item.setData(Qt.ItemDataRole.UserRole + 1, res.decimal_str)
        self.history_list.addItem(item)
        self.history_list.scrollToBottom()

    def _refresh_history_formatting(self) -> None:
        self.history_list.clear()
        for res in self.ctx.math_engine.history:
            updated = self.ctx.math_engine.format_existing_result(res)
            self._append_history_item(updated)

    def _on_history_clicked(self, item: QListWidgetItem) -> None:
        expr = item.data(Qt.ItemDataRole.UserRole)
        disp = self._display()
        if expr and disp is not None:
            disp.set_expression(expr)

    def _on_history_double_clicked(self, item: QListWidgetItem) -> None:
        val_str = item.data(Qt.ItemDataRole.UserRole + 1)
        if val_str:
            self._insert_token(val_str.replace("*10^", "×10^"))

    def _clear_history(self) -> None:
        self.ctx.math_engine.history.clear()
        self.history_list.clear()
        self._replay_idx = -1

    def step_replay(self, direction: int) -> None:
        hist = self.ctx.math_engine.history
        if not hist:
            return
        if self._replay_idx < 0:
            self._replay_idx = len(hist) - 1
        else:
            self._replay_idx = max(0, min(len(hist) - 1, self._replay_idx + direction))
        item = hist[self._replay_idx]
        disp = self._display()
        if disp is not None:
            disp.expr_input.setText(item.input_str)
        self.ctx.result_published.emit(item)

    def perform_undo(self) -> None:
        if self.ctx.math_engine.undo():
            self._refresh_history_formatting()
            self.ctx.variables_changed.emit()
            disp = self._display()
            if self.ctx.math_engine.history:
                last = self.ctx.math_engine.history[-1]
                if disp is not None:
                    disp.expr_input.setText(last.input_str)
                self.ctx.result_published.emit(last)
            else:
                self.ctx.result_published.emit(
                    self.ctx.math_engine.describe("0", self.ctx.math_engine.ans)
                )
            self.error_banner.clear_error()

    def perform_fact(self) -> tuple[bool, str, str] | None:
        return self.ctx.math_engine.prime_factorize(self.ctx.math_engine.ans)

    def _run_fact_and_publish(self) -> None:
        raw = self._expr_text()
        disp = self._display()
        if raw and disp is not None and disp.is_composing():
            res = self.ctx.math_engine.evaluate(raw, record_history=True)
            if not res.ok:
                self._handle_math_result(res)
                return
            self._handle_math_result(res)
        ok, plain, ltx = self.ctx.math_engine.prime_factorize(self.ctx.math_engine.ans)
        if not ok:
            self.error_banner.show_error("Domain Error", plain)
            return
        self.error_banner.clear_error()
        if disp is not None:
            disp.show_custom_fact(str(self.ctx.math_engine.ans), plain, ltx)

    def _memory_add(self) -> None:
        disp = self._display()
        raw = disp.expr_input.text().strip() if (disp is not None and disp.is_composing()) else None
        res = self.ctx.math_engine.memory_add(raw or None)
        if not res.ok:
            self.error_banner.show_error(res.error_type or "Error", res.error_message)
        else:
            self.error_banner.clear_error()
            self.ctx.variables_changed.emit()
            self.ctx.result_published.emit(res)

    def _memory_sub(self) -> None:
        disp = self._display()
        raw = disp.expr_input.text().strip() if (disp is not None and disp.is_composing()) else None
        res = self.ctx.math_engine.memory_sub(raw or None)
        if not res.ok:
            self.error_banner.show_error(res.error_type or "Error", res.error_message)
        else:
            self.error_banner.clear_error()
            self.ctx.variables_changed.emit()
            self.ctx.result_published.emit(res)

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

    def _open_calc_dialog(self) -> None:
        expr_str = self._expr_text()
        if not expr_str:
            self.error_banner.show_error("Syntax Error", "Enter an expression containing variables (e.g. A*x^2 + B) first.")
            return
        vars_found = self.ctx.math_engine.extract_free_variables(expr_str)
        if not vars_found:
            self.evaluate_current()
            return
        dlg = CalcPromptDialog(expr_str, vars_found, self.ctx, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            res = self.ctx.math_engine.calc_with_values(expr_str, dlg.values())
            self._handle_math_result(res)

    def _open_solve_dialog(self) -> None:
        dlg = SolvePromptDialog(self._expr_text(), self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            eq_str = dlg.ed_eq.text().strip()
            var_name = dlg.ed_var.text().strip() or "x"
            try:
                guess = float(dlg.ed_guess.text().strip() or "0")
            except ValueError:
                self.error_banner.show_error("Syntax Error", "Initial guess must be a valid number.")
                return
            self._start_async_math(
                "solve_equation",
                {"eq_str": eq_str, "var_name": var_name, "initial_guess": guess},
                sync_state=True,
                record_history=True,
                set_expr=eq_str,
            )

    def _open_calculus_dialog(self, kind: str) -> None:
        dlg = CalculusPromptDialog(kind, self._expr_text(), self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        expr = dlg.ed_expr.text().strip()
        var = dlg.ed_var.text().strip() or "x"
        if kind == "diff":
            pt = dlg.ed_point.text().strip() or None
            call_str = f"diff({expr}, {var}, {pt})" if pt else f"diff({expr}, {var})"
            self._start_async_math(
                "differentiate",
                {"expr_str": expr, "var_name": var, "eval_at": pt},
                sync_state=False,
                record_history=True,
                set_expr=call_str,
            )
        elif kind == "int":
            if dlg.chk_definite.isChecked():
                a = dlg.ed_lower.text().strip() or "0"
                b = dlg.ed_upper.text().strip() or "1"
                call_str = f"integrate({expr}, {var}, {a}, {b})"
                self._start_async_math(
                    "integrate",
                    {"expr_str": expr, "var_name": var, "lower": a, "upper": b},
                    sync_state=False,
                    record_history=True,
                    set_expr=call_str,
                )
            else:
                call_str = f"integrate({expr}, {var})"
                self._start_async_math(
                    "integrate",
                    {"expr_str": expr, "var_name": var, "lower": None, "upper": None},
                    sync_state=False,
                    record_history=True,
                    set_expr=call_str,
                )
        else:
            a = dlg.ed_lower.text().strip() or "1"
            b = dlg.ed_upper.text().strip() or "10"
            call_str = f"Sum({expr}, {var}, {a}, {b})"
            self._start_async_math(
                "evaluate",
                {"raw_input": call_str},
                sync_state=True,
                record_history=True,
                set_expr=call_str,
            )