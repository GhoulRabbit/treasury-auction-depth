"""Optional independent distribution-channel check. Downloads TreasuryDirect
issue-date cohorts over the window and one year beyond, then compares the
Fiscal Data auction-date sample. No private keys or paid data are required."""
import urllib.request as ur
import json,sys,csv,time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
def url(k,y):
    return 'https://www.treasurydirect.gov/TA_WS/securities/search?format=json&type='+k+'&startDate='+str(y)+'-01-01&endDate='+str(y)+'-12-31'
def req(pair):
    k,y=pair
    path=Path(f'td{k}{y}.json')
    if path.is_file():return json.loads(path.read_bytes())
    for att in range(3):
        try:
            with ur.urlopen(ur.Request(url(k,y),headers={'User-Agent':'public auction study/1.0'}),timeout=45) as f:
                body=f.read()
            d=json.loads(body)
            assert 0<len(d)<250
            path.write_bytes(body)
            return d
        except Exception as e:
            if att==2:raise
            time.sleep(2**att)
def download():
    cohort={}
    with ThreadPoolExecutor(2) as pool:
        for batch in pool.map(req,[(k,y) for y in range(2010,2027) for k in ['Note','Bond']]):
            for x in batch:
                key=x['competitiveAuctionCloseDate'][:10],x['cusip']
                assert key not in cohort
                cohort[key]=x
    return cohort
mapping={
    'security_type':'type','allocation_pctage':'allottedAtHighYieldPercentage',
    'high_yield':'highYield','avg_med_yield':'medianYield','low_yield':'lowYield',
    'primary_dealer_accepted':'primaryDealersCompetitiveParAwarded',
    'primary_dealer_tendered':'primaryDealersCompetitiveParRecognized',
    'direct_bidder_accepted':'directBiddersCompetitiveParAwarded',
    'direct_bidder_tendered':'directBiddersCompetitiveParRecognized',
    'indirect_bidder_accepted':'indirectBiddersCompetitiveParAwarded',
    'indirect_bidder_tendered':'indirectBiddersCompetitiveParRecognized',
    'comp_accepted':'subtotalCompetitiveParAwardedInsideOfOfferingAmount',
    'comp_tendered':'subtotalCompetitiveParRecognizedInsideOfOfferingAmount',
    'offering_amt':'offeringAmount','fima_noncomp_accepted':'fimaNoncompetitiveParAwarded',
    'soma_accepted':'somaNoncompetitiveParAwarded','min_to_issue':'minimumToIssueAmount',
    'min_bid_amt':'minimumToBidAmount','multiples_to_bid':'multipleToBidAmount',
    'total_accepted':'grandTotalParAwarded','total_tendered':'grandTotalParRecognized'}
def chk(data):
    td=download()
    missing=[];different=[]
    for a in data:
        key=a['auction_date'],a['cusip']
        b=td[key]
        for k,f in mapping.items():
            if b[f]=='':
                missing.append((key,k,a[k]))
            elif (a[k]!=b[f] if k=='security_type' else Decimal(a[k])!=Decimal(b[f])):
                different.append((key,k,a[k],b[f]))
        if int(b['subtotalNoncompetitiveParAwardedInsideOfOfferingAmount'])!=int(a['noncomp_accepted'])+int(a['fima_noncomp_accepted']):
            different.append((key,'noncompetitive'))
    if missing or different:raise ValueError(('Source updates or schema changes',missing[:5],different[:5]))
    print('auctions / common columns / field comparisons',len(data),len(mapping)+1,len(data)*(len(mapping)+1))
if __name__=='__main__':
    if not __debug__:raise SystemExit('Use Python without -O.')
    with Path(__file__).with_name('auctions.csv').open(encoding='utf8') as f:chk(list(csv.DictReader(f)))
