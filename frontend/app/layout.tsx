import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Central Bank PIX Monitor",
  description: "Real-time PIX transaction audit dashboard",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="pt-BR">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
