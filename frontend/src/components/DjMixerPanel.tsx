"use client";

import { useEffect, useRef, useState } from "react";
import { Disc3, Pause, Play, Repeat, RotateCcw, Zap } from "lucide-react";

interface TrackSource {
  id: string;
  label: string;
  url: string;
  bpm?: number;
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
  dryGain: GainNode;
  wetGain: GainNode;
  outGain: GainNode;
}

const sourceNodeCache = new WeakMap<HTMLAudioElement, { ctx: AudioContext; source: MediaElementAudioSourceNode }>();

function buildDeckGraph(audioEl: HTMLAudioElement): DeckGraph {
  let cached = sourceNodeCache.get(audioEl);
  let ctx: AudioContext;
  let source: MediaElementAudioSourceNode;

  if (cached && cached.ctx.state !== "closed") {
    ctx = cached.ctx;
    source = cached.source;
    try {
      source.disconnect();
    } catch {
      // ignore if already disconnected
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
  lowEq.gain.value = 0;

  const midEq = ctx.createBiquadFilter();
  midEq.type = "peaking";
  midEq.frequency.value = 1000;
  midEq.Q.value = 1.0;
  midEq.gain.value = 0;

  const highEq = ctx.createBiquadFilter();
  highEq.type = "highshelf";
  highEq.frequency.value = 4000;
  highEq.gain.value = 0;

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

  const outGain = ctx.createGain();
  outGain.gain.value = 0.85;

  // Graph: source -> lowEq -> midEq -> highEq -> filter -> (dry + echo) -> outGain -> destination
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

  outGain.connect(ctx.destination);

  return { ctx, source, lowEq, midEq, highEq, filter, delay, feedback, dryGain, wetGain, outGain };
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
    graph.dryGain.disconnect();
    graph.wetGain.disconnect();
    graph.outGain.disconnect();
  } catch {
    // ignore cleanup errors
  }
}

export function DjMixerPanel({ sources }: { sources: TrackSource[] }) {
  const [deckATrack, setDeckATrack] = useState<string>("");
  const [deckBTrack, setDeckBTrack] = useState<string>("");
  const [playA, setPlayA] = useState(false);
  const [playB, setPlayB] = useState(false);
  const [loopA, setLoopA] = useState(false);
  const [loopB, setLoopB] = useState(false);
  const [rateA, setRateA] = useState(1.0);
  const [rateB, setRateB] = useState(1.0);
  const [volA, setVolA] = useState(0.85);
  const [volB, setVolB] = useState(0.85);
  const [crossfader, setCrossfader] = useState(0.5);
  const [masterVol, setMasterVol] = useState(0.9);

  // Per-deck EQ (dB: -12 to +12)
  const [eqA, setEqA] = useState({ low: 0, mid: 0, high: 0 });
  const [eqB, setEqB] = useState({ low: 0, mid: 0, high: 0 });

  // Per-deck DJ Filter
  const [filterModeA, setFilterModeA] = useState<"bypass" | "lowpass" | "highpass">("bypass");
  const [filterFreqA, setFilterFreqA] = useState(12000);
  const [filterModeB, setFilterModeB] = useState<"bypass" | "lowpass" | "highpass">("bypass");
  const [filterFreqB, setFilterFreqB] = useState(12000);

  // Per-deck Echo (Delay + Feedback capped at 0.65 + Wet/Dry + Bypass)
  const [echoBypassA, setEchoBypassA] = useState(true);
  const [echoWetA, setEchoWetA] = useState(0.35);
  const [echoBypassB, setEchoBypassB] = useState(true);
  const [echoWetB, setEchoWetB] = useState(0.35);

  const audioARef = useRef<HTMLAudioElement | null>(null);
  const audioBRef = useRef<HTMLAudioElement | null>(null);
  const graphARef = useRef<DeckGraph | null>(null);
  const graphBRef = useRef<DeckGraph | null>(null);

  const ensureGraph = (deck: "A" | "B"): DeckGraph | null => {
    const el = deck === "A" ? audioARef.current : audioBRef.current;
    const gRef = deck === "A" ? graphARef : graphBRef;
    if (!el) return null;
    if (!gRef.current) {
      gRef.current = buildDeckGraph(el);
    }
    return gRef.current;
  };

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      disconnectDeckGraph(graphARef.current);
      disconnectDeckGraph(graphBRef.current);
      graphARef.current = null;
      graphBRef.current = null;
    };
  }, []);

  // Sync Deck A DSP params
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
    const cfGainA = Math.min(1, (1 - crossfader) * 2);
    g.outGain.gain.setTargetAtTime(Math.max(0, Math.min(1.5, volA * cfGainA * masterVol)), now, 0.015);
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
    g.wetGain.gain.setTargetAtTime(wet, now, 0.02);
    g.dryGain.gain.setTargetAtTime(1 - wet * 0.35, now, 0.02);
    g.feedback.gain.setTargetAtTime(fb, now, 0.02);
  }, [volA, crossfader, masterVol, rateA, loopA, eqA, filterModeA, filterFreqA, echoBypassA, echoWetA]);

  // Sync Deck B DSP params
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
    const cfGainB = Math.min(1, crossfader * 2);
    g.outGain.gain.setTargetAtTime(Math.max(0, Math.min(1.5, volB * cfGainB * masterVol)), now, 0.015);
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
    g.wetGain.gain.setTargetAtTime(wet, now, 0.02);
    g.dryGain.gain.setTargetAtTime(1 - wet * 0.35, now, 0.02);
    g.feedback.gain.setTargetAtTime(fb, now, 0.02);
  }, [volB, crossfader, masterVol, rateB, loopB, eqB, filterModeB, filterFreqB, echoBypassB, echoWetB]);

  const srcA = sources.find((s) => s.id === deckATrack);
  const srcB = sources.find((s) => s.id === deckBTrack);

  const toggleDeck = async (deck: "A" | "B") => {
    const el = deck === "A" ? audioARef.current : audioBRef.current;
    const isPlaying = deck === "A" ? playA : playB;
    if (!el || !el.src) return;
    const g = ensureGraph(deck);
    if (g && g.ctx.state === "suspended") {
      await g.ctx.resume();
    }
    if (isPlaying) {
      el.pause();
      deck === "A" ? setPlayA(false) : setPlayB(false);
    } else {
      el.play().then(() => (deck === "A" ? setPlayA(true) : setPlayB(true))).catch(() => {});
    }
  };

  const cueDeck = (deck: "A" | "B") => {
    const el = deck === "A" ? audioARef.current : audioBRef.current;
    if (!el) return;
    el.currentTime = 0;
  };

  const syncBpm = () => {
    if (srcA?.bpm && srcB?.bpm && srcB.bpm > 0) {
      setRateB(Number((srcA.bpm / srcB.bpm).toFixed(3)));
    }
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* DECK A */}
        <div className="rounded-xl border border-studio-cyan/30 bg-[#0b0f18] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Disc3 className={`h-5 w-5 text-studio-cyan ${playA ? "animate-spin" : ""}`} />
              <span className="font-bold text-studio-cyan">DECK A (Web Audio DSP)</span>
            </div>
            <span className="font-mono text-xs text-slate-400">
              {srcA?.bpm ? `${(srcA.bpm * rateA).toFixed(1)} BPM` : "-- BPM"}
            </span>
          </div>
          <select
            value={deckATrack}
            onChange={(e) => {
              setDeckATrack(e.target.value);
              setPlayA(false);
            }}
            className="w-full rounded border border-studio-border bg-studio-panel px-2.5 py-1.5 text-xs text-white"
          >
            <option value="">-- Chọn Track / Remix cho Deck A --</option>
            {sources.map((s) => (
              <option key={s.id} value={s.id}>
                {s.label}
              </option>
            ))}
          </select>
          <div className="flex items-center gap-2">
            <button onClick={() => toggleDeck("A")} className="flex-1 flex items-center justify-center gap-1 rounded bg-studio-cyan py-2 text-xs font-bold text-slate-950">
              {playA ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              {playA ? "PAUSE" : "PLAY"}
            </button>
            <button onClick={() => cueDeck("A")} className="rounded border border-studio-border px-3 py-2 text-xs text-slate-200" title="Cue về đầu">
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={() => setLoopA(!loopA)}
              className={`rounded border px-3 py-2 text-xs ${loopA ? "border-studio-cyan text-studio-cyan" : "border-studio-border text-slate-400"}`}
              title="Loop"
            >
              <Repeat className="h-3.5 w-3.5" />
            </button>
          </div>
          <div>
            <div className="flex justify-between text-[11px] text-slate-400">
              <span>Pitch / Tempo</span>
              <span className="font-mono">{((rateA - 1) * 100).toFixed(1)}%</span>
            </div>
            <input type="range" min={0.85} max={1.15} step={0.005} value={rateA} onChange={(e) => setRateA(Number(e.target.value))} className="w-full accent-studio-cyan" />
          </div>
          <div className="grid grid-cols-3 gap-2 text-[10px] text-slate-400">
            {(["low", "mid", "high"] as const).map((band) => (
              <div key={band} className="text-center">
                <div className="uppercase">{band} ({eqA[band]}dB)</div>
                <input
                  type="range"
                  min={-12}
                  max={12}
                  step={1}
                  value={eqA[band]}
                  onChange={(e) => setEqA({ ...eqA, [band]: Number(e.target.value) })}
                  className="w-full accent-studio-cyan"
                />
              </div>
            ))}
          </div>
          <div className="space-y-1.5 border-t border-studio-border pt-2 text-[11px]">
            <div className="flex items-center justify-between gap-2">
              <span className="text-slate-400">Filter:</span>
              <select
                value={filterModeA}
                onChange={(e) => setFilterModeA(e.target.value as any)}
                className="rounded border border-studio-border bg-studio-panel px-2 py-0.5 text-[10px] text-white"
              >
                <option value="bypass">Bypass</option>
                <option value="lowpass">Low-Pass</option>
                <option value="highpass">High-Pass</option>
              </select>
              <span className="font-mono text-slate-400">{filterFreqA}Hz</span>
            </div>
            <input
              type="range"
              min={80}
              max={18000}
              step={50}
              disabled={filterModeA === "bypass"}
              value={filterFreqA}
              onChange={(e) => setFilterFreqA(Number(e.target.value))}
              className="w-full accent-studio-cyan disabled:opacity-40"
            />
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-1.5 text-slate-300">
                <input type="checkbox" checked={!echoBypassA} onChange={(e) => setEchoBypassA(!e.target.checked)} />
                Echo Wet ({Math.round(echoWetA * 100)}%)
              </label>
              <input
                type="range"
                min={0}
                max={0.8}
                step={0.05}
                disabled={echoBypassA}
                value={echoWetA}
                onChange={(e) => setEchoWetA(Number(e.target.value))}
                className="w-24 accent-studio-cyan disabled:opacity-40"
              />
            </div>
          </div>
          <audio ref={audioARef} src={srcA?.url} crossOrigin="anonymous" onEnded={() => setPlayA(false)} className="hidden" />
        </div>

        {/* CENTER MIXER */}
        <div className="rounded-xl border border-studio-border bg-studio-panel p-4 flex flex-col justify-between space-y-3">
          <div className="text-center text-xs font-bold uppercase tracking-wider text-slate-300">2-Channel DJ Mixer</div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <div className="mb-1 flex justify-between text-[11px] text-slate-400">
                <span>Vol A</span>
                <span className="font-mono">{Math.round(volA * 100)}%</span>
              </div>
              <input type="range" min={0} max={1} step={0.01} value={volA} onChange={(e) => setVolA(Number(e.target.value))} className="w-full accent-studio-cyan" />
            </div>
            <div>
              <div className="mb-1 flex justify-between text-[11px] text-slate-400">
                <span>Vol B</span>
                <span className="font-mono">{Math.round(volB * 100)}%</span>
              </div>
              <input type="range" min={0} max={1} step={0.01} value={volB} onChange={(e) => setVolB(Number(e.target.value))} className="w-full accent-studio-violet" />
            </div>
          </div>

          <div>
            <div className="mb-1 flex justify-between text-[11px] text-slate-400">
              <span>A</span>
              <span className="font-semibold text-white">CROSSFADER</span>
              <span>B</span>
            </div>
            <input type="range" min={0} max={1} step={0.01} value={crossfader} onChange={(e) => setCrossfader(Number(e.target.value))} className="w-full accent-studio-amber" />
          </div>

          <div className="rounded-lg border border-studio-border bg-[#0b0f18] p-2.5 text-[11px] text-slate-400">
            Audio Graph: <span className="text-emerald-400">MediaElementSource → 3-Band EQ → DJ Filter → Delay/Echo → Gain → Output</span>
          </div>

          <div className="flex items-center justify-between gap-3 pt-1">
            <button onClick={syncBpm} className="flex items-center gap-1 rounded bg-studio-amber/20 px-3 py-1.5 text-xs font-semibold text-studio-amber hover:bg-studio-amber/30">
              <Zap className="h-3.5 w-3.5" /> SYNC BPM
            </button>
            <div className="flex-1">
              <div className="flex justify-between text-[10px] text-slate-400">
                <span>Master</span>
                <span>{Math.round(masterVol * 100)}%</span>
              </div>
              <input type="range" min={0} max={1} step={0.01} value={masterVol} onChange={(e) => setMasterVol(Number(e.target.value))} className="w-full accent-emerald-400" />
            </div>
          </div>
        </div>

        {/* DECK B */}
        <div className="rounded-xl border border-studio-violet/30 bg-[#0b0f18] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Disc3 className={`h-5 w-5 text-studio-violet ${playB ? "animate-spin" : ""}`} />
              <span className="font-bold text-studio-violet">DECK B (Web Audio DSP)</span>
            </div>
            <span className="font-mono text-xs text-slate-400">
              {srcB?.bpm ? `${(srcB.bpm * rateB).toFixed(1)} BPM` : "-- BPM"}
            </span>
          </div>
          <select
            value={deckBTrack}
            onChange={(e) => {
              setDeckBTrack(e.target.value);
              setPlayB(false);
            }}
            className="w-full rounded border border-studio-border bg-studio-panel px-2.5 py-1.5 text-xs text-white"
          >
            <option value="">-- Chọn Track / Remix cho Deck B --</option>
            {sources.map((s) => (
              <option key={s.id} value={s.id}>
                {s.label}
              </option>
            ))}
          </select>
          <div className="flex items-center gap-2">
            <button onClick={() => toggleDeck("B")} className="flex-1 flex items-center justify-center gap-1 rounded bg-studio-violet py-2 text-xs font-bold text-white">
              {playB ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              {playB ? "PAUSE" : "PLAY"}
            </button>
            <button onClick={() => cueDeck("B")} className="rounded border border-studio-border px-3 py-2 text-xs text-slate-200" title="Cue về đầu">
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={() => setLoopB(!loopB)}
              className={`rounded border px-3 py-2 text-xs ${loopB ? "border-studio-violet text-studio-violet" : "border-studio-border text-slate-400"}`}
              title="Loop"
            >
              <Repeat className="h-3.5 w-3.5" />
            </button>
          </div>
          <div>
            <div className="flex justify-between text-[11px] text-slate-400">
              <span>Pitch / Tempo</span>
              <span className="font-mono">{((rateB - 1) * 100).toFixed(1)}%</span>
            </div>
            <input type="range" min={0.85} max={1.15} step={0.005} value={rateB} onChange={(e) => setRateB(Number(e.target.value))} className="w-full accent-studio-violet" />
          </div>
          <div className="grid grid-cols-3 gap-2 text-[10px] text-slate-400">
            {(["low", "mid", "high"] as const).map((band) => (
              <div key={band} className="text-center">
                <div className="uppercase">{band} ({eqB[band]}dB)</div>
                <input
                  type="range"
                  min={-12}
                  max={12}
                  step={1}
                  value={eqB[band]}
                  onChange={(e) => setEqB({ ...eqB, [band]: Number(e.target.value) })}
                  className="w-full accent-studio-violet"
                />
              </div>
            ))}
          </div>
          <div className="space-y-1.5 border-t border-studio-border pt-2 text-[11px]">
            <div className="flex items-center justify-between gap-2">
              <span className="text-slate-400">Filter:</span>
              <select
                value={filterModeB}
                onChange={(e) => setFilterModeB(e.target.value as any)}
                className="rounded border border-studio-border bg-studio-panel px-2 py-0.5 text-[10px] text-white"
              >
                <option value="bypass">Bypass</option>
                <option value="lowpass">Low-Pass</option>
                <option value="highpass">High-Pass</option>
              </select>
              <span className="font-mono text-slate-400">{filterFreqB}Hz</span>
            </div>
            <input
              type="range"
              min={80}
              max={18000}
              step={50}
              disabled={filterModeB === "bypass"}
              value={filterFreqB}
              onChange={(e) => setFilterFreqB(Number(e.target.value))}
              className="w-full accent-studio-violet disabled:opacity-40"
            />
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-1.5 text-slate-300">
                <input type="checkbox" checked={!echoBypassB} onChange={(e) => setEchoBypassB(!e.target.checked)} />
                Echo Wet ({Math.round(echoWetB * 100)}%)
              </label>
              <input
                type="range"
                min={0}
                max={0.8}
                step={0.05}
                disabled={echoBypassB}
                value={echoWetB}
                onChange={(e) => setEchoWetB(Number(e.target.value))}
                className="w-24 accent-studio-violet disabled:opacity-40"
              />
            </div>
          </div>
          <audio ref={audioBRef} src={srcB?.url} crossOrigin="anonymous" onEnded={() => setPlayB(false)} className="hidden" />
        </div>
      </div>
    </div>
  );
}
