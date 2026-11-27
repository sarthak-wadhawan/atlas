import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import server

class WatchlistTest(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory()
        self.path=Path(self.dir.name)/'test.sqlite3'
        self.prev=server.DB;server.DB=self.path
    def tearDown(self):
        server.DB=self.prev;self.dir.cleanup()
    def test_add_duplicate_and_remove(self):
        a=server.watchlist_add(['AAPL','MSFT','AAPL'])
        self.assertEqual(a['added'],['AAPL','MSFT'])
        b=server.watchlist_add(['MSFT','NVDA'])
        self.assertEqual(b['duplicates'],['MSFT'])
        self.assertEqual(len(b['symbols']),3)
        self.assertEqual(server.watchlist_remove('MSFT')['symbols'],['AAPL','NVDA'])
    def test_yahoo_csv_with_header(self):
        self.assertEqual(server.yahoo_symbols('Symbol,Last Price,Change\nAAPL,123.4,1\nMSFT,99.5,-2\n'),['AAPL','MSFT'])
    def test_yahoo_without_symbol_column_rejected(self):
        with self.assertRaisesRegex(server.ApiFailure,'Symbol or Ticker'):
            server.yahoo_symbols('Company,Price\nApple,100\n')
    def test_yahoo_invalid_symbol_rejected(self):
        with self.assertRaisesRegex(server.ApiFailure,'Invalid export'):
            server.yahoo_symbols('Symbol\nAAPL\nAAPL/<bad>\n')
    def test_iex_only(self):
        with patch.object(server,'read_credentials',return_value={'APCA_API_KEY_ID':'fake','APCA_API_SECRET_KEY':'fake'}):
            with self.assertRaisesRegex(server.ApiFailure,'IEX feed is required'):
                server.alpaca_get('/v2/stocks/snapshots',{'symbols':'AAPL','feed':'sip'})
    def test_batched_sparklines(self):
        response={'bars':{'AAPL':[{'t':'2026-11-05T05:00:00Z','c':100}],'MSFT':[{'t':'2026-11-05T05:00:00Z','c':200}]}}
        with patch.object(server,'alpaca_get',return_value=response) as fetch:
            r=server.get_sparklines(['AAPL','MSFT']);self.assertEqual(r['feed'],'iex');self.assertEqual(r['histories']['AAPL'][0]['close'],100);self.assertEqual(fetch.call_count,1);self.assertEqual(fetch.call_args.args[1]['feed'],'iex')
    def test_snapshot_parses_actual_values_and_feed(self):
        snapshot={'AAPL':{'latestTrade':{'p':110,'t':'2026-11-05T16:00:00Z'},
            'prevDailyBar':{'c':100},'latestQuote':{'bp':109.9,'ap':110.1},
            'dailyBar':{'o':105,'h':111,'l':104,'c':110,'v':100000}}}
        with patch.object(server,'alpaca_get',return_value=snapshot) as fetch:
            result=server.get_quotes(['AAPL'])
            self.assertEqual(result['feed'],'iex')
            self.assertEqual(result['quotes']['AAPL']['day_change'],10)
            self.assertEqual(result['quotes']['AAPL']['day_change_percent'],10)
            self.assertEqual(fetch.call_args.args[1]['feed'],'iex')

if __name__=='__main__':unittest.main()
