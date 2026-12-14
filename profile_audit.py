"""Independent verifier for the counterfactual profile certificates.

Reads only auctions.csv, profiles.csv and witnesses.csv. Does not import the
generators. Tests exclusions by convex minimization, not subset enumeration.
"""
from collections import defaultdict, Counter
from decimal import Decimal
from itertools import product
from pathlib import Path
import csv
import hashlib
import math

ROOT = Path(__file__).resolve().parent
NAMES = ('primary_dealer', 'direct_bidder', 'indirect_bidder')
CODES = [''.join(c for c,b in zip('PDI',bits) if b) or '-'
         for bits in product(range(2),repeat=3)]
Q = 10000
PIVOT = ('2023-09-19','912810TU2','PDI')


def rows(name):
    with (ROOT / name).open(encoding='utf8', newline='') as stream:
        yield from csv.DictReader(stream)


def parse(row):
    def lots(k):
        q, r = divmod(int(row[k]), 100)
        assert r == 0
        return q
    A = [lots(g+'_accepted') for g in NAMES]
    U = [lots(g+'_tendered')-a for g, a in zip(NAMES,A)]
    S = lots('offering_amt')-lots('fima_noncomp_accepted')-lots('noncomp_accepted')
    B = lots('max_comp_award')
    assert sum(A) == lots('comp_accepted') and 100*B == 35*lots('offering_amt')
    assert all(row[k] == '100' for k in ['min_bid_amt','multiples_to_bid'])
    assert row['fima_included'] == 'Yes' and row['soma_included'] == 'No'
    assert Decimal(row['low_yield']) < Decimal(row['avg_med_yield']) < Decimal(row['high_yield'])
    j = Decimal(row['allocation_pctage'])*100
    assert j == int(j)
    return A, U, sum(A)-S, B, int(j)


def exclusion(data, mask, N, counts=None, near=False):
    # Direct evaluation of the maximum violation of the scalar inequalities.
    # All terms are convex functions of integer total unused par. The minimum
    # of a convex sequence is found by comparing neighboring values.
    A, U, E, B, j = data
    m = Q-j
    Y = [a-E for a in A]
    h = Q//2
    H = max(h, m)
    Z = sum(A)//2
    if counts is not None:
        assert sum(counts) == N
        A = [min(a,n*max(1,(j*B+h)//Q)) for a,n in zip(A,counts)]
        U = [min(u,n*B) for u,n in zip(U,counts)]
    Z = min(Z,sum(A))
    C = [min(m*a,j*u) for a,u in zip(A,U)]
    lo = max([int(E == 0)] + [v for v,c in zip(Y,'PDI') if c in mask])
    hi = min(sum(U), ((m+1)*Z-Q*E-1)//(j-1))
    if hi < lo:
        return True

    def violation(s):
        low = [0 if c in mask else max(0,s+1-v) for c,v in zip('PDI',Y)]
        up = [min(u,s-v) if c in mask else u for c,u,v in zip('PDI',U,Y)]
        required = max(sum(max(0,j*t-z) for t,z in zip(low,C)),
                       j*s-sum(min(j*t,z) for t,z in zip(up,C)))
        err = max(max(l-u for l,u in zip(low,up)), sum(low)-s, s-sum(up),
                  (m+1)*(required-N*H)+Q*(m*E-s)+1)
        if near:
            err = max(err, required-h*N,
                      (m+1)*((h+H)*required-h*H*N)+h*Q*(m*E-s)+1)
        return err

    while lo < hi:
        mid = (lo+hi)//2
        if violation(mid+1) < violation(mid):
            lo = mid+1
        else:
            hi = mid
    return violation(lo) > 0


def witness(data, mask, book, rule):
    A,U,E,B,j = data
    awards = [0]*3
    bids = [0]*3
    n = 0
    for t in book:
        i = 'PDI'.index(t['class'])
        a,w,r = [int(t[k]) for k in ('award_lots','unused_lots','copies')]
        d = a+w
        assert 0 < a <= d <= B and r >= 1
        q,b = divmod(j*d, Q)
        rounded = max(1,q+int(2*b >= Q))
        if rule == 'cuts':
            assert a <= rounded
        elif rule == 'up':
            assert a == rounded
        elif rule == 'either':
            assert a == max(1,q+int(2*b > Q))  # one global ties-down rule
        else:
            assert rule == 'exact' and b == 0 and a == q
        awards[i] += r*a
        bids[i] += r*d
        n += r
    lower = [a-u for a,u in zip(A,awards)]
    higher = [u+a-d for u,a,d in zip(U,awards,bids)]
    assert min(lower+higher) >= 0 and 2*sum(lower) >= sum(A)
    S = sum(A)-E
    R = S-sum(lower)
    assert 0 < R <= sum(bids)
    assert -((-Q*R)//sum(bids)) == j
    through = [l+b for l,b in zip(lower,bids)]
    ans = ''.join(c for c,v in zip('PDI',through) if sum(through)-v>=S) or '-'
    assert ans == mask
    return n


def pivot_check(data):
    A,U,E,B,j = data
    m = Q-j
    from fractions import Fraction as F
    Y = A[2]-E
    w = Y-U[1]
    assert B < w <= 2*B
    # Bound z_D-n_D and z_I-n_I-lambda*y_I independently.
    d = F(2*m-Q,2*m)
    s = F(j-1,m+1)
    alpha = max(F(0),F(j*U[1],m)-d)
    beta = max(F(0),(F(j,m)-s)*U[2]-d)
    bound = s*Y+F(Q*E,m+1)-A[0]-alpha-beta
    assert 28638 < bound < 28639
    # Alternate verification by bid size, rather than award size.
    for up,b,c,r,required in [(0,139,706,420,74799),(1,177,899,535,74936)]:
        # For later periods the minimum award may cease to bind. For this
        # check use the untruncated rounding rule in the first period.
        per = Q//math.gcd(j,Q)
        def gain(d):
            k = (2*j*d+Q-1+up)//(2*Q)
            return b*(d-k)-c*k
        assert b*(Q-j) < c*j
        assert max(gain(i) for i in range(1,per+1)) <= r
        assert (required-1)*r < b*w-c*A[0] <= required*r


def main():
    if not __debug__:
        raise SystemExit('Use Python without -O.')
    assert hashlib.sha256((ROOT/'auctions.csv').read_bytes()).hexdigest() == (
        '024bd6874e9edf01a858f0a0ec3bfdf24a536a072362cff8c73f2fa5b117c70b')
    auctions = {(r['auction_date'],r['cusip']):parse(r) for r in rows('auctions.csv')}
    # Additional ordinary-rounding example in the single-exit section.
    feb = ('2018-02-21', '9128284A5')
    data = auctions[feb]
    A,U,E,B,j = data
    assert j == 4530 and (A[2]-E, U[1], A[0]) == (202598466,16500000,102284300)
    assert max(4*((2*(Q-j)*k+Q)//(2*j))-5*k for k in range(1,454)) == 3
    assert (4*(A[2]-E-U[1])-5*A[0]+2)//3 == 77657455
    demo = [('P',1,2,71500743),('P',5,7,6156711),('P',2,3,1),
            ('D',13664534,16500000,1),('I',1,0,51766702)]
    book = [dict(zip(('class','award_lots','unused_lots','copies'),row)) for row in demo]
    assert witness(data, 'DI', book, 'up') == 77657456+51766702
    assert witness(data, 'DI', book, 'either') == 77657456+51766702
    print('Additional February 2018 book verified. Minimum among survivors 77,657,456.')
    assert len(auctions) == 1220
    tests = {(*k,J) for k in auctions for J in CODES}
    books = defaultdict(list)
    for t in rows('witnesses.csv'):
        books[t['date'],t['cusip'],t['successes'],t['rule']].append(t)
    counts = Counter()
    feasible = defaultdict(list)
    for rec in rows('profiles.csv'):
        key = rec['date'], rec['cusip'], rec['successes']
        tests.remove(key)
        data, mask = auctions[key[:2]], key[-1]
        if key == PIVOT:
            assert rec['status'] == 'boundary'
            pivot_check(data)
            for rule,n in [('cuts',28641),('either',103438),('up',103575)]:
                assert witness(data,mask,books.pop((*key,rule)),rule) == n
                counts['boundary books'] += 1
        elif rec['status'] == 'small':
            n = witness(data,mask,books.pop((*key,'exact')),'exact')
            assert n == int(rec['minimum_if_small']) and 1 <= n <= 5
            feasible[key[:2]].append((mask,n))
            counts['small books'] += 1
            for i in range(n):
                for k in range(n-i):
                    assert exclusion(data, mask, n-1, (i,k,n-i-k-1)), (key,n,i,k)
                    counts['smaller-slot exclusions'] += 1
        else:
            assert rec['status'] == 'excluded'
            assert exclusion(data,mask,28640), key
            assert exclusion(data,mask,103574,near=True), key
            counts['large-budget exclusions'] += 2
    assert not tests and not books
    assert all(min(n for _,n in feasible[key]) == 1 for key in auctions)
    mx = Counter(max(len(t.strip('-')) for t,_ in feasible[key]) for key in auctions)
    short = [sum(all(c not in t for t,_ in feasible[key]) for key in auctions) for c in 'PDI']
    print('Independent check with integer convex minimization', dict(counts))
    print('Maximum number of separately coverable exits on one book', sorted(mx.items()))
    print('Shortfalls, P/D/I', short)
    assert mx == {0:280,1:319,2:493,3:128} and short == [868,323,776]
    print('All 9,760 profile certificates verified.')


if __name__ == '__main__':
    main()
