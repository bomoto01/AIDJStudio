"use client";

import { useEffect, useRef, useState } from "react";
import { Pause, Play, Volume2 } from "lucide-react";

interface WaveformViewProps {
  peaks: number[];
  streamUrl?: string | null;
  title?: string;
  accentColor?: string;
  height?: number;
}

export function WaveformView({
  peaks,
  streamUrl,
  title,
  accentColor = "#06b6d4",
  height = 68,
}: WaveformViewProps) {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [playing, setPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  const [duration, setDuration] = useState(0);

  useEffect(() => {
    setPlaying(false);
    setProgress(0);
  }, [streamUrl]);

  const togglePlay = () => {
    const audio = audioRef.current;
    if (!audio || !streamUrl) return;
    if (playing) {
      audio.pause();
      setPlaying(false);
    } else {
      audio.play().then(() => setPlaying(true)).catch(() => setPlaying(false));
    }
  };

  const bars = peaks.length > 0 ? peaks : Array.from({ length: 80 }, () => 0.15);

  return (
    <div className="rounded-lg border border-studio-border bg-[#0b0f18] p-3">
      <div className="mb-2 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={togglePlay}
            disabled={!streamUrl}
            className="flex h-8 w-8 items-center justify-center rounded-full bg-studio-cyan/20 text-studio-cyan transition hover:bg-studio-cyan/30 disabled:opacity-40"
            title={playing ? "Tạm dừng" : "Phát thử"}
          >
            {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
          </button>
          <span className="text-xs font-medium text-slate-200">{title || "Waveform"}</span>
        </div>
        <div className="flex items-center gap-2 text-[11px] font-mono text-slate-400">
          <Volume2 className="h-3.5 w-3.5" />
          <span>{duration > 0 ? `${Math.round(progress * duration)}s / ${Math.round(duration)}s` : "Sẵn sàng"}</span>
        </div>
      </div>

      <div
        className="relative flex w-full cursor-pointer items-center gap-[2px] overflow-hidden rounded bg-[#070a10] px-1"
        style={{ height }}
        onClick={(e) => {
          const audio = audioRef.current;
          if (!audio || !duration) return;
          const rect = e.currentTarget.getBoundingClientRect();
          const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
          audio.currentTime = ratio * duration;
          setProgress(ratio);
        }}
      >
        {bars.map((val, idx) => {
          const ratio = idx / bars.length;
          const active = ratio <= progress;
          const hPct = Math.max(8, Math.min(96, val * 100));
          return (
            <div
              key={idx}
              className="flex-1 rounded-sm transition-colors"
              style={{
                height: `${hPct}%`,
                backgroundColor: active ? accentColor : "#2b364d",
              }}
            />
          );
        })}
      </div>

      {streamUrl && (
        <audio
          ref={audioRef}
          src={streamUrl}
          onLoadedMetadata={(e) => setDuration(e.currentTarget.duration || 0)}
          onTimeUpdate={(e) => {
            const d = e.currentTarget.duration || 1;
            setProgress(e.currentTarget.currentTime / d);
          }}
          onEnded={() => {
            setPlaying(false);
            setProgress(0);
          }}
        />
      )}
    </div>
  );
}
