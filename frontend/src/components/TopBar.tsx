"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { ArrowClockwise, Check, Headset, Plus, SidebarSimple, User } from "@phosphor-icons/react";

export interface TopBarPreset {
  id: number;
  label: string;
  name: string;
  email: string;
}

interface TopBarProps {
  presets: TopBarPreset[];
  selectedEmail: string;
  onSelectEmail: (email: string) => void;
  inspectorOpen: boolean;
  onToggleInspector: () => void;
  onNewThread: () => void;
  onResetSeed: () => void;
  activeToolsCount: number;
  pendingApprovals?: number;
}

export function TopBar({
  presets,
  selectedEmail,
  onSelectEmail,
  inspectorOpen,
  onToggleInspector,
  onNewThread,
  onResetSeed,
  activeToolsCount,
  pendingApprovals = 0,
}: TopBarProps) {
  const shouldReduceMotion = useReducedMotion();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  const currentPreset = presets.find((p) => p.email === selectedEmail) || presets[0];

  useEffect(() => {
    function handleOutside(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    }
    if (menuOpen) {
      document.addEventListener("mousedown", handleOutside);
    }
    return () => document.removeEventListener("mousedown", handleOutside);
  }, [menuOpen]);

  return (
    <header className="relative z-30 h-14 px-6 flex items-center justify-between gap-4 shrink-0">
      {/* Left: Brand Wordmark */}
      <div className="flex items-center">
        <span
          style={{ fontFamily: '"Helvetica Neue", Helvetica, Arial, sans-serif' }}
          className="text-2xl font-bold tracking-[-0.035em] bg-gradient-to-r from-white via-zinc-200 to-zinc-400 bg-clip-text text-transparent select-none"
        >
          Troy.
        </span>
      </div>

      {/* Right: Actions, Inspector & Switch User PFP Popover */}
      <nav className="flex items-center gap-3.5 text-xs text-zinc-400">
        <button
          onClick={onNewThread}
          className="inline-flex items-center gap-1 hover:text-zinc-100 transition whitespace-nowrap"
        >
          <Plus size={13} />
          New Message
        </button>

        <button
          onClick={onResetSeed}
          className="inline-flex items-center gap-1 hover:text-zinc-100 transition whitespace-nowrap"
        >
          <ArrowClockwise size={13} />
          Reset DB
        </button>

        <Link
          href="/support"
          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border border-white/[0.08] bg-white/[0.03] text-zinc-300 hover:bg-white/[0.07] hover:text-zinc-100 transition whitespace-nowrap"
        >
          <Headset size={13} />
          <span>Support Desk</span>
          {pendingApprovals > 0 && (
            <span className="font-mono text-[10px] px-1.5 rounded-full bg-rose-500/25 border border-rose-500/40 text-rose-200">
              {pendingApprovals}
            </span>
          )}
        </Link>

        <button
          onClick={onToggleInspector}
          className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border transition whitespace-nowrap ${
            inspectorOpen
              ? "border-white/20 bg-white/10 text-zinc-100"
              : "border-white/[0.08] bg-white/[0.03] text-zinc-300 hover:bg-white/[0.07]"
          }`}
        >
          <SidebarSimple size={13} />
          <span>Inspector</span>
          {activeToolsCount > 0 && (
            <span className="font-mono text-[10px] px-1 rounded bg-white/10 text-zinc-200">
              {activeToolsCount}
            </span>
          )}
        </button>

        {/* PFP Switch User Trigger + Popover */}
        <div ref={menuRef} className="relative">
          <button
            type="button"
            onClick={() => setMenuOpen((v) => !v)}
            title={currentPreset ? `Switch user (${currentPreset.name})` : "Switch user"}
            aria-label="Switch user"
            aria-expanded={menuOpen}
            className={`h-8 w-8 rounded-full border flex items-center justify-center transition active:scale-[0.96] ${
              menuOpen
                ? "border-white/45 bg-white/15 text-white"
                : "border-white/[0.14] bg-white/[0.06] text-zinc-200 hover:bg-white/[0.12] hover:border-white/25"
            }`}
          >
            <User size={15} weight="bold" />
          </button>

          <AnimatePresence>
            {menuOpen && (
              <motion.div
                initial={shouldReduceMotion ? false : { opacity: 0, y: 6, scale: 0.98 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={shouldReduceMotion ? undefined : { opacity: 0, y: 4, scale: 0.98 }}
                transition={{ duration: 0.14 }}
                className="absolute right-0 mt-2 w-64 rounded-2xl border border-white/[0.14] bg-white/[0.06] backdrop-blur-2xl shadow-[inset_0_1px_0_rgba(255,255,255,0.14),0_24px_80px_rgba(0,0,0,0.65)] p-1.5 z-40"
              >
                <div className="px-2.5 py-1.5 text-[11px] font-medium text-zinc-300">
                  Switch User
                </div>
                <div className="max-h-72 overflow-y-auto space-y-0.5">
                  {presets.map((p) => {
                    const active = p.email === selectedEmail;
                    return (
                      <button
                        key={p.email}
                        type="button"
                        onClick={() => {
                          onSelectEmail(p.email);
                          setMenuOpen(false);
                        }}
                        className={`w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg text-left transition ${
                          active
                            ? "bg-white/[0.12] text-zinc-100 font-medium"
                            : "text-zinc-300 hover:bg-white/[0.06]"
                        }`}
                      >
                        <div className="min-w-0">
                          <div className="text-xs font-medium truncate">{p.name}</div>
                          <div className={`text-[11px] truncate ${active ? "text-zinc-400" : "text-zinc-500"}`}>
                            {p.label}
                          </div>
                        </div>
                        {active && <Check size={13} weight="bold" className="text-zinc-100 shrink-0" />}
                      </button>
                    );
                  })}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </nav>
    </header>
  );
}
