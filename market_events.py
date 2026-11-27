"""Read-only market calendars and SEC EDGAR. No fabricated events or timestamps."""
from datetime import datetime, date, timedelta, timezone
from zoneinfo import ZoneInfo
from urllib import request, parse, error
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json, re, os, time, threading, calendar

ET = ZoneInfo('America/New_York')
ROOT = Path(__file__).resolve().parent
BLS = 'https://www.bls.gov/schedule/news_release/bls.ics'
BEA = 'https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics'
FED = 'https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm'
FINNHUB = 'https://finnhub.io/api/v1/calendar/earnings'
SEC_MAP = 'https://www.sec.gov/files/company_tickers.json'
class SourceError(Exception): pass

def setting(key):
    if os.environ.get(key): return os.environ[key].strip()
    try:
        for line in (ROOT/'.env').read_text(encoding='utf-8-sig').splitlines():
            k, sep, v = line.strip().removeprefix('export ').partition('=')
            if sep and k.strip() == key: return v.split(' #',1)[0].strip().strip('"\'')
    except OSError: pass
    return ''

_lock=threading.Lock(); _cache={}; _locks={}; _sec_lock=threading.Lock(); _sec_last=0.0

def fetch(url, *, headers=None, sec=False):
    global _sec_last
    h={'User-Agent':'AtlasResearch/3.0','Accept':'*/*'}
    if sec:
        identity=setting('SEC_USER_AGENT')
        if not re.search(r'[^\s@]+@[^\s@]+\.[^\s@]+',identity):
            raise SourceError('Set SEC_USER_AGENT to your name and contact email in .env.')
        h['User-Agent']=identity
    h.update(headers or {})
    try:
        if sec:
            with _sec_lock:
                time.sleep(max(0, .25-(time.monotonic()-_sec_last))); _sec_last=time.monotonic()
        with request.urlopen(request.Request(url,headers=h),timeout=12) as res:
            raw=res.read(20_000_001)
        if len(raw)>20_000_000: raise SourceError('Provider response exceeds size limit.')
        return raw.decode('utf-8-sig')
    except error.HTTPError as e: raise SourceError(f'Provider returned HTTP {e.code}. Check access or try again later.') from None
    except (OSError,ValueError): raise SourceError('Provider unavailable or returned unreadable data.') from None

def json_fetch(url, **kw):
    try: return json.loads(fetch(url,**kw))
    except ValueError: raise SourceError('Provider returned invalid JSON.') from None

def cached_source(key, ttl, loader):
    # One upstream request per cache key. Retain last successful response on transient failure.
    with _lock: lock=_locks.setdefault(key,threading.Lock())
    with lock:
        old=_cache.get(key); now=time.monotonic()
        if old and now<old['expires']: return old['response']
        try:
            result=loader(); response={'data':result,'status':'ok','retrieved_at':datetime.now(timezone.utc).isoformat()}
            _cache[key]={'expires':now+ttl,'response':response};return response
        except (SourceError,ValueError,KeyError,TypeError,IndexError,AttributeError) as e:
            message=str(e) if isinstance(e,SourceError) else 'Provider response format changed.'
            if old and old['response'].get('retrieved_at'):
                response={**old['response'],'status':'stale','error':message}
            else: response={'data':[],'status':'unavailable','error':message,'retrieved_at':None}
            _cache[key]={'expires':now+60,'response':response};return response

def event(day, clock, title, category, description, source, url, **extras):
    return dict(date=day.isoformat(),time=clock,title=title,category=category,description=description,source=source,url=url,**extras)

def description(title):
    lower=title.lower()
    for terms,text in [(('consumer price','personal income and outlays','producer price'),'Inflation pressures and interest-rate expectations.'),(('employment situation','job openings','employment cost','unemployment','employment report'),'Labor-market conditions and rate expectations.'),(('gross domestic product',),'Economic growth and corporate demand.'),(('international trade',),'Trade activity and the growth outlook.'),(('productivity',),'Output and labor costs.')]:
        if any(t in lower for t in terms):return text
    return 'Scheduled economic release; compare the result with expectations.'

def parse_ics(text, source, url):
    if 'BEGIN:VCALENDAR' not in text:raise SourceError('Expected an iCalendar feed.')
    text=re.sub(r'\r?\n[ \t]','',text); out=[]
    for block in re.findall(r'BEGIN:VEVENT\s*(.*?)END:VEVENT',text,re.S):
        props={}
        for line in block.splitlines():
            name,sep,value=line.partition(':')
            if sep:props[name.split(';')[0]]=(name,value)
        if props.get('STATUS',('',''))[1]=='CANCELLED':continue
        title=props.get('SUMMARY',('',''))[1].replace(r'\,',',').replace(r'\;', ';').replace(r'\n',' ')
        if not title or 'DTSTART' not in props:continue
        spec,value=props['DTSTART']
        try:
            if re.fullmatch(r'\d{8}',value):day=datetime.strptime(value,'%Y%m%d').date();clock=None
            else:
                dt=datetime.strptime(value.rstrip('Z'),'%Y%m%dT%H%M%S' if len(value.rstrip('Z'))==15 else '%Y%m%dT%H%M')
                zone=timezone.utc if value.endswith('Z') else ET
                tz=re.search(r'TZID=([^;:]+)',spec)
                if tz and not value.endswith('Z'):
                    try:zone=ZoneInfo(tz.group(1).strip('"'))
                    except Exception:zone=ET
                dt=dt.replace(tzinfo=zone).astimezone(ET);day=dt.date();clock=dt.strftime('%H:%M')
        except ValueError:continue
        # Focus on national market-sensitive indicators, not every regional release.
        if source=='BLS' and not re.search(r'consumer price index|producer price index|employment situation|job openings|employment cost index|productivity and costs|import and export price|real earnings',title,re.I):continue
        if source=='BEA' and (not re.search(r'gross domestic product|personal income and outlays|international trade|international transactions|corporate profits',title,re.I) or re.search(r'by state|by county|by metro|territor|guam|puerto rico',title,re.I)):continue
        out.append(event(day,clock,title,'Economic data',description(title),source,url))
    if not out:raise SourceError('No recognized national releases in the calendar feed.')
    return out

class TextParser(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.parts=[];self.ignore=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'):self.ignore+=1
        elif tag in ('div','p','h4','h3','h2','br','li','tr','td','th'):self.parts.append('\n')
    def handle_endtag(self,tag):
        if tag in ('script','style'):self.ignore=max(0,self.ignore-1)
        elif tag in ('div','p','h4','h3','h2','li','tr','td','th'):self.parts.append('\n')
    def handle_data(self,data):
        if not self.ignore:self.parts.append(data)

def parse_fed(html):
    p=TextParser();p.feed(html);text=' '.join(''.join(p.parts).split());out=[]
    sections=list(re.finditer(r'\b(20\d\d) FOMC Meetings\b',text,re.I))
    months='|'.join(calendar.month_name[1:])
    if not sections:raise SourceError('Federal Reserve calendar format changed.')
    for i,section in enumerate(sections):
        year=int(section.group(1));body=text[section.end():sections[i+1].start() if i+1<len(sections) else len(text)]
        for m in re.finditer(rf'\b({months})(?:\s*/\s*({months}))?\s+(\d{{1,2}})\s*[-–−]\s*(\d{{1,2}})\b',body,re.I):
            month=list(calendar.month_name).index((m.group(2) or m.group(1)).title())
            try:day=date(year,month,int(m.group(4)))
            except ValueError:continue
            if not m.group(2) and int(m.group(4))<int(m.group(3)):continue
            out.extend([event(day,'14:00','Federal Reserve rate decision','Central banks','Policy statement and interest-rate outlook.','Federal Reserve',FED,timing='Scheduled; subject to confirmation'),event(day,'14:30','Federal Reserve press conference','Central banks','Chair explains the policy decision.','Federal Reserve',FED,timing='Scheduled; subject to confirmation')])
    if not out:raise SourceError('No FOMC meeting dates could be parsed.')
    return out

def earnings(start,end):
    token=setting('FINNHUB_API_KEY')
    if not token:raise SourceError('Add FINNHUB_API_KEY in .env to enable the earnings calendar.')
    raw=json_fetch(FINNHUB+'?'+parse.urlencode({'from':start.isoformat(),'to':end.isoformat()}),headers={'X-Finnhub-Token':token})
    if not isinstance(raw.get('earningsCalendar'),list):raise SourceError('Earnings calendar is not available for this account or response.')
    out=[]
    for item in raw['earningsCalendar']:
        symbol=str(item.get('symbol','')).upper()
        if not re.fullmatch(r'[A-Z][A-Z0-9.\-]{0,9}',symbol):continue
        try:day=date.fromisoformat(item['date'])
        except (ValueError,KeyError,TypeError):continue
        timing={'bmo':'Before open','amc':'After close','dmh':'During market hours'}.get(item.get('hour'),'Time unannounced')
        out.append(event(day,None,symbol+' earnings','Earnings','Quarterly results and guidance; date may change.','Finnhub','https://finnhub.io/',symbol=symbol,timing=timing,estimated=True))
    return out

class TableParser(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.rows=[];self.row=None;self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=='tr':self.row=[]
        elif tag in ('td','th') and self.row is not None:self.cell=[]
    def handle_data(self,text):
        if self.cell is not None:self.cell.append(text)
    def handle_endtag(self,tag):
        if tag in ('td','th') and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()));self.cell=None
        elif tag=='tr' and self.row is not None:self.rows.append(self.row);self.row=None

def parse_census(html,url,year):
    p=TableParser();p.feed(html);out=[];recognized=0
    for row in p.rows:
        if len(row)<3:continue
        title,day,clock=row[:3]
        try:d=datetime.strptime(day,'%B %d, %Y').date();t=datetime.strptime(clock,'%I:%M %p').strftime('%H:%M')
        except ValueError:continue
        if d.year!=year:continue
        recognized+=1
        if not re.search(r'advance monthly sales|new residential construction|new residential sales|advance report on durable goods|manufacturing and trade inventories|manufacturers.*shipments',title,re.I):continue
        explanation=('Consumer demand and retail-sector expectations.' if 'retail' in title.lower() else 'Housing demand and interest-rate sensitivity.' if 'residential' in title.lower() else 'Business demand, production and investment.')
        out.append(event(d,t,title,'Economic data',explanation,'Census Bureau',url))
    if not recognized:raise SourceError('Census release schedule unavailable for this year.')
    return out

def census_calendar(year):
    base='https://www.census.gov/economic-indicators/'
    for url in (base+f'calendar-listview-{year}.html',base+'calendar-listview.html'):
        try:return parse_census(fetch(url),url,year)
        except SourceError:pass
    raise SourceError('Census release schedule unavailable for this year.')

def earnings_schedule(start):
    return cached_source(('earnings',start.isoformat()),900,lambda:earnings(start,start+timedelta(days=30)))

def upcoming(days,symbols):
    now=datetime.now(ET);start=now.date();end=start+timedelta(days=days);scope=set(symbols)
    jobs=[('BLS',lambda:cached_source('bls',900,lambda:parse_ics(fetch(BLS),'BLS', 'https://www.bls.gov/schedule/'))),('BEA',lambda:cached_source('bea',900,lambda:parse_ics(fetch(BEA),'BEA','https://www.bea.gov/news/schedule'))),('Federal Reserve',lambda:cached_source('fed',900,lambda:parse_fed(fetch(FED)))),('Finnhub',lambda:earnings_schedule(start))]
    for year in sorted({start.year,end.year}):
        jobs.append((f'Census Bureau ({year})',lambda y=year:cached_source(('census',y),900,lambda:census_calendar(y))))
    with ThreadPoolExecutor(max_workers=6) as pool:results=list(pool.map(lambda job:job[1](),jobs))
    rows=[];seen=set();statuses=[]
    for (name,_),result in zip(jobs,results):
        statuses.append({'source':name,**{k:v for k,v in result.items() if k!='data'}})
        for row in result['data']:
            if not start.isoformat()<=row['date']<=end.isoformat():continue
            if row['date']==start.isoformat() and row['time'] and row['time']<now.strftime('%H:%M'):continue
            key=(row['date'],row['time'],row['title'],row.get('timing'))
            if key in seen:continue
            seen.add(key);rows.append({**row,'days_until':(date.fromisoformat(row['date'])-start).days,'watchlist':row.get('symbol') in scope,'stale':result['status']=='stale'})
    rows.sort(key=lambda r:(r['date'],r['time'] or {'Before open':'07:00','During market hours':'12:00','After close':'17:00'}.get(r.get('timing'),'23:59'),r['title']))
    return {'events':rows,'sources':statuses,'timezone':'America/New_York','today':start.isoformat(),'days':days}

FORMS={'10-K':'Annual report','10-Q':'Quarterly report','8-K':'Material event or earnings disclosure','4':'Insider ownership transaction','3':'Initial insider ownership','5':'Annual insider ownership','6-K':'Foreign issuer report','20-F':'Foreign issuer annual report','S-1':'Registration statement','13D':'Beneficial ownership','SC 13D':'Beneficial ownership','SC 13G':'Beneficial ownership','13G':'Beneficial ownership','DEF 14A':'Proxy statement','424B5':'Prospectus supplement'}

def sec_tickers():
    raw=json_fetch(SEC_MAP,sec=True)
    return {str(x['ticker']).upper():x for x in raw.values() if isinstance(x,dict) and 'ticker' in x and 'cik_str' in x}

def load_filings(symbol):
    m=cached_source('sec-map',86400,sec_tickers)
    if m['status']=='unavailable':raise SourceError(m.get('error','SEC ticker map unavailable.'))
    item=m['data'].get(symbol) or m['data'].get(symbol.replace('.','-'))
    if not item:raise SourceError('No SEC ticker mapping found for this symbol.')
    cik=int(item['cik_str']);raw=json_fetch(f'https://data.sec.gov/submissions/CIK{cik:010d}.json',sec=True)
    recent=raw['filings']['recent'];out=[]
    for i,form in enumerate(recent['form']):
        kind=form.removesuffix('/A')
        if kind not in FORMS:continue
        accession=recent['accessionNumber'][i]
        if not re.fullmatch(r'\d{10}-\d{2}-\d{6}',accession):continue
        acceptance=(recent.get('acceptanceDateTime') or [])
        out.append({'symbol':symbol,'company':raw.get('name',item.get('title',symbol)),'form':form,'description':FORMS[kind],'date':recent['filingDate'][i],'accepted_at':acceptance[i] if i<len(acceptance) else None,'url':f'https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace("-","")}/{accession}-index.html'})
        if len(out)>=40:break
    return out

def filings(symbol):
    r=cached_source(('sec',symbol),120,lambda:load_filings(symbol))
    return {'filings':r['data'],**{k:v for k,v in r.items() if k!='data'},'symbol':symbol}
