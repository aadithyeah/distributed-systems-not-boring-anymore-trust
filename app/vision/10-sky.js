// ---- painted Starry-Night sky: flow-field brush strokes on a canvas ----
// Covers azimuth +-45deg x elevation 0..45deg in front of the player (the
// view cone); everything outside fades into the animated procedural sky.
// [u,v,radius] inside the visible view cone (u 0.18..0.82, v 0.2..0.85)
const SKY_STARS=[[0.25,0.80,0.040],[0.40,0.84,0.034],[0.54,0.70,0.044],
  [0.66,0.80,0.034],[0.23,0.58,0.036],[0.80,0.56,0.036],[0.60,0.30,0.028],
  [0.34,0.36,0.026],[0.52,0.44,0.028],[0.46,0.60,0.024],[0.30,0.72,0.026],[0.82,0.84,0.026]];
const SKY_MOON=[0.745,0.50];
const SKY_EL=0.6; // painted elevation span (rad, 0..34deg)
function paintStarrySky(w,h){
  const cv=document.createElement('canvas');cv.width=w;cv.height=h;
  const g=cv.getContext('2d');
  const R=rnd(20261219);
  // normalised coords: u 0..1 left->right, v 0..1 horizon->zenith (canvas y flipped)
  const X=u=>u*w,Y=v=>(1-v)*h;
  const VORT=[ // [u,v,radius,spin] big swirl pair left of the temple + minor eddies
    [0.33,0.60,0.20,1],[0.47,0.50,0.13,-1],[0.20,0.80,0.11,1],
    [0.64,0.74,0.15,-1],[0.82,0.52,0.10,1],[0.52,0.88,0.10,1]];
  function flow(u,v){ // unit direction of the brush at (u,v)
    let vx=1.0,vy=0.28*Math.sin(u*9.0+v*4.0)+0.12*Math.sin(u*23.0);
    for(const c of VORT){
      const dx=(u-c[0])*(w/h),dy=v-c[1],r2=dx*dx+dy*dy,k=c[2]*c[2];
      const f=c[3]*2.6*k/(r2+k*0.35); // tangential swirl, strong near core
      vx+=-dy*f/(Math.sqrt(r2)+0.01)*0.9;vy+=dx*f/(Math.sqrt(r2)+0.01)*0.9;
    }
    const m=Math.hypot(vx,vy)||1;return[vx/m,vy/m];}
  // colour field: deep indigo -> ultramarine -> cerulean -> pale, plus a
  // yellow-green "river" band sweeping through the middle (as in the painting)
  const STOPS=[[0,[7,22,70]],[0.28,[12,42,120]],[0.52,[26,82,190]],
    [0.72,[64,128,222]],[0.88,[138,188,240]],[1,[225,238,255]]];
  function ramp(t){t=Math.max(0,Math.min(1,t));
    for(let i=1;i<STOPS.length;i++)if(t<=STOPS[i][0]){
      const a=STOPS[i-1],b=STOPS[i],k=(t-a[0])/(b[0]-a[0]);
      return[a[1][0]+(b[1][0]-a[1][0])*k,a[1][1]+(b[1][1]-a[1][1])*k,
        a[1][2]+(b[1][2]-a[1][2])*k];}
    return STOPS[STOPS.length-1][1];}
  function vnoise(u,v){return 0.5+0.25*Math.sin(u*31+v*17)+0.15*Math.sin(u*57-v*41)+
    0.10*Math.sin(u*97+v*83);}
  function colourAt(u,v){
    let t=0.30+0.34*vnoise(u*1.3,v*1.3);
    // brighter close to vortex cores
    for(const c of VORT){const dx=(u-c[0])*(w/h),dy=v-c[1],d=Math.hypot(dx,dy);
      t+=0.35*Math.exp(-(d*d)/(c[2]*c[2]*0.9));}
    // overall: darker at the zenith, lighter low near the horizon haze
    t+= -0.18*Math.max(0,v-0.55)+0.10*(1-v);
    let [r,gr,b]=ramp(t);
    const bandC=0.40+0.10*Math.sin(u*5.5+1.2)-0.06*u;
    const yb=Math.exp(-Math.pow((v-bandC)/0.055,2));
    if(yb>0.02){ // yellow river
      const k=Math.min(1,yb*(0.55+0.5*vnoise(u*3,v*3)));
      r+= (232-r)*k;gr+=(196-gr)*k;b+=(70-b)*k;}
    return[r,gr,b];}
  // 1) base wash
  const bg=g.createLinearGradient(0,0,0,h);
  bg.addColorStop(0,'#071850');bg.addColorStop(1,'#10358a');
  g.fillStyle=bg;g.fillRect(0,0,w,h);
  g.lineCap='round';g.lineJoin='round';
  // 2) brush strokes following the flow field; three passes coarse->fine
  function strokes(n,wmin,wmax,lmin,lmax,alpha,jit){
    for(let i=0;i<n;i++){
      let u=R(),v=R(),x=X(u),y=Y(v);
      const base=colourAt(u,v),L=1+(R()-0.5)*jit;
      g.strokeStyle='rgba('+Math.min(255,base[0]*L|0)+','+Math.min(255,base[1]*L|0)+
        ','+Math.min(255,base[2]*L|0)+','+alpha+')';
      g.lineWidth=wmin+R()*(wmax-wmin);
      const steps=lmin+(R()*(lmax-lmin)|0);
      g.beginPath();g.moveTo(x,y);
      for(let s=0;s<steps;s++){
        const d=flow(x/w,1-y/h);
        x+=d[0]*4.2;y-=d[1]*4.2; // canvas y is flipped vs v
        g.lineTo(x,y);}
      g.stroke();}}
  strokes(5200,16,26,18,34,0.55,0.25);
  strokes(26000,7,12,12,26,0.78,0.30);
  strokes(64000,3.2,6,8,20,0.85,0.36);
  strokes(30000,1.6,3,6,14,0.7,0.45);
  // 3) star whorls: glow + concentric brush rings (white->yellow->orange->teal)
  const STARS=SKY_STARS.map(s=>[s[0],s[1],s[2]]);
  for(const st of STARS){
    const cx=X(st[0]),cy=Y(st[1]),rr=st[2]*h*1.5;
    const gl=g.createRadialGradient(cx,cy,0,cx,cy,rr*2.6);
    gl.addColorStop(0,'rgba(255,240,170,0.95)');
    gl.addColorStop(0.3,'rgba(246,206,92,0.55)');
    gl.addColorStop(0.65,'rgba(120,180,235,0.20)');
    gl.addColorStop(1,'rgba(30,70,160,0)');
    g.fillStyle=gl;g.beginPath();g.arc(cx,cy,rr*2.6,0,7);g.fill();
    const rings=[[1.0,'rgba(120,200,230,0.8)'],[0.82,'rgba(245,214,110,0.9)'],
      [0.62,'rgba(255,232,150,0.95)'],[0.42,'rgba(255,246,200,0.98)'],
      [0.22,'rgba(255,255,236,1)']];
    for(const rg of rings){
      g.strokeStyle=rg[1];
      for(let k=0;k<26;k++){
        const a0=R()*6.283,len=0.5+R()*0.9;
        g.lineWidth=2.4+R()*3.4;g.beginPath();
        g.arc(cx,cy,rr*rg[0]*(0.94+R()*0.12),a0,a0+len);g.stroke();}}
    g.fillStyle='rgba(255,255,244,1)';g.beginPath();g.arc(cx,cy,rr*0.14,0,7);g.fill();}
  // 4) crescent moon + orange halo rings, upper right
  const mx=X(SKY_MOON[0]),my=Y(SKY_MOON[1]),mr=h*0.085;
  const mg=g.createRadialGradient(mx,my,mr*0.5,mx,my,mr*3.4);
  mg.addColorStop(0,'rgba(255,196,80,0.9)');mg.addColorStop(0.4,'rgba(236,150,40,0.45)');
  mg.addColorStop(1,'rgba(200,110,20,0)');
  g.fillStyle=mg;g.beginPath();g.arc(mx,my,mr*3.4,0,7);g.fill();
  for(let ring=0;ring<5;ring++){
    g.strokeStyle='rgba(255,'+(190+ring*10)+','+(70+ring*20)+',0.75)';
    for(let k=0;k<22;k++){const a0=R()*6.283;
      g.lineWidth=2+R()*3;g.beginPath();
      g.arc(mx,my,mr*(1.35+ring*0.34),a0,a0+0.5+R()*0.8);g.stroke();}}
  g.fillStyle='#fff4c4';g.beginPath();g.arc(mx,my,mr,0,7);g.fill();
  g.globalCompositeOperation='destination-out';
  g.beginPath();g.arc(mx+mr*0.50,my-mr*0.18,mr*0.86,0,7);g.fill();
  g.globalCompositeOperation='source-over';
  // 5) cut-out the bite with sky colour (destination-out left transparent)
  //    -> repaint under it by painting the whole canvas onto a fresh one
  const out=document.createElement('canvas');out.width=w;out.height=h;
  const og=out.getContext('2d');og.fillStyle='#0b2a74';og.fillRect(0,0,w,h);
  og.drawImage(cv,0,0);
  return out;}

function buildSky(scene){
  const w=3072,h=1160; // isotropic: 90deg x 34deg
  const paint=new THREE.CanvasTexture(paintStarrySky(w,h));
  paint.anisotropy=8;paint.generateMipmaps=true;
  paint.minFilter=THREE.LinearMipmapLinearFilter;
  const uni={tPaint:{value:paint},uTime:{value:0}};
  const mat=new THREE.ShaderMaterial({uniforms:uni,side:THREE.BackSide,
    depthWrite:false,fog:false,
    vertexShader:'varying vec3 vDir;void main(){vDir=position;'+
      'gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}',
    fragmentShader:[
    'varying vec3 vDir;uniform sampler2D tPaint;uniform float uTime;',
    'float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}',
    'void main(){',
    ' vec3 d=normalize(vDir);',
    ' float az=atan(d.x,-d.z),el=asin(clamp(d.y,-1.0,1.0));',
    ' vec2 uv=vec2(az/0.7854*0.5+0.5,el/0.6);',
    // slow painterly shimmer: the strokes breathe, nothing translates
    ' uv+=0.0012*vec2(sin(uTime*0.45+uv.y*22.0),cos(uTime*0.37+uv.x*17.0));',
    ' vec3 paint=pow(texture2D(tPaint,uv).rgb,vec3(2.2))*1.55;',
    ' float m=smoothstep(0.0,0.10,uv.x)*smoothstep(1.0,0.90,uv.x)*',
    '  smoothstep(1.0,0.80,uv.y)*smoothstep(-0.12,0.0,uv.y);',
    // outside the painted cone: deep indigo + twinkling stars
    ' vec3 base=mix(vec3(0.004,0.012,0.06),vec3(0.006,0.03,0.14),clamp(el*1.6,0.0,1.0));',
    ' vec2 sp=vec2(az,el)*70.0;vec2 cell=floor(sp);vec2 f=fract(sp)-0.5;',
    ' float hh=hash(cell);',
    ' float tw=0.5+0.5*sin(uTime*(1.4+hh*3.0)+hh*50.0);',
    ' base+=vec3(1.0,0.92,0.7)*smoothstep(0.2,0.0,length(f))*step(0.965,hh)*tw*1.4;',
    ' vec3 col=mix(base,paint,m);',
    ' gl_FragColor=vec4(col,1.0);}'].join('\n')});
  const sky=new THREE.Mesh(new THREE.SphereGeometry(300,48,32),mat);
  sky.renderOrder=-10;sky.frustumCulled=false;scene.add(sky);
  V.sky=sky;V.skyUni=uni;
  // star halo sprites that pulse (additive, soft round)
  const dot=softDot(128);V.dot=dot;
  V.starSprites=[];
  for(const s of SKY_STARS){
    const az=(s[0]*2-1)*0.7854,el=s[1]*SKY_EL;
    const d=new THREE.Vector3(Math.sin(az)*Math.cos(el),Math.sin(el),-Math.cos(az)*Math.cos(el)).multiplyScalar(280);
    const sp=new THREE.Sprite(new THREE.SpriteMaterial({map:dot,
      color:C(0xffe9a0,0.9),transparent:true,depthWrite:false,fog:false,
      blending:THREE.AdditiveBlending,toneMapped:false}));
    sp.scale.setScalar(15);sp.position.copy(d);sp.userData.ph=Math.random()*6;
    scene.add(sp);V.starSprites.push(sp);}
  return sky;}

// distant dark-blue ridge line + horizon haze (silhouette behind the temple)
function buildHills(R){
  const rr=rnd(77);
  const mk=(zd,amp,col,y0,seed)=>{
    const seg=140,w=520;
    const geo=new THREE.PlaneGeometry(w,60,seg,1);
    const p=geo.attributes.position;
    for(let i=0;i<=seg;i++){
      const x=-w/2+i*w/seg;
      const hgt=y0+amp*(0.55*Math.sin(x*0.012+seed)+0.30*Math.sin(x*0.031+seed*2.1)+
        0.15*Math.sin(x*0.083+seed*3.7));
      p.setY(i,hgt);p.setY(seg+1+i,-6);} // first row = ridge, second row = base
    geo.computeVertexNormals();
    const m=new THREE.Mesh(geo,new THREE.MeshBasicMaterial({color:col,fog:false}));
    m.position.set(0,0,zd);R.add(m);return m;};
  mk(-230,18,C(0x0a1c58),6,1.3);
  mk(-190,12,C(0x071544),2,4.1);
  mk(-150,7,C(0x050f33),-1,7.7);}
