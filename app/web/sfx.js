// Smart Compound sound effects: every sound is synthesised with Web Audio (no audio files).
// Used by the Flutter app (index.html) and by the 3D pages (three/*.html).
// Browsers only allow audio after the user has tapped, which is when we play.
(function () {
  const KEY = 'sc_sfx_muted';
  let ctx = null, master = null, noiseBuf = null;

  function isMuted() { try { return localStorage.getItem(KEY) === '1'; } catch (e) { return false; } }
  function setMuted(on) { try { localStorage.setItem(KEY, on ? '1' : '0'); } catch (e) { /* private mode */ } }

  function audio() {
    if (!ctx) {
      const C = window.AudioContext || window.webkitAudioContext;
      if (!C) return null;
      ctx = new C();
      master = ctx.createGain();
      master.gain.value = 0.55;
      master.connect(ctx.destination);
      noiseBuf = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate);
      const d = noiseBuf.getChannelData(0);
      for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    }
    if (ctx.state === 'suspended') ctx.resume();
    return ctx;
  }

  function env(at, dur, peak, attack) {
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, at);
    g.gain.exponentialRampToValueAtTime(peak, at + attack);
    g.gain.exponentialRampToValueAtTime(0.0001, at + dur);
    g.connect(master);
    return g;
  }

  // Oscillator note with optional pitch glide.
  function tone(delay, dur, freq, { type = 'sine', gain = 0.2, attack = 0.005, to = null } = {}) {
    const at = ctx.currentTime + delay;
    const o = ctx.createOscillator();
    o.type = type;
    o.frequency.setValueAtTime(freq, at);
    if (to) o.frequency.exponentialRampToValueAtTime(to, at + dur);
    o.connect(env(at, dur, gain, attack));
    o.start(at);
    o.stop(at + dur + 0.02);
  }

  // Filtered noise: clicks, swishes, airflow.
  function noise(delay, dur, { gain = 0.2, attack = 0.004, type = 'bandpass', freq = 1000, to = null, q = 1 } = {}) {
    const at = ctx.currentTime + delay;
    const src = ctx.createBufferSource();
    src.buffer = noiseBuf;
    src.loop = true;
    const f = ctx.createBiquadFilter();
    f.type = type;
    f.Q.value = q;
    f.frequency.setValueAtTime(freq, at);
    if (to) f.frequency.exponentialRampToValueAtTime(to, at + dur);
    src.connect(f);
    f.connect(env(at, dur, gain, attack));
    src.start(at, Math.random() * 0.5);
    src.stop(at + dur + 0.02);
  }

  const tick = (delay, pitch) => {
    noise(delay, 0.03, { freq: 3200 * pitch, q: 2.5, gain: 0.5 });
    tone(delay, 0.015, 1800 * pitch, { type: 'square', gain: 0.05 });
  };

  const SOUNDS = {
    light_on: () => { tick(0, 1.25); tone(0.01, 0.12, 2400, { gain: 0.025 }); },
    light_off: () => tick(0, 0.8),
    toggle_on: () => tick(0, 1.15),
    toggle_off: () => tick(0, 0.85),
    lock: () => {                       // bolt shoots home, keypad confirms with descending beeps
      tick(0, 0.9);
      tone(0.02, 0.14, 150, { to: 80, gain: 0.45 });
      tone(0.18, 0.07, 1320, { type: 'square', gain: 0.05 });
      tone(0.28, 0.09, 990, { type: 'square', gain: 0.05 });
    },
    unlock: () => {
      tone(0, 0.07, 990, { type: 'square', gain: 0.05 });
      tone(0.1, 0.09, 1320, { type: 'square', gain: 0.05 });
      tick(0.2, 1);
      tone(0.22, 0.12, 190, { to: 120, gain: 0.35 });
    },
    slide_open: () => { noise(0, 0.5, { freq: 500, to: 1600, q: 0.8, gain: 0.22, attack: 0.08 }); tick(0.48, 0.7); },
    slide_close: () => { noise(0, 0.5, { freq: 1600, to: 500, q: 0.8, gain: 0.22, attack: 0.08 }); tick(0.48, 0.6); },
    curtain: () => {
      noise(0, 0.6, { freq: 900, to: 1500, q: 0.5, gain: 0.14, attack: 0.15 });
      noise(0.15, 0.5, { freq: 1300, to: 800, q: 0.5, gain: 0.08, attack: 0.15 });
    },
    ac_on: () => {
      tone(0, 0.08, 1760, { gain: 0.1 });
      noise(0.1, 1.4, { type: 'lowpass', freq: 300, to: 1100, q: 0.4, gain: 0.12, attack: 0.5 });
    },
    ac_off: () => { tone(0, 0.08, 1320, { gain: 0.1 }); tone(0.11, 0.1, 990, { gain: 0.1 }); },
    tv_on: () => {
      tone(0, 0.6, 523, { gain: 0.08, attack: 0.03 });
      tone(0.05, 0.6, 784, { gain: 0.07, attack: 0.03 });
      tone(0.12, 0.7, 1046, { gain: 0.06, attack: 0.03 });
    },
    tv_off: () => tone(0, 0.18, 900, { to: 120, gain: 0.12 }),
    temp: () => tone(0, 0.05, 1500, { gain: 0.08 }),
    tap: () => tone(0, 0.08, 720, { to: 360, gain: 0.18 }),
    whoosh: () => noise(0, 0.8, { freq: 250, to: 1600, q: 0.7, gain: 0.18, attack: 0.3 }),
    night: () => { tone(0, 0.6, 880, { to: 440, gain: 0.05, attack: 0.05 }); noise(0, 0.6, { freq: 1200, to: 400, q: 0.6, gain: 0.08, attack: 0.1 }); },
    day: () => { tone(0, 0.6, 440, { to: 880, gain: 0.05, attack: 0.05 }); noise(0, 0.6, { freq: 400, to: 1200, q: 0.6, gain: 0.08, attack: 0.1 }); },
    scan: () => tone(0, 0.06, 2300, { gain: 0.08 }),
    granted: () => { tone(0, 0.18, 880, { type: 'triangle', gain: 0.22 }); tone(0.12, 0.35, 1318, { type: 'triangle', gain: 0.22 }); },
    denied: () => {
      tone(0, 0.13, 155, { type: 'square', gain: 0.1 });
      tone(0.18, 0.2, 140, { type: 'square', gain: 0.1 });
    },
    success: () => {
      tone(0, 0.14, 784, { type: 'triangle', gain: 0.18 });
      tone(0.1, 0.14, 988, { type: 'triangle', gain: 0.18 });
      tone(0.2, 0.4, 1318, { type: 'triangle', gain: 0.18 });
    },
    notify: () => {                      // two-tone doorbell
      tone(0, 0.6, 1318, { type: 'triangle', gain: 0.2 });
      tone(0.28, 0.8, 1046, { type: 'triangle', gain: 0.2 });
    },
    error: () => tone(0, 0.18, 330, { to: 220, type: 'triangle', gain: 0.14 }),
    chime: () => {                       // announcement: soft three-note chime
      tone(0, 0.5, 1046, { type: 'sine', gain: 0.12 });
      tone(0.14, 0.5, 1318, { type: 'sine', gain: 0.12 });
      tone(0.28, 0.8, 1568, { type: 'sine', gain: 0.12 });
    },
    siren: () => {                       // emergency: two-tone wail (~1.6 s)
      tone(0, 0.8, 660, { to: 990, type: 'sawtooth', gain: 0.07, attack: 0.05 });
      tone(0.8, 0.8, 990, { to: 660, type: 'sawtooth', gain: 0.07, attack: 0.02 });
    },
  };
  // Safety alarms must be heard even when effects are muted.
  const ALWAYS = new Set(['siren']);

  // Apartment device -> sound, shared by the 3D scene and the app's switches.
  function forDevice(key, value) {
    if (key.startsWith('light_')) return value ? 'light_on' : 'light_off';
    switch (key) {
      case 'door_locked': return value ? 'lock' : 'unlock';
      case 'window_open': return value ? 'slide_open' : 'slide_close';
      case 'curtains_open': return 'curtain';
      case 'ac_on': return value ? 'ac_on' : 'ac_off';
      case 'tv_on': return value ? 'tv_on' : 'tv_off';
      case 'ac_temp': return 'temp';
      default: return value ? 'toggle_on' : 'toggle_off';
    }
  }

  function play(name) {
    if ((isMuted() && !ALWAYS.has(name)) || !SOUNDS[name]) return;
    try { if (audio()) SOUNDS[name](); } catch (e) { console.warn('sfx', name, e); }   // decoration only: never break the app
  }

  window.sfx = { play, forDevice, isMuted, setMuted, names: Object.keys(SOUNDS), state: () => (ctx ? ctx.state : 'none') };
  // Flat globals for the Flutter side (dart:js_interop).
  window.sfxPlay = play;
  window.sfxDevice = (key, value) => play(forDevice(key, value));
  window.sfxMuted = isMuted;
  window.sfxSetMuted = setMuted;
})();
