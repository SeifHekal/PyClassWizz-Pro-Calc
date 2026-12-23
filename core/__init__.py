"""Core mathematical, computer science, and electrical engineering engines for PyClassWiz Pro.

Exports are loaded lazily so importing one engine does not eagerly load all heavy dependencies.
"""

from __future__ import annotations

from typing import Any

_LAZY_MAP: dict[str, tuple[str, str]] = {
    "CircuitEngine": ("core.circuit_engine", "CircuitEngine"),
    "CircuitError": ("core.circuit_engine", "CircuitError"),
    "format_eng_si": ("core.circuit_engine", "format_eng_si"),
    "parse_eng_value": ("core.circuit_engine", "parse_eng_value"),
    "BaseType": ("core.cs_engine", "BaseType"),
    "BooleanLogicEngine": ("core.cs_engine", "BooleanLogicEngine"),
    "CSEngine": ("core.cs_engine", "CSEngine"),
    "CSError": ("core.cs_engine", "CSError"),
    "IEEE754Converter": ("core.cs_engine", "IEEE754Converter"),
    "ProgrammerEngine": ("core.cs_engine", "ProgrammerEngine"),
    "TextEncodingConverter": ("core.cs_engine", "TextEncodingConverter"),
    "AngleUnit": ("core.math_engine", "AngleUnit"),
    "CalcSettings": ("core.math_engine", "CalcSettings"),
    "ImagUnit": ("core.math_engine", "ImagUnit"),
    "MathEngine": ("core.math_engine", "MathEngine"),
    "MathResult": ("core.math_engine", "MathResult"),
    "NumberFormat": ("core.math_engine", "NumberFormat"),
}

__all__ = list(_LAZY_MAP.keys())


def __getattr__(name: str) -> Any:
    if name in _LAZY_MAP:
        mod_name, attr_name = _LAZY_MAP[name]
        mod = __import__(mod_name, fromlist=[attr_name])
        val = getattr(mod, attr_name)
        globals()[name] = val
        return val
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
