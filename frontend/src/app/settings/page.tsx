"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Clock, Eye, HardDrive, RefreshCw, Save, Trash2, XCircle } from "lucide-react";
import { StudioShell } from "@/components/StudioShell";
import { ConfirmDialog, EmptyState, StatusBadge, useToast } from "@/components/ui/StudioPrimitives";
import { api, getToken } from "@/lib/api";

function formatMB(bytes: number | null | undefined) {
  if (bytes === null || bytes === undefined) return "N/A";
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function SettingsPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const { pushToast } = useToast();
  const [defaultBpm, setDefaultBpm] = useState(140);
  const [jobFilter, setJobFilter] = useState("all");
  const [selectedJob, setSelectedJob] = useState<any | null>(null);
  const [cleanupOpen, setCleanupOpen] = useState(false);

  useEffect(() => {
    if (!getToken()) router.push("/login");
  }, [router]);

  const { data: settingsData } = useQuery({
    queryKey: ["settings"],
    queryFn: api.settings,
    enabled: typeof window !== "undefined" && !!getToken(),
  });

  const { data: jobsData, refetch: refetchJobs } = useQuery({
    queryKey: ["jobs", jobFilter],
    queryFn: () => api.listJobs(jobFilter),
    enabled: typeof window !== "undefined" && !!getToken(),
    refetchInterval: 8000,
  });

  const { data: storageData, refetch: refetchStorage } = useQuery({
    queryKey: ["storage-files"],
    queryFn: api.listStorageFiles,
    enabled: typeof window !== "undefined" && !!getToken(),
  });

  const handleSave = async () => {
    try {
      await api.updateSettings({ studio_defaults: { default_bpm: defaultBpm } });
      pushToast("Đã lưu cài đặt Studio.", "success");
    } catch (err: any) {
      pushToast(err.message || "Không thể lưu cài đặt.", "error");
    }
  };

  const handleCleanupConfirm = async () => {
    try {
      const res = await api.cleanupStorage();
      pushToast(`Đã dọn ${res.removed_files} file tạm (${formatMB(res.freed_bytes)}).`, "success");
      await refetchStorage();
    } catch (err: any) {
      pushToast(err.message || "Không thể dọn bộ nhớ tạm.", "error");
    } finally {
      setCleanupOpen(false);
    }
  };

  const quota = storageData?.quota;

  return (
    <StudioShell>
      <div className="mx-auto max-w-6xl p-4 sm:p-6 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-white">Giám Sát Tài Nguyên, Jobs & Lưu Trữ</h1>
          <p className="text-sm text-slate-400">Quản lý Cloud Adapters, dung lượng Backblaze B2 thực tế và hàng đợi xử lý nền.</p>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-studio-border bg-studio-panel p-5 space-y-4">
            <h2 className="text-base font-semibold text-white">Cấu Hình Studio Mặc Định</h2>
            <div>
              <label htmlFor="default-bpm-input" className="mb-1 block text-xs text-slate-300">
                BPM Mặc Định Khi Tạo Dự Án
              </label>
              <input
                id="default-bpm-input"
                type="number"
                value={defaultBpm}
                onChange={(e) => setDefaultBpm(Number(e.target.value))}
                className="w-40 rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-2 font-mono text-sm text-white"
              />
            </div>
            <div className="text-xs text-slate-400 space-y-1">
              <div>Giới hạn Upload: {settingsData?.limits?.max_upload_mb ?? 100} MB</div>
              <div>Giới hạn Cloud Storage (Free-first): {settingsData?.limits?.max_cloud_storage_mb ?? 9500} MB</div>
              <div>Timeout Job: {settingsData?.limits?.job_timeout_seconds ?? 300} giây</div>
            </div>
            <button
              type="button"
              onClick={handleSave}
              className="flex items-center gap-2 rounded-lg bg-studio-cyan px-4 py-2 text-xs font-semibold text-slate-950"
            >
              <Save className="h-3.5 w-3.5" />
              Lưu Cài Đặt
            </button>
          </div>

          <div className="rounded-xl border border-studio-border bg-studio-panel p-5 space-y-3">
            <h2 className="text-base font-semibold text-white">Ma Trận Khả Năng Hệ Thống</h2>
            {Object.entries(settingsData?.capabilities || {}).map(([k, v]: [string, any]) => (
              <div key={k} className="flex items-start justify-between gap-2 rounded-lg border border-studio-border bg-[#0b0f18] p-3">
                <div>
                  <div className="text-xs font-semibold text-white">{v.provider}</div>
                  <div className="text-[11px] text-slate-400">{v.detail}</div>
                </div>
                <span
                  className={`inline-flex shrink-0 items-center gap-1 rounded px-2 py-0.5 text-[10px] font-medium ${
                    v.status === "IMPLEMENTED" ? "bg-emerald-500/15 text-emerald-300" : "bg-amber-500/15 text-amber-300"
                  }`}
                >
                  {v.status === "IMPLEMENTED" ? <CheckCircle2 className="h-3 w-3" /> : <Clock className="h-3 w-3" />}
                  {v.status}
                </span>
              </div>
            ))}
          </div>
        </div>

        {/* STORAGE MANAGEMENT */}
        <div className="rounded-xl border border-studio-border bg-studio-panel p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <HardDrive className="h-4 w-4 text-studio-cyan" />
              <h2 className="text-base font-semibold text-white">Quản Lý Dung Lượng Cloud ({quota?.provider || "b2"})</h2>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => refetchStorage()}
                className="flex items-center gap-1.5 rounded-lg border border-studio-border px-3 py-1.5 text-xs text-slate-300 hover:border-studio-cyan"
              >
                <RefreshCw className="h-3.5 w-3.5" /> Làm mới
              </button>
              <button
                type="button"
                onClick={() => setCleanupOpen(true)}
                className="flex items-center gap-1.5 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-1.5 text-xs text-amber-300 hover:bg-amber-500/20"
              >
                <Trash2 className="h-3.5 w-3.5" /> Dọn file tạm
              </button>
            </div>
          </div>

          {!quota || !quota.quota_verified ? (
            <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-200">
              Trạng thái dung lượng B2: <strong>UNAVAILABLE</strong> (không thể xác minh usage thực tế lúc này — upload/export được bảo vệ fail-closed).
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5 text-xs">
              <div className="rounded-lg border border-studio-border bg-[#0b0f18] p-3">
                <div className="text-slate-400">B2 Thực Tế</div>
                <div className="mt-1 font-mono font-semibold text-white">{formatMB(quota.actual_bucket_bytes)}</div>
              </div>
              <div className="rounded-lg border border-studio-border bg-[#0b0f18] p-3">
                <div className="text-slate-400">Quota Ứng Dụng</div>
                <div className="mt-1 font-mono font-semibold text-white">{formatMB(quota.application_quota_bytes)}</div>
              </div>
              <div className="rounded-lg border border-studio-border bg-[#0b0f18] p-3">
                <div className="text-slate-400">Đang Giữ Chỗ</div>
                <div className="mt-1 font-mono font-semibold text-amber-300">{formatMB(quota.reserved_bytes)}</div>
              </div>
              <div className="rounded-lg border border-studio-border bg-[#0b0f18] p-3">
                <div className="text-slate-400">Khả Dụng</div>
                <div className="mt-1 font-mono font-semibold text-emerald-300">{formatMB(quota.available_bytes)}</div>
              </div>
              <div className="rounded-lg border border-studio-border bg-[#0b0f18] p-3">
                <div className="text-slate-400">Trạng Thái</div>
                <div className="mt-1">
                  <StatusBadge status={quota.warning_triggered ? "warning" : "ready"} />
                </div>
              </div>
            </div>
          )}

          <div className="max-h-56 overflow-y-auto space-y-1.5">
            {(storageData?.files || []).slice(0, 30).map((f: any) => (
              <div key={`${f.file_type}-${f.id}`} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs">
                <div className="flex items-center gap-2 min-w-0">
                  <span className="truncate font-medium text-white">{f.name}</span>
                  <span className="rounded bg-studio-elevated px-1.5 py-0.5 text-[10px] text-slate-300">{f.file_type}</span>
                </div>
                <div className="flex items-center gap-3 font-mono text-[11px] text-slate-400">
                  <span>{formatMB(f.size_bytes)}</span>
                  <StatusBadge status={f.status} />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* JOB MONITORING UI */}
        <div className="rounded-xl border border-studio-border bg-studio-panel p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-semibold text-white">Giám Sát Hàng Đợi Tác Vụ (Cloud Jobs)</h2>
            <div className="flex items-center gap-2">
              <select
                aria-label="Lọc trạng thái job"
                value={jobFilter}
                onChange={(e) => setJobFilter(e.target.value)}
                className="rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-1.5 text-xs text-white"
              >
                <option value="all">Tất cả trạng thái</option>
                <option value="queued">Queued</option>
                <option value="running">Processing</option>
                <option value="completed">Completed</option>
                <option value="failed">Failed</option>
                <option value="cancelled">Cancelled</option>
              </select>
              <button
                type="button"
                onClick={() => refetchJobs()}
                className="flex items-center gap-1 rounded-lg border border-studio-border px-3 py-1.5 text-xs text-slate-300 hover:border-studio-cyan"
              >
                <RefreshCw className="h-3.5 w-3.5" /> Refresh
              </button>
            </div>
          </div>

          {(jobsData?.items || []).length === 0 ? (
            <EmptyState title="Không có tác vụ nào" description="Các tác vụ phân tích audio, render multi-track hoặc export bất đồng bộ sẽ hiển thị tại đây." />
          ) : (
            <div className="space-y-2">
              {(jobsData?.items || []).map((job: any) => (
                <div key={job.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-studio-border bg-[#0b0f18] px-4 py-2.5 text-xs">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="font-mono font-semibold text-studio-cyan">{job.job_type}</span>
                    <StatusBadge status={job.status} />
                    <span className="font-mono text-slate-400">{job.progress}%</span>
                    <span className="text-slate-400">Stage: {job.current_stage}</span>
                    <span className="font-mono text-slate-500">
                      Retries: {job.retries}/{job.max_retries}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setSelectedJob(job)}
                      className="flex items-center gap-1 rounded border border-studio-border px-2 py-1 text-slate-300 hover:border-studio-cyan"
                    >
                      <Eye className="h-3 w-3" /> Chi tiết
                    </button>
                    {(job.status === "failed" || job.status === "cancelled") && job.retries < job.max_retries && (
                      <button
                        type="button"
                        onClick={async () => {
                          try {
                            await api.retryJob(job.id);
                            qc.invalidateQueries({ queryKey: ["jobs"] });
                            pushToast("Đã đưa tác vụ vào hàng đợi thử lại.", "info");
                          } catch (err: any) {
                            pushToast(err.message || "Không thể thử lại tác vụ.", "error");
                          }
                        }}
                        className="flex items-center gap-1 rounded border border-studio-border px-2 py-1 text-slate-300 hover:border-studio-cyan"
                      >
                        <RefreshCw className="h-3 w-3" /> Thử lại
                      </button>
                    )}
                    {(job.status === "queued" || job.status === "running") && (
                      <button
                        type="button"
                        onClick={async () => {
                          await api.cancelJob(job.id);
                          qc.invalidateQueries({ queryKey: ["jobs"] });
                          pushToast("Đã hủy tác vụ.", "warning");
                        }}
                        className="flex items-center gap-1 rounded border border-rose-500/40 px-2 py-1 text-rose-300"
                      >
                        <XCircle className="h-3 w-3" /> Hủy
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {selectedJob && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="job-detail-title"
        >
          <div className="w-full max-w-lg rounded-2xl border border-studio-border bg-studio-panel p-5 space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <h3 id="job-detail-title" className="text-base font-bold text-white">Chi Tiết Tác Vụ</h3>
              <StatusBadge status={selectedJob.status} />
            </div>
            <div className="grid grid-cols-2 gap-2 font-mono text-slate-300">
              <div>ID: {selectedJob.id.slice(0, 12)}...</div>
              <div>Type: {selectedJob.job_type}</div>
              <div>Stage: {selectedJob.current_stage}</div>
              <div>Retries: {selectedJob.retries}/{selectedJob.max_retries}</div>
              <div>Created: {selectedJob.created_at ? new Date(selectedJob.created_at).toLocaleString("vi-VN") : "N/A"}</div>
              <div>Completed: {selectedJob.completed_at ? new Date(selectedJob.completed_at).toLocaleString("vi-VN") : "—"}</div>
            </div>
            {selectedJob.error_message && (
              <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-rose-200">
                {selectedJob.error_message}
              </div>
            )}
            <div className="flex justify-end pt-2">
              <button
                type="button"
                onClick={() => setSelectedJob(null)}
                className="rounded-lg bg-studio-cyan px-4 py-1.5 font-semibold text-slate-950"
              >
                Đóng
              </button>
            </div>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={cleanupOpen}
        title="Dọn dẹp file tạm cục bộ"
        description="Chỉ xóa các file cache/tạm không còn được dự án nào tham chiếu. Các file gốc, bản remix và export đang hoạt động sẽ được giữ nguyên an toàn."
        confirmLabel="Dọn file tạm"
        onConfirm={handleCleanupConfirm}
        onCancel={() => setCleanupOpen(false)}
      />
    </StudioShell>
  );
}
