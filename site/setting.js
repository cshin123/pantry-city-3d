// Pantry City: the world around the shelves. Shapes, planting and baked light come from Blender (env.py); this file places them and moves them.
import * as THREE from 'three';
const { sin, cos, PI, min, max, abs, floor, hypot, exp } = Math;
export const NOISE = `uniform sampler2D uN; float hh(vec2 p){return fract(sin(dot(p,vec2(12.98,78.23)))*43758.5);} float nn(vec2 p){vec2 i=floor(p),f=fract(p);return texture2D(uN,(i+f*f*(3.-2.*f)+.5)/256.).r;}`;
export const HAZE = `vec3 haze(vec3 c,float d){ return mix(c,vec3(.20,.080,.075),smoothstep(88.,215.,d)*.80); }`;
const bin = b => Uint8Array.from(atob(b), c => c.charCodeAt(0)).buffer;
export function addSetting({ scene, U, stat, Pool, mat, col, data, images, calm, shelfY, shelfZ, addMat, flat, rnd, renderer }) {
  const D = data._, R = rnd(29), upd = [];
  // ---------- land ----------
  const tex = im => { const t = new THREE.Texture(im); t.anisotropy = 8; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.needsUpdate = true; return t; };
  for (const [k, im, gain, near] of [['island', images.land, 2.6, 1], ['far', images.far, 1.55, 0]]) {
    const g = new THREE.BufferGeometry(), q = (b, s) => Float32Array.from(new Int16Array(bin(b)), v => v / 32767 * s);
    g.setAttribute('position', new THREE.BufferAttribute(q(D[k].p, D[k].s), 3)); g.setAttribute('uv', new THREE.BufferAttribute(q(D[k].uv, 1), 2)); g.setIndex(new THREE.BufferAttribute(new Uint16Array(bin(D[k].i)), 1));
    const m = new THREE.Mesh(g, new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { map: { value: tex(im) }, time: U.time, uN: U.noise }, vertexShader: 'varying vec2 v; varying vec3 w; varying float d; void main(){ v=uv; w=position; vec4 q=modelViewMatrix*vec4(position,1.); d=-q.z; gl_Position=projectionMatrix*q; }',
      fragmentShader: `varying vec2 v; varying vec3 w; varying float d; uniform sampler2D map; uniform float time; ${NOISE} ${HAZE}
        void main(){ vec3 c=texture2D(map,v).rgb; c=c*c*2.*${gain.toFixed(1)}; ${near ? 'float n=nn(w.xz*26.+w.y*9.)*.6+nn(w.xz*61.)*.4; c*=.74+.52*n; float wet=smoothstep(-2.05,-2.32,w.y+.03*sin(time*.8+w.x*2.)); c*=1.-.55*wet;' : 'c*=vec3(.72,.86,1.45)*(.7+.6*nn(w.xz*2.1));'}
          gl_FragColor=vec4(haze(c,d),1.); }` })); m.renderOrder = 6; scene.add(m);
  }
  // ---------- water: ripples, sunset, and the city's lights drawn out across it ----------
  const hubs = D.hubs.map(h => `s+=${(1.2 * h[2]).toFixed(2)}*exp(-pow((a-(${h[0].toFixed(3)}))/.11,2.));`).join('');
  const water = new THREE.Mesh(new THREE.CircleGeometry(240, 72).rotateX(-PI / 2), new THREE.ShaderMaterial({ uniforms: { time: U.time, uN: U.noise }, vertexShader: 'varying vec3 w; varying float d; void main(){ w=(modelMatrix*vec4(position,1.)).xyz; vec4 q=viewMatrix*vec4(w,1.); d=-q.z; gl_Position=projectionMatrix*q; }',
    fragmentShader: `varying vec3 w; varying float d; uniform float time; ${NOISE} ${HAZE}
      void main(){ vec3 e=normalize(cameraPosition-w); vec2 p=w.xz; float far=smoothstep(30.,120.,d);
        vec2 r=vec2(nn(p*1.3+time*.22)-nn(p*1.3+vec2(.35,0.)+time*.22),nn(p*vec2(1.1,2.2)-time*.17)-nn(p*vec2(1.1,2.2)+vec2(0.,.4)-time*.17))*.34+vec2(nn(p*4.6-time*.5)-.5,nn(p*vec2(3.,6.)+time*.42)-.5)*.10*(1.-far*.6); r*=1.-.62*far;
        vec3 n=normalize(vec3(r.x,1.,r.y)); float f=.05+.95*pow(1.-max(dot(n,e),0.),4.); vec3 o=reflect(-e,n); float y=o.y; float az=atan(o.x,-o.z);
        vec3 sky=mix(vec3(.95,.36,.13),vec3(.34,.12,.12),smoothstep(.0,.30,y)); sky=mix(sky,vec3(.05,.085,.14),smoothstep(.18,.62,y)); sky+=vec3(.9,.36,.08)*exp(-(az+.25)*(az+.25)*3.-y*y*9.);
        vec3 c=mix(vec3(.006,.035,.042),vec3(.012,.06,.062),nn(p*.12))+sky*f*mix(1.2,.62,far);
        float a=atan(p.x,-(p.y+10.)),q=length(p-vec2(0.,-10.)); float s=0.; ${hubs}
        float lane=a*105.+(nn(vec2(q*2.2,a*30.)-time*.5)-.5)*.9; float id=floor(lane), lf=abs(fract(lane)-.5)*2.; float on=step(.42,hh(vec2(id,3.))); vec3 lc=mix(vec3(1.7,.62,.20),vec3(1.3,1.0,.72),hh(vec2(id,9.))); if(hh(vec2(id,5.))>.93) lc=vec3(1.6,.18,.10);
        float br=(.35+.65*smoothstep(.25,.75,nn(vec2(id*3.1,q*.85-time*.6))))*smoothstep(1.,.25,lf)*smoothstep(20.,56.,q)*(.4+.6*nn(vec2(id,q*.2))); c+=lc*on*br*min(s,1.4)*.5*step(q,64.);
        float sp=pow(nn(p*7.+time*.6)*nn(p*9.3-time*.5),7.)*3.; c+=vec3(1.,.5,.22)*sp*(1.-far); gl_FragColor=vec4(haze(c,d),1.); }` })); water.position.set(0, -2.35, -10); water.renderOrder = 7; scene.add(water);
  // ---------- planting and buildings on the land ----------
  for (const k in D.inst) stat(k === 'lamp' ? 'lamp' : k, D.inst[k].map((a, i) => ({ at: a, seed: i * .37 % 1, c1: col('#f2e3c6') })));
  // ---------- skyline: windows are drawn in the shader so they stay crisp at any distance ----------
  const box = new THREE.BoxGeometry(1, 1, 1).translate(0, .5, 0), N = D.city.length, cm = new THREE.InstancedMesh(box, new THREE.ShaderMaterial({ uniforms: { time: U.time, uN: U.noise },
    vertexShader: 'attribute float tint; varying vec3 l,sz,nw; varying float t,d; void main(){ t=tint; l=position; sz=vec3(length(instanceMatrix[0].xyz),length(instanceMatrix[1].xyz),length(instanceMatrix[2].xyz)); nw=normalize(mat3(instanceMatrix)*(normal/sz)); vec4 q=modelViewMatrix*instanceMatrix*vec4(position,1.); d=-q.z; gl_Position=projectionMatrix*q; }',
    fragmentShader: `varying vec3 l,sz,nw; varying float t,d; uniform float time; ${NOISE} ${HAZE}
      void main(){ vec3 n=normalize(nw); bool roof=n.y>.5; float sun=max(0.,dot(n,normalize(vec3(-.55,.25,.75)))); vec3 wall=mix(vec3(.018,.032,.045),mix(vec3(.07,.035,.03),vec3(.035,.05,.06),fract(t*7.)),fract(t*13.)); vec3 c=wall*(.55+.35*l.y)+wall*vec3(2.6,1.05,.45)*sun; 
        if(t>1.5){ c=t>2.5?vec3(1.5,.75,.30):vec3(.5,.42,.36); if(t<2.5&&l.y>.93) c=vec3(3.,.35,.15)*(.35+.65*step(.5,fract(time*.5+sz.y))); }
        else if(!roof){ bool side=abs(l.x)>.499; vec2 p=vec2((side?l.z*sz.z:l.x*sz.x),l.y*sz.y); vec2 cs=mix(vec2(.13,.17),vec2(.10,.24),step(.6,fract(t*3.))); vec2 q=p/cs,id=floor(q),f=fract(q); float fw=max(fwidth(q.x),fwidth(q.y)); float win=step(.2,f.x)*step(f.x,.82)*step(.22,f.y)*step(f.y,.80); float lit=step(hh(id+floor(t*91.)+(side?17.:0.)),mix(.34,.62,fract(t*5.))); vec3 wc=mix(vec3(1.5,.62,.20),vec3(1.25,.98,.66),hh(id*1.7+t)); if(fract(t*17.)>.82) wc=vec3(.55,.95,1.1);
          vec3 full=wc*lit*win*1.35; vec3 avg=wc*.34*mix(.34,.62,fract(t*5.)); c+=mix(full,avg,smoothstep(.55,1.5,fw))*smoothstep(0.,.06,l.y); c+=vec3(.16,.22,.26)*sun*(1.-win)*.2; c+=vec3(1.1,.45,.13)*exp(-l.y*sz.y*2.2)*.5; }
        else c+=vec3(.05,.03,.02); gl_FragColor=vec4(haze(c,d+28.)*.92,1.); }` }), N);
  const tint = new Float32Array(N); D.city.forEach((a, i) => { cm.setMatrixAt(i, mat(...a.slice(0, 7))); tint[i] = a[7]; }); cm.geometry.setAttribute('tint', new THREE.InstancedBufferAttribute(tint, 1)); cm.frustumCulled = false; cm.renderOrder = 5; scene.add(cm);
  // ---------- a waterfall down the hillside ----------
  { const P = [], T = [], I = [], F = D.fall; let L = 0; F.forEach((p, i) => { if (i) L += hypot(p[0] - F[i - 1][0], p[1] - F[i - 1][1], p[2] - F[i - 1][2]); for (let j = 0; j < 5; j++) { const o = (j - 2) / 2; P.push(p[0] + o * (.30 + .05 * sin(i * .7)), p[1] - .10 * o * o + .02, p[2]); T.push(j / 4, L); if (i && j) { const a = i * 5 + j; I.push(a, a - 1, a - 5, a - 1, a - 6, a - 5); } } });
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(T, 2)); g.setIndex(I);
    scene.add(new THREE.Mesh(g, new THREE.ShaderMaterial({ transparent: true, side: THREE.DoubleSide, uniforms: { time: U.time, uN: U.noise }, vertexShader: 'varying vec2 v; void main(){v=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
      fragmentShader: `varying vec2 v; uniform float time; ${NOISE} void main(){ float e=1.-abs(v.x-.5)*2.; float s=nn(vec2(v.x*9.,v.y*2.2-time*3.2))*.6+nn(vec2(v.x*22.,v.y*6.-time*5.))*.4; float foam=smoothstep(.42,.80,s+(1.-e)*.25); vec3 c=mix(vec3(.05,.15,.17),vec3(.85,.72,.62),foam)+vec3(.9,.4,.15)*pow(foam,4.)*.4; gl_FragColor=vec4(c,smoothstep(0.,.3,e)*(.62+.38*foam)); }` }))); }
  // ---------- evening mist over the water ----------
  const fogM = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { time: U.time, uN: U.noise }, vertexShader: 'varying vec3 w; varying vec2 v; void main(){ v=uv; w=(modelMatrix*vec4(position,1.)).xyz; gl_Position=projectionMatrix*viewMatrix*vec4(w,1.); }',
    fragmentShader: `varying vec3 w; varying vec2 v; uniform float time; ${NOISE} void main(){ float n=nn(vec2(w.x*.07+time*.05,w.y*.35))*.6+nn(vec2(w.x*.19-time*.07,w.y*.8+3.))*.4; float a=smoothstep(0.,.3,v.y)*smoothstep(1.,.35,v.y)*smoothstep(0.,.12,v.x)*smoothstep(1.,.88,v.x)*smoothstep(.35,.8,n); gl_FragColor=vec4(vec3(.62,.27,.17),a*.42); }` });
  for (const [a, r, h] of [[-1.05, 58, 6], [-.35, 57, 6], [.35, 58, 6], [1.05, 57, 6]]) { const m = new THREE.Mesh(new THREE.PlaneGeometry(52, h), fogM); m.position.set(r * sin(a), h * .5 - 3, -10 - r * cos(a)); m.rotation.y = -a; m.renderOrder = 1; scene.add(m); }
  // ---------- small lights: bridge traffic, fireflies ----------
  const pts = [], [bx, bz, cx, cz] = D.bridge, nx = -(cz - bz), nz = cx - bx, nl = hypot(nx, nz); for (let i = 0; i < 34; i++) pts.push([i % 2 ? 0 : 1, R(), .055 + R() * .03, i % 2]); for (let i = 0; i < 70; i++) { const s = R() < .5 ? -1 : 1; pts.push([2, s * (6 + R() * 3.4), -19 + R() * 22, R()]); }
  const pg = new THREE.BufferGeometry(); pg.setAttribute('position', new THREE.Float32BufferAttribute(pts.flatMap(p => p.slice(0, 3)), 3)); pg.setAttribute('q', new THREE.Float32BufferAttribute(pts.map(p => p[3]), 1));
  const pm = new THREE.Points(pg, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { time: U.time, uN: U.noise, h: { value: 900 } }, vertexShader: `attribute float q; uniform float time,h; varying vec4 c; void main(){ vec3 p; float s; if(position.x<1.5&&position.x>-1.5&&position.z<1.&&position.y<=1.&&position.y>=0.){ float u=fract(position.y+time*position.z*.5); bool back=position.x<.5; if(back) u=1.-u; p=mix(vec3(${bx},-.92,${bz}),vec3(${cx},-.92,${cz}),u)+vec3(${(nx / nl).toFixed(3)},0.,${(nz / nl).toFixed(3)})*(back?.22:-.22); s=.34; c=vec4(back?vec3(2.2,1.7,1.1):vec3(2.2,.22,.10),1.); }
      else { p=vec3(position.y+sin(time*.5+q*40.)*.5,0.,position.z+cos(time*.4+q*70.)*.5); p.y=max(-2.0,-1.6-(position.z)*.5)+.5*sin(time*.6+q*30.)+.35-max(0.,abs(p.x)-6.)*1.1; s=.12; c=vec4(vec3(1.5,1.9,.35)*pow(.5+.5*sin(time*(1.+q)+q*50.),3.)*1.6,1.); } vec4 m=modelViewMatrix*vec4(p,1.); gl_Position=projectionMatrix*m; gl_PointSize=max(1.6,s*h*1.87/-m.z); }`,
    fragmentShader: 'varying vec4 c; void main(){ float r=length(gl_PointCoord-.5); gl_FragColor=vec4(c.rgb*smoothstep(.5,.05,r),1.); }' })); pm.frustumCulled = false; scene.add(pm);
  // ---------- street life on the shelves ----------
  const Y = shelfY, Z = shelfZ, tone = ['#d9482f', '#2f7f86', '#e7a13a', '#7d9c58', '#24485a', '#c9ab58'].map(col), C = { fence: [], lights: [], ivy: [], bracket: [], planter: [], bench: [], hydrant: [], cafe: [], cart: [] };
  for (let s = 0; s < 6; s++) {
    const y = Y(s) + .003, z = Z(s); for (let i = 0; i < 10; i++) C.fence.push({ at: [-4.5 + i, y, z + 1.795] });
    const o = s % 2 ? .5 : -.1; for (let i = 0; i < 4; i++) C.lights.push({ at: [-3.3 + i * 2.2 + o, y + .44, z + .85] });
    for (const x of [-5.42, 5.42]) C.bracket.push({ at: [x, y - .02, z + 1.96, 1.25] });
    C.ivy.push({ at: [s % 2 ? -4.4 : 4.3, y + .0, z + 1.93, 1, .9, 1] }, { at: [s % 2 ? 4.7 : -4.75, y, z + 1.93, .7, .7, 1] });
    for (let i = 0; i < 5; i++) { const x = -4.05 + i * 2.05 + R() * .35; if (s === 0 && x > 2.2) continue; C.planter.push({ at: [x, y, z + 1.72, 1, 1, .8], c1: tone[floor(R() * 6)] }); }
    for (let i = 0; i < 2; i++) C.hydrant.push({ at: [-3.4 + i * 5.3 + R(), y, z + .82, 1.1] });
    for (let i = 0; i < 3; i++) C.bench.push({ at: [-2.9 + i * 2.6 + R() * .5, y, z + .80, 1, 1, 1, PI] });
  }
  for (const [s, x] of [[0, -4.35], [1, -4.62], [1, 4.62], [2, -4.62], [3, 4.6], [3, -4.62], [4, -4.62], [4, 4.62]]) for (const dz of [-.3, .22, .68]) if (dz > 0 || s) C.cafe.push({ at: [x + (dz > 0 ? .05 : -.05), Y(s) + .003, Z(s) + dz, .92, .92, .92, R() * 6], c1: tone[(s * 2 + (x > 0)) % 6] });
  for (const x of [-4.4, -1.4, .1, .75, 1.6, 2.3]) C.cafe.push({ at: [x, Y(5) + .003, Z(5) + (.62 + (abs(x) % .3)), 1, 1, 1, x], c1: tone[floor(abs(x) * 2) % 6] });
  C.cart.push({ at: [-2.0, Y(5) + .003, Z(5) + 1.0 - .22, 1], c1: tone[0] }, { at: [2.3, Y(0) + .003, Z(0) + .78, 1], c1: tone[2] }, { at: [1.1, Y(3) + .003, Z(3) + .80, .9], c1: tone[1] });
  for (const k in C) stat(k, C[k].map(o => ({ c1: col('#f2e3c6'), ...o })));
  const crowd = ['walkA', 'walkB', 'walkC', 'walkD'].map(k => new Pool(k, 40, false)), folk = []; for (let s = 0; s < 6; s++) for (let i = 0; i < 13; i++) folk.push({ s, x: R() * 9.6, v: (R() < .5 ? -1 : 1) * (.10 + R() * .10), z: R() < .55 ? .72 + R() * .14 : 1.665 + R() * .07, k: i % 4, p: R() * 6 });
  const boats = new Pool('boat', 9, false), fleet = [[-13, 3, .09, 0, 2.2], [14, -4, -.07, 1, 2.0], [-15, -16, .06, 2, 2.4], [13.5, -21, .05, 3, 2.3], [2, -47, .10, 4, 2.6], [-9, -44, -.08, 5, 2.4], [12, -50, .07, 6, 2.6], [26, -34, -.06, 7, 2.8], [-27, -30, .06, 8, 2.8]];
  const air = new Pool('balloon', 5, false), sky = [[-10.5, 13.2, -34, 1.7, 0], [15, 11, -46, 1.7, 2], [-25, 12, -30, 1.8, 4], [27, 14, -28, 1.8, 1], [6.8, 17.0, -52, 1.5, 3]];
  return t => {
    if (calm) t = 3; for (const p of crowd) p.reset();
    for (const f of folk) { const x = (((f.x + f.v * t) % 9.6) + 9.6) % 9.6 - 4.8, e = min(1, (4.8 - abs(x)) * 4), st = t * 9 + f.p; crowd[f.k].add(mat(x, Y(f.s) + .004 + abs(sin(st)) * .010, Z(f.s) + f.z, e, e, e, (f.v > 0 ? 0 : PI) + sin(st) * .10)); } for (const p of crowd) p.commit();
    boats.reset(); for (const [x, z, v, p, k] of fleet) { const a = t * v * .6 + p, r = 2.2; boats.add(mat(x + r * cos(a), -2.38 + .03 * sin(t * 1.1 + p), z + r * sin(a), k * .8, k * .8, k * .8, -a + (v > 0 ? -PI / 2 : PI / 2), .05 * sin(t * .9 + p), .03 * sin(t * .7 + p))); } boats.commit();
    air.reset(); for (const [x, y, z, k, p] of sky) air.add(mat(x + sin(t * .05 + p) * 1.6, y + sin(t * .16 + p) * .5, z, k, k, k, t * .06 + p)); air.commit();
  };
}
