"use client";

import { useState } from "react";
import { Columns } from "@phosphor-icons/react";

export default function RecruiterDemoPage() {
  const [pane, setPane] = useState<"split" | "customer" | "support">("split");

  return (
    <div className="h-[100dvh] w-full bg-[#050506] text-troy-text flex flex-col overflow-hidden">
      <header className="shrink-0 border-b border-white/[0.1] bg-troy-navy/95 px-4 py-2.5 flex flex-wrap items-center justify-between gap-3">
        <span
          style={{ fontFamily: '"Helvetica Neue", Helvetica, Arial, sans-serif' }}
          className="text-xl font-bold tracking-[-0.035em] bg-gradient-to-r from-white via-zinc-200 to-zinc-400 bg-clip-text text-transparent select-none"
        >
          Troy.
        </span>

        <div className="inline-flex rounded-full border border-white/[0.12] bg-black/30 p-0.5 text-xs">
          {(
            [
              { id: "split", label: "Split view" },
              { id: "customer", label: "Customer" },
              { id: "support", label: "Support Desk" },
            ] as const
          ).map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setPane(opt.id)}
              className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                pane === opt.id
                  ? "bg-troy-peach text-troy-navy"
                  : "text-troy-muted hover:text-troy-text"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </header>

      <main className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x divide-white/[0.12] overflow-hidden">
        <div className={`${pane === "support" ? "hidden" : pane === "customer" ? "lg:col-span-2" : ""} min-h-0 h-full flex flex-col`}>
          <div className="shrink-0 bg-black/60 border-b border-white/[0.08] px-3 py-1.5 flex items-center text-[11px] text-troy-muted">
            <span className="inline-flex items-center gap-1.5 font-medium text-troy-text">
              <Columns size={13} className="text-troy-peach" />
              Customer Chat
            </span>
          </div>
          <iframe
            name="troy_demo_customer"
            title="Troy Customer Chat"
            src="/"
            className="flex-1 w-full h-full border-0 bg-[#050506]"
          />
        </div>

        <div className={`${pane === "customer" ? "hidden" : pane === "support" ? "lg:col-span-2" : ""} min-h-0 h-full flex flex-col`}>
          <div className="shrink-0 bg-black/60 border-b border-white/[0.08] px-3 py-1.5 flex items-center text-[11px] text-troy-muted">
            <span className="inline-flex items-center gap-1.5 font-medium text-troy-text">
              <Columns size={13} className="text-[#39FF88]" />
              Support Desk
            </span>
          </div>
          <iframe
            name="troy_demo_support"
            title="Troy Support Desk"
            src="/support"
            className="flex-1 w-full h-full border-0 bg-troy-navy"
          />
        </div>
      </main>
    </div>
  );
}
