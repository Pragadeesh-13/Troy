"use client";

import { useEffect, useRef, useState } from "react";
import { useSession, signOut } from "./AuthGate";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { ModelConfigButton } from "./ModelConfigButton";
import { SignOut, Ticket, User } from "@phosphor-icons/react";

export interface TopBarPreset {
  id: number;
  label: string;
  name: string;
  email: string;
}

export function TopBar({ onNewChat, newChatDisabled = false }: { onNewChat?: () => void; newChatDisabled?: boolean }) {
  const session = useSession();
  const [signingOut, setSigningOut] = useState(false);
  const [error, setError] = useState("");
  const shouldReduceMotion = useReducedMotion();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);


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

      {/* Account profile menu */}
      <nav className="flex items-center gap-3.5 text-xs text-zinc-400">
        {session?.role === 'customer' && onNewChat && (
          <button type="button" title="New ticket" aria-label="New ticket" onClick={onNewChat} disabled={newChatDisabled}
            className="inline-flex items-center gap-1.5 rounded-full bg-violet-300 px-3.5 py-1.5 text-xs font-semibold text-violet-950 hover:bg-violet-200 active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet-300 disabled:opacity-40 disabled:pointer-events-none transition">
            <Ticket size={14} weight="bold" aria-hidden="true" />
            <span>New Ticket</span>
          </button>
        )}
        <ModelConfigButton />
        {/* PFP Account Trigger + Popover */}
        <div ref={menuRef} className="relative">
          <button
            type="button"
            onClick={() => setMenuOpen((v) => !v)}
            title={session ? `Account (${session.name})` : "Account"}
            aria-label="Account"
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
                  Account
                </div>
                <div className="px-2.5 py-3 border-b border-white/10 mb-1">
                  <p className="text-sm text-troy-text truncate">{session?.name}</p>
                  <p className="text-xs text-troy-muted truncate">{session?.email}</p>
                </div>
                <button
                  type="button"
                  disabled={signingOut}
                  onClick={async () => {
                    setSigningOut(true); setError("");
                    try { await signOut(); } catch { setError("Unable to sign out. Try again."); setSigningOut(false); }
                  }}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-sm text-violet-100 hover:bg-violet-300 hover:text-violet-950 disabled:opacity-50 transition"
                >
                  <SignOut size={16} />{signingOut ? "Signing out…" : "Sign out"}
                </button>
                {error && <p role="alert" className="px-2.5 py-2 text-xs text-rose-300">{error}</p>}
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </nav>
    </header>
  );
}
