"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, Copy, FolderOpen, Plus, Trash2 } from "lucide-react";
import { StudioShell } from "@/components/StudioShell";
import { api, getToken } from "@/lib/api";

export default function ProjectsPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const [showArchived, setShowArchived] = useState(false);

  useEffect(() => {
    if (!getToken()) router.push("/login");
  }, [router]);

  const { data } = useQuery({
    queryKey: ["projects", showArchived],
    queryFn: () => api.listProjects(showArchived),
    enabled: typeof window !== "undefined" && !!getToken(),
  });

  const handleQuickCreate = async () => {
    const p = await api.createProject({
      name: `Remix Project ${new Date().toLocaleTimeString("vi-VN")}`,
      genre: "vinahouse",
      target_bpm: 140,
      target_key: "Am",
    });
    router.push(`/studio/${p.id}`);
  };

  return (
    <StudioShell>
      <div className="mx-auto max-w-6xl p-6 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-white">Quản Lý Dự Án</h1>
            <p className="text-sm text-slate-400">Mở Studio, nhân bản, lưu trữ hoặc xóa các dự án phối nhạc.</p>
          </div>
          <div className="flex items-center gap-3">
            <label className="flex items-center gap-2 text-xs text-slate-300">
              <input type="checkbox" checked={showArchived} onChange={(e) => setShowArchived(e.target.checked)} />
              Hiện dự án đã lưu trữ
            </label>
            <button
              onClick={handleQuickCreate}
              className="flex items-center gap-2 rounded-lg bg-studio-cyan px-4 py-2 text-xs font-semibold text-slate-950"
            >
              <Plus className="h-4 w-4" />
              Dự Án Nhanh
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {(data?.items || []).map((p: any) => (
            <div key={p.id} className="flex flex-col justify-between rounded-xl border border-studio-border bg-studio-panel p-4">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <h3 className="font-semibold text-white">{p.name}</h3>
                  <span className="rounded bg-studio-violet/20 px-2 py-0.5 text-[10px] uppercase text-studio-violet">{p.genre}</span>
                </div>
                <div className="mt-2 flex gap-3 font-mono text-xs text-slate-400">
                  <span>{p.target_bpm} BPM</span>
                  <span>Key {p.target_key}</span>
                </div>
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-studio-border pt-3">
                <Link
                  href={`/studio/${p.id}`}
                  className="flex items-center gap-1.5 rounded bg-studio-cyan/15 px-3 py-1.5 text-xs font-medium text-studio-cyan hover:bg-studio-cyan/25"
                >
                  <FolderOpen className="h-3.5 w-3.5" />
                  Mở Studio
                </Link>
                <div className="flex items-center gap-1">
                  <button
                    onClick={async () => {
                      await api.duplicateProject(p.id);
                      qc.invalidateQueries({ queryKey: ["projects"] });
                    }}
                    className="rounded p-1.5 text-slate-400 hover:bg-studio-elevated hover:text-white"
                    title="Nhân bản"
                  >
                    <Copy className="h-3.5 w-3.5" />
                  </button>
                  <button
                    onClick={async () => {
                      await api.updateProject(p.id, { is_archived: !p.is_archived });
                      qc.invalidateQueries({ queryKey: ["projects"] });
                    }}
                    className="rounded p-1.5 text-slate-400 hover:bg-studio-elevated hover:text-amber-300"
                    title="Lưu trữ"
                  >
                    <Archive className="h-3.5 w-3.5" />
                  </button>
                  <button
                    onClick={async () => {
                      await api.deleteProject(p.id);
                      qc.invalidateQueries({ queryKey: ["projects"] });
                    }}
                    className="rounded p-1.5 text-slate-400 hover:bg-rose-500/15 hover:text-rose-300"
                    title="Xóa"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </StudioShell>
  );
}
