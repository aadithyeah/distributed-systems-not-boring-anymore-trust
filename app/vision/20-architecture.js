// ---- architecture: pillars, colonnades, sanctum, towers, Nandi ----
// one carved Chola pillar, merged into a single geometry (square-octagon-
// square shaft, kumbha pot, lotus, phalaka slab, stepped corbel brackets)
function pillarGeometry(){
  const T=2.2,P=[]; // T = texture tile size (m)
  const add=(g,x,y,z,ry,sx,sy,sz)=>P.push([g,M4(x,y,z,ry||0,sx,sy,sz)]);
  // base mouldings
  add(boxG(1.18,0.28,1.18,T),0,0.14,0);
  add(boxG(1.02,0.20,1.02,T),0,0.38,0);
  add(cylG(0.52,0.58,0.12,20,T),0,0.54,0);
  // lower square shaft with stepped relief panels on all four faces
  add(boxG(0.78,1.34,0.78,T),0,1.27,0);
  for(let f=0;f<4;f++){const a=f*Math.PI/2,nx=Math.sin(a),nz=Math.cos(a);
    add(boxG(0.54,0.96,0.05,T),nx*0.40,1.27,nz*0.40,a);
    add(boxG(0.38,0.74,0.05,T),nx*0.43,1.27,nz*0.43,a);
    add(cylG(0.14,0.14,0.06,16,T),nx*0.455,1.27,nz*0.455,a,1,1,1);}
  // octagonal middle with bands
  add(cylG(0.43,0.43,0.14,16,T),0,2.02,0);
  add(cylG(0.37,0.37,1.55,8,T),0,2.86,0,Math.PI/8);
  for(const y of [2.35,2.86,3.37])add(cylG(0.415,0.415,0.07,16,T),0,y,0);
  add(cylG(0.43,0.43,0.14,16,T),0,3.72,0);
  // upper square shaft
  add(boxG(0.78,0.78,0.78,T),0,4.18,0);
  for(let f=0;f<4;f++){const a=f*Math.PI/2,nx=Math.sin(a),nz=Math.cos(a);
    add(boxG(0.52,0.52,0.05,T),nx*0.40,4.18,nz*0.40,a);}
  // kumbha (pot) + lotus + phalaka
  P.push([latheG([[0.30,0],[0.44,0.07],[0.53,0.19],[0.43,0.33],[0.30,0.40]],18,T),
    M4(0,4.57,0)]);
  add(cylG(0.64,0.46,0.16,24,T),0,5.05,0);
  add(boxG(1.20,0.14,1.20,T),0,5.20,0);
  // stepped corbel brackets (potika) along Z (beam axis) and X
  for(const [w,l,y] of [[0.40,1.20,5.34],[0.40,1.70,5.47],[0.40,2.20,5.60]]){
    add(boxG(w,0.13,l,T),0,y,0);}
  for(const [w,l,y] of [[0.30,0.9,5.34],[0.30,1.3,5.47]]){
    add(boxG(l,0.13,w,T),0,y,0);}
  return mergeG(P);}

function buildColonnades(R){
  const M=V.M;
  const pg=pillarGeometry();
  const pitch=3.6,nZ=14,Z0=22.5;
  const rows=[8.9,12.4];
  const inst=new THREE.InstancedMesh(pg,M.granite,nZ*rows.length*2);
  let n=0;V.pillarPos=[];
  for(const side of [-1,1])for(const rx of rows)for(let k=0;k<nZ;k++){
    inst.setMatrixAt(n++,M4(side*rx,0.85,Z0-k*pitch,0));
    V.pillarPos.push([side*rx,Z0-k*pitch]);}
  inst.instanceMatrix.needsUpdate=true;inst.frustumCulled=false;R.add(inst);
  V.pillars=inst;
  const len=nZ*pitch+3.0,zc=Z0-(nZ-1)*pitch/2;
  for(const side of [-1,1]){
    // plinth (adhisthana) stepped up to the colonnade floor
    const mk=(w,h,x,y,mat)=>{const m=new THREE.Mesh(boxG(w,h,len+1.5,2.2),mat||M.graniteDark);
      m.position.set(side*x,y,zc);R.add(m);return m;};
    mk(6.4,0.22,10.7,0.11);mk(6.0,0.30,10.9,0.37);mk(5.7,0.36,11.0,0.70);
    // bands along the beam line
    for(const bx of rows){
      const b=new THREE.Mesh(boxG(0.56,0.46,len,2.2),M.granite);
      b.position.set(side*bx,6.06,zc);R.add(b);}
    for(let k=0;k<nZ;k++){ // cross beams between the two rows
      const b=new THREE.Mesh(boxG(rows[1]-rows[0]+0.6,0.38,0.56,2.2),M.granite);
      b.position.set(side*(rows[0]+rows[1])/2,6.02,Z0-k*pitch);R.add(b);}
    // roof slab + overhanging kapota lip
    const slab=new THREE.Mesh(boxG(6.4,0.40,len+0.8,2.6),M.graniteDark);
    slab.position.set(side*(10.55),6.48,zc);R.add(slab);
    const lip=new THREE.Mesh(boxG(0.7,0.62,len+1.0,2.6),M.granite);
    lip.position.set(side*7.72,6.40,zc);R.add(lip);
    const lip2=new THREE.Mesh(boxG(0.5,0.18,len+1.2,2.6),M.granite);
    lip2.position.set(side*7.62,6.14,zc);R.add(lip2);
    // little temple-finial pyramids along the roof edge
    const fin=new THREE.InstancedMesh(new THREE.ConeGeometry(0.30,0.62,4),M.granite,Math.floor(len/1.8));
    for(let i=0;i<fin.count;i++){
      fin.setMatrixAt(i,M4(side*7.85,6.98,zc+len/2-0.9-i*1.8,Math.PI/4));}
    fin.instanceMatrix.needsUpdate=true;R.add(fin);
    // dark rear wall of the cloister with lit niches (depth behind pillars)
    const wall=new THREE.Mesh(boxG(0.7,5.4,len,2.4),M.graniteDark);
    wall.position.set(side*14.1,3.45,zc);R.add(wall);
    const nic=new THREE.InstancedMesh(new THREE.BoxGeometry(0.2,1.7,1.1),M.glowDim,nZ);
    for(let k=0;k<nZ;k++)nic.setMatrixAt(k,M4(side*13.66,2.3,Z0-k*pitch,0));
    nic.instanceMatrix.needsUpdate=true;R.add(nic);
    const fig=new THREE.InstancedMesh(new THREE.CylinderGeometry(0.16,0.28,1.15,8),M.stoneBlack,nZ);
    for(let k=0;k<nZ;k++)fig.setMatrixAt(k,M4(side*13.5,1.95,Z0-k*pitch,0));
    fig.instanceMatrix.needsUpdate=true;R.add(fig);
  }
}

// tiered vimana: stacked cornices + niche rows + stone dome + gold kalasa
function buildTower(R,x,z,baseW,tiers,tierH,y0){
  const M=V.M,g=new THREE.Group();g.position.set(x,y0,z);
  let w=baseW,y=0;
  for(let i=0;i<tiers;i++){
    const body=new THREE.Mesh(boxG(w,tierH,w,2.4),M.sand);body.position.y=y+tierH/2;g.add(body);
    const cor=new THREE.Mesh(boxG(w*1.10,0.26,w*1.10,2.4),M.granite);cor.position.y=y+tierH+0.13;g.add(cor);
    const cor2=new THREE.Mesh(boxG(w*1.04,0.34,w*1.04,2.4),M.sand);cor2.position.y=y+tierH+0.43;g.add(cor2);
    // row of lit aedicule niches on each face
    const cnt=Math.max(3,Math.round(w/1.15));
    for(let f=0;f<4;f++){const a=f*Math.PI/2,nx=Math.sin(a),nz=Math.cos(a);
      for(let k=0;k<cnt;k++){
        const off=(k-(cnt-1)/2)*(w*0.84/cnt);
        const px=nx*(w/2+0.02)+nz*off,pz=nz*(w/2+0.02)-nx*off;
        const nb=new THREE.Mesh(new THREE.BoxGeometry(0.34,tierH*0.55,0.12),
          i%3===0?M.glowDim:M.stoneBlack);
        nb.position.set(px,y+tierH*0.5,pz);nb.rotation.y=a;g.add(nb);
        const cap=new THREE.Mesh(new THREE.ConeGeometry(0.26,0.34,4),M.sand);
        cap.position.set(px,y+tierH*0.5+tierH*0.275+0.17,pz);cap.rotation.y=a+Math.PI/4;g.add(cap);}}
    y+=tierH+0.6;w*=0.86;}
  // neck, dome, kalasa
  const neck=new THREE.Mesh(boxG(w*1.0,1.4,w*1.0,2.4),M.sand);neck.position.y=y+0.7;g.add(neck);
  const dome=new THREE.Mesh(new THREE.SphereGeometry(w*0.80,24,14,0,Math.PI*2,0,Math.PI/2),M.granite);
  dome.position.y=y+1.4;dome.scale.y=0.9;g.add(dome);
  const kal=new THREE.Mesh(latheG([[0.0,0],[0.32,0.05],[0.34,0.30],[0.18,0.5],[0.26,0.62],[0.08,0.9],[0.02,1.4]],16,2),M.brass);
  kal.position.y=y+1.4+w*0.72;kal.scale.setScalar(1.3);g.add(kal);
  R.add(g);g.userData.topY=y+3;return g;}

function buildSanctum(R){
  const M=V.M;
  // forecourt plinth + broad processional steps
  const stepZ0=-35.8;
  for(let i=0;i<4;i++){
    const s=new THREE.Mesh(boxG(17.6-i*0.4,0.26,1.15,2.2),M.graniteDark);
    s.position.set(0,0.13+i*0.26,stepZ0-0.575-i*1.15);R.add(s);}
  const top=1.04;
  const plat=new THREE.Mesh(boxG(19.2,top,15,2.4),M.graniteDark);
  plat.position.set(0,top/2,-40.4-6.2);R.add(plat);
  // porch (mukha-mandapa): 6 pillars across the front + 6 behind
  const pgm=pillarGeometry(),pcount=12;
  const pin=new THREE.InstancedMesh(pgm,M.granite,pcount);
  const px=[-8.2,-5.2,-1.9,1.9,5.2,8.2];let n=0;
  for(const zz of [-41.4,-45.2])for(const x of px)pin.setMatrixAt(n++,M4(x,top,zz,0));
  pin.instanceMatrix.needsUpdate=true;pin.frustumCulled=false;R.add(pin);
  const bz=-43.3;
  for(const zz of [-41.4,-45.2]){
    const b=new THREE.Mesh(boxG(19.4,0.45,0.56,2.4),M.granite);b.position.set(0,top+5.31,zz);R.add(b);}
  const slab=new THREE.Mesh(boxG(20.4,0.46,9.4,2.6),M.graniteDark);slab.position.set(0,top+5.82,bz-0.1);R.add(slab);
  const lip=new THREE.Mesh(boxG(20.6,0.66,0.8,2.6),M.granite);lip.position.set(0,top+5.74,-38.9);R.add(lip);
  const lip2=new THREE.Mesh(boxG(20.2,0.2,0.6,2.6),M.granite);lip2.position.set(0,top+5.42,-38.7);R.add(lip2);
  const fin=new THREE.InstancedMesh(new THREE.ConeGeometry(0.34,0.7,4),M.granite,11);
  for(let i=0;i<11;i++)fin.setMatrixAt(i,M4(-9.0+i*1.8,top+6.4,-38.95,Math.PI/4));
  fin.instanceMatrix.needsUpdate=true;R.add(fin);
  // garbhagriha front wall with the glowing doorway
  const wall=new THREE.Mesh(boxG(20.2,5.6,1.6,2.4),M.sand);wall.position.set(0,top+2.8,-48.4);R.add(wall);
  const doorW=3.5,doorH=4.4;
  const rec=new THREE.Mesh(new THREE.BoxGeometry(doorW,doorH,0.6),new THREE.MeshBasicMaterial({color:C(0x1a0c04)}));
  rec.position.set(0,top+doorH/2,-47.55);R.add(rec);
  // frame: jambs, lintel, makara-torana arch
  for(const sx of [-1,1]){const j=new THREE.Mesh(boxG(0.55,doorH+0.5,0.8,2),M.granite);
    j.position.set(sx*(doorW/2+0.3),top+doorH/2+0.1,-47.5);R.add(j);}
  const lin=new THREE.Mesh(boxG(doorW+1.6,0.55,0.9,2),M.granite);lin.position.set(0,top+doorH+0.32,-47.5);R.add(lin);
  const arch=new THREE.Mesh(new THREE.TorusGeometry(2.4,0.13,10,40,Math.PI),M.brass);
  arch.position.set(0,top+doorH+0.5,-47.2);R.add(arch);
  // glowing inner sanctum: hot gold back-plane + deity form + halo
  const back=new THREE.Mesh(new THREE.PlaneGeometry(doorW-0.2,doorH-0.1),M.glowGold);
  back.position.set(0,top+doorH/2,-48.1);R.add(back);
  const deity=new THREE.Group();deity.position.set(0,top+0.0,-47.9);
  const body=new THREE.Mesh(latheG([[0,0],[0.62,0],[0.5,0.5],[0.40,1.3],[0.32,2.0],[0.18,2.4],[0.0,2.5]],20,2),M.glowHot);
  body.scale.set(0.9,0.95,0.5);deity.add(body);R.add(deity);
  const halo=new THREE.Sprite(new THREE.SpriteMaterial({map:V.dot,color:C(0xffb04a,5.0),
    transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,fog:false,toneMapped:false}));
  halo.scale.set(14,12,1);halo.position.set(0,top+2.4,-46.9);R.add(halo);V.sanctumHalo=halo;
  // lamp-lit pilasters flanking the door
  for(const sx of [-1,1])for(let k=0;k<2;k++){
    const pil=new THREE.Mesh(boxG(0.9,4.8,0.5,2.2),M.granite);
    pil.position.set(sx*(6.2+k*3.2),top+2.6,-47.45);R.add(pil);
    const nic=new THREE.Mesh(new THREE.BoxGeometry(1.0,2.6,0.2),M.glowGold);
    nic.position.set(sx*(5.9+k*3.2+0.0),top+2.6,-47.72);nic.visible=false;R.add(nic);}
  // the great vimana rising behind the porch
  const tower=buildTower(R,0,-54,16.5,12,2.35,top+5.6);
  V.tower=tower;
  // flanking secondary towers + front towers (skyline layering)
  buildTower(R,-19,-52,7.0,8,1.7,0.0);
  buildTower(R,19,-52,7.0,8,1.7,0.0);
  // sanctum light sources
  V.lampSrc.push({x:0,y:top+2.6,z:-45.8,w:2.4,warm:C(0xffa83a),dist:30,big:true});
  V.lampSrc.push({x:-6,y:top+3.2,z:-40,w:1.0,warm:C(0xff9a30),dist:18});
  V.lampSrc.push({x:6,y:top+3.2,z:-40,w:1.0,warm:C(0xff9a30),dist:18});
}

function buildNandi(R){
  const M=V.M;
  const g=new THREE.Group();g.position.set(8.8,0.5,-31.0);
  const plat=new THREE.Mesh(boxG(6.4,0.5,7.0,2.2),M.graniteDark);plat.position.set(0,-0.25,0);g.add(plat);
  // 4 corner pillars (scaled-down) + roof
  const pgm=pillarGeometry();
  const pil=new THREE.InstancedMesh(pgm,M.granite,4);
  const s=0.62;let n=0;
  for(const x of [-2.7,2.7])for(const z of [-3.0,3.0]){
    const m=M4(x,0,z,0,s,s,s);pil.setMatrixAt(n++,m);}
  pil.instanceMatrix.needsUpdate=true;pil.frustumCulled=false;g.add(pil);
  const roof=new THREE.Mesh(boxG(7.2,0.34,7.8,2.4),M.graniteDark);roof.position.set(0,3.55,0);g.add(roof);
  const lip=new THREE.Mesh(boxG(7.5,0.22,8.1,2.4),M.granite);lip.position.set(0,3.28,0);g.add(lip);
  // Nandi: reclining bull in polished black granite, facing the sanctum (-Z)
  const N=new THREE.Group();N.position.set(0,0.25,0);g.add(N);
  const sph=(r,sx,sy,sz,x,y,z,mat)=>{const m=new THREE.Mesh(new THREE.SphereGeometry(r,26,18),mat||M.nandi);
    m.scale.set(sx,sy,sz);m.position.set(x,y,z);N.add(m);return m;};
  sph(1,0.82,0.78,1.40,0,0.78,0.15);            // barrel body
  sph(0.78,0.78,0.78,0.92,0,1.0,-0.95);         // chest/shoulder
  sph(0.50,0.52,0.64,0.52,0,1.78,-1.18);        // hump/neck mass
  sph(0.40,0.50,0.48,0.80,0,1.80,-1.72);        // head
  sph(0.20,0.34,0.30,0.52,0,1.62,-2.20);        // muzzle
  sph(0.40,0.55,0.38,0.50,0,1.28,0.95);         // haunch
  for(const sx of [-1,1]){
    const horn=new THREE.Mesh(new THREE.ConeGeometry(0.07,0.62,10),M.nandi);
    horn.position.set(sx*0.34,2.22,-1.62);horn.rotation.z=-sx*0.55;horn.rotation.x=-0.25;N.add(horn);
    const ear=sph(0.14,0.5,0.28,0.9,sx*0.50,2.0,-1.52);ear.rotation.z=sx*0.4;
    // folded forelegs
    sph(0.26,0.9,0.7,2.2,sx*0.52,0.34,-1.35);}
  const bellG=new THREE.Mesh(new THREE.TorusGeometry(0.50,0.045,10,32),M.brass);
  bellG.position.set(0,1.35,-1.28);bellG.rotation.x=Math.PI/2.2;N.add(bellG);
  for(let i=0;i<9;i++){const a=i/9*Math.PI*2;
    const bl=new THREE.Mesh(new THREE.SphereGeometry(0.075,10,8),M.brass);
    bl.position.set(Math.sin(a)*0.50,1.17+Math.cos(a)*0.05,-1.28+Math.cos(a)*0.50*0.45);N.add(bl);}
  const cloth=new THREE.Mesh(boxG(1.5,0.08,1.4,1),M.cloth);cloth.position.set(0,1.57,0.2);N.add(cloth);
  const clothS=new THREE.Mesh(boxG(1.58,0.8,0.08,1),M.cloth);clothS.position.set(0,1.1,0.2);clothS.visible=false;N.add(clothS);
  R.add(g);V.nandi=g;
  V.nandiRect=[8.8-3.4,8.8+3.4,-31-3.7,-31+3.7];}

function buildFlagpost(R){
  const M=V.M,g=new THREE.Group();g.position.set(-8.8,0,-31);
  const base=new THREE.Mesh(boxG(3.2,0.7,3.2,2),M.graniteDark);base.position.y=0.35;g.add(base);
  const base2=new THREE.Mesh(boxG(2.4,0.6,2.4,2),M.granite);base2.position.y=1.0;g.add(base2);
  const stem=new THREE.Mesh(latheG([[0.55,0],[0.42,0.4],[0.30,0.9],[0.24,2.5],[0.20,9.0],[0.16,11.5]],24,2),M.brass);
  stem.position.y=1.3;g.add(stem);
  for(const y of [3.6,5.6,7.6,9.6]){const r=new THREE.Mesh(new THREE.TorusGeometry(0.30-y*0.012,0.06,8,24),M.brass);
    r.position.y=y;r.rotation.x=Math.PI/2;g.add(r);}
  const top=new THREE.Mesh(new THREE.SphereGeometry(0.28,16,12),M.brass);top.position.y=12.9;g.add(top);
  R.add(g);V.flag=g;
  V.flagRect=[-8.8-1.7,-8.8+1.7,-31-1.7,-31+1.7];}

function buildPalms(R,palms){
  const M=V.M,r=rnd(4242);
  const tint=C(0x2c5a46);
  const place=(model,x,z,h)=>{
    const m=model.clone(true);
    const bb=new THREE.Box3().setFromObject(model),sz=new THREE.Vector3();bb.getSize(sz);
    const sc=h/Math.max(sz.y,0.001);m.scale.setScalar(sc);
    m.position.set(x,-bb.min.y*sc,z);m.rotation.y=r()*6.28;
    m.traverse(o=>{if(o.isMesh){o.material=new THREE.MeshStandardMaterial({
      map:o.material.map||null,color:tint,roughness:0.9,envMap:V.env,envMapIntensity:0.1,
      side:THREE.DoubleSide});}});
    R.add(m);return m;};
  const _pb=new THREE.Box3().setFromObject(palms[0]),_ps=new THREE.Vector3();_pb.getSize(_ps);
  console.log('vision palm size',_ps.x.toFixed(2),_ps.y.toFixed(2),_ps.z.toFixed(2));
  let i=0;
  for(const side of [-1,1])for(let k=0;k<26;k++){
    const x=side*(21+r()*24),z=6-k*4.2+(r()-0.5)*2.6;
    place(palms[i++%palms.length],x,z,8+r()*4);}
  for(let k=0;k<14;k++){const x=(r()-0.5)*70,z=-70-r()*40;
    place(palms[i++%palms.length],x,z,10+r()*6);}
}
