// ---- cinematic HUD (quest card, round minimap, hearts/XP, location title) ----
const VHUD_CSS=`
#worldStage.vision-on #minimap,#worldStage.vision-on #worldHud,
#worldStage.vision-on #modeToggle,#worldStage.vision-on #charModeBtn,
#worldStage.vision-on #replayIntroBtn{display:none!important}
#vhud{position:absolute;inset:0;pointer-events:none;z-index:6;display:none;
 font-family:'Cormorant Garamond','Trajan Pro',Cinzel,Georgia,'Times New Roman',serif;color:#f4e6c3}
#worldStage.vision-on #vhud{display:block}
#vhud .vq{position:absolute;left:22px;top:20px;min-width:230px;max-width:300px;padding:12px 16px 13px;
 background:linear-gradient(180deg,rgba(14,18,44,.78),rgba(10,12,30,.62));
 border:1px solid rgba(226,184,96,.55);border-radius:3px;box-shadow:0 6px 24px rgba(0,0,0,.45),inset 0 0 0 3px rgba(10,12,30,.6),inset 0 0 0 4px rgba(226,184,96,.22)}
#vhud .vq small{display:block;font-size:11px;letter-spacing:.32em;color:#e2b860;margin-bottom:5px}
#vhud .vq b{display:block;font-size:20px;font-weight:600;letter-spacing:.02em;margin-bottom:4px;color:#fff3d4}
#vhud .vq span{font-size:14px;color:#dccfae;line-height:1.35;display:flex;gap:8px;align-items:flex-start}
#vhud .vq span:before{content:'';flex:0 0 7px;height:7px;margin-top:6px;transform:rotate(45deg);background:#e2b860}
#vhud .vmm{position:absolute;right:22px;top:18px;width:158px;height:158px;border-radius:50%;
 border:2px solid rgba(226,184,96,.8);box-shadow:0 0 0 4px rgba(10,12,30,.7),0 6px 24px rgba(0,0,0,.55);overflow:hidden;background:#0b1230}
#vhud .vmm canvas{width:100%;height:100%;display:block}
#vhud .vmm i{position:absolute;font-style:normal;font-size:11px;color:#e2b860;letter-spacing:.1em}
#vhud .vmlab{position:absolute;right:12px;top:182px;width:178px;text-align:center;font-size:11px;white-space:nowrap;
 letter-spacing:.12em;text-transform:uppercase;color:#f4e6c3;text-shadow:0 1px 6px #000}
#vhud .vkeys{position:absolute;right:22px;top:218px;width:158px;display:flex;flex-direction:column;gap:6px}
#vhud .vkeys div{display:flex;align-items:center;gap:9px;font-size:14px;color:#efe0bd;text-shadow:0 1px 6px #000}
#vhud .vkeys kbd{min-width:30px;height:26px;padding:0 7px;display:inline-flex;align-items:center;justify-content:center;
 font:600 13px Georgia,serif;color:#fff3d4;background:rgba(14,18,44,.8);border:1px solid rgba(226,184,96,.7);border-radius:4px}
#vhud .vstat{position:absolute;left:22px;bottom:22px;width:300px;padding:11px 14px 12px;
 background:linear-gradient(180deg,rgba(14,18,44,.78),rgba(10,12,30,.62));border:1px solid rgba(226,184,96,.5);border-radius:3px}
#vhud .vhearts{font-size:20px;letter-spacing:3px;line-height:1;margin-bottom:8px;filter:drop-shadow(0 0 5px rgba(255,80,80,.45))}
#vhud .vlv{font-size:13px;letter-spacing:.22em;color:#e2b860;margin-bottom:6px}
#vhud .vxp{height:8px;border-radius:4px;background:rgba(255,255,255,.12);overflow:hidden;border:1px solid rgba(226,184,96,.35)}
#vhud .vxp div{height:100%;width:0;background:linear-gradient(90deg,#b8731e,#f4c95a)}
#vhud .vloc{position:absolute;right:26px;bottom:24px;text-align:right;text-shadow:0 2px 14px #000}
#vhud .vloc small{display:block;font-size:12px;letter-spacing:.42em;color:#e2b860}
#vhud .vloc b{display:block;font-size:30px;font-weight:500;letter-spacing:.06em;color:#fff3d4;line-height:1.1;margin:3px 0}
#vhud .vloc span{font-size:15px;color:#dccfae;font-style:italic}
#vhud .vfade{position:absolute;inset:0;background:#05070f;opacity:0;transition:opacity .9s ease}
#visionBtn{position:absolute;right:14px;top:344px;z-index:7}
@media (max-width:760px){#vhud .vq{max-width:190px;min-width:150px;padding:8px 10px}#vhud .vq b{font-size:15px}
 #vhud .vmm,#vhud .vmlab{transform:scale(.72);transform-origin:top right}#vhud .vkeys{display:none}
 #vhud .vloc b{font-size:19px}#vhud .vstat{width:190px}}
`;
function buildHud(){
  const st=document.getElementById('worldStage');if(!st||V.hud)return;
  const css=document.createElement('style');css.textContent=VHUD_CSS;document.head.appendChild(css);
  const d=document.createElement('div');d.id='vhud';d.setAttribute('aria-live','polite');
  d.innerHTML=
   '<div class="vq"><small>QUEST</small><b>The Chola Vision</b><span>Enter the sanctum of Periya Koil</span></div>'+
   '<div class="vmm"><canvas width="316" height="316"></canvas></div>'+
   '<div class="vmlab">Brihadeeswarar Temple</div>'+
   '<div class="vkeys"><div><kbd>E</kbd>Interact</div><div><kbd>Shift</kbd>Swift Walk</div><div><kbd>F</kbd>Glossary</div></div>'+
   '<div class="vstat"><div class="vhearts"></div><div class="vlv"></div><div class="vxp"><div></div></div></div>'+
   '<div class="vloc"><small>THANJAVUR</small><b>Brihadeeswarar Temple</b><span>Chola Empire · 1010 CE · Night</span></div>'+
   '<div class="vfade"></div>';
  st.appendChild(d);
  V.hud={el:d,hearts:d.querySelector('.vhearts'),lv:d.querySelector('.vlv'),
    xp:d.querySelector('.vxp div'),mm:d.querySelector('.vmm canvas'),fade:d.querySelector('.vfade'),
    last:''};
  const b=document.createElement('button');b.id='visionBtn';b.className='ghost';
  b.title='Revisit the Chola Vision opening';b.setAttribute('aria-label','Replay the Chola Vision');
  b.textContent='🌌';b.onclick=()=>{if(!V.active){enterVision();}};
  st.appendChild(b);
}
function vHudShow(on){if(!V.hud)buildHud();
  const b=document.getElementById('visionBtn');if(b)b.style.display=on?'none':'';}
function vMini(t){
  const c=V.hud.mm,g=c.getContext('2d'),S=c.width,cx=S/2,cy=S/2,sc=5.2; // px per metre
  g.setTransform(1,0,0,1,0,0);g.clearRect(0,0,S,S);
  g.fillStyle='#0b1230';g.fillRect(0,0,S,S);
  const X=vToX(W.player.x),Z=vToZ(W.player.y);
  const P=(x,z)=>[cx+(x-X)*sc,cy+(z-Z)*sc];
  const rect=(x0,x1,z0,z1,col)=>{const a=P(x0,z0),b=P(x1,z1);g.fillStyle=col;g.fillRect(a[0],a[1],b[0]-a[0],b[1]-a[1]);};
  rect(-16,16,-36,28,'#16204a');rect(-7.3,7.3,-35,27,'#2a3768');           // court + axis
  rect(-14,-7.7,-26,25,'#1b1f33');rect(7.7,14,-26,25,'#1b1f33');           // colonnades
  rect(-9.5,9.5,-52,-36,'#3a2c3c');rect(-3,3,-50,-47,'#f2b94a');            // sanctum + door glow
  rect(5.4,12.2,-34.5,-27.5,'#24284a');rect(-12.2,-5.4,-34.5,-27.5,'#24284a');
  g.fillStyle='#e2b860';for(const s of V.stands){const p=P(s.x,s.z);g.fillRect(p[0]-2,p[1]-2,4,4);}
  const o=P(0,-47);const pulse=0.6+0.4*Math.sin(t*3);
  g.fillStyle='rgba(235,64,52,'+pulse+')';g.beginPath();g.arc(o[0],o[1],7,0,7);g.fill();
  g.strokeStyle='#fff';g.lineWidth=2;g.beginPath();g.arc(o[0],o[1],7,0,7);g.stroke();
  // player arrow (up = north = toward the sanctum)
  const a=W3.heading||Math.PI;
  g.save();g.translate(cx,cy);g.rotate(Math.PI-a);g.fillStyle='#ffd45e';g.strokeStyle='#2a1a00';g.lineWidth=2;
  g.beginPath();g.moveTo(0,-11);g.lineTo(8,9);g.lineTo(0,5);g.lineTo(-8,9);g.closePath();g.fill();g.stroke();g.restore();
  g.fillStyle='#e2b860';g.font='bold 22px Georgia';g.textAlign='center';g.fillText('N',cx,26);}
function vHudUpdate(dt,t){
  const h=V.hud;if(!h)return;
  const hs='❤️'.repeat(Math.max(0,W.hearts))+'🖤'.repeat(Math.max(0,W.maxHearts-W.hearts));
  let lv='LVL 1 · RAJA RAJA CHOZHAN',xp=0;
  if(W.data&&W.data.profile){const p=W.data.profile;
    lv='LVL '+p.rank.level+' · '+String(p.rank.title||'').toUpperCase();
    const n=p.rank.xpForNextLevel;xp=n===null?100:Math.round(100*p.rank.xpIntoLevel/(p.rank.xpIntoLevel+n));}
  const key=hs+lv+xp;
  if(key!==h.last){h.last=key;h.hearts.textContent=hs;h.lv.textContent=lv;h.xp.style.width=xp+'%';}
  if((V.mmT=(V.mmT||0)-dt)<=0){V.mmT=0.06;vMini(t);}
}
buildHud();

// ---- screenshot / QA mode: ?shot=vision[&x=&z=&yaw=&pitch=&dist=&hud=1] ----
(function(){
  const q=new URLSearchParams(location.search),shot=q.get('shot');
  if(!shot||shot.indexOf('vision')!==0)return;
  W3.introSeen=true;
  const showHud=!!q.get('hud');
  const css=document.createElement('style');
  css.textContent='#worldStage{position:fixed!important;inset:0!important;height:100vh!important;'+
    'z-index:999;background:#04061e}#worldStage>*:not(#world3dCanvas):not(#vhud){display:none!important}'+
    (showHud?'':'#vhud{display:none!important}');
  document.head.appendChild(css);
  const presets={vision:{X:0,Z:15.5},'vision-mid':{X:0,Z:-6},'vision-door':{X:0,Z:-30.5,pitch:0.1},
    'vision-side':{X:-5.5,Z:8,yaw:0.55,pitch:0.12}};
  const iv=setInterval(()=>{
    if(!W3.ready)return;clearInterval(iv);
    const p=Object.assign({},presets[shot]||presets.vision);
    for(const k of ['X','Z','yaw','pitch','dist'])if(q.get(k.toLowerCase())!==null)p[k]=parseFloat(q.get(k.toLowerCase()));
    const stage=document.getElementById('worldStage');
    document.body.appendChild(stage); // escape transformed ancestors
    if(q.get('q')==='low'&&W3.setQuality)W3.setQuality('low');
    if(W3.resize)W3.resize();
    enterVision(Object.assign({noFade:true},p));
    let frames=0;
    const chk=setInterval(()=>{
      frames++;
      const ready=V.active&&!!W3.heroModel&&frames>(q.get('frames')?+q.get('frames'):30);
      if(ready||frames>400){clearInterval(chk);window.__shotReady=true;}
    },250);
  },200);
})();
