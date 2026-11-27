"""Transparent completed-session 12–1 momentum screen; no investment recommendations."""
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from statistics import mean
import math

ET=ZoneInfo('America/New_York')
# Deliberately small, editable large-cap research universe; not an all-market ranking.
UNIVERSE='AAPL MSFT NVDA AMZN GOOGL META AVGO TSLA JPM V MA COST WMT LLY UNH XOM CVX AMD ORCL CRM NFLX ADBE IBM PLTR MU QCOM AMAT CAT GE ABBV KO PEP HD LOW MCD BAC GS MS C TMO RTX ISRG NOW INTU UBER SPY QQQ'.split()

def metrics(bars):
    clean={}
    for b in bars:
        try:
            c=float(b['c']);v=float(b.get('v',0));d=str(b['t'])[:10]
            if math.isfinite(c) and math.isfinite(v) and c>0 and v>=0:clean[d]=(c,v)
        except (TypeError,ValueError,KeyError):continue
    series=sorted(clean.items())
    if len(series)<253:return None
    p=[x[1][0] for x in series]; vols=[x[1][1] for x in series]
    return {'as_of':series[-1][0],'momentum_12_1':100*(p[-22]/p[-253]-1),'return_6m':100*(p[-1]/p[-127]-1),'return_1m':100*(p[-1]/p[-22]-1),'above_200dma':p[-1]>mean(p[-200:]),'last_close':p[-1],'avg_dollar_volume_20':mean(c*v for c,v in zip(p[-20:],vols[-20:]))}

def screen(fetch,symbols,min_volume=1_000_000):
    now=datetime.now(ET); end=now.date().isoformat();start=(now.date()-timedelta(days=420)).isoformat()
    universe=list(dict.fromkeys([*UNIVERSE,*symbols])); benchmark='SPY'; data={}; failures=[]
    for offset in range(0,len(universe),15):
        group=universe[offset:offset+15];page=None
        try:
            for _ in range(20):
                params={'symbols':','.join(group),'timeframe':'1Day','start':start,'end':end,'feed':'iex','adjustment':'split','sort':'asc','limit':10000}
                if page:params['page_token']=page
                raw=fetch('/v2/stocks/bars',params)
                if not isinstance(raw.get('bars'),dict):raise ValueError('Invalid bars response')
                for s,bars in raw['bars'].items():data.setdefault(s,[]).extend(b for b in bars if str(b.get('t',''))[:10]<end)
                page=raw.get('next_page_token')
                if not page:break
            else:raise ValueError('Pagination limit')
        except Exception as exc:
            failures.extend(group)
            for s in group:data.pop(s,None)
            # A provider-wide authentication, network or rate-limit error is not ticker-specific.
            if getattr(exc,'status',None) in (502,503):
                failures.extend(universe[offset+15:]);break
    base=metrics(data.get(benchmark,[]));rows=[];excluded=[]
    for s in universe:
        if s in ('SPY','QQQ'):continue
        m=metrics(data.get(s,[]))
        if not m:excluded.append({'symbol':s,'reason':'Insufficient completed-session history'});continue
        if base and m['as_of']!=base['as_of']:excluded.append({'symbol':s,'reason':'Latest session differs from benchmark'});continue
        if m['last_close']<5 or m['avg_dollar_volume_20']<min_volume:excluded.append({'symbol':s,'reason':'Below Atlas price or IEX dollar-volume threshold'});continue
        if not m['above_200dma'] or m['momentum_12_1']<=0:excluded.append({'symbol':s,'reason':'Below 200-day trend or nonpositive momentum'});continue
        rows.append({'symbol':s,**m,'relative_6m':m['return_6m']-base['return_6m'] if base and m['as_of']==base['as_of'] else None,'watchlist':s in symbols})
    rows.sort(key=lambda x:(-x['momentum_12_1'],x['symbol']))
    return {'candidates':rows,'excluded':excluded,'failed_symbols':failures,'universe_size':len(universe),'benchmark':base,'retrieved_at':datetime.now(timezone.utc).isoformat(),'thresholds':{'price':5,'iex_dollar_volume':min_volume},'feed':'iex'}
