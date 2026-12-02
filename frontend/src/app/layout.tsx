import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/components/Providers";

export const metadata: Metadata = {
  title: "AI DJ STUDIO — Phòng Thu & Phối Nhạc AI Chuyên Nghiệp",
  description: "Hệ thống phân tích nhạc, tách stem, tạo beat, phối remix và mastering DJ/Remix chuẩn Cloud-first.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="vi" className="dark">
      <body className="min-h-screen bg-studio-bg text-slate-100 antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
