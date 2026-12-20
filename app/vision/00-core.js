// ================= Chola Vision: the cinematic opening level =================
// A purpose-composed night scene (own THREE.Scene, shared renderer/camera/
// hero): wet reflective granite courtyard, carved colonnades, rows of
// diyas, brass lamp stands, the vimana with its glowing sanctum, a painted
// Van Gogh sky, HDR bloom + filmic grade. All geometry procedural except the
// CC0 GLB props already shipped (palms, temple, Rocketbox people).
//
// Local frame: X across the axis, Z along it (hero walks toward -Z).
// Player px = (VX0 + X*25, VY0 + Z*25): far outside the 2D map so no
// encounter/zone logic can trigger. Scene metres: x = X, z = ZOFF + Z.
const V={active:false,built:false,building:false,scene:null,R:null,
  t:0,stands:[],npcs:[],lampSrc:[],fade:0,hq:true};
W3.vision=V;
const VX0=1400,VY0=4000,ZOFF=(VY0-700)*0.04;
const vToX=px=>(px-VX0)/25,vToZ=py=>(py-VY0)/25;
const vPx=X=>VX0+X*25,vPy=Z=>VY0+Z*25;
const vGLB=name=>new Promise((ok,no)=>{
  if(!window.GLTFLoader)return no(new Error('no GLTFLoader'));
  new GLTFLoader().load('/static/models/'+name+'.glb',ok,undefined,no);});

// colours are authored as sRGB hex; the vision pipeline is linear HDR
function C(hex,mul){const c=new THREE.Color(hex);c.convertSRGBToLinear();
  if(mul)c.multiplyScalar(mul);return c;}

let TL,_m4,_q,_e,_p,_s,_sz,_vcam,_rotM,_vN,_vView,_vTgt,_vLook,_vCp,_vOrg;
// THREE is lazy-loaded by the engine: touch it only once the world is ready
function vLib(){
  if(TL)return;
  TL=new THREE.TextureLoader();
  _m4=new THREE.Matrix4();_q=new THREE.Quaternion();_e=new THREE.Euler();
  _p=new THREE.Vector3();_s=new THREE.Vector3(1,1,1);
  _sz=new THREE.Vector2();_vcam=new THREE.PerspectiveCamera();_rotM=new THREE.Matrix4();
  _vN=new THREE.Vector3(0,1,0);_vView=new THREE.Vector3();_vTgt=new THREE.Vector3();
  _vLook=new THREE.Vector3();_vCp=new THREE.Vector3();_vOrg=new THREE.Vector3(0,0,0);
}
function vTex(name,srgb){
  const t=TL.load('/static/textures/'+name+'.jpg');
  t.wrapS=t.wrapT=THREE.RepeatWrapping;
  t.anisotropy=16;t.minFilter=THREE.LinearMipmapLinearFilter;
  t.magFilter=THREE.LinearFilter;
  if(srgb)t.encoding=THREE.sRGBEncoding;
  return t;}

// ---- geometry helpers: uniform texel density (1 tile = `tile` metres) ----
function boxG(w,h,d,tile){
  const g=new THREE.BoxGeometry(w,h,d);const uv=g.attributes.uv;
  const dims=[[d,h],[d,h],[w,d],[w,d],[w,h],[w,h]];
  for(let f=0;f<6;f++)for(let k=0;k<4;k++){const i=f*4+k;
    uv.setXY(i,uv.getX(i)*dims[f][0]/tile,uv.getY(i)*dims[f][1]/tile);}
  return g;}
function cylG(rt,rb,h,seg,tile,open){
  const g=new THREE.CylinderGeometry(rt,rb,h,seg,1,!!open);
  const uv=g.attributes.uv,circ=Math.PI*(rt+rb);
  for(let i=0;i<uv.count;i++)uv.setXY(i,uv.getX(i)*circ/tile,uv.getY(i)*h/tile);
  return g;}
function latheG(pts,seg,tile){
  const g=new THREE.LatheGeometry(pts.map(p=>new THREE.Vector2(p[0],p[1])),seg);
  const uv=g.attributes.uv;
  let rmax=0,hmax=0;for(const p of pts){rmax=Math.max(rmax,p[0]);hmax=Math.max(hmax,p[1]);}
  for(let i=0;i<uv.count;i++)uv.setXY(i,uv.getX(i)*Math.PI*2*rmax/tile,uv.getY(i)*hmax/tile);
  return g;}
function M4(x,y,z,ry,sx,sy,sz,rx,rz){
  _e.set(rx||0,ry||0,rz||0);_q.setFromEuler(_e);
  _p.set(x,y,z);_s.set(sx===undefined?1:sx,sy===undefined?1:sy,sz===undefined?1:sz);
  return new THREE.Matrix4().compose(_p,_q,_s);}
function mergeG(list){
  let n=0;
  const gs=list.map(([g,m])=>{const ng=g.index?g.toNonIndexed():g.clone();
    ng.applyMatrix4(m);n+=ng.attributes.position.count;return ng;});
  const pos=new Float32Array(n*3),nor=new Float32Array(n*3),uv=new Float32Array(n*2);
  let o=0;
  for(const g of gs){const c=g.attributes.position.count;
    pos.set(g.attributes.position.array,o*3);
    nor.set(g.attributes.normal.array,o*3);
    uv.set(g.attributes.uv.array,o*2);o+=c;}
  const out=new THREE.BufferGeometry();
  out.setAttribute('position',new THREE.BufferAttribute(pos,3));
  out.setAttribute('normal',new THREE.BufferAttribute(nor,3));
  out.setAttribute('uv',new THREE.BufferAttribute(uv,2));
  out.computeBoundingSphere();out.computeBoundingBox();
  return out;}
function rnd(seed){ // deterministic PRNG so the courtyard is identical every run
  let s=seed>>>0||1;
  return()=>{s^=s<<13;s>>>=0;s^=s>>>17;s^=s<<5;s>>>=0;return s/4294967296;};}

// ---- soft round sprite texture (no square "pixel" particles, ever) ----
function softDot(size){
  const cv=document.createElement('canvas');cv.width=cv.height=size;
  const g=cv.getContext('2d');
  const gr=g.createRadialGradient(size/2,size/2,0,size/2,size/2,size/2);
  gr.addColorStop(0,'rgba(255,255,255,1)');
  gr.addColorStop(0.25,'rgba(255,255,255,0.55)');
  gr.addColorStop(0.6,'rgba(255,255,255,0.12)');
  gr.addColorStop(1,'rgba(255,255,255,0)');
  g.fillStyle=gr;g.fillRect(0,0,size,size);
  const t=new THREE.CanvasTexture(cv);t.minFilter=THREE.LinearMipmapLinearFilter;
  return t;}

// ---- materials (built once the renderer exists) ----
function buildMaterials(){
  const R=W3.renderer;
  const env=V.env||null;
  const gW=vTex('granite-wall-diff',true),gWn=vTex('granite-wall-nor',false);
  const gT=vTex('granite-tile-diff',true),gTn=vTex('granite-tile-nor',false);
  const sS=vTex('sandstone-diff',true),sSn=vTex('sandstone-nor',false);
  V.tex={gW,gWn,gT,gTn,sS,sSn};
  const std=(o)=>new THREE.MeshStandardMaterial(Object.assign({envMap:env,envMapIntensity:0.5},o));
  V.M={
    // warm sandstone for towers & lintels (lit orange by lamps)
    sand:std({map:sS,normalMap:sSn,normalScale:new THREE.Vector2(1.2,1.2),
      color:C(0xc9b090),roughness:0.82,metalness:0.0,envMapIntensity:0.35}),
    // dark carved granite for pillars/plinths
    granite:std({map:gW,normalMap:gWn,normalScale:new THREE.Vector2(1.4,1.4),
      color:C(0xa89a8a),roughness:0.7,metalness:0.02,envMapIntensity:0.4}),
    graniteDark:std({map:gT,normalMap:gTn,normalScale:new THREE.Vector2(1,1),
      color:C(0x574636),roughness:0.6,metalness:0.04,envMapIntensity:0.4}),
    brass:std({color:C(0xd9a441),roughness:0.26,metalness:1.0,envMapIntensity:1.1}),
    brassDark:std({color:C(0x8a5a22),roughness:0.4,metalness:0.9,envMapIntensity:0.8}),
    nandi:std({color:C(0x1b1816),roughness:0.22,metalness:0.25,envMapIntensity:1.0}),
    stoneBlack:std({color:C(0x2a2622),roughness:0.35,metalness:0.1,envMapIntensity:0.9}),
    leaf:std({color:C(0x0f2b1a),roughness:0.9,envMapIntensity:0.1,side:THREE.DoubleSide}),
    cloth:std({color:C(0x8e1620),roughness:0.8,envMapIntensity:0.1,side:THREE.DoubleSide}),
    glowGold:new THREE.MeshBasicMaterial({color:C(0xffb040,4.2),toneMapped:false}),
    glowDim:new THREE.MeshBasicMaterial({color:C(0xff8a28,0.9),toneMapped:false}),
    glowHot:new THREE.MeshBasicMaterial({color:C(0xffd890,9.0),toneMapped:false}),
    bowl:std({color:C(0xb8742a),roughness:0.5,metalness:0.7,envMapIntensity:0.6})
  };
}
