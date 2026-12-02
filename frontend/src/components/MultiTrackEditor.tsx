"use client";

import { useState } from "react";
import { Copy, Redo2, Scissors, Trash2, Undo2, ZoomIn, ZoomOut } from "lucide-react";
import { EditorTrack, useStudioStore } from "@/store/studioStore";

export function MultiTrackEditor({ onSaveState }: { onSaveState: (tracks: EditorTrack[]) => void }) {
  const { editorTracks, setEditorTracks, undoEditor, redoEditor, historyPast, historyFuture } = useStudioStore();
  const [zoom, setZoom] = useState(12); // px per second
  const [playheadSec, setPlayheadSec] = useState(0);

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
          newClips.push({ ...c, duration: leftDur });
          newClips.push({ ...c, id: `${c.id}-split-${Date.now()}`, start: playheadSec, duration: rightDur });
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
        </div>

        <div className="flex items-center gap-3 text-xs">
          <span className="text-slate-400">Playhead (giây):</span>
          <input
            type="number"
            min={0}
            step={0.5}
            value={playheadSec}
            onChange={(e) => setPlayheadSec(Math.max(0, Number(e.target.value)))}
            className="w-20 rounded border border-studio-border bg-studio-panel px-2 py-1 font-mono text-white"
          />
          <button
            onClick={() => onSaveState(editorTracks)}
            className="rounded bg-studio-cyan px-3 py-1.5 font-semibold text-slate-950"
          >
            Lưu Timeline
          </button>
        </div>
      </div>

      {editorTracks.length === 0 ? (
        <div className="py-10 text-center text-sm text-slate-400">
          Chưa có track nào trong Multi-track Editor. Hãy tạo một bản Remix ở tab &quot;AI Remix Producer&quot; để nạp các track vào timeline!
        </div>
      ) : (
        <div className="space-y-2 overflow-x-auto">
          {editorTracks.map((track) => (
            <div key={track.id} className="flex items-stretch gap-3 rounded-lg border border-studio-border bg-studio-panel p-2.5">
              {/* Track Controls */}
              <div className="w-52 shrink-0 space-y-1.5 border-r border-studio-border pr-3">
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
                    max={1}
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
              </div>

              {/* Timeline Lane */}
              <div className="relative min-h-[54px] flex-1 overflow-x-auto rounded bg-[#070a10] p-1">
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
