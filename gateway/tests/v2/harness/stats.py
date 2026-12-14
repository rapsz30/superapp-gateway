"""Statistik: interval Wilson 95% untuk proporsi, kuantil + CI bebas distribusi (statistik terurut)."""
from __future__ import annotations

import math

Z95 = 1.959963984540054


def wilson(successes: int, n: int, z: float = Z95) -> dict:
    if n == 0:
        return {"k": successes, "n": n, "p": None, "lo": None, "hi": None}
    p = successes / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return {"k": successes, "n": n, "p": p, "lo": max(0.0, center - half), "hi": min(1.0, center + half)}


def quantile(values: list[float], q: float) -> float | None:
    """Interpolasi linear (setara numpy 'linear')."""
    if not values:
        return None
    s = sorted(values)
    pos = (len(s) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def _binom_cdf(k: int, n: int, q: float) -> float:
    if k < 0:
        return 0.0
    if k >= n:
        return 1.0
    return sum(math.comb(n, i) * q ** i * (1 - q) ** (n - i) for i in range(k + 1))


def quantile_ci(values: list[float], q: float, alpha: float = 0.05) -> dict:
    """CI bebas distribusi untuk kuantil populasi dari statistik terurut x_(l)..x_(u).

    N ~ Bin(n, q); cakupan = P(l <= N <= u-1) >= 1-alpha. Batas = None bila n terlalu kecil
    sehingga batas tersebut tidak tersedia (CI terbuka di sisi itu).
    """
    n = len(values)
    est = quantile(values, q)
    if n == 0:
        return {"n": 0, "estimate": None, "lo": None, "hi": None, "coverage": None}
    s = sorted(values)
    lower_rank = 0
    for l in range(1, n + 1):
        if _binom_cdf(l - 1, n, q) <= alpha / 2:
            lower_rank = l
        else:
            break
    upper_rank = None
    for u in range(1, n + 1):
        if _binom_cdf(u - 1, n, q) >= 1 - alpha / 2:
            upper_rank = u
            break
    lo = s[lower_rank - 1] if lower_rank >= 1 else None
    hi = s[upper_rank - 1] if upper_rank is not None else None
    cov = None
    if lower_rank >= 1 and upper_rank is not None:
        cov = _binom_cdf(upper_rank - 1, n, q) - _binom_cdf(lower_rank - 1, n, q)
    return {"n": n, "estimate": est, "lo": lo, "hi": hi, "lower_rank": lower_rank or None,
            "upper_rank": upper_rank, "coverage": cov}
