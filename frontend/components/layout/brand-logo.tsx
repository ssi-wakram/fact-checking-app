import Link from "next/link";
import { ShieldCheck } from "lucide-react";
import { cn } from "@/lib/cn";

export function BrandLogo({ className }: { className?: string }) {
  return (
    <Link href="/" className={cn("group inline-flex items-center gap-2.5", className)}>
      <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-sky-500/30 bg-gradient-to-br from-sky-500/20 to-indigo-600/20 shadow-lg shadow-sky-900/40 transition group-hover:border-sky-400/50">
        <ShieldCheck className="h-5 w-5 text-sky-300" strokeWidth={1.75} />
      </span>
      <span className="flex flex-col leading-none">
        <span className="text-sm font-semibold tracking-wide text-slate-100">
          Fact Checking App
        </span>
        <span className="text-[10px] tracking-widest text-slate-500">
          MULTI-AGENT VERIFICATION
        </span>
      </span>
    </Link>
  );
}