import Link from "next/link";
import type { ReactNode } from "react";

import { Panel } from "@/components/pulse/panel";
import { cn } from "@/lib/utils";

type Mode = "login" | "signup" | "forgot";

const MODES: { mode: Mode; href: string; label: string }[] = [
  { mode: "login", href: "/login", label: "Login" },
  { mode: "signup", href: "/signup", label: "Sign up" },
  { mode: "forgot", href: "/forgot-password", label: "Reset" },
];

/** Stitch's Login | Sign up | Reset switcher, as links (each mode has its own URL). */
export function AuthModeSwitcher({ active, query }: { active?: Mode; query?: string }) {
  return (
    <nav aria-label="Authentication" className="flex justify-center">
      <div className="inline-flex items-center gap-1 rounded border border-hairline bg-surface-container-low p-1">
        {MODES.map(({ mode, href, label }) => (
          <Link
            key={mode}
            href={query ? `${href}?${query}` : href}
            aria-current={mode === active ? "page" : undefined}
            className={cn(
              "rounded-sm border px-3 py-1.5 text-label-sm transition-colors duration-[120ms]",
              mode === active
                ? "border-hairline bg-card text-on-surface dark:bg-surface-container-high"
                : "border-transparent text-on-surface-variant hover:text-on-surface",
            )}
          >
            {label}
          </Link>
        ))}
      </div>
    </nav>
  );
}

export function AuthCard({
  title,
  description,
  children,
}: {
  title: ReactNode;
  description?: ReactNode;
  children: ReactNode;
}) {
  return (
    <Panel className="flex flex-col gap-4 p-6">
      <div className="flex flex-col gap-1">
        <h1 className="text-headline-md text-on-surface">{title}</h1>
        {description && <p className="text-body-sm text-on-surface-variant">{description}</p>}
      </div>
      {children}
    </Panel>
  );
}

/** Only allow same-site relative redirects after sign-in. */
export function safeNext(next: string | null | undefined): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) {
    return "/today";
  }
  return next;
}
