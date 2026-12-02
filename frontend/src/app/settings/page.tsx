"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Clock, RefreshCw, Save, XCircle } from "lucide-react";
import { StudioShell } from "@/components/StudioShell";
import { api, getToken } from "@/lib/api";

export default function SettingsPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const [defaultBpm, setDefaultBpm] = useState(140);
  const [savedMsg, setSavedMsg] = useState("");

  useEffect(() => {
    if (!getToken()) router.push("/login");
  }, [router]);

  const { data: settingsData } = useQuery({
    queryKey: ["settings"],
    queryFn: api.settings,
    enabled: typeof window !== "undefined" && !!getToken(),
  });

  const { data: overviewData } = useQuery({
    queryKey: ["overview"],
    queryFn: api.overview,
    enabled: typeof window !== "undefined" && !!getToken(),
  });

  const handleSave = async () => {
    await api.updateSettings({ studio_defaults: { default_bpm: defaultBpm } });
    setSavedMsg("Đã lưu cài đặt Studio.");
    setTimeout(() => setSavedMsg(""), 3000);
  };

  return (
    <StudioShell>
      <div className="mx-auto max-w-6xl p-6 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-white">Giám Sát Tài Nguyên & Cài Đặt</h1>
          <p className="text-sm text-slate-400">Kiểm tra trạng thái Cloud Adapters, giới hạn miễn phí và hàng đợi tác vụ.</p>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-studio-border bg-studio-panel p-5 space-y-4">
            <h2 className="text-base font-semibold text-white">Cấu Hình Studio Mặc Định</h2>
            <div>
              <label className="mb-1 block text-xs text-slate-300">BPM Mặc Định Khi Tạo Dự Án</label>
              <input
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
            <div className="flex items-center gap-3">
              <button
                onClick={handleSave}
                className="flex items-center gap-2 rounded-lg bg-studio-cyan px-4 py-2 text-xs font-semibold text-slate-950"
              >
                <Save className="h-3.5 w-3.5" />
                Lưu Cài Đặt
              </button>
              {savedMsg && <span className="text-xs text-emerald-400">{savedMsg}</span>}
            </div>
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

        <div className="rounded-xl border border-studio-border bg-studio-panel p-5">
          <h2 className="mb-3 text-base font-semibold text-white">Quản Lý Hàng Đợi Tác Vụ (Cloud Jobs)</h2>
          <div className="space-y-2">
            {(overviewData?.recent_jobs || []).map((job: any) => (
              <div key={job.id} className="flex items-center justify-between rounded-lg border border-studio-border bg-[#0b0f18] px-4 py-2.5 text-xs">
                <div className="flex items-center gap-4">
                  <span className="font-mono text-studio-cyan">{job.job_type}</span>
                  <span className="rounded bg-studio-elevated px-2 py-0.5">{job.status}</span>
                  <span className="font-mono text-slate-400">{job.progress}%</span>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={async () => {
                      await api.retryJob(job.id);
                      qc.invalidateQueries({ queryKey: ["overview"] });
                    }}
                    className="flex items-center gap-1 rounded border border-studio-border px-2 py-1 text-slate-300 hover:border-studio-cyan"
                  >
                    <RefreshCw className="h-3 w-3" /> Thử lại
                  </button>
                  {job.status === "queued" || job.status === "processing" ? (
                    <button
                      onClick={async () => {
                        await api.cancelJob(job.id);
                        qc.invalidateQueries({ queryKey: ["overview"] });
                      }}
                      className="flex items-center gap-1 rounded border border-rose-500/40 px-2 py-1 text-rose-300"
                    >
                      <XCircle className="h-3 w-3" /> Hủy
                    </button>
                  ) : null}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </StudioShell>
  );
}
