"""One-sided 95% exact lower bound for independent pass/fail trials."""
import argparse
from math import exp, fsum, lgamma, log, log1p


def lower95(passed, total):
    """Clopper-Pearson lower endpoint for a single predeclared population."""
    if type(total) is not int or type(passed) is not int or not 0 <= passed <= total or total == 0:
        raise ValueError("expected integer counts with 0 <= passed <= total and total > 0")
    if passed == 0:
        return 0.
    if passed == total:
        return .05 ** (1 / total)
    # Sum the shorter tail in log space term by term.
    upper = total - passed + 1 <= passed
    indices = range(passed, total + 1) if upper else range(passed)
    coeff = [lgamma(total+1) - lgamma(i+1) - lgamma(total-i+1) for i in indices]
    lo, hi = 0., 1.
    for _ in range(60):
        p = (lo + hi) / 2
        if p == lo or p == hi:
            break
        a, b = log(p), log1p(-p)
        tail = fsum(exp(c + i*a + (total-i)*b) for i, c in zip(indices, coeff))
        if (tail if upper else 1-tail) < .05:
            lo = p
        else:
            hi = p
    return lo


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("passed", type=int)
    parser.add_argument("total", type=int)
    args = parser.parse_args()
    try:
        print(f"one-sided 95% lower bound: {lower95(args.passed, args.total):.8%}")
    except ValueError as exc:
        parser.error(str(exc))
