"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  Disc3,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Settings,
  Sliders,
} from "lucide-react";
import { clearToken } from "@/lib/api";

export function StudioShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();

  const navItems = [
    { href: "/", label: "Tổng Quan", icon: LayoutDashboard },
    { href: "/projects", label: "Dự Án", icon: FolderKanban },
    { href: "/settings", label: "Giám Sát & Cài Đặt", icon: Settings },
  ];

  const handleLogout = () => {
    clearToken();
    router.push("/login");
  };

  return (
    <div className="flex min-h-screen bg-transparent text-slate-100">
      <aside className="flex w-60 shrink-0 flex-col border-r border-pink-500/20 bg-studio-panel/85 backdrop-blur-xl">
        <div className="flex items-center gap-2.5 border-b border-pink-500/20 px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-gradient-to-br from-pink-500 via-fuchsia-500 to-purple-600 text-white shadow-lg shadow-pink-500/30">
            <Disc3 className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-wide text-white">AI DJ STUDIO</div>
            <div className="text-[10px] uppercase tracking-wider text-pink-400">SynthWave Pink DAW</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1.5 p-3">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                  active
                    ? "bg-gradient-to-r from-pink-500/90 to-fuchsia-600/80 text-white shadow-md shadow-pink-500/25"
                    : "text-slate-300 hover:bg-studio-elevated hover:text-pink-200"
                }`}
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-studio-border p-3 space-y-2">
          <div className="flex items-center gap-2 rounded-lg bg-[#0b0f18] px-3 py-2 text-xs text-slate-400">
            <Activity className="h-3.5 w-3.5 text-emerald-400" />
            <span>Engine: Librosa + FFmpeg</span>
          </div>
          <button
            onClick={handleLogout}
            className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-slate-400 transition hover:bg-rose-500/10 hover:text-rose-300"
          >
            <LogOut className="h-4 w-4" />
            Đăng Xuất
          </button>
        </div>
      </aside>

      <main className="flex-1 overflow-y-auto">{children}</main>
    </div>
  );
}
