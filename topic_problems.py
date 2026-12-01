"""
Per-topic problem formats for every Kumon level.

Each topic has:
  - instruction: printed on the worksheet so the student knows what to do
  - examples:    sample problems in the exact single-line format the worksheet expects
                 (shown to the AI as a format guide)
  - gen(r):      returns one random, solvable problem in that format (used when the AI
                 is unavailable or returns too few problems)

Formatting conventions understood by the worksheet renderer:
  - "+", "-"/"−", "×" whole-number problems such as "47 + 38 =" are drawn vertically
  - "^" marks an exponent: "2^(x + 1)" or "x^2" (unicode ² ³ also work)
  - " ; " separates the lines of a system of equations: "x + y = 7 ; 2x − y = 5"
  - "___" is a blank for the student to fill in
"""

import math
import random
import re
from fractions import Fraction

MINUS = '−'
_SUP = str.maketrans('0123456789+-−n()x', '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻ⁿ⁽⁾ˣ')


def sup(s):
    """Unicode superscript, e.g. sup(2) -> '²'"""
    return str(s).translate(_SUP)


def neg(n):
    """Integer with a proper minus sign"""
    return f"{MINUS}{abs(n)}" if n < 0 else str(n)


def paren(n):
    """Negative numbers in brackets: (−5)"""
    return f"({neg(n)})" if n < 0 else str(n)


def poly(coeffs, var='x'):
    """Format a polynomial from coefficients, highest power first: [3, -2, 5] -> '3x² − 2x + 5'"""
    deg = len(coeffs) - 1
    parts = []
    for i, c in enumerate(coeffs):
        p = deg - i
        if c == 0:
            continue
        a = abs(c)
        if p == 0:
            body = str(a)
        else:
            body = ('' if a == 1 else str(a)) + var + (sup(p) if p > 1 else '')
        if not parts:
            parts.append(('−' if c < 0 else '') + body)
        else:
            parts.append((f' {MINUS} ' if c < 0 else ' + ') + body)
    return ''.join(parts) or '0'


def terms(pairs):
    """Join (coefficient, variable) terms with signs: [(2, 'x'), (-1, 'y'), (5, '')] -> '2x − y + 5'"""
    out = ''
    for c, v in pairs:
        if c == 0:
            continue
        body = (str(abs(c)) if abs(c) != 1 or not v else '') + v
        out += (('−' if c < 0 else '') if not out else (f' {MINUS} ' if c < 0 else ' + ')) + body
    return out or '0'


def lin(a, b, var='x'):
    """a·x + b, e.g. lin(3, -2) -> '3x − 2'"""
    return poly([a, b], var)


def frac(f):
    """Fraction as 'n/d' (whole numbers stay whole)"""
    f = Fraction(f)
    return str(f.numerator) if f.denominator == 1 else f"{f.numerator}/{f.denominator}"


def mixed(f):
    """Fraction as a mixed number, e.g. 7/3 -> '2 1/3'"""
    f = Fraction(f)
    whole, rest = divmod(f.numerator, f.denominator)
    if rest == 0:
        return str(whole)
    return f"{whole} {rest}/{f.denominator}" if whole else f"{rest}/{f.denominator}"


def proper_fraction(r, max_den=12):
    d = r.randint(2, max_den)
    return Fraction(r.randint(1, d - 1), d)


def nz(r, lo, hi):
    """Random non-zero integer in [lo, hi]"""
    while True:
        n = r.randint(lo, hi)
        if n:
            return n


def dec(x):
    """Decimal without float noise: 0.30000000000000004 -> '0.3'"""
    return f"{x:.4f}".rstrip('0').rstrip('.')


# ---------------------------------------------------------------- preschool

def g_count_dots(r):
    return ' '.join('●' * r.randint(1, 10)) + '   ___'


def g_circle_number(r):
    choices = r.sample(range(1, 11), 4)
    return f"Circle {r.choice(choices)}:   " + '    '.join(map(str, choices))


def g_write_number(r):
    return f"{r.randint(1, 10)}:   ___   ___   ___"


def g_order_numbers(r, top=10):
    nums = r.sample(range(1, top + 1), 4)
    return ', '.join(map(str, nums)) + '   →   ___, ___, ___, ___'


def g_sequence(lo, hi, length=5, blanks=2):
    def gen(r):
        start = r.randint(lo, hi - length + 1)
        seq = [str(start + i) for i in range(length)]
        for i in r.sample(range(length), blanks):
            seq[i] = '___'
        return ', '.join(seq)
    return gen


def g_before_after(lo, hi):
    def gen(r):
        n = r.randint(lo + 1, hi - 1)
        return f"Just {'after' if r.random() < 0.5 else 'before'} {n}:   ___"
    return gen


# ---------------------------------------------------------------- arithmetic

def g_add(a_rng, b_rng, max_sum=None):
    def gen(r):
        while True:
            a, b = r.randint(*a_rng), r.randint(*b_rng)
            if max_sum is None or a + b <= max_sum:
                return f"{a} + {b} ="
    return gen


def g_sub(a_rng, b_lo=1):
    def gen(r):
        a = r.randint(*a_rng)
        b = r.randint(b_lo, a)
        return f"{a} - {b} ="
    return gen


def g_mul(a_rng, b_rng):
    return lambda r: f"{r.randint(*a_rng)} × {r.randint(*b_rng)} ="


def g_number_bond(r):
    total = r.choice([10, 10, 10, r.randint(11, 20)])
    a = r.randint(1, total - 1)
    return f"{a} + ___ = {total}"


def g_div_exact(div_rng, q_rng):
    def gen(r):
        d, q = r.randint(*div_rng), r.randint(*q_rng)
        return f"{d * q} ÷ {d} ="
    return gen


def g_div_remainder(div_rng, dividend_rng):
    return lambda r: f"{r.randint(*dividend_rng)} ÷ {r.randint(*div_rng)} ="


def g_multi_digit(r):
    return r.choice([
        g_add((100, 999), (100, 999)),
        g_sub((300, 999), 100),
        g_mul((100, 999), (2, 9)),
        g_div_remainder((2, 9), (100, 999)),
    ])(r)


def g_reduce_fraction(r):
    f = proper_fraction(r, 9)
    k = r.randint(2, 6)
    return f"{f.numerator * k}/{f.denominator * k} ="


# ---------------------------------------------------------------- fractions & decimals

def g_frac_op(op):
    def gen(r):
        a, b = proper_fraction(r), proper_fraction(r)
        if op == '−' and a < b:
            a, b = b, a
        if op == '−' and a == b:
            b = Fraction(1, a.denominator * 2)
        return f"{frac(a)} {op} {frac(b)} ="
    return gen


def g_mixed(r):
    a = r.randint(1, 4) + proper_fraction(r, 9)
    b = r.randint(1, 3) + proper_fraction(r, 9)
    if r.random() < 0.5:
        return f"{mixed(a)} + {mixed(b)} ="
    a, b = max(a, b), min(a, b)
    if a == b:
        a += 1
    return f"{mixed(a)} {MINUS} {mixed(b)} ="


def g_four_ops(r):
    a, b, c = (proper_fraction(r, 9) for _ in range(3))
    return r.choice([
        f"{frac(a)} + {frac(b)} × {frac(c)} =",
        f"{frac(a)} × {frac(b)} ÷ {frac(c)} =",
        f"({frac(max(a, b))} {MINUS} {frac(min(a, b))}) ÷ {frac(c)} =" if a != b
        else f"({frac(a)} + {frac(b)}) ÷ {frac(c)} =",
    ])


def g_decimal_add_sub(r):
    a = r.randint(10, 999) / r.choice([10, 100])
    b = r.randint(10, 999) / r.choice([10, 100])
    if r.random() < 0.5:
        return f"{dec(a)} + {dec(b)} ="
    return f"{dec(max(a, b))} {MINUS} {dec(min(a, b))} ="


def g_decimal_mul_div(r):
    if r.random() < 0.5:
        return f"{dec(r.randint(11, 99) / 10)} × {dec(r.randint(2, 9) / 10)} ="
    d = r.randint(2, 9) / 10
    q = r.randint(2, 30)
    return f"{dec(d * q)} ÷ {dec(d)} ="


def g_frac_dec(r):
    den = r.choice([2, 4, 5, 8, 10, 20, 25])
    f = Fraction(r.randint(1, den - 1), den)
    if r.random() < 0.5:
        return f"Write {frac(f)} as a decimal:   ___"
    return f"Write {dec(f.numerator / f.denominator)} as a fraction:   ___"


# ---------------------------------------------------------------- level G

def g_signed(r):
    a, b = nz(r, -20, 20), nz(r, -20, 20)
    if a > 0 and b > 0:
        a = -a
    op = r.choice(['+', MINUS, '×', '÷'])
    if op == '÷':
        a = a * b
    return f"{paren(a)} {op} {paren(b)} ="


def g_exponent(r):
    return r.choice([
        lambda: f"{paren(r.choice([-5, -4, -3, -2, 2, 3, 4, 5]))}^{r.randint(2, 3)} =",
        lambda: f"{r.randint(2, 3)}^{r.randint(2, 5)} =",
        lambda: f"{MINUS}{r.randint(2, 5)}^2 =",
        lambda: f"({frac(proper_fraction(r, 5))})^2 =",
    ])()


def g_simplify_expr(r):
    a, b, c, d = nz(r, -9, 9), nz(r, -9, 9), nz(r, -9, 9), nz(r, -9, 9)
    if r.random() < 0.5:
        return terms([(a, 'x'), (b, ''), (c, 'x'), (d, '')])
    k = r.randint(2, 6)
    return f"{k}({lin(a, b)}) " + ('+ ' if c > 0 else f'{MINUS} ') + lin(abs(c), d)


def g_evaluate(r):
    a, b, v = r.randint(2, 9), nz(r, -9, 9), nz(r, -5, 6)
    expr = r.choice([lin(a, b, 'a'), poly([1, 0, b], 'a'), f"{a}a{sup(2)} {MINUS} {abs(b)}a"])
    return f"{expr},   when a = {neg(v)}"


def g_order_ops(r):
    a, b, c, d = (r.randint(2, 12) for _ in range(4))
    return r.choice([
        f"{a} + {b} × {c} {MINUS} {d * 2} ÷ 2 =",
        f"({a + b} {MINUS} {b}) × {c} + {d} =",
        f"{a * c} ÷ {c} + {b} × ({d} {MINUS} 1) =",
    ])


# ---------------------------------------------------------------- level H

def g_linear_eq(r):
    x = nz(r, -9, 9)
    a, b = nz(r, -9, 9), nz(r, -15, 15)
    if r.random() < 0.6:
        return f"{lin(a, b)} = {neg(a * x + b)}"
    c = nz(r, -9, 9)
    while c == a:
        c = nz(r, -9, 9)
    d = a * x + b - c * x
    return f"{lin(a, b)} = {lin(c, d)}"


def g_simultaneous(r):
    x, y = nz(r, -6, 8), nz(r, -6, 8)
    while True:
        a, b, c, d = (nz(r, -5, 5) for _ in range(4))
        if a * d - b * c:
            break
    eq = lambda p, q: f"{terms([(p, 'x'), (q, 'y')])} = {neg(p * x + q * y)}"
    return f"{eq(a, b)} ; {eq(c, d)}"


def g_inequality(r):
    x = nz(r, -8, 8)
    a, b = nz(r, -6, 6), nz(r, -10, 10)
    sign = r.choice(['<', '>', '≤', '≥'])
    return f"{lin(a, b)} {sign} {neg(a * x + b)}"


def g_function_value(r):
    a, b, c = nz(r, -5, 5), nz(r, -9, 9), nz(r, -5, 5)
    f = lin(a, b) if r.random() < 0.6 else poly([1, a, b])
    return f"f(x) = {f},   find f({neg(c)})"


def g_slope(r):
    x1, y1 = r.randint(-5, 5), r.randint(-5, 5)
    dx, m = nz(r, 1, 5), nz(r, -4, 4)
    return f"({neg(x1)}, {neg(y1)}) and ({neg(x1 + dx)}, {neg(y1 + m * dx)})"


def g_intercepts(r):
    xi, yi = nz(r, -6, 6), nz(r, -6, 6)
    l = abs(xi * yi) // math.gcd(xi, yi)
    a, b = l // xi, l // yi  # a·x + b·y = l
    return f"{terms([(a, 'x'), (b, 'y')])} = {l}"


# ---------------------------------------------------------------- level I

def g_factor_trinomial(r):
    p, q = nz(r, -9, 9), nz(r, -9, 9)
    return poly([1, -(p + q), p * q])


def g_sqrt_simplify(r):
    k, s = r.randint(2, 6), r.choice([2, 3, 5, 6, 7])
    if r.random() < 0.6:
        return f"√{k * k * s} ="
    j = r.randint(2, 4)
    return f"√{k * k * s} + √{j * j * s} ="


def g_quadratic_eq(r):
    if r.random() < 0.7:
        return f"{g_factor_trinomial(r)} = 0"
    a, b = r.randint(2, 4), nz(r, -5, 5)
    c = nz(r, -5, 5)
    return f"{poly([a, -(a * c + b), b * c])} = 0"  # (ax − b)(x − c)


def g_pythagoras(r):
    a, b, c = r.choice([(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25)])
    k = r.randint(1, 3)
    a, b, c = a * k, b * k, c * k
    if r.random() < 0.5:
        return f"a = {a}, b = {b}, c = ___"
    return f"a = {a}, b = ___, c = {c}"


def g_factor_poly(r):
    a = r.randint(2, 5)
    b, c = nz(r, -7, 7), nz(r, -7, 7)
    return r.choice([
        poly([a, a * c + b, b * c]),                          # (ax + b)(x + c)
        poly([a * a, 0, -(b * b)]),                           # (ax − b)(ax + b)
        poly([a, -a * (b + c), a * b * c]),                   # a(x − b)(x − c)
    ])


# ---------------------------------------------------------------- level J

def g_expand(r):
    a, b = nz(r, -5, 5), nz(r, -5, 5)
    return r.choice([
        f"({lin(1, a)})({poly([1, b, nz(r, -6, 6)])})",
        f"({lin(r.randint(1, 3), a)}){sup(3)}",
        f"({lin(1, a)})({lin(1, b)})({lin(1, nz(r, -4, 4))})",
    ])


def g_rational(r):
    a, b = r.randint(1, 7), nz(r, -7, 7)
    while b in (a, -a):
        b = nz(r, -7, 7)
    num = poly([1, 0, -a * a])                 # (x − a)(x + a)
    den = poly([1, a + b, a * b])              # (x + a)(x + b)
    return f"({num}) / ({den}) ="


def g_system3(r):
    x, y, z = (nz(r, -4, 5) for _ in range(3))
    while True:
        rows = [[r.randint(-3, 3) or 1 for _ in range(3)] for _ in range(3)]
        (a, b, c), (d, e, f), (g, h, i) = rows
        if a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g):
            break
    def eq(row):
        s = terms(list(zip(row, 'xyz')))
        return f"{s} = {neg(row[0] * x + row[1] * y + row[2] * z)}"
    return ' ; '.join(eq(row) for row in rows)


def g_complex(r):
    c = lambda: terms([(nz(r, -6, 6), ''), (nz(r, -6, 6), 'i')])
    return f"({c()}) {r.choice(['+', MINUS, '×', '÷'])} ({c()}) ="


# ---------------------------------------------------------------- level K

def g_vertex(r):
    a, h, k = r.choice([1, 1, 2, -1, 3]), nz(r, -5, 5), nz(r, -9, 9)
    return f"y = {poly([a, -2 * a * h, a * h * h + k])}"


def g_asymptotes(r):
    k, p, q = nz(r, -6, 6), nz(r, -5, 5), nz(r, -5, 5)
    return f"y = {neg(k)}/({lin(1, -p)}) {'+' if q > 0 else MINUS} {abs(q)}"


def g_domain_range(r):
    a, b, c = r.randint(1, 4), nz(r, -9, 9), nz(r, -5, 5)
    return f"y = √({lin(a, b)}) {'+' if c > 0 else MINUS} {abs(c)}"


def g_exponential_eq(r):
    base = r.choice([2, 3, 5])
    x, k = nz(r, -3, 4), nz(r, -3, 3)
    return f"{base}^({lin(1, k)}) = {frac(Fraction(base) ** (x + k))}"


def g_transform(r):
    h, k = nz(r, -6, 6), nz(r, -6, 6)
    parent, shifted = r.choice([
        ('y = x²', f"y = ({lin(1, -h)})² {'+' if k > 0 else MINUS} {abs(k)}"),
        ('y = |x|', f"y = |{lin(1, -h)}| {'+' if k > 0 else MINUS} {abs(k)}"),
        ('y = √x', f"y = √({lin(1, -h)}) {'+' if k > 0 else MINUS} {abs(k)}"),
    ])
    return f"{shifted}   (from {parent})"


# ---------------------------------------------------------------- level L

_SUB = str.maketrans('0123456789', '₀₁₂₃₄₅₆₇₈₉')


def g_log(r):
    base = r.choice([2, 3, 5, 10])
    n = r.randint(-2, 4 if base < 10 else 3)
    arg = frac(Fraction(base) ** n)
    return f"log{str(base).translate(_SUB) if base != 10 else ''} {arg} ="


def g_limit_basic(r):
    a = nz(r, -5, 5)
    if r.random() < 0.6:
        return f"lim (x→{neg(a)})  ({poly([1, 0, -a * a])}) / ({lin(1, -a)})"
    b, c = nz(r, -5, 5), nz(r, -5, 5)
    return f"lim (x→{neg(a)})  ({poly([1, b, c])})"


def g_derivative(r):
    coeffs = [nz(r, -6, 6)] + [r.randint(-9, 9) for _ in range(r.randint(2, 3))]
    return f"y = {poly(coeffs)}"


def g_integral(r):
    coeffs = [r.choice([3, 6, 9, 12]), r.choice([-4, 2, 4, 8]), nz(r, -5, 5)]
    if r.random() < 0.5:
        return f"∫ ({poly(coeffs)}) dx"
    lo = r.randint(0, 1)
    return f"∫ ({poly(coeffs)}) dx,   from x = {lo} to x = {lo + r.randint(1, 3)}"


def g_tangent(r):
    a, b, c, x = r.choice([1, 2, -1]), nz(r, -6, 6), nz(r, -9, 9), nz(r, -3, 3)
    return f"y = {poly([a, b, c])},   at x = {neg(x)}"


# ---------------------------------------------------------------- level M

def g_trig_value(r):
    fn = r.choice(['sin', 'cos', 'tan'])
    angle = r.choice([0, 30, 45, 60, 90, 120, 135, 150, 180, 210, 225, 240, 270, 300, 315, 330])
    if fn == 'tan' and angle in (90, 270):
        angle = 60
    return f"{fn} {angle}° ="


def g_line_eq(r):
    x1, y1, m = r.randint(-5, 5), r.randint(-5, 5), nz(r, -4, 4)
    if r.random() < 0.5:
        return f"through ({neg(x1)}, {neg(y1)}) with slope {neg(m)}"
    dx = r.randint(1, 4)
    return f"through ({neg(x1)}, {neg(y1)}) and ({neg(x1 + dx)}, {neg(y1 + m * dx)})"


def g_circle(r):
    h, k, rad = nz(r, -6, 6), nz(r, -6, 6), r.randint(1, 7)
    d, e, f = -2 * h, -2 * k, h * h + k * k - rad * rad
    s = "x² + y²"
    for coef, var in ((d, 'x'), (e, 'y'), (f, '')):
        if coef:
            s += f" {'+' if coef > 0 else MINUS} {abs(coef)}{var}"
    return f"{s} = 0"


def g_amplitude_period(r):
    a, b = nz(r, -5, 5), r.randint(1, 4)
    fn = r.choice(['sin', 'cos'])
    coef = {1: '', -1: MINUS}.get(a, f"{neg(a)} ")
    return f"y = {coef}{fn} {'' if b == 1 else b}x"


# ---------------------------------------------------------------- level N

def g_locus(r):
    x1, y1, x2, y2 = (r.randint(-5, 5) for _ in range(4))
    if (x1, y1) == (x2, y2):
        x2 += 2
    if r.random() < 0.5:
        return f"Points equidistant from A({neg(x1)}, {neg(y1)}) and B({neg(x2)}, {neg(y2)})"
    return f"Points at distance {r.randint(2, 6)} from C({neg(x1)}, {neg(y1)})"


def g_limit_fn(r):
    a, b, c, d = nz(r, -6, 6), nz(r, -9, 9), nz(r, -6, 6), nz(r, -9, 9)
    return r.choice([
        f"lim (x→∞)  ({poly([a, 0, b])}) / ({poly([c, 1, d])})",
        f"lim (x→0)  (sin {r.randint(2, 6)}x) / x",
        f"lim (x→∞)  ({lin(a, b)}) / ({poly([1, c, d])})",
    ])


def g_sequence_term(r):
    a, n = r.randint(-5, 10), r.randint(8, 20)
    if r.random() < 0.6:
        d = nz(r, -5, 6)
        terms = ', '.join(neg(a + i * d) for i in range(4))
        return f"{terms}, …   find the {n}th term and the sum of the first {n} terms"
    a, q = r.randint(1, 5), r.choice([2, 3, -2])
    terms = ', '.join(neg(a * q ** i) for i in range(4))
    return f"{terms}, …   find the {r.randint(6, 9)}th term"


def g_differentiate(r):
    a, b, n = nz(r, -5, 5), nz(r, -9, 9), r.randint(2, 5)
    return r.choice([
        f"y = ({lin(a, b)}){sup(n)}",
        f"y = ({lin(1, b)}) / ({lin(abs(a), -n)})",
        f"y = {poly([1, 0, 0])}({lin(a, b)}){sup(n)}",
    ])


# ---------------------------------------------------------------- level O

def g_adv_diff(r):
    a, b = r.randint(2, 5), nz(r, -5, 5)
    return r.choice([
        f"y = sin{sup(r.randint(2, 4))} {a}x",
        f"y = ln({poly([1, 0, abs(b)])})",
        f"y = e^({a}x) cos x",
        f"y = x{sup(a)} ln x",
        f"y = tan({lin(a, b)})",
        f"y = √({poly([1, 0, abs(b)])})",
    ])


def g_integration(r):
    a = r.randint(2, 5)
    return r.choice([
        f"∫ x e^({a}x) dx",
        f"∫ x cos {a}x dx",
        f"∫ x ln x dx",
        f"∫ {2 * a}x / (x² + {a}) dx",
        f"∫ sin² x dx",
        f"∫ 1 / (x² − {a * a}) dx",
    ])


def g_calc_application(r):
    a = r.randint(1, 6)
    return r.choice([
        f"Area enclosed by y = x² and y = {a}x",
        f"Volume when y = √x, 0 ≤ x ≤ {a}, is rotated about the x-axis",
        f"Maximum and minimum values of y = x³ {MINUS} {3 * a * a}x",
    ])


def g_diff_eq(r):
    a, b = r.randint(2, 5), r.randint(1, 6)
    return r.choice([
        f"dy/dx = {a}y,   y(0) = {b}",
        f"dy/dx = {a}x / y,   y(0) = {b}",
        f"dy/dx = {a}x² + {b},   y(0) = {b}",
        f"dy/dx = y / x,   y(1) = {b}",
    ])


# ---------------------------------------------------------------- topic table

def T(instruction, examples, gen):
    return {'instruction': instruction, 'examples': examples, 'gen': gen}


TOPICS = {
    '6A': {
        'Counting to 10': T('Count the dots. Write how many.', ['● ● ● ● ●   ___'], g_count_dots),
        'Number recognition 1-10': T('Circle the number shown.', ['Circle 7:   3    7    5    9'], g_circle_number),
        'Tracing numbers': T('Write each number three times.', ['7:   ___   ___   ___'], g_write_number),
    },
    '5A': {
        'Line drawing': T('Write the numbers in order from smallest to largest.',
                          ['6, 2, 9, 4   →   ___, ___, ___, ___'], g_order_numbers),
        'Number puzzles to 50': T('Fill in the missing numbers.', ['23, 24, ___, 26, ___'], g_sequence(1, 50)),
        'Number sequencing': T('Fill in the missing numbers.', ['___, 12, 13, 14'], g_sequence(1, 30, 4, 1)),
    },
    '4A': {
        'Reciting and writing numbers up to 50': T('Fill in the missing numbers.', ['31, ___, 33, ___, 35'],
                                                   g_sequence(1, 50)),
        'Number recognition 1-50': T('Write the number that comes just before or just after.',
                                     ['Just after 37:   ___', 'Just before 20:   ___'], g_before_after(1, 50)),
    },
    '3A': {
        'Numbers up to 120': T('Fill in the missing numbers.', ['98, 99, ___, 101, ___'], g_sequence(50, 120)),
        'Adding up to 3': T('Add.', ['5 + 2 ='], g_add((1, 10), (1, 3))),
        'Basic counting sequences': T('Fill in the missing numbers.', ['14, 15, ___, 17, ___'], g_sequence(1, 30)),
    },
    '2A': {
        'Adding up to 10': T('Add.', ['6 + 4 =', '8 + 7 ='], g_add((1, 10), (4, 10))),
        'Addition': T('Add.', ['9 + 6 ='], g_add((1, 10), (1, 10))),
    },
    'A': {
        'Addition up to 20': T('Add.', ['12 + 7 ='], g_add((1, 19), (1, 10), 20)),
        'Subtraction from numbers up to 20': T('Subtract.', ['17 - 9 ='], g_sub((5, 20))),
        'Number bonds': T('Fill in the missing number.', ['7 + ___ = 10'], g_number_bond),
    },
    'B': {
        'Addition': T('Add.', ['47 + 38 =', '256 + 179 ='], g_add((10, 999), (10, 999))),
        'Subtraction': T('Subtract.', ['52 - 19 =', '403 - 168 ='], g_sub((20, 999), 10)),
        'Multiplication tables (1-10)': T('Multiply.', ['6 × 9 ='], g_mul((1, 10), (1, 10))),
        'Single-digit multiplication': T('Multiply.', ['7 × 8 ='], g_mul((2, 9), (2, 9))),
    },
    'C': {
        'Basic multiplication': T('Multiply.', ['46 × 7 =', '312 × 4 ='], g_mul((12, 999), (2, 9))),
        'Basic division': T('Divide.', ['56 ÷ 7 ='], g_div_exact((2, 9), (2, 12))),
        'Multiplication facts': T('Multiply.', ['8 × 7 ='], g_mul((2, 12), (2, 12))),
        'Division facts': T('Divide. Write any remainder with R (for example 7 R 3).', ['47 ÷ 6 ='],
                            g_div_remainder((2, 9), (10, 99))),
    },
    'D': {
        'Long multiplication': T('Multiply.', ['48 × 26 =', '135 × 24 ='], g_mul((12, 999), (11, 99))),
        'Long division': T('Divide. Write any remainder with R.', ['864 ÷ 24 ='],
                           g_div_remainder((11, 49), (100, 999))),
        'Introduction to fractions': T('Reduce each fraction to lowest terms.', ['6/8 =', '12/18 ='],
                                       g_reduce_fraction),
        'Multi-digit operations': T('Calculate.', ['364 + 579 =', '702 - 348 =', '426 × 7 =', '845 ÷ 5 ='],
                                    g_multi_digit),
    },
    'E': {
        'Adding fractions': T('Add. Write each answer in lowest terms.', ['1/4 + 2/3 ='], g_frac_op('+')),
        'Subtracting fractions': T('Subtract. Write each answer in lowest terms.', ['5/6 − 1/4 ='],
                                   g_frac_op('−')),
        'Multiplying fractions': T('Multiply. Write each answer in lowest terms.', ['2/3 × 9/10 ='],
                                   g_frac_op('×')),
        'Dividing fractions': T('Divide. Write each answer in lowest terms.', ['3/4 ÷ 9/8 ='], g_frac_op('÷')),
        'Mixed numbers': T('Calculate. Write each answer as a mixed number in lowest terms.',
                           ['2 1/3 + 1 3/4 =', '4 1/6 − 2 2/3 ='], g_mixed),
    },
    'F': {
        'Four operations of fractions': T('Calculate. Follow the order of operations; write answers in lowest terms.',
                                          ['1/2 + 2/3 × 3/4 =', '(5/6 − 1/3) ÷ 3/4 ='], g_four_ops),
        'Decimals': T('Calculate.', ['0.7 + 1.25 =', '3.6 − 1.48 ='], g_decimal_add_sub),
        'Decimal operations': T('Calculate.', ['2.4 × 0.3 =', '7.2 ÷ 0.6 ='], g_decimal_mul_div),
        'Fraction-decimal conversion': T('Convert as shown. Write fractions in lowest terms.',
                                         ['Write 3/4 as a decimal:   ___', 'Write 0.35 as a fraction:   ___'],
                                         g_frac_dec),
    },
    'G': {
        'Positive and negative numbers': T('Calculate.', ['(−7) + 12 =', '8 − (−5) =', '(−3) × (−4) ='], g_signed),
        'Exponents': T('Evaluate.', ['(−3)^2 =', '2^5 =', '(2/3)^2 ='], g_exponent),
        'Algebraic expressions': T('Simplify.', ['5x + 3 − 2x + 7', '3(2x − 4) + 5x'], g_simplify_expr),
        'Pre-algebra': T('Find the value of each expression for the given value of a.', ['3a − 5,   when a = 4'],
                         g_evaluate),
        'Order of operations': T('Calculate. Follow the order of operations.', ['8 + 4 × 3 − 6 ÷ 2 ='],
                                 g_order_ops),
    },
    'H': {
        'Linear equations': T('Solve for x.', ['3x + 5 = 20', '4x − 7 = 2x + 9'], g_linear_eq),
        'Simultaneous equations': T('Solve each pair of equations for x and y.', ['x + y = 9 ; 2x − y = 3'],
                                    g_simultaneous),
        'Inequalities': T('Solve each inequality for x.', ['3x − 4 > 11', '−2x + 5 ≤ 9'], g_inequality),
        'Functions and graphs': T('Find the value of each function.', ['f(x) = 3x − 2,   find f(4)'],
                                  g_function_value),
        'Slope and intercept': T('Find the slope of the line through each pair of points.',
                                 ['(1, 3) and (4, 9)'], g_slope),
        'Graphing linear equations': T('Find the x-intercept and y-intercept of each line.', ['2x + 3y = 12'],
                                       g_intercepts),
    },
    'I': {
        'Factorization': T('Factor completely.', ['x^2 + 7x + 12', 'x^2 − 2x − 15'], g_factor_trinomial),
        'Square roots': T('Simplify.', ['√72 =', '√12 + √27 ='], g_sqrt_simplify),
        'Quadratic equations': T('Solve for x.', ['x^2 − 5x + 6 = 0', '2x^2 + x − 3 = 0'], g_quadratic_eq),
        'Pythagorean theorem': T('Find the missing side of each right triangle (c is the hypotenuse).',
                                 ['a = 6, b = 8, c = ___', 'a = 5, b = ___, c = 13'], g_pythagoras),
        'Factoring polynomials': T('Factor completely.', ['2x^2 + 7x + 3', '4x^2 − 25', '3x^2 − 12x + 9'],
                                   g_factor_poly),
    },
    'J': {
        'Advanced algebra': T('Expand and simplify.', ['(x + 2)(x^2 − 3x + 4)', '(2x − 1)^3'], g_expand),
        'Rational expressions': T('Simplify.', ['(x^2 − 9) / (x^2 + 5x + 6) ='], g_rational),
        'Systems of equations': T('Solve each system for x, y and z.',
                                  ['x + y + z = 6 ; x − y + z = 2 ; 2x + y − z = 1'], g_system3),
        'Complex numbers': T('Calculate. Write each answer in the form a + bi.',
                             ['(3 + 2i) × (1 − 4i) =', '(5 + i) ÷ (2 − 3i) ='], g_complex),
    },
    'K': {
        'Quadratic functions': T('Find the vertex of each parabola.', ['y = x^2 − 6x + 5'], g_vertex),
        'Fractional functions': T('Find the vertical and horizontal asymptotes.', ['y = 3/(x − 2) + 1'],
                                  g_asymptotes),
        'Irrational functions': T('Find the domain and range of each function.', ['y = √(2x − 6) + 1'],
                                  g_domain_range),
        'Exponential functions': T('Solve for x.', ['2^(x + 1) = 16', '3^(x − 2) = 1/9'], g_exponential_eq),
        'Function transformations': T('Describe how each graph is moved from its parent graph.',
                                      ['y = (x − 3)^2 + 2   (from y = x^2)'], g_transform),
    },
    'L': {
        'Logarithms': T('Evaluate.', ['log₂ 32 =', 'log₃ 1/9 =', 'log 1000 ='], g_log),
        'Basic limits': T('Find each limit.', ['lim (x→2)  (x^2 − 4) / (x − 2)'], g_limit_basic),
        'Derivatives': T('Differentiate (find dy/dx).', ['y = 4x^3 − 2x^2 + 7x − 5'], g_derivative),
        'Integrals': T('Integrate. Add + C to indefinite integrals.',
                       ['∫ (6x^2 − 4x + 3) dx', '∫ (3x^2 + 1) dx,   from x = 0 to x = 2'], g_integral),
        'Applications of derivatives and integrals': T('Find the equation of the tangent line at the given x.',
                                                       ['y = x^2 − 4x + 1,   at x = 3'], g_tangent),
    },
    'M': {
        'Trigonometry': T('Find the exact value.', ['sin 30° =', 'cos 135° ='], g_trig_value),
        'Straight lines': T('Find the equation of each line in the form y = mx + b.',
                            ['through (2, 3) with slope 4', 'through (1, 2) and (3, 8)'], g_line_eq),
        'Equation of circles': T('Find the center and radius of each circle.', ['x^2 + y^2 − 4x + 6y − 12 = 0'],
                                 g_circle),
        'Trigonometric functions': T('Find the amplitude and period of each function.', ['y = 3 sin 2x'],
                                     g_amplitude_period),
    },
    'N': {
        'Loci': T('Find the equation of each locus.', ['Points equidistant from A(1, 2) and B(5, 6)'], g_locus),
        'Limits of functions': T('Find each limit.', ['lim (x→∞)  (3x^2 + 1) / (x^2 − 4)', 'lim (x→0)  (sin 3x) / x'],
                                 g_limit_fn),
        'Sequences': T('Answer each question about the sequence.',
                       ['3, 7, 11, 15, …   find the 20th term and the sum of the first 20 terms'], g_sequence_term),
        'Differentiation': T('Differentiate (find dy/dx).', ['y = (3x − 1)^4', 'y = (x + 2) / (x − 3)'],
                             g_differentiate),
    },
    'O': {
        'Advanced differentiation': T('Differentiate (find dy/dx).', ['y = e^(2x) cos x', 'y = ln(x^2 + 1)'],
                                      g_adv_diff),
        'Integration': T('Integrate. Add + C to each answer.', ['∫ x e^(2x) dx', '∫ x cos 3x dx'], g_integration),
        'Applications of calculus': T('Find each value.', ['Area enclosed by y = x^2 and y = 2x'],
                                      g_calc_application),
        'Differential equations': T('Solve each differential equation.', ['dy/dx = 3y,   y(0) = 2'], g_diff_eq),
    },
}


def get_topic(level, topic):
    """Spec for a level/topic; unknown topics fall back to the level's first topic"""
    level_topics = TOPICS.get(level, TOPICS['B'])
    return level_topics.get(topic) or next(iter(level_topics.values()))


def instruction_for(level, topic):
    spec = TOPICS.get(level, {}).get(topic)
    return spec['instruction'] if spec else None


_NUMBER_RE = re.compile(r'\d+(?:\.\d+)?')


def _carries(a, b):
    """Number of carries when adding two whole numbers column by column"""
    carries = carry = 0
    while a or b:
        carry = 1 if (a % 10 + b % 10 + carry) >= 10 else 0
        carries += carry
        a, b = a // 10, b // 10
    return carries


def difficulty(problem):
    """Rough difficulty score used to order a sheet from easy to hard"""
    numbers = _NUMBER_RE.findall(problem)
    score = 10 * sum(len(n.replace('.', '')) for n in numbers)        # more/longer numbers
    score += 0.02 * sum(min(float(n), 1000) for n in numbers)         # bigger values
    score += 3 * (problem.count(MINUS) + problem.count('-'))          # negatives / subtraction
    score += 2 * sum(problem.count(c) for c in '²³⁴^×÷/√()')          # powers, products, fractions
    score += problem.count('●')                                       # counting dots
    whole = re.match(r'^\s*(\d+)\s*\+\s*(\d+)\s*=', problem)
    if whole:
        score += 6 * _carries(int(whole.group(1)), int(whole.group(2)))
    return score


def generate(level, topic, num_problems, rng=None):
    """
    Random solvable problems for a topic, ordered from easy to hard like a Kumon page.
    A larger pool is generated, sorted by difficulty and sampled evenly across it, so the
    sheet starts with the easiest problems and builds steadily to the hardest.
    """
    r = rng or random.Random()
    gen = get_topic(level, topic)['gen']
    pool, seen = [], set()
    target = num_problems * 4
    for _ in range(target * 10):
        if len(pool) == target:
            break
        p = gen(r)
        if p not in seen:
            seen.add(p)
            pool.append(p)
    while len(pool) < num_problems:  # tiny pools (e.g. counting dots) may repeat
        pool.append(gen(r))
    pool.sort(key=difficulty)
    if num_problems == 1:
        return [pool[0]]
    step = (len(pool) - 1) / (num_problems - 1)
    return [pool[round(i * step)] for i in range(num_problems)]
