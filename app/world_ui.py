"""Free-Roam World UI: inline CSS/HTML/JS injected into the dashboard.

Canvas 2D third-person follow camera. Raja Raja Chozhan free-roams a
Van Gogh Starry Night world: inner mandapam -> courtyard -> gopuram
gate -> temple vista plaza -> beach. Encounters run the real APIs;
quests add story, tasks, understanding checks and heart stakes;
F / "?" opens the glossary; GTA-style minimap; WebAudio generated
ambience (no files); ambient animals incl. snakes; diya lamps heal.
No external assets. API key stays in memory only, shown masked.
"""

WORLD_CSS = r"""
 /* -- Free-Roam World -- */
 #worldStage{position:relative;height:min(74vh,660px);min-height:420px;
  border-radius:14px;overflow:hidden;border:1px solid var(--glass-border);
  background:#0a0f33;box-shadow:inset 0 0 80px rgba(2,4,20,.7)}
 #worldCanvas{position:absolute;inset:0;width:100%;height:100%;display:block;
  outline:none;touch-action:none}
 #worldCanvas:focus-visible{outline:3px solid var(--star-bright);
  outline-offset:-3px}
 #minimap{position:absolute;top:10px;right:10px;width:158px;height:158px;
  border-radius:50%;border:2px solid rgba(246,196,83,.65);
  background:rgba(7,11,36,.78);cursor:pointer;z-index:6}
 #worldHud{position:absolute;top:10px;left:10px;z-index:6;max-width:min(340px,62vw);
  background:rgba(7,11,36,.72);border:1px solid var(--glass-border);
  border-radius:12px;padding:.5rem .75rem;font-size:.86rem;pointer-events:none}
 #worldHud .hearts{font-size:1.05rem;letter-spacing:.12em}
 #worldHud .xpbar{margin:.3rem 0}
 #questTracker{color:var(--star-bright);font-weight:700}
 #objectiveLine{color:var(--ink-soft)}
 #zoneToast{position:absolute;top:14px;left:50%;transform:translateX(-50%);
  z-index:7;background:rgba(7,11,36,.82);border:1px solid var(--star);
  color:var(--moon);font-family:var(--font-display);font-size:1.15rem;
  padding:.45rem 1.2rem;border-radius:999px;opacity:0;transition:opacity .5s;
  pointer-events:none;white-space:nowrap;max-width:92%}
 #zoneToast.show{opacity:1}
 #interactPrompt{position:absolute;bottom:16px;left:50%;
  transform:translateX(-50%);z-index:7;background:rgba(7,11,36,.88);
  border:1px solid var(--star);border-radius:999px;padding:.45rem 1.1rem;
  font-weight:800;display:none;white-space:nowrap;max-width:94%}
 #glossaryBtn{position:absolute;right:14px;bottom:76px;z-index:8;width:52px;
  height:52px;border-radius:50%;font-size:1.5rem;padding:0}
 #soundBtn{position:absolute;right:14px;top:136px;z-index:8;width:44px;
  height:44px;border-radius:50%;font-size:1.15rem;padding:0}
 #worldPanel{position:absolute;left:50%;bottom:12px;transform:translateX(-50%);
  z-index:9;width:min(680px,94%);max-height:72%;overflow:auto;
  background:rgba(10,14,48,.94);border:1px solid var(--star);
  border-radius:16px;padding:1rem 1.2rem;display:none;
  box-shadow:var(--shadow)}
 #worldPanel h3{margin:.1rem 0 .5rem;font-family:var(--font-display);
  color:var(--star-bright);font-size:1.2rem}
 #worldPanel .speaker{color:var(--star);font-weight:800}
 #worldPanel .result{background:rgba(3,5,22,.8);border:1px solid rgba(91,127,255,.4);
  border-radius:10px;padding:.6rem .8rem;margin:.6rem 0;white-space:pre-wrap;
  font-size:.9rem}
 #worldPanel .wrong{border-color:var(--danger);color:#fecdd3}
 #worldPanel button:disabled{opacity:.5;cursor:wait}
 .gloss-link{background:none;border:0;box-shadow:none;color:var(--star-bright);
  text-decoration:underline dotted;padding:0;margin:0;font:inherit;
  font-weight:700;cursor:pointer}
 #glossaryPopup{position:absolute;inset:4% 4%;z-index:11;display:none;
  background:rgba(8,11,40,.97);border:1px solid var(--star);
  border-radius:16px;padding:1rem 1.2rem;overflow:auto}
 #glossaryPopup h3{font-family:var(--font-display);color:var(--star-bright);
  margin:.1rem 0 .6rem}
 #glossarySearch{width:min(420px,90%)}
 #glossaryList{display:flex;flex-wrap:wrap;gap:.3rem;margin:.6rem 0;
  max-height:104px;overflow:auto;padding-right:.3rem}
 #glossaryList button{background:rgba(39,52,139,.8);color:var(--ink);
  box-shadow:none;font-size:.8rem;padding:.3rem .7rem}
 #glossaryDetail .layer{margin:.55rem 0}


 .tamil-line{font-size:1.14rem;color:var(--moon);font-weight:700;margin:.35rem 0 .1rem}
 .tamil-en{color:var(--ink-soft);font-style:italic;margin-bottom:.5rem}
 .manuscript{background:linear-gradient(160deg,rgba(58,42,18,.55),rgba(10,14,48,.6));
  border:1px solid rgba(246,196,83,.45);border-radius:14px;padding:1rem 1.1rem;
  animation:glossIn .35s ease}
 @keyframes glossIn{from{opacity:0;transform:translateY(8px)}to{opacity:1}}
 @media (prefers-reduced-motion:reduce){.manuscript{animation:none}
  .flip-inner{transition:none}}
 .stamp{color:var(--ok);border:2px solid var(--ok);border-radius:8px;
  padding:.05rem .5rem;font-size:.8rem;transform:rotate(-3deg);display:inline-block}
 .mentor-bubble{background:rgba(39,52,139,.55);border-radius:14px;
  padding:.6rem .9rem;margin:.5rem 0}
 .gloss-tabs{display:flex;flex-wrap:wrap;gap:.35rem;margin:.6rem 0}
 .gloss-tabs button{background:rgba(39,52,139,.8);color:var(--ink);
  box-shadow:none;padding:.35rem .8rem}
 .gloss-tabs button.on{background:var(--star);color:#141a4d;font-weight:800}
 .layer.trap{border-left:3px solid var(--danger);padding-left:.7rem}
 .quiz-opt{display:block;width:100%;text-align:left;margin:.35rem 0}
 .widget-out{background:rgba(3,5,22,.8);border:1px solid rgba(91,127,255,.4);
  border-radius:10px;padding:.6rem .8rem;margin:.6rem 0}
 .related{margin-top:.7rem;font-size:.88rem}
 .chip{background:rgba(39,52,139,.8);color:var(--star-bright);
  box-shadow:none;padding:.25rem .65rem;font-size:.82rem}
 .flipcard{perspective:700px;cursor:pointer;max-width:420px}
 .flip-inner{transition:transform .55s;transform-style:preserve-3d;position:relative;min-height:130px}
 .flipcard.flipped .flip-inner{transform:rotateY(180deg)}
 .flip-face{position:absolute;inset:0;backface-visibility:hidden;
  background:rgba(39,52,139,.65);border:1px solid var(--star);
  border-radius:14px;padding:1rem;display:flex;flex-direction:column;
  align-items:center;justify-content:center;text-align:center}
 .flip-back{transform:rotateY(180deg)}
 #glossProgress{color:var(--star-bright);font-weight:700;margin:.4rem 0}

 #glossaryDetail b{color:var(--star-bright)}
 #worldOnboard{position:absolute;inset:0;z-index:10;display:none;
  align-items:center;justify-content:center;background:rgba(5,7,28,.55)}
 #worldOnboard .card{background:rgba(10,14,48,.95);border:1px solid var(--star);
  border-radius:16px;padding:1.2rem 1.4rem;width:min(520px,92%);
  text-align:center}
 #joystick{position:absolute;left:16px;bottom:16px;z-index:8;width:112px;
  height:112px;border-radius:50%;border:2px solid rgba(246,196,83,.55);
  background:rgba(7,11,36,.45);display:none;touch-action:none}
 #joyKnob{position:absolute;left:50%;top:50%;width:48px;height:48px;
  border-radius:50%;background:rgba(246,196,83,.8);
  transform:translate(-50%,-50%)}
 #touchInteract{position:absolute;right:16px;bottom:16px;z-index:8;width:64px;
  height:64px;border-radius:50%;font-size:1.3rem;padding:0;display:none}
 @media (pointer:coarse){#joystick,#touchInteract{display:block}
  #minimap{width:128px;height:88px}#soundBtn{top:106px}}
 @media (max-width:640px){#worldHud{font-size:.76rem}
  #zoneToast{font-size:.95rem}}
"""

WORLD_HTML = r"""
<section id="worldSection"><h2>🎮 The Free-Roam World — Periya Koil under a Starry Night</h2>
 <p>You are <b>Raja Raja Chozhan</b>, free-roaming his own temple city in a
 Van Gogh night: inner mandapam → courtyard &amp; tank → out through the
 gopuram to see Periya Koil → the beach beyond. Distributed-systems
 incidents live here as <b>quests and encounters</b> — every mission, every
 chaos scenario, every concept, learned by doing it in the real system.
 Wrong answers cost hearts ❤️; diya lamps heal. Press <b>F</b> (or the
 floating <b>?</b>) whenever jargon appears: ELI5 + example + analogy,
 <b>Esc</b> closes.</p>
 <button id="enterWorldBtn" onclick="enterWorld()">🎮 Enter the World</button>
 <span class="meta">WASD / arrows move · drag to orbit camera · wheel zoom · Shift run · E interact · F glossary ·
 M mute · C photo mode · touch joystick + drag look on mobile</span>
 <div id="worldStage">
  <canvas id="worldCanvas" tabindex="0"
   aria-label="Free-roam game world: Raja Raja Chozhan exploring Periya Koil"></canvas>
%%WORLD3D_HTML%%
  <canvas id="minimap" width="316" height="316" title="Minimap — gold: available quest, green: completed, grey: locked, purple: mentor. Click a marker for its objective (no teleport)."></canvas>
  <div id="worldHud">
   <div class="hearts" id="heartsHud" aria-label="Health">❤️❤️❤️❤️❤️</div>
   <div id="profileHud">Register to begin your reign</div>
   <div class="xpbar"><div id="worldXpFill" style="width:0%"></div></div>
   <div id="objectiveLine">Objective: enter the world</div>
   <div id="questTracker"></div>
  </div>
  <div id="zoneToast" role="status"></div>
  <div id="interactPrompt"></div>
  <button id="soundBtn" title="Toggle sound (M)" aria-label="Toggle sound">🔊</button>
  <button id="glossaryBtn" title="Glossary — explain any jargon (F)"
   aria-label="Open glossary">?</button>
  <div id="worldPanel" role="dialog" aria-live="polite"></div>
  <div id="glossaryPopup" role="dialog" aria-label="Glossary">
   <h3>❓ Jargon, explained — ELI5 · PayFlow example · temple analogy</h3>
   <input id="glossarySearch" placeholder="Search a term: idempotency, DLQ, CAP…"
    aria-label="Search glossary">
   <button onclick="closeGlossary()">✕ Close (Esc)</button>
   <div id="glossProgress"></div><div id="glossaryList"></div>
   <div id="glossaryDetail"><p>Pick a term. Nothing in this game is
   allowed to stay unexplained.</p></div>
  </div>
  <div id="worldOnboard"><div class="card">
   <h3 style="font-family:var(--font-display);color:var(--star-bright)">
    👑 Welcome, Raja Raja Chozhan</h3>
   <p>Register as a merchant to begin. Your API key is shown
   <b>masked only</b> and kept in memory — never stored in the browser.</p>
   <input id="worldName" value="Demo Merchant" aria-label="Merchant name">
   <button onclick="worldRegister()">Register &amp; enter</button>
   <p>Returning? Paste your API key:</p>
   <input id="worldKey" type="password" size="30" aria-label="API key"
    placeholder="pf_live_…">
   <button onclick="worldUseKey()">Use key</button>
   <div id="onboardError" style="color:var(--danger)"></div>
  </div></div>
  <div id="joystick"><div id="joyKnob"></div></div>
  <button id="touchInteract" aria-label="Interact">E</button>
 </div>
 <p class="meta">Minimap (top-right): gold = available quest, green =
 completed, grey = locked, purple = Night Mentor. Click a marker to see
 its objective — no teleport; walk like a king. Snakes in the grass are
 harmless; they hiss and flee. 🐍</p>
</section>
"""

WORLD_JS = r"""
// ================= Free-Roam World engine =================
const W = {
  data:null, glossary:[], active:false, busy:false,
  player:{x:420,y:820,dir:'down',frame:0,moving:false,run:false},
  cam:{x:0,y:0}, keys:{}, joy:{x:0,y:0,id:null},
  hearts:5, maxHearts:5, quest:null, panelEnc:null, nearEnc:null,
  zone:null, visited:new Set(), payable:null, lastHealToast:0,
  mode:'3d', nearLore:null,
  reduced:window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  muted:localStorage.getItem('payflow-muted')==='1',
  audio:null, stepTimer:0, healTimer:0, fainting:false,
};
const WORLD_W=2800, WORLD_H=1400;
const wCanvas=document.getElementById('worldCanvas');
const wCtx=wCanvas.getContext('2d');
const mmCanvas=document.getElementById('minimap');
const mmCtx=mmCanvas.getContext('2d');
const COLLIDERS=[
  // mandapam walls (door gap east y 640-760)
  {x:80,y:250,w:680,h:26},{x:80,y:1024,w:680,h:26},{x:80,y:250,w:26,h:800},
  {x:734,y:250,w:26,h:390},{x:734,y:760,w:26,h:290},
  {x:330,y:300,w:180,h:90}, // sanctum
  // courtyard precinct walls (gate gap east y 640-760)
  {x:760,y:150,w:740,h:24},{x:760,y:1176,w:740,h:24},
  {x:1476,y:150,w:24,h:490},{x:1476,y:760,w:24,h:440},
  {x:1080,y:430,w:260,h:170}, // temple tank water
  {x:940,y:760,w:90,h:60},    // Nandi plinth
  // plaza vista backdrop + beach water
  {x:1500,y:150,w:550,h:300},
  {x:2450,y:150,w:350,h:1100},
  {x:2310,y:240,w:70,h:180},  // lighthouse base
];
const PILLARS=[];
for(const px of [200,320,560,660]) for(const py of [470,620,770,920])
  PILLARS.push({x:px,y:py});
const TREES=[[830,300],[900,1150],[1380,1150],[1560,1050],[1980,300],
  [1980,1080],[2120,350],[2120,1100],[700,1150],[300,1150]];
function wEl(id){return document.getElementById(id);}
async function wapi(method,path,body,extra){
  const r=await fetch(path,{method,headers:{'Content-Type':'application/json',
    ...(apiKey?{Authorization:'Bearer '+apiKey}:{}),...(extra||{})},
    body:body!==undefined?JSON.stringify(body):undefined});
  let data={}; try{data=await r.json();}catch(e){}
  return {status:r.status,data};
}
function wErr(data){return (data&&data.error&&data.error.message)||
  'Request failed — check the dashboard state section and retry.';}
function toast(text,ms){
  const t=wEl('zoneToast'); t.textContent=text; t.classList.add('show');
  clearTimeout(t._timer);
  t._timer=setTimeout(()=>t.classList.remove('show'),ms||3200);
}
// ---------- generated audio (WebAudio, no files) ----------
function audioInit(){
  if(W.audio||W.muted&&false) return;
  try{
    const ctx=new (window.AudioContext||window.webkitAudioContext)();
    const master=ctx.createGain(); master.gain.value=W.muted?0:0.5;
    master.connect(ctx.destination);
    const noiseBuf=ctx.createBuffer(1,ctx.sampleRate*2,ctx.sampleRate);
    const ch=noiseBuf.getChannelData(0);
    for(let i=0;i<ch.length;i++)ch[i]=Math.random()*2-1;
    function noiseLoop(type,freq,gainVal){
      const src=ctx.createBufferSource(); src.buffer=noiseBuf; src.loop=true;
      const f=ctx.createBiquadFilter(); f.type=type; f.frequency.value=freq;
      const g=ctx.createGain(); g.gain.value=gainVal;
      src.connect(f); f.connect(g); g.connect(master); src.start();
      return g;
    }
    W.audio={ctx,master,noiseBuf,
      wind:noiseLoop('bandpass',400,0.012),
      waves:noiseLoop('lowpass',600,0.0)};
    cricketLoop(); owlLoop();
  }catch(e){/* audio is ambience only */}
}
function tone(freq,dur,type,gainVal,when,slideTo){
  if(!W.audio)return;
  const {ctx,master}=W.audio, t=ctx.currentTime+(when||0);
  const o=ctx.createOscillator(), g=ctx.createGain();
  o.type=type||'sine'; o.frequency.setValueAtTime(freq,t);
  if(slideTo)o.frequency.exponentialRampToValueAtTime(slideTo,t+dur);
  g.gain.setValueAtTime(gainVal||0.08,t);
  g.gain.exponentialRampToValueAtTime(0.0001,t+dur);
  o.connect(g); g.connect(master); o.start(t); o.stop(t+dur+0.05);
}
function noiseBurst(dur,freq,gainVal,type){
  if(!W.audio)return;
  const {ctx,master,noiseBuf}=W.audio;
  const src=ctx.createBufferSource(); src.buffer=noiseBuf;
  const f=ctx.createBiquadFilter(); f.type=type||'highpass';
  f.frequency.value=freq;
  const g=ctx.createGain();
  g.gain.setValueAtTime(gainVal,ctx.currentTime);
  g.gain.exponentialRampToValueAtTime(0.0001,ctx.currentTime+dur);
  src.connect(f); f.connect(g); g.connect(master);
  src.start(); src.stop(ctx.currentTime+dur+0.05);
}
function cricketLoop(){
  if(!W.audio)return;
  if(!document.hidden&&W.zone!=='beach')
    for(let i=0;i<3;i++)tone(4200+Math.random()*600,0.05,'sine',0.012,i*0.09);
  setTimeout(cricketLoop,900+Math.random()*1600);
}
function owlLoop(){
  if(!W.audio)return;
  if(!document.hidden){tone(340,0.28,'sine',0.05,0,300);
    tone(320,0.4,'sine',0.045,0.42,280);}
  setTimeout(owlLoop,14000+Math.random()*20000);
}
const sfx={
  blip(){tone(660,0.12,'triangle',0.07);tone(880,0.14,'triangle',0.05,0.07);},
  chime(){[523,659,784,1046].forEach((f,i)=>tone(f,0.7,'sine',0.09,i*0.12));
    tone(1568,1.1,'sine',0.05,0.5);},
  bell(){tone(392,1.6,'sine',0.11);tone(784,1.2,'sine',0.05);
    tone(1175,0.8,'sine',0.03);},
  thud(){tone(90,0.35,'sine',0.16,0,45);noiseBurst(0.15,300,0.05,'lowpass');},
  hiss(){noiseBurst(0.5,5000,0.05);},
  step(){noiseBurst(0.06,500,0.018,'lowpass');},
  heal(){tone(880,0.4,'sine',0.05,0,1320);},
};
function setMuted(m){
  W.muted=m; localStorage.setItem('payflow-muted',m?'1':'0');
  wEl('soundBtn').textContent=m?'🔇':'🔊';
  if(W.audio)W.audio.master.gain.value=m?0:0.5;
}
wEl('soundBtn').addEventListener('click',()=>{audioInit();setMuted(!W.muted);});
setMuted(W.muted);
document.addEventListener('visibilitychange',()=>{
  if(!W.audio)return;
  if(document.hidden)W.audio.ctx.suspend(); else W.audio.ctx.resume();
});
// ---------- onboarding / data ----------
function enterWorld(){
  W.active=true; audioInit();
  const stage=wEl('worldStage');
  stage.scrollIntoView({behavior:W.reduced?'auto':'smooth',block:'center'});
  if(stage.requestFullscreen)stage.requestFullscreen().catch(()=>{});
  wCanvas.focus();
  if(window.setWorldMode)setWorldMode(W.mode||'3d');
  if(!apiKey)wEl('worldOnboard').style.display='flex';
  else loadWorld();
}
async function worldRegister(){
  audioInit();
  const name=wEl('worldName').value.trim()||'Demo Merchant';
  try{
    const {status,data}=await wapi('POST','/api/v1/merchants',{name});
    if(status!==201||!data.apiKey)throw new Error(wErr(data));
    apiKey=data.apiKey;  // memory only; shown masked, never persisted
    wEl('merchantInfo').textContent='Merchant '+data.id+
      ' · key pf_live_…'+apiKey.slice(-4)+' (masked)';
    wEl('worldOnboard').style.display='none';
    toast('👑 Welcome, '+name+'. Objective: light the First Light.');
    sfx.bell(); await loadWorld();
  }catch(e){wEl('onboardError').textContent='Registration failed: '+e.message;}
}
async function worldUseKey(){
  const key=wEl('worldKey').value.trim();
  if(!key)return;
  apiKey=key;
  const ok=await loadWorld();
  if(ok){wEl('worldOnboard').style.display='none';
    wEl('worldKey').value=''; toast('👑 Welcome back, Majesty.');}
  else{apiKey='';wEl('onboardError').textContent=
    'That key was rejected (401). Check it and retry.';}
}
async function loadWorld(){
  if(!apiKey)return false;
  try{
    const [{status,data},gloss,balance]=await Promise.all([
      wapi('GET','/api/v1/world'),wapi('GET','/api/v1/glossary'),
      wapi('GET','/api/v1/ledger/balance')]);
    if(status!==200)return false;
    W.data=data;
    if(gloss.data.terms)W.glossary=gloss.data.terms;
    W.payable=(balance.data.balances||[])
      .map(b=>b.payableMinor+' '+b.currency).join(' · ')||'0';
    updateHud(); return true;
  }catch(e){return false;}
}
setInterval(()=>{if(apiKey&&!document.hidden)loadWorld();},6000);
function updateHud(){
  wEl('heartsHud').textContent='❤️'.repeat(W.hearts)+
    '🖤'.repeat(Math.max(0,W.maxHearts-W.hearts));
  if(!W.data)return;
  const p=W.data.profile;
  wEl('profileHud').textContent='👑 '+p.name+' · Lv '+p.rank.level+' '+
    p.rank.title+' · '+p.totalXp+' XP · 💰 payable '+(W.payable||'0');
  const next=p.rank.xpForNextLevel;
  wEl('worldXpFill').style.width=(next===null?100:
    Math.round(100*p.rank.xpIntoLevel/(p.rank.xpIntoLevel+next)))+'%';
  wEl('objectiveLine').textContent=W.data.objective?
    '🎯 Next: '+W.data.objective.title+' — '+W.data.objective.objective:
    '🎯 Constellation complete — every mission proved. ✨';
  wEl('questTracker').textContent=W.quest?
    '📜 Quest step '+(W.quest.step+1)+'/'+W.quest.steps.length+': '+
    stepLabel(W.quest.steps[W.quest.step]):'';
}
function stepLabel(step){
  if(!step)return '';
  return step.type==='dialogue'?'listen to the story':
    step.type==='action'?step.label:
    step.type==='check'?'understanding check (wrong = −1 ❤️)':
    'submit proof to the backend';
}
function hurt(n,why){
  W.hearts=Math.max(0,W.hearts-n); sfx.thud(); updateHud();
  if(W.hearts<=0&&!W.fainting)faint(why);
}
function heal(n){
  const before=W.hearts;
  W.hearts=Math.min(W.maxHearts,W.hearts+n);
  if(W.hearts>before){sfx.heal();updateHud();}
}
function nearestLamp(){
  const lamps=(W.data&&W.data.lamps)||[{x:420,y:820,name:'Hall Lamp'}];
  return lamps.reduce((best,l)=>{
    const d=(l.x-W.player.x)**2+(l.y-W.player.y)**2;
    return !best||d<best.d?{...l,d}:best;},null);
}
function faint(why){
  W.fainting=true;
  if(W.data&&W.data.tamilLines)speakTamil(W.data.tamilLines.chozhanFaint[0],'chozhan','chozhan-faint');
  toast('🌙 Chozhan faints ('+(why||'too many wrong turns')+
    ')… the lamps carry him home. No XP lost — proof is server-side.',4200);
  setTimeout(()=>{
    const lamp=nearestLamp();
    W.player.x=lamp.x; W.player.y=lamp.y+46;
    W.hearts=W.maxHearts; W.fainting=false;
    if(W.quest){W.quest.step=0;W.quest.wrong++;
      toast('🪔 You wake at the '+lamp.name+', healed. Quest step reset; '+
        'star rating dented, XP untouched.');}
    updateHud(); if(W.quest)renderQuestStep();
  },1400);
}
// ---------- input ----------
function typingTarget(e){
  const t=e.target;
  return t&&(t.tagName==='INPUT'||t.tagName==='TEXTAREA'||
    t.tagName==='SELECT'||t.isContentEditable);
}
document.addEventListener('keydown',e=>{
  if(typingTarget(e)){
    if(e.key==='Escape'){
      if(wEl('glossaryPopup').style.display==='block')closeGlossary();
      else e.target.blur();
    }
    return;
  }
  const k=e.key.toLowerCase();
  if(k==='f'){e.preventDefault();audioInit();toggleGlossary();return;}
  if(k==='m'){audioInit();setMuted(!W.muted);return;}
  if(e.key==='Escape'){  // priority: glossary > panel > onboard
    if(wEl('glossaryPopup').style.display==='block')closeGlossary();
    else if(wEl('worldPanel').style.display==='block')closePanel();
    else if(wEl('worldOnboard').style.display==='flex')
      wEl('worldOnboard').style.display='none';
    return;
  }
  if(!W.active)return;
  if(['arrowup','arrowdown','arrowleft','arrowright',' '].includes(k))
    e.preventDefault();
  W.keys[k]=true;
  if(k==='e')interact();
});
document.addEventListener('keyup',e=>{W.keys[e.key.toLowerCase()]=false;});
wCanvas.addEventListener('pointerdown',()=>{W.active=true;audioInit();
  wCanvas.focus();});
wEl('worldStage').addEventListener('pointerdown',()=>{audioInit();});
const joy=wEl('joystick'), knob=wEl('joyKnob');
joy.addEventListener('pointerdown',e=>{W.joy.id=e.pointerId;
  joy.setPointerCapture(e.pointerId);joyMove(e);});
joy.addEventListener('pointermove',e=>{if(e.pointerId===W.joy.id)joyMove(e);});
function joyEnd(e){if(e.pointerId===W.joy.id){W.joy={x:0,y:0,id:null};
  knob.style.transform='translate(-50%,-50%)';}}
joy.addEventListener('pointerup',joyEnd);
joy.addEventListener('pointercancel',joyEnd);
function joyMove(e){
  const r=joy.getBoundingClientRect();
  let dx=(e.clientX-(r.left+r.width/2))/(r.width/2);
  let dy=(e.clientY-(r.top+r.height/2))/(r.height/2);
  const m=Math.hypot(dx,dy); if(m>1){dx/=m;dy/=m;}
  W.joy.x=dx;W.joy.y=dy;W.active=true;
  knob.style.transform='translate(calc(-50% + '+(dx*32)+'px),calc(-50% + '+
    (dy*32)+'px))';
}
wEl('touchInteract').addEventListener('click',()=>{audioInit();interact();});
function collides(x,y){
  const r=16;
  if(x<r||y<r||x>WORLD_W-r||y>WORLD_H-r)return true;
  for(const c of COLLIDERS)
    if(x+r>c.x&&x-r<c.x+c.w&&y+r>c.y&&y-r<c.y+c.h)return true;
  for(const p of PILLARS)
    if(Math.hypot(x-p.x,y-p.y)<30)return true;
  return false;
}
function movePlayer(dt){
  let dx=(W.keys['d']||W.keys['arrowright']?1:0)-
         (W.keys['a']||W.keys['arrowleft']?1:0)+W.joy.x;
  let dy=(W.keys['s']||W.keys['arrowdown']?1:0)-
         (W.keys['w']||W.keys['arrowup']?1:0)+W.joy.y;
  const m=Math.hypot(dx,dy);
  W.player.moving=m>0.15&&!W.fainting;
  W.player.run=!!W.keys['shift'];
  if(!W.player.moving)return;
  dx/=Math.max(m,1);dy/=Math.max(m,1);
  W.player.dir=Math.abs(dx)>Math.abs(dy)?(dx>0?'right':'left'):
    (dy>0?'down':'up');
  const speed=W.player.run?330:195;
  const steps=Math.max(1,Math.ceil(speed*dt/8)); // anti-tunnelling
  for(let i=0;i<steps;i++){
    const nx=W.player.x+dx*speed*dt/steps;
    if(!collides(nx,W.player.y))W.player.x=nx;
    const ny=W.player.y+dy*speed*dt/steps;
    if(!collides(W.player.x,ny))W.player.y=ny;
  }
  W.player.frame+=dt*(W.player.run?13:9);
  W.stepTimer-=dt;
  if(W.stepTimer<=0){sfx.step();W.stepTimer=W.player.run?0.26:0.38;}
}
// ---------- ambient animals ----------
const ANIMALS=[];
function spawnAnimals(){
  const defs=[
    ['snake',900,1180],['snake',1400,300],['snake',2100,1150],
    ['snake',650,1120],['peacock',1000,300],['peacock',1850,1000],
    ['monkey',900,150],['monkey',1300,150],['cat',500,1000],
    ['cat',1700,950],['owl',1400,120],['bat',600,120],['bat',2200,140]];
  for(const [kind,x,y] of defs)
    ANIMALS.push({kind,x,y,hx:x,hy:y,t:Math.random()*10,dir:1,
      vx:0,vy:0,hissed:0});
}
spawnAnimals();
function updateAnimals(dt,t){
  for(const a of ANIMALS){
    a.t+=dt;
    const dP=Math.hypot(a.x-W.player.x,a.y-W.player.y);
    if(a.kind==='snake'){
      if(dP<95){ // flee + hiss (harmless ambience)
        const ang=Math.atan2(a.y-W.player.y,a.x-W.player.x);
        a.x+=Math.cos(ang)*85*dt;a.y+=Math.sin(ang)*85*dt;
        if(t-a.hissed>4){a.hissed=t;sfx.hiss();
          toast('🐍 A snake hisses and slides away into the grass.',1800);}
      }else{
        a.x+=Math.sin(a.t*0.7)*22*dt;a.y+=Math.cos(a.t*0.5)*16*dt;
      }
      a.x=Math.max(a.hx-130,Math.min(a.hx+130,a.x));
      a.y=Math.max(a.hy-90,Math.min(a.hy+90,a.y));
    }else if(a.kind==='monkey'){
      a.x+=a.dir*46*dt;
      if(a.x>a.hx+260||a.x<a.hx-260)a.dir*=-1;
      a.y=a.hy+Math.abs(Math.sin(a.t*6))*4;
    }else if(a.kind==='owl'||a.kind==='bat'){
      a.x+=Math.sin(a.t*0.35)*60*dt+24*dt;
      a.y=a.hy+Math.sin(a.t*1.7)*26;
      if(a.x>WORLD_W-60)a.x=80;
    }else{ // peacock / cat wander
      if(Math.random()<dt*0.25){a.vx=(Math.random()-0.5)*44;
        a.vy=(Math.random()-0.5)*34;}
      if(dP<60){a.vx=(a.x-W.player.x)*1.4;a.vy=(a.y-W.player.y)*1.4;}
      a.x+=a.vx*dt;a.y+=a.vy*dt;
      a.x=Math.max(a.hx-170,Math.min(a.hx+170,a.x));
      a.y=Math.max(a.hy-130,Math.min(a.hy+130,a.y));
      if(a.vx)a.dir=a.vx>0?1:-1;
    }
  }
}
const FIREFLIES=Array.from({length:70},()=>({
  x:Math.random()*WORLD_W,y:200+Math.random()*1050,
  p:Math.random()*9}));
// ---------- drawing ----------
function resizeWorld(){
  const stage=wEl('worldStage'), dpr=Math.min(devicePixelRatio||1,1.5);
  wCanvas.width=Math.floor(stage.clientWidth*dpr);
  wCanvas.height=Math.floor(stage.clientHeight*dpr);
  wCtx.setTransform(dpr,0,0,dpr,0,0);
}
addEventListener('resize',resizeWorld);
document.addEventListener('fullscreenchange',()=>setTimeout(resizeWorld,60));
function skySwirls(ctx,x,y,w,h,t){
  const g=ctx.createLinearGradient(x,y,x,y+h);
  g.addColorStop(0,'#0d1448');g.addColorStop(1,'#27348b');
  ctx.fillStyle=g;ctx.fillRect(x,y,w,h);
  ctx.strokeStyle='rgba(91,127,255,.55)';ctx.lineWidth=5;
  for(let i=0;i<7;i++){
    const cx=x+((i*337)%Math.max(w,1)),cy=y+34+((i*53)%Math.max(h-50,20));
    ctx.beginPath();
    ctx.arc(cx,cy,26+((i*17)%30),t*0.12+i,t*0.12+i+4.2);ctx.stroke();
  }
  for(let i=0;i<90;i++){
    const sx=x+((i*197)%Math.max(w,1)),sy=y+((i*89)%Math.max(h,1));
    const tw=W.reduced?0.85:0.45+0.55*Math.abs(Math.sin(t*1.6+i));
    ctx.fillStyle=i%3?'rgba(238,241,255,'+tw+')':'rgba(246,196,83,'+tw+')';
    ctx.beginPath();ctx.arc(sx,sy,i%5?1.6:2.6,0,7);ctx.fill();
  }
  // crescent moon
  ctx.fillStyle='#fdf6d8';ctx.shadowColor='#f6c453';ctx.shadowBlur=26;
  ctx.beginPath();ctx.arc(x+w-90,y+62,30,0,7);ctx.fill();
  ctx.shadowBlur=0;ctx.fillStyle='#141a4d';
  ctx.beginPath();ctx.arc(x+w-74,y+50,26,0,7);ctx.fill();
}
function vimana(ctx,cx,baseY,w,h,t){
  // Stepped Periya Koil tower silhouette, gold-lit against the sky.
  const tiers=9;
  for(let i=0;i<tiers;i++){
    const tw=w*(1-i/(tiers+2.5)),th=h/tiers;
    const y=baseY-(i+1)*th;
    ctx.fillStyle=i%2?'#3a2c1c':'#4a3823';
    ctx.fillRect(cx-tw/2,y,tw,th+1);
    ctx.fillStyle='rgba(246,196,83,.85)';
    for(let n=-2;n<=2;n++)
      ctx.fillRect(cx+n*tw/5-2,y+th*0.35,4,6);
  }
  ctx.fillStyle='#f6c453';ctx.shadowColor='#f6c453';ctx.shadowBlur=18;
  ctx.beginPath();ctx.arc(cx,baseY-h-14,11,0,7);ctx.fill();
  ctx.shadowBlur=0;
  ctx.fillRect(cx-2,baseY-h-44,4,22);
}
function drawGround(ctx,t){
  // sky band + zone grounds
  skySwirls(ctx,0,0,WORLD_W,270,W.reduced?0:t);
  ctx.fillStyle='#2b2350';ctx.fillRect(0,270,WORLD_W,WORLD_H-270);
  // mandapam stone
  ctx.fillStyle='#4c4258';ctx.fillRect(80,250,680,800);
  ctx.strokeStyle='rgba(20,16,40,.5)';ctx.lineWidth=2;
  for(let x=80;x<760;x+=56){ctx.beginPath();ctx.moveTo(x,250);
    ctx.lineTo(x,1050);ctx.stroke();}
  for(let y=250;y<1050;y+=56){ctx.beginPath();ctx.moveTo(80,y);
    ctx.lineTo(760,y);ctx.stroke();}
  // courtyard grass + plaza stone + beach sand
  ctx.fillStyle='#1d3a34';ctx.fillRect(760,150,740,1100);
  ctx.fillStyle='#3d3560';ctx.fillRect(1500,270,550,980);
  ctx.fillStyle='#8a6f45';ctx.fillRect(2050,270,750,980);
  // ground texture: grass tufts, plaza tiles, sand speckles (deterministic)
  for(let i=0;i<260;i++){
    const gx=780+((i*173)%700),gy=290+((i*211)%920);
    ctx.strokeStyle='rgba(90,200,150,.5)';ctx.lineWidth=2;
    ctx.beginPath();ctx.moveTo(gx,gy);ctx.lineTo(gx-3,gy-9);
    ctx.moveTo(gx+4,gy);ctx.lineTo(gx+7,gy-8);ctx.stroke();
    const px=1520+((i*149)%510),py=300+((i*191)%920);
    ctx.fillStyle='rgba(195,203,255,.20)';ctx.fillRect(px,py,5,5);
    const bx=2070+((i*167)%360),by=300+((i*223)%920);
    ctx.fillStyle='rgba(255,233,168,.45)';ctx.fillRect(bx,by,4,3);
  }
  // main path
  ctx.fillStyle='#6b5a43';ctx.fillRect(80,640,2480,120);
  ctx.fillStyle='rgba(246,196,83,.25)';
  for(let x=100;x<2540;x+=64)ctx.fillRect(x,694,34,7);
  // temple tank
  ctx.fillStyle='#173a6e';ctx.fillRect(1080,430,260,170);
  ctx.strokeStyle='rgba(140,190,255,.7)';ctx.lineWidth=3;
  for(let i=0;i<4;i++){ctx.beginPath();
    const yy=462+i*36+(W.reduced?0:Math.sin(t*1.4+i)*3);
    ctx.moveTo(1096,yy);ctx.lineTo(1324,yy);ctx.stroke();}
  ctx.strokeStyle='#8a7a5c';ctx.lineWidth=8;
  ctx.strokeRect(1080,430,260,170);
  // sea + animated waves
  const sea=ctx.createLinearGradient(2450,0,2800,0);
  sea.addColorStop(0,'#1c4d8f');sea.addColorStop(1,'#0d2a5e');
  ctx.fillStyle=sea;ctx.fillRect(2450,150,350,1100);
  ctx.strokeStyle='rgba(220,240,255,.85)';ctx.lineWidth=3;
  for(let i=0;i<9;i++){
    const wx=2466+((W.reduced?0:t*26)+i*34)%300;
    ctx.beginPath();
    for(let y=180;y<1230;y+=44)
      ctx.lineTo(wx+Math.sin(y*0.03+t*2)*7,y);
    ctx.globalAlpha=0.25+0.6*(1-(wx-2466)/300);ctx.stroke();
    ctx.globalAlpha=1;
  }
  // moonlight on water
  ctx.fillStyle='rgba(253,246,216,.20)';
  ctx.fillRect(2560,150,48,1100);
}
function drawStructures(ctx,t){
  // vimana over mandapam + plaza vista temple
  vimana(ctx,420,300,430,270,t);
  vimana(ctx,1775,470,420,330,t); // vista: visible from the path
  // sanctum glow
  const glow=ctx.createRadialGradient(420,345,8,420,345,130);
  glow.addColorStop(0,'rgba(255,214,120,.95)');
  glow.addColorStop(1,'rgba(255,214,120,0)');
  ctx.fillStyle=glow;ctx.fillRect(290,215,260,260);
  ctx.fillStyle='#5a4630';ctx.fillRect(330,300,180,90);
  ctx.fillStyle='#ffe9a8';ctx.font='30px serif';ctx.textAlign='center';
  ctx.fillText('🪔',420,356);
  // pillars
  for(const p of PILLARS){
    ctx.fillStyle='rgba(0,0,0,.35)';
    ctx.beginPath();ctx.ellipse(p.x,p.y+16,22,8,0,0,7);ctx.fill();
    ctx.fillStyle='#6e5c46';ctx.fillRect(p.x-13,p.y-58,26,74);
    ctx.fillStyle='#8a7454';ctx.fillRect(p.x-17,p.y-66,34,12);
    ctx.fillRect(p.x-17,p.y+8,34,10);
  }
  // walls
  ctx.fillStyle='#5d4c36';
  for(const c of COLLIDERS.slice(0,9))ctx.fillRect(c.x,c.y,c.w,c.h);
  ctx.fillStyle='rgba(246,196,83,.5)';
  for(const c of COLLIDERS.slice(0,9))
    ctx.fillRect(c.x,c.y,c.w,3);
  // gopuram gate tower
  vimana(ctx,1488,650,110,250,t);
  // Nandi
  ctx.fillStyle='#7a6a55';
  ctx.beginPath();ctx.ellipse(985,782,42,24,0,0,7);ctx.fill();
  ctx.beginPath();ctx.arc(1024,764,17,0,7);ctx.fill();
  ctx.fillRect(950,796,10,22);ctx.fillRect(1006,796,10,22);
  ctx.strokeStyle='#e8dcc0';ctx.lineWidth=4;
  ctx.beginPath();ctx.arc(1024,752,15,3.4,6.0);ctx.stroke();
  ctx.fillStyle='#f6c453';ctx.font='15px sans-serif';
  ctx.fillText('Nandi',985,842);
  // trees
  for(const [x,y] of TREES){
    ctx.fillStyle='#4a3520';ctx.fillRect(x-5,y,10,34);
    ctx.fillStyle='#1f5c46';
    ctx.beginPath();ctx.arc(x,y-18,34,0,7);ctx.fill();
    ctx.fillStyle='#2a7a5c';
    ctx.beginPath();ctx.arc(x-16,y-4,22,0,7);ctx.fill();
    ctx.beginPath();ctx.arc(x+17,y-6,24,0,7);ctx.fill();
  }
  // lighthouse + boats
  ctx.fillStyle='#e8e2d4';ctx.fillRect(2338,250,44,170);
  ctx.fillStyle='#c0392b';ctx.fillRect(2338,292,44,26);
  ctx.fillRect(2338,348,44,26);
  const beam=ctx.createRadialGradient(2360,240,4,2360,240,150);
  beam.addColorStop(0,'rgba(255,240,180,.9)');
  beam.addColorStop(1,'rgba(255,240,180,0)');
  ctx.fillStyle=beam;ctx.fillRect(2210,90,300,300);
  ctx.font='34px serif';ctx.fillText('⛵',2600,560+(W.reduced?0:Math.sin(t*1.3)*5));
  ctx.fillText('🛶',2660,900+(W.reduced?0:Math.cos(t*1.1)*5));
}
function drawLamps(ctx,t){
  const lamps=(W.data&&W.data.lamps)||[];
  // decorative diyas along the path
  const deco=[];
  for(let x=180;x<2500;x+=170)deco.push({x,y:622});
  for(let x=260;x<2500;x+=170)deco.push({x,y:782});
  for(const l of deco.concat(lamps)){
    const heal=lamps.includes(l);
    const fl=W.reduced?1:0.82+0.3*Math.abs(Math.sin(t*7+l.x));
    const g=ctx.createRadialGradient(l.x,l.y,2,l.x,l.y,heal?74:44);
    g.addColorStop(0,'rgba(255,196,86,'+(0.5*fl)+')');
    g.addColorStop(1,'rgba(255,196,86,0)');
    ctx.fillStyle=g;ctx.beginPath();
    ctx.arc(l.x,l.y,heal?74:44,0,7);ctx.fill();
    ctx.fillStyle='#7a4a21';
    ctx.beginPath();ctx.ellipse(l.x,l.y+4,11,5,0,0,7);ctx.fill();
    ctx.fillStyle='#ffd166';ctx.shadowColor='#ffb703';ctx.shadowBlur=12*fl;
    ctx.beginPath();ctx.ellipse(l.x,l.y-4*fl,4,8*fl,0,0,7);ctx.fill();
    ctx.shadowBlur=0;
    if(heal){ctx.fillStyle='rgba(255,233,168,.9)';
      ctx.font='11px sans-serif';ctx.textAlign='center';
      ctx.fillText('🪔 heal',l.x,l.y-24);}
  }
}
function drawEncounter(ctx,e,t){
  const status=e.status||'available';
  const color=e.kind==='mentor'?'#c084fc':
    status==='completed'?'#6ee7a8':status==='locked'?'#94a3b8':'#f6c453';
  const pulse=W.reduced?0:Math.sin(t*3+e.x)*3;
  ctx.fillStyle='rgba(0,0,0,.35)';
  ctx.beginPath();ctx.ellipse(e.x,e.y+24,26,9,0,0,7);ctx.fill();
  ctx.strokeStyle=color;ctx.lineWidth=3;
  ctx.beginPath();ctx.arc(e.x,e.y,30+pulse,0,7);ctx.stroke();
  // shrine / figure
  ctx.fillStyle='#5d4c36';ctx.fillRect(e.x-20,e.y+8,40,16);
  ctx.fillStyle='#8a7454';ctx.fillRect(e.x-24,e.y+2,48,8);
  ctx.font='30px serif';ctx.textAlign='center';
  ctx.fillText(e.icon||'✨',e.x,e.y-2);
  if(status==='completed'){ctx.font='18px serif';
    ctx.fillText('✅',e.x+24,e.y-24);}
  if(status==='locked'){ctx.font='18px serif';
    ctx.fillText('🔒',e.x+24,e.y-24);}
  ctx.font='bold 13px sans-serif';
  const label=(e.giver||e.title||'').replace(/^[^A-Za-z]+/,'').replace(/\s*\(.*\)$/,'');
  ctx.fillStyle='rgba(7,11,36,.78)';
  const wdt=ctx.measureText(label).width+14;
  ctx.fillRect(e.x-wdt/2,e.y-62,wdt,20);
  ctx.fillStyle='#ffe9a8';ctx.fillText(label,e.x,e.y-47);
}
function drawAnimal(ctx,a,t){
  ctx.save();ctx.translate(a.x,a.y);
  if(a.kind==='snake'){
    ctx.strokeStyle='#3f9e4d';ctx.lineWidth=7;ctx.lineCap='round';
    ctx.beginPath();
    for(let i=0;i<=6;i++){
      const sx=-i*11,sy=Math.sin(a.t*9-i*1.1)*7;
      i?ctx.lineTo(sx,sy):ctx.moveTo(sx,sy);
    }
    ctx.stroke();
    ctx.fillStyle='#57c46a';ctx.beginPath();
    ctx.ellipse(4,Math.sin(a.t*9)*7,9,6,0,0,7);ctx.fill();
    ctx.fillStyle='#111';ctx.beginPath();
    ctx.arc(8,Math.sin(a.t*9)*7-2,1.8,0,7);ctx.fill();
    ctx.strokeStyle='#e11d48';ctx.lineWidth=2;
    ctx.beginPath();ctx.moveTo(13,Math.sin(a.t*9)*7);
    ctx.lineTo(20,Math.sin(a.t*9)*7);ctx.stroke();
  }else if(a.kind==='peacock'){ctx.scale(0.72,0.72);
    ctx.fillStyle='#0e7c86';
    for(let i=-3;i<=3;i++){ctx.save();ctx.rotate(i*0.32);
      ctx.beginPath();ctx.ellipse(0,-30,9,30,0,0,7);ctx.fill();
      ctx.fillStyle='#f6c453';ctx.beginPath();
      ctx.arc(0,-52,5,0,7);ctx.fill();ctx.fillStyle='#0e7c86';
      ctx.restore();}
    ctx.fillStyle='#155eef';ctx.beginPath();
    ctx.ellipse(0,2,11,15,0,0,7);ctx.fill();
    ctx.beginPath();ctx.arc(0,-18,7,0,7);ctx.fill();
  }else if(a.kind==='monkey'){
    ctx.font='26px serif';ctx.textAlign='center';
    ctx.fillText('🐒',0,Math.sin(a.t*6)*3);
  }else if(a.kind==='cat'){
    ctx.font='24px serif';ctx.textAlign='center';ctx.fillText('🐈',0,6);
  }else if(a.kind==='owl'){
    ctx.font='26px serif';ctx.textAlign='center';ctx.fillText('🦉',0,0);
  }else{
    ctx.font='22px serif';ctx.textAlign='center';ctx.fillText('🦇',0,0);
  }
  ctx.restore();
}
function drawPlayer(ctx,t){
  const p=W.player,swing=p.moving?Math.sin(p.frame)*11:0;
  const bob=p.moving?Math.abs(Math.sin(p.frame))*3:0;
  ctx.save();ctx.translate(p.x,p.y-bob);
  ctx.fillStyle='rgba(0,0,0,.4)';
  ctx.beginPath();ctx.ellipse(0,30+bob,20,7,0,0,7);ctx.fill();
  const flip=p.dir==='left'?-1:1;
  ctx.scale(flip,1);
  // legs (dhoti + stride)
  ctx.strokeStyle='#8a5a33';ctx.lineWidth=8;ctx.lineCap='round';
  ctx.beginPath();ctx.moveTo(-6,8);ctx.lineTo(-6+swing,30);ctx.stroke();
  ctx.beginPath();ctx.moveTo(6,8);ctx.lineTo(6-swing,30);ctx.stroke();
  ctx.fillStyle='#fdf6d8'; // dhoti
  ctx.beginPath();ctx.moveTo(-14,-6);ctx.lineTo(14,-6);
  ctx.lineTo(11,16);ctx.lineTo(-11,16);ctx.closePath();ctx.fill();
  ctx.fillStyle='#e8a13a';ctx.fillRect(-14,10,28,5);
  // torso + royal sash
  ctx.fillStyle='#a0662c';ctx.fillRect(-13,-34,26,30);
  ctx.strokeStyle='#c81e3a';ctx.lineWidth=9;
  ctx.beginPath();ctx.moveTo(-12,-32);ctx.lineTo(12,-8);ctx.stroke();
  ctx.strokeStyle='#f6c453';ctx.lineWidth=2;
  ctx.beginPath();ctx.moveTo(-12,-28);ctx.lineTo(12,-4);ctx.stroke();
  // arms swing
  ctx.strokeStyle='#8a5a33';ctx.lineWidth=7;
  ctx.beginPath();ctx.moveTo(-13,-30);ctx.lineTo(-19,-8-swing*0.7);ctx.stroke();
  ctx.beginPath();ctx.moveTo(13,-30);ctx.lineTo(19,-8+swing*0.7);ctx.stroke();
  // head + crown (mukut)
  ctx.fillStyle='#a0662c';ctx.beginPath();ctx.arc(0,-46,12,0,7);ctx.fill();
  if(p.dir!=='up'){ctx.fillStyle='#221a12';
    ctx.beginPath();ctx.arc(-4,-47,1.8,0,7);ctx.fill();
    ctx.beginPath();ctx.arc(5,-47,1.8,0,7);ctx.fill();}
  ctx.fillStyle='#f6c453';ctx.shadowColor='#f6c453';ctx.shadowBlur=8;
  ctx.beginPath();ctx.moveTo(-12,-54);ctx.lineTo(-7,-78);
  ctx.lineTo(0,-64);ctx.lineTo(7,-84);ctx.lineTo(12,-54);
  ctx.closePath();ctx.fill();ctx.shadowBlur=0;
  ctx.fillStyle='#e11d48';ctx.beginPath();ctx.arc(0,-62,3.4,0,7);ctx.fill();
  ctx.restore();
  // nameplate
  const prof=W.data&&W.data.profile;
  const label='👑 Raja Raja Chozhan'+(prof?' · Lv '+prof.rank.level:'');
  ctx.font='bold 13px sans-serif';ctx.textAlign='center';
  const wdt=ctx.measureText(label).width+16;
  ctx.fillStyle='rgba(7,11,36,.8)';
  ctx.fillRect(p.x-wdt/2,p.y-112,wdt,21);
  ctx.fillStyle='#ffe9a8';ctx.fillText(label,p.x,p.y-97);
  // hearts above head when hurt
  if(W.hearts<W.maxHearts){ctx.font='13px serif';
    ctx.fillText('❤️'.repeat(W.hearts),p.x,p.y-118);}
}
function drawMinimap(t){
  const sx=mmCanvas.width/WORLD_W,sy=mmCanvas.height/WORLD_H;
  mmCtx.clearRect(0,0,mmCanvas.width,mmCanvas.height);
  const zones=[['#4c4258',80,250,680,800],['#1d3a34',760,150,740,1100],
    ['#3d3560',1500,150,550,1100],['#8a6f45',2050,150,400,1100],
    ['#1c4d8f',2450,150,350,1100]];
  for(const [c,x,y,w,h] of zones){mmCtx.fillStyle=c;
    mmCtx.fillRect(x*sx,y*sy,w*sx,h*sy);}
  mmCtx.fillStyle='#6b5a43';mmCtx.fillRect(80*sx,640*sy,2480*sx,120*sy);
  if(W.data)for(const e of W.data.encounters){
    mmCtx.fillStyle=e.kind==='mentor'?'#c084fc':
      e.status==='completed'?'#6ee7a8':e.status==='locked'?'#94a3b8':'#f6c453';
    mmCtx.beginPath();
    mmCtx.arc(e.x*sx,e.y*sy,e.kind==='mission'?6:4.5,0,7);mmCtx.fill();
  }
  // player arrow with facing
  const px=W.player.x*sx,py=W.player.y*sy;
  const ang={right:0,down:Math.PI/2,left:Math.PI,up:-Math.PI/2}[W.player.dir];
  mmCtx.save();mmCtx.translate(px,py);mmCtx.rotate(ang);
  mmCtx.fillStyle='#fff';mmCtx.strokeStyle='#e8a13a';mmCtx.lineWidth=2;
  mmCtx.beginPath();mmCtx.moveTo(11,0);mmCtx.lineTo(-7,-7);
  mmCtx.lineTo(-4,0);mmCtx.lineTo(-7,7);mmCtx.closePath();
  mmCtx.fill();mmCtx.stroke();mmCtx.restore();
  mmCtx.fillStyle='#ffe9a8';mmCtx.font='bold 17px sans-serif';
  mmCtx.textAlign='left';mmCtx.fillText('🗺️ Periya Koil',8,20);
}
mmCanvas.addEventListener('click',e=>{
  if(!W.data)return;
  const r=mmCanvas.getBoundingClientRect();
  const wx=(e.clientX-r.left)/r.width*WORLD_W;
  const wy=(e.clientY-r.top)/r.height*WORLD_H;
  let best=null,bd=1e18;
  for(const enc of W.data.encounters){
    const d=(enc.x-wx)**2+(enc.y-wy)**2;
    if(d<bd){bd=d;best=enc;}
  }
  if(best)toast((best.icon||'')+' '+best.title+' — '+
    (best.objective||best.blurb||'')+' (walk there; no teleport)',4200);
});
function zoneAt(x){
  return x<760?'mandapam':x<1500?'courtyard':x<2050?'plaza':'beach';
}
const ZONE_NAMES={mandapam:'🪔 Periya Koil — Inner Mandapam',
  courtyard:'🌳 Temple Courtyard & Tank',
  plaza:'🌌 Outside the Gopuram — the Temple Vista',
  beach:'🌊 The Beach Beyond the Temple'};
let lastT=performance.now(),mmTimer=0;
function worldLoop(now){
  requestAnimationFrame(worldLoop);
  const dt=Math.min(0.05,(now-lastT)/1000);lastT=now;
  if(document.hidden)return;
  const t=now/1000;
  if(W.mode!=='3d')movePlayer(dt);updateAnimals(dt,t);
  // zone entry + ambience
  const zone=zoneAt(W.player.x);
  if(zone!==W.zone){
    W.zone=zone;
    const zdata=W.data&&W.data.zones.find(z=>z.id===zone);
    toast(zdata&&LANG.mode!=='en'?zdata.tamil+' · '+ZONE_NAMES[zone]:
      ZONE_NAMES[zone],3800);
    if(zdata)speakTamil(zdata.tamil,'chozhan','zone-'+zone);
    if(zone==='mandapam')sfx.bell();
    if(W.audio){W.audio.waves.gain.value=zone==='beach'?0.05:0.004;
      W.audio.wind.gain.value=zone==='beach'?0.02:0.012;}
  }
  // lamp healing
  const lamp=nearestLamp();
  if(lamp&&lamp.d<70*70&&W.hearts<W.maxHearts){
    W.healTimer+=dt;
    if(W.healTimer>0.8){W.healTimer=0;heal(1);
      if(t-W.lastHealToast>6){W.lastHealToast=t;
        toast('🪔 The '+lamp.name+' restores you. ❤️ '+W.hearts+
          '/'+W.maxHearts,2000);}}
  }else W.healTimer=0;
  // nearest encounter prompt
  W.nearEnc=null;
  if(W.data){let bd=95*95;
    for(const e of W.data.encounters){
      const d=(e.x-W.player.x)**2+(e.y-W.player.y)**2;
      if(d<bd){bd=d;W.nearEnc=e;}
    }}
  const prompt=wEl('interactPrompt');
  if(W.nearEnc&&wEl('worldPanel').style.display!=='block'){
    prompt.style.display='block';
    prompt.textContent='E — '+(W.nearEnc.kind==='mission'?'quest: ':
      '')+W.nearEnc.title;
  }else if(window.checkPlaySpot&&checkPlaySpot()&&
      wEl('worldPanel').style.display!=='block'){
    prompt.style.display='block';
    prompt.textContent='E — '+W.nearPlay.icon+' '+W.nearPlay.label;
  }else if(W.nearLore&&wEl('worldPanel').style.display!=='block'){
    prompt.style.display='block';
    prompt.textContent='E — read '+W.nearLore.title;
  }else prompt.style.display='none';
  if(W.mode==='3d'&&window.frameWorld3D){
    frameWorld3D(dt,t);
    mmTimer-=dt;
    if(mmTimer<=0){drawMinimap(t);mmTimer=0.12;}
    return;
  }
  // camera (third-person follow, lerp + clamp)
  const vw=wEl('worldStage').clientWidth,vh=wEl('worldStage').clientHeight;
  if(W._vw!==vw||W._vh!==vh){W._vw=vw;W._vh=vh;resizeWorld();}
  const tx=Math.max(0,Math.min(WORLD_W-vw,W.player.x-vw/2));
  const ty=Math.max(0,Math.min(WORLD_H-vh,W.player.y-vh/2));
  W.cam.x+=(tx-W.cam.x)*Math.min(1,dt*5);
  W.cam.y+=(ty-W.cam.y)*Math.min(1,dt*5);
  const ctx=wCtx;
  ctx.clearRect(0,0,vw,vh);
  ctx.save();ctx.translate(-W.cam.x,-W.cam.y);
  drawGround(ctx,t);drawStructures(ctx,t);drawLamps(ctx,t);
  if(W.data)for(const e of W.data.encounters)
    if(e.x>W.cam.x-160&&e.x<W.cam.x+vw+160&&
       e.y>W.cam.y-160&&e.y<W.cam.y+vh+160)drawEncounter(ctx,e,t);
  for(const a of ANIMALS)
    if(a.x>W.cam.x-120&&a.x<W.cam.x+vw+120&&
       a.y>W.cam.y-120&&a.y<W.cam.y+vh+120)drawAnimal(ctx,a,t);
  if(!W.reduced)for(const f of FIREFLIES){
    const fx=f.x+Math.sin(t*0.7+f.p)*26,fy=f.y+Math.cos(t*0.9+f.p)*18;
    if(fx<W.cam.x||fx>W.cam.x+vw||fy<W.cam.y||fy>W.cam.y+vh)continue;
    ctx.fillStyle='rgba(255,230,150,'+
      (0.35+0.6*Math.abs(Math.sin(t*2+f.p)))+')';
    ctx.beginPath();ctx.arc(fx,fy,2.4,0,7);ctx.fill();
  }
  drawPlayer(ctx,t);
  ctx.restore();
  mmTimer-=dt;
  if(mmTimer<=0){drawMinimap(t);mmTimer=0.12;}
}
resizeWorld();
W.cam.x=Math.max(0,W.player.x-400);W.cam.y=Math.max(0,W.player.y-300);
requestAnimationFrame(worldLoop);
window.__world=W; // dev/console inspection; minimap itself never teleports
// ---------- panels, quests, encounters ----------
function linkify(text){
  const html=esc(text);
  if(!W.glossary.length)return html;
  const byName={};
  for(const g of W.glossary){
    byName[g.term.toLowerCase()]=g.id;
    for(const a of g.aliases)if(a.length>3)byName[a.toLowerCase()]=g.id;
  }
  const names=Object.keys(byName).sort((a,b)=>b.length-a.length)
    .map(n=>n.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'));
  // Single pass: inserted button HTML is never re-scanned, so a term
  // like "event" cannot corrupt onclick="glossClick(event,...)".
  const re=new RegExp('\\b('+names.join('|')+')\\b','gi');
  return html.replace(re,m=>'<button class="gloss-link" data-term="'+
    byName[m.toLowerCase()]+
    '" onclick="glossClick(event,this.dataset.term)">'+m+'</button>');
}
function panel(html){
  const p=wEl('worldPanel');p.innerHTML=html;p.style.display='block';
  W.lastPanelRender=Date.now();
}
function glossClick(ev,termId){
  // A click that started on the previous panel must not land on a
  // glossary link that rendered underneath the cursor mid-click.
  if(Date.now()-(W.lastPanelRender||0)<300)return;
  openGlossary(termId);
}
function closePanel(){stopSpeech();wEl('worldPanel').style.display='none';
  W.panelEnc=null;wCanvas.focus();}
function panelHead(e){window._voiceLineId='greet-'+(e.ref||e.id);
  const profile=e.kind==='mentor'?'mentor':
    /Keeper|Priest|Oracle|Sage/.test(e.giver||'')?'priest':'merchant';
  return '<h3>'+esc(e.title)+'</h3><div class="speaker">'+
    esc(e.giver||'')+'</div>'+
    (e.tamil?tamilLine(e.tamil,e.tamilEn,profile):'')+
    '<p>'+linkify(e.blurb||'')+'</p>';
}
function interact(){
  if(!apiKey){wEl('worldOnboard').style.display='flex';return;}
  if(!W.nearEnc&&W.nearPlay){audioInit();speakTamil(W.nearPlay.ta,'chozhan',W.nearPlay.id);W.nearPlay.act();return;}
  if(!W.nearEnc&&W.nearLore&&window.openLore){audioInit();openLore(W.nearLore);return;}
  if(!W.nearEnc||W.busy)return;
  audioInit();sfx.blip();openEncounter(W.nearEnc);
}
function openEncounter(e){
  W.panelEnc=e;
  if(e.kind==='mission')return missionPanel(e);
  if(e.kind==='scenario')return scenarioPanel(e);
  if(e.kind==='mentor')return mentorPanel(e);
  return servicePanel(e);
}
function missionPanel(e){
  const quest=W.data.quests[e.ref];
  let html=panelHead(e)+'<p>🎯 '+linkify(e.objective||'')+
    ' · <b>'+e.xp+' XP</b> · concept: '+linkify(e.concept||'')+'</p>';
  if(e.status==='locked'){
    html+='<div class="result">🔒 Locked. Complete first: '+
      e.prerequisites.map(esc).join(', ')+
      '. The campaign is a path, not a pile.</div>';
  }else if(e.status==='completed'){
    html+='<div class="result">✅ Completed and proved by backend state. '+
      linkify(quest.debrief)+'</div>';
  }else{
    html+='<button onclick="startQuest(\''+e.ref+'\')">📜 Begin quest: '+
      esc(quest.giver)+'</button> '+
      '<button onclick="questHint(\''+e.ref+'\')">💡 Mentor hint</button>';
  }
  html+=' <button onclick="closePanel()">Close (Esc)</button>';
  panel(html);
}
async function questHint(missionId){
  const {data}=await wapi('POST','/api/v1/copilot/hint',
    {missionId,mode:'SOCRATIC'});
  panel('<h3>🌙 Night Mentor</h3><p>'+linkify(data.answer||wErr(data))+
    '</p><button onclick="openEncounter(W.panelEnc)">← Back</button>');
}
async function startQuest(missionId){
  if(W.busy)return;W.busy=true;
  try{
    const {status,data}=await wapi('POST',
      '/api/v1/missions/'+missionId+'/start',{});
    if(status!==200)throw new Error(wErr(data));
    const quest=W.data.quests[missionId];
    W.quest={missionId,steps:quest.steps,step:0,wrong:0,
      giver:quest.giver,debrief:quest.debrief};
    updateHud();renderQuestStep();
  }catch(err){
    panel('<h3>Quest could not start</h3><div class="result wrong">'+
      esc(err.message)+'</div><button onclick="closePanel()">Close</button>');
  }finally{W.busy=false;}
}
function renderQuestStep(){
  const q=W.quest;if(!q)return;
  const step=q.steps[q.step];
  updateHud();
  let html='<div class="speaker">📜 '+esc(q.giver)+' · step '+
    (q.step+1)+'/'+q.steps.length+' · ❤️ '+W.hearts+'</div>';
  if(step.type==='dialogue'){
    html+='<p>'+linkify(step.prompt)+'</p>'+
      '<button onclick="questNext()">Continue →</button>';
  }else if(step.type==='action'){
    html+='<p>'+linkify(step.prompt)+'</p>'+
      '<button id="questActionBtn" onclick="questAction()">⚔️ '+
      esc(step.label)+'</button><div id="questResult"></div>';
  }else if(step.type==='check'){
    html+='<p><b>Understanding check</b> (wrong answer: −1 ❤️, '+
      'then we explain and you retry — never soft-locked)</p><p>'+
      linkify(step.prompt)+'</p>';
    step.options.forEach((opt,i)=>{
      html+='<button onclick="questAnswer('+i+')">'+esc(opt)+
        '</button><br>';});
    html+='<div id="questResult"></div>';
  }else if(step.type==='submit'){
    html+='<p>'+linkify(step.prompt)+'</p>'+
      '<button id="questSubmitBtn" onclick="questSubmit()">✨ '+
      esc(step.label)+'</button><div id="questResult"></div>';
  }
  html+=' <button onclick="abandonQuest()">Abandon quest</button>';
  panel(html);
}
function questNext(){sfx.blip();W.quest.step++;renderQuestStep();}
function abandonQuest(){W.quest=null;updateHud();closePanel();}
async function questAction(){
  if(W.busy)return;W.busy=true;
  const btn=wEl('questActionBtn');if(btn)btn.disabled=true;
  const step=W.quest.steps[W.quest.step];
  try{
    const summary=await ACTIONS[step.action]();
    sfx.blip();
    wEl('questResult').innerHTML='<div class="result">'+
      linkify(summary)+'</div><button onclick="questNext()">'+
      'Understood → next step</button>';
  }catch(err){
    sfx.thud();
    wEl('questResult').innerHTML='<div class="result wrong">'+
      esc(err.message)+'</div><button onclick="questAction()">'+
      'Retry the task</button>';
    if(btn)btn.disabled=false;
  }finally{W.busy=false;}
}
function questAnswer(i){
  const step=W.quest.steps[W.quest.step];
  if(i===step.correct){
    sfx.blip();
    wEl('questResult').innerHTML='<div class="result">✅ Correct. '+
      linkify(step.explain)+'</div><button onclick="questNext()">'+
      'Continue →</button>';
  }else{
    W.quest.wrong++;
    hurt(1,'wrong understanding check');
    const hint=W.quest.wrong>=2?
      ' The Night Mentor (purple marker, plaza) offers hints.':'';
    wEl('questResult').innerHTML='<div class="result wrong">💔 Not quite '+
      '(−1 ❤️, now '+W.hearts+'). '+linkify(step.explain)+
      ' Read the term: <button class="gloss-link" data-term="'+
      step.term+'" onclick="glossClick(event,this.dataset.term)">'+
      esc(step.term)+'</button> (or press F).'+hint+
      ' Try again — the quest never soft-locks.</div>';
    if(W.hearts>0)renderQuestStepKeepResult();
  }
}
function renderQuestStepKeepResult(){
  const saved=wEl('questResult').innerHTML;
  renderQuestStep();
  wEl('questResult').innerHTML=saved;
}
async function questSubmit(){
  if(W.busy)return;W.busy=true;
  const btn=wEl('questSubmitBtn');if(btn)btn.disabled=true;
  try{
    const {status,data}=await wapi('POST',
      '/api/v1/missions/'+W.quest.missionId+'/submit',{});
    if(status!==200)throw new Error(wErr(data));
    if(data.completed){
      const stars='⭐'.repeat(Math.max(1,3-Math.min(2,W.quest.wrong)));
      sfx.chime();heal(W.maxHearts);celebrate(true);petalCelebrate();if(W.data&&W.data.tamilLines)speakTamil(W.data.tamilLines.chozhanQuestComplete[0],'chozhan','chozhan-victory');
      const debrief=W.quest.debrief;W.quest=null;
      panel('<h3>✨ Quest complete! '+stars+'</h3><p>'+linkify(debrief)+
        '</p><div class="result">Backend proof accepted: +'+
        data.xpAwarded+' XP · total '+data.totalXp+' XP · '+
        esc(data.rank?data.rank.title:'')+'. Health restored 🪔</div>'+
        '<button onclick="closePanel()">Continue roaming</button>');
      await loadWorld();
    }else{
      wEl('questResult').innerHTML='<div class="result wrong">'+
        'Not proved yet: '+esc(data.missing||'backend state does not '+
        'show the deed')+'. Do the task step again — proof, not promises.'+
        '</div><button onclick="W.quest.step=1;renderQuestStep()">'+
        '← Back to the task</button>';
    }
  }catch(err){
    wEl('questResult').innerHTML='<div class="result wrong">'+
      esc(err.message)+'</div>';
    if(btn)btn.disabled=false;
  }finally{W.busy=false;updateHud();}
}
function scenarioPanel(e){
  panel(panelHead(e)+
    '<p>Run this incident in the Chaos Arena with seeded traffic; '+
    'the debrief explains what happened from real metrics.</p>'+
    '<button id="scenBtn" onclick="runScenario(\''+e.ref+'\')">'+
    '🔥 Run incident</button> <button onclick="closePanel()">Close</button>'+
    '<div id="questResult"></div>');
}
async function runScenario(key){
  if(W.busy)return;W.busy=true;
  const btn=wEl('scenBtn');if(btn)btn.disabled=true;
  try{
    await scenario(key);  // existing dashboard scenario engine
    const text=wEl('explain').textContent;
    sfx.chime();
    wEl('questResult').innerHTML='<div class="result">'+linkify(text)+
      '</div>';
    await loadWorld();
  }catch(err){
    wEl('questResult').innerHTML='<div class="result wrong">'+
      esc(err.message)+'</div>';
  }finally{W.busy=false;if(btn)btn.disabled=false;}
}
function mentorPanel(e){
  panel(panelHead(e)+
    '<input id="worldMentorQ" size="44" placeholder="Ask: why is UNKNOWN '+
    'not FAILED?"><button onclick="worldMentorAsk()">Ask</button>'+
    '<button onclick="worldMentorAnalyze()">🔭 Analyze my incident</button>'+
    '<div id="questResult"></div>'+
    '<button onclick="closePanel()">Close (Esc)</button>');
}
async function worldMentorAsk(){
  const q=wEl('worldMentorQ').value;
  const {data}=await wapi('POST','/api/v1/copilot/ask',{question:q});
  wEl('questResult').innerHTML='<div class="result">'+
    linkify(data.answer||wErr(data))+'</div>';
}
async function worldMentorAnalyze(){
  const {data}=await wapi('POST','/api/v1/copilot/analyze-incident',{});
  const findings=(data.findings||[]).map(f=>'['+f.severity+'] '+
    f.evidence+' → '+f.nextStep).join('\n');
  wEl('questResult').innerHTML='<div class="result">'+
    linkify((data.answer||'')+'\n'+findings)+'</div>';
}
async function servicePanel(e){
  panel(panelHead(e)+'<div id="questResult">Loading live state…</div>'+
    '<div id="svcActions"></div><button onclick="closePanel()">'+
    'Close (Esc)</button>');
  try{
    if(e.ref==='ledger'){
      const [b,t]=await Promise.all([wapi('GET','/api/v1/ledger/balance'),
        wapi('GET','/api/v1/ledger/transactions')]);
      wEl('questResult').innerHTML='<div class="result">'+linkify(
        'Payable: '+JSON.stringify(b.data.balances)+'\nTrial balance: '+
        JSON.stringify(t.data.trialBalance)+'\nTransactions: '+
        t.data.count)+'</div>';
    }else if(e.ref==='reconciliation'){
      wEl('questResult').innerHTML='<div class="result">Generate their '+
        'truth, corrupt it, and find the disagreement.</div>';
      wEl('svcActions').innerHTML=
        '<button onclick="svcRecon()">🔎 Generate + import + run</button>';
    }else if(e.ref==='settlement'){
      const b=await wapi('GET','/api/v1/ledger/balance');
      wEl('questResult').innerHTML='<div class="result">Payable: '+
        esc(JSON.stringify(b.data.balances))+'</div>';
      wEl('svcActions').innerHTML=
        '<button onclick="svcSettle()">💸 Settle 100 INR</button>';
    }else if(e.ref.startsWith('MOCK_PROVIDER')){
      const {data}=await wapi('GET','/api/v1/providers');
      const p=(data.providers||[]).find(x=>x.code===e.ref);
      wEl('questResult').innerHTML='<div class="result">'+linkify(
        p.name+': healthy='+p.healthy+' outage='+p.outage+
        ' behaviour='+p.behaviour+'\nCircuit breaker: '+
        p.circuitBreaker.state+' failures '+
        p.circuitBreaker.failureCount+'/'+
        p.circuitBreaker.failureThreshold+'\nRetry: max '+
        p.retry.maxAttempts+' backoff '+p.retry.backoffMs+
        'ms, only '+p.retry.retryableOutcomes.join(','))+'</div>';
      wEl('svcActions').innerHTML=
        '<button onclick="svcFault(\''+e.ref+'\',\'OUTAGE\')">'+
        '🔥 Outage</button><button onclick="svcFault(\''+e.ref+
        '\',\'LATENCY\')">🐌 Latency</button>'+
        '<button onclick="svcReset()">Reset faults</button>';
    }else if(e.ref==='consumers'){
      const {data}=await wapi('GET','/api/v1/events/consumers');
      wEl('questResult').innerHTML='<div class="result">'+linkify(
        'Unpublished outbox: '+data.unpublishedOutbox+'\n'+
        data.consumers.map(c=>c.consumer+': lag '+c.lag+' offset '+
          c.offset+' processed '+c.processed+' DLQ '+c.deadLettered)
          .join('\n'))+'</div>';
      wEl('svcActions').innerHTML=
        '<button onclick="svcDispatch()">📬 Dispatch events</button>';
    }else if(e.ref==='dlq'){
      const {data}=await wapi('GET','/api/v1/events/dlq');
      wEl('questResult').innerHTML='<div class="result">'+
        'Dead letters: '+data.count+(data.count?
        '\n'+esc(JSON.stringify(data.deadLetters.slice(0,3),null,1)):
        ' — the shrine is empty. Poison a consumer to fill it.')+'</div>';
    }
  }catch(err){
    wEl('questResult').innerHTML='<div class="result wrong">'+
      esc(err.message)+' <button onclick="openEncounter(W.panelEnc)">'+
      'Retry</button></div>';
  }
}
async function svcRecon(){
  const summary=await ACTIONS['recon-run']();
  wEl('questResult').innerHTML='<div class="result">'+linkify(summary)+
    '</div>';await loadWorld();
}
async function svcSettle(){
  try{const s=await ACTIONS['settle-payout']();
    wEl('questResult').innerHTML='<div class="result">'+linkify(s)+'</div>';
    await loadWorld();
  }catch(err){wEl('questResult').innerHTML=
    '<div class="result wrong">'+esc(err.message)+'</div>';}
}
async function svcFault(code,type){
  await wapi('POST','/api/v1/chaos/faults',{target:code,faultType:type,
    parameters:{latency_ms:1000}});
  toast(type+' injected on '+code+' — pay and watch routing react.');
  await loadWorld();openEncounter(W.panelEnc);
}
async function svcReset(){
  await wapi('POST','/api/v1/chaos/reset',{});
  toast('Faults cleared; providers restored.');
  await loadWorld();openEncounter(W.panelEnc);
}
async function svcDispatch(){
  const {data}=await wapi('POST','/api/v1/events/dispatch',{});
  toast('Dispatched: '+JSON.stringify(data));
  await loadWorld();openEncounter(W.panelEnc);
}
// ---------- guided quest actions: real API deeds ----------
async function wPay(amount,currency,ref,key){
  const {status,data}=await wapi('POST','/api/v1/payments',
    {amount,currency:currency||'INR',
     merchantReference:ref||('world-'+Date.now()),
     description:'Free-roam quest payment'},
    {'Idempotency-Key':key||crypto.randomUUID()});
  if(status>=400)throw new Error(wErr(data));
  return data;
}
async function wFault(target,type,params){
  const {status,data}=await wapi('POST','/api/v1/chaos/faults',
    {target,faultType:type,parameters:params||{}});
  if(status>=400)throw new Error(wErr(data));
  return data;
}
async function wReset(){await wapi('POST','/api/v1/chaos/reset',{});}
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const ACTIONS={
  'pay-first':async()=>{
    const p=await wPay(4999);
    return 'Payment '+p.id.slice(0,8)+'… → '+p.status+' via '+
      p.providerCode+'. The lantern is lit.';},
  'pay-replay':async()=>{
    const key=crypto.randomUUID();
    const a=await wPay(4999,'INR','world-replay',key);
    const b=await wPay(4999,'INR','world-replay',key);
    return 'First: '+a.id.slice(0,8)+'… '+a.status+'. Replay: '+
      b.id.slice(0,8)+'… replayCount='+b.replayCount+
      '. Same payment, one charge — idempotency proved.';},
  'outage-fallback':async()=>{
    await wFault('MOCK_PROVIDER_A','OUTAGE');
    try{const p=await wPay(4999,'INR','world-fallback');
      return 'Provider A down → payment '+p.status+' via '+
        p.providerCode+', fallbackUsed='+p.fallbackUsed+'.';
    }finally{await wReset();}},
  'timeout-resolve':async()=>{
    await wFault('MOCK_PROVIDER_A','LATENCY',{latency_ms:1000});
    try{
      const p=await wPay(7000,'INR','world-unknown');
      if(p.status!=='UNKNOWN')
        return 'Payment landed '+p.status+' (provider answered in time). '+
          'Try again — latency must exceed the timeout.';
      await wReset();
      const {data}=await wapi('POST',
        '/api/v1/payments/'+p.id+'/resolve',
        {outcome:'SUCCEEDED',reason:'Provider investigation from the Mist Shrine'});
      return 'Payment went UNKNOWN (timeout, 1 attempt, NOT retried), '+
        'then resolved from evidence → '+data.status+
        '. Ledger posted exactly once.';
    }finally{await wReset();}},
  'ledger-check':async()=>{
    await wPay(4999,'INR','world-ledger');
    const {data}=await wapi('GET','/api/v1/ledger/balance');
    return 'Settled. Payable '+JSON.stringify(data.balances)+
      '; trial balance '+JSON.stringify(data.trialBalance)+
      '. Debit = credit.';},
  'breaker-cycle':async()=>{
    await wapi('PATCH','/api/v1/providers/MOCK_PROVIDER_A',
      {behaviour:'failure',breakerFailureThreshold:2,
       breakerResetTimeoutMs:50});
    await wPay(1000,'INR','world-decline-1');
    await wPay(1000,'INR','world-decline-2');
    let prov=(await wapi('GET','/api/v1/providers')).data.providers[0];
    const opened=prov.circuitBreaker.state;
    await wapi('PATCH','/api/v1/providers/MOCK_PROVIDER_A',
      {behaviour:'success',breakerFailureThreshold:3,
       breakerResetTimeoutMs:30000});
    await sleep(120);
    const p=await wPay(1000,'INR','world-recover');
    prov=(await wapi('GET','/api/v1/providers')).data.providers[0];
    return 'Breaker tripped '+opened+' after 2 declines, traffic '+
      'protected; half-open trial → payment '+p.status+' via '+
      p.providerCode+'; breaker now '+prov.circuitBreaker.state+'.';},
  'duplicate-delivery':async()=>{
    await wPay(4999,'INR','world-dup');
    await wapi('POST','/api/v1/events/dispatch',{});
    const ev=(await wapi('GET','/api/v1/events')).data.events[0];
    await wapi('POST','/api/v1/events/redeliver',
      {consumer:'notification-worker',eventId:ev.id});
    const sum=(await wapi('POST','/api/v1/events/dispatch',{})).data;
    return 'Event redelivered; dispatch summary '+JSON.stringify(sum)+
      '. The duplicate was absorbed — effect exactly once.';},
  'dlq-poison':async()=>{
    await wFault('notification-worker','CONSUMER_FAILURE');
    try{
      await wPay(4999,'INR','world-poison');
      for(let i=0;i<3;i++)
        await wapi('POST','/api/v1/events/dispatch',{});
      const dlq=(await wapi('GET','/api/v1/events/dlq')).data;
      return 'Consumer kept crashing; bounded retries exhausted; '+
        'DLQ now holds '+dlq.count+' dead letter(s). Quarantined.';
    }finally{await wReset();
      await wapi('POST','/api/v1/events/dispatch',{});}},
  'cache-pay':async()=>{
    await wFault('cache','CACHE_OUTAGE');
    try{const p=await wPay(4999,'INR','world-cache');
      return 'Cache dark, payment still '+p.status+
        ' via DB fallback. Graceful degradation proved.';
    }finally{await wReset();}},
  'chaos-replay':async()=>{
    const exp=(await wapi('POST','/api/v1/experiments',
      {name:'World Replay Quest',randomSeed:42,
       configuration:{trafficCount:10,providerTimeoutMs:100,
         enabledProviders:['MOCK_PROVIDER_A','MOCK_PROVIDER_B']}})).data;
    await wapi('POST','/api/v1/experiments/'+exp.id+'/start',{});
    await wapi('POST','/api/v1/experiments/'+exp.id+'/traffic',{count:10});
    await wapi('POST','/api/v1/experiments/'+exp.id+'/stop',{});
    const rep=(await wapi('POST',
      '/api/v1/experiments/'+exp.id+'/replay',{})).data;
    return 'Seeded experiment ran, stopped (cleaned up), replayed: '+
      'replay.equal='+rep.replay.equal+' '+
      JSON.stringify(rep.replay.replayByStatus)+'.';},
  'traffic-spike':async()=>{
    const exp=(await wapi('POST','/api/v1/experiments',
      {name:'World Tsunami Quest',randomSeed:7,
       configuration:{trafficCount:10,providerTimeoutMs:100,
         enabledProviders:['MOCK_PROVIDER_A','MOCK_PROVIDER_B']}})).data;
    await wapi('POST','/api/v1/experiments/'+exp.id+'/start',{});
    await wapi('POST','/api/v1/experiments/'+exp.id+'/faults',
      {target:'traffic',faultType:'TRAFFIC_SPIKE',parameters:{count:10}});
    const m=(await wapi('GET',
      '/api/v1/experiments/'+exp.id+'/metrics')).data;
    await wapi('POST','/api/v1/experiments/'+exp.id+'/stop',{});
    return 'Spike survived: '+JSON.stringify(m.byStatus)+
      ', fallback '+m.fallbackCount+', p95 '+
      (m.latencyP95Ms??'n/a')+'ms. Ledger balanced.';},
  'duplicate-storm':async()=>{
    const key=crypto.randomUUID();
    let last=null;
    for(let i=0;i<10;i++)
      last=await wPay(4999,'INR','world-storm',key);
    return '10 identical requests → one payment, replayCount='+
      last.replayCount+', status '+last.status+
      '. The unique constraint held the storm.';},
  'lag-zero':async()=>{
    await wPay(4999,'INR','world-lag');
    await wapi('POST','/api/v1/events/dispatch',{});
    const c=(await wapi('GET','/api/v1/events/consumers')).data;
    return 'Unpublished outbox '+c.unpublishedOutbox+'; '+
      c.consumers.map(x=>x.consumer+' lag '+x.lag+
        ' processed '+x.processed).join('; ')+'.';},
  'multi-currency':async()=>{
    await wPay(4999,'INR','world-inr');
    await wPay(1000,'USD','world-usd');
    const {data}=await wapi('GET','/api/v1/ledger/balance');
    return 'Payable per currency '+JSON.stringify(data.balances)+
      '; trial balance '+JSON.stringify(data.trialBalance)+'.';},
  'recon-run':async()=>{
    await wPay(4999,'INR','world-recon');
    const rep=(await wapi('GET','/api/v1/reconciliation/provider-report'+
      '?provider=MOCK_PROVIDER_A&discrepancies=amount_mismatch')).data;
    const imp=(await wapi('POST','/api/v1/reconciliation/imports',
      {provider:'MOCK_PROVIDER_A',rows:rep.rows,source:'generated'})).data;
    const run=(await wapi('POST','/api/v1/reconciliation/runs',
      {importId:imp.id})).data;
    return 'Provider report ('+rep.count+' rows, corrupted: '+
      rep.discrepanciesInjected.join(',')+') reconciled: matched '+
      run.summary.matched+', discrepancies '+
      run.summary.discrepancyCount+' '+
      JSON.stringify(run.summary.byType)+'.';},
  'settle-payout':async()=>{
    const bal=(await wapi('GET','/api/v1/ledger/balance')).data;
    const inr=(bal.balances||[]).find(b=>b.currency==='INR');
    if(!inr||inr.payableMinor<100)
      throw new Error('Payable INR is below 100 minor units — '+
        'settle a payment first (First Light), then return.');
    const {status,data}=await wapi('POST','/api/v1/settlements',
      {amountMinor:100,currency:'INR'},
      {'Idempotency-Key':crypto.randomUUID()});
    if(status>=400)throw new Error(wErr(data));
    return 'Paid out 100 INR minor units exactly once; payable after: '+
      data.payableBalanceAfterMinor+'. Trial balance intact.';},
  'replica-lag':async()=>{
    const B='/api/v1/simulators/replication';
    await wapi('POST',B+'/configure',{replicas:3,lagTicks:3,seed:42});
    const w=(await wapi('POST',B+'/write',
      {value:'ledger-copy-'+Date.now()%100000})).data;
    const stale=(await wapi('POST',B+'/read',
      {consistency:'eventual',replicaIndex:0})).data;
    const ryw=(await wapi('POST',B+'/read',
      {consistency:'read-your-writes',replicaIndex:0,
       sessionVersion:w.version})).data;
    await wapi('POST',B+'/tick',{ticks:5});
    const fresh=(await wapi('POST',B+'/read',
      {consistency:'eventual',replicaIndex:0})).data;
    return 'Wrote v'+w.version+' to primary. Eventual read: v'+
      stale.version+' stale='+stale.stale+'. Read-your-writes: v'+
      ryw.version+' served by '+ryw.servedBy+'. After 5 ticks the '+
      'boat arrived: v'+fresh.version+' stale='+fresh.stale+'.';},
  'leader-election':async()=>{
    const B='/api/v1/simulators/consensus';
    await wapi('POST',B+'/configure',{nodes:5,seed:42,mode:'CP'});
    const s=(await wapi('POST',B+'/tick',{ticks:12})).data;
    const w=(await wapi('POST',B+'/write',
      {value:'lamp-lit-by-'+(s.leaders[0]||'none')})).data;
    return 'Election: leaders '+JSON.stringify(s.leaders)+
      ' (quorum '+s.quorum+'/5). Write committed='+w.committed+
      ' on '+w.copies+' copies. One lamp, majority-agreed.';},
  'cap-partition':async()=>{
    const B='/api/v1/simulators/consensus';
    async function splitWithLeaderMinority(mode){
      await wapi('POST',B+'/configure',{nodes:5,seed:42,mode:mode});
      const s=(await wapi('POST',B+'/tick',{ticks:12})).data;
      const leader=s.leaders[0];
      const others=s.nodes.map(n=>n.id).filter(id=>id!==leader);
      await wapi('POST',B+'/partition',
        {groups:[[leader,others[0]],others.slice(1)]});
      await wapi('POST',B+'/tick',{ticks:15});
      return leader;
    }
    const cpLeader=await splitWithLeaderMinority('CP');
    const cp=(await wapi('POST',B+'/write',
      {value:'cp-minority-payment',nodeId:cpLeader})).data;
    const apLeader=await splitWithLeaderMinority('AP');
    const ap=(await wapi('POST',B+'/write',
      {value:'ap-minority-payment',nodeId:apLeader})).data;
    const healed=(await wapi('POST',B+'/partition',{heal:true})).data;
    return 'CP: minority write committed='+cp.committed+
      ' (refused, no quorum). AP: divergent='+ap.divergent+
      ' (accepted locally). Heal conflicts reconciled: '+
      healed.stats.conflictsOnHeal+'. CAP, lived.';},
};
// ---------- glossary popup (F / ? / click term) ----------
function toggleGlossary(){
  const p=wEl('glossaryPopup');
  if(p.style.display==='block')closeGlossary();else openGlossary();
}
async function openGlossary(termId){
  const p=wEl('glossaryPopup');p.style.display='block';
  if(!apiKey){
    wEl('glossaryDetail').innerHTML='<p>Register first — the glossary '+
      'is served by the backend (GET /api/v1/glossary) so it stays '+
      'testable and complete.</p>';return;
  }
  if(!W.glossary.length)await loadWorld();
  renderGlossaryList('');
  if(termId)showTerm(termId);
  wEl('glossarySearch').focus();
}
function closeGlossary(){wEl('glossaryPopup').style.display='none';
  wCanvas.focus();}
wEl('glossaryBtn').addEventListener('click',()=>{audioInit();
  toggleGlossary();});
wEl('glossarySearch').addEventListener('input',e=>
  renderGlossaryList(e.target.value));
function renderGlossaryList(q){
  const query=(q||'').toLowerCase();
  const terms=W.glossary.filter(g=>!query||
    g.term.toLowerCase().includes(query)||g.id.includes(query)||
    g.aliases.some(a=>a.includes(query))||
    g.eli5.toLowerCase().includes(query));
  wEl('glossaryList').innerHTML=terms.map(g=>
    '<button data-term="'+g.id+'" onclick="showTerm(this.dataset.term)">'+
    esc(g.term)+'</button>').join('')||
    '<p>🌙 The Mentor squints… no term by that name in the manuscript. Try “idempotency”, “lag”, “CAP” — or tap a chip below the stars.</p>';
}
// ---------- interactive glossary (palm-leaf manuscript) ----------
const GLOSS={mastered:new Set(),recent:[],tab:'story'};
function glossProgress(){
  const el=wEl('glossProgress');if(!el)return;
  el.textContent='🏅 Concepts mastered '+GLOSS.mastered.size+'/'+
    (W.glossary.length||73);
}
function showTerm(id){
  const g=W.glossary.find(x=>x.id===id);
  if(!g)return;
  sfx.blip();
  GLOSS.recent=[id,...GLOSS.recent.filter(r=>r!==id)].slice(0,5);
  const mastered=GLOSS.mastered.has(id);
  const tabs=[['story','📜 Story'],['eli5','🧒 ELI5'],['example','🧪 Example'],
    ['try','🎮 Try it'],['quiz','❓ Quiz']];
  let html='<div class="manuscript"><h3>'+esc(g.term)+
    (mastered?' <span class="stamp">🏅 MASTERED</span>':'')+'</h3>'+
    '<div class="mentor-bubble">🌙 <b>Mentor says:</b> '+
    esc(g.eli5)+'</div><div class="gloss-tabs" role="tablist">'+
    tabs.map(([k,label])=>'<button role="tab" data-tab="'+k+'" class="'+
      (GLOSS.tab===k?'on':'')+'" onclick="glossTab(\''+k+'\',\''+id+
      '\')">'+label+'</button>').join('')+'</div><div id="glossTabBody">';
  if(GLOSS.tab==='story')
    html+='<div class="layer">📜 '+linkify(g.story||g.analogy)+'</div>'+
      '<div class="layer trap">⚠️ '+esc(g.misconception||'')+'</div>';
  else if(GLOSS.tab==='eli5')
    html+='<div class="layer">🧒 '+linkify(g.eli5)+'</div>'+
      '<div class="layer">🏛️ <b>Temple analogy:</b> '+linkify(g.analogy)+'</div>';
  else if(GLOSS.tab==='example')
    html+='<div class="layer">🧪 <b>In PayFlow:</b> '+linkify(g.example)+
      '</div><div class="layer">🗺️ <b>See it in the world:</b> '+
      esc(g.seeInWorld)+'</div>';
  else if(GLOSS.tab==='try')
    html+='<div id="glossWidget"></div>';
  else if(GLOSS.tab==='quiz'){
    const q=g.quiz;
    html+='<div class="layer"><b>Guess first — no hearts at stake here.</b></div>'+
      '<p>'+esc(q.question)+'</p>'+q.options.map((o,i)=>
      '<button class="quiz-opt" onclick="glossQuiz(\''+id+'\','+i+')">'+
      esc(o)+'</button>').join('')+'<div id="quizResult"></div>';
  }
  html+='</div>';
  if(g.related&&g.related.length)
    html+='<div class="related">Journey onward: '+g.related.map(r=>{
      const t=W.glossary.find(x=>x.id===r);
      return t?'<button class="chip" onclick="showTerm(\''+r+'\')">'+
        esc(t.term)+' →</button>':'';}).join(' ')+'</div>';
  if(GLOSS.recent.length>1)
    html+='<div class="related">Recently viewed: '+GLOSS.recent.slice(1)
      .map(r=>{const t=W.glossary.find(x=>x.id===r);
        return t?'<button class="chip" onclick="showTerm(\''+r+'\')">'+
          esc(t.term)+'</button>':'';}).join(' ')+'</div>';
  html+='</div>';
  wEl('glossaryDetail').innerHTML=html;
  if(GLOSS.tab==='try')mountGlossWidget(g);
  glossProgress();
}
function glossTab(tab,id){GLOSS.tab=tab;showTerm(id);}
function glossQuiz(id,i){
  const g=W.glossary.find(x=>x.id===id);if(!g)return;
  const ok=i===g.quiz.correct;
  const el=wEl('quizResult');
  if(ok){GLOSS.mastered.add(id);sfx.heal();
    el.innerHTML='<div class="result">🏅 Correct — concept mastered! '+
      esc(g.eli5)+'</div>';
    setTimeout(()=>showTerm(id),900);
  }else{sfx.blip();
    el.innerHTML='<div class="result wrong">Not quite — no hearts lost '+
      'in the library. Hint: '+esc(g.analogy)+'</div>';}
  glossProgress();
}
function wBtn(label,fn){return '<button onclick="'+fn+'">'+label+'</button> ';}
function mountGlossWidget(g){
  const host=wEl('glossWidget');if(!host)return;
  const kind=g.widget||'flip-quiz';
  const S=host._state={};
  if(kind==='tap-pay'){
    S.taps=0;S.charges=0;
    host.innerHTML='<p>🎮 Tap PAY as many times as the network makes you. '+
      'Same idempotency key every time.</p>'+
      wBtn('💸 PAY ₹49.99','glossTapPay()')+
      '<div class="widget-out" id="wOut">Taps 0 · Payments created 0 · Charges ₹0</div>';
  }else if(kind==='unknown-timeline'){
    host.innerHTML='<p>🎮 Drag the timeline: when does "no reply" become '+
      'UNKNOWN — and what might secretly be true?</p>'+
      '<input type="range" min="0" max="100" value="10" style="width:90%" '+
      'oninput="glossUnknown(this.value)"><div class="widget-out" id="wOut"></div>';
    glossUnknown(10);
  }else if(kind==='breaker'){
    S.fails=0;S.state='CLOSED';
    host.innerHTML='<p>🎮 Fail Provider A repeatedly. Watch the breaker.</p>'+
      wBtn('💥 Fail A','glossBreaker(1)')+wBtn('✅ A succeeds','glossBreaker(0)')+
      '<div class="widget-out" id="wOut">Breaker CLOSED · consecutive failures 0/3</div>';
  }else if(kind==='backoff'){
    host.innerHTML='<p>🎮 Retry with exponential backoff + jitter:</p>'+
      wBtn('🔁 Run retry timeline','glossBackoff()')+
      '<div class="widget-out" id="wOut">attempts: —</div>';
  }else if(kind==='queue'){
    S.lag=0;S.dlq=0;S.poison=false;
    host.innerHTML='<p>🎮 Publish events, crash the consumer, meet a poison message.</p>'+
      wBtn('📬 Publish 3','glossQueue(3)')+wBtn('⚙️ Consume','glossQueue(-1)')+
      wBtn('☠️ Poison msg','glossQueue(99)')+
      '<div class="widget-out" id="wOut">Lag 0 · DLQ 0</div>';
  }else if(kind==='ledger-scale'){
    S.debit=0;S.credit=0;
    host.innerHTML='<p>🎮 Post a settled payment and watch the scale balance.</p>'+
      wBtn('⚖️ Post ₹49.99 settlement','glossLedger()')+
      '<div class="widget-out" id="wOut">Debit 0 · Credit 0 · Difference 0 ✓</div>';
  }else if(kind==='cap-toggle'){
    host.innerHTML='<p>🎮 The bridge is down (partition). Choose your poison:</p>'+
      wBtn('🛡️ CP: refuse minority writes','glossCap(1)')+
      wBtn('🌊 AP: accept + reconcile','glossCap(0)')+
      '<div class="widget-out" id="wOut">Partition active. Both shores want payments…</div>';
  }else if(kind==='cache-ttl'){
    S.cached=false;S.ttl=0;
    host.innerHTML='<p>🎮 Read through the cache; watch hit/miss + TTL expiry.</p>'+
      wBtn('📖 Read balance','glossCache()')+
      '<div class="widget-out" id="wOut">Cache empty. First read = MISS (DB).</div>';
  }else if(kind==='reroute'){
    host.innerHTML='<p>🎮 Kill Provider A mid-checkout. Where does traffic go?</p>'+
      wBtn('💥 Provider A outage','glossReroute()')+
      '<div class="widget-out" id="wOut">Traffic: Client → A ✓ (healthy)</div>';
  }else if(kind==='recon-match'){
    host.innerHTML='<p>🎮 Match the provider rows to your ledger. Spot the red thread.</p>'+
      '<div class="widget-out">Provider: P1 ₹4999 ✓ · P2 ₹7000 ✓ · P3 ₹1234 ✓<br>'+
      'Yours:&nbsp;&nbsp;&nbsp; P1 ₹4999 ✓ · P2 UNKNOWN · P4 ₹999 ✓</div>'+
      wBtn('🔎 Run reconciliation','glossRecon()')+
      '<div class="widget-out" id="wOut"></div>';
  }else{
    host.innerHTML='<p>🎮 Flip-card: guess the meaning, then reveal.</p>'+
      '<div class="flipcard" id="flipCard" onclick="this.classList.toggle(\'flipped\')">'+
      '<div class="flip-inner"><div class="flip-face">❓ '+esc(g.term)+
      '<br><small>tap to reveal</small></div>'+
      '<div class="flip-face flip-back">'+esc(g.eli5)+'</div></div></div>';
  }
}
function wOut(html){const el=wEl('wOut');if(el)el.innerHTML=html;}
function glossTapPay(){
  const host=wEl('glossWidget'),S=host._state;S.taps++;
  if(S.taps===1){S.charges=1;
    wOut('Tap 1 → payment pay_1 created, charged ₹49.99 ✓');}
  else wOut('Tap '+S.taps+' → duplicate absorbed 🛡️ same key → '+
    'replayed pay_1, Idempotent-Replay: true<br><b>Taps '+S.taps+
    ' · Payments created 1 · Charges ₹49.99</b>');
  sfx.blip();
}
function glossUnknown(v){
  v=+v;
  wOut(v<35?'📨 Request sent… waiting. State: PROCESSING.':
    v<70?'⏳ No reply yet. Provider may be slow, dead, or done-but-mute.':
    '🌫️ Timeout! State: <b>UNKNOWN</b> — money may have moved. '+
    'Never retry via B. Resolve from evidence (reconciliation).');
}
function glossBreaker(fail){
  const S=wEl('glossWidget')._state;
  if(S.state==='OPEN'){
    S.state='HALF_OPEN';
    wOut('🟡 Cooldown over → HALF_OPEN: one trial request sent… '+
      (fail?'it failed → breaker OPEN again ⛔':'it succeeded → CLOSED 🟢'));
    if(!fail){S.state='CLOSED';S.fails=0;}
    else S.state='OPEN';
    return;
  }
  if(fail){S.fails++;
    if(S.fails>=3){S.state='OPEN';
      wOut('⛔ 3 failures → breaker OPEN. Traffic skips A, falls back to B. '+
        'Click again after "cooldown".');}
    else wOut('💥 Failure '+S.fails+'/3 · breaker still CLOSED 🟢');
  }else{S.fails=0;wOut('✅ Success — failure counter reset. CLOSED 🟢');}
}
function glossBackoff(){
  const waits=[100,200,400,800].map(w=>w+Math.floor(Math.random()*80));
  wOut('attempt 1 ✗ → wait '+waits[0]+'ms → attempt 2 ✗ → wait '+
    waits[1]+'ms → attempt 3 ✗ → wait '+waits[2]+'ms → attempt 4 ✓<br>'+
    'Spacing retries (backoff + jitter) lets A recover instead of drowning.');
}
function glossQueue(n){
  const S=wEl('glossWidget')._state;
  if(n===99){S.poison=true;S.lag++;
    wOut('☠️ Poison message entered the queue. Lag '+S.lag+' · DLQ '+S.dlq+
      '<br>Consume to see bounded retries quarantine it.');return;}
  if(n>0){S.lag+=n;wOut('📬 Published. Lag '+S.lag+' · DLQ '+S.dlq);return;}
  if(S.poison){S.poison=false;S.lag=Math.max(0,S.lag-1);S.dlq++;
    wOut('⚙️ Consumer crashed 3× on poison → quarantined to DLQ 📬<br>'+
      'Lag '+S.lag+' · DLQ '+S.dlq+' · queue keeps flowing ✓');}
  else{S.lag=Math.max(0,S.lag-2);
    wOut('⚙️ Consumed 2. Lag '+S.lag+' · DLQ '+S.dlq+
      (S.lag===0?' · caught up 🎉':''));}
}
function glossLedger(){
  const S=wEl('glossWidget')._state;S.debit+=4999;S.credit+=4999;
  wOut('⚖️ Debit provider_clearing '+S.debit+' · Credit merchant_payable '+
    S.credit+'<br><b>Difference '+(S.debit-S.credit)+' ✓ balanced</b>');
}
function glossCap(cp){
  wOut(cp?'🛡️ CP: minority shore refuses payments. No divergence, some '+
    'customers turned away. Consistency preserved.':
    '🌊 AP: both shores accept. Two ledgers diverge — reconciliation '+
    'must merge them when the bridge returns. Availability preserved.');
}
function glossCache(){
  const S=wEl('glossWidget')._state;
  if(!S.cached){S.cached=true;S.ttl=5;
    wOut('🐢 MISS → read DB (slow), stored in cache. TTL 5s. Read again!');}
  else if(S.ttl>0){S.ttl--;
    wOut('⚡ HIT → served from cache. TTL remaining '+S.ttl+'s'+
      (S.ttl===0?' — expired! Next read is a MISS.':''));}
  else{S.cached=false;wOut('⌛ Expired entry evicted. Read again = MISS → DB.');}
}
function glossReroute(){
  wOut('💥 A is down (provably accepted nothing) → routing reroutes:<br>'+
    'Client → <s>A</s> ⛔ → <b>B ✓ payment SUCCEEDED</b> · fallbackUsed=true');
  sfx.bell();
}
function glossRecon(){
  wOut('🔎 Matched: P1 ✓ · <b>P2: provider SUCCEEDED vs yours UNKNOWN → '+
    'propose resolution</b> · P3 missing internally · P4 missing at '+
    'provider.<br>Apply resolutions explicitly, exactly once.');
}
// ---------- Tamil voices + playful layer ----------
const LANG={mode:'both',voice:true,volume:0.9}; // both|ta|en
// Pre-generated Tamil voice clips only (app/static/voice/*.mp3 via
// manifest). No TTS anywhere: missing clip = text + subtitle only.
const VOICE={manifest:null,audio:null};
fetch('/static/voice/manifest.json').then(r=>r.ok?r.json():null)
  .then(m=>{VOICE.manifest=(m&&m.lines)||{};}).catch(()=>{VOICE.manifest={};});
function speakTamil(text,profile,lineId){
  if(!LANG.voice||W.muted||!VOICE.manifest)return;
  const entry=lineId&&VOICE.manifest[lineId];
  const file=typeof entry==='string'?entry:(entry&&entry.file);
  if(!file)return; // placeholder-safe: text only until clips land
  try{
    stopSpeech();
    VOICE.audio=new Audio('/static/voice/'+file);
    VOICE.audio.volume=LANG.volume;
    VOICE.audio.play().catch(()=>{});
  }catch(e){}
}
function stopSpeech(){try{if(VOICE.audio){VOICE.audio.pause();
  VOICE.audio.currentTime=0;VOICE.audio=null;}}catch(e){}}
function tamilLine(ta,en,profile){
  if(!ta)return '';
  if(profile)speakTamil(ta,profile,window._voiceLineId);
  if(LANG.mode==='en')return '<div class="tamil-en">'+esc(en||'')+'</div>';
  return '<div class="tamil-line" lang="ta">'+esc(ta)+'</div>'+
    (LANG.mode==='both'&&en?
      '<div class="tamil-en">'+esc(en)+'</div>':'');
}
function cycleLang(){
  LANG.mode=LANG.mode==='both'?'ta':LANG.mode==='ta'?'en':'both';
  const b=wEl('langBtn');
  if(b)b.textContent=LANG.mode==='both'?'த+EN':LANG.mode==='ta'?'தமிழ்':'EN';
  toast('🗣️ Dialogue: '+(LANG.mode==='both'?'Tamil + English subtitle':
    LANG.mode==='ta'?'Tamil only':'English only'),2200);
  if(W.panelEnc)openEncounter(W.panelEnc);
}
function toggleVoice(){
  LANG.voice=!LANG.voice;
  if(!LANG.voice)stopSpeech();
  const b=wEl('voiceBtn');if(b)b.textContent=LANG.voice?'🗣️':'🤐';
  toast(LANG.voice?'🗣️ Tamil voice clips on (text + subtitles always shown)':
    '🤐 Voice off',2800);
}
// language + voice buttons (created once)
(function(){
  const stage=wEl('worldStage');if(!stage)return;
  const mk=(id,label,title,fn,top)=>{
    const b=document.createElement('button');b.id=id;b.textContent=label;
    b.title=title;b.setAttribute('aria-label',title);
    b.style.cssText='position:absolute;right:14px;top:'+top+'px;z-index:8;'+
      'width:52px;height:44px;border-radius:22px;font-size:.8rem;padding:0';
    b.addEventListener('click',()=>{audioInit();fn();});
    stage.appendChild(b);};
  mk('langBtn','த+EN','Dialogue language: Tamil+English / Tamil / English',cycleLang,238);
  mk('voiceBtn','🗣️','Tamil voice clips on/off',toggleVoice,290);
})();
// petal confetti celebration (reduced-motion safe)
function petalCelebrate(){
  if(W.reduced)return;
  const stage=wEl('worldStage');
  for(let i=0;i<42;i++){
    const p=document.createElement('div');
    p.textContent=['🌸','✨','🪔','⭐'][i%4];
    p.style.cssText='position:absolute;z-index:12;pointer-events:none;'+
      'left:'+(12+Math.random()*76)+'%;top:-4%;font-size:'+
      (14+Math.random()*16)+'px;transition:all '+(1.6+Math.random())+
      's ease-in;opacity:1';
    stage.appendChild(p);
    requestAnimationFrame(()=>{p.style.top=(62+Math.random()*34)+'%';
      p.style.transform='rotate('+(Math.random()*540-270)+'deg) translateX('+
        (Math.random()*90-45)+'px)';p.style.opacity='0';});
    setTimeout(()=>p.remove(),2900);
  }
}
// playful micro-interactions (proximity, E) — fun first, concepts woven in
const PLAY_SPOTS=[
 {x:420,y:600,id:'play-bell',icon:'🔔',label:'ring the temple bell',ta:'மணி ஒலிக்கட்டும்!',
  en:'Let the bell ring!',act:()=>{sfx.bell();petalCelebrate();
    toast('🔔 Dong! Birds scatter. Even events need a signal — like a webhook.',3400);}},
 {x:930,y:560,id:'play-elephant',icon:'🐘',label:'feed the temple elephant',ta:'யானைக்கு வாழைப்பழம்!',
  en:'A banana for the elephant!',act:()=>{sfx.heal();
    toast('🐘 The elephant trumpets happily. Gentle giants, gentle systems: backpressure, not force.',3600);}},
 {x:1210,y:660,id:'play-tank',icon:'💦',label:'splash in the temple tank',ta:'குளத்தில் நீர் தெளிப்போம்!',
  en:'Splash in the tank!',act:()=>{sfx.blip();petalCelebrate();
    toast('💦 Splash! Fish jump. A buffer (tank/cache) absorbs the burst.',3200);}},
 {x:1750,y:820,id:'play-diya',icon:'🪔',label:'light a diya',ta:'விளக்கு ஏற்றுவோம்!',
  en:'Light a lamp!',act:()=>{sfx.heal();heal(1);petalCelebrate();
    toast('🪔 One more lamp against the dark. Observability: light where you look.',3400);}},
 {x:2380,y:820,id:'play-boatman',icon:'⛵',label:'ask the boatman about the tide',ta:'அலை எப்போது வரும் படகோட்டியே?',
  en:'When does the tide come, boatman?',act:()=>{sfx.bell();
    toast('⛵ "Tides are retries of the sea, Majesty — spaced by backoff." 🌊',3800);}},
 {x:1900,y:500,id:'play-banyan',icon:'🌳',label:'rest under the banyan',ta:'ஆலமர நிழலில் அமர்வோம்.',
  en:'Rest in the banyan shade.',act:()=>{heal(1);
    toast('🌳 Shade, breeze, fireflies. Even kings need rate limits on effort.',3400);}},
 {x:1780,y:940,id:'play-drum',icon:'🥁',label:'tap the market drum',ta:'முரசு கொட்டுவோம்!',
  en:'Beat the drum!',act:()=>{drumGame();}},
];
function drumGame(){
  let taps=0;const target=8;const start=Date.now();
  panel('<h3>🥁 Market Drum — rhythm of retries</h3>'+
    tamilLine('தாளம் தவறாது கொட்டுங்கள் அரசே!','Keep the rhythm, Majesty!','merchant')+
    '<p>Tap the drum '+target+' times, steady like backoff spacing.</p>'+
    '<button id="drumBtn" style="font-size:2.2rem">🥁</button>'+
    '<div class="result" id="drumOut">0/'+target+'</div>'+
    '<button onclick="closePanel()">Close (Esc)</button>');
  wEl('drumBtn').addEventListener('click',()=>{
    taps++;sfx.blip();
    wEl('drumOut').textContent=taps+'/'+target;
    if(taps>=target){const secs=((Date.now()-start)/1000).toFixed(1);
      sfx.chime();petalCelebrate();
      wEl('drumOut').innerHTML='🎉 '+target+' beats in '+secs+'s! '+
        'Steady spacing = backoff. The market applauds 👏';}
  });
}
function checkPlaySpot(){
  W.nearPlay=null;
  for(const s of PLAY_SPOTS)
    if(Math.hypot(s.x-W.player.x,s.y-W.player.y)<88)W.nearPlay=s;
  return W.nearPlay;
}
"""
