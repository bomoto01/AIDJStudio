"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Download, Play, RotateCcw, Square, Volume2, VolumeX } from "lucide-react";

type ChannelId = "kick" | "clap" | "snare" | "ch" | "oh" | "sub";

interface ChannelConfig {
  id: ChannelId;
  label: string;
  color: string;
  activeBg: string;
  defaultVol: number;
  steps: boolean[];
}

const NOTE_FREQ: Record<string, number> = {
  "C1 (33Hz)": 32.7,
  "D1 (37Hz)": 36.7,
  "E1 (41Hz)": 41.2,
  "F1 (44Hz)": 43.7,
  "G1 (49Hz)": 49.0,
  "A1 (55Hz)": 55.0,
  "A#1 (58Hz)": 58.3,
  "B1 (62Hz)": 61.7,
  "C2 (65Hz)": 65.4,
};

const mkSteps = (idxs: number[]) => Array.from({ length: 16 }, (_, i) => idxs.includes(i));

const PRESETS: Record<string, { bpm: number; swing: number; patterns: Record<ChannelId, number[]> }> = {
  "Vinahouse 140": {
    bpm: 140,
    swing: 0,
    patterns: {
      kick: [0, 4, 8, 12],
      clap: [4, 12],
      snare: [14, 15],
      ch: [1, 3, 5, 7, 9, 11, 13, 15],
      oh: [2, 6, 10, 14],
      sub: [2, 6, 10, 14],
    },
  },
  "MP x VH Club": {
    bpm: 138,
    swing: 6,
    patterns: {
      kick: [0, 4, 8, 12],
      clap: [4, 12],
      snare: [7, 15],
      ch: [1, 3, 5, 7, 9, 11, 13, 15],
      oh: [2, 6, 10, 14],
      sub: [2, 6, 7, 10, 14, 15],
    },
  },
  "EDM 128": {
    bpm: 128,
    swing: 0,
    patterns: {
      kick: [0, 4, 8, 12],
      clap: [4, 12],
      snare: [12, 14, 15],
      ch: [0, 2, 4, 6, 8, 10, 12, 14],
      oh: [2, 6, 10, 14],
      sub: [2, 6, 10, 14],
    },
  },
  "House 124": {
    bpm: 124,
    swing: 16,
    patterns: {
      kick: [0, 4, 8, 12],
      clap: [4, 12],
      snare: [],
      ch: [1, 3, 5, 7, 9, 11, 13, 15],
      oh: [2, 6, 10, 14],
      sub: [0, 3, 6, 10, 14],
    },
  },
  "Future Bass": {
    bpm: 150,
    swing: 8,
    patterns: {
      kick: [0, 7, 10],
      clap: [8],
      snare: [8, 15],
      ch: [0, 2, 4, 6, 8, 9, 10, 12, 14],
      oh: [2, 14],
      sub: [0, 7, 10],
    },
  },
};

const INITIAL_CHANNELS: ChannelConfig[] = [
  { id: "kick", label: "Kick", color: "text-pink-300", activeBg: "bg-pink-500", defaultVol: 0.95, steps: mkSteps([0, 4, 8, 12]) },
  { id: "clap", label: "Clap", color: "text-fuchsia-300", activeBg: "bg-fuchsia-500", defaultVol: 0.72, steps: mkSteps([4, 12]) },
  { id: "snare", label: "Snare", color: "text-purple-300", activeBg: "bg-purple-500", defaultVol: 0.65, steps: mkSteps([14, 15]) },
  { id: "ch", label: "Closed Hat", color: "text-cyan-300", activeBg: "bg-cyan-400", defaultVol: 0.45, steps: mkSteps([1, 3, 5, 7, 9, 11, 13, 15]) },
  { id: "oh", label: "Open Hat", color: "text-amber-300", activeBg: "bg-amber-400", defaultVol: 0.5, steps: mkSteps([2, 6, 10, 14]) },
  { id: "sub", label: "Sub Bass", color: "text-emerald-300", activeBg: "bg-emerald-400", defaultVol: 0.85, steps: mkSteps([2, 6, 10, 14]) },
];

function triggerDrum(ctx: BaseAudioContext, id: ChannelId, time: number, vol: number, subFreq: number, noiseBuf: AudioBuffer) {
  if (vol <= 0.001) return;

  if (id === "kick") {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(165, time);
    osc.frequency.exponentialRampToValueAtTime(48, time + 0.06);
    gain.gain.setValueAtTime(vol * 1.1, time);
    gain.gain.exponentialRampToValueAtTime(0.001, time + 0.28);
    osc.connect(gain).connect(ctx.destination);
    osc.start(time);
    osc.stop(time + 0.29);
  } else if (id === "sub") {
    const osc = ctx.createOscillator();
    const lp = ctx.createBiquadFilter();
    const gain = ctx.createGain();
    osc.type = "sawtooth";
    osc.frequency.setValueAtTime(subFreq, time);
    lp.type = "lowpass";
    lp.frequency.setValueAtTime(220, time);
    gain.gain.setValueAtTime(vol * 0.72, time);
    gain.gain.exponentialRampToValueAtTime(0.001, time + 0.22);
    osc.connect(lp).connect(gain).connect(ctx.destination);
    osc.start(time);
    osc.stop(time + 0.23);
  } else if (id === "clap") {
    const src = ctx.createBufferSource();
    src.buffer = noiseBuf;
    const bp = ctx.createBiquadFilter();
    bp.type = "bandpass";
    bp.frequency.setValueAtTime(1600, time);
    bp.Q.setValueAtTime(1.5, time);
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(vol * 0.75, time);
    gain.gain.exponentialRampToValueAtTime(0.001, time + 0.14);
    src.connect(bp).connect(gain).connect(ctx.destination);
    src.start(time);
    src.stop(time + 0.15);
  } else if (id === "snare") {
    const src = ctx.createBufferSource();
    src.buffer = noiseBuf;
    const hp = ctx.createBiquadFilter();
    hp.type = "highpass";
    hp.frequency.setValueAtTime(1100, time);
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(vol * 0.65, time);
    gain.gain.exponentialRampToValueAtTime(0.001, time + 0.13);
    src.connect(hp).connect(gain).connect(ctx.destination);
    src.start(time);
    src.stop(time + 0.14);
  } else if (id === "ch") {
    const src = ctx.createBufferSource();
    src.buffer = noiseBuf;
    const hp = ctx.createBiquadFilter();
    hp.type = "highpass";
    hp.frequency.setValueAtTime(7500, time);
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(vol * 0.45, time);
    gain.gain.exponentialRampToValueAtTime(0.001, time + 0.045);
    src.connect(hp).connect(gain).connect(ctx.destination);
    src.start(time);
    src.stop(time + 0.05);
  } else if (id === "oh") {
    const src = ctx.createBufferSource();
    src.buffer = noiseBuf;
    const hp = ctx.createBiquadFilter();
    hp.type = "highpass";
    hp.frequency.setValueAtTime(6000, time);
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(vol * 0.5, time);
    gain.gain.exponentialRampToValueAtTime(0.001, time + 0.19);
    src.connect(hp).connect(gain).connect(ctx.destination);
    src.start(time);
    src.stop(time + 0.2);
  }
}

function makeNoiseBuffer(ctx: BaseAudioContext): AudioBuffer {
  const len = ctx.sampleRate * 0.5;
  const buf = ctx.createBuffer(1, len, ctx.sampleRate);
  const data = buf.getChannelData(0);
  for (let i = 0; i < len; i++) data[i] = Math.random() * 2 - 1;
  return buf;
}

function audioBufferToWav(buffer: AudioBuffer): Blob {
  const numCh = buffer.numberOfChannels;
  const sampleRate = buffer.sampleRate;
  const numFrames = buffer.length;
  const dataSize = numFrames * numCh * 2;
  const ab = new ArrayBuffer(44 + dataSize);
  const view = new DataView(ab);
  const writeStr = (off: number, s: string) => {
    for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i));
  };
  writeStr(0, "RIFF");
  view.setUint32(4, 36 + dataSize, true);
  writeStr(8, "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, numCh, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * numCh * 2, true);
  view.setUint16(32, numCh * 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, "data");
  view.setUint32(40, dataSize, true);
  let pos = 44;
  for (let i = 0; i < numFrames; i++) {
    for (let ch = 0; ch < numCh; ch++) {
      const sample = Math.max(-1, Math.min(1, buffer.getChannelData(ch)[i]));
      view.setInt16(pos, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true);
      pos += 2;
    }
  }
  return new Blob([ab], { type: "audio/wav" });
}

export function FlChannelRack() {
  const [channels, setChannels] = useState<ChannelConfig[]>(INITIAL_CHANNELS);
  const [volumes, setVolumes] = useState<Record<ChannelId, number>>({
    kick: 0.95,
    clap: 0.72,
    snare: 0.65,
    ch: 0.45,
    oh: 0.5,
    sub: 0.85,
  });
  const [muted, setMuted] = useState<Record<ChannelId, boolean>>({
    kick: false,
    clap: false,
    snare: false,
    ch: false,
    oh: false,
    sub: false,
  });
  const [bpm, setBpm] = useState(140);
  const [swing, setSwing] = useState(0);
  const [subNote, setSubNote] = useState("A1 (55Hz)");
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentStep, setCurrentStep] = useState(-1);
  const [exporting, setExporting] = useState(false);

  const audioCtxRef = useRef<AudioContext | null>(null);
  const noiseBufRef = useRef<AudioBuffer | null>(null);
  const timerRef = useRef<number | null>(null);
  const stepRef = useRef(0);

  const stateRef = useRef({ channels, volumes, muted, bpm, swing, subNote });
  stateRef.current = { channels, volumes, muted, bpm, swing, subNote };

  const stop = useCallback(() => {
    setIsPlaying(false);
    setCurrentStep(-1);
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  useEffect(() => stop, [stop]);

  const scheduleNext = useCallback(() => {
    const ctx = audioCtxRef.current;
    const noise = noiseBufRef.current;
    if (!ctx || !noise) return;
    const s = stateRef.current;
    const step = stepRef.current;
    setCurrentStep(step);
    const baseStepMs = (60_000 / s.bpm) / 4;
    const swingFactor = step % 2 === 1 ? 1 + s.swing / 100 : 1 - s.swing / 100;
    const now = ctx.currentTime + 0.01;
    const subFreq = NOTE_FREQ[s.subNote] || 55.0;

    for (const ch of s.channels) {
      if (ch.steps[step] && !s.muted[ch.id]) {
        triggerDrum(ctx, ch.id, now, s.volumes[ch.id], subFreq, noise);
      }
    }

    stepRef.current = (step + 1) % 16;
    timerRef.current = window.setTimeout(scheduleNext, Math.max(40, baseStepMs * swingFactor));
  }, []);

  const togglePlay = () => {
    if (isPlaying) {
      stop();
      return;
    }
    if (!audioCtxRef.current) {
      audioCtxRef.current = new AudioContext();
      noiseBufRef.current = makeNoiseBuffer(audioCtxRef.current);
    }
    if (audioCtxRef.current.state === "suspended") {
      audioCtxRef.current.resume();
    }
    stepRef.current = 0;
    setIsPlaying(true);
    scheduleNext();
  };

  const toggleStep = (chId: ChannelId, stepIdx: number) => {
    setChannels((prev) =>
      prev.map((ch) =>
        ch.id === chId ? { ...ch, steps: ch.steps.map((v, i) => (i === stepIdx ? !v : v)) } : ch
      )
    );
  };

  const applyPreset = (name: string) => {
    const p = PRESETS[name];
    if (!p) return;
    setBpm(p.bpm);
    setSwing(p.swing);
    setChannels((prev) => prev.map((ch) => ({ ...ch, steps: mkSteps(p.patterns[ch.id] || []) })));
  };

  const clearAll = () => {
    setChannels((prev) => prev.map((ch) => ({ ...ch, steps: mkSteps([]) })));
  };

  const exportWav = async () => {
    setExporting(true);
    try {
      const bars = 4;
      const sr = 44100;
      const stepSec = 60 / bpm / 4;
      const totalSec = stepSec * 16 * bars + 0.5;
      const offCtx = new OfflineAudioContext(2, Math.ceil(totalSec * sr), sr);
      const noise = makeNoiseBuffer(offCtx);
      const subFreq = NOTE_FREQ[subNote] || 55.0;
      for (let bar = 0; bar < bars; bar++) {
        for (let step = 0; step < 16; step++) {
          const swingShift = step % 2 === 1 ? (stepSec * swing) / 200 : 0;
          const t = (bar * 16 + step) * stepSec + swingShift;
          for (const ch of channels) {
            if (ch.steps[step] && !muted[ch.id]) {
              triggerDrum(offCtx, ch.id, t, volumes[ch.id], subFreq, noise);
            }
          }
        }
      }
      const rendered = await offCtx.startRendering();
      const blob = audioBufferToWav(rendered);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `FL_ChannelRack_${bpm}BPM.wav`;
      a.click();
      URL.revokeObjectURL(url);
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="rounded-xl border border-studio-border bg-studio-panel p-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-bold text-white">Channel Rack — Bộ Soạn Beat 16 Bước (kiểu FL Studio)</h3>
          <p className="text-[11px] text-slate-400">
            Bấm trực tiếp từng ô để tự gõ Kick, Clap, Snare, Hat, Sub Bass • Nghe realtime &amp; xuất file WAV 4 bars.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={togglePlay}
            className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold text-white transition ${
              isPlaying ? "bg-rose-600 hover:bg-rose-500" : "bg-studio-cyan hover:opacity-90"
            }`}
          >
            {isPlaying ? <Square className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
            {isPlaying ? "Dừng" : "Phát Beat"}
          </button>
          <button
            onClick={exportWav}
            disabled={exporting}
            className="flex items-center gap-1.5 rounded-lg bg-studio-violet px-3.5 py-1.5 text-xs font-semibold text-white disabled:opacity-50"
          >
            <Download className="h-3.5 w-3.5" />
            {exporting ? "Đang xuất..." : "Xuất WAV (4 Bars)"}
          </button>
          <button
            onClick={clearAll}
            className="flex items-center gap-1 rounded-lg border border-studio-border bg-[#0b0f18] px-2.5 py-1.5 text-xs text-slate-300 hover:text-white"
          >
            <RotateCcw className="h-3.5 w-3.5" /> Xóa
          </button>
        </div>
      </div>

      {/* Controls & Presets */}
      <div className="flex flex-wrap items-center gap-4 rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs">
        <label className="flex items-center gap-2 text-slate-300">
          <span>BPM:</span>
          <input
            type="range"
            min={80}
            max={180}
            value={bpm}
            onChange={(e) => setBpm(Number(e.target.value))}
            className="w-24 accent-pink-500"
          />
          <span className="w-8 font-mono font-bold text-studio-cyan">{bpm}</span>
        </label>
        <label className="flex items-center gap-2 text-slate-300">
          <span>Swing:</span>
          <input
            type="range"
            min={0}
            max={40}
            value={swing}
            onChange={(e) => setSwing(Number(e.target.value))}
            className="w-20 accent-purple-500"
          />
          <span className="w-8 font-mono text-slate-200">{swing}%</span>
        </label>
        <label className="flex items-center gap-2 text-slate-300">
          <span>Sub Pitch:</span>
          <select
            value={subNote}
            onChange={(e) => setSubNote(e.target.value)}
            className="rounded border border-studio-border bg-studio-panel px-2 py-1 text-[11px] text-white"
          >
            {Object.keys(NOTE_FREQ).map((k) => (
              <option key={k} value={k}>
                {k}
              </option>
            ))}
          </select>
        </label>
        <div className="ml-auto flex flex-wrap gap-1.5">
          {Object.keys(PRESETS).map((name) => (
            <button
              key={name}
              onClick={() => applyPreset(name)}
              className="rounded border border-studio-border bg-studio-elevated px-2 py-1 text-[10px] font-semibold text-slate-200 hover:border-studio-cyan hover:text-white"
            >
              {name}
            </button>
          ))}
        </div>
      </div>

      {/* 16-Step Grid */}
      <div className="overflow-x-auto">
        <div className="min-w-[680px] space-y-1.5">
          {channels.map((ch) => (
            <div key={ch.id} className="flex items-center gap-2">
              <button
                onClick={() => setMuted((prev) => ({ ...prev, [ch.id]: !prev[ch.id] }))}
                title={muted[ch.id] ? "Bật kênh" : "Tắt tiếng kênh"}
                className={`rounded p-1.5 transition ${muted[ch.id] ? "bg-rose-500/20 text-rose-400" : "bg-emerald-500/15 text-emerald-400"}`}
              >
                {muted[ch.id] ? <VolumeX className="h-3.5 w-3.5" /> : <Volume2 className="h-3.5 w-3.5" />}
              </button>
              <div className={`w-24 shrink-0 text-xs font-bold ${ch.color}`}>{ch.label}</div>
              <input
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={volumes[ch.id]}
                onChange={(e) => setVolumes((prev) => ({ ...prev, [ch.id]: Number(e.target.value) }))}
                className="w-16 shrink-0 accent-pink-500"
              />
              <div className="grid flex-1 gap-1" style={{ gridTemplateColumns: "repeat(16, minmax(0, 1fr))" }}>
                {ch.steps.map((on, idx) => {
                  const isPlayhead = currentStep === idx;
                  const isBeatGroupAlt = Math.floor(idx / 4) % 2 === 1;
                  return (
                    <button
                      key={idx}
                      onClick={() => toggleStep(ch.id, idx)}
                      className={`h-8 rounded border transition ${
                        on
                          ? `${ch.activeBg} border-white/40 shadow-sm`
                          : isBeatGroupAlt
                          ? "border-studio-border/80 bg-[#1a1233] hover:bg-[#251a46]"
                          : "border-studio-border/60 bg-[#0e091f] hover:bg-[#1a1233]"
                      } ${isPlayhead ? "ring-2 ring-amber-300" : ""}`}
                    />
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
