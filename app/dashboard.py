"""Single-page dashboard: inline CSS/JS, no external assets, calls the real API."""

HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PayFlow Distributed Systems Lab</title>
<style>
 body{font-family:system-ui,sans-serif;margin:2rem auto;max-width:960px;padding:0 1rem;background:#0f172a;color:#e2e8f0}
 h1{font-size:1.6rem} section{background:#1e293b;border-radius:12px;padding:1rem 1.25rem;margin:1rem 0}
 button{background:#38bdf8;border:0;border-radius:8px;padding:.5rem 1rem;cursor:pointer;font-weight:600;margin:.2rem}
 button.warn{background:#f87171} input,select{padding:.45rem;border-radius:8px;border:1px solid #475569;margin:.2rem}
 pre{background:#020617;padding:1rem;border-radius:8px;overflow:auto;max-height:320px;font-size:.8rem}
 .tag{color:#7dd3fc}
</style></head><body>
<h1>PayFlow — Distributed Systems Lab</h1>
<p>Build it. Break it. Understand it. <span class="tag">Release 2+3: reliability + event-driven</span></p>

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

<section><h2>State</h2><pre id="out">Register a merchant to begin.</pre></section>

<script>
let apiKey = localStorage.getItem('payflowKey') || '';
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
  if (d.apiKey){ apiKey=d.apiKey; localStorage.setItem('payflowKey',apiKey);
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
