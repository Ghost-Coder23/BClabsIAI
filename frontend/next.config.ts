import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  poweredByHeader: false,
  output: "standalone",
  async rewrites() {
    return [{
      source: "/api/:path*",
      destination: "https://bclabs-ai-api-v2.onrender.com/api/:path*",
    }];
  },
};

export default nextConfig;
