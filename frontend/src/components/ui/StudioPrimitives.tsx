"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from "lucide-react";

type ToastKind = "success" | "error" | "info" | "warning";

interface ToastItem {
  id: string;
  kind: ToastKind;
  message: string;
}

const ToastContext = createContext<{ pushToast: (message: string, kind?: ToastKind) => void }>({
  pushToast: () => {},
});

export function useToast() {
  return useContext(ToastContext);
}

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const pushToast = useCallback((message: string, kind: ToastKind = "info") => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev.slice(-3), { id, kind, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3800);
  }, []);

  return (
    <ToastContext.Provider value={{ pushToast }}>
      {children}
      <div
        aria-live="polite"
        aria-label="Thông báo hệ thống"
        className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm"
      >
        {toasts.map((t) => (
          <div
            key={t.id}
            role="status"
            className={`flex items-center gap-2.5 rounded-xl border px-3.5 py-2.5 text-xs shadow-lg backdrop-blur-md ${
              t.kind === "success"
                ? "border-emerald-500/40 bg-[#0b1815]/95 text-emerald-200"
                : t.kind === "error"
                ? "border-rose-500/40 bg-[#1c0c14]/95 text-rose-200"
                : t.kind === "warning"
                ? "border-amber-500/40 bg-[#1a1508]/95 text-amber-200"
                : "border-studio-cyan/40 bg-[#0f0a21]/95 text-slate-100"
            }`}
          >
            {t.kind === "success" && <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />}
            {t.kind === "error" && <XCircle className="h-4 w-4 shrink-0 text-rose-400" />}
            {t.kind === "warning" && <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />}
            {t.kind === "info" && <Info className="h-4 w-4 shrink-0 text-studio-cyan" />}
            <span className="flex-1">{t.message}</span>
            <button
              type="button"
              aria-label="Đóng thông báo"
              onClick={() => setToasts((prev) => prev.filter((x) => x.id !== t.id))}
              className="rounded p-0.5 text-slate-400 hover:text-white focus:outline-none focus:ring-2 focus:ring-studio-cyan"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = "Xác nhận",
  cancelLabel = "Hủy",
  danger = false,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  danger?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCancel();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onCancel]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
    >
      <div className="w-full max-w-md rounded-2xl border border-studio-border bg-studio-panel p-5 shadow-2xl space-y-4">
        <h3 id="confirm-dialog-title" className="text-base font-bold text-white">
          {title}
        </h3>
        <p className="text-xs leading-relaxed text-slate-300">{description}</p>
        <div className="flex justify-end gap-2 pt-2">
          <button
            type="button"
            onClick={onCancel}
            className="rounded-lg border border-studio-border px-3.5 py-2 text-xs font-medium text-slate-300 hover:bg-studio-elevated focus:outline-none focus:ring-2 focus:ring-studio-cyan"
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            onClick={onConfirm}
            className={`rounded-lg px-3.5 py-2 text-xs font-semibold focus:outline-none focus:ring-2 ${
              danger
                ? "bg-rose-600 text-white hover:bg-rose-500 focus:ring-rose-400"
                : "bg-studio-cyan text-slate-950 hover:opacity-90 focus:ring-studio-cyan"
            }`}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const s = (status || "").toLowerCase();
  const styles =
    s === "completed" || s === "ready" || s === "implemented"
      ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
      : s === "running" || s === "processing" || s === "queued"
      ? "bg-studio-cyan/15 text-studio-cyan border-studio-cyan/30"
      : s === "retrying" || s === "pending_configuration"
      ? "bg-amber-500/15 text-amber-300 border-amber-500/30"
      : s === "failed"
      ? "bg-rose-500/15 text-rose-300 border-rose-500/30"
      : "bg-slate-500/15 text-slate-300 border-slate-500/30";

  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[10px] font-semibold uppercase ${styles}`}>
      {status}
    </span>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-studio-border bg-studio-panel/50 p-10 text-center space-y-3">
      <div className="text-sm font-semibold text-white">{title}</div>
      <p className="max-w-md text-xs text-slate-400">{description}</p>
      {action && <div className="pt-1">{action}</div>}
    </div>
  );
}
