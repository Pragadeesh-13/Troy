"use client";

import { useEffect, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import { useSession } from "./AuthGate";
import { saveToken } from "@/lib/auth";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { ModelConfigButton } from "./ModelConfigButton";
import { LoadingProgress } from "./LoadingProgress";
import { Check, Columns, Ticket, User } from "@phosphor-icons/react";

export interface TopBarPreset {
  id: number;
  label: string;
  name: string;
  email: string;
}

type DemoCustomer = { customer_id: string; name: string; email?: string };
const base = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").trim().replace(/\/+$/, "");

const VIEW_OPTIONS = [
  { href: "/demo", label: "Split view" },
  { href: "/", label: "Customer chat" },
  { href: "/support", label: "Support desk" },
  { href: "/database", label: "Admin database" },
] as const;

export function TopBar({ onNewChat, newChatDisabled = false }: { onNewChat?: () => void; newChatDisabled?: boolean }) {
  const session = useSession();
  const pathname = usePathname();
  const [customers, setCustomers] = useState<DemoCustomer[]>([]);
  const [switching, setSwitching] = useState<string | null>(null);
  const [error, setError] = useState("");
  const shouldReduceMotion = useReducedMotion();
  const [menuOpen, setMenuOpen] = useState(false);
  const [viewMenuOpen, setViewMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const viewMenuRef = useRef<HTMLDivElement>(null);

  const inIframe = typeof window !== "undefined" && window.self !== window.top;
  const activeViewHref = inIframe ? "/demo" : pathname;

  useEffect(() => {
    function handleOutside(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
      if (viewMenuRef.current && !viewMenuRef.current.contains(e.target as Node)) {
        setViewMenuOpen(false);
      }
    }
    function handleKey(e: KeyboardEvent) {
      if (e.key === "Escape") {
        setMenuOpen(false);
        setViewMenuOpen(false);
      }
    }
    if (menuOpen || viewMenuOpen) {
      document.addEventListener("mousedown", handleOutside);
      document.addEventListener("keydown", handleKey);
    }
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleKey);
    };
  }, [menuOpen, viewMenuOpen]);

  useEffect(() => {
    if (!menuOpen || customers.length > 0) return;
    fetch(`${base}/api/auth/demo-accounts`, { credentials: "omit" })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data?.customers) setCustomers(data.customers);
      })
      .catch(() => {});
  }, [menuOpen, customers.length]);

  async function switchCustomer(customerId: string) {
    setSwitching(customerId);
    setError("");
    try {
      const r = await fetch(`${base}/api/auth/demo`, {
        method: "POST",
        credentials: "omit",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ portal: "customer", customer_id: customerId }),
      });
      if (!r.ok) throw new Error("Unable to switch account.");
      const data = await r.json();
      saveToken(data.token);
      if (typeof window !== "undefined") {
        sessionStorage.setItem("troy_selected_email", data.email);
        window.location.replace("/");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to switch account.");
      setSwitching(null);
    }
  }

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

      {/* Account switcher & controls */}
      <nav className="flex items-center gap-3.5 text-xs text-zinc-400">
        {session?.role === "customer" && onNewChat && (
          <button
            type="button"
            title="New ticket"
            aria-label="New ticket"
            onClick={onNewChat}
            disabled={newChatDisabled}
            className="inline-flex items-center gap-1.5 rounded-full bg-troy-peach px-3.5 py-1.5 text-xs font-semibold text-troy-navy hover:bg-[#ffd5be] active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-troy-peach disabled:opacity-40 disabled:pointer-events-none transition"
          >
            <Ticket size={14} weight="bold" aria-hidden="true" />
            <span>New Ticket</span>
          </button>
        )}
        <ModelConfigButton />
        {/* View Switcher Trigger + Popover */}
        <div ref={viewMenuRef} className="relative">
          <button
            type="button"
            onClick={() => {
              setMenuOpen(false);
              setViewMenuOpen((v) => !v);
            }}
            title="Switch view"
            aria-label="Switch view"
            aria-expanded={viewMenuOpen}
            className={`h-8 w-8 rounded-full border flex items-center justify-center transition active:scale-[0.96] ${
              viewMenuOpen
                ? "border-white/45 bg-white/15 text-white"
                : "border-white/[0.14] bg-white/[0.06] text-zinc-200 hover:bg-white/[0.12] hover:border-white/25"
            }`}
          >
            <Columns size={15} weight="bold" />
          </button>

          <AnimatePresence>
            {viewMenuOpen && (
              <motion.div
                initial={shouldReduceMotion ? false : { opacity: 0, y: 6, scale: 0.98 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={shouldReduceMotion ? undefined : { opacity: 0, y: 4, scale: 0.98 }}
                transition={{ duration: 0.14 }}
                className="absolute right-0 mt-2 w-48 rounded-2xl border border-white/[0.14] bg-[#0e1b2e]/95 backdrop-blur-2xl shadow-[inset_0_1px_0_rgba(255,255,255,0.14),0_24px_80px_rgba(0,0,0,0.75)] p-1.5 z-40"
              >
                <div className="px-2.5 py-1 text-[11px] font-medium text-troy-muted">
                  Switch view
                </div>
                <div className="space-y-0.5">
                  {VIEW_OPTIONS.map((opt) => {
                    const active = activeViewHref === opt.href;
                    return (
                      <a
                        key={opt.href}
                        href={opt.href}
                        target="_top"
                        onClick={(e) => {
                          if (active) {
                            e.preventDefault();
                            setViewMenuOpen(false);
                          }
                        }}
                        className={`flex items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-xs transition ${
                          active
                            ? "bg-troy-peach/15 text-troy-peach font-medium"
                            : "text-troy-text hover:bg-white/[0.07]"
                        }`}
                      >
                        <span>{opt.label}</span>
                        {active && <Check size={13} weight="bold" className="shrink-0" />}
                      </a>
                    );
                  })}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
        {/* Account Switcher Trigger + Popover */}
        <div ref={menuRef} className="relative">
          <button
            type="button"
            onClick={() => {
              setViewMenuOpen(false);
              setMenuOpen((v) => !v);
            }}
            title={session ? `Switch account (${session.name})` : "Switch account"}
            aria-label="Switch account"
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
                className="absolute right-0 mt-2 w-64 rounded-2xl border border-white/[0.14] bg-[#0e1b2e]/95 backdrop-blur-2xl shadow-[inset_0_1px_0_rgba(255,255,255,0.14),0_24px_80px_rgba(0,0,0,0.75)] p-1.5 z-40"
              >
                <div className="px-2.5 py-2 border-b border-white/10 mb-1">
                  <p className="text-sm font-medium text-troy-text truncate">{session?.name}</p>
                  <p className="text-xs text-troy-muted truncate">{session?.email}</p>
                </div>

                <div className="px-2.5 py-1 text-[11px] font-medium text-troy-muted">
                  Switch customer account
                </div>
                <div className="max-h-56 overflow-y-auto space-y-0.5 mb-1">
                  {customers.length === 0 ? (
                    <LoadingProgress label="Loading accounts…" compact className="px-2.5 py-2" />
                  ) : (
                    customers.map((c) => {
                      const active = session?.customer_id === c.customer_id;
                      return (
                        <button
                          key={c.customer_id}
                          type="button"
                          disabled={switching !== null}
                          onClick={() => switchCustomer(c.customer_id)}
                          className={`flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition ${
                            active
                              ? "bg-troy-peach/15 text-troy-peach font-medium"
                              : "text-troy-text hover:bg-white/[0.07]"
                          }`}
                        >
                          <span className="truncate">{c.name}</span>
                          {active && <Check size={13} weight="bold" className="shrink-0" />}
                        </button>
                      );
                    })
                  )}
                </div>

                {error && <p role="alert" className="px-2.5 py-2 text-xs text-rose-300">{error}</p>}
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </nav>
    </header>
  );
}
