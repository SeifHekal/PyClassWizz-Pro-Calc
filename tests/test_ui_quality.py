"""Headless PySide6 UI quality tests: mnemonic ampersands, keypad overlaps, and 2nd/Hyp toggles."""

from __future__ import annotations

import os
import re
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QRect
from PySide6.QtWidgets import QApplication, QPushButton, QTabWidget

from ui.main_window import AppContext, MODE_REGISTRY, ModeLoadErrorWidget, PyClassWizMainWindow

_UNESCAPED_AMP = re.compile(r"(?<!&)&(?!&)")


class TestUIQuality(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QApplication.instance() or QApplication(sys.argv)
        cls._ctx = AppContext()
        cls._win = PyClassWizMainWindow(cls._ctx)
        cls._win.resize(1380, 860)
        cls._win.show()
        cls._app.processEvents()
        for key, *_ in MODE_REGISTRY:
            cls._win.switch_mode(key)
        cls._app.processEvents()

    def test_no_mode_load_errors(self) -> None:
        errs = [k for k, w in self._win._mode_widgets.items() if isinstance(w, ModeLoadErrorWidget)]
        self.assertEqual(errs, [])

    def test_no_unescaped_ampersands_in_buttons_or_tabs(self) -> None:
        bad: list[str] = []
        for btn in self._win.findChildren(QPushButton):
            txt = btn.text()
            if _UNESCAPED_AMP.search(txt):
                bad.append(f"QPushButton({txt!r})")
        for tw in self._win.findChildren(QTabWidget):
            for i in range(tw.count()):
                txt = tw.tabText(i)
                if _UNESCAPED_AMP.search(txt):
                    bad.append(f"QTabWidget({txt!r})")
        self.assertEqual(bad, [], f"Unescaped '&' mnemonics found: {bad}")

    def test_calculate_keypad_zero_overlaps_at_min_and_default_sizes(self) -> None:
        self._win.switch_mode("calc")
        calc = self._win._mode_widgets["calc"]
        for w, h in ((1380, 860), (1020, 680)):
            with self.subTest(size=(w, h)):
                self._win.resize(w, h)
                self._app.processEvents()
                rects: list[tuple[str, QRect]] = []
                for btn in calc._keypad_buttons:
                    if btn.isVisible():
                        tl = btn.mapTo(calc, QPoint(0, 0))
                        rects.append((btn.text(), QRect(tl, btn.size())))
                self.assertGreaterEqual(len(rects), 40)
                overlaps: list[str] = []
                for i in range(len(rects)):
                    for j in range(i + 1, len(rects)):
                        n1, r1 = rects[i]
                        n2, r2 = rects[j]
                        if r1.intersects(r2):
                            overlaps.append(f"{n1!r} {r1.getRect()} vs {n2!r} {r2.getRect()}")
                self.assertEqual(overlaps, [], f"Overlapping keypad buttons at {w}x{h}: {overlaps[:5]}")

    def test_shift_and_hyp_toggles_update_trig_labels(self) -> None:
        self._win.switch_mode("calc")
        calc = self._win._mode_widgets["calc"]
        sin_btn = calc._shift_bindings[0][0]

        calc.btn_2nd.setChecked(False)
        calc.btn_hyp.setChecked(False)
        self.assertEqual(sin_btn.text(), "sin")

        calc.btn_2nd.setChecked(True)
        self.assertEqual(sin_btn.text(), "sin⁻¹")

        calc.btn_hyp.setChecked(True)
        self.assertEqual(sin_btn.text(), "sinh⁻¹")

        calc.btn_2nd.setChecked(False)
        self.assertEqual(sin_btn.text(), "sinh")

        calc.btn_hyp.setChecked(False)
        self.assertEqual(sin_btn.text(), "sin")

    def test_unified_display_composing_result_and_post_equals_chaining(self) -> None:
        from PySide6.QtWidgets import QLineEdit

        self._win.switch_mode("calc")
        calc = self._win._mode_widgets["calc"]
        disp = self._win.natural_display

        # Separate CalcExprInput is gone; unified CalcDisplayInput lives in NaturalDisplayWidget
        self.assertIsNone(self._win.findChild(QLineEdit, "CalcExprInput"))
        self.assertIs(calc.ed_expr, disp.expr_input)

        disp.all_clear()
        self.assertTrue(disp.is_composing())
        calc._insert_token("2")
        calc._insert_token("+")
        calc._insert_token("3")
        self.assertEqual(disp.expr_input.text(), "2+3")

        calc.evaluate_current()
        self.assertFalse(disp.is_composing())
        self.assertEqual(disp.lbl_expr_echo.text(), "2+3")

        # Operator after '=' chains from Ans
        calc._insert_token("×")
        self.assertTrue(disp.is_composing())
        self.assertEqual(disp.expr_input.text(), "Ans×")
        calc._insert_token("4")
        calc.evaluate_current()
        self.assertAlmostEqual(float(self._ctx.math_engine.ans), 20.0, places=9)

        # Digit after '=' starts a fresh expression
        calc._insert_token("7")
        self.assertTrue(disp.is_composing())
        self.assertEqual(disp.expr_input.text(), "7")

        # Backspace from Result re-opens last expression for editing
        calc.evaluate_current()
        self.assertFalse(disp.is_composing())
        calc._backspace()
        self.assertTrue(disp.is_composing())
        self.assertEqual(disp.expr_input.text(), "7")

    def test_complex_calculator_keypad_zero_overlaps_and_eval(self) -> None:
        from core.math_engine import ImagUnit

        self._win.switch_mode("complex")
        comp = self._win._mode_widgets["complex"]
        comp.tabs.setCurrentIndex(0)
        disp = self._win.natural_display
        self.assertTrue(disp._interactive)

        for w, h in ((1380, 860), (1020, 680)):
            with self.subTest(size=(w, h)):
                self._win.resize(w, h)
                self._app.processEvents()
                rects: list[tuple[str, QRect]] = []
                for btn in comp._keypad_buttons:
                    if btn.isVisible():
                        tl = btn.mapTo(comp, QPoint(0, 0))
                        rects.append((btn.text(), QRect(tl, btn.size())))
                self.assertGreaterEqual(len(rects), 40)
                overlaps: list[str] = []
                for i in range(len(rects)):
                    for j in range(i + 1, len(rects)):
                        n1, r1 = rects[i]
                        n2, r2 = rects[j]
                        if r1.intersects(r2):
                            overlaps.append(f"{n1!r} {r1.getRect()} vs {n2!r} {r2.getRect()}")
                self.assertEqual(overlaps, [], f"Overlapping complex keypad buttons at {w}x{h}: {overlaps[:5]}")

        # Verify i/j key sync with ImagUnit
        self._win._set_imag_unit(ImagUnit.J)
        self.assertEqual(comp.btn_imag_unit.text(), "j")
        self._win._set_imag_unit(ImagUnit.I)
        self.assertEqual(comp.btn_imag_unit.text(), "i")

        # Evaluate complex expression via unified display
        disp.all_clear()
        for tok in ("3", "+", "4", "i"):
            comp._insert_token(tok)
        comp.evaluate_current()
        self.assertFalse(disp.is_composing())
        self.assertAlmostEqual(comp._current_z.real, 3.0, places=9)
        self.assertAlmostEqual(comp._current_z.imag, 4.0, places=9)
        self.assertTrue(disp.btn_polar.isVisible())

    def test_formulas_mode_filter_and_evaluate(self) -> None:
        self._win.switch_mode("formulas")
        fw = self._win._mode_widgets["formulas"]
        self.assertGreaterEqual(fw.list_formulas.count(), 40)

        fw.cb_category.setCurrentText("Geometry")
        self.assertGreaterEqual(fw.list_formulas.count(), 10)

        fw.ed_search.setText("pythagorean")
        self.assertEqual(fw.list_formulas.count(), 1)
        self.assertIn("5", fw.lbl_res_dec.text())


if __name__ == "__main__":
    unittest.main()
