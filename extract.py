"""Build a snapshot of public US Treasury auctions, 2010-2025.
Default reads yearly rawYYYY.json from --cache. --retrieve makes public GETs.
Rebuilt files go in a separate directory. No API key is needed.
"""
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from hashlib import sha256
from collections import Counter
import json, csv, io, argparse, time
URL='https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query'
fields='cusip security_type security_term auction_date original_security_term auction_format allocation_pctage allocation_pctage_decimals avg_med_yield high_yield low_yield max_comp_award min_bid_amt min_to_issue multiples_to_bid multiples_to_issue offering_amt comp_accepted comp_tendered fima_included fima_noncomp_accepted noncomp_accepted soma_included soma_accepted total_accepted total_tendered inflation_index_security floating_rate reopening primary_dealer_accepted primary_dealer_tendered direct_bidder_accepted direct_bidder_tendered indirect_bidder_accepted indirect_bidder_tendered pdf_filenm_comp_results'.split()
def url(y):
    return URL+'?'+urlencode({'filter':f'auction_date:gte:{y}-01-01,auction_date:lte:{y}-12-31','fields':','.join(fields),'sort':'auction_date,cusip','page[size]':1000},safe=',:[]')
special={'2019-06-21':'9128286T2','2021-12-02':'912810TC2'}
def get(year):
    for trial in range(3):
        try:
            with urlopen(Request(url(year),headers={'User-Agent':'Treasury auction study/1.0'}),timeout=60) as f:
                return f.read()
        except Exception:
            if trial==2:raise
            time.sleep(2**trial)
def build(cache,retrieve):
    sources={}
    rows=[]
    ops=[]
    counts=Counter()
    for y in range(2010,2026):
        payload=get(y) if retrieve else (cache/f'raw{y}.json').read_bytes()
        d=json.loads(payload)
        assert d['meta']['total-count']==len(d['data'])>0
        ser=d['data']
        assert all(r['auction_date'][:4]==str(y) for r in ser)
        sources[str(y)]=dict(url=url(y),count=len(ser),sha256=sha256(payload).hexdigest())
        counts['input']+=len(ser)
        for x in ser:
            if x['security_type'] not in ('Bond','Note'):
                counts['other']+=1
                continue
            if x['inflation_index_security']=='Yes':
                counts['inflation_linked']+=1
                continue
            if x['floating_rate']=='Yes':
                counts['floating_rate']+=1
                continue
            if special.get(x['auction_date'])==x['cusip']:
                assert x['fima_included']=='No' and int(x['offering_amt'])==25_000_000
                ops.append([x['auction_date'],x['cusip'],x['offering_amt']])
                counts['contingency']+=1
                continue
            assert all(x[k] not in ('','null',None) for k in fields)
            rows.append(x)
    assert len(ops)==2
    rows.sort(key=lambda x:(x['auction_date'],x['cusip']))
    counts['kept']=len(rows)
    assert len(rows)==len({(x['auction_date'],x['cusip']) for x in rows})
    s=io.StringIO()
    wr=csv.DictWriter(s,fields,lineterminator='\n')
    wr.writeheader()
    wr.writerows(rows)
    snap=s.getvalue().encode('utf8')
    meta=dict(source='U.S. Department of the Treasury, Bureau of the Fiscal Service, Treasury Securities Auctions Data',
       site='https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/',
       terms='https://fiscaldata.treasury.gov/api-documentation/',
       basis='Auction dates. Fixed-rate nominal notes and bonds. Exclude two live small-value contingency operations.',
       amounts='Dollars of par, unscaled. Yields and allocations in percent, e.g. 68.45 for a fraction of 0.6845.',
       excluded_operations=ops,
       operations=['https://www.treasurydirect.gov/instit/annceresult/press/preanre/2019/BPD_SPL_20190620_4.pdf',
                   'https://www.treasurydirect.gov/instit/annceresult/press/preanre/2021/SPL_20211201_9.pdf'],
       counts=dict(counts),downloads=sources,sha256=sha256(snap).hexdigest())
    return snap,meta
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cache',type=Path,default=Path('.'))
    ap.add_argument('--retrieve',action='store_true')
    ap.add_argument('--destination',type=Path,default=Path('rebuilt'))
    args=ap.parse_args()
    if not __debug__:raise SystemExit('Use Python without -O.')
    path=args.destination
    path.mkdir(exist_ok=True)
    old=Path(__file__).with_name('auctions.csv')
    assert path.resolve()!=old.resolve().parent
    data,meta=build(args.cache,args.retrieve)
    (path/'auctions.csv').write_bytes(data)
    (path/'sources.json').write_text(json.dumps(meta,indent=2,sort_keys=True)+'\n',encoding='utf8',newline='\n')
    print(meta['counts'],meta['sha256'])
    if old.is_file():
        assert old.read_bytes()==data,'Data changed. Inspect the rebuilt files for source revisions.'
        print('Snapshot matches the selected fields.')
