"""Small, dependency-free statistics for benchmark reports."""
import math
import statistics


def wilson(k, n, z=1.959963984540054):
    """Wilson score interval for k successes in n trials (95% by default). None if n == 0."""
    if not n:
        return None
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


def proportion(flags):
    """{'k','n','p','lo','hi'} for a list of booleans."""
    n = len(flags)
    k = sum(1 for f in flags if f)
    ci = wilson(k, n)
    return {"k": k, "n": n, "p": (k / n) if n else None,
            "lo": ci[0] if ci else None, "hi": ci[1] if ci else None}


def distribution(xs):
    """Median and quartiles of a list of numbers; None values are dropped."""
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return {"n": 0, "median": None, "q1": None, "q3": None, "min": None, "max": None}
    if len(xs) == 1:
        q1 = q3 = xs[0]
    else:
        q1, _, q3 = statistics.quantiles(xs, n=4, method="inclusive")
    return {"n": len(xs), "median": statistics.median(xs), "q1": q1, "q3": q3, "min": xs[0], "max": xs[-1]}
