"use client";

import { useEffect, useState } from "react";
import { CircleNotch } from "@phosphor-icons/react";

export function LoadingProgress({
  label = "Loading…",
  compact = false,
  className = "",
}: {
  label?: string;
  compact?: boolean;
  className?: string;
}) {
  const [progress, setProgress] = useState(12);

  useEffect(() => {
    setProgress(12);
    const timer = setInterval(() => {
      setProgress((prev) => {
        if (prev >= 94) return prev;
        const step = prev < 48 ? 12 : prev < 78 ? 5 : 1.5;
        return Math.min(94, Math.round(prev + step));
      });
    }, 220);
    return () => clearInterval(timer);
  }, [label]);

  return (
    <div
      role="status"
      aria-live="polite"
      className={`w-full ${compact ? "max-w-[260px] py-3" : "max-w-xs py-10"} mx-auto space-y-2.5 ${className}`}
    >
      <div className="flex items-center justify-between gap-3 text-xs text-troy-muted">
        <span className="inline-flex items-center gap-2 min-w-0">
          <CircleNotch size={15} className="shrink-0 animate-spin text-troy-peach" aria-hidden="true" />
          <span className="truncate">{label}</span>
        </span>
        <span className="tabular-nums font-medium text-troy-peach shrink-0">{progress}%</span>
      </div>
      <div
        role="progressbar"
        aria-valuenow={progress}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={label}
        className="h-1.5 w-full overflow-hidden rounded-full bg-white/[0.08]"
      >
        <div
          className="h-full rounded-full bg-troy-peach transition-[width] duration-300 ease-out"
          style={{ width: `${progress}%` }}
        />
      </div>
    </div>
  );
}
