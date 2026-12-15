import {
  CalendarDays,
  ChartColumn,
  type LucideIcon,
  Repeat,
  Settings,
  SquareCheck,
} from "lucide-react";

export interface NavItem {
  href: string;
  label: string;
  /** Shorter label for the mobile bottom bar. */
  shortLabel?: string;
  icon: LucideIcon;
}

export const PRIMARY_NAV: NavItem[] = [
  { href: "/today", label: "Today", icon: CalendarDays },
  { href: "/tasks", label: "Tasks", icon: SquareCheck },
  { href: "/routines", label: "Routines", icon: Repeat },
  {
    href: "/statistics",
    label: "Statistics",
    shortLabel: "Stats",
    icon: ChartColumn,
  },
];

export const SETTINGS_NAV: NavItem = {
  href: "/settings",
  label: "Settings",
  icon: Settings,
};

export function isActive(pathname: string, href: string) {
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function pageTitle(pathname: string) {
  return (
    [...PRIMARY_NAV, SETTINGS_NAV].find((item) => isActive(pathname, item.href))?.label ?? "Pulse"
  );
}
