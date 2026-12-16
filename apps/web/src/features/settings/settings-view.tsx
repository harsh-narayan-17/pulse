"use client";

import { LogOut, MailCheck, Monitor, Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { useMemo, useState, useSyncExternalStore } from "react";
import { toast } from "sonner";

import { PageContainer } from "@/components/layout/app-shell";
import { FormError, inputClass, selectClass } from "@/components/pulse/form-field";
import { PageHeader } from "@/components/pulse/page-header";
import { ListSkeleton } from "@/components/pulse/states";
import { Panel } from "@/components/pulse/panel";
import { Pill } from "@/components/pulse/pill";
import { SegmentedTabs } from "@/components/pulse/segmented-tabs";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { ApiError, fieldErrors } from "@/lib/api/client";
import type { User } from "@/lib/api/types";
import { useLogout, useMe, useResendVerification, useUpdateProfile } from "@/lib/auth/hooks";
import { cn } from "@/lib/utils";

export function SettingsView() {
  const { data: user } = useMe();
  if (!user) {
    return (
      <PageContainer width="4xl">
        <PageHeader
          title="Settings"
          description="Manage your profile, preferences, and sessions."
        />
        <ListSkeleton rows={3} />
      </PageContainer>
    );
  }
  return (
    <PageContainer width="4xl">
      <PageHeader title="Settings" description="Manage your profile, preferences, and sessions." />
      {/* Keyed so the form resets when the saved profile changes. */}
      <ProfileSection key={`${user.name}|${user.timezone}`} user={user} />
      <AppearanceSection />
      <PlanSection />
      <SessionsSection />
    </PageContainer>
  );
}

function Section({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: React.ReactNode;
}) {
  return (
    <section className="grid grid-cols-1 gap-4 md:grid-cols-[220px_1fr] md:gap-8">
      <div className="flex flex-col gap-1">
        <h2 className="text-title-sm text-on-surface">{title}</h2>
        {description && <p className="text-body-sm text-on-surface-variant">{description}</p>}
      </div>
      <Panel className="flex flex-col gap-4 p-4 md:p-6">{children}</Panel>
    </section>
  );
}

function timezoneOptions(current: string) {
  let zones: string[] = [];
  try {
    zones = Intl.supportedValuesOf("timeZone");
  } catch {
    zones = [];
  }
  if (!zones.includes(current)) zones = [current, ...zones];
  if (!zones.includes("UTC")) zones = ["UTC", ...zones];
  return zones;
}

function ProfileSection({ user }: { user: User }) {
  const update = useUpdateProfile();
  const resend = useResendVerification();
  const [name, setName] = useState(user.name);
  const [timezone, setTimezone] = useState(user.timezone);
  const zones = useMemo(() => timezoneOptions(user.timezone), [user.timezone]);
  const errors = fieldErrors(update.error);
  const dirty = name.trim() !== user.name || timezone !== user.timezone;

  return (
    <Section title="Profile" description="Your timezone decides when your day starts and ends.">
      <form
        className="flex flex-col gap-4"
        onSubmit={(event) => {
          event.preventDefault();
          if (!name.trim()) return;
          const patch: { name?: string; timezone?: string } = {};
          if (name.trim() !== user.name) patch.name = name.trim();
          if (timezone !== user.timezone) patch.timezone = timezone;
          update.mutate(patch, {
            onSuccess: () => toast.success("Profile saved"),
          });
        }}
      >
        <FormError>
          {update.error instanceof ApiError && update.error.code !== "validation_error"
            ? update.error.message
            : undefined}
        </FormError>
        <label className="flex flex-col gap-1 text-label-lg text-on-surface">
          Name
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={100}
            autoComplete="name"
            aria-invalid={!name.trim() || errors.name ? true : undefined}
            className={inputClass}
          />
          {(errors.name || !name.trim()) && (
            <span className="text-body-sm font-normal text-error">
              {errors.name ?? "Enter your name."}
            </span>
          )}
        </label>

        <div className="flex flex-col gap-1">
          <span className="text-label-lg text-on-surface">Email</span>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-body-md text-on-surface">{user.email}</span>
            {user.email_verified ? (
              <Pill tone="accent" round>
                Verified
              </Pill>
            ) : (
              <>
                <Pill tone="warning" round>
                  Not verified
                </Pill>
                <Button
                  type="button"
                  variant="link"
                  size="sm"
                  className="px-0"
                  disabled={resend.isPending || resend.isSuccess}
                  onClick={() =>
                    resend.mutate(undefined, {
                      onSuccess: () => toast.success("Confirmation email sent"),
                      onError: (error) =>
                        toast.error(
                          error instanceof ApiError ? error.message : "Couldn't send the email.",
                        ),
                    })
                  }
                >
                  <MailCheck /> {resend.isSuccess ? "Email sent" : "Resend confirmation"}
                </Button>
              </>
            )}
          </div>
        </div>

        <label className="flex flex-col gap-1 text-label-lg text-on-surface">
          Timezone
          <select
            aria-label="Timezone"
            value={timezone}
            onChange={(e) => setTimezone(e.target.value)}
            className={selectClass}
          >
            {zones.map((zone) => (
              <option key={zone} value={zone}>
                {zone.replaceAll("_", " ")}
              </option>
            ))}
          </select>
          {errors.timezone && (
            <span className="text-body-sm font-normal text-error">{errors.timezone}</span>
          )}
        </label>

        <div className="flex justify-end gap-2 border-t border-hairline pt-4">
          <Button
            type="button"
            variant="secondary"
            size="lg"
            disabled={!dirty || update.isPending}
            onClick={() => {
              setName(user.name);
              setTimezone(user.timezone);
              update.reset();
            }}
          >
            Discard
          </Button>
          <Button type="submit" size="lg" disabled={!dirty || !name.trim() || update.isPending}>
            {update.isPending ? "Saving…" : "Save changes"}
          </Button>
        </div>
      </form>
    </Section>
  );
}

const subscribe = () => () => {};

function AppearanceSection() {
  const { theme, setTheme } = useTheme();
  const mounted = useSyncExternalStore(
    subscribe,
    () => true,
    () => false,
  );
  return (
    <Section title="Appearance" description="System follows your device setting.">
      <div className="flex items-center justify-between gap-4">
        <span className="text-body-md text-on-surface">Theme</span>
        <SegmentedTabs
          label="Theme"
          value={(mounted ? theme : "system") as "light" | "dark" | "system"}
          onChange={setTheme}
          size="sm"
          options={[
            {
              value: "light",
              label: "Light",
              icon: <Sun className="size-3.5" aria-hidden />,
            },
            {
              value: "dark",
              label: "Dark",
              icon: <Moon className="size-3.5" aria-hidden />,
            },
            {
              value: "system",
              label: "System",
              icon: <Monitor className="size-3.5" aria-hidden />,
            },
          ]}
        />
      </div>
    </Section>
  );
}

function PlanSection() {
  return (
    <Section title="Plan">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-col gap-1">
          <span className="flex items-center gap-2 text-body-md text-on-surface">
            Pulse Free <Pill round>Current plan</Pill>
          </span>
          <span className="text-body-sm text-on-surface-variant">
            One routine with unlimited activities, and full task management.
          </span>
        </div>
        <span className={cn("font-mono text-mono-sm text-on-surface-variant")}>
          Premium · coming soon
        </span>
      </div>
    </Section>
  );
}

function SessionsSection() {
  const logout = useLogout();
  return (
    <Section
      title="Sessions"
      description="Signing out everywhere also ends sessions on your other devices."
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:justify-end">
        <Button
          variant="secondary"
          size="lg"
          disabled={logout.isPending}
          onClick={() => logout.mutate("this")}
        >
          <LogOut /> Sign out
        </Button>
        <AlertDialog>
          <AlertDialogTrigger asChild>
            <Button
              variant="secondary"
              size="lg"
              className="text-error"
              disabled={logout.isPending}
            >
              Sign out everywhere
            </Button>
          </AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>Sign out of all devices?</AlertDialogTitle>
              <AlertDialogDescription>
                Every session ends, including this one. You&apos;ll need to sign in again.
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>Cancel</AlertDialogCancel>
              <AlertDialogAction variant="destructive" onClick={() => logout.mutate("all")}>
                Sign out everywhere
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </div>
    </Section>
  );
}
