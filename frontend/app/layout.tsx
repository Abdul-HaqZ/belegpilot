import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "BelegPilot — German invoice review",
  description:
    "Turns messy German supplier invoices into validated structured data " +
    "with a human review queue. Demo data is synthetic.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-100 text-slate-900 antialiased">
        {children}
      </body>
    </html>
  );
}
