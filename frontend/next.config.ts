import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Proxy /pif-api -> backend. Usado no Codespaces (NEXT_PUBLIC_API_URL=/pif-api),
  // onde o navegador não enxerga localhost:8000. Localmente não muda nada.
  async rewrites() {
    const backend = process.env.PIF_API_INTERNAL ?? "http://localhost:8000";
    return [{ source: "/pif-api/:path*", destination: `${backend}/:path*` }];
  },
};

export default nextConfig;
