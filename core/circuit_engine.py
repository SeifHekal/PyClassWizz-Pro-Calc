"""Electrical & Electronic Circuits Engineering Toolkit for PyClassWiz Pro.

Supports SI engineering string inputs (e.g. '4.7k', '100uF', '2.2nH', '50Ω', '12∠30')
across all circuit calculators.
"""

from __future__ import annotations

import cmath
import math
import re
from dataclasses import dataclass
from typing import Any

import numpy as np


class CircuitError(Exception):
    """Domain or input error raised by circuit calculations."""

    def __init__(self, error_type: str, message: str) -> None:
        super().__init__(message)
        self.error_type = error_type
        self.message = message


SI_PREFIX_MULT: dict[str, float] = {
    "f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6,
    "m": 1e-3, "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9, "T": 1e12, "P": 1e15,
}

ENG_PREFIX_TABLE: tuple[tuple[int, str], ...] = (
    (-15, "f"), (-12, "p"), (-9, "n"), (-6, "µ"), (-3, "m"),
    (0, ""), (3, "k"), (6, "M"), (9, "G"), (12, "T"), (15, "P"),
)

_UNIT_SUFFIXES_MULTI: tuple[str, ...] = (
    "Ohms", "Ohm", "ohms", "ohm", "VAR", "dBuV", "dBm", "dB", "Hz", "VA", "rad/s",
)
_UNIT_SUFFIXES_SINGLE: tuple[str, ...] = ("Ω", "V", "A", "W", "F", "H", "s")

E24_SERIES: tuple[float, ...] = (
    1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0,
    3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1,
)


def parse_eng_value(raw: str | float | int) -> float:
    """Parse a float or engineering string like '4.7kΩ', '100uF', '2.2n', '-3.3m'."""
    if isinstance(raw, (int, float)):
        val = float(raw)
        if not math.isfinite(val):
            raise CircuitError("Math Error", "Non-finite numeric value.")
        return val
    text = str(raw).strip().replace(",", "").replace(" ", "")
    if not text:
        raise CircuitError("Syntax Error", "Empty numeric value.")

    stripped = text
    for suf in _UNIT_SUFFIXES_MULTI:
        if stripped.endswith(suf) and len(stripped) > len(suf):
            stripped = stripped[: -len(suf)]
            break
    else:
        for suf in _UNIT_SUFFIXES_SINGLE:
            if stripped.endswith(suf) and len(stripped) > len(suf):
                stripped = stripped[: -len(suf)]
                break

    match = re.match(r"^([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)([fpnuµμmkKMGTP]?)$", stripped)
    if not match:
        raise CircuitError("Syntax Error", f"Invalid engineering value: '{raw}'.")
    base = float(match.group(1))
    pref = match.group(2)
    mult = SI_PREFIX_MULT.get(pref, 1.0)
    res = base * mult
    if not math.isfinite(res):
        raise CircuitError("Overflow Error", f"Value '{raw}' overflows float range.")
    return res


def parse_complex_eng(raw: str | complex | float) -> complex:
    """Parse real, rectangular ('100+j50', '4.7k-2.2kj'), or polar ('120∠30') impedance/phasor."""
    if isinstance(raw, (int, float, complex)):
        return complex(raw)
    text = str(raw).strip().replace(" ", "").replace("Ω", "").replace("Ohm", "").replace("ohm", "")
    if not text:
        raise CircuitError("Syntax Error", "Empty impedance/phasor value.")

    if "∠" in text or "<" in text:
        sep = "∠" if "∠" in text else "<"
        parts = text.split(sep, 1)
        mag = parse_eng_value(parts[0])
        ang_deg = parse_eng_value(parts[1].rstrip("°"))
        return cmath.rect(mag, math.radians(ang_deg))

    if "j" not in text.lower() and "i" not in text.lower():
        return complex(parse_eng_value(text), 0.0)

    norm = text.replace("i", "j").replace("I", "j").replace("J", "j")
    terms = re.findall(
        r"[+-]?(?:(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?[fpnuµμmkKMGTP]?j?|j(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?[fpnuµμmkKMGTP]?|j)",
        norm,
    )
    if not terms or "".join(terms) != norm:
        raise CircuitError("Syntax Error", f"Invalid complex expression '{raw}'.")
    real_sum = 0.0
    imag_sum = 0.0
    for term in terms:
        if "j" in term:
            sign = -1.0 if term.startswith("-") else 1.0
            body = term.lstrip("+-").replace("j", "")
            val = 1.0 if body == "" else parse_eng_value(body)
            imag_sum += sign * val
        else:
            real_sum += parse_eng_value(term)
    return complex(real_sum, imag_sum)


def format_eng_si(value: float, unit: str = "", sig_figs: int = 4) -> str:
    """Format a scalar float using SI engineering prefixes and unit (e.g. '4.7 kΩ')."""
    if not math.isfinite(value):
        return "∞" if value > 0 else ("-∞" if value < 0 else "NaN")
    if abs(value) < 1e-24:
        return f"0 {unit}".strip()
    exp = int(math.floor(math.log10(abs(value))))
    eng_exp = max(-15, min(15, (exp // 3) * 3))
    scaled = value / (10.0**eng_exp)
    if abs(scaled) >= 1000.0 and eng_exp < 15:
        scaled /= 1000.0
        eng_exp += 3
    prefix = dict(ENG_PREFIX_TABLE).get(eng_exp, f"e{eng_exp}")
    num_s = f"{scaled:.{sig_figs}g}"
    if "e" in num_s or "E" in num_s:
        num_s = f"{scaled:.3f}".rstrip("0").rstrip(".")
    unit_full = f"{prefix}{unit}"
    return f"{num_s} {unit_full}".strip()


def format_complex_eng(z: complex, unit: str = "Ω", imag_sym: str = "j") -> str:
    re_v, im_v = z.real, z.imag
    mag = abs(z)
    if mag > 0 and abs(im_v) < 1e-12 * mag:
        return format_eng_si(re_v, unit)
    if mag > 0 and abs(re_v) < 1e-12 * mag:
        sign = "-" if im_v < 0 else ""
        return f"{sign}{imag_sym}{format_eng_si(abs(im_v), unit)}"
    op = "+" if im_v >= 0 else "-"
    return f"{format_eng_si(re_v)} {op} {imag_sym}{format_eng_si(abs(im_v))} {unit}".strip()


def nearest_e24(ohms: float) -> float:
    if ohms <= 0 or not math.isfinite(ohms):
        return 0.0
    decade = 10.0 ** math.floor(math.log10(ohms))
    norm = ohms / decade
    best = min(E24_SERIES, key=lambda s: abs(s - norm))
    if abs(10.0 - norm) < abs(best - norm):
        return 10.0 * decade
    return best * decade


@dataclass(frozen=True)
class ColorBandSpec:
    name: str
    hex_color: str
    digit: int | None
    multiplier: float | None
    tolerance: float | None
    tempco: int | None


RESISTOR_COLOR_BANDS: tuple[ColorBandSpec, ...] = (
    ColorBandSpec("Black",  "#18181B", 0,    1.0,       None,  250),
    ColorBandSpec("Brown",  "#7C4A21", 1,    1e1,       1.0,   100),
    ColorBandSpec("Red",    "#DC2626", 2,    1e2,       2.0,   50),
    ColorBandSpec("Orange", "#F97316", 3,    1e3,       None,  15),
    ColorBandSpec("Yellow", "#EAB308", 4,    1e4,       None,  25),
    ColorBandSpec("Green",  "#16A34A", 5,    1e5,       0.5,   20),
    ColorBandSpec("Blue",   "#2563EB", 6,    1e6,       0.25,  10),
    ColorBandSpec("Violet", "#7C3AED", 7,    1e7,       0.1,   5),
    ColorBandSpec("Grey",   "#6B7280", 8,    1e8,       0.05,  1),
    ColorBandSpec("White",  "#F8FAFC", 9,    1e9,       None,  None),
    ColorBandSpec("Gold",   "#D4AF37", None, 1e-1,      5.0,   None),
    ColorBandSpec("Silver", "#94A3B8", None, 1e-2,      10.0,  None),
)

COLOR_BY_NAME: dict[str, ColorBandSpec] = {c.name.lower(): c for c in RESISTOR_COLOR_BANDS}

EIA96_BASE_VALUES: tuple[int, ...] = (
    100, 102, 105, 107, 110, 113, 115, 118, 121, 124, 127, 130,
    133, 137, 140, 143, 147, 150, 154, 158, 162, 165, 169, 174,
    178, 182, 187, 191, 196, 200, 205, 210, 215, 221, 226, 232,
    237, 243, 249, 255, 261, 267, 274, 280, 287, 294, 301, 309,
    316, 324, 332, 340, 348, 357, 365, 374, 383, 392, 402, 412,
    422, 432, 442, 453, 464, 475, 487, 499, 511, 523, 536, 549,
    562, 576, 590, 604, 619, 634, 649, 665, 681, 698, 715, 732,
    750, 768, 787, 806, 825, 845, 866, 887, 909, 931, 953, 976,
)

EIA96_MULTIPLIERS: dict[str, float] = {
    "Z": 0.001, "Y": 0.01, "R": 0.01, "X": 0.1, "S": 0.1,
    "A": 1.0, "B": 10.0, "H": 10.0, "C": 100.0, "D": 1e3, "E": 1e4, "F": 1e5,
}


class CircuitEngine:
    """Comprehensive Electrical & Electronic Circuits Calculation Engine."""

    def solve_ohms_law(
        self,
        voltage: str | float | None = None,
        current: str | float | None = None,
        resistance: str | float | None = None,
        power: str | float | None = None,
    ) -> dict[str, Any]:
        def _opt(val: str | float | None) -> float | None:
            if val is None or (isinstance(val, str) and not val.strip()):
                return None
            return parse_eng_value(val)

        try:
            V, I, R, P = _opt(voltage), _opt(current), _opt(resistance), _opt(power)
            provided = [k for k, v in (("V", V), ("I", I), ("R", R), ("P", P)) if v is not None]
            if len(provided) != 2:
                return {"ok": False, "error": f"Input Error: Enter exactly 2 of (V, I, R, P); got {len(provided)}."}
            if R is not None and R <= 0:
                return {"ok": False, "error": "Domain Error: Resistance R must be strictly positive."}
            if P is not None and P < 0:
                return {"ok": False, "error": "Domain Error: Dissipated DC power P cannot be negative."}

            formulas: list[str] = []
            if V is not None and I is not None:
                if abs(I) < 1e-18:
                    return {"ok": False, "error": "Math Error: Current I = 0 gives undefined resistance R = V/I."}
                R, P, formulas = V / I, V * I, ["R = V / I", "P = V · I"]
            elif V is not None and R is not None:
                I, P, formulas = V / R, (V**2) / R, ["I = V / R", "P = V² / R"]
            elif I is not None and R is not None:
                V, P, formulas = I * R, (I**2) * R, ["V = I · R", "P = I² · R"]
            elif V is not None and P is not None:
                if abs(V) < 1e-18:
                    return {"ok": False, "error": "Math Error: Voltage V = 0 cannot solve I = P/V."}
                I, R, formulas = P / V, ((V**2) / P if P > 0 else float("inf")), ["I = P / V", "R = V² / P"]
            elif I is not None and P is not None:
                if abs(I) < 1e-18:
                    return {"ok": False, "error": "Math Error: Current I = 0 cannot solve V = P/I."}
                V, R, formulas = P / I, P / (I**2), ["V = P / I", "R = P / I²"]
            elif R is not None and P is not None:
                V, I, formulas = math.sqrt(P * R), math.sqrt(P / R), ["V = √(P · R)", "I = √(P / R)"]
            else:
                return {"ok": False, "error": "Input Error: Unhandled parameter pair."}

            return {
                "ok": True, "V": V, "I": I, "R": R, "P": P,
                "V_fmt": format_eng_si(V, "V"), "I_fmt": format_eng_si(I, "A"),
                "R_fmt": format_eng_si(R, "Ω"), "P_fmt": format_eng_si(P, "W"),
                "formulas": formulas,
            }
        except CircuitError as exc:
            return {"ok": False, "error": f"{exc.error_type}: {exc.message}"}
        except (ArithmeticError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: {exc}"}

    def solve_ac_power(
        self,
        v_mag: str | float, v_angle_deg: str | float,
        i_mag: str | float, i_angle_deg: str | float,
        values_are_peak: bool = False,
    ) -> dict[str, Any]:
        try:
            vm, va = parse_eng_value(v_mag), parse_eng_value(v_angle_deg)
            im, ia = parse_eng_value(i_mag), parse_eng_value(i_angle_deg)
            if vm < 0 or im < 0:
                return {"ok": False, "error": "Domain Error: Phasor magnitudes must be non-negative."}

            v_rms = vm / math.sqrt(2.0) if values_are_peak else vm
            i_rms = im / math.sqrt(2.0) if values_are_peak else im
            V_ph = cmath.rect(v_rms, math.radians(va))
            I_ph = cmath.rect(i_rms, math.radians(ia))

            S_complex = V_ph * I_ph.conjugate()
            S_app, P_act, Q_rea = abs(S_complex), S_complex.real, S_complex.imag
            phi_deg = ((va - ia + 180.0) % 360.0) - 180.0
            pf = math.cos(math.radians(phi_deg))

            if abs(Q_rea) < 1e-12 * max(1.0, S_app):
                pf_type = "Unity (Resistive)"
            elif Q_rea > 0:
                pf_type = "Lagging (Inductive)"
            else:
                pf_type = "Leading (Capacitive)"

            Z_load = V_ph / I_ph if abs(I_ph) > 1e-18 else complex(float("inf"), 0.0)
            return {
                "ok": True, "V_rms": v_rms, "I_rms": i_rms, "S_complex": S_complex,
                "S": S_app, "P": P_act, "Q": Q_rea, "phase_deg": phi_deg, "pf": pf,
                "pf_type": pf_type, "Z_load": Z_load,
                "S_fmt": format_eng_si(S_app, "VA"), "P_fmt": format_eng_si(P_act, "W"),
                "Q_fmt": format_eng_si(Q_rea, "VAR"),
                "Z_rect_fmt": format_complex_eng(Z_load, "Ω") if math.isfinite(abs(Z_load)) else "∞ Ω",
                "Z_polar_fmt": f"{format_eng_si(abs(Z_load), 'Ω')} ∠ {math.degrees(cmath.phase(Z_load)):.3f}°"
                if math.isfinite(abs(Z_load)) else "∞ Ω",
            }
        except CircuitError as exc:
            return {"ok": False, "error": f"{exc.error_type}: {exc.message}"}
        except (ArithmeticError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: {exc}"}

    def voltage_divider_forward(
        self, v_in: str | float, r1: str | float, r2: str | float, r_load: str | float | None = None,
    ) -> dict[str, Any]:
        try:
            vin, r1_v, r2_v = parse_eng_value(v_in), parse_eng_value(r1), parse_eng_value(r2)
            if r1_v < 0 or r2_v <= 0:
                return {"ok": False, "error": "Domain Error: Require R1 >= 0 and R2 > 0."}
            loaded = r_load is not None and (not isinstance(r_load, str) or bool(r_load.strip()))
            v_unloaded = vin * r2_v / (r1_v + r2_v)
            if loaded:
                rl_v = parse_eng_value(r_load)  # type: ignore[arg-type]
                if rl_v <= 0:
                    return {"ok": False, "error": "Domain Error: Load resistance RL must be > 0."}
                r_lower = (r2_v * rl_v) / (r2_v + rl_v)
            else:
                rl_v, r_lower = None, r2_v

            r_total = r1_v + r_lower
            v_out = vin * r_lower / r_total
            i_total = vin / r_total
            i_r2 = v_out / r2_v
            i_load = v_out / rl_v if rl_v is not None else 0.0
            p_r1, p_r2 = (i_total**2) * r1_v, (v_out**2) / r2_v
            p_rl = (v_out**2) / rl_v if rl_v is not None else 0.0
            loading_err_pct = ((v_out - v_unloaded) / v_unloaded * 100.0) if abs(v_unloaded) > 1e-18 else 0.0

            return {
                "ok": True, "loaded": loaded, "V_out": v_out, "V_unloaded": v_unloaded,
                "R_lower_eq": r_lower, "I_total": i_total, "I_R2": i_r2, "I_load": i_load,
                "P_R1": p_r1, "P_R2": p_r2, "P_RL": p_rl, "loading_error_pct": loading_err_pct,
                "V_out_fmt": format_eng_si(v_out, "V"), "I_total_fmt": format_eng_si(i_total, "A"),
                "I_load_fmt": format_eng_si(i_load, "A"), "P_R1_fmt": format_eng_si(p_r1, "W"),
                "P_R2_fmt": format_eng_si(p_r2, "W"), "P_RL_fmt": format_eng_si(p_rl, "W"),
            }
        except CircuitError as exc:
            return {"ok": False, "error": f"{exc.error_type}: {exc.message}"}
        except (ArithmeticError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: {exc}"}

    def voltage_divider_reverse_r2(
        self, v_in: str | float, v_out_target: str | float, r1: str | float, r_load: str | float | None = None,
    ) -> dict[str, Any]:
        try:
            vin, vout, r1_v = parse_eng_value(v_in), parse_eng_value(v_out_target), parse_eng_value(r1)
            if r1_v <= 0:
                return {"ok": False, "error": "Domain Error: R1 must be strictly positive."}
            if vin == 0 or (vout / vin) <= 0 or (vout / vin) >= 1.0:
                return {"ok": False, "error": "Domain Error: Target V_out must lie strictly between 0 and V_in."}

            ratio = vout / vin
            r_lower_needed = r1_v * ratio / (1.0 - ratio)
            loaded = r_load is not None and (not isinstance(r_load, str) or bool(r_load.strip()))
            if loaded:
                rl_v = parse_eng_value(r_load)  # type: ignore[arg-type]
                if rl_v <= 0:
                    return {"ok": False, "error": "Domain Error: RL must be > 0."}
                v_max_loaded = vin * rl_v / (r1_v + rl_v)
                if r_lower_needed >= rl_v:
                    return {
                        "ok": False,
                        "error": f"Infeasible Target: With RL={format_eng_si(rl_v, 'Ω')}, maximum possible V_out is {format_eng_si(v_max_loaded, 'V')}.",
                    }
                r2_exact = (r_lower_needed * rl_v) / (rl_v - r_lower_needed)
            else:
                r2_exact = r_lower_needed

            r2_e24 = nearest_e24(r2_exact)
            actual = self.voltage_divider_forward(vin, r1_v, r2_e24, r_load)
            if not actual.get("ok"):
                return actual
            return {
                "ok": True, "R2_exact": r2_exact, "R2_exact_fmt": format_eng_si(r2_exact, "Ω"),
                "R2_e24": r2_e24, "R2_e24_fmt": format_eng_si(r2_e24, "Ω"),
                "V_out_with_e24": actual["V_out"], "V_out_with_e24_fmt": actual["V_out_fmt"],
            }
        except CircuitError as exc:
            return {"ok": False, "error": f"{exc.error_type}: {exc.message}"}
        except (ArithmeticError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: {exc}"}
        except (ArithmeticError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: {exc}"}

    def current_divider(self, i_in: str | float, resistors: list[str | float]) -> dict[str, Any]:
        try:
            iin = parse_eng_value(i_in)
            rs = [parse_eng_value(r) for r in resistors if str(r).strip() != ""]
            if len(rs) < 2:
                return {"ok": False, "error": "Input Error: Provide at least 2 parallel branch resistors."}
            if any(r <= 0 for r in rs):
                return {"ok": False, "error": "Domain Error: All branch resistances must be > 0."}
            r_eq = 1.0 / sum(1.0 / r for r in rs)
            v_bus = iin * r_eq
            branches = []
            for idx, r in enumerate(rs, start=1):
                ib = v_bus / r
                pb = (ib**2) * r
                branches.append({
                    "branch": f"R{idx}", "R": r, "R_fmt": format_eng_si(r, "Ω"),
                    "I": ib, "I_fmt": format_eng_si(ib, "A"),
                    "P": pb, "P_fmt": format_eng_si(pb, "W"),
                    "share_pct": (ib / iin * 100.0) if abs(iin) > 1e-18 else 0.0,
                })
            return {
                "ok": True, "R_eq": r_eq, "R_eq_fmt": format_eng_si(r_eq, "Ω"),
                "V_bus": v_bus, "V_bus_fmt": format_eng_si(v_bus, "V"), "branches": branches,
            }
        except CircuitError as exc:
            return {"ok": False, "error": f"{exc.error_type}: {exc.message}"}
        except (ArithmeticError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: {exc}"}

    def combine_components(self, component_type: str, values: list[str | float]) -> dict[str, Any]:
        ctype = component_type.upper()
        unit_map = {"R": "Ω", "L": "H", "C": "F"}
        if ctype not in unit_map:
            return {"ok": False, "error": "Component type must be 'R', 'L', or 'C'."}
        try:
            vals = [parse_eng_value(v) for v in values if str(v).strip() != ""]
            if not vals:
                return {"ok": False, "error": "Input Error: Enter at least one component value."}
            if any(v <= 0 for v in vals):
                return {"ok": False, "error": "Domain Error: Component values must be strictly positive."}
            sum_val = sum(vals)
            recip_val = 1.0 / sum(1.0 / v for v in vals)
            series_eq, parallel_eq = (sum_val, recip_val) if ctype in ("R", "L") else (recip_val, sum_val)
            u = unit_map[ctype]
            return {
                "ok": True, "component_type": ctype, "count": len(vals),
                "series": series_eq, "parallel": parallel_eq,
                "series_fmt": format_eng_si(series_eq, u), "parallel_fmt": format_eng_si(parallel_eq, u),
            }
        except CircuitError as exc:
            return {"ok": False, "error": f"{exc.error_type}: {exc.message}"}
        except (ArithmeticError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: {exc}"}

    def delta_to_wye(self, za: str | complex, zb: str | complex, zc: str | complex) -> dict[str, Any]:
        try:
            a, b, c = parse_complex_eng(za), parse_complex_eng(zb), parse_complex_eng(zc)
            denom = a + b + c
            if abs(denom) < 1e-18:
                return {"ok": False, "error": "Math Error: Za + Zb + Zc = 0; Delta-to-Wye conversion undefined."}
            z1, z2, z3 = (b * c) / denom, (c * a) / denom, (a * b) / denom
            return {
                "ok": True, "Z1": z1, "Z2": z2, "Z3": z3,
                "Z1_fmt": format_complex_eng(z1, "Ω"), "Z2_fmt": format_complex_eng(z2, "Ω"), "Z3_fmt": format_complex_eng(z3, "Ω"),
            }
        except CircuitError as exc:
            return {"ok": False, "error": f"{exc.error_type}: {exc.message}"}
        except (ArithmeticError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: {exc}"}

    def wye_to_delta(self, z1: str | complex, z2: str | complex, z3: str | complex) -> dict[str, Any]:
        try:
            r1, r2, r3 = parse_complex_eng(z1), parse_complex_eng(z2), parse_complex_eng(z3)
            if abs(r1) < 1e-18 or abs(r2) < 1e-18 or abs(r3) < 1e-18:
                return {"ok": False, "error": "Math Error: Wye branch impedances Z1, Z2, Z3 must be non-zero."}
            num = r1 * r2 + r2 * r3 + r3 * r1
            za, zb, zc = num / r1, num / r2, num / r3
            return {
                "ok": True, "Za": za, "Zb": zb, "Zc": zc,
                "Za_fmt": format_complex_eng(za, "Ω"), "Zb_fmt": format_complex_eng(zb, "Ω"), "Zc_fmt": format_complex_eng(zc, "Ω"),
            }
        except CircuitError as exc:
            return {"ok": False, "error": f"{exc.error_type}: {exc.message}"}
        except (ArithmeticError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: {exc}"}

    def reactance_calculator(
        self, freq_hz: str | float, capacitance: str | float | None = None, inductance: str | float | None = None,
    ) -> dict[str, Any]:
        try:
            f = parse_eng_value(freq_hz)
            if f <= 0:
                return {"ok": False, "error": "Domain Error: Frequency must be strictly positive."}
            omega = 2.0 * math.pi * f
            out: dict[str, Any] = {"ok": True, "freq": f, "omega": omega, "omega_fmt": format_eng_si(omega, "rad/s")}
            if capacitance is not None and str(capacitance).strip():
                c_val = parse_eng_value(capacitance)
                if c_val <= 0:
                    return {"ok": False, "error": "Domain Error: Capacitance C must be > 0."}
                xc = 1.0 / (omega * c_val)
                out.update({"Xc": xc, "Xc_fmt": format_eng_si(xc, "Ω"), "Zc_fmt": f"-j{format_eng_si(xc, 'Ω')}"})
            if inductance is not None and str(inductance).strip():
                l_val = parse_eng_value(inductance)
                if l_val <= 0:
                    return {"ok": False, "error": "Domain Error: Inductance L must be > 0."}
                xl = omega * l_val
                out.update({"Xl": xl, "Xl_fmt": format_eng_si(xl, "Ω"), "Zl_fmt": f"+j{format_eng_si(xl, 'Ω')}"})
            return out
        except CircuitError as exc:
            return {"ok": False, "error": f"{exc.error_type}: {exc.message}"}
        except (ArithmeticError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: {exc}"}

    def rc_rl_filter(
        self, filter_family: str, response_type: str, r_val: str | float, reactive_val: str | float, test_freq: str | float | None = None,
    ) -> dict[str, Any]:
        try:
            r, x_comp = parse_eng_value(r_val), parse_eng_value(reactive_val)
            if r <= 0 or x_comp <= 0:
                return {"ok": False, "error": "Domain Error: R and C/L must be strictly positive."}
            fam, resp = filter_family.upper(), response_type.upper()
            if fam not in ("RC", "RL"):
                return {"ok": False, "error": f"Invalid filter family '{filter_family}' (expected 'RC' or 'RL')."}
            if resp not in ("LPF", "HPF"):
                return {"ok": False, "error": f"Invalid filter response '{response_type}' (expected 'LPF' or 'HPF')."}
            tau = r * x_comp if fam == "RC" else x_comp / r
            fc = 1.0 / (2.0 * math.pi * tau)
            result: dict[str, Any] = {
                "ok": True, "family": fam, "response": resp, "tau": tau, "tau_fmt": format_eng_si(tau, "s"),
                "fc": fc, "fc_fmt": format_eng_si(fc, "Hz"), "t_5tau_fmt": format_eng_si(5.0 * tau, "s"),
            }
            if test_freq is not None and str(test_freq).strip():
                f = parse_eng_value(test_freq)
                if f <= 0:
                    return {"ok": False, "error": "Domain Error: Test frequency must be > 0."}
                ratio = f / fc
                h = (1.0 / complex(1.0, ratio)) if resp == "LPF" else (complex(0.0, ratio) / complex(1.0, ratio))
                mag = abs(h)
                result.update({"test_freq": f, "H_mag": mag, "H_db": 20.0 * math.log10(max(mag, 1e-18)), "H_phase_deg": math.degrees(cmath.phase(h))})
            return result
        except CircuitError as exc:
            return {"ok": False, "error": f"{exc.error_type}: {exc.message}"}
        except (ArithmeticError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: {exc}"}

    def rlc_resonance(
        self, topology: str, r_val: str | float, l_val: str | float, c_val: str | float, test_freq: str | float | None = None,
    ) -> dict[str, Any]:
        try:
            R, L, C = parse_eng_value(r_val), parse_eng_value(l_val), parse_eng_value(c_val)
            if R <= 0 or L <= 0 or C <= 0:
                return {"ok": False, "error": "Domain Error: R, L, and C must all be strictly positive."}
            topo = topology.lower()
            omega0 = 1.0 / math.sqrt(L * C)
            f0 = omega0 / (2.0 * math.pi)
            z_char = math.sqrt(L / C)
            if topo == "series":
                q_factor, zeta = z_char / R, R / (2.0 * z_char)
            elif topo == "parallel":
                q_factor, zeta = R / z_char, z_char / (2.0 * R)
            else:
                return {"ok": False, "error": "Topology must be 'series' or 'parallel'."}

            bw = f0 / q_factor
            half_bw = bw / 2.0
            f_low = math.sqrt(f0**2 + half_bw**2) - half_bw
            f_high = math.sqrt(f0**2 + half_bw**2) + half_bw
            damping = "Critically Damped (ζ = 1)" if abs(zeta - 1.0) < 1e-6 else ("Underdamped (ζ < 1)" if zeta < 1.0 else "Overdamped (ζ > 1)")

            f_eval = parse_eng_value(test_freq) if (test_freq is not None and str(test_freq).strip()) else f0
            if f_eval <= 0:
                return {"ok": False, "error": "Domain Error: Evaluation frequency must be > 0."}
            w_eval = 2.0 * math.pi * f_eval
            xl, xc = w_eval * L, 1.0 / (w_eval * C)
            z_at_f = complex(R, xl - xc) if topo == "series" else 1.0 / complex(1.0 / R, (1.0 / xc) - (1.0 / xl))

            f_sweep = np.geomspace(max(1e-3, f0 / 10.0), f0 * 10.0, 250)
            w_sweep = 2.0 * np.pi * f_sweep
            z_sweep = (R + 1j * (w_sweep * L - 1.0 / (w_sweep * C))) if topo == "series" else (1.0 / ((1.0 / R) + 1j * (w_sweep * C - 1.0 / (w_sweep * L))))

            return {
                "ok": True, "topology": topo, "f0": f0, "f0_fmt": format_eng_si(f0, "Hz"),
                "omega0": omega0, "omega0_fmt": format_eng_si(omega0, "rad/s"), "Q": q_factor,
                "BW": bw, "BW_fmt": format_eng_si(bw, "Hz"),
                "f_low": f_low, "f_low_fmt": format_eng_si(f_low, "Hz"),
                "f_high": f_high, "f_high_fmt": format_eng_si(f_high, "Hz"),
                "zeta": zeta, "damping": damping, "Z_at_f": z_at_f,
                "Z_mag_fmt": format_eng_si(abs(z_at_f), "Ω"),
                "Z_phase_deg": math.degrees(cmath.phase(z_at_f)),
                "Z_rect_fmt": format_complex_eng(z_at_f, "Ω"),
                "sweep_freq": f_sweep, "sweep_z_mag": np.abs(z_sweep),
            }
        except CircuitError as exc:
            return {"ok": False, "error": f"{exc.error_type}: {exc.message}"}
        except (ArithmeticError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: {exc}"}

    def ratio_to_db(self, ratio: str | float, is_power: bool = False) -> dict[str, Any]:
        try:
            r = parse_eng_value(ratio)
            if r <= 0:
                return {"ok": False, "error": "Domain Error: Linear ratio must be > 0 for log10."}
            k = 10.0 if is_power else 20.0
            return {"ok": True, "db": k * math.log10(r), "ratio": r, "formula": f"{int(k)}·log₁₀({r:.6g})"}
        except CircuitError as exc:
            return {"ok": False, "error": f"{exc.error_type}: {exc.message}"}
        except (ArithmeticError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: {exc}"}

    def db_to_ratio(self, db_val: str | float, is_power: bool = False) -> dict[str, Any]:
        try:
            db = parse_eng_value(db_val)
            k = 10.0 if is_power else 20.0
            return {"ok": True, "ratio": 10.0 ** (db / k), "db": db, "formula": f"10^({db:.6g}/{int(k)})"}
        except CircuitError as exc:
            return {"ok": False, "error": f"{exc.error_type}: {exc.message}"}
        except (ArithmeticError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: {exc}"}

    def rf_convert(self, value: str | float, input_kind: str, z0: float = 50.0) -> dict[str, Any]:
        if z0 <= 0:
            return {"ok": False, "error": "Domain Error: Reference impedance Z0 must be > 0."}
        try:
            val = parse_eng_value(value)
            kind = input_kind.lower()
            if kind == "dbm":
                watts = 1e-3 * (10.0 ** (val / 10.0))
            elif kind in ("watts", "w"):
                if val <= 0:
                    return {"ok": False, "error": "Domain Error: Power in Watts must be > 0."}
                watts = val
            elif kind == "vrms":
                if val <= 0:
                    return {"ok": False, "error": "Domain Error: Vrms must be > 0."}
                watts = (val**2) / z0
            elif kind == "dbuv":
                watts = ((1e-6 * (10.0 ** (val / 20.0))) ** 2) / z0
            else:
                return {"ok": False, "error": f"Unknown RF input unit '{input_kind}'."}

            dbm = 10.0 * math.log10(watts / 1e-3)
            v_rms = math.sqrt(watts * z0)
            v_peak = v_rms * math.sqrt(2.0)
            v_pp = 2.0 * v_peak
            dbuv = 20.0 * math.log10(v_rms / 1e-6)
            return {
                "ok": True, "z0": z0, "dBm": dbm, "Watts": watts, "Watts_fmt": format_eng_si(watts, "W"),
                "Vrms": v_rms, "Vrms_fmt": format_eng_si(v_rms, "V"),
                "Vpeak": v_peak, "Vpeak_fmt": format_eng_si(v_peak, "V"),
                "Vpp": v_pp, "Vpp_fmt": format_eng_si(v_pp, "V"), "dBuV": dbuv,
            }
        except CircuitError as exc:
            return {"ok": False, "error": f"{exc.error_type}: {exc.message}"}
        except (ArithmeticError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: {exc}"}

    def decode_resistor_bands(self, band_names: list[str]) -> dict[str, Any]:
        if len(band_names) not in (4, 5):
            return {"ok": False, "error": "Provide 4 or 5 color band names."}
        specs: list[ColorBandSpec] = []
        for name in band_names:
            spec = COLOR_BY_NAME.get(name.strip().lower())
            if spec is None:
                return {"ok": False, "error": f"Unknown resistor band color '{name}'."}
            specs.append(spec)
        if len(specs) == 4:
            d1, d2, mult, tol = specs
            if d1.digit is None or d2.digit is None or mult.multiplier is None or tol.tolerance is None:
                return {"ok": False, "error": "Invalid color in one of the 4-band positions."}
            sig = d1.digit * 10 + d2.digit
        else:
            d1, d2, d3, mult, tol = specs
            if d1.digit is None or d2.digit is None or d3.digit is None or mult.multiplier is None or tol.tolerance is None:
                return {"ok": False, "error": "Invalid color in one of the 5-band positions."}
            sig = d1.digit * 100 + d2.digit * 10 + d3.digit

        ohms = sig * mult.multiplier
        tol_pct = tol.tolerance
        r_min, r_max = ohms * (1.0 - tol_pct / 100.0), ohms * (1.0 + tol_pct / 100.0)
        return {
            "ok": True, "ohms": ohms, "ohms_fmt": format_eng_si(ohms, "Ω"), "tolerance_pct": tol_pct,
            "min_ohms": r_min, "max_ohms": r_max,
            "range_fmt": f"{format_eng_si(r_min, 'Ω')} – {format_eng_si(r_max, 'Ω')}",
            "bands": [s.name for s in specs],
        }

    def encode_resistor_bands(self, resistance_str: str | float, bands: int = 4, tolerance_color: str = "Gold") -> dict[str, Any]:
        if bands not in (4, 5):
            return {"ok": False, "error": "Band count must be 4 or 5."}
        try:
            ohms = parse_eng_value(resistance_str)
            if ohms <= 0:
                return {"ok": False, "error": "Resistance must be strictly positive."}
            digits_count = 2 if bands == 4 else 3
            exp = int(math.floor(math.log10(ohms))) - (digits_count - 1)
            sig = int(round(ohms / (10.0**exp)))
            if sig >= 10**digits_count:
                sig //= 10
                exp += 1
            if exp < -2 or exp > 9:
                return {"ok": False, "error": "Resistance out of standard color-code multiplier range (0.01Ω – 999GΩ)."}
            digit_to_name = {c.digit: c.name for c in RESISTOR_COLOR_BANDS if c.digit is not None}
            mult_to_name = {round(math.log10(c.multiplier)): c.name for c in RESISTOR_COLOR_BANDS if c.multiplier is not None}
            colors = [digit_to_name[int(ch)] for ch in f"{sig:0{digits_count}d}"] + [mult_to_name[exp], tolerance_color]
            decoded = self.decode_resistor_bands(colors)
            if not decoded.get("ok"):
                return decoded
            return {"ok": True, "colors": colors, "decoded": decoded}
        except CircuitError as exc:
            return {"ok": False, "error": f"{exc.error_type}: {exc.message}"}
        except (ArithmeticError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: {exc}"}

    def decode_smd_code(self, code: str) -> dict[str, Any]:
        c = code.strip().upper()
        if not c:
            return {"ok": False, "error": "Enter an SMD resistor marking (e.g., 472, 4701, 4R7, 01C)."}
        if c in ("0", "00", "000", "0000"):
            return {"ok": True, "ohms": 0.0, "ohms_fmt": "0 Ω (Jumper)", "standard": "Zero-Ohm Jumper", "tolerance": "Jumper"}
        if re.match(r"^\d*[RKM]\d+$", c):
            mult = 1e3 if "K" in c else (1e6 if "M" in c else 1.0)
            num = float(c.replace("K", ".").replace("M", ".").replace("R", "."))
            ohms = num * mult
            return {"ok": True, "ohms": ohms, "ohms_fmt": format_eng_si(ohms, "Ω"), "standard": "4-Digit Precision" if len(c) == 4 else "3-Digit Standard", "tolerance": "±1% / ±5%"}
        m_eia = re.match(r"^(\d{2})([ZYRXSABHCDEF])$", c)
        if m_eia:
            idx, letter = int(m_eia.group(1)), m_eia.group(2)
            if 1 <= idx <= 96:
                ohms = EIA96_BASE_VALUES[idx - 1] * EIA96_MULTIPLIERS[letter]
                return {"ok": True, "ohms": ohms, "ohms_fmt": format_eng_si(ohms, "Ω"), "standard": "EIA-96 (1%)", "tolerance": "±1%"}
            return {"ok": False, "error": "EIA-96 index must be between 01 and 96."}
        if re.match(r"^\d{3}$", c):
            d = int(c[2])
            mult = {8: 0.01, 9: 0.1}.get(d, 10.0 ** d)
            ohms = int(c[:2]) * mult
            return {"ok": True, "ohms": ohms, "ohms_fmt": format_eng_si(ohms, "Ω"), "standard": "3-Digit Standard (5%)", "tolerance": "±5%"}
        if re.match(r"^\d{4}$", c):
            d = int(c[3])
            mult = {8: 0.01, 9: 0.1}.get(d, 10.0 ** d)
            ohms = int(c[:3]) * mult
            return {"ok": True, "ohms": ohms, "ohms_fmt": format_eng_si(ohms, "Ω"), "standard": "4-Digit Precision (1%)", "tolerance": "±1%"}
        return {"ok": False, "error": f"Unrecognized SMD code '{code}'. Try 472, 4701, 4R7, R22, or 01C."}