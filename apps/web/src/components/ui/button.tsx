import { cva, type VariantProps } from "class-variance-authority";
import { Slot } from "radix-ui";
import * as React from "react";

import { cn } from "@/lib/utils";

/** Buttons from the Stitch sticker sheet: primary, secondary (hairline), ghost, icon. */
const buttonVariants = cva(
  "inline-flex shrink-0 items-center justify-center gap-2 rounded whitespace-nowrap transition-colors duration-[120ms] ease-out outline-none select-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        primary: "bg-primary text-on-primary hover:bg-primary-container dark:hover:bg-primary/85",
        secondary: "border border-hairline bg-card text-on-surface hover:bg-surface-container-low",
        ghost: "text-on-surface-variant hover:bg-surface-container hover:text-on-surface",
        destructive: "bg-error text-on-error hover:bg-error/90",
        link: "text-primary underline-offset-4 hover:underline",
      },
      size: {
        default: "px-3 py-2 text-label-lg [&_svg:not([class*='size-'])]:size-[18px]",
        lg: "px-4 py-2 text-label-lg [&_svg:not([class*='size-'])]:size-[18px]",
        sm: "gap-1 px-2 py-1 text-label-sm [&_svg:not([class*='size-'])]:size-[15px]",
        icon: "size-8 [&_svg:not([class*='size-'])]:size-[18px]",
        "icon-sm": "p-1 [&_svg:not([class*='size-'])]:size-4",
      },
    },
    defaultVariants: { variant: "primary", size: "default" },
  },
);

function Button({
  className,
  variant,
  size,
  asChild = false,
  ...props
}: React.ComponentProps<"button"> & VariantProps<typeof buttonVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot.Root : "button";
  return (
    <Comp
      data-slot="button"
      className={cn(buttonVariants({ variant, size }), className)}
      {...props}
    />
  );
}

export { Button, buttonVariants };
