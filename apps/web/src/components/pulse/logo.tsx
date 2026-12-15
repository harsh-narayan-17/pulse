import { Activity } from "lucide-react";

import { cn } from "@/lib/utils";

const sizes = {
  sm: { box: "size-6 rounded", icon: "size-[15px]" },
  md: { box: "size-7 rounded", icon: "size-[18px]" },
  lg: { box: "size-9 rounded-lg", icon: "size-5" },
};

export function LogoMark({
  size = "md",
  className,
}: {
  size?: keyof typeof sizes;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "flex items-center justify-center bg-primary text-on-primary",
        sizes[size].box,
        className,
      )}
    >
      <Activity className={sizes[size].icon} strokeWidth={2.25} aria-hidden />
    </span>
  );
}
