"use client";

import { Check } from "lucide-react";
import type { ReactNode } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { PLAN_SWITCH_AVAILABLE, useSetPlan } from "@/features/routines/api";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

/**
 * "Pulse Premium" upsell modal. Payments are post-launch: in production, upgrading
 * just informs; in development it switches the plan so Premium can be tried.
 */
export function UpgradeDialog({
  open,
  onOpenChange,
  title,
  description,
  benefits,
  dismissLabel = "Not now",
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description: ReactNode;
  benefits?: string[];
  dismissLabel?: string;
}) {
  const setPlan = useSetPlan();
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <span className="font-mono text-mono-sm tracking-wider text-primary uppercase">
            Pulse Premium
          </span>
          <DialogTitle>{title}</DialogTitle>
        </DialogHeader>
        <div className="flex flex-col gap-3 py-4">
          <DialogDescription className="text-body-md">{description}</DialogDescription>
          {benefits && (
            <ul className="flex flex-col gap-2 text-body-sm text-on-surface">
              {benefits.map((benefit) => (
                <li key={benefit} className="flex items-center gap-2">
                  <Check className="size-4 text-primary" aria-hidden />
                  {benefit}
                </li>
              ))}
            </ul>
          )}
        </div>
        <DialogFooter>
          <DialogClose asChild>
            <Button variant="secondary" size="lg">
              {dismissLabel}
            </Button>
          </DialogClose>
          <Button
            size="lg"
            disabled={setPlan.isPending}
            onClick={() => {
              if (!PLAN_SWITCH_AVAILABLE) {
                onOpenChange(false);
                toast("Premium is coming soon", {
                  description: "Upgrades open after launch. Your Free plan keeps working as is.",
                });
                return;
              }
              setPlan.mutate("premium", {
                onSuccess: () => {
                  onOpenChange(false);
                  toast.success("Premium is on", {
                    description: "Development mode: switched without payment.",
                  });
                },
                onError: () => toast.error("Couldn't switch plan. Please try again."),
              });
            }}
          >
            {PLAN_SWITCH_AVAILABLE ? "Switch to Premium (dev)" : "Upgrade to Premium"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
