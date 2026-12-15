#!/usr/bin/env python3
"""Local-only Market Atlas watchlist + deterministic financial calculators.
No synthetic market data, no trading endpoints, no alternate Alpaca feed fallback.
Python 3.9+, standard library only.
"""
from __future__ import annotations
import csv
import io
import json
import os
import re
import sqlite3
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib import error, parse, request
from contextlib import closing
import calculations
import market_events
import momentum
import atlas_auth
import cloud_store
import demo_session

ROOT=Path(__file__).resolve().parent
DB=ROOT/'data'/'research.sqlite3'
ALPACA_HOST='https://data.alpaca.markets'
ALPACA_FEED='iex'
SYMBOL_RE=re.compile(r'^[A-Z][A-Z0-9.\-]{0,9}$')
CACHE={};CACHE_LOCK=threading.Lock();CACHE_KEY_LOCKS={};DB_LOCK=threading.RLock()

class ApiFailure(Exception):
    def __init__(self,msg,status=400):
        super().__init__(msg);self.status=status

def _read_env_file(path):
    """Match v1 dotenv handling: optional export, quotes, inline comments."""
    values = {}
    try:
        for raw in path.read_text(encoding='utf-8-sig').splitlines():
            line = raw.strip()
            if not line or line.startswith('#'):
                continue
            if line.startswith('export '):
                line = line[7:].strip()
            if '=' not in line:
                continue
            key, value = line.split('=', 1)
            key, value = key.strip(), value.strip()
            if key not in ('APCA_API_KEY_ID', 'APCA_API_SECRET_KEY'):
                continue
            if value.startswith(('"', "'")) and len(value) >= 2 and value.endswith(value[0]):
                value = value[1:-1]
            else:
                value = value.split(' #', 1)[0].strip()
            if value:
                values[key] = value
    except (FileNotFoundError, PermissionError, UnicodeError, OSError):
        pass
    return values


def read_credentials():
    # Keep shell override and v1's original search order. Never return keys over HTTP.
    vals = {k: os.environ.get(k, '').strip() for k in ('APCA_API_KEY_ID', 'APCA_API_SECRET_KEY')}
    paths = []
    if os.environ.get('ALPACA_ENV_FILE'):
        paths.append(Path(os.path.expanduser(os.environ['ALPACA_ENV_FILE'])))
    paths.extend((ROOT/'.env', Path.home()/'.config/alpaca.env',
        Path.home()/'Desktop/financial_models/new_model/.env',
        Path.home()/'Desktop/financial_model/.env'))
    for path in paths:
        parsed = _read_env_file(path)
        for key in vals:
            if not vals[key] and parsed.get(key):
                vals[key] = parsed[key]
        if all(vals.values()):
            break
    return vals


def _alpaca_error_message(http_error):
    """Do not conflate authentication failures and subscription restrictions."""
    code = http_error.code
    try:
        payload = json.loads(http_error.read(2048).decode('utf-8', errors='replace'))
        message = str(payload.get('message', '')).lower() if isinstance(payload, dict) else ''
    except (ValueError, OSError, UnicodeError):
        message = ''
    if 'subscription' in message and 'sip' in message:
        return f'Alpaca HTTP {code}: this account is not permitted to query recent SIP data. No alternate feed was used.'
    if code == 401:
        return 'Alpaca HTTP 401: authentication failed. Check the API key and secret loaded by this app.'
    if code == 403:
        return ('Alpaca HTTP 403: request denied. Alpaca may be rejecting authentication '
                'or market-data permissions; the response did not identify which. No alternate feed was used.')
    if code == 422:
        return 'Alpaca HTTP 422: request rejected. Check the feed and request parameters. No alternate feed was used.'
    if code == 429:
        return 'Alpaca HTTP 429: API rate limit reached. Try again later.'
    return f'Alpaca returned HTTP {code}.'

def check_symbol(value):
    if not isinstance(value,str) or not value.isascii() or not SYMBOL_RE.fullmatch(value.strip(' ').upper()):
        raise ApiFailure('Use a valid stock ticker (letters, digits, period or hyphen; up to 10 characters).')
    return value.strip(' ').upper()

def db_open():
    DB.parent.mkdir(parents=True,exist_ok=True)
    con=sqlite3.connect(str(DB),timeout=10)
    con.execute('CREATE TABLE IF NOT EXISTS watchlist_symbols (symbol TEXT PRIMARY KEY, added_at TEXT NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS account_watchlists (user_id TEXT NOT NULL, symbol TEXT NOT NULL, added_at TEXT NOT NULL, PRIMARY KEY(user_id,symbol))')
    con.commit()
    return con

def watchlist_list(user_id=None):
    if isinstance(user_id,demo_session.Session): return list(user_id.symbols)
    if cloud_store.enabled(): return cloud_store.watchlist(user_id)['symbols']
    with DB_LOCK,closing(db_open()) as con:
        if user_id is None: return [row[0] for row in con.execute('SELECT symbol FROM watchlist_symbols ORDER BY added_at,symbol')]
        return [row[0] for row in con.execute('SELECT symbol FROM account_watchlists WHERE user_id=? ORDER BY added_at,symbol',(user_id,))]

def watchlist_add(symbols,user_id=None):
    if not isinstance(symbols,list) or len(symbols)>500:
        raise ApiFailure('Supply a list of up to 500 ticker symbols.')
    clean=list(dict.fromkeys(check_symbol(s) for s in symbols))
    if isinstance(user_id,demo_session.Session):
        existing=set(user_id.symbols)
        if len(existing.union(clean))>demo_session.MAX_SYMBOLS: raise ApiFailure('Demo watchlist limit is 50 unique tickers.')
        added=[s for s in clean if s not in existing]
        user_id.symbols.extend(added)
        return {'added':added,'duplicates':[s for s in clean if s in existing],'symbols':list(user_id.symbols)}
    if cloud_store.enabled(): return cloud_store.watchlist(user_id,'add',clean)
    with DB_LOCK,closing(db_open()) as con:
        if user_id is None: existing={x[0] for x in con.execute('SELECT symbol FROM watchlist_symbols')}
        else: existing={x[0] for x in con.execute('SELECT symbol FROM account_watchlists WHERE user_id=?',(user_id,))}
        if len(existing.union(clean))>200: raise ApiFailure('Watchlist limit is 200 unique tickers.')
        for symbol in clean:
            now=datetime.now(timezone.utc).isoformat()
            if user_id is None: con.execute('INSERT OR IGNORE INTO watchlist_symbols VALUES (?,?)',(symbol,now))
            else: con.execute('INSERT OR IGNORE INTO account_watchlists VALUES (?,?,?)',(user_id,symbol,now))
        con.commit()
    return {'added':[s for s in clean if s not in existing],'duplicates':[s for s in clean if s in existing],'symbols':watchlist_list(user_id)}

def watchlist_remove(symbol,user_id=None):
    sym=check_symbol(symbol)
    if isinstance(user_id,demo_session.Session):
        user_id.symbols=[s for s in user_id.symbols if s!=sym]
        return {'symbols':list(user_id.symbols)}
    if cloud_store.enabled(): return cloud_store.watchlist(user_id,'remove',[sym])
    with DB_LOCK,closing(db_open()) as con:
        if user_id is None: con.execute('DELETE FROM watchlist_symbols WHERE symbol=?',(sym,))
        else: con.execute('DELETE FROM account_watchlists WHERE user_id=? AND symbol=?',(user_id,sym))
        con.commit()
    return {'symbols':watchlist_list(user_id)}

def yahoo_symbols(text):
    """Validate the entire comma-separated export before changing a watchlist."""
    if not isinstance(text,str) or len(text)>256_000 or len(text.encode('utf-8',errors='surrogatepass'))>256_000:
        raise ApiFailure('CSV must be UTF-8 text smaller than 256 KB.')
    sample=text.removeprefix('\ufeff')
    if not sample.strip() or any(ord(c)<32 and c not in '\r\n' or ord(c)==127 or 128<=ord(c)<=159 for c in sample):
        raise ApiFailure('CSV is empty or contains invalid control characters.')
    try:
        rows=list(csv.reader(io.StringIO(sample,newline=''),strict=True))
    except csv.Error:
        raise ApiFailure('Malformed CSV export.') from None
    if not rows or len(rows)>501:raise ApiFailure('CSV must contain a header and at most 500 rows.')
    headers=[v.strip().lower().replace(' ','').replace('_','') for v in rows[0]]
    tickers={'symbol','ticker'}
    numeric={'currentprice','lastprice','price','change','changepercent','open','high','low','volume','purchaseprice','quantity','commission','highlimit','lowlimit','marketvalue','costbasis'}
    dates={'date','tradedate'}
    allowed=tickers|numeric|dates|{'time','comment','transactiontype'}
    if sum(h in tickers for h in headers)!=1:
        raise ApiFailure('Expected exactly one Symbol or Ticker column.')
    if len(headers)!=len(set(headers)) or any(h not in allowed for h in headers):
        raise ApiFailure('Unsupported or duplicate CSV columns.')
    idx=next(i for i,h in enumerate(headers) if h in tickers)
    symbols=[]
    for i,row in enumerate(rows[1:],2):
        if not row:continue
        if len(row)!=len(headers):raise ApiFailure(f'Invalid export: row {i} has the wrong number of columns.')
        try:
            symbols.append(check_symbol(row[idx]))
        except ApiFailure:raise ApiFailure(f'Invalid export ticker at row {i}.') from None
        for h,raw in zip(headers,row):
            if h in tickers:continue
            v=raw.strip()
            if not v:continue
            # No scripts, markup, formulas, multi-line cells or arbitrary code.
            if len(raw)>200 or any(c in raw for c in '\r\n'):
                raise ApiFailure(f'Invalid export cell at row {i}.')
            if h in numeric:
                valid=re.fullmatch(r'-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?%?',v,re.ASCII)
                if valid:
                    import math
                    valid=math.isfinite(float(v.rstrip('%')))
            elif h in dates:
                valid=False
                for fmt in ('%Y/%m/%d','%Y-%m-%d','%m/%d/%Y'):
                    try:datetime.strptime(v,fmt);valid=True;break
                    except ValueError:pass
            elif h=='time':
                valid=re.fullmatch(r'(?:[01]?[0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?(?: (?:EST|EDT|ET|UTC|GMT|AM|PM))?',v,re.ASCII)
            else:
                valid=re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 .,!?_\-]{0,199}',v,re.ASCII)
            if not valid:raise ApiFailure(f'Invalid or unsafe export cell at row {i}.')
    if not symbols:raise ApiFailure('No valid tickers in the CSV export.')
    return list(dict.fromkeys(symbols))

def alpaca_get(route,params):
    keys=read_credentials()
    if not all(keys.values()):
        raise ApiFailure('Alpaca credentials are not configured. Configure your API key and secret to retrieve IEX market data.',503)
    # Explicitly use IEX for stocks; never silently switch feeds.
    if route.startswith('/v2/stocks') and params.get('feed')!=ALPACA_FEED:
        raise ApiFailure('IEX feed is required for stock data.',500)
    url=ALPACA_HOST+route+'?'+parse.urlencode(params)
    req=request.Request(url,headers={'APCA-API-KEY-ID':keys['APCA_API_KEY_ID'],
        'APCA-API-SECRET-KEY':keys['APCA_API_SECRET_KEY'], 'Accept':'application/json','User-Agent':'MarketAtlasResearch/2.0'})
    try:
        with request.urlopen(req,timeout=18) as res:return json.load(res)
    except error.HTTPError as e:
        raise ApiFailure(_alpaca_error_message(e), 503 if e.code in (401, 403, 422, 429) else 502) from None
    except (error.URLError,TimeoutError,OSError,ValueError):
        raise ApiFailure('Could not retrieve a valid response from Alpaca.',502) from None

def cached(key,ttl,fn):
    with CACHE_LOCK: key_lock=CACHE_KEY_LOCKS.setdefault(key,threading.Lock())
    with key_lock:
        now=time.monotonic()
        with CACHE_LOCK:
            prior=CACHE.get(key)
            if prior and prior[0]>now:return prior[1]
        data=fn()
        with CACHE_LOCK:
            CACHE[key]=(time.monotonic()+ttl,data)
            for expired in [k for k,v in CACHE.items() if v[0]<now]:CACHE.pop(expired,None)
        return data

def chunks(items,size):
    for i in range(0,len(items),size):yield items[i:i+size]

def get_quotes(symbols):
    if not symbols:return {'feed':ALPACA_FEED,'quotes':{},'retrieved_at':datetime.now(timezone.utc).isoformat()}
    symbols=list(dict.fromkeys(check_symbol(s) for s in symbols))
    if len(symbols)>200:raise ApiFailure('Too many quote symbols.')
    def load():
        quotes={}
        for group in chunks(symbols,25):
            response=alpaca_get('/v2/stocks/snapshots',{'symbols':','.join(group),'feed':ALPACA_FEED})
            if not isinstance(response,dict):raise ApiFailure('Unexpected Alpaca response.',502)
            for s in group:
                snap=response.get(s) or {}; trade=snap.get('latestTrade') or {};quote=snap.get('latestQuote') or {}
                day=snap.get('dailyBar') or {};prev=snap.get('prevDailyBar') or {}
                last=trade.get('p');pc=prev.get('c');session=day.get('c')
                try:
                    change=float(session)-float(pc) if session is not None and pc is not None else None
                    percent=change/float(pc)*100 if change is not None and float(pc)!=0 else None
                except (ValueError,TypeError,ZeroDivisionError):change=percent=None
                quotes[s]={'last':last,'trade_time':trade.get('t'),'bid':quote.get('bp'),
                    'ask':quote.get('ap'),'quote_time':quote.get('t'),'prev_close':pc,
                    'day_close':session,'day_change':change,'day_change_percent':percent,'open':day.get('o'),
                    'high':day.get('h'),'low':day.get('l'),'volume':day.get('v'),
                    'day_time':day.get('t'),'missing':not bool(snap)}
        return {'source':'Alpaca','feed':ALPACA_FEED,'quotes':quotes,'retrieved_at':datetime.now(timezone.utc).isoformat()}
    return cached(('quotes',ALPACA_FEED,tuple(symbols)),12,load)

def get_sparklines(symbols):
    symbols=list(dict.fromkeys(check_symbol(s) for s in symbols))
    if len(symbols)>200:raise ApiFailure('Too many chart symbols.')
    def load():
        out={s:[] for s in symbols};now=datetime.now(timezone.utc)
        for group in chunks(symbols,25):
            page=None
            for _ in range(15):
                params={'symbols':','.join(group),'timeframe':'1Day','start':(now-timedelta(days=35)).date().isoformat(),'end':now.isoformat(),'feed':ALPACA_FEED,'adjustment':'split','sort':'asc','limit':10000}
                if page:params['page_token']=page
                raw=alpaca_get('/v2/stocks/bars',params)
                if not isinstance(raw,dict) or not isinstance(raw.get('bars'),dict):raise ApiFailure('Unexpected Alpaca historical response.',502)
                for symbol,bars in raw['bars'].items():
                    if symbol not in out:continue
                    out[symbol].extend({'date':b['t'][:10],'close':b['c']} for b in bars if 't' in b and 'c' in b)
                page=raw.get('next_page_token')
                if not page:break
            else:raise ApiFailure('Historical data pagination limit reached.',502)
        return {'feed':ALPACA_FEED,'histories':out,'retrieved_at':datetime.now(timezone.utc).isoformat()}
    return cached(('sparklines',tuple(symbols)),180,load)

def get_history(symbol,range_name):
    s=check_symbol(symbol)
    days={'1D':10,'1W':7,'1M':35,'3M':105,'1Y':370}
    if range_name not in days:raise ApiFailure('Chart range must be 1D, 1W, 1M, 3M, or 1Y.')
    def load():
        now=datetime.now(timezone.utc)
        timeframe={'1D':'5Min','1W':'30Min'}.get(range_name,'1Day')
        intraday=timeframe!='1Day'
        earliest=now-timedelta(days=days[range_name])
        start=earliest.isoformat() if intraday else earliest.strftime('%Y-%m-%d')
        end=now.isoformat()
        out=[];page=None
        for _ in range(15):
            params={'timeframe':timeframe,'start':start,'end':end,'feed':ALPACA_FEED,'adjustment':'split','sort':'asc','limit':'1000'}
            if page:params['page_token']=page
            payload=alpaca_get('/v2/stocks/'+parse.quote(s,safe='')+'/bars',params)
            if not isinstance(payload,dict) or not isinstance(payload.get('bars'),list):raise ApiFailure('Unexpected Alpaca historical bar response.',502)
            for bar in payload['bars']:
                if not isinstance(bar,dict) or 't' not in bar or 'c' not in bar:continue
                stamp=bar['t']
                date=stamp[:10]
                if intraday:
                    # Alpaca timestamps are RFC3339; use the exchange's Eastern date.
                    moment=datetime.fromisoformat(stamp.replace('Z','+00:00'))
                    date=moment.astimezone(market_events.ET).date().isoformat()
                item={'date':date,'close':bar['c'],'open':bar.get('o'),
                      'high':bar.get('h'),'low':bar.get('l'),'volume':bar.get('v')}
                if intraday:item['timestamp']=stamp
                out.append(item)
            page=payload.get('next_page_token')
            if not page:break
        else:raise ApiFailure('Historical data pagination limit reached.',502)
        if range_name=='1D' and out:
            # Show the most recent Eastern trading date with available IEX bars.
            latest=max(bar['date'] for bar in out)
            out=[bar for bar in out if bar['date']==latest]
        return {'symbol':s,'feed':ALPACA_FEED,'adjustment':'split','range':range_name,'timeframe':timeframe,
                'bars':out,'retrieved_at':datetime.now(timezone.utc).isoformat()}
    return cached(('bars',ALPACA_FEED,s,range_name),180,load)

def get_news(symbol):
    s=check_symbol(symbol)
    def load():
        raw=alpaca_get('/v1beta1/news',{'symbols':s,'limit':20,'sort':'desc'})
        articles=[]
        for row in raw.get('news',[]):
            if s not in (row.get('symbols') or []):continue
            url=str(row.get('url') or '')
            split=parse.urlsplit(url)
            if split.scheme!='https' or not split.netloc:continue
            articles.append({'headline':str(row.get('headline') or '')[:300],
                'url':url,'source':str(row.get('source') or 'Unspecified')[:120],
                'created_at':str(row.get('created_at') or ''),'symbols':row.get('symbols') or []})
        return {'symbol':s,'articles':articles,'retrieved_at':datetime.now(timezone.utc).isoformat()}
    return cached(('news',s),120,load)

class Handler(BaseHTTPRequestHandler):
    server_version='MarketAtlas/2'
    def _json(self,data,status=200,cookies=()):
        raw=json.dumps(data,allow_nan=False,separators=(',',':')).encode()
        self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        for value in cookies:self.send_header('Set-Cookie',value)
        self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    def _text(self,path,mime):
        data=path.read_bytes()
        self.send_response(200);self.send_header('Content-Type',mime)
        self.send_header('X-Content-Type-Options','nosniff');self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def _check_host(self):
        host=self.headers.get('Host','').lower()
        allowed={f'{name}:{self.server.server_port}' for name in ('localhost','127.0.0.1')}
        if host not in allowed:raise ApiFailure('Localhost only.',403)
    def _origin(self): return 'http://'+self.headers['Host'].lower()
    def _check_origin(self,required=False):
        origin=self.headers.get('Origin')
        if (required or origin) and origin!=self._origin():raise ApiFailure('Cross-origin writes are blocked.',403)
    def _redirect(self,location,cookies=()):
        self.send_response(303);self.send_header('Location',location);self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        for value in cookies:self.send_header('Set-Cookie',value)
        self.send_header('Content-Length','0');self.end_headers()
    def _body(self,limit=2_500_000):
        if self.headers.get('Content-Type','').split(';',1)[0].strip().lower()!='application/json':raise ApiFailure('JSON request body required.',415)
        length=int(self.headers.get('Content-Length','0'))
        if length<2 or length>limit:raise ApiFailure('Invalid request body size.',413)
        def invalid_constant(value):raise ValueError('Invalid JSON number.')
        try:data=json.loads(self.rfile.read(length),parse_constant=invalid_constant)
        except (ValueError,UnicodeDecodeError):raise ApiFailure('Malformed JSON.') from None
        if not isinstance(data,dict):raise ApiFailure('JSON object required.')
        return data
    def _run(self,method):
        try:
            self._check_host()
            url=parse.urlsplit(self.path);path=url.path
            if len(self.path)>8192:raise ApiFailure('Request URL is too long.',414)
            params=parse.parse_qs(url.query,max_num_fields=20)
            one=lambda k,d='':params.get(k,[d])[0]
            if method=='GET' and path=='/':return self._text(ROOT/'index.html','text/html; charset=utf-8')
            sid=atlas_auth.cookie_value(self.headers.get('Cookie'),atlas_auth.SESSION_COOKIE)
            fid=atlas_auth.cookie_value(self.headers.get('Cookie'),atlas_auth.FLOW_COOKIE)
            demo=demo_session.load(self.headers.get('Cookie')) if not sid else None
            if method=='GET' and path in ('/login','/login.html'):return self._text(ROOT/'login.html','text/html; charset=utf-8')
            if method=='GET' and path=='/auth/callback':
                try:
                    if one('error') or one('error_code'):raise atlas_auth.AuthError('Sign-in failed.',401)
                    location,cookies=atlas_auth.callback(one('code'),fid,sid)
                    return self._redirect(location,[*cookies,demo_session.cookie()])
                except atlas_auth.AuthError:
                    atlas_auth.drop_flow(fid)
                    return self._redirect('/login?error=callback',[atlas_auth.cookie(atlas_auth.FLOW_COOKIE,'',0)])
            if method=='GET' and path=='/api/auth/session':
                if demo:return self._json({'user':demo.user,'recovery':False})
                if cloud_store.enabled():
                    atlas_auth.config(); cloud_store.config()
                session=atlas_auth.get_session(sid)
                return self._json({'user':session['user'] if session and not session['recovery'] else None,'recovery':bool(session and session['recovery'])})
            if method=='POST' and path.startswith('/api/auth/'):
                self._check_origin(required=True); data=self._body(8192); action=path.rsplit('/',1)[1]
                if action=='demo':
                    # Never create a real account or use a shared password.
                    if sid:atlas_auth.logout(sid)
                    if fid:atlas_auth.drop_flow(fid)
                    fresh=demo_session.new()
                    return self._json({'redirect':'/#'+atlas_auth.safe_next(data.get('next'))},cookies=[fresh.cookie(),atlas_auth.cookie(atlas_auth.SESSION_COOKIE,'',0),atlas_auth.cookie(atlas_auth.FLOW_COOKIE,'',0)])
                if action=='logout':
                    if sid:atlas_auth.logout(sid)
                    if fid:atlas_auth.drop_flow(fid)
                    return self._json({'redirect':'/'},cookies=[atlas_auth.cookie(atlas_auth.SESSION_COOKIE,'',0),atlas_auth.cookie(atlas_auth.FLOW_COOKIE,'',0),demo_session.cookie()])
                if action=='reset':
                    atlas_auth.update_password(sid,data.get('password'))
                    return self._json({'redirect':'/login?updated=1'},cookies=[atlas_auth.cookie(atlas_auth.SESSION_COOKIE,'',0)])
                result,cookies=atlas_auth.start(action,data,self._origin(),fid,sid)
                return self._json(result,cookies=[*cookies,demo_session.cookie()] if result.get('redirect') else cookies)

            static={'/assets/app.css':('assets/app.css','text/css; charset=utf-8'),
                    '/assets/app.js':('assets/app.js','text/javascript; charset=utf-8'),
                    '/assets/atlas.js':('assets/atlas.js','text/javascript; charset=utf-8'),
                    '/assets/theme.js':('assets/theme.js','text/javascript; charset=utf-8'),
                    '/assets/auth.css':('assets/auth.css','text/css; charset=utf-8'),
                    '/assets/auth.js':('assets/auth.js','text/javascript; charset=utf-8'),
                    '/assets/auth-client.js':('assets/auth-client.js','text/javascript; charset=utf-8'),
                    '/assets/favicon.svg':('assets/favicon.svg','image/svg+xml'),
                    '/source/course':('sources/course.txt','text/plain; charset=utf-8'),
                    '/source/perplexity':('sources/perplexity.txt','text/plain; charset=utf-8')}
            if method=='GET' and path in static:
                if path.startswith('/source/'):atlas_auth.require_user(sid)
                file,mime=static[path];return self._text(ROOT/file,mime)
            user_id=(demo if demo else atlas_auth.require_user(sid)) if path.startswith('/api/') else None
            if method=='GET' and path=='/api/status':
                return self._json({'configured':all(read_credentials().values()),'feed':ALPACA_FEED,
                    'note':'IEX is a single exchange, not consolidated US market data. Prices may be stale outside market hours.'})
            if method=='GET' and path=='/api/events':
                days=int(one('days','14'))
                if days not in (7,14,30):raise ApiFailure('Select 7, 14, or 30 days.')
                return self._json(market_events.upcoming(days,watchlist_list(user_id)))
            if method=='GET' and path=='/api/filings':
                return self._json(market_events.filings(check_symbol(one('symbol'))))
            if method=='GET' and path=='/api/momentum':
                symbols=watchlist_list(user_id)
                result=cached(('momentum',tuple(symbols)),900,lambda:momentum.screen(alpaca_get,symbols))
                schedule=market_events.earnings_schedule(datetime.now(market_events.ET).date())
                today=datetime.now(market_events.ET).date()
                near={row['symbol']:row['date'] for row in schedule['data'] if today.isoformat()<=row['date']<=(today+timedelta(days=7)).isoformat()}
                candidates=[{**row,'earnings_status':('Upcoming '+near[row['symbol']]+(' (cached)' if schedule['status']=='stale' else '') if row['symbol'] in near else 'No event listed in next 7 days' if schedule['status']=='ok' else 'Calendar unavailable — verify')} for row in result['candidates']]
                return self._json({**result,'candidates':candidates,'earnings_source_status':schedule['status']})
            if method=='GET' and path=='/api/watchlist':return self._json({'symbols':watchlist_list(user_id)})
            if method=='GET' and path=='/api/quotes':
                syms=one('symbols')
                symbols=syms.split(',') if syms else watchlist_list(user_id)
                if demo and len(symbols)>demo_session.MAX_SYMBOLS:raise ApiFailure('Too many demo quote symbols.')
                return self._json(get_quotes(symbols))
            if method=='GET' and path=='/api/sparklines':
                return self._json(get_sparklines(watchlist_list(user_id)))
            if method=='GET' and path=='/api/history':return self._json(get_history(one('symbol'),one('range','3M')))
            if method=='GET' and path=='/api/news':return self._json(get_news(one('symbol')))
            if method=='POST':
                self._check_origin(required=cloud_store.enabled() or bool(demo))
                data=self._body(limit=1_000_000)
                if path=='/api/watchlist':
                    cookies=lambda:[demo.cookie()] if demo else []
                    action=data.get('action')
                    if action=='add':return self._json(watchlist_add(data.get('symbols'),user_id),cookies=cookies())
                    if action=='remove':return self._json(watchlist_remove(data.get('symbol'),user_id),cookies=cookies())
                    if action=='import_yahoo':
                        name=data.get('filename')
                        if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 ._()\-]{0,120}\.csv',name,re.IGNORECASE|re.ASCII):raise ApiFailure('Choose a .csv file.')
                        symbols=yahoo_symbols(data.get('content'))
                        result=watchlist_add(symbols,user_id);result['imported_count']=len(symbols)
                        return self._json(result,cookies=cookies())
                    raise ApiFailure('Unknown watchlist action.')
                if path.startswith('/api/calculate/'):
                    action=path.split('/')[-1]
                    return self._json({'calculation':action,'result':calculations.calculate(action,data)})
            raise ApiFailure('Not found.',404)
        except (calculations.CalculationError,ApiFailure,atlas_auth.AuthError) as e:self._json({'error':str(e)},getattr(e,'status',400))
        except (BrokenPipeError,ConnectionResetError):return
        except (ValueError,OverflowError,RecursionError):self._json({'error':'Invalid request values.'},400)
        except Exception:
            self._json({'error':'Unexpected server error; see local server logs.'},500)
            raise
    def do_GET(self):self._run('GET')
    def do_POST(self):self._run('POST')
    def log_message(self,format,*args):
        # Never log OAuth codes or other query parameters.
        print(f'{self.address_string()} - {self.command} {parse.urlsplit(self.path).path}')

def main():
    port=int(os.getenv('PORT','8765'))
    with ThreadingHTTPServer(('127.0.0.1',port),Handler) as httpd:
        print(f'Atlas: http://127.0.0.1:{port} | Alpaca IEX')
        httpd.serve_forever()

if __name__=='__main__':main()
