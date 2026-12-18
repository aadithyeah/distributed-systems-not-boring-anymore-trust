"""Single-page dashboard: inline CSS/JS, no external assets, calls the real API.

Visual theme (Release 4, inherited by later phases): an artistic
"Starry Night" design system — deep indigo night sky, swirling gold/amber
accents, a generated starfield (inline canvas, no images/fonts), glassy
cards and smooth status animation. Design tokens live in :root so the
Release 5 Academy/campaign UI inherits the same palette. Accessibility:
high-contrast text on dark glass, visible focus rings, responsive layout,
and prefers-reduced-motion disables animation and the twinkling starfield.
"""

HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PayFlow Distributed Systems Lab</title>
<style>
 /* -- Starry Night design tokens (inherit these in later phases) -- */
 :root{
  --night-950:#070b24; --night-900:#0b1035; --night-800:#141a4d;
  --indigo:#27348b; --indigo-soft:#3b4cc0; --swirl:#5b7fff;
  --star:#f6c453; --star-bright:#ffe9a8; --amber:#e8a13a;
  --moon:#fdf6d8; --ink:#eef1ff; --ink-soft:#c3cbff;
  --glass:rgba(20,26,77,.62); --glass-border:rgba(246,196,83,.28);
  --danger:#fb7185; --ok:#6ee7a8; --warn:#fcd34d;
  --radius:16px; --shadow:0 18px 50px rgba(2,4,20,.55);
  --font:"Avenir Next","Segoe UI",system-ui,-apple-system,sans-serif;
  --font-display:Georgia,"Iowan Old Style","Palatino Linotype",serif;
 }
 *{box-sizing:border-box}
 html{scroll-behavior:smooth}
 body{font-family:var(--font);margin:0 auto;max-width:1020px;
  padding:2rem 1rem 3rem;color:var(--ink);line-height:1.55;
  background:
   radial-gradient(1100px 520px at 85% -10%,rgba(246,196,83,.20),transparent 60%),
   radial-gradient(900px 600px at -10% 15%,rgba(91,127,255,.28),transparent 60%),
   radial-gradient(700px 500px at 110% 55%,rgba(59,76,192,.35),transparent 65%),
   linear-gradient(180deg,var(--night-950),var(--night-900) 45%,var(--night-800));
  background-attachment:fixed;min-height:100vh}
 #starfield{position:fixed;inset:0;z-index:-1;pointer-events:none}
 h1{font-family:var(--font-display);font-size:clamp(1.9rem,4.5vw,2.9rem);
  margin:.2rem 0;letter-spacing:.01em;
  background:linear-gradient(92deg,var(--moon),var(--star) 55%,var(--swirl));
  -webkit-background-clip:text;background-clip:text;color:transparent}
 h2{font-family:var(--font-display);font-size:1.25rem;margin:.2rem 0 .6rem;
  color:var(--star-bright)}
 .tag{color:var(--star);font-weight:700}
 section{position:relative;background:var(--glass);border:1px solid var(--glass-border);
  border-radius:var(--radius);padding:1.1rem 1.35rem;margin:1.1rem 0;
  box-shadow:var(--shadow);backdrop-filter:blur(10px);overflow:hidden}
 section::before{content:"";position:absolute;inset:-40% -10% auto auto;
  width:340px;height:340px;border-radius:50%;pointer-events:none;opacity:.5;
  background:conic-gradient(from 20deg,transparent 0 40%,rgba(246,196,83,.16) 50%,transparent 62%),
             conic-gradient(from 200deg,transparent 0 55%,rgba(91,127,255,.20) 68%,transparent 80%);
  animation:swirl 26s linear infinite}
 @keyframes swirl{to{transform:rotate(360deg)}}
 button{background:linear-gradient(135deg,var(--star),var(--amber));color:#231a02;
  border:0;border-radius:999px;padding:.55rem 1.05rem;cursor:pointer;
  font-weight:700;margin:.22rem;box-shadow:0 6px 18px rgba(232,161,58,.30);
  transition:transform .15s ease,box-shadow .15s ease,filter .15s ease}
 button:hover{transform:translateY(-1px);filter:brightness(1.07)}
 button:active{transform:translateY(0) scale(.98)}
 button:focus-visible,input:focus-visible,select:focus-visible{
  outline:3px solid var(--star-bright);outline-offset:2px}
 button.warn{background:linear-gradient(135deg,#fb7185,#e11d48);color:#fff;
  box-shadow:0 6px 18px rgba(225,29,72,.35)}
 button.scenario{background:linear-gradient(135deg,var(--indigo-soft),#7c3aed);
  color:#fff;box-shadow:0 6px 18px rgba(91,127,255,.35)}
 input,select{padding:.5rem .7rem;border-radius:10px;margin:.22rem;
  border:1px solid rgba(195,203,255,.45);background:rgba(7,11,36,.75);
  color:var(--ink)}
 pre{background:rgba(3,5,22,.88);border:1px solid rgba(91,127,255,.35);
  padding:1rem;border-radius:12px;overflow:auto;max-height:340px;
  font-size:.82rem;color:#dbe4ff}
 .status{display:inline-block;padding:.28rem .9rem;border-radius:999px;
  font-weight:800;letter-spacing:.04em;border:1px solid transparent}
 .status.CREATED{background:#1e2757;color:var(--ink-soft);border-color:var(--indigo-soft)}
 .status.RUNNING{background:#0d3b2e;color:var(--ok);border-color:var(--ok);
  animation:pulse 1.2s ease-in-out infinite}
 .status.PAUSED{background:#4a3205;color:var(--warn);border-color:var(--warn)}
 .status.STOPPED{background:#4c0519;color:#fda4af;border-color:var(--danger)}
 @keyframes pulse{0%,100%{opacity:1;transform:scale(1)}
  50%{opacity:.68;transform:scale(1.06)}}
 .explain{background:linear-gradient(135deg,rgba(39,52,139,.55),rgba(7,11,36,.75));
  border-left:4px solid var(--star);border-radius:12px;
  padding:.85rem 1.1rem;margin:.8rem 0;line-height:1.6}
 .explain b{color:var(--star-bright)}
 @media (max-width:640px){body{padding:1.2rem .7rem 2rem}
  section{padding:1rem}button{padding:.5rem .8rem}}
 @media (prefers-reduced-motion:reduce){
  *,*::before,*::after{animation:none!important;transition:none!important}
  html{scroll-behavior:auto}}
</style></head><body>
<canvas id="starfield" aria-hidden="true"></canvas>
<h1>🌌 PayFlow — Distributed Systems Lab</h1>
<p><em>Build it. Break it. Understand it.</em> — a payment system under a swirling night sky.  <span class="tag">Release 4: Chaos Arena</span></p>

<section><h2>1. Merchant</h2>
 <input id="name" value="Demo Merchant"><button onclick="register()">Register merchant</button>
 <span id="merchantInfo"></span></section>

<section><h2>2. Payment</h2>
 <input id="amount" type="number" value="4999"> <input id="currency" value="INR" size="4">
 <input id="reference" value="order-1"> <input id="idem" size="22">
 <button onclick="newKey()">New idempotency key</button>
 <button onclick="pay()">Create payment</button>
 <button onclick="pay()">Replay same request</button>
 <p>Replaying with the same key returns the original payment — no double charge.</p></section>

<section><h2>3. Chaos Lab</h2>
 <button class="warn" onclick="fault('OUTAGE')">Outage: Provider A</button>
 <button class="warn" onclick="fault('LATENCY')">Latency 1000ms: Provider A</button>
 <button onclick="resetFaults()">Reset faults</button>
 <button onclick="refresh()">Refresh providers / payments / missions</button></section>

<section><h2>4. Ledger</h2>
 <button onclick="ledger()">Show my ledger balance + transactions</button>
 <p>Every succeeded payment settles exactly once: debit provider clearing,
 credit merchant payable. Balances are derived from entries, never stored.</p></section>

<section><h2>5. Events (outbox → consumers)</h2>
 <button onclick="dispatchEvents()">Dispatch events</button>
 <button onclick="eventsView()">Events / consumers / lag / DLQ</button>
 <button class="warn" onclick="consumerFault()">Fail notification-worker</button>
 <button class="warn" onclick="cacheFault()">Cache outage</button>
 <p>Simulated Kafka semantics: transactional outbox, consumer groups with
 independent lag, at-least-once delivery, idempotent consumers, DLQ.
 Circuit-breaker state is in the providers view (Refresh above).</p></section>

<section><h2>6. 🎮 Chaos Arena — incident simulator</h2>
 <p>It's 3 a.m. Production is paging you. Pick an incident, run traffic
 through it, and learn why distributed systems fail the way they do —
 then replay the exact same disaster deterministically and prove your
 system survives it twice.</p>
 <div>
  <button class="scenario" onclick="scenario('meltdown')">🔥 Provider Meltdown</button>
  <button class="scenario" onclick="scenario('slowdeath')">🐌 The Slow Death</button>
  <button class="scenario" onclick="scenario('dupstorm')">👯 Duplicate Storm</button>
  <button class="scenario" onclick="scenario('consumer')">📬 Consumer Collapse</button>
  <button class="scenario" onclick="scenario('cache')">🧊 Cache Blackout</button>
  <button class="scenario" onclick="scenario('tsunami')">🌊 Traffic Tsunami</button>
 </div>
 <p><span id="expStatus" class="status CREATED">NO EXPERIMENT</span>
 <span id="expInfo"></span></p>
 <input id="expName" value="Provider Failure Challenge"> seed <input id="expSeed" type="number" value="123456" size="8">
 traffic <input id="expTraffic" type="number" value="10" size="5">
 <button onclick="expCreate()">Create experiment</button>
 <button onclick="expAction('start')">▶ Start</button>
 <button onclick="expAction('pause')">⏸ Pause</button>
 <button onclick="expAction('resume')">▶ Resume</button>
 <button onclick="expTraffic()">Generate traffic</button>
 <button class="warn" onclick="expFault('OUTAGE')">Fault: A outage</button>
 <button class="warn" onclick="expFault('LATENCY')">Fault: A latency</button>
 <button class="warn" onclick="expFault('DUPLICATION')">Fault: duplication</button>
 <button class="warn" onclick="expFault('PROVIDER_FAILURE_RATE')">Fault: A 50% failures</button>
 <button class="warn" onclick="expFault('TRAFFIC_SPIKE')">Traffic spike</button>
 <button onclick="expMetrics()">Metrics</button>
 <button onclick="expAction('stop')">🛑 Stop (cleanup)</button>
 <button onclick="expAction('reset')">Reset</button>
 <button onclick="expAction('replay')">⏪ Replay (deterministic)</button>
 <div class="explain" id="explain"><b>What just happened?</b>
 Pick an incident above, or create your own experiment. Explanations of
 every fault, recovery and replay will appear here.</div>
 <p>Seeded, reproducible experiments: same seed + config + fault schedule
 replays to the same outcome. Stop/reset restore provider config and
 clear faults — the arena always cleans up after itself.</p></section>

<section><h2>State</h2><pre id="out">Register a merchant to begin.</pre></section>

<script>
// Generated Starry Night starfield: inline canvas, no external assets.
// Twinkling stops for prefers-reduced-motion (static stars still drawn).
(function(){
  const canvas=document.getElementById('starfield'), ctx=canvas.getContext('2d');
  const reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let stars=[];
  function resize(){
    canvas.width=innerWidth; canvas.height=innerHeight;
    const count=Math.min(260, Math.floor(innerWidth*innerHeight/9000));
    stars=Array.from({length:count},()=>({
      x:Math.random()*canvas.width, y:Math.random()*canvas.height,
      r:Math.random()*1.6+.4, phase:Math.random()*Math.PI*2,
      gold:Math.random()<.35}));
    draw(0);
  }
  function draw(t){
    ctx.clearRect(0,0,canvas.width,canvas.height);
    for(const s of stars){
      const tw=reduced?0.85:0.55+0.45*Math.sin(t/700+s.phase);
      ctx.beginPath(); ctx.arc(s.x,s.y,s.r,0,Math.PI*2);
      ctx.fillStyle=s.gold?`rgba(246,196,83,${tw})`:`rgba(238,241,255,${tw})`;
      ctx.shadowColor=s.gold?'#f6c453':'#aebfff'; ctx.shadowBlur=8*tw;
      ctx.fill();
    }
    // Crescent moon, top right.
    ctx.shadowBlur=30; ctx.shadowColor='#f6c453';
    ctx.beginPath(); ctx.arc(canvas.width-90,84,34,0,Math.PI*2);
    ctx.fillStyle='#fdf6d8'; ctx.fill();
    ctx.shadowBlur=0; ctx.beginPath();
    ctx.arc(canvas.width-72,72,30,0,Math.PI*2);
    ctx.fillStyle='#0b1035'; ctx.fill();
    if(!reduced) requestAnimationFrame(draw);
  }
  addEventListener('resize',resize); resize();
})();
let apiKey = '';  // in-memory only: never persist secrets in the browser
const out = document.getElementById('out');
const show = x => out.textContent = JSON.stringify(x, null, 2);
function newKey(){ document.getElementById('idem').value = crypto.randomUUID(); }
newKey();
async function call(method, path, body, extra={}) {
  const r = await fetch(path, {method, headers:{'Content-Type':'application/json',
    ...(apiKey ? {Authorization:'Bearer '+apiKey} : {}), ...extra},
    body: body ? JSON.stringify(body) : undefined});
  const data = await r.json(); show({status:r.status, ...data}); return data;
}
async function register(){
  const d = await call('POST','/api/v1/merchants',{name:document.getElementById('name').value});
  if (d.apiKey){ apiKey=d.apiKey;
    document.getElementById('merchantInfo').textContent='Merchant '+d.id; }
}
async function pay(){
  await call('POST','/api/v1/payments',
    {amount:+document.getElementById('amount').value,
     currency:document.getElementById('currency').value,
     merchantReference:document.getElementById('reference').value,
     description:'Dashboard payment'},
    {'Idempotency-Key':document.getElementById('idem').value});
}
async function fault(type){
  await call('POST','/api/v1/chaos/faults',
    {target:'MOCK_PROVIDER_A', faultType:type, parameters:{latency_ms:1000}});
}
async function ledger(){
  const h = {headers:{Authorization:'Bearer '+apiKey}};
  const [balance,transactions] = await Promise.all([
    fetch('/api/v1/ledger/balance',h).then(r=>r.json()),
    fetch('/api/v1/ledger/transactions',h).then(r=>r.json())]);
  show({balance,transactions});
}
async function dispatchEvents(){ await call('POST','/api/v1/events/dispatch',{}); }
async function consumerFault(){
  await call('POST','/api/v1/chaos/faults',
    {target:'notification-worker', faultType:'CONSUMER_FAILURE', parameters:{}}); }
async function cacheFault(){
  await call('POST','/api/v1/chaos/faults',
    {target:'cache', faultType:'CACHE_OUTAGE', parameters:{}}); }
async function eventsView(){
  const h = {headers:{Authorization:'Bearer '+apiKey}};
  const [events,consumers,dlq] = await Promise.all([
    fetch('/api/v1/events',h).then(r=>r.json()),
    fetch('/api/v1/events/consumers',h).then(r=>r.json()),
    fetch('/api/v1/events/dlq',h).then(r=>r.json())]);
  show({events,consumers,dlq}); }
let experimentId = '';
const SCENARIOS = {
  meltdown:{name:'🔥 Provider Meltdown', fault:'OUTAGE', target:'MOCK_PROVIDER_A', parameters:{},
    story:'Provider A just died mid-checkout. Watch routing fall back to B — no payment should be lost.'},
  slowdeath:{name:'🐌 The Slow Death', fault:'LATENCY', target:'MOCK_PROVIDER_A', parameters:{latency_ms:1000},
    story:'Provider A is answering, but slower than your timeout. Those payments are UNKNOWN — not failed. Retrying them could double-charge.'},
  dupstorm:{name:'👯 Duplicate Storm', fault:'DUPLICATION', target:'events', parameters:{copies:2},
    story:'The broker redelivers every event twice. Idempotent consumers must shrug it off — effects happen exactly once.'},
  consumer:{name:'📬 Consumer Collapse', fault:'CONSUMER_FAILURE', target:'notification-worker', parameters:{},
    story:'The notification worker is crashing. Lag grows, retries burn, messages dead-letter — while analytics keeps flowing.'},
  cache:{name:'🧊 Cache Blackout', fault:'CACHE_OUTAGE', target:'cache', parameters:{},
    story:'Redis is gone. A cache must be an optimisation, never a dependency — payments should keep working via the DB.'},
  tsunami:{name:'🌊 Traffic Tsunami', fault:'TRAFFIC_SPIKE', target:'traffic', parameters:{count:25},
    story:'A flash sale just hit. A burst of payments arrives at once; watch attempts, latency and the ledger keep up.'},
};
function setExpStatus(status, info){
  const pill=document.getElementById('expStatus');
  pill.className='status '+status; pill.textContent=status;
  if (info) document.getElementById('expInfo').textContent=info;
}
function explain(html){ document.getElementById('explain').innerHTML=
  '<b>What just happened?</b> '+html; }
async function scenario(key){
  const sc=SCENARIOS[key];
  document.getElementById('expName').value=sc.name;
  explain(sc.story+' Creating the experiment and injecting the fault…');
  await expCreate();
  if (!experimentId) return;
  await expAction('start');
  await call('POST','/api/v1/experiments/'+experimentId+'/faults',
    {target:sc.target, faultType:sc.fault, parameters:sc.parameters});
  if (sc.fault!=='TRAFFIC_SPIKE') await expTraffic();
  await expMetrics();
}
function explainMetrics(m){
  const bits=[];
  if (m.byStatus.UNKNOWN>0) bits.push(m.byStatus.UNKNOWN+' payment(s) landed in <b>UNKNOWN</b>: '+
    'the provider may have taken the money, so they were <b>not</b> retried. Resolve them explicitly.');
  if (m.fallbackCount>0) bits.push(m.fallbackCount+' payment(s) <b>fell back</b> to another provider and survived.');
  if (m.byStatus.FAILED>0) bits.push(m.byStatus.FAILED+' payment(s) were <b>declined</b> — definitive, no retry, no ledger posting.');
  if (m.duplicateDeliveries>0) bits.push(m.duplicateDeliveries+' duplicate deliver(ies) were absorbed by idempotent consumers — effects happened exactly once.');
  if (m.consumerLag>0) bits.push('Consumer lag is '+m.consumerLag+': events are piling up behind a struggling consumer.');
  if (m.deadLettered>0) bits.push(m.deadLettered+' message(s) exhausted retries and landed in the <b>DLQ</b> for inspection.');
  if (m.byStatus.SUCCEEDED>0) bits.push(m.byStatus.SUCCEEDED+' payment(s) succeeded and settled in the double-entry ledger.');
  if (!bits.length) bits.push('No traffic yet — generate some and watch the system react.');
  explain(bits.join(' '));
}
async function expCreate(){
  const d = await call('POST','/api/v1/experiments',
    {name:document.getElementById('expName').value,
     randomSeed:+document.getElementById('expSeed').value,
     configuration:{trafficCount:+document.getElementById('expTraffic').value,
       providerTimeoutMs:100, enabledProviders:['MOCK_PROVIDER_A','MOCK_PROVIDER_B']}});
  if (d.id){ experimentId=d.id;
    setExpStatus(d.status, 'Experiment '+d.id); }
}
async function expAction(action){
  if (!experimentId) return show({error:'Create an experiment first'});
  const d = await call('POST','/api/v1/experiments/'+experimentId+'/'+action,{});
  if (d.status) setExpStatus(d.status,
    'Experiment '+experimentId+' · run '+d.runNumber+' · '+d.trafficGenerated+' payments');
  if (action==='stop') explain('Experiment stopped and <b>cleaned up</b>: faults cleared, '+
    'provider config restored to its pre-experiment baseline. Nothing leaked into normal traffic.');
  if (action==='replay' && d.replay) explain(d.replay.equal
    ? '⏪ Replay verdict: <b>identical outcome</b> ('+JSON.stringify(d.replay.replayByStatus)+
      '). Same seed + config + fault schedule = same disaster, every time. That is deterministic simulation.'
    : '⏪ Replay verdict: outcome differed ('+JSON.stringify(d.replay.originalByStatus)+' → '+
      JSON.stringify(d.replay.replayByStatus)+'). Something non-deterministic (manual intervention, '+
      'fault expiry timing, breaker timing) changed the run — the comparison is reported honestly.');
}
async function expTraffic(){
  if (!experimentId) return show({error:'Create an experiment first'});
  await call('POST','/api/v1/experiments/'+experimentId+'/traffic',
    {count:+document.getElementById('expTraffic').value});
}
async function expFault(type){
  if (!experimentId) return show({error:'Create an experiment first'});
  const parameters = type==='LATENCY' ? {latency_ms:1000}
    : type==='PROVIDER_FAILURE_RATE' ? {failureRatePercent:50}
    : type==='TRAFFIC_SPIKE' ? {count:10} : {};
  await call('POST','/api/v1/experiments/'+experimentId+'/faults',
    {target:'MOCK_PROVIDER_A', faultType:type, parameters});
}
async function expMetrics(){
  if (!experimentId) return show({error:'Create an experiment first'});
  const h = {headers:{Authorization:'Bearer '+apiKey}};
  const [metrics,events] = await Promise.all([
    fetch('/api/v1/experiments/'+experimentId+'/metrics',h).then(r=>r.json()),
    fetch('/api/v1/experiments/'+experimentId+'/events',h).then(r=>r.json())]);
  show({metrics,events});
  if (metrics && metrics.byStatus) explainMetrics(metrics);
}
async function resetFaults(){ await call('POST','/api/v1/chaos/reset',{}); }
async function refresh(){
  const [providers,payments,missions,ledgerBalance] = await Promise.all([
    fetch('/api/v1/providers',{headers:{Authorization:'Bearer '+apiKey}}).then(r=>r.json()),
    fetch('/api/v1/payments',{headers:{Authorization:'Bearer '+apiKey}}).then(r=>r.json()),
    fetch('/api/v1/missions/progress',{headers:{Authorization:'Bearer '+apiKey}}).then(r=>r.json()),
    fetch('/api/v1/ledger/balance',{headers:{Authorization:'Bearer '+apiKey}}).then(r=>r.json())]);
  show({providers,payments,missions,ledgerBalance});
}
</script></body></html>
"""
