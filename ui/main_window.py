"""Main Window Shell for PyClassWiz Pro (Final Integrated Version)."""

from __future__ import annotations

import importlib
import io
import logging
import re
import sys
import time
import traceback
from functools import lru_cache
from pathlib import Path
from typing import Any

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtGui import QAction, QFont, QImage, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.circuit_engine import CircuitEngine
from core.cs_engine import CSEngine
from core.logging_config import setup_logging
from core.math_engine import (
    VARIABLE_NAMES,
    AngleUnit,
    CalcSettings,
    ImagUnit,
    MathEngine,
    MathResult,
    NumberFormat,
)
from core.settings_store import SettingsStore
from ui.animations import animate_width_pair, fade_in_widget
from ui.icons import get_icon
from ui.theme import UI_FONT_FAMILIES, colors, repolish, set_current_theme
from ui.widgets import NaturalDisplayWidget

BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
STYLES_PATH = BASE_DIR / "styles.qss"

MODE_REGISTRY: tuple[tuple[str, str, str, str, str], ...] = (
    ("calc",       "calculator",       "ui.modes.calculate_mode",         "CalculateModeWidget",        "Ctrl+1"),
    ("complex",    "compass",          "ui.modes.complex_mode",           "ComplexModeWidget",          "Ctrl+2"),
    ("cs",         "binary",           "ui.modes.cs_mode",                "CSModeWidget",               "Ctrl+3"),
    ("circuit",    "zap",              "ui.modes.circuits_mode",          "CircuitsModeWidget",         "Ctrl+4"),
    ("matrix",     "grid-2x2",         "ui.modes.matrix_mode",            "MatrixModeWidget",           "Ctrl+5"),
    ("vector",     "arrow-up-right",   "ui.modes.vector_mode",            "VectorModeWidget",           "Ctrl+6"),
    ("equation",   "equal",            "ui.modes.solver_mode",            "SolverModeWidget",           "Ctrl+7"),
    ("stats",      "bar-chart-2",      "ui.modes.stats_mode",             "StatsModeWidget",            "Ctrl+8"),
    ("table",      "table",            "ui.modes.table_spreadsheet_mode", "TableSpreadsheetModeWidget", "Ctrl+9"),
    ("graph",      "trending-up",      "ui.modes.graphing_mode",          "GraphingModeWidget",         "Ctrl+0"),
    ("unit_const", "arrow-left-right", "ui.modes.units_constants_mode",   "UnitsConstantsModeWidget",   "Ctrl+U"),
    ("formulas",   "book-open",        "ui.modes.formulas_mode",          "FormulasModeWidget",         "Ctrl+F"),
)

class LocalizationManager:
    """English / Arabic (RTL) localization dictionary."""

    STRINGS: dict[str, dict[str, str]] = {
        "en": {
            "app_title": "PyClassWiz Pro",
            "mode_calc": "Calculate",
            "mode_complex": "Complex",
            "mode_cs": "CS && Logic",
            "mode_circuit": "Circuits",
            "mode_matrix": "Matrix",
            "mode_vector": "Vector",
            "mode_equation": "Equations",
            "mode_stats": "Statistics",
            "mode_table": "Table && Sheet",
            "mode_graph": "Graphing",
            "mode_unit_const": "Units && Constants",
            "mode_formulas": "Formulas",
            "vars_btn": "Vars",
            "vars_title": "Memory & Variables (A–F, X, Y, M, Ans)",
            "save_vars": "Apply Changes",
            "clear_vars": "Clear All",
            "close": "Close",
            "theme_dark": "Dark",
            "theme_light": "Light",
            "lang_toggle": "عربي",
            "fmt_label": "Format:",
            "prec_label": "Digits:",
            "status_ready": "Ready",
        },
        "ar": {
            "app_title": "PyClassWiz Pro — الحاسبة الهندسية",
            "mode_calc": "الحساب والتفاضل",
            "mode_complex": "الأعداد المركبة والطور",
            "mode_cs": "علوم الحاسب والمنطق",
            "mode_circuit": "الدوائر الكهربائية",
            "mode_matrix": "المصفوفات",
            "mode_vector": "المتجهات",
            "mode_equation": "المعادلات والمتباينات",
            "mode_stats": "الإحصاء والانحدار",
            "mode_table": "الجدول والحسابات",
            "mode_graph": "الرسم البياني",
            "mode_unit_const": "الوحدات والثوابت",
            "mode_formulas": "القوانين والصيغ",
            "vars_btn": "المتغيرات",
            "vars_title": "الذاكرة والمتغيرات (A–F, X, Y, M, Ans)",
            "save_vars": "حفظ التغييرات",
            "clear_vars": "مسح الكل",
            "close": "إغلاق",
            "theme_dark": "داكن",
            "theme_light": "فاتح",
            "lang_toggle": "EN",
            "fmt_label": "التنسيق:",
            "prec_label": "خانات:",
            "status_ready": "جاهز",
        },
    }

    def __init__(self, lang: str = "en") -> None:
        self.lang = lang if lang in self.STRINGS else "en"

    def tr(self, key: str) -> str:
        return self.STRINGS.get(self.lang, self.STRINGS["en"]).get(key, key)


class ThemeManager:
    """Load shared + theme-specific sections from styles.qss."""

    @staticmethod
    def load_qss(theme: str = "dark") -> str:
        if not STYLES_PATH.exists():
            return ""
        raw = STYLES_PATH.read_text(encoding="utf-8")
        sections: dict[str, str] = {"SHARED": "", "DARK": "", "LIGHT": ""}
        current = "SHARED"
        buf: list[str] = []
        for line in raw.splitlines():
            marker = line.strip()
            if marker == "/* @THEME:SHARED */":
                sections[current] += "\n".join(buf)
                buf, current = [], "SHARED"
            elif marker == "/* @THEME:DARK */":
                sections[current] += "\n".join(buf)
                buf, current = [], "DARK"
            elif marker == "/* @THEME:LIGHT */":
                sections[current] += "\n".join(buf)
                buf, current = [], "LIGHT"
            else:
                buf.append(line)
        sections[current] += "\n".join(buf)
        key = "LIGHT" if theme == "light" else "DARK"
        return sections["SHARED"] + "\n" + sections[key]


class LatexRenderer:
    """Renders SymPy LaTeX expressions (including matrices) to crisp transparent QPixmaps."""

    @staticmethod
    def _sanitize_for_mathtext(latex: str) -> str:
        cleaned = latex.strip()
        cleaned = re.sub(r"\\operatorname\{([^}]+)\}", r"\\mathrm{\1}", cleaned)
        cleaned = re.sub(r"\\text\{([^}]+)\}", r"\\mathrm{\1}", cleaned)
        cleaned = cleaned.replace(r"\;", r"\,").replace(r"\displaystyle", "")
        cleaned = cleaned.replace(r"\left[", "[").replace(r"\right]", "]")
        cleaned = cleaned.replace(r"\left(", "(").replace(r"\right)", ")")
        return cleaned

    @staticmethod
    @lru_cache(maxsize=256)
    def _render_png_bytes(latex: str, fg_color: str, font_size: int, dpi: int) -> bytes:
        matrix_match = re.search(
            r"\\begin\{[bpv]?matrix\}(.*?)\\end\{[bpv]?matrix\}",
            latex,
            flags=re.DOTALL,
        )
        if matrix_match:
            return LatexRenderer._render_matrix_png(matrix_match.group(1), fg_color, font_size, dpi)

        sanitized = LatexRenderer._sanitize_for_mathtext(latex)
        fig = Figure(figsize=(0.1, 0.1), dpi=dpi)
        fig.patch.set_alpha(0.0)
        canvas = FigureCanvasAgg(fig)
        try:
            text_obj = fig.text(0.0, 0.0, f"${sanitized}$", fontsize=font_size, color=fg_color)
            canvas.draw()
            renderer = canvas.get_renderer()
            bbox = text_obj.get_window_extent(renderer=renderer)
            pad_px = 8
            w_in = max(0.3, (bbox.width + 2 * pad_px) / dpi)
            h_in = max(0.28, (bbox.height + 2 * pad_px) / dpi)
            fig.set_size_inches(w_in, h_in)
            text_obj.set_position((pad_px / (w_in * dpi), (pad_px - bbox.y0) / (h_in * dpi)))
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=dpi, transparent=True)
            return buf.getvalue()
        except Exception:
            fig = Figure(figsize=(4.0, 0.45), dpi=dpi)
            fig.patch.set_alpha(0.0)
            fig.text(0.02, 0.35, latex, fontsize=max(11, font_size - 2), color=fg_color, parse_math=False)
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=dpi, transparent=True, bbox_inches="tight", pad_inches=0.06)
            return buf.getvalue()

    @staticmethod
    def _render_matrix_png(body: str, fg_color: str, font_size: int, dpi: int) -> bytes:
        rows_raw = [r.strip() for r in body.split(r"\\") if r.strip()]
        grid = [[LatexRenderer._sanitize_for_mathtext(c.strip()) for c in row.split("&")] for row in rows_raw]
        n_rows = max(1, len(grid))
        n_cols = max(1, max(len(r) for r in grid))

        col_w = max(0.85, max(len(c) for r in grid for c in r) * 0.085 + 0.45)
        row_h = 0.48
        w_in = n_cols * col_w + 0.55
        h_in = n_rows * row_h + 0.30

        fig = Figure(figsize=(w_in, h_in), dpi=dpi)
        fig.patch.set_alpha(0.0)
        ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")

        lw = 1.8
        ax.plot([0.055, 0.025, 0.025, 0.055], [0.93, 0.93, 0.07, 0.07], color=fg_color, linewidth=lw)
        ax.plot([0.945, 0.975, 0.975, 0.945], [0.93, 0.93, 0.07, 0.07], color=fg_color, linewidth=lw)

        for r_idx, row in enumerate(grid):
            y_pos = 1.0 - (r_idx + 0.5) / n_rows
            for c_idx, cell in enumerate(row):
                x_pos = 0.08 + (c_idx + 0.5) * (0.84 / n_cols)
                ax.text(
                    x_pos, y_pos, f"${cell}$",
                    ha="center", va="center",
                    fontsize=max(11, font_size - 2),
                    color=fg_color,
                )
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=dpi, transparent=True)
        return buf.getvalue()

    @classmethod
    def render_pixmap(cls, latex: str, theme: str = "dark", font_size: int = 16, dpi: int | None = None) -> QPixmap:
        if not latex.strip():
            return QPixmap()
        screen = QApplication.primaryScreen()
        dpr = float(screen.devicePixelRatio()) if screen is not None else 1.0
        if dpr <= 0:
            dpr = 1.0
        eff_dpi = dpi if dpi is not None else min(150, max(96, int(round(110 * dpr))))
        fg = colors(theme)["label"]
        png_bytes = cls._render_png_bytes(latex, fg, font_size, eff_dpi)
        img = QImage.fromData(png_bytes, "PNG")
        pix = QPixmap.fromImage(img)
        pix.setDevicePixelRatio(dpr)
        return pix


class AppContext(QObject):
    """Shared application state, core engines, and cross-mode signals."""

    settings_changed = Signal()
    theme_changed = Signal(str)
    language_changed = Signal(str)
    variables_changed = Signal()
    result_published = Signal(object)
    insert_expression_requested = Signal(str)
    send_to_graph_requested = Signal(str, str, float, float)
    navigate_to_mode = Signal(str)

    def __init__(self, store: SettingsStore | None = None) -> None:
        super().__init__()
        self.store = store if store is not None else SettingsStore()
        self.settings = self.store.load_calc_settings(CalcSettings())
        ui_prefs = self.store.load_ui_prefs()
        self.math_engine = MathEngine(self.settings)
        self.cs_engine = CSEngine()
        self.circuit_engine = CircuitEngine()
        self.theme: str = ui_prefs["theme"]
        self.language: str = ui_prefs["language"]
        self.i18n = LocalizationManager(self.language)

    def tr(self, key: str) -> str:
        return self.i18n.tr(key)

    def render_latex_pixmap(self, latex: str, font_size: int = 16) -> QPixmap:
        return LatexRenderer.render_pixmap(latex, theme=self.theme, font_size=font_size)


class VariablesDialog(QDialog):
    """Modal editor for Ans and the 9 CASIO variables (A–F, X, Y, M)."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle(ctx.tr("vars_title"))
        self.resize(540, 440)

        layout = QVBoxLayout(self)
        self.table = QTableWidget(len(VARIABLE_NAMES) + 1, 3, self)
        self.table.setHorizontalHeaderLabels(["Variable", "Exact / Expression", "Decimal Preview"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

        btn_row = QHBoxLayout()
        self.btn_clear = QPushButton(ctx.tr("clear_vars"))
        self.btn_clear.setProperty("role", "danger")
        self.btn_apply = QPushButton(ctx.tr("save_vars"))
        self.btn_apply.setProperty("role", "primary")
        self.btn_close = QPushButton(ctx.tr("close"))
        btn_row.addWidget(self.btn_clear)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_apply)
        btn_row.addWidget(self.btn_close)
        layout.addLayout(btn_row)

        self.btn_clear.clicked.connect(self._clear_all)
        self.btn_apply.clicked.connect(self._apply_edits)
        self.btn_close.clicked.connect(self.accept)
        self.populate()

    def populate(self) -> None:
        rows: list[tuple[str, Any, bool]] = [("Ans", self.ctx.math_engine.ans, False)]
        for vname in VARIABLE_NAMES:
            rows.append((vname, self.ctx.math_engine.variables[vname], True))

        for idx, (name, expr, editable) in enumerate(rows):
            res = self.ctx.math_engine.describe(name, expr)
            name_item = QTableWidgetItem(name)
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            exact_item = QTableWidgetItem(str(expr))
            if not editable:
                exact_item.setFlags(exact_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            dec_item = QTableWidgetItem(res.decimal_str)
            dec_item.setFlags(dec_item.flags() & ~Qt.ItemFlag.ItemIsEditable)

            self.table.setItem(idx, 0, name_item)
            self.table.setItem(idx, 1, exact_item)
            self.table.setItem(idx, 2, dec_item)

    def _apply_edits(self) -> None:
        parsed_edits: list[tuple[str, str]] = []
        for row_idx in range(1, self.table.rowCount()):
            name_item = self.table.item(row_idx, 0)
            val_item = self.table.item(row_idx, 1)
            if name_item is None:
                continue
            vname = name_item.text()
            raw_val = val_item.text().strip() if val_item is not None else ""
            raw_val = raw_val or "0"
            check = self.ctx.math_engine._eval_pure(raw_val)
            if not check.ok:
                QMessageBox.warning(self, check.error_type or "Error", f"{vname}: {check.error_message}")
                return
            parsed_edits.append((vname, raw_val))

        for vname, raw_val in parsed_edits:
            res = self.ctx.math_engine.set_variable(vname, raw_val)
            if not res.ok:
                QMessageBox.warning(self, res.error_type or "Error", f"{vname}: {res.error_message}")
                return
        self.populate()
        self.ctx.variables_changed.emit()

    def _clear_all(self) -> None:
        self.ctx.math_engine.clear_variables()
        self.populate()
        self.ctx.variables_changed.emit()


class VariablesDrawer(QFrame):
    """Live collapsible right drawer showing Ans and variables A–F, X, Y, M."""

    def __init__(self, ctx: AppContext, on_open_editor: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.setProperty("role", "card")
        self.setFixedWidth(232)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        lbl = QLabel("Variables (A–F, X, Y, M)")
        lbl.setProperty("role", "section-title")
        btn_edit = QPushButton("Edit")
        btn_edit.setProperty("role", "pill")
        btn_edit.clicked.connect(on_open_editor)
        hdr.addWidget(lbl)
        hdr.addStretch()
        hdr.addWidget(btn_edit)
        lay.addLayout(hdr)

        self.table = QTableWidget(len(VARIABLE_NAMES) + 1, 2)
        self.table.setHorizontalHeaderLabels(["Var", "Value (click to insert)"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.cellClicked.connect(self._on_cell_clicked)
        lay.addWidget(self.table, stretch=1)

        btn_clear = QPushButton("Clear Variables")
        btn_clear.setProperty("role", "danger")
        btn_clear.clicked.connect(self._clear_vars)
        lay.addWidget(btn_clear)

        self.ctx.variables_changed.connect(self.refresh)
        self.ctx.settings_changed.connect(self.refresh)
        self.refresh()

    def showEvent(self, event: Any) -> None:
        super().showEvent(event)
        self.refresh(force=True)

    def refresh(self, force: bool = False) -> None:
        if not force and not self.isVisible():
            return
        entries: list[tuple[str, Any]] = [("Ans", self.ctx.math_engine.ans)]
        for name in VARIABLE_NAMES:
            entries.append((name, self.ctx.math_engine.variables[name]))
        for idx, (name, expr) in enumerate(entries):
            res = self.ctx.math_engine.describe(name, expr)
            v_item = QTableWidgetItem(name)
            val_item = QTableWidgetItem(res.decimal_str)
            val_item.setToolTip(f"Exact: {expr}")
            self.table.setItem(idx, 0, v_item)
            self.table.setItem(idx, 1, val_item)

    def _on_cell_clicked(self, row: int, _col: int) -> None:
        item = self.table.item(row, 0)
        if item:
            self.ctx.insert_expression_requested.emit(item.text())

    def _clear_vars(self) -> None:
        self.ctx.math_engine.clear_variables()
        self.ctx.variables_changed.emit()


class ModeLoadErrorWidget(QWidget):
    """Graceful fallback widget shown only if an individual mode fails to initialize."""

    def __init__(self, mode_key: str, error_detail: str) -> None:
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl = QLabel(f"Unable to load mode '{mode_key}':\n\n{error_detail}")
        lbl.setWordWrap(True)
        lbl.setProperty("role", "error-mono")
        lay.addWidget(lbl)


class PyClassWizMainWindow(QMainWindow):
    """Main desktop shell integrating all 11 PyClassWiz Pro modes."""

    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.ctx = ctx
        self._sidebar_collapsed = False
        self._active_mode_key: str = "calc"
        self._nav_buttons: dict[str, QPushButton] = {}
        self._mode_widgets: dict[str, QWidget] = {}
        self._mode_indices: dict[str, int] = {}
        self._mode_specs: dict[str, tuple[str, str]] = {}
        self._mode_drafts: dict[str, tuple[str, bool]] = {}

        self.setWindowTitle(self.ctx.tr("app_title"))
        self.resize(1380, 860)
        self.setMinimumSize(1020, 680)

        self._build_ui()
        self._connect_signals()
        self._register_shortcuts()

        # Sync format controls with persisted settings
        fmt_idx = self.combo_fmt.findData(self.ctx.settings.number_format)
        if fmt_idx >= 0:
            self.combo_fmt.blockSignals(True)
            self.combo_fmt.setCurrentIndex(fmt_idx)
            self.combo_fmt.blockSignals(False)
            self.spin_prec.setEnabled(self.ctx.settings.number_format in (NumberFormat.FIX, NumberFormat.SCI))

        ui_prefs = self.ctx.store.load_ui_prefs()
        self.ctx.store.restore_window_geometry(self)
        self._apply_theme(self.ctx.theme)
        initial_mode = ui_prefs["active_mode"] if ui_prefs["active_mode"] in self._mode_indices else "calc"
        self.switch_mode(initial_mode)
        if ui_prefs.get("sidebar_collapsed"):
            self._toggle_sidebar()
        self._refresh_status_bar()

    def closeEvent(self, event: Any) -> None:
        self.ctx.store.save_calc_settings(self.ctx.settings)
        self.ctx.store.save_ui_prefs(
            theme=self.ctx.theme,
            language=self.ctx.language,
            active_mode=self._active_mode_key,
            sidebar_collapsed=self._sidebar_collapsed,
        )
        self.ctx.store.save_window_geometry(self)
        self.ctx.store.sync()
        super().closeEvent(event)

    def _build_ui(self) -> None:
        root = QWidget(self)
        root.setObjectName("CentralRoot")
        self.setCentralWidget(root)

        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(230)
        side_lay = QVBoxLayout(self.sidebar)
        side_lay.setContentsMargins(10, 10, 10, 10)
        side_lay.setSpacing(6)

        header_row = QHBoxLayout()
        self.lbl_brand = QLabel("PyClassWiz Pro")
        self.lbl_brand.setProperty("role", "title")
        self.btn_toggle_sidebar = QPushButton("")
        self.btn_toggle_sidebar.setObjectName("SidebarToggleBtn")
        self.btn_toggle_sidebar.setAccessibleName("Toggle Sidebar")
        self.btn_toggle_sidebar.setIconSize(QSize(18, 18))
        self.btn_toggle_sidebar.setFixedWidth(38)
        self.btn_toggle_sidebar.setToolTip("Collapse / Expand Sidebar (Ctrl+B)")
        self.btn_toggle_sidebar.clicked.connect(self._toggle_sidebar)
        header_row.addWidget(self.lbl_brand)
        header_row.addStretch()
        header_row.addWidget(self.btn_toggle_sidebar)
        side_lay.addLayout(header_row)

        nav_scroll = QScrollArea()
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        nav_scroll.setProperty("transparent", True)
        nav_container = QWidget()
        nav_container.setProperty("transparent", True)
        nav_lay = QVBoxLayout(nav_container)
        nav_lay.setContentsMargins(0, 4, 0, 4)
        nav_lay.setSpacing(4)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        for key, _icon, _, _, shortcut in MODE_REGISTRY:
            btn = QPushButton(f"  {self.ctx.tr(f'mode_{key}')}")
            btn.setCheckable(True)
            btn.setIconSize(QSize(18, 18))
            btn.setProperty("role", "nav-item")
            btn.setProperty("collapsed", False)
            btn.setToolTip(f"{self.ctx.tr(f'mode_{key}').replace('&&', '&')} ({shortcut})")
            btn.clicked.connect(lambda checked=False, k=key: self.switch_mode(k))
            self.nav_group.addButton(btn)
            self._nav_buttons[key] = btn
            nav_lay.addWidget(btn)
        nav_lay.addStretch()
        nav_scroll.setWidget(nav_container)
        side_lay.addWidget(nav_scroll)

        root_layout.addWidget(self.sidebar)

        right_col = QWidget()
        right_lay = QVBoxLayout(right_col)
        right_lay.setContentsMargins(0, 0, 0, 0)
        right_lay.setSpacing(0)

        self.settings_bar = self._build_settings_bar()
        right_lay.addWidget(self.settings_bar)

        self.display_wrapper = QWidget()
        disp_lay = QVBoxLayout(self.display_wrapper)
        disp_lay.setContentsMargins(12, 8, 12, 4)
        self.natural_display = NaturalDisplayWidget(self.ctx, self)
        disp_lay.addWidget(self.natural_display)
        right_lay.addWidget(self.display_wrapper)

        body_row = QHBoxLayout()
        body_row.setContentsMargins(0, 0, 0, 0)
        body_row.setSpacing(0)

        self.stack = QStackedWidget()
        self._load_mode_panels()
        body_row.addWidget(self.stack, stretch=1)

        self.vars_drawer = VariablesDrawer(self.ctx, self._open_variables_dialog, self)
        self.vars_drawer.hide()
        body_row.addWidget(self.vars_drawer)

        right_lay.addLayout(body_row, stretch=1)
        root_layout.addWidget(right_col, stretch=1)

        status = QStatusBar(self)
        self.setStatusBar(status)
        self.status_angle = QLabel("DEG")
        self.status_angle.setProperty("role", "badge")
        self.status_imag = QLabel("i")
        self.status_imag.setProperty("role", "badge")
        self.status_fmt = QLabel("Norm1")
        self.status_fmt.setProperty("role", "badge")
        self.status_mem = QLabel("M = 0")
        self.status_mem.setProperty("role", "badge")
        self.status_ans = QLabel("Ans = 0")
        self.status_ans.setProperty("role", "mono")

        status.addPermanentWidget(self.status_ans)
        status.addPermanentWidget(self.status_mem)
        status.addPermanentWidget(self.status_fmt)
        status.addPermanentWidget(self.status_imag)
        status.addPermanentWidget(self.status_angle)
        status.showMessage(self.ctx.tr("status_ready"))

    def _build_settings_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("TopSettingsBar")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(14, 6, 14, 6)
        lay.setSpacing(8)

        angle_seg = QFrame()
        angle_seg.setProperty("role", "segmented")
        angle_lay = QHBoxLayout(angle_seg)
        angle_lay.setContentsMargins(2, 2, 2, 2)
        angle_lay.setSpacing(0)
        self.angle_group = QButtonGroup(self)
        self.angle_group.setExclusive(True)
        for unit in (AngleUnit.DEG, AngleUnit.RAD, AngleUnit.GRAD):
            b = QPushButton(unit.value)
            b.setCheckable(True)
            b.setProperty("role", "segment")
            b.setChecked(unit == self.ctx.settings.angle_unit)
            b.clicked.connect(lambda checked=False, u=unit: self._set_angle_unit(u))
            self.angle_group.addButton(b)
            angle_lay.addWidget(b)
        lay.addWidget(angle_seg)

        lay.addSpacing(8)

        imag_seg = QFrame()
        imag_seg.setProperty("role", "segmented")
        imag_lay = QHBoxLayout(imag_seg)
        imag_lay.setContentsMargins(2, 2, 2, 2)
        imag_lay.setSpacing(0)
        self.imag_group = QButtonGroup(self)
        self.imag_group.setExclusive(True)
        for im in (ImagUnit.I, ImagUnit.J):
            b = QPushButton(im.value)
            b.setCheckable(True)
            b.setProperty("role", "segment")
            b.setFixedWidth(36)
            b.setChecked(im == self.ctx.settings.imag_unit)
            b.clicked.connect(lambda checked=False, u=im: self._set_imag_unit(u))
            self.imag_group.addButton(b)
            imag_lay.addWidget(b)
        lay.addWidget(imag_seg)

        lay.addSpacing(8)

        self.lbl_fmt = QLabel(self.ctx.tr("fmt_label"))
        self.combo_fmt = QComboBox()
        for nf in NumberFormat:
            self.combo_fmt.addItem(nf.value, nf)
        self.combo_fmt.currentIndexChanged.connect(self._on_format_changed)

        self.lbl_prec = QLabel(self.ctx.tr("prec_label"))
        self.spin_prec = QSpinBox()
        self.spin_prec.setRange(0, 9)
        self.spin_prec.setValue(self.ctx.settings.precision)
        self.spin_prec.setEnabled(False)
        self.spin_prec.valueChanged.connect(self._on_precision_changed)

        lay.addWidget(self.lbl_fmt)
        lay.addWidget(self.combo_fmt)
        lay.addWidget(self.lbl_prec)
        lay.addWidget(self.spin_prec)
        lay.addStretch()

        self.btn_vars = QPushButton(self.ctx.tr("vars_btn"))
        self.btn_vars.setProperty("role", "pill")
        self.btn_vars.setIconSize(QSize(15, 15))
        self.btn_vars.setCheckable(True)
        self.btn_vars.setToolTip("Variables drawer (A–F, X, Y, M, Ans)")
        self.btn_vars.clicked.connect(self._toggle_vars_drawer)
        lay.addWidget(self.btn_vars)

        self.btn_lang = QPushButton(self.ctx.tr("lang_toggle"))
        self.btn_lang.setProperty("role", "pill")
        self.btn_lang.setIconSize(QSize(15, 15))
        self.btn_lang.clicked.connect(self._toggle_language)
        lay.addWidget(self.btn_lang)

        self.btn_theme = QPushButton(self.ctx.tr("theme_light"))
        self.btn_theme.setProperty("role", "pill")
        self.btn_theme.setIconSize(QSize(15, 15))
        self.btn_theme.setToolTip("Toggle Dark / Light Theme (Ctrl+T)")
        self.btn_theme.clicked.connect(self._toggle_theme)
        lay.addWidget(self.btn_theme)

        return bar

    def _load_mode_panels(self) -> None:
        for key, _, module_path, cls_name, _ in MODE_REGISTRY:
            placeholder = QWidget(self.stack)
            idx = self.stack.addWidget(placeholder)
            self._mode_specs[key] = (module_path, cls_name)
            self._mode_indices[key] = idx

    def _ensure_mode_loaded(self, key: str) -> QWidget | None:
        if key in self._mode_widgets:
            return self._mode_widgets[key]
        spec = self._mode_specs.get(key)
        if spec is None:
            return None
        module_path, cls_name = spec
        widget: QWidget
        try:
            mod = importlib.import_module(module_path)
            cls = getattr(mod, cls_name)
            widget = cls(self.ctx, self)
        except Exception:
            widget = ModeLoadErrorWidget(key, traceback.format_exc())
        idx = self._mode_indices[key]
        old_widget = self.stack.widget(idx)
        self.stack.removeWidget(old_widget)
        if old_widget is not None:
            old_widget.deleteLater()
        self.stack.insertWidget(idx, widget)
        self._mode_widgets[key] = widget
        return widget

    def _connect_signals(self) -> None:
        self.ctx.variables_changed.connect(self._refresh_status_bar)
        self.ctx.settings_changed.connect(self._refresh_status_bar)
        self.ctx.navigate_to_mode.connect(self.switch_mode)
        self.ctx.result_published.connect(self._on_result_published)
        self.ctx.send_to_graph_requested.connect(self._handle_send_to_graph)

        self.natural_display.undo_requested.connect(lambda: self._forward_to_active("perform_undo"))
        self.natural_display.replay_prev_requested.connect(lambda: self._forward_to_active("step_replay", -1))
        self.natural_display.replay_next_requested.connect(lambda: self._forward_to_active("step_replay", 1))
        self.natural_display.fact_requested.connect(self._forward_fact)
        self.natural_display.evaluate_requested.connect(lambda: self._forward_to_active("on_display_evaluate"))
        self.natural_display.expression_edited.connect(lambda txt: self._forward_to_active("on_display_text_edited", txt))
        self.natural_display.clear_requested.connect(lambda: self._forward_to_active("on_display_clear"))
        self.natural_display.cancel_requested.connect(lambda: self._forward_to_active("on_display_cancel"))

    def _register_shortcuts(self) -> None:
        for key, _, _, _, shortcut in MODE_REGISTRY:
            act = QAction(self)
            act.setShortcut(QKeySequence(shortcut))
            act.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
            act.triggered.connect(lambda checked=False, k=key: self.switch_mode(k))
            self.addAction(act)

        theme_act = QAction(self)
        theme_act.setShortcut(QKeySequence("Ctrl+T"))
        theme_act.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        theme_act.triggered.connect(self._toggle_theme)
        self.addAction(theme_act)

        side_act = QAction(self)
        side_act.setShortcut(QKeySequence("Ctrl+B"))
        side_act.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        side_act.triggered.connect(self._toggle_sidebar)
        self.addAction(side_act)

    def _handle_send_to_graph(self, f_expr: str, g_expr: str, x_min: float, x_max: float) -> None:
        graph_w = self._ensure_mode_loaded("graph")
        if graph_w and hasattr(graph_w, "load_from_table"):
            graph_w.load_from_table(f_expr, g_expr, x_min, x_max)
        self.switch_mode("graph")

    def _on_result_published(self, res: MathResult) -> None:
        self.natural_display.show_result(res)
        self._refresh_status_bar()

    def _forward_to_active(self, method_name: str, *args: Any) -> None:
        active_w = self._mode_widgets.get(self._active_mode_key)
        if active_w is not None and hasattr(active_w, method_name):
            getattr(active_w, method_name)(*args)
            return
        if method_name in ("perform_undo", "step_replay"):
            calc_w = self._mode_widgets.get("calc")
            if calc_w is not None and hasattr(calc_w, method_name):
                getattr(calc_w, method_name)(*args)

    def _forward_fact(self) -> None:
        calc_w = self._mode_widgets.get("calc")
        if calc_w and hasattr(calc_w, "perform_fact"):
            res = calc_w.perform_fact()
            if res:
                ok, plain, ltx = res
                if ok:
                    self.natural_display.show_custom_fact(str(self.ctx.math_engine.ans), plain, ltx)
                else:
                    self.natural_display.show_error("Domain Error", plain)

    def switch_mode(self, key: str) -> None:
        if key not in self._mode_indices:
            return
        prev_key = self._active_mode_key
        if prev_key in ("calc", "complex") and prev_key != key:
            self._mode_drafts[prev_key] = (
                self.natural_display.expr_input.text(),
                self.natural_display.is_composing(),
            )
        self._active_mode_key = key
        w = self._ensure_mode_loaded(key)
        self.stack.setCurrentIndex(self._mode_indices[key])
        if key in self._nav_buttons:
            self._nav_buttons[key].setChecked(True)
        self.display_wrapper.setVisible(key in ("calc", "complex", "matrix", "vector", "equation"))

        interactive = (key == "calc") or (
            key == "complex" and w is not None and bool(getattr(w, "is_display_interactive", lambda: False)())
        )
        self.natural_display.set_interactive(interactive)
        if interactive:
            saved = self._mode_drafts.get(key)
            if saved is not None:
                draft_text, was_composing = saved
                self.natural_display.expr_input.blockSignals(True)
                self.natural_display.expr_input.setText(draft_text)
                self.natural_display.expr_input.blockSignals(False)
                if was_composing:
                    self.natural_display.begin_composing(draft_text, focus=True)
                else:
                    self.natural_display.focus_input()
            else:
                self.natural_display.begin_composing("", focus=True)

        self._refresh_icons()
        if w is not None and self.isVisible():
            fade_in_widget(w, duration=140)
        self.statusBar().showMessage(f"{self.ctx.tr('app_title')} — {self.ctx.tr(f'mode_{key}').replace('&&', '&')}")

    def _toggle_sidebar(self) -> None:
        self._sidebar_collapsed = not self._sidebar_collapsed
        start_w = self.sidebar.width() or (64 if not self._sidebar_collapsed else 230)
        end_w = 64 if self._sidebar_collapsed else 230
        animate_width_pair(self.sidebar, start_w, end_w, duration=220)
        self.lbl_brand.setVisible(not self._sidebar_collapsed)
        for key, _icon, _, _, _ in MODE_REGISTRY:
            btn = self._nav_buttons[key]
            btn.setProperty("collapsed", self._sidebar_collapsed)
            btn.setText("" if self._sidebar_collapsed else f"  {self.ctx.tr(f'mode_{key}')}")
            repolish(btn)

    def _toggle_vars_drawer(self) -> None:
        visible = self.btn_vars.isChecked()
        if visible:
            self.vars_drawer.setMinimumWidth(0)
            self.vars_drawer.setMaximumWidth(0)
            self.vars_drawer.show()
            self.vars_drawer.refresh(force=True)
            animate_width_pair(self.vars_drawer, 0, 280, duration=200)
        else:
            cur_w = self.vars_drawer.width() or 280
            animate_width_pair(self.vars_drawer, cur_w, 0, duration=180, hide_on_finish=True)

    def _set_angle_unit(self, unit: AngleUnit) -> None:
        self.ctx.settings.angle_unit = unit
        self.ctx.settings_changed.emit()

    def _set_imag_unit(self, imag: ImagUnit) -> None:
        self.ctx.settings.imag_unit = imag
        self.ctx.settings_changed.emit()

    def _on_format_changed(self) -> None:
        nf: NumberFormat = self.combo_fmt.currentData()
        self.ctx.settings.number_format = nf
        self.spin_prec.setEnabled(nf in (NumberFormat.FIX, NumberFormat.SCI))
        self.ctx.settings_changed.emit()

    def _on_precision_changed(self, value: int) -> None:
        self.ctx.settings.precision = value
        self.ctx.settings_changed.emit()

    def _toggle_theme(self) -> None:
        new_theme = "light" if self.ctx.theme == "dark" else "dark"
        self._apply_theme(new_theme)

    def _refresh_icons(self) -> None:
        c = colors(self.ctx.theme)
        self.btn_toggle_sidebar.setIcon(get_icon("panel-left", c["label"], 18))
        self.btn_vars.setIcon(get_icon("sliders", "#FFFFFF" if self.btn_vars.isChecked() else c["blue"], 15))
        self.btn_lang.setIcon(get_icon("languages", c["blue"], 15))
        theme_icon = "sun" if self.ctx.theme == "dark" else "moon"
        self.btn_theme.setIcon(get_icon(theme_icon, c["blue"], 15))
        for key, icon_name, _, _, _ in MODE_REGISTRY:
            btn = self._nav_buttons.get(key)
            if btn is not None:
                fg = "#FFFFFF" if btn.isChecked() else c["label"]
                btn.setIcon(get_icon(icon_name, fg, 18))

    def _apply_theme(self, theme: str) -> None:
        self.ctx.theme = theme
        set_current_theme(theme)
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(ThemeManager.load_qss(theme))
        self.btn_theme.setText(self.ctx.tr("theme_light") if theme == "dark" else self.ctx.tr("theme_dark"))
        self._refresh_icons()
        self.ctx.theme_changed.emit(theme)

    def _toggle_language(self) -> None:
        new_lang = "ar" if self.ctx.language == "en" else "en"
        self.ctx.language = new_lang
        self.ctx.i18n.lang = new_lang

        app = QApplication.instance()
        if app is not None:
            direction = Qt.LayoutDirection.RightToLeft if new_lang == "ar" else Qt.LayoutDirection.LeftToRight
            app.setLayoutDirection(direction)

        self.setWindowTitle(self.ctx.tr("app_title"))
        self.lbl_fmt.setText(self.ctx.tr("fmt_label"))
        self.lbl_prec.setText(self.ctx.tr("prec_label"))
        self.btn_vars.setText(self.ctx.tr("vars_btn"))
        self.btn_lang.setText(self.ctx.tr("lang_toggle"))
        self.btn_theme.setText(self.ctx.tr("theme_light") if self.ctx.theme == "dark" else self.ctx.tr("theme_dark"))

        for key, _icon, _, _, shortcut in MODE_REGISTRY:
            btn = self._nav_buttons[key]
            btn.setToolTip(f"{self.ctx.tr(f'mode_{key}').replace('&&', '&')} ({shortcut})")
            btn.setText("" if self._sidebar_collapsed else f"  {self.ctx.tr(f'mode_{key}')}")

        self.ctx.language_changed.emit(new_lang)

    def _open_variables_dialog(self) -> None:
        dlg = VariablesDialog(self.ctx, self)
        dlg.exec()
        self.vars_drawer.refresh()
        self._refresh_status_bar()

    def _refresh_status_bar(self) -> None:
        s = self.ctx.settings
        self.status_angle.setText(s.angle_unit.value)
        self.status_imag.setText(s.imag_unit.value)
        fmt_txt = s.number_format.value
        if s.number_format in (NumberFormat.FIX, NumberFormat.SCI):
            fmt_txt = f"{fmt_txt} {s.precision}"
        self.status_fmt.setText(fmt_txt)

        m_res = self.ctx.math_engine.describe("M", self.ctx.math_engine.variables["M"])
        ans_res = self.ctx.math_engine.describe("Ans", self.ctx.math_engine.ans)
        self.status_mem.setText(f"M = {m_res.decimal_str}")
        self.status_ans.setText(f"Ans = {ans_res.decimal_str}")


def _install_exception_hook() -> None:
    _last_modal = [0.0]

    def _hook(exc_type: type[BaseException], exc_val: BaseException, exc_tb: Any) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_val, exc_tb)
            return
        details = "".join(traceback.format_exception(exc_type, exc_val, exc_tb))
        logging.getLogger("pyclasswiz").error("Unhandled exception:\n%s", details)
        sys.stderr.write(details)
        now = time.monotonic()
        if QApplication.instance() is not None and now - _last_modal[0] > 2.0:
            _last_modal[0] = now
            QMessageBox.critical(None, "Unexpected Error", f"{exc_type.__name__}: {exc_val}")

    sys.excepthook = _hook


def run_app() -> int:
    setup_logging()
    _install_exception_hook()
    app = QApplication(sys.argv)
    app.setApplicationName("PyClassWiz Pro")
    app.setOrganizationName("PyClassWiz")
    app.setStyle("Fusion")
    app_font = QFont()
    app_font.setFamilies(UI_FONT_FAMILIES)
    app_font.setPointSizeF(10.0)
    app_font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    app.setFont(app_font)

    ctx = AppContext()
    window = PyClassWizMainWindow(ctx)
    window.show()
    return app.exec()