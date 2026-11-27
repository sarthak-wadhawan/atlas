'use strict';
/* Navigation, theme, landing animation and the new research pages. */
(() => {
  const routes={home:'home',stocks:'watchlist',analyze:'analytics',news:'news'};
  const hashes={home:'home',watchlist:'stocks',analytics:'analyze',news:'news'};
  const labels={watchlist:'Stocks',analytics:'Analyze',news:'News'};
  let current='home', stockTab='watchlist',eventTab='all',events=null,eventRequest=0,filingRequest=0,screenRequest=0,screenLoaded=false,screenBusy=false,eventsBusy=false,filingsBusy=false;
  const themeIcons={light:'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M19 5l-1.5 1.5m-11 11L5 19"/></svg>',dark:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.5 15.1A9 9 0 0 1 8.9 3.5 9 9 0 1 0 20.5 15.1Z"/></svg>'};
  function syncTheme(){const mode=document.documentElement.dataset.theme;document.querySelectorAll('[data-theme-toggle]').forEach(b=>{b.innerHTML=themeIcons[mode];b.setAttribute('aria-label',mode==='dark'?'Switch to light mode':'Switch to dark mode');b.title=b.getAttribute('aria-label');});}
  function switchTheme(){const next=document.documentElement.dataset.theme==='dark'?'light':'dark';document.documentElement.dataset.theme=next;try{localStorage.setItem('atlas-theme',next)}catch{}syncTheme();drawHero(performance.now());}
  // Landing artwork: expanding letter ring, diagonal sweep, then cursor response.
  // The heading and page layout are deliberately untouched.
  const canvas = $('hero-canvas');
  const ctx = canvas.getContext('2d');
  const reduced = { matches: false };
  const letters = 'KEEPITSIMPLE';
  let frame = 0;
  let heroStarted = performance.now();
  let lastDraw = -Infinity;
  let pointer = null;
  let hover = 0;
  let grid = null;
  const clamp01 = n => Math.max(0, Math.min(1, n));
  const smooth = n => { const t = clamp01(n); return t * t * (3 - 2 * t); };
  const bell = (distance, width) => Math.exp(-0.5 * (distance / width) ** 2);

  function heroGrid(w, h) {
    // Use a fixed, centered character lattice so letters never jump around.
    const step = Math.max(13, Math.min(25, w / 48));
    const cols = Math.max(1, Math.floor(w / step));
    const rows = Math.max(1, Math.floor(h / step));
    const cells = [];
    for (let row = 0; row < rows; row++) {
      for (let col = 0; col < cols; col++) {
        const x = (w - (cols - 1) * step) / 2 + col * step;
        const y = (h - (rows - 1) * step) / 2 + row * step;
        cells.push({ x, y, letter: letters[(col + row * 3) % letters.length],
          radius: Math.hypot(x - w / 2, y - h / 2),
          slash: (x - w / 2 - (y - h / 2) * 0.88) / Math.hypot(1, 0.88) });
      }
    }
    return { w, h, step, cells, maxRadius: Math.hypot(w / 2, h / 2),
      slashExtent: (w + h * 0.88) / (2 * Math.hypot(1, 0.88)) };
  }

  function drawHero(now) {
    if (current !== 'home' || !ctx) return;
    const rect = canvas.getBoundingClientRect();
    const w = rect.width, h = rect.height;
    if (!w || !h) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const bw = Math.round(w * dpr), bh = Math.round(h * dpr);
    if (canvas.width !== bw || canvas.height !== bh) {
      canvas.width = bw;
      canvas.height = bh;
    }
    if (!grid || grid.w !== w || grid.h !== h) grid = heroGrid(w, h);
    const { step, cells, maxRadius, slashExtent } = grid;
    ctx.setTransform(bw / w, 0, 0, bh / h, 0, 0);
    ctx.clearRect(0, 0, w, h);
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = `500 ${Math.round(step * 0.78)}px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace`;
    ctx.fillStyle = document.documentElement.dataset.theme === 'dark' ? '#ed6669' : '#b92730';

    // First 1.9 seconds: a ring expands from the middle and leaves the field.
    const elapsed = Math.max(0, (now - heroStarted) / 1000);
    const ringWidth = Math.max(step * 1.35, h * 0.085);
    const ringRadius = (maxRadius + ringWidth * 3) * clamp01(elapsed / 1.9);
    const ringFade = smooth(elapsed / 0.16) * (1 - smooth((elapsed - 1.7) / 0.25));
    // A diagonal slash then passes across the field, repeating at a quiet cadence.
    const sweepTime = elapsed >= 2.05 ? (elapsed - 2.05) % 2.8 : -1;
    const slashWidth = Math.max(step * 1.3, Math.min(w, h) * 0.065);
    const travel = slashExtent + slashWidth * 3;
    const sweepPosition = -travel + 2 * travel * clamp01(sweepTime / 1.8);
    const sweepFade = sweepTime >= 0 && sweepTime <= 1.8 ? 1 : 0;

    // Hover takes over the automatic animation; the slash follows the cursor.
    // A short fade on exit avoids a hard cut. No pointer simulation in production.
    const dt = Number.isFinite(lastDraw) ? Math.min(100, Math.max(0, now - lastDraw)) : 16;
    const wantsHover = pointer && pointer.inside ? 1 : 0;
    hover += (wantsHover - hover) * (1 - Math.exp(-dt / 75));
    if (hover < 0.001 && !wantsHover) hover = 0;
    lastDraw = now;
    const px = pointer ? pointer.x * w : w / 2;
    const py = pointer ? pointer.y * h : h / 2;
    const pointerSlash = (px - w / 2 - (py - h / 2) * 0.88) / Math.hypot(1, 0.88);
    const hoverLength = Math.max(step * 5, h * 0.32);

    for (const cell of cells) {
      let intensity;
      if (reduced.matches) {
        // Accessibility: a visible still composition, no automatic or hover motion.
        intensity = 0.65 * bell(cell.slash, slashWidth) * bell(cell.y - h / 2, hoverLength);
      } else {
        const ring = ringFade * bell(cell.radius - ringRadius, ringWidth);
        const sweep = sweepFade * bell(cell.slash - sweepPosition, slashWidth);
        const local = bell(cell.slash - pointerSlash, slashWidth * 0.75) *
          bell(Math.hypot(cell.x - px, cell.y - py), hoverLength);
        intensity = Math.max(ring, sweep) * (1 - hover) + local * hover;
      }
      if (intensity < 0.018) continue;
      ctx.globalAlpha = clamp01(intensity * 0.92);
      ctx.fillText(cell.letter, cell.x, cell.y);
    }
    ctx.globalAlpha = 1;
  }

  function tick(t) {
    frame = 0;
    if (current !== 'home' || document.hidden || reduced.matches) return;
    // Cap painting at approximately 60fps on high-refresh-rate displays.
    if (t - lastDraw >= 15) drawHero(t);
    frame = requestAnimationFrame(tick);
  }
  function startHero() {
    cancelAnimationFrame(frame);
    frame = 0;
    heroStarted = performance.now();
    lastDraw = -Infinity;
    pointer = null;
    hover = 0;
    drawHero(heroStarted);
    if (ctx && !reduced.matches && !document.hidden) frame = requestAnimationFrame(tick);
  }
  canvas.addEventListener('pointermove', event => {
    if (reduced.matches || event.pointerType === 'touch') return;
    const rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    pointer = { x: clamp01((event.clientX - rect.left) / rect.width),
      y: clamp01((event.clientY - rect.top) / rect.height), inside: true };
  });
  function leaveHero() { if (pointer) pointer.inside = false; }
  canvas.addEventListener('pointerleave', leaveHero);
  canvas.addEventListener('pointercancel', leaveHero);
  window.addEventListener('blur', leaveHero);
  window.addEventListener('resize', () => { if (current === 'home') drawHero(performance.now()); });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { cancelAnimationFrame(frame); frame = 0; leaveHero(); }
    else if (current === 'home') startHero();
  });
  if (reduced.addEventListener) reduced.addEventListener('change', startHero);
  else if (reduced.addListener) reduced.addListener(startHero);
  function navigate(name){if(!hashes[name])return;const hash='#'+hashes[name];if(location.hash!==hash){location.hash=hash;return;}applyRoute();}
  let routeRequest=0;
  async function applyRoute(){const request=++routeRequest;const target=routes[location.hash.slice(1)]||'home';if(target!=='home'){const user=await window.atlasAuthReady;if(request!==routeRequest)return;if(!user){window.atlasSignIn(hashes[target]);return;}}current=target;window.atlasCurrentView=current;cancelAnimationFrame(frame);$('landing').hidden=current!=='home';$('workspace-shell').hidden=current==='home';document.querySelectorAll('.view').forEach(v=>v.classList.toggle('current',v.id==='view-'+current));document.querySelectorAll('.nav-link').forEach(b=>{const active=b.dataset.view===current;b.classList.toggle('active',active);if(active)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');});$('current-title').textContent=labels[current]||'';$('time-context').textContent=current==='news'?'All times ET':'';$('quote-status').hidden=current!=='watchlist';document.title=current==='home'?'Atlas':`${labels[current]} · Atlas`;window.scrollTo(0,0);if(current==='home')startHero();if(current==='watchlist'){if(stockTab==='momentum')loadMomentum();else loadStocks();}if(current==='news'){if(eventTab==='sec')loadFilings();else loadEvents();}}
  window.atlasNavigate=navigate;window.addEventListener('hashchange',applyRoute);
  async function loadStocks(){if(!state.symbols.length)return;await refreshQuotes();await refreshHistories();}
  window.atlasLoadStocks=loadStocks;
  const formatDate=s=>new Date(s+'T12:00:00Z').toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric',timeZone:'UTC'});
  const formatTime=t=>{if(!t)return '';const [h,m]=t.split(':').map(Number);return `${h%12||12}:${String(m).padStart(2,'0')} ${h<12?'AM':'PM'}`;};
  const safeLink=url=>{try{const u=new URL(url);return u.protocol==='https:'?u.href:'#';}catch{return '#';}};
  const link=(url,text)=>`<a class="event-title" href="${esc(safeLink(url))}" target="_blank" rel="noopener noreferrer">${esc(text)}</a>`;
  function renderEvents(){if(!events)return;const all=events.events||[];let rows=all.filter(r=>(eventTab==='all'||r.category===eventTab)&&(!($('watchlist-earnings').checked)||r.category!=='Earnings'||r.watchlist));const groups=new Map();for(const r of rows){if(!groups.has(r.date))groups.set(r.date,[]);groups.get(r.date).push(r);}const statuses=events.sources||[];const incomplete=statuses.some(s=>s.status!=='ok');
    $('event-list').innerHTML=(!rows.length?`<div class="empty">${incomplete?'No matching events available from the connected sources. Check data availability below.':'No matching scheduled events in this date range.'}</div>`:Array.from(groups,([date,items])=>`<section class="date-group"><div class="date-heading"><strong>${esc(formatDate(date))}</strong><span>${items[0].days_until===0?'Today':items[0].days_until===1?'Tomorrow':`In ${items[0].days_until} days`}</span></div>${items.map(r=>`<div class="event-row"><span class="event-time">${esc(r.time?formatTime(r.time):r.timing||'Time unannounced')}</span><span class="event-dot" aria-hidden="true"></span><div>${link(r.url,r.title)}<p class="event-description">${esc(r.description)}${r.stale?' · Cached schedule':''}</p></div><span class="event-category">${esc(r.category)}</span></div>`).join('')}</section>`).join(''));
    $('source-status').innerHTML=statuses.map(s=>`<p><strong>${esc(s.source)}</strong> — ${esc(s.status==='ok'?'Available':s.status==='stale'?'Cached; refresh failed':'Unavailable')}${s.error?' · '+esc(s.error):''}${s.retrieved_at?' · '+esc(stamp(s.retrieved_at)):''}</p>`).join('');if(incomplete)$('event-sources').open=true;
    $('event-updated').textContent=incomplete?'Some sources unavailable':'Schedules refreshed periodically';
  }
  async function loadEvents(){const request=++eventRequest;eventsBusy=true;$('refresh-events').disabled=true;$('event-list').setAttribute('aria-busy','true');if(!events)$('event-list').innerHTML='<div class="empty">Loading official schedules…</div>';
    try{const data=await api('/api/events?days='+encodeURIComponent($('event-days').value));if(request!==eventRequest)return;events=data;renderEvents();}
    catch(e){if(request!==eventRequest)return;if(events){renderEvents();$('event-updated').textContent='Refresh failed; showing previous result';}else $('event-list').innerHTML=`<div class="empty">${esc(e.message)}</div>`;}
    finally{if(request===eventRequest){eventsBusy=false;$('refresh-events').disabled=false;$('event-list').removeAttribute('aria-busy');}}
  }
  async function loadFilings(){const symbol=$('sec-symbol').value.trim().toUpperCase();if(!/^[A-Z][A-Z0-9.\-]{0,9}$/.test(symbol)){ $('sec-status').textContent='Enter a valid ticker.';return;}const request=++filingRequest;filingsBusy=true;$('sec-status').textContent=`Loading ${symbol} filings…`;$('filing-list').innerHTML='';
    try{const data=await api('/api/filings?symbol='+encodeURIComponent(symbol));if(request!==filingRequest)return;$('sec-status').textContent=data.status==='unavailable'?data.error:`${symbol} · ${data.filings.length} recent filings · ${data.status==='stale'?'Cached response':'Retrieved '+stamp(data.retrieved_at)}`;$('filing-list').innerHTML=data.filings.length?data.filings.map(r=>`<div class="filing-row"><span class="muted">${esc(formatDate(r.date))}</span><strong>${esc(r.form)}</strong><div><span class="event-title">${esc(r.company)}</span><p class="event-description">${esc(r.description)}${r.accepted_at?' · '+esc(new Date(r.accepted_at).toLocaleString('en-US',{timeZone:'America/New_York',dateStyle:'short',timeStyle:'short'}))+' ET':''}</p></div><a href="${esc(safeLink(r.url))}" target="_blank" rel="noopener noreferrer">View filing ↗</a></div>`).join(''):'<div class="empty">No filings available.</div>';}
    catch(e){if(request===filingRequest)$('sec-status').textContent=e.message;}finally{if(request===filingRequest)filingsBusy=false;}
  }
  function setEventTab(tab){eventTab=tab;document.querySelectorAll('[data-event-tab]').forEach(b=>{b.classList.toggle('selected',b.dataset.eventTab===tab);b.setAttribute('aria-pressed',String(b.dataset.eventTab===tab));});const sec=tab==='sec';$('calendar-content').hidden=sec;$('calendar-controls').hidden=sec;$('sec-content').hidden=!sec;if(sec)loadFilings();else if(events)renderEvents();else if(!eventsBusy)loadEvents();}
  async function loadMomentum(force=false){if(screenBusy||screenLoaded&&!force)return;const request=++screenRequest;screenBusy=true;$('refresh-momentum').disabled=true;$('momentum-status').textContent='Loading completed daily prices…';
    try{const result=await api('/api/momentum');if(request!==screenRequest)return;screenLoaded=true;const rows=result.candidates||[];const total=result.universe_size||0;const failures=result.failed_symbols||[];const excluded=result.excluded||[];const last=rows[0]?.as_of;$('momentum-status').textContent=`${rows.length} candidates · ${total} symbols scanned · ${last?'Through '+last+' · ':''}${failures.length?failures.length+' symbols unavailable · ':''}${result.benchmark?'SPY benchmark available':'SPY benchmark unavailable'}`;
      $('momentum-list').innerHTML=rows.length?`<div class="table-wrap"><table class="momentum-table"><thead><tr><th>Ticker</th><th>12–1 return</th><th>6-month return</th><th>vs SPY (6m)</th><th>1-month return</th><th>200-day trend</th><th>IEX $ volume / day</th><th>Earnings risk (7d)</th><th>Research</th></tr></thead><tbody>${rows.map(r=>`<tr><td>${esc(r.symbol)}${r.watchlist?' <small>· Watchlist</small>':''}</td><td>${esc(percent(r.momentum_12_1))}</td><td>${esc(percent(r.return_6m))}</td><td>${r.relative_6m==null?'Unavailable':esc(fixed(r.relative_6m,2))+' pp'}</td><td>${esc(percent(r.return_1m))}</td><td>Above</td><td>${esc(money(r.avg_dollar_volume_20))}</td><td>${esc(r.earnings_status||"Verify schedule")}</td><td><button class="term-link" data-research-filing="${esc(r.symbol)}">Filings</button>${state.symbols.includes(r.symbol)?'':` · <button class="term-link" data-add-candidate="${esc(r.symbol)}">Add</button>`}</td></tr>`).join('')}</tbody></table></div><p class="event-description">Upcoming earnings are flagged when the calendar is available; material news, guidance and full-market liquidity still require review. Check News before acting.</p>`:`<div class="empty">${failures.length===total?'Market data unavailable. Check your Alpaca credentials and connection.':'No symbols met the screen with available data.'}</div>`;
      if(excluded.length)$('momentum-list').insertAdjacentHTML('beforeend',`<details class="method"><summary>${excluded.length} excluded symbols</summary>${excluded.map(r=>`<p>${esc(r.symbol)} — ${esc(r.reason)}</p>`).join('')}</details>`);
    }catch(e){$('momentum-status').textContent=e.message;}finally{if(request===screenRequest){screenBusy=false;$('refresh-momentum').disabled=false;}}
  }
  function setStockTab(tab){stockTab=tab;document.querySelectorAll('[data-stock-tab]').forEach(b=>{b.classList.toggle('selected',b.dataset.stockTab===tab);b.setAttribute('aria-pressed',String(b.dataset.stockTab===tab));});$('watchlist-content').hidden=tab!=='watchlist';$('momentum-content').hidden=tab!=='momentum';$('refresh-watchlist').hidden=tab!=='watchlist';if(tab==='momentum')loadMomentum();else loadStocks();}
  document.addEventListener('click',e=>{if(e.target.closest('[data-theme-toggle]'))switchTheme();const ev=e.target.closest('[data-event-tab]');if(ev)setEventTab(ev.dataset.eventTab);const st=e.target.closest('[data-stock-tab]');if(st)setStockTab(st.dataset.stockTab);const filing=e.target.closest('[data-research-filing]');if(filing){$('sec-symbol').value=filing.dataset.researchFiling;setEventTab('sec');navigate('news');}const add=e.target.closest('[data-add-candidate]');if(add){add.disabled=true;addTicker(add.dataset.addCandidate).then(()=>{add.textContent='Added';}).catch(e=>{add.disabled=false;toast(e.message,true);});}});
  $('event-days').addEventListener('change',()=>{events=null;loadEvents();});$('watchlist-earnings').addEventListener('change',renderEvents);$('refresh-events').addEventListener('click',loadEvents);$('sec-form').addEventListener('submit',e=>{e.preventDefault();loadFilings();});$('refresh-momentum').addEventListener('click',()=>loadMomentum(true));
  setInterval(()=>{if(document.hidden)return;if(current==='news'&&eventTab==='sec'&&!filingsBusy)loadFilings();else if(current==='news'&&!eventsBusy)loadEvents();},120000);
  setInterval(()=>{if(!document.hidden&&current==='watchlist'&&stockTab==='momentum')loadMomentum(true);},900000);
  document.querySelectorAll('[data-event-tab],[data-stock-tab]').forEach(b=>b.setAttribute('aria-pressed',String(b.classList.contains('selected'))));syncTheme();applyRoute();
})();
