"""Exact counterfactual profiles, US Treasury nominal coupon auctions.

Python >=3.10, standard library. Run after verify.py. No user-supplied data,
credentials or solver. Quantities in this file are integer $100 lots. Report
profiles as the classes whose separate withdrawals the SAME book can cover.
A ticket is one application of the marginal award rule.
"""
from collections import Counter
from hashlib import sha256
from itertools import combinations
from math import gcd
from pathlib import Path
import argparse
import csv
import io

from verify import read, Q, STEP, BASE

IDS = (0, 1, 2)
SUB = tuple(k for a in range(4) for k in combinations(IDS, a))
PIVOT = ('2023-09-19', '912810TU2')
CAP_CUT, CAP_NEAR, CAP_UP = 28641, 103438, 103575


def code(J):
    return ''.join('PDI'[t] for t in J) or '-'


def ceildiv(a, b):
    return -((-a) // b)


def info(x):
    assert x.o * 35 % (100 * STEP) == 0
    A = tuple(a // STEP for a in x.a)
    U = tuple((t-a) // STEP for a, t in zip(x.a, x.t))
    E = x.e // STEP
    B = x.o * 35 // (100 * STEP)
    assert min(A) > E and min(U) >= 0 and x.j * B >= Q
    return x.j, x.m, A, U, E, B


def partitions(n):
    for a in range(n + 1):
        for b in range(n - a + 1):
            yield a, b, n - a - b


def outer(x, J, N, counts=None, both=False):
    """Intersect scalar linear cuts. Empty interval ⇒ this profile is impossible.

    If counts are supplied, each class gets that many ticket slots. Otherwise
    only the common cap N applies. 'both' requires the ordinary two-sided
    rounding rule. Without it, arbitrary cuts after proration are allowed.
    """
    j, m, A, U, E, B = info(x)
    Y = [a-E for a in A]
    h, H = Q//2, max(m, Q//2)
    Z = sum(A)//2
    if counts is not None:
        assert sum(counts) == N
        K = max(1, (2*j*B+Q)//(2*Q))
        A = [min(a, n*K) for a, n in zip(A, counts)]
        U = [min(u, n*B) for u, n in zip(U, counts)]
    C = [min(j*u, m*a) for u, a in zip(U, A)]
    Z = min(Z, sum(A))
    lo = max([int(E == 0)] + [Y[i] for i in J])
    hi = min(sum(U), ((m+1)*Z - Q*E - 1)//(j-1))

    def cut(a, b):
        # Impose a*s <= b on an integer s, allowing either slope.
        nonlocal lo, hi
        if a > 0:
            hi = min(hi, b//a)
        elif a < 0:
            lo = max(lo, ceildiv(b, a))
        elif b < 0:
            hi = -1

    def cost(a, b):
        # a*s+b is one of the affine pieces defining the necessary
        # downward discrepancy, scaled by Q. Strict bounds have -1.
        cut((m+1)*a-Q, (m+1)*(N*H-b) - Q*m*E - 1)
        if both:
            cut(a, h*N-b)
            f = (m+1)*(h+H)
            cut(f*a-h*Q, h*((m+1)*H*N-Q*m*E)-f*b-1)

    for i in IDS:
        if i not in J:
            hi = min(hi, U[i]+Y[i]-1)
    for K in SUB:
        k = len(K)
        if all(i not in J for i in K):
            cut(k-1, sum(Y[i]-1 for i in K))
            cost(j*k, -sum(j*(Y[i]-1)+C[i] for i in K))
        if all(i in J for i in K):
            cut(1-k, sum(U[i] for i in IDS if i not in K)-sum(Y[i] for i in K))
            cost(j*(1-k), j*sum(Y[i] for i in K)-sum(C[i] for i in IDS if i not in K))
    return lo, hi


def balanced(x, J, slots):
    """Search only exact multiples of one proration period.

    A successful return is a constructive witness. A failed search makes
    NO exclusion claim. Every exclusion must have its own outer certificate.
    """
    j, m, A, U, E, B = info(x)
    g = gcd(j, Q)
    u, v = j//g, m//g
    h = B//(u+v)
    C = [min(a//u, w//v, n*h) for a, w, n in zip(A, U, slots)]
    Y = [ceildiv(a-E, v) for a in A]
    L = g*E+1
    for K in SUB:
        if not K or any(i not in J for i in K):
            continue
        d = sum(Y[i] for i in K) - sum(C[i] for i in IDS if i not in K)
        if len(K) == 1:
            if d > 0:
                return
            L = max(L, Y[K[0]])
        else:
            L = max(L, ceildiv(d, len(K)-1))
    if 2*u*L > sum(A) or L > sum(C):
        return
    high = [min(C[i], L-Y[i]) if i in J else C[i] for i in IDS]
    t = [0 if i in J else max(0, L-Y[i]+1) for i in IDS]
    if any(a>b for a, b in zip(t, high)) or sum(t)>L or sum(high)<L:
        return
    for i in IDS:
        t[i] += min(L-sum(t), high[i]-t[i])
    assert sum(t) == L
    # Each record gives class, award, unfilled amount and multiplicity.
    book = []
    for i, z in enumerate(t):
        n, r = divmod(z, h)
        if n:
            book.append((i, u*h, v*h, n))
        if r:
            book.append((i, u*r, v*r, 1))
    return book


def check(x, J, book, rule='exact'):
    j, m, A, U, E, B = info(x)
    awards, unused = [0]*3, [0]*3
    n = 0
    for i, k, w, r in book:
        assert i in IDS and k >= 1 and w >= 0 and r >= 1 and k+w <= B
        d = k+w
        floor_half = max(1, (2*j*d+Q-1)//(2*Q))
        ceil_half = max(1, (2*j*d+Q)//(2*Q))
        if rule == 'exact':
            assert Q*k == j*d
        elif rule == 'cuts':
            assert k <= floor_half
        elif rule == 'up':
            assert k == ceil_half
        else:
            assert rule == 'either' and floor_half <= k <= ceil_half
        awards[i] += r*k
        unused[i] += r*w
        n += r
    assert all(a<=b for a, b in zip(awards, A))
    assert all(a<=b for a, b in zip(unused, U))
    z, s = sum(awards), sum(unused)
    assert 2*z <= sum(A)
    assert (j-1)*(z+s) < Q*(z-E) <= j*(z+s)
    assert tuple(i for i in IDS if s-unused[i] >= A[i]-E) == J
    # Unconditional on how the rest of the book is split among bidders.
    # A block at the low yield crosses the 5% threshold. A second block
    # strictly below the stop crosses 50%. Above-stop residuals are free.
    assert 0 < ceildiv(sum(A), 20) < ceildiv(sum(A), 2) <= sum(A)-z
    return n, z, s


def boundary(x):
    """Sharp first additional joint profile in three models."""
    j, m, A, U, E, B = info(x)
    assert (x.date, x.cusip) == PIVOT
    assert (j, m, E, B) == (1645, 8355, 73, 45500000)
    assert A == (12002850, 32830000, 84600200)
    assert U == (173747150, 23410000, 28550000)
    Y = A[2]-E
    w = Y-U[1]
    assert ceildiv(w, B) == 2
    # For a class with n tickets, z-n <= max(0, j*y/m - delta).
    # Subtract lambda*y for I, use D's unfilled upper bound for D.
    from fractions import Fraction as F
    lam = F(j-1, m+1)
    mu = F(j, m)
    delta = 1 - F(Q, 2*m)
    rhs = (lam*Y + F(Q*E, m+1) - A[0]
           - max(0, mu*U[1]-delta) - max(0, (mu-lam)*U[2]-delta))
    others = rhs.numerator//rhs.denominator+1
    assert others == 28639
    print('Pivot D+I count strictly greater than', rhs, '=', float(rhs))
    assert CAP_CUT == others+2
    for rule, a, b, c, N in [('either', 139, 706, 420, CAP_NEAR),
                              ('up', 177, 899, 535, CAP_UP)]:
        assert b*j > a*m
        # A linear inequality for each ordinary P ticket. The maximum
        # recurs with a negative drift after j/g awards.
        adj = int(rule == 'up')
        assert max(a*((2*m*k+Q-adj)//(2*j))-b*k
                   for k in range(1, j//gcd(j,Q)+1)) == c
        assert ceildiv(a*w-b*A[0], c)+others == N
    common = [(1, 4609150, 23410000, 1), (2, 5621155, 28549997, 1),
              (2, 1, 0, 28637)]
    choices = {
        'cuts': [(0, 7484750, 38015250, 1), (0, 4518100, 23174877, 1)],
        'either': [(0, 25, 130, 1900), (0, 164, 836, 72898), (0, 78, 399, 1)],
        'up': [(0, 25, 130, 17707), (0, 202, 1029, 57228), (0, 119, 605, 1)]
    }
    for (rule, primary), N in zip(choices.items(), (CAP_CUT, CAP_NEAR, CAP_UP)):
        n, z, s = check(x, IDS, primary+common, rule)
        assert (n, z, s) == (N, 22261792, 113150124)
        print('First additional profile', PIVOT, rule, n, 'tickets. Cell slack',
              Q*(z-E)-(j-1)*(z+s), j*(z+s)-Q*(z-E))
        yield rule, primary+common


def csvtext(rows):
    out = io.StringIO()
    csv.writer(out, lineterminator='\n').writerows(rows)
    return out.getvalue()


def classify(xs):
    records = [('date', 'cusip', 'successes', 'status', 'minimum_if_small',
                'cuts_lower', 'cuts_upper', 'two_sided_lower', 'two_sided_upper')]
    tickets = [('date','cusip','successes','rule','class','award_lots','unused_lots','copies')]
    tally = Counter()
    marginal = [Counter() for _ in IDS]
    by_year = Counter()
    maxima = Counter()
    incompatible = []
    blocked = []
    for x in xs:
        key = (x.date, x.cusip)
        found = {}
        for J in SUB:
            lo, hi = outer(x, J, CAP_CUT-1)
            a, b = outer(x, J, CAP_UP-1, both=True)
            if key == PIVOT and J == IDS:
                for rule, book in boundary(x):
                    for i, z, w, n in book:
                        tickets.append((*key, code(J), rule, 'PDI'[i], z, w, n))
                status, need = 'boundary', ''
            elif lo > hi and a > b:
                status, need = 'excluded', ''
            else:
                status, need = 'small', None
                for k in range(1, 6):
                    for slots in partitions(k):
                        book = balanced(x, J, slots)
                        if book:
                            n, z, s = check(x, J, book)
                            assert n == k and lo <= s <= hi and a <= s <= b
                            need = n
                            break
                    if need:
                        break
                assert need, (key, J, (lo, hi), (a, b))
                # Ruling out one fewer slot rules out every smaller budget.
                if need > 1:
                    for slots in partitions(need-1):
                        l, r = outer(x, J, need-1, slots)
                        assert l > r, (key, J, slots, (l, r))
                for i, z, w, n in book:
                    tickets.append((*key, code(J), 'exact', 'PDI'[i], z, w, n))
                tally[J, need] += 1
                found[J] = need
            records.append((*key, code(J), status, need, lo, hi, a, b))
        assert () in found and min(found.values()) == 1
        mx = max(map(len, found))
        maxima[mx] += 1
        union = set().union(*found)
        if len(union) > mx:
            incompatible.append((*key, x.tenor, list(map(code, found))))
        for i in IDS:
            best = min((n for J,n in found.items() if i in J), default=0)
            marginal[i][best] += 1
            if not best:
                by_year[x.tenor, int(x.year>=2018), i] += 1
                if not x.guarantees[i]:
                    blocked.append((key, i))
            else:
                assert not x.guarantees[i]
    print('Profiles', len(records)-1, Counter(row[3] for row in records[1:]))
    print('Joint maximum', sorted(maxima.items()))
    print('Incompatible single exits', incompatible)
    print('Added single-exit certificates', len(blocked),
          Counter(i for _,i in blocked))
    print('Marginal counts by minimum tickets. 0 = excluded in plateau')
    for i in IDS:
        print('PDI'[i], sorted(marginal[i].items()))
    print('Paired tenors, in the order P, D, I, first then second window')
    tenors = (2, 3, 5, 7, 10, 30)
    for t in tenors:
        print(t, [by_year[t, v, i] for v in (0,1) for i in IDS])
    print('Six tenors', [sum(by_year[t,v,i] for t in tenors) for v in (0,1) for i in IDS])
    lines = [r'\newcommand{\ProfileRows}{%']
    for J in SUB:
        nums = [tally[J, k] for k in range(1, 6)]
        print('Joint profile', code(J), nums, sum(nums))
        lines.append(' & '.join([code(J) if J else 'None', *map(str, nums), str(sum(nums))]) + r'\\')
    lines.append('}')
    return {'profiles.csv': csvtext(records), 'witnesses.csv': csvtext(tickets),
            'profiles.tex': '\n'.join(lines)+'\n'}


def main():
    if not __debug__:
        raise SystemExit('Do not use -O.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export', type=Path)
    args = parser.parse_args()
    files = classify(read())
    if args.export:
        assert args.export.resolve() != BASE
        args.export.mkdir(exist_ok=True, parents=True)
    for name, body in files.items():
        if args.export:
            (args.export/name).write_text(body, encoding='utf8', newline='\n')
        else:
            assert (BASE/name).read_text(encoding='utf8') == body, name
        print(name, sha256(body.encode()).hexdigest())


if __name__ == '__main__':
    main()
