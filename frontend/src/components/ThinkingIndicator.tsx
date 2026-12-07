export function ThinkingIndicator({ label = 'Thinking' }: { label?: string }) {
  return (
    <div role="status" aria-live="polite" aria-atomic="true" className="py-1 text-sm">
      <span className="troy-thinking-shimmer">{label.replace(/\.+$/, '')}</span>
    </div>
  );
}
