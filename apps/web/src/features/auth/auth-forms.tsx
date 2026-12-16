"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { CircleCheck, Mail } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useForm, type FieldValues, type Path, type UseFormSetError } from "react-hook-form";
import type { z } from "zod";

import { FormError, FormField } from "@/components/pulse/form-field";
import { Button } from "@/components/ui/button";
import { ApiError, fieldErrors } from "@/lib/api/client";
import {
  detectTimezone,
  useConfirmPasswordReset,
  useLogin,
  useRegister,
  useRequestPasswordReset,
  useVerifyEmail,
} from "@/lib/auth/hooks";

import { AuthCard, safeNext } from "./auth-card";
import { forgotSchema, loginSchema, resetSchema, signupSchema } from "./schemas";

function errorMessage(error: unknown): string | undefined {
  if (!error) return undefined;
  if (error instanceof ApiError) {
    if (error.code === "validation_error") return undefined; // shown on fields
    return error.message;
  }
  return "Something went wrong. Please try again.";
}

function applyFieldErrors<T extends FieldValues>(error: unknown, setError: UseFormSetError<T>) {
  for (const [field, message] of Object.entries(fieldErrors(error))) {
    setError(field as Path<T>, { message });
  }
}

export function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const login = useLogin();
  const form = useForm<z.infer<typeof loginSchema>>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });

  const onSubmit = form.handleSubmit((values) =>
    login.mutate(values, {
      onSuccess: () => router.replace(safeNext(params.get("next"))),
      onError: (error) => applyFieldErrors(error, form.setError),
    }),
  );

  return (
    <AuthCard title="Welcome back" description="Sign in to your personal workspace.">
      <form onSubmit={onSubmit} className="flex flex-col gap-3" noValidate>
        {params.get("account") === "deleted" && !login.error && (
          <p
            role="status"
            className="rounded border border-hairline bg-surface-container-low px-3 py-2 text-body-sm text-on-surface"
          >
            Your account and all of its data were deleted.
          </p>
        )}
        <FormError>{errorMessage(login.error)}</FormError>
        <FormField
          label="Email"
          type="email"
          inputMode="email"
          autoComplete="email"
          placeholder="you@example.com"
          icon={<Mail />}
          error={form.formState.errors.email?.message}
          {...form.register("email")}
        />
        <FormField
          label="Password"
          type="password"
          autoComplete="current-password"
          placeholder="••••••••"
          labelAction={
            <Link href="/forgot-password" className="text-label-sm text-primary hover:underline">
              Forgot password?
            </Link>
          }
          error={form.formState.errors.password?.message}
          {...form.register("password")}
        />
        <Button type="submit" size="lg" className="mt-1 w-full" disabled={login.isPending}>
          {login.isPending ? "Signing in…" : "Sign in"}
        </Button>
      </form>
    </AuthCard>
  );
}

export function SignupForm() {
  const router = useRouter();
  const register = useRegister();
  const form = useForm<z.infer<typeof signupSchema>>({
    resolver: zodResolver(signupSchema),
    defaultValues: { name: "", email: "", password: "" },
  });

  const onSubmit = form.handleSubmit((values) =>
    register.mutate(
      { ...values, timezone: detectTimezone() },
      {
        onSuccess: () => router.replace("/today"),
        onError: (error) => {
          applyFieldErrors(error, form.setError);
          if (error instanceof ApiError && error.code === "email_taken") {
            form.setError("email", { message: error.message });
          }
        },
      },
    ),
  );

  const formError =
    register.error instanceof ApiError && register.error.code === "email_taken"
      ? undefined
      : errorMessage(register.error);

  return (
    <AuthCard
      title="Create your account"
      description="Start tracking routines and daily tasks calmly."
    >
      <form onSubmit={onSubmit} className="flex flex-col gap-3" noValidate>
        <FormError>{formError}</FormError>
        <FormField
          label="Full name"
          autoComplete="name"
          placeholder="Claire Bennett"
          error={form.formState.errors.name?.message}
          {...form.register("name")}
        />
        <FormField
          label="Email"
          type="email"
          inputMode="email"
          autoComplete="email"
          placeholder="you@example.com"
          error={form.formState.errors.email?.message}
          {...form.register("email")}
        />
        <FormField
          label="Password"
          type="password"
          autoComplete="new-password"
          placeholder="Create a password"
          hint="At least 8 characters."
          error={form.formState.errors.password?.message}
          {...form.register("password")}
        />
        <Button type="submit" size="lg" className="mt-1 w-full" disabled={register.isPending}>
          {register.isPending ? "Creating account…" : "Create account"}
        </Button>
      </form>
    </AuthCard>
  );
}

export function ForgotPasswordForm() {
  const request = useRequestPasswordReset();
  const form = useForm<z.infer<typeof forgotSchema>>({
    resolver: zodResolver(forgotSchema),
    defaultValues: { email: "" },
  });

  return (
    <AuthCard title="Reset password" description="Enter your email and we will send a reset link.">
      <form
        onSubmit={form.handleSubmit(({ email }) => request.mutate(email))}
        className="flex flex-col gap-3"
        noValidate
      >
        <FormError>{errorMessage(request.error)}</FormError>
        <FormField
          label="Email"
          type="email"
          inputMode="email"
          autoComplete="email"
          placeholder="you@example.com"
          error={form.formState.errors.email?.message}
          {...form.register("email")}
        />
        <Button type="submit" size="lg" className="mt-1 w-full" disabled={request.isPending}>
          {request.isPending ? "Sending…" : "Send reset link"}
        </Button>
        {request.isSuccess && (
          <p role="status" className="text-body-sm text-primary">
            If an account exists for that email, a reset link is on its way. Check your inbox.
          </p>
        )}
      </form>
    </AuthCard>
  );
}

export function ResetPasswordForm() {
  const params = useSearchParams();
  const token = params.get("token") ?? "";
  const confirm = useConfirmPasswordReset();
  const form = useForm<z.infer<typeof resetSchema>>({
    resolver: zodResolver(resetSchema),
    defaultValues: { password: "", confirm: "" },
  });

  if (!token) {
    return (
      <AuthCard
        title="Reset link missing"
        description="Open the link from your email, or request a new one."
      >
        <Button asChild size="lg" className="w-full">
          <Link href="/forgot-password">Request a new link</Link>
        </Button>
      </AuthCard>
    );
  }

  if (confirm.isSuccess) {
    return (
      <AuthCard
        title="Password updated"
        description="You've been signed out everywhere. Sign in with your new password."
      >
        <Button asChild size="lg" className="w-full">
          <Link href="/login">Sign in</Link>
        </Button>
      </AuthCard>
    );
  }

  return (
    <AuthCard title="Choose a new password" description="This signs you out on all your devices.">
      <form
        onSubmit={form.handleSubmit(({ password }) =>
          confirm.mutate(
            { token, new_password: password },
            { onError: (error) => applyFieldErrors(error, form.setError) },
          ),
        )}
        className="flex flex-col gap-3"
        noValidate
      >
        <FormError>
          {confirm.error instanceof ApiError && confirm.error.code === "invalid_token" ? (
            <>
              This reset link is invalid or has expired.{" "}
              <Link href="/forgot-password" className="underline">
                Request a new one
              </Link>
              .
            </>
          ) : (
            errorMessage(confirm.error)
          )}
        </FormError>
        <FormField
          label="New password"
          type="password"
          autoComplete="new-password"
          hint="At least 8 characters."
          error={form.formState.errors.password?.message}
          {...form.register("password")}
        />
        <FormField
          label="Confirm password"
          type="password"
          autoComplete="new-password"
          error={form.formState.errors.confirm?.message}
          {...form.register("confirm")}
        />
        <Button type="submit" size="lg" className="mt-1 w-full" disabled={confirm.isPending}>
          {confirm.isPending ? "Saving…" : "Set new password"}
        </Button>
      </form>
    </AuthCard>
  );
}

export function VerifyEmail() {
  const params = useSearchParams();
  const token = params.get("token") ?? "";
  const verify = useVerifyEmail();
  const started = useRef(false);
  const [missing] = useState(!token);

  useEffect(() => {
    if (token && !started.current) {
      started.current = true;
      verify.mutate(token);
    }
  }, [token, verify]);

  if (missing || verify.isError) {
    return (
      <AuthCard
        title="Link invalid or expired"
        description="Sign in and request a new confirmation email from Settings."
      >
        <Button asChild size="lg" className="w-full">
          <Link href="/settings">Go to settings</Link>
        </Button>
      </AuthCard>
    );
  }

  if (verify.isSuccess) {
    return (
      <AuthCard title="Email confirmed" description={`Thanks, ${verify.data.email} is verified.`}>
        <div className="flex items-center gap-2 text-body-sm text-primary">
          <CircleCheck className="size-4" aria-hidden /> You&apos;re all set.
        </div>
        <Button asChild size="lg" className="w-full">
          <Link href="/today">Continue to Pulse</Link>
        </Button>
      </AuthCard>
    );
  }

  return (
    <AuthCard title="Confirming your email…" description="This only takes a moment.">
      {null}
    </AuthCard>
  );
}
