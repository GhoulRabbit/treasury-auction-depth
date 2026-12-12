"""Replicate the tables, scores and figure using the archived US Treasury extract.
Requires Python 3.10+, no third-party packages, no network. Do not use -O.
Dollar bounds use exact rational arithmetic. Scores and summaries use floats.
The phase calculations are conditional stress diagnostics, not observed bids.
"""
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal
from dataclasses import dataclass
from functools import lru_cache
from collections import Counter,defaultdict
import argparse,csv,hashlib,io,itertools,json,math,statistics,sys
Q=10_000
STEP=100
G=('primary_dealer','direct_bidder','indirect_bidder')
TENORS=(2,3,5,7,10,20,30)
BASE=Path(__file__).resolve().parent
def avg(seq):return statistics.fmean(seq)
def med(seq):return statistics.median(seq)
def scaled(s,b):
    x=Decimal(s)*b
    assert x==int(x)
    return int(x)
def f(x):return format(float(x),'.9f')
def ratio(j,q=Q):
    # Maximum submitted/awarded, allowing either direction on an exact half.
    x,y=1,1
    for k in range(1,j//math.gcd(j,q)+1):
        d=(2*k+1)*q//(2*j)
        if d*y>x*k:x,y=d,k
    return F(x,y)
ratio=lru_cache(None)(ratio)
def project(a,t,j,e,q=Q,med_cap=True,lot=True,phase=True):
    # Box and total capacity for the closure of the divisible-ticket model.
    A=sum(a)
    z=F(A,2) if med_cap else F(A)
    r=ratio(j,q)-1 if lot else None
    b=[min(T-v,r*v) if lot else F(T-v) for v,T in zip(a,t)]
    total=sum(b)
    if lot:total=min(total,r*z)
    if phase:total=min(total,((q-j+1)*z-q*e)/(j-1))
    assert min(b)>=0 and total>=0
    return b,total
def support(b,u,v):
    """sup sum v_i*y_i for nonnegative weights v."""
    gain=F(0)
    for score,cap in sorted(zip(v,b),reverse=True):
        if score<=0:break
        c=min(u,cap)
        gain+=score*c;u-=c
    return gain
def maxret(a,b,u,v):
    return sum(x*y for x,y in zip(a,v))+support(b,u,v)
def drop(a,b,u,i):return sum(a)-a[i]+min(u,sum(b)-b[i])
@dataclass
class Auction:
    date:str
    cusip:str
    tenor:int
    j:int
    o:int
    n:int
    a:list
    t:list
    spread:int
    def __post_init__(self):
        self.e=sum(self.a)+self.n-self.o
        self.year=int(self.date[:4])
        self.s=self.o-self.n
        self.m=Q-self.j
        self.cover=(sum(self.t)+self.n)/self.o
        self.cap,self.u=project(self.a,self.t,self.j,self.e)
        self.hmax=float((self.u+self.e)/self.o)
        self.guarantees=[drop(self.a,self.cap,self.u,i)<self.s for i in range(3)]
        assert self.u>0 and self.hmax>0
        assert 1<self.j<Q and self.s>0 and self.e>=0
        assert self.spread>=1
    def score(self,t,e=None):
        """t = stress as a fraction of offering; e = adjusted dollar excess."""
        v=(self.e if e is None else e)/(self.o*t)
        m=self.m
        if (m+1)*v<=1:return (2*m+1)*v
        if m*v>=1:return 1.
        return 1+m*(1-m*v)
    def envelope(self,t,B):
        lo=max(0,self.e-B)
        hi=self.e+B
        v=[self.score(t,k) for k in (lo,hi)]
        if lo*(self.m+1)<=self.o*t<=hi*(self.m+1):
            v.append((2*self.m+1)/(self.m+1))
        return min(v),max(v)
    def lower(self,B):return (self.m+1)*max(0,self.e-B)/self.o
    def grid(self,B):
        # Bound on the distance of a uniform grid law to the continuous law.
        return min(1.,STEP/max(1,self.e-B))
def read():
    raw=(BASE/'auctions.csv').read_bytes()
    meta=json.loads((BASE/'sources.json').read_text(encoding='utf8'))
    assert hashlib.sha256(raw).hexdigest()==meta['sha256']
    print('Source SHA-256',meta['sha256'])
    print('Screen',meta['counts'])
    L=[]
    for r in csv.DictReader(io.StringIO(raw.decode('utf8'))):
        assert r['security_type'] in ('Note','Bond') and r['auction_format']=='Single-Price'
        assert r['soma_included']==r['inflation_index_security']==r['floating_rate']=='No'
        assert r['fima_included']=='Yes' and int(r['allocation_pctage_decimals'])==2
        assert all(int(r[k])==STEP for k in ['min_bid_amt','min_to_issue','multiples_to_bid','multiples_to_issue'])
        term=r['security_term']
        yr=int(term.split('-')[0])+int('Month' in term)
        assert yr in TENORS and ('Month' not in term or term.endswith(('10-Month','11-Month')))
        a=[int(r[g+'_accepted']) for g in G]
        t=[int(r[g+'_tendered']) for g in G]
        o=int(r['offering_amt'])
        n=int(r['noncomp_accepted'])+int(r['fima_noncomp_accepted'])
        sma=int(r['soma_accepted'])
        assert sum(a)==int(r['comp_accepted']) and sum(t)==int(r['comp_tendered'])
        assert sum(a)+n+sma==int(r['total_accepted'])
        assert sum(t)+n+sma==int(r['total_tendered'])
        assert int(r['max_comp_award'])==o*35//100
        assert all(v%STEP==0 for v in a+t+[n,sma,o])
        assert all(0<y<=z for y,z in zip(a,t))
        high,mid,low=(scaled(r[k],1000) for k in ['high_yield','avg_med_yield','low_yield'])
        assert low<mid<high
        j=scaled(r['allocation_pctage'],100)
        L.append(Auction(r['auction_date'],r['cusip'],yr,j,o,n,a,t,high-mid))
    assert len(L)==len({(x.date,x.cusip) for x in L})==1220
    assert all(sum(x.year==t and x.tenor==k for x in L)==12
               for t in range(2010,2026) for k in TENORS if k!=20)
    print('Tenors',dict(sorted(Counter(x.tenor for x in L).items())))
    print('Dates',L[0].date,L[-1].date,'min,max j',min(x.j for x in L),max(x.j for x in L))
    print('Excess dollars min median max zeros',min(x.e for x in L),med(x.e for x in L),
          max(x.e for x in L),sum(x.e==0 for x in L))
    return L
def bounds(L):
    output=io.StringIO()
    w=csv.writer(output,lineterminator='\n')
    w.writerow(['date','cusip','tenor','j','competitive_target','excess_usd','kappa','rejected_at_stop_cap',
      *[g+'_box' for g in G],*[g+'_exit_max_capacity' for g in G],
      *[g+'_exit_strict_shortfall' for g in G],'max_headroom_pct','floor_pct_B1000',
      'depth_score_pct','headroom_score_pct','coverage_score_1pct','coverage_lo_B1000','coverage_hi_B1000'])
    rules=defaultdict(lambda:[0]*3)
    eq=[0]*3
    severity=defaultdict(list)
    sizes=(F(1,4),F(1,2),F(3,4),F(1))
    frac=defaultdict(lambda:[0]*3)
    examples=[]
    for x in L:
        a,t,j,e,s=x.a,x.t,x.j,x.e,x.s
        for name,me,lot,ph in [('Tendered',False,False,False),('Lots only',False,True,False),
            ('Lots and median',True,True,False),('Rate and lots',False,True,True),('Rate and median',True,False,True),
            ('All restrictions',True,True,True)]:
            b,u=project(a,t,j,e,med_cap=me,lot=lot,phase=ph)
            for i in range(3):rules[name][i]+=int(drop(a,b,u,i)<s)
        b,u=x.cap,x.u
        mx=[drop(a,b,u,i) for i in range(3)]
        for i in range(3):
            eq[i]+=int(mx[i]==s)
            if mx[i]<s:severity[i].append(100*float(s-mx[i])/x.o)
            for r in sizes:
                left=[F(1)-r*int(k==i) for k in range(3)]
                val=maxret(a,b,u,left)
                if r==1:assert val==mx[i]
                frac[r][i]+=int(val<s)
        if x.date in ('2025-12-23','2012-07-11'):
            examples.append((x.date,j,e,str(ratio(j)),[float(v) for v in mx],float(u),float(x.hmax)))
        w.writerow([x.date,x.cusip,x.tenor,j,s,e,str(ratio(j)),str(u),*map(str,b),
          *map(str,mx),*map(int,x.guarantees),f(x.hmax*100),f(x.lower(1000)*100),
          f(100*Q*2*e/x.o),f(100*(2*x.m+1)*e/x.o),f(x.score(.01)),*map(f,x.envelope(.01,1000))])
    assert rules['All restrictions']==[sum(x.guarantees[i] for x in L) for i in range(3)]
    print('Guaranteed same-yield shortfall counts by information set',dict(rules))
    print('Six-tenor average competitive award shares')
    for key,R in groups(L)[2:4]:
        print(key,[round(100*avg(x.a[i]/sum(x.a) for x in R),4) for i in range(3)])
    print('Post-minus-pre counts',[(k,[sum((1 if x.year>=2018 else -1)*int(x.guarantees[j]) for x in L if x.tenor==k) for j in range(3)]) for k in TENORS if k!=20])
    print('Dollars offered',sum(x.o for x in L))
    print('At exact boundary',eq,'median guaranteed gap among strict cases, % offered',
          [round(med(severity[i]),4) for i in range(3)])
    print('Proportional removal fractions',dict(frac))
    print('Examples',examples)
    return output.getvalue(),rules,frac
def updates():
    return (.001,.0025,.005,.01,.02,.05,.1)
def groups(L):
    allsix=[x for x in L if x.tenor!=20]
    return [('All',L),('Six',allsix),('2010--17',[x for x in allsix if x.year<2018]),
             ('2018--25',[x for x in allsix if x.year>=2018])]+[
             (f'{k}-year',[x for x in L if x.tenor==k]) for k in TENORS]
def rank(x):return x.date,x.cusip
def information(L):
    g=groups(L)
    print('GROUP, n, mean excess dollars, mean offering in $bn, mean D in $m, mean D/O %, H/O %, cap1 %, naive H/O cap1 % floor and upper')
    results={}
    for label,R in g:
        z=[len(R),avg(x.e for x in R),avg(x.o/1e9 for x in R),avg(2*Q*x.e/1e6 for x in R),
           avg(200*Q*x.e/x.o for x in R),avg(100*(2*x.m+1)*x.e/x.o for x in R),
           avg(100*x.score(.01) for x in R),avg(100*min(x.e/x.o/.01,1) for x in R),
           avg(100*min(x.hmax/.01,1) for x in R)]
        print(label,*[round(k,4) for k in z]);results[label]=z
    ts=updates()
    curve={}
    print('Additional supply (%); mean fraction covered (%), all, early, late, bounds conditional on B=1000, max feasible')
    for t in ts:
        s=[avg(100*x.score(t) for x in g[k][1]) for k in [0,2,3]]
        s+=[100*avg(min(1,x.lower(1000)/t) for x in L),100*avg(min(1,x.hmax/t) for x in L)]
        curve[t]=s
        print(t*100,*[round(v,4) for v in s])
    print('Sensitivity B; mean floor coverage, score envelopes at 1%, grid discrepancy cap, mean headroom sensitivity lower and upper %')
    sens={}
    for B in (0,100,500,1000,2500,5000,10000):
        s=[avg(100*min(1,x.lower(B)/.01) for x in L)]
        s.extend(avg(100*x.envelope(.01,B)[j] for x in L) for j in range(2))
        s.append(avg(100*x.grid(B) for x in L))
        s.extend(avg(100*(2*x.m+1)*max(0,x.e+rr*B)/x.o for x in L) for rr in (-1,1))
        s.extend([sum(x.lower(B)>=.01 for x in L),sum(x.lower(B)>=.05 for x in L)])
        print(B,*[round(v,4) for v in s]);sens[B]=s
    print('Floor vs upper at B=0',sum(x.lower(0)>x.hmax for x in L),
          'adjusted floor violations',sum(x.lower(1000)>x.hmax for x in L))
    print('Terminal digits j, excess $100', [sum(x.j%10==v for x in L) for v in range(10)],
           [sum((x.e//100)%10==v for x in L) for v in range(10)])
    print('Diagnostic for a coarsened reporting grid; stress relative to tie volume')
    coarse={}
    for tick in (10,50,100,500):
        def pseudo(x,t):
            J=(x.j+tick-1)//tick
            m=Q//tick-J
            u=(J*tick-x.j+.5)/tick
            y=u*tick/Q
            return ((m+1)*min(1,(m+1)*y/t)-m*min(1,m*y/t))
        H=[(tick*((x.j+tick-1)//tick)-x.j+.5)/tick for x in L]
        err=[avg(100*(pseudo(x,t)-min(1,(x.m+.5)/Q/t)) for x in L) for t in (.1,.25,.5,.75,1.)]
        row=[avg(H),*err]
        print(tick,*[round(v,5) for v in row]);coarse[tick]=row
    return results,curve,sens,coarse
def prediction(L):
    # Historical score comparison, conditional on the features. Full-sample
    # placement is descriptive only. Forecasts use the earlier eight years.
    data=[x for x in L if x.tenor!=20]
    train=[x for x in data if x.year<2018];test=[x for x in data if x.year>=2018]
    out=io.StringIO();w=csv.writer(out,lineterminator='\n')
    w.writerow(['date','cusip','term','target','feature','tenor_prediction','signal_prediction',
                'coverage_score','improvement','improvement_lo_B1000','improvement_hi_B1000'])
    rows=[]
    print('Prediction improvements (x 1000): comparator tenor-only. B=1000 sensitivity. Years with positive averages.')
    for t in (.005,.01,.02):
        for key in ('spread','cover','m'):
            gains=[]
            for k in TENORS:
                if k==20:continue
                pre=[x for x in train if x.tenor==k]
                pm=med(getattr(x,key) for x in pre)
                low=lambda x:getattr(x,key)<=pm
                z=lambda S:min(1.,max(0.,avg(x.score(t) for x in S)))
                f0=z(pre);est={b:z([x for x in pre if low(x)==b]) for b in (True,False)}
                for x in test:
                    if x.tenor!=k:continue
                    f1=est[low(x)]
                    change=lambda y:(f0-f1)*(f0+f1-2*y)
                    lo,hi=sorted(map(change,x.envelope(t,1000)))
                    v=change(x.score(t))
                    assert lo<=v+1e-12 and v<=hi+1e-12
                    gains.append((x.year,v,lo,hi,f0,f1,low(x)))
                    w.writerow([x.date,x.cusip,k,t,key,*map(f,(f0,f1,x.score(t),v,lo,hi))])
            yearly=[avg(z[1] for z in gains if z[0]==y) for y in range(2018,2026)]
            row=[t,key,*[1000*avg(z[j] for z in gains) for j in (1,2,3)],
                 sum(k>0 for k in yearly),100*avg(x[5] for x in gains if x[6]),
                 100*avg(x[5] for x in gains if not x[6])]
            rows.append(row)
            print(t,key,*[round(v,3) for v in row[2:]],'years',*[round(1000*y,2) for y in yearly])
    return rows,out.getvalue()
def tests():
    def awards(d,j,q):
        b,r=divmod(d*j,q)
        return set(max(1,k) for k in ([b,b+1] if 2*r==q else [b+(2*r>q)]))
    # Validate the one-period formula beyond the first period by enumeration.
    tariff=0
    for q in range(3,32):
        for j in range(1,q):
            best=max(F(d,k) for d in range(1,4*q+1) for k in awards(d,j,q))
            assert best==ratio(j,q)>=F(q,j)
            tariff+=1
    micro=0
    # Generate microbooks, solve the auction, then check the projected set
    # using only public totals. The sample conditions E>=0 and median below
    # stop are imposed before the test, as in the paper.
    lots=[(d,) for d in range(1,7)]+list(itertools.combinations_with_replacement(range(1,5),2))
    for q in (7,10,20):
        for g,h in itertools.product(lots,repeat=2):
            d=sum(g)+sum(h)
            for r in range(1,d):
                j=(q*r+d-1)//d
                if j<=1 or j==q:continue
                for z in itertools.product(*(awards(k,j,q) for k in g+h)):
                    alpha=[sum(z[:len(g)]),sum(z[len(g):])]
                    E=sum(z)-r
                    if E<0:continue
                    low=[1+sum(h),sum(g)+1]
                    a=[x+y for x,y in zip(alpha,low)]
                    y=[sum(g)-alpha[0],sum(h)-alpha[1]]
                    t=[a[0]+y[0]+1,a[1]+y[1]+2]
                    assert 2*sum(alpha)<=sum(a)
                    b,u=project(a,t,j,E,q)
                    assert all(v<=c for v,c in zip(y,b)) and sum(y)<=u
                    truth=d-r
                    assert truth==E+sum(y)
                    drift=F(sum(z))-F(j*d,q)
                    assert 0<=E-drift<F(d,q) and truth>(q-j+1)*(E-drift)
                    micro+=1
    # Invert the continuous projection and check support against all vertices.
    inv=0;poly=0
    for j in range(2,10):
        for e in (0,1,2):
            a=[3,4,6];t=[7,9,9];q=10
            if (q-j+1)*sum(a)<=2*q*e:continue
            b,u=project(a,t,j,e,q)
            vertices=set()
            for v in itertools.product(*[(F(0),x) for x in b]):
                if sum(v)<=u:vertices.add(v)
                for i in range(3):
                    z=list(v);z[i]=u-(sum(v)-v[i])
                    if 0<=z[i]<=b[i]:vertices.add(tuple(z))
            for v in vertices:
                y=sum(v)
                if y+e==0:continue
                lo=max(y/(ratio(j,q)-1),((j-1)*y+q*e)/(q-j+1))
                hi=min(F(sum(a),2),(j*y+q*e)/(q-j))
                assert lo<=hi
                z=(lo+hi)/2
                assert z>=e and (j-1)*(z+y)<=q*(z-e)<=j*(z+y)
                alpha=[w/(ratio(j,q)-1) for w in v]
                rem=z-sum(alpha)
                for i in range(3):
                    take=min(rem,a[i]-alpha[i]);alpha[i]+=take;rem-=take
                assert rem==0 and all(w<=(ratio(j,q)-1)*x for w,x in zip(v,alpha))
                inv+=1
            for direction in itertools.product(range(4),repeat=3):
                assert support(b,u,direction)==max(sum(x*w for x,w in zip(direction,v)) for v in vertices)
                poly+=1
    # Integrate both continuous piecewise linear sides exactly by trapezoids.
    scores=0
    for m,l,t in itertools.product([0,1,4,67,1000],range(1,11),range(1,30)):
        cap=lambda v:min(F(1),F(v,t))
        fun=lambda x:(m+1)*cap((m+1)*x)-m*cap(m*x)
        truth=lambda x:cap(m*l+x)
        points={F(0),F(l),F(t,m+1),F(t-m*l)}
        if m:points.add(F(t,m))
        a=sorted(x for x in points if 0<=x<=l)
        area=lambda fn:sum((z-y)*(fn(y)+fn(z))/2 for y,z in zip(a,a[1:]))
        assert area(fun)==area(truth)
        assert all(0<=fun(x)<=2 for x in a)
        scores+=1
    print('Rate grids, discrete microbooks, inverse witnesses, support comparisons, exact score integrals',
          tariff,micro,inv,poly,scores)

def render(rules,frac,results,curve,sens,coarse,pred,L):
    lines=['% All numeric rows and plotted coordinates regenerated by verify.py.']
    def macro(name,rows):
        lines.append(r'\newcommand{'+chr(92)+name+'}{%')
        lines.extend(' & '.join(map(str,r))+r' \\' for r in rows)
        lines.append('}')
    macro('RestrictionRows',[[k,*v] for k,v in rules.items()])
    macro('RemovalRows',[[str(int(100*r))+r'\%',*v] for r,v in frac.items()])
    mx=[]
    for key,R in groups(L):
        mx.append([key,len(R),*[sum(x.guarantees[i] for x in R) for i in range(3)]])
    macro('TenorExits',mx)
    macro('GroupDepth',[[k,r[0],f'{r[2]:.2f}',f'{r[1]:.0f}',f'{r[3]:.1f}',*[f'{x:.2f}' for x in r[4:7]]] for k,r in results.items()])
    macro('StressCurve',[[f'{100*t:g}',*[f'{v:.2f}' for v in r]] for t,r in curve.items()])
    macro('NoiseBounds',[[k,*[f'{v:.2f}' for v in r[:4]],f'{r[4]:.3f}',f'{r[5]:.3f}',*r[6:]] for k,r in sens.items()])
    macro('CoarseGrid',[[k,f'{v[0]:.4f}',*[f'{z:.2f}' for z in v[1:]]] for k,v in coarse.items()])
    labels={'spread':'Yield gap','cover':'Tender ratio','m':'Unfilled rate'}
    macro('PredictionRows',[[f'{100*t:g}',labels[name],f'{v:.2f}',f'{lo:.2f}',f'{hi:.2f}',n]
                            for t,name,v,lo,hi,n,_,__ in pred])
    for key,R in groups(L)[2:4]:
        assert len(R)==576
        nm='Early' if key.startswith('2010') else 'Late'
        lines.append(r'\newcommand{\Curve'+nm+'}{'+' '.join(
            f'({i/10:.1f},{100*avg(x.score(i/1000) for x in R):.6f})' for i in range(1,101))+'}')
    return '\n'.join(lines)+'\n'
def main():
    if not __debug__:raise SystemExit('Run Python without -O.')
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--export',type=Path)
    args=p.parse_args()
    L=read()
    out,rules,frac=bounds(L)
    info=information(L)
    pred,scores=prediction(L)
    table=render(rules,frac,*info,pred,L)
    files={'bounds.csv':out,'evaluation.csv':scores,'tables.tex':table}
    if args.export:
        assert args.export.resolve()!=BASE
        args.export.mkdir(exist_ok=True)
        for k,v in files.items():(args.export/k).write_text(v,encoding='utf8',newline='\n')
    else:
        for k,v in files.items():
            assert (BASE/k).read_text(encoding='utf8')==v,k
            print(k,'exact text match',hashlib.sha256(v.encode()).hexdigest())
        tests()
        print('All checks passed. The phase law and rounding budget are sensitivity assumptions.')
if __name__=='__main__':main()
