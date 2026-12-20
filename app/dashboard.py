"""Single-page dashboard: inline CSS/JS, no external assets, calls the real API.

Visual theme (Release 4, inherited by later phases): an artistic
"Starry Night" design system — deep indigo night sky, swirling gold/amber
accents, a generated starfield (inline canvas, no images/fonts), glassy
cards and smooth status animation. Design tokens live in :root so the
Release 5 Academy/campaign UI inherits the same palette. Accessibility:
high-contrast text on dark glass, visible focus rings, responsive layout,
and prefers-reduced-motion disables animation and leaves a static sky.
Release 6 adds Reconciliation/Settlement + Night Mentor sections;
the starfield twinkles, drifts in parallax layers and occasionally
shoots a star (rAF, DPR/star caps, pauses when the tab is hidden).
Free-Roam World phase: a canvas game (app/world_ui.py) is injected as
the top section — Raja Raja Chozhan exploring Periya Koil to the
beach, quests/encounters over the real APIs, F-key glossary, minimap,
generated WebAudio ambience, ambient animals and healing diya lamps.
"""
from .world_ui import WORLD_CSS, WORLD_HTML, WORLD_JS
from .world3d_ui import WORLD3D_CSS, WORLD3D_HTML, WORLD3D_JS
from .world3d_vision import WORLD3D_VISION_JS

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

 .xpbar{height:14px;border-radius:999px;background:rgba(7,11,36,.85);
  border:1px solid var(--glass-border);overflow:hidden;margin:.4rem 0}
 .xpbar>div{height:100%;border-radius:999px;
  background:linear-gradient(90deg,var(--indigo-soft),var(--swirl),var(--star));
  transition:width .6s ease}
 .mission{border:1px solid rgba(195,203,255,.25);border-radius:12px;
  padding:.7rem .9rem;margin:.5rem 0;background:rgba(7,11,36,.45)}
 .mission.locked{opacity:.55}
 .mission.completed{border-color:var(--ok)}
 .mission .meta{color:var(--ink-soft);font-size:.88rem}
 .badge{display:inline-block;padding:.1rem .6rem;border-radius:999px;
  font-size:.78rem;font-weight:800;border:1px solid var(--glass-border)}
 .badge.completed{color:var(--ok)} .badge.locked{color:var(--ink-soft)}
 .badge.available{color:var(--star-bright)}
 .topo{display:flex;flex-wrap:wrap;gap:.55rem;align-items:stretch}
 .node{flex:1 1 150px;border:1px solid rgba(195,203,255,.35);
  border-radius:12px;padding:.6rem .75rem;background:rgba(7,11,36,.55);
  text-align:center}
 .node b{display:block;color:var(--star-bright)}
 .node .st{font-weight:800;font-size:.82rem;letter-spacing:.03em}
 .node.bad{border-color:var(--danger)} .node.warnst{border-color:var(--warn)}
 .node.good{border-color:var(--ok)}
 .arrow{align-self:center;color:var(--star);font-weight:900}
 table{border-collapse:collapse;width:100%}
 td,th{padding:.35rem .6rem;border-bottom:1px solid rgba(195,203,255,.18);
  text-align:left}

 /* -- Live Observatory: real-time concept visualisation -- */
 .scene{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
  gap:.6rem;align-items:stretch;margin:.7rem 0}
 .lane{border:1px dashed rgba(195,203,255,.35);border-radius:12px;
  padding:.6rem;text-align:center;background:rgba(7,11,36,.4)}
 .lane b{display:block;color:var(--star-bright)}
 .flowline{height:8px;border-radius:999px;margin:.55rem 0;overflow:hidden;
  background:repeating-linear-gradient(90deg,var(--swirl) 0 14px,transparent 14px 28px);
  background-size:28px 8px;animation:flowmove .7s linear infinite}
 .flowline.gold{background:repeating-linear-gradient(90deg,var(--star) 0 14px,transparent 14px 28px);
  background-size:28px 8px}
 .flowline.dead{background:repeating-linear-gradient(90deg,#475569 0 14px,transparent 14px 28px);
  background-size:28px 8px;animation:none;opacity:.55}
 .flowline.reroute{outline:2px solid var(--ok)}
 @keyframes flowmove{to{background-position:28px 0}}
 .chip{display:inline-block;padding:.35rem .85rem;border-radius:999px;
  font-weight:800;border:1px solid var(--glass-border);margin:.25rem}
 .chip.UNKNOWN{background:#4a3205;color:var(--warn);border-color:var(--warn);
  animation:limbo 1s ease-in-out infinite}
 .chip.SUCCEEDED{background:#0d3b2e;color:var(--ok);border-color:var(--ok)}
 .chip.FAILED{background:#4c0519;color:#fda4af;border-color:var(--danger)}
 .chip.PROCESSING,.chip.CREATED{background:#1e2757;color:var(--ink-soft)}
 @keyframes limbo{0%,100%{transform:translateY(0) rotate(-1.5deg);opacity:.75}
  50%{transform:translateY(-6px) rotate(1.5deg);opacity:1}}
 .lagbar{height:10px;border-radius:999px;background:rgba(7,11,36,.85);
  overflow:hidden;border:1px solid rgba(195,203,255,.3)}
 .lagbar>div{height:100%;background:linear-gradient(90deg,var(--warn),var(--danger));
  transition:width .5s ease}
 .breaker{font-size:1.5rem;line-height:1}
 .celebrate{position:relative;overflow:hidden}
 .burst{position:absolute;inset:0;pointer-events:none}
 .burst span{position:absolute;left:50%;top:55%;font-size:1.3rem;
  animation:burst 1.4s ease-out forwards}
 @keyframes burst{to{transform:translate(var(--dx),var(--dy)) scale(1.7) rotate(160deg);opacity:0}}
 .levelup{animation:levelup 1s ease}
 @keyframes levelup{0%{transform:scale(1)}40%{transform:scale(1.045)}
  100%{transform:scale(1)}}
 .absorbed{color:var(--ok);font-weight:800}
 @media (max-width:640px){body{padding:1.2rem .7rem 2rem}
  section{padding:1rem}button{padding:.5rem .8rem}}
 @media (prefers-reduced-motion:reduce){
  *,*::before,*::after{animation:none!important;transition:none!important}
  html{scroll-behavior:auto}}
%%WORLD_CSS%%
%%WORLD3D_CSS%%
</style></head><body>
<canvas id="starfield" aria-hidden="true"></canvas>
<h1>🌌 PayFlow — Distributed Systems Lab</h1>
<p><em>Build it. Break it. Understand it.</em> — a payment system under a swirling night sky.  <span class="tag">Free-Roam World: Periya Koil under a Starry Night</span></p>
%%WORLD_HTML%%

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


<section><h2>7. 🎓 Academy — the Starry Night campaign</h2>
 <p>Ten chapters, sixteen missions, one constellation to complete.
 XP is <b>proved by backend state</b>, never claimed: start a mission,
 do the real thing in the system above, then submit and let the
 backend check its own records.</p>
 <button onclick="academyView()">Load campaign map</button>
 <button onclick="architectureView()">🏗️ Architecture Studio (live topology)</button>
 <button onclick="leaderboardView()">🏆 Leaderboard</button>
 <div id="academy"></div>
 <div id="topology"></div>
</section>


<section class="celebrate" id="observatory"><h2>8. 🔭 Live Observatory — watch concepts happen</h2>
 <p>Not docs — a live scene. Polling real API state every 1.5s: payments
 flow to providers, traffic <b>reroutes</b> when A dies, UNKNOWN payments
 hover in limbo, duplicates get absorbed, lag bars grow and drain,
 breakers trip and recover. Break things above and watch.</p>
 <button id="liveBtn" onclick="toggleLive()">⏸ Pause live view</button>
 <span id="liveInfo" class="meta"></span>
 <div id="scene"><p>Register a merchant, then create payments / inject
 faults above — the scene updates itself.</p></div>
</section>


<section><h2>9. 🔎 Reconciliation &amp; Settlement — two truths, one ledger</h2>
 <p>The provider's settlement report is <em>their</em> truth. Generate it,
 corrupt it, import it, and let reconciliation find every disagreement —
 including payments lost in UNKNOWN, which it proposes resolving from
 evidence (never auto-resolved, never retried blind).</p>
 <select id="reconDiscrepancy">
  <option value="">clean report</option>
  <option value="amount_mismatch">inject amount mismatch</option>
  <option value="missing">inject missing row</option>
  <option value="duplicate">inject duplicate row</option>
  <option value="status_mismatch">inject status mismatch</option>
  <option value="unknown_reference">inject unknown reference</option>
 </select>
 <button onclick="reconReport()">Generate provider report</button>
 <button onclick="reconImportRun()">Import + run reconciliation</button>
 <button onclick="reconApply()">Apply proposed resolutions</button>
 <div class="explain" id="reconExplain"><b>Reconciliation debrief:</b>
 Generate a report to begin. Discrepancies are evidence to investigate,
 not errors to auto-fix.</div>
 <p>Settlement pays out your merchant payable — partial allowed, exactly
 once per idempotency key, never below zero.</p>
 settle <input id="settleAmount" type="number" value="1000" size="8">
 <input id="settleCurrency" value="INR" size="4">
 <button onclick="settle()">💸 Settle / pay out</button>
 <button onclick="settlementsView()">My settlements</button>
</section>

<section><h2>10. 🌙 The Night Mentor — ask the sky</h2>
 <p>A rule-based mentor (no LLM, no API key): it explains concepts from a
 fixed knowledge base and analyzes incidents from your <em>actual stored
 state</em> — it never invents facts and never touches payments, ledger
 or XP.</p>
 <input id="mentorQuestion" size="52"
  placeholder="Ask: why is UNKNOWN not FAILED? / why are payments failing?">
 <button onclick="mentorAsk()">Ask mentor</button>
 <button onclick="mentorAnalyze()">🔭 Analyze my incident</button>
 <select id="mentorMode"><option value="SOCRATIC">Socratic hints</option>
 <option value="DIRECT">Direct hints</option></select>
 <input id="mentorMission" size="24" placeholder="mission id for a hint">
 <button onclick="mentorHint()">💡 Hint</button>
 <div class="explain" id="mentorOut"><b>Mentor:</b> The stars are patient.
 Ask about idempotency, breakers, outbox, DLQ, ledger, reconciliation…</div>
</section>

<section><h2>11. 🗼 Replication &amp; Consensus Simulators — the beach council</h2>
 <p><em>Educational simulations, labelled as such</em> — deterministic,
 tick-based models (not Raft, not a real replicated database) so you can
 <b>see</b> stale reads, leader election, quorum safety and the CAP
 choice. Same seed + same steps = same outcome. Quests for these live
 at the beach: 🚣 Replica Boats, 🗼 Lighthouse Council, 🌊 Broken Bridge.
 Press <b>F</b> for glossary: replication, quorum, consensus, CAP.</p>
 <h3>🚣 Replica lag — eventual vs strong vs read-your-writes</h3>
 replicas <input id="simReplicas" type="number" value="3" size="3">
 lag ticks <input id="simLag" type="number" value="3" size="3">
 <button onclick="simRepConfigure()">Configure</button>
 <input id="simRepValue" value="balance=100" size="16">
 <button onclick="simRepWrite()">Write to primary</button>
 <button onclick="simRepRead('eventual')">Read eventual</button>
 <button onclick="simRepRead('read-your-writes')">Read your writes</button>
 <button onclick="simRepRead('strong')">Read strong</button>
 <button onclick="simRepTick()">Tick ⏭</button>
 <div id="simRepView" class="explain">Configure, write, then read
 eventual immediately — watch the stale read.</div>
 <h3>🗼 Leader election &amp; CAP — quorum, partition, heal</h3>
 nodes <input id="simNodes" type="number" value="5" size="3">
 mode <select id="simMode"><option>CP</option><option>AP</option></select>
 <button onclick="simConConfigure()">Configure</button>
 <button onclick="simConTick(1)">Tick ⏭</button>
 <button onclick="simConTick(12)">Tick ×12 (elect)</button>
 <button id="simPlayBtn" onclick="simConPlay()">▶ Play</button>
 <input id="simConValue" value="payment-entry" size="16">
 <button onclick="simConWrite()">Write via leader</button>
 <button onclick="simConPartition()">🌊 Partition 2-vs-rest</button>
 <button onclick="simConHeal()">Heal partition</button>
 <button onclick="simReset()">Reset simulators</button>
 <div id="simConView" class="explain">Configure, tick ×12 to elect a
 leader, write, then partition and try writing again — CP refuses,
 AP diverges, heal reconciles.</div>
</section>

<section><h2>State</h2><pre id="out">Register a merchant to begin.</pre></section>

<script>
// Living Starry Night sky: twinkling stars drifting in parallax layers,
// an occasional shooting star, crescent moon. Inline canvas only.
// Performance: requestAnimationFrame, star count capped, devicePixelRatio
// capped at 1.5, animation pauses when the tab is hidden. Users with
// prefers-reduced-motion get a static sky (drawn once, no loop).
(function(){
  const canvas=document.getElementById('starfield'), ctx=canvas.getContext('2d');
  const reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let stars=[], shoot=null, nextShoot=0, rafId=null, W=0, H=0;
  function resize(){
    const dpr=Math.min(window.devicePixelRatio||1, 1.5);
    W=innerWidth; H=innerHeight;
    canvas.width=Math.floor(W*dpr); canvas.height=Math.floor(H*dpr);
    canvas.style.width=W+'px'; canvas.style.height=H+'px';
    ctx.setTransform(dpr,0,0,dpr,0,0);
    const count=Math.min(240, Math.floor(W*H/9000));
    stars=Array.from({length:count},()=>{
      const layer=Math.random();  // 0 far .. 1 near (parallax depth)
      return {x:Math.random()*W, y:Math.random()*H,
        r:.4+layer*1.5, layer:layer,
        phase:Math.random()*Math.PI*2,
        twinkle:.6+Math.random()*1.4,
        driftX:(2+layer*9)/60,          // slow float, px per frame @60fps
        driftY:Math.sin(Math.random()*Math.PI*2)*.012,
        gold:Math.random()<.35};
    });
    if(reduced) draw(0);
  }
  function drawMoon(){
    ctx.shadowBlur=30; ctx.shadowColor='#f6c453';
    ctx.beginPath(); ctx.arc(W-90,84,34,0,Math.PI*2);
    ctx.fillStyle='#fdf6d8'; ctx.fill();
    ctx.shadowBlur=0; ctx.beginPath();
    ctx.arc(W-72,72,30,0,Math.PI*2);
    ctx.fillStyle='#0b1035'; ctx.fill();
  }
  function draw(t){
    ctx.clearRect(0,0,W,H);
    for(const s of stars){
      if(!reduced){
        s.x+=s.driftX; s.y+=s.driftY+Math.sin(t/2400+s.phase)*.03;
        if(s.x>W+4){s.x=-4; s.y=Math.random()*H;}
        if(s.y>H+4)s.y=-4; if(s.y<-4)s.y=H+4;
      }
      const tw=reduced?0.85:0.45+0.55*Math.abs(Math.sin(t/700*s.twinkle+s.phase));
      ctx.beginPath(); ctx.arc(s.x,s.y,s.r,0,Math.PI*2);
      ctx.fillStyle=s.gold?`rgba(246,196,83,${tw})`:`rgba(238,241,255,${tw})`;
      ctx.shadowColor=s.gold?'#f6c453':'#aebfff';
      ctx.shadowBlur=(4+s.layer*8)*tw;
      ctx.fill();
    }
    ctx.shadowBlur=0;
    // Occasional shooting star (tasteful: every ~7-16s, brief gold streak).
    if(!reduced){
      if(!shoot && t>nextShoot){
        shoot={x:W*(.25+Math.random()*.6), y:H*Math.random()*.35,
               vx:-(7+Math.random()*5), vy:3.5+Math.random()*2.5, life:1};
        nextShoot=t+7000+Math.random()*9000;
      }
      if(shoot){
        shoot.x+=shoot.vx; shoot.y+=shoot.vy; shoot.life-=.022;
        const grad=ctx.createLinearGradient(shoot.x,shoot.y,
          shoot.x-shoot.vx*11, shoot.y-shoot.vy*11);
        grad.addColorStop(0,`rgba(255,233,168,${Math.max(shoot.life,0)})`);
        grad.addColorStop(1,'rgba(255,233,168,0)');
        ctx.strokeStyle=grad; ctx.lineWidth=2; ctx.lineCap='round';
        ctx.beginPath(); ctx.moveTo(shoot.x,shoot.y);
        ctx.lineTo(shoot.x-shoot.vx*11, shoot.y-shoot.vy*11); ctx.stroke();
        if(shoot.life<=0) shoot=null;
      }
    }
    drawMoon();
  }
  function loop(t){ draw(t); rafId=requestAnimationFrame(loop); }
  function start(){ if(!reduced && rafId===null && !document.hidden)
    rafId=requestAnimationFrame(loop); }
  function stop(){ if(rafId!==null){cancelAnimationFrame(rafId); rafId=null;} }
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden) stop(); else start(); });
  addEventListener('resize',resize);
  resize(); start();
})();
let apiKey = '';  // in-memory only: never persist secrets in the browser
const out = document.getElementById('out');
const show = x => out.textContent = JSON.stringify(x, (k,v)=>
  k==='apiKey' ? 'pf_live_…'+String(v).slice(-4)+' (masked)' : v, 2);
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

const esc = x => String(x ?? '').replace(/[&<>"']/g,
  c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function academyView(){
  const h={headers:{Authorization:'Bearer '+apiKey}};
  const [courses,profile,ach]=await Promise.all([
    fetch('/api/v1/courses',h).then(r=>r.json()),
    fetch('/api/v1/users/me/progress',h).then(r=>r.json()),
    fetch('/api/v1/users/me/achievements',h).then(r=>r.json())]);
  show({profile,achievements:ach});
  if(!profile.rank){document.getElementById('academy').innerHTML=
    '<p>Register a merchant first.</p>';return;}
  const next=profile.rank.xpForNextLevel;
  const pct=next===null?100:Math.round(100*profile.rank.xpIntoLevel/
    (profile.rank.xpIntoLevel+next));
  let html='<div class="explain"><b>'+esc(profile.rank.title)+'</b> · Level '+
    profile.rank.level+' · '+profile.totalXp+' XP · '+
    profile.missionsCompleted+'/'+profile.missionsTotal+' missions · '+
    profile.achievementsUnlocked+'/'+profile.achievementsTotal+
    ' achievements · 🔥 '+profile.currentStreakDays+'-day streak</div>'+
    '<div class="xpbar" role="progressbar" aria-valuenow="'+pct+
    '" aria-valuemin="0" aria-valuemax="100"><div style="width:'+pct+
    '%"></div></div>';
  const byModule={};
  for(const m of profile.missions)(byModule[m.moduleId]??=[]).push(m);
  for(const c of courses.courses||[]){
    html+='<h3>'+esc(c.chapter)+' — '+esc(c.title)+' ('+
      c.missionsCompleted+'/'+c.missionsTotal+')</h3><p>'+esc(c.summary)+'</p>';
    for(const lessonId of c.lessons)
      html+='<button data-lesson="'+esc(lessonId)+
        '" onclick="lessonView(this.dataset.lesson)">📖 '+
        esc(lessonId)+'</button>';
    for(const m of byModule[c.id]||[]){
      html+='<div class="mission '+esc(m.status)+'"><b>'+esc(m.title)+
        '</b> <span class="badge '+esc(m.status)+'">'+esc(m.status)+
        '</span> <span class="badge">'+m.xp+' XP</span>'+
        '<div>'+esc(m.story)+'</div><div class="meta">🎯 '+
        esc(m.objective)+'</div>';
      if(m.prerequisites.length)html+='<div class="meta">Requires: '+
        m.prerequisites.map(esc).join(', ')+'</div>';
      if(m.status==='available')
        html+='<button data-mission="'+esc(m.id)+'" data-action="start" '+
          'onclick="missionAction(this.dataset.mission,this.dataset.action)">▶ Start</button>'+
          '<button data-mission="'+esc(m.id)+'" data-action="submit" '+
          'onclick="missionAction(this.dataset.mission,this.dataset.action)">✨ Submit for verification</button>';
      html+='</div>';
    }
  }
  html+='<h3>🏅 Achievements</h3>';
  for(const a of ach.achievements||[])
    html+='<div class="mission '+(a.unlocked?'completed':'locked')+'"><b>'+
      esc(a.title)+'</b> — '+esc(a.description)+
      (a.unlocked?' <span class="badge completed">unlocked</span>':'')+'</div>';
  document.getElementById('academy').innerHTML=html;
}
async function lessonView(id){
  const h={headers:{Authorization:'Bearer '+apiKey}};
  const l=await fetch('/api/v1/lessons/'+id,h).then(r=>r.json());
  show(l);
  document.getElementById('academy').innerHTML=
    '<div class="explain"><b>📖 '+esc(l.title)+'</b><p>'+esc(l.concept)+
    '</p><p><b>Observe:</b> '+esc(l.observeInPayFlow)+'</p><p><b>Experiment:</b> '+
    esc(l.experiment)+'</p><p><b>Challenge:</b> '+esc(l.challenge)+
    '</p><p>'+(l.keyTakeaways||[]).map(t=>'✦ '+esc(t)).join('<br>')+
    '</p></div><button onclick="academyView()">← Back to campaign map</button>';
}
async function missionAction(id,action){
  const d=await call('POST','/api/v1/missions/'+id+'/'+action,{});
  if(d.completed){celebrate(d.rank&&lastLevel!==null&&d.rank.level>lastLevel);explain('✨ Mission verified by backend state: <b>'+
    esc(id)+'</b> complete, +'+d.xpAwarded+' XP. Total '+d.totalXp+
    ' XP — '+esc(d.rank?d.rank.title:'')+'.');
  }else if(d.missing)explain('Not proved yet: '+esc(d.missing));
  academyView();
}
async function leaderboardView(){
  const h={headers:{Authorization:'Bearer '+apiKey}};
  const d=await fetch('/api/v1/leaderboard',h).then(r=>r.json());
  show(d);
  let html='<h3>🏆 Leaderboard</h3><table><tr><th>#</th><th>Player</th>'+
    '<th>XP</th><th>Level</th><th>Title</th><th>Missions</th></tr>';
  for(const e of d.leaderboard||[])
    html+='<tr><td>'+e.rank+'</td><td>'+esc(e.name)+'</td><td>'+e.totalXp+
      '</td><td>'+e.level+'</td><td>'+esc(e.title)+'</td><td>'+
      e.missionsCompleted+'</td></tr>';
  document.getElementById('academy').innerHTML=html+'</table>';
}
async function architectureView(){
  const h={headers:{Authorization:'Bearer '+apiKey}};
  const d=await fetch('/api/v1/architecture',h).then(r=>r.json());
  show(d);
  if(!d.nodes)return;
  const bad=['OUTAGE','OPEN','FAILING','UNBALANCED'];
  const warn=['HALF_OPEN','LAGGING','PENDING','RUNNING','PAUSED'];
  let html='<h3>🏗️ Architecture Studio — live runtime state</h3><div class="topo">';
  d.nodes.forEach((n,i)=>{
    const cls=bad.includes(n.status)?'bad':warn.includes(n.status)?'warnst':'good';
    if(i)html+='<span class="arrow" aria-hidden="true">→</span>';
    html+='<div class="node '+cls+'"><b>'+esc(n.label)+'</b>'+
      '<span class="st">'+esc(n.status)+'</span><div class="meta">'+
      esc(n.kind)+'</div></div>';
  });
  html+='</div><p>'+esc(d.scopeNote)+'</p>';
  document.getElementById('topology').innerHTML=html;
}

// -- Live Observatory: poll real state, render concepts as motion --------
let liveTimer=null, lastLevel=null, lastDuplicates=0;
function breakerIcon(st){return st==='OPEN'?'⛔':st==='HALF_OPEN'?'🟡':'🟢';}
async function liveTick(){
  if(!apiKey)return;
  const h={headers:{Authorization:'Bearer '+apiKey}};
  try{
    const [arch,payments,profile]=await Promise.all([
      fetch('/api/v1/architecture',h).then(r=>r.json()),
      fetch('/api/v1/payments',h).then(r=>r.json()),
      fetch('/api/v1/users/me/progress',h).then(r=>r.json())]);
    if(!arch.nodes)return;
    const nodes={}; arch.nodes.forEach(n=>nodes[n.id]=n);
    const list=payments.payments||[];
    const latest=list[list.length-1];
    const a=nodes['MOCK_PROVIDER_A'], b=nodes['MOCK_PROVIDER_B'];
    const aDead=a&&(a.status==='OUTAGE'||a.status==='OPEN');
    const rerouted=latest&&latest.fallbackUsed&&latest.status==='SUCCEEDED';
    const consumers=arch.consumers.consumers||[];
    const maxLag=Math.max(1,...consumers.map(c=>c.lag));
    const processed=consumers.reduce((n,c)=>n+c.processed,0);
    let html='<div class="scene">';
    html+='<div class="lane"><b>🧑 Merchant</b><div class="flowline"></div>'+
      (latest?'<span class="chip '+esc(latest.status)+'">'+esc(latest.status)+
        ' · '+(latest.amount/100)+' '+esc(latest.currency)+'</span>'+
        (latest.replayCount?'<div>↩ replayed '+latest.replayCount+
          '× — still one payment</div>':'')+
        (latest.status==='UNKNOWN'?'<div>🌫️ in limbo: provider may have '+
          'taken the money — resolve, never retry</div>':'')
        :'<div>No payments yet</div>')+'</div>';
    html+='<div class="lane"><b>⚙️ Orchestration</b>'+
      '<div class="flowline '+(aDead?'dead':'')+'"></div>'+
      '<div>'+Object.entries(arch.paymentsByStatus||{})
        .map(([k,v])=>esc(k)+': '+v).join(' · ')+'</div></div>';
    for(const p of [a,b]){
      if(!p)continue;
      const dead=p.status==='OUTAGE'||p.status==='OPEN';
      html+='<div class="lane"><b>'+esc(p.label)+'</b>'+
        '<div class="breaker">'+breakerIcon(p.circuitBreaker.state)+'</div>'+
        '<div>breaker '+esc(p.circuitBreaker.state)+' · failures '+
        p.circuitBreaker.failureCount+'/'+p.circuitBreaker.failureThreshold+
        '</div><div class="flowline '+(dead?'dead':rerouted&&p.id==='MOCK_PROVIDER_B'?'gold reroute':'')+
        '"></div><div>'+(dead?'⛔ traffic reroutes away':
          rerouted&&p.id==='MOCK_PROVIDER_B'?'✅ carrying rerouted traffic':
          'carrying traffic')+'</div></div>';
    }
    html+='<div class="lane"><b>⚖️ Ledger</b><div class="flowline gold"></div>'+
      '<div>'+esc(nodes['ledger'].status)+'</div>'+
      (arch.trialBalance||[]).map(t=>'<div>'+esc(t.currency)+' debits '+
        t.debitMinor+' = credits '+t.creditMinor+'</div>').join('')+'</div>';
    html+='<div class="lane"><b>📬 Outbox → Consumers</b>'+
      '<div class="flowline"></div><div>unpublished '+
      arch.consumers.unpublishedOutbox+' · processed '+processed+'</div>';
    for(const c of consumers){
      html+='<div>'+esc(c.consumer)+' lag '+c.lag+
        (c.deadLettered?' · <span style="color:var(--danger)">DLQ '+
          c.deadLettered+'</span>':'')+'</div>'+
        '<div class="lagbar"><div style="width:'+
        Math.round(100*c.lag/maxLag)+'%"></div></div>';
    }
    html+='<div class="absorbed">👯 duplicates absorbed safely: effects '+
      'stay exactly-once</div></div>';
    const cache=nodes['cache'];
    html+='<div class="lane"><b>🧊 Cache</b><div class="flowline '+
      (cache.status==='OUTAGE'?'dead':'')+'"></div><div>'+esc(cache.status)+
      (cache.status==='OUTAGE'?' — degraded to DB, payments continue':'')+
      '</div><div>hits '+cache.stats.hits+' · misses '+cache.stats.misses+
      '</div></div>';
    html+='</div>';
    document.getElementById('scene').innerHTML=html;
    document.getElementById('liveInfo').textContent=
      'live · '+new Date().toLocaleTimeString()+' · '+
      (profile.rank?profile.rank.title+' · '+profile.totalXp+' XP':'');
    if(profile.rank){
      if(lastLevel!==null&&profile.rank.level>lastLevel)celebrate(true);
      lastLevel=profile.rank.level;
    }
  }catch(e){/* transient poll failure: next tick retries */}
}
function celebrate(levelUp){
  const host=document.getElementById('observatory');
  if(window.matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  const burst=document.createElement('div');burst.className='burst';
  for(let i=0;i<26;i++){
    const star=document.createElement('span');
    star.textContent=['✨','⭐','🌟','💫'][i%4];
    star.style.setProperty('--dx',(Math.random()*560-280)+'px');
    star.style.setProperty('--dy',(Math.random()*-260-30)+'px');
    burst.appendChild(star);
  }
  host.appendChild(burst);
  if(levelUp)host.classList.add('levelup');
  setTimeout(()=>{burst.remove();host.classList.remove('levelup');},1500);
}
function toggleLive(){
  const btn=document.getElementById('liveBtn');
  if(liveTimer){clearInterval(liveTimer);liveTimer=null;
    btn.textContent='▶ Resume live view';}
  else{liveTick();liveTimer=setInterval(liveTick,1500);
    btn.textContent='⏸ Pause live view';}
}
liveTimer=setInterval(liveTick,1500);
async function resetFaults(){ await call('POST','/api/v1/chaos/reset',{}); }
async function refresh(){
  const [providers,payments,missions,ledgerBalance] = await Promise.all([
    fetch('/api/v1/providers',{headers:{Authorization:'Bearer '+apiKey}}).then(r=>r.json()),
    fetch('/api/v1/payments',{headers:{Authorization:'Bearer '+apiKey}}).then(r=>r.json()),
    fetch('/api/v1/missions/progress',{headers:{Authorization:'Bearer '+apiKey}}).then(r=>r.json()),
    fetch('/api/v1/ledger/balance',{headers:{Authorization:'Bearer '+apiKey}}).then(r=>r.json())]);
  show({providers,payments,missions,ledgerBalance});
}

let lastReport=null, lastRunId='';
function reconSay(html){ document.getElementById('reconExplain').innerHTML=
  '<b>Reconciliation debrief:</b> '+html; }
async function reconReport(){
  const d=document.getElementById('reconDiscrepancy').value;
  const path='/api/v1/reconciliation/provider-report?provider=MOCK_PROVIDER_A'
    +(d?('&discrepancies='+d):'');
  const r=await fetch(path,{headers:{Authorization:'Bearer '+apiKey}});
  lastReport=await r.json(); show({status:r.status,...lastReport});
  reconSay('Provider report generated: '+lastReport.count+' row(s)'
    +(lastReport.discrepanciesInjected.length
      ? ', corrupted with: '+lastReport.discrepanciesInjected.join(', ')
      : ', clean')
    +'. Now import it and run reconciliation — watch which truth wins.');
}
async function reconImportRun(){
  if(!lastReport) return reconSay('Generate a provider report first.');
  const imp=await call('POST','/api/v1/reconciliation/imports',
    {provider:'MOCK_PROVIDER_A', rows:lastReport.rows, source:'generated'});
  if(!imp.id) return;
  const run=await call('POST','/api/v1/reconciliation/runs',{importId:imp.id});
  if(!run.id) return;
  lastRunId=run.id;
  const sm=run.summary;
  reconSay(sm.discrepancyCount===0
    ? '✨ Perfect agreement: '+sm.matched+'/'+sm.totalRows+
      ' rows matched internal payments and ledger. Two truths, one story.'
    : '🔎 '+sm.matched+' matched, <b>'+sm.discrepancyCount+
      ' discrepanc(ies)</b> '+JSON.stringify(sm.byType)+'. '+
      (sm.proposedResolutions
        ? sm.proposedResolutions+' UNKNOWN resolution(s) proposed from '+
          'provider evidence — review, then Apply. Nothing was auto-resolved.'
        : 'Mismatches are evidence to investigate, not auto-fix.'));
}
async function reconApply(){
  if(!lastRunId) return reconSay('Run reconciliation first.');
  const d=await call('POST',
    '/api/v1/reconciliation/runs/'+lastRunId+'/apply-resolutions',{});
  if(d.appliedCount!==undefined) reconSay(d.appliedCount
    ? '⚖️ Applied '+d.appliedCount+' resolution(s) exactly once — '+
      'UNKNOWN payments settled through the normal path, ledger posted. '+
      'Applying again changes nothing.'
    : 'Nothing to apply: proposals already applied or none proposed. '+
      'Exactly-once holds.');
}
async function settle(){
  const d=await call('POST','/api/v1/settlements',
    {amountMinor:+document.getElementById('settleAmount').value,
     currency:document.getElementById('settleCurrency').value},
    {'Idempotency-Key':crypto.randomUUID()});
  if(d.id) reconSay('💸 Settled '+d.amountMinor+' '+d.currency+
    ' (minor units). Payable after: '+d.payableBalanceAfterMinor+
    '. Debit merchant payable, credit settlement clearing — trial '+
    'balance still balanced.');
}
async function settlementsView(){ await call('GET','/api/v1/settlements'); }
function mentorSay(text){
  const el=document.getElementById('mentorOut');
  const reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if(reduced){ el.textContent='Mentor: '+text; return; }
  el.textContent='Mentor: '; let i=0;
  const timer=setInterval(()=>{ i+=3;
    el.textContent='Mentor: '+text.slice(0,i);
    if(i>=text.length) clearInterval(timer); },12);
}
async function mentorAsk(){
  const q=document.getElementById('mentorQuestion').value;
  const d=await call('POST','/api/v1/copilot/ask',{question:q});
  if(d.answer) mentorSay(d.answer);
}
async function mentorAnalyze(){
  const d=await call('POST','/api/v1/copilot/analyze-incident',{});
  if(d.answer) mentorSay(d.answer+' '+(d.findings||[])
    .map(f=>'['+f.severity+'] '+f.evidence+' → '+f.nextStep).join(' '));
}
async function mentorHint(){
  const d=await call('POST','/api/v1/copilot/hint',
    {missionId:document.getElementById('mentorMission').value,
     mode:document.getElementById('mentorMode').value});
  if(d.answer) mentorSay(d.answer);
}
// ---------- Release 7 simulators panel ----------
let simSessionVersion = 0, simPlayTimer = null;
function simLine(el, text){ const d=document.createElement('div');
  d.textContent=text; el.appendChild(d); }
function renderReplication(state, note){
  const el=document.getElementById('simRepView'); el.textContent='';
  simLine(el,'⏱ tick '+state.tick+' · primary v'+state.primary.version+
    ' = '+(state.primary.value??'(empty)'));
  state.replicas.forEach(r=>simLine(el,
    (r.behindBy>0?'🚣 ':'⛵ ')+r.id+': v'+r.appliedVersion+' = '+
    (r.value??'(empty)')+' · lag '+r.lagTicks+' ticks · behind by '+
    r.behindBy+(r.partitioned?' · PARTITIONED':'')+
    ' · pending '+r.pendingDeliveries));
  simLine(el,'stale reads '+state.stats.staleReads+' · fresh '+
    state.stats.freshReads+' · read-your-writes saves '+
    state.stats.readYourWritesSaves);
  if(note) simLine(el,'💡 '+note);
}
async function simRepConfigure(){
  const d=await call('POST','/api/v1/simulators/replication/configure',
    {replicas:+document.getElementById('simReplicas').value,
     lagTicks:+document.getElementById('simLag').value,seed:42});
  if(d.replicas) renderReplication(d,'Boats launched. Write, then read eventual before ticking.');
}
async function simRepWrite(){
  const d=await call('POST','/api/v1/simulators/replication/write',
    {value:document.getElementById('simRepValue').value});
  if(d.state){ simSessionVersion=d.version;
    renderReplication(d.state,d.note); }
}
async function simRepRead(consistency){
  const d=await call('POST','/api/v1/simulators/replication/read',
    {consistency:consistency,replicaIndex:0,
     sessionVersion:simSessionVersion});
  if(d.state) renderReplication(d.state,
    consistency+' → v'+d.version+' from '+d.servedBy+
    (d.stale?' (STALE)':'')+'. '+d.note);
}
async function simRepTick(){
  const d=await call('POST','/api/v1/simulators/replication/tick',
    {ticks:1});
  if(d.replicas) renderReplication(d,'Replication flowed one tick.');
}
function renderConsensus(state, note){
  const el=document.getElementById('simConView'); el.textContent='';
  simLine(el,'⏱ tick '+state.tick+' · mode '+state.mode+' · quorum '+
    state.quorum+'/'+state.nodes.length+' · leaders '+
    (state.leaders.join(', ')||'none yet')+
    (state.partitioned?' · 🌊 PARTITIONED':'')+
    (state.splitBrain?' · ⚠️ SPLIT-BRAIN (AP divergence)':''));
  state.nodes.forEach(n=>simLine(el,
    (n.role==='leader'?'🗼':n.alive?'🏠':'💀')+' '+n.id+': '+n.role+
    ' · term '+n.term+' · log '+n.logLength+' ['+n.log.join(', ')+']'+
    (n.group!==null&&n.group!==undefined?' · side '+n.group:'')+
    (n.alive?'':' · DOWN')));
  simLine(el,'elections '+state.stats.elections+' · committed '+
    state.stats.writesCommitted+' · CP refusals '+
    state.stats.writesRejectedNoQuorum+' · divergent '+
    state.stats.divergentWrites+' · heal conflicts '+
    state.stats.conflictsOnHeal);
  (state.events||[]).slice(-3).forEach(e=>
    simLine(el,'· t'+e.tick+' '+e.detail));
  if(note) simLine(el,'💡 '+note);
}
async function simConConfigure(){
  const d=await call('POST','/api/v1/simulators/consensus/configure',
    {nodes:+document.getElementById('simNodes').value,seed:42,
     mode:document.getElementById('simMode').value});
  if(d.nodes) renderConsensus(d,'Council seated. Tick to run an election.');
}
async function simConTick(ticks){
  const d=await call('POST','/api/v1/simulators/consensus/tick',
    {ticks:ticks});
  if(d.nodes) renderConsensus(d);
}
function simConPlay(){
  const btn=document.getElementById('simPlayBtn');
  if(simPlayTimer){ clearInterval(simPlayTimer); simPlayTimer=null;
    btn.textContent='▶ Play'; return; }
  btn.textContent='⏸ Pause';
  simPlayTimer=setInterval(()=>{ if(document.hidden) return;
    simConTick(1); },700);
}
async function simConWrite(){
  const d=await call('POST','/api/v1/simulators/consensus/write',
    {value:document.getElementById('simConValue').value});
  if(d.state) renderConsensus(d.state,
    'Write committed='+d.committed+
    (d.divergent?' divergent=true':'')+'. '+d.note);
}
async function simConPartition(){
  const cur=await call('GET','/api/v1/simulators/consensus');
  if(!cur.nodes) return;
  const leader=cur.leaders[0];
  const ids=cur.nodes.map(n=>n.id);
  const minority=leader?[leader,...ids.filter(id=>id!==leader).slice(0,1)]
    :ids.slice(0,2);
  const majority=ids.filter(id=>!minority.includes(id));
  const d=await call('POST','/api/v1/simulators/consensus/partition',
    {groups:[minority,majority]});
  if(d.nodes) renderConsensus(d,'Bridge down: '+minority.join(',')+
    ' | '+majority.join(',')+'. Tick, then try writing — watch the '+
    'minority side.');
}
async function simConHeal(){
  const d=await call('POST','/api/v1/simulators/consensus/partition',
    {heal:true});
  if(d.nodes) renderConsensus(d,'Healed. Divergent entries lose to '+
    'the higher-term log — conflicts counted above.');
}
async function simReset(){
  const d=await call('POST','/api/v1/simulators/reset',{});
  if(d.consensus){ renderConsensus(d.consensus,d.note);
    renderReplication(d.replication); }
}
%%WORLD_JS%%
%%WORLD3D_JS%%
%%WORLD3D_VISION_JS%%
</script></body></html>
"""

HTML = (HTML.replace("%%WORLD_CSS%%", WORLD_CSS)
            .replace("%%WORLD3D_CSS%%", WORLD3D_CSS)
            .replace("%%WORLD_HTML%%", WORLD_HTML)
            .replace("%%WORLD3D_HTML%%", WORLD3D_HTML)
            .replace("%%WORLD_JS%%", WORLD_JS)
            .replace("%%WORLD3D_JS%%", WORLD3D_JS)
            .replace("%%WORLD3D_VISION_JS%%", WORLD3D_VISION_JS))
