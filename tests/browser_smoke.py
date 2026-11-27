"""Optional offline browser smoke test. Requires Playwright and Chromium. Fixture data is never used by production routes."""
import sys, asyncio, json, threading
from datetime import date, timedelta, datetime, timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from http.server import ThreadingHTTPServer
from playwright.async_api import async_playwright
out=Path('artifacts/browser-smoke');out.mkdir(parents=True,exist_ok=True)
today=date.today();now=datetime.now(timezone.utc).isoformat();symbols=['NVDA','AAPL','SPY']
rows=[{'date':(today+timedelta(days=i)).isoformat(),'time':t,'title':title,'category':cat,'description':desc,'source':source,'url':'https://www.sec.gov/','days_until':i,'watchlist':True,'timing':'After close' if not t else None} for i,t,title,cat,desc,source in [(1,'08:30','Employment Situation','Economic data','Labor-market conditions and rate expectations.','BLS'),(1,'10:00','Job Openings and Labor Turnover','Economic data','Labor-market conditions and rate expectations.','BLS'),(3,None,'NVDA earnings','Earnings','Quarterly results and guidance; date may change.','Finnhub'),(5,'08:30','Consumer Price Index','Economic data','Inflation pressures and interest-rate expectations.','BLS'),(10,'14:00','Federal Reserve rate decision','Central banks','Policy statement and interest-rate outlook.','Federal Reserve')]]
async def main():
 async with async_playwright() as p:
  import os
  executable=os.environ.get('ATLAS_TEST_CHROMIUM')
  browser=await p.chromium.launch(**({'executable_path':executable} if executable else {}),headless=True,args=['--disable-dev-shm-usage'])
  page=await browser.new_page(viewport={'width':1280,'height':800},color_scheme='light',reduced_motion='reduce');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  # Offline DOM test using exact project assets and an injected fetch fixture.
  async def bridge(path,body=None):
   from urllib.parse import urlsplit,parse_qs
   p=urlsplit(path).path;qs=parse_qs(urlsplit(path).query)
   if p=='/api/status':return {'configured':True,'feed':'iex'}
   if p=='/api/watchlist':
    if body and body['action']=='add':
     symbols.extend(x for x in body['symbols'] if x not in symbols);return {'symbols':symbols,'added':body['symbols'],'duplicates':[]}
    if body and body['action']=='remove':symbols.remove(body['symbol'])
    return {'symbols':symbols}
   if p=='/api/quotes':return {'feed':'iex','retrieved_at':now,'quotes':{s:{'last':145.25,'day_close':145,'prev_close':142,'day_change':3,'day_change_percent':2.1127,'trade_time':now,'open':143,'high':146,'low':142,'volume':100000,'bid':145,'ask':145.5} for s in symbols}}
   if p=='/api/sparklines':return {'feed':'iex','histories':{s:[{'date':(today-timedelta(days=20-i)).isoformat(),'close':100+i+3*(i%4)} for i in range(20)] for s in symbols}}
   if p=='/api/history':return {'feed':'iex','bars':[{'date':(today-timedelta(days=20-i)).isoformat(),'close':100+i+3*(i%4)} for i in range(20)]}
   if p=='/api/news':return {'articles':[]}
   if p=='/api/events':return {'events':[r for r in rows if r['days_until']<=int(qs.get('days',['14'])[0])],'sources':[{'source':s,'status':'ok','retrieved_at':now} for s in ['BLS','BEA','Federal Reserve','Finnhub','Census Bureau']],'timezone':'America/New_York'}
   if p=='/api/filings':return {'status':'ok','retrieved_at':now,'filings':[{'date':today.isoformat(),'form':'8-K','company':'NVIDIA Corporation','description':'Material event or earnings disclosure','accepted_at':now,'url':'https://www.sec.gov/'}]}
   if p=='/api/momentum':return {'candidates':[{'symbol':'NVDA','watchlist':True,'as_of':today.isoformat(),'momentum_12_1':45.3,'return_6m':22.4,'relative_6m':10.3,'return_1m':4.3,'avg_dollar_volume_20':2350000,'earnings_status':'Upcoming '+(today+timedelta(days=3)).isoformat()}],'universe_size':46,'failed_symbols':[],'excluded':[],'benchmark':{'return_6m':12.1}}
   if p.startswith('/api/calculate/'):return {'result':server.calculations.calculate(p.split('/')[-1],body)}
   return {}
  await page.expose_function('fixtureFetch',bridge)
  html=(server.ROOT/'index.html').read_text()
  html=html.replace('<script src="/assets/theme.js"></script>','').replace('<script defer src="/assets/app.js"></script>','').replace('<script defer src="/assets/atlas.js"></script>','').replace('<link rel="stylesheet" href="/assets/app.css">','<style>'+ (server.ROOT/'assets/app.css').read_text()+'</style>').replace('<link rel="icon" type="image/svg+xml" href="/assets/favicon.svg">','')
  await page.set_content(html)
  await page.evaluate("() => { const saved=new Map();Object.defineProperty(window,'localStorage',{value:{getItem:k=>saved.get(k)||null,setItem:(k,v)=>saved.set(k,v)},configurable:true});window.fetch=async(p,o={})=>({ok:true,json:()=>window.fixtureFetch(p,o.body?JSON.parse(o.body):null)}); }")
  for f in ['theme.js','app.js','atlas.js']:await page.add_script_tag(content=(server.ROOT/'assets'/f).read_text())
  await page.locator('.hero-title').wait_for();await page.screenshot(path=str(out/'landing-light.png'))
  await page.locator('#landing [data-theme-toggle]').click();assert await page.locator('html').get_attribute('data-theme')=='dark';await page.screenshot(path=str(out/'landing-dark.png'))
  assert await page.evaluate("localStorage.getItem('atlas-theme')")=='dark'
  await page.evaluate("document.documentElement.dataset.theme='light'");await page.add_script_tag(content=(server.ROOT/'assets/theme.js').read_text());assert await page.locator('html').get_attribute('data-theme')=='dark'
  await page.get_by_role('link',name='News',exact=True).click();await page.get_by_text('NVDA earnings',exact=True).wait_for();await page.screenshot(path=str(out/'news-dark.png'))
  await page.locator('#workspace-shell [data-theme-toggle]').click();await page.screenshot(path=str(out/'news-light.png'))
  await page.get_by_role('button',name='Earnings',exact=True).click();assert await page.locator('.event-row').count()==1
  await page.get_by_role('button',name='All events',exact=True).click();await page.locator('#event-days').select_option('7');await page.wait_for_function("document.querySelectorAll('.event-row').length === 4")
  await page.get_by_role('button',name='SEC filings',exact=True).click();await page.get_by_text('NVIDIA Corporation',exact=True).wait_for();await page.screenshot(path=str(out/'sec-light.png'))
  await page.get_by_role('button',name='Stocks',exact=True).click();await page.get_by_text('$145.25',exact=True).first.wait_for();await page.screenshot(path=str(out/'stocks-light.png'))
  await page.locator('#add-symbol').fill('MSFT');await page.locator('#add-form button').click();await page.locator('[data-stock="MSFT"]').wait_for();await page.locator('[data-remove="MSFT"]').click();await page.locator('[data-stock="MSFT"]').wait_for(state='detached')
  await page.locator('[data-stock="NVDA"]').click();await page.locator('#stock-chart svg').wait_for();await page.locator('[data-range="1Y"]').click();await page.locator('#stock-chart svg').wait_for();await page.locator('#close-stock').click()
  await page.get_by_role('button',name='Stock picks').click();await page.get_by_text('45.3%',exact=True).wait_for();await page.screenshot(path=str(out/'momentum-light.png'))
  await page.get_by_role('button',name='Analyze',exact=True).click();await page.locator('[data-tool="npv"]').click();await page.locator('#field-cash_flows').fill('-100,110');await page.locator('#field-rate').fill('10');await page.get_by_role('button',name='Calculate',exact=True).click();await page.locator('.result-tile').first.wait_for();await page.screenshot(path=str(out/'analyze-light.png'))
  await page.locator('.result-tile .value-button').first.click();assert await page.locator('#explain-panel').is_visible();await page.keyboard.press('Escape');assert not await page.locator('#explain-panel').is_visible()
  await page.set_viewport_size({'width':390,'height':844});await page.get_by_role('button',name='News',exact=True).click();await page.get_by_role('button',name='All events',exact=True).click();await page.locator('.event-row').first.wait_for();await page.screenshot(path=str(out/'news-mobile.png'));assert await page.evaluate('document.documentElement.scrollWidth <= innerWidth')
  await page.get_by_role('button',name='Stocks',exact=True).click();await page.get_by_role('button',name='Watchlist',exact=True).click();await page.locator('[data-stock="NVDA"]').wait_for();assert await page.evaluate('document.documentElement.scrollWidth <= innerWidth');await page.screenshot(path=str(out/'stocks-mobile.png'))
  await page.locator('.sidebar .brand').click();await page.locator('.hero-title').wait_for();assert await page.evaluate('document.documentElement.scrollWidth <= innerWidth');await page.screenshot(path=str(out/'landing-mobile.png'))
  assert not errors,errors
  print('Browser smoke passed: landing, theme storage read/write (fixture), navigation, events, filtering, date range, SEC, stock add/remove, chart range, momentum, calculator, modal, mobile widths. No JS runtime errors.')
  await browser.close()
if __name__=='__main__':asyncio.run(main())
