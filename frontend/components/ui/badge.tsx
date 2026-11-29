import type { HTMLAttributes } from "react";
import { cn } from "@/lib/cn";

type BadgeTone = "default" | "sky" | "emerald" | "amber" | "rose" | "slate";

const tones: Record<BadgeTone, string> = {
  default: "bg-white/10 text-slate-200 border-white/10",
  sky: "bg-sky-500/15 text-sky-200 border-sky-500/25",
  emerald: "bg-emerald-500/15 text-emerald-200 border-emerald-500/25",
  amber: "bg-amber-500/15 text-amber-200 border-amber-500/25",
  rose: "bg-rose-500/15 text-rose-200 border-rose-500/25",
  slate: "bg-slate-500/15 text-slate-300 border-slate-500/25",
};

export function Badge({
  className,
  tone = "default",
  ...props
}: HTMLAttributes<HTMLSpanElement> & { tone?: BadgeTone }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium",
        tones[tone],
        className,
      )}
      {...props}
    />
  );
}