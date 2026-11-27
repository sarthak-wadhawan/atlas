'use strict';
// Watchlist and Cluster A. All finance definitions/methods not stated in
// the attached syllabus are labeled as standard textbook knowledge.
const $=id=>document.getElementById(id);
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money=n=>n!==null&&n!==undefined&&n!==''&&Number.isFinite(Number(n))?'$'+Number(n).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:4}):'Unavailable';
const fixed=(n,places=5)=>n!==null&&n!==undefined&&n!==''&&Number.isFinite(Number(n))?Number(n).toLocaleString('en-US',{maximumFractionDigits:places}):'Unavailable';
const percent=n=>n!==null&&n!==undefined&&n!==''&&Number.isFinite(Number(n))?fixed(n,3)+'%':'Unavailable';
const signedMoney=n=>n!==null&&n!==undefined&&n!==''&&Number.isFinite(Number(n))?(Number(n)>=0?'+':'−')+money(Math.abs(n)):'Unavailable';
const stamp=s=>s?new Date(s).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'}):'Time unavailable';
const STANDARD='Standard definition — not from course material';
const SOURCE={
  'C49':'course(1).txt — Week 14, Module 13, lines 220–227 (C49); equations not provided.',
  'C50':'course(1).txt — Week 14, Module 13, lines 220–227 (C50); equations not provided.',
  'C42':'course(1).txt — Week 12, Module 11, lines 188–199 (C42); payoff equations not provided.',
  'C53':'course(1).txt — Week 15, Module 14, lines 233–242 (C53).',
  'C54':'course(1).txt — Week 15, Module 14, lines 233–242 (C54); solution algorithm not provided.',
  'C9':'course(1).txt — Week 2, Module 2, lines 24–40 (C9); formula and timing conventions not provided.',
  'C10':'course(1).txt — Week 2, Module 2, lines 24–40 (C10); formula not provided.',
  'C27':'course(1).txt — Week 6, Module 6, lines 96–106 (C27); formula not provided.'
};
const SOURCE_LINKS={course:'/source/course',perplexity:'/source/perplexity'};
const state={symbols:[],quotes:{},histories:{},detail:'',range:'3M',tool:'bs-call',examples:new Map(),id:0,feedOk:false,configured:false,refreshTimer:null};
const refs=(course,perplexity='')=>({course:course||'not explained in source',perplexity});
function explainEntry(title,question,example,formula,inputs,source,standard=true){return {title,question,example,formula,inputs,source,standard};}
function register(info){const id='x'+(++state.id);state.examples.set(id,info);return id;}
function pruneExamples(){const used=new Set([...document.querySelectorAll('[data-explain]')].map(el=>el.dataset.explain));for(const id of state.examples.keys())if(!used.has(id))state.examples.delete(id);}
function valueBtn(value,title,info,extra=''){const id=register(info);return `<button type="button" class="value-button ${extra}" data-explain="${id}" aria-label="Explain ${esc(title)}"><strong>${esc(value)}</strong><small>${esc(title)}</small></button>`;}
function sourceHtml(text){if(!text||text==='not explained in source')return '<p>not explained in source</p>';
  return `<p class="source-line">${esc(text)}</p><p class="source-line"><a href="${SOURCE_LINKS.course}" target="_blank" rel="noopener noreferrer">Open attached course material</a> · <a href="${SOURCE_LINKS.perplexity}" target="_blank" rel="noopener noreferrer">Open attached Perplexity material</a></p>`;}
let previousFocus=null;
function showExplain(info){if(!info)return;previousFocus=document.activeElement;
  const q=info.question||'not explained in source',ex=info.example||'not explained in source',formula=info.formula||'not explained in source',inputs=info.inputs||'not explained in source';
  $('explain-title').textContent=info.title;
  $('explain-content').innerHTML=`${info.standard?`<span class="label-source">${STANDARD}</span>`:''}
    <h3>1. What question does this answer?</h3><p>${esc(q)}</p>
    <h3>2. Worked example with real numbers</h3><p class="worked">${esc(ex)}</p>
    <h3>3. Formula and inputs actually used</h3><div class="formula">${esc(formula)}\n\nInputs used: ${esc(inputs)}</div>
    <h3>4. Source citation</h3>${sourceHtml(info.source)}`;
  $('explain-shade').hidden=false;$('explain-panel').hidden=false;document.body.style.overflow='hidden';$('explain-panel').focus();
}
function closeExplain(){$('explain-shade').hidden=true;$('explain-panel').hidden=true;document.body.style.overflow='';if(previousFocus?.isConnected)previousFocus.focus();}
const TERMS={
  iex:explainEntry('IEX (single-exchange market data)','Does this price information cover the entire U.S. stock market?',
    'If the latest IEX stock trade is $100.05, the screen displays that actual quote and its timestamp. It does not invent a substitute exchange price.',
    'No calculation. Alpaca stock API explicitly requests feed=iex.','feed=iex; quote timestamp from latestTrade.t',
    'perplexity(1).txt — lines 129–137 discuss the difference between partial venue feeds and consolidated data; provider: Alpaca stock snapshot API.',true),
  strike:explainEntry('Strike price','At what fixed price does an option contract let its owner buy or sell the stock?',
    'A call with a $105 strike can buy at $105. If the stock ends at $120, the call has $15 of value per share before the premium.',
    'Call payoff per share at expiry = max(stock price − strike, 0).','Example: stock $120, strike $105.',
    'perplexity(1).txt — lines 66–85 discuss option obligations; the specific payoff equation is a standard textbook definition.',true),
  volatility:explainEntry('Volatility','How much has a price tended to move around, expressed as an annual rate?',
    'If the model input is 25%, the calculator uses 0.25 as the annual volatility input. It is not a guaranteed future move.',
    'Model volatility input = entered percent ÷ 100.','Example: 25% → 0.25.',
    'course(1).txt — Weeks 14–15 name Black–Scholes and implied volatility; definition and conversion are standard textbook knowledge.',true),
  implied:explainEntry('Implied volatility','What volatility level makes this formula reproduce the option price somebody entered?',
    'If a call costs $4.20, the calculator searches for the volatility that makes its calculated call price equal $4.20 for the same contract inputs.',
    'Find σ such that Black–Scholes price(σ) = entered market option price.','Market price, stock price, strike, days, rate, dividend yield, option type.',
    'course(1).txt — Week 15, Module 14 (C54); perplexity(1).txt — lines 149–168.',true),
  npv:explainEntry('NPV (net present value)','What is a series of payments worth today after allowing for a chosen rate?',
    'With $−100 today and $110 one period later at 10%, the result is −100 + 110/1.10 = $0.',
    'NPV = sum(cash_flow[t] / (1 + rate)^t), starting at t=0.','Cash flows: -100, 110; rate: 10%.',SOURCE.C9,true),
  irr:explainEntry('IRR (internal rate of return)','Which rate makes the present value of the payments add up to zero?',
    'With $−100 today and $110 one period later, the zero-value rate is 10%, because −100 + 110/1.10 = 0.',
    'Find rate r where sum(cash_flow[t] / (1 + r)^t) = 0.','Cash flows: -100, 110.',SOURCE.C10,true),
  covariance:explainEntry('Sample covariance','Did two sets of historical changes tend to move in the same direction?',
    'For A returns 1%, 2%, 3% and B returns 2%, 4%, 6%, sample covariance is 0.0002 when returns are entered as decimals.',
    'sampleCov(A,B) = Σ[(Ai−mean(A))(Bi−mean(B))] / (n−1).','A: .01,.02,.03; B: .02,.04,.06; n=3.',SOURCE.C27,true),
  benchmark:explainEntry('Benchmark','What is another set of prices used for comparison?',
    'If one investment gained 8% and a comparison investment gained 6% over the same period, their difference is 2 percentage points.',
    'Difference = first period return − comparison period return.','Example: 8% and 6%.','perplexity(1).txt — lines 55–60, 251–258 mention benchmark comparison; method is a standard definition.',true),
  tradecost:explainEntry('Trade cost','What money could be lost to fees and price differences when buying or selling?',
    'If a service charged $2 to buy and $2 to sell, total stated fees would be $4, without counting any additional price difference.',
    'Explicit fees = $2 + $2 = $4.','Example: buy fee $2; sell fee $2.','perplexity(1).txt — lines 153–168 and 488–490 list trading frictions; arithmetic is a standard definition.',true),
  eps:explainEntry('EPS (earnings per share)','How much of a company’s reported profit corresponds to one share?',
    'A company reporting $100 of profit divided among 50 shares would have $2 per share, using that simplified example.',
    'EPS = earnings available to common shares ÷ weighted-average common shares.','Example: $100 and 50 shares.',
    'perplexity(1).txt — lines 49–64 refer to earnings surprises; exact EPS calculation is not explained in source.',true)
};
Object.assign(TERMS,{
 call:explainEntry('Call option','What can the owner of a call option choose to do?',
  'With a $100 strike, if the stock finishes at $120, its expiration payoff is $20 per share before subtracting the premium paid.',
  'Call payoff at expiration = max(final stock price − strike, 0).','Example stock $120, strike $100.',
  'course(1).txt — Week 11, Module 10 mentions option terminology; exact explanation is standard textbook knowledge.',true),
 put:explainEntry('Put option','What can the owner of a put option choose to do?',
  'With a $100 strike, if the stock finishes at $80, its expiration payoff is $20 per share before subtracting the premium paid.',
  'Put payoff at expiration = max(strike − final stock price, 0).','Example stock $80, strike $100.',
  'course(1).txt — Week 11, Module 10 mentions option terminology; exact explanation is standard textbook knowledge.',true),
 payoff:explainEntry('Payoff versus profit','How much would an option position pay, and how much would remain after its initial cost?',
  'If an option pays $20 at expiration and cost $5, payoff is $20 and profit is $15 per share before other trading costs.',
  'Profit = expiration payoff − premium paid.','Example: payoff $20, premium $5.',SOURCE.C42,true),
 rate:explainEntry('Risk-free rate','Which interest-rate assumption is used to discount future option payments?',
  'Entering 5% means the model uses the number 0.05 per year, not five dollars.',
  'Decimal annual rate = entered percentage / 100.','Example: 5% → 0.05.',SOURCE.C49,true),
 dividend:explainEntry('Dividend yield','What stock-payout rate should be included in this calculation?',
  'Entering a continuous dividend yield of 2% means the model uses 0.02 per year.',
  'Decimal annual yield = entered percentage / 100.','Example: 2% → 0.02.',SOURCE.C49,true),
 returns:explainEntry('Historical returns','What fraction did a price gain or lose over each of the periods you supplied?',
  'If a price went from $100 to $103 in a period, its simple return is (103 − 100) / 100 = 0.03, or 3%.',
  'Simple return = (ending price / starting price) − 1.','Example: 100, 103.',
  'course(1).txt — Week 4, Module 4 asks for stock return calculations; method is standard textbook knowledge.',true),
 premium:explainEntry('Option premium','How much does one share of an option contract cost to purchase, or bring in when sold?',
  'If a contract covers 100 shares and the quoted premium is $2 per share, the amount paid or received is $200 before fees.',
  'Total premium amount = price per share × shares per contract × number of contracts.',
  'Example: $2 × 100 shares × 1 contract = $200.',
  'course(1).txt — Week 11, Module 10 mentions option premiums; arithmetic and wording are standard textbook knowledge.',true)
});
function term(label,key){return `<button type="button" class="term-link" data-term="${esc(key)}">${esc(label)}</button>`;}
function toast(message,error=false){const el=$('toast');el.textContent=message;el.className='toast '+(error?'error':'');el.hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>el.hidden=true,5500);}
async function api(path,body){const opt=body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)};
  let response;try{response=await fetch(path,opt)}catch{throw Error('Local server not reachable.');}
  if(response.status===401){const route=location.hash.slice(1);if(['stocks','analyze','news'].includes(route))window.atlasSignIn(route);throw Error('Sign in to continue.');}
  const data=await response.json().catch(()=>({error:'Server returned unreadable data.'}));if(!response.ok)throw Error(data.error||`HTTP ${response.status}`);return data;
}
function notice(message){$('watchlist-notice').textContent=message;$('watchlist-notice').hidden=!message;}
function view(name){if(window.atlasNavigate)window.atlasNavigate(name);}
function iexStatus(){return explainEntry('IEX data status','What market data is Atlas using?',
  state.configured?'Alpaca credentials are present. Atlas requests single-exchange IEX data; individual quotes still need to load.':'No Alpaca key pair was found, so current quotes cannot be displayed.',
  'Request feed=iex. IEX is a single exchange, not consolidated market data.','Configured: '+state.configured+'; IEX quote load: '+state.feedOk,
  'perplexity(1).txt — lines 125–137; Alpaca API stock snapshots feed=iex.',true);}
function quoteExplain(sym,key,label,value){const q=state.quotes[sym]||{};
  const date=stamp(q.trade_time),base=`Ticker ${sym}; Alpaca feed IEX; last trade ${q.last}; trade time ${q.trade_time}; session close ${q.day_close}; prior close ${q.prev_close}`;
  let question,example,formula,inputs=base;
  if(key==='last'){question='What price was reported in the latest stock trade?';example=q.last==null?'No IEX trade is available for this ticker. Illustrative textbook example, not a quote: a reported trade at $102 means that trade took place at $102 per share.':`For ${sym}, Alpaca reports ${money(q.last)} for the latest trade at ${date}.`;formula='Direct reported value: latestTrade.p; no arithmetic.';}
  else if(key==='day_change'){question='How many dollars higher or lower is the latest daily bar close than the previous closing price?';example=q.day_change==null?'No IEX quote is available. Illustrative textbook example, not an observed quote: $102 − $100 = +$2.':`For ${sym}, ${money(q.day_close)} − ${money(q.prev_close)} = ${signedMoney(q.day_change)}.`;formula='Day dollar change = latest daily session price − previous daily close.';}
  else if(key==='day_change_percent'){question='How large is today’s price change compared with the previous close?';example=q.day_change_percent==null?'No IEX quote is available. Illustrative textbook example, not an observed quote: ($102 − $100) ÷ $100 × 100 = +2%.':`For ${sym}, (${fixed(q.day_close)} − ${fixed(q.prev_close)}) ÷ ${fixed(q.prev_close)} × 100 = ${percent(q.day_change_percent)}.`;formula='Day percentage change = (daily session price − previous close) ÷ previous close × 100.';}
  else {question=`What ${label.toLowerCase()} was reported for this stock?`;example=value==null?'No value for this field was supplied in the IEX snapshot; no real-number example can be calculated from this response.':`For ${sym}, Alpaca reports ${fixed(value)} as its ${label.toLowerCase()} in the latest IEX snapshot.`;formula='Direct reported field in Alpaca snapshot; no arithmetic.';inputs=`Ticker ${sym}; field ${key}; value ${value}; snapshot retrieved at ${$('refresh-time').textContent}`;}
  return explainEntry(sym+' — '+label,question,example,formula,inputs,'not explained in source',true);
}
function historyExplain(sym,bars,label){if(!bars.length)return explainEntry(sym+' — '+label,'What happened to the reported prices?','not explained in source','not explained in source','No chart data.','not explained in source',true);
 const first=bars[0],last=bars[bars.length-1];return explainEntry(`${sym} — ${label}`,'How did the stock’s historical closing prices change over the selected period?',
  `The first displayed closing price is ${money(first.close)} (${first.date}); the last is ${money(last.close)} (${last.date}). The difference is ${signedMoney(Number(last.close)-Number(first.close))}.`,
  'Difference between two displayed closes = last close − first close. Chart line connects actual daily closing prices.',
  `${sym}, ${label==='Sparkline'?'1M':state.range}; ${bars.length} split-adjusted daily closing observations, Alpaca IEX.`,
  'not explained in source',true);
}
function svgLine(points,color='var(--ink)',zero=false){if(!points.length)return '';
 const min=Math.min(...points),max=Math.max(...points),span=Math.max(max-min,1e-9),coords=points.map((n,i)=>`${(i/(points.length-1||1)*800).toFixed(2)},${(190-(n-min)/span*170).toFixed(2)}`).join(' ');
 return `<svg viewBox="0 0 800 200" preserveAspectRatio="none" aria-hidden="true"><polyline fill="none" stroke="${color}" stroke-width="3" points="${coords}" stroke-linejoin="round" stroke-linecap="round"/></svg>`;
}
function renderRows(){if(!state.symbols.length){$('watchlist-rows').innerHTML='<p class="muted">Add a ticker above to display its actual IEX market quotes.</p>';return;}
 $('watchlist-rows').innerHTML=state.symbols.map(s=>{const q=state.quotes[s]||{},hist=state.histories[s]||[],bars=hist.map(x=>Number(x.close)).filter(Number.isFinite);
  const unavailable='Unavailable';let change='Unavailable',dc='Unavailable';
  if(Number.isFinite(Number(q.day_change))&&q.day_change!==null&&q.day_change!==undefined)change=signedMoney(q.day_change);
  if(Number.isFinite(Number(q.day_change_percent))&&q.day_change_percent!==null&&q.day_change_percent!==undefined)dc=percent(q.day_change_percent);
  return `<div class="watch-row"><button class="ticker-open" data-stock="${esc(s)}" aria-label="Open ${esc(s)} details">${esc(s)}</button>
    ${valueBtn(q.last==null?unavailable:money(q.last),'Last trade',quoteExplain(s,'last','Last trade',q.last))}
    ${valueBtn(dc+' / '+change,'Day change',quoteExplain(s,'day_change_percent','Day change',q.day_change_percent),'delta '+(Number(q.day_change)<0?'negative':'positive'))}
    <button class="price-spark" data-spark="${esc(s)}" aria-label="Explain ${esc(s)} historical sparkline">${bars.length>=2?svgLine(bars,Number(bars[bars.length-1])<Number(bars[0])?'var(--ink)':'var(--ink)'):'<small>History unavailable</small>'}</button>
    <button class="row-remove" data-remove="${esc(s)}" aria-label="Remove ${esc(s)}">Remove</button></div>`;
 }).join('');pruneExamples();
}
async function loadWatchlist(){const data=await api('/api/watchlist');state.symbols=data.symbols;renderRows();}
let quoteBusy=false;
async function refreshQuotes(){if(quoteBusy)return; if(!state.symbols.length){notice('');$('status-label').textContent='Watchlist empty';renderRows();return;}
 quoteBusy=true;try{const r=await api('/api/quotes?symbols='+encodeURIComponent(state.symbols.join(',')));
  if(r.feed!=='iex')throw Error('Unexpected quote feed.');state.quotes=r.quotes||{};state.feedOk=true;$('quote-status').classList.toggle('live',state.feedOk);
  $('status-label').textContent=state.feedOk?'Quotes available':'Quotes unavailable';$('refresh-time').innerHTML=valueBtn(stamp(r.retrieved_at),'Data retrieved',explainEntry('Data retrieval time','When did this screen retrieve the quote response?',`The response was retrieved at ${stamp(r.retrieved_at)}. The actual latest trade may have an earlier time.`, 'Direct timestamp returned by the gateway; no calculation.',`Alpaca IEX response retrieved_at=${r.retrieved_at}`,'not explained in source',true),'small');
  notice('');renderRows();if(state.detail)renderStockStats();
 }catch(e){state.feedOk=false;state.quotes={};$('refresh-time').textContent='';$('quote-status').classList.remove('live');$('status-label').textContent='Quotes unavailable';notice(e.message);renderRows();}finally{quoteBusy=false;}
}
async function loadHistory(sym,range='3M'){try{const d=await api('/api/history?symbol='+encodeURIComponent(sym)+'&range='+encodeURIComponent(range));
  if(d.feed!=='iex')throw Error('Non-IEX price history rejected.');if(range==='1M')state.histories[sym]=d.bars||[];
  if(state.detail===sym&&state.range===range){state.detailBars=d.bars||[];renderStockChart();}renderRows();
 }catch(e){if(state.detail===sym&&state.range===range){state.detailBars=[];$('stock-chart').textContent=e.message;$('chart-caption').textContent='';}}}
let historyBusy=false;let lastHistoryRefresh=0;
async function refreshHistories(force=false){
  if(historyBusy||!state.feedOk||!state.symbols.length)return;
  if(!force&&Date.now()-lastHistoryRefresh<180000&&state.symbols.every(s=>state.histories[s]))return;
  historyBusy=true;
  try{const result=await api('/api/sparklines');if(result.feed!=='iex')throw Error('Non-IEX history rejected.');
    for(const sym of state.symbols)state.histories[sym]=result.histories[sym]||[];
    lastHistoryRefresh=Date.now();renderRows();
  }catch(e){notice('Price history unavailable: '+e.message);}
  finally{historyBusy=false;}
}
async function openDetail(sym){if(!state.symbols.includes(sym))return;state.detail=sym;state.range='3M';state.detailBars=[];$('stock-title').textContent=sym;
 $('stock-detail').hidden=false;document.querySelectorAll('[data-range]').forEach(b=>b.classList.toggle('active',b.dataset.range===state.range));
 renderStockStats();$('stock-chart').textContent='Loading IEX price history…';$('stock-news').textContent='Loading ticker news…';
 const results=await Promise.allSettled([loadHistory(sym,'3M'),loadNews(sym)]);
 $('stock-detail').scrollIntoView({behavior:'smooth',block:'start'});
}
function renderStockStats(){const sym=state.detail;if(!sym)return;const q=state.quotes[sym]||{};
 const specs=[['Latest trade','last',q.last,money],['Previous close','prev_close',q.prev_close,money],
  ['Day open','open',q.open,money],['Day high','high',q.high,money],['Day low','low',q.low,money],
  ['Day volume','volume',q.volume,x=>fixed(x,0)],['Bid','bid',q.bid,money],['Ask','ask',q.ask,money]];
 $('stock-stats').innerHTML=specs.map(([label,key,n,fn])=>`<div class="stat-card"><small>${esc(label)}</small>${valueBtn(n==null?'Unavailable':fn(n),label,quoteExplain(sym,key,label,n))}</div>`).join('');
}
function renderStockChart(){const sym=state.detail;if(!sym)return;const bars=state.detailBars||[];
 $('stock-chart').innerHTML=bars.length>=2?`<button type="button" data-chart="${esc(sym)}" aria-label="Explain ${esc(sym)} historical prices">${svgLine(bars.map(b=>Number(b.close)))}</button>`:'No historical daily prices were returned for this period.';
 $('chart-caption').innerHTML=bars.length?`<button type="button" class="term-link" data-chart="${esc(sym)}">${esc(bars[0].date)} to ${esc(bars[bars.length-1].date)} · ${bars.length} split-adjusted daily observations</button> · Alpaca IEX · <button class="term-link" data-term="iex">What is IEX?</button>`:'No prices for selected period.';
}
async function loadNews(sym){if(state.detail!==sym)return;
 try{const d=await api('/api/news?symbol='+encodeURIComponent(sym));
 if(state.detail!==sym)return;const articles=d.articles||[];
 $('stock-news').innerHTML=articles.length?articles.map((n,i)=>`<article class="news-item"><a href="${esc(n.url)}" rel="noopener noreferrer" target="_blank">${esc(n.headline)}</a><div class="meta">${esc(n.source)} · <button type="button" data-newsdate="${i}">${esc(stamp(n.created_at))}</button></div></article>`).join(''):'No ticker-specific news returned by Alpaca.';
 state.currentNews=articles;
 }catch(e){$('stock-news').textContent=e.message;}
}
async function addTicker(sym){const result=await api('/api/watchlist',{action:'add',symbols:[sym.toUpperCase().trim()]});
 state.symbols=result.symbols;renderRows();notice(result.duplicates.length?result.duplicates.join(', ')+' already in watchlist.':'');
 await Promise.allSettled([refreshQuotes(),loadHistory(sym.toUpperCase().trim(),'1M')]);}
async function removeTicker(sym){const r=await api('/api/watchlist',{action:'remove',symbol:sym});state.symbols=r.symbols;
 delete state.quotes[sym];delete state.histories[sym];if(state.detail===sym){state.detail='';$('stock-detail').hidden=true;}renderRows();}
async function importYahoo(){const file=$('yahoo-file').files[0];if(!file){toast('Select a Yahoo Finance watchlist export first.',true);return;}
 if(file.size>2_000_000){toast('The export exceeds 2 MB.',true);return;}
 try{const result=await api('/api/watchlist',{action:'import_yahoo',content:await file.text()});
 state.symbols=result.symbols;renderRows();notice(`${result.added.length} new ticker(s) imported from the selected export; ${result.duplicates.length} already present.`);
 await refreshQuotes();await refreshHistories();$('yahoo-file').value='';
 }catch(e){notice(e.message);toast(e.message,true);}}
// Financial tool definitions. No ranking, signals, recommendations, or decisions.
const bsFields=[
 ['spot','Stock price ($)','number','Enter the observed or hypothetical stock price',true],
 ['strike','Strike price ($)','number','Enter strike price',true,'strike'],
 ['days','Days to expiration','number','Enter number of calendar days',true],
 ['volatility','Volatility (% per year)','number','Enter annualized volatility as a percent',true,'volatility'],
 ['rate','Risk-free rate (% per year)','number','Enter your assumption',true,'rate'],
 ['dividend_yield','Continuous dividend yield (% per year)','number','Enter your assumption (use 0 only if appropriate)',true,'dividend']
];
const tools={
 'bs-call':{code:'C49',title:'Black–Scholes call price',why:'Estimate what a call option would cost according to a standard mathematical model, using values you enter.',fields:bsFields,action:'black_scholes'},
 'bs-put':{code:'C50',title:'Black–Scholes put price',why:'Estimate what a put option would cost according to the same model, using values you enter.',fields:bsFields,action:'black_scholes'},
 payoff:{code:'C42',title:'Option payoff and profit',why:'See how much a specified option position pays at expiration, before and after its premium.',fields:[['low','Lowest stock price to examine ($)','number','Enter starting scenario',true],['high','Highest stock price to examine ($)','number','Enter ending scenario',true],['step','Step between stock prices ($)','number','Enter a positive increment',true]],action:'payoff'},
 comparison:{code:'C53',title:'Model price versus market price',why:'Compare a model result with the market option price you observed for the same contract.',fields:[['contract_id','Contract identifier (ticker, type, expiry)','text','Enter the exact contract identifier',true],['option_type','Option type','select','call|put',true],...bsFields,['market_price','Observed market option premium ($ per share)','number','Enter the real quote for this same contract',true,'premium']],action:'comparison'},
 iv:{code:'C54',title:'Implied volatility',why:'Find the volatility number that makes the option model match the market premium you entered.',fields:[['option_type','Option type','select','call|put',true],['market_price','Observed market option premium ($ per share)','number','Enter the observed price',true,'premium'],...bsFields.filter(f=>f[0]!=='volatility')],action:'implied_volatility'},
 npv:{code:'C9',title:'Net present value',why:'Compare money received or paid in different periods using a discount rate you choose.',fields:[['cash_flows','Cash flows, beginning with period 0','textarea','Example: -100, 60, 60 (amounts for consecutive equal periods)',true],['rate','Discount rate (%) per period','number','Enter a rate matching the cash-flow periods',true]],action:'npv'},
 irr:{code:'C10',title:'Internal rate of return',why:'Find the rate at which the money you pay and receive has a net present value of zero.',fields:[['cash_flows','Cash flows, beginning with period 0','textarea','Example: -100, 60, 60 (consecutive equal periods)',true]],action:'irr'},
 covariance:{code:'C27',title:'Sample variance–covariance matrix',why:'Measure how historical percentage changes in several assets moved together.',fields:[['series','Aligned asset returns (decimal form)','textarea','One asset per line: AAPL: 0.01, -0.02, 0.03\nMSFT: 0.02, -0.01, 0.04',true]],action:'covariance'}
};
function fieldHTML(field){const [id,label,kind,placeholder,required,termId]=field;
 const labelMarkup=termId?term(label,termId):id==='series'?term(label,'returns'):esc(label);
 const control=kind==='textarea'?`<textarea id="field-${id}" placeholder="${esc(placeholder)}" required></textarea>`:
 kind==='select'?`<select id="field-${id}" required>${placeholder.split('|').map(x=>`<option value="${esc(x)}">${esc(x)}</option>`).join('')}</select>`:
 `<input id="field-${id}" type="${kind}" ${kind==='number'?'step="any"':''} placeholder="${esc(placeholder)}" ${required?'required':''}>`;
 return `<div class="${kind==='textarea'?'wide':''}"><label class="label-line" for="field-${id}">${labelMarkup}</label>${control}</div>`;
}
let payoffLegs=1;
function legHTML(i){return `<div class="leg-editor" data-leg-row="${i}">
 <label>Type<select data-leg="type"><option value="call">Call</option><option value="put">Put</option></select></label>
 <label>Signed contracts <input data-leg="quantity" type="number" step="1" placeholder="+1 long / -1 short" required></label>
 <label>${term('Strike ($)','strike')}<input data-leg="strike" type="number" step="any" required placeholder="Strike"></label>
 <label>Premium per share ($)<input data-leg="premium" type="number" step="any" required placeholder="Price paid/received"></label>
 <label>Shares per contract<input data-leg="multiplier" type="number" step="any" required placeholder="e.g. 100"></label>
 <button type="button" class="row-remove" data-delete-leg="${i}" ${payoffLegs===1?'disabled':''}>Remove</button></div>`;}
function renderLegs(){const el=$('legs-container');if(!el)return;el.innerHTML=Array.from({length:payoffLegs},(_,i)=>legHTML(i)).join('');}
function switchTool(name){if(!tools[name])return;state.tool=name;const config=tools[name];
 document.querySelectorAll('[data-tool]').forEach(b=>b.classList.toggle('active',b.dataset.tool===name));
 $('tool-code').textContent='COURSE / '+config.code;$('tool-title').innerHTML=esc(config.title)+' <button type="button" class="term-link" data-term="'+({ 'bs-call':'call','bs-put':'put','payoff':'payoff','comparison':'premium','iv':'implied','npv':'npv','irr':'irr','covariance':'covariance'}[name])+'" aria-label="Explain this financial term">What does this mean?</button>'; 
 $('tool-why').innerHTML=`<strong>Why would I use this?</strong> ${esc(config.why)} <span class="source-label">${STANDARD}</span>`;
 $('calculator-inputs').innerHTML=config.fields.map(fieldHTML).join('')+(name==='payoff'?'<div class="wide"><h3>Position legs</h3><p class="muted">Positive contracts = buy; negative contracts = sell. Premium is entered as a positive price for each leg.</p><div id="legs-container"></div><button type="button" class="button outlined" id="add-leg">Add option leg</button></div>':'');
 payoffLegs=1;if(name==='payoff')renderLegs();$('calculation-result').innerHTML='';
}
function getFormInputs(){const config=tools[state.tool],body={};
 for(const f of config.fields){const node=$('field-'+f[0]);if(!node)continue;
  if(f[2]==='number'){if(node.value.trim()==='')throw Error(f[1]+' is required.');body[f[0]]=Number(node.value);}
  else body[f[0]]=node.value.trim();
 }
 if(state.tool==='bs-call'||state.tool==='bs-put'||state.tool==='iv'||state.tool==='comparison'){
  for(const k of ['volatility','rate','dividend_yield'])if(body[k]!==undefined)body[k]/=100;
 }
 if(state.tool==='npv')body.rate/=100;
 if(state.tool==='npv'||state.tool==='irr'){
  const raw=body.cash_flows.split(/[\s,;]+/).filter(Boolean);
  if(!raw.length||raw.some(v=>!Number.isFinite(Number(v))))throw Error('Enter comma-separated numbers for each consecutive period.');
  body.cash_flows=raw.map(Number);
 }
 if(state.tool==='covariance'){
  const series={};for(const line of body.series.split(/\n/).map(x=>x.trim()).filter(Boolean)){
   const index=line.indexOf(':');if(index<1)throw Error('Each line must be: asset name: return 1, return 2, ...');
   const key=line.slice(0,index).trim(),values=line.slice(index+1).split(',').map(x=>x.trim());
   if(!key||Object.hasOwn(series,key)||values.some(x=>!x||!Number.isFinite(Number(x))))throw Error('Provide unique asset names and comma-separated decimal return values.');
   series[key]=values.map(Number);
  }
  body.series=series;
 }
 if(state.tool==='payoff'){
  body.legs=[...document.querySelectorAll('[data-leg-row]')].map(row=>{
   const leg={};row.querySelectorAll('[data-leg]').forEach(el=>leg[el.dataset.leg]=el.dataset.leg==='type'?el.value:Number(el.value));return leg;
  });
 }
 return body;
}
function metricItem(label,value,explanation){return `<div class="result-tile"><small>${esc(label)}</small>${valueBtn(value,label,explanation)}</div>`;}
function calcInfo(title,q,example,formula,inputs,code){return explainEntry(title,q,example,formula,inputs,SOURCE[code],true);}
function metricBS(which,input,result){const code=which==='call'?'C49':'C50',price=result[which],type=which==='call'?'call':'put';
 const details=`Stock price $${fixed(input.spot)}; strike $${fixed(input.strike)}; days ${input.days}; annual volatility ${percent(input.volatility*100)}; rate ${percent(input.rate*100)}; continuous dividend yield ${percent(input.dividend_yield*100)}; years = ${fixed(result.time_years,8)}`;
 const formula='T = days / 365\nd1 = [ln(S/K) + (r − q + σ²/2)T] / (σ√T)\nd2 = d1 − σ√T\nCall = S e^(−qT) N(d1) − K e^(−rT) N(d2)\nPut = K e^(−rT) N(−d2) − S e^(−qT) N(−d1)\nN = standard normal cumulative distribution.';
 return calcInfo('Calculated '+type+' option price',`What price does this model produce for this ${type} option?`,
  `For stock price ${money(input.spot)}, strike ${money(input.strike)}, ${input.days} days, and the entered rate and volatility, the model returns ${money(price)} per share. This is a model calculation, not an observed quote.`,formula+`\nd1 = ${fixed(result.d1,7)}, d2 = ${fixed(result.d2,7)}.`,details,code);
}
function drawPayoff(values){if(!values.length)return '';
 const xs=values.map(v=>v.underlying_price),ys=values.map(v=>v.profit),minX=xs[0],maxX=xs[xs.length-1],minY=Math.min(0,...ys),maxY=Math.max(0,...ys),xSpan=Math.max(maxX-minX,1e-9),ySpan=Math.max(maxY-minY,1e-9);
 const coords=values.map(v=>`${(20+(v.underlying_price-minX)/xSpan*760).toFixed(2)},${(220-(v.profit-minY)/ySpan*200).toFixed(2)}`).join(' ');
 const zeroY=(220-(0-minY)/ySpan*200).toFixed(2);
 return `<div class="result-chart"><button type="button" data-payoff-chart aria-label="Explain full payoff and profit chart"><svg viewBox="0 0 800 240" preserveAspectRatio="none" aria-hidden="true"><line x1="20" x2="780" y1="${zeroY}" y2="${zeroY}" stroke="var(--muted)" stroke-dasharray="5 5"/><polyline points="${coords}" stroke="var(--ink)" fill="none" stroke-width="3"/></svg></button></div>`;
}
function renderCalculation(input,result){const tool=state.tool,conf=tools[tool],code=conf.code;let html='';
 if(tool==='bs-call'||tool==='bs-put'){const type=tool==='bs-call'?'call':'put';html=`<div class="result-grid">${metricItem('Model '+type+' price per share',money(result[type]),metricBS(type,input,result))}</div>`;}
 else if(tool==='comparison'){
  const diff=result.difference_model_minus_market,values=`Contract ${input.contract_id}; ${input.option_type}; stock ${money(input.spot)}, strike ${money(input.strike)}, days ${input.days}, volatility ${percent(input.volatility*100)}, rate ${percent(input.rate*100)}, dividend yield ${percent(input.dividend_yield*100)}; observed market quote ${money(input.market_price)}.`;
  const formula='Difference = Black–Scholes model price − observed market price. Same user-specified contract. No automatic validation of quote identity.';
  const worked=`For ${input.contract_id}, model ${money(result.model_price)} minus entered observed premium ${money(result.market_price)} equals ${signedMoney(diff)} per share.`;
  const exp=calcInfo('Model minus market', 'How far apart is the model result from the market premium I entered?',worked,formula,values,code);
  html=`<div class="result-grid">${metricItem('Model price',money(result.model_price),exp)}${metricItem('Entered market price',money(result.market_price),exp)}${metricItem('Model − market',signedMoney(diff),exp)}</div><p class="result-note">Market premium and contract identifier were entered by you; the app cannot independently verify that quote.</p>`;
 }
 else if(tool==='iv'){
  const explanation=calcInfo('Implied volatility','Which volatility makes the model price equal this observed option premium?',
   `For the entered ${input.option_type} premium ${money(input.market_price)}, stock ${money(input.spot)}, strike ${money(input.strike)} and ${input.days} days, the solved annual volatility is ${percent(result.volatility*100)}. Repricing with it returns ${money(result.recomputed_price)}.`,
   'Find σ > 0 where Black–Scholes option price(σ) = market price; numerical bisection within no-arbitrage model bounds.',
   `Market premium ${money(input.market_price)}; type ${input.option_type}; stock ${money(input.spot)}; strike ${money(input.strike)}; days ${input.days}; rate ${percent(input.rate*100)}; dividend yield ${percent(input.dividend_yield*100)}.`,code);
  html=`<div class="result-grid">${metricItem('Implied volatility per year',percent(result.volatility*100),explanation)}${metricItem('Recomputed model price',money(result.recomputed_price),explanation)}</div>`;
 }
 else if(tool==='npv'){
  const terms=input.cash_flows.map((x,i)=>`${fixed(x)} ÷ (1 + ${fixed(input.rate,6)})^${i}`).join(' + ');
  const explanation=calcInfo('Net present value','What are these payments worth together at period zero using my chosen rate?',
   `For cash flows ${input.cash_flows.map(money).join(', ')} and rate ${percent(input.rate*100)} per period, the discounted total is ${money(result.value)}.`,
   `NPV = Σ cash_flow[t] / (1 + rate)^t, starting t = 0.\n${terms} = ${fixed(result.value,8)}. Note: this includes the t=0 cash flow; Excel NPV() applies to future periods and a t=0 flow must be added separately.`,
   `Cash flows by consecutive period: ${input.cash_flows.join(', ')}; rate per period: ${input.rate}`,code);
  html=`<div class="result-grid">${metricItem('NPV at period 0',money(result.value),explanation)}</div>`;
 }
 else if(tool==='irr'){
  const explanation=calcInfo('Internal rate of return','What rate makes the discounted sum of these payments equal zero?',
   `For entered cash flows ${input.cash_flows.map(money).join(', ')}, the calculated rate is ${percent(result.rate*100)} per period. At this rate the NPV is approximately ${money(result.residual_npv)}.`,
   'Find r > −1 such that Σ cash_flow[t] / (1+r)^t = 0. If multiple solutions are detected, show an error rather than choose silently.',
   `Cash flows by period: ${input.cash_flows.join(', ')}; rate inferred over the same period length.`,code);
  html=`<div class="result-grid">${metricItem('IRR per period',percent(result.rate*100),explanation)}</div>`;
 }
 else if(tool==='payoff'){
  const n=result.scenarios.length,first=result.scenarios[0],last=result.scenarios[n-1],mid=result.scenarios[Math.floor((n-1)/2)];
  const legs=result.legs.map(l=>`${l.quantity>0?'+':''}${l.quantity} ${l.type}(K=${money(l.strike)}, premium=${money(l.premium)}, shares/contract=${fixed(l.multiplier)})`).join('; ');
  const explanation=calcInfo('Option payoff and profit at expiration','What does my option position pay at different possible final stock prices?',
   `At an ending stock price of ${money(mid.underlying_price)}, the specified legs pay ${money(mid.payoff)} in total. After subtracting the net initial premium ${money(result.net_premium_paid)}, profit is ${signedMoney(mid.profit)}.`,
   'Each call payoff = signed contracts × shares per contract × max(final stock price − strike, 0).\nEach put payoff = signed contracts × shares per contract × max(strike − final stock price, 0).\nProfit = sum(payoffs) − sum(signed contracts × shares per contract × premium).',
   `Legs: ${legs}; scenario start ${input.low}, end ${input.high}, step ${input.step}; premium sign follows signed contract quantities.`,code);
  state.payoffExplain=explanation;
  html=`<div class="result-grid">${metricItem('Net premium paid (negative means received)',signedMoney(result.net_premium_paid),explanation)}${metricItem('Profit at first scenario',signedMoney(first.profit),explanation)}${metricItem('Profit at middle scenario',signedMoney(mid.profit),explanation)}${metricItem('Profit at last scenario',signedMoney(last.profit),explanation)}</div>`+
    drawPayoff(result.scenarios)+`<p class="result-note">Stock-price scenarios: ${money(first.underlying_price)} to ${money(last.underlying_price)}; ${n} calculated points. These are user-selected scenarios, not forecasts.</p>`;
 }
 else if(tool==='covariance'){
  const explanation=calcInfo('Sample covariance','How much did two sets of historical changes move together?',
   `Using ${result.observations} aligned observations, the first diagonal entry (variance of ${result.symbols[0]}) is ${fixed(result.matrix[0][0],9)}. This is based only on the supplied observations.`,
   'Mean of asset A = sum(Ai)/n.\nSample covariance(A,B) = Σ[(Ai−meanA)(Bi−meanB)] / (n−1).\nDiagonal entries are sample variances.',
   Object.entries(input.series).map(([k,arr])=>`${k}: ${arr.join(', ')}`).join(' | '),code);
  html=`<div class="table-wrap"><table class="matrix"><thead><tr><th>Asset</th>${result.symbols.map(s=>`<th>${esc(s)}</th>`).join('')}</tr></thead><tbody>${result.symbols.map((s,i)=>`<tr><th>${esc(s)}</th>${result.matrix[i].map((v,j)=>`<td>${valueBtn(fixed(v,9),s+' / '+result.symbols[j]+' sample covariance',calcInfo(s+' / '+result.symbols[j]+' sample covariance','How closely did the selected historical price changes move together?',
    `With the ${result.observations} aligned observations you entered for ${s} and ${result.symbols[j]}, the sample covariance is ${fixed(v,9)}.`,
    'covariance = sum[(Ai − mean(A)) × (Bi − mean(B))] / (n−1)',`A: ${result.series[s].join(', ')}; B: ${result.series[result.symbols[j]].join(', ')}`,code))}</td>`).join('')}</tr>`).join('')}</tbody></table></div><p class="result-note">${result.observations} aligned return observations for each asset. Returns are decimal proportions, not percentages.</p>`;
 }
 $('calculation-result').innerHTML=html;
}
async function submitCalc(e){e.preventDefault();const button=$('calculator-form').querySelector('[type="submit"]');
 try{const input=getFormInputs();button.disabled=true;const r=await api('/api/calculate/'+tools[state.tool].action,input);renderCalculation(input,r.result);}
 catch(e){$('calculation-result').innerHTML=`<p class="result-note negative">${esc(e.message)}</p>`;}finally{button.disabled=false;}
}
function handleClick(e){const viewEl=e.target.closest('[data-view]');if(viewEl)return view(viewEl.dataset.view);
 const toolEl=e.target.closest('[data-tool]');if(toolEl)return switchTool(toolEl.dataset.tool);
 const exp=e.target.closest('[data-explain]');if(exp){const id=exp.dataset.explain;return showExplain(id==='iex-status'?iexStatus():state.examples.get(id));}
 const termEl=e.target.closest('[data-term]');if(termEl)return showExplain(TERMS[termEl.dataset.term]);
 const tick=e.target.closest('[data-stock]');if(tick)return openDetail(tick.dataset.stock);
 const spark=e.target.closest('[data-spark]');if(spark)return showExplain(historyExplain(spark.dataset.spark,state.histories[spark.dataset.spark]||[],'Sparkline'));
 const chart=e.target.closest('[data-chart]');if(chart)return showExplain(historyExplain(chart.dataset.chart,state.detailBars||[],'Price chart'));
 const payoffChart=e.target.closest('[data-payoff-chart]');if(payoffChart)return showExplain(state.payoffExplain);
 const rem=e.target.closest('[data-remove]');if(rem)return removeTicker(rem.dataset.remove).catch(e=>toast(e.message,true));
 const range=e.target.closest('[data-range]');if(range){state.range=range.dataset.range;state.detailBars=[];$('chart-caption').textContent='';document.querySelectorAll('[data-range]').forEach(b=>b.classList.toggle('active',b===range));
  $('stock-chart').textContent='Loading price history…';return loadHistory(state.detail,state.range);}
 const newsDate=e.target.closest('[data-newsdate]');if(newsDate){const n=state.currentNews[Number(newsDate.dataset.newsdate)];if(!n)return;
  return showExplain(explainEntry('News publication time','When did this reported article become available?',
   `For ${state.detail}, the publisher reports publication on ${stamp(n.created_at)}.`,
   'Direct publication timestamp provided by the Alpaca news record; no calculation.',`Ticker ${state.detail}; article ${n.headline}; reported timestamp ${n.created_at}`,'not explained in source',true));}
 const deleteLeg=e.target.closest('[data-delete-leg]');if(deleteLeg){const rows=[...document.querySelectorAll('[data-leg-row]')];if(rows.length<2)return;
  deleteLeg.closest('[data-leg-row]').remove();payoffLegs=rows.length-1;document.querySelectorAll('[data-delete-leg]').forEach(b=>b.disabled=payoffLegs===1);return;}
 if(e.target.closest('#add-leg')){if(document.querySelectorAll('[data-leg-row]').length>=12){toast('At most 12 legs.');return;}
  payoffLegs++;$('legs-container').insertAdjacentHTML('beforeend',legHTML(payoffLegs));document.querySelectorAll('[data-delete-leg]').forEach(b=>b.disabled=false);return;}
}
async function init(){
 document.addEventListener('click',handleClick);
 $('close-explain').addEventListener('click',closeExplain);$('explain-shade').addEventListener('click',closeExplain);
 document.addEventListener('keydown',e=>{if($('explain-panel').hidden)return;if(e.key==='Escape'){closeExplain();return;}if(e.key==='Tab'){const nodes=[...$('explain-panel').querySelectorAll('button:not([disabled]),a[href],input,select,textarea')];if(!nodes.length)return;const first=nodes[0],last=nodes[nodes.length-1];if(e.shiftKey&&(document.activeElement===first||document.activeElement===$('explain-panel'))){e.preventDefault();last.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}}});
 $('close-stock').addEventListener('click',()=>{state.detail='';$('stock-detail').hidden=true;});
 $('refresh-watchlist').addEventListener('click',async()=>{await refreshQuotes();await refreshHistories(true);});
 $('refresh-news').addEventListener('click',()=>{if(state.detail)loadNews(state.detail);});
 $('import-yahoo').addEventListener('click',importYahoo);
 $('add-form').addEventListener('submit',async e=>{e.preventDefault();try{await addTicker($('add-symbol').value);$('add-symbol').value='';}catch(e){notice(e.message);toast(e.message,true);}});
 $('calculator-form').addEventListener('submit',submitCalc);
 switchTool(state.tool);
 if(!await window.atlasAuthReady)return;
 try{const status=await api('/api/status');state.configured=!!status.configured;
  $('status-label').textContent=status.configured?'Quotes not loaded':'Quotes not configured';
  await loadWatchlist();if(window.atlasCurrentView==='watchlist')window.atlasLoadStocks?.();
 }catch(e){toast(e.message,true);notice(e.message);}
 // Periodically request IEX snapshots. Do not label the refresh as a trade stream.
 state.refreshTimer=setInterval(()=>{if(window.atlasCurrentView==='watchlist'&&state.symbols.length&&!document.hidden)refreshQuotes().then(()=>refreshHistories());},30000);
}
init();
