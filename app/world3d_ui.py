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
"""

WORLD3D_JS = r"""
// ================= Free-Roam World 3D (Three.js, vendored) =================
// Shares W state with the 2D engine: W.player stays in 2D map px
// (2800x1400); 3D maps px -> metres at 25px = 1m, centred on origin.
const W3={ready:false,loading:false,failed:false,mode:'3d',quality:'high',
  yaw:0,pitch:0.17,dist:8.6,heading:Math.PI,sig:'',t:0,
  markers:{},animals:[],flames:[],npcs:[],drag:null};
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
  s.onload=()=>{W3.loading=false;cb(!!window.THREE);};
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
  t.anisotropy=4;if(t.encoding!==undefined)t.encoding=THREE.sRGBEncoding;
  return t;
}
function speckle(ctx,s,n,cols,aMax,rMax){
  for(let i=0;i<n;i++){ctx.fillStyle=cols[i%cols.length];
    ctx.globalAlpha=0.12+Math.random()*aMax;
    const r=1+Math.random()*rMax;
    ctx.beginPath();ctx.arc(Math.random()*s,Math.random()*s,r,0,7);ctx.fill();}
  ctx.globalAlpha=1;
}
function stoneTex(base,joint,rx,ry){return makeTex(256,(ctx,s)=>{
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
  speckle(ctx,s,900,['#000','#fff','#8a7a5a'],0.16,2.2);
},rx,ry);}
function graniteTex(rx,ry){return makeTex(256,(ctx,s)=>{
  ctx.fillStyle='#574a3a';ctx.fillRect(0,0,s,s);
  speckle(ctx,s,5200,['#574a39','#463b2e','#6e5f4a','#38302a','#7d6c52'],0.20,1.3);
  ctx.strokeStyle='rgba(10,8,6,.55)';ctx.lineWidth=2;
  ctx.strokeRect(1,1,s-2,s-2);
  ctx.beginPath();ctx.moveTo(s/2,0);ctx.lineTo(s/2,s);
  ctx.moveTo(0,s/2);ctx.lineTo(s,s/2);ctx.stroke();
},rx,ry);}
function sandTex(rx,ry){return makeTex(256,(ctx,s)=>{
  ctx.fillStyle='#8f7a52';ctx.fillRect(0,0,s,s);
  for(let i=0;i<46;i++){ctx.strokeStyle='rgba(60,44,24,'+(0.1+Math.random()*0.16)+')';
    ctx.lineWidth=2;ctx.beginPath();
    const y=Math.random()*s;ctx.moveTo(0,y);
    ctx.bezierCurveTo(s*0.3,y+9,s*0.6,y-9,s,y+4);ctx.stroke();}
  speckle(ctx,s,3600,['#c9ad76','#6e5836','#e8d29a','#4c3c22'],0.4,1.5);
},rx,ry);}
function grassTex(rx,ry){return makeTex(256,(ctx,s)=>{
  ctx.fillStyle='#1d3320';ctx.fillRect(0,0,s,s);
  for(let i=0;i<2600;i++){ctx.strokeStyle=
    ['#2c5230','#16301c','#3d6b3a','#0f2414'][i%4];
    ctx.globalAlpha=0.5+Math.random()*0.5;ctx.lineWidth=1.4;
    const x=Math.random()*s,y=Math.random()*s;
    ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+(Math.random()-0.5)*5,y-4-Math.random()*6);ctx.stroke();}
  ctx.globalAlpha=1;speckle(ctx,s,240,['#ffe9a8','#7a6a44'],0.25,1.6);
},rx,ry);}
function vimanaTex(){return makeTex(256,(ctx,s)=>{
  ctx.fillStyle='#715a3e';ctx.fillRect(0,0,s,s);
  // rows of sculpted niches: arch + deity silhouette + cornice shadow
  const cols=6,rows=3,cw=s/cols,ch=s/rows;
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
  speckle(ctx,s,1500,['#000','#cbb27e','#3a2f20'],0.3,2);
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
  renderer.toneMappingExposure=1.20;
  if(renderer.outputEncoding!==undefined)
    renderer.outputEncoding=THREE.sRGBEncoding;
  canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();
    toast('⚠️ WebGL context lost — falling back to 2D.',4000);
    W3.ready=false;setWorldMode('2d');});
  const scene=new THREE.Scene();
  scene.fog=new THREE.FogExp2(0x0a1138,0.011);
  const camera=new THREE.PerspectiveCamera(58,1.6,0.1,420);
  W3.renderer=renderer;W3.scene=scene;W3.camera=camera;
  // ---- lights: moonlight key + indigo hemisphere + warm lamps ----
  const hemi=new THREE.HemisphereLight(0x5468b8,0x2e1c0c,0.72);
  scene.add(hemi);
  const moon=new THREE.DirectionalLight(0xbcccff,0.95);
  moon.position.set(-38,52,-30);moon.castShadow=true;
  moon.shadow.mapSize.set(1536,1536);
  moon.shadow.camera.left=-34;moon.shadow.camera.right=34;
  moon.shadow.camera.top=34;moon.shadow.camera.bottom=-34;
  moon.shadow.camera.far=160;moon.shadow.bias=-0.0006;
  scene.add(moon);scene.add(moon.target);W3.moon=moon;
  const amb=new THREE.AmbientLight(0x33448f,0.40);scene.add(amb);
  // ---- materials (procedural textures, warm granite vs indigo) ----
  const M={
    granite:new THREE.MeshStandardMaterial({map:graniteTex(6,6),roughness:0.55,metalness:0.08}),
    floor:new THREE.MeshStandardMaterial({map:graniteTex(30,30),roughness:0.22,metalness:0.38}),
    wall:new THREE.MeshStandardMaterial({map:stoneTex('#5c4a34','#241a10',8,2),roughness:0.9}),
    wallDark:new THREE.MeshStandardMaterial({map:stoneTex('#463722','#1c130a',8,2),roughness:0.95}),
    vimana:new THREE.MeshStandardMaterial({map:vimanaTex(),roughness:0.85}),
    sand:new THREE.MeshStandardMaterial({map:sandTex(16,16),roughness:1}),
    grass:new THREE.MeshStandardMaterial({map:grassTex(18,18),roughness:1}),
    plaza:new THREE.MeshStandardMaterial({map:stoneTex('#55452f','#20160c',12,12),roughness:0.42,metalness:0.18}),
    gold:new THREE.MeshStandardMaterial({color:0xd9a441,roughness:0.32,metalness:0.85,emissive:0x442a05}),
    brass:new THREE.MeshStandardMaterial({color:0xa8742c,roughness:0.4,metalness:0.8}),
    red:new THREE.MeshStandardMaterial({color:0x7e121c,roughness:0.72}),
    cream:new THREE.MeshStandardMaterial({color:0xf3ead2,roughness:0.85}),
    skin:new THREE.MeshStandardMaterial({color:0x6e4526,roughness:0.62}),
    hair:new THREE.MeshStandardMaterial({color:0x140f0c,roughness:0.9}),
    leaf:new THREE.MeshStandardMaterial({color:0x1f5130,roughness:0.95,side:THREE.DoubleSide}),
    trunk:new THREE.MeshStandardMaterial({color:0x4c3a26,roughness:1}),
    water:new THREE.MeshStandardMaterial({color:0x14356e,roughness:0.12,metalness:0.65,transparent:true,opacity:0.92,emissive:0x0a1c44}),
    wood:new THREE.MeshStandardMaterial({color:0x5a4028,roughness:0.95}),
  };
  W3.M=M;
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
  ground(1500,640,950,120,M.plaza,0.012);
  // ---- sky dome: Van Gogh swirls + crescent moon + stars ----
  const sky=new THREE.Mesh(new THREE.SphereGeometry(300,32,18),
    new THREE.MeshBasicMaterial({map:skyTex(),side:THREE.BackSide,fog:false}));
  sky.position.set(0,10,0);scene.add(sky);W3.sky=sky;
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
  scene.add(moonSpr);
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
    new THREE.MeshBasicMaterial({color:0xffc95e}));
  doorGlow.position.set(0,1.9,1.83);sanctum.add(doorGlow);
  const halo=new THREE.Sprite(new THREE.SpriteMaterial({map:glowTex(),
    transparent:true,depthWrite:false,opacity:0.95}));
  halo.scale.set(9,9,1);halo.position.set(0,2.4,2.6);sanctum.add(halo);
  const sanctumLight=new THREE.PointLight(0xffb84d,1.7,24,1.6);
  sanctumLight.position.set(0,2.6,3.4);sanctum.add(sanctumLight);
  // deity silhouette glow figure (abstract, respectful: light form)
  const form=new THREE.Mesh(new THREE.ConeGeometry(0.55,2.1,10),
    new THREE.MeshBasicMaterial({color:0xffe9a8}));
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
  const nandi=new THREE.Group();nandi.position.set(w3x(985),0.75,w3z(790));
  box(3.6,0.7,2.2,M.wallDark,0,-0.35,0,nandi);
  const nandiMat=new THREE.MeshStandardMaterial({color:0x8a7f70,roughness:0.6,metalness:0.15});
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
  scene.add(nandi);
  // GRAND VIMANA north courtyard — the vista anchor (concepts 1+2)
  vimana(1150,300,11.5,9,2.05);
  // smaller shrine towers flanking
  vimana(880,300,5.2,6,1.25);vimana(1420,300,5.2,6,1.25);
  // sanctum tower over mandapam west (seen from plaza over roof)
  vimana(300,345,6.4,7,1.5);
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
  const ocean=new THREE.Mesh(oceanGeo,new THREE.MeshStandardMaterial({
    color:0x0f2c56,roughness:0.16,metalness:0.7,emissive:0x061638,
    transparent:true,opacity:0.96}));
  ocean.rotation.x=-Math.PI/2;ocean.position.set(w3x(2450)+30,0.14,0);
  ocean.receiveShadow=true;scene.add(ocean);W3.ocean=ocean;
  W3.oceanBase=oceanGeo.attributes.position.array.slice();
  // moon-glitter lane: additive sparkle points on water
  const glitGeo=new THREE.BufferGeometry();const gp=[];
  for(let i=0;i<700;i++)gp.push(w3x(2450)+2+Math.random()*46,0.24,
    (Math.random()-0.5)*52*(0.35+Math.random()*0.65));
  glitGeo.setAttribute('position',new THREE.Float32BufferAttribute(gp,3));
  W3.glitter=new THREE.Points(glitGeo,new THREE.PointsMaterial({
    color:0xffe9b0,size:0.14,transparent:true,opacity:0.85,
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
  const bushMat=new THREE.MeshStandardMaterial({color:0x1c4226,roughness:1});
  const bushes=new THREE.InstancedMesh(bushGeo,bushMat,90);
  const dummy=new THREE.Object3D();let bi=0;
  const bushSpots=[[830,1080],[1450,240],[1560,1000],[1960,520],[2100,760],
    [2240,380],[2240,1020],[650,1120],[900,240],[1600,480]];
  for(let i=0;i<90;i++){const spot=bushSpots[i%bushSpots.length];
    dummy.position.set(w3x(spot[0]+(Math.random()-0.5)*190),0.42,
      w3z(spot[1]+(Math.random()-0.5)*150));
    const sc=0.6+Math.random()*1.15;dummy.scale.set(sc,sc*0.72,sc);
    dummy.rotation.y=Math.random()*6.28;dummy.updateMatrix();
    bushes.setMatrixAt(bi++,dummy.matrix);}
  bushes.castShadow=true;scene.add(bushes);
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
      cyl(0.34,0.1,0.22,M.brass,0,1.32,0,g,10);}
    const bowl=cyl(0.30*s,0.13*s,0.17*s,new THREE.MeshStandardMaterial({
      color:0x7a3b1e,roughness:0.8}),0,(stand?1.48:0.1*s),0,g,10);
    const fl=new THREE.Sprite(new THREE.SpriteMaterial({map:fTex,
      transparent:true,depthWrite:false,blending:THREE.AdditiveBlending}));
    fl.scale.set(0.55*s,0.85*s,1);
    fl.position.y=(stand?1.48:0.1*s)+0.34*s;g.add(fl);
    const gl=new THREE.Sprite(new THREE.SpriteMaterial({map:gTex,
      transparent:true,depthWrite:false,opacity:0.5,
      blending:THREE.AdditiveBlending}));
    gl.scale.set(1.9*s,1.9*s,1);gl.position.y=fl.position.y;g.add(gl);
    scene.add(g);
    W3.flames.push({fl,gl,ph:Math.random()*9,s});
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
  for(const l of lampSpots)diya(l.x,l.y,1.5,true);
  // real point lights: 7 key spots only (perf budget)
  for(const [lx,ly,i] of [[420,700,1.05],[980,700,0.9],[1210,700,0.8],
      [1500,700,0.95],[1750,700,0.85],[2180,700,0.8],[420,430,0.95]]){
    const pl=new THREE.PointLight(0xffa845,i,17,1.8);
    pl.position.set(w3x(lx),2.1,w3z(ly));scene.add(pl);
    W3.lampLights.push({pl,base:i,ph:Math.random()*9});
  }
  // ---- Raja Raja Chozhan: articulated, concept-matched ----
  function limb(r1,r2,len,mat){
    const g=new THREE.Group();
    const m=new THREE.Mesh(new THREE.CylinderGeometry(r1,r2,len,10),mat);
    m.position.y=-len/2;m.castShadow=true;g.add(m);return g;
  }
  function buildChozhan(){
    const g=new THREE.Group();
    const hips=new THREE.Group();hips.position.y=1.02;g.add(hips);
    // dhoti: cream wrap skirt + gold border + front pleat
    const dhoti=new THREE.Mesh(new THREE.CylinderGeometry(0.30,0.44,0.78,14,1,true),M.cream);
    dhoti.position.y=-0.34;dhoti.castShadow=true;hips.add(dhoti);
    const border=new THREE.Mesh(new THREE.CylinderGeometry(0.445,0.455,0.13,14,1,true),
      new THREE.MeshStandardMaterial({color:0xc9973f,roughness:0.5,metalness:0.5,side:THREE.DoubleSide}));
    border.position.y=-0.68;hips.add(border);
    const pleat=box(0.24,0.72,0.05,M.cream,0,-0.36,0.36,hips);
    const belt=new THREE.Mesh(new THREE.TorusGeometry(0.305,0.055,8,20),M.gold);
    belt.rotation.x=Math.PI/2;belt.position.y=0.03;hips.add(belt);
    // bare torso (tapered) + chest
    const torso=new THREE.Group();torso.position.y=0.02;hips.add(torso);
    const chest=new THREE.Mesh(new THREE.CylinderGeometry(0.30,0.235,0.72,14),M.skin);
    chest.position.y=0.38;chest.scale.z=0.78;chest.castShadow=true;torso.add(chest);
    const pecs=new THREE.Mesh(new THREE.SphereGeometry(0.30,14,10),M.skin);
    pecs.scale.set(1.12,0.72,0.72);pecs.position.y=0.62;pecs.castShadow=true;torso.add(pecs);
    // red sash diagonal across back/front (concept signature)
    const sash=box(0.25,1.08,0.04,M.red,0.02,0.34,-0.245,torso);
    sash.rotation.z=0.62;
    const sashF=box(0.25,1.08,0.04,M.red,-0.02,0.34,0.245,torso);
    sashF.rotation.z=0.62;
    const sashTrim=box(0.05,1.08,0.045,M.gold,0.145,0.34,-0.245,torso);
    sashTrim.rotation.z=0.62;
    const sashTail=box(0.30,0.95,0.04,M.red,-0.34,-0.28,-0.20,torso);
    sashTail.rotation.z=0.18;W3.sashTail=sashTail;
    // sacred thread + necklaces
    const thread=new THREE.Mesh(new THREE.TorusGeometry(0.30,0.016,6,24),M.cream);
    thread.rotation.x=Math.PI/2.25;thread.rotation.z=0.5;
    thread.position.y=0.55;torso.add(thread);
    for(let i=0;i<2;i++){const neck=new THREE.Mesh(
      new THREE.TorusGeometry(0.185+i*0.045,0.022,6,22),M.gold);
      neck.rotation.x=Math.PI/2.35;neck.position.y=0.74-i*0.07;torso.add(neck);}
    // head, hair, beard, gold mukut with halo arch
    const headG=new THREE.Group();headG.position.y=0.86;torso.add(headG);
    const head=new THREE.Mesh(new THREE.SphereGeometry(0.205,18,14),M.skin);
    head.scale.set(0.92,1.08,0.98);head.position.y=0.17;head.castShadow=true;headG.add(head);
    const hair=new THREE.Mesh(new THREE.SphereGeometry(0.215,16,12,0,6.29,0,1.9),M.hair);
    hair.position.set(0,0.20,-0.035);hair.scale.set(0.96,1.05,1);headG.add(hair);
    const bun=new THREE.Mesh(new THREE.SphereGeometry(0.13,10,8),M.hair);
    bun.position.set(0,0.30,-0.19);headG.add(bun);
    const beard=new THREE.Mesh(new THREE.SphereGeometry(0.16,12,9),M.hair);
    beard.scale.set(0.85,1.05,0.7);beard.position.set(0,0.02,0.10);headG.add(beard);
    const mukut=new THREE.Group();mukut.position.y=0.32;mukut.scale.setScalar(0.84);headG.add(mukut);
    cyl(0.20,0.235,0.20,M.gold,0,0.06,0,mukut,14);
    cyl(0.10,0.19,0.34,M.gold,0,0.32,0,mukut,12);
    cyl(0.015,0.09,0.30,M.gold,0,0.62,0,mukut,10);
    const gem=new THREE.Mesh(new THREE.SphereGeometry(0.055,10,8),
      new THREE.MeshStandardMaterial({color:0xc2182e,emissive:0x550010,roughness:0.25}));
    gem.position.set(0,0.14,0.21);mukut.add(gem);
    const arch=new THREE.Mesh(new THREE.TorusGeometry(0.34,0.035,8,26,Math.PI),M.gold);
    arch.position.set(0,0.10,-0.06);mukut.add(arch);
    for(const sx of[-0.30,0.30]){const wing=cyl(0.01,0.07,0.42,M.gold,sx,0.28,-0.04,mukut,7);
      wing.rotation.z=sx>0?-0.45:0.45;}
    for(const sx of[-0.20,0.20]){const ear=new THREE.Mesh(
      new THREE.SphereGeometry(0.045,8,7),M.gold);
      ear.position.set(sx,0.10,0);headG.add(ear);}
    // arms with gold armlets + bangles
    function arm(side){
      const sh=new THREE.Group();sh.position.set(side*0.36,0.68,0);torso.add(sh);
      const up=limb(0.105,0.085,0.42,M.skin);sh.add(up);
      const armlet=new THREE.Mesh(new THREE.TorusGeometry(0.115,0.028,7,16),M.gold);
      armlet.rotation.x=Math.PI/2;armlet.position.y=-0.16;up.add(armlet);
      const el=new THREE.Group();el.position.y=-0.42;up.add(el);
      const fore=limb(0.08,0.062,0.40,M.skin);el.add(fore);
      for(let i=0;i<2;i++){const bang=new THREE.Mesh(
        new THREE.TorusGeometry(0.072,0.018,6,14),M.gold);
        bang.rotation.x=Math.PI/2;bang.position.y=-0.32-i*0.055;fore.add(bang);}
      const hand=new THREE.Mesh(new THREE.SphereGeometry(0.085,10,8),M.skin);
      hand.scale.set(0.8,1.25,0.45);hand.position.y=-0.47;fore.add(hand);
      el.rotation.x=-0.22;
      return {sh,el};
    }
    // legs (skin below dhoti) + feet
    function leg(side){
      const hip=new THREE.Group();hip.position.set(side*0.16,-0.06,0);hips.add(hip);
      const thigh=limb(0.13,0.10,0.46,M.skin);hip.add(thigh);
      const knee=new THREE.Group();knee.position.y=-0.46;thigh.add(knee);
      const shin=limb(0.09,0.065,0.44,M.skin);knee.add(shin);
      const anklet=new THREE.Mesh(new THREE.TorusGeometry(0.075,0.018,6,14),M.gold);
      anklet.rotation.x=Math.PI/2;anklet.position.y=-0.40;shin.add(anklet);
      const foot=box(0.11,0.06,0.27,M.skin,0,-0.46,0.06,shin);
      return {hip,knee};
    }
    const aL=arm(-1),aR=arm(1),lL=leg(-1),lR=leg(1);
    // sword at waist (concept 2)
    const sword=new THREE.Group();sword.position.set(-0.34,0.0,-0.05);
    sword.rotation.z=0.5;sword.rotation.x=0.25;hips.add(sword);
    cyl(0.03,0.035,0.24,M.gold,0,0.1,0,sword,7);
    box(0.05,0.85,0.015,new THREE.MeshStandardMaterial({
      color:0xc8ccd8,metalness:0.9,roughness:0.25}),0,-0.45,0,sword);
    g.traverse(o=>{if(o.isMesh)o.castShadow=true;});
    return {g,hips,torso,headG,aL,aR,lL,lR};
  }
  W3.hero=buildChozhan();scene.add(W3.hero.g);
  // soft contact shadow blob under hero (grounds him like concepts)
  const blob=new THREE.Mesh(new THREE.CircleGeometry(0.62,20),
    new THREE.MeshBasicMaterial({color:0x000000,transparent:true,opacity:0.42,depthWrite:false}));
  blob.rotation.x=-Math.PI/2;blob.position.y=0.03;scene.add(blob);
  W3.blob=blob;
  // ---- encounter markers + NPC givers (rebuilt when data changes) ----
  W3.markerGroup=new THREE.Group();scene.add(W3.markerGroup);
  const robeCols=[0xbfae8c,0xa85a24,0x6e2430,0x24485a,0xb3a17e,0x754a24];
  function npcFigure(seed){
    const g=new THREE.Group();
    const robe=new THREE.MeshStandardMaterial({
      color:robeCols[seed%robeCols.length],roughness:0.9});
    const body=new THREE.Mesh(new THREE.CylinderGeometry(0.21,0.40,1.25,12),robe);
    body.position.y=0.63;body.castShadow=true;g.add(body);
    const chestN=new THREE.Mesh(new THREE.SphereGeometry(0.24,12,9),M.skin);
    chestN.scale.set(1.05,0.85,0.75);chestN.position.y=1.32;g.add(chestN);
    const head=new THREE.Mesh(new THREE.SphereGeometry(0.175,14,11),M.skin);
    head.position.y=1.66;head.castShadow=true;g.add(head);
    const hair=new THREE.Mesh(new THREE.SphereGeometry(0.185,12,9,0,6.29,0,1.8),M.hair);
    hair.position.set(0,1.70,-0.03);g.add(hair);
    for(const sx of[-0.30,0.30]){const a=limb(0.07,0.055,0.62,M.skin);
      a.position.set(sx,1.42,0);a.rotation.z=sx>0?-0.18:0.18;g.add(a);}
    const sashN=box(0.20,0.95,0.04,M.red,0,1.05,-0.20,g);sashN.rotation.z=0.6;
    return g;
  }
  W3.rebuildMarkers=function(){
    while(W3.markerGroup.children.length){
      const c=W3.markerGroup.children.pop();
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
      npc.rotation.y=(i*1.7)%6.28;g.add(npc);
      W3.npcs.push({g:npc,ph:i*1.3});
      const gem=new THREE.Mesh(new THREE.OctahedronGeometry(0.30),
        new THREE.MeshStandardMaterial({color:col,emissive:col,
          emissiveIntensity:0.85,roughness:0.25}));
      gem.position.y=2.85;g.add(gem);
      const beam=new THREE.Mesh(new THREE.CylinderGeometry(0.30,0.55,7.5,12,1,true),
        new THREE.MeshBasicMaterial({color:col,transparent:true,opacity:0.10,
          blending:THREE.AdditiveBlending,depthWrite:false,side:THREE.DoubleSide}));
      beam.position.y=3.75;g.add(beam);
      const ring=new THREE.Mesh(new THREE.TorusGeometry(1.25,0.045,8,36),
        new THREE.MeshBasicMaterial({color:col,transparent:true,opacity:0.85}));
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
      const snakeMat=new THREE.MeshStandardMaterial({color:0x3d5a2a,roughness:0.55});
      const bellyMat=new THREE.MeshStandardMaterial({color:0x9aa86a,roughness:0.7});
      for(let i=0;i<11;i++){const seg=new THREE.Mesh(
        new THREE.SphereGeometry(0.16-(i*0.009),10,8),i%2?snakeMat:bellyMat);
        seg.scale.set(1.25,0.62,1);seg.castShadow=true;g.add(seg);
        parts.segs.push(seg);}
      const hood=new THREE.Mesh(new THREE.SphereGeometry(0.30,12,9),snakeMat);
      hood.scale.set(0.55,1.15,1.05);hood.castShadow=true;g.add(hood);
      parts.hood=hood;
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
      for(const sz of[-0.10,0.10])cyl(0.01,0.06,0.17,fur,0.36,0.72,sz,g,5);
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
    return {a,g,parts};
  });
  // fireflies
  const ffGeo=new THREE.BufferGeometry();const fp=[];
  for(let i=0;i<160;i++)fp.push((Math.random()-0.5)*105,0.5+Math.random()*3.2,
    (Math.random()-0.5)*52);
  ffGeo.setAttribute('position',new THREE.Float32BufferAttribute(fp,3));
  W3.fireflies=new THREE.Points(ffGeo,new THREE.PointsMaterial({
    color:0xffe9a8,size:0.13,transparent:true,opacity:0.9,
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
    const dpr=W3.quality==='high'?Math.min(devicePixelRatio||1,1.5):1;
    renderer.setPixelRatio(dpr);
    renderer.shadowMap.enabled=W3.quality==='high';
    W3.moon.castShadow=W3.quality==='high';
    scene.traverse(o=>{if(o.material)o.material.needsUpdate=true;});
    resize3D();
  }
  W3.applyQuality=applyQuality;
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
  h.hips.position.y=1.02+(p.moving?Math.abs(Math.sin(p.frame))*0.055:0)+idle*0.4;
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
  W3.camera.position.lerp(new THREE.Vector3(cx,Math.max(0.7,cy),cz),
    Math.min(1,dt*7));
  W3.camera.lookAt(px,1.75,pz);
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
    const fl=W.reduced?1:0.86+0.22*Math.sin(t*11+f.ph)+
      0.10*Math.sin(t*23+f.ph*2);
    f.fl.scale.set(0.55*f.s*fl,0.85*f.s*(2-fl)*0.92,1);
    f.gl.material.opacity=0.55+0.3*fl*0.5;}
  for(const L of W3.lampLights)
    L.pl.intensity=L.base*(W.reduced?1:0.88+0.16*Math.sin(t*9+L.ph));
  if(W3.sanctumLight)W3.sanctumLight.intensity=
    1.7*(W.reduced?1:0.92+0.12*Math.sin(t*7.3));
  for(const hl of W3.hangLamps)hl.rotation.z=
    W.reduced?0:Math.sin(t*0.9+hl.position.x)*0.045;
  // sky life
  if(!W.reduced){W3.sky.rotation.y+=dt*0.0045;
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
  if(!W.reduced){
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
    op.needsUpdate=true;if((W3.frameNo=(W3.frameNo||0)+1)%3===0)W3.ocean.geometry.computeVertexNormals();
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
  if(window.frameLively3D)frameLively3D(dt,t);
  W3.renderer.render(W3.scene,W3.camera);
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
    const goodsCols=[0xe8a13a,0xc2182e,0x6ee7a8,0xf6c453,0xb388ff];
    for(let i=0;i<9;i++){const s=new THREE.Mesh(
      new THREE.SphereGeometry(0.17,9,7),new THREE.MeshStandardMaterial({
        color:goodsCols[i%5],roughness:0.6}));
      s.position.set(-1.15+(i%3)*1.1,1.22,-0.42+Math.floor(i/3)*0.42);
      s.castShadow=true;g.add(s);}
    scene.add(g);return g;
  }
  stall(1700,940,0.2,0x9e1b24);stall(1860,940,-0.15,0x2e5a6b);
  stall(1780,1040,Math.PI,0xc96f2e);stall(960,1240,0,0x5a7a2e);
  stall(2240,860,0.7,0x7a2e5a);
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
  const bulbGeo=new THREE.SphereGeometry(0.09,8,6);
  const bulbs=new THREE.InstancedMesh(bulbGeo,
    new THREE.MeshBasicMaterial({color:0xffd97a}),150);
  let bulbI=0;
  for(const [x1,y1,x2,y2] of [[1560,620,1980,620],[1640,900,1940,900],
      [820,1180,1180,1180],[2060,700,2400,760]]){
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
      transparent:true,depthWrite:false}));
    spr.scale.set(3.1,0.68,1);return spr;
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
    const bub=bubble(CHATTER[i%CHATTER.length]);
    bub.position.y=2.65;fig.g.add(bub);
    LIVELY.folk.push({g:fig.g,path,seg:i%path.length,
      f:Math.random(),speed:0.016+Math.random()*0.014,bub,
      chatT:6+Math.random()*14,line:i});
  }
  function npcFigureForLively(seed){
    // reuse marker NPC builder shape via simple robed figure
    const g=new THREE.Group();
    const robeCols2=[0xbfae8c,0xa85a24,0x6e2430,0x24485a,0xb3a17e,0x754a24,0x3a5670];
    const robe=new THREE.MeshStandardMaterial({
      color:robeCols2[seed%robeCols2.length],roughness:0.9});
    const body=new THREE.Mesh(new THREE.CylinderGeometry(0.21,0.40,1.25,12),robe);
    body.position.y=0.63;body.castShadow=true;g.add(body);
    const chestN=new THREE.Mesh(new THREE.SphereGeometry(0.24,12,9),M.skin);
    chestN.scale.set(1.05,0.85,0.75);chestN.position.y=1.32;g.add(chestN);
    const head=new THREE.Mesh(new THREE.SphereGeometry(0.175,14,11),M.skin);
    head.position.y=1.66;head.castShadow=true;g.add(head);
    const hair=new THREE.Mesh(new THREE.SphereGeometry(0.185,12,9,0,6.29,0,1.8),M.hair);
    hair.position.set(0,1.70,-0.03);g.add(hair);
    for(const sx of[-0.30,0.30]){
      const a=new THREE.Group();a.position.set(sx,1.42,0);
      const limbM=new THREE.Mesh(new THREE.CylinderGeometry(0.07,0.055,0.62,9),M.skin);
      limbM.position.y=-0.31;limbM.castShadow=true;a.add(limbM);g.add(a);
      if(sx<0)g.userData.armL=a;else g.userData.armR=a;}
    return {g};
  }
  // children playing (small, fast circles near tank/plaza)
  for(let i=0;i<5;i++){
    const fig=npcFigureForLively(i+3);fig.g.scale.setScalar(0.62);
    scene.add(fig.g);
    LIVELY.kids.push({g:fig.g,cx:[1120,1780,980,2200,520][i],
      cy:[860,860,520,900,1020][i],r:60+i*14,ph:i*1.7,
      speed:0.55+Math.random()*0.3});
  }
  // ---- temple elephant (gentle giant, courtyard) ----
  const ele=new THREE.Group();
  const eleMat=new THREE.MeshStandardMaterial({color:0x6a6f7d,roughness:0.85});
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
  for(let i=0;i<240;i++)pp.push(w3x(420)+(Math.random()-0.5)*16,
    Math.random()*7,w3z(560)+(Math.random()-0.5)*16);
  petalGeo.setAttribute('position',new THREE.Float32BufferAttribute(pp,3));
  LIVELY.petals=new THREE.Points(petalGeo,new THREE.PointsMaterial({
    color:0xf2a7c3,size:0.14,transparent:true,opacity:0.85,depthWrite:false}));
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
  if(!LIVELY.built){buildLively3D();return;}
  const px=W.player.x,py=W.player.y;
  // townsfolk walk paths, swing arms, chatter when near
  for(const f of LIVELY.folk){
    f.f+=dt*f.speed;
    if(f.f>=1){f.f=0;f.seg=(f.seg+1)%f.path.length;}
    const a=f.path[f.seg],b=f.path[(f.seg+1)%f.path.length];
    const x=a[0]+(b[0]-a[0])*f.f,y=a[1]+(b[1]-a[1])*f.f;
    f.g.position.set(w3x(x),W.reduced?0:Math.abs(Math.sin(t*6+f.line))*0.045,w3z(y));
    f.g.rotation.y=Math.atan2(b[0]-a[0],b[1]-a[1]);
    if(f.g.userData.armL){
      const sw=W.reduced?0:Math.sin(t*6+f.line)*0.5;
      f.g.userData.armL.rotation.x=sw;f.g.userData.armR.rotation.x=-sw;}
    const near=Math.hypot(x-px,y-py)<175;
    f.chatT-=dt;
    if(near&&f.chatT<0){f.chatT=16+Math.random()*14;
      f.line=(f.line+1)%10;
      const old=f.bub;f.g.remove(old);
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
      f.bub.scale.set(3.1,0.68,1);f.bub.position.y=2.65;f.g.add(f.bub);}
    f.bub.material.opacity=near?1:0;
  }
  for(const k of LIVELY.kids){
    const a=t*k.speed+k.ph;
    const x=k.cx+Math.cos(a)*k.r,y=k.cy+Math.sin(a)*k.r*0.7;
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
"""
