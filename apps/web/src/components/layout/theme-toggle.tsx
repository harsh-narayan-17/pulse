"use client";

import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { useSyncExternalStore } from "react";

import { cn } from "@/lib/utils";

const subscribe = () => () => {};
/** True only after hydration, so server and first client render agree. */
function useMounted() {
  return useSyncExternalStore(
    subscribe,
    () => true,
    () => false,
  );
}

export function ThemeToggle({ variant = "labelled" }: { variant?: "labelled" | "icon" }) {
  const { resolvedTheme, setTheme } = useTheme();
  const mounted = useMounted();
  const isDark = mounted && resolvedTheme === "dark";
  const Icon = isDark ? Sun : Moon;
  const label = isDark ? "Light" : "Dark";

  return (
    <button
      type="button"
      aria-label={`Switch to ${label.toLowerCase()} theme`}
      onClick={() => setTheme(isDark ? "light" : "dark")}
      className={cn(
        "inline-flex items-center text-on-surface-variant transition-colors hover:text-on-surface",
        variant === "labelled"
          ? "gap-1 rounded border border-hairline bg-card px-2 py-1 text-label-sm"
          : "size-8 justify-center rounded hover:bg-surface-container",
      )}
    >
      <Icon className={variant === "labelled" ? "size-[15px]" : "size-[18px]"} aria-hidden />
      {variant === "labelled" && <span>{label}</span>}
    </button>
  );
}
