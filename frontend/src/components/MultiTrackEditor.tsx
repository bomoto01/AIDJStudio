"use client";

import { useEffect, useRef, useState } from "react";
import { Copy, Download, Magnet, Play, Redo2, Scissors, Trash2, Undo2, ZoomIn, ZoomOut } from "lucide-react";
import { api } from "@/lib/api";
import { EditorTrack, useStudioStore } from "@/store/studioStore";

interface MultiTrackEditorProps {
  projectId: string;
  defaultSource?: { sourceType: "source_track" | "remix_version"; sourceId: string } | null;
  onSaveState: (tracks: EditorTrack[]) => void;
}

export function MultiTrackEditor({ projectId, defaultSource, onSaveState }: MultiTrackEditorProps) {
  const { editorTracks, setEditorTracks, undoEditor, redoEditor, historyPast, historyFuture } = useStudioStore();
  const [zoom, setZoom] = useState(12); // px per second
  const [playheadSec, setPlayheadSec] = useState(0);
  const [snapEnabled, setSnapEnabled] = useState(true);
  const [gridStepSec, setGridStepSec] = useState(0.5);
  const [autosaveStatus, setAutosaveStatus] = useState<"idle" | "saving" | "saved">("idle");
  const isFirstRender = useRef(true);
  const [outputFormat, setOutputFormat] = useState<"wav" | "mp3" | "flac">("wav");

  useEffect(() => {
    if (isFirstRender.current) {
      isFirstRender.current = false;
      return;
    }
    setAutosaveStatus("saving");
    const timer = setTimeout(() => {
      onSaveState(editorTracks);
      setAutosaveStatus("saved");
    }, 2500);
    return () => clearTimeout(timer);
  }, [editorTracks]);

  const snapTime = (val: number) => {
    if (!snapEnabled) return Number(val.toFixed(2));
    return Number((Math.round(val / gridStepSec) * gridStepSec).toFixed(2));
  };
  const [rendering, setRendering] = useState(false);
  const [renderProgress, setRenderProgress] = useState(0);
  const [renderError, setRenderError] = useState("");
  const [renderResult, setRenderResult] = useState<any>(null);

  const updateTrack = (id: string, patch: Partial<EditorTrack>) => {
    const next = editorTracks.map((t) => (t.id === id ? { ...t, ...patch } : t));
    setEditorTracks(next);
  };

  const splitClipAtPlayhead = (trackId: string) => {
    const next = editorTracks.map((t) => {
      if (t.id !== trackId) return t;
      const newClips: typeof t.clips = [];
      for (const c of t.clips) {
        if (playheadSec > c.start && playheadSec < c.start + c.duration) {
          const leftDur = Number((playheadSec - c.start).toFixed(2));
          const rightDur = Number((c.duration - leftDur).toFixed(2));
          const baseClipStart = c.clip_start ?? 0;
          newClips.push({ ...c, duration: leftDur, clip_start: baseClipStart, clip_end: baseClipStart + leftDur });
          newClips.push({
            ...c,
            id: `${c.id}-split-${Date.now()}`,
            start: playheadSec,
            duration: rightDur,
            clip_start: baseClipStart + leftDur,
            clip_end: baseClipStart + leftDur + rightDur,
          });
        } else {
          newClips.push(c);
        }
      }
      return { ...t, clips: newClips };
    });
    setEditorTracks(next);
  };

  const duplicateClip = (trackId: string, clipId: string) => {
    const next = editorTracks.map((t) => {
      if (t.id !== trackId) return t;
      const target = t.clips.find((c) => c.id === clipId);
      if (!target) return t;
      return {
        ...t,
        clips: [
          ...t.clips,
          { ...target, id: `${clipId}-dup-${Date.now()}`, start: Number((target.start + target.duration).toFixed(2)) },
        ],
      };
    });
    setEditorTracks(next);
  };

  const deleteClip = (trackId: string, clipId: string) => {
    const next = editorTracks.map((t) =>
      t.id === trackId ? { ...t, clips: t.clips.filter((c) => c.id !== clipId) } : t
    );
    setEditorTracks(next);
  };

  const handleRenderTimeline = async () => {
    if (editorTracks.length === 0 || rendering) return;
    setRenderError("");
    setRenderResult(null);
    setRendering(true);
    setRenderProgress(10);

    try {
      const payload = {
        project_id: projectId,
        output_format: outputFormat,
        tracks: editorTracks.map((t) => ({
          track_id: t.id,
          name: t.name,
          volume: t.volume,
          pan: t.pan,
          muted: t.muted,
          solo: t.solo,
          fade_in: t.fadeIn || 0,
          fade_out: t.fadeOut || 0,
          clips: t.clips
            .map((c) => ({
              id: c.id,
              label: c.label,
              source_type: c.source_type || defaultSource?.sourceType || "remix_version",
              source_id: c.source_id || defaultSource?.sourceId || "",
              clip_start: c.clip_start ?? 0,
              clip_end: c.clip_end ?? c.duration,
              timeline_position: c.start,
              duration: c.duration,
            }))
            .filter((c) => !!c.source_id),
        })),
      };

      const jobInit = await api.renderTimeline(payload);
      let current = jobInit;
      for (let i = 0; i < 60; i++) {
        if (current.status === "completed") {
          setRenderProgress(100);
          setRenderResult(current.result);
          setRendering(false);
          return;
        }
        if (current.status === "failed" || current.status === "cancelled") {
          throw new Error(current.error_message || "Render timeline thất bại.");
        }
        await new Promise((r) => setTimeout(r, 900));
        current = await api.getJob(jobInit.job_id);
        setRenderProgress(current.progress ?? 30);
      }
      throw new Error("Tác vụ render vượt quá thời gian chờ.");
    } catch (err: any) {
      setRenderError(err.message || "Không thể render timeline.");
      setRendering(false);
    }
  };

  return (
    <div className="rounded-xl border border-studio-border bg-[#0b0f18] p-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-studio-border pb-3">
        <div className="flex items-center gap-2">
          <button
            onClick={undoEditor}
            disabled={historyPast.length === 0}
            className="flex items-center gap-1 rounded border border-studio-border px-2.5 py-1.5 text-xs text-slate-300 disabled:opacity-40"
          >
            <Undo2 className="h-3.5 w-3.5" /> Undo
          </button>
          <button
            onClick={redoEditor}
            disabled={historyFuture.length === 0}
            className="flex items-center gap-1 rounded border border-studio-border px-2.5 py-1.5 text-xs text-slate-300 disabled:opacity-40"
          >
            <Redo2 className="h-3.5 w-3.5" /> Redo
          </button>
          <button onClick={() => setZoom((z) => Math.max(6, z - 2))} className="rounded border border-studio-border p-1.5 text-slate-300">
            <ZoomOut className="h-3.5 w-3.5" />
          </button>
          <button onClick={() => setZoom((z) => Math.min(30, z + 2))} className="rounded border border-studio-border p-1.5 text-slate-300">
            <ZoomIn className="h-3.5 w-3.5" />
          </button>
          <button
            onClick={() => setSnapEnabled((s) => !s)}
            className={`flex items-center gap-1 rounded border px-2.5 py-1.5 text-xs ${
              snapEnabled ? "border-studio-cyan bg-studio-cyan/15 text-studio-cyan" : "border-studio-border text-slate-400"
            }`}
          >
            <Magnet className="h-3.5 w-3.5" /> Snap {snapEnabled ? `${gridStepSec}s` : "Off"}
          </button>
          {snapEnabled && (
            <select
              value={gridStepSec}
              onChange={(e) => setGridStepSec(Number(e.target.value))}
              className="rounded border border-studio-border bg-studio-panel px-1.5 py-1 text-xs text-slate-200"
            >
              <option value={0.25}>1/16 (0.25s)</option>
              <option value={0.5}>1/8 (0.5s)</option>
              <option value={1.0}>1/4 (1.0s)</option>
            </select>
          )}
          {autosaveStatus !== "idle" && (
            <span className="text-[11px] text-slate-400">
              {autosaveStatus === "saving" ? "Đang tự động lưu..." : "Đã tự động lưu"}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="text-slate-400">Playhead (s):</span>
          <input
            type="number"
            min={0}
            step={snapEnabled ? gridStepSec : 0.1}
            value={playheadSec}
            onChange={(e) => setPlayheadSec(Math.max(0, snapTime(Number(e.target.value))))}
            className="w-16 rounded border border-studio-border bg-studio-panel px-2 py-1 font-mono text-white"
          />
          <button
            onClick={() => onSaveState(editorTracks)}
            className="rounded border border-studio-cyan/40 px-3 py-1.5 font-semibold text-studio-cyan"
          >
            Lưu Timeline
          </button>
          <select
            value={outputFormat}
            onChange={(e) => setOutputFormat(e.target.value as "wav" | "mp3" | "flac")}
            className="rounded border border-studio-border bg-studio-panel px-2 py-1.5 text-xs text-white"
          >
            <option value="wav">WAV</option>
            <option value="mp3">MP3 320k</option>
            <option value="flac">FLAC</option>
          </select>
          <button
            disabled={rendering || editorTracks.length === 0}
            onClick={handleRenderTimeline}
            className="flex items-center gap-1.5 rounded bg-gradient-to-r from-studio-cyan to-studio-violet px-3 py-1.5 font-semibold text-white disabled:opacity-40"
          >
            <Play className="h-3.5 w-3.5" />
            {rendering ? `Đang Render (${renderProgress}%)` : "Render Timeline"}
          </button>
        </div>
      </div>

      {renderError && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
          {renderError}
        </div>
      )}

      {renderResult && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs">
          <div>
            <div className="font-semibold text-emerald-300">Render Timeline hoàn tất: {renderResult.filename}</div>
            <div className="font-mono text-[11px] text-slate-300">
              {renderResult.duration_seconds}s • {(renderResult.file_size_bytes / 1024).toFixed(1)} KB
            </div>
          </div>
          <div className="flex items-center gap-3">
            <audio controls src={renderResult.stream_url} className="h-8 w-56" />
            <a
              href={renderResult.download_url}
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-1 rounded bg-emerald-500 px-3 py-1.5 font-semibold text-slate-950"
            >
              <Download className="h-3.5 w-3.5" /> Tải Về
            </a>
          </div>
        </div>
      )}

      {editorTracks.length === 0 ? (
        <div className="py-10 text-center text-sm text-slate-400">
          Chưa có track nào trong Multi-track Editor. Hãy tạo một bản Remix ở tab &quot;AI Remix Producer&quot; để nạp các track vào timeline!
        </div>
      ) : (
        <div className="space-y-2 overflow-x-auto">
          {editorTracks.map((track) => (
            <div key={track.id} className="flex items-stretch gap-3 rounded-lg border border-studio-border bg-studio-panel p-2.5">
              {/* Track Controls */}
              <div className="w-60 shrink-0 space-y-1.5 border-r border-studio-border pr-3">
                <div className="flex items-center justify-between">
                  <span className="truncate text-xs font-semibold text-white">{track.name}</span>
                  <div className="flex gap-1">
                    <button
                      onClick={() => updateTrack(track.id, { muted: !track.muted })}
                      className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${track.muted ? "bg-rose-500 text-white" : "bg-studio-elevated text-slate-400"}`}
                    >
                      M
                    </button>
                    <button
                      onClick={() => updateTrack(track.id, { solo: !track.solo })}
                      className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${track.solo ? "bg-amber-400 text-slate-950" : "bg-studio-elevated text-slate-400"}`}
                    >
                      S
                    </button>
                    <button
                      onClick={() => splitClipAtPlayhead(track.id)}
                      title="Cắt clip tại Playhead"
                      className="rounded bg-studio-elevated p-1 text-slate-300 hover:text-studio-cyan"
                    >
                      <Scissors className="h-3 w-3" />
                    </button>
                  </div>
                </div>
                <div className="flex items-center gap-2 text-[10px] text-slate-400">
                  <span>Vol</span>
                  <input
                    type="range"
                    min={0}
                    max={1.5}
                    step={0.05}
                    value={track.volume}
                    onChange={(e) => updateTrack(track.id, { volume: Number(e.target.value) })}
                    className="flex-1 accent-studio-cyan"
                  />
                  <span>Pan</span>
                  <input
                    type="range"
                    min={-1}
                    max={1}
                    step={0.1}
                    value={track.pan}
                    onChange={(e) => updateTrack(track.id, { pan: Number(e.target.value) })}
                    className="w-12 accent-studio-violet"
                  />
                </div>
                <div className="flex items-center gap-2 text-[10px] text-slate-400">
                  <span>FadeIn(s)</span>
                  <input
                    type="number"
                    min={0}
                    max={10}
                    step={0.2}
                    value={track.fadeIn || 0}
                    onChange={(e) => updateTrack(track.id, { fadeIn: Math.max(0, Number(e.target.value)) })}
                    className="w-12 rounded border border-studio-border bg-[#0b0f18] px-1 text-white"
                  />
                  <span>Out(s)</span>
                  <input
                    type="number"
                    min={0}
                    max={10}
                    step={0.2}
                    value={track.fadeOut || 0}
                    onChange={(e) => updateTrack(track.id, { fadeOut: Math.max(0, Number(e.target.value)) })}
                    className="w-12 rounded border border-studio-border bg-[#0b0f18] px-1 text-white"
                  />
                </div>
              </div>

              {/* Timeline Lane */}
              <div className="relative min-h-[60px] flex-1 overflow-x-auto rounded bg-[#070a10] p-1">
                <div
                  className="relative h-full"
                  style={{ width: Math.max(600, 64 * zoom) }}
                >
                  {/* Playhead */}
                  <div
                    className="pointer-events-none absolute top-0 bottom-0 z-10 w-0.5 bg-studio-amber"
                    style={{ left: playheadSec * zoom }}
                  />
                  {track.clips.map((clip) => (
                    <div
                      key={clip.id}
                      className="absolute top-1 bottom-1 flex items-center justify-between rounded border border-studio-cyan/40 bg-studio-cyan/20 px-2 text-[11px] text-white"
                      style={{
                        left: clip.start * zoom,
                        width: Math.max(48, clip.duration * zoom),
                      }}
                    >
                      <span className="truncate">{clip.label}</span>
                      <div className="flex items-center gap-1">
                        <button onClick={() => duplicateClip(track.id, clip.id)} title="Nhân bản">
                          <Copy className="h-3 w-3 text-slate-200 hover:text-studio-cyan" />
                        </button>
                        <button onClick={() => deleteClip(track.id, clip.id)} title="Xóa clip">
                          <Trash2 className="h-3 w-3 text-slate-200 hover:text-rose-400" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
