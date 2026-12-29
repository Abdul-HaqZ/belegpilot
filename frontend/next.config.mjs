/** @type {import('next').NextConfig} */
const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";
// On Vercel the FastAPI backend runs as a Python serverless function in
// the same project and the root vercel.json rewrites /api/* to it, so the
// Next.js proxy rewrite must be off there (it would point at localhost).
// Local dev and Docker keep the same-origin proxy to BACKEND_URL.
const onVercel = Boolean(process.env.VERCEL);

const nextConfig = {
  async rewrites() {
    if (onVercel) return [];
    return [{ source: "/api/:path*", destination: `${backendUrl}/api/:path*` }];
  },
};

export default nextConfig;
