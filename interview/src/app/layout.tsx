import type { Metadata } from "next";
import Link from "next/link";
import { ThemeToggle } from "@/components/ThemeToggle";
import "./hljs-themes.css";
import "./globals.css";

// Chạy trước khi vẽ trang để không bị nháy sáng/tối khi tải.
const themeInit = `try{var t=localStorage.getItem("theme");var d=t==="dark"||(t!=="light"&&matchMedia("(prefers-color-scheme: dark)").matches);document.documentElement.dataset.theme=d?"dark":"light"}catch(e){document.documentElement.dataset.theme="light"}`;

export const metadata: Metadata = {
  title: "Luyện phỏng vấn · .NET, Angular, Microservice, AI Agent",
  description: "Bộ câu hỏi phỏng vấn từ cơ bản đến nâng cao, có đáp án mở/đóng.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="vi" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeInit }} />
      </head>
      <body>
        <header className="topbar">
          <div className="wrap topbar-inner">
            <Link href="/" className="brand">
              <span className="brand-mark">?</span> Luyện phỏng vấn
            </Link>
            <div className="topbar-right">
              <span className="topbar-note">C# · .NET · Angular · Microservice · AI Agent</span>
              <ThemeToggle />
            </div>
          </div>
        </header>
        <main className="wrap">{children}</main>
        <footer className="wrap footer">Tiến độ “đã thuộc” được lưu trong trình duyệt của bạn.</footer>
      </body>
    </html>
  );
}
