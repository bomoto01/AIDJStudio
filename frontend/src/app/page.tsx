"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  CheckCircle2,
  Clock,
  Cloud,
  Cpu,
  FolderPlus,
  HardDrive,
  Music,
  Sliders,
  Sparkles,
} from "lucide-react";
import { StudioShell } from "@/components/StudioShell";
import { api, getToken } from "@/lib/api";

const GENRES = [
  { id: "vinahouse", label: "Vinahouse", bpm: 140 },
  { id: "viet_remix", label: "Việt Remix", bpm: 134 },
  { id: "edm", label: "EDM Festival", bpm: 128 },
  { id: "house", label: "House", bpm: 124 },
  { id: "deep_house", label: "Deep House", bpm: 122 },
  { id: "tech_house", label: "Tech House", bpm: 127 },
  { id: "progressive_house", label: "Progressive House", bpm: 128 },
  { id: "techno", label: "Techno", bpm: 136 },
  { id: "trance", label: "Trance", bpm: 138 },
  { id: "future_bass", label: "Future Bass", bpm: 150 },
];

export default function DashboardPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const [showNew, setShowNew] = useState(false);
  const [name, setName] = useState("");
  const [genre, setGenre] = useState("vinahouse");
  const [bpm, setBpm] = useState(140);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    if (!getToken()) router.push("/login");
  }, [router]);

  const { data, isLoading } = useQuery({
    queryKey: ["overview"],
    queryFn: api.overview,
    enabled: typeof window !== "undefined" && !!getToken(),
  });

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setCreating(true);
    try {
      const p = await api.createProject({ name: name.trim(), genre, target_bpm: bpm, target_key: "Am" });
      await qc.invalidateQueries({ queryKey: ["overview"] });
      router.push(`/studio/${p.id}`);
    } finally {
      setCreating(false);
    }
  };

  const stats = data?.stats || {};
  const capabilities = data?.capabilities || {};
  const usedMb = ((stats.storage_used_bytes || 0) / (1024 * 1024)).toFixed(2);
  const quotaMb = ((stats.storage_quota_bytes || 1) / (1024 * 1024)).toFixed(0);

  return (
    <StudioShell>
      <div className="mx-auto max-w-7xl p-6 space-y-6">
        <header className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-white">Bảng Điều Khiển Studio</h1>
            <p className="text-sm text-slate-400">Quản lý dự án DJ/Remix, tài nguyên Cloud và hàng đợi xử lý âm thanh.</p>
          </div>
          <button
            onClick={() => setShowNew(true)}
            className="flex items-center gap-2 rounded-lg bg-gradient-to-r from-studio-cyan to-studio-violet px-4 py-2.5 text-sm font-semibold text-white shadow-lg shadow-studio-cyan/15 hover:opacity-90"
          >
            <FolderPlus className="h-4 w-4" />
            Tạo Dự Án Mới
          </button>
        </header>

        {/* Stats cards */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-studio-border bg-studio-panel p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Dự Án</span>
              <Music className="h-4 w-4 text-studio-cyan" />
            </div>
            <div className="mt-2 text-2xl font-bold text-white">{isLoading ? "..." : stats.projects_count ?? 0}</div>
          </div>
          <div className="rounded-xl border border-studio-border bg-studio-panel p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Bản Remix Đã Render</span>
              <Sparkles className="h-4 w-4 text-studio-violet" />
            </div>
            <div className="mt-2 text-2xl font-bold text-white">{isLoading ? "..." : stats.remixes_count ?? 0}</div>
          </div>
          <div className="rounded-xl border border-studio-border bg-studio-panel p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>File Đã Export</span>
              <Sliders className="h-4 w-4 text-studio-amber" />
            </div>
            <div className="mt-2 text-2xl font-bold text-white">{isLoading ? "..." : stats.exports_count ?? 0}</div>
          </div>
          <div className="rounded-xl border border-studio-border bg-studio-panel p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Lưu Trữ ({stats.storage_provider || "local"})</span>
              <HardDrive className="h-4 w-4 text-emerald-400" />
            </div>
            <div className="mt-2 text-lg font-bold text-white">
              {usedMb} MB <span className="text-xs font-normal text-slate-400">/ {quotaMb} MB</span>
            </div>
          </div>
        </div>

        {/* Recent Projects & Cloud Status */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="lg:col-span-2 rounded-xl border border-studio-border bg-studio-panel p-5">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-semibold text-white">Dự Án Gần Đây</h2>
              <Link href="/projects" className="text-xs text-studio-cyan hover:underline">
                Xem tất cả
              </Link>
            </div>
            <div className="space-y-3">
              {(data?.recent_projects || []).length === 0 ? (
                <div className="rounded-lg border border-dashed border-studio-border p-8 text-center text-sm text-slate-400">
                  Chưa có dự án nào. Hãy nhấn &quot;Tạo Dự Án Mới&quot; để bắt đầu phối nhạc!
                </div>
              ) : (
                data.recent_projects.map((p: any) => (
                  <Link
                    key={p.id}
                    href={`/studio/${p.id}`}
                    className="flex items-center justify-between rounded-lg border border-studio-border bg-[#0b0f18] p-3.5 transition hover:border-studio-cyan/50"
                  >
                    <div>
                      <div className="font-medium text-white">{p.name}</div>
                      <div className="mt-1 flex items-center gap-3 text-xs text-slate-400">
                        <span className="rounded bg-studio-violet/20 px-2 py-0.5 text-studio-violet uppercase">{p.genre}</span>
                        <span className="font-mono">{p.target_bpm} BPM</span>
                        <span className="font-mono">Key {p.target_key}</span>
                      </div>
                    </div>
                    <ArrowRight className="h-4 w-4 text-slate-400" />
                  </Link>
                ))
              )}
            </div>
          </div>

          <div className="rounded-xl border border-studio-border bg-studio-panel p-5">
            <div className="mb-4 flex items-center gap-2">
              <Cloud className="h-4 w-4 text-studio-cyan" />
              <h2 className="text-base font-semibold text-white">Trạng Thái Cloud & AI</h2>
            </div>
            <div className="space-y-2.5">
              {Object.entries(capabilities).map(([key, cap]: [string, any]) => {
                const ok = cap.status === "IMPLEMENTED";
                return (
                  <div key={key} className="rounded-lg border border-studio-border bg-[#0b0f18] p-2.5">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold uppercase text-slate-200">{key.replace("_", " ")}</span>
                      <span
                        className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-medium ${
                          ok ? "bg-emerald-500/15 text-emerald-300" : "bg-amber-500/15 text-amber-300"
                        }`}
                      >
                        {ok ? <CheckCircle2 className="h-3 w-3" /> : <Clock className="h-3 w-3" />}
                        {cap.status}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] text-slate-400">{cap.detail}</p>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Recent Jobs */}
        <div className="rounded-xl border border-studio-border bg-studio-panel p-5">
          <div className="mb-3 flex items-center gap-2">
            <Cpu className="h-4 w-4 text-studio-cyan" />
            <h2 className="text-base font-semibold text-white">Tác Vụ Xử Lý Gần Đây</h2>
          </div>
          {(data?.recent_jobs || []).length === 0 ? (
            <p className="text-xs text-slate-400">Chưa có tác vụ Cloud/Audio nào được ghi nhận.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-studio-border text-slate-400">
                  <tr>
                    <th className="py-2">Loại Tác Vụ</th>
                    <th className="py-2">Trạng Thái</th>
                    <th className="py-2">Tiến Độ</th>
                    <th className="py-2">Ghi Chú</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-studio-border/60">
                  {data.recent_jobs.map((j: any) => (
                    <tr key={j.id}>
                      <td className="py-2 font-mono text-slate-200">{j.job_type}</td>
                      <td className="py-2">
                        <span className="rounded bg-studio-elevated px-2 py-0.5 text-studio-cyan">{j.status}</span>
                      </td>
                      <td className="py-2 font-mono">{j.progress}%</td>
                      <td className="py-2 text-slate-400">{j.error_message || "Hoàn tất"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* New Project Modal */}
        {showNew && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
            <form onSubmit={handleCreate} className="w-full max-w-md rounded-2xl border border-studio-border bg-studio-panel p-6 space-y-4">
              <h3 className="text-lg font-bold text-white">Khởi Tạo Dự Án Mới</h3>
              <div>
                <label className="mb-1 block text-xs text-slate-300">Tên Dự Án</label>
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="VD: Vinahouse Nonstop 2026"
                  required
                  className="w-full rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-2 text-sm text-white outline-none focus:border-studio-cyan"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs text-slate-300">Thể Loại</label>
                  <select
                    value={genre}
                    onChange={(e) => {
                      setGenre(e.target.value);
                      const found = GENRES.find((g) => g.id === e.target.value);
                      if (found) setBpm(found.bpm);
                    }}
                    className="w-full rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-2 text-sm text-white"
                  >
                    {GENRES.map((g) => (
                      <option key={g.id} value={g.id}>
                        {g.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs text-slate-300">BPM Mục Tiêu</label>
                  <input
                    type="number"
                    min={60}
                    max={200}
                    value={bpm}
                    onChange={(e) => setBpm(Number(e.target.value))}
                    className="w-full rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-2 text-sm text-white font-mono"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowNew(false)} className="rounded-lg border border-studio-border px-4 py-2 text-xs text-slate-300">
                  Hủy
                </button>
                <button type="submit" disabled={creating} className="rounded-lg bg-studio-cyan px-4 py-2 text-xs font-semibold text-slate-950">
                  {creating ? "Đang tạo..." : "Mở Studio"}
                </button>
              </div>
            </form>
          </div>
        )}
      </div>
    </StudioShell>
  );
}
