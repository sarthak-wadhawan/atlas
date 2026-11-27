import unittest, json, io, tempfile, threading
from datetime import datetime, date, timedelta, timezone
from unittest.mock import patch
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
import market_events as e
import momentum as m
import server

ICS='''BEGIN:VCALENDAR
BEGIN:VEVENT
SUMMARY:Consumer Price Index for November
DTSTART;TZID=America/New_York:20261210T083000
END:VEVENT
BEGIN:VEVENT
SUMMARY:Employment Situation
DTSTART:20260702T123000Z
END:VEVENT
BEGIN:VEVENT
SUMMARY:Regional Employment
DTSTART:20261210T133000Z
END:VEVENT
BEGIN:VEVENT
SUMMARY:Producer Price Index
DTSTART:20261211T133000Z
STATUS:CANCELLED
END:VEVENT
END:VCALENDAR'''
class CalendarTests(unittest.TestCase):
    def setUp(self):e._cache.clear()
    def test_ics_et_and_dst_and_cancellation(self):
        rows=e.parse_ics(ICS,'BLS',e.BLS)
        self.assertEqual(len(rows),2);self.assertEqual([r['time'] for r in rows],['08:30','08:30'])
        self.assertEqual(rows[0]['date'],'2026-12-10')
    def test_folded_bea_ics(self):
        raw='BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Gross Domestic Product\\, 4th Quarter (Advance Estima\n te)\nDTSTART;VALUE=DATE-TIME:20270128T133000Z\nEND:VEVENT\nEND:VCALENDAR'
        row=e.parse_ics(raw,'BEA',e.BEA)[0];self.assertIn('Estimate',row['title']);self.assertEqual(row['time'],'08:30')
    def test_fed_meeting_last_day_and_year(self):
        raw='<h4>2026 FOMC Meetings</h4><div>December</div><div>8-9</div><h4>2027 FOMC Meetings</h4><div>January</div><div>26-27</div>'
        rows=e.parse_fed(raw);self.assertEqual(len(rows),4);self.assertEqual(rows[0]['date'],'2026-12-09');self.assertEqual(rows[1]['time'],'14:30');self.assertEqual(rows[2]['date'],'2027-01-27')
    def test_fed_cross_month(self):
        r=e.parse_fed('<h4>2027 FOMC Meetings</h4><div>April/May</div><div>30–1</div>');self.assertEqual(r[0]['date'],'2027-05-01')
    def test_census_table(self):
        html='<table><tr><td>Advance Monthly Sales for Retail and Food Services</td><td>December 16, 2026</td><td>8:30 AM</td><td>November 2026</td></tr><tr><td>Housing Vacancies</td><td>December 17, 2026</td><td>10:00 AM</td></tr></table>'
        rows=e.parse_census(html,'https://www.census.gov/',2026);self.assertEqual(len(rows),1);self.assertEqual(rows[0]['time'],'08:30')
    def test_no_calendar_fake(self):
        with patch.object(e,'setting',return_value=''):
            with self.assertRaisesRegex(e.SourceError,'FINNHUB_API_KEY'):e.earnings(date.today(),date.today())
    def test_earnings_unknown_and_session_times(self):
        with patch.object(e,'setting',return_value='mock'),patch.object(e,'json_fetch',return_value={'earningsCalendar':[{'symbol':'NVDA','date':'2026-12-10','hour':'amc'},{'symbol':'AAPL','date':'2026-12-11','hour':''}]}) as f:
            rows=e.earnings(date.today(),date.today());self.assertEqual(rows[0]['timing'],'After close');self.assertIsNone(rows[0]['time']);self.assertEqual(rows[1]['timing'],'Time unannounced');self.assertEqual(f.call_args.kwargs['headers']['X-Finnhub-Token'],'mock')
    def test_cached_failure_and_stale(self):
        r=e.cached_source('key',-1,lambda:[1]);self.assertEqual(r['status'],'ok')
        def fail():raise e.SourceError('Offline')
        r2=e.cached_source('key',1,fail);self.assertEqual(r2['status'],'stale');self.assertEqual(r2['data'],[1]);self.assertEqual(r2['retrieved_at'],r['retrieved_at'])
        r3=e.cached_source('other',1,fail);self.assertEqual(r3['status'],'unavailable');self.assertEqual(r3['data'],[])
    def test_sec_filing_parsing(self):
        ticker={'ticker':'NVDA','cik_str':1045810,'title':'NVIDIA'}
        response={'name':'NVIDIA CORP','filings':{'recent':{'form':['8-K','4','CORRESP'],'filingDate':['2026-11-20']*3,'accessionNumber':['0001045810-26-000001','0001045810-26-000002','0001045810-26-000003'],'acceptanceDateTime':['2026-11-20T21:00:00Z']*3}}}
        with patch.object(e,'json_fetch',side_effect=[{'0':ticker},response]) as f:
            rows=e.load_filings('NVDA');self.assertEqual(len(rows),2);self.assertEqual(rows[0]['url'],'https://www.sec.gov/Archives/edgar/data/1045810/000104581026000001/0001045810-26-000001-index.html');self.assertTrue(f.call_args.kwargs['sec'])
    def test_sec_identity(self):
        with patch.object(e,'setting',return_value=''):
            with self.assertRaisesRegex(e.SourceError,'SEC_USER_AGENT'):e.fetch(e.SEC_MAP,sec=True)
    def test_upcoming_partial_sources_sort_scope(self):
        today=datetime.now(e.ET).date();tomorrow=today+timedelta(days=1);past=today-timedelta(days=1)
        rows=[e.event(tomorrow,None,'NVDA earnings','Earnings','results','Finnhub','https://finnhub.io',symbol='NVDA',timing='After close'),e.event(tomorrow,'08:30','Jobs','Economic data','jobs','BLS',e.BLS),e.event(past,'08:30','Past','Economic data','past','BLS',e.BLS)]
        def fake(key,ttl,loader):return {'data':rows if key=='bls' else [],'status':'ok' if key=='bls' else 'unavailable','retrieved_at':None}
        with patch.object(e,'cached_source',side_effect=fake):result=e.upcoming(7,['NVDA'])
        self.assertEqual([x['title'] for x in result['events']],['Jobs','NVDA earnings']);self.assertTrue(result['events'][1]['watchlist']);self.assertEqual(result['events'][1]['days_until'],1)

class MomentumTests(unittest.TestCase):
    @staticmethod
    def bars(n=260,scale=1):
        start=date.today()-timedelta(days=n+3)
        return [{'t':(start+timedelta(days=i)).isoformat()+'T05:00:00Z','c':scale*(100+i),'v':100000} for i in range(n)]
    def test_momentum_exact_lags(self):
        bars=self.bars();r=m.metrics(bars);self.assertAlmostEqual(r['momentum_12_1'],100*(bars[-22]['c']/bars[-253]['c']-1));self.assertTrue(r['above_200dma']);self.assertAlmostEqual(r['return_6m'],100*(bars[-1]['c']/bars[-127]['c']-1))
    def test_insufficient_and_duplicate_bars(self):
        self.assertIsNone(m.metrics(self.bars(252)));self.assertIsNone(m.metrics(self.bars(150)*3))
    def test_screen_batch_and_benchmark(self):
        calls=[]
        def fetch(route,params):
            calls.append(params);return {'bars':{s:self.bars() for s in params['symbols'].split(',')}}
        result=m.screen(fetch,['TEST']);self.assertTrue(result['candidates']);self.assertTrue(all(p['feed']=='iex' for p in calls));self.assertTrue(all(r['relative_6m']==0 for r in result['candidates']));self.assertNotIn('SPY',[r['symbol'] for r in result['candidates']])
    def test_screen_failure_no_fake(self):
        def fetch(*args):raise server.ApiFailure('offline',503)
        result=m.screen(fetch,[]);self.assertEqual(result['candidates'],[]);self.assertEqual(len(result['failed_symbols']),result['universe_size'])

class HTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.old=server.DB;server.DB=Path(self.temp.name)/'test.sqlite3';server.CACHE.clear();self.http=ThreadingHTTPServer(('127.0.0.1',0),server.Handler);self.thread=threading.Thread(target=self.http.serve_forever,daemon=True);self.thread.start();self.base=f'http://127.0.0.1:{self.http.server_port}'
    def tearDown(self):self.http.shutdown();self.http.server_close();self.thread.join();server.DB=self.old;self.temp.cleanup()
    def get(self,path):
        with urlopen(self.base+path,timeout=5) as r:return json.load(r)
    def test_routes_and_secrets(self):
        for path in ('/','/assets/app.css','/assets/atlas.js','/assets/favicon.svg','/assets/theme.js'):
            with urlopen(self.base+path,timeout=5) as r:self.assertEqual(r.status,200)
        for path in ('/.env','/data/research.sqlite3','/api/events?days=999','/api/filings?symbol=%3Cscript%3E'):
            with self.assertRaises(HTTPError):urlopen(self.base+path,timeout=5)
        self.assertEqual(self.get('/api/status')['feed'],'iex')
    def test_new_endpoints(self):
        with patch.object(e,'upcoming',return_value={'events':[],'sources':[]}):self.assertEqual(self.get('/api/events?days=7')['events'],[])
        with patch.object(e,'filings',return_value={'filings':[]}):self.assertEqual(self.get('/api/filings?symbol=NVDA')['filings'],[])
        with patch.object(m,'screen',return_value={'candidates':[]}),patch.object(e,'earnings_schedule',return_value={'data':[],'status':'unavailable'}):self.assertEqual(self.get('/api/momentum')['candidates'],[])
    def test_calculation_post(self):
        req=Request(self.base+'/api/calculate/npv',data=json.dumps({'cash_flows':[-100,110],'rate':.1}).encode(),headers={'Content-Type':'application/json'},method='POST')
        with urlopen(req,timeout=5) as r:self.assertEqual(r.status,200)

if __name__=='__main__':unittest.main()
