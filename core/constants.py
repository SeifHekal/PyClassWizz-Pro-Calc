"""Shared enums, calculation settings, SI/engineering prefix tables, and CODATA constants."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class AngleUnit(str, Enum):
    DEG = "DEG"
    RAD = "RAD"
    GRAD = "GRAD"


class ImagUnit(str, Enum):
    I = "i"
    J = "j"


class NumberFormat(str, Enum):
    NORM1 = "Norm1"
    NORM2 = "Norm2"
    FIX = "Fix"
    SCI = "Sci"
    ENG = "Eng"


SI_PREFIX_EXPONENTS: dict[str, int] = {
    "f": -15,
    "p": -12,
    "n": -9,
    "u": -6,
    "µ": -6,
    "μ": -6,
    "m": -3,
    "k": 3,
    "M": 6,
    "G": 9,
    "T": 12,
    "P": 15,
}

ENG_EXPONENT_SYMBOLS: dict[int, str] = {
    -24: "y",
    -21: "z",
    -18: "a",
    -15: "f",
    -12: "p",
    -9: "n",
    -6: "µ",
    -3: "m",
    0: "",
    3: "k",
    6: "M",
    9: "G",
    12: "T",
    15: "P",
    18: "E",
    21: "Z",
    24: "Y",
}

VARIABLE_NAMES: tuple[str, ...] = ("A", "B", "C", "D", "E", "F", "X", "Y", "M")
MAX_FACTORIAL_N = 10_000
MAX_EXPONENT_ABS = 10_000


@dataclass
class CalcSettings:
    angle_unit: AngleUnit = AngleUnit.DEG
    imag_unit: ImagUnit = ImagUnit.I
    number_format: NumberFormat = NumberFormat.NORM1
    precision: int = 4
    si_prefixes_enabled: bool = True


@dataclass(frozen=True)
class ScientificConstant:
    symbol: str
    name: str
    category: str
    value: float
    unit: str
    latex: str
    insert_value: str


CODATA_CONSTANTS: tuple[ScientificConstant, ...] = (
    ScientificConstant("c", "Speed of light in vacuum", "Universal", 299792458.0, "m/s", r"c_0", "299792458"),
    ScientificConstant("G", "Newtonian constant of gravitation", "Universal", 6.67430e-11, "m³/(kg·s²)", r"G", "6.67430e-11"),
    ScientificConstant("h", "Planck constant", "Universal", 6.62607015e-34, "J·s", r"h", "6.62607015e-34"),
    ScientificConstant("ħ", "Reduced Planck constant", "Universal", 1.054571817e-34, "J·s", r"\hbar", "1.054571817e-34"),
    ScientificConstant("μ0", "Vacuum magnetic permeability", "Universal", 1.25663706212e-6, "N/A²", r"\mu_0", "1.25663706212e-6"),
    ScientificConstant("ε0", "Vacuum electric permittivity", "Universal", 8.8541878128e-12, "F/m", r"\varepsilon_0", "8.8541878128e-12"),
    ScientificConstant("Z0", "Characteristic impedance of vacuum", "Universal", 376.730313668, "Ω", r"Z_0", "376.730313668"),
    ScientificConstant("ke", "Coulomb constant (1/4πε0)", "Universal", 8.9875517923e9, "N·m²/C²", r"k_e", "8.9875517923e9"),
    ScientificConstant("lP", "Planck length", "Universal", 1.616255e-35, "m", r"l_P", "1.616255e-35"),
    ScientificConstant("mP", "Planck mass", "Universal", 2.176434e-8, "kg", r"m_P", "2.176434e-8"),
    ScientificConstant("tP", "Planck time", "Universal", 5.391247e-44, "s", r"t_P", "5.391247e-44"),
    ScientificConstant("TP", "Planck temperature", "Universal", 1.416784e32, "K", r"T_P", "1.416784e32"),
    ScientificConstant("e", "Elementary charge", "Electromagnetic", 1.602176634e-19, "C", r"e", "1.602176634e-19"),
    ScientificConstant("Φ0", "Magnetic flux quantum", "Electromagnetic", 2.067833848e-15, "Wb", r"\Phi_0", "2.067833848e-15"),
    ScientificConstant("G0", "Conductance quantum", "Electromagnetic", 7.748091729e-5, "S", r"G_0", "7.748091729e-5"),
    ScientificConstant("KJ", "Josephson constant", "Electromagnetic", 483597.8484e9, "Hz/V", r"K_J", "4.835978484e14"),
    ScientificConstant("RK", "von Klitzing constant", "Electromagnetic", 25812.80745, "Ω", r"R_K", "25812.80745"),
    ScientificConstant("μB", "Bohr magneton", "Electromagnetic", 9.2740100783e-24, "J/T", r"\mu_B", "9.2740100783e-24"),
    ScientificConstant("μN", "Nuclear magneton", "Electromagnetic", 5.0507837461e-27, "J/T", r"\mu_N", "5.0507837461e-27"),
    ScientificConstant("mp", "Proton mass", "Atomic & Nuclear", 1.67262192369e-27, "kg", r"m_p", "1.67262192369e-27"),
    ScientificConstant("mn", "Neutron mass", "Atomic & Nuclear", 1.67492749804e-27, "kg", r"m_n", "1.67492749804e-27"),
    ScientificConstant("me", "Electron mass", "Atomic & Nuclear", 9.1093837015e-31, "kg", r"m_e", "9.1093837015e-31"),
    ScientificConstant("mμ", "Muon mass", "Atomic & Nuclear", 1.883531627e-28, "kg", r"m_\mu", "1.883531627e-28"),
    ScientificConstant("a0", "Bohr radius", "Atomic & Nuclear", 5.29177210903e-11, "m", r"a_0", "5.29177210903e-11"),
    ScientificConstant("α", "Fine-structure constant", "Atomic & Nuclear", 7.2973525693e-3, "1", r"\alpha", "7.2973525693e-3"),
    ScientificConstant("re", "Classical electron radius", "Atomic & Nuclear", 2.8179403262e-15, "m", r"r_e", "2.8179403262e-15"),
    ScientificConstant("λC", "Compton wavelength", "Atomic & Nuclear", 2.42631023867e-12, "m", r"\lambda_C", "2.42631023867e-12"),
    ScientificConstant("R∞", "Rydberg constant", "Atomic & Nuclear", 10973731.568160, "1/m", r"R_\infty", "10973731.568160"),
    ScientificConstant("Eh", "Hartree energy", "Atomic & Nuclear", 4.3597447222071e-18, "J", r"E_h", "4.3597447222071e-18"),
    ScientificConstant("γp", "Proton gyromagnetic ratio", "Atomic & Nuclear", 2.6752218744e8, "rad/(s·T)", r"\gamma_p", "2.6752218744e8"),
    ScientificConstant("μp", "Proton magnetic moment", "Atomic & Nuclear", 1.41060679736e-26, "J/T", r"\mu_p", "1.41060679736e-26"),
    ScientificConstant("μe", "Electron magnetic moment", "Atomic & Nuclear", -9.2847647043e-24, "J/T", r"\mu_e", "-9.2847647043e-24"),
    ScientificConstant("μn", "Neutron magnetic moment", "Atomic & Nuclear", -9.6623651e-27, "J/T", r"\mu_n", "-9.6623651e-27"),
    ScientificConstant("u", "Atomic mass constant (Da)", "Physico-Chemical", 1.66053906660e-27, "kg", r"m_u", "1.66053906660e-27"),
    ScientificConstant("NA", "Avogadro constant", "Physico-Chemical", 6.02214076e23, "1/mol", r"N_A", "6.02214076e23"),
    ScientificConstant("kB", "Boltzmann constant", "Physico-Chemical", 1.380649e-23, "J/K", r"k_B", "1.380649e-23"),
    ScientificConstant("R", "Molar gas constant", "Physico-Chemical", 8.314462618, "J/(mol·K)", r"R", "8.314462618"),
    ScientificConstant("F", "Faraday constant", "Physico-Chemical", 96485.33212, "C/mol", r"F", "96485.33212"),
    ScientificConstant("Vm", "Molar volume of ideal gas (STP)", "Physico-Chemical", 22.71095464e-3, "m³/mol", r"V_m", "0.02271095464"),
    ScientificConstant("σ", "Stefan-Boltzmann constant", "Physico-Chemical", 5.670374419e-8, "W/(m²·K⁴)", r"\sigma", "5.670374419e-8"),
    ScientificConstant("b", "Wien wavelength displacement law", "Physico-Chemical", 2.897771955e-3, "m·K", r"b", "2.897771955e-3"),
    ScientificConstant("c1", "First radiation constant", "Physico-Chemical", 3.741771852e-16, "W·m²", r"c_1", "3.741771852e-16"),
    ScientificConstant("c2", "Second radiation constant", "Physico-Chemical", 1.438776877e-2, "m·K", r"c_2", "1.438776877e-2"),
    ScientificConstant("g", "Standard acceleration of gravity", "Adopted & Astro", 9.80665, "m/s²", r"g_n", "9.80665"),
    ScientificConstant("atm", "Standard atmosphere", "Adopted & Astro", 101325.0, "Pa", r"\mathrm{atm}", "101325"),
    ScientificConstant("T0", "Celsius zero point", "Adopted & Astro", 273.15, "K", r"T_0", "273.15"),
    ScientificConstant("AU", "Astronomical unit", "Adopted & Astro", 1.495978707e11, "m", r"\mathrm{AU}", "1.495978707e11"),
    ScientificConstant("ly", "Light-year", "Adopted & Astro", 9.4607304725808e15, "m", r"\mathrm{ly}", "9.4607304725808e15"),
)
