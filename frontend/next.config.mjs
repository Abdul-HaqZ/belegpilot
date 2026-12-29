/** @type {import('next').NextConfig} */
const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig = {
  // Proxy API calls to FastAPI so the browser stays same-origin
  // (no CORS surprises in dev or Docker; BACKEND_URL is set by compose).
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backendUrl}/api/:path*` }];
  },
};

export default nextConfig;
