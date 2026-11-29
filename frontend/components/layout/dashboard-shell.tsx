import type { ReactNode } from "react";
import { BrandLogo } from "./brand-logo";
import Link from "next/link";
import { cn } from "@/lib/cn";

export function DashboardShell({
  children,
  title,
  subtitle,
  actions,
  className,
}: {
  children: ReactNode;
  title?: string;
  subtitle?: string;
  actions?: ReactNode;
  className?: string;
}) {
  return (
    <div className="min-h-screen bg-tf-bg text-slate-200">
      <div className="pointer-events-none fixed inset-0 tf-mesh" aria-hidden />
      <header className="sticky top-0 z-40 border-b border-tf-border/80 bg-tf-bg/80 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-4 sm:px-6">
          <BrandLogo />
          <nav className="hidden items-center gap-6 text-sm text-slate-400 sm:flex">
            <Link href="/" className="transition hover:text-sky-300">
              Home
            </Link>
            <Link href="/analysis" className="transition hover:text-sky-300">
              Analysis
            </Link>
            <Link href="/results" className="transition hover:text-sky-300">
              Results
            </Link>
          </nav>
          {actions}
        </div>
        {title ? (
          <div className="mx-auto max-w-7xl border-t border-tf-border/50 px-4 py-5 sm:px-6">
            <h1 className="text-xl font-semibold tracking-tight text-white sm:text-2xl">
              {title}
            </h1>
            {subtitle ? (
              <p className="mt-1 text-sm text-slate-400">{subtitle}</p>
            ) : null}
          </div>
        ) : null}
      </header>
      <main className={cn("mx-auto max-w-7xl px-4 py-8 sm:px-6", className)}>
        {children}
      </main>
    </div>
  );
}