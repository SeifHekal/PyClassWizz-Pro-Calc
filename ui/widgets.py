"""Reusable UI components for PyClassWiz Pro:
- ErrorBanner: consistent, non-intrusive error display
- LatexLabel: crisp LaTeX pixmap display with plain-text fallback
- NaturalDisplayWidget: Natural Textbook Display bar with S<=>D, DMS, FACT, UNDO, and Replay
"""

from __future__ import annotations

import threading
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QEvent, QSize, Qt, QThread, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QCompleter,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.math_engine import VARIABLE_NAMES, MathResult
from ui.animations import animate_banner_hide, animate_banner_show
from ui.icons import get_icon
from ui.theme import colors, current_theme, repolish

if TYPE_CHECKING:
    from ui.main_window import AppContext


class ErrorBanner(QFrame):
    """Graceful inline error banner without crashing or modal spam."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ErrorBanner")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 4, 8, 4)
        self.lbl_msg = QLabel("")
        self.lbl_msg.setWordWrap(True)
        self.btn_close = QPushButton("")
        self.btn_close.setAccessibleName("Dismiss Error")
        self.btn_close.setIconSize(QSize(14, 14))
        self.btn_close.setIcon(get_icon("x", colors(current_theme())["red"], 14))
        self.btn_close.setFixedSize(22, 22)
        self.btn_close.clicked.connect(self.clear_error)
        lay.addWidget(self.lbl_msg, stretch=1)
        lay.addWidget(self.btn_close)
        self.hide()

    def show_error(self, error_type: str, message: str) -> None:
        prefix = f"{error_type}: " if error_type else ""
        self.lbl_msg.setText(f"{prefix}{message}")
        self.btn_close.setIcon(get_icon("x", colors(current_theme())["red"], 14))
        animate_banner_show(self)

    def clear_error(self) -> None:
        self.lbl_msg.clear()
        animate_banner_hide(self)


class LatexLabel(QLabel):
    """Displays LaTeX rendered via AppContext.render_latex_pixmap with automatic theme refresh."""

    def __init__(self, ctx: AppContext, font_size: int = 16, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.font_size = font_size
        self._latex = ""
        self._fallback = ""
        self.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.ctx.theme_changed.connect(self._on_theme_changed)

    def set_latex(self, latex: str, fallback_text: str = "") -> None:
        self._latex = latex.strip()
        self._fallback = fallback_text
        self._render()

    def clear_display(self) -> None:
        self._latex = ""
        self._fallback = ""
        self.clear()

    def _on_theme_changed(self, _theme: str) -> None:
        if self._latex:
            self._render()

    def _render(self) -> None:
        if not self._latex:
            self.setPixmap(self.ctx.render_latex_pixmap("", self.font_size))
            self.setText(self._fallback)
            return
        pix = self.ctx.render_latex_pixmap(self._latex, font_size=self.font_size)
        if not pix.isNull():
            self.setText("")
            self.setPixmap(pix)
        else:
            self.setPixmap(pix)
            self.setText(self._fallback or self._latex)


class NaturalDisplayWidget(QFrame):
    """Unified single-screen calculator display supporting:
    - Composing state (Page 0): direct borderless pretty-math input with subtle live answer below.
    - Result state (Page 1): crisp LaTeX output with S<=>D, DMS, Rect<=>Polar, FACT, UNDO, and Replay.
    """

    sd_toggled = Signal(bool)
    undo_requested = Signal()
    replay_prev_requested = Signal()
    replay_next_requested = Signal()
    fact_requested = Signal()
    expression_edited = Signal(str)
    evaluate_requested = Signal()
    clear_requested = Signal()
    cancel_requested = Signal()

    _CHAIN_OPERATORS = frozenset({"+", "-", "−", "*", "×", "/", "÷", "^", "!", "%", "∠", "∥"})

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.setProperty("role", "display-lcd")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._interactive = False
        self._is_decimal_mode = False
        self._show_dms = False
        self._show_polar = False
        self._last_result: MathResult | None = None
        self._last_editable_expr: str = ""

        main_lay = QVBoxLayout(self)
        main_lay.setContentsMargins(14, 8, 14, 8)
        main_lay.setSpacing(4)

        top_row = QHBoxLayout()
        top_row.setSpacing(6)

        self.lbl_expr_echo = QLabel("Ready")
        self.lbl_expr_echo.setProperty("role", "display-echo")
        self.lbl_expr_echo.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.lbl_expr_echo.installEventFilter(self)
        top_row.addWidget(self.lbl_expr_echo, stretch=1)

        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setProperty("role", "danger")
        self.btn_cancel.clicked.connect(self.cancel_requested.emit)
        self.btn_cancel.hide()

        self.btn_replay_prev = QPushButton("Prev")
        self.btn_replay_prev.setAccessibleName("Previous Expression")
        self.btn_replay_prev.setProperty("role", "pill")
        self.btn_replay_prev.setIconSize(QSize(13, 13))
        self.btn_replay_prev.setToolTip("Multi-Replay Previous (Up Arrow)")
        self.btn_replay_prev.clicked.connect(self.replay_prev_requested.emit)

        self.btn_replay_next = QPushButton("Next")
        self.btn_replay_next.setAccessibleName("Next Expression")
        self.btn_replay_next.setProperty("role", "pill")
        self.btn_replay_next.setIconSize(QSize(13, 13))
        self.btn_replay_next.setToolTip("Multi-Replay Next (Down Arrow)")
        self.btn_replay_next.clicked.connect(self.replay_next_requested.emit)

        self.btn_undo = QPushButton("Undo")
        self.btn_undo.setAccessibleName("Undo")
        self.btn_undo.setProperty("role", "pill")
        self.btn_undo.setIconSize(QSize(13, 13))
        self.btn_undo.setToolTip("Undo last state change (Ctrl+Shift+Z)")
        self.btn_undo.clicked.connect(self.undo_requested.emit)

        self.btn_fact = QPushButton("FACT")
        self.btn_fact.setProperty("role", "pill")
        self.btn_fact.setToolTip("Prime Factorization of integer result")
        self.btn_fact.clicked.connect(self.fact_requested.emit)

        self.btn_polar = QPushButton("r∠θ")
        self.btn_polar.setAccessibleName("Toggle Rectangular or Polar")
        self.btn_polar.setProperty("role", "pill")
        self.btn_polar.setCheckable(True)
        self.btn_polar.setToolTip("Toggle Rectangular ⇔ Polar / Phasor display")
        self.btn_polar.clicked.connect(self._toggle_polar)
        self.btn_polar.hide()

        self.btn_dms = QPushButton("° ′ ″")
        self.btn_dms.setAccessibleName("Toggle DMS display")
        self.btn_dms.setProperty("role", "pill")
        self.btn_dms.setCheckable(True)
        self.btn_dms.setToolTip("Toggle DMS Sexagesimal display")
        self.btn_dms.clicked.connect(self._toggle_dms)

        self.btn_sd = QPushButton("S⇔D")
        self.btn_sd.setAccessibleName("Toggle Exact or Decimal")
        self.btn_sd.setProperty("role", "pill")
        self.btn_sd.setCheckable(True)
        self.btn_sd.setToolTip("Toggle Symbolic Exact ⇔ Decimal Approximation")
        self.btn_sd.clicked.connect(self._toggle_sd)

        for btn in (
            self.btn_cancel,
            self.btn_replay_prev,
            self.btn_replay_next,
            self.btn_undo,
            self.btn_fact,
            self.btn_polar,
            self.btn_dms,
            self.btn_sd,
        ):
            top_row.addWidget(btn)

        main_lay.addLayout(top_row)

        # Dual-page main display: Page 0 = live composing input, Page 1 = evaluated LaTeX result
        self.display_stack = QStackedWidget()
        self.display_stack.setFixedHeight(72)
        self.display_stack.setProperty("transparent", True)

        # Page 0: Composing View
        compose_page = QWidget()
        compose_page.setProperty("transparent", True)
        cp_lay = QHBoxLayout(compose_page)
        cp_lay.setContentsMargins(2, 0, 2, 0)

        self.expr_input = QLineEdit()
        self.expr_input.setObjectName("CalcDisplayInput")
        self.expr_input.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.expr_input.setPlaceholderText("0")
        self.expr_input.setFrame(False)
        self.expr_input.installEventFilter(self)

        completer = QCompleter(
            [
                "sin(", "cos(", "tan(", "sin⁻¹(", "cos⁻¹(", "tan⁻¹(",
                "sinh(", "cosh(", "tanh(", "sinh⁻¹(", "cosh⁻¹(", "tanh⁻¹(",
                "ln(", "log₁₀(", "log2(", "logbase(", "exp(",
                "√(", "³√(", "root(", "abs(", "floor(", "ceil(",
                "conj(", "arg(", "Re(", "Im(", "phasor(", "parallel(",
                "nPr(", "nCr(", "gcd(", "lcm(", "mod(", "Rnd(",
                "integrate(", "diff(", "Sum(", "Pol(", "Rec(", "RanInt(",
                "Ans", "π", *VARIABLE_NAMES,
            ],
            self,
        )
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.expr_input.setCompleter(completer)
        self.expr_input.textChanged.connect(self._on_expr_text_changed)
        cp_lay.addWidget(self.expr_input, stretch=1)
        self.display_stack.addWidget(compose_page)

        # Page 1: Result View
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setProperty("transparent", True)

        scroll_body = QWidget()
        scroll_body.setProperty("transparent", True)
        sb_lay = QHBoxLayout(scroll_body)
        sb_lay.setContentsMargins(2, 0, 2, 0)

        self.lbl_badge_mode = QLabel("EXACT")
        self.lbl_badge_mode.setProperty("role", "badge")
        self.lbl_badge_mode.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        self.lbl_latex_out = LatexLabel(ctx, font_size=18)
        self.lbl_latex_out.set_latex("0", "0")

        sb_lay.addWidget(self.lbl_badge_mode, alignment=Qt.AlignmentFlag.AlignVCenter)
        sb_lay.addStretch()
        sb_lay.addWidget(self.lbl_latex_out)

        self.scroll.setWidget(scroll_body)
        self.display_stack.addWidget(self.scroll)
        self.display_stack.setCurrentIndex(1)
        main_lay.addWidget(self.display_stack)

        self.lbl_sub_out = QLabel("")
        self.lbl_sub_out.setProperty("role", "display-sub")
        self.lbl_sub_out.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.lbl_sub_out.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        main_lay.addWidget(self.lbl_sub_out)

        self.ctx.settings_changed.connect(self._on_settings_changed)
        self.ctx.theme_changed.connect(self._refresh_icons)
        self._refresh_icons()

    def _refresh_icons(self, *_args: object) -> None:
        blue = colors(self.ctx.theme)["blue"]
        self.btn_replay_prev.setIcon(get_icon("chevron-up", blue, 13))
        self.btn_replay_next.setIcon(get_icon("chevron-down", blue, 13))
        self.btn_undo.setIcon(get_icon("undo-2", blue, 13))

    def is_composing(self) -> bool:
        return self.display_stack.currentIndex() == 0

    def set_interactive(self, enabled: bool) -> None:
        self._interactive = enabled
        self.lbl_expr_echo.setCursor(
            Qt.CursorShape.PointingHandCursor if enabled else Qt.CursorShape.ArrowCursor
        )
        if not enabled:
            self.display_stack.setCurrentIndex(1)
            self.set_busy(False)
        elif self._last_result is None:
            self.display_stack.setCurrentIndex(0)

    def focus_input(self) -> None:
        if not self._interactive:
            return
        if self.is_composing():
            self.expr_input.setFocus()
        else:
            self.setFocus()

    def expression_text(self) -> str:
        if self.is_composing():
            return self.expr_input.text()
        return self._last_editable_expr or self.expr_input.text()

    def set_expression(self, text: str, *, focus: bool = True) -> None:
        self.begin_composing(text, focus=focus)

    def begin_composing(self, text: str | None = None, *, focus: bool = True) -> None:
        self.display_stack.setCurrentIndex(0)
        if text is not None:
            self.expr_input.setText(text)
            self.expr_input.setCursorPosition(len(text))
        if not self.expr_input.text().strip():
            self.lbl_sub_out.setText("")
        if focus and self._interactive:
            self.expr_input.setFocus()

    def insert_token(self, token: str, *, is_operator: bool = False) -> None:
        if not self.is_composing():
            if is_operator:
                self.begin_composing(f"Ans{token}")
            else:
                self.begin_composing(token)
            return
        self.expr_input.insert(token)
        if self._interactive:
            self.expr_input.setFocus()

    def backspace(self) -> None:
        if not self.is_composing():
            self.begin_composing(self._last_editable_expr)
            return
        self.expr_input.backspace()
        if self._interactive:
            self.expr_input.setFocus()

    def all_clear(self) -> None:
        self._last_editable_expr = ""
        self.expr_input.clear()
        self.lbl_expr_echo.setText("Ready")
        self.lbl_sub_out.setText("")
        self.btn_polar.hide()
        if self._interactive:
            self.display_stack.setCurrentIndex(0)
            self.expr_input.setFocus()
        else:
            self._last_result = None
            self._refresh_view()

    def set_busy(self, busy: bool) -> None:
        self.btn_cancel.setVisible(busy)
        self.expr_input.setEnabled(not busy)
        if busy:
            self.lbl_expr_echo.setText("Calculating…")

    def show_live_answer(self, text: str) -> None:
        if not self.is_composing():
            return
        self.lbl_sub_out.setText(f"= {text}" if text else "")

    def show_preview(self, preview_text: str) -> None:
        self.show_live_answer(preview_text)

    def _on_expr_text_changed(self, text: str) -> None:
        if self._interactive and self.is_composing():
            if not text.strip():
                self.lbl_sub_out.setText("")
            self.expression_edited.emit(text)

    def eventFilter(self, obj: object, event: object) -> bool:
        if obj is getattr(self, "lbl_expr_echo", None) and isinstance(event, QEvent):
            if event.type() == QEvent.Type.MouseButtonPress and self._interactive and not self.is_composing():
                if self._last_editable_expr:
                    self.begin_composing(self._last_editable_expr)
                    return True
        if obj is getattr(self, "expr_input", None) and isinstance(event, QKeyEvent) and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            mods = event.modifiers()
            if key == Qt.Key.Key_Up:
                self.replay_prev_requested.emit()
                return True
            if key == Qt.Key.Key_Down:
                self.replay_next_requested.emit()
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.evaluate_requested.emit()
                return True
            if key == Qt.Key.Key_Escape:
                self.clear_requested.emit()
                return True
            if not (mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)):
                ch = event.text()
                if ch == "*":
                    self.expr_input.insert("×")
                    return True
                if ch == "/":
                    self.expr_input.insert("÷")
                    return True
        return super().eventFilter(obj, event)  # type: ignore[arg-type]

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if self._interactive and not self.is_composing():
            key = event.key()
            mods = event.modifiers()
            if key == Qt.Key.Key_Up:
                self.replay_prev_requested.emit()
                return
            if key == Qt.Key.Key_Down:
                self.replay_next_requested.emit()
                return
            if key == Qt.Key.Key_Escape:
                self.clear_requested.emit()
                return
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.evaluate_requested.emit()
                return
            if key in (Qt.Key.Key_Backspace, Qt.Key.Key_Left, Qt.Key.Key_Right):
                self.begin_composing(self._last_editable_expr)
                return
            if not (mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)):
                ch = event.text()
                if ch and ch.isprintable():
                    pretty = {"*": "×", "/": "÷"}.get(ch, ch)
                    if pretty in self._CHAIN_OPERATORS:
                        self.insert_token(pretty, is_operator=True)
                        return
                    self.insert_token(pretty, is_operator=False)
                    return
        super().keyPressEvent(event)

    def _toggle_sd(self) -> None:
        self._is_decimal_mode = self.btn_sd.isChecked()
        self._show_dms = False
        self.btn_dms.setChecked(False)
        self.sd_toggled.emit(self._is_decimal_mode)
        self._refresh_view()

    def _toggle_dms(self) -> None:
        self._show_dms = self.btn_dms.isChecked()
        if self._show_dms:
            self._show_polar = False
            self.btn_polar.setChecked(False)
        self._refresh_view()

    def _toggle_polar(self) -> None:
        self._show_polar = self.btn_polar.isChecked()
        if self._show_polar:
            self._show_dms = False
            self.btn_dms.setChecked(False)
        self._refresh_view()

    def _on_settings_changed(self) -> None:
        if self._last_result is not None and self._last_result.ok:
            prev_extra = dict(self._last_result.extra)
            self._last_result = self.ctx.math_engine.format_existing_result(self._last_result)
            if "complex_value" in prev_extra:
                z = prev_extra["complex_value"]
                self._last_result.extra.update(self.ctx.math_engine.complex_representations(z))
                self._last_result.extra["complex_value"] = z
            if not self.is_composing():
                self._refresh_view()

    def show_result(self, res: MathResult) -> None:
        self._last_result = res
        if res.input_str:
            self._last_editable_expr = res.input_str
        self._show_dms = False
        self.btn_dms.setChecked(False)
        has_polar = bool(res.ok and res.extra.get("polar_str"))
        self.btn_polar.setVisible(has_polar)
        if not has_polar:
            self._show_polar = False
            self.btn_polar.setChecked(False)
        self.display_stack.setCurrentIndex(1)
        self._refresh_view()
        if self._interactive:
            self.setFocus()

    def show_custom_fact(self, input_expr: str, plain_text: str, latex: str) -> None:
        self.display_stack.setCurrentIndex(1)
        self.lbl_latex_out.setProperty("state", "")
        self.lbl_latex_out.setProperty("role", "")
        repolish(self.lbl_latex_out)
        self.lbl_expr_echo.setText(f"FACT({input_expr})")
        self.lbl_badge_mode.setText("FACT")
        self.lbl_latex_out.set_latex(latex, plain_text)
        self.lbl_sub_out.setText(plain_text)

    def show_error(self, error_type: str, message: str, input_str: str = "") -> None:
        self.display_stack.setCurrentIndex(1)
        self.lbl_expr_echo.setText(input_str or "Error")
        self.lbl_badge_mode.setText(error_type.upper() if error_type else "ERROR")
        self.lbl_latex_out.clear_display()
        self.lbl_latex_out.setText(f"⚠ {error_type}: {message}")
        self.lbl_latex_out.setProperty("role", "")
        self.lbl_latex_out.setProperty("state", "error")
        repolish(self.lbl_latex_out)
        self.lbl_sub_out.setText("")

    def _refresh_view(self) -> None:
        self.lbl_latex_out.setProperty("state", "")
        self.lbl_latex_out.setProperty("role", "")
        repolish(self.lbl_latex_out)
        res = self._last_result
        if res is None:
            self.lbl_expr_echo.setText("Ready")
            self.lbl_badge_mode.setText("EXACT")
            self.lbl_latex_out.set_latex("0", "0")
            self.lbl_sub_out.setText("")
            return
        if not res.ok:
            self.show_error(res.error_type or "Error", res.error_message, res.input_str)
            return

        assigned = res.extra.get("assigned_var")
        echo = res.input_str
        if assigned:
            echo = f"{echo}   [stored → {assigned}]"
        self.lbl_expr_echo.setText(echo)

        if self._show_polar and res.extra.get("polar_str"):
            self.lbl_badge_mode.setText("POLAR")
            self.lbl_latex_out.set_latex(res.extra.get("polar_latex", res.extra["polar_str"]), res.extra["polar_str"])
            self.lbl_sub_out.setText(f"Rect: {res.extra.get('rectangular_str', res.decimal_str)}")
            return

        if self._show_dms and res.dms_str:
            self.lbl_badge_mode.setText("DMS")
            self.lbl_latex_out.clear_display()
            self.lbl_latex_out.setText(res.dms_str)
            self.lbl_latex_out.setProperty("role", "display-big")
            repolish(self.lbl_latex_out)
            self.lbl_sub_out.setText(f"Decimal: {res.decimal_str}")
            return

        if self._is_decimal_mode:
            self.lbl_badge_mode.setText("DEC")
            self.lbl_latex_out.set_latex(res.decimal_latex or res.decimal_str, res.decimal_str)
            if res.extra.get("polar_str"):
                self.lbl_sub_out.setText(f"Polar: {res.extra['polar_str']}")
            else:
                self.lbl_sub_out.setText(f"Exact: {res.exact_expr}" if res.exact_expr is not None else "")
        else:
            self.lbl_badge_mode.setText("EXACT")
            self.lbl_latex_out.set_latex(res.exact_latex or res.decimal_str, res.decimal_str)
            if res.extra.get("polar_str"):
                self.lbl_sub_out.setText(f"≈ {res.extra.get('rectangular_str', res.decimal_str)}   |   {res.extra['polar_str']}")
            elif res.dms_str:
                self.lbl_sub_out.setText(f"≈ {res.decimal_str}   |   {res.dms_str}")
            else:
                self.lbl_sub_out.setText(f"≈ {res.decimal_str}")


class AsyncTaskRunner(QThread):
    """QThread wrapper around core.worker.run_with_timeout with cancellation support."""

    finished_payload = Signal(dict)

    def __init__(
        self,
        fn_name: str,
        payload: dict[str, Any],
        timeout_s: float = 5.0,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._fn_name = fn_name
        self._payload = payload
        self._timeout_s = timeout_s
        self._cancel_event = threading.Event()

    def cancel(self) -> None:
        self._cancel_event.set()

    def run(self) -> None:
        from core.worker import run_with_timeout

        result = run_with_timeout(
            self._fn_name,
            self._payload,
            timeout_s=self._timeout_s,
            cancel_event=self._cancel_event,
        )
        self.finished_payload.emit(result)