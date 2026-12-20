// ---- build, render pipeline, camera, gameplay hooks ----
function makeEnv(){
  const pm=new THREE.PMREMGenerator(W3.renderer);
  const es=new THREE.Scene();
  es.add(new THREE.Mesh(new THREE.SphereGeometry(50,32,16),new THREE.ShaderMaterial({
    side:THREE.BackSide,depthWrite:false,
    vertexShader:'varying vec3 vD;void main(){vD=normalize(position);'+
      'gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}',
    fragmentShader:'varying vec3 vD;void main(){float y=vD.y;'+
      'vec3 top=vec3(0.03,0.07,0.30),hor=vec3(0.55,0.27,0.08),bot=vec3(0.14,0.07,0.03);'+
      'vec3 c=y>0.0?mix(hor,top,pow(y,0.5)):mix(hor,bot,pow(-y,0.6));'+
      'c+=vec3(1.0,0.62,0.26)*3.2*pow(max(dot(vD,normalize(vec3(0.0,0.15,-1.0))),0.0),18.0);'+
      'c+=vec3(1.0,0.55,0.2)*1.6*pow(max(dot(vD,normalize(vec3(0.7,0.2,0.3))),0.0),10.0);'+
      'c+=vec3(1.0,0.55,0.2)*1.6*pow(max(dot(vD,normalize(vec3(-0.7,0.2,0.3))),0.0),10.0);'+
      'gl_FragColor=vec4(c,1.0);}'})));
  V.env=pm.fromScene(es,0.02).texture;pm.dispose();}

function buildVision(){
  if(V.built)return;V.built=true;vLib();
  const t0=performance.now();
  V.uTime={value:0};
  const scene=V.scene=new THREE.Scene();
  scene.fog=new THREE.FogExp2(C(0x0a1536),0.0105);
  scene.environment=null;
  const R=V.R=new THREE.Group();R.position.z=ZOFF;scene.add(R);
  makeEnv();scene.environment=V.env;buildMaterials();
  buildSky(scene);buildHills(R);
  // ambient + moon (cool rim from behind the temple) -- warm lamps do the rest
  scene.add(new THREE.HemisphereLight(C(0x3550b0,1.0),C(0x3a2410,1.0),0.75));
  const moon=new THREE.DirectionalLight(C(0x7f9cf0,1.0),0.55);
  moon.position.set(-30,48,-70);scene.add(moon);
  V.fill=new THREE.PointLight(C(0xffb066,1),0,8,1.6);scene.add(V.fill);
  const glow=buildLamps(R);
  buildFloor(R,paintGlow(glow));
  buildColonnades(R);buildSanctum(R);buildNandi(R);buildFlagpost(R);
  // warm floodlights from the forecourt wash the vimana (cone, no shadows)
  for(const sx of [-1,1]){const sp=new THREE.SpotLight(C(0xffa860),7,110,0.45,1.0,1.0);
    sp.position.set(sx*9,1.2,-34);sp.target.position.set(sx*1.5,24,-64);R.add(sp);R.add(sp.target);}
  buildMotes(R);buildLightPool(scene);
  // priests at the steps + palms (async CC0 GLBs)
  const mkNpc=(x,z,seed)=>{const g=new THREE.Group();g.position.set(x,0,z);g.rotation.y=0.1*(seed%2?1:-1);
    R.add(g);if(W3.attachModelNPC)W3.attachModelNPC(g,'priest',seed,false,false);
    V.npcs.push({x:x,z:z});return g;};
  mkNpc(-2.6,-33.0,1);mkNpc(2.9,-33.6,2);mkNpc(-9.0,-20,3);
  vGLB('mint-brihadeeswara').then(g=>{
    const m=g.scene,bb0=new THREE.Box3().setFromObject(m),sz=new THREE.Vector3();bb0.getSize(sz);
    const sc=40/Math.max(sz.y,0.001);m.scale.setScalar(sc);m.rotation.y=Math.PI;
    const bb=new THREE.Box3().setFromObject(m),ctr=new THREE.Vector3();bb.getCenter(ctr);
    m.position.set(-ctr.x,-bb.min.y,-64-ctr.z);
    console.log('vision temple glb size',sz.x.toFixed(1),sz.y.toFixed(1),sz.z.toFixed(1),'scale',sc.toFixed(3));
    m.traverse(o=>{if(o.isMesh){const ms=Array.isArray(o.material)?o.material:[o.material];
      ms.forEach(mm=>{if(mm){if(mm.map){mm.map.anisotropy=8;mm.map.encoding=THREE.sRGBEncoding;}
        mm.color.copy(C(0xcfa878));mm.roughness=0.85;mm.metalness=0.0;mm.envMap=V.env;
        mm.emissive=C(0x4a220a);mm.emissiveIntensity=0.05;
        mm.envMapIntensity=0.5;mm.needsUpdate=true;}});}});
    if(V.tower){R.remove(V.tower);V.tower=null;}
    R.add(m);V.templeGlb=m;
  }).catch(e=>console.warn('vision temple GLB failed - procedural vimana stays',e));
  Promise.all(['palm-tree-1','palm-tree-2'].map(vGLB)).then(gs=>buildPalms(R,gs.map(g=>g.scene)))
    .catch(e=>console.warn('vision palms',e));
  V.buildMs=Math.round(performance.now()-t0);
}

// ---------- HDR targets, reflection, bloom ----------
let FS=null;
function fsInit(){
  if(FS)return;
  const g=new THREE.PlaneGeometry(2,2);
  FS={scene:new THREE.Scene(),cam:new THREE.OrthographicCamera(-1,1,1,-1,0,1),
    quad:new THREE.Mesh(g,null)};
  FS.quad.frustumCulled=false;FS.scene.add(FS.quad);}
const FSV='varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,0.0,1.0);}';
function fsMat(frag,uni,additive){
  return new THREE.ShaderMaterial({uniforms:uni,vertexShader:FSV,fragmentShader:frag,
    depthTest:false,depthWrite:false,
    blending:additive?THREE.AdditiveBlending:THREE.NoBlending});}
function fsPass(mat,target){FS.quad.material=mat;W3.renderer.setRenderTarget(target);
  W3.renderer.render(FS.scene,FS.cam);}
function hdrRT(w,h,samples,depth){
  return new THREE.WebGLRenderTarget(w,h,{type:THREE.HalfFloatType,format:THREE.RGBAFormat,
    minFilter:THREE.LinearFilter,magFilter:THREE.LinearFilter,samples:samples||0,
    depthBuffer:!!depth,stencilBuffer:false});}
function ensureTargets(w,h,hq){
  const key=w+'x'+h+(hq?'H':'L');
  if(V.tkey===key)return;
  if(V.rt){V.rt.scene.dispose();V.rt.refl.dispose();V.rt.mips.forEach(m=>m.dispose());}
  const mips=[];let mw=w>>1,mh=h>>1;
  const levels=hq?6:4;
  for(let i=0;i<levels;i++){mips.push(hdrRT(Math.max(2,mw),Math.max(2,mh),0,false));mw>>=1;mh>>=1;}
  V.rt={scene:hdrRT(w,h,hq?4:0,true),refl:hdrRT(Math.max(2,w>>1),Math.max(2,h>>1),0,true),mips};
  V.rt.refl.texture.generateMipmaps=true;V.rt.refl.texture.minFilter=THREE.LinearMipmapLinearFilter;
  V.tkey=key;
  fsInit();
  if(!V.pp){
    V.pp={
      down:fsMat([ 'varying vec2 vUv;uniform sampler2D tSrc;uniform vec2 uTexel;uniform float uThr;',
        'vec3 s(vec2 o){return texture2D(tSrc,vUv+o*uTexel).rgb;}',
        'void main(){vec3 a=s(vec2(-2,-2)),b=s(vec2(0,-2)),c=s(vec2(2,-2)),d=s(vec2(-1,-1)),e=s(vec2(1,-1));',
        ' vec3 f=s(vec2(-2,0)),g=s(vec2(0,0)),h=s(vec2(2,0)),i=s(vec2(-1,1)),j=s(vec2(1,1));',
        ' vec3 k=s(vec2(-2,2)),l=s(vec2(0,2)),m=s(vec2(2,2));',
        ' vec3 col=(d+e+i+j)*0.125+(a+b+f+g)*0.03125+(b+c+g+h)*0.03125+(f+g+k+l)*0.03125+(g+h+l+m)*0.03125;',
        ' if(uThr>0.0){float lum=max(col.r,max(col.g,col.b));',
        '  col*=clamp((lum-uThr)/max(lum,1e-4),0.0,1.0);col=min(col,vec3(24.0));}',
        ' gl_FragColor=vec4(col,1.0);}'].join('\n'),
        {tSrc:{value:null},uTexel:{value:new THREE.Vector2()},uThr:{value:0}}),
      up:fsMat([ 'varying vec2 vUv;uniform sampler2D tSrc;uniform vec2 uTexel;uniform float uK;',
        'vec3 s(vec2 o){return texture2D(tSrc,vUv+o*uTexel).rgb;}',
        'void main(){vec3 col=s(vec2(-1,-1))+s(vec2(1,-1))+s(vec2(-1,1))+s(vec2(1,1));',
        ' col+=2.0*(s(vec2(0,-1))+s(vec2(0,1))+s(vec2(-1,0))+s(vec2(1,0)))+4.0*s(vec2(0,0));',
        ' gl_FragColor=vec4(col/16.0*uK,1.0);}'].join('\n'),
        {tSrc:{value:null},uTexel:{value:new THREE.Vector2()},uK:{value:1}},true),
      comp:fsMat([ 'varying vec2 vUv;uniform sampler2D tScene,tBloom;uniform float uBloom,uExp,uTime;uniform vec2 uRes;',
        'vec3 aces(vec3 x){return clamp((x*(2.51*x+0.03))/(x*(2.43*x+0.59)+0.14),0.0,1.0);}',
        'void main(){',
        ' vec3 col=texture2D(tScene,vUv).rgb;',
        ' vec3 bl=texture2D(tBloom,vUv).rgb;',
        ' col+=bl*uBloom*vec3(1.0,0.86,0.66);',
        ' col*=uExp;',
        // grade in linear: cool/teal lift in the shadows, warm in the lights
        ' float lum=dot(col,vec3(0.2126,0.7152,0.0722));',
        ' col*=mix(vec3(0.90,0.98,1.22),vec3(1.10,1.0,0.86),smoothstep(0.02,0.55,lum));',
        ' col=aces(col);',
        ' col=pow(col,vec3(1.0/2.2));',
        ' float l2=dot(col,vec3(0.299,0.587,0.114));',
        ' col=mix(vec3(l2),col,1.14);',
        ' float d=distance(vUv,vec2(0.5,0.48));',
        ' col*=smoothstep(0.98,0.36,d)*0.50+0.50;',
        ' float gr=fract(sin(dot(vUv*uRes+uTime*37.0,vec2(12.9898,78.233)))*43758.5453);',
        ' col+=(gr-0.5)*0.022;',
        ' gl_FragColor=vec4(col,1.0);}'].join('\n'),
        {tScene:{value:null},tBloom:{value:null},uBloom:{value:0.55},uExp:{value:1.0},
         uTime:{value:0},uRes:{value:new THREE.Vector2()}})};}
}

function renderReflection(){
  const cam=W3.camera,r=W3.renderer;
  cam.updateMatrixWorld();
  _vCp.setFromMatrixPosition(cam.matrixWorld);
  _vView.subVectors(_vOrg,_vCp);
  if(_vView.dot(_vN)>0)return false;
  _vView.reflect(_vN).negate().add(_vOrg);
  _rotM.extractRotation(cam.matrixWorld);
  _vLook.set(0,0,-1).applyMatrix4(_rotM).add(_vCp);
  _vTgt.subVectors(_vOrg,_vLook).reflect(_vN).negate().add(_vOrg);
  _vcam.position.copy(_vView);
  _vcam.up.set(0,1,0).applyMatrix4(_rotM).reflect(_vN);
  _vcam.lookAt(_vTgt);_vcam.far=cam.far;_vcam.updateMatrixWorld();
  _vcam.projectionMatrix.copy(cam.projectionMatrix);
  const tm=V.floorUni.uTexMat.value;
  tm.set(0.5,0,0,0.5, 0,0.5,0,0.5, 0,0,0.5,0.5, 0,0,0,1);
  tm.multiply(_vcam.projectionMatrix).multiply(_vcam.matrixWorldInverse);
  V.floor.visible=false;V.ground.visible=false;
  const bl=W3.blob,bv=bl?bl.visible:false;if(bl)bl.visible=false;
  r.setRenderTarget(V.rt.refl);r.clear();r.render(V.scene,_vcam);
  V.floor.visible=true;V.ground.visible=true;if(bl)bl.visible=bv;
  return true;}

function renderVision(dt,t){
  const r=W3.renderer,cam=W3.camera;
  const hq=W3.quality==='high'&&!W3.autoDegraded;
  r.getDrawingBufferSize(_sz);
  const w=_sz.x|0,h=_sz.y|0;
  ensureTargets(w,h,hq);
  const prevAuto=r.autoClear,prevTone=r.toneMapping;
  r.autoClear=false;r.toneMapping=THREE.NoToneMapping;
  V.sky.position.copy(cam.position);
  V.floorUni.uCam.value.copy(cam.position);
  V.floorUni.uHasRefl.value=0;
  if(hq&&V.floorUni){
    if(renderReflection()){V.reflUni.value=V.rt.refl.texture;V.floorUni.uHasRefl.value=1;}}
  r.setRenderTarget(V.rt.scene);r.clear();r.render(V.scene,cam);
  // bloom: threshold + 13-tap downsample chain, tent upsample accumulate
  const pp=V.pp,mips=V.rt.mips;
  pp.down.uniforms.tSrc.value=V.rt.scene.texture;
  pp.down.uniforms.uTexel.value.set(1/w,1/h);pp.down.uniforms.uThr.value=0.95;
  fsPass(pp.down,mips[0]);
  pp.down.uniforms.uThr.value=0;
  for(let i=1;i<mips.length;i++){
    pp.down.uniforms.tSrc.value=mips[i-1].texture;
    pp.down.uniforms.uTexel.value.set(1/mips[i-1].width,1/mips[i-1].height);
    fsPass(pp.down,mips[i]);}
  for(let i=mips.length-1;i>0;i--){
    pp.up.uniforms.tSrc.value=mips[i].texture;
    pp.up.uniforms.uTexel.value.set(1/mips[i].width,1/mips[i].height);
    pp.up.uniforms.uK.value=1.0;
    fsPass(pp.up,mips[i-1]);}
  const cu=pp.comp.uniforms;
  cu.tScene.value=V.rt.scene.texture;cu.tBloom.value=mips[0].texture;
  cu.uBloom.value=(hq?0.70:0.45)*(1-0.45*(V.doorP||0));cu.uExp.value=0.82*(1-0.5*(V.doorP||0));cu.uTime.value=W.reduced?0:t;
  cu.uRes.value.set(w,h);
  fsPass(pp.comp,null);
  r.autoClear=prevAuto;r.toneMapping=prevTone;
  V.stats={hq,w,h,calls:r.info.render.calls,tris:r.info.render.triangles};}

// ---------- collision, camera, frame ----------
function vCollide(px,py){
  const X=vToX(px),Z=vToZ(py);
  if(Z>26.5)return true;
  if(Z>-26){if(Math.abs(X)>7.25)return true;}
  else if(Z>-35.0){if(Math.abs(X)>12.5)return true;}
  else return true;
  const rc=(r)=>X>r[0]&&X<r[1]&&Z>r[2]&&Z<r[3];
  if(V.nandiRect&&rc(V.nandiRect))return true;
  if(V.flagRect&&rc(V.flagRect))return true;
  for(const s of V.stands)if(Math.hypot(X-s.x,Z-s.z)<0.62)return true;
  for(const n of V.npcs)if(Math.hypot(X-n.x,Z-n.z)<0.6)return true;
  return false;}
V.collide=vCollide;

function visionFrame(dt,t){
  V.t+=dt;V.uTime.value=t;
  V.skyUni.uTime.value=W.reduced?0:t;
  if(V.fade>0&&!V.fading){V.fade=Math.max(0,V.fade-dt*1.4);if(V.hud)V.hud.fade.style.opacity=V.fade;}
  if(!V.frozen){movePlayer3D(dt);animateHero(dt,t);}
  if(W3.updateNPCModels)W3.updateNPCModels(dt);
  const px=w3x(W.player.x),pz=w3z(W.player.y);
  // cinematic 3rd-person camera: low, close, slightly looking up at the temple
  const yaw=W3.yaw,pitch=Math.max(0.0,Math.min(0.55,W3.pitch-0.04));
  const dist=V.dist||4.5;
  let cx=px+Math.sin(yaw)*Math.cos(pitch)*dist,cz=pz+Math.cos(yaw)*Math.cos(pitch)*dist;
  const cy=1.45+Math.sin(pitch)*dist*1.1+0.38;
  const lz=cz-ZOFF;
  if(lz>-26&&Math.abs(cx)>7.4)cx=Math.sign(cx)*7.4;
  if(lz>26.5)cz=26.5+ZOFF;
  const k=V.camInit?Math.min(1,dt*9):1;V.camInit=true;
  const cp=W3.camera.position;
  cp.x+=(cx-cp.x)*k;cp.y+=(cy-cp.y)*k;cp.z+=(cz-cp.z)*k;
  const fw=-1;
  W3.camera.lookAt(px-Math.sin(yaw)*4.2,2.55+pitch*1.2,pz+Math.cos(yaw)*fw*4.2);
  V.fill.position.set(px,2.6,pz-1.6);V.fill.intensity=0.9;
  // star halos pulse, sky shimmer
  for(const s of V.starSprites)
    s.material.opacity=0.55+0.45*Math.sin(t*1.3+s.userData.ph);
  updateLightPool(dt,t);updateMotes(t);
  // 'eye adaptation': walking into the glowing sanctum dims exposure + halo
  const dd=Math.hypot(vToX(W.player.x),vToZ(W.player.y)+46);
  const dp=Math.max(0,Math.min(1,1-(dd-7)/22));
  V.doorP=(V.doorP||0)+(dp-(V.doorP||0))*Math.min(1,dt*2.5);
  if(V.sanctumHalo)V.sanctumHalo.material.opacity=(0.88+0.12*Math.sin(t*2.1))*(1-0.8*V.doorP);
  vUpdateProximity();
  if(V.hud)vHudUpdate(dt,t);
  renderVision(dt,t);}

// proximity prompt: walk to the steps, press E to enter the sanctum
function vUpdateProximity(){
  const X=vToX(W.player.x),Z=vToZ(W.player.y);
  V.nearDoor=(Z<-31.2&&Math.abs(X)<6);
  const pr=document.getElementById('interactPrompt');
  if(V.nearDoor&&pr){pr.style.display='block';
    pr.textContent='E — Enter the sanctum of Periya Koil';}
  else if(pr&&pr.textContent.indexOf('sanctum')>=0)pr.style.display='none';}

function vInteract(){
  if(V.nearDoor&&!V.fading){exitVision(false);return;}
  toast('🪔 The courtyard lamps burn for the Chola vision — walk to the steps of the sanctum.',2600);}

// the hero's gold carries an emissive tuned for the old non-HDR path; calm it here
function vHeroTweak(on){
  const g=W3.M&&W3.M.gold;if(!g)return;
  if(on){V._gE=g.emissiveIntensity;V._gV=g.envMapIntensity;V._gR=g.roughness;
    g.emissiveIntensity=0.05;g.envMapIntensity=0.22;g.roughness=0.42;}
  else if(V._gE!==undefined){g.emissiveIntensity=V._gE;g.envMapIntensity=V._gV;g.roughness=V._gR;}
  g.needsUpdate=true;}
function setBodyVision(on){
  const st=document.getElementById('worldStage');if(st)st.classList.toggle('vision-on',on);}

function enterVision(opts){
  opts=opts||{};
  if(V.active)return;
  if(!W3.ready||!W3.hero){setTimeout(()=>enterVision(opts),250);return;}
  if(!V.built){try{buildVision();}catch(e){console.error('vision build failed',e);
    V.built=false;toast('⚠️ Vision scene failed — continuing in the main world.',3200);
    if(W3.place)W3.place(420,860,Math.PI,0.14,7.6);return;}}
  V.active=true;V.fading=false;V.fade=opts.noFade?0:1;
  V.prevFov=W3.camera.fov;V.prevFar=W3.camera.far;
  W3.camera.fov=38;W3.camera.far=420;W3.camera.near=0.1;W3.camera.updateProjectionMatrix();
  V.scene.add(W3.hero.g);if(W3.blob)V.scene.add(W3.blob);
  vHeroTweak(true);
  if(W3.blob&&!V.blobFixed){V.blobFixed=true;
    if(W3.blob.material){W3.blob.material.depthWrite=false;}}
  W.player.x=vPx(opts.X!==undefined?opts.X:0);W.player.y=vPy(opts.Z!==undefined?opts.Z:15.5);
  W3.yaw=opts.yaw!==undefined?opts.yaw:0;W3.pitch=opts.pitch!==undefined?opts.pitch:0.12;
  W3.heading=Math.PI;V.camInit=false;V.dist=opts.dist||4.5;
  setBodyVision(true);vHudShow(true);
  if(V.hud)V.hud.fade.style.opacity=V.fade;}

function exitVision(instant){
  if(!V.active)return;
  const finish=()=>{
    V.active=false;V.fading=false;
    W3.camera.fov=V.prevFov||52;W3.camera.far=V.prevFar||460;W3.camera.updateProjectionMatrix();
    W3.renderer.toneMapping=THREE.ACESFilmicToneMapping;
    W3.scene.add(W3.hero.g);if(W3.blob)W3.scene.add(W3.blob);
    vHeroTweak(false);
    setBodyVision(false);vHudShow(false);
    if(W3.place)W3.place(420,860,Math.PI,0.14,7.6);
    W3.heading=Math.PI;V.camInit=false;
    if(V.hud)V.hud.fade.style.opacity=0;
    toast('🪔 Inside Periya Koil. Light the First Light, Majesty.',3400);
    const pr=document.getElementById('interactPrompt');if(pr)pr.style.display='none';
  };
  if(instant||W.reduced){finish();return;}
  V.fading=true;V.hud.fade.style.opacity=1;
  setTimeout(finish,900);}
window.enterVision=enterVision;window.exitVision=exitVision;

// ---- hook into the existing engine (no behaviour change when inactive) ----
const _fw=frameWorld3D;
frameWorld3D=function(dt,t){if(V.active&&V.built){visionFrame(dt,t);return;}return _fw(dt,t);};
const _col=collides;
collides=function(x,y){return V.active?vCollide(x,y):_col(x,y);};
const _int=interact;
interact=function(){if(V.active){vInteract();return;}return _int();};
const _swm=setWorldMode;
setWorldMode=function(m){if(m==='2d'&&V.active)exitVision(true);return _swm(m);};
