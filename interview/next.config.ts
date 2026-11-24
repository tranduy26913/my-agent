import type { NextConfig } from "next";

// Xuất site tĩnh vào out/ để đẩy lên Cloudflare Pages.
const nextConfig: NextConfig = {
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
};

export default nextConfig;
