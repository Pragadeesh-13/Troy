"use client";

import { formatFieldLabel, formatScalarValue, parseToolPayload } from "@/lib/tool-format";

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isPrimitive(value: unknown): boolean {
  return value === null || value === undefined || typeof value === "string" || typeof value === "number" || typeof value === "boolean";
}

function RenderValue({ value, depth = 0 }: { value: unknown; depth?: number }) {
  if (isPrimitive(value)) {
    return <span className="text-troy-text break-words">{formatScalarValue(value)}</span>;
  }

  if (Array.isArray(value)) {
    if (value.length === 0) {
      return <span className="text-troy-muted">None</span>;
    }
    if (value.every(isPrimitive)) {
      return <span className="text-troy-text break-words">{value.map(formatScalarValue).join(", ")}</span>;
    }
    return (
      <div className="mt-1.5 divide-y divide-white/[0.1] border-l border-white/[0.1] pl-3">
        {value.map((item, idx) => (
          <div key={idx} className="py-2 first:pt-0 last:pb-0 space-y-0.5">
            <RenderValue value={item} depth={depth + 1} />
          </div>
        ))}
      </div>
    );
  }

  if (isPlainObject(value)) {
    const entries = Object.entries(value);
    if (entries.length === 0) {
      return <span className="text-troy-muted">None</span>;
    }
    return (
      <div className={depth > 0 ? "mt-1 space-y-1 border-l border-white/[0.1] pl-3" : "space-y-1.5"}>
        {entries.map(([key, val]) => {
          const inline = isPrimitive(val) || (Array.isArray(val) && (val.length === 0 || val.every(isPrimitive)));
          return (
            <div key={key} className="text-xs leading-relaxed">
              {inline ? (
                <div>
                  <span className="text-troy-muted font-medium">{formatFieldLabel(key)}: </span>
                  <RenderValue value={val} depth={depth + 1} />
                </div>
              ) : (
                <div>
                  <span className="text-troy-muted font-medium">{formatFieldLabel(key)}:</span>
                  <RenderValue value={val} depth={depth + 1} />
                </div>
              )}
            </div>
          );
        })}
      </div>
    );
  }

  return <span className="text-troy-text break-words">{String(value)}</span>;
}

export function ReadableData({ data, className = "" }: { data: unknown; className?: string }) {
  const parsed = parseToolPayload(data);
  if (typeof parsed === "string") {
    return (
      <div className={`text-xs leading-relaxed text-troy-text whitespace-pre-wrap break-words ${className}`}>
        {parsed || "None"}
      </div>
    );
  }
  return (
    <div className={className}>
      <RenderValue value={parsed} />
    </div>
  );
}
