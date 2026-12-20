// ---- real GLB props for the vision level -------------------------------
// All CC0 / MIT models already shipped in static/models (see
// static/models/license.txt): Asian elephant (Mint), display peacock,
// deepastambam / temple bell / braziers / serpent statues / banana plants
// (3DAssets.dev), Rocketbox priests (Microsoft, MIT).  Every load is
// optional: a failed GLB just leaves the procedural scene as it was.

// lamp-like props contribute flames + warm light to the baked floor glow
// (buildLamps reads this list); x,z local metres, y = flame height.
const VP_LAMPS=[
  {n:'deepastambam',x:-4.9,z:-29.4,h:4.2,y:3.9,fl:3.6},
  {n:'deepastambam',x:4.9,z:-29.4,h:4.2,y:3.9,fl:3.6},
  {n:'stone-brazier',x:-4.0,z:-21.0,h:1.25,y:1.32,fl:4.4},
  {n:'stone-brazier',x:4.0,z:-21.0,h:1.25,y:1.32,fl:4.4}];

// name, x, z, height(m), rotY, tint(sRGB hex or 0), envIntensity
const VP_STATIC=[
  ['serpent-statue',-10.2,-36.6,2.3, 0.9,0x9a8a70,0.4],
  ['serpent-statue', 10.2,-36.6,2.3,-0.9,0x9a8a70,0.4],
  ['peacock-display',-6.4,-33.9,1.55,0.35,0,0.5],
  ['temple-bell',-11.2,-33.2,3.0,1.57,0x8a7a60,0.4]];

function vpFit(src,h,x,z,ry){
  const m=src.clone(true),bb=new THREE.Box3().setFromObject(src),sz=new THREE.Vector3();
  bb.getSize(sz);const sc=h/Math.max(sz.y,0.001);
  m.scale.setScalar(sc);m.position.set(x,-bb.min.y*sc,z);m.rotation.y=ry;
  return m;}

function vpGrade(m,tint,env){
  m.traverse(o=>{if(!o.isMesh)return;o.castShadow=false;
    const ms=Array.isArray(o.material)?o.material:[o.material];
    ms.forEach(mm=>{if(!mm)return;
      if(mm.map){mm.map.anisotropy=8;mm.map.encoding=THREE.sRGBEncoding;}
      if(tint)mm.color.copy(C(tint));
      mm.envMap=V.env;mm.envMapIntensity=env;mm.needsUpdate=true;});});}

function vpBlock(x,z,hw,hd){(V.blocks=V.blocks||[]).push([x-hw,x+hw,z-hd,z+hd]);}

function buildProps(R){
  V.blocks=[];
  // deepastambam lamp towers + braziers (stone: slightly warmed, dark)
  const tint={'deepastambam':0x7a6248,'stone-brazier':0x8a7860};
  const byN={};VP_LAMPS.forEach(L=>{(byN[L.n]=byN[L.n]||[]).push(L);});
  Object.keys(byN).forEach(n=>vGLB(n).then(g=>{
    byN[n].forEach(L=>{const m=vpFit(g.scene,L.h,L.x,L.z,0);vpGrade(m,tint[n],0.45);R.add(m);
      vpBlock(L.x,L.z,0.5,0.5);});
  }).catch(e=>console.warn('vision prop',n,e)));
  // static decor
  const bySt={};VP_STATIC.forEach(p=>{(bySt[p[0]]=bySt[p[0]]||[]).push(p);});
  Object.keys(bySt).forEach(n=>vGLB(n).then(g=>{
    bySt[n].forEach(p=>{const m=vpFit(g.scene,p[3],p[1],p[2],p[4]);vpGrade(m,p[5],p[6]);R.add(m);
      if(n==='peacock-display')vpBlock(p[1],p[2],0.6,0.6);
      if(g.animations&&g.animations.length&&W3.npcMixers){const mx=new THREE.AnimationMixer(m);
        mx.clipAction(g.animations[0]).play();
        const par=new THREE.Group();par.position.set(p[1],0,p[2]);R.add(par);
        W3.npcMixers.push({mixer:mx,parent:par,ph:0});}
    });}).catch(e=>console.warn('vision prop',n,e)));
  // the temple elephant: stands side-on at the forecourt, facing the axis
  vGLB('elephant-asian').then(g=>{
    const m=vpFit(g.scene,3.0,-10.4,-27.5,1.57);vpGrade(m,0x9a948c,0.6);R.add(m);
    vpBlock(-10.4,-27.5,1.9,1.0);V.elephant=m;
  }).catch(e=>console.warn('vision elephant',e));
  // banana plants fill the dark gaps behind the colonnade
  vGLB('banana-plant').then(g=>{
    const r=rnd(777);
    for(const side of [-1,1])for(let k=0;k<7;k++){
      const m=vpFit(g.scene,3.0+r()*0.9,side*(15.5+r()*3.5),14-k*6.2+(r()-0.5)*2,r()*6.28);
      vpGrade(m,0x4a7a4a,0.15);R.add(m);}
  }).catch(e=>console.warn('vision banana',e));
}

// priests: Rocketbox man, bare chest + white/saffron dhoti, idle loop
function buildPriests(R){
  const spots=[[-2.6,-33.0,1,0xf4efe2],[2.9,-33.6,2,0xf4efe2],[-9.0,-20,3,0xd9822b]];
  vGLB('rocket-arjun').then(g=>{
    if(!W3.cloneSkinned){console.warn('no cloneSkinned');return;}
    spots.forEach(s=>{
      const m=W3.cloneSkinned(g.scene);
      if(W3.dressRocket)W3.dressRocket(m,'hero');
      m.scale.setScalar(0.99);
      m.traverse(o=>{if(!o.isMesh)return;
        const ms=Array.isArray(o.material)?o.material:[o.material];
        ms.forEach(mm=>{if(!mm)return;
          // dressRocket colours are engine-linear; the vision pipeline is sRGB-authored
          if(mm.name==='Top_tee'){mm.color.copy(C(0x8a5a38));mm.roughness=0.6;}
          else if(mm.name==='Trousers')mm.color.copy(C(s[3]));
          else if(/head|body|Skin_tee|opacity/.test(mm.name))mm.color.copy(C(0xc8966c));
          mm.envMap=V.env;mm.envMapIntensity=0.3;mm.needsUpdate=true;});});
      const grp=new THREE.Group();grp.position.set(s[0],0,s[1]);grp.rotation.y=0.1*(s[2]%2?1:-1);
      grp.add(m);R.add(grp);
      const mx=new THREE.AnimationMixer(m);
      const clip=g.animations.find(c=>c.name==='Idle')||g.animations[0];
      if(clip)mx.clipAction(clip).play();
      W3.npcMixers.push({mixer:mx,parent:grp,ph:s[2]*1.7});
      V.npcs.push({x:s[0],z:s[1]});});
  }).catch(e=>console.warn('vision priests',e));
}
