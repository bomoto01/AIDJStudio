"use client";

import { useEffect, useState } from "react";
import { Bot, Check, Send, Sparkles } from "lucide-react";
import { api } from "@/lib/api";

interface AssistantMessage {
  role: "user" | "assistant";
  text: string;
  actions?: any[];
  requiresConfirmation?: boolean;
  executed?: boolean;
}

const QUICK_PROMPTS = [
  "Tăng BPM lên 140",
  "Chuyển sang Vinahouse",
  "Giữ nguyên vocal",
  "Tạo bass mạnh hơn",
  "Thêm lead synth",
  "Tạo build-up 16 bars",
  "Drop mạnh hơn",
  "Tạo thêm một bản Remix",
];

export function AiAssistantPanel({
  projectId,
  onProjectUpdated,
}: {
  projectId: string;
  onProjectUpdated: () => void;
}) {
  const [prompt, setPrompt] = useState("");
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<AssistantMessage[]>([
    {
      role: "assistant",
      text: "Xin chào! Tôi là AI Producer Assistant. Hãy nhập lệnh sản xuất bằng tiếng Việt, tôi sẽ chuyển thành Structured Actions an toàn để bạn duyệt trước khi áp dụng.",
    },
  ]);

  useEffect(() => {
    let active = true;
    api
      .assistantHistory(projectId, 50, 0)
      .then((res) => {
        if (!active || !res.items || res.items.length === 0) return;
        setMessages(
          res.items.map((m: any) => ({
            role: m.role === "user" ? "user" : "assistant",
            text: m.content,
            actions: m.structured_actions || [],
          }))
        );
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [projectId]);

  const sendPrompt = async (textToSend?: string) => {
    const q = (textToSend ?? prompt).trim();
    if (!q || loading) return;
    setPrompt("");
    setMessages((prev) => [...prev, { role: "user", text: q }]);
    setLoading(true);
    try {
      const res = await api.assistantChat(projectId, q, false);
      const interp = res.interpretation;
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: interp.reply,
          actions: interp.actions,
          requiresConfirmation: interp.requires_confirmation,
          executed: false,
        },
      ]);
    } catch (err: any) {
      setMessages((prev) => [...prev, { role: "assistant", text: `Lỗi: ${err.message}` }]);
    } finally {
      setLoading(false);
    }
  };

  const executeActions = async (msgIndex: number, actions: any[]) => {
    setLoading(true);
    try {
      await api.assistantExecute(projectId, actions);
      setMessages((prev) =>
        prev.map((m, idx) => (idx === msgIndex ? { ...m, executed: true } : m))
      );
      onProjectUpdated();
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-full flex-col border-l border-studio-border bg-studio-panel">
      <div className="flex items-center gap-2 border-b border-studio-border px-4 py-3">
        <Bot className="h-4 w-4 text-studio-cyan" />
        <span className="text-xs font-bold uppercase tracking-wider text-white">AI Producer Assistant</span>
      </div>

      <div className="flex flex-wrap gap-1.5 border-b border-studio-border p-3">
        {QUICK_PROMPTS.map((qp) => (
          <button
            key={qp}
            onClick={() => sendPrompt(qp)}
            className="rounded-full border border-studio-border bg-[#0b0f18] px-2.5 py-1 text-[10px] text-slate-300 hover:border-studio-cyan hover:text-studio-cyan"
          >
            {qp}
          </button>
        ))}
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto p-3">
        {messages.map((m, idx) => (
          <div
            key={idx}
            className={`rounded-lg p-3 text-xs ${
              m.role === "user"
                ? "ml-6 bg-studio-cyan/15 text-slate-100 border border-studio-cyan/30"
                : "mr-2 bg-[#0b0f18] text-slate-200 border border-studio-border"
            }`}
          >
            <div className="whitespace-pre-line">{m.text}</div>
            {m.actions && m.actions.length > 0 && (
              <div className="mt-2 space-y-1.5 border-t border-studio-border pt-2">
                <div className="text-[10px] font-semibold uppercase text-studio-violet">
                  Structured Actions ({m.actions.length})
                </div>
                {m.actions.map((a, i) => (
                  <div key={i} className="rounded bg-studio-panel px-2 py-1 font-mono text-[10px] text-slate-300">
                    {a.type}: {JSON.stringify(a.params)}
                  </div>
                ))}
                {!m.executed ? (
                  <button
                    onClick={() => executeActions(idx, m.actions!)}
                    disabled={loading}
                    className="mt-1 flex w-full items-center justify-center gap-1 rounded bg-emerald-500 px-2.5 py-1.5 text-[11px] font-semibold text-slate-950 hover:bg-emerald-400"
                  >
                    <Sparkles className="h-3 w-3" />
                    Xác Nhận & Thực Thi
                  </button>
                ) : (
                  <div className="flex items-center gap-1 text-[11px] font-medium text-emerald-400">
                    <Check className="h-3.5 w-3.5" /> Đã áp dụng vào Studio
                  </div>
                )}
              </div>
            )}
          </div>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendPrompt();
        }}
        className="flex items-center gap-2 border-t border-studio-border p-3"
      >
        <input
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="Nhập lệnh tiếng Việt..."
          className="flex-1 rounded-lg border border-studio-border bg-[#0b0f18] px-3 py-2 text-xs text-white outline-none focus:border-studio-cyan"
        />
        <button
          type="submit"
          disabled={loading}
          className="flex h-8 w-8 items-center justify-center rounded-lg bg-studio-cyan text-slate-950 disabled:opacity-40"
        >
          <Send className="h-3.5 w-3.5" />
        </button>
      </form>
    </div>
  );
}
