"use client";

import { useEffect, useRef, useState } from "react";
import { Disc3, Pause, Play, Repeat, RotateCcw, Zap } from "lucide-react";

interface TrackSource {
  id: string;
  label: string;
  url: string;
  bpm?: number;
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
  const [eqA, setEqA] = useState({ low: 0, mid: 0, high: 0 });
  const [eqB, setEqB] = useState({ low: 0, mid: 0, high: 0 });
  const [fxEcho, setFxEcho] = useState(0.0);
  const [fxFilter, setFxFilter] = useState(100);

  const audioARef = useRef<HTMLAudioElement | null>(null);
  const audioBRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    if (audioARef.current) {
      const cfGainA = Math.min(1, (1 - crossfader) * 2);
      audioARef.current.volume = Math.max(0, Math.min(1, volA * cfGainA * masterVol));
      audioARef.current.playbackRate = rateA;
      audioARef.current.loop = loopA;
    }
  }, [volA, crossfader, masterVol, rateA, loopA]);

  useEffect(() => {
    if (audioBRef.current) {
      const cfGainB = Math.min(1, crossfader * 2);
      audioBRef.current.volume = Math.max(0, Math.min(1, volB * cfGainB * masterVol));
      audioBRef.current.playbackRate = rateB;
      audioBRef.current.loop = loopB;
    }
  }, [volB, crossfader, masterVol, rateB, loopB]);

  const srcA = sources.find((s) => s.id === deckATrack);
  const srcB = sources.find((s) => s.id === deckBTrack);

  const toggleDeck = (deck: "A" | "B") => {
    const el = deck === "A" ? audioARef.current : audioBRef.current;
    const isPlaying = deck === "A" ? playA : playB;
    if (!el || !el.src) return;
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
              <span className="font-bold text-studio-cyan">DECK A</span>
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
            <button onClick={() => cueDeck("A")} className="rounded border border-studio-border px-3 py-2 text-xs text-slate-200">
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={() => setLoopA(!loopA)}
              className={`rounded border px-3 py-2 text-xs ${loopA ? "border-studio-cyan text-studio-cyan" : "border-studio-border text-slate-400"}`}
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
                <div className="uppercase">{band}</div>
                <input
                  type="range"
                  min={-12}
                  max={12}
                  value={eqA[band]}
                  onChange={(e) => setEqA({ ...eqA, [band]: Number(e.target.value) })}
                  className="w-full accent-studio-cyan"
                />
              </div>
            ))}
          </div>
          {srcA && <audio ref={audioARef} src={srcA.url} onEnded={() => setPlayA(false)} />}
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

          <div className="grid grid-cols-2 gap-3 text-[11px] text-slate-400">
            <div>
              <div>FX Echo/Delay: {Math.round(fxEcho * 100)}%</div>
              <input type="range" min={0} max={1} step={0.05} value={fxEcho} onChange={(e) => setFxEcho(Number(e.target.value))} className="w-full" />
            </div>
            <div>
              <div>Filter Cutoff: {fxFilter}%</div>
              <input type="range" min={10} max={100} value={fxFilter} onChange={(e) => setFxFilter(Number(e.target.value))} className="w-full" />
            </div>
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
              <span className="font-bold text-studio-violet">DECK B</span>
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
            <button onClick={() => cueDeck("B")} className="rounded border border-studio-border px-3 py-2 text-xs text-slate-200">
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={() => setLoopB(!loopB)}
              className={`rounded border px-3 py-2 text-xs ${loopB ? "border-studio-violet text-studio-violet" : "border-studio-border text-slate-400"}`}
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
                <div className="uppercase">{band}</div>
                <input
                  type="range"
                  min={-12}
                  max={12}
                  value={eqB[band]}
                  onChange={(e) => setEqB({ ...eqB, [band]: Number(e.target.value) })}
                  className="w-full accent-studio-violet"
                />
              </div>
            ))}
          </div>
          {srcB && <audio ref={audioBRef} src={srcB.url} onEnded={() => setPlayB(false)} />}
        </div>
      </div>
    </div>
  );
}
