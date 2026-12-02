"use client";

import { useEffect } from "react";
import Link from "next/link";
import { AlertTriangle, RefreshCw } from "lucide-react";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    // Keep client console minimal; never render raw stack traces in UI
    console.error("Studio UI boundary caught error:", error.message);
  }, [error]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#0b0718] p-6 text-slate-100">
      <div className="w-full max-w-md rounded-2xl border border-rose-500/30 bg-studio-panel p-6 text-center space-y-4 shadow-2xl">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-rose-500/15 text-rose-400">
          <AlertTriangle className="h-6 w-6" />
        </div>
        <h2 className="text-lg font-bold text-white">Đã xảy ra sự cố hiển thị</h2>
        <p className="text-xs leading-relaxed text-slate-300">
          Giao diện Studio gặp lỗi tạm thời. Dữ liệu dự án trên Cloud vẫn được bảo toàn an toàn.
        </p>
        <div className="flex justify-center gap-3 pt-2">
          <button
            type="button"
            onClick={reset}
            className="flex items-center gap-1.5 rounded-lg bg-studio-cyan px-4 py-2 text-xs font-semibold text-slate-950"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Thử lại
          </button>
          <Link
            href="/projects"
            className="rounded-lg border border-studio-border px-4 py-2 text-xs font-medium text-slate-200 hover:bg-studio-elevated"
          >
            Về Dự án
          </Link>
        </div>
      </div>
    </div>
  );
}
