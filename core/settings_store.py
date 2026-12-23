"""Persistent user preferences and window geometry store backed by QSettings."""

from __future__ import annotations

import json
from typing import Any

from PySide6.QtCore import QByteArray, QSettings
from PySide6.QtWidgets import QWidget

from core.constants import AngleUnit, CalcSettings, ImagUnit, NumberFormat


class SettingsStore:
    """Typed wrapper over QSettings for saving and restoring app preferences."""

    def __init__(self, settings: QSettings | None = None) -> None:
        self._qs = settings if settings is not None else QSettings("PyClassWiz", "PyClassWiz Pro")

    def save_calc_settings(self, calc: CalcSettings) -> None:
        self._qs.beginGroup("calc")
        self._qs.setValue("angle_unit", calc.angle_unit.value)
        self._qs.setValue("imag_unit", calc.imag_unit.value)
        self._qs.setValue("number_format", calc.number_format.value)
        self._qs.setValue("precision", int(calc.precision))
        self._qs.setValue("si_prefixes_enabled", bool(calc.si_prefixes_enabled))
        self._qs.endGroup()

    def load_calc_settings(self, target: CalcSettings) -> CalcSettings:
        self._qs.beginGroup("calc")
        try:
            au = str(self._qs.value("angle_unit", target.angle_unit.value))
            if au in {e.value for e in AngleUnit}:
                target.angle_unit = AngleUnit(au)
            iu = str(self._qs.value("imag_unit", target.imag_unit.value))
            if iu in {e.value for e in ImagUnit}:
                target.imag_unit = ImagUnit(iu)
            nf = str(self._qs.value("number_format", target.number_format.value))
            if nf in {e.value for e in NumberFormat}:
                target.number_format = NumberFormat(nf)
            prec = self._qs.value("precision", target.precision)
            try:
                target.precision = max(0, min(9, int(prec)))
            except (TypeError, ValueError):
                pass
            si = self._qs.value("si_prefixes_enabled", target.si_prefixes_enabled)
            if isinstance(si, bool):
                target.si_prefixes_enabled = si
            elif isinstance(si, str):
                target.si_prefixes_enabled = si.lower() in ("1", "true", "yes")
        finally:
            self._qs.endGroup()
        return target

    def save_ui_prefs(
        self,
        *,
        theme: str,
        language: str,
        active_mode: str,
        sidebar_collapsed: bool,
    ) -> None:
        self._qs.beginGroup("ui")
        self._qs.setValue("theme", theme)
        self._qs.setValue("language", language)
        self._qs.setValue("active_mode", active_mode)
        self._qs.setValue("sidebar_collapsed", bool(sidebar_collapsed))
        self._qs.endGroup()

    def load_ui_prefs(self) -> dict[str, Any]:
        self._qs.beginGroup("ui")
        try:
            theme = str(self._qs.value("theme", "dark"))
            if theme not in ("dark", "light"):
                theme = "dark"
            language = str(self._qs.value("language", "en"))
            if language not in ("en", "ar"):
                language = "en"
            active_mode = str(self._qs.value("active_mode", "calc"))
            raw_col = self._qs.value("sidebar_collapsed", False)
            collapsed = raw_col if isinstance(raw_col, bool) else str(raw_col).lower() in ("1", "true", "yes")
            return {
                "theme": theme,
                "language": language,
                "active_mode": active_mode,
                "sidebar_collapsed": collapsed,
            }
        finally:
            self._qs.endGroup()

    def save_window_geometry(self, window: QWidget) -> None:
        self._qs.beginGroup("window")
        self._qs.setValue("geometry", window.saveGeometry())
        self._qs.endGroup()

    def restore_window_geometry(self, window: QWidget) -> bool:
        self._qs.beginGroup("window")
        try:
            geom = self._qs.value("geometry")
            if isinstance(geom, QByteArray) and not geom.isEmpty():
                return bool(window.restoreGeometry(geom))
            return False
        finally:
            self._qs.endGroup()

    def save_unit_favorites(self, favorites: list[tuple[str, str, str, str, str]]) -> None:
        self._qs.beginGroup("units")
        self._qs.setValue("favorites", json.dumps([list(item) for item in favorites]))
        self._qs.endGroup()

    def load_unit_favorites(
        self, default: list[tuple[str, str, str, str, str]]
    ) -> list[tuple[str, str, str, str, str]]:
        self._qs.beginGroup("units")
        try:
            raw = self._qs.value("favorites", "")
            if not raw or not isinstance(raw, str):
                return list(default)
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                out = [tuple(str(x) for x in row) for row in parsed if isinstance(row, list) and len(row) == 5]
                if out:
                    return out  # type: ignore[return-value]
            return list(default)
        except Exception:
            return list(default)
        finally:
            self._qs.endGroup()

    def sync(self) -> None:
        self._qs.sync()
