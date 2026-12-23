"""Core symbolic, numerical, calculus, complex/phasor, matrix, vector, solver,
statistics, spreadsheet, graphing, and unit/constants engine for PyClassWiz Pro.

All user expressions are validated against a strict syntax and token whitelist
before being parsed through SymPy's ``parse_expr`` with a restricted ``global_dict``
(no Python ``__builtins__``).
"""

from __future__ import annotations

import io
import logging
import math
import random
import re
import tokenize
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from enum import Enum
from typing import Any, Callable

_log = logging.getLogger(__name__)

import numpy as np
import sympy as sp
from scipy import integrate as sp_integrate
from scipy import optimize as sp_optimize
from sympy.parsing.sympy_parser import (
    convert_xor,
    factorial_notation,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)
from sympy.solvers.inequalities import solve_univariate_inequality

from core.constants import (
    CODATA_CONSTANTS,
    ENG_EXPONENT_SYMBOLS,
    MAX_EXPONENT_ABS,
    MAX_FACTORIAL_N,
    SI_PREFIX_EXPONENTS,
    VARIABLE_NAMES,
    AngleUnit,
    CalcSettings,
    ImagUnit,
    NumberFormat,
    ScientificConstant,
)
from core.formatting import (
    _dms_to_decimal_expr,
    _format_sci,
    _format_sci_clean,
    decimal_str_to_latex,
    decimal_to_dms_str,
    format_complex,
    format_eng_number,
    format_number,
)
from core.units import UnitConverterEngine

_log = logging.getLogger(__name__)


@dataclass
class MathResult:
    ok: bool
    input_str: str = ""
    input_latex: str = ""
    exact_expr: sp.Basic | None = None
    exact_latex: str = ""
    decimal_str: str = ""
    decimal_latex: str = ""
    numeric_value: float | complex | None = None
    dms_str: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)
    error_type: str | None = None
    error_message: str = ""


def _find_matching_paren_backward(text: str, close_idx: int) -> int:
    depth = 0
    for idx in range(close_idx, -1, -1):
        ch = text[idx]
        if ch == ")":
            depth += 1
        elif ch == "(":
            depth -= 1
            if depth == 0:
                return idx
    return 0


def _find_matching_paren_forward(text: str, open_idx: int) -> int:
    depth = 0
    for idx in range(open_idx, len(text)):
        ch = text[idx]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return idx
    return len(text) - 1


def _rewrite_phasor_operator(expr: str) -> str:
    """Rewrite binary phasor operator `A∠B` into `phasor(A, B)` respecting parens and unary signs."""
    atom_chars = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.µμ")
    while "∠" in expr:
        idx = expr.index("∠")
        left = idx - 1
        while left >= 0 and expr[left].isspace():
            left -= 1
        if left < 0:
            raise SyntaxError("Missing magnitude before ∠")
        if expr[left] == ")":
            l_start = _find_matching_paren_backward(expr, left)
            fn_idx = l_start - 1
            while fn_idx >= 0 and (expr[fn_idx].isalnum() or expr[fn_idx] == "_"):
                fn_idx -= 1
            l_start = fn_idx + 1
        else:
            l_start = left
            while l_start >= 0 and expr[l_start] in atom_chars:
                l_start -= 1
            l_start += 1
        lhs = expr[l_start:idx].strip()
        if not lhs:
            raise SyntaxError("Invalid magnitude before ∠")

        right = idx + 1
        while right < len(expr) and expr[right].isspace():
            right += 1
        if right >= len(expr):
            raise SyntaxError("Missing angle after ∠")
        r_cur = right
        while r_cur < len(expr) and expr[r_cur] in "+-":
            r_cur += 1
            while r_cur < len(expr) and expr[r_cur].isspace():
                r_cur += 1
        if r_cur >= len(expr):
            raise SyntaxError("Missing angle expression after ∠")
        if expr[r_cur] == "(":
            r_end = _find_matching_paren_forward(expr, r_cur) + 1
        else:
            r_end = r_cur
            while r_end < len(expr) and expr[r_end] in atom_chars:
                r_end += 1
            if r_end < len(expr) and expr[r_end] == "(":
                r_end = _find_matching_paren_forward(expr, r_end) + 1
        rhs = expr[right:r_end].strip()
        if not rhs:
            raise SyntaxError("Invalid angle after ∠")

        expr = f"{expr[:l_start]}phasor({lhs}, {rhs}){expr[r_end:]}"
    return expr


def _rewrite_parallel_operator(expr: str) -> str:
    """Rewrite impedance parallel operator `A || B` into `parallel(A, B)` with multiplicative precedence."""
    expr = expr.replace("∥", "||")
    while "||" in expr:
        idx = expr.index("||")
        depth = 0
        l_start = idx - 1
        while l_start >= 0:
            ch = expr[l_start]
            if ch in ")]":
                depth += 1
            elif ch in "([":
                if depth == 0:
                    break
                depth -= 1
            elif depth == 0 and ch in ",=:":
                break
            elif depth == 0 and ch in "+-":
                prev_idx = l_start - 1
                while prev_idx >= 0 and expr[prev_idx].isspace():
                    prev_idx -= 1
                if prev_idx >= 0 and expr[prev_idx] in "eE" and prev_idx > 0 and (
                    expr[prev_idx - 1].isdigit() or expr[prev_idx - 1] == "."
                ):
                    l_start -= 1
                    continue
                if prev_idx < 0 or expr[prev_idx] in "(,[=+-*/^":
                    l_start -= 1
                    continue
                break
            l_start -= 1
        l_start += 1
        lhs = expr[l_start:idx].strip()

        depth = 0
        r_end = idx + 2
        while r_end < len(expr) and expr[r_end].isspace():
            r_end += 1
        while r_end < len(expr) and expr[r_end] in "+-":
            r_end += 1
            while r_end < len(expr) and expr[r_end].isspace():
                r_end += 1
        while r_end < len(expr):
            ch = expr[r_end]
            if ch in "([":
                depth += 1
            elif ch in ")]":
                if depth == 0:
                    break
                depth -= 1
            elif depth == 0:
                if expr[r_end : r_end + 2] == "||":
                    break
                if ch in ",=:":
                    break
                if ch in "+-":
                    prev_idx = r_end - 1
                    while prev_idx >= 0 and expr[prev_idx].isspace():
                        prev_idx -= 1
                    if prev_idx >= 0 and expr[prev_idx] in "eE" and prev_idx > 0 and (
                        expr[prev_idx - 1].isdigit() or expr[prev_idx - 1] == "."
                    ):
                        r_end += 1
                        continue
                    if prev_idx >= 0 and expr[prev_idx] in "*/^":
                        r_end += 1
                        continue
                    break
            r_end += 1

        rhs = expr[idx + 2 : r_end].strip()
        if not lhs or not rhs:
            raise SyntaxError("Missing operand for parallel operator ||")
        expr = f"{expr[:l_start]}parallel({lhs}, {rhs}){expr[r_end:]}"
    return expr


def _rewrite_percent_operator(expr: str) -> str:
    """Rewrite trailing `%` on parenthesized subexpressions or numeric literals."""
    while True:
        m = re.search(r"\)\s*%", expr)
        if not m:
            break
        close_idx = m.start()
        l_start = _find_matching_paren_backward(expr, close_idx)
        fn_idx = l_start - 1
        while fn_idx >= 0 and (expr[fn_idx].isalnum() or expr[fn_idx] == "_"):
            fn_idx -= 1
        l_start = fn_idx + 1
        inner = expr[l_start : close_idx + 1]
        expr = f"{expr[:l_start]}({inner}*Rational(1,100)){expr[m.end():]}"
    return re.sub(r"(\d+(?:\.\d+)?)%", r"(\1*Rational(1,100))", expr)


class MathEngine:
    """Unified mathematical engine backing all symbolic, numerical, matrix, vector,
    solver, statistics, table/spreadsheet, graphing, and unit/constants modes.
    """

    def __init__(self, settings: CalcSettings | None = None) -> None:
        self.settings: CalcSettings = settings or CalcSettings()
        self.variables: dict[str, sp.Expr] = {name: sp.Integer(0) for name in VARIABLE_NAMES}
        self.ans: sp.Expr = sp.Integer(0)
        self.history: list[MathResult] = []
        self._undo_stack: list[dict[str, Any]] = []
        self.matrices: dict[str, sp.Matrix] = {
            "MatA": sp.Matrix([[1, 0], [0, 1]]),
            "MatB": sp.Matrix([[1, 0], [0, 1]]),
            "MatC": sp.Matrix([[1, 0], [0, 1]]),
            "MatD": sp.Matrix([[1, 0], [0, 1]]),
        }
        self.vectors: dict[str, sp.Matrix] = {
            "VctA": sp.Matrix([1, 0, 0]),
            "VctB": sp.Matrix([0, 1, 0]),
            "VctC": sp.Matrix([0, 0, 1]),
            "VctD": sp.Matrix([1, 1, 1]),
        }
        self.unit_converter = UnitConverterEngine()

    def _push_undo_state(self) -> None:
        self._undo_stack.append({
            "variables": dict(self.variables),
            "ans": self.ans,
            "history_len": len(self.history),
        })
        if len(self._undo_stack) > 50:
            self._undo_stack.pop(0)

    def undo(self) -> bool:
        if not self._undo_stack:
            return False
        snap = self._undo_stack.pop()
        self.variables = snap["variables"]
        self.ans = snap["ans"]
        self.history = self.history[: min(len(self.history), snap["history_len"])]
        return True

    def describe(self, name: str, expr: sp.Basic) -> MathResult:
        """Public helper to format any SymPy expression into a MathResult."""
        return self._build_result(name, expr)

    def record(self, res: MathResult) -> None:
        """Record a completed result onto history with an undo snapshot."""
        if not res.ok:
            return
        self._push_undo_state()
        self.history.append(res)
        if len(self.history) > 500:
            del self.history[: len(self.history) - 500]

    def set_variable(self, name: str, value: str | float | complex | sp.Expr) -> MathResult:
        key = name.upper()
        if key not in self.variables:
            return MathResult(ok=False, error_type="Syntax Error", error_message=f"Unknown variable '{name}'.")
        if isinstance(value, sp.Basic):
            expr = value
        elif isinstance(value, str):
            res = self._eval_pure(value)
            if not res.ok or res.exact_expr is None:
                return res
            expr = res.exact_expr
        else:
            expr = sp.nsimplify(value) if isinstance(value, float) else sp.sympify(value)
        self._push_undo_state()
        self.variables[key] = expr
        return self._build_result(f"{key} = {value}", expr)

    def memory_add(self, expr_str: str | None = None) -> MathResult:
        if expr_str and expr_str.strip():
            res = self._eval_pure(expr_str)
            if not res.ok or res.exact_expr is None:
                return res
            delta = res.exact_expr
        else:
            delta = self.ans
        self._push_undo_state()
        self.variables["M"] = sp.simplify(self.variables["M"] + delta)
        return self._build_result("M+", self.variables["M"])

    def memory_sub(self, expr_str: str | None = None) -> MathResult:
        if expr_str and expr_str.strip():
            res = self._eval_pure(expr_str)
            if not res.ok or res.exact_expr is None:
                return res
            delta = res.exact_expr
        else:
            delta = self.ans
        self._push_undo_state()
        self.variables["M"] = sp.simplify(self.variables["M"] - delta)
        return self._build_result("M-", self.variables["M"])

    def clear_variables(self) -> None:
        self._push_undo_state()
        for k in self.variables:
            self.variables[k] = sp.Integer(0)

    def _angle_to_rad_factor(self) -> sp.Expr:
        if self.settings.angle_unit == AngleUnit.DEG:
            return sp.pi / sp.Integer(180)
        if self.settings.angle_unit == AngleUnit.GRAD:
            return sp.pi / sp.Integer(200)
        return sp.Integer(1)

    def _rad_to_angle_factor(self) -> sp.Expr:
        if self.settings.angle_unit == AngleUnit.DEG:
            return sp.Integer(180) / sp.pi
        if self.settings.angle_unit == AngleUnit.GRAD:
            return sp.Integer(200) / sp.pi
        return sp.Integer(1)

    def _angle_unit_symbol(self) -> str:
        if self.settings.angle_unit == AngleUnit.DEG:
            return "°"
        if self.settings.angle_unit == AngleUnit.GRAD:
            return "ᵍ"
        return " rad"

    def _build_local_dict(self, extra_symbols: dict[str, Any] | None = None, use_memory: bool = True) -> dict[str, Any]:
        k_to_rad = self._angle_to_rad_factor()
        k_from_rad = self._rad_to_angle_factor()

        def _safe_factorial(n: Any) -> sp.Expr:
            ne = sp.sympify(n)
            if ne.is_number:
                val = complex(ne.evalf())
                if abs(val.imag) > 1e-12:
                    return sp.gamma(ne + 1)
                if val.real < 0 and abs(val.real - round(val.real)) < 1e-12:
                    raise ValueError("Factorial is undefined for negative integers.")
                if val.real > MAX_FACTORIAL_N:
                    raise OverflowError(f"Factorial argument exceeds limit ({MAX_FACTORIAL_N}).")
            return sp.factorial(ne)

        def _npr(n: Any, r: Any) -> sp.Expr:
            ne, re_ = sp.sympify(n), sp.sympify(r)
            if ne.is_integer and re_.is_integer:
                ni, ri = int(ne), int(re_)
                if ni < 0 or ri < 0 or ri > ni:
                    raise ValueError("Domain Error: nPr requires 0 <= r <= n.")
                if ni > MAX_FACTORIAL_N:
                    raise OverflowError("nPr argument too large.")
                return sp.Integer(math.perm(ni, ri))
            return sp.factorial(ne) / sp.factorial(ne - re_)

        def _ncr(n: Any, r: Any) -> sp.Expr:
            ne, re_ = sp.sympify(n), sp.sympify(r)
            if ne.is_integer and re_.is_integer:
                ni, ri = int(ne), int(re_)
                if ni < 0 or ri < 0 or ri > ni:
                    raise ValueError("Domain Error: nCr requires 0 <= r <= n.")
                if ni > MAX_FACTORIAL_N:
                    raise OverflowError("nCr argument too large.")
                return sp.Integer(math.comb(ni, ri))
            return sp.binomial(ne, re_)

        def _phasor(mag: Any, angle: Any) -> sp.Expr:
            return sp.expand_complex(sp.sympify(mag) * sp.exp(sp.I * sp.sympify(angle) * k_to_rad))

        def _parallel(*zs: Any) -> sp.Expr:
            if len(zs) < 2:
                raise ValueError("parallel() requires at least 2 impedances.")
            inv_sum = sp.Integer(0)
            for z in zs:
                ze = sp.sympify(z)
                if ze == 0:
                    return sp.Integer(0)
                inv_sum += sp.Integer(1) / ze
            if inv_sum == 0:
                raise ZeroDivisionError("Parallel combination has zero admittance (open/resonance).")
            return sp.simplify(sp.Integer(1) / inv_sum)

        def _pol(x_val: Any, y_val: Any) -> sp.Tuple:
            xe, ye = sp.sympify(x_val), sp.sympify(y_val)
            return sp.Tuple(sp.simplify(sp.sqrt(xe**2 + ye**2)), sp.simplify(sp.atan2(ye, xe) * k_from_rad))

        def _rec(r_val: Any, theta_val: Any) -> sp.Tuple:
            re_, te = sp.sympify(r_val), sp.sympify(theta_val) * k_to_rad
            return sp.Tuple(sp.simplify(re_ * sp.cos(te)), sp.simplify(re_ * sp.sin(te)))

        def _arg(z: Any, evaluate: bool = True) -> sp.Expr:
            return sp.arg(sp.sympify(z), evaluate=evaluate) * k_from_rad

        def _log10(x_val: Any, base: Any | None = None, evaluate: bool = True) -> sp.Expr:
            return (
                sp.log(sp.sympify(x_val), 10, evaluate=evaluate)
                if base is None
                else sp.log(sp.sympify(x_val), sp.sympify(base), evaluate=evaluate)
            )

        def _rnd(x_val: Any, digits: Any | None = None) -> sp.Expr:
            val = float(sp.N(sp.sympify(x_val)))
            nd = int(digits) if digits is not None else self.settings.precision
            try:
                q = Decimal(10) ** (-nd)
                rounded = Decimal(str(val)).quantize(q, rounding=ROUND_HALF_UP)
                return sp.Float(str(rounded))
            except (InvalidOperation, ValueError):
                return sp.Float(round(val, nd))

        def _real_root(xv: Any, nv: Any) -> sp.Expr:
            xe, ne = sp.sympify(xv), sp.sympify(nv)
            if xe.is_real and ne.is_integer and xe.is_negative and int(ne) % 2 == 1:
                return -sp.root(-xe, ne)
            return sp.root(xe, ne)

        def _ranint(a: Any, b: Any) -> sp.Integer:
            ai, bi = int(sp.N(sp.sympify(a))), int(sp.N(sp.sympify(b)))
            if ai > bi:
                ai, bi = bi, ai
            return sp.Integer(random.randint(ai, bi))

        def _deg_literal(val: Any) -> sp.Expr:
            ve = sp.sympify(val)
            if self.settings.angle_unit == AngleUnit.DEG:
                return ve
            if self.settings.angle_unit == AngleUnit.GRAD:
                return ve * sp.Rational(10, 9)
            return ve * sp.pi / sp.Integer(180)

        def _diff_fn(expr: Any, var: Any = sp.Symbol("x"), point: Any | None = None) -> sp.Expr:
            d = sp.diff(sp.sympify(expr), sp.sympify(var))
            return d.subs(sp.sympify(var), sp.sympify(point)) if point is not None else d

        def _integrate_fn(expr: Any, *args: Any) -> sp.Expr:
            e = sp.sympify(expr)
            if not args:
                return sp.integrate(e, sp.Symbol("x"))
            if len(args) == 1:
                return sp.integrate(e, args[0])
            if len(args) == 3:
                var, a, b = args
                res = sp.integrate(e, (var, a, b))
                if isinstance(res, sp.Integral):
                    f_num = sp.lambdify(var, e, modules=["numpy"])
                    val, _ = sp_integrate.quad(lambda t: float(np.real(f_num(t))), float(sp.N(a)), float(sp.N(b)))
                    return sp.Float(val)
                return res
            return sp.integrate(e, *args)

        def _sum_fn(expr: Any, *args: Any) -> sp.Expr:
            e = sp.sympify(expr)
            if len(args) == 1 and isinstance(args[0], tuple):
                lim = args[0]
                if len(lim) == 3 and getattr(lim[1], "is_number", False) and getattr(lim[2], "is_number", False):
                    if abs(float(sp.N(lim[2])) - float(sp.N(lim[1]))) > 100_000:
                        raise OverflowError("Numeric summation range exceeds 100,000 terms.")
                return sp.summation(e, lim)
            if len(args) == 3:
                if getattr(args[1], "is_number", False) and getattr(args[2], "is_number", False):
                    if abs(float(sp.N(args[2])) - float(sp.N(args[1]))) > 100_000:
                        raise OverflowError("Numeric summation range exceeds 100,000 terms.")
                return sp.summation(e, (args[0], args[1], args[2]))
            return sp.summation(e, *args)

        local_dict: dict[str, Any] = {
            "pi": sp.pi, "e": sp.E, "i": sp.I, "j": sp.I, "I": sp.I, "oo": sp.oo, "inf": sp.oo,
            "x": sp.Symbol("x"), "y": sp.Symbol("y"), "z": sp.Symbol("z"),
            "t": sp.Symbol("t"), "k": sp.Symbol("k"), "n": sp.Symbol("n"), "theta": sp.Symbol("theta"),
            "sin": lambda v, evaluate=True: sp.sin(sp.sympify(v) * k_to_rad, evaluate=evaluate),
            "cos": lambda v, evaluate=True: sp.cos(sp.sympify(v) * k_to_rad, evaluate=evaluate),
            "tan": lambda v, evaluate=True: sp.tan(sp.sympify(v) * k_to_rad, evaluate=evaluate),
            "csc": lambda v, evaluate=True: sp.csc(sp.sympify(v) * k_to_rad, evaluate=evaluate),
            "sec": lambda v, evaluate=True: sp.sec(sp.sympify(v) * k_to_rad, evaluate=evaluate),
            "cot": lambda v, evaluate=True: sp.cot(sp.sympify(v) * k_to_rad, evaluate=evaluate),
            "asin": lambda v, evaluate=True: sp.asin(sp.sympify(v), evaluate=evaluate) * k_from_rad,
            "acos": lambda v, evaluate=True: sp.acos(sp.sympify(v), evaluate=evaluate) * k_from_rad,
            "atan": lambda v, evaluate=True: sp.atan(sp.sympify(v), evaluate=evaluate) * k_from_rad,
            "arcsin": lambda v: sp.asin(sp.sympify(v)) * k_from_rad,
            "arccos": lambda v: sp.acos(sp.sympify(v)) * k_from_rad,
            "arctan": lambda v: sp.atan(sp.sympify(v)) * k_from_rad,
            "atan2": lambda yv, xv: sp.atan2(sp.sympify(yv), sp.sympify(xv)) * k_from_rad,
            "sinh": sp.sinh, "cosh": sp.cosh, "tanh": sp.tanh,
            "asinh": sp.asinh, "acosh": sp.acosh, "atanh": sp.atanh,
            "arcsinh": sp.asinh, "arccosh": sp.acosh, "arctanh": sp.atanh,
            "ln": sp.log, "log": _log10,
            "log10": lambda v: sp.log(sp.sympify(v), 10),
            "log2": lambda v: sp.log(sp.sympify(v), 2),
            "logbase": lambda base, val: sp.log(sp.sympify(val), sp.sympify(base)),
            "exp": sp.exp, "sqrt": sp.sqrt, "cbrt": lambda v, evaluate=True: _real_root(v, 3),
            "root": _real_root,
            "abs": sp.Abs, "Abs": sp.Abs, "floor": sp.floor, "ceil": sp.ceiling,
            "Rnd": _rnd, "round": _rnd, "mod": sp.Mod, "gcd": sp.gcd, "lcm": sp.lcm,
            "factorial": _safe_factorial, "nPr": _npr, "nCr": _ncr,
            "phasor": _phasor, "parallel": _parallel, "conj": sp.conjugate, "Conj": sp.conjugate,
            "re": sp.re, "Re": sp.re, "im": sp.im, "Im": sp.im, "arg": _arg,
            "Pol": _pol, "Rec": _rec, "dms": lambda d, m=0, s=0: _deg_literal(_dms_to_decimal_expr(d, m, s)), "deg": _deg_literal,
            "Ran": lambda: sp.Float(round(random.random(), 6)), "RanInt": _ranint,
            "diff": _diff_fn, "integrate": _integrate_fn, "Sum": _sum_fn, "sum": _sum_fn,
            "Rational": sp.Rational, "Integer": sp.Integer, "Float": sp.Float,
        }

        if use_memory:
            for k, v in self.variables.items():
                local_dict[k] = v
        else:
            for k in VARIABLE_NAMES:
                local_dict[k] = sp.Symbol(k)
        local_dict["Ans"] = self.ans
        local_dict["ANS"] = self.ans

        if extra_symbols:
            local_dict.update(extra_symbols)
        return local_dict

    @staticmethod
    def _auto_close_parens(expr: str) -> str:
        """Append missing closing parentheses when the user omits trailing `)`."""
        stripped = expr.rstrip()
        if not stripped or stripped.endswith("("):
            return expr
        depth = 0
        for ch in expr:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth < 0:
                    return expr
        if depth > 0:
            return expr + (")" * depth)
        return expr

    def _preprocess_expression(self, raw_expr: str, extra_symbols: dict[str, Any] | None = None) -> str:
        expr = raw_expr.strip()
        if not expr:
            raise SyntaxError("Empty expression.")

        expr = self._auto_close_parens(expr)

        # Pretty inverse trig/hyperbolic & log notations BEFORE superscript `⁻¹` replacement
        for old, new in (
            ("sinh⁻¹", "asinh"),
            ("cosh⁻¹", "acosh"),
            ("tanh⁻¹", "atanh"),
            ("sin⁻¹", "asin"),
            ("cos⁻¹", "acos"),
            ("tan⁻¹", "atan"),
            ("log₁₀", "log10"),
            ("log₂", "log2"),
        ):
            expr = expr.replace(old, new)

        expr = re.sub(r"³√\s*(\d+(?:\.\d+)?|[A-Za-z_]\w*)", r"cbrt(\1)", expr)
        expr = expr.replace("³√", "cbrt")
        expr = re.sub(r"√\s*(\d+(?:\.\d+)?|[A-Za-z_]\w*)", r"sqrt(\1)", expr)
        for old, new in (
            ("×", "*"), ("·", "*"), ("÷", "/"), ("−", "-"), ("–", "-"),
            ("π", "pi"), ("√", "sqrt"), ("Ran#", "Ran()"), ("∞", "oo"),
            ("⁻¹", "^(-1)"), ("²", "^2"), ("³", "^3"),
        ):
            expr = expr.replace(old, new)

        expr = re.sub(r"(\d+(?:\.\d+)?)°\s*(\d+(?:\.\d+)?)'\s*(\d+(?:\.\d+)?)\"", r"dms(\1,\2,\3)", expr)
        expr = re.sub(r"(\d+(?:\.\d+)?)°\s*(\d+(?:\.\d+)?)'", r"dms(\1,\2,0)", expr)
        expr = re.sub(r"(\d+(?:\.\d+)?)°", r"deg(\1)", expr)

        expr = _rewrite_phasor_operator(expr)
        expr = _rewrite_parallel_operator(expr)
        expr = _rewrite_percent_operator(expr)

        expr = re.sub(
            r"(?<![A-Za-z0-9_.])(\d+(?:\.\d+)?)[ij](?![A-Za-z0-9_])",
            lambda m: f"({self._decimal_token_to_exact(m.group(1))}*I)",
            expr,
        )
        expr = re.sub(
            r"(?<![A-Za-z0-9_.])[ij](\d+(?:\.\d+)?)(?![A-Za-z0-9_])",
            lambda m: f"(I*{self._decimal_token_to_exact(m.group(1))})",
            expr,
        )

        if self.settings.si_prefixes_enabled:
            blocked_si = set(extra_symbols.keys()) if extra_symbols else set()

            def _si_repl(match: re.Match[str]) -> str:
                suffix = match.group(2)
                if suffix in blocked_si:
                    return match.group(0)
                exp_val = SI_PREFIX_EXPONENTS[suffix]
                exact_num = self._decimal_token_to_exact(match.group(1))
                return f"({exact_num}*Integer({10**exp_val}))" if exp_val >= 0 else f"({exact_num}*Rational(1,{10**(-exp_val)}))"

            expr = re.sub(r"(?<![A-Za-z0-9_.])(\d+(?:\.\d+)?|\.\d+)([fpnuµμmkMGTP])(?![A-Za-z0-9_])", _si_repl, expr)

        expr = re.sub(
            r"(?<![A-Za-z0-9_.])(?:\d+\.\d+|\.\d+)(?![eE][+-]?\d|[A-Za-z0-9_.])",
            lambda m: self._decimal_token_to_exact(m.group(0)) if len(m.group(0)) <= 10 else m.group(0),
            expr,
        )
        return expr

    @staticmethod
    def _decimal_token_to_exact(tok: str) -> str:
        if "." not in tok:
            return f"Integer({int(tok)})"
        r = sp.Rational(tok)
        return f"Rational({r.p},{r.q})"

    _FORBIDDEN_NAMES = frozenset({
        "import", "lambda", "eval", "exec", "open", "getattr", "setattr", "delattr",
        "globals", "locals", "vars", "compile", "class", "def", "return", "yield",
        "await", "async", "for", "while", "if", "else", "elif", "try", "except",
        "finally", "with", "as", "from", "raise", "assert", "del", "pass", "break",
        "continue", "global", "nonlocal", "in", "is", "not", "and", "or",
        "True", "False", "None", "type", "object", "dir", "input", "print",
    })

    _SAFE_PARSE_GLOBALS: dict[str, Any] = {
        "__builtins__": {},
        "Symbol": sp.Symbol,
        "Integer": sp.Integer,
        "Rational": sp.Rational,
        "Float": sp.Float,
        "Add": sp.Add,
        "Mul": sp.Mul,
        "Pow": sp.Pow,
        "Mod": sp.Mod,
        "factorial": sp.factorial,
        "factorial2": sp.factorial2,
        "Function": sp.Function,
        "Tuple": sp.Tuple,
    }

    def _validate_expression_safety(self, pre: str, local_dict: dict[str, Any]) -> None:
        if "__" in pre:
            raise SyntaxError("Dunder identifiers are not allowed.")
        for bad in ("[", "]", "{", "}", "'", '"', ";", ":", "\\"):
            if bad in pre:
                raise SyntaxError(f"Disallowed character '{bad}' in expression.")
        if re.search(r"\.[A-Za-z_]", pre):
            raise SyntaxError("Attribute access is not allowed.")

        try:
            tokens = list(tokenize.generate_tokens(io.StringIO(pre).readline))
        except tokenize.TokenError as exc:
            raise SyntaxError(f"Invalid expression tokens: {exc}") from exc

        for tok in tokens:
            if tok.type == tokenize.STRING:
                raise SyntaxError("String literals are not allowed.")
            if tok.type == tokenize.ERRORTOKEN:
                if tok.string != "!":
                    raise SyntaxError(f"Unexpected token '{tok.string}'.")
                continue
            if tok.type == tokenize.OP and tok.string == ".":
                raise SyntaxError("Attribute access is not allowed.")
            if tok.type == tokenize.NAME:
                if tok.string.startswith("_") or tok.string in self._FORBIDDEN_NAMES:
                    raise SyntaxError(f"Disallowed identifier '{tok.string}'.")
                if tok.string not in local_dict and not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", tok.string):
                    raise SyntaxError(f"Disallowed identifier '{tok.string}'.")

    def parse_safe(self, raw_expr: str, extra_symbols: dict[str, Any] | None = None, use_memory: bool = True) -> sp.Expr:
        pre = self._preprocess_expression(raw_expr, extra_symbols=extra_symbols)
        local_dict = self._build_local_dict(extra_symbols=extra_symbols, use_memory=use_memory)
        self._validate_expression_safety(pre, local_dict)
        transformations = standard_transformations + (factorial_notation, implicit_multiplication_application, convert_xor)
        expr = parse_expr(
            pre,
            local_dict=local_dict,
            global_dict=dict(self._SAFE_PARSE_GLOBALS),
            transformations=transformations,
            evaluate=False,
        )
        self._guard_expression_complexity(expr)
        return sp.sympify(expr.doit())

    def _guard_expression_complexity(self, expr: sp.Basic) -> None:
        for node in sp.preorder_traversal(expr):
            if isinstance(node, sp.Pow):
                base, exp_node = node.args
                if base.is_number and exp_node.is_number:
                    try:
                        if abs(complex(base.evalf())) > 1.0001 and abs(complex(exp_node.evalf())) > MAX_EXPONENT_ABS:
                            raise OverflowError("Exponent exceeds safe computation bounds.")
                    except OverflowError:
                        raise
                    except Exception:
                        pass

    def _eval_pure(self, raw_input: str) -> MathResult:
        """Evaluate an expression without mutating ans, variables, or history."""
        text = raw_input.strip()
        if not text:
            return MathResult(ok=False, input_str="", error_type="Syntax Error", error_message="Empty input.")
        res = self._evaluate_expression_core(text)
        res.input_str = text
        return res

    def evaluate(self, raw_input: str, record_history: bool = True) -> MathResult:
        text = raw_input.strip()
        if not text:
            return MathResult(ok=False, input_str="", error_type="Syntax Error", error_message="Empty input.")
        statements = self._split_statements(text)
        snap = {
            "variables": dict(self.variables),
            "ans": self.ans,
            "history_len": len(self.history),
        }

        last_result: MathResult | None = None
        for stmt in statements:
            stmt = stmt.strip()
            if not stmt:
                continue
            res = self._evaluate_single_statement(stmt)
            if not res.ok:
                self.variables = snap["variables"]
                self.ans = snap["ans"]
                return res
            last_result = res

        if last_result is None:
            return MathResult(ok=False, input_str=text, error_type="Syntax Error", error_message="Empty statement.")
        last_result.input_str = text
        if record_history:
            self._undo_stack.append(snap)
            if len(self._undo_stack) > 50:
                self._undo_stack.pop(0)
            self.history.append(last_result)
            if len(self.history) > 500:
                del self.history[: len(self.history) - 500]
        if last_result.exact_expr is not None:
            self.ans = last_result.exact_expr
        return last_result

    @staticmethod
    def _split_statements(text: str) -> list[str]:
        parts: list[str] = []
        buf: list[str] = []
        depth = 0
        for ch in text:
            if ch in "([":
                depth += 1
            elif ch in ")]":
                depth = max(0, depth - 1)
            if ch == ":" and depth == 0:
                parts.append("".join(buf))
                buf = []
            else:
                buf.append(ch)
        if buf:
            parts.append("".join(buf))
        return parts

    def _evaluate_single_statement(self, stmt: str) -> MathResult:
        sto_match = re.match(r"^(.*)(?:->|→)\s*([A-FMXY])$", stmt)
        if sto_match:
            rhs_str, var_name = sto_match.group(1).strip(), sto_match.group(2)
            res = self._evaluate_expression_core(rhs_str)
            if res.ok and res.exact_expr is not None:
                self.variables[var_name] = res.exact_expr
                res.extra["assigned_var"] = var_name
            return res

        assign_match = re.match(r"^([A-FMXY])\s*=\s*(.+)$", stmt)
        if assign_match:
            var_name, rhs_str = assign_match.group(1), assign_match.group(2).strip()
            res = self._evaluate_expression_core(rhs_str)
            if res.ok and res.exact_expr is not None:
                self.variables[var_name] = res.exact_expr
                res.extra["assigned_var"] = var_name
            return res

        return self._evaluate_expression_core(stmt)

    def _evaluate_expression_core(self, expr_str: str) -> MathResult:
        try:
            parsed = self.parse_safe(expr_str, use_memory=True)
            simplified = self._safe_simplify(parsed)
            return self._build_result(expr_str, simplified)
        except ZeroDivisionError as exc:
            return MathResult(ok=False, input_str=expr_str, error_type="Math Error", error_message=str(exc) or "Division by zero.")
        except OverflowError as exc:
            return MathResult(ok=False, input_str=expr_str, error_type="Overflow Error", error_message=str(exc))
        except ValueError as exc:
            msg = str(exc)
            return MathResult(ok=False, input_str=expr_str, error_type=("Domain Error" if "Domain" in msg else "Math Error"), error_message=msg)
        except (SyntaxError, sp.SympifyError, TypeError) as exc:
            return MathResult(ok=False, input_str=expr_str, error_type="Syntax Error", error_message=f"Invalid syntax: {exc}")
        except Exception as exc:
            return MathResult(ok=False, input_str=expr_str, error_type="Math Error", error_message=str(exc))

    @staticmethod
    def _safe_simplify(expr: sp.Basic) -> sp.Basic:
        if isinstance(expr, sp.Tuple):
            return sp.Tuple(*[MathEngine._safe_simplify(a) for a in expr])
        if expr in (sp.zoo, sp.nan):
            raise ZeroDivisionError("Undefined expression (division by zero or indeterminate form).")
        try:
            return sp.simplify(sp.expand_complex(expr)) if expr.has(sp.I) else sp.simplify(expr)
        except Exception:
            return expr

    def _build_result(self, input_str: str, expr: sp.Basic) -> MathResult:
        imag_sym = self.settings.imag_unit.value
        if isinstance(expr, sp.Tuple):
            exact_parts = [sp.latex(a, imaginary_unit=imag_sym) for a in expr]
            dec_parts = []
            for a in expr:
                try:
                    dec_parts.append(format_complex(complex(a.evalf(15)), self.settings))
                except Exception:
                    dec_parts.append(str(a))
            dec_str = f"({', '.join(dec_parts)})"
            return MathResult(
                ok=True, input_str=input_str, exact_expr=expr,
                exact_latex=r"\left(" + ",\; ".join(exact_parts) + r"\right)",
                decimal_str=dec_str, decimal_latex=decimal_str_to_latex(dec_str),
            )

        if expr in (sp.zoo, sp.nan):
            return MathResult(ok=False, input_str=input_str, error_type="Math Error", error_message="Undefined result (0/0 or ∞).")

        exact_latex = sp.latex(expr, imaginary_unit=imag_sym)
        numeric_val: float | complex | None = None
        dec_str = str(expr)
        dms_str: str | None = None

        if not expr.free_symbols:
            try:
                cval = complex(expr.evalf(18))
                if math.isnan(cval.real) or math.isnan(cval.imag):
                    return MathResult(ok=False, input_str=input_str, error_type="Math Error", error_message="Result is undefined (NaN).")
                if abs(cval.imag) < 1e-13 * max(1.0, abs(cval.real)):
                    rval = float(cval.real)
                    numeric_val = rval
                    dec_str = format_number(rval, self.settings)
                    if not math.isinf(rval) and abs(rval) < 1e7:
                        dms_str = decimal_to_dms_str(rval)
                else:
                    numeric_val = cval
                    dec_str = format_complex(cval, self.settings)
            except Exception:
                dec_str = str(expr)
        else:
            dec_str = str(expr).replace("I", imag_sym)

        return MathResult(
            ok=True, input_str=input_str, exact_expr=expr, exact_latex=exact_latex,
            decimal_str=dec_str, decimal_latex=decimal_str_to_latex(dec_str),
            numeric_value=numeric_val, dms_str=dms_str,
        )

    def format_existing_result(self, res: MathResult) -> MathResult:
        if not res.ok or res.exact_expr is None:
            return res
        updated = self._build_result(res.input_str, res.exact_expr)
        updated.extra = dict(res.extra)
        return updated

    def prime_factorize(self, value: int | float | sp.Basic) -> tuple[bool, str, str]:
        try:
            num = float(sp.N(value)) if isinstance(value, sp.Basic) else float(value)
            if not math.isfinite(num) or abs(num - round(num)) > 1e-9:
                return False, "Domain Error: FACT requires an integer.", ""
            n = int(round(num))
            if abs(n) < 2:
                return True, str(n), str(n)
            if abs(n) > 10**15:
                return False, "Overflow Error: Integer exceeds 10¹⁵ limit for FACT.", ""
            sign_txt = "-" if n < 0 else ""
            factors = sp.factorint(abs(n))
            plain_parts, latex_parts = [], []
            for p, exp in sorted(factors.items()):
                plain_parts.append(str(p) if exp == 1 else f"{p}^{exp}")
                latex_parts.append(str(p) if exp == 1 else f"{p}^{{{exp}}}")
            return True, sign_txt + " × ".join(plain_parts), sign_txt + r" \times ".join(latex_parts)
        except Exception as exc:
            return False, f"Math Error: {exc}", ""

    def extract_free_variables(self, expr_str: str) -> list[str]:
        try:
            return sorted(str(s) for s in self.parse_safe(expr_str, use_memory=False).free_symbols)
        except Exception:
            return []

    def calc_with_values(self, expr_str: str, values: dict[str, str | float]) -> MathResult:
        try:
            parsed = self.parse_safe(expr_str, use_memory=False)
            subs_map: dict[sp.Symbol, sp.Expr] = {}
            for name, raw_val in values.items():
                val_expr = self.parse_safe(str(raw_val), use_memory=True) if isinstance(raw_val, str) else sp.sympify(raw_val)
                subs_map[sp.Symbol(name)] = val_expr
                if name.upper() in self.variables:
                    self.variables[name.upper()] = val_expr
            res = self._build_result(expr_str, self._safe_simplify(parsed.subs(subs_map)))
            if res.ok and res.exact_expr is not None:
                self.ans = res.exact_expr
            return res
        except Exception as exc:
            return MathResult(ok=False, input_str=expr_str, error_type="Math Error", error_message=str(exc))

    def solve_equation(self, eq_str: str, var_name: str = "x", initial_guess: float = 0.0) -> MathResult:
        try:
            cleaned = eq_str.strip()
            target_expr_str = f"({cleaned.split('=', 1)[0]}) - ({cleaned.split('=', 1)[1]})" if "=" in cleaned else cleaned
            if var_name == "x" and "X" in cleaned and "x" not in cleaned.lower().replace("exp", ""):
                var_name = "X"
            sym = sp.Symbol(var_name)
            expr = self.parse_safe(target_expr_str, extra_symbols={var_name: sym}, use_memory=True)

            root_val: complex | float | None = None
            try:
                nsol = sp.nsolve(expr, sym, initial_guess, tol=1e-12, maxsteps=80)
                cval = complex(nsol)
                root_val = float(cval.real) if abs(cval.imag) < 1e-11 else cval
            except Exception:
                f_num = sp.lambdify(sym, expr, modules=["numpy"])
                try:
                    sol_arr = sp_optimize.fsolve(lambda v: float(np.real(f_num(v[0]))), [initial_guess], full_output=True)
                    if sol_arr[2] == 1:
                        root_val = float(sol_arr[0][0])
                except Exception:
                    pass

            exact_roots: list[sp.Basic] = []
            try:
                if expr.is_polynomial(sym) and sp.Poly(expr, sym).degree() <= 4:
                    exact_roots = sp.solve(expr, sym)
            except Exception:
                exact_roots = []

            if root_val is None and exact_roots:
                cval = complex(exact_roots[0].evalf())
                root_val = float(cval.real) if abs(cval.imag) < 1e-11 else cval

            if root_val is None:
                return MathResult(ok=False, input_str=eq_str, error_type="Math Error", error_message="No root converged near the initial guess.")

            residual = abs(complex(expr.subs(sym, root_val).evalf()))
            root_expr = sp.Float(root_val.real) + sp.I * sp.Float(root_val.imag) if isinstance(root_val, complex) else sp.Float(root_val)
            for er in exact_roots:
                try:
                    if abs(complex(er.evalf()) - complex(root_val)) < 1e-8:
                        root_expr = er
                        break
                except Exception:
                    pass

            res = self._build_result(eq_str, root_expr)
            res.extra.update({"variable": var_name, "residual": residual, "all_exact_roots": exact_roots})
            if var_name.upper() in self.variables:
                self.variables[var_name.upper()] = root_expr
            self.ans = root_expr
            return res
        except Exception as exc:
            return MathResult(ok=False, input_str=eq_str, error_type="Math Error", error_message=str(exc))

    def differentiate(self, expr_str: str, var_name: str = "x", eval_at: str | None = None) -> MathResult:
        try:
            sym = sp.Symbol(var_name)
            expr = self.parse_safe(expr_str, extra_symbols={var_name: sym}, use_memory=True)
            deriv = sp.simplify(sp.diff(expr, sym))
            if eval_at is not None and eval_at.strip() != "":
                pt = self.parse_safe(eval_at, use_memory=True)
                val = self._safe_simplify(deriv.subs(sym, pt))
                res = self._build_result(f"d/d{var_name}({expr_str})|_{{{var_name}={eval_at}}}", val)
                res.extra["symbolic_derivative_latex"] = sp.latex(deriv, imaginary_unit=self.settings.imag_unit.value)
                return res
            return self._build_result(f"d/d{var_name}({expr_str})", deriv)
        except Exception as exc:
            return MathResult(ok=False, input_str=expr_str, error_type="Math Error", error_message=str(exc))

    def integrate(self, expr_str: str, var_name: str = "x", lower: str | None = None, upper: str | None = None) -> MathResult:
        try:
            sym = sp.Symbol(var_name)
            expr = self.parse_safe(expr_str, extra_symbols={var_name: sym}, use_memory=True)
            if lower is not None and upper is not None and lower.strip() != "" and upper.strip() != "":
                a_expr = self.parse_safe(lower, use_memory=True)
                b_expr = self.parse_safe(upper, use_memory=True)
                exact_int = sp.integrate(expr, (sym, a_expr, b_expr))
                if isinstance(exact_int, sp.Integral) or exact_int.has(sp.Integral):
                    f_num = sp.lambdify(sym, expr, modules=["numpy"])
                    val, err = sp_integrate.quad(lambda u: float(np.real(f_num(u))), float(a_expr.evalf()), float(b_expr.evalf()))
                    res = self._build_result(f"∫[{lower},{upper}] {expr_str} d{var_name}", sp.Float(val))
                    res.extra.update({"numerical_fallback": True, "quad_error": err})
                    return res
                return self._build_result(f"∫[{lower},{upper}] {expr_str} d{var_name}", self._safe_simplify(exact_int))

            indef = sp.integrate(expr, sym)
            if isinstance(indef, sp.Integral):
                return MathResult(ok=False, input_str=expr_str, error_type="Math Error", error_message="No closed-form elementary antiderivative found.")
            res = self._build_result(f"∫ {expr_str} d{var_name}", self._safe_simplify(indef))
            res.exact_latex = f"{res.exact_latex} + C"
            return res
        except Exception as exc:
            return MathResult(ok=False, input_str=expr_str, error_type="Math Error", error_message=str(exc))

    def evaluate_complex_phasor(self, expr_str: str, *, update_ans: bool = False) -> MathResult:
        res = self._eval_pure(expr_str)
        if not res.ok or res.exact_expr is None:
            return res
        try:
            z = complex(res.exact_expr.evalf(18))
        except Exception as exc:
            return MathResult(ok=False, input_str=expr_str, error_type="Math Error", error_message=f"Expression did not evaluate to a complex number: {exc}")
        res.extra.update(self.complex_representations(z))
        res.extra["complex_value"] = z
        if update_ans:
            self._push_undo_state()
            self.ans = res.exact_expr
        return res

    def complex_representations(self, z: complex) -> dict[str, Any]:
        imag_sym = self.settings.imag_unit.value
        mag = abs(z)
        ang_rad = math.atan2(z.imag, z.real)
        if self.settings.angle_unit == AngleUnit.DEG:
            ang_display, ang_unit, ang_ltx_unit = math.degrees(ang_rad), "°", r"^\circ"
        elif self.settings.angle_unit == AngleUnit.GRAD:
            ang_display, ang_unit, ang_ltx_unit = ang_rad * 200.0 / math.pi, "ᵍ", r"^{g}"
        else:
            ang_display, ang_unit, ang_ltx_unit = ang_rad, " rad", r"\,\mathrm{rad}"

        mag_s = format_number(mag, self.settings)
        ang_s = format_number(ang_display, self.settings)
        ang_rad_s = format_number(ang_rad, self.settings)
        rect_s = format_complex(z, self.settings)
        conj_z = complex(z.real, -z.imag)

        return {
            "real": z.real, "imag": z.imag, "magnitude": mag, "angle_rad": ang_rad,
            "angle_deg": math.degrees(ang_rad), "angle_display": ang_display, "angle_unit": ang_unit,
            "rectangular_str": rect_s, "rectangular_latex": decimal_str_to_latex(rect_s),
            "polar_str": f"{mag_s} ∠ {ang_s}{ang_unit}",
            "polar_latex": rf"{decimal_str_to_latex(mag_s)} \angle {decimal_str_to_latex(ang_s)}{ang_ltx_unit}",
            "euler_str": f"{mag_s} · e^({imag_sym}·{ang_rad_s})",
            "euler_latex": rf"{decimal_str_to_latex(mag_s)}\,e^{{{imag_sym}({decimal_str_to_latex(ang_rad_s)})}}",
            "conjugate": conj_z, "conjugate_str": format_complex(conj_z, self.settings),
        }

    def complex_binary_operation(self, z1_str: str, z2_str: str, op: str) -> MathResult:
        r1 = self.evaluate_complex_phasor(z1_str)
        if not r1.ok:
            return r1
        r2 = self.evaluate_complex_phasor(z2_str)
        if not r2.ok:
            return r2
        z1, z2 = r1.extra["complex_value"], r2.extra["complex_value"]
        op_map = {
            "+": f"({z1_str}) + ({z2_str})", "-": f"({z1_str}) - ({z2_str})",
            "*": f"({z1_str}) * ({z2_str})", "/": f"({z1_str}) / ({z2_str})",
            "||": f"({z1_str}) || ({z2_str})", "^": f"({z1_str}) ^ ({z2_str})",
        }
        expr_str = op_map.get(op)
        if not expr_str:
            return MathResult(ok=False, error_type="Syntax Error", error_message=f"Unsupported complex operation '{op}'.")
        res = self.evaluate_complex_phasor(expr_str)
        if res.ok:
            res.extra["argand_vectors"] = [
                {"label": "Z₁", "value": z1, "role": "operand1"},
                {"label": "Z₂", "value": z2, "role": "operand2"},
                {"label": f"Z₁ {op} Z₂", "value": res.extra["complex_value"], "role": "result"},
            ]
        return res

    def complex_nth_roots(self, z_str: str, n: int) -> MathResult:
        if n < 1 or n > 24:
            return MathResult(ok=False, error_type="Domain Error", error_message="Root order n must be between 1 and 24.")
        base_res = self.evaluate_complex_phasor(z_str)
        if not base_res.ok:
            return base_res
        z: complex = base_res.extra["complex_value"]
        r = abs(z)
        theta = math.atan2(z.imag, z.real)
        r_root = r ** (1.0 / n) if r > 0 else 0.0

        roots_list: list[dict[str, Any]] = []
        argand: list[dict[str, Any]] = [{"label": "z", "value": z, "role": "operand1"}]
        for k in range(n):
            ang = (theta + 2.0 * math.pi * k) / n
            ang = math.atan2(math.sin(ang), math.cos(ang))
            rk = complex(r_root * math.cos(ang), r_root * math.sin(ang))
            rep = self.complex_representations(rk)
            rep.update({"k": k, "value": rk})
            roots_list.append(rep)
            argand.append({"label": f"w_{k}", "value": rk, "role": "result"})

        return MathResult(
            ok=True, input_str=f"({z_str})^(1/{n})",
            exact_latex=rf"\left({base_res.exact_latex}\right)^{{1/{n}}}",
            decimal_str="; ".join(item["polar_str"] for item in roots_list),
            extra={"roots": roots_list, "argand_vectors": argand, "base_z": z, "n": n},
        )

    def phasor_to_time_domain(
        self, phasor_str: str, freq_or_omega: float, is_omega: bool = False, input_is_rms: bool = False, symbol_name: str = "v",
    ) -> dict[str, Any]:
        res = self.evaluate_complex_phasor(phasor_str)
        if not res.ok:
            return {"ok": False, "error": res.error_message}
        if freq_or_omega <= 0:
            return {"ok": False, "error": "Frequency / angular frequency must be positive."}

        z: complex = res.extra["complex_value"]
        mag = abs(z)
        amp_peak = mag * math.sqrt(2.0) if input_is_rms else mag
        amp_rms = mag if input_is_rms else mag / math.sqrt(2.0)
        omega = freq_or_omega if is_omega else 2.0 * math.pi * freq_or_omega
        freq_hz = omega / (2.0 * math.pi)
        period = 1.0 / freq_hz
        phi_rad = math.atan2(z.imag, z.real)
        phi_deg = math.degrees(phi_rad)

        amp_s = format_number(amp_peak, self.settings)
        omega_s = format_number(omega, self.settings)
        phi_deg_s = format_number(abs(phi_deg), self.settings)
        sign = "+" if phi_deg >= 0 else "-"

        if abs(phi_deg) < 1e-9:
            expr_txt = f"{symbol_name}(t) = {amp_s}·cos({omega_s}t)"
            expr_ltx = rf"{symbol_name}(t) = {decimal_str_to_latex(amp_s)}\cos\left({decimal_str_to_latex(omega_s)}t\right)"
        else:
            expr_txt = f"{symbol_name}(t) = {amp_s}·cos({omega_s}t {sign} {phi_deg_s}°)"
            expr_ltx = rf"{symbol_name}(t) = {decimal_str_to_latex(amp_s)}\cos\left({decimal_str_to_latex(omega_s)}t {sign} {decimal_str_to_latex(phi_deg_s)}^\circ\right)"

        t_arr = np.linspace(0.0, 2.0 * period, 400)
        y_arr = amp_peak * np.cos(omega * t_arr + phi_rad)
        return {
            "ok": True, "expression_text": expr_txt, "expression_latex": expr_ltx,
            "amplitude_peak": amp_peak, "amplitude_rms": amp_rms, "freq_hz": freq_hz,
            "omega_rad_s": omega, "period_s": period, "phase_deg": phi_deg, "phase_rad": phi_rad,
            "t": t_arr, "y": y_arr,
        }

    def set_matrix(self, name: str, rows_data: list[list[str]]) -> tuple[bool, str]:
        if name not in self.matrices:
            return False, f"Unknown matrix '{name}'."
        if not rows_data or len(rows_data) > 4 or any(len(r) == 0 or len(r) > 4 for r in rows_data):
            return False, "Dimension Error: Matrix dimensions must be between 1×1 and 4×4."
        cols = len(rows_data[0])
        if any(len(r) != cols for r in rows_data):
            return False, "Dimension Error: All rows must have the same number of columns."
        try:
            self.matrices[name] = sp.Matrix([[self.parse_safe(cell if str(cell).strip() else "0", use_memory=True) for cell in row] for row in rows_data])
            return True, f"Saved {name} ({len(rows_data)}×{cols})."
        except Exception as exc:
            return False, f"Syntax Error in matrix cell: {exc}"

    def matrix_operation(self, op: str, mat_a_name: str, mat_b_name: str | None = None, scalar_str: str | None = None) -> dict[str, Any]:
        imag_sym = self.settings.imag_unit.value
        try:
            A = self.matrices[mat_a_name]
            B = self.matrices[mat_b_name] if mat_b_name and mat_b_name in self.matrices else None

            if op == "add":
                if B is None or A.shape != B.shape:
                    return {"ok": False, "error": "Dimension Error: Matrices must have identical dimensions for addition."}
                res = sp.simplify(A + B)
            elif op == "sub":
                if B is None or A.shape != B.shape:
                    return {"ok": False, "error": "Dimension Error: Matrices must have identical dimensions for subtraction."}
                res = sp.simplify(A - B)
            elif op == "mul":
                if B is None or A.cols != B.rows:
                    return {"ok": False, "error": f"Dimension Error: Cannot multiply {A.shape} by {B.shape if B else 'None'}."}
                res = sp.simplify(A * B)
            elif op == "scalar":
                res = sp.simplify(self.parse_safe(scalar_str or "1", use_memory=True) * A)
            elif op == "det":
                if A.rows != A.cols:
                    return {"ok": False, "error": "Dimension Error: Determinant requires a square matrix."}
                mres = self._build_result(f"det({mat_a_name})", sp.simplify(A.det()))
                return {"ok": True, "kind": "scalar", "result": mres, "latex": mres.exact_latex}
            elif op == "transpose":
                res = A.T
            elif op == "conj_transpose":
                res = A.H
            elif op == "inv":
                if A.rows != A.cols:
                    return {"ok": False, "error": "Dimension Error: Inverse requires a square matrix."}
                det_val = sp.simplify(A.det())
                if det_val == 0 or (A.has(sp.Float) and abs(complex(det_val.evalf())) < 1e-12):
                    return {"ok": False, "error": "Math Error: Matrix is singular (det = 0) and non-invertible."}
                res = sp.simplify(A.inv())
            elif op == "rref":
                rref_mat, pivots = A.rref()
                res = sp.simplify(rref_mat)
                return {"ok": True, "kind": "matrix", "matrix": res, "pivots": pivots, "latex": sp.latex(res, imaginary_unit=imag_sym), "numeric_grid": self._matrix_to_str_grid(res)}
            elif op == "trace":
                if A.rows != A.cols:
                    return {"ok": False, "error": "Dimension Error: Trace requires a square matrix."}
                mres = self._build_result(f"tr({mat_a_name})", sp.simplify(A.trace()))
                return {"ok": True, "kind": "scalar", "result": mres, "latex": mres.exact_latex}
            elif op == "rank":
                mres = self._build_result(f"rank({mat_a_name})", sp.Integer(A.rank()))
                return {"ok": True, "kind": "scalar", "result": mres, "latex": mres.exact_latex}
            else:
                return {"ok": False, "error": f"Unknown matrix operation '{op}'."}

            return {"ok": True, "kind": "matrix", "matrix": res, "latex": sp.latex(res, imaginary_unit=imag_sym), "numeric_grid": self._matrix_to_str_grid(res)}
        except Exception as exc:
            return {"ok": False, "error": f"Math Error: {exc}"}

    def _matrix_to_str_grid(self, mat: sp.Matrix) -> list[list[str]]:
        grid: list[list[str]] = []
        for r in range(mat.rows):
            row_s: list[str] = []
            for c in range(mat.cols):
                entry = mat[r, c]
                try:
                    row_s.append(format_complex(complex(entry.evalf(14)), self.settings))
                except Exception:
                    row_s.append(str(entry))
            grid.append(row_s)
        return grid

    def set_vector(self, name: str, components: list[str]) -> tuple[bool, str]:
        if name not in self.vectors:
            return False, f"Unknown vector '{name}'."
        if len(components) not in (2, 3):
            return False, "Dimension Error: Vectors must be 2D or 3D."
        try:
            vals = [self.parse_safe(c if str(c).strip() else "0", use_memory=True) for c in components]
            self.vectors[name] = sp.Matrix(vals)
            return True, f"Saved {name} ({len(vals)}D)."
        except Exception as exc:
            return False, f"Syntax Error in vector component: {exc}"

    def vector_operation(self, op: str, v1_name: str, v2_name: str | None = None, scalar_str: str | None = None) -> dict[str, Any]:
        imag_sym = self.settings.imag_unit.value
        try:
            v1 = self.vectors[v1_name]
            v2 = self.vectors[v2_name] if v2_name and v2_name in self.vectors else None
            if op in ("add", "sub", "dot", "angle", "proj") and (v2 is None or v1.rows != v2.rows):
                return {"ok": False, "error": "Dimension Error: Both vectors must have the same dimension (2D or 3D)."}

            if op == "add":
                vec = sp.simplify(v1 + v2)  # type: ignore[operator]
                return {"ok": True, "kind": "vector", "vector": vec, "latex": sp.latex(vec, imaginary_unit=imag_sym), "components": self._matrix_to_str_grid(vec)}
            if op == "sub":
                vec = sp.simplify(v1 - v2)  # type: ignore[operator]
                return {"ok": True, "kind": "vector", "vector": vec, "latex": sp.latex(vec, imaginary_unit=imag_sym), "components": self._matrix_to_str_grid(vec)}
            if op == "scalar":
                vec = sp.simplify(self.parse_safe(scalar_str or "1", use_memory=True) * v1)
                return {"ok": True, "kind": "vector", "vector": vec, "latex": sp.latex(vec, imaginary_unit=imag_sym), "components": self._matrix_to_str_grid(vec)}
            if op == "dot":
                mres = self._build_result(f"{v1_name} · {v2_name}", sp.simplify(v1.dot(v2)))
                return {"ok": True, "kind": "scalar", "result": mres, "latex": mres.exact_latex}
            if op == "cross":
                if v2 is None or v1.rows != v2.rows:
                    return {"ok": False, "error": "Dimension Error: Cross product requires matching 2D or 3D vectors."}
                if v1.rows == 3:
                    vec = sp.simplify(v1.cross(v2))
                    return {"ok": True, "kind": "vector", "vector": vec, "latex": sp.latex(vec, imaginary_unit=imag_sym), "components": self._matrix_to_str_grid(vec)}
                mres = self._build_result(f"{v1_name} × {v2_name}", sp.simplify(v1[0] * v2[1] - v1[1] * v2[0]))
                return {"ok": True, "kind": "scalar", "result": mres, "latex": mres.exact_latex}
            if op == "mag":
                mres = self._build_result(f"|{v1_name}|", sp.simplify(v1.norm()))
                return {"ok": True, "kind": "scalar", "result": mres, "latex": mres.exact_latex}
            if op == "unit":
                nrm = sp.simplify(v1.norm())
                if nrm == 0:
                    return {"ok": False, "error": "Math Error: Zero vector has no unit vector."}
                vec = sp.simplify(v1 / nrm)
                return {"ok": True, "kind": "vector", "vector": vec, "latex": sp.latex(vec, imaginary_unit=imag_sym), "components": self._matrix_to_str_grid(vec)}
            if op == "angle":
                n1, n2 = sp.simplify(v1.norm()), sp.simplify(v2.norm())  # type: ignore[union-attr]
                if n1 == 0 or n2 == 0:
                    return {"ok": False, "error": "Math Error: Angle undefined for zero vector."}
                ang = sp.acos(sp.simplify(v1.dot(v2) / (n1 * n2))) * self._rad_to_angle_factor()
                mres = self._build_result(f"∠({v1_name}, {v2_name})", sp.simplify(ang))
                mres.extra["unit"] = self._angle_unit_symbol()
                return {"ok": True, "kind": "scalar", "result": mres, "latex": mres.exact_latex}
            if op == "proj":
                denom = sp.simplify(v2.dot(v2))  # type: ignore[union-attr]
                if denom == 0:
                    return {"ok": False, "error": "Math Error: Cannot project onto zero vector."}
                vec = sp.simplify((v1.dot(v2) / denom) * v2)  # type: ignore[operator]
                return {"ok": True, "kind": "vector", "vector": vec, "latex": sp.latex(vec, imaginary_unit=imag_sym), "components": self._matrix_to_str_grid(vec)}
            return {"ok": False, "error": f"Unknown vector operation '{op}'."}
        except Exception as exc:
            return {"ok": False, "error": f"Math Error: {exc}"}

    def solve_linear_system(self, coeff_rows: list[list[str]], rhs_col: list[str]) -> dict[str, Any]:
        n = len(rhs_col)
        if n < 2 or n > 4 or len(coeff_rows) != n or any(len(r) != n for r in coeff_rows):
            return {"ok": False, "error": "Dimension Error: System must have 2 to 4 equations and unknowns."}
        var_names = ["x", "y", "z", "w"][:n]
        syms = [sp.Symbol(v) for v in var_names]
        imag_sym = self.settings.imag_unit.value
        try:
            A = sp.Matrix([[self.parse_safe(c or "0", use_memory=True) for c in row] for row in coeff_rows])
            b = sp.Matrix([self.parse_safe(c or "0", use_memory=True) for c in rhs_col])
            sol_set = sp.linsolve((A, b), *syms)
            if not sol_set:
                return {"ok": True, "status": "no_solution", "message": "No Solution (Inconsistent system).", "solutions": []}
            sol_tuple = list(sol_set)[0]
            has_free = any(expr.free_symbols for expr in sol_tuple)
            sol_items = []
            for vname, expr in zip(var_names, sol_tuple):
                expr_s = sp.simplify(expr)
                mres = self._build_result(vname, expr_s)
                sol_items.append({"var": vname, "exact_latex": f"{vname} = {sp.latex(expr_s, imaginary_unit=imag_sym)}", "decimal_str": f"{vname} = {mres.decimal_str}", "result": mres})
            return {"ok": True, "status": "infinite" if has_free else "unique", "message": "Infinite Solutions (Dependent system)" if has_free else "Unique Solution", "solutions": sol_items}
        except Exception as exc:
            return {"ok": False, "error": f"Solver Error: {exc}"}

    def solve_polynomial(self, coeffs_desc: list[str]) -> dict[str, Any]:
        if len(coeffs_desc) not in (3, 4, 5):
            return {"ok": False, "error": "Polynomial degree must be 2, 3, or 4."}
        try:
            x = sp.Symbol("x")
            parsed = [self.parse_safe(c or "0", use_memory=True) for c in coeffs_desc]
            deg = len(parsed) - 1
            if parsed[0] == 0:
                return {"ok": False, "error": "Leading coefficient cannot be 0."}
            poly_expr = sum(parsed[i] * x ** (deg - i) for i in range(deg + 1))
            try:
                roots_exact = sp.roots(sp.Poly(poly_expr, x), multiple=True)
            except Exception:
                roots_exact = []
            if not roots_exact:
                roots_exact = sp.solve(poly_expr, x) or [sp.sympify(r) for r in sp.Poly(poly_expr, x).nroots()]
            root_items = []
            for idx, r in enumerate(roots_exact, start=1):
                mres = self._build_result(f"x_{idx}", r)
                root_items.append({"label": f"x{idx}", "exact_latex": f"x_{{{idx}}} = {mres.exact_latex}", "decimal_str": mres.decimal_str, "result": mres})
            extra: dict[str, Any] = {}
            if deg == 2:
                a, b, _ = parsed
                vx = sp.simplify(-b / (2 * a))
                vy = sp.simplify(poly_expr.subs(x, vx))
                extra["extrema_kind"] = "Minimum" if complex(a.evalf()).real > 0 else "Maximum"
                extra["vertex_x"] = self._build_result("x_v", vx)
                extra["vertex_y"] = self._build_result("y_v", vy)
            return {"ok": True, "poly_latex": sp.latex(poly_expr, imaginary_unit=self.settings.imag_unit.value) + " = 0", "roots": root_items, "extra": extra}
        except Exception as exc:
            return {"ok": False, "error": f"Polynomial Solver Error: {exc}"}

    def solve_polynomial_inequality(self, coeffs_desc: list[str], relation: str) -> dict[str, Any]:
        if relation not in ("<", "<=", ">", ">="):
            return {"ok": False, "error": f"Invalid inequality relation '{relation}'."}
        if len(coeffs_desc) not in (3, 4, 5):
            return {"ok": False, "error": "Polynomial inequality degree must be 2, 3, or 4."}
        try:
            x = sp.Symbol("x", real=True)
            parsed = [self.parse_safe(c or "0", use_memory=True) for c in coeffs_desc]
            if any(c.has(sp.I) for c in parsed):
                return {"ok": False, "error": "Domain Error: Inequalities require real coefficients."}
            deg = len(parsed) - 1
            if parsed[0] == 0:
                return {"ok": False, "error": "Leading coefficient cannot be 0."}
            poly_expr = sum(parsed[i] * x ** (deg - i) for i in range(deg + 1))
            rel_obj = {"<": sp.Lt(poly_expr, 0), "<=": sp.Le(poly_expr, 0), ">": sp.Gt(poly_expr, 0), ">=": sp.Ge(poly_expr, 0)}[relation]
            sol_set = solve_univariate_inequality(rel_obj, x, relational=False)
            sol_rel = solve_univariate_inequality(rel_obj, x, relational=True)
            rel_ltx = {"<": "<", "<=": r"\le", ">": ">", ">=": r"\ge"}[relation]
            return {
                "ok": True, "inequality_latex": f"{sp.latex(poly_expr)} {rel_ltx} 0",
                "interval_latex": sp.latex(sol_set), "interval_text": self._format_set_interval(sol_set),
                "relational_latex": sp.latex(sol_rel),
                "is_empty": sol_set == sp.EmptySet, "is_all_reals": sol_set == sp.S.Reals,
            }
        except Exception as exc:
            return {"ok": False, "error": f"Inequality Solver Error: {exc}"}

    def _format_set_interval(self, s: sp.Set) -> str:
        if s == sp.EmptySet:
            return "∅ (No real solution)"
        if s == sp.S.Reals:
            return "(-∞, ∞) (All real numbers)"
        if isinstance(s, sp.Interval):
            l_br, r_br = ("(" if s.left_open else "["), (")" if s.right_open else "]")
            lv = "-∞" if s.start == -sp.oo else format_number(float(s.start.evalf()), self.settings)
            rv = "∞" if s.end == sp.oo else format_number(float(s.end.evalf()), self.settings)
            return f"{l_br}{lv}, {rv}{r_br}"
        if isinstance(s, sp.FiniteSet):
            return "{" + ", ".join(format_number(float(a.evalf()), self.settings) for a in sorted(s, key=lambda v: float(v.evalf()))) + "}"
        if isinstance(s, sp.Union):
            return " ∪ ".join(self._format_set_interval(arg) for arg in s.args)
        return str(s)

    def compute_1var_stats(self, x_values: list[float], freqs: list[float] | None = None) -> dict[str, Any]:
        if not x_values:
            return {"ok": False, "error": "Data Error: Enter at least one data value."}
        try:
            xs = np.asarray(x_values, dtype=float)
            ws = np.ones_like(xs) if freqs is None else np.asarray(freqs, dtype=float)
            if len(xs) != len(ws) or np.any(ws <= 0):
                return {"ok": False, "error": "Domain Error: Frequencies must be positive and match X length."}
            n = float(np.sum(ws))
            sum_x = float(np.sum(xs * ws))
            sum_x2 = float(np.sum((xs**2) * ws))
            mean = sum_x / n
            pop_var = float(np.sum(ws * (xs - mean) ** 2) / n)
            pop_sd = math.sqrt(max(0.0, pop_var))
            sample_var = float(np.sum(ws * (xs - mean) ** 2) / (n - 1.0)) if n > 1.0 else float("nan")
            sample_sd = math.sqrt(max(0.0, sample_var)) if n > 1.0 else float("nan")

            if np.all(np.abs(ws - np.round(ws)) < 1e-9) and n <= 100_000:
                expanded = np.repeat(xs, np.round(ws).astype(int))
                q1, med, q3 = [float(q) for q in np.percentile(expanded, [25, 50, 75])]
            else:
                order = np.argsort(xs)
                xs_s, ws_s = xs[order], ws[order]
                cdf = np.cumsum(ws_s) / n
                q1, med, q3 = float(np.interp(0.25, cdf, xs_s)), float(np.interp(0.50, cdf, xs_s)), float(np.interp(0.75, cdf, xs_s))

            return {
                "ok": True, "n": n, "mean": mean, "sum_x": sum_x, "sum_x2": sum_x2,
                "pop_var": pop_var, "pop_sd": pop_sd, "sample_var": sample_var, "sample_sd": sample_sd,
                "min": float(np.min(xs)), "q1": q1, "median": med, "q3": q3, "max": float(np.max(xs)), "iqr": q3 - q1,
            }
        except Exception as exc:
            return {"ok": False, "error": f"Statistics Error: {exc}"}

    def compute_regression(self, x_values: list[float], y_values: list[float], model: str = "linear") -> dict[str, Any]:
        if len(x_values) != len(y_values) or len(x_values) < 2:
            return {"ok": False, "error": "Data Error: Provide at least 2 (x, y) data pairs."}
        xs, ys = np.asarray(x_values, dtype=float), np.asarray(y_values, dtype=float)
        n = len(xs)
        try:
            coeffs: dict[str, float] = {}
            r_val: float | None = None
            predict_y: Callable[[float], float]
            predict_x: Callable[[float], list[float]]
            eq_str = ""

            if model == "linear":
                slope, intercept = np.polyfit(xs, ys, 1)
                a, b = float(intercept), float(slope)
                y_hat = a + b * xs
                r_val = float(np.corrcoef(xs, ys)[0, 1]) if np.std(xs) > 0 and np.std(ys) > 0 else 0.0
                r2 = r_val**2
                coeffs, eq_str = {"a": a, "b": b}, f"y = {a:.6g} + ({b:.6g})x"
                predict_y = lambda xv: a + b * xv
                predict_x = lambda yv: [(yv - a) / b] if abs(b) > 1e-15 else []
            elif model == "quadratic":
                if n < 3:
                    return {"ok": False, "error": "Quadratic regression requires at least 3 data points."}
                c, b, a = np.polyfit(xs, ys, 2)
                a, b, c = float(a), float(b), float(c)
                y_hat = a + b * xs + c * (xs**2)
                ss_res, ss_tot = float(np.sum((ys - y_hat) ** 2)), float(np.sum((ys - np.mean(ys)) ** 2))
                r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 1.0
                coeffs, eq_str = {"a": a, "b": b, "c": c}, f"y = {a:.6g} + ({b:.6g})x + ({c:.6g})x²"
                predict_y = lambda xv: a + b * xv + c * xv**2
                predict_x = lambda yv: [float(r.real) for r in np.roots([c, b, a - yv]) if abs(r.imag) < 1e-9]
            elif model == "logarithmic":
                if np.any(xs <= 0):
                    return {"ok": False, "error": "Domain Error: Logarithmic regression requires all x > 0."}
                lx = np.log(xs)
                b, a = np.polyfit(lx, ys, 1)
                a, b = float(a), float(b)
                y_hat = a + b * lx
                r_val = float(np.corrcoef(lx, ys)[0, 1]) if np.std(lx) > 0 and np.std(ys) > 0 else 0.0
                r2 = r_val**2
                coeffs, eq_str = {"a": a, "b": b}, f"y = {a:.6g} + ({b:.6g})·ln(x)"
                predict_y = lambda xv: a + b * math.log(xv)
                predict_x = lambda yv: [math.exp((yv - a) / b)] if abs(b) > 1e-15 else []
            elif model == "exponential":
                if np.any(ys <= 0):
                    return {"ok": False, "error": "Domain Error: Exponential regression requires all y > 0."}
                ly = np.log(ys)
                b, ln_a = np.polyfit(xs, ly, 1)
                a, b = float(math.exp(ln_a)), float(b)
                y_hat = a * np.exp(b * xs)
                r_val = float(np.corrcoef(xs, ly)[0, 1]) if np.std(xs) > 0 and np.std(ly) > 0 else 0.0
                r2 = r_val**2
                coeffs, eq_str = {"a": a, "b": b}, f"y = {a:.6g}·e^({b:.6g}x)"
                predict_y = lambda xv: a * math.exp(b * xv)
                predict_x = lambda yv: [math.log(yv / a) / b] if yv > 0 and a > 0 and abs(b) > 1e-15 else []
            elif model == "power":
                if np.any(xs <= 0) or np.any(ys <= 0):
                    return {"ok": False, "error": "Domain Error: Power regression requires all x > 0 and y > 0."}
                lx, ly = np.log(xs), np.log(ys)
                b, ln_a = np.polyfit(lx, ly, 1)
                a, b = float(math.exp(ln_a)), float(b)
                y_hat = a * (xs**b)
                r_val = float(np.corrcoef(lx, ly)[0, 1]) if np.std(lx) > 0 and np.std(ly) > 0 else 0.0
                r2 = r_val**2
                coeffs, eq_str = {"a": a, "b": b}, f"y = {a:.6g}·x^({b:.6g})"
                predict_y = lambda xv: a * (xv**b)
                predict_x = lambda yv: [(yv / a) ** (1.0 / b)] if yv > 0 and a > 0 and abs(b) > 1e-15 else []
            else:
                return {"ok": False, "error": f"Unsupported regression model '{model}'."}

            return {
                "ok": True, "model": model, "equation": eq_str, "coeffs": coeffs, "r": r_val, "r2": float(r2),
                "y_hat": y_hat.tolist(), "predict_y": predict_y, "predict_x": predict_x,
                "summary": {"n": n, "mean_x": float(np.mean(xs)), "mean_y": float(np.mean(ys)), "sum_x": float(np.sum(xs)), "sum_y": float(np.sum(ys)), "sum_xy": float(np.sum(xs * ys))},
            }
        except Exception as exc:
            return {"ok": False, "error": f"Regression Error: {exc}"}

    def generate_function_table(self, f_expr_str: str, start: float, end: float, step: float, g_expr_str: str = "") -> dict[str, Any]:
        if not all(math.isfinite(v) for v in (start, end, step)):
            return {"ok": False, "error": "Domain Error: Start, End, and Step must be finite numbers."}
        if step == 0:
            return {"ok": False, "error": "Domain Error: Step cannot be zero."}
        if (end - start) / step < 0:
            return {"ok": False, "error": "Domain Error: Step sign does not progress from Start to End."}
        try:
            count = int(math.floor((end - start) / step + 1e-9)) + 1
        except (OverflowError, ValueError) as exc:
            return {"ok": False, "error": f"Overflow Error: Invalid table range ({exc})."}
        if count > 2000:
            return {"ok": False, "error": "Overflow Error: Table exceeds 2,000 rows. Increase Step size."}
        try:
            x = sp.Symbol("x")
            f_num = sp.lambdify(x, self.parse_safe(f_expr_str, extra_symbols={"x": x}, use_memory=True), modules=["numpy"])
            g_num = sp.lambdify(x, self.parse_safe(g_expr_str, extra_symbols={"x": x}, use_memory=True), modules=["numpy"]) if g_expr_str.strip() else None

            rows: list[dict[str, str]] = []
            for idx in range(count):
                xv = start + idx * step
                try:
                    fv = complex(f_num(xv))
                    f_str = format_complex(fv, self.settings) if not (math.isnan(fv.real) or math.isinf(fv.real)) else "Error"
                except Exception:
                    f_str = "Error"
                g_str = ""
                if g_num is not None:
                    try:
                        gv = complex(g_num(xv))
                        g_str = format_complex(gv, self.settings) if not (math.isnan(gv.real) or math.isinf(gv.real)) else "Error"
                    except Exception:
                        g_str = "Error"
                rows.append({"x": format_number(xv, self.settings), "f(x)": f_str, "g(x)": g_str})
            return {"ok": True, "rows": rows, "has_g": g_num is not None}
        except Exception as exc:
            return {"ok": False, "error": f"Table Error: {exc}"}

    def evaluate_spreadsheet(self, grid: dict[str, str]) -> dict[str, tuple[bool, float | str, str]]:
        cache: dict[str, tuple[bool, float | str, str]] = {}
        visiting: set[str] = set()

        def _col_to_idx(col: str) -> int:
            idx = 0
            for ch in col.upper():
                idx = idx * 26 + (ord(ch) - ord("A") + 1)
            return idx

        def _idx_to_col(idx: int) -> str:
            chars: list[str] = []
            while idx > 0:
                idx, rem = divmod(idx - 1, 26)
                chars.append(chr(ord("A") + rem))
            return "".join(reversed(chars))

        def _expand_range(start_cell: str, end_cell: str) -> list[str]:
            m1 = re.match(r"^([A-Z]+)(\d+)$", start_cell.upper())
            m2 = re.match(r"^([A-Z]+)(\d+)$", end_cell.upper())
            if not m1 or not m2:
                return []
            c1, r1 = _col_to_idx(m1.group(1)), int(m1.group(2))
            c2, r2 = _col_to_idx(m2.group(1)), int(m2.group(2))
            row_count = abs(r2 - r1) + 1
            col_count = abs(c2 - c1) + 1
            if row_count * col_count > 10_000:
                raise ValueError("#RANGE!")
            return [f"{_idx_to_col(c)}{r}" for r in range(min(r1, r2), max(r1, r2) + 1) for c in range(min(c1, c2), max(c1, c2) + 1)]

        def _eval_cell(cell_id: str) -> tuple[bool, float | str, str]:
            cid = cell_id.upper()
            if cid in cache:
                return cache[cid]
            raw = grid.get(cid, "").strip()
            if not raw:
                res = (True, 0.0, "")
                cache[cid] = res
                return res
            if not raw.startswith("="):
                try:
                    num = float(raw)
                    res = (True, num, format_number(num, self.settings))
                except ValueError:
                    res = (True, raw, raw)
                cache[cid] = res
                return res
            if cid in visiting:
                return (False, "#CIRC!", "#CIRC!")
            visiting.add(cid)
            try:
                formula = raw[1:].strip()

                def _agg_repl(match: re.Match[str]) -> str:
                    fn, arg_body = match.group(1).upper(), match.group(2)
                    nums: list[float] = []
                    for token in [t.strip() for t in arg_body.split(",") if t.strip()]:
                        if ":" in token:
                            s_c, e_c = token.split(":", 1)
                            for ref in _expand_range(s_c.strip(), e_c.strip()):
                                ok_r, val_r, _ = _eval_cell(ref)
                                if not ok_r:
                                    raise ValueError(str(val_r))
                                if isinstance(val_r, (int, float)) and grid.get(ref, "").strip() != "":
                                    nums.append(float(val_r))
                        elif re.match(r"^[A-Za-z]+\d+$", token):
                            ok_r, val_r, _ = _eval_cell(token)
                            if not ok_r:
                                raise ValueError(str(val_r))
                            if isinstance(val_r, (int, float)):
                                nums.append(float(val_r))
                        else:
                            nums.append(float(self.parse_safe(token, use_memory=True).evalf()))
                    if fn == "SUM":
                        out = sum(nums)
                    elif fn in ("AVG", "MEAN"):
                        out = sum(nums) / len(nums) if nums else 0.0
                    elif fn == "MIN":
                        out = min(nums) if nums else 0.0
                    elif fn == "MAX":
                        out = max(nums) if nums else 0.0
                    elif fn == "COUNT":
                        out = float(len(nums))
                    else:
                        out = 0.0
                    return f"({out!r})"

                formula = re.sub(r"\b(SUM|AVG|MEAN|MIN|MAX|COUNT)\s*\(([^()]*)\)", _agg_repl, formula, flags=re.IGNORECASE)

                def _cell_repl(match: re.Match[str]) -> str:
                    ok_r, val_r, _ = _eval_cell(match.group(0).upper())
                    if not ok_r:
                        raise ValueError(str(val_r))
                    if not isinstance(val_r, (int, float)):
                        raise ValueError("#VALUE!")
                    return f"({float(val_r)!r})"

                formula = re.sub(r"\b[A-Za-z]{1,2}\d+\b", _cell_repl, formula)
                val = float(complex(self.parse_safe(formula, use_memory=True).evalf()).real)
                res = (True, val, format_number(val, self.settings))
            except Exception as exc:
                msg = str(exc) if str(exc).startswith("#") else "#ERR!"
                res = (False, msg, msg)
            finally:
                visiting.discard(cid)
            cache[cid] = res
            return res

        for cell_key in grid:
            _eval_cell(cell_key)
        return cache

    def sample_cartesian(self, expr_str: str, x_min: float, x_max: float, num_points: int = 1200) -> dict[str, Any]:
        try:
            x = sp.Symbol("x")
            expr = self.parse_safe(expr_str, extra_symbols={"x": x}, use_memory=True)
            f_num = sp.lambdify(x, expr, modules=["numpy"])
            xs = np.linspace(x_min, x_max, num_points)
            with np.errstate(all="ignore"):
                raw = f_num(xs)
                if np.isscalar(raw):
                    ys = np.full_like(xs, float(np.real(raw)), dtype=float)
                else:
                    arr = np.asarray(raw)
                    ys = np.where(np.abs(arr.imag) < 1e-7, arr.real, np.nan).astype(float) if np.iscomplexobj(arr) else arr.astype(float)
            ys[~np.isfinite(ys)] = np.nan
            y_span = max(10.0, (x_max - x_min) * 5.0)
            for j in np.where(np.abs(np.diff(ys)) > y_span * 10.0)[0]:
                ys[j] = np.nan
            return {"ok": True, "x": xs, "y": ys, "expr": expr, "func": f_num}
        except Exception as exc:
            return {"ok": False, "error": f"Graph Error: {exc}"}

    def sample_polar(self, r_expr_str: str, theta_min: float = 0.0, theta_max: float = 2.0 * math.pi, num_points: int = 1000) -> dict[str, Any]:
        try:
            theta = sp.Symbol("theta")
            expr = self.parse_safe(r_expr_str.replace("θ", "theta"), extra_symbols={"theta": theta, "t": theta, "x": theta}, use_memory=True)
            f_num = sp.lambdify(theta, expr, modules=["numpy"])
            ts = np.linspace(theta_min, theta_max, num_points)
            t_eval = np.degrees(ts) if self.settings.angle_unit == AngleUnit.DEG else (ts * (200.0 / math.pi) if self.settings.angle_unit == AngleUnit.GRAD else ts)
            with np.errstate(all="ignore"):
                r_raw = f_num(t_eval)
                rs = np.full_like(ts, float(np.real(r_raw)), dtype=float) if np.isscalar(r_raw) else np.real(np.asarray(r_raw)).astype(float)
            rs[~np.isfinite(rs)] = np.nan
            return {"ok": True, "x": rs * np.cos(ts), "y": rs * np.sin(ts), "r": rs, "theta": ts}
        except Exception as exc:
            return {"ok": False, "error": f"Polar Graph Error: {exc}"}

    def sample_parametric(self, x_expr_str: str, y_expr_str: str, t_min: float = 0.0, t_max: float = 2.0 * math.pi, num_points: int = 1000) -> dict[str, Any]:
        try:
            t = sp.Symbol("t")
            fx = sp.lambdify(t, self.parse_safe(x_expr_str, extra_symbols={"t": t}, use_memory=True), modules=["numpy"])
            fy = sp.lambdify(t, self.parse_safe(y_expr_str, extra_symbols={"t": t}, use_memory=True), modules=["numpy"])
            ts = np.linspace(t_min, t_max, num_points)
            with np.errstate(all="ignore"):
                xr, yr = fx(ts), fy(ts)
                xs = np.full_like(ts, float(np.real(xr)), dtype=float) if np.isscalar(xr) else np.real(np.asarray(xr)).astype(float)
                ys = np.full_like(ts, float(np.real(yr)), dtype=float) if np.isscalar(yr) else np.real(np.asarray(yr)).astype(float)
            xs[~np.isfinite(xs)] = np.nan
            ys[~np.isfinite(ys)] = np.nan
            return {"ok": True, "x": xs, "y": ys, "t": ts}
        except Exception as exc:
            return {"ok": False, "error": f"Parametric Graph Error: {exc}"}

    def find_graph_features(self, sampled_curves: list[dict[str, Any]], x_min: float, x_max: float) -> dict[str, list[tuple[float, float, str]]]:
        roots: list[tuple[float, float, str]] = []
        extrema: list[tuple[float, float, str]] = []
        intersections: list[tuple[float, float, str]] = []

        def _safe_eval(fn: Callable[[Any], Any], xv: float) -> float:
            try:
                v = complex(fn(xv))
                return float(v.real) if abs(v.imag) <= 1e-6 and math.isfinite(v.real) else float("nan")
            except Exception:
                return float("nan")

        def _dedup_append(lst: list[tuple[float, float, str]], pt: tuple[float, float, str], tol: float = 1e-3) -> None:
            if not any(abs(ex - pt[0]) < tol and abs(ey - pt[1]) < tol for ex, ey, _ in lst):
                lst.append(pt)

        for idx, curve in enumerate(sampled_curves):
            if not curve.get("ok") or "func" not in curve:
                continue
            xs, ys, fn = curve["x"], curve["y"], curve["func"]
            label = curve.get("label", f"f{idx + 1}")

            for i in range(len(xs) - 1):
                y0, y1 = ys[i], ys[i + 1]
                if not (math.isfinite(y0) and math.isfinite(y1)):
                    continue
                if abs(y0) < 1e-10:
                    _dedup_append(roots, (float(xs[i]), 0.0, f"{label} root"))
                elif y0 * y1 < 0:
                    try:
                        r = sp_optimize.brentq(lambda u: _safe_eval(fn, u), float(xs[i]), float(xs[i + 1]), xtol=1e-9)
                        if abs(_safe_eval(fn, r)) < 1e-4:
                            _dedup_append(roots, (float(r), 0.0, f"{label} root"))
                    except Exception:
                        pass

            for i in range(1, len(xs) - 1):
                ym, y0, yp = ys[i - 1], ys[i], ys[i + 1]
                if not (math.isfinite(ym) and math.isfinite(y0) and math.isfinite(yp)):
                    continue
                if y0 < ym and y0 < yp:
                    try:
                        opt = sp_optimize.minimize_scalar(lambda u: _safe_eval(fn, u), bounds=(float(xs[i - 1]), float(xs[i + 1])), method="bounded")
                        if opt.success and math.isfinite(opt.fun):
                            _dedup_append(extrema, (float(opt.x), float(opt.fun), f"{label} min"))
                    except Exception:
                        pass
                elif y0 > ym and y0 > yp:
                    try:
                        opt = sp_optimize.minimize_scalar(lambda u: -_safe_eval(fn, u), bounds=(float(xs[i - 1]), float(xs[i + 1])), method="bounded")
                        if opt.success and math.isfinite(opt.fun):
                            _dedup_append(extrema, (float(opt.x), float(-opt.fun), f"{label} max"))
                    except Exception:
                        pass

        for a in range(len(sampled_curves)):
            for b in range(a + 1, len(sampled_curves)):
                ca, cb = sampled_curves[a], sampled_curves[b]
                if not (ca.get("ok") and cb.get("ok") and "func" in ca and "func" in cb):
                    continue
                xs, diff_y, fa, fb = ca["x"], ca["y"] - cb["y"], ca["func"], cb["func"]
                for i in range(len(xs) - 1):
                    d0, d1 = diff_y[i], diff_y[i + 1]
                    if math.isfinite(d0) and math.isfinite(d1) and d0 * d1 <= 0:
                        try:
                            xi = sp_optimize.brentq(lambda u: _safe_eval(fa, u) - _safe_eval(fb, u), float(xs[i]), float(xs[i + 1]), xtol=1e-9)
                            yi = _safe_eval(fa, xi)
                            if math.isfinite(yi) and abs(yi - _safe_eval(fb, xi)) < 1e-3:
                                _dedup_append(intersections, (float(xi), float(yi), "Intersection"))
                        except Exception:
                            pass

        return {"roots": roots[:30], "extrema": extrema[:30], "intersections": intersections[:30]}

    @staticmethod
    def search_constants(query: str = "", category: str = "All") -> list[ScientificConstant]:
        q = query.strip().lower()
        return [
            const for const in CODATA_CONSTANTS
            if (category == "All" or const.category == category)
            and (not q or q in const.name.lower() or q in const.symbol.lower() or q in const.category.lower())
        ]

    @staticmethod
    def constant_categories() -> list[str]:
        cats: list[str] = ["All"]
        for c in CODATA_CONSTANTS:
            if c.category not in cats:
                cats.append(c.category)
        return cats