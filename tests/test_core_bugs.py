"""Phase 0 regression and security tests for PyClassWiz Pro core engines and UI registry."""

from __future__ import annotations

import importlib
import math
import unittest

import sympy as sp

from core.circuit_engine import CircuitEngine
from core.cs_engine import BaseType, BooleanLogicEngine, CSError, ProgrammerEngine, TextEncodingConverter
from core.math_engine import AngleUnit, CalcSettings, MathEngine, format_number


class TestMathEngineBugsAndSecurity(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = MathEngine()

    def test_parse_safe_rejects_unsafe_constructs(self) -> None:
        unsafe_inputs = [
            "(1).__class__",
            "__import__('os')",
            "'a'",
            '"hello"',
            "lambda x: x",
            "a[0]",
            "import os",
            "x.real",
            "{1: 2}",
            "__builtins__",
        ]
        for expr in unsafe_inputs:
            with self.subTest(expr=expr):
                with self.assertRaises((SyntaxError, sp.SympifyError, ValueError, TypeError)):
                    self.engine.parse_safe(expr)

    def test_parse_safe_accepts_valid_expressions(self) -> None:
        valid_inputs = [
            "2+3",
            "sin(30°)",
            "3.14",
            "0.5",
            "(2+3)%",
            "2∠30",
            "10||20",
            "nCr(5,2)",
            "Sum(k, k, 1, 10)",
        ]
        for expr in valid_inputs:
            with self.subTest(expr=expr):
                parsed = self.engine.parse_safe(expr)
                self.assertIsNotNone(parsed)

    def test_format_number_tiny_nonzero_not_zero(self) -> None:
        settings = CalcSettings()
        out = format_number(6.62607015e-34, settings)
        self.assertNotEqual(out, "0")
        self.assertIn("10^", out)
        self.assertEqual(format_number(0.0, settings), "0")

    def test_percentage_operator_parentheses(self) -> None:
        res1 = self.engine.evaluate("(2+3)%", record_history=False)
        self.assertTrue(res1.ok, res1.error_message)
        self.assertAlmostEqual(float(res1.numeric_value), 0.05, places=12)

        res2 = self.engine.evaluate("50%", record_history=False)
        self.assertTrue(res2.ok, res2.error_message)
        self.assertAlmostEqual(float(res2.numeric_value), 0.5, places=12)

        res3 = self.engine.evaluate("100 + (2+3)%", record_history=False)
        self.assertTrue(res3.ok, res3.error_message)
        self.assertAlmostEqual(float(res3.numeric_value), 100.05, places=12)

    def test_dms_angle_mode_and_binary_minus(self) -> None:
        self.engine.settings.angle_unit = AngleUnit.RAD
        res_rad = self.engine.evaluate("sin(30°0'0\")", record_history=False)
        self.assertTrue(res_rad.ok, res_rad.error_message)
        self.assertAlmostEqual(float(res_rad.numeric_value), 0.5, places=12)

        self.engine.settings.angle_unit = AngleUnit.DEG
        res_minus = self.engine.evaluate("10-3°30'", record_history=False)
        self.assertTrue(res_minus.ok, res_minus.error_message)
        self.assertAlmostEqual(float(res_minus.numeric_value), 6.5, places=12)

    def test_ncr_npr_and_no_c_p_shadowing(self) -> None:
        res_c = self.engine.evaluate("nCr(5,2)", record_history=False)
        self.assertTrue(res_c.ok, res_c.error_message)
        self.assertEqual(int(res_c.numeric_value), 10)

        res_p = self.engine.evaluate("nPr(5,2)", record_history=False)
        self.assertTrue(res_p.ok, res_p.error_message)
        self.assertEqual(int(res_p.numeric_value), 20)

        local_dict = self.engine._build_local_dict(use_memory=False)
        self.assertNotIn("P", local_dict)
        self.assertIsInstance(local_dict["C"], sp.Symbol)

    def test_spreadsheet_range_cap(self) -> None:
        evaluated = self.engine.evaluate_spreadsheet({"A1": "=SUM(A2:ZZ9999)"})
        ok, val, disp = evaluated["A1"]
        self.assertFalse(ok)
        self.assertEqual(disp, "#RANGE!")

    def test_sum_range_cap(self) -> None:
        res = self.engine.evaluate("Sum(sin(k), k, 1, 100000000)", record_history=False)
        self.assertFalse(res.ok)

    def test_generate_function_table_bounds_and_step(self) -> None:
        res_nan = self.engine.generate_function_table("x", float("nan"), 1.0, 0.1)
        self.assertFalse(res_nan["ok"])

        res_huge = self.engine.generate_function_table("x", -1e6, 1e6, 1e-3)
        self.assertFalse(res_huge["ok"])

        res_ok = self.engine.generate_function_table("x", 0.0, 0.3, 0.1)
        self.assertTrue(res_ok["ok"], res_ok.get("error"))
        self.assertEqual(len(res_ok["rows"]), 4)


class TestCircuitAndCSEngineBugs(unittest.TestCase):
    def test_smd_multiplier_8_and_9(self) -> None:
        ce = CircuitEngine()
        for code, expected in (("479", 4.7), ("478", 0.47), ("4709", 47.0), ("4708", 4.7)):
            with self.subTest(code=code):
                res = ce.decode_smd_code(code)
                self.assertTrue(res["ok"], res.get("error"))
                self.assertAlmostEqual(res["ohms"], expected, places=9)

    def test_decode_hex_does_not_drop_bytes(self) -> None:
        res1 = TextEncodingConverter.decode_hex("4 1 42")
        self.assertTrue(res1["ok"], res1.get("error"))
        self.assertEqual(res1["text"], "AB")

        res2 = TextEncodingConverter.decode_hex("41 42")
        self.assertTrue(res2["ok"], res2.get("error"))
        self.assertEqual(res2["text"], "AB")

        res3 = TextEncodingConverter.decode_hex("414")
        self.assertFalse(res3["ok"])

    def test_programmer_signed_negative_hex_overflow(self) -> None:
        prog = ProgrammerEngine(bit_width=8, signed=True)
        prog.parse_string("-FF", BaseType.HEX)
        self.assertTrue(prog.last_overflow)


class TestModeRegistryImports(unittest.TestCase):
    def test_mode_registry_entries_import_and_have_shortcuts(self) -> None:
        from ui.main_window import MODE_REGISTRY

        self.assertEqual(len(MODE_REGISTRY), 12)
        for key, icon, module_path, cls_name, shortcut in MODE_REGISTRY:
            with self.subTest(key=key):
                self.assertIsInstance(shortcut, str)
                self.assertTrue(shortcut.startswith("Ctrl+"), f"{key} shortcut={shortcut!r}")
                mod = importlib.import_module(module_path)
                self.assertTrue(hasattr(mod, cls_name), f"{module_path} missing {cls_name}")

        from pathlib import Path
        spec_text = (Path(__file__).resolve().parent.parent / "PyClassWizPro.spec").read_text(encoding="utf-8")
        self.assertIn('collect_submodules("ui.modes")', spec_text)
        for _key, _icon, module_path, _cls_name, _shortcut in MODE_REGISTRY:
            self.assertIn(module_path, spec_text, f"{module_path} missing from PyClassWizPro.spec")


class TestWorkerTimeout(unittest.TestCase):
    def test_run_with_timeout_returns_timeout_error(self) -> None:
        import time
        from core.worker import run_with_timeout

        t0 = time.monotonic()
        data = run_with_timeout("_sleep_test", {"seconds": 5.0}, timeout_s=0.5)
        elapsed = time.monotonic() - t0
        res = data["result"]
        self.assertFalse(res.ok)
        self.assertEqual(res.error_type, "Time Out Error")
        self.assertLess(elapsed, 4.0)


class TestPhase3EngineFixes(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = MathEngine()

    def test_sqrt_shorthand_real_odd_root_and_rnd_half_up(self) -> None:
        r1 = self.engine.evaluate("√9", record_history=False)
        self.assertTrue(r1.ok, r1.error_message)
        self.assertAlmostEqual(float(r1.numeric_value), 3.0, places=12)

        r2 = self.engine.evaluate("cbrt(-8)", record_history=False)
        self.assertTrue(r2.ok, r2.error_message)
        self.assertAlmostEqual(float(r2.numeric_value), -2.0, places=12)

        r3 = self.engine.evaluate("Rnd(2.5, 0)", record_history=False)
        self.assertTrue(r3.ok, r3.error_message)
        self.assertAlmostEqual(float(r3.numeric_value), 3.0, places=12)

    def test_phasor_does_not_clobber_ans_and_failed_eval_no_undo(self) -> None:
        self.engine.evaluate("42", record_history=True)
        self.engine.evaluate_complex_phasor("3+4i")
        self.assertEqual(int(self.engine.ans), 42)
        bad = self.engine.evaluate("1/0", record_history=True)
        self.assertFalse(bad.ok)
        self.assertTrue(self.engine.undo())
        self.assertEqual(int(self.engine.ans), 0)

    def test_repeated_polynomial_roots(self) -> None:
        res = self.engine.solve_polynomial(["1", "-2", "1"])
        self.assertTrue(res["ok"], res.get("error"))
        self.assertEqual(len(res["roots"]), 2)

    def test_circuit_phase3_fixes(self) -> None:
        from core.circuit_engine import parse_complex_eng

        z = parse_complex_eng("1e-3+j2")
        self.assertAlmostEqual(z.real, 1e-3, places=12)
        self.assertAlmostEqual(z.imag, 2.0, places=12)

        ce = CircuitEngine()
        self.assertFalse(ce.rc_rl_filter("LC", "LPF", "1k", "1u")["ok"])
        self.assertFalse(ce.rc_rl_filter("RC", "BPF", "1k", "1u")["ok"])
        self.assertFalse(ce.encode_resistor_bands("4.7k", 4, "InvalidColor")["ok"])
        self.assertFalse(ce.rf_convert("5000", "dBm")["ok"])

    def test_cs_phase3_fixes(self) -> None:
        prog = ProgrammerEngine(bit_width=8, signed=True)
        with self.assertRaises(CSError):
            prog.parse_string("--5", BaseType.DEC)

        ble = BooleanLogicEngine()
        res_not = ble.analyze("A ~B")
        self.assertTrue(res_not.ok, res_not.error)
        self.assertFalse(ble.analyze("OUT & A").ok)
        self.assertFalse(ble.analyze("10").ok)

        # Right-associative -> : (0 -> 0) -> 0 is 0, whereas 0 -> (0 -> 0) is 1
        res_imp = ble.analyze("0 -> 0 -> 0")
        self.assertTrue(res_imp.ok, res_imp.error)
        self.assertTrue(res_imp.is_tautology)

    def test_pretty_calculator_symbols_and_auto_close_parens(self) -> None:
        r_asin = self.engine.evaluate("sin⁻¹(0.5)", record_history=False)
        self.assertTrue(r_asin.ok, r_asin.error_message)
        self.assertAlmostEqual(float(r_asin.numeric_value), 30.0, places=9)

        r_cbrt = self.engine.evaluate("³√(27)", record_history=False)
        self.assertTrue(r_cbrt.ok, r_cbrt.error_message)
        self.assertAlmostEqual(float(r_cbrt.numeric_value), 3.0, places=9)

        r_log = self.engine.evaluate("log₁₀(1000)", record_history=False)
        self.assertTrue(r_log.ok, r_log.error_message)
        self.assertAlmostEqual(float(r_log.numeric_value), 3.0, places=9)

        r_pow = self.engine.evaluate("5² + 2³ + 4⁻¹", record_history=False)
        self.assertTrue(r_pow.ok, r_pow.error_message)
        self.assertAlmostEqual(float(r_pow.numeric_value), 33.25, places=9)

        r_auto = self.engine.evaluate("sin(30", record_history=False)
        self.assertTrue(r_auto.ok, r_auto.error_message)
        self.assertAlmostEqual(float(r_auto.numeric_value), 0.5, places=9)

        r_complex = self.engine.evaluate_complex_phasor("Re(3+4i) + Im(3+4i) + conj(1+2i)")
        self.assertTrue(r_complex.ok, r_complex.error_message)
        z = r_complex.extra["complex_value"]
        self.assertAlmostEqual(z.real, 8.0, places=9)
        self.assertAlmostEqual(z.imag, -2.0, places=9)

        r_phasor = self.engine.evaluate_complex_phasor("(10∠30 + 5+8j) ∥ (20−10j)")
        self.assertTrue(r_phasor.ok, r_phasor.error_message)
        self.assertIn("polar_str", r_phasor.extra)

    def test_all_computable_formulas_evaluate_cleanly(self) -> None:
        import re
        from core.formulas import FORMULAS

        self.assertGreaterEqual(len(FORMULAS), 40)
        for entry in FORMULAS:
            if not entry.expr_template:
                continue
            expr = entry.expr_template
            for var in entry.variables:
                expr = re.sub(rf"\b{re.escape(var.symbol)}\b", f"({var.default})", expr)
            with self.subTest(formula=entry.name):
                res = self.engine._eval_pure(expr)
                self.assertTrue(res.ok, f"{entry.name} failed ({expr}): {res.error_message}")


if __name__ == "__main__":
    unittest.main()
