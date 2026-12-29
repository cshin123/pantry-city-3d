// Pantry City: the 3D scene. It knows nothing about storage; the page hands it items and gets taps back.
import * as THREE from 'three';
import { addSetting, HAZE, NOISE } from './setting.js';
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js';

const { sin, cos, PI, min, max, abs, floor, hypot, exp } = Math;
const STEP = 2.1, DEPTH = 3.7, STREET = 1.27, LANE = 5.04;
const lerp = (a, b, t) => a + (b - a) * t, clamp = (x, a = 0, b = 1) => min(b, max(a, x));
const smooth = t => t * t * (3 - 2 * t), back = t => 1 + 2.4 * (t - 1) ** 3 + 1.4 * (t - 1) ** 2;
const rnd = seed => { let s = seed * 9301 + 49297; return () => (s = (s * 9301 + 49297) % 233280) / 233280; };
const hash = str => { let h = 7; for (const c of String(str)) h = (h * 31 + c.charCodeAt(0)) >>> 0; return h % 997 / 997; };

// How each package behaves as a building: footprint, height, label proportions, where its contents start and stop.
export const SHAPES = {
  can:      { w: 1.12, h: .66, label: 4,   stack: true, title: 'Can' },
  tin:      { w: 1.3,  h: .33, label: 5.4, stack: true, title: 'Flat tin' },
  box:      { w: 1.2,  h: 1.9, label: 1,   fill: [.06, 1.64], title: 'Box' },
  slim:     { w: .95,  h: 2.3, label: 1,   fill: [.06, 2.1], title: 'Pasta box' },
  carton:   { w: 1.0,  h: 1.75, label: 1,  fill: [.06, 1.2], title: 'Carton' },
  sack:     { w: 1.28, h: 1.4, label: 1.07, fill: [.1, 1.08], title: 'Bag' },
  jar:      { w: 1.22, h: 1.35, label: 3.3, fill: [.085, 1.06], title: 'Jar' },
  canister: { w: 1.38, h: 1.8, label: 3,   fill: [.085, 1.46], title: 'Canister' },
  bottle:   { w: 1.05, h: 2.4, label: 2.1, fill: [.085, 1.78], title: 'Bottle' },
  shaker:   { w: .74,  h: 1.0, label: 2.2, fill: [.06, .67], title: 'Shaker' },
  tub:      { w: 1.2,  h: 1.12, label: 3.6, fill: [.1, .86], title: 'Tub' },
  bear:     { w: 1.1,  h: 1.5, label: 1.25, fill: [.13, 1.3], title: 'Squeeze bear' },
};
const ROOM = [[-4.85, 1.95], [-4.85, 4.85], [-4.85, 4.85], [-4.85, 3.45], [-4.85, 4.85]]; // x range for buildings, per shelf
const BIG = [1.45, 1.12, 1.16, 1.0, 1.0];

export function createCity(canvas, models, { setting, images, calm = false, districts, onPick = () => {}, onLandmark = () => {}, onShelf = () => {}, onSound = () => {}, onFrame = () => {}, onCarry = () => {}, onScale = () => {}, scale: startScale = 1 }) {
  models = { ...models, ...setting };
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.2;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap; renderer.shadowMap.autoUpdate = false;
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(30, 1, 1, 420);
  // one small noise picture stands in for all the noise maths, which is what costs a phone the most
  const nd = new Uint8Array(256 * 256 * 4); for (let i = 0; i < 65536; i++) { nd[i * 4] = nd[i * 4 + 1] = nd[i * 4 + 2] = Math.floor((Math.sin(i * 12.9898 + (i >> 8) * 78.233) * 43758.5453 % 1 + 1) % 1 * 256); nd[i * 4 + 3] = 255; }
  const noiseT = new THREE.DataTexture(nd, 256, 256); noiseT.wrapS = noiseT.wrapT = THREE.RepeatWrapping; noiseT.magFilter = THREE.LinearFilter; noiseT.minFilter = THREE.LinearMipmapLinearFilter; noiseT.generateMipmaps = true; noiseT.needsUpdate = true;
  const U = { noise: { value: noiseT }, time: { value: 0 }, atlas: { value: null }, grid: { value: new THREE.Vector2(8, 8) } };

  // ---------- sky ----------
  const skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, uniforms: { time: U.time, uN: U.noise },
    vertexShader: 'varying vec3 d; void main(){ d=position; gl_Position=(projectionMatrix*modelViewMatrix*vec4(position,1.)).xyww; }',
    fragmentShader: `varying vec3 d; uniform float time; ${NOISE}
      float h(vec2 p){return fract(sin(dot(p,vec2(41.3,289.1)))*43758.5);} 
      float n(vec2 p){return nn(p);}
      void main(){ vec3 v=normalize(d); float y=v.y+.10; float a=atan(v.x,-v.z);
        vec3 c=mix(vec3(.46,.145,.06),vec3(.29,.08,.09),smoothstep(-.02,.13,y));
        c=mix(c,vec3(.055,.085,.14),smoothstep(.08,.27,y)); c=mix(c,vec3(.008,.032,.052),smoothstep(.22,.6,y));
        c=mix(c,vec3(.22,.085,.07),smoothstep(.0,-.16,y)); c=mix(c,vec3(.012,.042,.05),smoothstep(-.10,-.36,y));
        float g=exp(-(a+.25)*(a+.25)*3.-pow((y-.01)*6.5,2.)); c+=vec3(.75,.30,.07)*g;
        float cl=n(vec2(a*5.+time*.006,y*34.))*.6+n(vec2(a*13.+time*.01,y*80.))*.4;
        c=mix(c,c*1.25+vec3(.20,.07,.03),smoothstep(.52,.85,cl)*smoothstep(.0,.08,y)*(1.-smoothstep(.2,.36,y)));
        vec2 s=vec2(a*60.,v.y*60.); float st=step(.992,h(floor(s)))*smoothstep(.45,.0,length(fract(s)-.5)); c+=st*smoothstep(.2,.4,y)*.8;
        gl_FragColor=vec4(c,1.); }` });
  const sky = new THREE.Mesh(new THREE.SphereGeometry(110, 48, 32), skyMat); sky.renderOrder = 9; sky.frustumCulled = false; scene.add(sky);
  {
    const pm = new THREE.PMREMGenerator(renderer), es = new THREE.Scene(); es.add(new THREE.Mesh(sky.geometry, skyMat));
    const lampMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(5, 3.4, 2) });
    for (const x of [-34, 0, 34]) { const p = new THREE.Mesh(new THREE.BoxGeometry(9, 26, 1), lampMat); p.position.set(x, 26, 48); es.add(p); }
    scene.environment = pm.fromScene(es, .03, 1, 200).texture; scene.environmentIntensity = .8;
  }
  const sun = new THREE.DirectionalLight(0xff9a5c, 1.75); sun.position.set(-17, 25, 18); sun.target.position.set(0, 4, -9); sun.castShadow = true;
  Object.assign(sun.shadow.camera, { left: -13, right: 13, top: 17, bottom: -17, near: 2, far: 70 }); sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -.0006; sun.shadow.normalBias = .03;
  scene.add(sun, sun.target, new THREE.HemisphereLight(0x6fa6bd, 0x6b3a2a, .62));

  // ---------- one material for everything modelled ----------
  const HEAD = `attribute vec3 aCol; attribute vec2 aKA; attribute vec3 iC1; attribute vec3 iC2; attribute vec4 iP; attribute vec2 iCell; uniform vec2 uFill;
    flat varying float vK; varying float vAO; varying vec3 vCol; flat varying vec3 vC1; flat varying vec3 vC2; flat varying vec4 vP; flat varying vec2 vCell; varying vec2 vL; varying vec3 vLoc; flat varying float vLev;\n`;
  function material(fill, glass, plain) {
    const m = plain ? new THREE.MeshLambertMaterial() : new THREE.MeshStandardMaterial({ roughness: .62, metalness: 0 });
    if (glass) Object.assign(m, { transparent: true, depthWrite: false, roughness: .08, opacity: .2 });
    m.onBeforeCompile = s => {
      Object.assign(s.uniforms, { uN: U.noise, uTime: U.time, uAtlas: U.atlas, uGrid: U.grid, uFill: { value: new THREE.Vector2(...(fill || [0, 99])) } });
      s.vertexShader = HEAD + s.vertexShader
        .replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
          vK=aKA.x; vAO=aKA.y; vCol=aCol; vC1=iC1; vC2=iC2; vP=iP; vCell=iCell; vL=uv; vLoc=position; vLev=mix(uFill.x,uFill.y,iP.x);
          bool cut=aKA.x>7.5&&aKA.x<8.5&&position.y>vLev; if(cut) objectNormal=vec3(0.,1.,0.);`)
        .replace('#include <begin_vertex>', '#include <begin_vertex>\n if(cut){ transformed.y=vLev; vLoc.y=vLev; }');
      s.fragmentShader = HAZE + `uniform float uTime; uniform sampler2D uAtlas; uniform vec2 uGrid;
        flat varying float vK; varying float vAO; varying vec3 vCol; flat varying vec3 vC1; flat varying vec3 vC2; flat varying vec4 vP; flat varying vec2 vCell; varying vec2 vL; varying vec3 vLoc; flat varying float vLev;
        ${NOISE}
        bool is(float k){return abs(vK-k)<.5;}\n` + s.fragmentShader
        .replace('#include <color_fragment>', `
          vec3 base=vCol*vCol, glow=vec3(0.); float rough=.62, metal=0.; float pulse=.5+.5*sin(uTime*3.2+vP.w*6.); float dim=vP.z;
          vec3 warn=vP.y>1.5?vec3(1.,.10,.05):vec3(1.,.42,.04);
          if(is(0.)) base=vC1; else if(is(5.)) base=vC2;
          else if(is(1.)){ vec2 q=vec2(fract(vL.x*4.),clamp(vL.y*4.,.01,.99)); vec2 g=vec2(1./uGrid.x,1./uGrid.y);
            base=textureGrad(uAtlas,(vCell+vec2(q.x,q.y))*g,dFdx(vL*4.)*g*.6,dFdy(vL*4.)*g*.6).rgb; glow=base*.26; rough=.5; }
          else if(is(2.)){ float lit=step(vLoc.y,vLev)*step(.10,vCol.r); vec3 w=mix(vec3(1.,.47,.14),vec3(1.,.70,.36),vCol.g);
            if(vP.y>.5) w=mix(w,warn,.45+.4*pulse);
            base=mix(vec3(.018,.05,.065),vec3(.3,.2,.1),lit); glow=w*lit*(.95+1.15*vCol.b); rough=.18; }
          else if(is(4.)){ rough=.3; metal=.9; }
          else if(is(7.)){ float on=vP.y>.5?pow(pulse,2.):.10; glow=(vP.y>.5?warn:vCol)*(.12+on*7.); }
          else if(is(8.)){ base=vC1; float band=smoothstep(.38,.5,abs(fract(vLoc.y*7.)-.5)); float under=smoothstep(.25,0.,vLev-vLoc.y);
            glow=vC1*(.20+.34*band+.40*under)*(vP.y>.5?mix(vec3(1.),warn*1.6,.6*pulse):vec3(1.)); rough=.35; }
          else if(is(9.)){ vec2 q=vec2(vLoc.x*.9,vLoc.z*9.+vLoc.y*7.); float r=nn(q)*.6+nn(q*vec2(2.,3.7))*.4; base*=.62+.72*r; rough=.42+.25*r; }
          else if(is(11.)){ vec2 q=vLoc.xz*31.+vLoc.y*23.; float r=smoothstep(.30,.68,nn(q*2.)*.62+nn(q*4.6)*.38); base=vCol*vCol*(.40+1.05*r); glow=base*vec3(.40,.26,.08)*r*r; rough=.9; }
          else if(is(10.)){ base=vCol*.5; glow=vCol*vCol*2.3; }
          base*=mix(.30,1.,vAO); base*=mix(1.,.24,dim); glow*=mix(1.,.10,dim);
          diffuseColor.rgb=base;`)
        .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=rough;')
        .replace('#include <metalnessmap_fragment>', 'float metalnessFactor=metal;')
        .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance=glow;')
        .replace('#include <opaque_fragment>', (glass ? 'float fr=pow(1.-abs(dot(normal,normalize(vViewPosition))),2.2); diffuseColor.a=.05+.55*fr; outgoingLight=outgoingLight*(.35+fr)+vec3(.55,.75,.75)*fr*.35; outgoingLight*=mix(1.,.3,vP.z);' : '') + (plain ? '\n outgoingLight+=diffuseColor.rgb*(vec3(.30,.235,.21)+vec3(.02,.05,.10)*vAO);' : '') + '\n outgoingLight=haze(outgoingLight,length(vViewPosition));\n#include <opaque_fragment>');
    };
    m.customProgramCacheKey = () => plain ? 'plain' : glass ? 'glass' : 'solid';
    return m;
  }
  const bytes = b => Uint8Array.from(atob(b), c => c.charCodeAt(0)).buffer, decoded = {};
  function geometry(name) {
    if (decoded[name]) return decoded[name];
    const m = models[name], buf = bytes(m.v), dv = new DataView(buf), n = m.n;
    const P = new Float32Array(n * 3), N = new Int8Array(n * 4), K = new Float32Array(n * 2), C = new Uint8Array(n * 4), T = new Float32Array(n * 2);
    for (let i = 0; i < n; i++) { const o = i * 18;
      for (let j = 0; j < 3; j++) { P[i * 3 + j] = dv.getInt16(o + j * 2, true) / 32767 * m.ext; N[i * 4 + j] = dv.getInt8(o + 6 + j); C[i * 4 + j] = dv.getUint8(o + 11 + j); }
      K[i * 2] = dv.getUint8(o + 9); K[i * 2 + 1] = dv.getUint8(o + 10) / 255; T[i * 2] = dv.getInt16(o + 14, true) / 32767; T[i * 2 + 1] = dv.getInt16(o + 16, true) / 32767; }
    return decoded[name] = { P: new THREE.BufferAttribute(P, 3), N: new THREE.BufferAttribute(N, 4, true), K: new THREE.BufferAttribute(K, 2), C: new THREE.BufferAttribute(C, 4, true), T: new THREE.BufferAttribute(T, 2),
      I: new THREE.BufferAttribute(new Uint16Array(bytes(m.i)), 1), G: m.g ? new THREE.BufferAttribute(new Uint16Array(bytes(m.g)), 1) : null };
  }
  const WHITE = new THREE.Color(1, 1, 1);
  class Pool {
    constructor(name, cap, shadow = true) {
      const d = geometry(name), inst = (n) => new THREE.InstancedBufferAttribute(new Float32Array(cap * n), n).setUsage(THREE.DynamicDrawUsage);
      this.a = { iC1: inst(3), iC2: inst(3), iP: inst(4), iCell: inst(2) }; this.name = name; this.cap = cap; this.n = 0; this.meshes = [];
      for (const [idx, glass] of [[d.I, false], [d.G, true]]) {
        if (!idx) continue;
        const g = new THREE.BufferGeometry(); g.setIndex(idx);
        g.setAttribute('position', d.P); g.setAttribute('normal', d.N); g.setAttribute('uv', d.T); g.setAttribute('aCol', d.C); g.setAttribute('aKA', d.K);
        for (const k in this.a) g.setAttribute(k, this.a[k]);
        const m = new THREE.InstancedMesh(g, material(SHAPES[name]?.fill, glass, !glass && /^(car|truck|produce|player|walk.|boat|plate|crane|lot)$/.test(name)), cap); m.frustumCulled = false; m.count = 0;
        if (this.meshes[0]) m.instanceMatrix = this.meshes[0].instanceMatrix; else m.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
        m.castShadow = shadow && !glass; m.receiveShadow = !glass; m.renderOrder = glass ? 3 : 0; scene.add(m); this.meshes.push(m);
      }
    }
    reset() { this.n = 0; return this; }
    add(mat, c1 = WHITE, c2 = WHITE, level = 1, alert = 0, dim = 0, seed = 0, cell = null) {
      if (this.n >= this.cap) return; const i = this.n++;
      this.meshes[0].instanceMatrix.array.set(mat.elements, i * 16); c1.toArray(this.a.iC1.array, i * 3); c2.toArray(this.a.iC2.array, i * 3);
      this.a.iP.array.set([level, alert, dim, seed], i * 4); if (cell) this.a.iCell.array.set(cell, i * 2);
    }
    commit() { const n = this.n; for (const m of this.meshes) { m.count = n; m.visible = n > 0; } if (!n) return; for (const a of [this.meshes[0].instanceMatrix, ...Object.values(this.a)]) { a.clearUpdateRanges(); a.addUpdateRange(0, n * a.itemSize); a.needsUpdate = true; } }
  }
  const M4 = new THREE.Matrix4(), Q = new THREE.Quaternion(), V = new THREE.Vector3(), S3 = new THREE.Vector3(), E3 = new THREE.Euler();
  const mat = (x, y, z, sx = 1, sy = sx, sz = sx, ry = 0, rx = 0, rz = 0) => M4.compose(V.set(x, y, z), Q.setFromEuler(E3.set(rx, ry, rz)), S3.set(sx, sy, sz));
  const col = h => new THREE.Color(h);
  const shelfY = s => s * STEP, shelfZ = s => -s * DEPTH;

  // ---------- shelves, streets, signs ----------
  // Things that never move are welded into a few meshes by place, so a phone draws a street in one go and skips the streets it can't see.
  const statics = [], bins = new Map(), CAST = new Set(['shelf', 'tree', 'skyline', 'foodhall', 'wheelstand', 'peachtower', 'court']);
  const place = (n, [x, y, z]) => n === 'farpine' ? 'far' + floor((Math.atan2(x, -z - 10) + 2) / .55) : n === 'bridge' ? 'far9' : abs(x) < 5.6 && z < 2 && z > -20.6 ? 'street' + Math.round(clamp(-z / DEPTH, 0, 5)) : 'isle' + (x > 0 ? 1 : 0) + clamp(floor(-z / 9), 0, 3);
  const RICH = new Set(['skyline', 'foodhall', 'wheelstand', 'peachtower', 'court']);
  function stat(name, list) { for (const l of list) { const w = RICH.has(name) ? name : place(name, l.at) + (CAST.has(name) ? 's' : ''); if (!bins.has(w)) bins.set(w, []); bins.get(w).push([name, l]); } }
  function weld() {
    const v = new THREE.Vector3(), q = new THREE.Vector3();
    for (const [where, list] of bins) {
      let nv = 0, ni = 0; for (const [n] of list) { const d = geometry(n); nv += d.P.count; ni += d.I.count; }
      const P = new Float32Array(nv * 3), N = new Int8Array(nv * 4), T = new Float32Array(nv * 2), K = new Float32Array(nv * 2), C = new Uint8Array(nv * 4), A1 = new Uint8Array(nv * 4), A2 = new Uint8Array(nv * 4), IP = new Uint8Array(nv * 4), I = nv < 65536 ? new Uint16Array(ni) : new Uint32Array(ni); let o = 0, k = 0;
      for (const [n, l] of list) { const d = geometry(n), m = mat(...l.at).clone(), e = m.elements, sx = e[0] ** 2 + e[1] ** 2 + e[2] ** 2, sy = e[4] ** 2 + e[5] ** 2 + e[6] ** 2, sz = e[8] ** 2 + e[9] ** 2 + e[10] ** 2, c1 = (l.c1 || WHITE).toArray().map(c => c * 255), c2 = (l.c2 || WHITE).toArray().map(c => c * 255), pa = d.P.array, na = d.N.array;
        T.set(d.T.array, o * 2); K.set(d.K.array, o * 2); C.set(d.C.array, o * 4);
        for (let i = 0; i < d.P.count; i++) { const w = o + i; v.set(pa[i * 3], pa[i * 3 + 1], pa[i * 3 + 2]).applyMatrix4(m); P[w * 3] = v.x; P[w * 3 + 1] = v.y; P[w * 3 + 2] = v.z; const a = na[i * 4] / sx, b = na[i * 4 + 1] / sy, c = na[i * 4 + 2] / sz; q.set(e[0] * a + e[4] * b + e[8] * c, e[1] * a + e[5] * b + e[9] * c, e[2] * a + e[6] * b + e[10] * c).normalize(); N[w * 4] = q.x * 127; N[w * 4 + 1] = q.y * 127; N[w * 4 + 2] = q.z * 127;
          for (let j = 0; j < 3; j++) { A1[w * 4 + j] = c1[j]; A2[w * 4 + j] = c2[j]; } IP[w * 4] = 255; IP[w * 4 + 3] = (l.seed ?? 0) * 255; }
        const ia = d.I.array; for (let i = 0; i < ia.length; i++) I[k++] = ia[i] + o; o += d.P.count; }
      const g = new THREE.BufferGeometry(), at = (n, a, c, z) => g.setAttribute(n, new THREE.BufferAttribute(a, c, z)); g.setIndex(new THREE.BufferAttribute(I, 1)); at('position', P, 3); at('normal', N, 4, true); at('uv', T, 2); at('aKA', K, 2); at('aCol', C, 4, true); at('iC1', A1, 4, true); at('iC2', A2, 4, true); at('iP', IP, 4, true);
      const rich = RICH.has(where), m = new THREE.Mesh(g, rich ? RICHM : PLAINM); m.name = where; m.castShadow = rich || where.endsWith('s'); m.receiveShadow = rich || where.startsWith('street'); m.renderOrder = where.startsWith('far') ? 4 : where.startsWith('isle') ? 3 : where.endsWith('s') || rich ? 1 : 2; g.computeBoundingSphere(); m.matrixAutoUpdate = false; scene.add(m); statics.push(m);
    } bins.clear();
  }
  const PLAINM = material(null, false, true), RICHM = material(null, false);
  stat('shelf', [0, 1, 2, 3, 4, 5].map(s => ({ at: [0, shelfY(s), shelfZ(s), 1, 1.12, 1] })));
  const paint = document.createElement('canvas'); paint.width = 2048; paint.height = 715;
  {
    const g = paint.getContext('2d'), k = 2048 / 10.6, z = v => (v + DEPTH / 2) * k, r = rnd(3);
    g.fillStyle = '#7f7468'; g.fillRect(0, 0, 2048, 715);
    for (let y = 0; y < 715; y += 29) for (let x = (y / 29 % 2) * 22; x < 2048; x += 44) { const t = 108 + r() * 26; g.fillStyle = `rgb(${t + 8},${t - 4},${t - 18})`; g.fillRect(x, y, 42.5, 27.5); }
    g.fillStyle = '#54614c'; for (const x of [0, 512, 1024, 1536]) { g.beginPath(); g.roundRect(x + 30, z(-.42), 440, 46, 20); g.fill(); }
    const lane = (x, y, w, h) => { g.fillStyle = '#b9ab97'; g.fillRect(x - 7, y - 7, w + 14, h + 14); g.fillStyle = '#2b3437'; g.fillRect(x, y, w, h); };
    lane(0, z(.9), 2048, .74 * k); lane(0, 0, .5 * k, 715); lane(2048 - .5 * k, 0, .5 * k, 715); g.fillStyle = '#2b3437'; g.fillRect(0, z(.9), 2048, .74 * k);
    for (let i = 0; i < 5000; i++) { g.fillStyle = `rgba(${r() > .5 ? '255,240,220' : '0,0,0'},.05)`; g.fillRect(r() * 2048, z(.9) + r() * .74 * k, 3, 2); }
    g.fillStyle = '#e9c25a'; for (let x = 120; x < 1930; x += 58) g.fillRect(x, z(STREET) - 2.5, 32, 5);
    g.fillStyle = '#e8dfcf'; for (const x of [520, 1024, 1528]) for (let i = 0; i < 8; i++) g.fillRect(x - 42, z(.93) + i * 17, 84, 8);
  }
  const paintT = new THREE.CanvasTexture(paint); paintT.colorSpace = THREE.SRGBColorSpace; paintT.anisotropy = 8;
  const streetM = new THREE.MeshStandardMaterial({ map: paintT, roughness: .5, metalness: .05 }), streetG = new THREE.PlaneGeometry(10.56, 3.66).rotateX(-PI / 2);
  // back wall of each shelf, washed by a hidden strip light
  const wallM = new THREE.ShaderMaterial({ vertexShader: 'varying vec2 v; void main(){v=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    uniforms: { uN: U.noise }, fragmentShader: `varying vec2 v; ${NOISE} float n(vec2 p){return nn(p);}
      void main(){ float pl=fract(v.x*14.); float g=n(vec2(v.x*160.,v.y*3.)); vec3 c=vec3(.16,.065,.03)*(.7+.6*g)*smoothstep(0.,.05,pl)*smoothstep(1.,.95,pl); float l=pow(v.y,3.); gl_FragColor=vec4(c*(.35+3.4*l)+vec3(.9,.36,.10)*pow(v.y,14.)*1.2,1.); }` });
  for (let s = 0; s < 6; s++) {
    const st = new THREE.Mesh(streetG, streetM); st.position.set(0, shelfY(s) + .003, shelfZ(s)); st.receiveShadow = true; scene.add(st);
    const wall = new THREE.Mesh(new THREE.PlaneGeometry(10.6, STEP - .2), wallM); wall.position.set(0, shelfY(s) - .28 - (STEP - .3) / 2, shelfZ(s) + DEPTH / 2 - .1); scene.add(wall);
  }
  const signs = [], signC = document.createElement('canvas'); signC.width = 1024; signC.height = 6 * 100; const signT = new THREE.CanvasTexture(signC); signT.colorSpace = THREE.SRGBColorSpace; signT.anisotropy = 8;
  const names = [...districts, { name: 'Midtown', kind: 'Food Hall' }], signX = [-3.35, 3.2, -3.2, 3.2, -3.2, 3.2];
  function drawSigns() {
    const g = signC.getContext('2d'); g.textBaseline = 'middle'; g.textAlign = 'center';
    names.forEach((d, i) => { g.fillStyle = '#fbeed8'; g.fillRect(0, i * 100, 1024, 100); g.fillStyle = '#16363a'; g.font = '800 78px "Gabarito", sans-serif'; const w = g.measureText(d.name).width; g.save(); g.translate(512, i * 100 + 53); if (w > 960) g.scale(960 / w, 1); g.fillText(d.name, 0, 0); g.restore(); }); signT.needsUpdate = true;
  }
  const plates = new Pool('plate', 6);
  function placeSigns() { plates.reset(); names.forEach((_, s) => { plates.add(mat(signX[s], shelfY(s) + .30, shelfZ(s) + 1.80, 1.02, 1.12, 1)); if (signs[s]) signs[s].position.x = signX[s]; }); plates.commit(); }
  names.forEach((_, s) => { const g = new THREE.PlaneGeometry(2.72, .25), uv = g.attributes.uv; for (let i = 0; i < 4; i++) uv.setY(i, 1 - (s + 1 - uv.getY(i)) / 6);
    const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ map: signT, color: new THREE.Color(1.02, .98, .92) })); m.scale.set(1.02, 1.12, 1); m.position.set(signX[s], shelfY(s) + .30, shelfZ(s) + 1.824); scene.add(m); signs.push(m); }); placeSigns();

  // ---------- scenery ----------
  const R = rnd(11), trees = [], lamps = [];
  for (let s = 0; s < 6; s++) {
    for (const x of [-4.4, -2.2, 0, 2.2, 4.4]) lamps.push({ at: [x + (s % 2 ? .5 : -.1), shelfY(s), shelfZ(s) + .84, 1, 1, 1, PI] });
    for (let i = 0; i < 6; i++) { const x = -4.6 + i * 1.84 + R() * .5; if (s === 0 && x > 1.7) continue; trees.push({ at: [x, shelfY(s), shelfZ(s) - .42 + R() * .08, .62 + R() * .3, .7 + R() * .3, .62 + R() * .3, R() * 6] }); }
  }
  for (const [x, z] of [[-4.6, .75], [-.55, .7], [.2, .5], [.9, .75], [1.6, .45]]) trees.push({ at: [x, shelfY(5), shelfZ(5) + z, 1, 1.05, 1, x] });
  stat('tree', trees); stat('lamp', lamps);
  const RY = shelfY(5), RZ = shelfZ(5);
  stat('skyline', [{ at: [.1, RY, RZ - 1.05, 1.08] }]); stat('foodhall', [{ at: [-2.75, RY, RZ + .42, 1.12] }]); stat('wheelstand', [{ at: [3.35, RY, RZ + .45] }]);
  stat('peachtower', [{ at: [4.3, shelfY(3), shelfZ(3) - .75, 1.12, 1.12, 1.12, -.35] }]); stat('court', [{ at: [3.6, 0, .02, 1.05] }]);

  // soft light pools on the ground
  const gc = document.createElement('canvas'); gc.width = gc.height = 64; { const g = gc.getContext('2d'), r = g.createRadialGradient(32, 32, 0, 32, 32, 32); r.addColorStop(0, 'rgba(255,255,255,1)'); r.addColorStop(.4, 'rgba(255,255,255,.35)'); r.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = r; g.fillRect(0, 0, 64, 64); }
  const glowT = new THREE.CanvasTexture(gc), addMat = (c, o) => new THREE.MeshBasicMaterial({ map: glowT, color: c, transparent: true, opacity: o, blending: THREE.AdditiveBlending, depthWrite: false, fog: false });
  const flat = new THREE.PlaneGeometry(1, 1).rotateX(-PI / 2), pools = new THREE.InstancedMesh(flat, addMat(0xff9a48, .55), lamps.length); const live = addSetting({ scene, U, stat, Pool, mat, col, data: setting, images, calm, shelfY, shelfZ, addMat, flat, rnd, renderer }); weld(); lamps.forEach((l, i) => pools.setMatrixAt(i, mat(l.at[0], l.at[1] + .012, l.at[2] + .14, 1.25, 1, 1.1))); scene.add(pools);

  // ---------- moving things ----------
  const paints = ['#d9482f', '#f2e3c6', '#2f7f86', '#e7a13a', '#7d9c58', '#24485a'].map(col), cars = [];
  for (let s = 0; s < 6; s++) for (let i = 0; i < 3; i++) cars.push({ s, dir: i % 2 ? -1 : 1, x: R() * 10.6, v: .38 + R() * .32, kind: i === 2 && s % 2 ? 'truck' : 'car', c: paints[floor(R() * 6)] });
  cars[0].kind = 'produce'; cars[0].v = .62; cars[0].dir = 1;
  const produce = cars[0], movers = { car: new Pool('car', 20, false), truck: new Pool('truck', 8, false), produce: new Pool('produce', 1, false), player: new Pool('player', 2, false), wheel: new Pool('wheel', 1, false), peanut: new Pool('peanut', 1, false),
    E: new Pool('letterE', 1, false), A: new Pool('letterA', 1, false), T: new Pool('letterT', 1, false), S: new Pool('letterS', 1, false) };
  const beamsG = new THREE.InstancedMesh(flat, addMat(0xffd9a0, .5), cars.length); beamsG.frustumCulled = false; scene.add(beamsG);
  const ball = new THREE.Mesh(new THREE.SphereGeometry(.032, 12, 8), new THREE.MeshBasicMaterial({ color: new THREE.Color(1.9, 2.6, .35) })), ballS = new THREE.Mesh(flat, new THREE.MeshBasicMaterial({ map: glowT, color: 0x000000, transparent: true, opacity: .6, depthWrite: false })); scene.add(ball, ballS);
  const trail = Array.from({ length: 7 }, (_, i) => { const m = new THREE.Mesh(ball.geometry, new THREE.MeshBasicMaterial({ color: 0xd6ee52, transparent: true, opacity: .28 * (1 - i / 7), depthWrite: false })); m.scale.setScalar(1 - i * .09); scene.add(m); return m; });
  let bounced = false; const hitAt = v => { const g = v * clamp(1 - (camera.position.distanceTo(ball.position) - 4) / 26); if (g > .02) onSound('tennis', g); };
  const rally = { n: 0, t: 0, from: [-.86, .16], to: [.86, -.2], hist: [] }, SHOT = 1.15;
  const banner = document.createElement('canvas'); banner.width = 1024; banner.height = 128; const bannerT = new THREE.CanvasTexture(banner); bannerT.colorSpace = THREE.SRGBColorSpace;
  const bannerM = new THREE.MeshBasicMaterial({ map: bannerT, color: new THREE.Color(1.05, 1, .95) }), bannerG = new THREE.PlaneGeometry(3.4, .425, 24, 1), bannerA = new THREE.Mesh(bannerG, bannerM), bannerB = new THREE.Mesh(bannerG, bannerM), blimp = new THREE.Group(); bannerB.rotation.y = PI; bannerB.position.z = -.004; blimp.add(bannerA, bannerB); scene.add(blimp);
  let bannerText = '';
  const setBanner = t => { bannerText = t; const g = banner.getContext('2d'); g.fillStyle = '#fbeed8'; g.fillRect(0, 0, 1024, 128); g.fillStyle = '#d9482f'; g.fillRect(0, 0, 1024, 9); g.fillRect(0, 119, 1024, 9); g.fillStyle = '#16363a'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = '66px "Alfa Slab One", Georgia, serif'; const w = g.measureText(t).width; g.save(); g.translate(512, 68); g.scale(min(1, 960 / w), 1); g.fillText(t, 0, 0); g.restore(); bannerT.needsUpdate = true; };
  let stolen = 0, stolenTo = 0, blimpPos = new THREE.Vector3();

  function move(t, dt) {
    for (const k in movers) movers[k].reset();
    cars.forEach((c, i) => {
      c.x = (c.x + c.v * dt) % 10.6; const x = c.dir * (c.x - 5.3), e = smooth(clamp((5.3 - abs(x)) / .5)), y = shelfY(c.s) + .004, z = shelfZ(c.s) + STREET + (c.dir > 0 ? .18 : -.18), k = (c.kind === 'produce' ? 1.5 : 1.05) * max(e, .001);
      const hop = c.hop > 0 ? sin((c.hop = max(0, c.hop - dt * 1.6)) * PI) * .5 : 0; c.at = [x, y + hop, z];
      movers[c.kind].add(mat(x, y + hop, z, k, k, k, c.dir > 0 ? 0 : PI, 0, hop * .6), c.c, WHITE, 1, 0, dimAll);
      beamsG.setMatrixAt(i, mat(x + c.dir * .55, y + .012, z, .95 * e, 1, .42 * e));
    }); beamsG.instanceMatrix.needsUpdate = true;
    // tennis: a rally of arcs with one bounce each
    rally.t += dt / SHOT; if (rally.t >= 1) { rally.t -= 1; rally.n++; bounced = false; hitAt(1); const side = -Math.sign(rally.to[0]); rally.from = rally.to; rally.to = [side * (.80 + R() * .22), (R() - .5) * .62]; }
    if (rally.t > .74 && !bounced) { bounced = true; hitAt(.45); } const u = rally.t, X0 = 3.6, bx = lerp(rally.from[0], rally.to[0], u), bz = lerp(rally.from[1], rally.to[1], u), by = .06 + (u < .74 ? lerp(.17, .03, u / .74) + .30 * 4 * (u / .74) * (1 - u / .74) * .9 : .03 + sin((u - .74) / .26 * PI * .62) * .15);
    ball.position.set(X0 + bx * 1.05, by, .02 + bz * 1.05); ballS.position.set(ball.position.x, .063, ball.position.z); ballS.scale.setScalar(.12);
    rally.hist.unshift(ball.position.clone()); rally.hist.length = min(rally.hist.length, 22); trail.forEach((m, i) => m.position.copy(rally.hist[min(rally.hist.length - 1, (i + 1) * 2)]));
    for (const side of [-1, 1]) { const mine = Math.sign(rally.to[0]) === side, tz = mine ? lerp(rally.from[1], rally.to[1], smooth(u)) : lerp(rally.from[1], 0, u * .7), sw = mine && u > .85 ? (u - .85) * 9 : !mine && u < .2 ? (.2 - u) * 6 : 0;
      movers.player.add(mat(X0 + side * 1.09, .054, .02 + tz * 1.05 + .07, 1.25, 1.25, 1.25, (side < 0 ? PI / 2 : -PI / 2) + sw), side < 0 ? paints[1] : paints[3]); }
    movers.wheel.add(mat(3.35, RY + 1.2, RZ + .45, 1, 1, 1, 0, 0, calm ? 0 : -t * .12));
    // the sign on the food hall: tap it and the S wanders off, which leaves EAT
    stolen = lerp(stolen, stolenTo, 1 - exp(-dt * 2.4));
    'EATS'.split('').forEach((ch, i) => { const up = ch === 'S' ? stolen : 0, k = max(1.02 * (1 - up * .9), .001);
      movers[ch].add(mat(-2.75 + (i - 1.5) * .315 + up * 3 * (1 - up * .3), RY + 1.205 + sin(up * PI * .8) * 2.2, RZ + .85 + up * 2, k, k, k, up * 9)); });
    const a = calm ? 1.2 : t * .075, bp = blimpPos.set(sin(a) * 4.6, RY + 4.55 + sin(t * .5) * .12, RZ + 5.2 + cos(a) * 3.4), hd = Math.atan2(sin(a) * 3.4, cos(a) * 4.6);
    movers.peanut.add(mat(bp.x, bp.y, bp.z, .8, .8, .8, hd)); blimp.position.set(bp.x - cos(hd) * 2.75, bp.y - .02, bp.z + sin(hd) * 2.75); blimp.rotation.y = hd;
    const bpz = bannerG.attributes.position; for (let i = 0; i < bpz.count; i++) { const x = bpz.getX(i); bpz.setZ(i, sin(x * 2.4 + t * 3) * .05 * (1.7 - x) / 3.4); } bpz.needsUpdate = true;
    for (const k in movers) movers[k].commit(); live(t);
  }

  // ---------- label atlas ----------
  const atlas = document.createElement('canvas'); let atlasT = null, cellOf = new Map();
  const FACES = ['"Gabarito"', '"Lilita One"'];
  function drawAtlas(items) {
    const n = items.length, cols = 8, rows = n <= 64 ? 8 : Math.min(32, 2 ** Math.ceil(Math.log2(n / 8))), W = 4096 / cols, H = rows > 8 ? 4096 / rows : 256;
    const size = [4096, rows * H]; U.grid.value.set(cols, rows);
    if (atlas.width !== size[0] || atlas.height !== size[1]) { atlas.width = size[0]; atlas.height = size[1]; atlasT?.dispose(); atlasT = null; }
    const g = atlas.getContext('2d'); cellOf = new Map();
    items.forEach((it, i) => {
      const cx = i % cols, cy = floor(i / cols); cellOf.set(it.id, [cx, rows - 1 - cy]);
      const flatFace = it.qty <= 0 || ['box', 'slim', 'carton', 'sack', 'bear'].includes(it.shape), a = it.qty > 0 ? SHAPES[it.shape].label : 2, h = 100, w = a * h, f = FACES[floor(hash(it.id) * 1.99)], out = it.qty <= 0;
      g.save(); g.beginPath(); g.rect(cx * W, cy * H, W, H); g.clip(); g.translate(cx * W, cy * H); g.scale(W / w, H / h);
      const bg = out ? '#fbeed8' : it.c2, c = new THREE.Color(bg), ink = out ? '#16363a' : c.r * .3 + c.g * .6 + c.b * .1 > .32 ? '#1b2a2c' : '#fff4e0';
      g.fillStyle = bg; g.fillRect(0, 0, w, h); g.fillStyle = out ? '#e8632c' : it.c1; const st = hash(it.id + 'x');
      if (out) g.fillRect(0, 0, w, 22);
      else if (st < .34) { g.fillRect(0, 0, w, 13); g.fillRect(0, h - 13, w, 13); }
      else if (st < .67) { g.beginPath(); g.ellipse(w / 2, h * 1.02, w * .62, h * .24, 0, 0, 7); g.fill(); g.fillRect(0, 0, w, 7); }
      else { g.fillRect(0, h * .84, w, h * .16); for (let k = 0; k < w; k += 10) { g.beginPath(); g.arc(k + 5, h * .84, 5, 0, 7); g.fill(); } }
      g.fillStyle = ink; g.textAlign = 'center'; g.textBaseline = 'middle';
      const words = String(it.name).slice(0, 32).split(' '); let best = null;
      for (let L = 1; L <= min(words.length, a > 5 ? 1 : a > 3 ? 2 : 4); L++) { const lines = Array.from({ length: L }, () => ''), tot = words.join(' ').length; let li = 0; for (const wd of words) { if (lines[li] && li < L - 1 && lines.slice(0, li + 1).join(' ').length + wd.length / 2 > tot * (li + 1) / L) li++; lines[li] += (lines[li] ? ' ' : '') + wd; }
        g.font = `800 40px ${f}, sans-serif`; const mw = max(...lines.map(l => g.measureText(l).width)), fs = min(40 * w * (flatFace ? .92 : .74) / mw, (out ? 50 : 66) / L * .98); if (!best || fs > best.fs) best = { fs, lines }; }
      g.font = `800 ${best.fs}px ${f}, sans-serif`; best.lines.forEach((l, k) => g.fillText(l, w / 2, (out ? 58 : st < .34 ? 51 : 47) + (k - (best.lines.length - 1) / 2) * best.fs * 1.0));
      if (out) { g.font = '13px "Gabarito", sans-serif'; g.fillStyle = '#fff4e0'; g.fillText('All gone: rebuild soon', w / 2, 12); }
      g.restore();
    });
    if (!atlasT) { atlasT = new THREE.CanvasTexture(atlas); atlasT.colorSpace = THREE.SRGBColorSpace; atlasT.anisotropy = 8; U.atlas.value = atlasT; } atlasT.needsUpdate = true;
  }

  // ---------- items as buildings ----------
  const build = {}; for (const k in SHAPES) build[k] = new Pool(k, SHAPES[k].stack ? 420 : 200);
  build.canroof = new Pool('canroof', 200); build.base = new Pool('base', 200); build.lot = new Pool('lot', 120); build.crane = new Pool('crane', 120);
  const B = new Map(); let dirty = true, shadowIn = 0, dimAll = 0, lit = null, selected = null, started = false;
  const levelOf = it => clamp(it.full > 0 ? it.qty / it.full : it.qty > 0 ? 1 : 0), unitsOf = it => min(6, it.qty);
  // Each shelf has a back and a front row. Items stay where someone put them; the rest are arranged so tall ones stand behind.
  let carry = null; const slotOf = b => carry?.on && b.it.id === carry.id ? carry.slot : b.it.slot ?? 0;
  function layout() {
    for (let s = 0; s < 5; s++) {
      const list = [...B.values()].filter(b => (carry?.on && b.it.id === carry.id ? carry.s : b.it.s) === s).sort((a, b) => slotOf(a) - slotOf(b) || (a.it.id < b.it.id ? -1 : 1)); if (!list.length) continue;
      const [x0, x1] = ROOM[s], W = x1 - x0, wd = b => SHAPES[b.it.shape].w, tall = b => SHAPES[b.it.shape].stack ? SHAPES[b.it.shape].h * unitsOf(b.it) : SHAPES[b.it.shape].h;
      const total = list.reduce((a, b) => a + wd(b), 0), rows = [[], []]; let acc = 0;
      const rowOf = b => carry?.on ? (b.it.id === carry.id ? carry.row : b.row ?? b.it.row) : b.it.row, fixed = list.some(b => rowOf(b) != null);
      if (fixed) { for (const b of list) if (rowOf(b) != null) rows[rowOf(b)].push(b); for (const b of list) if (rowOf(b) == null) { const w = r => r.reduce((a, b) => a + wd(b), 0); rows[w(rows[1]) < w(rows[0]) ? 1 : 0].push(b); } }
      else for (const b of [...list].sort((a, b) => tall(b) - tall(a) || (a.it.slot ?? 0) - (b.it.slot ?? 0))) { const r = acc + wd(b) / 2 <= total / 2 ? 0 : 1; rows[r].push(b); acc += wd(b); }
      rows.forEach((row, r) => { row.sort((a, b) => slotOf(a) - slotOf(b)); if (!carry?.on) for (const b of row) b.row = r; const sum = row.reduce((a, b) => a + wd(b), 0), k = min(BIG[s], W / max(sum, .01)), gap = (W - sum * k) / (row.length + .001); let x = x0 + gap / 2;
        for (const b of row) { const w = wd(b) * k; b.tx = x + w / 2; b.tz = shelfZ(s) + (r ? .28 : -1.08); b.ty = shelfY(s) + .002; b.tk = k; x += w + gap; } });
    }
    if (carry?.on) { const b = B.get(carry.id); if (b) { ring.position.set(b.tx, b.ty + .03, b.tz); ring.scale.setScalar(SHAPES[b.it.shape].w * b.tk); ring.visible = true; b.tx = carry.x; b.ty += .55; b.tz += .15; } }
  }
  function clearSigns() {
    for (let s = 1; s < 6; s++) { let best = 1e9, x0 = signX[s]; const front = [...B.values()].filter(b => b.it.s === s - 1);
      for (let x = -3.6; x <= 3.61; x += .3) { let c = abs(abs(x) - 3.3) * .12; for (const b of front) { const over = topOf(b) - (b.tz > shelfZ(s - 1) ? 1.35 : 1.75), gap = 1.5 + SHAPES[b.it.shape].w * b.tk * .42 - abs(b.tx - x); if (over > 0 && gap > 0) c += gap * min(over, 1.2); } if (s === 4 && x > 1.6) c += 2; if (c < best - .01) { best = c; x0 = x; } } signX[s] = x0; }
    placeSigns();
  }
  function setItems(items) {
    items = items.filter(i => SHAPES[i.shape] && i.s >= 0 && i.s < 5); const seen = new Set(), now = U.time.value; let relabel = items.length !== cellOf.size;
    for (const it of items) { seen.add(it.id); let b = B.get(it.id);
      if (!b) { b = { it, grow: 0, born: started ? now : Infinity, lev: 0, units: 0 }; B.set(it.id, b); relabel = true; }
      else { const o = b.it; if (o.name !== it.name || o.c1 !== it.c1 || o.c2 !== it.c2 || o.shape !== it.shape || (o.qty > 0) !== (it.qty > 0)) relabel = true; if ((o.qty > 0) !== (it.qty > 0) || o.shape !== it.shape) { b.born = started ? now : b.born; b.lev = 0; b.units = 0; } b.it = it; }
      b.c1 = col(it.c1); b.c2 = col(it.c2); }
    for (const id of [...B.keys()]) if (!seen.has(id)) B.delete(id);
    layout(); clearSigns(); for (const b of B.values()) if (b.x === undefined) { b.x = b.tx; b.y = b.ty; b.z = b.tz; b.k = b.tk; }
    if (relabel) drawAtlas(items); dirty = true;
  }
  const topOf = b => b.it.qty <= 0 ? .7 * b.tk : (SHAPES[b.it.shape].stack ? SHAPES[b.it.shape].h * min(6, Math.ceil(b.it.qty)) + .1 : SHAPES[b.it.shape].h) * b.tk;
  function buildings(dt) {
    let moving = false; const f = 1 - exp(-dt * 6); for (const k in build) build[k].reset();
    const t = U.time.value;
    for (const b of B.values()) {
      const it = b.it, sh = SHAPES[it.shape], g = clamp((t - b.born) / .95), tl = levelOf(it), tu = unitsOf(it), want = lit && !lit.has(it.id) ? 1 : 0; if (g < 1) moving = true;
      for (const [k, v] of [['x', b.tx], ['y', b.ty], ['z', b.tz], ['k', b.tk], ['lev', g > .3 ? tl : 0], ['units', g > .15 ? tu : 0], ['dim', want]]) { const c = b[k] ?? 0; if (abs(v - c) > .0015) { b[k] = carry?.on && it.id === carry.id && k < 'z' && k >= 'x' ? lerp(c, v, .5) : lerp(c, v, k === 'units' ? f * .7 : f); moving = true; } else b[k] = v; }
      if (t < b.born) continue; if (g < .3 && !b.rang) { b.rang = true; onSound('rise', { s: it.s, x: b.tx }); } if (g >= 1) b.rang = false;
      const gy = max(.001, back(g)), k = b.k, gx = k * (.6 + .4 * min(1, g * 2)), cell = cellOf.get(it.id), seed = hash(it.id), al = it.alert || 0;
      if (it.qty <= 0) { build.lot.add(mat(b.x, b.y, b.z, gx, gx * gy, gx), b.c1, b.c2, 1, 0, b.dim, seed, cell); b.cr = [b.x + .3 * k, b.y + .03, b.z - .3 * k, k * .62, k * .62 * gy, k * .62, seed]; build.crane.add(mat(b.x + .3 * k, b.y + .03, b.z - .3 * k, k * .62, k * .62 * gy, k * .62, 2.6 + (calm ? 0 : sin(t * .25 + seed * 6) * .7)), b.c1, b.c2, 1, 0, b.dim, seed); continue; }
      if (sh.stack) { build.base.add(mat(b.x, b.y, b.z, gx * (it.shape === 'tin' ? 1.16 : 1), gx * gy, gx * (it.shape === 'tin' ? 1.16 : 1)), b.c1, b.c1, 1, al, b.dim, seed); let y = b.y + .045 * k; const n = Math.ceil(b.units - .001);
        for (let i = 0; i < n; i++) { const u = clamp(b.units - i), p = i < n - 1 ? 1 : u, wob = (hash(it.id + i) - .5) * .9; build[it.shape].add(mat(b.x, y + (1 - p) * .9, b.z, k * (.4 + .6 * p), k * gy * (.4 + .6 * p), k * (.4 + .6 * p), wob * .35), b.c1, b.c2, 1, al, b.dim, seed, cell); y += sh.h * k * gy * p; }
        build.canroof.add(mat(b.x, y - .03 * k, b.z, k, k * gy, k), b.c1, b.c2, 1, al, b.dim, seed); }
      else build[it.shape].add(mat(b.x, b.y, b.z, gx, gx * gy, gx, (seed - .5) * .16), b.c1, b.c2, b.lev, al, b.dim, seed, cell);
    }
    for (const k in build) build[k].commit(); return moving;
  }

  // ---------- light: selection ring, beams, recipe roads ----------
  const ringM = new THREE.MeshBasicMaterial({ color: new THREE.Color(2.6, 1.5, .7), transparent: true, opacity: .95, depthWrite: false }), ring = new THREE.Mesh(new THREE.RingGeometry(.66, .72, 56).rotateX(-PI / 2), ringM); ring.visible = false; scene.add(ring);
  const beamM = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { time: U.time, on: { value: 0 } }, vertexShader: 'varying vec2 v; void main(){v=uv; gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);}', fragmentShader: 'varying vec2 v; uniform float time,on; void main(){ float a=pow(1.-v.y,1.6)*(.7+.3*sin(v.y*30.-time*5.)); gl_FragColor=vec4(vec3(1.5,.75,.28)*a*on*.62,1.); }' });
  const beams = new THREE.InstancedMesh(new THREE.CylinderGeometry(.5, .5, 1, 28, 1, true).translate(0, .5, 0), beamM, 120); beams.count = 0; beams.frustumCulled = false; beams.renderOrder = 4; scene.add(beams); let beamOn = 0;
  const roadM = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { time: U.time, head: { value: 0 }, len: { value: 1 } }, vertexShader: 'varying vec2 v; void main(){v=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader: 'varying vec2 v; uniform float time,head,len; void main(){ float d=v.x*len; if(d>head) discard; float p=pow(fract(d*.42-time*.75),6.); float h=exp(-(head-d)*1.6); gl_FragColor=vec4(vec3(1.9,.72,.22)*(.75+p*2.6+h*3.),1.); }' });
  let road = null;
  function route(ids) {
    if (road) { scene.remove(road); road.geometry.dispose(); road = null; } if (!ids || ids.length < 2) return;
    const bs = ids.map(i => B.get(i)).filter(Boolean).sort((a, b) => a.it.s - b.it.s || a.tx - b.tx), pts = [], add = (x, y, z) => { const l = pts.at(-1); if (!l || hypot(l.x - x, l.y - y, l.z - z) > .02) pts.push(new THREE.Vector3(x, y, z)); };
    if (bs.length < 2) return;
    // roads run along each front street, then climb the side of the shelf to the next one
    bs.forEach((b, i) => { const s = b.it.s, y = shelfY(s) + .05, z = shelfZ(s) + STREET, fr = b.tz + SHAPES[b.it.shape].w * b.tk * .5, n = bs[i + 1];
      add(b.tx, y, z); add(b.tx, y, fr); add(b.tx + .05, y, fr); add(b.tx + .05, y, z);
      if (n && n.it.s !== s) { const e = b.tx + n.tx > 0 ? LANE : -LANE; add(e, y, z); for (let q = s; q < n.it.s; q++) { const yy = shelfY(q) + .05, f = shelfZ(q + 1) + DEPTH / 2 + .05; add(e, yy, f); add(e, yy + STEP, f); add(e, yy + STEP, shelfZ(q + 1) + STREET); } } });
    let p = pts; for (let it = 0; it < 2; it++) { const q = [p[0]]; for (let i = 0; i < p.length - 1; i++) { const a = p[i], b = p[i + 1], l = a.distanceTo(b), k = min(.3, .14 / l); q.push(a.clone().lerp(b, k), a.clone().lerp(b, 1 - k)); } q.push(p.at(-1)); p = q; }
    const curve = new THREE.CurvePath(); let L = 0; for (let i = 0; i < p.length - 1; i++) { if (p[i].distanceTo(p[i + 1]) < 1e-4) continue; L += p[i].distanceTo(p[i + 1]); }
    // sample evenly
    const even = []; let i = 0, left = 0; const N = max(20, floor(L / .09)); for (let k = 0; k <= N; k++) { const d = k / N * L; while (i < p.length - 2 && left + p[i].distanceTo(p[i + 1]) < d) { left += p[i].distanceTo(p[i + 1]); i++; } const seg = p[i].distanceTo(p[i + 1]) || 1; even.push(p[i].clone().lerp(p[i + 1], clamp((d - left) / seg))); }
    const R5 = 5, P = new Float32Array(even.length * R5 * 3), T = new Float32Array(even.length * R5 * 2), I = [], up = new THREE.Vector3(0, 1, .001), t = new THREE.Vector3(), n1 = new THREE.Vector3(), n2 = new THREE.Vector3();
    even.forEach((c, k) => { t.subVectors(even[min(k + 1, even.length - 1)], even[max(k - 1, 0)]).normalize(); n1.crossVectors(abs(t.y) > .8 ? n2.set(0, 0, 1) : up, t).normalize(); n2.crossVectors(t, n1).normalize(); for (let j = 0; j < R5; j++) { const a = j / (R5 - 1) * PI * 2, o = k * R5 + j; P[o * 3] = c.x + (n1.x * cos(a) + n2.x * sin(a)) * .042; P[o * 3 + 1] = c.y + (n1.y * cos(a) + n2.y * sin(a)) * .042; P[o * 3 + 2] = c.z + (n1.z * cos(a) + n2.z * sin(a)) * .042; T[o * 2] = k / N; T[o * 2 + 1] = j; if (k && j) I.push(o, o - 1, o - R5, o - 1, o - R5 - 1, o - R5); } });
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('uv', new THREE.BufferAttribute(T, 2)); g.setIndex(I); road = new THREE.Mesh(g, roadM); roadM.side = THREE.DoubleSide; road.frustumCulled = false; road.renderOrder = 5; roadM.uniforms.len.value = L; roadM.uniforms.head.value = calm ? L + 1 : 0; road.len = L; scene.add(road);
  }
  function highlight(ids) { lit = ids ? new Set(ids) : null; dirty = true; beams.count = 0; if (!ids) return; for (const id of ids) { const b = B.get(id); if (!b || beams.count >= 120) continue; const r = SHAPES[b.it.shape].w * b.tk; beams.setMatrixAt(beams.count++, mat(b.tx, b.ty, b.tz, r * 1.02, topOf(b) + 1.5, r * 1.02)); } beams.instanceMatrix.needsUpdate = true; beamOn = 0; }

  // ---------- camera ----------
  // The view always rides the staircase: x runs along a shelf, s climbs from shelf 0 to shelf 5, so every shelf stays reachable at any zoom.
  // Zoomed out, one finger spins the city. Zoomed in, one finger slides it like a map. The two blend as you zoom.
  const LIFT = .9, HOME_S = 2.7, target = new THREE.Vector3(), home = { t: new THREE.Vector3(), p: new THREE.Vector3(), d: 50 };
  const rig = { x: 0, s: HOME_S, az: 0, el: .3, d: 50, up: 0 }, goal = { ...rig }, KEYS = ['x', 's', 'az', 'el', 'd', 'up'];
  let W = 1, H = 1, tween = null, shift = 0, side = 0, shiftTo = 0, rest = 30, idle = 0, tilt = 0, room = 1, vel = [0, 0], shelfNow = -1;
  const ramp = (a, b, v) => smooth(clamp((v - a) / (b - a))), far = d => ramp(.52, .84, d / home.d), wpp = d => 2 * d * Math.tan(camera.fov * PI / 360) / H;
  function sync() { V.subVectors(camera.position, target); const d = V.length(); Object.assign(rig, { d, el: Math.asin(clamp(V.y / d, -1, 1)), az: Math.atan2(V.x, V.z), x: target.x, s: -target.z / DEPTH }); rig.up = target.y - rig.s * STEP - LIFT; Object.assign(goal, rig); vel = [0, 0]; }
  function limit() {
    goal.d = clamp(goal.d, 4.2, home.d * (room < 1 ? 1.9 : 1.12)); const k = ramp(.66, .98, goal.d / home.d), f = far(goal.d);
    goal.x = clamp(goal.x, -4.8 * (1 - k), 4.8 * (1 - k)); goal.s = clamp(goal.s, lerp(-.15, HOME_S, k), lerp(5.45, HOME_S, k)); goal.az = clamp(goal.az, -1.25, 1.25); goal.el = clamp(goal.el, lerp(.2, .08, f), 1.3);
  }
  function drag(dx, dy, k = far(goal.d)) {
    const w = wpp(goal.d) * (1 - k); goal.az -= dx * .0062 * k; goal.el += dy * .0042 * k; goal.x -= dx * w * cos(goal.az); goal.s += dy * w / (STEP * cos(goal.el) + DEPTH * sin(goal.el) * cos(goal.az)); if (k < 1) goal.up *= .92; limit();
  }
  function zoomBy(f, mx = 0, my = 0) { const was = goal.d; goal.d *= f; limit(); const q = goal.d / was; const w0 = goal.d; goal.d = was; drag(-mx * (1 - q), -my * (1 - q), 0); goal.d = w0; limit(); }
  function frameHome() {
    // fit the whole city, whatever the screen's shape
    const asp = W / H, vf = camera.fov * PI / 360, needH = 25.5 / 2 / Math.tan(vf), needW = 15.2 / 2 / Math.tan(vf) / asp, d = max(needH, needW) + 5, el = .30; home.d = d; home.t.set(0, HOME_S * STEP + LIFT, -HOME_S * DEPTH); home.p.set(d * sin(.10) * cos(el), home.t.y + d * sin(el), home.t.z + d * cos(.10) * cos(el));
  }
  function fly(t, p, ms = 1300, ease = smooth) { if (calm) ms = 1; vel = [0, 0]; tween = { t0: target.clone(), p0: camera.position.clone(), t1: t.clone(), p1: p.clone(), at: 0, ms, ease }; }
  const from = (t, d, az, el) => t.clone().add(new THREE.Vector3(sin(az) * cos(el), sin(el), cos(az) * cos(el)).multiplyScalar(d));
  function focus(id) {
    selected = id; const b = id && B.get(id); ring.visible = !!b; if (!b) return; const h = topOf(b), k = SHAPES[b.it.shape].w * b.tk; ring.position.set(b.tx, b.ty + .02, b.tz); ring.scale.setScalar(k);
    const t = new THREE.Vector3(b.tx, b.ty + h * .5, b.tz), d = max(6.2, (h + 1.5) * 2.7) * (W / H < .8 ? 1.18 : 1), az = clamp(Math.atan2(camera.position.x - target.x, camera.position.z - target.z) * .4 - b.tx * .03, -.5, .5);
    const blocked = [...B.values()].some(o => o !== b && abs(o.tx - b.tx) < 1.3 && (o.it.s === b.it.s ? o.tz > b.tz + .5 : o.it.s === b.it.s - 1 && shelfY(o.it.s) + topOf(o) > b.ty + .35)); fly(t, from(t, d, az, blocked ? .72 : .30));
  }
  function overview(ms, free = room) { room = free; selected = null; ring.visible = false; const wide = W / H > 1.1 ? 1 : clamp(free, .4, 1); fly(home.t, home.p.clone().sub(home.t).multiplyScalar(1 / wide ** .62).add(home.t), ms); }
  let kept = null;   // where the viewer was before a sheet opened, so closing it puts them back
  const remember = () => { kept = tween && !tween.intro ? [tween.t1.clone(), tween.p1.clone()] : [target.clone(), camera.position.clone()]; };
  function goBack() { const k = kept; kept = null; if (!k || k[0].distanceTo(k[1]) > home.d * .8) return overview(1000, 1); room = 1; selected = null; ring.visible = false; fly(k[0], k[1], 900); }
  function goShelf(s) { room = 1; selected = null; ring.visible = false; const t = new THREE.Vector3(0, s * STEP + LIFT + (s === 5 ? 1.1 : .15), -s * DEPTH), d = min(home.d * .5, max(13, 5.6 / 2 / Math.tan(camera.fov * PI / 360) / (W / H))); fly(t, from(t, d, .06, s === 5 ? .24 : .42), 900); }
  function resize() { const asp = W / H; W = canvas.clientWidth || 1; H = canvas.clientHeight || 1; camera.aspect = W / H; frameHome(); camera.updateProjectionMatrix(); renderer.setPixelRatio(ratio); renderer.setSize(W, H, false); const X = max(4, Math.round(W * ratio)), Y = max(4, Math.round(H * ratio)); hdr.setSize(X, Y); gl.forEach((g, i) => g.setSize(max(1, X >> i + 2), max(1, Y >> i + 2))); return asp; }

  // ---------- picture finishing ----------
  // The scene is drawn once at a size the phone can hold, softly glowed at a quarter size, then sharpened up to the screen.
  // Changing that size only moves a viewport, so it never causes a hitch.
  const DPR = devicePixelRatio || 1; let picture = 'auto', ratio = min(DPR, 2), scale = startScale ? clamp(startScale % 1 || 1, .62, 1) : .84, glow = 1, tier = 0;
  const half = { type: THREE.HalfFloatType, depthBuffer: false }, hdr = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4 }), gl = [0, 1, 2].map(() => new THREE.WebGLRenderTarget(4, 4, half)), VS = 'varying vec2 v; void main(){v=uv; gl_Position=vec4(position.xy,0.,1.);}';
  const quadM = (u, f) => new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, uniforms: { t: { value: null }, s: { value: new THREE.Vector2(1, 1) }, px: { value: new THREE.Vector2() }, ...u }, vertexShader: VS, fragmentShader: 'varying vec2 v; uniform sampler2D t; uniform vec2 s,px; vec3 g(vec2 o){ return texture2D(t,min(v*s+o*px,s-px*.5)).rgb; }' + f });
  const FOUR = 'vec3 c=(g(vec2(-1.,-1.))+g(vec2(1.,-1.))+g(vec2(-1.,1.))+g(vec2(1.,1.)))*.25;';
  const first = quadM({}, `void main(){ ${FOUR} c=min(c,vec3(5.)); float l=max(c.r,max(c.g,c.b)); gl_FragColor=vec4(c*smoothstep(.95,1.5,l),1.); }`), down = quadM({}, `void main(){ ${FOUR} gl_FragColor=vec4((c+g(vec2(0.)))*.5,1.); }`), up = quadM({}, `void main(){ ${FOUR} gl_FragColor=vec4(c*.75,1.); }`); up.blending = THREE.AdditiveBlending; up.transparent = true;
  const lens = quadM({ glowT: { value: null }, glow: { value: 1 }, tilt: { value: 0 }, time: U.time, fine: { value: .55 } }, `uniform sampler2D glowT; uniform float glow,tilt,time,fine;
      void main(){ vec3 c=g(vec2(0.)); float d=max(0.,abs(v.y-.53)-.30)/.2, r=min(d*d,1.6)*3.2*tilt; if(r>.15){ float w=1.; for(int i=0;i<10;i++){ float a=float(i)*2.4; c+=min(g(vec2(cos(a),sin(a))*sqrt((float(i)+.5)/10.)*r),vec3(4.)); w+=1.; } c/=w; } else { vec3 a=(g(vec2(1.,0.))+g(vec2(-1.,0.))+g(vec2(0.,1.))+g(vec2(0.,-1.)))*.25; c+=clamp((c-a)*fine,-.12,.12); }
        c+=texture2D(glowT,min(v*s,s-.002)).rgb*glow; vec2 q=v-.5; c*=1.-dot(q,q)*.55; c+=(fract(sin(dot(v*900.+time,vec2(12.9,78.2)))*43758.5)-.5)*.006; gl_FragColor=vec4(max(c,0.),1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`), quad = new FullScreenQuad(first); lens.toneMapped = true;
  function pass(m, from, to, w, h) { quad.material = m; m.uniforms.t.value = from.texture; m.uniforms.px.value.set(1 / from.width, 1 / from.height); renderer.setRenderTarget(to); if (to) { to.viewport.set(0, 0, w, h); to.scissor.set(0, 0, w, h); to.scissorTest = true; renderer.setRenderTarget(to); } quad.render(renderer); }
  function draw() {
    const X = hdr.width, Y = hdr.height, w = Math.round(X * scale), h = Math.round(Y * scale), q = n => [max(1, Math.round(gl[n].width * scale)), max(1, Math.round(gl[n].height * scale))];
    for (const m of [first, down, up, lens]) m.uniforms.s.value.set(w / X, h / Y);
    hdr.viewport.set(0, 0, w, h); hdr.scissor.set(0, 0, w, h); hdr.scissorTest = true; renderer.setRenderTarget(hdr); renderer.autoClear = true; renderer.render(scene, camera); renderer.autoClear = false;
    if (glow) { pass(first, hdr, gl[0], ...q(0)); pass(down, gl[0], gl[1], ...q(1)); pass(down, gl[1], gl[2], ...q(2)); pass(up, gl[2], gl[1], ...q(1)); pass(up, gl[1], gl[0], ...q(0)); }
    lens.uniforms.glow.value = glow * .28; lens.uniforms.glowT.value = gl[0].texture; pass(lens, hdr, null);
  }
  // If the smallest size is still too much: first softer edges and no glow, then a steady 30 frames, which looks calmer than an uneven 40.
  function setTier(n) { tier = n; glow = picture === 'smooth' || n ? 0 : 1; const want = n ? 0 : 4; if (hdr.samples !== want) { hdr.dispose(); hdr.samples = want; } }
  function setPicture(p) { if (tier) setTier(0); picture = p; const r = min(DPR, p === 'sharp' ? 2.5 : p === 'smooth' ? 1.5 : 2); if (p === 'sharp') scale = 1; if (p === 'smooth') scale = min(scale, .9); glow = p === 'smooth' ? 0 : 1; if (r !== ratio) { ratio = r; resize(); } }
  resize(); const obs = new ResizeObserver(() => { const asp = W / H, atHome = !selected && !tween && rig.d > home.d * .9; resize(); if (atHome) overview(1); else if (abs(asp - W / H) > .01 && !tween) limit(); dirty = true; }); obs.observe(canvas);

  // ---------- touch ----------
  const ray = new THREE.Raycaster(), box3 = new THREE.Box3(), hit = new THREE.Vector3(), fingers = new Map(); let tap = null, pinch = null, lastEmpty = 0;
  const mid = () => { const [a, b] = [...fingers.values()]; return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, d: hypot(a.x - b.x, a.y - b.y), a: Math.atan2(b.y - a.y, b.x - a.x) }; };
  const middle = (x, y) => { const r = canvas.getBoundingClientRect(); return [x - r.left - W / 2 + side, y - r.top - H / 2 + shift]; };
  canvas.addEventListener('pointerdown', e => {
    idle = -6; vel = [0, 0]; if (tween?.intro) return skipIntro(); if (tween) { tween = null; sync(); }
    try { canvas.setPointerCapture(e.pointerId); } catch {} fingers.set(e.pointerId, { x: e.clientX, y: e.clientY, t: e.timeStamp, turn: e.button === 2 || e.shiftKey });
    { const r = canvas.getBoundingClientRect(); finger = [e.clientX - r.left, e.clientY - r.top]; clearTimeout(holdFor); if (carry && !carry.on) { tap = null; return pickUp(carry.id); } if (carry) { if (fingers.size > 1) setDown(false); return; }
      const who = tagId || find(finger[0] / W * 2 - 1, 1 - finger[1] / H * 2); tagId = null; if (fingers.size === 1 && typeof who === 'string' && !selected && !lit && !e.button) holdFor = setTimeout(() => { if (tap && fingers.size === 1) { tap = null; tagTap = null; pickUp(who); } }, 380); }
    if (fingers.size === 1) tap = [e.clientX, e.clientY, performance.now()]; else { tap = null; pinch = fingers.size === 2 ? mid() : null; }
  });
  canvas.addEventListener('pointermove', e => {
    const f = fingers.get(e.pointerId); if (!f) return; const dx = e.clientX - f.x, dy = e.clientY - f.y, dt = max(4, e.timeStamp - f.t); f.x = e.clientX; f.y = e.clientY; f.t = e.timeStamp; idle = -4; if (carry?.on) { const r = canvas.getBoundingClientRect(); finger = [e.clientX - r.left, e.clientY - r.top]; return drift(); }
    if (tap && hypot(e.clientX - tap[0], e.clientY - tap[1]) > 9) tap = null; if (tap) return;
    if (fingers.size === 1) { drag(dx, dy, f.turn ? 1 : undefined); const q = min(1, dt / 40); vel = f.turn ? [0, 0] : [lerp(vel[0], dx / dt * 1000, q), lerp(vel[1], dy / dt * 1000, q)]; }
    else if (pinch && fingers.size === 2) { // pinch zooms where the fingers are, twisting spins, dragging both up or down tilts
      const m = mid(), [mx, my] = middle(m.x, m.y); if (m.d > 10) zoomBy(pinch.d / m.d, mx, my); let da = m.a - pinch.a; da = Math.atan2(sin(da), cos(da)); goal.az += da * .9; goal.el += (m.y - pinch.y) * .004; drag(m.x - pinch.x, 0, 0); limit(); pinch = m; }
  });
  const lift = e => {
    if (!fingers.delete(e.pointerId)) return; pinch = null; clearTimeout(holdFor); if (carry?.on) { tagTap = null; vel = [0, 0]; return setDown(e.type === 'pointerup'); } if (fingers.size) { vel = [0, 0]; return; } if (e.timeStamp - (e.type === 'pointerup' ? lastMove : 0) > 90) vel = [0, 0];
    const over = tagTap; tagTap = null; if (e.type !== 'pointerup' || !tap || performance.now() - tap[2] > 600) return; if (over) { tap = null; vel = [0, 0]; return over(); } vel = [0, 0]; const r = canvas.getBoundingClientRect(), who = pick((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2);
    if (!who) { const n = performance.now(); if (n - lastEmpty < 340) zoomBy(.5, ...middle(e.clientX, e.clientY)); lastEmpty = n; } tap = null;
  };
  // ---------- picking a product up and setting it down ----------
  let holdFor = 0, holdId = null, finger = [0, 0];
  function pickUp(id) { const b = B.get(id); if (!b) return; tween = null; sync(); layout(); carry = { id, on: true, s: b.it.s, row: b.row ?? 1, slot: b.it.slot ?? 0, x: b.tx, from: [b.it.s, b.row, b.it.slot] }; selected = null; room = 1; if (goal.d > home.d * .62) goal.d = home.d * .5, goal.s = b.it.s + .2, goal.x = b.tx * .6; onCarry('start', carry); drift(); }
  function drift() { // find the shelf, row and gap under the finger
    if (!carry?.on) return; const [fx, fy] = finger; ray.setFromCamera(new THREE.Vector2(fx / W * 2 - 1, 1 - (fy - 34) / H * 2), camera); const o = ray.ray.origin, d = ray.ray.direction; let best = 1e9, s = carry.s, x = carry.x;
    for (let q = 0; q < 5; q++) { const t = (shelfZ(q) - .3 - o.z) / d.z, e = abs(o.y + d.y * t - shelfY(q) - .55); if (t > 0 && e < best) { best = e; s = q; x = o.x + d.x * t; } }
    const tf = (shelfY(s) + .1 - o.y) / d.y, z = o.z + d.z * tf - shelfZ(s), row = z > (carry.s === s && carry.row === 1 ? -.75 : -.25) ? 1 : 0; x = clamp(x, ROOM[s][0], ROOM[s][1]);
    const others = [...B.values()].filter(b => b.it.id !== carry.id && b.it.s === s && (b.row ?? 1) === row).sort((a, b) => a.tx - b.tx), i = others.findIndex(b => b.tx > x), a = others[(i < 0 ? others.length : i) - 1], c = i < 0 ? null : others[i], sa = a?.it.slot ?? 0, sc = c?.it.slot ?? 0, slot = a && c ? (sa + sc) / 2 : a ? sa + 1 : c ? sc - 1 : 1;
    const moved = s !== carry.s || row !== carry.row || slot !== carry.slot; Object.assign(carry, { s, row, slot, x }); layout(); dirty = true; if (moved) onCarry('over', carry);
  }
  function setDown(keepIt) { const c = carry; carry = null; ring.visible = false; layout(); dirty = true; if (!c?.on) return onCarry('end', c); const rows = {}; for (const b of B.values()) if (b.it.id !== c.id && (b.it.s === c.s || b.it.s === c.from[0])) rows[b.it.id] = c.rows?.[b.it.id] ?? b.row; onCarry(keepIt ? 'drop' : 'end', { ...c, rows }); }
  let tagId = null, tagTap = null, lastMove = 0; canvas.addEventListener('pointermove', e => { lastMove = e.timeStamp; }, { passive: true }); canvas.addEventListener('pointerup', lift); canvas.addEventListener('pointercancel', lift); canvas.addEventListener('contextmenu', e => e.preventDefault());
  const grab = () => { idle = -6; if (tween?.intro) skipIntro(); else if (tween) { tween = null; sync(); } vel = [0, 0]; };
  canvas.addEventListener('wheel', e => { e.preventDefault(); grab(); zoomBy(exp(clamp(e.deltaY, -120, 120) * .0016), ...middle(e.clientX, e.clientY)); }, { passive: false });
  canvas.addEventListener('keydown', e => { const m = { ArrowLeft: [60, 0], ArrowRight: [-60, 0], ArrowUp: [0, 60], ArrowDown: [0, -60] }[e.key]; if (m) { grab(); drag(...m); } else if (e.key === '+' || e.key === '=') zoom(.75); else if (e.key === '-') zoom(1.33); else if (e.key === '0') overview(900, 1); else return; e.preventDefault(); });
  function zoom(f) { if (tween && !tween.intro) { const t = tween; tween = null; camera.position.copy(t.p1); target.copy(t.t1); } grab(); zoomBy(f); }
  function find(nx, ny) {
    ray.setFromCamera(new THREE.Vector2(nx, ny), camera); let best = Infinity, who = null; const o = ray.ray.origin;
    const test = (w, x, y, z, hx, h, hz) => { box3.min.set(x - hx, y, z - hz); box3.max.set(x + hx, y + h, z + hz); if (ray.ray.intersectBox(box3, hit)) { const d = hit.distanceTo(o); if (d < best) { best = d; who = w; } } };
    for (const b of B.values()) { const r = SHAPES[b.it.shape].w * b.tk * .46; test(b.it.id, b.tx, b.ty, b.tz, r, topOf(b), r); }
    const L = n => ({ landmark: n }); test(L('hall'), -2.75, RY, RZ + .42, 1.4, 1.75, .6); test(L('court'), 3.6, 0, .02, 1.35, .75, .8); test(L('peach'), 4.3, shelfY(3), shelfZ(3) - .75, .55, 3, .55); test(L('wheel'), 3.35, RY, RZ + .45, 1.1, 2.3, .3); test(L('blimp'), blimpPos.x, blimpPos.y - .4, blimpPos.z, 1.1, .8, .5);
    if (produce.at) test(L('produce'), produce.at[0], produce.at[1] - .05, produce.at[2], .42, .55, .28);
    return who;
  }
  function pick(nx, ny) { const who = find(nx, ny); if (who?.landmark) { if (who.landmark === 'produce') produce.hop = 1; if (who.landmark === 'hall') stolenTo = stolenTo ? 0 : 1; onLandmark(who.landmark, { shots: rally.n, stolen: stolenTo }); } else onPick(who); return who;
  }

  // ---------- opening ----------
  let introDone = null;
  function rise(stagger) { started = true; const t = U.time.value; for (const b of B.values()) b.born = t + (stagger ? .5 + b.it.s * .62 + (b.tx + 5) * .07 + hash(b.it.id) * .25 : 0); dirty = true; }
  function intro() {
    if (calm) { rise(false); overview(1); return Promise.resolve(); }
    target.set(-1, .9, -.6); camera.position.set(-4.4, 1.5, 5.6); rise(true); const c = [new THREE.Vector3(-4.4, 1.5, 5.6), new THREE.Vector3(3.4, 3.0, 7.4), new THREE.Vector3(10.5, 8, 9), new THREE.Vector3(8.5, 14.5, 17), home.p.clone()], g = [new THREE.Vector3(-1, .9, -.6), new THREE.Vector3(1.2, 1.6, -2), new THREE.Vector3(0, 4.6, -6.5), new THREE.Vector3(0, 6.5, -9), home.t.clone()];
    tween = { intro: true, at: 0, ms: 6800, cp: new THREE.CatmullRomCurve3(c), ct: new THREE.CatmullRomCurve3(g), ease: t => t < .5 ? 2 * t * t : 1 - (2 - 2 * t) ** 2 / 2 }; return new Promise(r => introDone = r);
  }
  function skipIntro() { rise(false); tween = null; overview(700, 1); introDone?.(); introDone = null; }

  // ---------- loop ----------
  let last = 0, running = true;
  function step(dt) {
    U.time.value += dt; const t = U.time.value;
    dimAll = lerp(dimAll, lit ? .85 : 0, 1 - exp(-dt * 5)); move(t, dt);
    if (dirty) { const m = buildings(dt); shadowIn++; if (shadowIn % 5 === 1 || !m) renderer.shadowMap.needsUpdate = true; if (!m) dirty = false; }
    else if (!calm && build.crane.n) { let i = 0; const im = build.crane.meshes[0].instanceMatrix; for (const b of B.values()) if (b.it.qty <= 0 && b.cr && i < build.crane.n) { const c = b.cr; im.array.set(mat(c[0], c[1], c[2], c[3], c[4], c[5], 2.6 + sin(t * .25 + c[6] * 6) * .7).elements, i++ * 16); } im.clearUpdateRanges(); im.addUpdateRange(0, i * 16); im.needsUpdate = true; }
    beamOn = lerp(beamOn, beams.count ? 1 : 0, 1 - exp(-dt * 3)); beamM.uniforms.on.value = beamOn; if (road) roadM.uniforms.head.value = min(road.len + 6, roadM.uniforms.head.value + dt * max(7, road.len / 3.2));
    if (ring.visible) ringM.opacity = .7 + .3 * sin(t * 4);
    if (tween) { tween.at += dt * 1000; const u = clamp(tween.at / tween.ms), e = tween.ease(u); if (tween.intro) { tween.cp.getPoint(e, camera.position); tween.ct.getPoint(e, target); } else { target.lerpVectors(tween.t0, tween.t1, e); camera.position.lerpVectors(tween.p0, tween.p1, e); } camera.lookAt(target); if (u >= 1) { const i = tween.intro; tween = null; sync(); if (i) { introDone?.(); introDone = null; } } }
    else {
      idle += dt; if (!fingers.size && (abs(vel[0]) + abs(vel[1]) > 12)) { drag(vel[0] * dt, vel[1] * dt); const q = exp(-dt * 4.2); vel = [vel[0] * q, vel[1] * q]; }
      if (!calm && !carry && idle > 3 && !selected && rig.d > home.d * .9) goal.az += min(1, (idle - 3) / 3) * sin(t * .22) * .066 * dt;
      if (carry?.on) { const [x, y] = finger, was = goal.s + goal.x, edge = (v, a, b) => clamp((v - a) / (b - a)); goal.s = clamp(goal.s + dt * 2.2 * (edge(y, 190, 95) - edge(y, H - 250, H - 150)), 0, 4.4); goal.x += dt * 5 * (edge(x, W - 60, W - 14) - edge(x, 60, 14)); limit(); if (abs(goal.s - rig.s) + abs(goal.x - rig.x) + abs(goal.d - rig.d) > .004) drift(); }
      const f = 1 - exp(-dt * (fingers.size && !carry ? 26 : 13)); for (const k of KEYS) rig[k] = lerp(rig[k], goal[k], f);
      target.set(rig.x, rig.s * STEP + LIFT + rig.up, -rig.s * DEPTH); camera.position.set(sin(rig.az) * cos(rig.el), sin(rig.el), cos(rig.az) * cos(rig.el)).multiplyScalar(rig.d).add(target); camera.lookAt(target);
    }
    const near = camera.position.distanceTo(target) < home.d * .7 && !tween?.intro ? Math.round(clamp(-target.z / DEPTH, 0, 5)) : -1; if (near !== shelfNow) onShelf(shelfNow = near);
    sky.position.copy(camera.position);
    shift = lerp(shift, shiftTo || (W / H > 1.1 ? 10 : rest), 1 - exp(-dt * 7)); side = lerp(side, shiftTo || W / H > 1.1 ? 0 : 20, 1 - exp(-dt * 7)); camera.setViewOffset(W, H, side, shift, W, H);
    tilt = lerp(tilt, tween?.intro && tween.at < tween.ms * .7 ? .8 : 0, .06); if (tilt < .01) tilt = 0; lens.uniforms.tilt.value = tilt * ratio; camera.updateMatrixWorld(); onFrame(dt, tween?.intro ? 'intro' : carry ? 'busy' : selected || lit ? 'busy' : shelfNow < 0 ? 'home' : 'shelf', shelfNow);
  }
  let beat = 16.7, turn = 0, even = 1 / 60, late = 0, seen = 0, good = 0, ceiling = 1;
  function loop(now) {
    if (!running) return; requestAnimationFrame(loop); if (document.hidden) { last = now; return; }
    // on a 120 Hz screen draw every second refresh: a steady 60 looks smoother than an uneven 90
    const tick = now - lastTick; lastTick = now; if (tick > 2 && tick < 60) beat = lerp(beat, tick, tick < beat ? .2 : .004); const every = beat < 10.2 ? tier > 1 ? 4 : 2 : tier > 1 ? 2 : 1; turn = (turn + 1) % every; if (turn) return;
    const raw = now - last; last = now; const want = beat * every; if (raw > 400) return;
    even = abs(raw / 1000 - even) < .012 ? lerp(even, raw / 1000, .12) : min(.05, raw / 1000); step(even); draw();
    if (dirty && !tween) return; seen++; if (raw > want * 1.45) late++;
    if (seen >= 36) { const f = late / seen; seen = late = 0;
      if (f > .14 && picture !== 'sharp') { good = 0; const was = scale; if (f > .3 && scale <= .621 && tier < 2) { setTier(tier + 1); onScale(scale + tier); } scale = max(picture === 'smooth' ? .55 : .62, scale * (f > .5 ? .82 : .91)); if (was !== scale) { ceiling = was; onScale(scale); } }
      else if (f < .03 && scale < 1 && ++good > 14) { good = 0; const n = min(1, scale * 1.05); if (n < ceiling * .97 || (ceiling = min(1, ceiling * 1.01), false)) { scale = n; onScale(scale); } } }
  }
  let lastTick = 0;
  if (startScale > 1.5) setTier(1);
  drawSigns(); setBanner('Now serving Atlanta');
  return {
    setItems, focus, overview, highlight, route, intro, setBanner, relabel: items => { drawSigns(); setBanner(bannerText); drawAtlas(items); dirty = true; },
    overTag(e, go, id) { tagTap = go; tagId = id; canvas.dispatchEvent(new PointerEvent('pointerdown', e)); },
    at(key, out) { // where a name tag belongs on screen
      if (typeof key === 'number') V.set(signX[key], shelfY(key) + .30, shelfZ(key) + 1.85); else { const b = B.get(key); if (!b) return false; V.set(b.tx, b.ty + topOf(b) + .12, b.tz); }
      V.project(camera); out[0] = (V.x + 1) / 2 * W; out[1] = (1 - V.y) / 2 * H; return true; },
    carry(id) { carry = id ? { id, on: false } : null; if (id) { selected = null; this.goShelf(B.get(id).it.s); } }, drop: () => setDown(false),
    look(t, d, az, el) { const q = new THREE.Vector3(...t); fly(q, from(q, d, az, el), 1); }, count() { let t = 0, c = 0; scene.traverseVisible(o => { if (!o.geometry) return; const n = o.isInstancedMesh ? o.count : 1; if (n) { c++; t += (o.geometry.index?.count ?? o.geometry.attributes.position.count) / 3 * n; } }); return { triangles: Math.round(t), draws: c }; },
    groups() { const g = new Map(); scene.traverseVisible(o => { if (!o.geometry) return; const m = o.material, n = m === PLAINM ? 'welded' : m === RICHM ? 'rich' : m === streetM ? 'streets' : m === wallM ? 'walls' : o === sky ? 'sky' : m.customProgramCacheKey() === 'glass' ? 'glass' : m.isMeshStandardMaterial ? 'pools' : m.transparent ? 'clear' + o.renderOrder : 'o' + o.renderOrder; if (!g.has(n)) g.set(n, { n, o: [] }); g.get(n).o.push(o); }); return [...g.values()]; },
    tally() { const r = []; for (const m of statics) r.push([m.geometry.index.count / 3, m.name, 1]); for (const [n, p] of [...Object.entries(build), ...Object.entries(movers)]) for (const m of p.meshes) r.push([Math.round(m.geometry.index.count / 3 * p.n), n, p.n]); return r.sort((a, b) => b[0] - a[0]).slice(0, 34).map(a => a.join(' ')).join(' | '); },
    shift: px => { shiftTo = px; }, start() { running = true; last = performance.now(); requestAnimationFrame(loop); }, stop() { running = false; }, step(dt, n = 1) { for (let i = 0; i < n; i++) step(dt); }, render() { renderer.shadowMap.needsUpdate = true; draw(); }, draw, pick, info: () => renderer.info, where: id => { const b = B.get(id); if (!b) return null; const v = new THREE.Vector3(b.tx, b.ty + topOf(b) / 2, b.tz).project(camera); return [(v.x + 1) / 2 * W, (1 - v.y) / 2 * H]; }, cam: (p, t) => { tween = null; camera.position.set(...p); target.set(...t); sync(); idle = -99; }, goShelf, remember, back: goBack, zoom, setPicture, state: () => ({ ...rig, home: home.d, shelf: shelfNow, ratio, scale, tier, beat, glow, tween: !!tween })
  };
}
