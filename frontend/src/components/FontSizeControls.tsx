"use client";

import { useEffect, useState } from "react";
import { TextAa } from "@phosphor-icons/react";

const STORAGE_KEY = "troy-font-size";
const MIN_SIZE = 14;
const MAX_SIZE = 22;

export function FontSizeControls() {
  const [size, setSize] = useState(16);

  useEffect(() => {
    let saved = 16;
    try {
      const value = Number(localStorage.getItem(STORAGE_KEY));
      if (Number.isInteger(value) && value >= MIN_SIZE && value <= MAX_SIZE) saved = value;
    } catch { /* Keep the default when browser storage is unavailable. */ }
    document.documentElement.style.fontSize = `${saved}px`;
    const frame = requestAnimationFrame(() => setSize(saved));
    return () => cancelAnimationFrame(frame);
  }, []);

  function changeSize(next: number) {
    document.documentElement.style.fontSize = `${next}px`;
    setSize(next);
    try { localStorage.setItem(STORAGE_KEY, String(next)); } catch { /* Still apply for this visit. */ }
  }

  const buttonClass = "inline-flex h-8 w-8 items-center justify-center rounded-full text-troy-muted hover:bg-troy-accent hover:text-troy-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-troy-accent disabled:opacity-40 disabled:pointer-events-none transition-colors";

  return (
    <div role="group" aria-label="Font size" className="flex items-center gap-0.5">
      <button type="button" title="Decrease font size" aria-label="Decrease font size" disabled={size <= MIN_SIZE} onClick={() => changeSize(size - 1)} className={buttonClass}>
        <TextAa size={15} aria-hidden="true" />
        <span aria-hidden="true" className="text-xs">−</span>
      </button>
      <button type="button" title="Increase font size" aria-label="Increase font size" disabled={size >= MAX_SIZE} onClick={() => changeSize(size + 1)} className={buttonClass}>
        <TextAa size={19} aria-hidden="true" />
        <span aria-hidden="true" className="text-xs">+</span>
      </button>
      <span role="status" className="sr-only">Font size {Math.round(size / 16 * 100)} percent</span>
    </div>
  );
}
