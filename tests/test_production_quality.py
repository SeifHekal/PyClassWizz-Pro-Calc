"""Production quality tests: QSettings persistence, lazy Pint registry, modular imports, and logging."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings

from core.constants import CODATA_CONSTANTS, AngleUnit, CalcSettings, ImagUnit, NumberFormat
from core.formatting import decimal_to_dms_str, format_complex, format_number
from core.logging_config import setup_logging
from core.math_engine import MathEngine
from core.settings_store import SettingsStore
from core.units import UnitConverterEngine


class TestProductionQuality(unittest.TestCase):
    def test_settings_store_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ini_path = str(Path(tmp) / "test_prefs.ini")
            qs = QSettings(ini_path, QSettings.Format.IniFormat)
            store = SettingsStore(qs)

            calc = CalcSettings(
                angle_unit=AngleUnit.RAD,
                imag_unit=ImagUnit.J,
                number_format=NumberFormat.SCI,
                precision=6,
                si_prefixes_enabled=False,
            )
            store.save_calc_settings(calc)
            store.save_ui_prefs(theme="light", language="ar", active_mode="graph", sidebar_collapsed=True)
            favs = [("Length", "Meter (m)", "meter", "Inch (in)", "inch")]
            store.save_unit_favorites(favs)
            store.sync()

            store2 = SettingsStore(QSettings(ini_path, QSettings.Format.IniFormat))
            loaded_calc = store2.load_calc_settings(CalcSettings())
            self.assertEqual(loaded_calc.angle_unit, AngleUnit.RAD)
            self.assertEqual(loaded_calc.imag_unit, ImagUnit.J)
            self.assertEqual(loaded_calc.number_format, NumberFormat.SCI)
            self.assertEqual(loaded_calc.precision, 6)
            self.assertFalse(loaded_calc.si_prefixes_enabled)

            prefs = store2.load_ui_prefs()
            self.assertEqual(prefs["theme"], "light")
            self.assertEqual(prefs["language"], "ar")
            self.assertEqual(prefs["active_mode"], "graph")
            self.assertTrue(prefs["sidebar_collapsed"])
            self.assertEqual(store2.load_unit_favorites([]), favs)

    def test_lazy_pint_unit_registry(self) -> None:
        UnitConverterEngine._shared_ureg = None
        eng = MathEngine()
        self.assertIsNone(UnitConverterEngine._shared_ureg)
        ok, val, _ = eng.unit_converter.convert(1.0, "meter", "centimeter")
        self.assertTrue(ok)
        self.assertAlmostEqual(val, 100.0, places=6)
        self.assertIsNotNone(UnitConverterEngine._shared_ureg)

    def test_modular_exports_and_logging(self) -> None:
        self.assertGreater(len(CODATA_CONSTANTS), 40)
        self.assertEqual(format_number(0.0, CalcSettings()), "0")
        self.assertIn("i", format_complex(complex(1, 2), CalcSettings()))
        self.assertIn("°", decimal_to_dms_str(30.5))
        log_path = setup_logging()
        self.assertTrue(str(log_path).endswith(".log"))


if __name__ == "__main__":
    unittest.main()
