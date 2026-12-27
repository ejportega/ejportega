// Every sound in the room is made here, live. There are no audio files.
function makeRoomSounds(ctx, out) {
  const now = () => ctx.currentTime + 0.01;
  const rand = (a, b) => a + Math.random() * (b - a);

  // everything goes through one small, soft room
  const mix = ctx.createGain(), wet = ctx.createGain(), room = ctx.createConvolver(), glue = ctx.createDynamicsCompressor();
  const tail = ctx.createBuffer(2, ctx.sampleRate * 0.9, ctx.sampleRate);
  for (let c = 0; c < 2; c++) {
    const d = tail.getChannelData(c);
    for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / d.length) ** 4;
  }
  room.buffer = tail; wet.gain.value = 0.22; mix.gain.value = 0.8; glue.threshold.value = -16; glue.ratio.value = 4;
  mix.connect(glue); mix.connect(room); room.connect(wet); wet.connect(glue); glue.connect(out);

  const noise = ctx.createBuffer(1, ctx.sampleRate * 3, ctx.sampleRate);
  { const d = noise.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; }

  // points are [seconds, level]
  function env(points, t) {
    const g = ctx.createGain(); g.gain.setValueAtTime(0, t);
    for (const [at, v] of points) g.gain.linearRampToValueAtTime(v, t + at);
    g.connect(mix); return g;
  }
  function filter(type, freq, q = 1) { const f = ctx.createBiquadFilter(); f.type = type; f.frequency.value = freq; f.Q.value = q; return f; }
  function chain(...nodes) { nodes.reduce((a, b) => (a.connect(b), b)); }
  function osc(type, freq, t, len) { const o = ctx.createOscillator(); o.type = type; o.frequency.setValueAtTime(freq, t); o.start(t); o.stop(t + len); return o; }
  function hiss(t, len) { const s = ctx.createBufferSource(); s.buffer = noise; s.loop = true; s.start(t, rand(0, 2)); s.stop(t + len); return s; }

  function tick(t, freq, level, len = 0.03) { chain(hiss(t, len + 0.02), filter("bandpass", freq, 2.5), env([[0.001, level], [len, 0]], t)); }
  function bell(t, freq, level, len = 1.2) {
    for (const [m, l] of [[1, 1], [2.01, 0.35], [3.98, 0.12]]) chain(osc("sine", freq * m, t, len + 0.05), env([[0.004, level * l], [len * 0.25, level * l * 0.3], [len / Math.sqrt(m), 0]], t));
  }
  function glide(t, type, freqs, len, level) {
    const o = osc(type, freqs[0], t, len + 0.05); freqs.slice(1).forEach((f, i) => o.frequency.exponentialRampToValueAtTime(f, t + len * (i + 1) / (freqs.length - 1)));
    chain(o, env([[0.012, level], [len * 0.7, level * 0.8], [len, 0]], t));
  }

  function lampSwitch(on) { const t = now(); tick(t, on ? 2600 : 2000, 1.5, 0.018); tick(t + 0.045, on ? 1500 : 1100, 1.1, 0.035); chain(osc("sine", on ? 210 : 160, t + 0.045, 0.1), env([[0.002, 0.3], [0.08, 0]], t + 0.045)); }

  function neon(on) {
    const t = now(); tick(t, 1800, 0.9);
    if (!on) { glide(t, "triangle", [240, 90], 0.22, 0.22); return; }
    const buzz = env([[0.02, 0.5], [0.07, 0.5], [0.08, 0], [0.2, 0], [0.21, 0.6], [0.26, 0], [0.38, 0], [0.4, 0.55], [0.8, 0.26], [1.7, 0]], t);
    for (const f of [120, 240.7, 361]) chain(osc("sawtooth", f, t, 1.8), filter("bandpass", 900, 0.7), buzz);
    for (const d of [0.02, 0.21, 0.4]) tick(t + d, 5200, 0.5, 0.02);
    bell(t + 0.42, 880, 0.07, 0.9);
  }

  function rain() {
    const t = now(), body = env([[0.8, 0.2], [3.6, 0.2], [6, 0]], t);
    chain(hiss(t, 6.1), filter("highpass", 500), filter("lowpass", 5200), body);
    for (let i = 0; i < 70; i++) { const at = rand(0.3, 5.2); tick(t + at, rand(1800, 5600), rand(0.1, 0.4) * (at > 4 ? 0.5 : 1), rand(0.006, 0.02)); }
  }
  function sunrise() {
    const t = now();
    [220, 277.18, 329.63, 440, 554.37].forEach((f, i) => { for (const d of [-3, 3]) { const o = osc("triangle", f, t + i * 0.16, 4.2); o.detune.value = d; chain(o, filter("lowpass", 1500), env([[1.1, 0.055], [2.4, 0.045], [4.1, 0]], t + i * 0.16)); } });
    for (const [at, f] of [[0.9, 3100], [1.08, 3500], [1.24, 3250], [2.1, 3900], [2.24, 3500], [2.38, 4100], [3.2, 3000], [3.36, 3400]]) glide(t + at, "sine", [f, f * 1.18, f * 0.94], 0.09, 0.06);
  }

  function meow() {
    const t = now(), len = 0.72, o = osc("sawtooth", 430, t, len + 0.05), v = env([[0.06, 0.5], [0.3, 0.6], [len, 0]], t);
    o.frequency.linearRampToValueAtTime(690, t + 0.2); o.frequency.linearRampToValueAtTime(640, t + 0.4); o.frequency.linearRampToValueAtTime(400, t + len);
    for (const [a, b, c, q, l] of [[500, 1250, 600, 5, 1], [2300, 2700, 1500, 7, 0.5]]) {
      const f = filter("bandpass", a, q), g = ctx.createGain(); g.gain.value = l;
      f.frequency.setValueAtTime(a, t); f.frequency.linearRampToValueAtTime(b, t + 0.28); f.frequency.linearRampToValueAtTime(c, t + len); chain(o, f, g, v);
    }
  }
  function purr() {
    const t = now(), shake = ctx.createGain(), lfo = osc("sawtooth", 25, t, 2.9), depth = ctx.createGain(); shake.gain.value = 0.45; depth.gain.value = 0.45;
    lfo.frequency.setValueAtTime(22, t + 1.4); chain(lfo, depth); depth.connect(shake.gain);
    chain(hiss(t, 2.9), filter("bandpass", 320, 0.9), shake, env([[0.25, 1.5], [1.15, 1.3], [1.35, 0.35], [1.6, 1.3], [2.3, 1.0], [2.8, 0]], t));
  }

  function robot(on) {
    const t = now(), say = on ? [[880, 1320], [1320, 1175], [1175, 1760, 1650], [2093, 2637]] : [[1320, 1100], [880, 587]];
    say.forEach((f, i) => { glide(t + i * 0.13, "square", f, 0.1, 0.055); glide(t + i * 0.13, "sine", f, 0.11, 0.2); });
  }

  function hologram(on) { const t = now(), n = [440, 554.37, 659.25, 880, 1108.73, 1318.5]; (on ? n : [...n].reverse()).forEach((f, i) => bell(t + i * 0.075, f, 0.15, 1.3)); chain(hiss(t, 0.9), filter("bandpass", 6500, 3), env([[0.4, 0.09], [0.85, 0]], t)); }

  function computer(on) {
    const t = now(); tick(t, 1300, 1.3, 0.03);
    const f = filter("bandpass", on ? 160 : 900, 1.2), o = osc("sawtooth", on ? 45 : 170, t, 1.9), low = filter("lowpass", 700);
    f.frequency.setValueAtTime(on ? 160 : 900, t); f.frequency.exponentialRampToValueAtTime(on ? 1000 : 130, t + 1.3); o.frequency.exponentialRampToValueAtTime(on ? 170 : 40, t + 1.3);
    chain(hiss(t, 1.9), f, env([[0.15, on ? 0.35 : 0.5], [1.1, on ? 0.4 : 0.12], [1.8, 0]], t)); chain(o, low, env([[0.1, 0.09], [1.0, 0.06], [1.6, 0]], t));
    if (on) { bell(t + 0.5, 659.25, 0.12, 0.8); bell(t + 0.64, 880, 0.12, 1.1); }
  }

  function screen(on) {
    const t = now(); let at = 0;
    for (let i = 0; i < 7; i++) { tick(t + at, rand(2200, 3400), 0.9, 0.014); tick(t + at + 0.012, rand(700, 1000), 0.8, 0.03); at += rand(0.055, 0.1); }
    if (on) { bell(t + at + 0.05, 880, 0.13, 0.9); bell(t + at + 0.16, 1318.5, 0.13, 1.2); } else bell(t + at + 0.05, 659.25, 0.12, 0.7);
  }

  function network(on) { const t = now(); [0, 1, 2, 3].forEach((k) => { for (let i = 0; i < 3; i++) bell(t + k * 0.16 + i * 0.03, (on ? 330 * 1.5 ** k : 1114 / 1.5 ** k) * [1, 1.25, 1.5][i], 0.07, 0.5); }); }
  function servers(on) { const t = now(); for (let i = 0; i < 22; i++) tick(t + i * 0.034, rand(1500, 4200), rand(0.3, 0.7), 0.012); for (const [i, f] of (on ? [523.25, 783.99] : [783.99, 523.25]).entries()) bell(t + 0.78 + i * 0.11, f, 0.13, 0.8); }
  function chart(on) { const t = now(), n = on ? [392, 440, 415, 523.25, 587.33, 554.37, 659.25, 783.99] : [659.25, 523.25, 392]; n.forEach((f, i) => { tick(t + i * 0.07, 2600, 0.5, 0.012); bell(t + i * 0.07, f, 0.11, 0.35); }); }
  function pour(on) {
    const t = now(); if (!on) { bell(t, 1864, 0.12, 0.5); tick(t, 3000, 0.7, 0.02); return; }
    const f = filter("bandpass", 480, 3); f.frequency.setValueAtTime(480, t); f.frequency.linearRampToValueAtTime(1500, t + 1.2);
    chain(hiss(t, 1.4), f, env([[0.1, 0.55], [1.1, 0.5], [1.3, 0]], t));
    for (let i = 0; i < 16; i++) { const a = rand(0.05, 1.15), b = 420 + a * 520 + rand(-80, 80); glide(t + a, "sine", [b, b * 1.5], 0.045, 0.09); }
  }
  function bloom(notes) { return (on) => { const t = now(); (on ? notes : notes.slice(0, 3).reverse()).forEach((f, i) => { bell(t + i * 0.09, f, 0.12, 0.9); tick(t + i * 0.09, 4800, 0.12, 0.03); }); }; }
  function crickets(on) {
    const t = now(); if (!on) { chain(hiss(t, 0.5), filter("bandpass", 2400, 0.8), env([[0.12, 0.2], [0.45, 0]], t)); return; }
    for (let k = 0; k < 4; k++) for (let i = 0; i < 4; i++) glide(t + k * 0.55 + i * 0.05, "sine", [k % 2 ? 4500 : 4250, k % 2 ? 4600 : 4350], 0.035, 0.09);
    [659.25, 987.77, 1318.5].forEach((f, i) => bell(t + 0.2 + i * 0.4, f, 0.07, 1.6));
  }
  function pages(on) {
    const t = now(); for (let i = 0; i < (on ? 5 : 2); i++) { const f = filter("bandpass", 1800, 0.8); f.frequency.setValueAtTime(1500, t + i * 0.13); f.frequency.linearRampToValueAtTime(4200, t + i * 0.13 + 0.09); chain(hiss(t + i * 0.13, 0.13), f, env([[0.03, 0.6], [0.11, 0]], t + i * 0.13)); }
    if (on) [587.33, 880, 1174.66].forEach((f, i) => bell(t + 0.6 + i * 0.1, f, 0.09, 1.2)); else chain(osc("sine", 110, t + 0.26, 0.15), env([[0.004, 0.5], [0.13, 0]], t + 0.26));
  }
  function beatUp(on) {
    const t = now(); if (!on) { glide(t, "triangle", [330, 60], 0.45, 0.35); return; }
    const kick = (at) => { const o = osc("sine", 140, at, 0.25); o.frequency.exponentialRampToValueAtTime(45, at + 0.1); chain(o, env([[0.004, 0.5], [0.22, 0]], at)); };
    for (const k of [0, 0.5, 0.75, 1]) kick(t + k);
    for (const k of [0.25, 1.25]) chain(hiss(t + k, 0.16), filter("bandpass", 1800, 0.7), env([[0.003, 0.5], [0.14, 0]], t + k));
    for (let i = 0; i < 6; i++) tick(t + i * 0.25 + 0.125, 7000, 0.35, 0.03);
    [[0, [220, 261.63, 329.63]], [0.75, [174.61, 220, 261.63]], [1.25, [196, 246.94, 392]]].forEach(([at, notes]) => notes.forEach((f) => chain(osc("triangle", f, t + at, 0.7), env([[0.01, 0.1], [0.6, 0]], t + at))));
  }

  function drawer(on, inside) {
    const t = now(), f = filter("bandpass", 400, 1.2); f.frequency.setValueAtTime(on ? 320 : 620, t); f.frequency.linearRampToValueAtTime(on ? 620 : 320, t + 0.25);
    chain(hiss(t, 0.32), f, env([[0.03, 0.8], [0.22, 0.6], [0.28, 0]], t)); chain(osc("sine", on ? 130 : 95, t + 0.25, 0.14), env([[0.003, 0.55], [0.12, 0]], t + 0.25)); tick(t + 0.25, 900, 0.7, 0.03);
    if (on) inside(t + 0.36);
  }
  function quack(t) { for (const d of [0, 0.2]) { const v = env([[0.01, 0.6], [0.09, 0.45], [0.15, 0]], t + d), o = osc("sawtooth", 330, t + d, 0.17); o.frequency.linearRampToValueAtTime(230, t + d + 0.15); chain(o, filter("bandpass", 1250, 3), v); } }
  function coin(t) { bell(t, 987.77, 0.18, 0.15); bell(t + 0.08, 1318.5, 0.2, 1.1); }
  function mew(t) { const o = osc("sawtooth", 760, t, 0.4), f = filter("bandpass", 1500, 4); o.frequency.linearRampToValueAtTime(1080, t + 0.12); o.frequency.linearRampToValueAtTime(700, t + 0.36); chain(o, f, env([[0.04, 0.4], [0.2, 0.35], [0.36, 0]], t)); }

  // the speakers keep playing until they are clicked again
  let song;
  function tunes(on) {
    if (song) { clearInterval(song.timer); song.out.gain.setTargetAtTime(0, ctx.currentTime, 0.08); song = null; }
    if (!on) return;
    const out = ctx.createGain(), warm = filter("lowpass", 2600); out.gain.value = 0.75; warm.connect(out); out.connect(mix);
    const beat = 0.375, chords = [[174.61, 220, 261.63, 329.63], [164.81, 196, 246.94, 293.66], [146.83, 174.61, 220, 261.63], [130.81, 164.81, 196, 246.94]], tune = [659.25, 0, 587.33, 523.25, 0, 440, 523.25, 0];
    const play = (node, points, t) => { const g = ctx.createGain(); g.gain.setValueAtTime(0, t); for (const [a, v] of points) g.gain.linearRampToValueAtTime(v, t + a); chain(node, g, warm); };
    let step = 0, at = now() + 0.05;
    const fill = () => {
      // the page may have slept in the background, so never schedule into the past
      if (at < ctx.currentTime) at = now();
      for (; at < ctx.currentTime + 1.6; at += beat, step++) {
        const chord = chords[(step >> 3) % 4], s = step % 8, swing = s % 2 ? 0.05 : 0;
        if (s === 0 || s === 5) chord.forEach((f, i) => play(osc("triangle", f, at + i * 0.012, 2.1), [[0.02, s ? 0.05 : 0.09], [0.6, 0.045], [2, 0]], at + i * 0.012));
        if (s === 0 || s === 3) play(osc("sine", chord[0] / 2, at, 0.8), [[0.02, 0.28], [0.7, 0]], at);
        if (s === 0 || s === 5) { const k = osc("sine", 130, at, 0.25); k.frequency.exponentialRampToValueAtTime(46, at + 0.1); play(k, [[0.004, 0.6], [0.22, 0]], at); }
        if (s === 2 || s === 6) { const f = filter("bandpass", 1700, 0.7); chain(hiss(at, 0.16), f); play(f, [[0.003, 0.3], [0.14, 0]], at); }
        { const f = filter("highpass", 6500); chain(hiss(at + swing, 0.06), f); play(f, [[0.002, s % 2 ? 0.07 : 0.12], [0.04, 0]], at + swing); }
        if (tune[s] && (step >> 3) % 2) play(osc("sine", tune[s], at + swing, 0.7), [[0.01, 0.1], [0.6, 0]], at + swing);
      }
    };
    song = { out, timer: setInterval(fill, 300) }; fill();
  }

  // true means the switch has been clicked away from how the room starts
  return {
    neon: (x) => neon(!x), bulb: (x) => lampSwitch(!x), pc: (x) => computer(!x), sky: (x) => (x ? sunrise() : rain()),
    kitty: (x) => (x ? meow() : purr()), bot: robot, orb: hologram, mon: screen,
    wall: network, rack: servers, side: chart, mug: pour, fern: crickets, books: pages, me: beatUp, tunes,
    vine: bloom([523.25, 587.33, 659.25, 783.99, 880, 1046.5]), cactus: bloom([659.25, 830.61, 987.77, 1318.5]),
    top: (x) => drawer(x, quack), middle: (x) => drawer(x, coin), bottom: (x) => drawer(x, mew),
  };
}
