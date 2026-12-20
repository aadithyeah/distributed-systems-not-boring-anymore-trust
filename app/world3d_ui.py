"""Free-Roam World 3D mode: Three.js (vendored, MIT) third-person game.

Real WebGL 3D upgrade of the 2D canvas world (app/world_ui.py, kept as
fallback/toggle). Same map coordinates, encounters, quests, glossary,
minimap, hearts and XP: the 3D layer only replaces rendering +
camera-relative movement, syncing W.player (2D map px) every frame so
all existing logic (collision, zones, healing, prompts, panels) is
shared. All geometry/textures are procedural; the only asset is the
pinned vendored three.min.js served same-origin (works offline).
"""

WORLD3D_CSS = r"""
 #world3dCanvas{position:absolute;inset:0;width:100%;height:100%;
  display:none;outline:none;touch-action:none}
 #world3dCanvas:focus-visible{outline:3px solid var(--star-bright);
  outline-offset:-3px}
 #modeToggle{position:absolute;left:10px;bottom:12px;z-index:8;
  display:flex;gap:.35rem}
 #modeToggle button{padding:.35rem .8rem;font-size:.85rem}
 #modeToggle button.on{background:var(--star);color:#141a4d}
 #introOverlay{position:absolute;inset:0;z-index:30;background:#04061e;
  display:none;overflow:hidden}
 #introOverlay video{width:100%;height:100%;object-fit:cover;display:block}
 #introTitle{position:absolute;left:0;right:0;bottom:9%;text-align:center;
  color:#ffe9a8;text-shadow:0 2px 18px #000;pointer-events:none;
  font-family:Georgia,serif}
 #introTitle .ta{font-size:clamp(1.3rem,3.4vw,2.4rem);letter-spacing:.04em}
 #introTitle .en{font-size:clamp(.8rem,1.6vw,1.05rem);opacity:.92;
  letter-spacing:.28em;text-transform:uppercase;margin-top:.3rem}
 #introSkip{position:absolute;right:16px;bottom:16px;z-index:31}
 #introPlay{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);
  z-index:31;font-size:1.05rem;padding:.8rem 1.6rem}
 #introFade{position:absolute;inset:0;background:#04061e;opacity:0;
  pointer-events:none;transition:opacity .9s ease}
 #replayIntroBtn{position:absolute;right:14px;top:240px;z-index:8;
  width:44px;height:44px;border-radius:50%;font-size:.95rem;padding:0}
 @media (pointer:coarse){#replayIntroBtn{top:210px}}
 #charModeBtn{position:absolute;right:14px;top:292px;z-index:8;
  min-width:44px;height:44px;border-radius:22px;font-size:.72rem;
  padding:0 .55rem}
 @media (pointer:coarse){#charModeBtn{top:262px}}
 #qualityBtn{position:absolute;right:14px;top:188px;z-index:8;
  width:44px;height:44px;border-radius:50%;font-size:.72rem;padding:0}
 @media (pointer:coarse){#qualityBtn{top:158px}
  #modeToggle{left:50%;transform:translateX(-50%);bottom:12px}}
"""

WORLD3D_HTML = r"""
  <canvas id="world3dCanvas" tabindex="0"
   aria-label="3D free-roam game world: Raja Raja Chozhan exploring Periya Koil in third person"></canvas>
  <div id="modeToggle" role="group" aria-label="World render mode">
   <button id="mode3dBtn" class="on" onclick="setWorldMode('3d')">🌌 3D</button>
   <button id="mode2dBtn" onclick="setWorldMode('2d')">🗺️ 2D</button>
  </div>
  <button id="qualityBtn" title="Graphics quality: high/low"
   aria-label="Toggle graphics quality">HQ</button>
  <button id="charModeBtn" title="Character style: painted sprites / 3D models"
   aria-label="Toggle character style sprites or models"
   onclick="toggleCharMode()">🧍 Models</button>
  <button id="replayIntroBtn" title="Replay intro cinematic"
   aria-label="Replay intro cinematic" onclick="playIntro(true)">🎬</button>
  <div id="introOverlay" aria-label="Intro cinematic">
   <video id="introVideo" src="/static/intro.mp4" playsinline
    preload="metadata"></video>
   <div id="introTitle"><div class="ta">தஞ்சைப் பெருவுடையார் கோயில்</div>
    <div class="en">Thanjavur &middot; Brihadeeswarar Temple &middot; Night</div></div>
   <button id="introPlay" onclick="startIntroPlayback()" style="display:none">▶ Play intro</button>
   <button id="introSkip" onclick="endIntro()">Skip ⏭</button>
   <div id="introFade"></div>
  </div>
"""

WORLD3D_JS = r"""
// ================= Free-Roam World 3D (Three.js, vendored) =================
// Shares W state with the 2D engine: W.player stays in 2D map px
// (2800x1400); 3D maps px -> metres at 25px = 1m, centred on origin.
const W3={ready:false,loading:false,failed:false,mode:'3d',quality:'high',
  yaw:0,pitch:0.15,dist:7.0,heading:Math.PI,sig:'',t:0,
  markers:{},animals:[],flames:[],npcs:[],drag:null,
  charMode:'models',sprites:[]};
function w3x(px){return (px-1400)*0.04;}
function w3z(py){return (py-700)*0.04;}
function webglOk(){try{const c=document.createElement('canvas');
  return !!(window.WebGLRenderingContext&&
    (c.getContext('webgl2')||c.getContext('webgl')));}catch(e){return false;}}
function setWorldMode(mode){
  W3.mode=mode; W.mode=mode;
  wEl('mode3dBtn').classList.toggle('on',mode==='3d');
  wEl('mode2dBtn').classList.toggle('on',mode==='2d');
  const c3=wEl('world3dCanvas');
  if(mode==='3d'){
    if(!webglOk()){toast('⚠️ WebGL unavailable — staying in 2D mode.',3600);
      return setWorldMode('2d');}
    c3.style.display='block'; wCanvas.style.display='none';
    initWorld3D();
    if(!W3.introSeen&&!W3.introPlaying)
      setTimeout(()=>playIntro(false),350);
  }else{
    c3.style.display='none'; wCanvas.style.display='block';
    resizeWorld();
  }
}
function loadThree(cb){
  if(window.THREE)return cb(true);
  if(W3.loading)return;
  W3.loading=true;
  const s=document.createElement('script');
  s.src='/static/three.min.js'; // vendored r149, same-origin, offline-ok
  s.onload=()=>{const g=document.createElement('script');
    g.src='/static/GLTFLoader.js';
    g.onload=()=>{W3.loading=false;cb(!!window.THREE);};
    g.onerror=()=>{W3.loading=false;cb(!!window.THREE);};
    document.head.appendChild(g);};
  s.onerror=()=>{W3.loading=false;cb(false);};
  document.head.appendChild(s);
}
function initWorld3D(){
  window.__world3d=W3;
  if(W3.ready||W3.failed)return;
  loadThree(ok=>{
    if(!ok){W3.failed=true;
      toast('⚠️ 3D engine failed to load — 2D mode it is.',3600);
      setWorldMode('2d');return;}
    try{buildWorld3D();W3.ready=true;}
    catch(e){W3.failed=true;console.error(e);
      toast('⚠️ 3D failed to start ('+e.message+') — 2D fallback.',4200);
      setWorldMode('2d');}
  });
}
// ---- procedural canvas textures (no external assets) ----
function makeTex(size,draw,rx,ry){
  const c=document.createElement('canvas');c.width=c.height=size;
  draw(c.getContext('2d'),size);
  const t=new THREE.CanvasTexture(c);
  t.wrapS=t.wrapT=THREE.RepeatWrapping;t.repeat.set(rx||1,ry||1);
  t.anisotropy=8;t.minFilter=THREE.LinearMipmapLinearFilter;
  t.magFilter=THREE.LinearFilter;t.generateMipmaps=true;
  if(t.encoding!==undefined)t.encoding=THREE.sRGBEncoding;
  return t;
}
function speckle(ctx,s,n,cols,aMax,rMax){
  for(let i=0;i<n;i++){ctx.fillStyle=cols[i%cols.length];
    ctx.globalAlpha=0.12+Math.random()*aMax;
    const r=1+Math.random()*rMax;
    ctx.beginPath();ctx.arc(Math.random()*s,Math.random()*s,r,0,7);ctx.fill();}
  ctx.globalAlpha=1;
}
function stoneTex(base,joint,rx,ry){return makeTex(1024,(ctx,s)=>{
  ctx.fillStyle=base;ctx.fillRect(0,0,s,s);
  const rows=4,bh=s/rows;
  for(let r=0;r<rows;r++){const off=(r%2)*s/4;
    for(let cx=-1;cx<3;cx++){const x=cx*s/2+off;
      ctx.fillStyle='rgba(255,240,200,'+(Math.random()*0.07)+')';
      ctx.fillRect(x+2,r*bh+2,s/2-4,bh-4);
      ctx.fillStyle='rgba(0,0,20,'+(Math.random()*0.16)+')';
      ctx.fillRect(x+2,r*bh+bh*0.6,s/2-4,bh*0.4-2);}}
  ctx.strokeStyle=joint;ctx.lineWidth=3;
  for(let r=0;r<=rows;r++){ctx.beginPath();ctx.moveTo(0,r*bh);
    ctx.lineTo(s,r*bh);ctx.stroke();
    const off=(r%2)*s/4;
    for(let cx=0;cx<3;cx++){ctx.beginPath();
      ctx.moveTo(cx*s/2+off,r*bh);ctx.lineTo(cx*s/2+off,(r+1)*bh);ctx.stroke();}}
  speckle(ctx,s,3400,['#000','#fff','#8a7a5a','#c9a86a'],0.18,2.4);
  // per-block AO: dark base + top rim light (carved depth)
  for(let r=0;r<rows;r++){const gr=ctx.createLinearGradient(0,r*bh,0,(r+1)*bh);
    gr.addColorStop(0,'rgba(255,232,180,.16)');
    gr.addColorStop(0.55,'rgba(0,0,0,0)');
    gr.addColorStop(1,'rgba(0,0,0,.42)');
    ctx.fillStyle=gr;ctx.fillRect(0,r*bh,s,bh);}
},rx,ry);}
function graniteTex(rx,ry){return makeTex(1024,(ctx,s)=>{
  ctx.fillStyle='#574a3a';ctx.fillRect(0,0,s,s);
  speckle(ctx,s,15000,['#574a39','#463b2e','#6e5f4a','#38302a','#7d6c52','#97835f'],0.22,1.6);
  // worn sheen streaks + carved border relief (floor reflection fake)
  for(let i=0;i<70;i++){ctx.strokeStyle='rgba(255,214,140,'+(0.03+Math.random()*0.08)+')';
    ctx.lineWidth=1+Math.random()*3;ctx.beginPath();
    const x=Math.random()*s;ctx.moveTo(x,0);ctx.lineTo(x+(Math.random()-0.5)*30,s);ctx.stroke();}
  ctx.strokeStyle='rgba(255,226,170,.35)';ctx.lineWidth=3;
  ctx.strokeRect(14,14,s-28,s-28);
  ctx.strokeStyle='rgba(0,0,0,.5)';ctx.strokeRect(24,24,s-48,s-48);
  ctx.strokeStyle='rgba(10,8,6,.55)';ctx.lineWidth=2;
  ctx.strokeRect(1,1,s-2,s-2);
  ctx.beginPath();ctx.moveTo(s/2,0);ctx.lineTo(s/2,s);
  ctx.moveTo(0,s/2);ctx.lineTo(s,s/2);ctx.stroke();
},rx,ry);}
function sandTex(rx,ry){return makeTex(512,(ctx,s)=>{
  ctx.fillStyle='#8f7a52';ctx.fillRect(0,0,s,s);
  for(let i=0;i<46;i++){ctx.strokeStyle='rgba(60,44,24,'+(0.1+Math.random()*0.16)+')';
    ctx.lineWidth=2;ctx.beginPath();
    const y=Math.random()*s;ctx.moveTo(0,y);
    ctx.bezierCurveTo(s*0.3,y+9,s*0.6,y-9,s,y+4);ctx.stroke();}
  speckle(ctx,s,9000,['#c9ad76','#6e5836','#e8d29a','#4c3c22','#fff3c8'],0.45,1.6);
},rx,ry);}
function grassTex(rx,ry){return makeTex(512,(ctx,s)=>{
  ctx.fillStyle='#1d3320';ctx.fillRect(0,0,s,s);
  for(let i=0;i<2600;i++){ctx.strokeStyle=
    ['#2c5230','#16301c','#3d6b3a','#0f2414'][i%4];
    ctx.globalAlpha=0.5+Math.random()*0.5;ctx.lineWidth=1.4;
    const x=Math.random()*s,y=Math.random()*s;
    ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+(Math.random()-0.5)*5,y-4-Math.random()*6);ctx.stroke();}
  ctx.globalAlpha=1;speckle(ctx,s,240,['#ffe9a8','#7a6a44'],0.25,1.6);
},rx,ry);}
function vimanaTex(){return makeTex(1024,(ctx,s)=>{
  ctx.fillStyle='#715a3e';ctx.fillRect(0,0,s,s);
  // rows of sculpted niches: arch + deity silhouette + cornice shadow
  const cols=9,rows=5,cw=s/cols,ch=s/rows;
  for(let r=0;r<rows;r++)for(let c=0;c<cols;c++){
    const x=c*cw,y=r*ch;
    ctx.fillStyle='rgba(0,0,10,.42)';
    ctx.beginPath();ctx.moveTo(x+5,y+ch-4);ctx.lineTo(x+5,y+ch*0.42);
    ctx.quadraticCurveTo(x+cw/2,y-4,x+cw-5,y+ch*0.42);
    ctx.lineTo(x+cw-5,y+ch-4);ctx.closePath();ctx.fill();
    ctx.fillStyle='rgba(255,214,140,.30)';
    ctx.beginPath();ctx.arc(x+cw/2,y+ch*0.44,cw*0.13,0,7);ctx.fill();
    ctx.beginPath();ctx.moveTo(x+cw*0.34,y+ch-6);
    ctx.quadraticCurveTo(x+cw/2,y+ch*0.5,x+cw*0.66,y+ch-6);
    ctx.closePath();ctx.fill();
    ctx.fillStyle='rgba(255,240,200,.20)';ctx.fillRect(x,y,cw,3);
    ctx.fillStyle='rgba(0,0,0,.5)';ctx.fillRect(x,y+ch-5,cw,5);}
  speckle(ctx,s,4200,['#000','#cbb27e','#3a2f20','#e8c98a'],0.34,2.2);
  // carved frieze bands + pillar reliefs between niches
  for(let r=0;r<rows;r++){const y=r*ch;
    ctx.fillStyle='rgba(255,226,160,.34)';ctx.fillRect(0,y,s,4);
    ctx.fillStyle='rgba(0,0,0,.55)';ctx.fillRect(0,y+ch-7,s,7);
    for(let c=0;c<cols;c++){const x=c*cw;
      ctx.strokeStyle='rgba(20,12,4,.65)';ctx.lineWidth=3;
      ctx.beginPath();ctx.arc(x+cw/2,y+ch*0.34,cw*0.30,Math.PI,0);ctx.stroke();
      ctx.strokeStyle='rgba(255,230,170,.28)';ctx.lineWidth=2;
      ctx.beginPath();ctx.arc(x+cw/2,y+ch*0.34,cw*0.36,Math.PI,0);ctx.stroke();
      ctx.fillStyle='rgba(255,214,140,.5)';
      ctx.beginPath();ctx.arc(x+cw/2,y+ch*0.30,3.2,0,7);ctx.fill();}}
},3,1);}
function skyTex(){return makeTex(1024,(ctx,s)=>{
  const g=ctx.createLinearGradient(0,0,0,s);
  g.addColorStop(0,'#05082a');g.addColorStop(0.45,'#101a52');
  g.addColorStop(0.75,'#1c2a72');g.addColorStop(1,'#2a3a8f');
  ctx.fillStyle=g;ctx.fillRect(0,0,s,s);
  // Van Gogh swirls: concentric broken arcs in indigo/gold
  for(let i=0;i<34;i++){
    const cx=Math.random()*s,cy=Math.random()*s*0.72;
    const R=26+Math.random()*120;
    for(let ring=0;ring<5;ring++){
      ctx.strokeStyle=ring%2?'rgba(246,196,83,'+(0.20+Math.random()*0.26)+')'
        :'rgba(130,175,255,'+(0.24+Math.random()*0.3)+')';
      ctx.lineWidth=5+Math.random()*10;ctx.beginPath();
      const a0=Math.random()*6.28;
      ctx.arc(cx,cy,Math.max(5,R-ring*9),a0,a0+2.4+Math.random()*2.6);ctx.stroke();}}
  for(let i=0;i<900;i++){ctx.fillStyle='rgba(255,246,210,'+
    (0.25+Math.random()*0.75)+')';
    const r=Math.random()<0.04?2.4:1.1;
    ctx.beginPath();ctx.arc(Math.random()*s,Math.random()*s*0.8,r,0,7);ctx.fill();}
},1,1);}
function flameTex(){return makeTex(64,(ctx,s)=>{
  const g=ctx.createRadialGradient(s/2,s*0.62,2,s/2,s*0.55,s*0.5);
  g.addColorStop(0,'rgba(255,252,220,1)');
  g.addColorStop(0.35,'rgba(255,196,80,.95)');
  g.addColorStop(0.7,'rgba(240,110,30,.45)');
  g.addColorStop(1,'rgba(200,60,10,0)');
  ctx.fillStyle=g;ctx.beginPath();
  ctx.ellipse(s/2,s*0.52,s*0.3,s*0.46,0,0,7);ctx.fill();
},1,1);}
function glowTex(){return makeTex(128,(ctx,s)=>{
  const g=ctx.createRadialGradient(s/2,s/2,2,s/2,s/2,s/2);
  g.addColorStop(0,'rgba(255,244,200,.9)');
  g.addColorStop(0.4,'rgba(255,214,120,.32)');
  g.addColorStop(1,'rgba(255,200,90,0)');
  ctx.fillStyle=g;ctx.fillRect(0,0,s,s);
},1,1);}
function buildWorld3D(){
  const canvas=wEl('world3dCanvas'), stage=wEl('worldStage');
  const renderer=new THREE.WebGLRenderer({canvas,antialias:true});
  renderer.shadowMap.enabled=true;
  renderer.shadowMap.type=THREE.PCFSoftShadowMap;
  renderer.toneMapping=THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure=0.94; // cinematic: deeper blacks
  if(renderer.outputEncoding!==undefined)
    renderer.outputEncoding=THREE.sRGBEncoding;
  canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();
    toast('⚠️ WebGL context lost — falling back to 2D.',4000);
    W3.ready=false;setWorldMode('2d');});
  const scene=new THREE.Scene();
  scene.fog=new THREE.FogExp2(0x0a1233,0.0082); // atmosphere depth
  const camera=new THREE.PerspectiveCamera(52,1.6,0.1,460);
  W3.renderer=renderer;W3.scene=scene;W3.camera=camera;
  // ---- lights: moonlight key + indigo hemisphere + warm lamps ----
  const hemi=new THREE.HemisphereLight(0x4a63c8,0x2a1808,0.36); // low fill = contrast
  scene.add(hemi);
  const moon=new THREE.DirectionalLight(0xaec6ff,1.55); // cool key
  moon.position.set(-38,52,-30);moon.castShadow=true;
  moon.shadow.mapSize.set(2048,2048); // HQ (68m frustum: 2048 is plenty)
  moon.shadow.camera.left=-34;moon.shadow.camera.right=34;
  moon.shadow.camera.top=34;moon.shadow.camera.bottom=-34;
  moon.shadow.camera.far=160;moon.shadow.bias=-0.0006;
  scene.add(moon);scene.add(moon.target);W3.moon=moon;
  const amb=new THREE.AmbientLight(0x1c2a66,0.10);scene.add(amb);
  // ---- materials (procedural textures, warm granite vs indigo) ----
  const _graniteT=graniteTex(6,6),_floorT=graniteTex(30,30),
    _wallT=stoneTex('#5c4a34','#241a10',8,2),
    _wallDarkT=stoneTex('#463722','#1c130a',8,2),_vimanaT=vimanaTex();
  const M={
    granite:new THREE.MeshStandardMaterial({map:_graniteT,bumpMap:_graniteT,bumpScale:1.1,roughnessMap:_graniteT,roughness:0.62,metalness:0.08,envMapIntensity:0.7,color:0xd8c8b0}),
    floor:new THREE.MeshStandardMaterial({map:_floorT,bumpMap:_floorT,bumpScale:0.4,roughnessMap:_floorT,roughness:0.30,metalness:0.22,envMapIntensity:0.5,color:0xe6cf9f}),
    wall:new THREE.MeshStandardMaterial({map:_wallT,bumpMap:_wallT,bumpScale:1.5,roughnessMap:_wallT,roughness:0.9,envMapIntensity:0.35,color:0xcdbb9c}),
    wallDark:new THREE.MeshStandardMaterial({map:_wallDarkT,bumpMap:_wallDarkT,bumpScale:0.9,roughness:0.92}),
    vimana:new THREE.MeshStandardMaterial({map:_vimanaT,bumpMap:_vimanaT,bumpScale:2.2,roughnessMap:_vimanaT,roughness:0.85,envMapIntensity:0.45,color:0xd6c4a2}),
    sand:new THREE.MeshStandardMaterial({map:sandTex(16,16),roughness:1}),
    grass:new THREE.MeshStandardMaterial({map:grassTex(18,18),roughness:1}),
    plaza:new THREE.MeshStandardMaterial({map:graniteTex(20,20),bumpMap:_graniteT,bumpScale:0.3,roughness:0.42,metalness:0.14,envMapIntensity:0.4,color:0xcbb28a}),
    gold:new THREE.MeshStandardMaterial({color:0xe8b44d,roughness:0.24,metalness:0.92,emissive:0x553306,emissiveIntensity:0.7}),
    brass:new THREE.MeshStandardMaterial({color:0xa8742c,roughness:0.4,metalness:0.8}),
    red:new THREE.MeshStandardMaterial({color:0x8e1620,roughness:0.58,emissive:0x1c0206}),
    cream:new THREE.MeshStandardMaterial({color:0xf6eed6,roughness:0.72}),
    skin:new THREE.MeshStandardMaterial({color:0x8a5a34,roughness:0.38,metalness:0.04,envMapIntensity:0.8}),
    hair:new THREE.MeshStandardMaterial({color:0x140f0c,roughness:0.9}),
    leaf:new THREE.MeshStandardMaterial({color:0x1f5130,roughness:0.95,side:THREE.DoubleSide}),
    trunk:new THREE.MeshStandardMaterial({color:0x4c3a26,roughness:1}),
    water:new THREE.MeshStandardMaterial({color:0x0e2c5e,roughness:0.06,metalness:0.78,transparent:true,opacity:0.94,emissive:0x06163a,envMapIntensity:1.0}),
    wood:new THREE.MeshStandardMaterial({color:0x5a4028,roughness:0.95}),
  };
  W3.M=M;
  // CC0 PBR granite/stone (Poly Haven, 1K): real scanned stone replaces
  // canvas texture on pillars/floors/vimana/walls when loaded.
  (function loadPBR(){
    const tl=new THREE.TextureLoader();
    const tex=(name,rx,ry,srgb)=>{const t=tl.load('/static/textures/'+name);
      t.wrapS=t.wrapT=THREE.RepeatWrapping;t.repeat.set(rx,ry);
      t.anisotropy=8;if(srgb)t.encoding=THREE.sRGBEncoding;return t;};
    const apply=(mat,diff,nor,color,rough)=>{
      if(diff){mat.map=diff;mat.bumpMap=null;}
      if(nor){mat.normalMap=nor;mat.normalScale=new THREE.Vector2(0.9,0.9);}
      if(color)mat.color.setHex(color);
      if(rough!==undefined)mat.roughness=rough;
      mat.roughnessMap=null;mat.needsUpdate=true;};
    apply(M.granite,tex('granite-wall-diff.jpg',3,3,true),
      tex('granite-wall-nor.jpg',3,3),0xbfae94,0.72);
    apply(M.floor,tex('granite-tile-diff.jpg',18,18,true),
      tex('granite-tile-nor.jpg',18,18),0xd8c4a0,0.34);
    apply(M.plaza,tex('stone-floor-diff.jpg',14,14,true),null,0xc4b090,0.55);
    apply(M.wall,tex('sandstone-diff.jpg',6,2,true),
      tex('sandstone-nor.jpg',6,2),0xb8a888,0.9);
    apply(M.vimana,tex('granite-wall-diff.jpg',5,5,true),
      tex('granite-wall-nor.jpg',5,5),0xcbb894,0.82);
    W3.pbrLoaded=true;
  })();
  const box=(w,h,d,mat,x,y,z,parent)=>{
    const m=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),mat);
    m.position.set(x,y,z);m.castShadow=true;m.receiveShadow=true;
    (parent||scene).add(m);return m;};
  const cyl=(rt,rb,h,mat,x,y,z,parent,seg)=>{
    const m=new THREE.Mesh(new THREE.CylinderGeometry(rt,rb,h,seg||12),mat);
    m.position.set(x,y,z);m.castShadow=true;m.receiveShadow=true;
    (parent||scene).add(m);return m;};
  W3.box=box;W3.cyl=cyl;
  // ---- ground zones (px rect -> metres) ----
  function ground(px,py,pw,ph,mat,y){
    const m=new THREE.Mesh(new THREE.PlaneGeometry(pw*0.04,ph*0.04),mat);
    m.rotation.x=-Math.PI/2;
    m.position.set(w3x(px+pw/2),y||0,w3z(py+ph/2));
    m.receiveShadow=true;scene.add(m);return m;
  }
  ground(0,0,2800,1400,M.grass,-0.06);            // base
  ground(80,250,680,800,M.floor,0);               // mandapam polished floor
  ground(760,150,740,1100,M.plaza,0);             // courtyard
  ground(1500,450,550,800,M.plaza,0);             // plaza
  ground(2050,150,400,1100,M.sand,0);             // beach sand
  ground(760,150,740,1100,M.grass,-0.03);
  // processional path plaza->beach
  ground(1500,660,560,80,M.plaza,0.012);
  // ---- sky dome: Van Gogh swirls + crescent moon + stars ----
  // DYNAMIC Van Gogh sky: domain-warped swirl shader, live wallpaper.
  // Swirls flow/rotate slowly, stars twinkle+drift, cloud bands cross.
  W3.skyUniforms={uTime:{value:0},uQuality:{value:1},
    uReduced:{value:0}};
  const skyMat=new THREE.ShaderMaterial({
    uniforms:W3.skyUniforms,side:THREE.BackSide,fog:false,depthWrite:false,
    vertexShader:'varying vec3 vDir;void main(){vDir=normalize(position);'+
      'gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}',
    fragmentShader:[
    'varying vec3 vDir;uniform float uTime;uniform float uQuality;',
    'uniform float uReduced;',
    'float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}',
    'float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);',
    ' return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),',
    ' mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}',
    'float fbm(vec2 p){float v=0.0,a=0.55;',
    ' for(int i=0;i<5;i++){v+=a*noise(p);p=p*2.03+vec2(17.3,9.1);a*=0.55;}',
    ' return v;}',
    'void main(){',
    ' vec3 d=normalize(vDir);',
    ' float t=uReduced>0.5?0.0:uTime;',
    ' float horizon=smoothstep(-0.08,0.55,d.y);',
    ' vec2 uv=vec2(atan(d.z,d.x)*1.6,d.y*2.6);',
    // slow rotation of the whole painted sky + flowing domain warp
    ' float rot=t*0.006;float cs=cos(rot),sn=sin(rot);',
    ' vec2 rp=mat2(cs,-sn,sn,cs)*uv;',
    ' vec2 warp=vec2(fbm(rp*1.7+vec2(t*0.016,t*0.006)),',
    '                fbm(rp*1.7+vec2(5.2-t*0.011,1.3+t*0.008)));',
    ' float swirl=fbm(rp*2.1+warp*2.6+vec2(t*0.012,-t*0.005));',
    ' float bands=0.5+0.5*sin((rp.x+warp.x*3.2)*4.2+t*0.05);',
    ' vec3 deep=vec3(0.020,0.050,0.24);',
    ' vec3 indigo=vec3(0.07,0.17,0.62);',
    ' vec3 azure=vec3(0.20,0.42,0.95);',
    ' vec3 gold=vec3(0.98,0.76,0.30);',
    ' vec3 col=mix(deep,indigo,smoothstep(0.25,0.75,swirl));',
    ' col=mix(col,azure,smoothstep(0.55,0.92,swirl)*0.75);',
    ' col+=gold*pow(smoothstep(0.58,0.98,swirl),2.6)*0.85;',
    ' col+=vec3(0.45,0.62,1.0)*pow(bands,5.0)*0.30;',
    // spiral star-orbs: bright painted whorls that slowly breathe
    ' float orb=pow(max(0.0,sin(rp.x*2.4+warp.y*7.0+t*0.03)*',
    '   sin(rp.y*3.1-warp.x*6.0-t*0.02)),8.0);',
    ' col+=gold*orb*1.25;',
    // twinkling drifting stars (two layers, hash grid)
    ' for(int L=0;L<2;L++){',
    '  float sc=L==0?42.0:95.0;',
    '  vec2 sp=uv*sc+vec2(t*(L==0?0.05:0.11),t*0.012);',
    '  vec2 cell=floor(sp);vec2 f=fract(sp)-0.5;',
    '  float h=hash(cell+float(L)*37.0);',
    '  float tw=0.55+0.45*sin(t*(1.6+h*3.4)+h*40.0);',
    '  float star=smoothstep(0.16,0.0,length(f))*step(0.93,h)*tw;',
    '  col+=vec3(1.0,0.94,0.78)*star*(L==0?1.15:0.7);}',
    // slow cloud bands drifting (cross the moon region over time)
    ' float cloud=fbm(vec2(uv.x*1.3-t*0.020,uv.y*3.4+2.0));',
    ' col=mix(col,vec3(0.10,0.15,0.38),smoothstep(0.58,0.9,cloud)*0.34);',
    ' col=mix(vec3(0.05,0.07,0.20),col,horizon);',
    ' gl_FragColor=vec4(col,1.0);}'
    ].join('\n')});
  const sky=new THREE.Mesh(new THREE.SphereGeometry(300,40,24),skyMat);
  sky.position.set(0,10,0);scene.add(sky);W3.sky=sky;W3.skyMat=skyMat;
  const starGeo=new THREE.BufferGeometry();const sp=[];
  for(let i=0;i<2600;i++){const th=Math.random()*6.283,ph=Math.acos(1-Math.random()*0.92);
    const R=285;sp.push(R*Math.sin(ph)*Math.cos(th),R*Math.cos(ph)+6,R*Math.sin(ph)*Math.sin(th));}
  starGeo.setAttribute('position',new THREE.Float32BufferAttribute(sp,3));
  const stars=new THREE.Points(starGeo,new THREE.PointsMaterial({
    color:0xfff2c4,size:1.35,sizeAttenuation:false,transparent:true,opacity:0.95,fog:false}));
  scene.add(stars);W3.stars=stars;
  // crescent moon sprite (canvas) + halo, high north-west like concepts
  const moonTex=makeTex(256,(ctx,s)=>{
    ctx.clearRect(0,0,s,s);
    const g=ctx.createRadialGradient(s/2,s/2,10,s/2,s/2,s/2);
    g.addColorStop(0,'rgba(255,240,190,.55)');g.addColorStop(1,'rgba(255,240,190,0)');
    ctx.fillStyle=g;ctx.fillRect(0,0,s,s);
    ctx.fillStyle='#fdf3c8';ctx.beginPath();ctx.arc(s/2,s/2,s*0.30,0,7);ctx.fill();
    ctx.globalCompositeOperation='destination-out';
    ctx.beginPath();ctx.arc(s*0.63,s*0.42,s*0.27,0,7);ctx.fill();
  },1,1);
  const moonSpr=new THREE.Sprite(new THREE.SpriteMaterial({map:moonTex,
    transparent:true,fog:false,depthWrite:false}));
  moonSpr.scale.set(64,64,1);moonSpr.position.set(-120,118,-210);
  scene.add(moonSpr);W3.moonSpr=moonSpr;
  // image-based lighting: PMREM from the painted sky -> granite/floor/
  // water/gold pick up indigo+gold reflections instead of flat shading
  try{
    const pmrem=new THREE.PMREMGenerator(renderer);
    const envScene=new THREE.Scene();
    envScene.add(new THREE.Mesh(new THREE.SphereGeometry(50,24,16),skyMat));
    scene.environment=pmrem.fromScene(envScene,0.04).texture;
    pmrem.dispose();
  }catch(e){/* env reflections are enhancement only */}
  // shooting star (occasional streak)
  const shootGeo=new THREE.BufferGeometry().setFromPoints(
    [new THREE.Vector3(0,0,0),new THREE.Vector3(-16,-5,0)]);
  W3.shoot=new THREE.Line(shootGeo,new THREE.LineBasicMaterial({
    color:0xfff6d8,transparent:true,opacity:0,fog:false}));
  scene.add(W3.shoot);W3.shootT=6;
  // ---- architecture helpers ----
  function wallRun(px,py,pw,ph,h,mat){
    return box(pw*0.04,h,ph*0.04,mat||M.wall,w3x(px+pw/2),h/2,w3z(py+ph/2));
  }
  function pillar(px,py,h){
    const g=new THREE.Group();g.position.set(w3x(px),0,w3z(py));
    box(1.15,0.5,1.15,M.wallDark,0,0.25,0,g);                 // base
    cyl(0.34,0.42,h-1.5,M.granite,0,(h-1.5)/2+0.5,0,g,10);   // shaft
    cyl(0.52,0.36,0.42,M.wallDark,0,h-0.72,0,g,10);           // capital
    box(1.05,0.34,1.05,M.wallDark,0,h-0.32,0,g);              // abacus
    // carved band rings
    for(const ry of [1.2,h*0.55]){const ring=new THREE.Mesh(
      new THREE.TorusGeometry(0.43,0.07,8,18),M.wallDark);
      ring.rotation.x=Math.PI/2;ring.position.y=ry;ring.castShadow=true;g.add(ring);}
    scene.add(g);return g;
  }
  function vimana(px,py,baseW,tiers,tierH){
    const g=new THREE.Group();g.position.set(w3x(px),0,w3z(py));
    box(baseW*1.24,1.1,baseW*1.24,M.wallDark,0,0.55,0,g);     // plinth
    let w=baseW,y=1.1;
    for(let i=0;i<tiers;i++){
      const h=tierH*(1-i*0.045);
      const tier=box(w,h,w,M.vimana,0,y+h/2,0,g);
      box(w*1.07,0.34,w*1.07,M.wallDark,0,y+h+0.15,0,g);      // cornice
      // corner finials (kudu arches feel)
      for(const sx of[-1,1])for(const sz of[-1,1]){
        const f=cyl(0.02,w*0.055,h*0.5,M.wallDark,sx*w*0.47,y+h*0.72,sz*w*0.47,g,6);}
      if(tiers>=10){const n=Math.max(3,Math.floor(w/1.5));
        for(let k=0;k<n;k++){const fx=(k/(n-1)-0.5)*w*0.82;
          const fig=cyl(0.02,0.16,h*0.52,M.wallDark,fx,y+h*0.42,w/2+0.06,g,6);
          const hd=new THREE.Mesh(new THREE.SphereGeometry(0.13,8,6),M.wallDark);
          hd.position.set(fx,y+h*0.74,w/2+0.06);g.add(hd);
          const arch2=new THREE.Mesh(new THREE.TorusGeometry(0.24,0.045,6,14,Math.PI),M.wallDark);
          arch2.position.set(fx,y+h*0.72,w/2+0.05);g.add(arch2);}}
      y+=h+0.3;w*=0.845;
    }
    // griva + sikhara dome + gold stupi
    cyl(w*0.62,w*0.78,0.9,M.wallDark,0,y+0.45,0,g,8);
    const dome=new THREE.Mesh(new THREE.SphereGeometry(w*0.66,18,12,0,6.29,0,1.65),M.vimana);
    dome.position.y=y+0.85;dome.castShadow=true;g.add(dome);
    cyl(0.02,0.3,1.7,M.gold,0,y+0.85+w*0.62+0.7,0,g,8);
    const orb=new THREE.Mesh(new THREE.SphereGeometry(0.34,12,10),M.gold);
    orb.position.y=y+0.85+w*0.62+0.35;g.add(orb);
    scene.add(g);return g;
  }
  function shrine(px,py,scale,roofMat){
    const g=new THREE.Group();g.position.set(w3x(px),0,w3z(py));
    const s=scale||1;
    box(3.4*s,0.5,3.4*s,M.wallDark,0,0.25,0,g);
    for(const sx of[-1.35,1.35])for(const sz of[-1.35,1.35])
      cyl(0.16*s,0.2*s,2.5*s,M.granite,sx*s,1.75,sz*s,g,8);
    box(3.9*s,0.35,3.9*s,roofMat||M.wallDark,0,3.15*s,0,g);
    const cap=cyl(0.05,2.2*s,1.1*s,M.vimana,0,3.85*s,0,g,4);
    cap.rotation.y=Math.PI/4;
    cyl(0.02,0.16,0.7,M.gold,0,4.7*s,0,g,6);
    scene.add(g);return g;
  }
  // ---- mandapam: walls, pillars, roof beams, sanctum glow ----
  wallRun(80,250,680,26,7.5);wallRun(80,1024,680,26,7.5);
  wallRun(80,250,26,800,7.5);
  wallRun(734,250,26,390,7.5);wallRun(734,760,26,290,7.5);
  for(const p of PILLARS)pillar(p.x,p.y,7.2);
  // roof slabs with skylight gaps so moonlight + sky peek in
  for(let i=0;i<5;i++)box(27.2,0.4,3.4,M.wallDark,w3x(420),7.6,w3z(330+i*150));
  for(const bx of [200,420,640])box(0.7,0.55,32,M.wood,w3x(bx),7.25,w3z(650));
  // sanctum (west end): gold doorway glow like concept 1
  const sanctum=new THREE.Group();sanctum.position.set(w3x(420),0,w3z(345));
  box(7.2,5.6,3.6,M.vimana,0,2.8,0,sanctum);
  box(7.8,0.5,4.2,M.wallDark,0,5.85,0,sanctum);
  const doorGlow=new THREE.Mesh(new THREE.PlaneGeometry(1.9,3.4),
    new THREE.MeshBasicMaterial({color:0xd99a3e}));
  doorGlow.position.set(0,1.9,1.83);sanctum.add(doorGlow);
  const halo=new THREE.Sprite(new THREE.SpriteMaterial({map:glowTex(),
    transparent:true,depthWrite:false,opacity:0.38}));
  halo.scale.set(6,6,1);halo.position.set(0,2.4,2.6);sanctum.add(halo);
  const sanctumLight=new THREE.PointLight(0xffb84d,0.95,22,1.6);
  sanctumLight.position.set(0,2.6,3.4);sanctum.add(sanctumLight);
  // deity silhouette glow figure (abstract, respectful: light form)
  const form=new THREE.Mesh(new THREE.ConeGeometry(0.55,2.1,10),
    new THREE.MeshBasicMaterial({color:0xc9a24e}));
  form.position.set(0,1.55,1.9);sanctum.add(form);
  scene.add(sanctum);W3.sanctumLight=sanctumLight;
  // hanging brass lamps in hall
  W3.hangLamps=[];
  for(const hx of [260,420,580])for(const hy of [560,820]){
    const g=new THREE.Group();g.position.set(w3x(hx),7.2,w3z(hy));
    cyl(0.02,0.02,2.2,M.brass,0,-1.1,0,g,5);
    cyl(0.42,0.14,0.34,M.brass,0,-2.35,0,g,10);
    scene.add(g);W3.hangLamps.push(g);
  }
  // ---- courtyard: precinct walls, tank, Nandi, grand vimana ----
  wallRun(760,150,740,24,4.6);wallRun(760,1176,740,24,4.6);
  wallRun(1476,150,24,490,4.6);wallRun(1476,760,24,440,4.6);
  // cloister pillars along courtyard walls
  for(let i=0;i<9;i++){pillar(830+i*78,215,4.4);pillar(830+i*78,1115,4.4);}
  // temple tank: stepped rim + animated water
  const tank=new THREE.Group();tank.position.set(w3x(1210),0,w3z(515));
  box(11.4,0.7,7.6,M.wallDark,0,0.1,0,tank);
  box(10.6,0.5,6.8,M.wall,0,0.32,0,tank);
  const tankWater=new THREE.Mesh(new THREE.PlaneGeometry(9.8,6.0,24,14),M.water);
  tankWater.rotation.x=-Math.PI/2;tankWater.position.y=0.52;
  tankWater.receiveShadow=true;tank.add(tankWater);
  scene.add(tank);W3.tankWater=tankWater;
  // lotus pads
  for(let i=0;i<14;i++){const pad=new THREE.Mesh(
    new THREE.CircleGeometry(0.22+Math.random()*0.2,10),
    new THREE.MeshStandardMaterial({color:0x2c6b3a,roughness:0.8}));
    pad.rotation.x=-Math.PI/2;
    pad.position.set(w3x(1210)+(Math.random()-0.5)*8.6,0.56,
      w3z(515)+(Math.random()-0.5)*5);scene.add(pad);}
  // Nandi under a pillared mandapa (concept 2 left)
  shrine(985,790,1.5);
  const nandi=new THREE.Group();nandi.position.set(w3x(985),0.75,w3z(790));nandi.scale.setScalar(1.22);
  box(3.6,0.7,2.2,M.wallDark,0,-0.35,0,nandi);
  const nandiMat=new THREE.MeshStandardMaterial({color:0x5e564a,roughness:0.85,metalness:0.05,envMapIntensity:0.1});
  const nBody=new THREE.Mesh(new THREE.SphereGeometry(1.05,16,12),nandiMat);
  nBody.scale.set(1.45,0.92,0.95);nBody.position.y=0.75;
  nBody.castShadow=true;nandi.add(nBody);
  const nHead=new THREE.Mesh(new THREE.SphereGeometry(0.55,14,10),nandiMat);
  nHead.scale.set(1.15,0.9,0.85);nHead.position.set(1.55,1.15,0);
  nHead.castShadow=true;nandi.add(nHead);
  const snout=box(0.55,0.42,0.6,nandiMat,2.05,0.98,0,nandi);
  for(const sz of[-0.42,0.42]){
    const horn=cyl(0.02,0.09,0.85,M.cream,1.45,1.78,sz,nandi,7);
    horn.rotation.x=sz>0?-0.5:0.5;
    const ear=new THREE.Mesh(new THREE.SphereGeometry(0.22,8,6),M.granite);
    ear.scale.set(0.5,0.35,1);ear.position.set(1.3,1.32,sz*1.35);nandi.add(ear);
    const legF=cyl(0.17,0.2,0.85,M.granite,1.0,0.28,sz*1.15,nandi,8);
    legF.rotation.z=1.25;
    const legB=cyl(0.18,0.21,0.85,M.granite,-1.05,0.28,sz*1.15,nandi,8);
    legB.rotation.z=1.25;
  }
  const hump=new THREE.Mesh(new THREE.SphereGeometry(0.52,12,9),nandiMat);
  hump.position.set(0.75,1.62,0);hump.castShadow=true;nandi.add(hump);
  const bell=new THREE.Mesh(new THREE.SphereGeometry(0.16,10,8),M.gold);
  bell.position.set(1.62,0.55,0);nandi.add(bell);
  for(let i=0;i<18;i++){const a=i/18*Math.PI*2;
    const gb=new THREE.Mesh(new THREE.SphereGeometry(0.075,8,6),
      i%3?clothMat(0xfdf6e0,0.9):clothMat(0xb01e28,0.8));
    gb.position.set(1.45+Math.sin(a)*0.18,0.95-Math.cos(a)*0.52,Math.sin(a)*0.55);
    nandi.add(gb);}
  const nCloth=box(1.7,0.14,1.25,clothMat(0x8e1620,0.7),-0.35,1.62,0,nandi);
  scene.add(nandi);
  // crimson Chola banners with Tamil (grandeur concept)
  const bannerTex=makeTex(256,(ctx,sz)=>{ctx.fillStyle='#7a1220';ctx.fillRect(0,0,sz,sz);
    ctx.strokeStyle='#f6c453';ctx.lineWidth=8;ctx.strokeRect(12,12,sz-24,sz-24);
    ctx.fillStyle='#f6c453';ctx.beginPath();ctx.arc(sz/2,86,44,0,7);ctx.stroke();
    ctx.font='700 44px "Noto Sans Tamil",sans-serif';ctx.textAlign='center';ctx.fillStyle='#ffe9a8';
    ctx.fillText('சோழ',sz/2,102);ctx.font='700 34px sans-serif';
    ctx.fillText('தஞ்சை',sz/2,180);ctx.fillText('பெருவுடையார்',sz/2,226);},1,1);
  for(const [bx,by] of [[920,860],[1380,860],[1150,980],[1750,620]]){
    const bg=new THREE.Group();bg.position.set(w3x(bx),0,w3z(by));
    cyl(0.05,0.07,6.4,M.wood,0,3.2,0,bg,8);
    const ban=new THREE.Mesh(new THREE.PlaneGeometry(1.7,2.6),
      new THREE.MeshStandardMaterial({map:bannerTex,side:THREE.DoubleSide,roughness:0.85}));
    ban.position.set(0.88,4.7,0);ban.castShadow=true;bg.add(ban);
    const fin=new THREE.Mesh(new THREE.SphereGeometry(0.14,10,8),M.gold);
    fin.position.y=6.55;bg.add(fin);scene.add(bg);}
  // GRAND VIMANA north courtyard — the vista anchor (concepts 1+2)
  vimana(1150,300,16.5,13,2.55);
  // smaller shrine towers flanking
  vimana(855,300,6.4,8,1.6);vimana(1445,300,6.4,8,1.6);
  // sanctum tower over mandapam west (seen from plaza over roof)
  vimana(300,345,8.2,10,1.9);
  // ---- gopuram gateway at courtyard east gate ----
  const gop=new THREE.Group();gop.position.set(w3x(1500),0,w3z(700));
  for(const sz of[-3.1,3.1])box(2.6,9.5,3.4,M.vimana,0,4.75,sz,gop);
  box(2.8,1.0,9.8,M.wallDark,0,9.9,0,gop);
  let gw=8.6,gy=10.4;
  for(let i=0;i<5;i++){box(2.5,1.55,gw,M.vimana,0,gy+0.78,0,gop);
    box(2.7,0.3,gw*1.04,M.wallDark,0,gy+1.68,0,gop);gy+=1.85;gw*=0.82;}
  for(let i=-2;i<=2;i++)cyl(0.02,0.22,1.1,M.gold,0,gy+0.5,i*1.5,gop,6);
  scene.add(gop);
  // plaza backdrop temple silhouette wall + distant hills
  wallRun(1500,150,550,26,3.6);
  for(let i=0;i<7;i++){const hill=new THREE.Mesh(
    new THREE.ConeGeometry(26+Math.random()*22,13+Math.random()*9,7),
    new THREE.MeshStandardMaterial({color:0x16224f,roughness:1}));
    hill.position.set(-70+i*34,4,-72-Math.random()*22);scene.add(hill);}
  // ---- beach: ocean, boats, lighthouse, palms ----
  const oceanGeo=new THREE.PlaneGeometry(64,120,42,42);
  // FFT-look ocean shader: layered normal waves, depth colour,
  // moon-glitter specular path, foam crests (awesome-ai-games style)
  W3.oceanUniforms={uTime:{value:0}};
  const oceanMat=new THREE.ShaderMaterial({
    uniforms:W3.oceanUniforms,transparent:true,fog:false,
    vertexShader:[
    'varying vec3 vWorld;uniform float uTime;',
    'void main(){vec3 p=position;',
    ' p.z+=sin(p.x*0.55+uTime*1.15)*0.16+sin(p.y*0.42-uTime*0.85)*0.13',
    '      +sin((p.x+p.y)*0.23+uTime*0.55)*0.20;',
    ' vec4 wp=modelMatrix*vec4(p,1.0);vWorld=wp.xyz;',
    ' gl_Position=projectionMatrix*viewMatrix*wp;}'].join('\n'),
    fragmentShader:[
    'varying vec3 vWorld;uniform float uTime;',
    'float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}',
    'float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);',
    ' return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),',
    ' mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}',
    'void main(){',
    ' vec2 p=vWorld.xz;',
    ' float n1=noise(p*1.35+vec2(uTime*0.55,uTime*0.32));',
    ' float n2=noise(p*3.4-vec2(uTime*0.8,uTime*0.45));',
    ' float n3=noise(p*8.5+vec2(-uTime*1.4,uTime*0.9));',
    ' vec3 deep=vec3(0.012,0.07,0.24);',
    ' vec3 shallow=vec3(0.05,0.24,0.52);',
    ' vec3 col=mix(deep,shallow,n1*0.65+n2*0.35);',
    ' col+=vec3(0.10,0.20,0.55)*pow(n2,3.0)*0.8;',
    ' float sparkle=pow(n3,9.0)*1.1+pow(n2,12.0)*0.9;',
    ' col+=vec3(1.0,0.86,0.55)*sparkle;',
    ' float foam=smoothstep(0.78,0.95,n1*0.6+n2*0.55);',
    ' col=mix(col,vec3(0.82,0.92,1.0),foam*0.5);',
    ' gl_FragColor=vec4(col,0.97);}'].join('\n')});
  const ocean=new THREE.Mesh(oceanGeo,oceanMat);
  ocean.rotation.x=-Math.PI/2;ocean.position.set(w3x(2450)+30,0.14,0);
  ocean.receiveShadow=true;scene.add(ocean);W3.ocean=ocean;
  W3.oceanBase=oceanGeo.attributes.position.array.slice();
  // moon-glitter lane: additive sparkle points on water
  const glitGeo=new THREE.BufferGeometry();const gp=[];
  for(let i=0;i<700;i++)gp.push(w3x(2450)+2+Math.random()*46,0.24,
    (Math.random()-0.5)*52*(0.35+Math.random()*0.65));
  glitGeo.setAttribute('position',new THREE.Float32BufferAttribute(gp,3));
  W3.glitter=new THREE.Points(glitGeo,new THREE.PointsMaterial({
    color:0xffe9b0,size:0.13,map:glowTex(),transparent:true,opacity:0.5,alphaTest:0.01,
    blending:THREE.AdditiveBlending,depthWrite:false}));
  scene.add(W3.glitter);
  // foam edge
  const foam=new THREE.Mesh(new THREE.PlaneGeometry(1.6,56),
    new THREE.MeshBasicMaterial({color:0xdff2ff,transparent:true,opacity:0.5}));
  foam.rotation.x=-Math.PI/2;foam.position.set(w3x(2442),0.2,0);
  scene.add(foam);W3.foam=foam;
  function boat(px,py,rot,s){
    const g=new THREE.Group();g.position.set(w3x(px),0.25,w3z(py));
    g.rotation.y=rot;const sc=s||1;g.scale.setScalar(sc);
    const hull=new THREE.Mesh(new THREE.CylinderGeometry(0.9,0.35,4.6,8,1),
      M.wood);hull.rotation.z=Math.PI/2;hull.scale.set(1,1,0.62);
    hull.position.y=0.35;hull.castShadow=true;g.add(hull);
    box(4.4,0.16,1.15,M.wood,0,0.82,0,g);
    cyl(0.05,0.07,3.6,M.wood,-0.3,2.4,0,g,6);
    const sail=new THREE.Mesh(new THREE.PlaneGeometry(2.0,2.4),
      new THREE.MeshStandardMaterial({color:0xe8dcc0,side:THREE.DoubleSide,roughness:0.9}));
    sail.position.set(0.75,2.5,0);sail.rotation.y=0.25;g.add(sail);
    const lampSpr=new THREE.Sprite(new THREE.SpriteMaterial({map:glowTex(),
      transparent:true,depthWrite:false}));
    lampSpr.scale.set(2.2,2.2,1);lampSpr.position.set(2.1,1.3,0);g.add(lampSpr);
    scene.add(g);return g;
  }
  W3.boats=[boat(2560,430,0.5,1),boat(2620,860,-0.4,1.25),boat(2380,1120,0.9,0.85)];
  // lighthouse with rotating beam (concept 3)
  const lh=new THREE.Group();lh.position.set(w3x(2345),0,w3z(330));
  const lhBody=cyl(1.5,2.1,11,new THREE.MeshStandardMaterial({
    map:stoneTex('#cfc4ae','#5a4c38',4,3),roughness:0.85}),0,5.5,0,lh,14);
  for(const by of[3.4,6.8]){const band=cyl(1.78-(by*0.045),1.86-(by*0.045),1.15,M.red,0,by,0,lh,14);}
  cyl(1.85,1.85,0.4,M.wallDark,0,11.2,0,lh,14);
  const lampRoom=cyl(1.05,1.05,1.7,new THREE.MeshBasicMaterial({color:0xffd97a}),0,12.25,0,lh,10);
  const lhRoof=cyl(0.05,1.55,1.5,M.red,0,13.85,0,lh,12);
  const lhGlow=new THREE.Sprite(new THREE.SpriteMaterial({map:glowTex(),
    transparent:true,depthWrite:false}));
  lhGlow.scale.set(10,10,1);lhGlow.position.y=12.25;lh.add(lhGlow);
  const beamGeo=new THREE.ConeGeometry(3.4,42,18,1,true);
  beamGeo.translate(0,-21,0);beamGeo.rotateZ(Math.PI/2+0.09);
  const beam=new THREE.Mesh(beamGeo,new THREE.MeshBasicMaterial({
    color:0xffe6a8,transparent:true,opacity:0.20,
    blending:THREE.AdditiveBlending,depthWrite:false,side:THREE.DoubleSide}));
  const beamPivot=new THREE.Group();beamPivot.position.y=12.25;
  beamPivot.add(beam);lh.add(beamPivot);W3.beamPivot=beamPivot;
  const lhLight=new THREE.PointLight(0xffd97a,1.6,34,1.7);
  lhLight.position.y=12.25;lh.add(lhLight);
  scene.add(lh);
  // palms (swaying fronds) + trees
  W3.palms=[];
  function palm(px,py,s){
    const g=new THREE.Group();g.position.set(w3x(px),0,w3z(py));
    const sc=s||1;g.scale.setScalar(sc);
    let x=0,y=0;const lean=(Math.random()-0.5)*0.5;
    for(let i=0;i<5;i++){const seg=cyl(0.16-i*0.016,0.19-i*0.016,1.35,M.trunk,x,y+0.67,0,g,7);
      seg.rotation.z=lean*0.24;x+=lean*0.32;y+=1.28;}
    const crown=new THREE.Group();crown.position.set(x,y+0.15,0);g.add(crown);
    for(let i=0;i<9;i++){const frond=new THREE.Mesh(
      new THREE.PlaneGeometry(0.55,3.4,1,4),M.leaf);
      const pos=frond.geometry.attributes.position;
      for(let v=0;v<pos.count;v++){const vy=pos.getY(v);
        pos.setZ(v,-Math.pow((vy+1.7)/3.4,2)*1.25);}
      frond.geometry.computeVertexNormals();
      frond.position.y=0.1;frond.rotation.order='YXZ';
      frond.rotation.y=i/9*6.283;frond.rotation.x=-1.12;
      frond.translateY(1.55);frond.castShadow=true;crown.add(frond);}
    for(let i=0;i<5;i++){const nut=new THREE.Mesh(
      new THREE.SphereGeometry(0.17,8,7),M.trunk);
      nut.position.set((Math.random()-0.5)*0.5,-0.28,(Math.random()-0.5)*0.5);
      crown.add(nut);}
    scene.add(g);W3.palms.push({crown,ph:Math.random()*9});return g;
  }
  for(const [px,py,s] of [[2120,300,1.15],[2180,1150,1.25],[2280,560,1],
      [2080,900,1.1],[1980,300,1],[1980,1080,1.1],[1640,1080,1],
      [840,300,0.95],[1380,1150,1],[700,1150,0.9],[300,1150,0.9],
      [2400,700,1.2],[2350,1050,1.05]])palm(px,py,s);
  // flowering bushes + grass tufts (instanced)
  const bushGeo=new THREE.SphereGeometry(0.75,10,8);
  const bushMat=new THREE.MeshStandardMaterial({color:0x0a2012,roughness:1,envMapIntensity:0.02});
  const bushes=new THREE.InstancedMesh(bushGeo,bushMat,90);
  const dummy=new THREE.Object3D();let bi=0;
  const bushSpots=[[830,1080],[1450,240],[1560,1000],[1960,520],
    [650,1120],[900,240],[1600,480],[760,420]];
  for(let i=0;i<90;i++){const spot=bushSpots[i%bushSpots.length];
    dummy.position.set(w3x(spot[0]+(Math.random()-0.5)*190),0.26,
      w3z(spot[1]+(Math.random()-0.5)*150));
    const sc=0.45+Math.random()*0.8;dummy.scale.set(sc,sc*0.62,sc);
    dummy.rotation.y=Math.random()*6.28;dummy.updateMatrix();
    bushes.setMatrixAt(bi++,dummy.matrix);}
  scene.add(bushes);
  // red Chola banner near beach path (concept 3)
  const banner=new THREE.Group();banner.position.set(w3x(2160),0,w3z(620));
  cyl(0.06,0.08,5.2,M.wood,0,2.6,0,banner,7);
  const flagTex=makeTex(128,(ctx,s)=>{ctx.fillStyle='#8e1620';ctx.fillRect(0,0,s,s);
    ctx.fillStyle='#f6c453';ctx.font='bold 62px Georgia';ctx.textAlign='center';
    ctx.fillText('🐅',s/2,s*0.68);},1,1);
  const flag=new THREE.Mesh(new THREE.PlaneGeometry(1.9,1.35,8,4),
    new THREE.MeshStandardMaterial({map:flagTex,side:THREE.DoubleSide,roughness:0.9}));
  flag.position.set(1.0,4.35,0);banner.add(flag);scene.add(banner);
  W3.flag=flag;W3.flagBase=flag.geometry.attributes.position.array.slice();
  // ---- diya lamps: rows like concepts + heal lamps + light budget ----
  const fTex=flameTex(),gTex=glowTex();
  W3.flames=[];W3.lampLights=[];
  function diya(px,py,scale,stand){
    const g=new THREE.Group();g.position.set(w3x(px),0,w3z(py));
    const s=scale||1;
    if(stand){cyl(0.05,0.16,1.25,M.brass,0,0.62,0,g,8);
      cyl(0.24,0.08,0.18,M.brass,0,1.32,0,g,10);}
    const bowl=cyl(0.30*s,0.13*s,0.17*s,new THREE.MeshStandardMaterial({
      color:0x5e2f18,roughness:0.9}),0,(stand?1.48:0.1*s),0,g,10);
    const fl=new THREE.Sprite(new THREE.SpriteMaterial({map:fTex,
      transparent:true,depthWrite:false,blending:THREE.AdditiveBlending}));
    fl.scale.set(0.55*s,0.85*s,1);
    fl.position.y=(stand?1.48:0.1*s)+0.34*s;g.add(fl);
    const gl=new THREE.Sprite(new THREE.SpriteMaterial({map:gTex,
      transparent:true,depthWrite:false,opacity:0.5,
      blending:THREE.AdditiveBlending}));
    gl.scale.set(1.45*s,1.45*s,1);gl.position.y=fl.position.y;g.add(gl);
    scene.add(g);
    W3.flames.push({fl,gl,ph:Math.random()*9,s,g,x:g.position.x,z:g.position.z});
    return g;
  }
  // rows of small diyas along mandapam aisle + courtyard + path + beach
  for(let i=0;i<15;i++){diya(170+i*38,505,0.85);diya(170+i*38,955,0.85);}
  for(let i=0;i<12;i++){diya(820+i*58,600,0.8);diya(820+i*58,820,0.8);}
  for(let i=0;i<10;i++)diya(1560+i*62,655,0.85);
  for(let i=0;i<8;i++)diya(2120+i*38,760+i*46,0.95);
  for(const hx of [260,420,580])for(const hy of [560,820])
    diya(hx,hy,1.15,true);
  // heal lamps from world data (fallback fixed spots pre-login)
  const lampSpots=(W.data&&W.data.lamps)||
    [{x:420,y:820},{x:1120,y:700},{x:1750,y:820},{x:2380,y:820}];
  for(const l of lampSpots)diya(l.x,l.y,1.1,true);
  // real point lights: 7 key spots only (perf budget)
  for(const [lx,ly,i] of [[420,700,1.05],[1150,700,0.9],
      [1750,700,0.85],[2180,700,0.8],[420,430,0.95]]){
    const pl=new THREE.PointLight(0xffa845,i*0.55,15,1.8);
    pl.position.set(w3x(lx),2.1,w3z(ly));scene.add(pl);
    W3.lampLights.push({pl,base:i*0.55,ph:Math.random()*9});
  }
  function limb(r1,r2,len,mat){
    const g=new THREE.Group();
    const m=new THREE.Mesh(new THREE.CylinderGeometry(r1,r2,len,10),mat);
    m.position.y=-len/2;m.castShadow=true;g.add(m);return g;
  }
  // ---- PEOPLE: anatomical procedural characters (ADR 0012) ----
  // No licence-clean realistic model ships safely, so bodies are
  // sculpted from lathe muscle profiles + smooth-shaded forms:
  // correct proportions, faces (eyes/brows/nose/lips/ears/beard),
  // hands with fingers, feet with toes, folded cloth. Hero + NPCs
  // share one factory with role/skin/clothing variants.
  const skinTexC=makeTex(256,(ctx,s)=>{
    ctx.fillStyle='#ffffff';ctx.fillRect(0,0,s,s);
    for(let i=0;i<5200;i++){ctx.fillStyle='rgba(90,50,25,'+
      (0.03+Math.random()*0.08)+')';
      ctx.fillRect(Math.random()*s,Math.random()*s,1.6,1.6);}
    for(let i=0;i<260;i++){ctx.fillStyle='rgba(255,225,190,'+
      (0.04+Math.random()*0.07)+')';
      ctx.beginPath();ctx.arc(Math.random()*s,Math.random()*s,
        2+Math.random()*5,0,7);ctx.fill();}
  },2,2);
  function skinMat(tone){
    return new THREE.MeshStandardMaterial({color:tone,map:skinTexC,
      roughness:0.52,metalness:0.02,
      emissive:new THREE.Color(tone).multiplyScalar(0.10)});
  }
  function clothMat(hex,rough){
    const t=makeTex(128,(ctx,s)=>{
      ctx.fillStyle='#ffffff';ctx.fillRect(0,0,s,s);
      for(let x=0;x<s;x+=3){ctx.fillStyle='rgba(0,0,0,'+
        (0.04+((x/3)%2)*0.05)+')';ctx.fillRect(x,0,1.5,s);}
      for(let y=0;y<s;y+=3){ctx.fillStyle='rgba(255,255,255,0.05)';
        ctx.fillRect(0,y,s,1);}
    },3,3);
    return new THREE.MeshStandardMaterial({color:hex,map:t,
      roughness:rough===undefined?0.82:rough,side:THREE.DoubleSide});
  }
  // lathe profile: [[radius,y],...] bottom->top, smooth shaded
  function lathe(pts,mat,seg){
    const v=pts.map(p=>new THREE.Vector2(Math.max(0.001,p[0]),p[1]));
    const m=new THREE.Mesh(new THREE.LatheGeometry(v,seg||24),mat);
    m.castShadow=true;m.receiveShadow=true;return m;
  }
  function ball(r,mat,sx,sy,sz,x,y,z,parent){
    const m=new THREE.Mesh(new THREE.SphereGeometry(r,20,15),mat);
    m.scale.set(sx||1,sy||1,sz||1);m.position.set(x||0,y||0,z||0);
    m.castShadow=true;(parent||scene).add(m);return m;
  }
  // folded cloth skirt/dhoti: displaced cylinder with vertical folds
  function foldedCloth(rTop,rBot,h,mat,folds){
    const geo=new THREE.CylinderGeometry(rTop,rBot,h,56,6,true);
    const pos=geo.attributes.position;
    for(let i=0;i<pos.count;i++){
      const x=pos.getX(i),y=pos.getY(i),z=pos.getZ(i);
      const a=Math.atan2(z,x),r=Math.hypot(x,z);
      const f=1+Math.sin(a*(folds||14))*(0.045+0.05*(0.5-y/h));
      pos.setX(i,x*f);pos.setZ(i,z*f);}
    geo.computeVertexNormals();
    const m=new THREE.Mesh(geo,mat);m.castShadow=true;return m;
  }
  function buildHand(skin,side){
    const g=new THREE.Group();
    ball(0.042,skin,0.92,1.35,0.42,0,-0.045,0,g); // palm
    const lens=[0.062,0.075,0.070,0.052];
    for(let i=0;i<4;i++){
      const fx=(i-1.5)*0.021;
      const f=cyl(0.0085,0.0105,lens[i],skin,fx,-0.10-lens[i]/2,0.004,g,7);
      f.rotation.x=0.16;
      ball(0.0095,skin,1,1,1,fx,-0.105-lens[i],0.010,g);}
    const th=cyl(0.009,0.011,0.055,skin,side*0.045,-0.055,0.018,g,7);
    th.rotation.z=side*0.75;th.rotation.x=0.3;
    return g;
  }
  function buildFoot(skin){
    const g=new THREE.Group();
    ball(0.052,skin,0.92,0.55,2.15,0,-0.015,0.055,g); // foot body
    ball(0.045,skin,0.95,0.8,1,0,0.012,-0.045,g);    // heel/ankle
    for(let i=0;i<5;i++)
      ball(0.0135-(i*0.0016),skin,1,0.82,1.25,(i-2)*0.021,-0.032,0.165,g);
    return g;
  }
  function buildHead(o,skin){
    const g=new THREE.Group(); // origin at neck top
    const female=o.female, priest=o.role==='priest';
    // skull + jaw + cheeks (smooth, human proportions)
    ball(0.126,skin,0.88,1.13,0.96,0,0.115,0,g);
    ball(0.096,skin,0.86,0.92,0.88,0,0.028,0.018,g);       // jaw/chin
    ball(0.052,skin,1,0.9,0.8,-0.062,0.062,0.072,g);       // cheeks
    ball(0.052,skin,1,0.9,0.8,0.062,0.062,0.072,g);
    ball(0.045,skin,1.15,0.7,0.8,0,0.175,0.082,g);         // brow ridge
    // nose: bridge + tip + nostril base
    const nose=cyl(0.013,0.020,0.075,skin,0,0.098,0.118,g,9);
    nose.rotation.x=0.32;
    ball(0.021,skin,1.25,0.78,0.9,0,0.062,0.128,g);
    // eyes: white + iris + upper lid line; brows above
    const eyeW=new THREE.MeshStandardMaterial({color:0xf4ead8,roughness:0.25});
    const irisM=new THREE.MeshStandardMaterial({color:0x1c1008,roughness:0.15});
    for(const sx of[-1,1]){
      ball(0.0165,eyeW,1.25,0.82,0.62,sx*0.046,0.128,0.104,g);
      ball(0.0082,irisM,1,1,0.55,sx*0.046,0.128,0.118,g);
      const brow=box(0.052,0.009,0.012,M.hair,sx*0.048,0.162,0.108,g);
      brow.rotation.z=sx*-0.13;brow.rotation.y=sx*0.25;
      ball(0.026,skin,0.42,0.95,0.62,sx*0.112,0.108,0,g);  // ears
    }
    // lips
    const lipM=new THREE.MeshStandardMaterial({color:female?0x8e3a34:0x6e3a2e,
      roughness:0.55});
    ball(0.026,lipM,1.45,0.42,0.62,0,0.030,0.104,g);
    ball(0.022,lipM,1.3,0.5,0.6,0,0.016,0.100,g);
    if(o.beard){
      // moustache + shaped beard shell (not a blob)
      for(const sx of[-1,1]){
        const mo=ball(0.030,M.hair,1.5,0.42,0.6,sx*0.032,0.045,0.108,g);
        mo.rotation.z=sx*0.28;}
      const beard=lathe([[0.055,-0.075],[0.088,-0.03],[0.098,0.02],
        [0.082,0.055],[0.045,0.07]],M.hair,20);
      beard.scale.set(1,1,0.86);beard.position.set(0,0.01,0.028);g.add(beard);
    }
    if(priest){
      // shaved head + vibhuti tilak stripes on forehead
      const tilak=new THREE.MeshStandardMaterial({color:0xf2ead2,roughness:0.9});
      for(let i=0;i<3;i++)box(0.085,0.010,0.006,tilak,0,0.185-i*0.020,0.112,g);
      const kum=new THREE.MeshStandardMaterial({color:0xb01e28,roughness:0.8});
      ball(0.011,kum,1,1.3,0.5,0,0.168,0.117,g);
    }else if(o.role==='merchant'){
      // turban: stacked wrapped rings + knot
      const turbanM=clothMat(o.turban||0xe8dcc0,0.9);
      for(let i=0;i<3;i++){
        const ring=new THREE.Mesh(new THREE.TorusGeometry(
          0.118-i*0.012,0.034,10,24),turbanM);
        ring.rotation.x=Math.PI/2+(i-1)*0.10;
        ring.position.y=0.205+i*0.042;ring.castShadow=true;g.add(ring);}
      ball(0.055,turbanM,1,0.85,1,0.05,0.335,0.02,g);
      ball(0.125,M.hair,0.92,0.72,0.96,0,0.165,-0.012,g); // hair under turban
    }else{
      // hair cap swept back + bun (female) / topknot (male)
      const hairCap=ball(0.132,M.hair,0.92,1.10,0.99,0,0.135,-0.020,g);
      hairCap.scale.y=1.02;
      ball(0.118,skin,0.88,1.05,0.92,0,0.105,0.022,g); // face re-exposed
      if(female){
        ball(0.062,M.hair,1,0.95,1,0,0.155,-0.125,g);      // bun
        const braid=lathe([[0.030,-0.42],[0.042,-0.2],[0.048,0],
          [0.040,0.08]],M.hair,14);
        braid.position.set(0,0.10,-0.145);g.add(braid);    // braid
        for(let i=0;i<5;i++)ball(0.016,clothMat(0xf6eed6),
          1,1,1,(i-2)*0.030,0.205,-0.105,g);               // jasmine
      }else{
        ball(0.052,M.hair,1,0.9,1,0,0.285,-0.045,g);       // topknot
      }
    }
    if(o.hero){
      // long wavy hair to mid-back (design sheet) + Shaivite tilak
      const mane=lathe([[0.10,-0.52],[0.155,-0.30],[0.165,-0.05],
        [0.14,0.16],[0.10,0.26]],M.hair,20);
      mane.scale.set(1.05,1,0.72);mane.position.set(0,0.10,-0.085);g.add(mane);
      for(let i=0;i<7;i++){const sx=(i-3)*0.045;
        const strand=lathe([[0.012,-0.46],[0.026,-0.22],[0.030,0.02],
          [0.022,0.16]],M.hair,10);
        strand.position.set(sx,0.08,-0.145-Math.abs(i-3)*0.008);
        strand.rotation.z=(i-3)*0.05;g.add(strand);}
      for(const sx of[-1,1]){ // side locks over shoulders
        const lock=lathe([[0.016,-0.34],[0.034,-0.14],[0.038,0.06],
          [0.026,0.16]],M.hair,10);
        lock.position.set(sx*0.125,0.06,-0.02);g.add(lock);}
      const tilak=new THREE.MeshStandardMaterial({color:0xf2ead2,roughness:0.9});
      box(0.016,0.085,0.006,tilak,-0.020,0.185,0.112,g);
      box(0.016,0.085,0.006,tilak,0.020,0.185,0.112,g);
      const kum=new THREE.MeshStandardMaterial({color:0xb01e28,roughness:0.8});
      box(0.010,0.070,0.006,kum,0,0.178,0.114,g);
    }
    if(female){ // earrings + nose stud + bindi
      for(const sx of[-1,1])ball(0.014,M.gold,1,1.5,1,sx*0.118,0.055,0,g);
      ball(0.007,M.gold,1,1,1,-0.030,0.062,0.122,g);
      const bindi=new THREE.MeshStandardMaterial({color:0xb01e28,roughness:0.7});
      ball(0.009,bindi,1,1.25,0.5,0,0.168,0.116,g);
    }
    return g;
  }
  function buildPerson(o){
    o=o||{};
    const skin=skinMat(o.skin||0x7a4c2a);
    const female=!!o.female, child=!!o.child;
    const bulk=o.bulk||1; // muscle scale
    const g=new THREE.Group();
    const hips=new THREE.Group();hips.position.y=child?0.62:0.98;g.add(hips);
    // pelvis
    ball(0.165,skin,1.12,0.78,0.82,0,0.01,0,hips);
    // ---- legs: thigh muscle lathe, knee, calf bulge, foot+toes
    function leg(side){
      const hip=new THREE.Group();hip.position.set(side*0.105,-0.03,0);
      hips.add(hip);
      const thigh=lathe([[0.052,-0.48],[0.072,-0.38],[0.098,-0.20],
        [0.108,-0.06],[0.095,0.03]],skin,20);
      thigh.scale.set(bulk,1,bulk*0.92);hip.add(thigh);
      ball(0.062,skin,1,0.9,1,0,-0.48,0.012,hip);          // knee
      const knee=new THREE.Group();knee.position.y=-0.48;hip.add(knee);
      const shin=lathe([[0.034,-0.46],[0.042,-0.34],[0.068,-0.16],
        [0.074,-0.07],[0.058,0.0]],skin,18);
      shin.scale.set(bulk,1,bulk);knee.add(shin);
      if(o.anklets){const ank=new THREE.Mesh(
        new THREE.TorusGeometry(0.052,0.011,7,18),M.gold);
        ank.rotation.x=Math.PI/2;ank.position.y=-0.415;knee.add(ank);}
      const foot=buildFoot(skin);foot.position.y=-0.475;knee.add(foot);
      return {hip,knee};
    }
    // ---- torso: lathe waist->chest->shoulders, pecs/abs/traps
    const torso=new THREE.Group();torso.position.y=0.03;hips.add(torso);
    const chestProfile=female?
      [[0.125,-0.02],[0.145,0.10],[0.135,0.24],[0.165,0.40],
       [0.175,0.52],[0.150,0.63],[0.085,0.70]]:
      [[0.150,-0.02],[0.165,0.10],[0.155,0.24],[0.185,0.40],
       [0.205,0.52],[0.195,0.63],[0.105,0.70]];
    const chest=lathe(chestProfile,skin,26);
    chest.scale.set(bulk,1,0.74*bulk);torso.add(chest);
    if(female){
      ball(0.072,skin,1,0.92,0.78,-0.082,0.455,0.105,torso);
      ball(0.072,skin,1,0.92,0.78,0.082,0.455,0.105,torso);
    }else{
      ball(0.105,skin,1.18,0.72,0.55,-0.098,0.52,0.095,torso); // pecs
      ball(0.105,skin,1.18,0.72,0.55,0.098,0.52,0.095,torso);
      for(let r=0;r<3;r++)for(const sx of[-1,1])
        ball(0.045,skin,1.05,0.8,0.42,sx*0.052,0.36-r*0.095,0.118,torso);
    }
    ball(0.13,skin,1.55,0.55,0.8,0,0.665,-0.02,torso);     // traps/shoulders
    const neck=lathe([[0.058,0.64],[0.052,0.74],[0.058,0.80]],skin,16);
    torso.add(neck);
    const headG=buildHead(o,skin);headG.position.y=0.78;torso.add(headG);
    // ---- arms: deltoid, bicep lathe, elbow, forearm, hand+fingers
    function arm(side){
      const sh=new THREE.Group();
      sh.position.set(side*(female?0.195:0.225)*bulk,0.62,0);torso.add(sh);
      ball(0.082*bulk,skin,1,1.18,1,side*0.012,-0.03,0,sh); // deltoid
      const up=lathe([[0.040,-0.34],[0.055,-0.24],[0.072,-0.12],
        [0.068,-0.02],[0.052,0.04]],skin,18);
      up.scale.set(bulk,1,bulk);sh.add(up);
      if(o.armlets){const am=new THREE.Mesh(
        new THREE.TorusGeometry(0.072*bulk,0.016,8,20),M.gold);
        am.rotation.x=Math.PI/2;am.position.y=-0.13;sh.add(am);}
      ball(0.045,skin,1,0.95,1,0,-0.345,0,sh);              // elbow
      const el=new THREE.Group();el.position.y=-0.345;sh.add(el);
      const fore=lathe([[0.030,-0.31],[0.040,-0.20],[0.056,-0.08],
        [0.050,0.0]],skin,16);
      fore.scale.set(bulk,1,bulk);el.add(fore);
      if(o.bangles)for(let i=0;i<(female?4:2);i++){
        const bg=new THREE.Mesh(new THREE.TorusGeometry(
          0.040,0.009,7,18),female&&i%2?clothMat(0x8e1620):M.gold);
        bg.rotation.x=Math.PI/2;bg.position.y=-0.255-i*0.024;el.add(bg);}
      const hand=buildHand(skin,side);hand.position.y=-0.315;el.add(hand);
      el.rotation.x=-0.20;
      return {sh,el};
    }
    const aL=arm(-1),aR=arm(1),lL=leg(-1),lR=leg(1);
    g.traverse(m=>{if(m.isMesh)m.castShadow=true;});
    return {g,hips,torso,headG,aL,aR,lL,lR,skin};
  }
  // diagonal cloth sash ribbon hugging the torso (front+back+shoulder)
  function sashRibbon(mat,width){
    const grp=new THREE.Group();
    for(const zSide of[1,-1]){
      const geo=new THREE.PlaneGeometry(width,1.02,6,16);
      const pos=geo.attributes.position;
      for(let i=0;i<pos.count;i++){
        const y=pos.getY(i);
        pos.setZ(i,zSide*(0.148-0.028*Math.abs(y)+0.012*Math.sin(pos.getX(i)*55+y*7)));} // hug chest + cloth folds
      geo.computeVertexNormals();
      const m=new THREE.Mesh(geo,mat);
      m.position.set(0,0.34,0);m.rotation.z=0.60;m.castShadow=true;
      grp.add(m);
      const trim=new THREE.Mesh(new THREE.PlaneGeometry(0.035,1.02),M.gold);
      trim.position.set(0.085,0.34,zSide*0.004);trim.rotation.z=0.60;
      const trimWrap=new THREE.Group();trimWrap.add(trim);
      trim.position.z=zSide*0.150;grp.add(trimWrap);
    }
    return grp;
  }
  function buildChozhan(){
    const p=buildPerson({skin:0x8a5a34,bulk:1.18,beard:true,hero:true,
      armlets:true,bangles:true,anklets:true});
    const {g,hips,torso,headG}=p;
    // dhoti with folds + gold border + front pleat fan
    const dhoti=foldedCloth(0.36,0.52,1.35,clothMat(0xf6eed6,0.78),16);
    dhoti.position.y=-0.62;hips.add(dhoti);
    const border=foldedCloth(0.295,0.305,0.14,
      new THREE.MeshStandardMaterial({color:0xc9973f,roughness:0.45,
        metalness:0.55,side:THREE.DoubleSide}),16);
    border.position.y=-0.70;hips.add(border);
    const pleat=foldedCloth(0.05,0.13,0.74,clothMat(0xf1e4c4,0.8),7);
    pleat.scale.z=0.42;pleat.position.set(0,-0.38,0.20);hips.add(pleat);
    const belt=new THREE.Mesh(new THREE.TorusGeometry(0.205,0.032,9,28),M.gold);
    belt.rotation.x=Math.PI/2;belt.scale.set(1,0.82,1);
    belt.position.y=0.045;hips.add(belt);
    ball(0.045,M.gold,1,1.25,0.55,0,0.045,0.185,hips);     // belt buckle gem
    for(let i=0;i<16;i++){const a=(i/15-0.5)*1.9; // kamarband chain
      ball(0.014,M.gold,1,1,1,Math.sin(a)*0.20,
        -0.02-Math.cos(a*1.4)*0.16,Math.cos(a)*0.165,hips);}
    ball(0.042,M.gold,1,1.3,0.5,0,-0.20,0.20,hips);       // tiger medallion
    // red sash diagonal (concept signature) + flowing tail
    torso.add(sashRibbon(clothMat(0x8e1620,0.6),0.24));
    const tail=foldedCloth(0.10,0.17,0.92,clothMat(0x8e1620,0.62),8);
    tail.scale.z=0.30;tail.position.set(-0.24,-0.22,-0.13);
    tail.rotation.z=0.16;torso.add(tail);W3.sashTail=tail;
    // sacred thread + layered necklaces with pendant
    const thread=new THREE.Mesh(new THREE.TorusGeometry(0.20,0.009,6,30),
      clothMat(0xf6eed6,0.9));
    thread.rotation.x=Math.PI/2.2;thread.rotation.z=0.55;
    thread.position.y=0.42;thread.scale.set(1,1,0.78);torso.add(thread);
    for(let i=0;i<3;i++){const neck=new THREE.Mesh(
      new THREE.TorusGeometry(0.105+i*0.032,0.011,7,28),M.gold);
      neck.rotation.x=Math.PI/2.35;neck.position.y=0.66-i*0.055;
      neck.scale.set(1,1,0.8);torso.add(neck);}
    ball(0.032,new THREE.MeshStandardMaterial({color:0xc2182e,
      emissive:0x44000c,roughness:0.2}),1,1.35,0.6,0,0.50,0.155,torso);
    // gold mukut: lathe tiers + gem + halo arch + side wings
    const mukut=new THREE.Group();mukut.position.y=0.205;mukut.scale.set(1.08,0.82,1.08);headG.add(mukut);
    const crown=lathe([[0.150,0],[0.158,0.07],[0.128,0.14],[0.105,0.30],
      [0.072,0.44],[0.038,0.56],[0.004,0.68]],M.gold,26);
    crown.scale.z=0.92;mukut.add(crown);
    for(let i=0;i<3;i++){const ring=new THREE.Mesh(
      new THREE.TorusGeometry(0.150-i*0.030,0.014,8,28),M.gold);
      ring.rotation.x=Math.PI/2;ring.position.y=0.045+i*0.16;
      ring.scale.set(1,0.92,1);mukut.add(ring);}
    for(let i=0;i<9;i++){const a=i/9*Math.PI*2;
      ball(0.016,i%2?M.gold:new THREE.MeshStandardMaterial(
        {color:0xc2182e,emissive:0x330008,roughness:0.25}),
        1,1.3,1,Math.sin(a)*0.148,0.10,Math.cos(a)*0.136,mukut);}
    ball(0.034,new THREE.MeshStandardMaterial({color:0xc2182e,
      emissive:0x550010,roughness:0.2}),1,1.4,0.6,0,0.16,0.135,mukut);
    const arch=new THREE.Mesh(new THREE.TorusGeometry(0.42,0.035,9,32,Math.PI),M.gold);
    arch.position.set(0,0.06,-0.055);mukut.add(arch);
    for(const sx of[-1,1]){
      const wing=lathe([[0.004,0.30],[0.035,0.16],[0.05,0.02],[0.02,-0.06]],
        M.gold,12);
      wing.position.set(sx*0.20,0.10,-0.03);wing.rotation.z=sx*-0.42;
      mukut.add(wing);
      ball(0.026,M.gold,1,1.6,1,sx*0.125,-0.115,0,headG);  // earrings
    }
    // sword at waist with scabbard
    const sword=new THREE.Group();sword.position.set(-0.23,0.02,-0.04);
    sword.rotation.z=0.42;sword.rotation.x=0.18;hips.add(sword);
    cyl(0.016,0.019,0.20,M.gold,0,0.08,0,sword,9);
    ball(0.030,M.gold,1,1,1,0,0.20,0,sword);
    box(0.11,0.022,0.03,M.gold,0,-0.03,0,sword);
    const scab=lathe([[0.004,-0.78],[0.026,-0.55],[0.034,-0.15],
      [0.036,-0.03]],clothMat(0x4a1420,0.7),12);
    scab.scale.z=0.45;sword.add(scab);
    g.traverse(m=>{if(m.isMesh)m.castShadow=true;});
    return p;
  }
  // ---- NPC dressing per design sheet (priest/merchant/woman/mentor/boy)
  const robeCols=[0xbfae8c,0xa85a24,0x6e2430,0x24485a,0xb3a17e,0x754a24];
  const SKIN_TONES=[0x8a5a34,0x7a4c2a,0x96683e,0x6e4226,0xa06a42];
  function beadNecklace(parent,y,r,mat){
    for(let i=0;i<22;i++){const a=i/22*Math.PI*2;
      ball(0.013,mat,1,1,1,Math.sin(a)*r,y-Math.cos(a)*r*0.82,
        Math.cos(a)*r*0.72,parent);}}
  function dressNPC(seed,child){
    const roles=['priest','merchant','woman','mentor','man'];
    const role=child?'boy':roles[seed%roles.length];
    const female=role==='woman';
    const p=buildPerson({skin:SKIN_TONES[seed%SKIN_TONES.length],
      female,child,bulk:role==='mentor'?0.92:1.0,
      beard:role==='merchant'||role==='mentor'||role==='man',
      role:role==='priest'||role==='mentor'?'priest':
        role==='merchant'?'merchant':undefined,
      turban:0xa83226,bangles:female,anklets:female});
    const {g,hips,torso}=p;
    const cream=clothMat(0xf0e6cc,0.85), cream2=clothMat(0xe4d6b4,0.88);
    if(role==='priest'||role==='boy'||role==='mentor'){
      const dhoti=foldedCloth(0.19,0.27,0.86,cream,14);
      dhoti.position.y=-0.40;hips.add(dhoti);
      const bord=foldedCloth(0.265,0.275,0.10,clothMat(0x8e5a20,0.7),14);
      bord.position.y=-0.79;hips.add(bord);
      // angavastram over left shoulder
      const shawl=foldedCloth(0.09,0.15,0.95,cream2,8);
      shawl.scale.z=0.34;shawl.position.set(0.17,0.28,-0.05);
      shawl.rotation.z=0.10;torso.add(shawl);
      torso.add(sashRibbon(cream2,0.11));
      beadNecklace(torso,0.60,0.115,clothMat(0x4a2e18,0.9));
      if(role==='mentor'){
        // long white beard + staff + shawl wrap
        const wb=lathe([[0.02,-0.34],[0.075,-0.16],[0.09,0.0],
          [0.06,0.06]],clothMat(0xd8d2c4,0.95),16);
        wb.scale.z=0.8;wb.position.set(0,0.72,0.07);torso.add(wb);
        const staff=cyl(0.018,0.024,1.75,clothMat(0x5a4028,0.9),
          0.34,-0.05,0.10,g,9);
        ball(0.04,M.gold,1,1.3,1,0.34,0.86,0.10,g);
      }
    }else if(role==='merchant'){
      const kurta=lathe([[0.20,-0.28],[0.215,0.05],[0.20,0.35],
        [0.21,0.55],[0.16,0.68]],clothMat(0xe9dfc8,0.88),22);
      kurta.scale.z=0.78;torso.add(kurta);
      const vest=lathe([[0.225,0.02],[0.22,0.35],[0.225,0.55],
        [0.17,0.68]],clothMat(0x24304e,0.85),22);
      vest.scale.z=0.80;torso.add(vest);
      torso.add(sashRibbon(clothMat(0x6e2430,0.75),0.13));
      const dhoti=foldedCloth(0.20,0.28,0.80,cream,14);
      dhoti.position.y=-0.38;hips.add(dhoti);
      const bag=ball(0.17,clothMat(0x6e4a26,0.9),0.95,1.15,0.62,
        -0.34,0.02,0.02,hips);
      beadNecklace(torso,0.62,0.10,M.gold);
    }else if(role==='woman'){
      const sareeCols=[[0x0f5c5c,0xa61e4d],[0x7a1e3e,0xc9973f],
        [0x24485a,0xa85a24],[0x5a2a6e,0xc9973f]];
      const [main,accent]=sareeCols[seed%sareeCols.length];
      const skirt=foldedCloth(0.185,0.31,0.98,clothMat(main,0.62),18);
      skirt.position.y=-0.47;hips.add(skirt);
      const hem=foldedCloth(0.30,0.315,0.13,clothMat(accent,0.55),18);
      hem.position.y=-0.90;hips.add(hem);
      const blouse=lathe([[0.155,0.30],[0.185,0.45],[0.175,0.58],
        [0.12,0.68]],clothMat(accent,0.65),22);
      blouse.scale.z=0.76;torso.add(blouse);
      torso.add(sashRibbon(clothMat(main,0.6),0.19));
      const fall=foldedCloth(0.10,0.17,0.95,clothMat(accent,0.62),9);
      fall.scale.z=0.3;fall.position.set(0.24,-0.15,-0.10);
      torso.add(fall);
      beadNecklace(torso,0.64,0.095,M.gold);
      // flower basket in hand area
      const basket=cyl(0.13,0.09,0.14,clothMat(0x8a6238,0.95),
        0.34,-0.52,0.16,hips,14);
      for(let i=0;i<9;i++)ball(0.032,clothMat(0xfdf6e0,0.9),1,0.8,1,
        0.34+(i%3-1)*0.07,-0.43,0.16+(Math.floor(i/3)-1)*0.07,hips);
    }else{ // townsman
      const dhoti=foldedCloth(0.20,0.28,0.82,cream,14);
      dhoti.position.y=-0.39;hips.add(dhoti);
      torso.add(sashRibbon(clothMat(robeCols[seed%robeCols.length],0.85),0.12));
    }
    if(child)g.scale.setScalar(0.66);
    g.userData.armL=p.aL.sh;g.userData.armR=p.aR.sh;
    g.userData.person=p;
    return g;
  }
  // ---- HD-2D painted sprite characters (Octopath-style billboards) ----
  // Art: app/static/sprites/<name>.png (+ -back/-front/-side variants),
  // transparent PNG. Missing art => graceful fallback to models/
  // procedural. Toggle: W3.charMode 'sprites' | 'models'.
  const SPRITE_SIZES={chozhan:2.05,priest:1.85,merchant:1.85,woman:1.78,
    mentor:1.82,boy:1.28,elephant:3.5,peacock:1.65,snake:0.62,cow:1.95,
    dog:0.95,cat:0.78};
  const _spriteTexCache={};
  function spriteTexture(file,onOk){
    if(_spriteTexCache[file]){const c=_spriteTexCache[file];
      if(c.tex)onOk(c.tex);else if(!c.failed)c.waiters.push(onOk);return;}
    const entry={tex:null,failed:false,waiters:[onOk]};
    _spriteTexCache[file]=entry;
    new THREE.TextureLoader().load('/static/sprites/'+file,
      tex=>{tex.encoding=THREE.sRGBEncoding;tex.anisotropy=8;
        entry.tex=tex;entry.waiters.forEach(f=>f(tex));entry.waiters=[];},
      undefined,()=>{entry.failed=true;entry.waiters=[];});
  }
  function applyCharMode(){
    const spr=W3.charMode==='sprites';
    for(const e of W3.sprites){
      const show=spr&&e.loaded;
      e.group.visible=show;
      for(const c of e.parent.children){
        if(c===e.group)continue;
        if(e.keep.has(c)){c.visible=true;continue;}
        if(e.hero&&!show){
          c.visible=W3.heroModel?c===W3.heroModel.model:true;
        }else if(e.modelGroup&&!show){
          c.visible=c===e.modelGroup;
        }else c.visible=!show;
      }
    }
    const btn=wEl('charModeBtn');
    if(btn)btn.textContent=spr?'🎨 Sprites':'🧍 Models';
  }
  W3.applyCharMode=applyCharMode;
  window.toggleCharMode=function(){
    W3.charMode=W3.charMode==='sprites'?'models':'sprites';
    if(W3.charMode==='sprites')W3.sprites.forEach(e=>e._loadTex&&e._loadTex());
    applyCharMode();
    toast(W3.charMode==='sprites'?
      '🎨 Painted sprite characters (HD-2D)':
      '🧍 3D model characters',2000);
  };
  W3.setCharMode=function(m){W3.charMode=m;applyCharMode();};
  W3.spriteRole=function(seed,child){
    if(child)return 'boy';
    return ['priest','merchant','woman','mentor','merchant'][seed%5];};
  function attachSprite(parent,name,opts){
    opts=opts||{};
    if(parent.userData._spriteEntry)return parent.userData._spriteEntry;
    const h=opts.h||SPRITE_SIZES[name]||1.85;
    const group=new THREE.Group();
    const mat=new THREE.MeshBasicMaterial({transparent:false,
      alphaTest:0.42,side:THREE.DoubleSide,fog:true});
    const plane=new THREE.Mesh(new THREE.PlaneGeometry(1,1),mat);
    plane.position.y=h/2+(opts.y||0);
    plane.castShadow=false;plane.receiveShadow=false;
    group.add(plane);
    // soft contact shadow blob
    const blob=new THREE.Mesh(new THREE.CircleGeometry(0.5,20),
      new THREE.MeshBasicMaterial({color:0x000000,transparent:true,
        opacity:0.40,depthWrite:false}));
    blob.rotation.x=-Math.PI/2;blob.position.y=0.025;
    blob.scale.set(h*0.42,h*0.20,1);group.add(blob);
    group.visible=false;
    parent.add(group);
    const entry={parent,group,plane,mat,name,h,loaded:false,
      keep:new Set(opts.keep||[]),hero:!!opts.hero,
      ph:Math.random()*9,baseY:opts.y||0,tex:{},variant:null,
      wide:!!opts.wide};
    parent.userData._spriteEntry=entry;
    W3.sprites.push(entry);
    // load variants: <name>-back/-front/-side, else <name>.png
    const variants=opts.directional?['back','front','side','']:
      ['','front','back'];
    entry._loadTex=()=>{if(entry._texStarted)return;entry._texStarted=true;
    variants.forEach(v=>{
      const file=name+(v?'-'+v:'')+'.png';
      spriteTexture(file,tex=>{
        entry.tex[v||'base']=tex;
        if(!entry.loaded){
          entry.loaded=true;
          const img=tex.image;
          const aspect=img&&img.width?img.width/img.height:0.42;
          entry.aspect=aspect;
          plane.scale.set(h*aspect,h,1);
          setSpriteVariant(entry,
            entry.tex.back?'back':entry.tex.base?'base':'front');
          applyCharMode();
        }
      });
    });};
    if(W3.charMode==='sprites')entry._loadTex();
    return entry;
  }
  W3.attachSprite=attachSprite;
  function setSpriteVariant(entry,variant){
    if(!entry.tex[variant]||entry.variant===variant)return;
    entry.variant=variant;
    entry.mat.map=entry.tex[variant];
    entry.mat.needsUpdate=true;
    const img=entry.tex[variant].image;
    if(img&&img.width)entry.plane.scale.set(
      entry.h*(img.width/img.height),entry.h,1);
  }
  const _sprQ=new THREE.Quaternion(),_sprQ2=new THREE.Quaternion();
  function updateSprites(dt,t){
    if(W3.charMode!=='sprites')return;
    const cam=W3.camera;if(!cam)return;
    // zone lighting tint: warm lamp light indoors, cool moon at beach
    const tint=W.zone==='beach'?0xcfe0ff:
      (W.zone==='mandapam'||W.zone==='sanctum')?0xffe6c0:0xf2e4ff;
    for(const e of W3.sprites){
      if(!e.loaded||!e.group.visible)continue;
      // cylindrical billboard: face camera around Y, parent-compensated
      e.parent.getWorldQuaternion(_sprQ);
      _sprQ.invert();
      const wp=new THREE.Vector3();
      e.group.getWorldPosition(wp);
      const yaw=Math.atan2(cam.position.x-wp.x,cam.position.z-wp.z);
      _sprQ2.setFromAxisAngle(new THREE.Vector3(0,1,0),yaw);
      _sprQ.multiply(_sprQ2);
      e.group.quaternion.copy(_sprQ);
      // walk bob / idle breathing / sway
      const moving=e.hero?W.player.moving:e.walking;
      const bob=W.reduced?0:moving?
        Math.abs(Math.sin(t*(e.hero&&W.player.run?13:9)+e.ph))*0.075:
        Math.sin(t*1.8+e.ph)*0.018;
      e.plane.position.y=e.h/2+e.baseY+bob;
      const breathe=W.reduced?1:1+Math.sin(t*1.8+e.ph)*0.008;
      e.plane.scale.y=e.h*breathe;
      e.plane.rotation.z=W.reduced?0:
        Math.sin(t*(moving?9:1.6)+e.ph)*(moving?0.035:0.012);
      e.mat.color.setHex(tint);
      // hero directional variant from heading vs camera
      if(e.hero){
        let diff=W3.heading-yaw;
        while(diff>Math.PI)diff-=2*Math.PI;
        while(diff<-Math.PI)diff+=2*Math.PI;
        const ad=Math.abs(diff);
        if(ad<0.85&&e.tex.back)setSpriteVariant(e,'back');
        else if(ad>2.3&&e.tex.front)setSpriteVariant(e,'front');
        else if(e.tex.side){setSpriteVariant(e,'side');
          e.plane.scale.x=Math.abs(e.plane.scale.x)*(diff>0?1:-1);}
        else if(e.tex.back)setSpriteVariant(e,'back');
      }
    }
  }
  W3.updateSprites=updateSprites;
  W3.hero=buildChozhan();scene.add(W3.hero.g);
  attachSprite(W3.hero.g,'chozhan',{hero:true,directional:true});
  // REAL MODEL hero (Quaternius CC0, see static/models/license.txt):
  // loaded async; procedural Chozhan remains instant fallback.
  W3.heroModel=null;
  // Ara outfit textures are modern clothes (jeans/shirt, tee/leggings):
  // repaint the UV canvas into period dress. Hero: skin-tone shirt
  // islands = bare torso, jeans island = cream dhoti + bare calves.
  function repaintOutfit(mat,kind){
    try{
      const c=document.createElement('canvas');c.width=c.height=512;
      const x=c.getContext('2d');
      const noise=(col,n,a)=>{x.fillStyle=col;
        for(let i=0;i<n;i++){x.globalAlpha=Math.random()*a;
          x.fillRect(Math.random()*512,Math.random()*512,2,7);}
        x.globalAlpha=1;};
      if(kind==='hero'){
        x.fillStyle='#7c4c28';x.fillRect(0,0,512,512); // bare skin
        noise('#96683e',2600,.35);noise('#5e3a1e',1800,.3);
        // jeans island (centre) -> cream dhoti to below knee, then skin
        x.fillStyle='#efe3c2';x.fillRect(158,0,242,330);
        noise('#d9c69a',1600,.35);
        x.fillStyle='#c9973f';x.fillRect(158,318,242,14); // gold border
        x.fillStyle='#8e1620';x.fillRect(158,0,242,26);   // waist sash band
        x.fillStyle='#7c4c28';x.fillRect(158,332,242,180); // bare calves
        noise('#96683e',900,.3);
      }else if(kind==='woman'){
        x.fillStyle='#a61e4d';x.fillRect(0,0,512,238); // blouse
        noise('#7a1e3e',1500,.35);
        x.fillStyle='#0f5c5c';x.fillRect(0,238,512,274); // saree skirt
        noise('#0a4040',1800,.35);noise('#17807c',900,.25);
        x.fillStyle='#c9973f';x.fillRect(0,486,512,10);
        x.fillRect(250,238,7,274);
      }else{ // mentor: cream upper, saffron lower
        x.fillStyle='#e8dcc0';x.fillRect(0,0,512,250);
        noise('#cbb98f',1400,.3);
        x.fillStyle='#c96a24';x.fillRect(0,250,512,262);
        noise('#a85418',1400,.3);
      }
      const tex=new THREE.CanvasTexture(c);
      tex.encoding=THREE.sRGBEncoding;tex.anisotropy=8;
      mat.map=tex;mat.color=new THREE.Color(0xffffff);
      mat.roughness=0.78;mat.needsUpdate=true;
    }catch(e){console.warn('outfit repaint failed',e);}
  }
  W3.repaintOutfit=repaintOutfit;
  // Microsoft Rocketbox (MIT, github.com/microsoft/Microsoft-Rocketbox):
  // realistic faces/hands, modern clothes. GLB stacks outfit variants;
  // keep tee set (bare arms), tint tee/trousers into period dress,
  // darken skin, hide shoes. Attachments added by caller.
  function dressRocket(model,kind){
    const keep=['Body','Hair','Skin_tee','Top_tee','Trousers'];
    model.traverse(o=>{
      if(o.isMesh){
        if(!keep.includes(o.name))o.visible=false;
        o.castShadow=true;
        const ms=Array.isArray(o.material)?o.material:[o.material];
        ms.forEach(m=>{if(!m)return;
          m.envMapIntensity=0.18;if(m.map)m.map.anisotropy=8;
          if(m.name==='Top_tee'){
            // strip tee texture: flat skin = bare torso (hero)/blouse
            m.map=null;m.normalMap=null;
            m.color.setHex(kind==='hero'?0x3f2812:0xa61e4d);
            m.roughness=kind==='hero'?0.5:0.7;}
          if(m.name==='Trousers'){m.map=null;m.normalMap=null;
            m.color.setHex(kind==='hero'?0xf2e8ce:0x0f5c5c);m.roughness=0.8;}
          if(/head|body|Skin_tee|opacity/.test(m.name)&&m.name!=='Top_tee')
            m.color.setHex(0x9c6b42); // South-Asian brown over photo skin
        });}});
    return model;
  }
  W3.dressRocket=dressRocket;
  // Rocketbox bone local axes are permuted (Biped): counter-rotate an
  // attachment group to model/world axes at bind pose so mukut/sash/
  // dhoti offsets behave like the Ara metre-bone attachments.
  function attachGroup(model,bone,dy){
    if(!bone)return null;
    model.updateMatrixWorld(true);
    const q=new THREE.Quaternion();bone.getWorldQuaternion(q);
    const qi=q.invert();
    const g=new THREE.Group();g.quaternion.copy(qi);
    // dy is a world-space Y offset: convert into bone-local axes
    // (g.position alone would move along permuted Biped axes)
    if(dy)g.position.copy(new THREE.Vector3(0,dy,0).applyQuaternion(qi));
    bone.add(g);return g;
  }
  W3.attachGroup=attachGroup;
  // Deferred model queue: hero/NPCs first, props/animals/temple
  // staggered by distance from spawn so first playable frame is fast
  // and model pops happen far away, not in a 40-request flood.
  W3.loadQueue=[];W3.loadTotal=0;W3.loadDone=0;W3._loadT=0;
  W3.enqueueLoad=function(prio,fn){W3.loadQueue.push([prio,fn]);
    W3.loadTotal++;W3.loadQueue.sort((a,b)=>a[0]-b[0]);
    if(!W3._loadTimer)W3._loadTimer=setTimeout(()=>{W3._loadTimer=setInterval(()=>W3.pumpLoadQueue(1),90);},2500);}; // hero/NPC parse first
  W3.pumpLoadQueue=function(dt){
    // timer-driven (not frame-bound): loading progresses even when
    // frames are slow; 2 groups per tick keeps parse hitches small
    for(let k=0;k<2&&W3.loadQueue.length;k++){
      const job=W3.loadQueue.shift();
      try{job[1]();}catch(e){console.warn('deferred load failed',e);}
      W3.loadDone++;}
    if(!W3.loadQueue.length&&W3._loadTimer){
      clearInterval(W3._loadTimer);clearTimeout(W3._loadTimer);W3._loadTimer=null;
      if(W3.loadTotal>3)
        toast('🏛️ World fully loaded ('+W3.loadDone+' model groups).',2200);}
  };
  if(window.GLTFLoader){
    const _heroSrc=new URLSearchParams(location.search).get('hero')==='ara'
      ?'hero.glb':'rocket-arjun.glb';
    W3.heroSrc=_heroSrc;
    new GLTFLoader().load('/static/models/'+_heroSrc,gltf=>{
      try{
        const model=gltf.scene;
        // Ara 3D Gen hero (CC0 MakeHuman, realistic, metres) vs
        // Quaternius fallback units: detect by Outfit material
        let isAra=false,isRocket=false;
        model.traverse(o=>{if(o.isMesh){const ms=Array.isArray(o.material)?
          o.material:[o.material];ms.forEach(m=>{if(m&&m.name==='Outfit')isAra=true;
            if(m&&m.name==='Top_tee')isRocket=true;});}});
        W3.heroIsAra=isAra;W3.heroIsRocket=isRocket;
        if(isRocket){dressRocket(model,'hero');model.scale.set(0.99,0.99,0.99);}
        else if(isAra)model.scale.set(0.94,0.94,0.94);
        else model.scale.set(0.52,0.60,0.52);
        model.traverse(o=>{if(o.isMesh){o.castShadow=true;
          const mats=Array.isArray(o.material)?o.material:[o.material];
          mats.forEach(m=>{if(!m)return;
            if(m.name==='Armor'){m.color=new THREE.Color(0x8a5a34);
              m.metalness=0.05;m.roughness=0.55;}
            if(m.name==='Armor_Dark'){m.color=new THREE.Color(0x6e4226);}
            if(m.name==='Skin'){m.color=new THREE.Color(0x96683e);}
            if(m.name==='Hair'){m.color=new THREE.Color(0x140f0c);}
            if(m.name==='Red'){m.color=new THREE.Color(0x8e1620);}
            if(m.name==='Detail'){m.color=new THREE.Color(0xe8b44d);
              m.metalness=0.85;m.roughness=0.3;}
            if(m.name==='Shirt'){m.color=new THREE.Color(0x6e4226);}
            if(m.name==='Vest'){m.color=new THREE.Color(0x5e0d16);}
            if(m.name==='Pants'){m.color=new THREE.Color(0xf2e8ce);}
            if(m.name==='Hat'){m.color=new THREE.Color(0xc9973f);
              m.metalness=0.7;m.roughness=0.35;}
            if(m.name==='Face'){m.color=new THREE.Color(0x7a4c2a);}
            if(m.name==='Outfit'&&isAra)repaintOutfit(m,'hero');
            if(m.name==='Shoes'){m.map=null;
              m.color=new THREE.Color(0x7c4c28);m.roughness=0.8;}
            if(m.name==='Skin'&&isAra){m.color=new THREE.Color(0xc9a17e);}
            m.envMapIntensity=0.22;
            if(m.map){m.map.anisotropy=8;}
            });}});
        // dress: crown on Head bone, dhoti+sash at Hips/Torso bones
        const head=model.getObjectByName('Head')||
          model.getObjectByName('mixamorigHead')||model.getObjectByName('mixamorig:Head');
        const hipsB=model.getObjectByName('Hips')||
          model.getObjectByName('mixamorigHips')||model.getObjectByName('mixamorig:Hips');
        let torsoB=model.getObjectByName('Spine2')||
          model.getObjectByName('mixamorigSpine2')||model.getObjectByName('mixamorig:Spine2')||
          model.getObjectByName('Torso');
        let headG2=head,hipsG=hipsB;
        if(isRocket){
          headG2=attachGroup(model,head);
          hipsG=attachGroup(model,hipsB);
          // sash/necklace centre on chest (world-space offset)
          torsoB=attachGroup(model,torsoB,-0.18);
        }
        if(head){const crown=lathe([[0.150,0],[0.158,0.07],[0.128,0.14],
            [0.105,0.30],[0.072,0.44],[0.038,0.56],[0.004,0.68]],M.gold,26);
          if(isRocket){crown.scale.set(0.62,0.55,0.62);crown.position.y=0.22;}
          else if(isAra){crown.scale.set(0.88,0.78,0.88);crown.position.y=0.10;}
          else{crown.scale.set(1.9,1.45,1.9);crown.position.y=0.52;}headG2.add(crown);
          if(isAra||isRocket){const band=new THREE.Mesh(
            new THREE.CylinderGeometry(0.165,0.175,0.07,20,1,true),M.gold);
            band.scale.setScalar(isRocket?0.68:1);band.position.y=isRocket?0.21:0.10;headG2.add(band);}
          const arch=new THREE.Mesh(
            new THREE.TorusGeometry(isRocket?0.15:(isAra?0.185:0.42),isRocket?0.011:(isAra?0.013:0.035),9,32,Math.PI),M.gold);
          arch.position.set(0,isRocket?0.30:(isAra?0.18:0.38),isRocket?-0.04:(isAra?-0.05:-0.10));headG2.add(arch);
          // beard + moustache + tilak + hair + earrings (face detail)
          const beard=lathe([[0.03,-0.58],[0.19,-0.32],[0.25,-0.04],
            [0.17,0.10]],clothMat(0x1c120c,0.95),14);
          beard.scale.z=0.72;if(isAra)beard.scale.multiplyScalar(0.42);if(isRocket)beard.visible=false; // lathe beard read as neck bib
          beard.position.set(0,isRocket?0.03:(isAra?-0.08:0.04),isRocket?0.045:(isAra?0.07:0.23));headG2.add(beard);
          const mous=new THREE.Mesh(new THREE.TorusGeometry(0.16,0.045,7,14,Math.PI),
            clothMat(0x1c120c,0.95));
          if(isAra||isRocket)mous.scale.setScalar(0.42);
          mous.position.set(0,(isAra||isRocket)?-0.03:0.22,(isAra||isRocket)?0.10:0.36);mous.rotation.z=Math.PI;headG2.add(mous);
          box(isRocket?0.02:(isAra?0.028:0.07),isRocket?0.075:(isAra?0.11:0.32),0.012,clothMat(0xfdf6e0,0.9),0,isRocket?0.115:(isAra?0.10:0.34),isRocket?0.102:(isAra?0.125:0.40),headG2);
          box(isRocket?0.009:(isAra?0.014:0.035),isRocket?0.075:(isAra?0.11:0.32),0.014,clothMat(0xc2182e,0.8),0,isRocket?0.115:(isAra?0.10:0.34),isRocket?0.106:(isAra?0.13:0.41),headG2);
          if(!isAra&&!isRocket)ball(0.34,clothMat(0x140f0c,0.95),1,0.78,1,0,0.42,-0.14,headG2);
          for(const sx of(isRocket?[-0.085,0.085]:(isAra?[-0.115,0.115]:[-0.42,0.42])))
            ball(isRocket?0.011:(isAra?0.02:0.07),M.gold,1,1.6,1,sx,isRocket?0.03:(isAra?-0.03:-0.02),0,headG2);}
        if(hipsB){const dhoti=foldedCloth(isRocket?0.205:(isAra?0.20:0.36),isRocket?0.255:(isAra?0.30:0.52),isRocket?0.54:(isAra?0.78:1.35),
            clothMat(0xf6eed6,0.78),16);
          dhoti.position.y=isRocket?-0.23:(isAra?-0.34:-0.62);hipsG.add(dhoti);
          const bord=foldedCloth(isRocket?0.248:(isAra?0.295:0.51),isRocket?0.26:(isAra?0.31:0.53),isRocket?0.10:(isAra?0.14:0.24),
            new THREE.MeshStandardMaterial({color:0xc9973f,roughness:0.45,
              metalness:0.55,side:THREE.DoubleSide}),16);
          bord.position.y=isRocket?-0.45:(isAra?-0.68:-1.20);hipsG.add(bord);}
        if(torsoB){const _sash=sashRibbon(new THREE.MeshStandardMaterial({color:0x5a0a08,roughness:0.9,emissive:0x000000,side:THREE.DoubleSide}),(isAra||isRocket)?0.15:0.24);
          if(isRocket)_sash.scale.set(0.75,0.62,1.05);
          else if(isAra)_sash.scale.setScalar(0.72);torsoB.add(_sash);
          for(let i=0;i<2;i++){const neck=new THREE.Mesh(
            new THREE.TorusGeometry((isRocket?0.105:(isAra?0.145:0.36))+i*(isRocket?0.02:(isAra?0.03:0.09)),isRocket?0.009:(isAra?0.011:0.035),7,26),M.gold);
            neck.rotation.x=isRocket?Math.PI/2.6:Math.PI/2.3;
            neck.position.y=(isRocket?0.30:(isAra?0.30:0.82))-i*(isRocket?0.06:(isAra?0.05:0.13));
            if(isRocket)neck.position.z=0.01;
            torsoB.add(neck);}
          ball(isRocket?0.022:0.09,new THREE.MeshStandardMaterial({color:0xc2182e,
            emissive:0x44000c,roughness:0.2}),1,1.35,0.6,0,isRocket?0.15:(isAra?0.16:0.42),isRocket?0.16:(isAra?0.17:0.42),torsoB);}
        for(const bn of (isRocket?['mixamorigLeftArm','mixamorigRightArm']:isAra?['LeftArm','RightArm']:['UpperArm.L','UpperArm.R'])){
          const armB=model.getObjectByName(bn);
          if(armB){const ring=new THREE.Mesh(
            new THREE.TorusGeometry(isRocket?0.062:(isAra?0.075:0.20),isRocket?0.012:(isAra?0.02:0.055),8,20),M.gold);
            ring.rotation.x=Math.PI/2;ring.position.y=isRocket?-0.19:(isAra?-0.07:-0.18);
            if(isRocket)ring.position.x=bn.includes('Left')?0.015:-0.015;(isRocket?attachGroup(model,armB):armB).add(ring);}}
        if(hipsB){ // Surul Vaal coil at waist
          const coil=new THREE.Mesh(new THREE.TorusGeometry(isRocket?0.095:(isAra?0.13:0.34),isRocket?0.010:(isAra?0.012:0.035),7,30),
            new THREE.MeshStandardMaterial({color:0xd8dee8,metalness:0.9,roughness:0.25}));
          if(isRocket)coil.rotation.y=Math.PI/2;else coil.rotation.x=Math.PI/2;
          coil.position.set((isAra||isRocket)?-0.20:-0.42,isRocket?0.0:0.05,isRocket?0.03:(isAra?0.05:0.10));
          hipsG.add(coil);
          cyl(isRocket?0.016:0.035,isRocket?0.020:0.045,isRocket?0.17:(isAra?0.24:0.42),M.gold,(isAra||isRocket)?-0.20:-0.42,isRocket?0.11:(isAra?0.18:0.34),isRocket?0.03:(isAra?0.05:0.10),hipsG,8);}
        
        const mixer=new THREE.AnimationMixer(model);
        const clips={};
        gltf.animations.forEach(c=>{clips[c.name]=mixer.clipAction(c);});
        
        W3.heroModel={model,mixer,clips,current:null};
        W3.hero.g.add(model);
        // hide procedural body, keep group/positioning
        W3.hero.g.children.forEach(c=>{if(c!==model&&
          !(W3.hero.g.userData._spriteEntry&&c===W3.hero.g.userData._spriteEntry.group))c.visible=false;});
        applyCharMode();
        if(clips.Idle){clips.Idle.play();W3.heroModel.current='Idle';}
      }catch(e){console.warn('hero model dress failed',e);}
    },undefined,e=>console.warn('hero model load failed',e));
  }
  // ---- NPC real-model swaps (Quaternius CC0 townsman/mentor) ----
  W3.npcMixers=[];W3._npcTemplates={};W3._npcPending=[];
  function cloneSkinned(src){
    const clone=src.clone(true);
    const srcBones={},cloneBones={};
    src.traverse(o=>{if(o.isBone)srcBones[o.name]=o;});
    clone.traverse(o=>{if(o.isBone)cloneBones[o.name]=o;});
    clone.traverse(o=>{
      if(o.isSkinnedMesh){
        const bones=o.skeleton.bones.map(b=>cloneBones[b.name]||b);
        o.bind(new THREE.Skeleton(bones,o.skeleton.boneInverses),
          o.matrixWorld);
      }
      if(o.isMesh){o.castShadow=true;
        o.material=Array.isArray(o.material)?
          o.material.map(m=>m.clone()):o.material.clone();}
    });
    return clone;
  }
  const ROLE_COLS={
    priest:{Shirt:0xf0e6cc,Vest:0xe4d6b4,Pants:0xf6eed6,Hat:0xf0e6cc,
      Main:0xf0e6cc,Skin:0x8a5a34,Face:0x7a4c2a},
    merchant:{Shirt:0xe9dfc8,Vest:0x24304e,Pants:0xf2e8ce,Hat:0xa83226,
      Skin:0x96683e,Face:0x7a4c2a},
    woman:{Shirt:0x0f5c5c,Vest:0xa61e4d,Pants:0x0f5c5c,Hat:0x140f0c,
      Skin:0xa06a42,Face:0x8a5a34},
    mentor:{Main:0xe8e0cc,Black:0x3a2e22,Brown:0x6e4a26,Hair:0xd8d2c4,
      Skin:0x8a5a34,Face:0x7a4c2a},
    boy:{Shirt:0xc96a24,Vest:0x8e5a20,Pants:0xf2e8ce,Hat:0x140f0c,
      Skin:0x96683e,Face:0x7a4c2a}};
  function dressModelNPC(model,role,seed){
    let _isAra=false,_isRocket=false;model.traverse(o=>{if(o.isMesh){const ms=
      Array.isArray(o.material)?o.material:[o.material];
      ms.forEach(m=>{if(m&&m.name==='Outfit')_isAra=true;
        if(m&&m.name==='Top_tee')_isRocket=true;});}});
    if(_isRocket){ // Priya: saree sash + skirt over tinted tee/trousers
      const sareeR=[[0x0f5c5c,0xa61e4d],[0x7a1e3e,0xc9973f],
        [0x24485a,0xa85a24],[0x5a2a6e,0xc9973f]][seed%4];
      model.traverse(o=>{if(o.isMesh){const ms=Array.isArray(o.material)?
        o.material:[o.material];ms.forEach(m=>{if(!m)return;
          if(m.name==='Top_tee')m.color.setHex(sareeR[1]);
          if(m.name==='Trousers')m.color.setHex(sareeR[0]);});}});
      const torsoR=W3.attachGroup(model,
        model.getObjectByName('mixamorigSpine2')||model.getObjectByName('mixamorig:Spine2'),-0.18);
      const hipsR=W3.attachGroup(model,
        model.getObjectByName('mixamorigHips')||model.getObjectByName('mixamorig:Hips'));
      if(torsoR){const sash=sashRibbon(new THREE.MeshStandardMaterial(
        {color:sareeR[1],roughness:0.6,side:THREE.DoubleSide}),0.17);
        sash.scale.set(0.9,0.9,1.6);torsoR.add(sash);
        const neck=new THREE.Mesh(new THREE.TorusGeometry(0.145,0.011,7,26),M.gold);
        neck.rotation.x=Math.PI/2.3;neck.position.y=0.30;torsoR.add(neck);}
      if(hipsR){const skirt=foldedCloth(0.23,0.36,0.92,
          clothMat(sareeR[0],0.75),16);
        skirt.position.y=-0.38;hipsR.add(skirt);}
      return;
    }
    const S=_isAra?0.52:1; // attachment scale: Ara=metres, Quaternius=units
    const cols=ROLE_COLS[role]||ROLE_COLS.merchant;
    const saree=[[0x0f5c5c,0xa61e4d],[0x7a1e3e,0xc9973f],
      [0x24485a,0xa85a24],[0x5a2a6e,0xc9973f]][seed%4];
    model.traverse(o=>{if(!o.isMesh)return;
      const mats=Array.isArray(o.material)?o.material:[o.material];
      mats.forEach(m=>{if(!m)return;
        if(role==='woman'&&m.name==='Shirt')m.color.setHex(saree[0]);
        else if(role==='woman'&&(m.name==='Vest'||m.name==='Pants'))
          m.color.setHex(saree[1]);
        else if(cols[m.name]!==undefined)m.color.setHex(cols[m.name]);
        if(m.name==='Outfit'&&W3.repaintOutfit)
          W3.repaintOutfit(m,role==='woman'?'woman':'mentor');
        if(m.name==='Shoes'){m.map=null;m.color.setHex(0x7c4c28);}
        if(m.name==='Skin')m.color.setHex(0xc9a17e);
        m.envMapIntensity=0.22;
        if(m.map)m.map.anisotropy=8;
        m.roughness=0.72;m.metalness=0.02;});});
    const head=model.getObjectByName('Head');
    const torsoB=model.getObjectByName('Spine2')||model.getObjectByName('Torso');
    const hipsB=model.getObjectByName('Hips');
    if(head){
      if(role==='merchant'){ // turban
        const tur=new THREE.Mesh(new THREE.TorusGeometry(0.34,0.15,9,20),
          clothMat(0xa83226,0.85));
        tur.rotation.x=Math.PI/2.15;tur.position.y=0.42;head.add(tur);
        ball(0.20,clothMat(0xc23b2e,0.85),1,0.75,1,0,0.58,0,head);}
      if(role==='woman'){ // hair bun + jasmine
        ball(0.21,clothMat(0x140f0c,0.95),1,1,1,0,0.48,-0.30,head);
        for(let i=0;i<7;i++){const a=i/7*6.28;
          ball(0.045,clothMat(0xfdf6e0,0.9),1,1,1,
            Math.sin(a)*0.19,0.48+Math.cos(a)*0.17,-0.42,head);}}
      if(role==='mentor'||role==='priest'){ // beard (white mentor)
        const beard=lathe([[0.03,-0.62],[0.20,-0.34],[0.26,-0.05],
          [0.18,0.10]],clothMat(role==='mentor'?0xd8d2c4:0x2a1c12,0.95),14);
        beard.scale.z=0.72;beard.position.set(0,0.02,0.24);head.add(beard);}
      if(role==='priest'){ // tilak
        box(0.07,0.30,0.03,clothMat(0xfdf6e0,0.9),0,0.30,0.40,head);
        box(0.035,0.30,0.035,clothMat(0xc2182e,0.8),0,0.30,0.41,head);}
    }
    if(torsoB&&!_isAra){
      if(role==='priest'||role==='mentor'){
        const thread=new THREE.Mesh(new THREE.TorusGeometry(0.52,0.028,6,26),
          clothMat(0xf6eed6,0.9));
        thread.rotation.x=Math.PI/2.2;thread.rotation.z=0.55;
        thread.position.y=0.55;torsoB.add(thread);}
      const neck=new THREE.Mesh(new THREE.TorusGeometry(0.34,0.035,7,24),M.gold);
      neck.rotation.x=Math.PI/2.3;neck.position.y=0.78;torsoB.add(neck);
      if(role==='woman')torsoB.add(sashRibbon(clothMat(saree[1],0.6),0.30));
    }
    if(hipsB&&!_isAra&&(role==='priest'||role==='woman'||role==='mentor')){
      const skirt=foldedCloth(0.52,0.72,1.55,
        clothMat(role==='woman'?saree[0]:0xf6eed6,0.8),16);
      skirt.position.y=-0.85;hipsB.add(skirt);}
    if(_isAra){ // shrink Quaternius-sized attachments to metre bones
      for(const b of [head,torsoB,hipsB])if(b)b.children.forEach(ch=>{
        if(ch.isMesh||ch.isGroup){ch.scale.multiplyScalar(S);
          ch.position.multiplyScalar(S);}});}
  }
  function attachModelNPC(parent,role,seed,child,walking){
    const tplName=role==='mentor'?'mentor':role==='woman'?'rocket-priya':'townsman';
    const tpl=W3._npcTemplates[tplName];
    if(!tpl){W3._npcPending.push([parent,role,seed,child,walking]);return;}
    if(parent.userData._modelGroup)return;
    const model=cloneSkinned(tpl.scene);
    let _ara=false,_rocket=false;model.traverse(o=>{if(o.isMesh){const ms=
      Array.isArray(o.material)?o.material:[o.material];
      ms.forEach(m=>{if(m&&m.name==='Outfit')_ara=true;
        if(m&&m.name==='Top_tee')_rocket=true;});}});
    if(_rocket){W3.dressRocket(model,'woman');model.scale.set(0.98,0.98,0.98);}
    else if(_ara)model.scale.set(0.96,0.96,0.96);
    else model.scale.set(0.52,0.60,0.52);
    if(child)model.scale.multiplyScalar(0.68);
    dressModelNPC(model,role,seed);
    parent.add(model);
    parent.userData._modelGroup=model;
    const entry=parent.userData._spriteEntry;
    if(entry)entry.modelGroup=model;
    const mixer=new THREE.AnimationMixer(model);
    const clips={};
    tpl.animations.forEach(c=>{clips[c.name]=mixer.clipAction(c);});
    const want=walking?(clips.Run?'Run':clips.Walk?'Walk':'Idle'):'Idle';
    if(clips[want]){clips[want].play();
      if(want==='Run'||want==='Walk')clips[want].timeScale=0.8;}
    W3.npcMixers.push({mixer,parent,ph:Math.random()*9});
    applyCharMode();
    // no sprite entry (animals etc.): hide procedural siblings
    if(!entry&&W3.charMode==='models')
      parent.children.forEach(c=>{if(c!==model)c.visible=false;});
  }
  W3.attachModelNPC=attachModelNPC;
  W3.cloneSkinned=cloneSkinned;
  if(window.GLTFLoader){
    ['townsman','mentor','rocket-priya'].forEach((name,_ni)=>{
      const _load=()=>{
      new GLTFLoader().load('/static/models/'+name+'.glb',gltf=>{
        W3._npcTemplates[name]=gltf;
        const pend=W3._npcPending.filter(p=>
          (p[1]==='mentor'?'mentor':p[1]==='woman'?'rocket-priya':'townsman')===name);
        W3._npcPending=W3._npcPending.filter(p=>
          (p[1]==='mentor'?'mentor':p[1]==='woman'?'rocket-priya':'townsman')!==name);
        pend.forEach(p=>attachModelNPC(p[0],p[1],p[2],p[3],p[4]));
      },undefined,e=>console.warn(name+' model load failed',e));
      };
      if(_ni===0)_load();else W3.enqueueLoad(300+_ni*100,_load);
    });
  }
  const _npcWP=new THREE.Vector3();
  function updateNPCModels(dt){
    for(const n of W3.npcMixers){
      n.parent.getWorldPosition(_npcWP);
      const dx=_npcWP.x-w3x(W.player.x),dz=_npcWP.z-w3z(W.player.y);
      if(dx*dx+dz*dz<1156)n.mixer.update(dt); // LOD <34m
    }
  }
  W3.updateNPCModels=updateNPCModels;
  // ---- CC0 prop models (Poly Pizza, see models/license.txt) ----
  // [name, worldX, worldY, targetHeight, rotY]
  const PROP_PLACEMENTS=[
    ['palm-tree-1',2150,430,7.5,0.4],['palm-tree-2',2280,1010,8.2,2.1],
    ['palm-tree-1',2020,1080,6.8,4.0],['palm-tree-2',2400,520,7.8,1.2],
    ['palm-tree-1',1180,300,7.0,2.8],['palm-tree-2',760,1120,7.4,0.9],
    ['boat-1',2520,700,3.2,-0.7],['bridge-2',2380,760,1.1,1.57],
    ['campfire-1',2210,900,0.9,0],['bench-1',2180,620,1.0,0.8],
    ['market-stall-1',1560,560,3.4,3.14],['market-stall-1',1560,940,3.4,3.14],
    ['crate-1',1510,600,0.9,0.4],['crate-1',1510,900,0.9,1.1],
    ['barrel-1',1620,610,1.1,0],['barrel-1',1620,890,1.1,2.0],
    ['basket-1',1545,640,0.7,0],['banana-1',1545,860,0.6,1.0],
    ['cart-2',1700,980,2.2,-0.5],['well-1',1250,980,2.4,0],
    ['statue-1',1480,700,3.0,1.57],['statue-1',1480,820,3.0,1.57],
    ['pillar-1',1420,560,4.5,0],['pillar-1',1420,960,4.5,0],
    ['lantern-2',900,560,3.2,0],['lantern-2',900,960,3.2,0],
    ['lantern-2',1350,560,3.2,0],['lantern-2',1350,960,3.2,0],
    ['lantern-1',500,560,0.8,0],['lantern-1',500,960,0.8,0],
    ['torch-1',300,600,2.2,0],['torch-1',300,920,2.2,0],
    ['clay-pot-1',420,600,0.9,0],['clay-pot-2',580,920,0.8,1.0],
    ['clay-pot-1',1050,620,0.9,2.0],['bowl-2',640,640,0.4,0],
    ['rock-2',2050,560,1.0,0.7],['rock-2',2320,1080,1.25,2.4],
    ['rock-2',820,320,1.4,1.5],['bush-1',1000,320,1.8,0],
    ['bush-1',1300,1120,2.0,2.0],['bush-1',1950,430,1.7,4.0],
    ['fence-1',2100,1120,1.2,0],['fence-1',2180,1120,1.2,0],
    ['serpent-statue',1010,520,2.4,2.6],['serpent-statue',1290,520,2.4,-2.6],
    ['stone-brazier',1080,640,1.3,0],['stone-brazier',1220,640,1.3,0],
    ['diya-row',420,640,0.35,0],['diya-row',420,800,0.35,0],
    ['diya-row',980,640,0.35,0],['diya-row',1350,820,0.35,0],
    ['diya-row',1750,640,0.35,0],['diya-row',2180,820,0.35,0],
    ['temple-bell',1150,520,3.6,0],['deepastambam',1000,700,4.2,0],
    ['deepastambam',1300,700,4.2,0],
    ['banana-plant',760,420,3.2,0.5],['banana-plant',1500,1080,3.4,2.0],
    ['banana-plant',2050,420,3.2,4.0]];
  W3.propsLoaded=0;
  if(window.GLTFLoader){
    const byName={};
    PROP_PLACEMENTS.forEach(pl=>{(byName[pl[0]]=byName[pl[0]]||[]).push(pl);});
    Object.keys(byName).forEach(name=>{
      const _near=Math.min.apply(null,byName[name].map(pl=>
        Math.hypot(pl[1]-420,pl[2]-860)));
      W3.enqueueLoad(_near,()=>{
      new GLTFLoader().load('/static/models/'+name+'.glb',gltf=>{
        try{
          const tpl=gltf.scene;
          const bb=new THREE.Box3().setFromObject(tpl);
          const size=new THREE.Vector3();bb.getSize(size);
          byName[name].forEach(pl=>{
            const m=tpl.clone(true);
            const sc=pl[3]/Math.max(size.y,0.001);
            m.scale.setScalar(sc);
            m.position.set(w3x(pl[1]),-bb.min.y*sc,w3z(pl[2]));
            m.rotation.y=pl[4];
            m.traverse(o=>{if(o.isMesh){o.castShadow=true;o.receiveShadow=true;
              const ms=Array.isArray(o.material)?o.material:[o.material];
              ms.forEach(mm=>{if(!mm)return;if(mm.map)mm.map.anisotropy=8;
                mm.envMapIntensity=0.18;
                if(name==='bush-1')mm.color.setHex(0x2c4630);
                if(name==='serpent-statue')mm.color.setHex(0x8a7a5e);
                if(name==='stone-brazier')mm.color.setHex(0x6e5a42);
                if(name==='rock-2')mm.color.setHex(0x554c40);
                if(name==='pillar-1'||name==='statue-1')mm.color.setHex(0x8a7f6e);
                if(name==='crate-1'||name==='barrel-1')mm.color.setHex(0xcbb490);
                if(name.indexOf('palm')===0)mm.color.setHex(0x8fae8f);
                if(name==='clay-pot-1'||name==='clay-pot-2')
                  mm.color.setHex(0x9a6a4a);});}});
            scene.add(m);W3.propsLoaded++;(W3.propObjs=W3.propObjs||[]).push(m);
          });
        }catch(e){console.warn('prop place failed',name,e);}
      },undefined,e=>console.warn('prop load failed',name,e));
      });
    });
  }

  // ---- Brihadeeswara Temple landmark (Mint CC0, single-mesh vista
  // model): grand vimana rising north of the courtyard, tinted warm
  // granite, lamp-lit. Procedural vimana remains behind/inside it.
  W3.templeLoaded=false;
  if(window.GLTFLoader){
    W3.enqueueLoad(900,()=>{
    new GLTFLoader().load('/static/models/mint-brihadeeswara.glb',gltf=>{
      try{
        const m=gltf.scene;
        const bb=new THREE.Box3().setFromObject(m);
        const size=new THREE.Vector3();bb.getSize(size);
        const sc=27/Math.max(size.y,0.001); // ~27m vimana, base clear of courtyard
        m.scale.setScalar(sc);
        m.position.set(w3x(1150),-bb.min.y*sc,w3z(110));
        m.rotation.y=Math.PI; // face south into courtyard
        m.traverse(o=>{if(o.isMesh){o.castShadow=true;o.receiveShadow=true;
          const ms=Array.isArray(o.material)?o.material:[o.material];
          ms.forEach(mm=>{if(mm){if(mm.map)mm.map.anisotropy=8;
            mm.color.setHex(0xc9a97e);mm.roughness=0.85;
            mm.envMapIntensity=0.35;}});}});
        scene.add(m);W3.templeLoaded=true;
        const glow=new THREE.PointLight(0xffb45e,1.15,70,1.6);
        glow.position.set(w3x(1150),9,w3z(430));scene.add(glow);
        const rim=new THREE.PointLight(0x7a9aff,0.8,90,1.7);
        rim.position.set(w3x(1150),30,w3z(90));scene.add(rim);
      }catch(e){console.warn('temple landmark failed',e);}
    },undefined,e=>console.warn('temple load failed',e));
    });
  }

  // ---- CC0 animal models (see models/license.txt) ----
  const ANIMAL_PLACEMENTS=[
    ['elephant-asian',1320,860,3.1,1.15,'sway'],['peacock-display',1120,430,1.6,0.8,'sway'],
    ['peacock',2060,980,1.4,-0.6,'sway'],['cow',980,1080,1.45,1.2,'Idle'],
    ['horse',1760,560,2.0,-1.4,'Idle'],['dog',1180,820,0.75,2.2,'Idle'],
    ['cat',640,880,0.5,-0.8,'Idle'],['snake',880,1060,0.55,0.6,'Snake_Idle'],
    ['snake',1980,420,0.55,2.4,'Snake_Idle'],['pigeon',1060,640,0.42,1.0,'Idle'],
    ['pigeon',1100,660,0.42,2.8,'Idle'],['chicken',1600,860,0.55,-1.0,'Idle'],
    ['owl',760,360,0.7,0.4,'idle'],['monkey',900,300,1.1,0.9,'idle']];
  W3.animalMixers=[];W3.animalsLoaded=0;
  if(window.GLTFLoader){
    const byName={};
    ANIMAL_PLACEMENTS.forEach(pl=>{(byName[pl[0]]=byName[pl[0]]||[]).push(pl);});
    Object.keys(byName).forEach(name=>{
      const _near=Math.min.apply(null,byName[name].map(pl=>
        Math.hypot(pl[1]-420,pl[2]-860)));
      W3.enqueueLoad(_near+200,()=>{
      new GLTFLoader().load('/static/models/'+name+'.glb',gltf=>{
        try{
          const bb=new THREE.Box3().setFromObject(gltf.scene);
          const size=new THREE.Vector3();bb.getSize(size);
          byName[name].forEach((pl,idx)=>{
            const m=cloneSkinned(gltf.scene);
            const sc=pl[3]/Math.max(size.y,0.001);
            m.scale.setScalar(sc);
            const holder=new THREE.Group();
            holder.position.set(w3x(pl[1]),-bb.min.y*sc,w3z(pl[2]));
            holder.rotation.y=pl[4];
            m.traverse(o=>{if(o.isMesh){o.castShadow=true;o.receiveShadow=true;
              const ms=Array.isArray(o.material)?o.material:[o.material];
              ms.forEach(mm=>{if(mm){if(mm.map)mm.map.anisotropy=8;
                mm.envMapIntensity=0.15;
                if(name.indexOf('elephant')===0)mm.color.setHex(0xcbb9a4);
                if(name==='cat')mm.color.setHex(0xa8845e);
                if(name==='dog')mm.color.setHex(0x9a7a52);
                if(name==='cow')mm.color.setHex(0xd8c2a4);
                if(name.indexOf('peacock')===0)mm.color.setHex(0xd8e2f0);
                mm.roughness=Math.max(mm.roughness||0.7,0.6);}});}});
            holder.add(m);scene.add(holder);W3.animalsLoaded++;
            if(pl[5]==='sway'){
              W3.animalMixers.push({sway:holder,baseY:holder.position.y,ph:idx*2.1+pl[1]%7});
            }else if(gltf.animations.length){
              const mixer=new THREE.AnimationMixer(m);
              const clip=gltf.animations.find(c=>c.name===pl[5])||
                gltf.animations.find(c=>/idle/i.test(c.name))||gltf.animations[0];
              if(clip)mixer.clipAction(clip).play();
              W3.animalMixers.push({mixer,holder,ph:idx});
            }
          });
        }catch(e){console.warn('animal place failed',name,e);}
      },undefined,e=>console.warn('animal load failed',name,e));
      });
    });
  }
  W3.updateAnimals=function(dt,t){
    const ax=w3x(W.player.x),az=w3z(W.player.y);
    for(const a of W3.animalMixers){
      const h=a.holder||a.sway;
      if(h){const dx=h.position.x-ax,dz=h.position.z-az;
        const far=dx*dx+dz*dz>3600;h.visible=!far;if(far)continue;}
      if(a.mixer)a.mixer.update(dt);
      if(a.sway){a.sway.rotation.z=Math.sin(t*0.7+a.ph)*0.018;
        a.sway.position.y=(a.baseY||0)+Math.abs(Math.sin(t*0.9+a.ph))*0.03;}
    }
  };
  const blob=new THREE.Mesh(new THREE.CircleGeometry(0.62,20),
    new THREE.MeshBasicMaterial({color:0x000000,transparent:true,opacity:0.42,depthWrite:false}));
  blob.rotation.x=-Math.PI/2;blob.position.y=0.03;scene.add(blob);
  W3.blob=blob;
  W3.markerGroup=new THREE.Group();scene.add(W3.markerGroup);
  function npcFigure(seed){return dressNPC(seed,false);}
  W3.dressNPC=dressNPC;
  W3.rebuildMarkers=function(){
    const _oldNPCs=new Set(W3.npcs.map(n=>n.g));
    W3.npcMixers=W3.npcMixers.filter(n=>!_oldNPCs.has(n.parent));
    W3.sprites=W3.sprites.filter(e=>!_oldNPCs.has(e.parent));
    while(W3.markerGroup.children.length){
      const c=W3.markerGroup.children.pop();
      c.traverse(o=>{if(o.geometry&&o.geometry.dispose)o.geometry.dispose();});
      W3.markerGroup.remove(c);}
    W3.markers={};W3.npcs=[];
    if(!W.data)return;
    W.data.encounters.forEach((e,i)=>{
      const g=new THREE.Group();g.position.set(w3x(e.x),0,w3z(e.y));
      const col=e.kind==='mentor'?0xb388ff:
        e.status==='completed'?0x6ee7a8:
        e.status==='locked'?0x8a93b8:0xf6c453;
      // plinth + NPC giver + floating gem + light beam
      cyl(0.85,1.05,0.34,M.wallDark,0,0.17,0,g,14);
      const npc=npcFigure(i);npc.position.set(0,0.34,0);
      attachSprite(npc,e.kind==='mentor'?'mentor':W3.spriteRole(i,false));
      attachModelNPC(npc,e.kind==='mentor'?'mentor':W3.spriteRole(i,false),i,false,false);
      npc.rotation.y=(i*1.7)%6.28;g.add(npc);
      W3.npcs.push({g:npc,ph:i*1.3});
      const gem=new THREE.Mesh(new THREE.OctahedronGeometry(0.30),
        new THREE.MeshStandardMaterial({color:col,emissive:col,
          emissiveIntensity:0.85,roughness:0.25}));
      gem.position.y=2.85;g.add(gem);
      const beam=new THREE.Mesh(new THREE.CylinderGeometry(0.16,0.34,7.5,12,1,true),
        new THREE.MeshBasicMaterial({color:col,transparent:true,opacity:0.10,
          blending:THREE.AdditiveBlending,depthWrite:false,side:THREE.DoubleSide}));
      beam.position.y=3.75;g.add(beam);
      const ring=new THREE.Mesh(new THREE.TorusGeometry(1.05,0.02,6,36),
        new THREE.MeshBasicMaterial({color:col,transparent:true,opacity:0.45}));
      ring.rotation.x=Math.PI/2;ring.position.y=0.06;g.add(ring);
      const gl=new THREE.Sprite(new THREE.SpriteMaterial({map:gTex,
        color:col,transparent:true,depthWrite:false,opacity:0.8,
        blending:THREE.AdditiveBlending}));
      gl.scale.set(3.4,3.4,1);gl.position.y=2.85;g.add(gl);
      W3.markerGroup.add(g);
      W3.markers[e.id]={g,gem,beam,ring,enc:e};
    });
  };
  // ---- ambient animals in 3D (share ANIMALS 2D positions) ----
  W3.animalObjs=ANIMALS.map(a=>{
    const g=new THREE.Group();scene.add(g);
    const parts={};
    if(a.kind==='snake'){
      parts.segs=[];
      const scaleTex=makeTex(128,(ctx,sz)=>{ctx.fillStyle='#3d5a2a';ctx.fillRect(0,0,sz,sz);
        for(let r=0;r<8;r++)for(let c=0;c<8;c++){ctx.strokeStyle='rgba(190,220,140,.55)';
          ctx.lineWidth=2;ctx.beginPath();ctx.arc(c*16+(r%2)*8,r*16,9,0,Math.PI);ctx.stroke();}},3,1);
      const snakeMat=new THREE.MeshStandardMaterial({map:scaleTex,roughness:0.42,metalness:0.12});
      const bellyMat=new THREE.MeshStandardMaterial({color:0x9aa86a,roughness:0.7});
      for(let i=0;i<11;i++){const seg=new THREE.Mesh(
        new THREE.SphereGeometry(0.16-(i*0.009),10,8),i%2?snakeMat:bellyMat);
        seg.scale.set(1.25,0.62,1);seg.castShadow=true;g.add(seg);
        parts.segs.push(seg);}
      const hood=new THREE.Mesh(new THREE.SphereGeometry(0.30,12,9),snakeMat);
      hood.scale.set(0.55,1.15,1.05);hood.castShadow=true;g.add(hood);
      parts.hood=hood;
      for(const sz of[-0.13,0.13]){const eye=new THREE.Mesh(
        new THREE.SphereGeometry(0.035,8,6),
        new THREE.MeshBasicMaterial({color:0xffd97a}));
        eye.position.set(0.16,0.16,sz);hood.add(eye);}
      const tongue=box(0.03,0.015,0.34,new THREE.MeshBasicMaterial({color:0xd23b4e}),0,0,0,g);
      parts.tongue=tongue;
    }else if(a.kind==='peacock'){
      const blue=new THREE.MeshStandardMaterial({color:0x1448a8,roughness:0.45,metalness:0.35});
      const body=new THREE.Mesh(new THREE.SphereGeometry(0.34,14,11),blue);
      body.scale.set(1.25,0.9,0.85);body.position.y=0.55;body.castShadow=true;g.add(body);
      const neck=cyl(0.07,0.10,0.62,blue,0.42,0.98,0,g,9);neck.rotation.z=-0.35;
      const head=new THREE.Mesh(new THREE.SphereGeometry(0.15,12,9),blue);
      head.position.set(0.58,1.32,0);g.add(head);
      cyl(0.01,0.05,0.30,M.gold,0.58,1.56,0,g,6);
      const beak=cyl(0.005,0.035,0.22,M.trunk,0.76,1.30,0,g,7);beak.rotation.z=1.35;
      for(const sz of[-0.09,0.09]){const eye=new THREE.Mesh(
        new THREE.SphereGeometry(0.028,8,6),
        new THREE.MeshBasicMaterial({color:0x140f0c}));
        eye.position.set(0.66,1.38,sz);g.add(eye);}
      // tail fan with eye spots
      parts.tail=new THREE.Group();parts.tail.position.set(-0.42,0.62,0);g.add(parts.tail);
      const tailTex=makeTex(128,(ctx,s)=>{ctx.fillStyle='#14532e';ctx.fillRect(0,0,s,s);
        for(let i=0;i<26;i++){const x=8+(i%6)*21,y=10+Math.floor(i/6)*26;
          ctx.fillStyle='#1d7a4a';ctx.beginPath();ctx.ellipse(x,y,8,11,0,0,7);ctx.fill();
          ctx.fillStyle='#1448a8';ctx.beginPath();ctx.ellipse(x,y,4.5,6.5,0,0,7);ctx.fill();
          ctx.fillStyle='#f6c453';ctx.beginPath();ctx.arc(x,y,2,0,7);ctx.fill();}},1,1);
      for(let i=0;i<7;i++){const feather=new THREE.Mesh(
        new THREE.PlaneGeometry(0.34,1.9),
        new THREE.MeshStandardMaterial({map:tailTex,side:THREE.DoubleSide,roughness:0.8}));
        feather.position.y=0.85;
        const pivot=new THREE.Group();pivot.rotation.z=0.85;
        pivot.rotation.y=(i-3)*0.30;pivot.add(feather);parts.tail.add(pivot);}
      for(const sz of[-0.14,0.14])cyl(0.025,0.025,0.5,M.trunk,0.05,0.25,sz,g,6);
    }else if(a.kind==='monkey'){
      const fur=new THREE.MeshStandardMaterial({color:0x6b5138,roughness:1});
      const body=new THREE.Mesh(new THREE.SphereGeometry(0.30,12,9),fur);
      body.scale.set(0.9,1.15,0.85);body.position.y=0.45;body.castShadow=true;g.add(body);
      const head=new THREE.Mesh(new THREE.SphereGeometry(0.20,12,9),fur);
      head.position.y=0.92;g.add(head);
      const face=new THREE.Mesh(new THREE.SphereGeometry(0.15,10,8),M.skin);
      face.scale.set(0.9,0.9,0.6);face.position.set(0,0.88,0.13);g.add(face);
      for(const sx of[-0.07,0.07]){const eye=new THREE.Mesh(
        new THREE.SphereGeometry(0.026,8,6),
        new THREE.MeshBasicMaterial({color:0x140f0c}));
        eye.position.set(sx,0.95,0.26);g.add(eye);
        const ear=new THREE.Mesh(new THREE.SphereGeometry(0.075,9,7),fur);
        ear.scale.set(0.45,1,1);ear.position.set(sx*2.6,0.95,0);g.add(ear);}
      parts.tail=cyl(0.03,0.045,0.95,fur,-0.28,0.75,0,g,7);
      parts.tail.rotation.z=0.9;
      for(const sx of[-0.30,0.30]){const a2=limb(0.06,0.045,0.55,fur);
        a2.position.set(sx,0.68,0);g.add(a2);}
    }else if(a.kind==='cat'){
      const fur=new THREE.MeshStandardMaterial({color:0x8a6a4a,roughness:1});
      const body=new THREE.Mesh(new THREE.SphereGeometry(0.26,12,9),fur);
      body.scale.set(1.35,0.8,0.8);body.position.y=0.34;body.castShadow=true;g.add(body);
      const head=new THREE.Mesh(new THREE.SphereGeometry(0.17,12,9),fur);
      head.position.set(0.38,0.52,0);g.add(head);
      for(const sz of[-0.10,0.10]){cyl(0.01,0.06,0.17,fur,0.36,0.72,sz,g,5);
        const eye=new THREE.Mesh(new THREE.SphereGeometry(0.030,8,6),
          new THREE.MeshBasicMaterial({color:0x7ae0a8}));
        eye.position.set(0.53,0.56,sz*0.75);g.add(eye);}
      parts.tail=cyl(0.03,0.045,0.62,fur,-0.42,0.55,0,g,7);
      parts.tail.rotation.z=-0.8;
      for(const sx of[-0.22,0.22])for(const sz of[-0.13,0.13])
        cyl(0.04,0.035,0.34,fur,sx,0.17,sz,g,6);
    }else{ // owl / bat
      const dark=new THREE.MeshStandardMaterial({color:0x2c2438,roughness:1,side:THREE.DoubleSide});
      const body=new THREE.Mesh(new THREE.SphereGeometry(0.20,10,8),dark);
      body.scale.set(1.2,0.85,0.85);g.add(body);
      parts.wings=[];
      for(const sx of[-1,1]){const wing=new THREE.Mesh(
        new THREE.PlaneGeometry(1.05,0.42),dark);
        wing.position.x=sx*0.58;const pivot=new THREE.Group();
        pivot.add(wing);g.add(pivot);parts.wings.push(pivot);}
      if(a.kind==='owl'){for(const sx of[-0.08,0.08]){
        const eye=new THREE.Mesh(new THREE.SphereGeometry(0.045,8,6),
          new THREE.MeshBasicMaterial({color:0xffd97a}));
        eye.position.set(0.20,0.06,sx);g.add(eye);}}
    }
    if(['snake','peacock','cat'].includes(a.kind))
      attachSprite(g,a.kind);
    return {a,g,parts};
  });
  // fireflies
  const ffGeo=new THREE.BufferGeometry();const fp=[];
  for(let i=0;i<420;i++)fp.push((Math.random()-0.5)*105,0.5+Math.random()*3.2,
    (Math.random()-0.5)*52);
  ffGeo.setAttribute('position',new THREE.Float32BufferAttribute(fp,3));
  W3.fireflies=new THREE.Points(ffGeo,new THREE.PointsMaterial({
    color:0xffe9a8,size:0.11,map:glowTex(),transparent:true,opacity:0.72,alphaTest:0.01,
    blending:THREE.AdditiveBlending,depthWrite:false}));
  scene.add(W3.fireflies);
  // ---- input: drag orbit + wheel zoom (touch drag look) ----
  const cvs=canvas;let dragId=null,lastX=0,lastY=0;
  cvs.addEventListener('pointerdown',e=>{W.active=true;audioInit();
    dragId=e.pointerId;lastX=e.clientX;lastY=e.clientY;
    cvs.setPointerCapture(e.pointerId);cvs.focus();});
  cvs.addEventListener('pointermove',e=>{
    if(e.pointerId!==dragId)return;
    W3.yaw-=(e.clientX-lastX)*0.0052;
    W3.pitch=Math.max(0.06,Math.min(1.25,W3.pitch+(e.clientY-lastY)*0.004));
    lastX=e.clientX;lastY=e.clientY;});
  const endDrag=e=>{if(e.pointerId===dragId)dragId=null;};
  cvs.addEventListener('pointerup',endDrag);
  cvs.addEventListener('pointercancel',endDrag);
  cvs.addEventListener('wheel',e=>{e.preventDefault();
    W3.dist=Math.max(4,Math.min(16,W3.dist+e.deltaY*0.012));},{passive:false});
  wEl('qualityBtn').addEventListener('click',()=>{
    W3.quality=W3.quality==='high'?'low':'high';
    wEl('qualityBtn').textContent=W3.quality==='high'?'HQ':'LQ';
    applyQuality();toast('🎨 Graphics: '+W3.quality.toUpperCase(),1600);});
  function applyQuality(){
    const dpr=W3.quality==='high'?Math.min(devicePixelRatio||1,1.5):1; // HQ full-res (M-series)
    renderer.setPixelRatio(dpr);
    renderer.shadowMap.enabled=W3.quality==='high';
    W3.moon.castShadow=W3.quality==='high';
    scene.traverse(o=>{if(o.material)o.material.needsUpdate=true;});
    resize3D();
  }
  W3.applyQuality=applyQuality;
  W3.setQuality=function(q){W3.quality=q;
    wEl('qualityBtn').textContent=q==='high'?'HQ':'LQ';
    W3.autoDegraded=false;applyQuality();};
  function resize3D(){
    const w=stage.clientWidth,h=stage.clientHeight;
    if(!w||!h)return;
    renderer.setSize(w,h,false);
    camera.aspect=w/h;camera.updateProjectionMatrix();
  }
  W3.resize=resize3D;resize3D();applyQuality();
  addEventListener('resize',()=>{if(W3.ready)resize3D();});
  document.addEventListener('fullscreenchange',
    ()=>setTimeout(()=>{if(W3.ready)resize3D();},80));
  window.__world3d=W3; // dev/screenshot inspection (no UI teleport)
  W3.place=function(px,py,yaw,pitch,dist){
    W.player.x=px;W.player.y=py;
    if(yaw!==undefined)W3.yaw=yaw;
    if(pitch!==undefined)W3.pitch=pitch;
    if(dist!==undefined)W3.dist=dist;
    W3.heading=yaw!==undefined?yaw+Math.PI:W3.heading;
  };
}
// ---- 3D frame: camera-relative movement, animation, render ----
function movePlayer3D(dt){
  const fwd=(W.keys['w']||W.keys['arrowup']?1:0)-
            (W.keys['s']||W.keys['arrowdown']?1:0)-W.joy.y;
  const strafe=(W.keys['d']||W.keys['arrowright']?1:0)-
               (W.keys['a']||W.keys['arrowleft']?1:0)+W.joy.x;
  const m=Math.hypot(fwd,strafe);
  W.player.moving=m>0.15&&!W.fainting;
  W.player.run=!!W.keys['shift'];
  if(!W.player.moving)return;
  // camera forward on ground plane (yaw): forward = away from camera
  const fx=-Math.sin(W3.yaw),fz=-Math.cos(W3.yaw);
  const rx=-fz,rz=fx;
  let dx=(fx*fwd+rx*strafe),dz=(fz*fwd+rz*strafe);
  const dm=Math.hypot(dx,dz);dx/=dm;dz/=dm;
  // px space: x east, y south(=+z)
  const speed=W.player.run?330:195;
  const steps=Math.max(1,Math.ceil(speed*dt/8));
  for(let i=0;i<steps;i++){
    const nx=W.player.x+dx*speed*dt/steps;
    if(!collides(nx,W.player.y))W.player.x=nx;
    const ny=W.player.y+dz*speed*dt/steps;
    if(!collides(W.player.x,ny))W.player.y=ny;
  }
  const targetHeading=Math.atan2(dx,dz);
  let diff=targetHeading-W3.heading;
  while(diff>Math.PI)diff-=2*Math.PI;
  while(diff<-Math.PI)diff+=2*Math.PI;
  W3.heading+=diff*Math.min(1,dt*10);
  W.player.frame+=dt*(W.player.run?13:9);
  W.stepTimer-=dt;
  if(W.stepTimer<=0){sfx.step();W.stepTimer=W.player.run?0.26:0.38;}
}
function animateHero(dt,t){
  const h=W3.hero,p=W.player;
  if(W3.heroModel){
    const hm=W3.heroModel;
    let want=p.moving?(p.run?'Run':'Walk'):'Idle';
    if(!hm.clips[want]&&want==='Run')want='Walk';
    if(hm.clips.Walk)hm.clips.Walk.timeScale=
      (p.moving&&p.run&&!hm.clips.Run)?1.7:1.0;
    if(hm.clips[want]&&hm.current!==want){
      const prev=hm.clips[hm.current];
      hm.clips[want].reset().fadeIn(0.25).play();
      if(prev)prev.fadeOut(0.25);
      hm.current=want;}
    hm.mixer.update(dt);
  }
  h.g.position.set(w3x(p.x),0,w3z(p.y));
  h.g.rotation.y=W3.heading;
  W3.blob.position.set(w3x(p.x),0.03,w3z(p.y));
  const sw=p.moving?Math.sin(p.frame)*(p.run?0.85:0.62):0;
  const idle=W.reduced?0:Math.sin(t*1.8)*0.02;
  h.lL.hip.rotation.x=sw;h.lR.hip.rotation.x=-sw;
  h.lL.knee.rotation.x=Math.max(0,-Math.sin(p.frame-0.6))*(p.moving?0.9:0);
  h.lR.knee.rotation.x=Math.max(0,Math.sin(p.frame-0.6))*(p.moving?0.9:0);
  h.aL.sh.rotation.x=-sw*0.8+idle;h.aR.sh.rotation.x=sw*0.8-idle;
  h.aL.sh.rotation.z=0.10;h.aR.sh.rotation.z=-0.10;
  h.aL.el.rotation.x=-0.22-Math.max(0,sw)*0.35;
  h.aR.el.rotation.x=-0.22-Math.max(0,-sw)*0.35;
  h.hips.position.y=0.98+(p.moving?Math.abs(Math.sin(p.frame))*0.055:0)+idle*0.4;
  h.hips.rotation.z=p.moving?Math.sin(p.frame)*0.05:0;
  h.torso.rotation.y=p.moving?Math.sin(p.frame)*0.10:Math.sin(t*0.6)*0.03;
  h.headG.rotation.y=p.moving?0:Math.sin(t*0.45)*0.14;
  if(W3.sashTail)W3.sashTail.rotation.x=
    (p.moving?(p.run?0.55:0.32):0.08)+Math.sin(t*2.6)*0.06;
}
function frameWorld3D(dt,t){
  if(!W3.ready)return;
  W3.t+=dt;
  movePlayer3D(dt);
  animateHero(dt,t);
  const px=w3x(W.player.x),pz=w3z(W.player.y);
  // third-person orbit camera (concept: hero centre-frame from behind)
  // camera collision: pull in when a wall/structure blocks the orbit
  let camDist=W3.dist*0.18;
  outer:
  for(let f=1;f>0.18;f-=0.06){
    // sample the whole hero->camera segment, not just the endpoint,
    // so the camera never ends up on the far side of a wall
    for(let g=0.25;g<=1.001;g+=0.125){
      const tx=W.player.x+Math.sin(W3.yaw)*Math.cos(W3.pitch)*W3.dist*f*g/0.04;
      const ty=W.player.y+Math.cos(W3.yaw)*Math.cos(W3.pitch)*W3.dist*f*g/0.04;
      if(collides(tx,ty))continue outer;
    }
    camDist=W3.dist*f;break;
  }
  const cx=px+Math.sin(W3.yaw)*Math.cos(W3.pitch)*camDist;
  const cz=pz+Math.cos(W3.yaw)*Math.cos(W3.pitch)*camDist;
  const cy=1.7+Math.sin(W3.pitch)*camDist;
  const sway=W.reduced?0:Math.sin(t*0.9)*0.035;
  W3.camera.position.lerp((W3._camV=W3._camV||new THREE.Vector3()).set(cx+sway,Math.max(0.7,cy)+
    (W.reduced?0:Math.sin(t*1.27)*0.025),cz),Math.min(1,dt*7));
  // concept framing: hero lower-centre, architecture towering above
  const lookX=px+Math.sin(W3.yaw+Math.PI/2)*0.55;
  const lookZ=pz+Math.cos(W3.yaw+Math.PI/2)*0.55;
  W3.camera.lookAt(lookX,1.95,lookZ);
  // moon shadow frustum follows hero
  W3.moon.position.set(px-38,52,pz-30);
  W3.moon.target.position.set(px,0,pz);
  // markers refresh when backend state changes
  const sig=W.data?W.data.encounters.map(e=>e.id+':'+e.status).join('|'):'';
  if(sig!==W3.sig){W3.sig=sig;W3.rebuildMarkers();}
  for(const id in W3.markers){const mk=W3.markers[id];
    mk.gem.rotation.y+=dt*2.2;
    mk.gem.position.y=2.85+(W.reduced?0:Math.sin(t*2.4+mk.g.position.x)*0.16);
    const near=W.nearEnc&&W.nearEnc.id===id;
    mk.ring.scale.setScalar(near?1.35+Math.sin(t*6)*0.1:1);
    mk.beam.material.opacity=near?0.26:0.10;}
  for(const n of W3.npcs)n.g.position.y=0.34+
    (W.reduced?0:Math.sin(t*1.7+n.ph)*0.03);
  // flames flicker (diya pools of light)
  for(const f of W3.flames){
    if(f.x!==undefined&&(f.x-px)*(f.x-px)+(f.z-pz)*(f.z-pz)>1600){
      if(f.g)f.g.visible=false;continue;}
    if(f.g)f.g.visible=true;
    const fl=W.reduced?1:0.86+0.22*Math.sin(t*11+f.ph)+
      0.10*Math.sin(t*23+f.ph*2);
    f.fl.scale.set(0.55*f.s*fl,0.85*f.s*(2-fl)*0.92,1);
    f.gl.material.opacity=0.55+0.3*fl*0.5;}
  for(const L of W3.lampLights)
    L.pl.intensity=L.base*(W.reduced?1:0.88+0.16*Math.sin(t*9+L.ph));
  if(W3.sanctumLight)W3.sanctumLight.intensity=
    0.95*(W.reduced?1:0.92+0.12*Math.sin(t*7.3));
  for(const hl of W3.hangLamps)hl.rotation.z=
    W.reduced?0:Math.sin(t*0.9+hl.position.x)*0.045;
  // sky life
  if(!W.reduced){W3.stars.rotation.y+=dt*0.0035;
    W3.stars.material.opacity=0.78+0.22*Math.sin(t*2.1);
    W3.fireflies.position.y=Math.sin(t*0.8)*0.35;
    W3.fireflies.material.opacity=0.6+0.4*Math.sin(t*3.1);
    W3.shootT-=dt;
    if(W3.shootT<0){W3.shootT=7+Math.random()*11;
      W3.shoot.position.set(px+(Math.random()-0.5)*160,72+Math.random()*30,
        pz-150);W3.shoot.material.opacity=0.95;}
    if(W3.shoot.material.opacity>0){
      W3.shoot.position.x+=dt*46;W3.shoot.position.y-=dt*14;
      W3.shoot.material.opacity-=dt*0.85;}
  }
  // water: tank ripple + ocean waves + foam + glitter
  if(W3.oceanUniforms&&!W.reduced)W3.oceanUniforms.uTime.value=t;
  if(!W.reduced&&((W3.frameNo=(W3.frameNo||0)+1)%2===0)){
    const tw=W3.tankWater.geometry.attributes.position;
    for(let i=0;i<tw.count;i++){
      tw.setZ(i,Math.sin(tw.getX(i)*1.6+t*2.2)*0.028+
                Math.cos(tw.getY(i)*2.1+t*1.7)*0.022);}
    tw.needsUpdate=true;
    const op=W3.ocean.geometry.attributes.position,base=W3.oceanBase;
    for(let i=0;i<op.count;i++){
      const bx=base[i*3],by=base[i*3+1];
      op.setZ(i,Math.sin(bx*0.32+t*1.5)*0.22+
                Math.cos(by*0.24+t*1.1)*0.18+
                Math.sin((bx+by)*0.14+t*0.7)*0.14);}
    op.needsUpdate=true;if(W3.frameNo%6===0)W3.ocean.geometry.computeVertexNormals();
    W3.foam.position.x=w3x(2442)+Math.sin(t*0.9)*0.85;
    W3.foam.material.opacity=0.34+0.22*Math.sin(t*1.8);
    W3.glitter.material.opacity=0.55+0.4*Math.sin(t*3.7);
    W3.boats.forEach((b,i)=>{b.position.y=0.25+Math.sin(t*1.2+i*2.1)*0.16;
      b.rotation.z=Math.sin(t*0.9+i)*0.045;});
    W3.beamPivot.rotation.y+=dt*0.42;
    for(const p of W3.palms)p.crown.rotation.z=Math.sin(t*1.1+p.ph)*0.05;
    if(W3.flag){const fp=W3.flag.geometry.attributes.position,fb=W3.flagBase;
      for(let i=0;i<fp.count;i++){
        fp.setZ(i,Math.sin(fb[i*3]*2.6+t*5.2)*0.13*(fb[i*3]+0.95)/1.9);}
      fp.needsUpdate=true;}
  }
  // animals sync from shared 2D sim
  for(const o of W3.animalObjs){
    const a=o.a;
    o.g.position.set(w3x(a.x),
      (a.kind==='owl'||a.kind==='bat')?9.5+Math.sin(t*1.7+a.t)*1.2:
      a.kind==='monkey'?4.75:0,w3z(a.y));
    if(a.kind==='snake'){
      const fleeing=Math.hypot(a.x-W.player.x,a.y-W.player.y)<95;
      o.parts.segs.forEach((seg,i)=>{
        const back=i*0.30;
        seg.position.set(-back,0.13,
          Math.sin(t*(fleeing?13:6)-i*0.85)*0.17*(i/11+0.25));});
      o.parts.hood.position.set(0.34,fleeing?0.52:0.34,0);
      o.parts.tongue.position.set(0.62,fleeing?0.5:0.32,0);
      o.parts.tongue.visible=Math.sin(t*7+a.t)>0.55;
      o.g.rotation.y=Math.atan2(W.player.x-a.x,W.player.y-a.y)-Math.PI/2;
    }else if(a.kind==='peacock'){
      o.g.rotation.y=a.dir>0?Math.PI/2:-Math.PI/2;
      if(o.parts.tail)o.parts.tail.rotation.x=
        W.reduced?0:Math.sin(t*1.4+a.t)*0.06;
    }else if(a.kind==='owl'||a.kind==='bat'){
      o.g.rotation.y=Math.PI/2;
      o.parts.wings.forEach((w,i)=>{
        w.rotation.z=(i?1:-1)*Math.sin(t*(a.kind==='bat'?13:6)+a.t)*0.65;});
    }else{
      o.g.rotation.y=(a.vx||a.dir)>0?Math.PI/2:-Math.PI/2;
      o.g.position.y+=W.reduced?0:Math.abs(Math.sin(t*7+a.t))*0.05;
      if(o.parts.tail)o.parts.tail.rotation.x=Math.sin(t*3.4+a.t)*0.3;
    }
  }
  if((W3._cullT=(W3._cullT||0)+dt)>0.3){W3._cullT=0;
    if(W3.propObjs)for(const m of W3.propObjs){
      const dx=m.position.x-px,dz=m.position.z-pz;
      m.visible=dx*dx+dz*dz<3600;} // props <60m (fog range)
    for(const id in W3.markers){const mk=W3.markers[id];
      const dx=mk.g.position.x-px,dz=mk.g.position.z-pz;
      mk.g.visible=dx*dx+dz*dz<3600;}} // markers/NPCs <60m
  if(window.frameLively3D)frameLively3D(dt,t);
  if(W3.updateSprites)W3.updateSprites(dt,t);
  if(W3.updateNPCModels&&W3.charMode==='models')W3.updateNPCModels(dt);if(W3.updateAnimals)W3.updateAnimals(dt,t);
  if(W3.pumpLoadQueue)W3.pumpLoadQueue(dt);
  frameGraphicsMax(dt,t);
  renderFrame3D(dt,t);
}

// ================= GRAPHICS-MAX: post chain, density, intro =================
// Custom minimal composer: scene -> RT -> bright/bloom blur composite
// with indigo/gold grade, vignette, subtle grain. HQ only; LQ and
// auto-degraded frames render direct (office-laptop safe).
W3.post=null;W3.fpsEMA=60;W3.autoDegraded=false;W3.stats={};
function buildPost(){
  const rt=new THREE.WebGLRenderTarget(2,2,{samples:4});
  const quadScene=new THREE.Scene();
  const quadCam=new THREE.OrthographicCamera(-1,1,1,-1,0,1);
  const mat=new THREE.ShaderMaterial({
    uniforms:{tDiffuse:{value:rt.texture},uRes:{value:new THREE.Vector2(2,2)},
      uTime:{value:0},uBloom:{value:0.72}},
    depthTest:false,depthWrite:false,
    vertexShader:'varying vec2 vUv;void main(){vUv=uv;'+
      'gl_Position=vec4(position.xy,0.0,1.0);}',
    fragmentShader:[
    'varying vec2 vUv;uniform sampler2D tDiffuse;',
    'uniform vec2 uRes;uniform float uTime;uniform float uBloom;',
    'vec3 bright(vec3 c){float l=max(c.r,max(c.g,c.b));',
    ' return c*smoothstep(0.72,1.35,l);}',
    'void main(){',
    ' vec3 col=texture2D(tDiffuse,vUv).rgb;',
    ' vec2 px=1.0/uRes;',
    // 13-tap two-scale bloom (cheap, wide glow like concept lamps)
    ' vec3 bloom=vec3(0.0);',
    ' for(int i=0;i<8;i++){float a=float(i)*0.785398;',
    '  vec2 o=vec2(cos(a),sin(a));',
    '  bloom+=bright(texture2D(tDiffuse,vUv+o*px*3.0).rgb);',
    '  bloom+=bright(texture2D(tDiffuse,vUv+o*px*9.0).rgb)*0.8;',
    '  bloom+=bright(texture2D(tDiffuse,vUv+o*px*20.0).rgb)*0.55;}',
    ' bloom/=18.8;',
    ' col+=bloom*uBloom*vec3(1.05,0.88,0.62);',
    // colour grade: indigo shadows, gold highlights, gentle S-curve
    ' float lum=dot(col,vec3(0.299,0.587,0.114));',
    ' col=mix(col,col*vec3(0.86,0.94,1.34),smoothstep(0.42,0.0,lum)*0.72);',
    ' col=mix(col,col*vec3(1.16,1.0,0.76),smoothstep(0.42,1.0,lum)*0.62);',
    ' col=max(col-0.035,0.0)/0.965;', // black point crush
    ' col=mix(col,col*col*(3.0-2.0*col),0.58);', // strong S-curve
    ' lum=dot(col,vec3(0.299,0.587,0.114));',
    ' float vib=1.34-0.35*max(max(col.r,col.g),col.b);',
    ' col=mix(vec3(lum),col,vib);', // vibrance (protects highlights)
    ' col=col/(col+0.22)*1.22;', // highlight rolloff
    // vignette + edge softness (fake DoF) + subtle grain
    ' float d=distance(vUv,vec2(0.5,0.46));',
    ' col*=smoothstep(1.02,0.38,d)*0.52+0.48;',
    ' float grain=fract(sin(dot(vUv*uRes+uTime*60.0,',
    '   vec2(12.9898,78.233)))*43758.5453);',
    ' col+=(grain-0.5)*0.028;',
    ' gl_FragColor=vec4(col,1.0);}'
    ].join('\n')});
  const quad=new THREE.Mesh(new THREE.PlaneGeometry(2,2),mat);
  quad.frustumCulled=false;quadScene.add(quad);
  W3.post={rt,quadScene,quadCam,mat};
}
function renderFrame3D(dt,t){
  const renderer=W3.renderer;
  // FPS guardrail: sustained low FPS auto-disables post (then shadows)
  if(dt>0&&dt<0.5)W3.fpsEMA=W3.fpsEMA*0.95+(1/dt)*0.05;
  W3.degradeTier=W3.degradeTier||0;
  if(W3.quality==='high'&&W3.t>5&&W3.fpsEMA<28&&
      W3.t-(W3._degradeAt||0)>4){
    W3._degradeAt=W3.t;W3.degradeTier++;
    if(W3.degradeTier===1){W3.autoDegraded=true;
      toast('🎨 Auto quality: post-processing off to keep it smooth.',2600);}
    else if(W3.degradeTier===2){
      W3.renderer.setPixelRatio(1.15);
      if(W3.moon&&W3.moon.shadow.map){W3.moon.shadow.map.dispose();
        W3.moon.shadow.map=null;W3.moon.shadow.mapSize.set(1024,1024);}
      if(W3.resize)W3.resize();
      toast('🎨 Auto quality: resolution/shadows reduced.',2600);}
    else if(W3.degradeTier===3&&W3.moon){W3.moon.castShadow=false;
      toast('🎨 Auto quality: shadows off to keep it smooth.',2600);}}
  const usePost=W3.quality==='high'&&!W3.autoDegraded;
  if(usePost){
    if(!W3.post)buildPost();
    const size=new THREE.Vector2();
    renderer.getDrawingBufferSize(size);
    if(W3.post.rt.width!==size.x||W3.post.rt.height!==size.y){
      W3.post.rt.setSize(size.x,size.y);
      W3.post.mat.uniforms.uRes.value.set(size.x,size.y);}
    W3.post.mat.uniforms.uTime.value=W.reduced?0:t;
    renderer.setRenderTarget(W3.post.rt);
    renderer.info.autoReset=false;renderer.info.reset();
    renderer.render(W3.scene,W3.camera);
    W3._sceneInfo={calls:renderer.info.render.calls,
      triangles:renderer.info.render.triangles};
    renderer.info.autoReset=true;
    renderer.setRenderTarget(null);
    renderer.render(W3.post.quadScene,W3.post.quadCam);
  }else{
    renderer.setRenderTarget(null);
    renderer.render(W3.scene,W3.camera);
  }
  const info=usePost&&W3._sceneInfo?W3._sceneInfo:renderer.info.render;
  W3.stats={fps:Math.round(W3.fpsEMA),drawCalls:info.calls,
    triangles:info.triangles,quality:W3.quality,
    post:usePost,autoDegraded:W3.autoDegraded};
}
function buildGraphicsMax(){
  if(W3.gfxBuilt||!W3.ready)return;W3.gfxBuilt=true;
  const scene=W3.scene,M=W3.M,box=W3.box,cyl=W3.cyl;
  const dummy=new THREE.Object3D();
  const gTex=glowTex();
  // light pools + reflection streaks under lamp rows (concept floor)
  const poolMat=new THREE.MeshBasicMaterial({map:gTex,color:0xffa845,
    transparent:true,opacity:0.20,blending:THREE.AdditiveBlending,
    depthWrite:false});
  const pools=new THREE.InstancedMesh(new THREE.PlaneGeometry(3.4,3.4),
    poolMat,150);
  let pi=0;
  const poolSpots=[];
  for(let i=0;i<15;i++){poolSpots.push([170+i*38,505],[170+i*38,955]);}
  for(let i=0;i<12;i++){poolSpots.push([820+i*58,600],[820+i*58,820]);}
  for(let i=0;i<10;i++)poolSpots.push([1560+i*62,655]);
  for(let i=0;i<8;i++)poolSpots.push([2120+i*38,760+i*46]);
  for(const [x,y] of poolSpots){
    if(pi>=150)break;
    dummy.position.set(w3x(x),0.035,w3z(y));
    dummy.rotation.set(-Math.PI/2,0,0);
    dummy.scale.set(1,1.7,1);dummy.updateMatrix();
    pools.setMatrixAt(pi++,dummy.matrix);}
  pools.count=pi;scene.add(pools);W3.lightPools=pools;
  // tall brass standing lamps flanking mandapam aisle (concept 1)
  for(let i=0;i<7;i++)for(const ay of[520,940]){
    const g=new THREE.Group();
    g.position.set(w3x(210+i*72),0,w3z(ay));
    cyl(0.05,0.30,1.65,M.brass,0,0.82,0,g,10);
    cyl(0.46,0.16,0.26,M.brass,0,1.78,0,g,12);
    cyl(0.02,0.10,0.42,M.gold,0,2.08,0,g,8);
    const fl=new THREE.Sprite(new THREE.SpriteMaterial({map:flameTex(),
      transparent:true,depthWrite:false,blending:THREE.AdditiveBlending}));
    fl.scale.set(0.85,1.25,1);fl.position.y=2.12;g.add(fl);
    const gl=new THREE.Sprite(new THREE.SpriteMaterial({map:gTex,
      transparent:true,depthWrite:false,opacity:0.65,
      blending:THREE.AdditiveBlending}));
    gl.scale.set(3.6,3.6,1);gl.position.y=2.1;g.add(gl);
    scene.add(g);
    W3.flames.push({fl,gl,ph:Math.random()*9,s:1.5});
  }
  // god-ray cones: sanctum doorway + hanging lamps
  const rayMat=new THREE.MeshBasicMaterial({color:0xffc95e,transparent:true,
    opacity:0.10,blending:THREE.AdditiveBlending,depthWrite:false,
    side:THREE.DoubleSide});
  const sanctumRay=new THREE.Mesh(new THREE.ConeGeometry(2.6,11,20,1,true),
    rayMat);
  sanctumRay.position.set(w3x(420),2.6,w3z(430));
  sanctumRay.rotation.x=Math.PI/2.25;scene.add(sanctumRay);
  W3.godRays=[sanctumRay];
  for(const hx of[260,420,580])for(const hy of[560,820]){
    const ray=new THREE.Mesh(new THREE.ConeGeometry(1.5,4.6,16,1,true),
      rayMat.clone());ray.material.opacity=0.055;
    ray.position.set(w3x(hx),2.7,w3z(hy));scene.add(ray);
    W3.godRays.push(ray);}
  // flower garlands strung between mandapam pillars (instanced)
  const garland=new THREE.InstancedMesh(new THREE.SphereGeometry(0.058,7,6),
    new THREE.MeshStandardMaterial({roughness:0.75}),420);
  const gCols=[new THREE.Color(0xf2a03d),new THREE.Color(0xe85a8a),
    new THREE.Color(0xffffff),new THREE.Color(0xc2182e)];
  let gi=0;
  const garlandRuns=[];
  for(let i=0;i<6;i++){garlandRuns.push([210+i*84,470,294+i*84,470]);
    garlandRuns.push([210+i*84,990,294+i*84,990]);}
  for(const [x1,y1,x2,y2] of garlandRuns){
    for(let i=0;i<26&&gi<420;i++){const f=i/25;
      dummy.position.set(w3x(x1+(x2-x1)*f),
        4.35-Math.sin(f*Math.PI)*0.8,w3z(y1+(y2-y1)*f));
      dummy.rotation.set(0,0,0);dummy.scale.setScalar(1);
      dummy.updateMatrix();garland.setMatrixAt(gi,dummy.matrix);
      garland.setColorAt(gi,gCols[gi%4]);gi++;}}
  garland.count=gi;scene.add(garland);
  // carved parapet blocks along courtyard + tank rim (instanced)
  const parapet=new THREE.InstancedMesh(new THREE.BoxGeometry(0.62,0.85,0.34),
    M.vimana,180);
  let qi=0;
  for(let i=0;i<44&&qi<180;i++){
    for(const [x,y,ry] of [[790+i*16.5,205,0],[790+i*16.5,1195,0]]){
      dummy.position.set(w3x(x),5.0,w3z(y));
      dummy.rotation.set(0,ry,0);dummy.scale.setScalar(1);
      dummy.updateMatrix();parapet.setMatrixAt(qi++,dummy.matrix);}}
  for(let i=0;i<26&&qi<180;i++){
    dummy.position.set(w3x(1068+i*11),1.05,w3z(438));
    dummy.rotation.set(0,0,0);dummy.scale.setScalar(1);
    dummy.updateMatrix();parapet.setMatrixAt(qi++,dummy.matrix);
    if(qi<180){dummy.position.set(w3x(1068+i*11),1.05,w3z(592));
      dummy.updateMatrix();parapet.setMatrixAt(qi++,dummy.matrix);}}
  parapet.count=qi;scene.add(parapet);
  // wet-sand sheen strip + extra foam lines at shoreline
  const wet=new THREE.Mesh(new THREE.PlaneGeometry(3.2,56),
    new THREE.MeshStandardMaterial({color:0x6e5836,roughness:0.18,
      metalness:0.45,transparent:true,opacity:0.75}));
  wet.rotation.x=-Math.PI/2;wet.position.set(w3x(2426),0.045,0);
  wet.receiveShadow=true;scene.add(wet);
  W3.foamLines=[];
  for(let i=0;i<4;i++){
    const foam=new THREE.Mesh(new THREE.PlaneGeometry(0.55,56),
      new THREE.MeshBasicMaterial({color:0xeaf6ff,transparent:true,
        opacity:0.34-i*0.06,depthWrite:false}));
    foam.rotation.x=-Math.PI/2;
    foam.position.set(w3x(2446+i*26),0.16+i*0.012,0);
    scene.add(foam);W3.foamLines.push({foam,i});}
  // hero rim light + warm key that follows Chozhan (concept portrait light)
  W3.heroRim=new THREE.PointLight(0xffc478,0.42,9,1.9);
  scene.add(W3.heroRim);
  W3.heroMoonRim=null; // dropped: point-light budget (was 30 total)
  // pooled nearest-lamp lights (budget: 10 HQ, repositioned to closest diyas)
  W3.poolLights=[];
  for(let i=0;i<4;i++){
    const pl=new THREE.PointLight(0xffa845,0.85,13,1.85);
    scene.add(pl);W3.poolLights.push(pl);}
  W3.poolSpots=poolSpots;
  // extra hero detail: flowing sash cloth segments + crown glints
  if(W3.hero){
    const clothMat=new THREE.MeshStandardMaterial({color:0x9e1b24,
      roughness:0.62,side:THREE.DoubleSide,emissive:0x1c0206});
    W3.sashCloth=[];
    let parent=W3.hero.torso;
    for(let i=0;i<4;i++){
      const seg=new THREE.Group();
      seg.position.set(i===0?-0.34:0,i===0?0.05:-0.34,i===0?-0.22:0);
      const cloth=new THREE.Mesh(new THREE.PlaneGeometry(0.34,0.38,3,3),
        clothMat);
      cloth.position.y=-0.18;cloth.castShadow=true;seg.add(cloth);
      const trim=new THREE.Mesh(new THREE.PlaneGeometry(0.36,0.05),M.gold);
      trim.position.y=-0.36;seg.add(trim);
      parent.add(seg);parent=seg;W3.sashCloth.push(seg);}
    for(let i=0;i<7;i++){
      const glint=new THREE.Sprite(new THREE.SpriteMaterial({map:gTex,
        color:0xffe9a8,transparent:true,depthWrite:false,opacity:0.8,
        blending:THREE.AdditiveBlending}));
      glint.scale.set(0.34,0.34,1);
      glint.position.set((Math.random()-0.5)*0.5,1.95+Math.random()*0.45,
        (Math.random()-0.5)*0.3);
      W3.hero.g.add(glint);}
  }
  // ===== CINEMATIC ATMOSPHERE PACK (kill Minecraft flatness) =====
  // contact-shadow decals: dark radial pools grounding pillars/NPCs/props
  const contactMat=new THREE.MeshBasicMaterial({map:gTex,color:0x000000,
    transparent:true,opacity:0.34,depthWrite:false});
  const contacts=new THREE.InstancedMesh(new THREE.PlaneGeometry(2.6,2.6),
    contactMat,220);
  let ci=0;const contactSpots=[];
  for(let i=0;i<9;i++)for(const py of[360,560,760,960])contactSpots.push([200+i*68,py]);
  for(let i=0;i<14;i++)contactSpots.push([830+i*52,300],[830+i*52,1050]);
  for(let i=0;i<10;i++)contactSpots.push([1560+i*48,560],[1560+i*48,900]);
  if(window.WORLD&&WORLD.encounters)for(const e of WORLD.encounters)
    contactSpots.push([e.x,e.y]);
  for(const [x,y] of contactSpots){
    if(ci>=220)break;
    dummy.position.set(w3x(x),0.028,w3z(y));
    dummy.rotation.set(-Math.PI/2,0,0);dummy.scale.set(1,1,1);
    dummy.updateMatrix();contacts.setMatrixAt(ci++,dummy.matrix);}
  contacts.count=ci;contacts.renderOrder=1;scene.add(contacts);
  // dust motes drifting in lamp light (mandapam + courtyard)
  const dustN=W3.quality==='high'?900:300;
  const dustPos=new Float32Array(dustN*3);
  for(let i=0;i<dustN;i++){
    const zone=i%3;
    const bx=zone===0?120+Math.random()*600:zone===1?800+Math.random()*650:1520+Math.random()*480;
    const by=300+Math.random()*750;
    dustPos[i*3]=w3x(bx);dustPos[i*3+1]=0.3+Math.random()*3.6;
    dustPos[i*3+2]=w3z(by);}
  const dustGeo=new THREE.BufferGeometry();
  dustGeo.setAttribute('position',new THREE.BufferAttribute(dustPos,3));
  W3.dust=new THREE.Points(dustGeo,new THREE.PointsMaterial({
    color:0xffd9a0,size:0.03,map:glowTex(),transparent:true,opacity:0.09,alphaTest:0.01,
    blending:THREE.AdditiveBlending,depthWrite:false}));
  scene.add(W3.dust);
  // instanced grass tufts + flowers + fallen petals + stones (density)
  const tuftGeo=new THREE.ConeGeometry(0.16,0.55,5);
  const tuftMat=new THREE.MeshStandardMaterial({color:0x071a0d,
    roughness:1,envMapIntensity:0.02});
  const tufts=new THREE.InstancedMesh(tuftGeo,tuftMat,700);
  let ti=0;
  for(let i=0;i<700;i++){
    const zone=Math.random();
    const bx=zone<0.6?780+Math.random()*680:1520+Math.random()*500;
    const by=(Math.random()<0.5?190+Math.random()*220:980+Math.random()*220);
    dummy.position.set(w3x(bx),0.24,w3z(by));
    dummy.rotation.set((Math.random()-0.5)*0.35,Math.random()*6.28,
      (Math.random()-0.5)*0.35);
    const sc=0.22+Math.random()*0.38;dummy.scale.set(sc,sc,sc);
    dummy.updateMatrix();tufts.setMatrixAt(ti++,dummy.matrix);}
  tufts.count=ti;scene.add(tufts);
  const flowerGeo=new THREE.SphereGeometry(0.09,7,6);
  const flowerMat=new THREE.MeshStandardMaterial({roughness:0.6,
    emissiveIntensity:0.35});
  const flowers=new THREE.InstancedMesh(flowerGeo,flowerMat,420);
  const fCols=[0xffb52e,0xff7a3c,0xf6e7c8,0xe75480,0xffd23e]
    .map(c=>new THREE.Color(c));
  for(let i=0;i<420;i++){
    const bx=760+Math.random()*1300,by=220+Math.random()*980;
    dummy.position.set(w3x(bx),0.16+Math.random()*0.3,w3z(by));
    dummy.rotation.set(0,0,0);
    const sc=0.3+Math.random()*0.4;dummy.scale.set(sc,sc*0.7,sc);
    dummy.updateMatrix();flowers.setMatrixAt(i,dummy.matrix);
    flowers.setColorAt(i,fCols[i%fCols.length]);}
  if(flowers.instanceColor)flowers.instanceColor.needsUpdate=true;
  scene.add(flowers);
  const stoneGeo=new THREE.DodecahedronGeometry(0.22,0);
  const stones=new THREE.InstancedMesh(stoneGeo,M.wallDark,180);
  for(let i=0;i<180;i++){
    const bx=100+Math.random()*2600,by=200+Math.random()*1000;
    dummy.position.set(w3x(bx),0.08,w3z(by));
    dummy.rotation.set(Math.random()*3,Math.random()*3,Math.random()*3);
    const sc=0.35+Math.random()*0.9;dummy.scale.set(sc,sc*0.55,sc);
    dummy.updateMatrix();stones.setMatrixAt(i,dummy.matrix);}
  scene.add(stones);
  // clay pots along paths (instanced lathe-ish cylinders)
  const potGeo=new THREE.CylinderGeometry(0.20,0.30,0.52,10);
  const potMat=new THREE.MeshStandardMaterial({color:0x452818,
    roughness:0.82,bumpScale:0.4});
  const pots=new THREE.InstancedMesh(potGeo,potMat,36);
  for(let i=0;i<36;i++){
    const side=i%2?1:-1;
    const bx=180+(i>>1)*34,by=730+side*215;
    dummy.position.set(w3x(bx),0.26,w3z(by));
    dummy.rotation.set(0,Math.random()*6.28,0);dummy.scale.set(1,1,1);
    dummy.updateMatrix();pots.setMatrixAt(i,dummy.matrix);}
  scene.add(pots);
  // stronger hero/NPC rim separation from background
  if(W3.heroRim){W3.heroRim.intensity=0.32;W3.heroRim.distance=12;}
  
}
function frameGraphicsMax(dt,t){
  if(!W3.gfxBuilt){buildGraphicsMax();return;}
  const px=w3x(W.player.x),pz=w3z(W.player.y);
  // dynamic sky time (paused hidden by frame loop; static reduced-motion)
  if(W3.skyUniforms){
    W3.skyUniforms.uReduced.value=W.reduced?1:0;
    W3.skyUniforms.uQuality.value=W3.quality==='high'?1:0.5;
    if(!W.reduced&&!document.hidden)W3.skyUniforms.uTime.value+=dt;
  }
  if(W3.moonSpr&&!W.reduced){
    const pulse=1+Math.sin(t*0.7)*0.035;
    W3.moonSpr.scale.set(64*pulse,64*pulse,1);
    W3.moonSpr.material.opacity=0.92+Math.sin(t*0.7)*0.08;}
  if(W3.heroRim){
    const back=W3.heading+Math.PI;
    W3.heroRim.position.set(px+Math.sin(back)*2.6,2.6,pz+Math.cos(back)*2.6);}
  if(W3.poolLights&&W3.poolSpots&&
      (W3._poolT=(W3._poolT||0)+dt)>0.3){W3._poolT=0;
    const sorted=W3.poolSpots
      .map(([x,y])=>[(x-W.player.x)**2+(y-W.player.y)**2,x,y])
      .sort((a,b)=>a[0]-b[0]).slice(0,4);
    W3.poolLights.forEach((pl,i)=>{
      const s=sorted[i];if(!s)return;
      pl.position.set(w3x(s[1]),1.15,w3z(s[2]));
      pl.intensity=W3.quality==='high'?0.85:0.4;});}
  if(W3.sashCloth)W3.sashCloth.forEach((seg,i)=>{
    seg.rotation.x=(W.player.moving?(W.player.run?0.34:0.18):0.05)+
      (W.reduced?0:Math.sin(t*3.1-i*0.9)*0.13);
    seg.rotation.z=W.reduced?0:Math.sin(t*2.2-i)*0.08;});
  if(W3.foamLines&&!W.reduced)W3.foamLines.forEach(({foam,i})=>{
    foam.position.x=w3x(2446+i*26)+Math.sin(t*0.9-i*0.7)*1.1;
    foam.material.opacity=0.26+0.16*Math.sin(t*1.7-i);});
  if(W3.dust&&!W.reduced){
    W3.dust.position.y=Math.sin(t*0.24)*0.22;
    W3.dust.position.x=Math.sin(t*0.11)*0.6;
    W3.dust.material.opacity=0.10+0.05*Math.sin(t*1.7);}
  if(W3.godRays&&!W.reduced)W3.godRays.forEach((ray,i)=>{
    ray.material.opacity=(i===0?0.10:0.055)*
      (0.85+0.3*Math.sin(t*1.3+i*1.7));});
}
// ---- intro cinematic: cutscene -> gameplay at mandapam spawn ----
W3.introSeen=false;W3.introPlaying=false;
function playIntro(replay){
  const ov=wEl('introOverlay'),vid=wEl('introVideo');
  if(!ov||!vid)return;
  if(W3.introPlaying)return;
  if(!replay&&W3.introSeen)return;
  const saver=!!(navigator.connection&&navigator.connection.saveData);
  ov.style.display='block';W3.introPlaying=true;
  if(!vid.getAttribute('src'))vid.src='/static/intro.mp4';
  wEl('introFade').style.opacity='0';
  const canAuto=!W.reduced&&!saver;
  wEl('introPlay').style.display=canAuto?'none':'block';
  vid.onended=()=>endIntro();
  vid.onerror=()=>{ // no intro.mp4 supplied yet: never block the game
    if(!replay)endIntro(true);
    else{toast('🎬 Intro cinematic not installed yet.',2600);endIntro(true);}};
  if(canAuto)startIntroPlayback();
}
function startIntroPlayback(){
  const vid=wEl('introVideo');if(!vid)return;
  wEl('introPlay').style.display='none';
  vid.muted=false;
  const p=vid.play();
  if(p&&p.catch)p.catch(()=>{vid.muted=true;
    const p2=vid.play();
    if(p2&&p2.catch)p2.catch(()=>endIntro(true));});
}
function endIntro(instant){
  const ov=wEl('introOverlay'),vid=wEl('introVideo');
  if(!ov)return;
  W3.introSeen=true;W3.introPlaying=false;
  const finish=()=>{ov.style.display='none';
    if(vid){vid.onerror=null;vid.onended=null;vid.pause();
      try{vid.currentTime=0;}catch(e){}}
    // fade into gameplay matching cutscene end framing: mandapam aisle,
    // hero lower-centre, sanctum ahead
    // opening level: the Chola Vision courtyard (world3d_vision); the
    // mandapam placement stays as the fallback if it cannot start
    if(window.enterVision)enterVision();
    else if(W3.place)W3.place(420,860,Math.PI,0.14,7.6);
    W3.heading=Math.PI;};
  if(instant||W.reduced){finish();return;}
  wEl('introFade').style.opacity='1';
  setTimeout(finish,920);
}

// ================= Lively world: exploration layer =================
const LIVELY={built:false,folk:[],kids:[],collectibles:[],found:0,
  lore:[],vistas:[],eventT:26,meteorT:70,petals:null,smoke:[],
  birds:[],fish:[],elephant:null,photo:false};
const LORE=[
 {x:980,y:640,title:'🪨 Lore Stone — The Vimana',
  text:'Periya Koil vimana rises ~66m, built c.1010 CE under Raja Raja Chozhan — a single granite mountain of devotion. DS analogy: a well-architected monolith core with clean tiers; each tier (service) smaller, clearer, load-bearing.'},
 {x:1210,y:660,title:'🪨 Lore Stone — The Tank',
  text:'Temple tanks stored monsoon water for the whole town — a shared buffer against drought. DS analogy: a cache/queue absorbs bursts so the source (database/river) is never hammered directly.'},
 {x:1750,y:560,title:'🪨 Lore Stone — Inscriptions',
  text:'Chola inscriptions are an append-only audit log carved in stone: grants, taxes, repairs — nothing edited, only added. DS analogy: event sourcing / double-entry ledger. History is truth; totals are derived.'},
 {x:2180,y:560,title:'🪨 Lore Stone — The Coast',
  text:'Chola ships traded to Southeast Asia; harbours needed lighthouses, manifests and reconciliation of cargo. DS analogy: providers, settlement reports and exactly-once delivery across an unreliable sea (network).'},
 {x:560,y:1120,title:'🪨 Lore Stone — The Guilds',
  text:'Merchant guilds (nagaram) ran markets with standard weights and dispute courts. DS analogy: API contracts, idempotency keys and schema validation — trust through verifiable rules.'}];
const GOLD_LAMPS=[[150,320],[700,980],[820,200],[1450,1120],[1080,380],
 [1520,500],[1980,980],[2050,260],[2280,1240],[2420,300],[420,1120],[1320,1240]];
function buildLively3D(){
  if(LIVELY.built||!W3.ready)return;LIVELY.built=true;
  const scene=W3.scene,M=W3.M,box=W3.box,cyl=W3.cyl;
  const dummy=new THREE.Object3D();
  // ---- agraharam lane: houses along plaza south + market stalls ----
  const houseCols=[0xc9a86a,0xb87a52,0xd9c9a8,0xa86a7a,0x9ab87a];
  function house(px,py,rot,col){
    const g=new THREE.Group();g.position.set(w3x(px),0,w3z(py));
    g.rotation.y=rot;
    const wallMat=new THREE.MeshStandardMaterial({color:col,roughness:0.92});
    box(5.2,3.1,4.4,wallMat,0,1.55,0,g);
    const roof=cyl(0.05,4.1,1.9,new THREE.MeshStandardMaterial({
      color:0x7a3b26,roughness:0.95}),0,4.05,0,g,4);
    roof.rotation.y=Math.PI/4;roof.scale.z=0.82;
    box(1.0,2.0,0.12,M.wood,0,1.0,2.24,g);
    for(const wx of[-1.7,1.7]){const win=box(0.85,0.95,0.1,
      new THREE.MeshBasicMaterial({color:0xffc95e}),wx,1.8,2.24,g);}
    box(5.6,0.28,1.5,M.wood,0,2.55,2.75,g); // porch
    for(const sx of[-2.5,2.5])cyl(0.09,0.11,2.5,M.wood,sx,1.25,3.35,g,7);
    scene.add(g);return g;
  }
  for(let i=0;i<5;i++)house(1620+i*105,1120,Math.PI,houseCols[i]);
  for(let i=0;i<3;i++)house(830+i*120,1280,Math.PI,houseCols[(i+2)%5]);
  function stall(px,py,rot,col){
    const g=new THREE.Group();g.position.set(w3x(px),0,w3z(py));
    g.rotation.y=rot;
    box(3.0,1.05,1.6,M.wood,0,0.55,0,g);
    for(const sx of[-1.4,1.4])for(const sz of[-0.75,0.75])
      cyl(0.05,0.06,2.5,M.wood,sx,1.25,sz,g,6);
    const canopy=box(3.5,0.12,2.3,new THREE.MeshStandardMaterial({
      color:col,roughness:0.9,side:THREE.DoubleSide}),0,2.62,0,g);
    canopy.rotation.x=0.14;
    const goodsCols=[0xd9822e,0xa83226,0x7a9a3a,0xe0aa3e,0x8e5a2e];
    for(let i=0;i<9;i++){const s=new THREE.Mesh(
      new THREE.SphereGeometry(0.13,9,7),new THREE.MeshStandardMaterial({
        color:goodsCols[i%5],roughness:0.6}));
      s.position.set(-1.15+(i%3)*1.1,1.22,-0.42+Math.floor(i/3)*0.42);
      s.castShadow=true;g.add(s);}
    scene.add(g);return g;
  }
  stall(1700,940,0.2,0x9e1b24);stall(1860,940,-0.15,0x2e5a6b);
  stall(1780,1040,Math.PI,0xc96f2e);stall(960,1240,0,0x5a7a2e);
  stall(2240,860,0.7,0x8e3b26);
  // banyan tree + well + milestones + pier + rocks
  const banyan=new THREE.Group();banyan.position.set(w3x(1900),0,w3z(420));
  cyl(0.55,0.85,4.6,M.trunk,0,2.3,0,banyan,9);
  for(let i=0;i<7;i++){const a=i/7*6.28;
    cyl(0.09,0.14,3.4,M.trunk,Math.cos(a)*2.6,1.7,Math.sin(a)*2.6,banyan,6);}
  for(let i=0;i<8;i++){const blob=new THREE.Mesh(
    new THREE.SphereGeometry(2.3-Math.random()*0.7,11,8),
    new THREE.MeshStandardMaterial({color:0x1e4d2a,roughness:1}));
    const a=i/8*6.28;blob.position.set(Math.cos(a)*2.2,5.6+Math.random(),Math.sin(a)*2.2);
    blob.castShadow=true;banyan.add(blob);}
  scene.add(banyan);
  const well=new THREE.Group();well.position.set(w3x(1660),0,w3z(820));
  cyl(1.05,1.15,0.95,M.wall,0,0.48,0,well,14);
  const wellWater=new THREE.Mesh(new THREE.CircleGeometry(0.92,16),M.water);
  wellWater.rotation.x=-Math.PI/2;wellWater.position.y=0.82;well.add(wellWater);
  for(const sx of[-1.05,1.05])cyl(0.07,0.09,2.3,M.wood,sx,1.15,0,well,7);
  box(2.6,0.14,1.5,M.wood,0,2.42,0,well);scene.add(well);
  for(let i=0;i<6;i++){const ms=box(0.42,1.0,0.42,M.granite,
    w3x(1560+i*95),0.5,w3z(585));ms.rotation.y=0.4;}
  const pier=new THREE.Group();pier.position.set(w3x(2430),0,w3z(980));
  box(13,0.32,2.4,M.wood,6.2,0.85,0,pier);
  for(let i=0;i<6;i++)for(const sz of[-1,1])
    cyl(0.13,0.15,1.5,M.trunk,i*2.4+0.4,0.2,sz,pier,7);
  scene.add(pier);
  const rockGeo=new THREE.DodecahedronGeometry(1,0);
  const rocks=new THREE.InstancedMesh(rockGeo,
    new THREE.MeshStandardMaterial({color:0x4c463e,roughness:1}),42);
  for(let i=0;i<42;i++){dummy.position.set(w3x(2380+Math.random()*90),
      0.15,w3z(180+Math.random()*1040));
    const sc=0.3+Math.random()*1.15;dummy.scale.set(sc,sc*0.7,sc);
    dummy.rotation.set(Math.random()*3,Math.random()*3,0);
    dummy.updateMatrix();rocks.setMatrixAt(i,dummy.matrix);}
  rocks.castShadow=true;scene.add(rocks);
  // flower gardens (instanced)
  const flowerGeo=new THREE.SphereGeometry(0.075,7,6);
  const flowers=new THREE.InstancedMesh(flowerGeo,
    new THREE.MeshStandardMaterial({roughness:0.8}),260);
  const fCols=[new THREE.Color(0xe85a8a),new THREE.Color(0xf6c453),
    new THREE.Color(0xffffff),new THREE.Color(0xb388ff),new THREE.Color(0xff7a4d)];
  for(let i=0;i<260;i++){
    const zones=[[850,1050],[1550,880],[2050,1050],[620,1120],[1900,500]];
    const z=zones[i%zones.length];
    dummy.position.set(w3x(z[0]+(Math.random()-0.5)*260),0.22,
      w3z(z[1]+(Math.random()-0.5)*170));
    dummy.scale.setScalar(0.8+Math.random());dummy.rotation.set(0,0,0);
    dummy.updateMatrix();flowers.setMatrixAt(i,dummy.matrix);
    flowers.setColorAt(i,fCols[i%5]);}
  scene.add(flowers);
  // festival string lights across plaza + market
  const bulbGeo=new THREE.SphereGeometry(0.055,8,6);
  const bulbs=new THREE.InstancedMesh(bulbGeo,
    new THREE.MeshBasicMaterial({color:0xd9a84e}),150);
  let bulbI=0;
  for(const [x1,y1,x2,y2] of [[1560,620,1980,620],[1640,900,1940,900],
      [820,1180,1180,1180]]){
    for(let i=0;i<36&&bulbI<150;i++){const f=i/35;
      dummy.position.set(w3x(x1+(x2-x1)*f),
        4.6-Math.sin(f*Math.PI)*0.85,w3z(y1+(y2-y1)*f));
      dummy.scale.setScalar(1);dummy.rotation.set(0,0,0);
      dummy.updateMatrix();bulbs.setMatrixAt(bulbI++,dummy.matrix);}}
  bulbs.count=bulbI;scene.add(bulbs);LIVELY.bulbs=bulbs;
  // secret garden + old shrine (hidden spots)
  for(let i=0;i<16;i++){const a=i/16*6.28;
    const b=new THREE.Mesh(new THREE.SphereGeometry(0.85,9,7),
      new THREE.MeshStandardMaterial({color:0x1e4d2a,roughness:1}));
    b.position.set(w3x(1400)+Math.cos(a)*3.4,0.55,w3z(240)+Math.sin(a)*3.4);
    b.castShadow=true;scene.add(b);}
  const oldShrine=new THREE.Group();oldShrine.position.set(w3x(240),0,w3z(1180));
  box(2.6,1.9,2.2,M.wallDark,0,0.95,0,oldShrine);
  const osRoof=cyl(0.05,2.1,1.3,M.vimana,0,2.55,0,oldShrine,4);
  osRoof.rotation.y=Math.PI/4;
  const osGlow=new THREE.Sprite(new THREE.SpriteMaterial({map:glowTex(),
    transparent:true,depthWrite:false}));
  osGlow.scale.set(4.5,4.5,1);osGlow.position.set(0,1.1,1.5);oldShrine.add(osGlow);
  scene.add(oldShrine);
  // lore stones
  for(const L of LORE){
    const st=box(0.95,1.55,0.42,M.granite,w3x(L.x),0.78,w3z(L.y));
    st.rotation.y=0.5;st.rotation.z=0.04;
    const cap=cyl(0.02,0.3,0.5,M.gold,w3x(L.x),1.8,w3z(L.y),scene,7);
    LIVELY.lore.push({...L,read:false});
  }
  LIVELY.vistas=[
    {x:1750,y:760,name:'🌌 Vista discovered — Periya Koil from the plaza',seen:false},
    {x:2380,y:700,name:'🌊 Vista discovered — moon-glitter on the Chola coast',seen:false},
    {x:420,y:980,name:'🪔 Vista discovered — the lamp-lit mandapam aisle',seen:false},
    {x:1400,y:240,name:'🌸 Secret garden discovered!',seen:false},
    {x:240,y:1180,name:'🕯️ Old shrine discovered — older than the empire',seen:false}];
  // 12 hidden golden lamps (collectibles, no backend XP)
  const lampCounter=document.createElement('div');
  lampCounter.id='lampCounter';
  lampCounter.style.cssText='position:absolute;left:10px;bottom:58px;z-index:6;'+
    'background:rgba(7,11,36,.72);border:1px solid var(--glass-border);'+
    'border-radius:12px;padding:.35rem .7rem;font-size:.86rem;pointer-events:none';
  lampCounter.textContent='🪔 Golden lamps 0/12';
  wEl('worldStage').appendChild(lampCounter);
  LIVELY.lampCounter=lampCounter;
  for(const [lx,ly] of GOLD_LAMPS){
    const g=new THREE.Group();g.position.set(w3x(lx),1.15,w3z(ly));
    cyl(0.34,0.14,0.2,M.gold,0,0,0,g,12);
    const fl=new THREE.Sprite(new THREE.SpriteMaterial({map:flameTex(),
      transparent:true,depthWrite:false,blending:THREE.AdditiveBlending}));
    fl.scale.set(0.7,1.05,1);fl.position.y=0.45;g.add(fl);
    const gl=new THREE.Sprite(new THREE.SpriteMaterial({map:glowTex(),
      color:0xf6c453,transparent:true,depthWrite:false,
      blending:THREE.AdditiveBlending}));
    gl.scale.set(3.6,3.6,1);gl.position.y=0.4;g.add(gl);
    scene.add(g);
    LIVELY.collectibles.push({g,x:lx,y:ly,got:false,ph:Math.random()*9});
  }
  // ---- townsfolk walking paths + chatter bubbles ----
  const CHATTER=['ஒரு முத்திரை, ஒரு கட்டணம்!','மூடுபனி தோல்வி அல்ல!','கணக்கு சமமாய் நிற்கட்டும்!','வரிசை குறைகிறது!','விளக்குகள் எரிகின்றன!','சோழ நாடு வாழ்க!','பெருவுடையார் அருள் புரிக!','கடல் அலை பாடுகிறது!','தஞ்சை ஒளிரட்டும்!','நன்றி அரசே!'];
  function bubble(text){
    const c=document.createElement('canvas');c.width=512;c.height=112;
    const ctx=c.getContext('2d');
    ctx.fillStyle='rgba(8,11,40,.88)';
    ctx.beginPath();ctx.roundRect(6,6,500,84,20);ctx.fill();
    ctx.strokeStyle='rgba(246,196,83,.8)';ctx.lineWidth=3;ctx.stroke();
    ctx.fillStyle='#ffe9a8';ctx.font='600 30px sans-serif';
    ctx.textAlign='center';ctx.fillText(text,256,58,480);
    const tex=new THREE.CanvasTexture(c);
    const spr=new THREE.Sprite(new THREE.SpriteMaterial({map:tex,
      transparent:true,depthWrite:false,opacity:0.92}));
    spr.scale.set(1.85,0.41,1);return spr;
  }
  const PATHS=[
    [[860,700],[1400,700],[1400,1000],[900,1000]],
    [[1560,700],[2000,700],[2000,980],[1640,980]],
    [[420,980],[420,560],[640,560],[640,980]],
    [[2100,700],[2380,760],[2320,1080],[2120,1020]]];
  for(let i=0;i<14;i++){
    const path=PATHS[i%PATHS.length];
    const fig=npcFigureForLively(i);
    scene.add(fig.g);
    if(W3.attachSprite){const se=W3.attachSprite(fig.g,W3.spriteRole(i,false));se.walking=true;}
    if(W3.attachModelNPC)W3.attachModelNPC(fig.g,W3.spriteRole(i,false),i,false,true);
    const bub=bubble(CHATTER[i%CHATTER.length]);
    bub.position.y=2.65;fig.g.add(bub);
    if(fig.g.userData._spriteEntry)fig.g.userData._spriteEntry.keep.add(bub);
    LIVELY.folk.push({g:fig.g,path,seg:i%path.length,
      f:Math.random(),speed:0.016+Math.random()*0.014,bub,
      chatT:6+Math.random()*14,line:i});
  }
  function npcFigureForLively(seed){return {g:W3.dressNPC(seed,false)};}
  // children playing (small, fast circles near tank/plaza)
  for(let i=0;i<5;i++){
    const fig={g:W3.dressNPC(i+3,true)};
    scene.add(fig.g);
    if(W3.attachSprite){const se=W3.attachSprite(fig.g,'boy');se.walking=true;}
    if(W3.attachModelNPC)W3.attachModelNPC(fig.g,'boy',i,true,true);
    LIVELY.kids.push({g:fig.g,cx:[1120,1780,980,2200,520][i],
      cy:[860,860,520,900,1020][i],r:60+i*14,ph:i*1.7,
      speed:0.55+Math.random()*0.3});
  }
  // ---- temple elephant (gentle giant, courtyard) ----
  const ele=new THREE.Group();
  const eleTex=makeTex(256,(ctx,sz)=>{ctx.fillStyle='#6a6f7d';ctx.fillRect(0,0,sz,sz);
    for(let i=0;i<130;i++){ctx.strokeStyle='rgba(30,32,42,'+(0.15+Math.random()*0.3)+')';
      ctx.lineWidth=1.6;ctx.beginPath();const y=Math.random()*sz;
      ctx.moveTo(0,y);ctx.bezierCurveTo(sz*0.3,y+9,sz*0.7,y-9,sz,y+4);ctx.stroke();}},3,2);
  const eleMat=new THREE.MeshStandardMaterial({map:eleTex,bumpMap:eleTex,bumpScale:0.8,roughness:0.92});
  const eBody=new THREE.Mesh(new THREE.SphereGeometry(1.25,18,13),eleMat);
  eBody.scale.set(1.35,1.05,0.95);eBody.position.y=1.95;eBody.castShadow=true;ele.add(eBody);
  const eHead=new THREE.Mesh(new THREE.SphereGeometry(0.78,16,12),eleMat);
  eHead.position.set(1.85,2.35,0);eHead.castShadow=true;ele.add(eHead);
  for(const sz of[-0.72,0.72]){const ear=new THREE.Mesh(
    new THREE.SphereGeometry(0.55,12,9),eleMat);
    ear.scale.set(0.28,1,0.95);ear.position.set(1.45,2.45,sz);ele.add(ear);}
  LIVELY.trunkSegs=[];
  for(let i=0;i<6;i++){const seg=new THREE.Mesh(
    new THREE.CylinderGeometry(0.20-i*0.022,0.22-i*0.022,0.62,10),eleMat);
    seg.castShadow=true;ele.add(seg);LIVELY.trunkSegs.push(seg);}
  for(const sz of[-0.42,0.42]){const tusk=cyl(0.015,0.07,0.95,M.cream,2.45,1.85,sz,ele,8);
    tusk.rotation.z=1.15;}
  for(const sx of[-1.05,1.05])for(const sz of[-0.62,0.62])
    cyl(0.30,0.36,1.55,eleMat,sx,0.78,sz,ele,11);
  const blanket=box(1.7,0.16,1.65,M.red,-0.1,3.12,0,ele);
  const blanketTrim=box(1.78,0.08,1.73,M.gold,-0.1,3.02,0,ele);
  const bellE=new THREE.Mesh(new THREE.SphereGeometry(0.17,10,8),M.gold);
  bellE.position.set(1.7,1.35,0);ele.add(bellE);
  ele.position.set(w3x(930),0,w3z(560));ele.rotation.y=0.7;
  scene.add(ele);LIVELY.elephant=ele;
  if(W3.attachSprite)W3.attachSprite(ele,'elephant',{wide:true});
  // cows + dogs
  LIVELY.critters=[];
  for(const [cx,cy] of [[880,420],[1960,860],[1640,560]]){
    const cow=new THREE.Group();
    const cowMat=new THREE.MeshStandardMaterial({color:0xe8e2d4,roughness:0.95});
    const b=new THREE.Mesh(new THREE.SphereGeometry(0.62,14,10),cowMat);
    b.scale.set(1.35,0.95,0.85);b.position.y=0.92;b.castShadow=true;cow.add(b);
    const hd=new THREE.Mesh(new THREE.SphereGeometry(0.34,12,9),cowMat);
    hd.scale.set(1.15,0.9,0.8);hd.position.set(0.95,1.15,0);cow.add(hd);
    for(const sz of[-0.3,0.3]){const horn=cyl(0.01,0.05,0.5,M.cream,0.85,1.55,sz,cow,6);
      horn.rotation.x=sz>0?-0.7:0.7;}
    const humpC=new THREE.Mesh(new THREE.SphereGeometry(0.3,10,8),cowMat);
    humpC.position.set(0.45,1.5,0);cow.add(humpC);
    for(const sx of[-0.55,0.55])for(const sz of[-0.32,0.32])
      cyl(0.09,0.08,0.85,cowMat,sx,0.43,sz,cow,7);
    cow.position.set(w3x(cx),0,w3z(cy));cow.rotation.y=Math.random()*6.28;
    scene.add(cow);LIVELY.critters.push({g:cow,kind:'cow',ph:Math.random()*9});
    if(W3.attachSprite)W3.attachSprite(cow,'cow',{wide:true});
  }
  for(const [cx,cy] of [[1760,760],[1020,900],[2260,940]]){
    const dog=new THREE.Group();
    const dogMat=new THREE.MeshStandardMaterial({color:0xa8743c,roughness:1});
    const b=new THREE.Mesh(new THREE.SphereGeometry(0.30,12,9),dogMat);
    b.scale.set(1.4,0.85,0.8);b.position.y=0.42;b.castShadow=true;dog.add(b);
    const hd=new THREE.Mesh(new THREE.SphereGeometry(0.20,11,8),dogMat);
    hd.position.set(0.48,0.62,0);dog.add(hd);
    for(const sz of[-0.11,0.11])cyl(0.01,0.06,0.2,dogMat,0.42,0.84,sz,dog,5);
    const tail=cyl(0.025,0.04,0.5,dogMat,-0.48,0.62,0,dog,6);
    tail.rotation.z=-0.9;dog.userData.tail=tail;
    for(const sx of[-0.28,0.28])for(const sz of[-0.15,0.15])
      cyl(0.045,0.04,0.42,dogMat,sx,0.21,sz,dog,6);
    dog.position.set(w3x(cx),0,w3z(cy));scene.add(dog);
    if(W3.attachSprite)W3.attachSprite(dog,'dog',{wide:true});
    LIVELY.critters.push({g:dog,kind:'dog',ph:Math.random()*9,
      hx:cx,hy:cy,vx:0,vy:0});
  }
  // birds flock + fish + smoke + petals
  for(let i=0;i<16;i++){
    const bird=new THREE.Group();
    const bMat=new THREE.MeshBasicMaterial({color:0x1c2447,side:THREE.DoubleSide});
    const wings=[];
    for(const sx of[-1,1]){const w=new THREE.Mesh(
      new THREE.PlaneGeometry(0.85,0.3),bMat);
      w.position.x=sx*0.45;const pivot=new THREE.Group();
      pivot.add(w);bird.add(pivot);wings.push(pivot);}
    scene.add(bird);
    LIVELY.birds.push({g:bird,wings,ph:i*0.7,off:i});
  }
  for(let i=0;i<6;i++){
    const fish=new THREE.Mesh(new THREE.ConeGeometry(0.11,0.5,8),
      new THREE.MeshStandardMaterial({color:0x9fc4e8,roughness:0.35,metalness:0.6}));
    fish.rotation.z=Math.PI/2;scene.add(fish);
    LIVELY.fish.push({m:fish,ph:i*1.9,
      x:w3x(1210)+(Math.random()-0.5)*7,z:w3z(515)+(Math.random()-0.5)*4});
  }
  const smokeTex=glowTex();
  for(let i=0;i<22;i++){
    const spr=new THREE.Sprite(new THREE.SpriteMaterial({map:smokeTex,
      color:0x9aa4c8,transparent:true,opacity:0.16,depthWrite:false}));
    spr.position.set(w3x(1830),4.6,w3z(1120));scene.add(spr);
    LIVELY.smoke.push({spr,f:i/22});
  }
  const petalGeo=new THREE.BufferGeometry();const pp=[];
  for(let i=0;i<520;i++)pp.push(w3x(420)+(Math.random()-0.5)*16,
    Math.random()*7,w3z(560)+(Math.random()-0.5)*16);
  petalGeo.setAttribute('position',new THREE.Float32BufferAttribute(pp,3));
  LIVELY.petals=new THREE.Points(petalGeo,new THREE.PointsMaterial({
    color:0xf2a7c3,size:0.18,map:glowTex(),transparent:true,opacity:0.85,alphaTest:0.01,depthWrite:false}));
  scene.add(LIVELY.petals);
  // photo mode (C hides HUD)
  document.addEventListener('keydown',e=>{
    if(typingTarget(e))return;
    if(e.key.toLowerCase()==='c'&&W3.mode==='3d'){
      LIVELY.photo=!LIVELY.photo;
      for(const id of ['worldHud','minimap','glossaryBtn','soundBtn',
          'modeToggle','qualityBtn','lampCounter'])
        {const el=wEl(id);if(el)el.style.visibility=
          LIVELY.photo?'hidden':'visible';}
      toast(LIVELY.photo?'📸 Photo mode — C to restore HUD':'HUD restored',1800);
    }});
}
function frameLively3D(dt,t){
  if(!W3.ready||!W3.dressNPC)return;
  if(!LIVELY.built){buildLively3D();return;}
  const px=W.player.x,py=W.player.y;
  // townsfolk walk paths, swing arms, chatter when near
  for(const f of LIVELY.folk){
    f.f+=dt*f.speed;
    if(f.f>=1){f.f=0;f.seg=(f.seg+1)%f.path.length;}
    const a=f.path[f.seg],b=f.path[(f.seg+1)%f.path.length];
    const x=a[0]+(b[0]-a[0])*f.f,y=a[1]+(b[1]-a[1])*f.f;
    f.g.visible=(x-px)*(x-px)+(y-py)*(y-py)<2250000; // <60m
    if(!f.g.visible)continue;
    f.g.position.set(w3x(x),W.reduced?0:Math.abs(Math.sin(t*6+f.line))*0.045,w3z(y));
    f.g.rotation.y=Math.atan2(b[0]-a[0],b[1]-a[1]);
    if(f.g.userData.armL){
      const sw=W.reduced?0:Math.sin(t*6+f.line)*0.5;
      f.g.userData.armL.rotation.x=sw;f.g.userData.armR.rotation.x=-sw;}
    const near=Math.hypot(x-px,y-py)<175;
    f.chatT-=dt;
    if(near&&f.chatT<0){f.chatT=16+Math.random()*14;
      f.line=(f.line+1)%10;
      const old=f.bub;f.g.remove(old);if(old.material.map)old.material.map.dispose();old.material.dispose();
      // rebuild bubble text (cheap, infrequent)
      const c=document.createElement('canvas');c.width=512;c.height=112;
      const ctx=c.getContext('2d');
      ctx.fillStyle='rgba(8,11,40,.88)';
      ctx.beginPath();ctx.roundRect(6,6,500,84,20);ctx.fill();
      ctx.strokeStyle='rgba(246,196,83,.8)';ctx.lineWidth=3;ctx.stroke();
      ctx.fillStyle='#ffe9a8';ctx.font='600 30px sans-serif';
      ctx.textAlign='center';
      const lines=['ஒரு முத்திரை, ஒரு கட்டணம்!','மூடுபனி தோல்வி அல்ல!','கணக்கு சமமாய் நிற்கட்டும்!','வரிசை குறைகிறது!','விளக்குகள் எரிகின்றன!','சோழ நாடு வாழ்க!','பெருவுடையார் அருள் புரிக!','கடல் அலை பாடுகிறது!','தஞ்சை ஒளிரட்டும்!','நன்றி அரசே!'];
      ctx.fillText(lines[f.line],256,58,480);
      f.bub=new THREE.Sprite(new THREE.SpriteMaterial({
        map:new THREE.CanvasTexture(c),transparent:true,depthWrite:false}));
      f.bub.scale.set(3.1,0.68,1);f.bub.position.y=2.65;f.g.add(f.bub);
      if(f.g.userData._spriteEntry)f.g.userData._spriteEntry.keep.add(f.bub);}
    f.bub.material.opacity=near?1:0;
  }
  for(const k of LIVELY.kids){
    const a=t*k.speed+k.ph;
    const x=k.cx+Math.cos(a)*k.r,y=k.cy+Math.sin(a)*k.r*0.7;
    k.g.visible=(x-px)*(x-px)+(y-py)*(y-py)<2250000;
    if(!k.g.visible)continue;
    k.g.position.set(w3x(x),Math.abs(Math.sin(t*9+k.ph))*0.09,w3z(y));
    k.g.rotation.y=Math.atan2(-Math.sin(a),Math.cos(a)*0.7)+Math.PI/2;
  }
  // elephant sway + trunk curl; cows graze; dogs wander+wag
  if(LIVELY.elephant){
    LIVELY.elephant.rotation.y=0.7+Math.sin(t*0.16)*0.22;
    LIVELY.elephant.position.y=Math.sin(t*0.9)*0.03;
    LIVELY.trunkSegs.forEach((seg,i)=>{
      const curl=Math.sin(t*0.8)*0.35;
      seg.position.set(2.45+Math.sin(i*0.42+curl)*0.55,
        2.15-i*0.34+Math.max(0,i-3)*0.16,0);
      seg.rotation.z=0.5+curl*0.4+i*0.14;});
  }
  for(const c of LIVELY.critters){
    if(c.kind==='cow')c.g.rotation.x=Math.sin(t*0.5+c.ph)*0.02;
    else{ // dog
      if(Math.random()<dt*0.3){c.vx=(Math.random()-0.5)*36;
        c.vy=(Math.random()-0.5)*26;}
      c.hx=Math.max(1500,Math.min(2450,c.hx+c.vx*dt));
      c.hy=Math.max(220,Math.min(1250,c.hy+c.vy*dt));
      c.g.position.set(w3x(c.hx),Math.abs(Math.sin(t*10+c.ph))*0.05,w3z(c.hy));
      if(c.vx)c.g.rotation.y=Math.atan2(c.vx,c.vy)-Math.PI/2;
      if(c.g.userData.tail)c.g.userData.tail.rotation.x=Math.sin(t*11+c.ph)*0.6;
    }
  }
  // birds flock circling temple; fish jump; smoke; petals
  if(!W.reduced){
    LIVELY.birds.forEach((b,i)=>{
      const a=t*0.11+b.ph*0.24;
      const R=34+Math.sin(b.ph)*7;
      b.g.position.set(Math.cos(a)*R+(i%4)*1.6-2,26+Math.sin(t*0.7+b.ph)*2.4,
        -12+Math.sin(a)*R*0.62);
      b.g.rotation.y=-a;
      b.wings.forEach((w,j)=>{w.rotation.z=(j?1:-1)*Math.sin(t*7+b.ph*3)*0.6;});
    });
    for(const f of LIVELY.fish){
      const cyc=(t*0.32+f.ph)%1;
      if(cyc<0.16){const k=cyc/0.16;
        f.m.visible=true;
        f.m.position.set(f.x+k*1.4,0.55+Math.sin(k*Math.PI)*0.85,f.z);
        f.m.rotation.z=Math.PI/2-Math.cos(k*Math.PI)*0.9;
      }else f.m.visible=false;
    }
    for(const s of LIVELY.smoke){
      s.f+=dt*0.07;if(s.f>1)s.f=0;
      s.spr.position.set(w3x(1830)+s.f*3.4+Math.sin(t+s.f*9)*0.4,
        4.6+s.f*7.5,w3z(1120)-s.f*1.6);
      const sc=1.2+s.f*4.6;s.spr.scale.set(sc,sc,1);
      s.spr.material.opacity=0.17*(1-s.f);
    }
    if(LIVELY.petals){LIVELY.petals.rotation.y=t*0.03;
      LIVELY.petals.position.y=-((t*0.35)%3.5);}
    if(LIVELY.bulbs)LIVELY.bulbs.material.color.setHSL(
      0.11,0.85,0.62+0.14*Math.sin(t*3.2));
  }
  // collectibles: bob/spin, collect on proximity
  for(const c of LIVELY.collectibles){
    if(c.got)continue;
    c.g.position.y=1.15+(W.reduced?0:Math.sin(t*2.2+c.ph)*0.22);
    c.g.rotation.y+=dt*1.8;
    if(Math.hypot(c.x-px,c.y-py)<62){
      c.got=true;c.g.visible=false;LIVELY.found++;
      if(LIVELY.lampCounter)LIVELY.lampCounter.textContent=
        '🪔 Golden lamps '+LIVELY.found+'/12';
      sfx.heal();
      toast('🪔 Hidden golden lamp found! '+LIVELY.found+'/12'+
        (LIVELY.found===12?' — 🏆 Lamp Keeper of Periya Koil!':''),3600);
    }
  }
  // vistas / hidden spots discovery
  for(const v of LIVELY.vistas){
    if(!v.seen&&Math.hypot(v.x-px,v.y-py)<130){
      v.seen=true;toast(v.name,4200);sfx.bell();}
  }
  // lore stones: proximity prompt target for E
  W.nearLore=null;
  for(const L of LIVELY.lore)
    if(Math.hypot(L.x-px,L.y-py)<85)W.nearLore=L;
  // dynamic ambient events
  LIVELY.eventT-=dt;
  if(LIVELY.eventT<0&&!document.hidden){
    LIVELY.eventT=42+Math.random()*40;
    const events=[
      ()=>{sfx.bell();toast('🔔 The temple bell tolls — birds scatter over the vimana.',3600);},
      ()=>{toast('🛎️ Market bell! Stalls are lively in the agraharam lane (plaza south).',4200);},
      ()=>{toast('🗼 The lighthouse sweeps the coast — Replica Boats quest waits at the beach.',4200);},
      ()=>{sfx.hiss();toast('🐍 A snake crosses the path somewhere in the grass… harmless, Majesty.',3800);},
      ()=>{toast('🌸 Flower petals drift through the mandapam air.',3400);}];
    events[Math.floor(Math.random()*events.length)]();
  }
  LIVELY.meteorT-=dt;
  if(LIVELY.meteorT<0){LIVELY.meteorT=95+Math.random()*70;
    if(!W.reduced){toast('☄️ Meteor shower over Periya Koil!',4200);
      W3.shootT=0.1;}}
}
function openLore(L){
  panel('<h3>'+esc(L.title)+'</h3><p>'+linkify(L.text)+'</p>'+
    '<button onclick="closePanel()">Close (Esc)</button>');
  if(!L.read){L.read=true;sfx.blip();}
}

// Default to 3D when WebGL exists; honest 2D fallback otherwise.
if(webglOk())setWorldMode('3d');else setWorldMode('2d');
// Beauty-shot mode (?shot=mandapam|beach|courtyard|vista|hero-close
// &q=low): hide HUD, skip intro, fixed cinematic framing. Dev aid.
(function(){
  const q=new URLSearchParams(location.search);
  const shot=q.get('shot');if(!shot||shot.indexOf('vision')===0)return; // vision shots: world3d_vision
  W3.introSeen=true;
  if(q.get('q')==='low')W3.quality='low';
  const st=document.createElement('style');
  st.textContent='#worldStage{position:fixed!important;inset:0;'+
    'height:100vh!important;z-index:999;background:#04061e}'+
    '#worldStage>*:not(#world3dCanvas){display:none!important}';
  document.head.appendChild(st);
  const SHOTS={mandapam:[505,885,0.12,0.13,5.8],
    beach:[2140,770,-1.35,0.16,7.4],
    courtyard:[1160,880,-0.1,0.14,7.4],
    vista:[1760,700,1.57,0.15,8.6],
    'hero-close':[505,850,0.12,0.10,3.0],
    'hero-front':[505,850,3.26,0.10,3.0]};
  const cfg=SHOTS[shot]||SHOTS.mandapam;
  const iv=setInterval(()=>{
    if(!W3.ready||!W3.place)return;
    clearInterval(iv);
    if(q.get('q')==='low'&&W3.setQuality)W3.setQuality('low');
    const stage=wEl('worldStage');
    document.body.appendChild(stage); // escape transformed ancestors
    stage.style.cssText='position:fixed;inset:0;height:100vh;z-index:999';
    Array.from(stage.children).forEach(c=>{
      if(c.id!=='world3dCanvas')c.style.display='none';});
    W3.place(cfg[0],cfg[1],cfg[2],cfg[3],cfg[4]);
    if(shot==='hero-front')W3.heading=cfg[2];
    if(W3.resize)W3.resize();
    window.__shotReady=true;
  },200);
})();
"""
