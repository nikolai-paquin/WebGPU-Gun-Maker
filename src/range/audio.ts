/** Procedural WebAudio sound effects: no audio files needed. */
export class Sfx {
  private ctx: AudioContext | null = null;
  private master!: GainNode;
  private noise!: AudioBuffer;

  private ensure(): AudioContext | null {
    if (this.ctx) { if (this.ctx.state === 'suspended') this.ctx.resume(); return this.ctx; }
    try {
      const ctx = new AudioContext();
      this.master = ctx.createGain();
      this.master.gain.value = 0.5;
      const comp = ctx.createDynamicsCompressor();
      this.master.connect(comp).connect(ctx.destination);
      this.noise = ctx.createBuffer(1, ctx.sampleRate * 1.5, ctx.sampleRate);
      const d = this.noise.getChannelData(0);
      for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
      this.ctx = ctx;
    } catch { this.ctx = null; }
    return this.ctx;
  }

  unlock(): void { this.ensure(); }

  private burst(o: { gain: number; decay: number; type: BiquadFilterType; f0: number; f1?: number; q?: number; delay?: number }): void {
    const ctx = this.ensure(); if (!ctx) return;
    const t = ctx.currentTime + (o.delay ?? 0);
    const src = ctx.createBufferSource();
    src.buffer = this.noise;
    src.loopStart = Math.random(); src.loop = true;
    const f = ctx.createBiquadFilter();
    f.type = o.type; f.Q.value = o.q ?? 0.7;
    f.frequency.setValueAtTime(o.f0, t);
    if (o.f1) f.frequency.exponentialRampToValueAtTime(o.f1, t + o.decay);
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(o.gain, t + 0.002);
    g.gain.exponentialRampToValueAtTime(0.0001, t + o.decay);
    src.connect(f).connect(g).connect(this.master);
    src.start(t, Math.random()); src.stop(t + o.decay + 0.05);
  }

  private tone(o: { gain: number; decay: number; f0: number; f1?: number; type?: OscillatorType; delay?: number }): void {
    const ctx = this.ensure(); if (!ctx) return;
    const t = ctx.currentTime + (o.delay ?? 0);
    const osc = ctx.createOscillator();
    osc.type = o.type ?? 'sine';
    osc.frequency.setValueAtTime(o.f0, t);
    if (o.f1) osc.frequency.exponentialRampToValueAtTime(o.f1, t + o.decay);
    const g = ctx.createGain();
    g.gain.setValueAtTime(o.gain, t);
    g.gain.exponentialRampToValueAtTime(0.0001, t + o.decay);
    osc.connect(g).connect(this.master);
    osc.start(t); osc.stop(t + o.decay + 0.05);
  }

  shot(kind: string, suppressed: boolean, loudness: number): void {
    const L = Math.max(0.15, Math.min(1.4, loudness));
    // size of the report: longer, lower and louder for bigger cartridges
    const big = ({ pistol: 1.0, smg: 0.9, rifle: 1.25, magnum: 1.45, sniper: 1.6, shotgun: 1.75, heavy: 2.3 } as Record<string, number>)[kind] ?? 1.2;
    if (!suppressed && big > 1.4) {   // heavy calibres: deep boom and a long rolling echo
      this.tone({ gain: 1.0 * L, decay: 0.2 * big, f0: kind === 'heavy' ? 95 : 130, f1: 32 });
      this.burst({ gain: 0.3 * L, decay: 0.9 * big, type: 'lowpass', f0: 900, f1: 140, delay: 0.05 });
    }
    if (suppressed) {
      this.burst({ gain: 0.5 * L + 0.15, decay: 0.09, type: 'lowpass', f0: 1800, f1: 500 });
      this.burst({ gain: 0.25, decay: 0.03, type: 'bandpass', f0: 3200, q: 3 });           // action clack
      this.tone({ gain: 0.25 * L, decay: 0.06, f0: 140, f1: 60 });
      this.burst({ gain: 0.06, decay: 0.3, type: 'lowpass', f0: 900, f1: 300, delay: 0.02 });
      return;
    }
    this.burst({ gain: 1.0 * L * big, decay: 0.13 * big, type: 'lowpass', f0: 7000, f1: 700 });   // blast
    this.burst({ gain: 0.6 * L, decay: 0.02, type: 'highpass', f0: 3500 });                         // crack
    this.tone({ gain: 0.9 * L * Math.min(big, 1.5), decay: 0.11 * big, f0: big > 1.2 ? 170 : 210, f1: 45 }); // thump
    this.burst({ gain: 0.16 * L * big, decay: 0.7 * big, type: 'lowpass', f0: 1500, f1: 250, delay: 0.03 }); // tail
  }

  /** v4 weapons that are not a gunshot. */
  special(kind: string, loudness = 1): void {
    const L = Math.max(0.15, Math.min(1.4, loudness));
    if (kind === 'launcher') { this.tone({ gain: 0.9 * L, decay: 0.22, f0: 150, f1: 48 }); this.burst({ gain: 0.5 * L, decay: 0.18, type: 'lowpass', f0: 1400, f1: 300 }); }
    else if (kind === 'rocket') { this.burst({ gain: 0.9 * L, decay: 0.9, type: 'bandpass', f0: 2200, f1: 500, q: 0.6 }); this.tone({ gain: 0.7 * L, decay: 0.35, f0: 120, f1: 40 }); }
    else if (kind === 'energy') { this.tone({ gain: 0.45 * L, decay: 0.16, f0: 1900, f1: 320, type: 'sawtooth' }); this.burst({ gain: 0.2 * L, decay: 0.08, type: 'highpass', f0: 4000 }); }
    else if (kind === 'plasma') { this.tone({ gain: 0.5 * L, decay: 0.3, f0: 620, f1: 110, type: 'square' }); this.burst({ gain: 0.3 * L, decay: 0.25, type: 'bandpass', f0: 900, f1: 300, q: 2 }); }
    else if (kind === 'rail') { this.tone({ gain: 0.9 * L, decay: 0.5, f0: 2600, f1: 60, type: 'sawtooth' }); this.burst({ gain: 0.9 * L, decay: 0.35, type: 'highpass', f0: 2500 }); this.tone({ gain: 1.0 * L, decay: 0.4, f0: 110, f1: 30 }); }
    else if (kind === 'bow') { this.tone({ gain: 0.35, decay: 0.12, f0: 240, f1: 120, type: 'triangle' }); this.burst({ gain: 0.25, decay: 0.06, type: 'bandpass', f0: 1800, q: 2 }); }
    else if (kind === 'flame') { this.burst({ gain: 0.22 * L, decay: 0.16, type: 'bandpass', f0: 700, f1: 400, q: 0.5 }); }
    else if (kind === 'swing') { this.burst({ gain: 0.3, decay: 0.2, type: 'bandpass', f0: 500, f1: 1600, q: 1.2 }); }
  }
  /** A rising whine while a weapon charges or spins up. */
  charge(seconds: number): void { this.tone({ gain: 0.18, decay: seconds + 0.1, f0: 180, f1: 1400, type: 'sawtooth' }); }
  /** An explosion `dist` metres away. */
  boom(size: number, dist: number): void {
    const d = Math.min(1.2, dist / 343), g = Math.max(0.25, Math.min(1.3, 1.4 - dist / 120)) * size;
    this.tone({ gain: 1.0 * g, decay: 0.55, f0: 110, f1: 28, delay: d });
    this.burst({ gain: 1.0 * g, decay: 0.3, type: 'lowpass', f0: 5000, f1: 300, delay: d });
    this.burst({ gain: 0.35 * g, decay: 1.6, type: 'lowpass', f0: 900, f1: 120, delay: d + 0.06 });
  }

  ding(size = 1): void {
    const f = 1900 / size;
    this.tone({ gain: 0.22, decay: 0.9, f0: f });
    this.tone({ gain: 0.12, decay: 0.6, f0: f * 2.76 });
    this.tone({ gain: 0.07, decay: 0.35, f0: f * 5.4 });
    this.burst({ gain: 0.2, decay: 0.02, type: 'highpass', f0: 4000 });
  }
  thud(): void { this.burst({ gain: 0.18, decay: 0.05, type: 'lowpass', f0: 900, f1: 200 }); }
  click(): void { this.burst({ gain: 0.2, decay: 0.02, type: 'bandpass', f0: 2600, q: 4 }); }
  magOut(): void { this.burst({ gain: 0.25, decay: 0.05, type: 'bandpass', f0: 1400, q: 2 }); this.burst({ gain: 0.12, decay: 0.08, type: 'lowpass', f0: 600, delay: 0.05 }); }
  magIn(): void { this.burst({ gain: 0.3, decay: 0.04, type: 'bandpass', f0: 1100, q: 2 }); this.burst({ gain: 0.2, decay: 0.03, type: 'bandpass', f0: 2400, q: 3, delay: 0.05 }); }
  pump(back: boolean): void {
    this.burst({ gain: 0.34, decay: 0.06, type: 'bandpass', f0: back ? 900 : 1250, q: 1.6 });
    this.burst({ gain: 0.26, decay: 0.035, type: 'bandpass', f0: back ? 2100 : 2700, q: 3, delay: 0.035 });
    this.tone({ gain: 0.12, decay: 0.05, f0: back ? 160 : 210, f1: 90 });
  }
  boltAction(open: boolean): void {
    this.burst({ gain: 0.3, decay: 0.035, type: 'bandpass', f0: open ? 2300 : 1700, q: 3 });
    this.burst({ gain: 0.26, decay: 0.07, type: 'bandpass', f0: open ? 1000 : 1300, q: 1.8, delay: open ? 0.05 : 0.0 });
  }
  shell(): void { this.burst({ gain: 0.22, decay: 0.03, type: 'bandpass', f0: 1500, q: 2.5 }); this.burst({ gain: 0.16, decay: 0.05, type: 'lowpass', f0: 700, delay: 0.03 }); }
  rack(): void { this.burst({ gain: 0.28, decay: 0.05, type: 'bandpass', f0: 1900, q: 2.5 }); this.burst({ gain: 0.3, decay: 0.04, type: 'bandpass', f0: 2500, q: 3, delay: 0.11 }); }
}
