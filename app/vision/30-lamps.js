// ---- flames, diyas, brass lamp stands, baked warm light map, wet floor ----
// Flames are instanced soft billboards (teardrop shader, HDR core so bloom
// blooms them); each diya also gets a large soft halo. No square points.
function makeFlames(list,scale){
  const n=list.length;
  const quad=new THREE.PlaneGeometry(1,1);
  const geo=new THREE.InstancedBufferGeometry();
  geo.index=quad.index;
  geo.setAttribute('position',quad.attributes.position);
  geo.setAttribute('uv',quad.attributes.uv);
  const off=new Float32Array(n*3),ph=new Float32Array(n),sc=new Float32Array(n);
  list.forEach((f,i)=>{off[i*3]=f.x;off[i*3+1]=f.y;off[i*3+2]=f.z;
    ph[i]=Math.random();sc[i]=f.s||1;});
  geo.setAttribute('aOff',new THREE.InstancedBufferAttribute(off,3));
  geo.setAttribute('aPh',new THREE.InstancedBufferAttribute(ph,1));
  geo.setAttribute('aSc',new THREE.InstancedBufferAttribute(sc,1));
  geo.instanceCount=n;
  const vs=[
    'attribute vec3 aOff;attribute float aPh;attribute float aSc;',
    'uniform float uTime;uniform vec2 uSize;uniform float uHalo;',
    'varying vec2 vUv;varying float vPh;',
    'void main(){vUv=uv;vPh=aPh;',
    ' vec3 wp=(modelMatrix*vec4(aOff,1.0)).xyz;',
    ' vec4 mv=viewMatrix*vec4(wp,1.0);',
    ' float fl=1.0+0.13*sin(uTime*9.0+aPh*6.283)+0.08*sin(uTime*14.3+aPh*19.0);',
    ' vec2 sz=uSize*aSc*(uHalo>0.5?1.0:fl);',
    ' float sw=uHalo>0.5?0.0:sin(uTime*5.0+aPh*9.0)*0.018*(position.y+0.5)*aSc;',
    ' mv.xy+=vec2(position.x*sz.x+sw,(position.y+(uHalo>0.5?0.0:0.5))*sz.y);',
    ' gl_Position=projectionMatrix*mv;}'].join('\n');
  const fsFlame=[
    'varying vec2 vUv;varying float vPh;uniform float uTime;',
    'void main(){',
    ' float y=vUv.y;float x=(vUv.x-0.5)*2.0;',
    ' float wob=0.10*sin(uTime*7.0+vPh*12.0+y*5.0)*y;',
    ' float w=pow(max(sin(3.14159*pow(y,0.75)),0.0),0.9)*(1.0-0.45*y);',
    ' float d=abs(x-wob)/max(w,0.001);',
    ' float a=smoothstep(1.0,0.25,d)*smoothstep(1.0,0.82,y);',
    ' vec3 hot=vec3(1.0,0.93,0.62)*5.5;vec3 mid=vec3(1.0,0.58,0.16)*3.4;',
    ' vec3 cool=vec3(0.95,0.26,0.05)*1.6;',
    ' float core=smoothstep(0.55,0.0,d)*smoothstep(0.75,0.05,y);',
    ' vec3 col=mix(cool,mid,smoothstep(0.9,0.25,d));col=mix(col,hot,core);',
    ' gl_FragColor=vec4(col*a,a);}'].join('\n');
  const fsHalo=[
    'varying vec2 vUv;varying float vPh;uniform float uTime;',
    'void main(){vec2 p=vUv-0.5;float r=length(p)*2.0;',
    ' float fl=0.88+0.12*sin(uTime*8.0+vPh*6.283)*sin(uTime*3.1+vPh*4.0);',
    ' float a=pow(max(1.0-r,0.0),2.6)*fl;',
    ' gl_FragColor=vec4(vec3(1.0,0.56,0.18)*a*0.55,a);}'].join('\n');
  const mk=(fs,size,halo)=>new THREE.ShaderMaterial({
    uniforms:{uTime:V.uTime,uSize:{value:new THREE.Vector2(size[0],size[1])},uHalo:{value:halo}},
    vertexShader:vs,fragmentShader:fs,transparent:true,depthWrite:false,fog:false,
    blending:THREE.AdditiveBlending});
  const f=new THREE.Mesh(geo,mk(fsFlame,[0.085*scale,0.19*scale],0));
  const h=new THREE.Mesh(geo,mk(fsHalo,[0.95*scale,0.95*scale],1));
  f.frustumCulled=h.frustumCulled=false;f.renderOrder=6;h.renderOrder=5;
  return [f,h];}

function standGeometries(){
  const T=2;
  const stem=latheG([[0.46,0],[0.46,0.07],[0.34,0.13],[0.20,0.20],[0.11,0.30],[0.15,0.42],
    [0.09,0.52],[0.09,0.62],[0.17,0.72],[0.09,0.82],[0.07,1.40],[0.12,1.48],[0.07,1.58],
    [0.07,1.92],[0.19,2.02],[0.08,2.10]],26,T);
  const tray=latheG([[0.0,0],[0.18,0.02],[0.52,0.07],[0.66,0.14],[0.64,0.19],[0.50,0.15],
    [0.20,0.10],[0.0,0.10]],28,T);
  const cup=latheG([[0.0,0],[0.07,0.01],[0.115,0.05],[0.125,0.095],[0.10,0.10],[0.0,0.07]],14,T);
  return {stem,tray,cup};}

function buildLamps(R){
  const M=V.M,glow=[]; // glow = [X,Z,radius,strength]
  const flames=[];
  // 1) rows of small diyas along the plinth edges (both sides, two rungs)
  const dg=latheG([[0,0],[0.045,0.005],[0.078,0.03],[0.088,0.058],[0.07,0.064],[0.0,0.046]],14,1);
  const rows=[];
  for(const side of [-1,1]){
    for(let z=24.6;z>=-25.8;z-=0.55)rows.push([side*7.97,0.87,z]);
    for(let z=24.3;z>=-25.5;z-=0.55)rows.push([side*7.60,0.60,z]);}
  // steps up to the sanctum: a lit diya on every step edge
  for(let i=0;i<4;i++)for(let x=-8.3;x<=8.3;x+=0.62)
    rows.push([x+(i%2)*0.3,0.26+i*0.26+0.0,-35.8-0.1-i*1.15]);
  const dI=new THREE.InstancedMesh(dg,M.bowl,rows.length);
  rows.forEach((r,i)=>{dI.setMatrixAt(i,M4(r[0],r[1],r[2],0));
    flames.push({x:r[0],y:r[1]+0.06,z:r[2],s:1});});
  dI.instanceMatrix.needsUpdate=true;dI.frustumCulled=false;R.add(dI);
  for(let i=0;i<rows.length;i+=3)glow.push([rows[i][0],rows[i][2],2.4,0.075]);
  // 2) tall brass lamp stands with a tray of cups
  const sg=standGeometries();
  const zs=[19,10,1,-8,-17,-24.5];
  const spots=[];for(const side of [-1,1])for(const z of zs)spots.push([side*6.55,z]);
  spots.push([-3.4,-33.2],[3.4,-33.2],[-12,-22],[12,-22]);
  const stemI=new THREE.InstancedMesh(sg.stem,M.brass,spots.length);
  const trayI=new THREE.InstancedMesh(sg.tray,M.brass,spots.length);
  const cupN=spots.length*7;
  const cupI=new THREE.InstancedMesh(sg.cup,M.brass,cupN);
  let ci=0;V.stands=[];
  spots.forEach((s,i)=>{
    const sc=1.18;
    stemI.setMatrixAt(i,M4(s[0],0,s[1],0,sc,sc,sc));
    trayI.setMatrixAt(i,M4(s[0],2.08*sc,s[1],0,sc,sc,sc));
    const ty=2.08*sc+0.19*sc;
    const cups=[[0,0]];for(let k=0;k<6;k++)cups.push([Math.cos(k/6*6.283)*0.46*sc,Math.sin(k/6*6.283)*0.46*sc]);
    for(const c of cups){
      cupI.setMatrixAt(ci++,M4(s[0]+c[0],ty,s[1]+c[1],0,sc*1.15,sc*1.15,sc*1.15));
      flames.push({x:s[0]+c[0],y:ty+0.10*sc,z:s[1]+c[1],s:1.9});}
    V.stands.push({x:s[0],z:s[1]});
    V.lampSrc.push({x:s[0],y:ty+0.5,z:s[1],w:1.0,warm:C(0xffa650),dist:13});
    glow.push([s[0],s[1],9.5,0.50]);});
  [stemI,trayI,cupI].forEach(m=>{m.instanceMatrix.needsUpdate=true;m.frustumCulled=false;R.add(m);});
  // 2b) lamp-like GLB props (deepastambam, braziers): flames + floor glow
  for(const L of VP_LAMPS){
    flames.push({x:L.x,y:L.y,z:L.z,s:L.fl});
    V.lampSrc.push({x:L.x,y:L.y+0.4,z:L.z,w:1.2,warm:C(0xffa650),dist:14});
    glow.push([L.x,L.z,8.5,0.5]);}
  // 3) big forecourt + doorway glow, soft ambient warmth along the axis
  glow.push([0,-44,13,0.62],[0,-38,10,0.45],[0,-60,18,0.20]);
  for(let z=24;z>-34;z-=5)glow.push([0,z,6.0,0.15]);
  const [fl,ha]=makeFlames(flames,1);
  R.add(ha);R.add(fl);V.flameMeshes=[fl,ha];
  V.flameCount=flames.length;
  return glow;}

// painted warm-light map: additive radial pools baked once (16 px per metre)
function paintGlow(glow){
  const W_=640,H_=1984,x0=-20,z0=-80,mpp=16;
  const cv=document.createElement('canvas');cv.width=W_;cv.height=H_;
  const g=cv.getContext('2d');g.fillStyle='#000';g.fillRect(0,0,W_,H_);
  g.globalCompositeOperation='lighter';
  for(const [X,Z,r,a] of glow){
    const cx=(X-x0)*mpp,cy=(Z-z0)*mpp,rr=r*mpp;
    const gr=g.createRadialGradient(cx,cy,0,cx,cy,rr);
    const k=Math.min(1,a);
    gr.addColorStop(0,'rgba('+(255*k|0)+','+(206*k|0)+','+(120*k|0)+',1)');
    gr.addColorStop(0.35,'rgba('+(255*k*0.55|0)+','+(190*k*0.55|0)+','+(104*k*0.55|0)+',1)');
    gr.addColorStop(1,'rgba(0,0,0,1)');
    g.fillStyle=gr;g.fillRect(cx-rr,cy-rr,rr*2,rr*2);}
  const t=new THREE.CanvasTexture(cv);
  t.flipY=false;t.minFilter=THREE.LinearFilter;t.magFilter=THREE.LinearFilter;
  t.generateMipmaps=false;t.encoding=THREE.LinearEncoding;
  // the shader samples in WORLD space; the vision root is offset by ZOFF in z
  V.glowRect=new THREE.Vector4(x0,z0+ZOFF,W_/mpp,H_/mpp);
  return t;}

function buildFloor(R,glowTex){
  const geo=new THREE.PlaneGeometry(44,128,1,1);geo.rotateX(-Math.PI/2);
  V.reflUni={value:null};
  const uni={
    tAlb:{value:V.tex.gT},tNor:{value:V.tex.gTn},tAlb2:{value:V.tex.gW},
    tRefl:V.reflUni,tGlow:{value:glowTex},
    uTexMat:{value:new THREE.Matrix4()},uCam:{value:new THREE.Vector3()},
    uTime:V.uTime,uGlowRect:{value:V.glowRect},uFogC:{value:C(0x0a1536)},
    uFogD:{value:0.0105},uRefl:{value:0.5},uFlick:{value:1.0},
    uHasRefl:{value:1.0}};
  V.floorUni=uni;
  const mat=new THREE.ShaderMaterial({uniforms:uni,
    vertexShader:[
    'varying vec3 vW;varying vec4 vR;uniform mat4 uTexMat;',
    'void main(){vec4 wp=modelMatrix*vec4(position,1.0);vW=wp.xyz;vR=uTexMat*wp;',
    ' gl_Position=projectionMatrix*viewMatrix*wp;}'].join('\n'),
    fragmentShader:[
    'varying vec3 vW;varying vec4 vR;',
    'uniform sampler2D tAlb,tNor,tAlb2,tRefl,tGlow;',
    'uniform vec3 uCam,uFogC;uniform float uTime,uFogD,uRefl,uFlick,uHasRefl;',
    'uniform vec4 uGlowRect;',
    'float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}',
    'void main(){',
    ' vec2 uv=vW.xz/2.6;',
    ' vec3 alb=pow(texture2D(tAlb,uv).rgb,vec3(2.2));',
    ' vec3 alb2=pow(texture2D(tAlb2,uv*0.37+0.31).rgb,vec3(2.2));',
    ' alb=mix(alb,alb2,0.35)*vec3(0.70,0.57,0.45);',
    ' vec3 n=texture2D(tNor,uv).xyz*2.0-1.0;',
    ' vec3 N=normalize(vec3(n.x*0.9,max(n.z,0.35),n.y*0.9));',
    ' vec3 V=normalize(uCam-vW);',
    ' float dist=length(uCam-vW);',
    // wet-stone reflectance: strong at glancing angles
    ' float ndv=clamp(V.y,0.0,1.0);',
    ' float fres=mix(0.045,0.75,pow(1.0-ndv,5.0));',
    ' float patch_=0.55+0.45*smoothstep(0.25,0.75,texture2D(tAlb2,vW.xz*0.045).r);',
    ' vec3 n2=texture2D(tNor,vW.xz/9.0).xyz*2.0-1.0;',
    ' vec2 ruv=vR.xy/vR.w+n2.xy*(0.016+0.006*sin(uTime*0.6+vW.x*0.3))+N.xz*0.004;',
    ' float rg=0.009+0.010*(1.0-patch_);',
    ' float lod=1.6+2.6*(1.0-patch_);',
    ' vec3 refl=texture2D(tRefl,ruv,lod).rgb*0.5;',
    ' refl+=texture2D(tRefl,ruv+vec2(0.0,rg*1.4),lod+1.0).rgb*0.25+texture2D(tRefl,ruv-vec2(0.0,rg*1.4),lod+1.0).rgb*0.25;',
    // baked warm lamp light
    ' vec2 gu=(vW.xz-uGlowRect.xy)/uGlowRect.zw;',
    ' vec3 glow=texture2D(tGlow,gu).rgb*2.7*uFlick;',
    ' glow+= (hash(vW.xz*91.0)-0.5)*0.012;',
    ' vec3 amb=vec3(0.030,0.050,0.110);',
    ' float ndl=0.78+0.22*N.y;',
    ' vec3 col=alb*(amb+glow*vec3(1.0,0.72,0.44)*1.5)*ndl;',
    // specular sheen from the warm pools
    ' col+=glow*pow(1.0-ndv,3.0)*0.35*vec3(1.0,0.62,0.30)*patch_;',
    ' col+=refl*fres*uRefl*patch_*uHasRefl;',
    ' float f=1.0-exp(-uFogD*uFogD*dist*dist);',
    ' col=mix(col,uFogC,f);',
    ' gl_FragColor=vec4(col,1.0);}'].join('\n')});
  const floor=new THREE.Mesh(geo,mat);
  floor.position.set(0,0,-18);floor.renderOrder=-5;R.add(floor);
  V.floor=floor;
  // dark ground outside the paved court (under palms / behind cloisters)
  const out=new THREE.Mesh(new THREE.PlaneGeometry(420,420),
    new THREE.MeshBasicMaterial({color:C(0x040b1a)}));
  out.rotation.x=-Math.PI/2;out.position.set(0,-0.04,-30);R.add(out);
  V.ground=out;
}

// ---- lights: fixed positions, 8 pooled, smooth fades (no popping) ----
function buildLightPool(scene){
  V.pool=[];
  for(let i=0;i<8;i++){
    const L=new THREE.PointLight(0xffa04a,0,13,1.7);
    L.userData={src:-1,w:0};scene.add(L);V.pool.push(L);}
  V.lw=V.lampSrc.map(()=>0);
}
function updateLightPool(dt,t){
  const hx=vToX(W.player.x),hz=vToZ(W.player.y);
  const ranks=V.lampSrc.map((s,i)=>[(s.x-hx)**2+(s.z-hz)**2,i]).sort((a,b)=>a[0]-b[0]);
  const want=new Set(ranks.slice(0,8).map(r=>r[1]));
  // always keep the sanctum doorway light (it is far but the key of the shot)
  want.add(V.lampSrc.findIndex(s=>s.big));
  for(let i=0;i<V.lampSrc.length;i++){
    const target=want.has(i)?1:0;
    V.lw[i]+=(target-V.lw[i])*Math.min(1,dt*4);}
  // slots: keep stable assignments for sources with weight
  const active=[];for(let i=0;i<V.lampSrc.length;i++)if(V.lw[i]>0.01)active.push(i);
  active.sort((a,b)=>V.lw[b]-V.lw[a]);
  const take=active.slice(0,V.pool.length);
  const used=new Set();
  for(const L of V.pool){
    if(L.userData.src>=0&&take.includes(L.userData.src)){used.add(L.userData.src);}
    else{L.userData.src=-1;}}
  for(const idx of take){
    if(used.has(idx))continue;
    const L=V.pool.find(l=>l.userData.src<0);if(!L)break;
    L.userData.src=idx;used.add(idx);}
  const fl=0.92+0.08*Math.sin(t*9.7)+0.05*Math.sin(t*15.3+1.7);
  for(const L of V.pool){
    const i=L.userData.src;
    if(i<0){L.intensity=0;continue;}
    const s=V.lampSrc[i];
    L.position.set(s.x,s.y,s.z+ZOFF);L.color.copy(s.warm);
    L.distance=s.dist;
    L.intensity=(s.big?6.5:3.4)*s.w*V.lw[i]*(s.big?1:fl)*(1-0.55*(V.doorP||0));}
  V.floorUni.uFlick.value=0.94+0.06*Math.sin(t*8.3)*Math.sin(t*2.7+1.0);
}

// soft round fireflies + dust motes (additive, size-attenuated round sprites)
function buildMotes(R){
  const mk=(n,spread,y0,y1,size,col,op,seed)=>{
    const r=rnd(seed),pos=new Float32Array(n*3);
    for(let i=0;i<n;i++){pos[i*3]=(r()-0.5)*spread[0];pos[i*3+1]=y0+r()*(y1-y0);
      pos[i*3+2]=spread[2]-r()*spread[1];}
    const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(pos,3));
    const p=new THREE.Points(g,new THREE.PointsMaterial({map:V.dot,size:size,sizeAttenuation:true,
      color:col,transparent:true,opacity:op,depthWrite:false,blending:THREE.AdditiveBlending,
      fog:false,toneMapped:false}));
    p.frustumCulled=false;R.add(p);return p;};
  V.fireflies=mk(110,[30,70,26],0.4,3.4,0.16,C(0xcfe86a,3.2),0.9,11);
  V.dust=mk(260,[17,60,24],0.5,5.5,0.05,C(0xffc27a,2.0),0.55,23);
  V.fireflies.userData.base=V.fireflies.geometry.attributes.position.array.slice();
  V.dust.userData.base=V.dust.geometry.attributes.position.array.slice();
}
function updateMotes(t){
  for(const [p,amp,sp] of [[V.fireflies,1.6,0.35],[V.dust,0.35,0.12]]){
    const a=p.geometry.attributes.position.array,b=p.userData.base;
    for(let i=0;i<a.length;i+=3){
      const k=i*0.37;
      a[i]=b[i]+Math.sin(t*sp+k)*amp;a[i+1]=b[i+1]+Math.sin(t*sp*1.3+k*1.7)*amp*0.45;
      a[i+2]=b[i+2]+Math.cos(t*sp*0.9+k)*amp;}
    p.geometry.attributes.position.needsUpdate=true;}
  V.fireflies.material.opacity=0.55+0.4*Math.abs(Math.sin(t*1.7));
}
