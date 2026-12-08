"use client";

import { Brain, Wrench, UserCircle, SignIn, EnvelopeSimple, Key, LockOpen, ShieldCheck, CreditCard, Receipt, Package, Truck, ArrowCounterClockwise, CalendarCheck, ChatCircleDots, SlidersHorizontal, MagnifyingGlass, FileText, Trash, ArrowsClockwise, type Icon as PhosphorIcon } from '@phosphor-icons/react';

export function statusIcon(label: string) {
  if (/suggested repl|feedback|complaint/i.test(label)) return ChatCircleDots;
  if (/password reset|email address|invoice.*send/i.test(label)) return EnvelopeSimple;
  if (/verification code|two-factor/i.test(label)) return Key;
  if (/unlock/i.test(label)) return LockOpen;
  if (/sign-in activity|login attempt|sign-in session/i.test(label)) return SignIn;
  if (/security|securing|privacy/i.test(label)) return ShieldCheck;
  if (/permission|subscription plan/i.test(label)) return SlidersHorizontal;
  if (/account details/i.test(label)) return UserCircle;
  if (/deletion/i.test(label)) return Trash;
  if (/refund|return|warranty/i.test(label)) return ArrowCounterClockwise;
  if (/invoice/i.test(label)) return Receipt;
  if (/billing|payment|subscription|compensation/i.test(label)) return CreditCard;
  if (/shipment|delivery address/i.test(label)) return Truck;
  if (/order|product/i.test(label) && !/demo/i.test(label)) return Package;
  if (/scheduling|demo/i.test(label)) return CalendarCheck;
  if (/synchroniz|resync/i.test(label)) return ArrowsClockwise;
  if (/history|records|logs/i.test(label)) return FileText;
  if (/search|reviewing your request/i.test(label)) return MagnifyingGlass;
  return /thinking|classif|investigat|analyz|respond|compos|reason/i.test(label) ? Brain : Wrench;
}

export function ThinkingIndicator({ label = 'Thinking', icon, dots = false, bold = false }: { label?: string; icon?: PhosphorIcon; dots?: boolean; bold?: boolean }) {
  const Icon = icon ?? statusIcon(label);
  const clean = label.trim().replace(/[.\u2026]+$/, "");
  const text = /^investigating(?: issue)?$/i.test(clean) ? "Investigating" : /^thinking$/i.test(clean) ? "Thinking" : clean;
  return (
    <div role="status" aria-live="polite" aria-atomic="true" className={`relative grid w-fit py-1 text-sm ${bold ? "font-bold" : ""}`}>
      <span className="col-start-1 row-start-1 flex items-center gap-2 text-zinc-300">
        <Icon size={16} aria-hidden="true" className="shrink-0 text-zinc-300" />
        <span>{text}{dots && <span aria-hidden="true" className="troy-review-dots"><span>.</span><span>.</span><span>.</span></span>}</span>
      </span>
      <span aria-hidden="true" className="troy-activity-shimmer pointer-events-none col-start-1 row-start-1 flex items-center gap-2">
        <Icon size={16} className="shrink-0 text-zinc-300" />
        <span>{text}{dots && <span aria-hidden="true" className="troy-review-dots"><span>.</span><span>.</span><span>.</span></span>}</span>
      </span>
    </div>
  );
}
