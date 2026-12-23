"""Mode 9: Function Table Generator & Mini Spreadsheet Mode for PyClassWiz Pro."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QModelIndex, Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ui.widgets import ErrorBanner

if TYPE_CHECKING:
    from ui.main_window import AppContext

SHEET_ROWS = 50
SHEET_COLS = 26


def _cell_id(row: int, col: int) -> str:
    return f"{chr(ord('A') + col)}{row + 1}"


class _FormulaDelegate(QStyledItemDelegate):
    """Presents the raw formula from backing storage when editing a spreadsheet cell."""

    def __init__(self, formulas: dict[str, str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._formulas = formulas

    def setEditorData(self, editor: QWidget, index: QModelIndex) -> None:
        cid = _cell_id(index.row(), index.column())
        if isinstance(editor, QLineEdit) and cid in self._formulas:
            editor.setText(self._formulas[cid])
        else:
            super().setEditorData(editor, index)


class TableSpreadsheetModeWidget(QWidget):
    """Mode 9: Function Table Generator & Safe Formula Spreadsheet."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._sheet_formulas: dict[str, str] = {}
        self._updating_sheet: bool = False
        self._show_raw_formulas: bool = False
        self._build_ui()
        self._generate_table()
        self._seed_sample_spreadsheet()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 8, 12, 12)
        outer.setSpacing(8)

        self.error_banner = ErrorBanner(self)
        outer.addWidget(self.error_banner)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_function_table_tab(), "Function Table")
        self.tabs.addTab(self._build_spreadsheet_tab(), "Spreadsheet")
        outer.addWidget(self.tabs, stretch=1)

        self.ctx.settings_changed.connect(self._on_settings_changed)

    def _on_settings_changed(self) -> None:
        self._generate_table()
        self._recalculate_sheet()

    def _build_function_table_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setSpacing(10)

        cfg_card = QFrame()
        cfg_card.setProperty("role", "card")
        cg = QGridLayout(cfg_card)
        cg.setSpacing(8)

        self.ed_fx = QLineEdit("x^2 - 2*x - 3")
        self.ed_gx = QLineEdit("2*x + 1")
        self.ed_gx.setPlaceholderText("Optional second function g(x)")
        self.ed_start = QLineEdit("-5")
        self.ed_end = QLineEdit("5")
        self.ed_step = QLineEdit("1")

        for ed in (self.ed_fx, self.ed_gx, self.ed_start, self.ed_end, self.ed_step):
            ed.returnPressed.connect(self._generate_table)

        cg.addWidget(QLabel("f(x) ="), 0, 0)
        cg.addWidget(self.ed_fx, 0, 1, 1, 3)
        cg.addWidget(QLabel("g(x) ="), 0, 4)
        cg.addWidget(self.ed_gx, 0, 5, 1, 3)

        cg.addWidget(QLabel("Start:"), 1, 0)
        cg.addWidget(self.ed_start, 1, 1)
        cg.addWidget(QLabel("End:"), 1, 2)
        cg.addWidget(self.ed_end, 1, 3)
        cg.addWidget(QLabel("Step:"), 1, 4)
        cg.addWidget(self.ed_step, 1, 5)

        btn_gen = QPushButton("Generate Table")
        btn_gen.setProperty("role", "primary")
        btn_gen.clicked.connect(self._generate_table)

        btn_graph = QPushButton("Send to Graphing →")
        btn_graph.setProperty("role", "accent-green")
        btn_graph.clicked.connect(self._send_to_graphing)

        cg.addWidget(btn_gen, 1, 6)
        cg.addWidget(btn_graph, 1, 7)
        lay.addWidget(cfg_card)

        self.tbl_func = QTableWidget(0, 3)
        self.tbl_func.setHorizontalHeaderLabels(["x", "f(x)", "g(x)"])
        self.tbl_func.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_func.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_func.setAlternatingRowColors(True)
        lay.addWidget(self.tbl_func, stretch=1)
        return tab

    def _generate_table(self) -> None:
        try:
            start = float(self.ctx.math_engine.parse_safe(self.ed_start.text() or "0").evalf())
            end = float(self.ctx.math_engine.parse_safe(self.ed_end.text() or "5").evalf())
            step = float(self.ctx.math_engine.parse_safe(self.ed_step.text() or "1").evalf())
        except Exception as exc:
            self.error_banner.show_error("Syntax Error", f"Invalid Start/End/Step value: {exc}")
            return

        res = self.ctx.math_engine.generate_function_table(
            self.ed_fx.text(), start, end, step, g_expr_str=self.ed_gx.text()
        )
        if not res["ok"]:
            self.error_banner.show_error("Table Error", res["error"])
            return
        self.error_banner.clear_error()

        rows = res["rows"]
        has_g = res["has_g"]
        self.tbl_func.setColumnCount(3 if has_g else 2)
        self.tbl_func.setHorizontalHeaderLabels(["x", "f(x)", "g(x)"] if has_g else ["x", "f(x)"])
        self.tbl_func.setRowCount(len(rows))
        for r_idx, row in enumerate(rows):
            for c_idx, key in enumerate(("x", "f(x)", "g(x)")[: (3 if has_g else 2)]):
                item = QTableWidgetItem(row[key])
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tbl_func.setItem(r_idx, c_idx, item)

    def _send_to_graphing(self) -> None:
        try:
            start = float(self.ctx.math_engine.parse_safe(self.ed_start.text() or "-10").evalf())
            end = float(self.ctx.math_engine.parse_safe(self.ed_end.text() or "10").evalf())
        except Exception:
            start, end = -10.0, 10.0
        if end <= start:
            start, end = -10.0, 10.0
        self.ctx.send_to_graph_requested.emit(self.ed_fx.text().strip(), self.ed_gx.text().strip(), start, end)

    def _build_spreadsheet_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setSpacing(8)

        bar_card = QFrame()
        bar_card.setProperty("role", "card")
        bl = QHBoxLayout(bar_card)
        bl.setContentsMargins(10, 6, 10, 6)
        bl.setSpacing(8)

        self.lbl_active_cell = QLabel("A1")
        self.lbl_active_cell.setProperty("role", "badge")
        self.lbl_active_cell.setFixedWidth(48)
        self.lbl_active_cell.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.ed_formula_bar = QLineEdit()
        self.ed_formula_bar.setPlaceholderText("Enter value or formula: =A1+B1, =SUM(A1:A5), =AVG(B1:B5), =MIN(...), =MAX(...), =COUNT(...)")
        self.ed_formula_bar.returnPressed.connect(self._commit_formula_bar)

        btn_apply_f = QPushButton("Apply")
        btn_apply_f.setProperty("role", "primary")
        btn_apply_f.clicked.connect(self._commit_formula_bar)

        self.chk_show_formulas = QCheckBox("Show Formulas")
        self.chk_show_formulas.toggled.connect(self._toggle_show_formulas)

        btn_clear_sheet = QPushButton("Clear Sheet")
        btn_clear_sheet.setProperty("role", "danger")
        btn_clear_sheet.clicked.connect(self._clear_spreadsheet)

        bl.addWidget(self.lbl_active_cell)
        bl.addWidget(QLabel("fx:"))
        bl.addWidget(self.ed_formula_bar, stretch=1)
        bl.addWidget(btn_apply_f)
        bl.addWidget(self.chk_show_formulas)
        bl.addWidget(btn_clear_sheet)
        lay.addWidget(bar_card)

        self.sheet = QTableWidget(SHEET_ROWS, SHEET_COLS)
        self.sheet.setItemDelegate(_FormulaDelegate(self._sheet_formulas, self.sheet))
        self.sheet.setHorizontalHeaderLabels([chr(ord("A") + c) for c in range(SHEET_COLS)])
        self.sheet.setVerticalHeaderLabels([str(r + 1) for r in range(SHEET_ROWS)])
        self.sheet.setAlternatingRowColors(True)
        for c in range(SHEET_COLS):
            self.sheet.setColumnWidth(c, 96)
        self.sheet.currentCellChanged.connect(self._on_sheet_cell_selected)
        self.sheet.cellChanged.connect(self._on_sheet_cell_edited)
        lay.addWidget(self.sheet, stretch=1)

        hint = QLabel("Safe Formula Engine: Supports =SUM(), =AVG(), =MEAN(), =MIN(), =MAX(), =COUNT(), cell refs (=A1*2+B1), and trig/log functions.")
        hint.setProperty("role", "subtitle")
        lay.addWidget(hint)
        return tab

    def _seed_sample_spreadsheet(self) -> None:
        seed = {
            "A1": "10", "B1": "2.5", "C1": "=A1*B1",
            "A2": "20", "B2": "3.0", "C2": "=A2*B2",
            "A3": "35", "B3": "1.5", "C3": "=A3*B3",
            "A4": "50", "B4": "4.0", "C4": "=A4*B4",
            "A6": "=SUM(A1:A4)",
            "B6": "=AVG(B1:B4)",
            "C6": "=SUM(C1:C4)",
            "C7": "=MAX(C1:C4)",
            "C8": "=MIN(C1:C4)",
            "C9": "=COUNT(C1:C4)",
        }
        self._sheet_formulas.update(seed)
        self._recalculate_sheet()
        self.sheet.setCurrentCell(0, 2)

    def _on_sheet_cell_selected(self, row: int, col: int, _pr: int, _pc: int) -> None:
        if row < 0 or col < 0:
            return
        cid = _cell_id(row, col)
        self.lbl_active_cell.setText(cid)
        self.ed_formula_bar.setText(self._sheet_formulas.get(cid, ""))

    def _commit_formula_bar(self) -> None:
        row = max(0, self.sheet.currentRow())
        col = max(0, self.sheet.currentColumn())
        cid = _cell_id(row, col)
        raw = self.ed_formula_bar.text().strip()
        if raw:
            self._sheet_formulas[cid] = raw
        else:
            self._sheet_formulas.pop(cid, None)
        self._recalculate_sheet()

    def _on_sheet_cell_edited(self, row: int, col: int) -> None:
        if self._updating_sheet:
            return
        item = self.sheet.item(row, col)
        cid = _cell_id(row, col)
        raw = item.text().strip() if item else ""
        if raw:
            self._sheet_formulas[cid] = raw
        else:
            self._sheet_formulas.pop(cid, None)
        if row == self.sheet.currentRow() and col == self.sheet.currentColumn():
            self.ed_formula_bar.setText(raw)
        QTimer.singleShot(0, self._recalculate_sheet)

    def _toggle_show_formulas(self, checked: bool) -> None:
        self._show_raw_formulas = checked
        self._recalculate_sheet()

    def _clear_spreadsheet(self) -> None:
        self._sheet_formulas.clear()
        self._updating_sheet = True
        self.sheet.clearContents()
        self._updating_sheet = False
        self.ed_formula_bar.clear()

    def _recalculate_sheet(self) -> None:
        evaluated = self.ctx.math_engine.evaluate_spreadsheet(self._sheet_formulas)
        self._updating_sheet = True
        try:
            active_coords: set[tuple[int, int]] = set()
            for cid, raw_formula in self._sheet_formulas.items():
                col = ord(cid[0]) - ord("A")
                row = int(cid[1:]) - 1
                if 0 <= row < SHEET_ROWS and 0 <= col < SHEET_COLS:
                    active_coords.add((row, col))
                    if self._show_raw_formulas:
                        disp = raw_formula
                    else:
                        _, _, disp = evaluated.get(cid, (True, raw_formula, raw_formula))
                    item = self.sheet.item(row, col)
                    if item is None:
                        item = QTableWidgetItem(disp)
                        self.sheet.setItem(row, col, item)
                    elif item.text() != disp:
                        item.setText(disp)
                    item.setToolTip(f"{cid}: {raw_formula}")
            for r in range(SHEET_ROWS):
                for c in range(SHEET_COLS):
                    if (r, c) not in active_coords:
                        item = self.sheet.item(r, c)
                        if item is not None and (item.text() or item.toolTip()):
                            item.setText("")
                            item.setToolTip("")
        finally:
            self._updating_sheet = False