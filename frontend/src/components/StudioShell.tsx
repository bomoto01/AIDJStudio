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
      <aside className="flex w-56 shrink-0 flex-col border-r border-studio-border bg-studio-panel shadow-lg">
        <div className="flex items-center gap-2.5 border-b border-studio-border bg-[#20272e] px-4 py-3.5">
          <div className="flex h-8 w-8 items-center justify-center rounded bg-gradient-to-br from-[#ff9f2e] to-[#e05d00] text-[#14181d] shadow-md shadow-orange-600/30">
            <Disc3 className="h-5 w-5" />
          </div>
          <div>
            <div className="text-xs font-extrabold tracking-wider text-white">AI DJ STUDIO</div>
            <div className="text-[10px] font-semibold uppercase tracking-wider text-[#ff9f2e]">FL-Style DAW</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-2.5">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-2.5 rounded px-3 py-2 text-xs font-semibold transition border-l-2 ${
                  active
                    ? "border-[#ff8c1a] bg-[#303a44] text-[#ffb366] shadow-inner"
                    : "border-transparent text-slate-300 hover:bg-[#2d3640] hover:text-white"
                }`}
              >
                <Icon className={`h-4 w-4 ${active ? "text-[#ff8c1a]" : "text-slate-400"}`} />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-studio-border bg-[#20272e] p-2.5 space-y-2">
          <div className="fl-lcd flex items-center gap-2 rounded px-2.5 py-1.5 font-mono text-[11px] text-[#4ade80]">
            <Activity className="h-3.5 w-3.5 shrink-0 text-[#ff8c1a]" />
            <span className="truncate">Librosa • FFmpeg • Demucs</span>
          </div>
          <button
            onClick={handleLogout}
            className="flex w-full items-center gap-2 rounded px-3 py-1.5 text-xs font-medium text-slate-400 transition hover:bg-rose-500/15 hover:text-rose-300"
          >
            <LogOut className="h-3.5 w-3.5" />
            Đăng Xuất
          </button>
        </div>
      </aside>

      <main className="flex-1 overflow-y-auto">{children}</main>
    </div>
  );
}
