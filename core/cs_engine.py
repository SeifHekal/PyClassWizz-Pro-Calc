"""Computer Science & Digital Logic engine for PyClassWiz Pro.

Provides:
- Fixed-width (8/16/32/64-bit) Signed Two's Complement and Unsigned Base-N Programmer Engine
- Bitwise, Arithmetic, Shift (LSL, LSR, ASR), and Circular Rotation (ROL, ROR) operations
- Interactive individual bit toggle support and simultaneous DEC/HEX/BIN/OCT readouts
- Safe recursive-descent Boolean Logic parser, Truth Table generator, and SymPy SOP/POS minimizer
- IEEE-754 Single (32-bit) & Double (64-bit) floating-point binary breakdown
- ASCII / UTF-8 <-> Hex / Binary converter
"""

from __future__ import annotations

import itertools
import math
import re
import struct
from dataclasses import dataclass
from enum import Enum
from typing import Any

import sympy as sp
from sympy.logic.boolalg import And, Equivalent, Implies, Not, Or, Xor, simplify_logic


class CSError(Exception):
    """Domain, overflow, or syntax error raised by the CS engine."""

    def __init__(self, error_type: str, message: str) -> None:
        super().__init__(message)
        self.error_type = error_type
        self.message = message


class BaseType(int, Enum):
    BIN = 2
    OCT = 8
    DEC = 10
    HEX = 16


@dataclass
class ProgrammerReadout:
    raw_unsigned: int
    display_value: int
    bit_width: int
    signed: bool
    dec_str: str
    hex_str: str
    bin_str: str
    oct_str: str
    bits_msb_to_lsb: list[int]
    overflow: bool = False
    carry: bool = False


class ProgrammerEngine:
    """Strict fixed-width integer engine (8, 16, 32, 64-bit, Signed Two's Complement / Unsigned)."""

    VALID_WIDTHS: tuple[int, ...] = (8, 16, 32, 64)

    def __init__(self, bit_width: int = 32, signed: bool = True) -> None:
        self.bit_width: int = bit_width if bit_width in self.VALID_WIDTHS else 32
        self.signed: bool = signed
        self._raw: int = 0
        self.last_overflow: bool = False
        self.last_carry: bool = False

    @property
    def mask(self) -> int:
        return (1 << self.bit_width) - 1

    @property
    def sign_bit_mask(self) -> int:
        return 1 << (self.bit_width - 1)

    @property
    def min_value(self) -> int:
        return -(1 << (self.bit_width - 1)) if self.signed else 0

    @property
    def max_value(self) -> int:
        return (1 << (self.bit_width - 1)) - 1 if self.signed else self.mask

    def set_config(self, bit_width: int | None = None, signed: bool | None = None) -> ProgrammerReadout:
        if bit_width is not None:
            if bit_width not in self.VALID_WIDTHS:
                raise CSError("Domain Error", f"Bit width must be one of {self.VALID_WIDTHS}.")
            old_val = self.as_signed_or_unsigned(self._raw)
            self.bit_width = bit_width
            self._raw = old_val & self.mask
        if signed is not None:
            self.signed = signed
        return self.readout()

    def as_signed_or_unsigned(self, raw_val: int) -> int:
        masked = raw_val & self.mask
        if self.signed and (masked & self.sign_bit_mask):
            return masked - (1 << self.bit_width)
        return masked

    def set_value(self, value: int) -> ProgrammerReadout:
        self.last_overflow = value < self.min_value or value > self.max_value
        self.last_carry = False
        self._raw = value & self.mask
        return self.readout()

    def parse_string(self, text: str, base: BaseType) -> ProgrammerReadout:
        cleaned = text.strip().replace("_", "").replace(" ", "")
        if not cleaned:
            return self.set_value(0)

        negative = cleaned.startswith("-")
        body = cleaned[1:] if negative else cleaned.lstrip("+")
        if base == BaseType.HEX and body.lower().startswith("0x"):
            body = body[2:]
        elif base == BaseType.BIN and body.lower().startswith("0b"):
            body = body[2:]
        elif base == BaseType.OCT and body.lower().startswith("0o"):
            body = body[2:]

        if not body or body[0] in "+-":
            raise CSError("Syntax Error", "Incomplete or malformed numeric literal.")

        try:
            mag = int(body, base.value)
        except ValueError:
            raise CSError("Syntax Error", f"Invalid digit for base-{base.value} ({base.name}): '{text}'.")

        val = -mag if negative else mag
        if negative and not self.signed:
            self.last_overflow = True
            self._raw = val & self.mask
            return self.readout()

        if base == BaseType.DEC or negative:
            self.last_overflow = val < self.min_value or val > self.max_value
        else:
            self.last_overflow = mag > self.mask
        self._raw = val & self.mask
        return self.readout()

    def toggle_bit(self, bit_index: int) -> ProgrammerReadout:
        if bit_index < 0 or bit_index >= self.bit_width:
            raise CSError("Domain Error", f"Bit index {bit_index} out of range [0, {self.bit_width - 1}].")
        self._raw = (self._raw ^ (1 << bit_index)) & self.mask
        self.last_overflow = False
        self.last_carry = False
        return self.readout()

    def set_bit(self, bit_index: int, bit_val: int) -> ProgrammerReadout:
        if bit_index < 0 or bit_index >= self.bit_width:
            raise CSError("Domain Error", f"Bit index {bit_index} out of range.")
        if bit_val:
            self._raw = (self._raw | (1 << bit_index)) & self.mask
        else:
            self._raw = (self._raw & ~(1 << bit_index)) & self.mask
        return self.readout()

    def clear(self) -> ProgrammerReadout:
        self._raw = 0
        self.last_overflow = False
        self.last_carry = False
        return self.readout()

    def unary_op(self, op: str, raw_a: int | None = None) -> ProgrammerReadout:
        a = (self._raw if raw_a is None else raw_a) & self.mask
        op_u = op.upper()
        self.last_overflow = False
        self.last_carry = False

        if op_u == "NOT":
            res = (~a) & self.mask
        elif op_u == "NEG":
            if self.signed and a == self.sign_bit_mask:
                self.last_overflow = True
            res = (-a) & self.mask
        elif op_u == "BSWAP":
            n_bytes = self.bit_width // 8
            raw_bytes = a.to_bytes(n_bytes, byteorder="big")
            res = int.from_bytes(raw_bytes[::-1], byteorder="big") & self.mask
        elif op_u == "REV":
            bits_s = format(a, f"0{self.bit_width}b")[::-1]
            res = int(bits_s, 2) & self.mask
        else:
            raise CSError("Syntax Error", f"Unknown unary programmer operation '{op}'.")

        self._raw = res
        return self.readout()

    def binary_op(self, op: str, a_val: int, b_val: int) -> ProgrammerReadout:
        a_raw = a_val & self.mask
        b_raw = b_val & self.mask
        a_int = self.as_signed_or_unsigned(a_raw)
        b_int = self.as_signed_or_unsigned(b_raw)
        op_u = op.upper()
        self.last_overflow = False
        self.last_carry = False

        if op_u == "AND":
            res = (a_raw & b_raw) & self.mask
        elif op_u == "OR":
            res = (a_raw | b_raw) & self.mask
        elif op_u == "XOR":
            res = (a_raw ^ b_raw) & self.mask
        elif op_u == "XNOR":
            res = (~(a_raw ^ b_raw)) & self.mask
        elif op_u == "NAND":
            res = (~(a_raw & b_raw)) & self.mask
        elif op_u == "NOR":
            res = (~(a_raw | b_raw)) & self.mask
        elif op_u in ("<<", "LSL", "SHL"):
            shift = b_int
            if shift < 0:
                raise CSError("Domain Error", "Shift count cannot be negative.")
            if shift >= self.bit_width:
                res = 0
                self.last_carry = bool(shift == self.bit_width and (a_raw & 1))
            else:
                self.last_carry = bool((a_raw << shift) & (1 << self.bit_width))
                res = (a_raw << shift) & self.mask
        elif op_u in (">>>", "LSR"):
            shift = b_int
            if shift < 0:
                raise CSError("Domain Error", "Shift count cannot be negative.")
            res = 0 if shift >= self.bit_width else (a_raw >> shift) & self.mask
        elif op_u in (">>", "ASR", "SHR"):
            shift = b_int
            if shift < 0:
                raise CSError("Domain Error", "Shift count cannot be negative.")
            if self.signed:
                if shift >= self.bit_width:
                    res = self.mask if (a_raw & self.sign_bit_mask) else 0
                else:
                    res = (a_int >> shift) & self.mask
            else:
                res = 0 if shift >= self.bit_width else (a_raw >> shift) & self.mask
        elif op_u == "ROL":
            k = b_int % self.bit_width
            res = (((a_raw << k) | (a_raw >> (self.bit_width - k))) & self.mask) if k else a_raw
        elif op_u == "ROR":
            k = b_int % self.bit_width
            res = (((a_raw >> k) | (a_raw << (self.bit_width - k))) & self.mask) if k else a_raw
        elif op_u in ("+", "ADD"):
            full = a_int + b_int
            self.last_carry = (a_raw + b_raw) > self.mask
            self.last_overflow = full < self.min_value or full > self.max_value
            res = full & self.mask
        elif op_u in ("-", "SUB"):
            full = a_int - b_int
            self.last_carry = a_raw < b_raw
            self.last_overflow = full < self.min_value or full > self.max_value
            res = full & self.mask
        elif op_u in ("*", "MUL"):
            full = a_int * b_int
            self.last_overflow = full < self.min_value or full > self.max_value
            res = full & self.mask
        elif op_u in ("/", "DIV"):
            if b_int == 0:
                raise CSError("Math Error", "Division by zero.")
            quot = abs(a_int) // abs(b_int)
            if (a_int < 0) ^ (b_int < 0):
                quot = -quot
            self.last_overflow = quot < self.min_value or quot > self.max_value
            res = quot & self.mask
        elif op_u in ("%", "MOD"):
            if b_int == 0:
                raise CSError("Math Error", "Modulo by zero.")
            quot = abs(a_int) // abs(b_int)
            if (a_int < 0) ^ (b_int < 0):
                quot = -quot
            rem = a_int - quot * b_int
            res = rem & self.mask
        else:
            raise CSError("Syntax Error", f"Unsupported operation '{op}'.")

        self._raw = res
        return self.readout()

    def readout(self) -> ProgrammerReadout:
        val = self.as_signed_or_unsigned(self._raw)
        hex_digits = self.bit_width // 4
        hex_raw = format(self._raw, f"0{hex_digits}X")
        hex_grouped = " ".join(hex_raw[i : i + 4] for i in range(0, len(hex_raw), 4))

        bin_raw = format(self._raw, f"0{self.bit_width}b")
        bin_grouped = " ".join(bin_raw[i : i + 4] for i in range(0, len(bin_raw), 4))

        oct_raw = format(self._raw, "o")
        pad_len = (-len(oct_raw)) % 3
        oct_padded = ("0" * pad_len) + oct_raw
        oct_grouped = " ".join(oct_padded[i : i + 3] for i in range(0, len(oct_padded), 3)).lstrip("0") or "0"

        bits = [int(ch) for ch in bin_raw]
        return ProgrammerReadout(
            raw_unsigned=self._raw,
            display_value=val,
            bit_width=self.bit_width,
            signed=self.signed,
            dec_str=f"{val:,}",
            hex_str=hex_grouped,
            bin_str=bin_grouped,
            oct_str=oct_grouped,
            bits_msb_to_lsb=bits,
            overflow=self.last_overflow,
            carry=self.last_carry,
        )


@dataclass
class BooleanAnalysisResult:
    ok: bool
    variables: list[str]
    truth_table: list[dict[str, int]]
    minterms: list[int]
    maxterms: list[int]
    sop_text: str
    sop_latex: str
    pos_text: str
    pos_latex: str
    is_tautology: bool = False
    is_contradiction: bool = False
    error: str = ""


class _BooleanParser:
    """Safe recursive-descent parser converting boolean logic text directly into SymPy Boolean AST."""

    TOKEN_SPEC = [
        ("SKIP", r"[ \t\r\n]+"),
        ("LPAREN", r"\("),
        ("RPAREN", r"\)"),
        ("EQUIV", r"<->|<=>|↔"),
        ("IMPLIES", r"->|=>|→"),
        ("POST_NOT", r"'"),
        ("OP_SYM", r"[&*·∧|+∨^⊕~!¬]"),
        ("WORD", r"[A-Za-z_][A-Za-z0-9_]*"),
        ("CONST", r"\d+"),
    ]
    TOKEN_RE = re.compile("|".join(f"(?P<{name}>{pattern})" for name, pattern in TOKEN_SPEC))
    KEYWORD_OPS = {"AND", "OR", "NOT", "XOR", "NAND", "NOR", "XNOR", "TRUE", "FALSE"}

    def __init__(self, expr_str: str) -> None:
        self.tokens: list[tuple[str, str]] = []
        pos = 0
        for m in self.TOKEN_RE.finditer(expr_str):
            if m.start() != pos:
                raise CSError("Syntax Error", f"Unexpected character '{expr_str[pos]}' in boolean expression.")
            pos = m.end()
            kind = m.lastgroup or ""
            val = m.group()
            if kind == "SKIP":
                continue
            if kind == "WORD":
                up = val.upper()
                if up in self.KEYWORD_OPS:
                    self.tokens.append((up, up))
                else:
                    self.tokens.append(("VAR", val))
            elif kind == "OP_SYM":
                sym_map = {
                    "&": "AND", "*": "AND", "·": "AND", "∧": "AND",
                    "|": "OR", "+": "OR", "∨": "OR",
                    "^": "XOR", "⊕": "XOR",
                    "~": "NOT", "!": "NOT", "¬": "NOT",
                }
                self.tokens.append((sym_map[val], val))
            elif kind == "CONST":
                if val not in ("0", "1"):
                    raise CSError("Syntax Error", f"Invalid boolean literal '{val}' (expected 0 or 1).")
                self.tokens.append((kind, val))
            else:
                self.tokens.append((kind, val))
        if pos != len(expr_str):
            raise CSError("Syntax Error", f"Unexpected trailing character '{expr_str[pos]}'.")
        self.tokens.append(("EOF", ""))
        self.idx = 0

    def peek(self) -> tuple[str, str]:
        return self.tokens[self.idx]

    def consume(self, expected: str | None = None) -> tuple[str, str]:
        tok = self.tokens[self.idx]
        if expected and tok[0] != expected:
            raise CSError("Syntax Error", f"Expected {expected}, got '{tok[1] or 'end of input'}'.")
        self.idx += 1
        return tok

    def parse(self) -> sp.logic.boolalg.Boolean:
        if self.peek()[0] == "EOF":
            raise CSError("Syntax Error", "Empty boolean expression.")
        node = self._parse_equiv()
        if self.peek()[0] != "EOF":
            raise CSError("Syntax Error", f"Unexpected token '{self.peek()[1]}'.")
        return node

    def _parse_equiv(self) -> Any:
        left = self._parse_implies()
        while self.peek()[0] in ("EQUIV", "XNOR"):
            self.consume()
            right = self._parse_implies()
            left = Equivalent(left, right)
        return left

    def _parse_implies(self) -> Any:
        left = self._parse_or()
        if self.peek()[0] == "IMPLIES":
            self.consume()
            right = self._parse_implies()
            return Implies(left, right)
        return left

    def _parse_or(self) -> Any:
        left = self._parse_xor()
        while self.peek()[0] in ("OR", "NOR"):
            op = self.consume()[0]
            right = self._parse_xor()
            left = Or(left, right) if op == "OR" else Not(Or(left, right))
        return left

    def _parse_xor(self) -> Any:
        left = self._parse_and()
        while self.peek()[0] == "XOR":
            self.consume()
            right = self._parse_and()
            left = Xor(left, right)
        return left

    def _parse_and(self) -> Any:
        left = self._parse_unary()
        while self.peek()[0] in ("AND", "NAND", "VAR", "LPAREN", "CONST", "TRUE", "FALSE", "NOT"):
            if self.peek()[0] in ("AND", "NAND"):
                op = self.consume()[0]
                right = self._parse_unary()
                left = And(left, right) if op == "AND" else Not(And(left, right))
            else:
                right = self._parse_unary()
                left = And(left, right)
        return left

    def _parse_unary(self) -> Any:
        if self.peek()[0] == "NOT":
            self.consume()
            return Not(self._parse_unary())
        node = self._parse_atom()
        while self.peek()[0] == "POST_NOT":
            self.consume()
            node = Not(node)
        return node

    def _parse_atom(self) -> Any:
        kind, val = self.peek()
        if kind == "LPAREN":
            self.consume("LPAREN")
            inner = self._parse_equiv()
            self.consume("RPAREN")
            return inner
        if kind == "VAR":
            self.consume()
            return sp.Symbol(val)
        if kind == "CONST":
            self.consume()
            return sp.true if val == "1" else sp.false
        if kind == "TRUE":
            self.consume()
            return sp.true
        if kind == "FALSE":
            self.consume()
            return sp.false
        raise CSError("Syntax Error", f"Unexpected token '{val or 'end of input'}'.")


class BooleanLogicEngine:
    """Boolean algebra evaluator, truth table builder, and SOP/POS minimizer via sympy.logic."""

    MAX_VARIABLES = 8

    def analyze(self, expr_str: str) -> BooleanAnalysisResult:
        try:
            ast_expr = _BooleanParser(expr_str).parse()
            syms = sorted(ast_expr.free_symbols, key=lambda s: s.name)
            if len(syms) > self.MAX_VARIABLES:
                raise CSError(
                    "Domain Error",
                    f"Too many variables ({len(syms)}). Truth tables support up to {self.MAX_VARIABLES} variables.",
                )

            var_names = [s.name for s in syms]
            if "OUT" in var_names:
                raise CSError("Syntax Error", "'OUT' is a reserved output column name.")
            rows: list[dict[str, int]] = []
            minterms: list[int] = []
            maxterms: list[int] = []

            if not syms:
                out_val = 1 if bool(ast_expr) else 0
                rows.append({"OUT": out_val})
                (minterms if out_val else maxterms).append(0)
                const_txt = "1" if out_val else "0"
                return BooleanAnalysisResult(
                    ok=True, variables=[], truth_table=rows, minterms=minterms, maxterms=maxterms,
                    sop_text=const_txt, sop_latex=const_txt, pos_text=const_txt, pos_latex=const_txt,
                    is_tautology=bool(out_val), is_contradiction=not bool(out_val),
                )

            for idx, combo in enumerate(itertools.product([0, 1], repeat=len(syms))):
                subs_map = {sym: (sp.true if bit else sp.false) for sym, bit in zip(syms, combo)}
                res_bool = bool(ast_expr.subs(subs_map))
                row = {name: bit for name, bit in zip(var_names, combo)}
                row["OUT"] = 1 if res_bool else 0
                rows.append(row)
                if res_bool:
                    minterms.append(idx)
                else:
                    maxterms.append(idx)

            sop_expr = simplify_logic(ast_expr, form="dnf", force=True)
            pos_expr = simplify_logic(ast_expr, form="cnf", force=True)

            return BooleanAnalysisResult(
                ok=True,
                variables=var_names,
                truth_table=rows,
                minterms=minterms,
                maxterms=maxterms,
                sop_text=self._format_boolean_text(sop_expr),
                sop_latex=self._format_boolean_latex(sop_expr),
                pos_text=self._format_boolean_text(pos_expr),
                pos_latex=self._format_boolean_latex(pos_expr),
                is_tautology=(len(maxterms) == 0),
                is_contradiction=(len(minterms) == 0),
            )
        except CSError as exc:
            return BooleanAnalysisResult(
                ok=False, variables=[], truth_table=[], minterms=[], maxterms=[],
                sop_text="", sop_latex="", pos_text="", pos_latex="", error=f"{exc.error_type}: {exc.message}",
            )
        except Exception as exc:
            return BooleanAnalysisResult(
                ok=False, variables=[], truth_table=[], minterms=[], maxterms=[],
                sop_text="", sop_latex="", pos_text="", pos_latex="", error=f"Logic Error: {exc}",
            )

    def _format_boolean_text(self, expr: Any) -> str:
        if expr is sp.true or expr is True:
            return "1"
        if expr is sp.false or expr is False:
            return "0"
        if isinstance(expr, sp.Symbol):
            return expr.name
        if isinstance(expr, Not):
            inner = expr.args[0]
            if isinstance(inner, sp.Symbol):
                return f"{inner.name}'"
            return f"({self._format_boolean_text(inner)})'"
        if isinstance(expr, And):
            parts = []
            for a in expr.args:
                s = self._format_boolean_text(a)
                parts.append(f"({s})" if isinstance(a, Or) else s)
            return " · ".join(parts)
        if isinstance(expr, Or):
            return " + ".join(self._format_boolean_text(a) for a in expr.args)
        return str(expr)

    def _format_boolean_latex(self, expr: Any) -> str:
        if expr is sp.true or expr is True:
            return "1"
        if expr is sp.false or expr is False:
            return "0"
        if isinstance(expr, sp.Symbol):
            return expr.name
        if isinstance(expr, Not):
            return rf"\overline{{{self._format_boolean_latex(expr.args[0])}}}"
        if isinstance(expr, And):
            parts = []
            for a in expr.args:
                s = self._format_boolean_latex(a)
                parts.append(rf"\left({s}\right)" if isinstance(a, Or) else s)
            return r" \cdot ".join(parts)
        if isinstance(expr, Or):
            return " + ".join(self._format_boolean_latex(a) for a in expr.args)
        return sp.latex(expr)


@dataclass
class IEEE754Breakdown:
    ok: bool
    precision_bits: int
    value: float
    sign_bit: str
    exponent_bits: str
    mantissa_bits: str
    biased_exponent: int
    unbiased_exponent: int
    bias: int
    hex_str: str
    bin_grouped: str
    classification: str
    formula_str: str
    error: str = ""


class IEEE754Converter:
    """IEEE-754 Single (32-bit) and Double (64-bit) float <-> binary/hex inspector."""

    @staticmethod
    def from_float(value: float, double: bool = False) -> IEEE754Breakdown:
        if double:
            packed = struct.pack(">d", float(value))
            bits_int = struct.unpack(">Q", packed)[0]
            return IEEE754Converter._decode_bits(bits_int, double=True)
        try:
            packed = struct.pack(">f", float(value))
        except OverflowError:
            packed = struct.pack(">f", math.copysign(float("inf"), value))
        bits_int = struct.unpack(">I", packed)[0]
        return IEEE754Converter._decode_bits(bits_int, double=False)

    @staticmethod
    def from_hex(hex_text: str, double: bool = False) -> IEEE754Breakdown:
        cleaned = hex_text.strip().replace(" ", "").replace("_", "")
        if cleaned.lower().startswith("0x"):
            cleaned = cleaned[2:]
        expected_hex = 16 if double else 8
        try:
            bits_int = int(cleaned, 16)
        except ValueError:
            return IEEE754Breakdown(
                ok=False, precision_bits=64 if double else 32, value=0.0,
                sign_bit="", exponent_bits="", mantissa_bits="", biased_exponent=0,
                unbiased_exponent=0, bias=1023 if double else 127, hex_str="",
                bin_grouped="", classification="Error", formula_str="",
                error=f"Invalid hex string (expected up to {expected_hex} hex digits).",
            )
        mask = (1 << (64 if double else 32)) - 1
        if bits_int < 0 or bits_int > mask:
            return IEEE754Breakdown(
                ok=False, precision_bits=64 if double else 32, value=0.0,
                sign_bit="", exponent_bits="", mantissa_bits="", biased_exponent=0,
                unbiased_exponent=0, bias=1023 if double else 127, hex_str="",
                bin_grouped="", classification="Error", formula_str="",
                error=f"Hex value exceeds {64 if double else 32}-bit range.",
            )
        return IEEE754Converter._decode_bits(bits_int, double=double)

    @staticmethod
    def from_binary(bin_text: str, double: bool = False) -> IEEE754Breakdown:
        cleaned = bin_text.strip().replace(" ", "").replace("_", "")
        width = 64 if double else 32
        if len(cleaned) != width or any(c not in "01" for c in cleaned):
            return IEEE754Breakdown(
                ok=False, precision_bits=width, value=0.0, sign_bit="", exponent_bits="",
                mantissa_bits="", biased_exponent=0, unbiased_exponent=0,
                bias=1023 if double else 127, hex_str="", bin_grouped="",
                classification="Error", formula_str="",
                error=f"Binary string must be exactly {width} bits of 0/1.",
            )
        return IEEE754Converter._decode_bits(int(cleaned, 2), double=double)

    @staticmethod
    def _decode_bits(bits_int: int, double: bool) -> IEEE754Breakdown:
        if double:
            width, exp_len, frac_len, bias = 64, 11, 52, 1023
            val = struct.unpack(">d", struct.pack(">Q", bits_int))[0]
            hex_str = f"0x{bits_int:016X}"
        else:
            width, exp_len, frac_len, bias = 32, 8, 23, 127
            val = struct.unpack(">f", struct.pack(">I", bits_int))[0]
            hex_str = f"0x{bits_int:08X}"

        bin_full = format(bits_int, f"0{width}b")
        sign_bit = bin_full[0]
        exp_bits = bin_full[1 : 1 + exp_len]
        frac_bits = bin_full[1 + exp_len :]

        biased_exp = int(exp_bits, 2)
        frac_int = int(frac_bits, 2)
        exp_max = (1 << exp_len) - 1
        sign_str = "-" if sign_bit == "1" else "+"

        if biased_exp == exp_max:
            unbiased_exp = biased_exp - bias
            if frac_int == 0:
                classification = f"{sign_str}Infinity"
                formula = f"{sign_str}∞"
            else:
                quiet_bit = frac_bits[0] == "1"
                classification = "Quiet NaN (qNaN)" if quiet_bit else "Signaling NaN (sNaN)"
                formula = "NaN"
        elif biased_exp == 0:
            unbiased_exp = 1 - bias
            if frac_int == 0:
                classification = f"{sign_str}Zero"
                formula = f"(-1)^{sign_bit} × 0.0"
            else:
                mant_val = frac_int / (1 << frac_len)
                classification = "Subnormal (Denormalized)"
                formula = f"(-1)^{sign_bit} × (0 + {mant_val:.12g}) × 2^({unbiased_exp})"
        else:
            unbiased_exp = biased_exp - bias
            mant_val = 1.0 + frac_int / (1 << frac_len)
            classification = "Normal"
            formula = f"(-1)^{sign_bit} × {mant_val:.12g} × 2^({unbiased_exp})"

        bin_grouped = " ".join(bin_full[i : i + 4] for i in range(0, width, 4))
        return IEEE754Breakdown(
            ok=True, precision_bits=width, value=float(val), sign_bit=sign_bit,
            exponent_bits=exp_bits, mantissa_bits=frac_bits, biased_exponent=biased_exp,
            unbiased_exponent=unbiased_exp, bias=bias, hex_str=hex_str,
            bin_grouped=bin_grouped, classification=classification, formula_str=formula,
        )


class TextEncodingConverter:
    """Convert between ASCII / UTF-8 text, Hex bytes, Binary bytes, and code points."""

    @staticmethod
    def encode_text(text: str) -> dict[str, Any]:
        raw = text.encode("utf-8")
        hex_bytes = " ".join(f"{b:02X}" for b in raw)
        bin_bytes = " ".join(f"{b:08b}" for b in raw)
        dec_bytes = " ".join(str(b) for b in raw)
        chars_info: list[dict[str, str]] = []
        for ch in text:
            ch_bytes = ch.encode("utf-8")
            cp = ord(ch)
            chars_info.append(
                {
                    "char": repr(ch)[1:-1] if cp < 32 or cp == 127 else ch,
                    "codepoint": f"U+{cp:04X}",
                    "dec": str(cp),
                    "utf8_hex": " ".join(f"{b:02X}" for b in ch_bytes),
                    "utf8_bin": " ".join(f"{b:08b}" for b in ch_bytes),
                    "ascii": "Yes" if cp < 128 else "No (UTF-8)",
                }
            )
        return {
            "ok": True, "byte_count": len(raw), "char_count": len(text),
            "hex": hex_bytes, "binary": bin_bytes, "decimal": dec_bytes, "chars": chars_info,
        }

    @staticmethod
    def decode_hex(hex_str: str) -> dict[str, Any]:
        cleaned = re.sub(r"[\s,_-]+", "", hex_str.replace("0x", "").replace("0X", ""))
        if not cleaned:
            return {"ok": True, "text": "", "hex": "", "binary": "", "byte_count": 0}
        if len(cleaned) % 2 != 0 or any(c not in "0123456789abcdefABCDEF" for c in cleaned):
            return {"ok": False, "error": "Syntax Error: Provide an even number of valid hexadecimal digits."}
        try:
            raw = bytes.fromhex(cleaned)
            decoded = raw.decode("utf-8")
            return {
                "ok": True, "text": decoded,
                "hex": " ".join(f"{b:02X}" for b in raw),
                "binary": " ".join(f"{b:08b}" for b in raw),
                "byte_count": len(raw),
            }
        except UnicodeDecodeError as exc:
            return {"ok": False, "error": f"Encoding Error: Invalid UTF-8 byte sequence ({exc})."}

    @staticmethod
    def decode_binary(bin_str: str) -> dict[str, Any]:
        cleaned = re.sub(r"[\s,_-]+", "", bin_str)
        if not cleaned:
            return {"ok": True, "text": "", "hex": "", "binary": "", "byte_count": 0}
        if len(cleaned) % 8 != 0 or any(c not in "01" for c in cleaned):
            return {"ok": False, "error": "Syntax Error: Binary input must be a multiple of 8 bits (0/1)."}
        try:
            raw = bytes(int(cleaned[i : i + 8], 2) for i in range(0, len(cleaned), 8))
            decoded = raw.decode("utf-8")
            return {
                "ok": True, "text": decoded,
                "hex": " ".join(f"{b:02X}" for b in raw),
                "binary": " ".join(f"{b:08b}" for b in raw),
                "byte_count": len(raw),
            }
        except UnicodeDecodeError as exc:
            return {"ok": False, "error": f"Encoding Error: Invalid UTF-8 bit sequence ({exc})."}


class CSEngine:
    """Facade grouping Programmer Base-N, Boolean Logic, IEEE-754, and Text Encoding engines."""

    def __init__(self) -> None:
        self.programmer = ProgrammerEngine(bit_width=32, signed=True)
        self.boolean_logic = BooleanLogicEngine()
        self.ieee754 = IEEE754Converter()
        self.text_encoding = TextEncodingConverter()