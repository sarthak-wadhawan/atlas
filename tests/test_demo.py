import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from http.client import HTTPConnection
from http.cookies import SimpleCookie
from unittest.mock import patch
from http.server import ThreadingHTTPServer

import server
import demo_session as demo
import atlas_auth
import cloud_store
from api.gateway import handler as Gateway


class Client:
    def __init__(self, port, origin=None):
        self.port=port; self.cookies={}; self.origin=origin or f'http://127.0.0.1:{port}'
    def call(self,path,body=None,origin=True):
        headers={'Host':self.origin.split('://')[1], 'Cookie':'; '.join(f'{k}={v}' for k,v in self.cookies.items())}
        if body is not None:
            headers['Content-Type']='application/json'
            if origin:headers['Origin']=self.origin if origin is True else origin
        conn=HTTPConnection('127.0.0.1',self.port,timeout=5)
        try:
            conn.request('GET' if body is None else 'POST',path,None if body is None else json.dumps(body),headers)
            r=conn.getresponse(); raw=r.read()
            for k,v in r.getheaders():
                if k.lower()=='set-cookie':
                    jar=SimpleCookie();jar.load(v)
                    for n,m in jar.items():
                        if m['max-age']=='0':self.cookies.pop(n,None)
                        else:self.cookies[n]=m.value
            return r.status,json.loads(raw)
        finally:conn.close()
    def login(self):return self.call('/api/auth/demo',{'next':'stocks'})
    def symbols(self):return self.call('/api/watchlist')[1]['symbols']


class DemoTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.old=server.DB
        server.DB=Path(self.temp.name)/'test.sqlite3'
        self.http=ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        self.thread=threading.Thread(target=self.http.serve_forever,daemon=True);self.thread.start()
        self.a=Client(self.http.server_port);self.b=Client(self.http.server_port)
    def tearDown(self):
        self.http.shutdown();self.http.server_close();self.thread.join();server.DB=self.old;self.temp.cleanup()
    def test_isolation_reset_and_real_account(self):
        uid='12345678-1234-1234-1234-123456789abc'
        server.watchlist_add(['REAL'],uid)
        self.assertEqual(self.a.call('/api/watchlist')[0],401)
        self.assertEqual(self.a.login()[0],200);self.assertEqual(self.b.login()[0],200)
        self.assertEqual(self.a.symbols(),list(demo.SEED))
        self.assertEqual(self.a.call('/api/watchlist',{'action':'remove','symbol':'ZM'})[0],200)
        self.assertEqual(self.a.call('/api/watchlist',{'action':'add','symbols':['TEST']})[0],200)
        self.assertIn('TEST',self.a.symbols());self.assertNotIn('ZM',self.a.symbols())
        self.assertEqual(self.b.symbols(),list(demo.SEED));self.assertEqual(server.watchlist_list(uid),['REAL'])
        self.assertEqual(self.a.login()[0],200);self.assertEqual(self.a.symbols(),list(demo.SEED))
        self.assertTrue(self.a.call('/api/auth/session')[1]['user']['demo'])
        self.assertEqual(self.a.call('/api/auth/logout',{})[0],200)
        self.assertEqual(self.a.call('/api/watchlist')[0],401)
    def test_tampering_and_restart(self):
        self.a.login();token=self.a.cookies[demo.COOKIE];payload,sig=token.split('.')
        self.a.cookies[demo.COOKIE]=payload+'.'+('A' if sig[0]!='A' else 'B')+sig[1:]
        self.assertEqual(self.a.call('/api/watchlist')[0],401)
        self.a.cookies[demo.COOKIE]=token
        with patch.object(demo,'LOCAL_KEY',b'new-key'):
            self.assertEqual(self.a.call('/api/watchlist')[0],401)
        with patch.object(demo.time,'time',return_value=time.time()+demo.TTL+1):
            self.assertEqual(self.a.call('/api/watchlist')[0],401)
    def test_csv_is_atomic_and_checks_all_cells(self):
        self.a.login();before=self.a.symbols()
        invalid=['Symbol,Comment\nNEW,=HYPERLINK("evil")\n','Symbol,Comment\nNEW,<script>alert(1)</script>\n', 'Symbol,Price\nNEW,10\nBAD,=1+2\n','Symbol,Price\nNEW\n','Symbol,Symbol\nNEW,OLD\n','Symbol\n"NEW\n"\n','Symbol\nNEW\x00\n','Symbol\n"NEW\n','Symbol\nNEW\n<script>\n']
        for content in invalid:
            with self.subTest(content=content):
                self.assertEqual(self.a.call('/api/watchlist',{'action':'import_yahoo','filename':'watch.csv','content':content})[0],400)
                self.assertEqual(self.a.symbols(),before)
        self.assertEqual(self.a.call('/api/watchlist',{'action':'import_yahoo','filename':'malware.exe','content':'Symbol\nNEW\n'})[0],400)
        self.assertEqual(self.a.call('/api/watchlist',{'action':'import_yahoo','filename':'watch.csv','content':'Symbol,Change\nNEW,-1.25\n'})[0],200)
        self.assertIn('NEW',self.a.symbols())
    def test_input_and_csrf(self):
        self.a.login()
        for symbol in ['<script>',"AAPL';DROP TABLE",'AAPL\n','ß']:
            self.assertEqual(self.a.call('/api/watchlist',{'action':'add','symbols':[symbol]})[0],400)
        self.assertEqual(self.a.call('/api/filings?symbol=%3Cscript%3E')[0],400)
        self.assertEqual(self.a.call('/api/watchlist',{'action':'remove','symbol':'ZM'},origin='https://other.invalid')[0],403)
        self.assertEqual(self.a.call('/api/watchlist',{'action':'remove','symbol':'ZM'},origin=False)[0],403)
        self.assertEqual(self.a.call('/api/auth/reset',{'password':'new-password'})[0],401)
        self.assertEqual(self.a.call('/api/calculate/npv',{'cash_flows':[-100,110],'rate':.1})[0],200)
    def test_original_export(self):
        self.assertEqual(server.yahoo_symbols(Path('watchlist.csv').read_text()),list(demo.SEED))


class CloudDemoTests(unittest.TestCase):
    def test_gateway_no_database_access_and_cold_start(self):
        with patch.object(cloud_store,'enabled',return_value=True),patch.object(cloud_store,'config',return_value=('https://example.invalid/rest/v1/','sb_secret_mock')),patch.object(cloud_store,'rest',side_effect=AssertionError('demo must not access storage')),patch.dict('os.environ',{'ATLAS_PUBLIC_ORIGIN':'https://atlas.example.invalid'}):
            http=ThreadingHTTPServer(('127.0.0.1',0),Gateway);thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
            try:
                a=Client(http.server_port,'https://atlas.example.invalid');b=Client(http.server_port,'https://atlas.example.invalid')
                self.assertEqual(a.call('/api/gateway?__atlas_route=/api/auth/demo',{'next':'stocks'})[0],200)
                self.assertEqual(b.login()[0],200)
                self.assertEqual(a.call('/api/watchlist',{'action':'remove','symbol':'ZM'})[0],200)
                with patch.object(demo,'LOCAL_KEY',b'another-worker'):
                    self.assertNotIn('ZM',a.symbols());self.assertIn('ZM',b.symbols())
                self.assertEqual(a.call('/api/auth/session')[1]['user']['demo'],True)
                self.assertEqual(a.call('/api/auth/logout',{})[0],200)
            finally:http.shutdown();http.server_close();thread.join()

if __name__=='__main__':unittest.main()
