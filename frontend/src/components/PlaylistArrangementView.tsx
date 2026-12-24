"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Pause, Play, Search, Sparkles, Volume2, VolumeX, Waves, Zap } from "lucide-react";
import { api } from "@/lib/api";

interface PlaylistTrack {
  id: string;
  name: string;
  color: string;
  bg: string;
  muted: boolean;
}

const DEFAULT_TRACKS: PlaylistTrack[] = [
  { id: "kick", name: "Power ShortKick", color: "#f97316", bg: "rgba(249,115,22,0.35)", muted: false },
  { id: "clap", name: "Attack Clap / Snare", color: "#eab308", bg: "rgba(234,179,8,0.30)", muted: false },
  { id: "hat", name: "Hi-Hat 16th", color: "#bef264", bg: "rgba(190,242,100,0.28)", muted: false },
  { id: "riser", name: "Riser Noise / FX", color: "#a78bfa", bg: "rgba(167,139,250,0.28)", muted: false },
  { id: "heavy_bass", name: "808 / Heavy Bass", color: "#ef4444", bg: "rgba(239,68,68,0.38)", muted: false },
  { id: "square_sub", name: "Square Sub Boost", color: "#f43f5e", bg: "rgba(244,63,94,0.34)", muted: false },
  { id: "lead", name: "Supersaw Lead", color: "#3b82f6", bg: "rgba(59,130,246,0.34)", muted: false },
  { id: "automation", name: "Gross Beat / Vol Auto", color: "#6366f1", bg: "rgba(99,102,241,0.28)", muted: false },
];

const PATTERNS = [
  { id: "kick", label: "Power Kick", color: "bg-orange-500/80 border-orange-400" },
  { id: "clap", label: "Club Clap", color: "bg-yellow-500/80 border-yellow-400" },
  { id: "hat", label: "Hi-Hat Groove", color: "bg-lime-400/80 border-lime-300 text-slate-950" },
  { id: "riser", label: "Misc Riser", color: "bg-purple-500/80 border-purple-400" },
  { id: "heavy_bass", label: "808 Heavy Bass", color: "bg-red-600/85 border-red-400" },
  { id: "square_sub", label: "Square Sub", color: "bg-rose-600/85 border-rose-400" },
  { id: "lead", label: "DEDZII Lead", color: "bg-blue-600/85 border-blue-400" },
  { id: "automation", label: "Sidechain Auto", color: "bg-indigo-500/80 border-indigo-400" },
];

const SECTIONS = [
  { label: "Intro", start: 0, span: 2 },
  { label: "V1", start: 2, span: 2 },
  { label: "Drop 1", start: 4, span: 4 },
  { label: "V2 / Break", start: 8, span: 2 },
  { label: "Mid 8 - Ramp", start: 10, span: 2 },
  { label: "Drop 2", start: 12, span: 3 },
  { label: "Outro", start: 15, span: 1 },
];

const TOTAL_BARS = 16;

function buildInitialGrid(): Record<string, boolean[]> {
  const g: Record<string, boolean[]> = {};
  for (const t of DEFAULT_TRACKS) g[t.id] = Array(TOTAL_BARS).fill(false);
  [2, 3, 4, 5, 6, 7, 12, 13, 14].forEach((i) => (g.kick[i] = true));
  [4, 5, 6, 7, 12, 13, 14].forEach((i) => (g.clap[i] = true));
  [2, 3, 4, 5, 6, 7, 10, 11, 12, 13, 14].forEach((i) => (g.hat[i] = true));
  [1, 3, 10, 11].forEach((i) => (g.riser[i] = true));
  [4, 5, 6, 7, 12, 13, 14].forEach((i) => (g.heavy_bass[i] = true));
  [4, 5, 6, 7, 12, 13, 14].forEach((i) => (g.square_sub[i] = true));
  [0, 1, 4, 5, 6, 7, 8, 9, 12, 13, 14].forEach((i) => (g.lead[i] = true));
  [4, 5, 6, 7, 12, 13, 14].forEach((i) => (g.automation[i] = true));
  return g;
}

export function PlaylistArrangementView({
  projectId,
  bpm = 140,
  musicalKey = "Am",
  libraryItems = [],
  generatedItems = [],
  onBassGenerated,
}: {
  projectId: string;
  bpm?: number;
  musicalKey?: string;
  libraryItems?: any[];
  generatedItems?: any[];
  onBassGenerated?: () => void;
}) {
  const [tracks, setTracks] = useState<PlaylistTrack[]>(DEFAULT_TRACKS);
  const [grid, setGrid] = useState<Record<string, boolean[]>>(buildInitialGrid);
  const [selectedPattern, setSelectedPattern] = useState<string>("heavy_bass");
  const [soundQuery, setSoundQuery] = useState("");
  const [bassStyle, setBassStyle] = useState<"vinahouse_offbeat" | "808_sub" | "square_sub" | "rolling_bass">("vinahouse_offbeat");
  const [drive, setDrive] = useState(2.6);
  const [subLevel, setSubLevel] = useState(0.9);
  const [generatingBass, setGeneratingBass] = useState(false);
  const [lastBass, setLastBass] = useState<any | null>(null);
  const [bassError, setBassError] = useState("");
  const [isPlaying, setIsPlaying] = useState(false);
  const [playBar, setPlayBar] = useState(0);
  const [browserTab, setBrowserTab] = useState<"ALL" | "PLUGINS" | "SOUNDS" | "LIBRARY">("ALL");

  const FX_PLUGINS = [
    { group: "Distortion", items: ["Soft Clipper", "Fast Dist", "WaveShaper", "Blood Overdrive"] },
    { group: "Filter & EQ", items: ["Parametric EQ 2", "Low-Pass Sweep", "High-Pass Cut"] },
    { group: "Delay / Reverb", items: ["Tempo Ping-Pong", "Club Plate Reverb", "Stereo Enhancer"] },
    { group: "Dynamics", items: ["Sidechain Duck", "Master Limiter", "Bus Compressor"] },
  ];

  const renderClipVisual = (trackId: string, color: string) => {
    if (trackId === "automation") {
      return (
        <svg viewBox="0 0 100 32" preserveAspectRatio="none" className="h-full w-full">
          <path d="M0,28 C25,26 40,8 60,8 C75,8 85,22 100,6 L100,32 L0,32 Z" fill={color} fillOpacity="0.32" />
          <path d="M0,28 C25,26 40,8 60,8 C75,8 85,22 100,6" fill="none" stroke={color} strokeWidth="1.6" />
        </svg>
      );
    }
    if (trackId === "riser") {
      return (
        <svg viewBox="0 0 100 32" preserveAspectRatio="none" className="h-full w-full">
          <path d="M0,28 L100,4 L100,30 L0,30 Z" fill={color} fillOpacity="0.38" />
        </svg>
      );
    }
    if (trackId === "heavy_bass" || trackId === "square_sub" || trackId === "lead") {
      const bars = trackId === "lead" ? [8, 16, 12, 20, 6, 14, 10, 18] : [20, 20, 18, 22, 16, 20, 20, 14];
      return (
        <svg viewBox="0 0 100 32" preserveAspectRatio="none" className="h-full w-full px-0.5">
          {bars.map((y, i) => (
            <rect key={i} x={i * 12.5 + 1} y={y} width={9.5} height={3.5} rx={1} fill="#fff" fillOpacity="0.82" />
          ))}
        </svg>
      );
    }
    // Kick / Clap / Hat transient waveform bars
    const spikes = trackId === "kick" ? [0, 25, 50, 75] : trackId === "clap" ? [25, 75] : [6, 19, 31, 44, 56, 69, 81, 94];
    return (
      <svg viewBox="0 0 100 32" preserveAspectRatio="none" className="h-full w-full">
        {spikes.map((x, i) => (
          <rect key={i} x={x} y={trackId === "kick" ? 4 : 8} width={trackId === "kick" ? 4 : 2.5} height={trackId === "kick" ? 24 : 16} rx={0.8} fill="#fff" fillOpacity="0.78" />
        ))}
      </svg>
    );
  };

  const audioCtxRef = useRef<AudioContext | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const filteredSounds = useMemo(() => {
    const merged = [
      ...generatedItems.map((g: any) => ({ ...g, sourceLabel: g.asset_type || "AI" })),
      ...libraryItems.map((l: any) => ({ ...l, sourceLabel: l.category || "Sample" })),
    ];
    const q = soundQuery.trim().toLowerCase();
    return q ? merged.filter((s) => (s.name || "").toLowerCase().includes(q) || (s.genre || "").toLowerCase().includes(q)) : merged;
  }, [generatedItems, libraryItems, soundQuery]);

  const toggleCell = (trackId: string, barIdx: number) => {
    setGrid((prev) => ({
      ...prev,
      [trackId]: prev[trackId].map((val, idx) => (idx === barIdx ? !val : val)),
    }));
  };

  const toggleMute = (trackId: string) => {
    setTracks((prev) => prev.map((t) => (t.id === trackId ? { ...t, muted: !t.muted } : t)));
  };

  const triggerBarPreview = (barIdx: number) => {
    if (!audioCtxRef.current) {
      audioCtxRef.current = new (window.AudioContext || (window as any).webkitAudioContext)();
    }
    const ctx = audioCtxRef.current;
    if (ctx.state === "suspended") ctx.resume().catch(() => {});
    const now = ctx.currentTime;
    const isMuted = (id: string) => tracks.find((t) => t.id === id)?.muted;

    if (grid.kick?.[barIdx] && !isMuted("kick")) {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.frequency.setValueAtTime(155, now);
      osc.frequency.exponentialRampToValueAtTime(48, now + 0.14);
      gain.gain.setValueAtTime(0.65, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.25);
      osc.connect(gain).connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.26);
    }

    if ((grid.heavy_bass?.[barIdx] || grid.square_sub?.[barIdx]) && (!isMuted("heavy_bass") || !isMuted("square_sub"))) {
      const osc = ctx.createOscillator();
      const filter = ctx.createBiquadFilter();
      const gain = ctx.createGain();
      osc.type = bassStyle === "square_sub" ? "square" : "sawtooth";
      const baseHz = [55.0, 43.65, 65.41, 49.0][barIdx % 4];
      osc.frequency.setValueAtTime(baseHz * 1.4, now + 0.12);
      osc.frequency.exponentialRampToValueAtTime(baseHz, now + 0.18);
      filter.type = "lowpass";
      filter.frequency.setValueAtTime(340, now + 0.12);
      gain.gain.setValueAtTime(0.001, now);
      gain.gain.linearRampToValueAtTime(0.45 * subLevel, now + 0.14);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.42);
      osc.connect(filter).connect(gain).connect(ctx.destination);
      osc.start(now + 0.1);
      osc.stop(now + 0.44);
    }
  };

  useEffect(() => {
    if (!isPlaying) {
      if (timerRef.current) clearInterval(timerRef.current);
      return;
    }
    const msPerBar = Math.max(250, Math.round((60 / Math.max(60, bpm)) * 1000 * 1.2));
    triggerBarPreview(playBar);
    timerRef.current = setInterval(() => {
      setPlayBar((prev) => {
        const next = (prev + 1) % TOTAL_BARS;
        triggerBarPreview(next);
        return next;
      });
    }, msPerBar);
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [isPlaying, bpm, grid, tracks, bassStyle, subLevel]);

  const handleGeneratePunchyBass = async () => {
    setGeneratingBass(true);
    setBassError("");
    try {
      const res = await api.generatePunchyBass({
        project_id: projectId,
        name: `AI Heavy Bass (${bassStyle})`,
        bpm,
        musical_key: musicalKey,
        bars: 4,
        bass_style: bassStyle,
        drive,
        sub_level: subLevel,
        seed: Math.floor(Math.random() * 100000),
      });
      setLastBass(res);
      setGrid((prev) => ({
        ...prev,
        heavy_bass: prev.heavy_bass.map((_, i) => (i >= 4 && i <= 7) || (i >= 12 && i <= 14)),
        square_sub: prev.square_sub.map((_, i) => (i >= 4 && i <= 7) || (i >= 12 && i <= 14)),
      }));
      onBassGenerated?.();
    } catch (err: any) {
      setBassError(err.message || "Không thể tạo bass lúc này.");
    } finally {
      setGeneratingBass(false);
    }
  };

  return (
    <div className="rounded-xl border border-studio-border bg-[#1b222a] text-slate-200 overflow-hidden shadow-2xl">
      {/* FL-STYLE TOP TOOLBAR */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#2c3540] bg-[#252d36] px-3 py-2 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setIsPlaying((p) => !p)}
            className="flex items-center gap-1.5 rounded bg-emerald-500 px-3 py-1.5 font-bold text-slate-950 hover:bg-emerald-400"
          >
            {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
            {isPlaying ? "Stop" : "Play Playlist"}
          </button>
          <span className="rounded bg-[#11161c] px-2.5 py-1 font-mono text-amber-300 border border-[#323c48]">
            {bpm} BPM • {musicalKey}
          </span>
          <span className="font-semibold text-slate-300 hidden sm:inline">Playlist — Arrangement</span>
        </div>

        {/* AI PUNCHY BASS CONTROLS */}
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Kiểu bass"
            value={bassStyle}
            onChange={(e) => setBassStyle(e.target.value as any)}
            className="rounded border border-[#394452] bg-[#141a21] px-2 py-1 text-[11px] text-white"
          >
            <option value="vinahouse_offbeat">Vinahouse Offbeat Bass</option>
            <option value="808_sub">808 Heavy Sub</option>
            <option value="square_sub">Square Sub Boost</option>
            <option value="rolling_bass">Rolling Club Bass</option>
          </select>
          <label className="flex items-center gap-1 text-[11px] text-slate-300">
            <Zap className="h-3 w-3 text-rose-400" /> Drive
            <input type="range" min={1.0} max={4.5} step={0.1} value={drive} onChange={(e) => setDrive(Number(e.target.value))} className="w-16 accent-rose-500" />
          </label>
          <label className="flex items-center gap-1 text-[11px] text-slate-300">
            <Waves className="h-3 w-3 text-cyan-400" /> Sub
            <input type="range" min={0.4} max={1.0} step={0.05} value={subLevel} onChange={(e) => setSubLevel(Number(e.target.value))} className="w-14 accent-cyan-400" />
          </label>
          <button
            type="button"
            disabled={generatingBass}
            onClick={handleGeneratePunchyBass}
            className="flex items-center gap-1.5 rounded bg-gradient-to-r from-rose-600 to-orange-500 px-3 py-1.5 text-[11px] font-bold text-white hover:opacity-90 disabled:opacity-50"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {generatingBass ? "Đang tạo bass..." : "AI Tự Tạo Bass Chắc, Mạnh"}
          </button>
        </div>
      </div>

      {bassError && (
        <div className="border-b border-rose-500/30 bg-rose-500/15 px-3 py-1.5 text-[11px] text-rose-200">{bassError}</div>
      )}

      {lastBass && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-emerald-500/30 bg-[#121c18] px-3 py-2 text-xs">
          <div className="flex items-center gap-2 text-emerald-300">
            <Sparkles className="h-3.5 w-3.5" />
            <span className="font-semibold">{lastBass.name}</span>
            <span className="font-mono text-[11px] text-slate-300">
              Drive {lastBass.drive}x • Sub {Math.round(lastBass.sub_level * 100)}% • {lastBass.duration_seconds}s
            </span>
          </div>
          <div className="flex items-center gap-3">
            <audio controls src={lastBass.stream_url} className="h-7 w-56" />
            {lastBass.midi_url && (
              <a href={lastBass.midi_url} target="_blank" rel="noreferrer" className="text-[11px] text-cyan-300 hover:underline">
                Tải MIDI
              </a>
            )}
          </div>
        </div>
      )}

      {/* MAIN 3-COLUMN FL STUDIO PLAYLIST LAYOUT */}
      <div className="grid grid-cols-1 lg:grid-cols-[200px_150px_1fr] min-h-[420px]">
        {/* LEFT: FL STUDIO BROWSER (ALL / PLUGINS / SOUNDS / LIBRARY) */}
        <div className="border-r border-[#2c3540] bg-[#161c23] p-2 space-y-2 hidden lg:block">
          <div className="grid grid-cols-4 gap-0.5 rounded bg-[#0f1419] p-0.5 text-[9px] font-bold">
            {(["ALL", "PLUGINS", "SOUNDS", "LIBRARY"] as const).map((tab) => (
              <button
                key={tab}
                type="button"
                onClick={() => setBrowserTab(tab)}
                className={`rounded py-1 transition ${browserTab === tab ? "bg-[#303c4a] text-amber-300" : "text-slate-400 hover:text-white"}`}
              >
                {tab}
              </button>
            ))}
          </div>
          <div className="relative">
            <Search className="pointer-events-none absolute left-2 top-1.5 h-3 w-3 text-slate-500" />
            <input
              value={soundQuery}
              onChange={(e) => setSoundQuery(e.target.value)}
              placeholder="Search sounds & FX..."
              className="w-full rounded border border-[#2f3945] bg-[#0f1419] py-1 pl-6 pr-2 text-[11px] text-white"
            />
          </div>
          <div className="max-h-[380px] overflow-y-auto space-y-1.5">
            {(browserTab === "ALL" || browserTab === "PLUGINS") && (
              <div className="space-y-1">
                <div className="px-1 text-[10px] font-bold uppercase tracking-wider text-amber-300/90">Effects / Plugins</div>
                {FX_PLUGINS.map((grp) => (
                  <div key={grp.group} className="rounded border border-[#252f3a] bg-[#1b232c] px-2 py-1">
                    <div className="text-[10px] font-semibold text-slate-300">▸ {grp.group}</div>
                    <div className="mt-0.5 space-y-0.5 pl-2">
                      {grp.items.map((fx) => (
                        <div key={fx} className="text-[10px] text-slate-400 hover:text-white cursor-default">
                          • {fx}
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
            {(browserTab === "ALL" || browserTab === "SOUNDS" || browserTab === "LIBRARY") && (
              <div className="space-y-1">
                <div className="px-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">Sounds & Samples</div>
                {filteredSounds.slice(0, 20).map((s: any) => (
                  <div key={s.id} className="rounded border border-[#2a333e] bg-[#1e262f] px-2 py-1.5 text-[11px]">
                    <div className="truncate font-medium text-white">{s.name}</div>
                    <div className="flex items-center justify-between text-[10px] text-slate-400">
                      <span>{s.sourceLabel}</span>
                      <span className="font-mono">{s.bpm || bpm} BPM</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* CENTER-LEFT: PATTERN PICKER */}
        <div className="border-r border-[#2c3540] bg-[#1d252e] p-2 space-y-1.5 hidden lg:block">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400 px-1 pb-1">Patterns</div>
          {PATTERNS.map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => setSelectedPattern(p.id)}
              className={`flex w-full items-center justify-between rounded border px-2 py-1.5 text-[11px] font-semibold transition ${
                selectedPattern === p.id ? `${p.color} text-white ring-1 ring-white` : "border-[#323c48] bg-[#26303b] text-slate-200 hover:bg-[#303c4a]"
              }`}
            >
              <span className="truncate">{p.label}</span>
            </button>
          ))}
        </div>

        {/* RIGHT: PLAYLIST ARRANGEMENT GRID */}
        <div className="overflow-x-auto bg-[#1f2730]">
          <div className="min-w-[820px]">
            {/* SECTION MARKERS HEADER */}
            <div className="grid grid-cols-[155px_1fr] border-b border-[#323c48] bg-[#161c23]">
              <div className="px-2 py-1.5 text-[10px] font-mono uppercase text-slate-400">Track Lanes</div>
              <div className="grid" style={{ gridTemplateColumns: "repeat(16, minmax(0, 1fr))" }}>
                {SECTIONS.map((sec) => (
                  <div
                    key={sec.label}
                    style={{ gridColumn: `span ${sec.span} / span ${sec.span}` }}
                    className="border-l border-[#3a4654] px-1.5 py-1 text-[10px] font-semibold text-amber-200 bg-[#252f3a]/70"
                  >
                    {sec.label}
                  </div>
                ))}
              </div>
            </div>

            {/* BAR NUMBERS (Click to scrub playhead) */}
            <div className="grid grid-cols-[155px_1fr] border-b border-[#323c48] bg-[#182028]">
              <div className="px-2 py-1 text-[10px] text-slate-500">Bar #</div>
              <div className="grid" style={{ gridTemplateColumns: "repeat(16, minmax(0, 1fr))" }}>
                {Array.from({ length: TOTAL_BARS }).map((_, barIdx) => (
                  <button
                    key={barIdx}
                    type="button"
                    onClick={() => setPlayBar(barIdx)}
                    className={`border-l border-[#2d3742] py-0.5 text-center font-mono text-[10px] hover:bg-emerald-500/20 ${
                      barIdx === playBar ? "bg-emerald-500/30 text-emerald-200 font-bold" : "text-slate-400"
                    }`}
                  >
                    {barIdx * 4 + 1}
                  </button>
                ))}
              </div>
            </div>

            {/* TRACK LANES WITH VERTICAL GREEN PLAYHEAD */}
            <div className="relative">
              <div
                className="pointer-events-none absolute top-0 bottom-0 z-10 w-[2px] bg-lime-400/90 shadow-[0_0_8px_rgba(163,230,53,0.75)] transition-all duration-150"
                style={{ left: `calc(155px + ((100% - 155px) * ${playBar + 0.02}) / ${TOTAL_BARS})` }}
              >
                <div className="absolute -left-[5px] -top-[2px] h-0 w-0 border-l-[6px] border-r-[6px] border-t-[7px] border-l-transparent border-r-transparent border-t-lime-400" />
              </div>
            {tracks.map((track) => (
              <div key={track.id} className="grid grid-cols-[155px_1fr] border-b border-[#2a333e] hover:bg-white/[0.02]">
                <div className="flex items-center justify-between gap-1 px-2 py-2 bg-[#232c36] border-r border-[#323c48]">
                  <span className="truncate text-[11px] font-medium" style={{ color: track.color }}>
                    {track.name}
                  </span>
                  <button
                    type="button"
                    aria-label={track.muted ? `Bật ${track.name}` : `Tắt ${track.name}`}
                    onClick={() => toggleMute(track.id)}
                    className={`rounded p-0.5 ${track.muted ? "text-slate-500" : "text-emerald-400"}`}
                  >
                    {track.muted ? <VolumeX className="h-3.5 w-3.5" /> : <Volume2 className="h-3.5 w-3.5" />}
                  </button>
                </div>

                <div className="grid" style={{ gridTemplateColumns: "repeat(16, minmax(0, 1fr))" }}>
                  {Array.from({ length: TOTAL_BARS }).map((_, barIdx) => {
                    const active = grid[track.id]?.[barIdx];
                    const isCurrent = isPlaying && barIdx === playBar;
                    return (
                      <button
                        key={barIdx}
                        type="button"
                        aria-label={`${track.name} Bar ${barIdx + 1}`}
                        onClick={() => toggleCell(track.id, barIdx)}
                        className={`h-9 border-l border-[#2d3742] p-0.5 transition ${isCurrent ? "bg-emerald-500/10" : ""}`}
                      >
                        {active && (
                          <div
                            className={`relative h-full w-full overflow-hidden rounded-[3px] border ${
                              track.muted ? "opacity-30" : ""
                            }`}
                            style={{ backgroundColor: track.bg, borderColor: track.color }}
                          >
                            {renderClipVisual(track.id, track.color)}
                          </div>
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
