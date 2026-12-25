"use client";

import { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  ArrowLeft,
  AudioWaveform,
  Disc3,
  Download,
  History,
  Layers,
  Library,
  Music2,
  RotateCcw,
  Save,
  Sliders,
  Sparkles,
  Trash2,
  Upload,
  Wand2,
} from "lucide-react";
const AiAssistantPanel = dynamic(
  () => import("@/components/AiAssistantPanel").then((m) => m.AiAssistantPanel),
  { ssr: false, loading: () => <div className="h-64 animate-pulse rounded-xl bg-studio-panel" /> }
);
const DjMixerPanel = dynamic(
  () => import("@/components/DjMixerPanel").then((m) => m.DjMixerPanel),
  { ssr: false, loading: () => <div className="h-64 animate-pulse rounded-xl bg-studio-panel" /> }
);
const FlChannelRack = dynamic(
  () => import("@/components/FlChannelRack").then((m) => m.FlChannelRack),
  { ssr: false, loading: () => <div className="h-64 animate-pulse rounded-xl bg-studio-panel" /> }
);
const MultiTrackEditor = dynamic(
  () => import("@/components/MultiTrackEditor").then((m) => m.MultiTrackEditor),
  { ssr: false, loading: () => <div className="h-64 animate-pulse rounded-xl bg-studio-panel" /> }
);
const PlaylistArrangementView = dynamic(
  () => import("@/components/PlaylistArrangementView").then((m) => m.PlaylistArrangementView),
  { ssr: false, loading: () => <div className="h-96 animate-pulse rounded-xl bg-studio-panel" /> }
);
const WaveformView = dynamic(
  () => import("@/components/WaveformView").then((m) => m.WaveformView),
  { ssr: false, loading: () => <div className="h-28 animate-pulse rounded-lg bg-studio-panel" /> }
);
import { api, getToken } from "@/lib/api";
import { useStudioStore } from "@/store/studioStore";

const STUDIO_TABS = [
  { id: "import", label: "Import Nhạc", icon: Upload },
  { id: "analysis", label: "Phân Tích AI", icon: Activity },
  { id: "stems", label: "Tách Stem", icon: Layers },
  { id: "library", label: "Thư Viện Beat", icon: Library },
  { id: "generator", label: "Tạo Nhạc AI", icon: Music2 },
  { id: "remix", label: "AI Remix Producer", icon: Sparkles },
  { id: "playlist", label: "Playlist & AI Bass", icon: Layers },
  { id: "editor", label: "Multi-track Editor", icon: AudioWaveform },
  { id: "mixer", label: "DJ Mixer 2 Deck", icon: Disc3 },
  { id: "mastering", label: "Mixing & Mastering", icon: Sliders },
  { id: "export", label: "Export Center", icon: Download },
];

export default function StudioWorkspacePage() {
  const { id: projectId } = useParams<{ id: string }>();
  const router = useRouter();
  const qc = useQueryClient();
  const { activeTab, setActiveTab, selectedTrackId, setSelectedTrackId, selectedRemixId, setSelectedRemixId, setEditorTracks } =
    useStudioStore();

  const [showVersions, setShowVersions] = useState(false);
  const [busyMsg, setBusyMsg] = useState("");
  const [errMsg, setErrMsg] = useState("");

  // Form states
  const [importMode, setImportMode] = useState<"file" | "url" | "search">("file");
  const [uploadTitle, setUploadTitle] = useState("");
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [importUrl, setImportUrl] = useState("");
  const [songQuery, setSongQuery] = useState("");
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [genType, setGenType] = useState("full_beat");
  const [genGenre, setGenGenre] = useState("vinahouse");
  const [genBpm, setGenBpm] = useState(140);
  const [genKey, setGenKey] = useState("Am");
  const [genSeed, setGenSeed] = useState<string>("");
  const [genSwing, setGenSwing] = useState(0);
  const [genVelocity, setGenVelocity] = useState(105);
  const [genQuantize, setGenQuantize] = useState<"1/4" | "1/8" | "1/16">("1/16");
  const [genTimeSig, setGenTimeSig] = useState<"4/4" | "3/4" | "6/8">("4/4");
  const [remixName, setRemixName] = useState("Vinahouse Club Remix");
  const [remixGenre, setRemixGenre] = useState("vinahouse");
  const [remixBpm, setRemixBpm] = useState(140);
  const [remixDur, setRemixDur] = useState(24);
  const [vocalMode, setVocalMode] = useState("keep_vocal");
  const [melodyMode, setMelodyMode] = useState("ai_lead");
  const [masterPreset, setMasterPreset] = useState("club_loud");
  const [masterResult, setMasterResult] = useState<any>(null);
  const [exportFormat, setExportFormat] = useState("mp3");
  const [exportQuality, setExportQuality] = useState("320kbps");
  const [exportChannels, setExportChannels] = useState<"stereo" | "mono">("stereo");
  const [exportBypass, setExportBypass] = useState(false);
  const [libGenre, setLibGenre] = useState("");
  const [libQuery, setLibQuery] = useState("");
  const [libFavOnly, setLibFavOnly] = useState(false);
  const [refProfileName, setRefProfileName] = useState("");
  const [selectedRefProfileId, setSelectedRefProfileId] = useState("");
  const [editBpm, setEditBpm] = useState("");
  const [editKey, setEditKey] = useState("");
  const [editOffset, setEditOffset] = useState("");
  const [stemModel, setStemModel] = useState<"htdemucs" | "htdemucs_6s">("htdemucs");
  const [stemShift, setStemShift] = useState<Record<string, { semitones: number; tempo: number }>>({});
  const [transformedStemUrls, setTransformedStemUrls] = useState<Record<string, string>>({});
  const [autoSongQuery, setAutoSongQuery] = useState("");
  const [autoSongResult, setAutoSongResult] = useState<any | null>(null);
  const [extSuggestions, setExtSuggestions] = useState<any[]>([]);
  const [extSugLoading, setExtSugLoading] = useState(false);
  const [extSugMsg, setExtSugMsg] = useState("");

  useEffect(() => {
    if (!getToken()) router.push("/login");
  }, [router]);

  const { data: project, refetch: refetchProject } = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => api.getProject(projectId),
    enabled: !!projectId && !!getToken(),
  });

  const { data: tracksData, refetch: refetchTracks } = useQuery({
    queryKey: ["tracks", projectId],
    queryFn: () => api.listTracks(projectId),
    enabled: !!projectId && !!getToken(),
  });

  const tracks = tracksData?.items || [];
  const activeTrackId = selectedTrackId || tracks[0]?.id || null;

  const { data: analysisData, refetch: refetchAnalysis } = useQuery({
    queryKey: ["analysis", activeTrackId],
    queryFn: () => api.getAnalysis(activeTrackId!),
    enabled: !!activeTrackId,
  });

  const { data: recoData, refetch: refetchReco } = useQuery({
    queryKey: ["recommendations", activeTrackId],
    queryFn: () => api.getRecommendations(activeTrackId!),
    enabled: !!activeTrackId && !!analysisData?.analysis,
  });

  const { data: stemsData, refetch: refetchStems } = useQuery({
    queryKey: ["stems", activeTrackId],
    queryFn: () => api.listStems(activeTrackId!),
    enabled: !!activeTrackId,
  });

  const { data: libraryData, refetch: refetchLibrary } = useQuery({
    queryKey: ["library", libGenre, libQuery, libFavOnly],
    queryFn: () => {
      const params: Record<string, string> = {};
      if (libGenre) params.genre = libGenre;
      if (libQuery.trim()) params.q = libQuery.trim();
      if (libFavOnly) params.favorites_only = "true";
      return api.listLibrary(params);
    },
    enabled: !!getToken(),
  });

  const { data: generatedData, refetch: refetchGenerated } = useQuery({
    queryKey: ["generated", projectId],
    queryFn: () => api.listGenerated(projectId),
    enabled: !!projectId && !!getToken(),
  });

  const { data: remixesData, refetch: refetchRemixes } = useQuery({
    queryKey: ["remixes", projectId],
    queryFn: () => api.listRemixes(projectId),
    enabled: !!projectId && !!getToken(),
  });

  const { data: refProfilesData, refetch: refetchRefProfiles } = useQuery({
    queryKey: ["reference-profiles"],
    queryFn: () => api.listReferenceProfiles(),
    enabled: !!getToken(),
  });

  const { data: exportsData, refetch: refetchExports } = useQuery({
    queryKey: ["exports", projectId],
    queryFn: () => api.listExports(projectId),
    enabled: !!projectId && !!getToken(),
  });

  const { data: versionsData, refetch: refetchVersions } = useQuery({
    queryKey: ["versions", projectId],
    queryFn: () => api.listVersions(projectId),
    enabled: !!projectId && showVersions,
  });

  const remixes = remixesData?.items || [];
  const activeRemixId = selectedRemixId || remixes[0]?.id || null;
  const activeRemix = remixes.find((r: any) => r.id === activeRemixId);

  useEffect(() => {
    if (activeRemix?.tracks && activeRemix.tracks.length > 0) {
      setEditorTracks(
        activeRemix.tracks.map((t: any) => ({
          id: t.id,
          name: t.name,
          role: t.role,
          volume: t.volume,
          pan: t.pan,
          muted: t.muted,
          solo: t.solo,
          fadeIn: 0,
          fadeOut: 0,
          clips: t.clips || [],
        })),
        false
      );
    }
  }, [activeRemixId, setEditorTracks]);

  const runAction = async (label: string, fn: () => Promise<void>) => {
    setErrMsg("");
    setBusyMsg(label);
    try {
      await fn();
    } catch (e: any) {
      setErrMsg(e.message || "Có lỗi xảy ra.");
    } finally {
      setBusyMsg("");
    }
  };

  const mixerSources = [
    ...tracks.map((t: any) => ({
      id: t.id,
      label: `[Gốc] ${t.title}`,
      url: t.stream_url,
      bpm: project?.target_bpm,
      musicalKey: project?.target_key,
      genre: t.format,
      durationSeconds: t.duration_seconds,
      peaks: t.waveform_peaks || [],
    })),
    ...remixes
      .filter((r: any) => r.stream_url)
      .map((r: any) => ({
        id: r.id,
        label: `[Remix] ${r.name}`,
        url: r.stream_url,
        bpm: r.bpm,
        musicalKey: r.musical_key,
        genre: r.genre,
        durationSeconds: r.output_duration_seconds,
        peaks: r.waveform_peaks || [],
      })),
  ];

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-studio-bg text-slate-100">
      {/* TOP BAR */}
      <header className="flex h-14 shrink-0 items-center justify-between border-b border-studio-border bg-studio-panel px-4">
        <div className="flex items-center gap-3">
          <Link href="/" className="rounded-lg border border-studio-border p-1.5 text-slate-300 hover:border-studio-cyan">
            <ArrowLeft className="h-4 w-4" />
          </Link>
          <div>
            <div className="text-sm font-bold text-white">{project?.name || "Đang tải Studio..."}</div>
            <div className="flex items-center gap-2 font-mono text-[11px] text-slate-400">
              <span className="uppercase text-studio-violet">{project?.genre}</span>
              <span>•</span>
              <span className="text-studio-cyan">{project?.target_bpm} BPM</span>
              <span>•</span>
              <span>Key {project?.target_key}</span>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {busyMsg && <span className="rounded bg-studio-cyan/15 px-2.5 py-1 text-xs text-studio-cyan">{busyMsg}</span>}
          {errMsg && <span className="rounded bg-rose-500/15 px-2.5 py-1 text-xs text-rose-300">{errMsg}</span>}
          <button
            onClick={() =>
              runAction("Đang lưu Snapshot...", async () => {
                await api.createSnapshot(projectId, `Snapshot ${new Date().toLocaleTimeString("vi-VN")}`);
                refetchVersions();
              })
            }
            className="flex items-center gap-1.5 rounded-lg border border-studio-border px-3 py-1.5 text-xs text-slate-200 hover:border-studio-cyan"
          >
            <Save className="h-3.5 w-3.5" /> Lưu Phiên Bản
          </button>
          <button
            onClick={() => setShowVersions(true)}
            className="flex items-center gap-1.5 rounded-lg border border-studio-border px-3 py-1.5 text-xs text-slate-200 hover:border-studio-violet"
          >
            <History className="h-3.5 w-3.5" /> Lịch Sử / Rollback
          </button>
          <button
            onClick={() => setActiveTab("export")}
            className="flex items-center gap-1.5 rounded-lg bg-studio-cyan px-3.5 py-1.5 text-xs font-semibold text-slate-950"
          >
            <Download className="h-3.5 w-3.5" /> Export Audio
          </button>
        </div>
      </header>

      {/* MAIN WORKSPACE */}
      <div className="flex flex-1 overflow-hidden">
        {/* LEFT SIDEBAR */}
        <aside className="w-52 shrink-0 overflow-y-auto border-r border-studio-border bg-studio-panel p-2.5 space-y-1">
          {STUDIO_TABS.map((t) => {
            const Icon = t.icon;
            const active = activeTab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id)}
                className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-xs font-medium transition ${
                  active
                    ? "bg-studio-cyan/15 text-studio-cyan border border-studio-cyan/30"
                    : "text-slate-300 hover:bg-studio-elevated hover:text-white"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                {t.label}
              </button>
            );
          })}
        </aside>

        {/* CENTER STAGE */}
        <section className="flex-1 overflow-y-auto p-5 space-y-5">
          {/* GUIDED USER WORKFLOW BAR */}
          <nav aria-label="Quy trình sản xuất nhạc" className="flex flex-wrap items-center gap-1.5 rounded-xl border border-studio-border bg-studio-panel/80 px-3 py-2 text-[11px]">
            {[
              { id: "import", label: "1. Upload", done: tracks.length > 0 },
              { id: "analysis", label: "2. Analyze", done: !!analysisData?.analysis?.bpm },
              { id: "stems", label: "3. Stems", done: (stemsData?.items || []).length > 0 },
              { id: "editor", label: "4. Editor", done: false },
              { id: "mixer", label: "5. DJ Mixer", done: false },
              { id: "remix", label: "6. Remix", done: (remixesData?.items || []).length > 0 },
              { id: "mastering", label: "7. Mastering", done: !!masterResult },
              { id: "export", label: "8. Export", done: (exportsData?.items || []).length > 0 },
            ].map((step) => {
              const isCurrent = activeTab === step.id;
              return (
                <button
                  key={step.id}
                  type="button"
                  onClick={() => setActiveTab(step.id)}
                  className={`rounded-md px-2.5 py-1 font-medium transition focus:outline-none focus:ring-2 focus:ring-studio-cyan ${
                    isCurrent
                      ? "bg-studio-cyan text-slate-950 font-semibold"
                      : step.done
                      ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                      : "text-slate-400 hover:bg-studio-elevated hover:text-white"
                  }`}
                >
                  {step.done && !isCurrent ? "✓ " : ""}
                  {step.label}
                </button>
              );
            })}
          </nav>

          {activeTab === "import" && (
            <div className="space-y-5">
              <div className="rounded-xl border border-studio-border bg-studio-panel p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h2 className="text-base font-bold text-white">Import Nhạc Gốc</h2>
                  <div className="flex rounded-lg border border-studio-border bg-[#0b0f18] p-1 text-xs">
                    <button
                      onClick={() => setImportMode("file")}
                      className={`rounded-md px-3 py-1.5 font-medium transition ${importMode === "file" ? "bg-studio-cyan text-slate-950" : "text-slate-300 hover:text-white"}`}
                    >
                      Tải File (MP3/WAV/FLAC)
                    </button>
                    <button
                      onClick={() => setImportMode("url")}
                      className={`rounded-md px-3 py-1.5 font-medium transition ${importMode === "url" ? "bg-studio-cyan text-slate-950" : "text-slate-300 hover:text-white"}`}
                    >
                      Nhập Link Bài Hát
                    </button>
                    <button
                      onClick={() => setImportMode("search")}
                      className={`rounded-md px-3 py-1.5 font-medium transition ${importMode === "search" ? "bg-studio-cyan text-slate-950" : "text-slate-300 hover:text-white"}`}
                    >
                      Tìm Theo Tên Bài Hát
                    </button>
                  </div>
                </div>

                {importMode === "file" && (
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                    <input
                      value={uploadTitle}
                      onChange={(e) => setUploadTitle(e.target.value)}
                      placeholder="Tên bài hát (tùy chọn)"
                      className="rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white"
                    />
                    <input
                      type="file"
                      accept=".mp3,.wav,.flac"
                      onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                      className="rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-1.5 text-xs text-slate-300"
                    />
                    <button
                      disabled={!uploadFile}
                      onClick={() =>
                        runAction("Đang upload & trích xuất metadata...", async () => {
                          if (!uploadFile) return;
                          const t = await api.uploadTrack(projectId, uploadTitle, uploadFile);
                          setSelectedTrackId(t.id);
                          setUploadTitle("");
                          setUploadFile(null);
                          await refetchTracks();
                        })
                      }
                      className="rounded-lg bg-studio-cyan px-4 py-2 text-xs font-semibold text-slate-950 disabled:opacity-40"
                    >
                      Tải Lên Cloud Storage
                    </button>
                  </div>
                )}

                {importMode === "url" && (
                  <div className="space-y-2">
                    <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                      <input
                        value={uploadTitle}
                        onChange={(e) => setUploadTitle(e.target.value)}
                        placeholder="Tên bài hát (tùy chọn)"
                        className="rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white"
                      />
                      <input
                        value={importUrl}
                        onChange={(e) => setImportUrl(e.target.value)}
                        placeholder="https://soundcloud.com/... | https://youtube.com/... | https://tiktok.com/... | .mp3"
                        className="rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white"
                      />
                      <button
                        disabled={!importUrl.trim()}
                        onClick={() =>
                          runAction("Đang tải audio từ link & phân tích...", async () => {
                            const t = await api.importTrackByUrl(projectId, importUrl.trim(), uploadTitle);
                            setSelectedTrackId(t.id);
                            setImportUrl("");
                            setUploadTitle("");
                            await refetchTracks();
                          })
                        }
                        className="rounded-lg bg-studio-cyan px-4 py-2 text-xs font-semibold text-slate-950 disabled:opacity-40"
                      >
                        Nạp Audio Từ Link
                      </button>
                    </div>
                    <p className="text-[11px] text-slate-400">
                      Hỗ trợ trích xuất audio từ link SoundCloud, TikTok, YouTube và link file trực tiếp (.mp3, .wav, .flac, .m4a, .ogg).
                    </p>
                  </div>
                )}

                {importMode === "search" && (
                  <div className="space-y-3">
                    <div className="flex gap-2">
                      <input
                        value={songQuery}
                        onChange={(e) => setSongQuery(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" && songQuery.trim()) {
                            runAction("Đang tìm bài hát...", async () => {
                              const res = await api.searchTracksByName(songQuery.trim());
                              setSearchResults(res.items || []);
                            });
                          }
                        }}
                        placeholder="Nhập tên bài hát hoặc nghệ sĩ (VD: Alan Walker Faded, Sơn Tùng, Vinahouse...)"
                        className="flex-1 rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white"
                      />
                      <button
                        disabled={!songQuery.trim()}
                        onClick={() =>
                          runAction("Đang tìm bài hát...", async () => {
                            const res = await api.searchTracksByName(songQuery.trim());
                            setSearchResults(res.items || []);
                          })
                        }
                        className="rounded-lg bg-studio-violet px-4 py-2 text-xs font-semibold text-white disabled:opacity-40"
                      >
                        Tìm Bài Hát
                      </button>
                    </div>

                    {searchResults.length > 0 && (
                      <div className="max-h-64 space-y-2 overflow-y-auto pr-1">
                        {searchResults.map((item, idx) => (
                          <div key={idx} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-studio-border bg-[#0b0f18] p-2.5 text-xs">
                            <div className="flex items-center gap-3">
                              {item.artwork_url && (
                                <img src={item.artwork_url} alt={item.title} className="h-10 w-10 rounded object-cover" />
                              )}
                              <div>
                                <div className="font-semibold text-white">{item.title}</div>
                                <div className="text-[11px] text-slate-400">
                                  {item.artist} • {item.source_label}
                                </div>
                              </div>
                            </div>
                            <div className="flex items-center gap-2">
                              <audio controls src={item.preview_url} className="h-8 w-44" />
                              <button
                                onClick={() =>
                                  runAction(`Đang nạp "${item.title}" vào Studio...`, async () => {
                                    const t = await api.importTrackByUrl(
                                      projectId,
                                      item.preview_url,
                                      `${item.title} - ${item.artist}`
                                    );
                                    setSelectedTrackId(t.id);
                                    await refetchTracks();
                                  })
                                }
                                className="rounded bg-studio-cyan px-3 py-1.5 font-semibold text-slate-950"
                              >
                                Nạp Vào Studio
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>

              <div className="space-y-3">
                {tracks.map((t: any) => (
                  <div key={t.id} className="rounded-xl border border-studio-border bg-studio-panel p-4 space-y-3">
                    <div className="flex items-center justify-between">
                      <div>
                        <div className="font-semibold text-white">{t.title}</div>
                        <div className="font-mono text-[11px] text-slate-400">
                          {t.format.toUpperCase()} • {t.duration_seconds}s • {t.sample_rate}Hz • {t.channels}ch • {(t.file_size_bytes / 1024).toFixed(1)} KB
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => {
                            setSelectedTrackId(t.id);
                            setActiveTab("analysis");
                          }}
                          className="rounded bg-studio-violet/20 px-3 py-1.5 text-xs text-studio-violet"
                        >
                          Phân Tích AI
                        </button>
                        <button
                          onClick={() =>
                            runAction("Đang xóa track...", async () => {
                              await api.deleteTrack(t.id);
                              await refetchTracks();
                            })
                          }
                          className="rounded p-1.5 text-slate-400 hover:text-rose-400"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </div>
                    <WaveformView peaks={t.waveform_peaks || []} streamUrl={t.stream_url} title={t.original_filename} />
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeTab === "analysis" && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-studio-border bg-studio-panel p-4">
                <div>
                  <h2 className="text-base font-bold text-white">Phân Tích Nhạc & Cấu Trúc Bài Hát</h2>
                  <p className="text-xs text-slate-400">Librosa MIR: BPM, Key, Beat Grid, Downbeat, Energy Curve, Song Structure.</p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    disabled={!activeTrackId}
                    onClick={() =>
                      runAction("Đang phân tích BPM, Key, Hợp âm & Cấu trúc...", async () => {
                        if (!activeTrackId) return;
                        await api.analyzeTrack(activeTrackId, false);
                        await refetchAnalysis();
                      })
                    }
                    className="rounded-lg bg-studio-cyan px-4 py-2 text-xs font-semibold text-slate-950 disabled:opacity-40"
                  >
                    Chạy Phân Tích AI
                  </button>
                  <button
                    disabled={!activeTrackId}
                    onClick={() =>
                      runAction("Đang phân tích lại toàn bộ...", async () => {
                        if (!activeTrackId) return;
                        await api.analyzeTrack(activeTrackId, true);
                        await refetchAnalysis();
                      })
                    }
                    className="rounded-lg border border-studio-border px-3 py-2 text-xs text-slate-300 hover:border-studio-cyan disabled:opacity-40"
                  >
                    Phân Tích Lại
                  </button>
                </div>
              </div>

              {analysisData?.analysis ? (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <div className="rounded-xl border border-studio-border bg-studio-panel p-3">
                      <div className="flex items-center justify-between text-[11px] text-slate-400">
                        <span>BPM</span>
                        <span className="text-[10px] text-studio-cyan">
                          {analysisData.analysis.is_bpm_manual ? "Thủ công" : `Auto (${Math.round((analysisData.analysis.bpm_confidence || 0) * 100)}%)`}
                        </span>
                      </div>
                      <div className="font-mono text-xl font-bold text-studio-cyan">{analysisData.analysis.bpm}</div>
                    </div>
                    <div className="rounded-xl border border-studio-border bg-studio-panel p-3">
                      <div className="flex items-center justify-between text-[11px] text-slate-400">
                        <span>Key / Scale</span>
                        <span className="text-[10px] text-studio-violet">
                          {analysisData.analysis.is_key_manual ? "Thủ công" : `Auto (${Math.round((analysisData.analysis.key_confidence || 0) * 100)}%)`}
                        </span>
                      </div>
                      <div className="font-mono text-xl font-bold text-studio-violet">{analysisData.analysis.musical_key}</div>
                    </div>
                    <div className="rounded-xl border border-studio-border bg-studio-panel p-3">
                      <div className="text-[11px] text-slate-400">Mood & Energy</div>
                      <div className="text-sm font-semibold text-white">
                        {analysisData.analysis.mood} ({Math.round(analysisData.analysis.energy * 100)}%)
                      </div>
                    </div>
                    <div className="rounded-xl border border-studio-border bg-studio-panel p-3">
                      <div className="text-[11px] text-slate-400">Loudness / Peak</div>
                      <div className="font-mono text-sm font-semibold text-studio-amber">
                        {analysisData.analysis.loudness_lufs} LUFS / {analysisData.analysis.peak_db} dB
                      </div>
                    </div>
                  </div>

                  {/* Manual BPM / Key / Offset Override */}
                  <div className="flex flex-wrap items-center gap-2 rounded-xl border border-studio-border bg-studio-panel p-3 text-xs">
                    <span className="font-semibold text-slate-300">Chỉnh sửa thủ công:</span>
                    <input
                      type="number"
                      placeholder={`BPM (${analysisData.analysis.bpm})`}
                      value={editBpm}
                      onChange={(e) => setEditBpm(e.target.value)}
                      className="w-28 rounded border border-studio-border bg-[#0b0f18] px-2 py-1 font-mono text-white"
                    />
                    <input
                      placeholder={`Key (${analysisData.analysis.musical_key})`}
                      value={editKey}
                      onChange={(e) => setEditKey(e.target.value)}
                      className="w-24 rounded border border-studio-border bg-[#0b0f18] px-2 py-1 font-mono text-white"
                    />
                    <input
                      type="number"
                      step="0.01"
                      placeholder={`Offset (${analysisData.analysis.beat_offset_seconds || 0}s)`}
                      value={editOffset}
                      onChange={(e) => setEditOffset(e.target.value)}
                      className="w-28 rounded border border-studio-border bg-[#0b0f18] px-2 py-1 font-mono text-white"
                    />
                    <button
                      onClick={() =>
                        runAction("Đang lưu chỉnh sửa BPM/Key...", async () => {
                          if (!activeTrackId) return;
                          await api.overrideAnalysis(activeTrackId, {
                            bpm: editBpm ? Number(editBpm) : undefined,
                            musical_key: editKey.trim() || undefined,
                            beat_offset_seconds: editOffset ? Number(editOffset) : undefined,
                          });
                          setEditBpm("");
                          setEditKey("");
                          setEditOffset("");
                          await refetchAnalysis();
                        })
                      }
                      className="rounded bg-studio-violet px-3 py-1 font-semibold text-white"
                    >
                      Lưu Chỉnh Sửa
                    </button>
                  </div>

                  {/* Energy Curve */}
                  {(analysisData.analysis.analysis_meta?.energy_curve || []).length > 0 && (
                    <div className="rounded-xl border border-studio-border bg-studio-panel p-4 space-y-2">
                      <h3 className="text-xs font-bold uppercase text-slate-300">Biểu Đồ Năng Lượng (Energy Curve)</h3>
                      <div className="flex h-12 items-end gap-[2px] rounded bg-[#0b0f18] p-1">
                        {analysisData.analysis.analysis_meta.energy_curve.map((val: number, idx: number) => (
                          <div
                            key={idx}
                            className="flex-1 rounded-t bg-gradient-to-t from-studio-cyan to-studio-violet"
                            style={{ height: `${Math.max(8, Math.round(val * 100))}%` }}
                          />
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="rounded-xl border border-studio-border bg-studio-panel p-4 space-y-2">
                    <div className="flex items-center justify-between">
                      <h3 className="text-xs font-bold uppercase text-slate-300">Cấu Trúc Bài Hát (Timeline Segments)</h3>
                      <span className="text-[10px] text-slate-400">
                        Nguồn: {analysisData.analysis.analysis_meta?.structure_source || "rms_energy_heuristic"}
                      </span>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {analysisData.analysis.segments.map((seg: any) => (
                        <div key={seg.id} className="rounded-lg border border-studio-cyan/30 bg-[#0b0f18] px-3 py-2 text-xs">
                          <div className="font-semibold text-studio-cyan">{seg.label}</div>
                          <div className="font-mono text-[10px] text-slate-400">
                            {seg.start_time}s → {seg.end_time}s
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="rounded-xl border border-studio-border bg-studio-panel p-4 space-y-2">
                    <h3 className="text-xs font-bold uppercase text-slate-300">Chuỗi Hợp Âm (Chords)</h3>
                    <div className="flex flex-wrap gap-1.5">
                      {(analysisData.analysis.chords || []).slice(0, 16).map((c: any, idx: number) => (
                        <span key={idx} className="rounded bg-studio-elevated px-2 py-1 font-mono text-xs text-slate-200">
                          {c.chord} ({c.time}s)
                        </span>
                      ))}
                    </div>
                  </div>

                  <div className="rounded-xl border border-studio-cyan/30 bg-studio-panel p-4 space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h3 className="text-xs font-bold uppercase text-studio-cyan">
                          AI Tự Động Gợi Ý Beat & Bài Phù Hợp Để Mix
                        </h3>
                        <p className="text-[11px] text-slate-400">
                          Tự động chấm điểm theo Key ({analysisData.analysis.musical_key}) & BPM ({analysisData.analysis.bpm}, hỗ trợ half/double-time).
                        </p>
                      </div>
                      <button
                        onClick={() => refetchReco()}
                        className="rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-1.5 text-[11px] font-semibold text-slate-200 hover:border-studio-cyan/60"
                      >
                        Làm mới gợi ý
                      </button>
                    </div>

                    <div className="space-y-2">
                      <div className="text-[11px] font-semibold text-slate-300">Beat thật phù hợp trong Kho (`Full Beat`):</div>
                      {(recoData?.matched_beats || []).length > 0 ? (
                        <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
                          {recoData.matched_beats.map((b: any) => (
                            <div key={b.id} className="rounded-lg border border-studio-border bg-[#0b0f18] p-3 space-y-2 text-xs">
                              <div className="flex items-start justify-between gap-2">
                                <div className="font-semibold text-white">{b.name}</div>
                                <span className="shrink-0 rounded bg-emerald-500/20 px-1.5 py-0.5 font-mono text-[10px] font-bold text-emerald-300">
                                  {b.match_score}% khớp
                                </span>
                              </div>
                              <div className="font-mono text-[10px] text-slate-400">
                                {b.bpm} BPM (lệch {b.bpm_diff}) • Key {b.musical_key} (pitch {b.pitch_shift_semitones >= 0 ? `+${b.pitch_shift_semitones}` : b.pitch_shift_semitones} st)
                              </div>
                              {b.stream_url && <audio controls src={b.stream_url} className="h-7 w-full" />}
                              <button
                                onClick={() =>
                                  runAction(`Đang ghép beat "${b.name}" với bài hiện tại...`, async () => {
                                    await api.createRemix({
                                      project_id: projectId,
                                      source_track_id: activeTrackId,
                                      name: `Auto Mix • ${b.name}`,
                                      genre: b.genre || "vinahouse",
                                      bpm: b.bpm,
                                      musical_key: analysisData.analysis.musical_key,
                                      energy: 0.95,
                                      target_duration_seconds: 60,
                                      vocal_mode: "keep_vocal",
                                      melody_mode: "original",
                                      beat_library_id: b.id,
                                    });
                                    await refetchRemixes();
                                    setActiveTab("remix");
                                  })
                                }
                                className="w-full rounded-lg bg-studio-violet px-3 py-1.5 text-[11px] font-semibold text-white hover:opacity-90"
                              >
                                Ghép Beat Này Vào Remix
                              </button>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <div className="text-[11px] text-slate-400">Chưa có Full Beat nào trong Kho Beat.</div>
                      )}
                    </div>

                    <div className="space-y-2 border-t border-slate-800/80 pt-3">
                      <div className="text-[11px] font-semibold text-slate-300">Bài hát khác phù hợp để mix / mashup:</div>
                      {(recoData?.matched_tracks || []).length > 0 ? (
                        <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
                          {recoData.matched_tracks.map((tr: any) => (
                            <div key={tr.id} className="flex items-center justify-between rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs">
                              <div>
                                <div className="font-semibold text-white">{tr.title}</div>
                                <div className="font-mono text-[10px] text-slate-400">
                                  {tr.bpm} BPM • Key {tr.musical_key} (lệch {tr.bpm_diff} BPM, {tr.key_distance} st)
                                </div>
                              </div>
                              <span className="rounded bg-studio-cyan/20 px-1.5 py-0.5 font-mono text-[10px] font-bold text-studio-cyan">
                                {tr.match_score}%
                              </span>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <div className="text-[11px] text-slate-400">Hãy import & phân tích thêm bài hát khác để AI gợi ý ghép đôi.</div>
                      )}
                    </div>

                    <div className="space-y-2 border-t border-slate-800/80 pt-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="text-[11px] font-semibold text-pink-300">
                          Gợi ý bài hát BÊN NGOÀI để Mix / Mashup (AI Gemini):
                        </div>
                        <button
                          disabled={!activeTrackId || extSugLoading}
                          onClick={async () => {
                            if (!activeTrackId) return;
                            setExtSugLoading(true);
                            setExtSugMsg("");
                            try {
                              const res = await api.getExternalSuggestions(activeTrackId);
                              setExtSuggestions(res.suggestions || []);
                              if (res.message) setExtSugMsg(res.message);
                            } catch (err: any) {
                              setExtSugMsg(err?.message || "Lỗi khi gọi AI gợi ý.");
                            } finally {
                              setExtSugLoading(false);
                            }
                          }}
                          className="rounded-lg bg-studio-violet px-3 py-1 text-[11px] font-semibold text-white disabled:opacity-40"
                        >
                          {extSugLoading ? "Đang hỏi AI..." : "AI Gợi Ý Bài Ngoài"}
                        </button>
                      </div>
                      {extSugMsg && <div className="text-[11px] text-amber-300">{extSugMsg}</div>}
                      {extSuggestions.length > 0 && (
                        <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
                          {extSuggestions.map((sg: any, idx: number) => (
                            <div key={idx} className="rounded-lg border border-pink-500/25 bg-[#0b0f18] p-3 text-xs space-y-1">
                              <div className="flex items-start justify-between gap-2">
                                <div>
                                  <div className="font-semibold text-white">{sg.title}</div>
                                  <div className="text-[10px] text-slate-400">{sg.artist} • {sg.style}</div>
                                </div>
                                <span className="shrink-0 rounded bg-pink-500/20 px-1.5 py-0.5 font-mono text-[10px] text-pink-200">
                                  {sg.bpm} BPM • {sg.musical_key}
                                </span>
                              </div>
                              <p className="text-[11px] text-slate-300">{sg.reason}</p>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              ) : (
                <div className="rounded-xl border border-dashed border-studio-border p-8 text-center text-xs text-slate-400">
                  Hãy upload một bài nhạc ở tab &quot;Import Nhạc&quot; rồi nhấn &quot;Chạy Phân Tích AI&quot;.
                </div>
              )}
            </div>
          )}

          {activeTab === "stems" && (
            <div className="rounded-xl border border-studio-border bg-studio-panel p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-bold text-white">Tách Stem Cloud (Demucs 4-Stem / StemDeck 6-Stem)</h2>
                  <p className="text-xs text-slate-400">Hỗ trợ tách 4 stems (Vocal, Drums, Bass, Other) hoặc 6 stems (+ Guitar, Piano) và chỉnh Pitch/Tempo.</p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={stemModel}
                    onChange={(e) => setStemModel(e.target.value as "htdemucs" | "htdemucs_6s")}
                    className="rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white"
                  >
                    <option value="htdemucs">4 Stems (htdemucs - Nhanh)</option>
                    <option value="htdemucs_6s">6 Stems (htdemucs_6s + Guitar & Piano)</option>
                  </select>
                  <button
                    disabled={!activeTrackId}
                    onClick={() =>
                      runAction(`Đang tách stem (${stemModel}) trên Cloud Worker...`, async () => {
                        if (!activeTrackId) return;
                        await api.separateStems(activeTrackId, stemModel);
                        await refetchStems();
                      })
                    }
                    className="rounded-lg bg-studio-violet px-4 py-2 text-xs font-semibold text-white disabled:opacity-40"
                  >
                    Gửi Tác Vụ Tách Stem
                  </button>
                </div>
              </div>
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-4 text-xs text-amber-200">
                <div className="font-bold">Trạng thái Adapter: {stemsData?.adapter?.status || "not_configured"}</div>
                <p className="mt-1">{stemsData?.adapter?.detail}</p>
              </div>
              {(stemsData?.items || []).length > 0 && (
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  {stemsData.items.map((st: any) => {
                    const curShift = stemShift[st.id] || { semitones: 0, tempo: 1.0 };
                    const activeUrl = transformedStemUrls[st.id] || st.stream_url;
                    return (
                      <div key={st.id} className="rounded-lg border border-studio-border bg-[#0b0f18] p-3 space-y-2 text-xs">
                        <div className="flex items-center justify-between">
                          <span className="font-bold uppercase text-studio-cyan">{st.stem_type}</span>
                          <span className="font-mono text-[10px] text-slate-400">{st.provider}</span>
                        </div>
                        <audio controls src={activeUrl} className="w-full h-8" />
                        <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-slate-800/80">
                          <label className="text-[11px] text-slate-400">
                            Pitch:
                            <input
                              type="number"
                              min={-12}
                              max={12}
                              step={1}
                              value={curShift.semitones}
                              onChange={(e) =>
                                setStemShift((prev) => ({
                                  ...prev,
                                  [st.id]: { ...curShift, semitones: Number(e.target.value) },
                                }))
                              }
                              className="ml-1 w-14 rounded border border-studio-border bg-studio-panel px-1.5 py-0.5 text-white"
                            />
                          </label>
                          <label className="text-[11px] text-slate-400">
                            Tempo:
                            <input
                              type="number"
                              min={0.5}
                              max={2.0}
                              step={0.05}
                              value={curShift.tempo}
                              onChange={(e) =>
                                setStemShift((prev) => ({
                                  ...prev,
                                  [st.id]: { ...curShift, tempo: Number(e.target.value) },
                                }))
                              }
                              className="ml-1 w-16 rounded border border-studio-border bg-studio-panel px-1.5 py-0.5 text-white"
                            />
                          </label>
                          <button
                            onClick={() =>
                              runAction(`Đang đổi Pitch/Tempo cho stem ${st.stem_type}...`, async () => {
                                const res = await api.transformStem(st.id, {
                                  semitones: curShift.semitones,
                                  tempo_rate: curShift.tempo,
                                });
                                setTransformedStemUrls((prev) => ({ ...prev, [st.id]: res.stream_url }));
                              })
                            }
                            className="ml-auto rounded bg-studio-cyan/20 px-2.5 py-1 text-[11px] font-semibold text-studio-cyan hover:bg-studio-cyan/30"
                          >
                            Áp Dụng Pitch/Tempo
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {activeTab === "library" && (
            <div className="rounded-xl border border-studio-border bg-studio-panel p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-base font-bold text-white">Thư Viện Beat & Sound Samples</h2>
                <div className="flex flex-wrap items-center gap-2">
                  <input
                    value={libQuery}
                    onChange={(e) => setLibQuery(e.target.value)}
                    placeholder="Tìm sample (kick, bass, 140...)"
                    className="rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-1.5 text-xs text-white"
                  />
                  <button
                    onClick={() => setLibFavOnly((v) => !v)}
                    className={`rounded-lg border px-3 py-1.5 text-xs ${
                      libFavOnly ? "border-studio-amber bg-studio-amber/15 text-studio-amber" : "border-studio-border text-slate-300"
                    }`}
                  >
                    ★ Yêu thích
                  </button>
                  <select
                    value={libGenre}
                    onChange={(e) => setLibGenre(e.target.value)}
                    className="rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-1.5 text-xs text-white"
                  >
                    <option value="">Tất cả thể loại</option>
                    <option value="vinahouse">Vinahouse</option>
                    <option value="vinahouse_dap">Vinahouse Đập Đập (Club Thump)</option>
                    <option value="haiyang_vinahouse">Haiyang Style Vinahouse (FL Studio Drop 136 BPM)</option>
                    <option value="viet_remix">Việt Remix</option>
                    <option value="edm">EDM</option>
                    <option value="house">House</option>
                    <option value="techno">Techno</option>
                    <option value="trance">Trance</option>
                  </select>
                  <label className="cursor-pointer rounded-lg border border-studio-cyan/50 bg-studio-cyan/10 px-3 py-1.5 text-xs font-semibold text-studio-cyan">
                    + Upload Sample
                    <input
                      type="file"
                      accept=".wav,.mp3,.flac,.ogg"
                      className="hidden"
                      onChange={async (e) => {
                        const file = e.target.files?.[0];
                        if (!file) return;
                        await runAction("Đang tải sample lên thư viện...", async () => {
                          const fd = new FormData();
                          fd.append("file", file);
                          fd.append("name", file.name.replace(/\.[^/.]+$/, ""));
                          fd.append("genre", libGenre || "vinahouse");
                          fd.append("bpm", String(genBpm));
                          fd.append("musical_key", genKey);
                          await api.uploadLibrarySample(fd);
                          await refetchLibrary();
                        });
                      }}
                    />
                  </label>
                </div>
              </div>
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                {(libraryData?.items || []).map((it: any) => (
                  <div key={it.id} className="rounded-lg border border-studio-border bg-[#0b0f18] p-3 text-xs space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-white">{it.name}</span>
                      <div className="flex items-center gap-2">
                        <button
                          onClick={async () => {
                            await api.toggleLibraryFavorite(it.id);
                            await refetchLibrary();
                          }}
                          className={`text-sm ${it.is_favorite ? "text-studio-amber" : "text-slate-500"}`}
                          title="Yêu thích"
                        >
                          ★
                        </button>
                        <span className="rounded bg-studio-cyan/15 px-2 py-0.5 text-[10px] text-studio-cyan">{it.category}</span>
                        <button
                          type="button"
                          aria-label={`Xóa ${it.name}`}
                          onClick={async () => {
                            await runAction("Đang xóa sample...", async () => {
                              await api.deleteLibraryItem(it.id);
                              await refetchLibrary();
                            });
                          }}
                          className="rounded p-1 text-slate-400 hover:bg-rose-500/15 hover:text-rose-300"
                          title="Xóa sample"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                    <div className="flex gap-3 font-mono text-[11px] text-slate-400">
                      <span>{it.bpm} BPM</span>
                      <span>Key {it.musical_key}</span>
                      <span>{it.mood}</span>
                    </div>
                    {it.stream_url && <audio controls src={it.stream_url} className="w-full h-8" />}
                    {it.license && (
                      <div className="text-[10px] text-emerald-400">
                        License: {it.license.name} ({it.license.spdx_id})
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeTab === "generator" && (
            <div className="space-y-4">
              <FlChannelRack />
              <div className="rounded-xl border border-studio-border bg-studio-panel p-5 space-y-4">
                <h2 className="text-base font-bold text-white">AI Music Generator (MIDI + Audio Tổng Hợp Thực Tế)</h2>
                <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
                  <select value={genType} onChange={(e) => setGenType(e.target.value)} className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white">
                    <option value="full_beat">Full Beat</option>
                    <option value="drum_pattern">Drum Pattern</option>
                    <option value="bassline">Bassline</option>
                    <option value="melody">Melody</option>
                    <option value="chord_progression">Chord Progression</option>
                    <option value="arpeggio">Arpeggio</option>
                  </select>
                  <select value={genGenre} onChange={(e) => setGenGenre(e.target.value)} className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white">
                    <option value="vinahouse">Vinahouse</option>
                    <option value="vinahouse_dap">Vinahouse Đập Đập (Club Thump)</option>
                    <option value="haiyang_vinahouse">Haiyang Style Vinahouse (FL Studio Drop 136 BPM)</option>
                    <option value="viet_remix">Việt Remix</option>
                    <option value="edm">EDM</option>
                    <option value="house">House</option>
                    <option value="techno">Techno</option>
                    <option value="trance">Trance</option>
                    <option value="future_bass">Future Bass</option>
                  </select>
                  <input type="number" value={genBpm} onChange={(e) => setGenBpm(Number(e.target.value))} className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 font-mono text-xs text-white" placeholder="BPM" />
                  <input value={genKey} onChange={(e) => setGenKey(e.target.value)} className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 font-mono text-xs text-white" placeholder="Key" />
                </div>
                <div className="grid grid-cols-2 gap-3 md:grid-cols-5 text-xs">
                  <input type="number" value={genSeed} onChange={(e) => setGenSeed(e.target.value)} placeholder="Seed (tùy chọn)" className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 font-mono text-white" />
                  <select value={genTimeSig} onChange={(e) => setGenTimeSig(e.target.value as any)} className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 text-white">
                    <option value="4/4">Nhịp 4/4</option>
                    <option value="3/4">Nhịp 3/4</option>
                    <option value="6/8">Nhịp 6/8</option>
                  </select>
                  <select value={genQuantize} onChange={(e) => setGenQuantize(e.target.value as any)} className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 text-white">
                    <option value="1/16">Quantize 1/16</option>
                    <option value="1/8">Quantize 1/8</option>
                    <option value="1/4">Quantize 1/4</option>
                  </select>
                  <label className="flex items-center gap-2 rounded border border-studio-border bg-[#0b0f18] px-3 py-2 text-slate-300">
                    Swing
                    <input type="number" min={0} max={0.5} step={0.05} value={genSwing} onChange={(e) => setGenSwing(Number(e.target.value))} className="w-16 bg-transparent font-mono text-white" />
                  </label>
                  <label className="flex items-center gap-2 rounded border border-studio-border bg-[#0b0f18] px-3 py-2 text-slate-300">
                    Vel
                    <input type="number" min={20} max={127} value={genVelocity} onChange={(e) => setGenVelocity(Number(e.target.value))} className="w-16 bg-transparent font-mono text-white" />
                  </label>
                </div>
                <button
                  onClick={() =>
                    runAction("Đang tạo MIDI & render WAV...", async () => {
                      await api.generateMusic({
                        project_id: projectId,
                        name: `AI ${genType}`,
                        gen_type: genType,
                        genre: genGenre,
                        bpm: genBpm,
                        musical_key: genKey,
                        bars: 4,
                        render_audio: true,
                        seed: genSeed.trim() ? Number(genSeed) : null,
                        swing: genSwing,
                        velocity: genVelocity,
                        quantize: genQuantize,
                        time_signature: genTimeSig,
                        include_percussion: true,
                      });
                      await refetchGenerated();
                    })
                  }
                  className="flex items-center gap-2 rounded-lg bg-studio-cyan px-4 py-2 text-xs font-semibold text-slate-950"
                >
                  <Wand2 className="h-4 w-4" /> Tạo Pattern & Audio
                </button>
              </div>

              <div className="space-y-3">
                {(generatedData?.items || []).map((g: any) => (
                  <div key={g.id} className="rounded-xl border border-studio-border bg-studio-panel p-4 space-y-2">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-white">{g.name}</span>
                      <div className="flex items-center gap-3 font-mono text-slate-400">
                        <span>{g.asset_type} • {g.bpm} BPM • {g.midi_data?.time_signature || "4/4"}</span>
                        {g.midi_url && (
                          <a href={g.midi_url} target="_blank" rel="noreferrer" className="text-studio-cyan hover:underline">
                            Tải .MID
                          </a>
                        )}
                      </div>
                    </div>
                    <audio controls src={g.stream_url} className="w-full h-9" />
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeTab === "remix" && (
            <div className="space-y-4">
              {/* 1-CLICK BY SONG NAME: SEARCH -> ANALYZE BPM/KEY -> DEMUCS VOCAL -> AUTO PICK BEST BEAT -> RENDER */}
              <div className="rounded-xl border border-pink-500/40 bg-studio-panel p-4 space-y-3">
                <div className="flex items-center gap-2 text-sm font-bold text-pink-300">
                  <Sparkles className="h-4 w-4" /> AI Tự Làm Remix Từ Tên Bài Hát (A → Z)
                </div>
                <p className="text-xs text-slate-400">
                  Chỉ cần nhập tên bài hát → AI tự tìm bản gốc, phân tích BPM/Key, tách vocal sạch (Modal Demucs), chọn Beat/Bass khớp nhất trong Kho Beat và ghép hoàn chỉnh.
                </p>
                <div className="flex flex-wrap gap-2">
                  <input
                    value={autoSongQuery}
                    onChange={(e) => setAutoSongQuery(e.target.value)}
                    placeholder="Nhập tên bài hát (VD: Kém duyên, Làm người yêu anh nhé baby...)"
                    className="min-w-[260px] flex-1 rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white"
                  />
                  <button
                    disabled={!autoSongQuery.trim()}
                    onClick={() =>
                      runAction(`AI đang tự tìm, phân tích BPM/Key, tách vocal & chọn beat cho "${autoSongQuery.trim()}"...`, async () => {
                        const res = await api.autoRemixBySongName({
                          project_id: projectId,
                          song_name: autoSongQuery.trim(),
                          target_duration_seconds: 60,
                        });
                        setAutoSongResult(res);
                        setSelectedRemixId(res.id);
                        await refetchTracks();
                        await refetchRemixes();
                      })
                    }
                    className="rounded-lg bg-studio-cyan px-4 py-2 text-xs font-semibold text-white disabled:opacity-40"
                  >
                    AI Tự Phân Tích &amp; Remix
                  </button>
                </div>
                {autoSongResult && (
                  <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-100 space-y-1">
                    <div>
                      <strong>Bài gốc:</strong> {autoSongResult.source_track_title} ({autoSongResult.source_bpm} BPM • Key {autoSongResult.source_key})
                    </div>
                    <div>
                      <strong>Beat đã chọn:</strong> {autoSongResult.matched_beat_name} ({autoSongResult.match_score}% khớp) • Vocal: {autoSongResult.vocal_source_used}
                    </div>
                    {autoSongResult.stream_url && <audio controls src={autoSongResult.stream_url} className="mt-2 h-8 w-full" />}
                  </div>
                )}
              </div>

              {/* 1-CLICK AI AUTO REMIX + REFERENCE STYLE LEARNING */}
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <div className="rounded-xl border border-studio-cyan/40 bg-studio-panel p-4 space-y-3">
                  <div className="flex items-center gap-2 text-sm font-bold text-studio-cyan">
                    <Sparkles className="h-4 w-4" /> AI Tự Phối Remix (Chỉ Cần 1 Bài Hát)
                  </div>
                  <p className="text-xs text-slate-400">
                    AI tự động phân tích BPM, Key, Energy của bài hát đang chọn và tự phối thành bản DJ Remix hoàn chỉnh.
                  </p>
                  <button
                    disabled={!activeTrackId}
                    onClick={() =>
                      runAction("AI đang tự phân tích & phối Remix từ 1 bài hát...", async () => {
                        if (!activeTrackId) return;
                        const rv = await api.autoRemix(projectId, activeTrackId);
                        setSelectedRemixId(rv.id);
                        await refetchRemixes();
                      })
                    }
                    className="w-full rounded-lg bg-gradient-to-r from-studio-cyan to-studio-violet px-4 py-2 text-xs font-semibold text-white disabled:opacity-40"
                  >
                    1-Click AI Auto-Remix Bài Đang Chọn
                  </button>
                  <button
                    onClick={() =>
                      runAction("AI đang tự sáng tác hợp âm & phối Remix (LMMS + MuseScore)...", async () => {
                        const rv = await api.aiComposeRemix({
                          project_id: projectId,
                          source_track_id: activeTrackId || null,
                          genre: remixGenre,
                          bpm: remixBpm,
                          musical_key: project?.target_key || "Am",
                          target_duration_seconds: remixDur,
                        });
                        setSelectedRemixId(rv.id);
                        await refetchRemixes();
                      })
                    }
                    className="w-full rounded-lg border border-studio-cyan/50 bg-studio-cyan/10 px-4 py-2 text-xs font-semibold text-studio-cyan hover:bg-studio-cyan/20"
                  >
                    AI Tự Sáng Tác & Phối Remix (LMMS + MuseScore)
                  </button>
                </div>

                <div className="rounded-xl border border-studio-violet/40 bg-studio-panel p-4 space-y-3">
                  <div className="flex items-center gap-2 text-sm font-bold text-studio-violet">
                    <Wand2 className="h-4 w-4" /> Học Style Từ Bản Remix Mẫu → Phối Bài Mới
                  </div>
                  <p className="text-[11px] text-slate-400">
                    B1: Chọn bài mẫu ở danh sách track → bấm <strong>Học Từ Bài Đang Chọn</strong>. B2: Chọn bài mới muốn biến tấu → bấm <strong>Phối Bài Mới Theo Style Này</strong>.
                  </p>
                  <div className="flex gap-2">
                    <input
                      value={refProfileName}
                      onChange={(e) => setRefProfileName(e.target.value)}
                      placeholder="Tên Style (tự điền nếu để trống)"
                      className="flex-1 rounded border border-studio-border bg-[#0b0f18] px-2.5 py-1.5 text-xs text-white"
                    />
                    <button
                      disabled={!activeTrackId}
                      onClick={() =>
                        runAction("Đang trích xuất DNA từ bản remix mẫu...", async () => {
                          if (!activeTrackId) return;
                          const activeTrack = tracks.find((t: any) => t.id === activeTrackId);
                          const styleName = refProfileName.trim() || `Style ${activeTrack?.title || "Mẫu"}`;
                          const prof = await api.learnReference(projectId, activeTrackId, styleName);
                          setSelectedRefProfileId(prof.id);
                          setRefProfileName("");
                          await refetchRefProfiles();
                        })
                      }
                      className="rounded bg-studio-violet px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-40"
                    >
                      Học Từ Bài Đang Chọn
                    </button>
                  </div>
                  <div className="flex gap-2">
                    <select
                      value={selectedRefProfileId}
                      onChange={(e) => setSelectedRefProfileId(e.target.value)}
                      className="flex-1 rounded border border-studio-border bg-[#0b0f18] px-2.5 py-1.5 text-xs text-white"
                    >
                      <option value="">-- Chọn Style Reference Đã Học --</option>
                      {(refProfilesData?.items || []).map((p: any) => (
                        <option key={p.id} value={p.id}>
                          {p.name} ({p.genre.toUpperCase()} • {p.bpm} BPM • {p.musical_key})
                        </option>
                      ))}
                    </select>
                    <button
                      disabled={!activeTrackId || !selectedRefProfileId}
                      onClick={() =>
                        runAction("Đang phát triển bản phối mới theo Style Reference...", async () => {
                          if (!activeTrackId || !selectedRefProfileId) return;
                          const rv = await api.applyReference(projectId, activeTrackId, selectedRefProfileId);
                          setSelectedRemixId(rv.id);
                          await refetchRemixes();
                        })
                      }
                      className="rounded bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 disabled:opacity-40"
                    >
                      Phối Bài Mới Theo Style Này
                    </button>
                  </div>
                </div>
              </div>

              <div className="rounded-xl border border-studio-border bg-studio-panel p-5 space-y-4">
                <h2 className="text-base font-bold text-white">AI Remix Producer & Arrangement Generator (Tùy Chỉnh)</h2>
                <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                  <input
                    value={remixName}
                    onChange={(e) => setRemixName(e.target.value)}
                    placeholder="Tên phiên bản Remix"
                    className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white"
                  />
                  <select value={remixGenre} onChange={(e) => setRemixGenre(e.target.value)} className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white">
                    <option value="vinahouse">Vinahouse Remix</option>
                    <option value="viet_remix">Việt Remix</option>
                    <option value="edm">EDM Festival Remix</option>
                    <option value="house">House Remix</option>
                    <option value="techno">Techno Remix</option>
                    <option value="trance">Trance Remix</option>
                  </select>
                  <input
                    type="number"
                    value={remixBpm}
                    onChange={(e) => setRemixBpm(Number(e.target.value))}
                    className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 font-mono text-xs text-white"
                  />
                  <select value={vocalMode} onChange={(e) => setVocalMode(e.target.value)} className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white">
                    <option value="keep_vocal">Giữ Vocal Gốc</option>
                    <option value="chop_vocal">Vocal Chop</option>
                    <option value="instrumental">Instrumental (Không Vocal)</option>
                  </select>
                  <select value={melodyMode} onChange={(e) => setMelodyMode(e.target.value)} className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white">
                    <option value="ai_lead">AI Lead Synth</option>
                    <option value="supersaw">Supersaw Drop</option>
                    <option value="pluck">Pluck Melody</option>
                    <option value="original">Giữ Melody Gốc</option>
                  </select>
                  <input
                    type="number"
                    min={8}
                    max={180}
                    value={remixDur}
                    onChange={(e) => setRemixDur(Number(e.target.value))}
                    placeholder="Thời lượng (giây)"
                    className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 font-mono text-xs text-white"
                  />
                </div>
                <button
                  onClick={() =>
                    runAction("Đang tạo Arrangement & render Remix WAV...", async () => {
                      const rv = await api.createRemix({
                        project_id: projectId,
                        source_track_id: activeTrackId,
                        name: remixName,
                        genre: remixGenre,
                        bpm: remixBpm,
                        musical_key: project?.target_key || "Am",
                        energy: 0.9,
                        target_duration_seconds: remixDur,
                        vocal_mode: vocalMode,
                        melody_mode: melodyMode,
                      });
                      setSelectedRemixId(rv.id);
                      await refetchRemixes();
                    })
                  }
                  className="flex items-center gap-2 rounded-lg bg-gradient-to-r from-studio-cyan to-studio-violet px-4 py-2.5 text-xs font-semibold text-white"
                >
                  <Sparkles className="h-4 w-4" /> Tạo & Render Bản Remix
                </button>
              </div>

              <div className="space-y-3">
                {remixes.map((r: any) => (
                  <div key={r.id} className="rounded-xl border border-studio-border bg-studio-panel p-4 space-y-3">
                    <div className="flex items-center justify-between">
                      <div>
                        <div className="font-semibold text-white">{r.name}</div>
                        <div className="font-mono text-[11px] text-slate-400">
                          {r.genre.toUpperCase()} • {r.bpm} BPM • {r.output_duration_seconds}s • {r.vocal_mode}
                          {r.musicxml_url && (
                            <a href={r.musicxml_url} target="_blank" rel="noreferrer" className="ml-2 text-studio-cyan hover:underline">
                              • Tải Score (.musicxml)
                            </a>
                          )}
                        </div>
                      </div>
                      <button
                        onClick={() => {
                          setSelectedRemixId(r.id);
                          setActiveTab("editor");
                        }}
                        className="rounded bg-studio-cyan/15 px-3 py-1.5 text-xs text-studio-cyan"
                      >
                        Mở Multi-track
                      </button>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {(r.sections || []).map((s: any) => (
                        <span key={s.id} className="rounded border border-studio-border bg-[#0b0f18] px-2 py-1 text-[10px] text-slate-300">
                          {s.section_type} ({s.bars} bars)
                        </span>
                      ))}
                    </div>
                    <WaveformView peaks={r.waveform_peaks || []} streamUrl={r.stream_url} title={r.name} accentColor="#8b5cf6" />
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeTab === "playlist" && (
            <PlaylistArrangementView
              projectId={projectId}
              bpm={project?.target_bpm || 140}
              musicalKey={project?.target_key || "Am"}
              libraryItems={libraryData?.items || []}
              generatedItems={generatedData?.items || []}
              onBassGenerated={() => {
                refetchGenerated();
              }}
            />
          )}

          {activeTab === "editor" && (
            <MultiTrackEditor
              projectId={projectId}
              defaultSource={
                activeRemixId
                  ? { sourceType: "remix_version", sourceId: activeRemixId }
                  : activeTrackId
                  ? { sourceType: "source_track", sourceId: activeTrackId }
                  : null
              }
              onSaveState={(tracksState) =>
                runAction("Đang lưu trạng thái Timeline...", async () => {
                  await api.updateProject(projectId, { editor_state: { tracks: tracksState } });
                  await refetchProject();
                })
              }
            />
          )}

          {activeTab === "mixer" && (
            <DjMixerPanel
              projectId={projectId}
              sources={mixerSources}
              onTrackImported={async () => {
                await refetchTracks();
              }}
            />
          )}

          {activeTab === "mastering" && (
            <div className="rounded-xl border border-studio-border bg-studio-panel p-5 space-y-4">
              <h2 className="text-base font-bold text-white">AI Mixing & Mastering (FFmpeg Loudnorm + Limiter)</h2>
              <div className="flex flex-wrap items-center gap-3">
                <select value={masterPreset} onChange={(e) => setMasterPreset(e.target.value)} className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white">
                  <option value="club_loud">Club Loud (-8.5 LUFS)</option>
                  <option value="vinahouse_punch">Vinahouse Punch (-8.0 LUFS)</option>
                  <option value="streaming_balanced">Streaming Balanced (-14.0 LUFS)</option>
                  <option value="warm_analog">Warm Analog (-11.0 LUFS)</option>
                </select>
                <button
                  disabled={!activeRemixId && !activeTrackId}
                  onClick={() =>
                    runAction("Đang đánh giá & Master bằng FFmpeg...", async () => {
                      const res = await api.evaluateMastering({
                        project_id: projectId,
                        remix_version_id: activeRemixId,
                        track_id: activeRemixId ? null : activeTrackId,
                        mode: "auto",
                        preset: masterPreset,
                      });
                      setMasterResult(res);
                    })
                  }
                  className="rounded-lg bg-studio-amber px-4 py-2 text-xs font-semibold text-slate-950 disabled:opacity-40"
                >
                  Chạy Auto Mastering
                </button>
              </div>

              {masterResult && (
                <div className="space-y-3 rounded-lg border border-studio-border bg-[#0b0f18] p-4 text-xs">
                  <div className="grid grid-cols-2 gap-2 font-mono">
                    <div>Pre-LUFS: {masterResult.diagnostics.pre_lufs}</div>
                    <div className="text-emerald-400">Post-LUFS: {masterResult.diagnostics.post_lufs}</div>
                    <div>Pre-Peak: {masterResult.diagnostics.pre_peak_db} dB</div>
                    <div className="text-emerald-400">Post-Peak: {masterResult.diagnostics.post_peak_db} dB</div>
                  </div>
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2 pt-2">
                    <div>
                      <div className="mb-1 text-slate-400">A — Bản Gốc</div>
                      <audio controls src={masterResult.original_url} className="w-full h-9" />
                    </div>
                    <div>
                      <div className="mb-1 text-emerald-400">B — Sau Mastering</div>
                      <audio controls src={masterResult.mastered_url} className="w-full h-9" />
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {activeTab === "export" && (
            <div className="space-y-4">
              <div className="rounded-xl border border-studio-border bg-studio-panel p-5 space-y-4">
                <h2 className="text-base font-bold text-white">Smart Export Center (MP3 320kbps / WAV / FLAC)</h2>
                <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
                  <select
                    value={exportFormat}
                    onChange={(e) => {
                      const fmt = e.target.value;
                      setExportFormat(fmt);
                      setExportQuality(fmt === "mp3" ? "320kbps" : fmt === "flac" ? "lossless" : "24bit");
                    }}
                    className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white"
                  >
                    <option value="mp3">MP3</option>
                    <option value="wav">WAV</option>
                    <option value="flac">FLAC (Lossless)</option>
                  </select>
                  <select value={exportQuality} onChange={(e) => setExportQuality(e.target.value)} className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white">
                    {exportFormat === "mp3" ? (
                      <option value="320kbps">320 kbps</option>
                    ) : exportFormat === "flac" ? (
                      <option value="lossless">Lossless FLAC</option>
                    ) : (
                      <>
                        <option value="16bit">16-bit PCM</option>
                        <option value="24bit">24-bit PCM</option>
                      </>
                    )}
                  </select>
                  <select value={exportChannels} onChange={(e) => setExportChannels(e.target.value as "stereo" | "mono")} className="rounded border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white">
                    <option value="stereo">Stereo</option>
                    <option value="mono">Mono</option>
                  </select>
                  <label className="flex items-center gap-2 rounded border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-slate-300">
                    <input type="checkbox" checked={exportBypass} onChange={(e) => setExportBypass(e.target.checked)} />
                    Bypass Master
                  </label>
                  <button
                    disabled={!activeRemixId && !activeTrackId}
                    onClick={() =>
                      runAction("Đang xuất file audio trên Cloud...", async () => {
                        await api.exportAudio({
                          project_id: projectId,
                          remix_version_id: activeRemixId,
                          source_track_id: activeRemixId ? null : activeTrackId,
                          format: exportFormat,
                          quality: exportQuality,
                          sample_rate: 44100,
                          channels: exportChannels,
                          normalize: !exportBypass,
                          mastering_preset: masterPreset,
                          bypass_mastering: exportBypass,
                        });
                        await refetchExports();
                      })
                    }
                    className="rounded-lg bg-studio-cyan px-4 py-2 text-xs font-semibold text-slate-950 disabled:opacity-40"
                  >
                    Xuất File Audio
                  </button>
                </div>
              </div>

              <div className="space-y-2">
                {(exportsData?.items || []).map((ex: any) => (
                  <div key={ex.id} className="flex items-center justify-between rounded-xl border border-studio-border bg-studio-panel p-4 text-xs">
                    <div>
                      <div className="font-semibold text-white">{ex.filename}</div>
                      <div className="font-mono text-[11px] text-slate-400">
                        {ex.format.toUpperCase()} {ex.quality} • {ex.duration_seconds}s • {(ex.file_size_bytes / 1024).toFixed(1)} KB
                      </div>
                    </div>
                    <a
                      href={ex.download_url}
                      target="_blank"
                      rel="noreferrer"
                      className="flex items-center gap-1.5 rounded bg-emerald-500 px-3 py-1.5 font-semibold text-slate-950"
                    >
                      <Download className="h-3.5 w-3.5" /> Tải Về
                    </a>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>

        {/* RIGHT AI ASSISTANT PANEL */}
        <aside className="w-80 shrink-0 hidden xl:block">
          <AiAssistantPanel
            projectId={projectId}
            onProjectUpdated={() => {
              refetchProject();
              refetchRemixes();
            }}
          />
        </aside>
      </div>

      {/* VERSION HISTORY MODAL */}
      {showVersions && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-lg rounded-2xl border border-studio-border bg-studio-panel p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-white">Lịch Sử Phiên Bản & Rollback</h3>
              <button onClick={() => setShowVersions(false)} className="text-xs text-slate-400">Đóng</button>
            </div>
            <div className="max-h-72 space-y-2 overflow-y-auto">
              {(versionsData?.items || []).map((v: any) => (
                <div key={v.id} className="flex items-center justify-between rounded-lg border border-studio-border bg-[#0b0f18] p-3 text-xs">
                  <div>
                    <div className="font-semibold text-white">v{v.version_number} — {v.label}</div>
                    <div className="text-[11px] text-slate-400">{v.created_at}</div>
                  </div>
                  <button
                    onClick={() =>
                      runAction("Đang khôi phục phiên bản...", async () => {
                        await api.rollbackVersion(projectId, v.id);
                        await refetchProject();
                        setShowVersions(false);
                      })
                    }
                    className="flex items-center gap-1 rounded bg-studio-violet/20 px-2.5 py-1 text-studio-violet"
                  >
                    <RotateCcw className="h-3 w-3" /> Rollback
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
