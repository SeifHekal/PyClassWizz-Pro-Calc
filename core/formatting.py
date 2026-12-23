"""Real, complex, engineering, DMS, and LaTeX number formatting utilities."""

from __future__ import annotations

import math
import re
from typing import Any

import sympy as sp

from core.constants import ENG_EXPONENT_SYMBOLS, CalcSettings, NumberFormat


def _dms_to_decimal_expr(d: Any, m: Any = 0, s: Any = 0) -> sp.Expr:
    d_e = sp.sympify(d)
    m_e = sp.sympify(m)
    s_e = sp.sympify(s)
    sign = -1 if d_e.is_number and float(d_e) < 0 else 1
    mag = sp.Abs(d_e) + sp.Abs(m_e) / sp.Integer(60) + sp.Abs(s_e) / sp.Integer(3600)
    return sign * mag


def decimal_to_dms_str(val: float) -> str:
    sign = "-" if val < 0 else ""
    av = abs(val)
    deg = int(av)
    rem = (av - deg) * 60.0
    minutes = int(rem)
    seconds = round((rem - minutes) * 60.0, 4)
    if seconds >= 60.0:
        seconds = 0.0
        minutes += 1
    if minutes >= 60:
        minutes -= 60
        deg += 1
    sec_str = f"{seconds:.4f}".rstrip("0").rstrip(".")
    return f"{sign}{deg}° {minutes}' {sec_str}\""


def format_number(value: float, settings: CalcSettings) -> str:
    """Format a real float according to Norm1, Norm2, Fix, Sci, or Eng rules."""
    if math.isnan(value):
        return "NaN"
    if math.isinf(value):
        return "-∞" if value < 0 else "∞"
    prec = max(0, min(9, settings.precision))
    if value == 0.0:
        if settings.number_format == NumberFormat.FIX:
            return f"{0.0:.{prec}f}"
        if settings.number_format == NumberFormat.SCI:
            return f"{0.0:.{prec}f}×10^0"
        return "0"

    fmt = settings.number_format
    abs_val = abs(value)

    if fmt == NumberFormat.FIX:
        if abs_val >= 1e10:
            return _format_sci(value, prec)
        return f"{value:.{prec}f}"
    if fmt == NumberFormat.SCI:
        return _format_sci(value, prec)
    if fmt == NumberFormat.ENG:
        return format_eng_number(value, sig_digits=6)

    low_thresh = 1e-2 if fmt == NumberFormat.NORM1 else 1e-9
    if abs_val < low_thresh or abs_val >= 1e10:
        return _format_sci_clean(value, 10)
    txt = f"{value:.10g}"
    if "e" in txt or "E" in txt:
        txt = f"{value:.10f}".rstrip("0").rstrip(".")
    return txt


def _format_sci(value: float, decimals: int) -> str:
    exp = int(math.floor(math.log10(abs(value))))
    mant = value / (10.0**exp)
    if round(abs(mant), decimals) >= 10.0:
        mant /= 10.0
        exp += 1
    return f"{mant:.{decimals}f}×10^{exp}"


def _format_sci_clean(value: float, sig_figs: int = 10) -> str:
    exp = int(math.floor(math.log10(abs(value))))
    mant = value / (10.0**exp)
    mant_str = f"{mant:.{sig_figs - 1}f}".rstrip("0").rstrip(".")
    if abs(float(mant_str)) >= 10.0:
        mant_str = f"{mant / 10.0:.{sig_figs - 1}f}".rstrip("0").rstrip(".")
        exp += 1
    return f"{mant_str}×10^{exp}"


def format_eng_number(value: float, sig_digits: int = 6) -> str:
    if abs(value) < 1e-30:
        return "0"
    exp = int(math.floor(math.log10(abs(value))))
    eng_exp = max(-24, min(24, (exp // 3) * 3))
    scaled = value / (10.0**eng_exp)
    if abs(scaled) >= 1000.0 and eng_exp < 24:
        scaled /= 1000.0
        eng_exp += 3
    num_str = f"{scaled:.{sig_digits}g}"
    if "e" in num_str or "E" in num_str:
        num_str = f"{scaled:.4f}".rstrip("0").rstrip(".")
    sym = ENG_EXPONENT_SYMBOLS.get(eng_exp, f"×10^{eng_exp}")
    return f"{num_str}{sym}" if sym else num_str


def format_complex(z: complex, settings: CalcSettings) -> str:
    imag_sym = settings.imag_unit.value
    re_val = float(z.real)
    im_val = float(z.imag)
    mag = abs(z)
    if mag > 0 and abs(im_val) < 1e-13 * mag:
        im_val = 0.0
    if mag > 0 and abs(re_val) < 1e-13 * mag:
        re_val = 0.0

    if im_val == 0.0:
        return format_number(re_val, settings)
    im_abs_str = format_number(abs(im_val), settings)
    if re_val == 0.0:
        sign = "-" if im_val < 0 else ""
        return f"{sign}{im_abs_str}{imag_sym}"
    re_str = format_number(re_val, settings)
    op = " + " if im_val > 0 else " - "
    return f"{re_str}{op}{im_abs_str}{imag_sym}"


def decimal_str_to_latex(dec_str: str) -> str:
    out = re.sub(r"×10\^(-?\d+)", r" \\times 10^{\1}", dec_str)
    return out.replace("∞", r"\infty").replace("µ", r"\mu ")
