import { BrandLogo } from "@/components/layout/brand-logo";
import { ArticleIntakeForm } from "@/components/landing/article-intake-form";
import { Activity, Layers, Radar } from "lucide-react";

export default function LandingPage() {
  return (
    <div className="relative min-h-screen bg-tf-bg">
      <div className="pointer-events-none fixed inset-0 tf-mesh" aria-hidden />
      <div className="relative mx-auto flex min-h-screen max-w-6xl flex-col px-4 py-8 sm:px-6">
        <header className="flex items-center justify-between">
          <BrandLogo />
          <div className="hidden items-center gap-2 text-xs text-slate-500 sm:flex">
            <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" />
            Live · API connected
          </div>
        </header>

        <section className="flex flex-1 flex-col items-center justify-center py-12 text-center lg:py-20">
          <p className="mb-4 text-xs font-medium uppercase tracking-[0.35em] text-sky-400/90">
            Multi-agent fact verification
          </p>
          <h1 className="max-w-3xl text-4xl font-semibold tracking-tight text-white sm:text-5xl lg:text-6xl">
            Don&apos;t just read it.{" "}
            <span className="bg-gradient-to-r from-sky-300 to-indigo-300 bg-clip-text text-transparent">
              Verify it.
            </span>
          </h1>
          <p className="mt-5 max-w-xl text-base text-slate-400 sm:text-lg">
            Fact Checking App deploys specialized AI agents to extract claims, research
            evidence, stress-test with skepticism, and deliver court-ready
            verdicts.
          </p>

          <div className="mt-12 w-full flex justify-center">
            <ArticleIntakeForm />
          </div>
        </section>

        <section className="grid gap-4 border-t border-tf-border pb-8 pt-10 sm:grid-cols-3">
          <Feature
            icon={Layers}
            title="Claim extraction"
            description="Atomic, checkable statements from noisy prose."
          />
          <Feature
            icon={Radar}
            title="Dual researchers"
            description="Parallel agents A & B with independent search strategies."
          />
          <Feature
            icon={Activity}
            title="Live agent ops"
            description="Watch verifier loops, retries, and source synthesis."
          />
        </section>
      </div>
    </div>
  );
}

function Feature({
  icon: Icon,
  title,
  description,
}: {
  icon: typeof Activity;
  title: string;
  description: string;
}) {
  return (
    <div className="rounded-xl border border-tf-border bg-tf-surface/50 p-5 text-left backdrop-blur-sm transition hover:border-sky-500/25">
      <Icon className="mb-3 h-5 w-5 text-sky-400" strokeWidth={1.5} />
      <h3 className="text-sm font-semibold text-slate-100">{title}</h3>
      <p className="mt-1 text-xs leading-relaxed text-slate-500">{description}</p>
    </div>
  );
}