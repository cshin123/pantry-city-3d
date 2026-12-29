// Pantry City: sound. Three recordings (score.py plays them on sampled instruments) and no live synthesis, so a busy phone can't make it crackle.
const AT = {"first": 0.2544, "at": {"glass": [0.25, 1.4], "metal": [1.77, 1.0], "paper": [2.89, 0.7], "shake": [3.71, 0.6], "pour": [4.43, 1.2], "pop": [5.75, 0.7], "gone": [6.57, 1.6], "build": [8.29, 1.7], "open": [10.11, 0.6], "close": [10.83, 0.6], "tick": [11.55, 0.35], "ding0": [12.02, 1.5], "ding1": [13.64, 1.5], "ding2": [15.26, 1.5], "ding3": [16.88, 1.5], "ding4": [18.5, 1.5], "ding5": [20.12, 1.5], "road": [21.74, 1.9], "cook": [23.76, 2.6], "ask": [26.48, 1.0], "answer": [27.6, 1.4], "oops": [29.12, 0.9], "steal": [30.14, 1.6], "back": [31.86, 1.3], "horn": [33.28, 1.3], "crowd": [34.7, 2.4], "tennis": [37.22, 0.35], "rise": [37.69, 0.9]}, "pad": 0.1, "loop": 96.0};
const BY = { can: 'metal', tin: 'metal', jar: 'glass', canister: 'glass', bottle: 'glass', bear: 'pop', shaker: 'shake', tub: 'pop', box: 'paper', slim: 'paper', carton: 'paper', sack: 'paper' };
const USE = { shaker: 'shake', bottle: 'pour', carton: 'pour', bear: 'pour', can: 'metal', tin: 'metal' }, LADDER = [-12, -10, -8, -5, -3, 0, 2, 4, 7, 9, 12, 14, 16, 19];
export function makeSound(ac, { music = .7, effects = .8, files = {} } = {}) {
  const now = () => ac.currentTime, gain = (v, to) => { const g = ac.createGain(); g.gain.value = v; g.connect(to); return g; };
  const out = gain(.95, ac.destination), songs = gain(music, out), fxs = gain(effects, out), buf = {};
  let playing = false, song = null, lag = 0, lastRise = 0, live = 0;
  const ready = {}; for (const [k, f] of Object.entries(files)) ready[k] = (async () => {
    try { buf[k] = await ac.decodeAudioData(await f); if (k === 'fx') { const d = buf.fx.getChannelData(0); let i = 0; while (i < ac.sampleRate && Math.abs(d[i]) < .01) i++; lag = i / ac.sampleRate - AT.first; } if (k === 'music' && playing) begin(); } catch (e) { console.warn('No sound for ' + k, e?.message); }
  })();
  function begin(when = 0) {
    if (!buf.music || song) return; const s = ac.createBufferSource(), g = gain(0, songs); s.buffer = buf.music; s.loop = true; s.loopStart = AT.pad; s.loopEnd = AT.pad + AT.loop; s.connect(g);
    const t = Math.max(now() + .03, when); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(1, t + .6); s.start(t, AT.pad); song = { s, g };
  }
  function play(when) { if (playing) return; playing = true; begin(when); }
  function pause() { playing = false; if (!song) return; const { s, g } = song; song = null; const t = now(); g.gain.cancelScheduledValues(t); g.gain.setTargetAtTime(0, t, .06); s.stop(t + .4); }
  function hit(name, v = 1, rate = 1, pan = 0, t = now()) {
    const a = AT.at[name]; if (!a || !buf.fx || effects < .001 || live > 18) return; const s = ac.createBufferSource(); s.buffer = buf.fx; s.playbackRate.value = rate; let to = gain(v, fxs); if (pan && ac.createStereoPanner) { const p = ac.createStereoPanner(); p.pan.value = pan; p.connect(to); to = p; }
    s.connect(to); live++; s.onended = () => { live--; s.disconnect(); to.disconnect(); }; s.start(Math.max(t, now()), Math.max(0, a[0] + lag - .004), a[1]);
  }
  const F = {
    ding: s => hit('ding' + Math.max(0, Math.min(5, s ?? 2)), .8), tennis: v => hit('tennis', v, .95 + Math.random() * .12),
    rise(d) { const t = lastRise = Math.max(now(), lastRise + .05), n = LADDER[Math.max(0, Math.min(13, d.s * 2 + Math.round((d.x + 5) / 2.6)))]; hit('rise', .6, 2 ** (n / 12), Math.max(-.8, Math.min(.8, d.x / 6)), t); },
  };
  function film(T, from = 0) { if (!buf.film) return () => {}; const s = ac.createBufferSource(), g = gain(1, fxs); s.buffer = buf.film; s.connect(g); const t = Math.max(now(), T + from); s.start(t, Math.max(0, t - T)); return () => { g.gain.setTargetAtTime(0, now(), .05); s.stop(now() + .4); }; }
  return { ac, ready, play, pause, film, has: k => !!buf[k], fx: (name, d) => F[name] ? F[name](d) : hit(name), tap: shape => hit(BY[shape] || 'pop'), use: shape => hit(USE[shape] || 'paper'),
    set(m, e) { music = m; effects = e; songs.gain.setTargetAtTime(m, now(), .08); fxs.gain.setTargetAtTime(e, now(), .05); } };
}
