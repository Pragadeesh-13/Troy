"use client";

import { MinusCircle, WarningCircle } from "@phosphor-icons/react";
import { statusIcon, ThinkingIndicator } from "./ThinkingIndicator";
import { completedActivityLabel, type ActivityStep } from "@/lib/activity-history";

export function ActivityHistory({ steps }: { steps: ActivityStep[] }) {
  if (!steps.length) return null;
  return (
    <ol aria-label="Request activity" className="space-y-1.5 py-1">
      {steps.map((step, index) => {
        const Icon = statusIcon(step.label);
        return <li key={index}>
          {step.status === "running" ? <ThinkingIndicator label={step.label} /> : (
            <div className="flex items-center gap-2 py-1 text-sm text-zinc-300">
              <Icon size={16} className="shrink-0 text-zinc-300" aria-hidden="true" />
              <span>{step.status === "completed" ? completedActivityLabel(step.label) : step.label}</span>
              {step.status === "completed" ? <span className="sr-only">Completed</span>
                : step.status === "failed" ? <WarningCircle size={16} className="shrink-0 text-rose-300" aria-label="Not completed" />
                  : <MinusCircle size={16} className="shrink-0" aria-label="Interrupted" />}
            </div>
          )}
        </li>;
      })}
    </ol>
  );
}
