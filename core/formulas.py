"""Curated reference & interactive evaluation catalog of common math, calculus,
geometry, trigonometry, physics, electrical, and statistics formulas.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FormulaVar:
    symbol: str
    label: str
    default: str = "1"


@dataclass(frozen=True)
class FormulaEntry:
    category: str
    name: str
    latex: str
    notes: str
    expr_template: str = ""
    variables: tuple[FormulaVar, ...] = ()


FORMULA_CATEGORIES: tuple[str, ...] = (
    "Geometry",
    "Trigonometry",
    "Algebra & Series",
    "Calculus",
    "Physics & Electrical",
    "Probability & Stats",
)

FORMULAS: tuple[FormulaEntry, ...] = (
    # ==================== GEOMETRY ====================
    FormulaEntry(
        category="Geometry",
        name="Circle Area",
        latex=r"A = \pi r^2",
        notes="Area of a circle with radius r.",
        expr_template="pi * (r)^2",
        variables=(FormulaVar("r", "Radius (r)", "5"),),
    ),
    FormulaEntry(
        category="Geometry",
        name="Circle Circumference",
        latex=r"C = 2\pi r",
        notes="Perimeter of a circle with radius r.",
        expr_template="2 * pi * (r)",
        variables=(FormulaVar("r", "Radius (r)", "5"),),
    ),
    FormulaEntry(
        category="Geometry",
        name="Circular Sector Area",
        latex=r"A = \frac{1}{2} r^2 \theta",
        notes="Area of a circular sector (θ in radians).",
        expr_template="0.5 * (r)^2 * (theta)",
        variables=(
            FormulaVar("r", "Radius (r)", "5"),
            FormulaVar("theta", "Angle θ (rad)", "pi/3"),
        ),
    ),
    FormulaEntry(
        category="Geometry",
        name="Triangle Area (Base & Height)",
        latex=r"A = \frac{1}{2} b h",
        notes="Area of a triangle with base b and height h.",
        expr_template="0.5 * (b) * (h)",
        variables=(
            FormulaVar("b", "Base (b)", "10"),
            FormulaVar("h", "Height (h)", "6"),
        ),
    ),
    FormulaEntry(
        category="Geometry",
        name="Heron's Formula (Triangle Area)",
        latex=r"A = \sqrt{s(s-a)(s-b)(s-c)},\quad s = \frac{a+b+c}{2}",
        notes="Area of a triangle given side lengths a, b, c.",
        expr_template="sqrt(((a+b+c)/2) * ((a+b+c)/2 - a) * ((a+b+c)/2 - b) * ((a+b+c)/2 - c))",
        variables=(
            FormulaVar("a", "Side a", "3"),
            FormulaVar("b", "Side b", "4"),
            FormulaVar("c", "Side c", "5"),
        ),
    ),
    FormulaEntry(
        category="Geometry",
        name="Pythagorean Theorem",
        latex=r"c = \sqrt{a^2 + b^2}",
        notes="Hypotenuse c of a right triangle with legs a and b.",
        expr_template="sqrt((a)^2 + (b)^2)",
        variables=(
            FormulaVar("a", "Leg a", "3"),
            FormulaVar("b", "Leg b", "4"),
        ),
    ),
    FormulaEntry(
        category="Geometry",
        name="Trapezoid Area",
        latex=r"A = \frac{a + b}{2}\, h",
        notes="Area of a trapezoid with parallel bases a, b and height h.",
        expr_template="((a) + (b)) / 2 * (h)",
        variables=(
            FormulaVar("a", "Base a", "6"),
            FormulaVar("b", "Base b", "10"),
            FormulaVar("h", "Height h", "4"),
        ),
    ),
    FormulaEntry(
        category="Geometry",
        name="Ellipse Area",
        latex=r"A = \pi a b",
        notes="Area of an ellipse with semi-major axis a and semi-minor axis b.",
        expr_template="pi * (a) * (b)",
        variables=(
            FormulaVar("a", "Semi-major axis (a)", "5"),
            FormulaVar("b", "Semi-minor axis (b)", "3"),
        ),
    ),
    FormulaEntry(
        category="Geometry",
        name="Sphere Volume",
        latex=r"V = \frac{4}{3} \pi r^3",
        notes="Volume of a sphere of radius r.",
        expr_template="(4/3) * pi * (r)^3",
        variables=(FormulaVar("r", "Radius (r)", "3"),),
    ),
    FormulaEntry(
        category="Geometry",
        name="Sphere Surface Area",
        latex=r"S = 4 \pi r^2",
        notes="Total surface area of a sphere of radius r.",
        expr_template="4 * pi * (r)^2",
        variables=(FormulaVar("r", "Radius (r)", "3"),),
    ),
    FormulaEntry(
        category="Geometry",
        name="Cylinder Volume",
        latex=r"V = \pi r^2 h",
        notes="Volume of a right circular cylinder.",
        expr_template="pi * (r)^2 * (h)",
        variables=(
            FormulaVar("r", "Radius (r)", "3"),
            FormulaVar("h", "Height (h)", "10"),
        ),
    ),
    FormulaEntry(
        category="Geometry",
        name="Cylinder Surface Area",
        latex=r"S = 2\pi r(r + h)",
        notes="Total surface area (top, bottom, and lateral) of a cylinder.",
        expr_template="2 * pi * (r) * ((r) + (h))",
        variables=(
            FormulaVar("r", "Radius (r)", "3"),
            FormulaVar("h", "Height (h)", "10"),
        ),
    ),
    FormulaEntry(
        category="Geometry",
        name="Cone Volume",
        latex=r"V = \frac{1}{3} \pi r^2 h",
        notes="Volume of a right circular cone.",
        expr_template="(1/3) * pi * (r)^2 * (h)",
        variables=(
            FormulaVar("r", "Radius (r)", "3"),
            FormulaVar("h", "Height (h)", "9"),
        ),
    ),
    FormulaEntry(
        category="Geometry",
        name="Distance Between Two Points (2D)",
        latex=r"d = \sqrt{(x_2 - x_1)^2 + (y_2 - y_1)^2}",
        notes="Euclidean distance between (x₁, y₁) and (x₂, y₂).",
        expr_template="sqrt((x2 - x1)^2 + (y2 - y1)^2)",
        variables=(
            FormulaVar("x1", "x₁", "1"),
            FormulaVar("y1", "y₁", "2"),
            FormulaVar("x2", "x₂", "4"),
            FormulaVar("y2", "y₂", "6"),
        ),
    ),
    # ==================== TRIGONOMETRY ====================
    FormulaEntry(
        category="Trigonometry",
        name="Pythagorean Identity",
        latex=r"\sin^2\theta + \cos^2\theta = 1",
        notes="Fundamental trigonometric identity valid for all real and complex angles.",
        expr_template="sin(theta)^2 + cos(theta)^2",
        variables=(FormulaVar("theta", "Angle θ", "30"),),
    ),
    FormulaEntry(
        category="Trigonometry",
        name="Law of Cosines",
        latex=r"c = \sqrt{a^2 + b^2 - 2ab\cos C}",
        notes="Finds side c opposite angle C (uses active DEG/RAD/GRAD setting).",
        expr_template="sqrt((a)^2 + (b)^2 - 2*(a)*(b)*cos(C))",
        variables=(
            FormulaVar("a", "Side a", "5"),
            FormulaVar("b", "Side b", "7"),
            FormulaVar("C", "Included angle C", "60"),
        ),
    ),
    FormulaEntry(
        category="Trigonometry",
        name="Law of Sines",
        latex=r"a = b \cdot \frac{\sin A}{\sin B}",
        notes="Relates sides and opposite angles in any triangle.",
        expr_template="(b) * sin(A) / sin(B)",
        variables=(
            FormulaVar("b", "Known side b", "10"),
            FormulaVar("A", "Angle A", "45"),
            FormulaVar("B", "Angle B", "30"),
        ),
    ),
    FormulaEntry(
        category="Trigonometry",
        name="Double-Angle Sine",
        latex=r"\sin(2\theta) = 2\sin\theta\cos\theta",
        notes="Computes sin(2θ) from θ.",
        expr_template="2 * sin(theta) * cos(theta)",
        variables=(FormulaVar("theta", "Angle θ", "15"),),
    ),
    FormulaEntry(
        category="Trigonometry",
        name="Double-Angle Cosine",
        latex=r"\cos(2\theta) = \cos^2\theta - \sin^2\theta",
        notes="Equivalent to 2cos²θ − 1 and 1 − 2sin²θ.",
        expr_template="cos(theta)^2 - sin(theta)^2",
        variables=(FormulaVar("theta", "Angle θ", "30"),),
    ),
    FormulaEntry(
        category="Trigonometry",
        name="Angle-Sum Sine",
        latex=r"\sin(\alpha + \beta) = \sin\alpha\cos\beta + \cos\alpha\sin\beta",
        notes="Sine of the sum of two angles α and β.",
        expr_template="sin(alpha)*cos(beta) + cos(alpha)*sin(beta)",
        variables=(
            FormulaVar("alpha", "Angle α", "30"),
            FormulaVar("beta", "Angle β", "45"),
        ),
    ),
    FormulaEntry(
        category="Trigonometry",
        name="Angle-Sum Cosine",
        latex=r"\cos(\alpha + \beta) = \cos\alpha\cos\beta - \sin\alpha\sin\beta",
        notes="Cosine of the sum of two angles α and β.",
        expr_template="cos(alpha)*cos(beta) - sin(alpha)*sin(beta)",
        variables=(
            FormulaVar("alpha", "Angle α", "30"),
            FormulaVar("beta", "Angle β", "60"),
        ),
    ),
    FormulaEntry(
        category="Trigonometry",
        name="Half-Angle Sine",
        latex=r"\sin\left(\frac{\theta}{2}\right) = \pm\sqrt{\frac{1 - \cos\theta}{2}}",
        notes="Positive branch for θ/2 in quadrants I or II.",
        expr_template="sqrt((1 - cos(theta)) / 2)",
        variables=(FormulaVar("theta", "Angle θ", "60"),),
    ),
    FormulaEntry(
        category="Trigonometry",
        name="Arc Length",
        latex=r"s = r \theta",
        notes="Arc length s for radius r and central angle θ in radians.",
        expr_template="(r) * (theta)",
        variables=(
            FormulaVar("r", "Radius (r)", "4"),
            FormulaVar("theta", "Angle θ (rad)", "pi/2"),
        ),
    ),
    # ==================== ALGEBRA & SERIES ====================
    FormulaEntry(
        category="Algebra & Series",
        name="Quadratic Formula (+ Root)",
        latex=r"x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}",
        notes="Evaluates the + root of ax² + bx + c = 0.",
        expr_template="(-(b) + sqrt((b)^2 - 4*(a)*(c))) / (2*(a))",
        variables=(
            FormulaVar("a", "Coefficient a", "1"),
            FormulaVar("b", "Coefficient b", "-5"),
            FormulaVar("c", "Coefficient c", "6"),
        ),
    ),
    FormulaEntry(
        category="Algebra & Series",
        name="Quadratic Discriminant",
        latex=r"\Delta = b^2 - 4ac",
        notes="Δ > 0: two real roots; Δ = 0: one repeated root; Δ < 0: complex conjugate roots.",
        expr_template="(b)^2 - 4*(a)*(c)",
        variables=(
            FormulaVar("a", "Coefficient a", "1"),
            FormulaVar("b", "Coefficient b", "-5"),
            FormulaVar("c", "Coefficient c", "6"),
        ),
    ),
    FormulaEntry(
        category="Algebra & Series",
        name="Logarithm Change of Base",
        latex=r"\log_b(x) = \frac{\ln x}{\ln b}",
        notes="Computes logarithm of x with arbitrary positive base b ≠ 1.",
        expr_template="ln(x) / ln(b)",
        variables=(
            FormulaVar("b", "Base (b)", "2"),
            FormulaVar("x", "Value (x)", "32"),
        ),
    ),
    FormulaEntry(
        category="Algebra & Series",
        name="Arithmetic Series Sum",
        latex=r"S_n = \frac{n}{2}\left(2a_1 + (n-1)d\right)",
        notes="Sum of the first n terms with first term a₁ and common difference d.",
        expr_template="((n)/2) * (2*(a1) + ((n) - 1)*(d))",
        variables=(
            FormulaVar("n", "Terms (n)", "10"),
            FormulaVar("a1", "First term (a₁)", "1"),
            FormulaVar("d", "Difference (d)", "2"),
        ),
    ),
    FormulaEntry(
        category="Algebra & Series",
        name="Geometric Series Sum",
        latex=r"S_n = a_1 \frac{1 - r^n}{1 - r}\quad (r \neq 1)",
        notes="Sum of the first n terms with first term a₁ and common ratio r.",
        expr_template="(a1) * (1 - (r)^(n)) / (1 - (r))",
        variables=(
            FormulaVar("a1", "First term (a₁)", "1"),
            FormulaVar("r", "Common ratio (r)", "0.5"),
            FormulaVar("n", "Terms (n)", "5"),
        ),
    ),
    FormulaEntry(
        category="Algebra & Series",
        name="Compound Interest",
        latex=r"A = P\left(1 + \frac{r}{n}\right)^{nt}",
        notes="Final amount A from principal P, annual rate r (decimal), n compounds/yr, t years.",
        expr_template="(P) * (1 + (r)/(n))^((n)*(t))",
        variables=(
            FormulaVar("P", "Principal (P)", "1000"),
            FormulaVar("r", "Annual rate (r)", "0.05"),
            FormulaVar("n", "Compounds/yr (n)", "12"),
            FormulaVar("t", "Years (t)", "10"),
        ),
    ),
    # ==================== CALCULUS ====================
    FormulaEntry(
        category="Calculus",
        name="Power Rule (Derivative)",
        latex=r"\frac{d}{dx}\left(x^n\right) = n x^{n-1}",
        notes="Derivative of xⁿ evaluated at x.",
        expr_template="(n) * (x)^((n) - 1)",
        variables=(
            FormulaVar("n", "Exponent (n)", "3"),
            FormulaVar("x", "Point (x)", "2"),
        ),
    ),
    FormulaEntry(
        category="Calculus",
        name="Power Rule (Definite Integral)",
        latex=r"\int_a^b x^n\,dx = \frac{b^{n+1} - a^{n+1}}{n+1}\quad (n \neq -1)",
        notes="Definite integral of xⁿ from a to b.",
        expr_template="((b)^((n)+1) - (a)^((n)+1)) / ((n) + 1)",
        variables=(
            FormulaVar("n", "Exponent (n)", "2"),
            FormulaVar("a", "Lower limit (a)", "0"),
            FormulaVar("b", "Upper limit (b)", "3"),
        ),
    ),
    FormulaEntry(
        category="Calculus",
        name="Product Rule",
        latex=r"\frac{d}{dx}[f(x)g(x)] = f'(x)g(x) + f(x)g'(x)",
        notes="Reference rule for differentiating a product of two differentiable functions.",
    ),
    FormulaEntry(
        category="Calculus",
        name="Quotient Rule",
        latex=r"\frac{d}{dx}\left[\frac{f(x)}{g(x)}\right] = \frac{f'(x)g(x) - f(x)g'(x)}{[g(x)]^2}",
        notes="Reference rule for differentiating a quotient where g(x) ≠ 0.",
    ),
    FormulaEntry(
        category="Calculus",
        name="Chain Rule",
        latex=r"\frac{d}{dx} f(g(x)) = f'(g(x)) \cdot g'(x)",
        notes="Reference rule for differentiating composite functions.",
    ),
    FormulaEntry(
        category="Calculus",
        name="Integration by Parts",
        latex=r"\int u\,dv = uv - \int v\,du",
        notes="Corresponds to reversing the product rule (choose u via LIATE).",
    ),
    FormulaEntry(
        category="Calculus",
        name="Fundamental Theorem of Calculus",
        latex=r"\int_a^b f(x)\,dx = F(b) - F(a),\quad F'(x) = f(x)",
        notes="Connects definite integration with antiderivatives.",
    ),
    FormulaEntry(
        category="Calculus",
        name="Taylor Series Expansion",
        latex=r"f(x) = \sum_{n=0}^{\infty} \frac{f^{(n)}(a)}{n!}(x - a)^n",
        notes="Local polynomial approximation around x = a (Maclaurin series when a = 0).",
    ),
    FormulaEntry(
        category="Calculus",
        name="Gaussian Integral",
        latex=r"\int_{-\infty}^{\infty} e^{-x^2}\,dx = \sqrt{\pi}",
        notes="Foundational integral in probability theory and quantum mechanics.",
        expr_template="sqrt(pi)",
        variables=(),
    ),
    # ==================== PHYSICS & ELECTRICAL ====================
    FormulaEntry(
        category="Physics & Electrical",
        name="Kinematics Displacement",
        latex=r"s = v_0 t + \frac{1}{2} a t^2",
        notes="Displacement s under constant acceleration a over time t.",
        expr_template="(v0)*(t) + 0.5*(a)*(t)^2",
        variables=(
            FormulaVar("v0", "Initial velocity v₀ (m/s)", "0"),
            FormulaVar("a", "Acceleration a (m/s²)", "9.81"),
            FormulaVar("t", "Time t (s)", "3"),
        ),
    ),
    FormulaEntry(
        category="Physics & Electrical",
        name="Kinetic Energy",
        latex=r"E_k = \frac{1}{2} m v^2",
        notes="Translational kinetic energy (Joules) for mass m (kg) and speed v (m/s).",
        expr_template="0.5 * (m) * (v)^2",
        variables=(
            FormulaVar("m", "Mass m (kg)", "2"),
            FormulaVar("v", "Speed v (m/s)", "10"),
        ),
    ),
    FormulaEntry(
        category="Physics & Electrical",
        name="Ohm's Law (Voltage)",
        latex=r"V = I \cdot R",
        notes="Voltage V (volts) across resistance R (ohms) carrying current I (amps). Supports SI prefixes (k, m, µ).",
        expr_template="(I) * (R)",
        variables=(
            FormulaVar("I", "Current I (A)", "10m"),
            FormulaVar("R", "Resistance R (Ω)", "4.7k"),
        ),
    ),
    FormulaEntry(
        category="Physics & Electrical",
        name="RC Time Constant",
        latex=r"\tau = R C",
        notes="Time constant τ (seconds) of an RC circuit. Supports SI prefixes (k, u, n).",
        expr_template="(R) * (C)",
        variables=(
            FormulaVar("R", "Resistance R (Ω)", "10k"),
            FormulaVar("C", "Capacitance C (F)", "100u"),
        ),
    ),
    FormulaEntry(
        category="Physics & Electrical",
        name="LC Resonant Frequency",
        latex=r"f_0 = \frac{1}{2\pi\sqrt{L C}}",
        notes="Resonant frequency f₀ (Hz) of an LC tank circuit.",
        expr_template="1 / (2 * pi * sqrt((L) * (C)))",
        variables=(
            FormulaVar("L", "Inductance L (H)", "10m"),
            FormulaVar("C", "Capacitance C (F)", "1u"),
        ),
    ),
    FormulaEntry(
        category="Physics & Electrical",
        name="Capacitor Stored Energy",
        latex=r"E = \frac{1}{2} C V^2",
        notes="Energy stored in a capacitor (Joules).",
        expr_template="0.5 * (C) * (V)^2",
        variables=(
            FormulaVar("C", "Capacitance C (F)", "100u"),
            FormulaVar("V", "Voltage V (V)", "12"),
        ),
    ),
    # ==================== PROBABILITY & STATS ====================
    FormulaEntry(
        category="Probability & Stats",
        name="Standard Score (Z-Score)",
        latex=r"z = \frac{x - \mu}{\sigma}",
        notes="Number of standard deviations σ that value x lies from mean μ.",
        expr_template="((x) - (mu)) / (sigma)",
        variables=(
            FormulaVar("x", "Value (x)", "85"),
            FormulaVar("mu", "Mean (μ)", "70"),
            FormulaVar("sigma", "Std Dev (σ)", "10"),
        ),
    ),
    FormulaEntry(
        category="Probability & Stats",
        name="Normal Distribution PDF",
        latex=r"f(x) = \frac{1}{\sigma\sqrt{2\pi}}\, e^{-\frac{(x-\mu)^2}{2\sigma^2}}",
        notes="Probability density function of N(μ, σ²) evaluated at x.",
        expr_template="(1 / ((sigma) * sqrt(2*pi))) * exp(-(((x) - (mu))^2) / (2 * (sigma)^2))",
        variables=(
            FormulaVar("x", "Point (x)", "0"),
            FormulaVar("mu", "Mean (μ)", "0"),
            FormulaVar("sigma", "Std Dev (σ)", "1"),
        ),
    ),
    FormulaEntry(
        category="Probability & Stats",
        name="Bayes' Theorem",
        latex=r"P(A \mid B) = \frac{P(B \mid A)\,P(A)}{P(B)}",
        notes="Posterior probability of event A given evidence B.",
        expr_template="((P_BA) * (P_A)) / (P_B)",
        variables=(
            FormulaVar("P_BA", "P(B|A)", "0.9"),
            FormulaVar("P_A", "P(A)", "0.01"),
            FormulaVar("P_B", "P(B)", "0.05"),
        ),
    ),
    FormulaEntry(
        category="Probability & Stats",
        name="Combinations (nCr)",
        latex=r"\binom{n}{r} = \frac{n!}{r!(n-r)!}",
        notes="Number of ways to choose r items from n without regard to order.",
        expr_template="nCr(n, r)",
        variables=(
            FormulaVar("n", "Total items (n)", "10"),
            FormulaVar("r", "Chosen (r)", "3"),
        ),
    ),
)
