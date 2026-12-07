"use client";

import { Brain, Wrench } from '@phosphor-icons/react';

export function ThinkingIndicator({ label = 'Thinking' }: { label?: string }) {
  const Icon = /thinking|classif|investigat|analyz|respond|compos|reason/i.test(label) ? Brain : Wrench;
  const text = label.replace(/\.+$/, '');
  return (
    <div role="status" aria-live="polite" aria-atomic="true" className="relative grid w-fit py-1 text-sm">
      <span className="col-start-1 row-start-1 flex items-center gap-2 text-troy-muted">
        <Icon size={16} aria-hidden="true" className="shrink-0" />
        <span>{text}</span>
      </span>
      <span aria-hidden="true" className="troy-activity-shimmer pointer-events-none col-start-1 row-start-1 flex items-center gap-2">
        <Icon size={16} className="shrink-0" />
        <span>{text}</span>
      </span>
    </div>
  );
}
