"use client";

import { useEffect, useRef, useState } from "react";
import { Disc3, Pause, Play, Repeat, RotateCcw, Search, Sparkles, Zap } from "lucide-react";
import { api } from "@/lib/api";

export interface MixerTrackSource {
  id: string;
  label: string;
  url: string;
  bpm?: number;
  musicalKey?: string;
  genre?: string;
  durationSeconds?: number;
  peaks?: number[];
}

interface DeckGraph {
  ctx: AudioContext;
  source: MediaElementAudioSourceNode;
  lowEq: BiquadFilterNode;
  midEq: BiquadFilterNode;
  highEq: BiquadFilterNode;
  filter: BiquadFilterNode;
  delay: DelayNode;
  feedback: GainNode;
  reverb: ConvolverNode;
  reverbWet: GainNode;
  dryGain: GainNode;
  wetGain: GainNode;
  outGain: GainNode;
}

const sourceNodeCache = new WeakMap<HTMLAudioElement, { ctx: AudioContext; source: MediaElementAudioSourceNode }>();

const HOT_CUES = [
  { label: "1st Beat", ratio: 0.0, color: "bg-rose-500/80 border-rose-400" },
  { label: "Mix In", ratio: 0.12, color: "bg-amber-500/80 border-amber-400" },
  { label: "Bass Line", ratio: 0.25, color: "bg-blue-500/80 border-blue-400" },
  { label: "Vocal", ratio: 0.38, color: "bg-yellow-500/80 border-yellow-400 text-slate-950" },
  { label: "1st Drop", ratio: 0.5, color: "bg-emerald-500/80 border-emerald-400" },
  { label: "2nd Drop", ratio: 0.68, color: "bg-pink-500/80 border-pink-400" },
  { label: "Break", ratio: 0.8, color: "bg-cyan-500/80 border-cyan-400 text-slate-950" },
  { label: "Mix Out", ratio: 0.9, color: "bg-purple-500/80 border-purple-400" },
];

function formatTime(sec: number): string {
  if (!Number.isFinite(sec) || sec < 0) return "00:00.0";
  const m = Math.floor(sec / 60);
  const s = (sec % 60).toFixed(1).padStart(4, "0");
  return `${String(m).padStart(2, "0")}:${s}`;
}

function createSyntheticImpulse(ctx: AudioContext, durationSec = 1.4, decay = 2.6): AudioBuffer {
  const len = Math.floor(ctx.sampleRate * durationSec);
  const impulse = ctx.createBuffer(2, len, ctx.sampleRate);
  for (let ch = 0; ch < 2; ch++) {
    const data = impulse.getChannelData(ch);
    for (let i = 0; i < len; i++) {
      data[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, decay);
    }
  }
  return impulse;
}

function buildDeckGraph(audioEl: HTMLAudioElement): DeckGraph {
  const cached = sourceNodeCache.get(audioEl);
  let ctx: AudioContext;
  let source: MediaElementAudioSourceNode;

  if (cached && cached.ctx.state !== "closed") {
    ctx = cached.ctx;
    source = cached.source;
    try {
      source.disconnect();
    } catch {
      // ignore
    }
  } else {
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    ctx = new AudioCtx();
    source = ctx.createMediaElementSource(audioEl);
    sourceNodeCache.set(audioEl, { ctx, source });
  }

  const lowEq = ctx.createBiquadFilter();
  lowEq.type = "lowshelf";
  lowEq.frequency.value = 250;

  const midEq = ctx.createBiquadFilter();
  midEq.type = "peaking";
  midEq.frequency.value = 1000;
  midEq.Q.value = 1.0;

  const highEq = ctx.createBiquadFilter();
  highEq.type = "highshelf";
  highEq.frequency.value = 4000;

  const filter = ctx.createBiquadFilter();
  filter.type = "allpass";
  filter.frequency.value = 18000;
  filter.Q.value = 1.2;

  const delay = ctx.createDelay(2.0);
  delay.delayTime.value = 0.375;

  const feedback = ctx.createGain();
  feedback.gain.value = 0.0;

  const dryGain = ctx.createGain();
  dryGain.gain.value = 1.0;

  const wetGain = ctx.createGain();
  wetGain.gain.value = 0.0;

  const reverb = ctx.createConvolver();
  reverb.buffer = createSyntheticImpulse(ctx);

  const reverbWet = ctx.createGain();
  reverbWet.gain.value = 0.0;

  const outGain = ctx.createGain();
  outGain.gain.value = 0.85;

  source.connect(lowEq);
  lowEq.connect(midEq);
  midEq.connect(highEq);
  highEq.connect(filter);

  filter.connect(dryGain);
  dryGain.connect(outGain);

  filter.connect(delay);
  delay.connect(feedback);
  feedback.connect(delay);
  delay.connect(wetGain);
  wetGain.connect(outGain);

  filter.connect(reverb);
  reverb.connect(reverbWet);
  reverbWet.connect(outGain);

  outGain.connect(ctx.destination);

  return { ctx, source, lowEq, midEq, highEq, filter, delay, feedback, reverb, reverbWet, dryGain, wetGain, outGain };
}

function disconnectDeckGraph(graph: DeckGraph | null) {
  if (!graph) return;
  try {
    graph.lowEq.disconnect();
    graph.midEq.disconnect();
    graph.highEq.disconnect();
    graph.filter.disconnect();
    graph.delay.disconnect();
    graph.feedback.disconnect();
    graph.reverb.disconnect();
    graph.reverbWet.disconnect();
    graph.dryGain.disconnect();
    graph.wetGain.disconnect();
    graph.outGain.disconnect();
  } catch {
    // ignore
  }
}

export function DjMixerPanel({
  projectId,
  sources,
  onTrackImported,
}: {
  projectId: string;
  sources: MixerTrackSource[];
  onTrackImported?: (newTrackId: string) => Promise<void>;
}) {
  const [deckATrack, setDeckATrack] = useState<string>("");
  const [deckBTrack, setDeckBTrack] = useState<string>("");
  const [playA, setPlayA] = useState(false);
  const [playB, setPlayB] = useState(false);
  const [timeA, setTimeA] = useState(0);
  const [durA, setDurA] = useState(0);
  const [timeB, setTimeB] = useState(0);
  const [durB, setDurB] = useState(0);
  const [loopA, setLoopA] = useState(false);
  const [loopB, setLoopB] = useState(false);
  const [rateA, setRateA] = useState(1.0);
  const [rateB, setRateB] = useState(1.0);
  const [volA, setVolA] = useState(0.85);
  const [volB, setVolB] = useState(0.85);
  const [crossfader, setCrossfader] = useState(0.5);
  const [masterVol, setMasterVol] = useState(0.9);

  const [eqA, setEqA] = useState({ low: 0, mid: 0, high: 0 });
  const [eqB, setEqB] = useState({ low: 0, mid: 0, high: 0 });

  const [filterModeA, setFilterModeA] = useState<"bypass" | "lowpass" | "highpass">("bypass");
  const [filterFreqA, setFilterFreqA] = useState(12000);
  const [filterModeB, setFilterModeB] = useState<"bypass" | "lowpass" | "highpass">("bypass");
  const [filterFreqB, setFilterFreqB] = useState(12000);

  const [echoBypassA, setEchoBypassA] = useState(true);
  const [echoWetA, setEchoWetA] = useState(0.35);
  const [echoBypassB, setEchoBypassB] = useState(true);
  const [echoWetB, setEchoWetB] = useState(0.35);

  const [reverbBypassA, setReverbBypassA] = useState(true);
  const [reverbWetValA, setReverbWetValA] = useState(0.25);
  const [reverbBypassB, setReverbBypassB] = useState(true);
  const [reverbWetValB, setReverbWetValB] = useState(0.25);

  const [manualBpmA, setManualBpmA] = useState<string>("");
  const [manualBpmB, setManualBpmB] = useState<string>("");

  // Compatible track finder state
  const [mixQuery, setMixQuery] = useState("");
  const [compatibleItems, setCompatibleItems] = useState<any[]>([]);
  const [findingMix, setFindingMix] = useState(false);
  const [loadingPubId, setLoadingPubId] = useState("");

  const audioARef = useRef<HTMLAudioElement | null>(null);
  const audioBRef = useRef<HTMLAudioElement | null>(null);
  const graphARef = useRef<DeckGraph | null>(null);
  const graphBRef = useRef<DeckGraph | null>(null);

  const ensureGraph = (deck: "A" | "B"): DeckGraph | null => {
    const el = deck === "A" ? audioARef.current : audioBRef.current;
    const gRef = deck === "A" ? graphARef : graphBRef;
    if (!el) return null;
    if (!gRef.current) gRef.current = buildDeckGraph(el);
    return gRef.current;
  };

  useEffect(() => {
    return () => {
      disconnectDeckGraph(graphARef.current);
      disconnectDeckGraph(graphBRef.current);
      graphARef.current = null;
      graphBRef.current = null;
    };
  }, []);

  useEffect(() => {
    const el = audioARef.current;
    if (el) {
      el.playbackRate = rateA;
      el.loop = loopA;
      el.volume = 1.0;
    }
    const g = graphARef.current;
    if (!g) return;
    const now = g.ctx.currentTime;
    // Equal-power crossfader curve
    const cfGainA = Math.cos(crossfader * (Math.PI / 2));
    g.outGain.gain.setTargetAtTime(Math.max(0, Math.min(1.2, volA * cfGainA * masterVol)), now, 0.015);
    g.lowEq.gain.setTargetAtTime(Math.max(-12, Math.min(12, eqA.low)), now, 0.015);
    g.midEq.gain.setTargetAtTime(Math.max(-12, Math.min(12, eqA.mid)), now, 0.015);
    g.highEq.gain.setTargetAtTime(Math.max(-12, Math.min(12, eqA.high)), now, 0.015);
    if (filterModeA === "bypass") {
      g.filter.type = "allpass";
    } else {
      g.filter.type = filterModeA;
      g.filter.frequency.setTargetAtTime(Math.max(60, Math.min(18000, filterFreqA)), now, 0.02);
    }
    const wet = echoBypassA ? 0 : Math.max(0, Math.min(0.85, echoWetA));
    const fb = echoBypassA ? 0 : Math.min(0.6, wet * 0.75);
    const revWet = reverbBypassA ? 0 : Math.max(0, Math.min(0.8, reverbWetValA));
    g.wetGain.gain.setTargetAtTime(wet, now, 0.02);
    g.reverbWet.gain.setTargetAtTime(revWet, now, 0.02);
    g.dryGain.gain.setTargetAtTime(Math.max(0.3, 1 - wet * 0.3 - revWet * 0.25), now, 0.02);
    g.feedback.gain.setTargetAtTime(fb, now, 0.02);
  }, [volA, crossfader, masterVol, rateA, loopA, eqA, filterModeA, filterFreqA, echoBypassA, echoWetA, reverbBypassA, reverbWetValA]);

  useEffect(() => {
    const el = audioBRef.current;
    if (el) {
      el.playbackRate = rateB;
      el.loop = loopB;
      el.volume = 1.0;
    }
    const g = graphBRef.current;
    if (!g) return;
    const now = g.ctx.currentTime;
    // Equal-power crossfader curve
    const cfGainB = Math.sin(crossfader * (Math.PI / 2));
    g.outGain.gain.setTargetAtTime(Math.max(0, Math.min(1.2, volB * cfGainB * masterVol)), now, 0.015);
    g.lowEq.gain.setTargetAtTime(Math.max(-12, Math.min(12, eqB.low)), now, 0.015);
    g.midEq.gain.setTargetAtTime(Math.max(-12, Math.min(12, eqB.mid)), now, 0.015);
    g.highEq.gain.setTargetAtTime(Math.max(-12, Math.min(12, eqB.high)), now, 0.015);
    if (filterModeB === "bypass") {
      g.filter.type = "allpass";
    } else {
      g.filter.type = filterModeB;
      g.filter.frequency.setTargetAtTime(Math.max(60, Math.min(18000, filterFreqB)), now, 0.02);
    }
    const wet = echoBypassB ? 0 : Math.max(0, Math.min(0.85, echoWetB));
    const fb = echoBypassB ? 0 : Math.min(0.6, wet * 0.75);
    const revWet = reverbBypassB ? 0 : Math.max(0, Math.min(0.8, reverbWetValB));
    g.wetGain.gain.setTargetAtTime(wet, now, 0.02);
    g.reverbWet.gain.setTargetAtTime(revWet, now, 0.02);
    g.dryGain.gain.setTargetAtTime(Math.max(0.3, 1 - wet * 0.3 - revWet * 0.25), now, 0.02);
    g.feedback.gain.setTargetAtTime(fb, now, 0.02);
  }, [volB, crossfader, masterVol, rateB, loopB, eqB, filterModeB, filterFreqB, echoBypassB, echoWetB, reverbBypassB, reverbWetValB]);

  const srcA = sources.find((s) => s.id === deckATrack);
  const srcB = sources.find((s) => s.id === deckBTrack);
  const effBpmA = Number(manualBpmA) > 0 ? Number(manualBpmA) : srcA?.bpm || 0;
  const effBpmB = Number(manualBpmB) > 0 ? Number(manualBpmB) : srcB?.bpm || 0;

  const toggleDeck = async (deck: "A" | "B") => {
    const el = deck === "A" ? audioARef.current : audioBRef.current;
    const isPlaying = deck === "A" ? playA : playB;
    if (!el || !el.src) return;
    const g = ensureGraph(deck);
    if (g && g.ctx.state === "suspended") await g.ctx.resume();
    if (isPlaying) {
      el.pause();
      deck === "A" ? setPlayA(false) : setPlayB(false);
    } else {
      el.play().then(() => (deck === "A" ? setPlayA(true) : setPlayB(true))).catch(() => {});
    }
  };

  const jumpHotCue = (deck: "A" | "B", ratio: number) => {
    const el = deck === "A" ? audioARef.current : audioBRef.current;
    const dur = deck === "A" ? durA : durB;
    if (!el || !dur) return;
    el.currentTime = ratio * dur;
  };

  const syncBpm = () => {
    if (effBpmA > 0 && effBpmB > 0) {
      setRateB(Number(Math.max(0.75, Math.min(1.35, (effBpmA * rateA) / effBpmB)).toFixed(3)));
    }
  };

  const resetEffects = (deck: "A" | "B") => {
    if (deck === "A") {
      setEqA({ low: 0, mid: 0, high: 0 });
      setFilterModeA("bypass");
      setEchoBypassA(true);
      setReverbBypassA(true);
      setRateA(1.0);
    } else {
      setEqB({ low: 0, mid: 0, high: 0 });
      setFilterModeB("bypass");
      setEchoBypassB(true);
      setReverbBypassB(true);
      setRateB(1.0);
    }
  };

  const handleFindCompatible = async () => {
    setFindingMix(true);
    try {
      const targetBpm = srcA?.bpm || 140;
      const targetKey = srcA?.musicalKey || "Am";
      const res = await api.findCompatibleTracks(targetBpm, targetKey, mixQuery);
      setCompatibleItems(res.items || []);
    } finally {
      setFindingMix(false);
    }
  };

  const renderStackedWaveform = (
    peaks: number[] | undefined,
    progressRatio: number,
    colorActive: string,
    colorIdle: string,
    onSeek: (ratio: number) => void
  ) => {
    const bars = peaks && peaks.length > 0 ? peaks : Array.from({ length: 100 }, (_, i) => 0.25 + 0.5 * Math.abs(Math.sin(i * 0.25)));
    return (
      <div
        className="relative flex h-11 w-full cursor-pointer items-center gap-[2px] overflow-hidden rounded bg-[#05070c] px-1"
        onClick={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          onSeek(Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width)));
        }}
      >
        <div className="pointer-events-none absolute top-0 bottom-0 z-10 w-0.5 bg-white shadow" style={{ left: `${progressRatio * 100}%` }} />
        {bars.map((v, i) => {
          const active = i / bars.length <= progressRatio;
          return (
            <div
              key={i}
              className="flex-1 rounded-sm"
              style={{
                height: `${Math.max(12, Math.min(95, v * 100))}%`,
                backgroundColor: active ? colorActive : colorIdle,
              }}
            />
          );
        })}
      </div>
    );
  };

  return (
    <div className="space-y-4">
      {/* SERATO-STYLE PARALLEL STACKED WAVEFORMS */}
      <div className="rounded-xl border border-studio-border bg-[#070a10] p-3 space-y-1.5">
        <div className="flex items-center justify-between text-[10px] font-mono text-slate-400">
          <span className="text-studio-cyan font-bold">DECK A: {srcA?.label || "Chưa nạp bài"}</span>
          <span className="uppercase tracking-widest text-slate-500">SERATO-STYLE PARALLEL BEATGRID</span>
          <span className="text-studio-violet font-bold">DECK B: {srcB?.label || "Chưa nạp bài"}</span>
        </div>
        {renderStackedWaveform(srcA?.peaks, durA ? timeA / durA : 0, "#ec4899", "#501b42", (r) => jumpHotCue("A", r))}
        {renderStackedWaveform(srcB?.peaks, durB ? timeB / durB : 0, "#a855f7", "#3b0764", (r) => jumpHotCue("B", r))}
      </div>

      {/* MAIN DUAL-DECK + MIXER CONSOLE */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* DECK A (5 cols) */}
        <div className="lg:col-span-5 rounded-xl border border-studio-cyan/40 bg-[#0b0f18] p-4 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div>
              <div className="text-xs font-bold text-studio-cyan">DECK 1</div>
              <div className="truncate text-sm font-semibold text-white max-w-[180px]">{srcA?.label || "Trống"}</div>
            </div>
            <div className="text-right font-mono">
              <div className="flex items-center justify-end gap-1">
                <input
                  type="number"
                  placeholder={srcA?.bpm ? String(srcA.bpm) : "BPM"}
                  value={manualBpmA}
                  onChange={(e) => setManualBpmA(e.target.value)}
                  className="w-16 rounded border border-studio-border bg-studio-panel px-1.5 py-0.5 text-right text-sm font-bold text-white"
                  title="Chỉnh BPM thủ công cho Deck A"
                />
              </div>
              <div className="text-[10px] text-studio-cyan">{srcA?.musicalKey || "Am"} • {formatTime(timeA)} / {formatTime(durA)}</div>
            </div>
          </div>

          <div className="flex items-center gap-4">
            {/* Spinning Jog Wheel */}
            <div className="relative flex h-28 w-28 shrink-0 items-center justify-center rounded-full border-4 border-studio-cyan/60 bg-gradient-to-br from-slate-800 to-slate-950 shadow-inner">
              <div
                className={`absolute inset-2 rounded-full border border-dashed border-studio-cyan/50 ${playA ? "animate-spin" : ""}`}
                style={{ animationDuration: "2.4s" }}
              >
                <div className="mx-auto h-2.5 w-1 rounded bg-studio-amber" />
              </div>
              <div className="z-10 text-center font-mono">
                <div className="text-sm font-bold text-white">{srcA?.bpm ? (srcA.bpm * rateA).toFixed(1) : "--"}</div>
                <div className="text-[9px] text-slate-400">{((rateA - 1) * 100).toFixed(1)}%</div>
              </div>
            </div>

            {/* Hot Cue & Section Pads */}
            <div className="grid flex-1 grid-cols-2 gap-1.5">
              {HOT_CUES.map((cue) => (
                <button
                  key={cue.label}
                  onClick={() => jumpHotCue("A", cue.ratio)}
                  className={`rounded border px-2 py-1 text-[10px] font-semibold text-white transition hover:brightness-110 ${cue.color}`}
                >
                  {cue.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button onClick={() => toggleDeck("A")} className="flex-1 flex items-center justify-center gap-1 rounded bg-studio-cyan py-2 text-xs font-bold text-slate-950">
              {playA ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              {playA ? "PAUSE" : "PLAY"}
            </button>
            <button onClick={() => jumpHotCue("A", 0)} className="rounded border border-studio-border px-3 py-2 text-xs text-slate-200" title="Cue về đầu">
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={() => setLoopA(!loopA)}
              className={`rounded border px-3 py-2 text-xs ${loopA ? "border-studio-cyan text-studio-cyan" : "border-studio-border text-slate-400"}`}
            >
              <Repeat className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="grid grid-cols-3 gap-2 text-[10px] text-slate-400">
            {(["low", "mid", "high"] as const).map((band) => (
              <div key={band} className="text-center">
                <div className="uppercase">{band} ({eqA[band]}dB)</div>
                <input type="range" min={-12} max={12} step={1} value={eqA[band]} onChange={(e) => setEqA({ ...eqA, [band]: Number(e.target.value) })} className="w-full accent-studio-cyan" />
              </div>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-2 border-t border-studio-border pt-2 text-[10px]">
            <div>
              <div className="flex justify-between text-slate-400">
                <span>Pitch</span>
                <span>{((rateA - 1) * 100).toFixed(1)}%</span>
              </div>
              <input type="range" min={0.85} max={1.15} step={0.005} value={rateA} onChange={(e) => setRateA(Number(e.target.value))} className="w-full accent-studio-cyan" />
            </div>
            <div>
              <div className="flex justify-between text-slate-400">
                <select value={filterModeA} onChange={(e) => setFilterModeA(e.target.value as any)} className="bg-transparent text-slate-300">
                  <option value="bypass">Filter: Off</option>
                  <option value="lowpass">LPF</option>
                  <option value="highpass">HPF</option>
                </select>
                <span>{filterFreqA}Hz</span>
              </div>
              <input type="range" min={80} max={18000} step={50} disabled={filterModeA === "bypass"} value={filterFreqA} onChange={(e) => setFilterFreqA(Number(e.target.value))} className="w-full accent-studio-cyan disabled:opacity-40" />
            </div>
          </div>
          <audio
            ref={audioARef}
            src={srcA?.url}
            crossOrigin="anonymous"
            onLoadedMetadata={(e) => setDurA(e.currentTarget.duration || 0)}
            onTimeUpdate={(e) => setTimeA(e.currentTarget.currentTime)}
            onEnded={() => setPlayA(false)}
            className="hidden"
          />
        </div>

        {/* CENTER MIXER (2 cols) */}
        <div className="lg:col-span-2 rounded-xl border border-studio-border bg-studio-panel p-3 flex flex-col justify-between space-y-3">
          <div className="text-center text-[11px] font-bold uppercase tracking-wider text-slate-300">MIXER</div>

          {/* VU Meter */}
          <div className="flex justify-center gap-2 py-1">
            {[playA, playB].map((active, idx) => (
              <div key={idx} className="flex flex-col-reverse gap-0.5 rounded bg-[#070a10] p-1">
                {[1, 2, 3, 4, 5, 6, 7, 8].map((seg) => (
                  <div
                    key={seg}
                    className={`h-1.5 w-3 rounded-sm ${
                      active && seg <= 6
                        ? seg > 5
                          ? "bg-amber-400"
                          : "bg-emerald-400"
                        : "bg-slate-800"
                    }`}
                  />
                ))}
              </div>
            ))}
          </div>

          <div className="space-y-2 text-[10px]">
            <div>
              <div className="flex justify-between text-slate-400"><span>Vol A</span><span>{Math.round(volA * 100)}%</span></div>
              <input type="range" min={0} max={1} step={0.01} value={volA} onChange={(e) => setVolA(Number(e.target.value))} className="w-full accent-studio-cyan" />
            </div>
            <div>
              <div className="flex justify-between text-slate-400"><span>Vol B</span><span>{Math.round(volB * 100)}%</span></div>
              <input type="range" min={0} max={1} step={0.01} value={volB} onChange={(e) => setVolB(Number(e.target.value))} className="w-full accent-studio-violet" />
            </div>
            <div>
              <div className="text-center font-bold text-studio-amber">CROSSFADER</div>
              <input type="range" min={0} max={1} step={0.01} value={crossfader} onChange={(e) => setCrossfader(Number(e.target.value))} className="w-full accent-studio-amber" />
            </div>
            <div>
              <div className="flex justify-between text-slate-400"><span>Master</span><span>{Math.round(masterVol * 100)}%</span></div>
              <input type="range" min={0} max={1} step={0.01} value={masterVol} onChange={(e) => setMasterVol(Number(e.target.value))} className="w-full accent-emerald-400" />
            </div>
          </div>

          <div className="space-y-1.5 border-t border-studio-border pt-2 text-[10px]">
            <label className="flex items-center justify-between text-slate-300">
              <span>Echo A</span>
              <input type="checkbox" checked={!echoBypassA} onChange={(e) => setEchoBypassA(!e.target.checked)} />
            </label>
            <label className="flex items-center justify-between text-slate-300">
              <span>Reverb A</span>
              <input type="checkbox" checked={!reverbBypassA} onChange={(e) => setReverbBypassA(!e.target.checked)} />
            </label>
            <label className="flex items-center justify-between text-slate-300">
              <span>Echo B</span>
              <input type="checkbox" checked={!echoBypassB} onChange={(e) => setEchoBypassB(!e.target.checked)} />
            </label>
            <label className="flex items-center justify-between text-slate-300">
              <span>Reverb B</span>
              <input type="checkbox" checked={!reverbBypassB} onChange={(e) => setReverbBypassB(!e.target.checked)} />
            </label>
            <button onClick={syncBpm} disabled={!effBpmA || !effBpmB} className="flex w-full items-center justify-center gap-1 rounded bg-studio-amber py-1.5 text-[11px] font-bold text-slate-950 disabled:opacity-40">
              <Zap className="h-3.5 w-3.5" /> SYNC BPM
            </button>
            <div className="flex gap-1">
              <button onClick={() => resetEffects("A")} className="flex-1 rounded border border-studio-border py-1 text-[9px] text-slate-300 hover:text-white">Reset A</button>
              <button onClick={() => resetEffects("B")} className="flex-1 rounded border border-studio-border py-1 text-[9px] text-slate-300 hover:text-white">Reset B</button>
            </div>
          </div>
        </div>

        {/* DECK B (5 cols) */}
        <div className="lg:col-span-5 rounded-xl border border-studio-violet/40 bg-[#0b0f18] p-4 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div>
              <div className="text-xs font-bold text-studio-violet">DECK 2</div>
              <div className="truncate text-sm font-semibold text-white max-w-[180px]">{srcB?.label || "Trống"}</div>
            </div>
            <div className="text-right font-mono">
              <div className="flex items-center justify-end gap-1">
                <input
                  type="number"
                  placeholder={srcB?.bpm ? String(srcB.bpm) : "BPM"}
                  value={manualBpmB}
                  onChange={(e) => setManualBpmB(e.target.value)}
                  className="w-16 rounded border border-studio-border bg-studio-panel px-1.5 py-0.5 text-right text-sm font-bold text-white"
                  title="Chỉnh BPM thủ công cho Deck B"
                />
              </div>
              <div className="text-[10px] text-studio-violet">{srcB?.musicalKey || "Am"} • {formatTime(timeB)} / {formatTime(durB)}</div>
            </div>
          </div>

          <div className="flex items-center gap-4">
            <div className="relative flex h-28 w-28 shrink-0 items-center justify-center rounded-full border-4 border-studio-violet/60 bg-gradient-to-br from-slate-800 to-slate-950 shadow-inner">
              <div
                className={`absolute inset-2 rounded-full border border-dashed border-studio-violet/50 ${playB ? "animate-spin" : ""}`}
                style={{ animationDuration: "2.4s" }}
              >
                <div className="mx-auto h-2.5 w-1 rounded bg-studio-amber" />
              </div>
              <div className="z-10 text-center font-mono">
                <div className="text-sm font-bold text-white">{srcB?.bpm ? (srcB.bpm * rateB).toFixed(1) : "--"}</div>
                <div className="text-[9px] text-slate-400">{((rateB - 1) * 100).toFixed(1)}%</div>
              </div>
            </div>

            <div className="grid flex-1 grid-cols-2 gap-1.5">
              {HOT_CUES.map((cue) => (
                <button
                  key={cue.label}
                  onClick={() => jumpHotCue("B", cue.ratio)}
                  className={`rounded border px-2 py-1 text-[10px] font-semibold text-white transition hover:brightness-110 ${cue.color}`}
                >
                  {cue.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button onClick={() => toggleDeck("B")} className="flex-1 flex items-center justify-center gap-1 rounded bg-studio-violet py-2 text-xs font-bold text-white">
              {playB ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              {playB ? "PAUSE" : "PLAY"}
            </button>
            <button onClick={() => jumpHotCue("B", 0)} className="rounded border border-studio-border px-3 py-2 text-xs text-slate-200" title="Cue về đầu">
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={() => setLoopB(!loopB)}
              className={`rounded border px-3 py-2 text-xs ${loopB ? "border-studio-violet text-studio-violet" : "border-studio-border text-slate-400"}`}
            >
              <Repeat className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="grid grid-cols-3 gap-2 text-[10px] text-slate-400">
            {(["low", "mid", "high"] as const).map((band) => (
              <div key={band} className="text-center">
                <div className="uppercase">{band} ({eqB[band]}dB)</div>
                <input type="range" min={-12} max={12} step={1} value={eqB[band]} onChange={(e) => setEqB({ ...eqB, [band]: Number(e.target.value) })} className="w-full accent-studio-violet" />
              </div>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-2 border-t border-studio-border pt-2 text-[10px]">
            <div>
              <div className="flex justify-between text-slate-400">
                <span>Pitch</span>
                <span>{((rateB - 1) * 100).toFixed(1)}%</span>
              </div>
              <input type="range" min={0.85} max={1.15} step={0.005} value={rateB} onChange={(e) => setRateB(Number(e.target.value))} className="w-full accent-studio-violet" />
            </div>
            <div>
              <div className="flex justify-between text-slate-400">
                <select value={filterModeB} onChange={(e) => setFilterModeB(e.target.value as any)} className="bg-transparent text-slate-300">
                  <option value="bypass">Filter: Off</option>
                  <option value="lowpass">LPF</option>
                  <option value="highpass">HPF</option>
                </select>
                <span>{filterFreqB}Hz</span>
              </div>
              <input type="range" min={80} max={18000} step={50} disabled={filterModeB === "bypass"} value={filterFreqB} onChange={(e) => setFilterFreqB(Number(e.target.value))} className="w-full accent-studio-violet disabled:opacity-40" />
            </div>
          </div>
          <audio
            ref={audioBRef}
            src={srcB?.url}
            crossOrigin="anonymous"
            onLoadedMetadata={(e) => setDurB(e.currentTarget.duration || 0)}
            onTimeUpdate={(e) => setTimeB(e.currentTarget.currentTime)}
            onEnded={() => setPlayB(false)}
            className="hidden"
          />
        </div>
      </div>

      {/* BOTTOM TRACK CRATE & HARMONIC COMPATIBLE MIX FINDER */}
      <div className="rounded-xl border border-studio-border bg-studio-panel p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs font-bold uppercase text-white">
            <Disc3 className="h-4 w-4 text-studio-cyan" />
            Kho Nhạc Studio & Tìm Bài Mix Cùng (Harmonic / BPM Match)
          </div>
          <div className="flex items-center gap-2">
            <input
              value={mixQuery}
              onChange={(e) => setMixQuery(e.target.value)}
              placeholder="Từ khóa tìm bài mix cùng..."
              className="rounded border border-studio-border bg-[#0b0f18] px-3 py-1.5 text-xs text-white"
            />
            <button
              onClick={handleFindCompatible}
              disabled={findingMix}
              className="flex items-center gap-1.5 rounded bg-studio-cyan px-3 py-1.5 text-xs font-semibold text-slate-950"
            >
              <Search className="h-3.5 w-3.5" />
              {findingMix ? "Đang tìm..." : "Tìm Bài Mix Cùng"}
            </button>
          </div>
        </div>

        {/* Studio Crate Table */}
        <div className="max-h-44 overflow-y-auto rounded-lg border border-studio-border bg-[#070a10]">
          <table className="w-full text-left text-xs">
            <thead className="sticky top-0 bg-[#111622] text-[10px] uppercase text-slate-400">
              <tr>
                <th className="px-3 py-2">Bài Hát / Remix</th>
                <th className="px-3 py-2">BPM</th>
                <th className="px-3 py-2">Key</th>
                <th className="px-3 py-2">Thể Loại</th>
                <th className="px-3 py-2 text-right">Nạp Deck</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-studio-border/50">
              {sources.map((s) => (
                <tr key={s.id} className="hover:bg-studio-elevated/50">
                  <td className="px-3 py-2 font-medium text-white">{s.label}</td>
                  <td className="px-3 py-2 font-mono text-studio-cyan">{s.bpm || "--"}</td>
                  <td className="px-3 py-2 font-mono text-studio-violet">{s.musicalKey || "--"}</td>
                  <td className="px-3 py-2 text-slate-400 uppercase">{s.genre || "Audio"}</td>
                  <td className="px-3 py-2 text-right space-x-1.5">
                    <button onClick={() => { setDeckATrack(s.id); setPlayA(false); }} className="rounded bg-studio-cyan/20 px-2 py-0.5 text-[10px] font-bold text-studio-cyan hover:bg-studio-cyan hover:text-slate-950">
                      Load A
                    </button>
                    <button onClick={() => { setDeckBTrack(s.id); setPlayB(false); }} className="rounded bg-studio-violet/20 px-2 py-0.5 text-[10px] font-bold text-studio-violet hover:bg-studio-violet hover:text-white">
                      Load B
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Compatible Mix Suggestions */}
        {compatibleItems.length > 0 && (
          <div className="space-y-1.5">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold text-emerald-400">
              <Sparkles className="h-3.5 w-3.5" /> Gợi Ý Bài Hát Mix Cùng ({compatibleItems.length} kết quả):
            </div>
            <div className="max-h-40 space-y-1.5 overflow-y-auto">
              {compatibleItems.map((it) => (
                <div key={it.id} className="flex items-center justify-between rounded border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs">
                  <div>
                    <span className="font-semibold text-white">{it.title}</span>
                    <span className="ml-2 text-slate-400">— {it.artist}</span>
                    <span className="ml-2 rounded bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[10px] text-emerald-300">
                      Match {it.compatibility_score}% • {it.bpm} BPM • {it.camelot}
                    </span>
                  </div>
                  {it.preview_url && (
                    <button
                      disabled={loadingPubId === it.id}
                      onClick={async () => {
                        setLoadingPubId(it.id);
                        try {
                          const imported = await api.importTrackByUrl(projectId, it.preview_url, `${it.title} - ${it.artist}`);
                          if (onTrackImported) await onTrackImported(imported.id);
                          setDeckBTrack(imported.id);
                        } finally {
                          setLoadingPubId("");
                        }
                      }}
                      className="rounded bg-studio-violet px-2.5 py-1 text-[10px] font-semibold text-white"
                    >
                      {loadingPubId === it.id ? "Đang nạp..." : "Nạp Vào Deck B"}
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
