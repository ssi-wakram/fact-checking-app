import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TRUTHFORGE | Verified Intelligence",
  description:
    "Autonomous multi-agent AI fact-checking platform — don't just read it. Verify it.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-tf-bg font-sans text-slate-200 antialiased">
        {children}
      </body>
    </html>
  );
}