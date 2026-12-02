"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, Copy, Edit3, FolderOpen, HardDrive, Plus, Search, Trash2 } from "lucide-react";
import { StudioShell } from "@/components/StudioShell";
import { ConfirmDialog, EmptyState, StatusBadge, useToast } from "@/components/ui/StudioPrimitives";
import { api, getToken } from "@/lib/api";

function formatBytes(bytes: number) {
  if (!bytes || bytes <= 0) return "0 MB";
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function ProjectsPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const { pushToast } = useToast();
  const [showArchived, setShowArchived] = useState(false);
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState<"recent" | "name" | "bpm">("recent");
  const [deleteTarget, setDeleteTarget] = useState<any | null>(null);
  const [renameTarget, setRenameTarget] = useState<any | null>(null);
  const [renameValue, setRenameValue] = useState("");

  useEffect(() => {
    if (!getToken()) router.push("/login");
  }, [router]);

  const { data, isLoading } = useQuery({
    queryKey: ["projects", showArchived],
    queryFn: () => api.listProjects(showArchived),
    enabled: typeof window !== "undefined" && !!getToken(),
  });

  const filteredProjects = useMemo(() => {
    const raw = data?.items || [];
    const term = search.trim().toLowerCase();
    const matched = term
      ? raw.filter(
          (p: any) =>
            (p.name || "").toLowerCase().includes(term) ||
            (p.genre || "").toLowerCase().includes(term) ||
            (p.target_key || "").toLowerCase().includes(term)
        )
      : raw;

    return [...matched].sort((a: any, b: any) => {
      if (sortBy === "name") return (a.name || "").localeCompare(b.name || "");
      if (sortBy === "bpm") return (b.target_bpm || 0) - (a.target_bpm || 0);
      return new Date(b.updated_at || b.created_at || 0).getTime() - new Date(a.updated_at || a.created_at || 0).getTime();
    });
  }, [data, search, sortBy]);

  const handleQuickCreate = async () => {
    try {
      const p = await api.createProject({
        name: `Remix Project ${new Date().toLocaleTimeString("vi-VN")}`,
        genre: "vinahouse",
        target_bpm: 140,
        target_key: "Am",
      });
      pushToast("Đã tạo dự án mới.", "success");
      router.push(`/studio/${p.id}`);
    } catch (err: any) {
      pushToast(err.message || "Không thể tạo dự án.", "error");
    }
  };

  const handleRenameSubmit = async () => {
    if (!renameTarget || !renameValue.trim()) return;
    try {
      await api.updateProject(renameTarget.id, { name: renameValue.trim() });
      qc.invalidateQueries({ queryKey: ["projects"] });
      pushToast("Đã đổi tên dự án.", "success");
      setRenameTarget(null);
    } catch (err: any) {
      pushToast(err.message || "Không thể đổi tên.", "error");
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await api.deleteProject(deleteTarget.id);
      qc.invalidateQueries({ queryKey: ["projects"] });
      pushToast(`Đã xóa dự án "${deleteTarget.name}".`, "success");
    } catch (err: any) {
      pushToast(err.message || "Không thể xóa dự án.", "error");
    } finally {
      setDeleteTarget(null);
    }
  };

  return (
    <StudioShell>
      <div className="mx-auto max-w-6xl p-4 sm:p-6 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-white">Quản Lý Dự Án</h1>
            <p className="text-sm text-slate-400">Tìm kiếm, sắp xếp, đổi tên, nhân bản, lưu trữ hoặc xóa an toàn các dự án.</p>
          </div>
          <button
            type="button"
            onClick={handleQuickCreate}
            className="flex items-center gap-2 rounded-lg bg-studio-cyan px-4 py-2 text-xs font-semibold text-slate-950 hover:opacity-90 focus:outline-none focus:ring-2 focus:ring-studio-cyan"
          >
            <Plus className="h-4 w-4" />
            Dự Án Nhanh
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-3 rounded-xl border border-studio-border bg-studio-panel/70 p-3">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
            <input
              type="search"
              aria-label="Tìm kiếm dự án"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Tìm theo tên, thể loại, tone..."
              className="w-full rounded-lg border border-studio-border bg-[#0b0f18] py-2 pl-9 pr-3 text-xs text-white focus:border-studio-cyan focus:outline-none"
            />
          </div>
          <select
            aria-label="Sắp xếp dự án"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as any)}
            className="rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white focus:border-studio-cyan focus:outline-none"
          >
            <option value="recent">Sắp xếp: Mới sửa gần đây</option>
            <option value="name">Sắp xếp: Tên A-Z</option>
            <option value="bpm">Sắp xếp: BPM cao nhất</option>
          </select>
          <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
            <input type="checkbox" checked={showArchived} onChange={(e) => setShowArchived(e.target.checked)} />
            Hiện dự án lưu trữ
          </label>
        </div>

        {isLoading ? (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((n) => (
              <div key={n} className="h-40 animate-pulse rounded-xl border border-studio-border bg-studio-panel/60" />
            ))}
          </div>
        ) : filteredProjects.length === 0 ? (
          <EmptyState
            title="Chưa có dự án phù hợp"
            description="Tạo dự án mới để bắt đầu tải nhạc lên, phân tích BPM/Key và phối Remix với AI."
            action={
              <button
                type="button"
                onClick={handleQuickCreate}
                className="rounded-lg bg-studio-cyan px-4 py-2 text-xs font-semibold text-slate-950"
              >
                + Tạo Dự Án Đầu Tiên
              </button>
            }
          />
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {filteredProjects.map((p: any) => (
              <div key={p.id} className="flex flex-col justify-between rounded-xl border border-studio-border bg-studio-panel p-4 transition hover:border-studio-violet/60">
                <div className="space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="font-semibold text-white line-clamp-1">{p.name}</h3>
                    <StatusBadge status={p.is_archived ? "archived" : p.status || "ready"} />
                  </div>
                  <div className="flex flex-wrap gap-3 font-mono text-xs text-slate-400">
                    <span className="uppercase text-studio-violet">{p.genre}</span>
                    <span>{p.target_bpm} BPM</span>
                    <span>Key {p.target_key}</span>
                  </div>
                  <div className="flex items-center justify-between text-[11px] text-slate-500 pt-1">
                    <span className="flex items-center gap-1">
                      <HardDrive className="h-3 w-3" /> {formatBytes(p.storage_bytes || 0)}
                    </span>
                    <span>
                      {p.updated_at ? new Date(p.updated_at).toLocaleDateString("vi-VN") : "Mới tạo"}
                    </span>
                  </div>
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-studio-border pt-3">
                  <Link
                    href={`/studio/${p.id}`}
                    className="flex items-center gap-1.5 rounded bg-studio-cyan/15 px-3 py-1.5 text-xs font-medium text-studio-cyan hover:bg-studio-cyan/25 focus:outline-none focus:ring-2 focus:ring-studio-cyan"
                  >
                    <FolderOpen className="h-3.5 w-3.5" />
                    Mở Studio
                  </Link>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      aria-label={`Đổi tên ${p.name}`}
                      onClick={() => {
                        setRenameTarget(p);
                        setRenameValue(p.name);
                      }}
                      className="rounded p-1.5 text-slate-400 hover:bg-studio-elevated hover:text-white"
                      title="Đổi tên"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      aria-label={`Nhân bản ${p.name}`}
                      onClick={async () => {
                        await api.duplicateProject(p.id);
                        qc.invalidateQueries({ queryKey: ["projects"] });
                        pushToast("Đã nhân bản dự án.", "success");
                      }}
                      className="rounded p-1.5 text-slate-400 hover:bg-studio-elevated hover:text-white"
                      title="Nhân bản"
                    >
                      <Copy className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      aria-label={`Lưu trữ ${p.name}`}
                      onClick={async () => {
                        await api.updateProject(p.id, { is_archived: !p.is_archived });
                        qc.invalidateQueries({ queryKey: ["projects"] });
                        pushToast(p.is_archived ? "Đã khôi phục dự án." : "Đã lưu trữ dự án.", "info");
                      }}
                      className="rounded p-1.5 text-slate-400 hover:bg-studio-elevated hover:text-amber-300"
                      title="Lưu trữ"
                    >
                      <Archive className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      aria-label={`Xóa ${p.name}`}
                      onClick={() => setDeleteTarget(p)}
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
        )}
      </div>

      {renameTarget && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="rename-title"
        >
          <div className="w-full max-w-sm rounded-2xl border border-studio-border bg-studio-panel p-5 space-y-4">
            <h3 id="rename-title" className="text-base font-bold text-white">Đổi tên dự án</h3>
            <input
              type="text"
              value={renameValue}
              onChange={(e) => setRenameValue(e.target.value)}
              className="w-full rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white focus:border-studio-cyan focus:outline-none"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setRenameTarget(null)}
                className="rounded-lg border border-studio-border px-3 py-1.5 text-xs text-slate-300"
              >
                Hủy
              </button>
              <button
                type="button"
                onClick={handleRenameSubmit}
                className="rounded-lg bg-studio-cyan px-3 py-1.5 text-xs font-semibold text-slate-950"
              >
                Lưu tên mới
              </button>
            </div>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={!!deleteTarget}
        danger
        title="Xác nhận xóa dự án"
        description={`Bạn có chắc muốn xóa dự án "${deleteTarget?.name || ""}"? Các track, bản remix và lịch sử liên quan sẽ bị xóa vĩnh viễn.`}
        confirmLabel="Xóa vĩnh viễn"
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </StudioShell>
  );
}
