"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Disc3, Lock, ShieldCheck } from "lucide-react";
import { api, setToken } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("owner@aidjstudio.local");
  const [password, setPassword] = useState("aidjstudio2026");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.login(email, password);
      setToken(res.access_token);
      router.push("/");
    } catch (err: any) {
      setError(err.message || "Đăng nhập thất bại.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[radial-gradient(circle_at_top,#3b1254_0%,#0b0718_65%)] p-6">
      <div className="w-full max-w-md rounded-2xl border border-pink-500/30 bg-studio-panel/90 p-8 shadow-2xl shadow-pink-500/15 backdrop-blur-xl">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br from-studio-cyan to-studio-violet text-white shadow-lg shadow-studio-cyan/20">
            <Disc3 className="h-7 w-7 animate-spin" style={{ animationDuration: "8s" }} />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-white">AI DJ STUDIO</h1>
            <p className="text-xs text-slate-400">Phòng Thu & Phối Nhạc AI Cá Nhân</p>
          </div>
        </div>

        <div className="mb-5 flex items-center gap-2 rounded-lg border border-emerald-500/20 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">
          <ShieldCheck className="h-4 w-4 shrink-0" />
          <span>Chế độ Owner-Only: Chỉ chủ sở hữu được phép truy cập Studio.</span>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-300">Email Chủ Sở Hữu</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              className="w-full rounded-lg border border-studio-border bg-[#0b0f18] px-3.5 py-2.5 text-sm text-white outline-none focus:border-studio-cyan"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-300">Mật Khẩu</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              className="w-full rounded-lg border border-studio-border bg-[#0b0f18] px-3.5 py-2.5 text-sm text-white outline-none focus:border-studio-cyan"
            />
          </div>

          {error && (
            <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-gradient-to-r from-studio-cyan to-studio-violet px-4 py-2.5 text-sm font-semibold text-white transition hover:opacity-90 disabled:opacity-50"
          >
            <Lock className="h-4 w-4" />
            {loading ? "Đang xác thực..." : "Đăng Nhập Studio"}
          </button>
        </form>
      </div>
    </div>
  );
}
