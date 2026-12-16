"use client";

import { LogOut, Settings, UserCog } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { type ReactNode, useEffect } from "react";

import { LogoMark } from "@/components/pulse/logo";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/api/client";
import type { User } from "@/lib/api/types";
import { useLogout, useMe } from "@/lib/auth/hooks";
import { cn } from "@/lib/utils";

import { isActive, pageTitle, PRIMARY_NAV, SETTINGS_NAV } from "./nav-items";
import { ThemeToggle } from "./theme-toggle";
import { UserAvatar } from "./user-avatar";

/**
 * Authenticated app chrome: 240px sidebar on desktop; sticky top bar, bottom tab bar
 * and room for a floating action button on mobile.
 */
export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const me = useMe();

  const unauthenticated = me.error instanceof ApiError && me.error.isUnauthorized;
  useEffect(() => {
    if (unauthenticated) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [unauthenticated, pathname, router]);

  const user = me.data;

  return (
    <div className="flex min-h-dvh flex-col lg:flex-row">
      <Sidebar pathname={pathname} user={user} />
      <MobileHeader pathname={pathname} user={user} />
      <main className="min-w-0 flex-1 pb-24 lg:pb-8">
        {user ? (
          children
        ) : me.isError && !unauthenticated ? (
          <div className="mx-auto max-w-md px-4 py-16 text-center text-body-md text-on-surface-variant">
            Pulse couldn&apos;t load your account.{" "}
            <button className="text-primary underline" onClick={() => me.refetch()}>
              Try again
            </button>
          </div>
        ) : (
          <ShellSkeleton />
        )}
      </main>
      <BottomNav pathname={pathname} />
    </div>
  );
}

function Sidebar({ pathname, user }: { pathname: string; user?: User }) {
  return (
    <aside className="sticky top-0 hidden h-dvh w-60 shrink-0 flex-col justify-between border-r border-hairline bg-surface-container-low p-4 lg:flex">
      <div className="flex flex-col gap-6">
        <Link
          href="/today"
          className="flex items-center gap-2 rounded px-2 py-1 focus-visible:outline-2 focus-visible:outline-primary"
        >
          <LogoMark />
          <span className="text-title-sm tracking-tight text-on-surface">Pulse</span>
        </Link>
        <nav aria-label="Primary navigation" className="flex flex-col gap-1">
          {[...PRIMARY_NAV, SETTINGS_NAV].map((item) => {
            const active = isActive(pathname, item.href);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex items-center gap-3 rounded px-3 py-2 text-label-lg transition-colors duration-[120ms]",
                  active
                    ? "bg-secondary-container text-on-secondary-container"
                    : "text-on-surface-variant hover:bg-surface-container hover:text-on-surface",
                )}
              >
                <Icon className="size-[18px]" strokeWidth={active ? 2.25 : 1.75} aria-hidden />
                {item.label}
              </Link>
            );
          })}
        </nav>
      </div>
      <div className="flex flex-col gap-2 border-t border-hairline pt-4">
        {user ? (
          <UserMenu user={user} align="start" side="top">
            <button className="flex items-center gap-3 rounded px-2 py-1 text-left hover:bg-surface-container">
              <UserAvatar name={user.name} />
              <span className="flex min-w-0 flex-col">
                <span className="truncate text-label-lg text-on-surface">{user.name}</span>
                <span className="truncate text-label-sm text-on-surface-variant">{user.email}</span>
              </span>
            </button>
          </UserMenu>
        ) : (
          <div className="flex items-center gap-3 px-2 py-1">
            <Skeleton className="size-8 rounded-full" />
            <Skeleton className="h-3.5 w-28" />
          </div>
        )}
        <div className="flex items-center justify-between px-2 pt-1">
          <Link
            href="/settings"
            className="inline-flex items-center gap-1 text-label-sm text-on-surface-variant hover:text-on-surface"
          >
            <UserCog className="size-4" aria-hidden />
            Account
          </Link>
          <ThemeToggle />
        </div>
      </div>
    </aside>
  );
}

function MobileHeader({ pathname, user }: { pathname: string; user?: User }) {
  return (
    <header className="sticky top-0 z-20 flex items-center justify-between border-b border-hairline bg-surface/95 px-4 py-3 backdrop-blur-sm lg:hidden">
      <Link href="/today" className="flex items-center gap-2">
        <LogoMark size="sm" />
        <span className="text-title-sm text-on-surface">{pageTitle(pathname)}</span>
      </Link>
      <div className="flex items-center gap-2">
        <ThemeToggle variant="icon" />
        {user && (
          <UserMenu user={user} align="end" side="bottom">
            <button aria-label="Account menu" className="rounded-full">
              <UserAvatar name={user.name} size="sm" />
            </button>
          </UserMenu>
        )}
      </div>
    </header>
  );
}

function BottomNav({ pathname }: { pathname: string }) {
  return (
    <nav
      aria-label="Mobile navigation"
      className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-4 border-t border-hairline bg-card px-2 pt-1 pb-[max(4px,env(safe-area-inset-bottom))] lg:hidden"
    >
      {PRIMARY_NAV.map((item) => {
        const active = isActive(pathname, item.href);
        const Icon = item.icon;
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex min-h-12 flex-col items-center justify-center gap-0.5 py-1 text-label-sm",
              active ? "text-primary" : "text-on-surface-variant",
            )}
          >
            <Icon className="size-5" strokeWidth={active ? 2.25 : 1.75} aria-hidden />
            {item.shortLabel ?? item.label}
          </Link>
        );
      })}
    </nav>
  );
}

function UserMenu({
  user,
  children,
  align,
  side,
}: {
  user: User;
  children: ReactNode;
  align: "start" | "end";
  side: "top" | "bottom";
}) {
  const logout = useLogout();
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>{children}</DropdownMenuTrigger>
      <DropdownMenuContent align={align} side={side} className="w-56">
        <DropdownMenuLabel className="flex flex-col">
          <span className="truncate text-label-lg text-on-surface">{user.name}</span>
          <span className="truncate text-label-sm font-normal text-on-surface-variant">
            {user.email}
          </span>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild>
          <Link href="/settings">
            <Settings /> Settings
          </Link>
        </DropdownMenuItem>
        <DropdownMenuItem onSelect={() => logout.mutate("this")}>
          <LogOut /> Sign out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

function ShellSkeleton() {
  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-8 px-4 py-6 lg:px-8 lg:py-8">
      <div className="flex flex-col gap-2">
        <Skeleton className="h-3 w-24" />
        <Skeleton className="h-8 w-64" />
      </div>
      <Skeleton className="h-24 w-full rounded-lg" />
      <div className="grid gap-8 lg:grid-cols-2">
        <Skeleton className="h-64 rounded-lg" />
        <Skeleton className="h-64 rounded-lg" />
      </div>
    </div>
  );
}

/** Floating add button, mobile only (Stitch: bottom-right above the tab bar). */
export function MobileFab({
  label,
  onClick,
  icon,
}: {
  label: string;
  onClick: () => void;
  icon: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      onClick={onClick}
      className="fixed right-4 bottom-20 z-30 flex size-12 items-center justify-center rounded-full bg-primary text-on-primary shadow-md lg:hidden [&_svg]:size-[22px]"
    >
      {icon}
    </button>
  );
}

/** Standard page container: centred column with the design's padding. */
export function PageContainer({
  children,
  width = "5xl",
  className,
}: {
  children: ReactNode;
  width?: "4xl" | "5xl";
  className?: string;
}) {
  return (
    <div
      className={cn(
        "mx-auto flex flex-col gap-8 px-4 py-6 lg:px-8 lg:py-8",
        width === "4xl" ? "max-w-4xl" : "max-w-5xl",
        className,
      )}
    >
      {children}
    </div>
  );
}
