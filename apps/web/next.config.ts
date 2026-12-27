import type { NextConfig } from "next";
// Override only the loopback port for isolated verification when defaults are occupied.
const backendPort = Number(process.env.RESQGRID_BACKEND_PORT ?? "8000");
if (!Number.isInteger(backendPort) || backendPort < 1024 || backendPort > 65535) {
  throw new Error("Invalid local simulation backend port");
}
const preview = process.env.NEXT_PUBLIC_RESQGRID_PREVIEW === "1";
const config: NextConfig = preview ? { output: "export" } : {
  async rewrites() {
    return [{source: "/api/:path*", destination: `http://127.0.0.1:${backendPort}/api/:path*`}];
  },
};
export default config;
