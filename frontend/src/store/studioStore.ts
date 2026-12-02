import { create } from "zustand";

export interface EditorTrack {
  id: string;
  name: string;
  role: string;
  volume: number;
  pan: number;
  muted: boolean;
  solo: boolean;
  fadeIn: number;
  fadeOut: number;
  clips: {
    id: string;
    start: number;
    duration: number;
    clip_start?: number;
    clip_end?: number;
    source_type?: "source_track" | "remix_version" | "sample_asset";
    source_id?: string;
    label: string;
  }[];
}

interface StudioState {
  activeTab: string;
  setActiveTab: (tab: string) => void;
  selectedTrackId: string | null;
  setSelectedTrackId: (id: string | null) => void;
  selectedRemixId: string | null;
  setSelectedRemixId: (id: string | null) => void;

  // Non-destructive Multi-track Editor state with Undo/Redo
  editorTracks: EditorTrack[];
  historyPast: EditorTrack[][];
  historyFuture: EditorTrack[][];
  setEditorTracks: (tracks: EditorTrack[], recordHistory?: boolean) => void;
  undoEditor: () => void;
  redoEditor: () => void;
}

export const useStudioStore = create<StudioState>((set, get) => ({
  activeTab: "import",
  setActiveTab: (tab) => set({ activeTab: tab }),
  selectedTrackId: null,
  setSelectedTrackId: (id) => set({ selectedTrackId: id }),
  selectedRemixId: null,
  setSelectedRemixId: (id) => set({ selectedRemixId: id }),

  editorTracks: [],
  historyPast: [],
  historyFuture: [],
  setEditorTracks: (tracks, recordHistory = true) => {
    const prev = get().editorTracks;
    set({
      editorTracks: tracks,
      historyPast: recordHistory ? [...get().historyPast.slice(-19), prev] : get().historyPast,
      historyFuture: recordHistory ? [] : get().historyFuture,
    });
  },
  undoEditor: () => {
    const { historyPast, editorTracks, historyFuture } = get();
    if (historyPast.length === 0) return;
    const previous = historyPast[historyPast.length - 1];
    set({
      editorTracks: previous,
      historyPast: historyPast.slice(0, -1),
      historyFuture: [editorTracks, ...historyFuture],
    });
  },
  redoEditor: () => {
    const { historyPast, editorTracks, historyFuture } = get();
    if (historyFuture.length === 0) return;
    const next = historyFuture[0];
    set({
      editorTracks: next,
      historyPast: [...historyPast, editorTracks],
      historyFuture: historyFuture.slice(1),
    });
  },
}));
