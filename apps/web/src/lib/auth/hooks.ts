"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";

import { api } from "@/lib/api/client";
import { useHydrationSafe } from "@/lib/api/hydration";
import type { User } from "@/lib/api/types";

export const meQueryKey = ["users", "me"] as const;

export function useMe() {
  return useHydrationSafe(
    useQuery({
      queryKey: meQueryKey,
      queryFn: () => api.get<User>("/users/me"),
      staleTime: 5 * 60_000,
    }),
  );
}

export interface LoginInput {
  email: string;
  password: string;
}

export interface RegisterInput extends LoginInput {
  name: string;
  timezone: string;
}

export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: LoginInput) => api.post<User>("/auth/login", { ...input }),
    onSuccess: (user) => {
      queryClient.clear();
      queryClient.setQueryData(meQueryKey, user);
    },
  });
}

export function useRegister() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: RegisterInput) => api.post<User>("/auth/register", { ...input }),
    onSuccess: (user) => {
      queryClient.clear();
      queryClient.setQueryData(meQueryKey, user);
    },
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  const router = useRouter();
  return useMutation({
    mutationFn: (scope: "this" | "all" = "this") =>
      api.post<void>(scope === "all" ? "/auth/logout-all" : "/auth/logout"),
    onSettled: () => {
      queryClient.clear();
      router.replace("/login");
    },
  });
}

export function useRequestPasswordReset() {
  return useMutation({
    mutationFn: (email: string) => api.post<void>("/auth/password-reset/request", { email }),
  });
}

export function useConfirmPasswordReset() {
  return useMutation({
    mutationFn: (input: { token: string; new_password: string }) =>
      api.post<void>("/auth/password-reset/confirm", { ...input }),
  });
}

export function useVerifyEmail() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (token: string) => api.post<User>("/auth/verify-email", { token }),
    onSuccess: (user) => {
      // Only update the cache if this browser is signed in as that user.
      const current = queryClient.getQueryData<User>(meQueryKey);
      if (current?.id === user.id) queryClient.setQueryData(meQueryKey, user);
    },
  });
}

export function useResendVerification() {
  return useMutation({
    mutationFn: () => api.post<void>("/auth/verify-email/resend"),
  });
}

export function useUpdateProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { name?: string; timezone?: string }) =>
      api.patch<User>("/users/me", input),
    onSuccess: (user, input) => {
      queryClient.setQueryData(meQueryKey, user);
      // A new timezone moves "today": refetch everything that depends on it.
      if (input.timezone) {
        return queryClient.invalidateQueries({
          predicate: (query) => query.queryKey[0] !== "users",
        });
      }
    },
  });
}

/** Change the password while signed in. Other devices are signed out; this one stays. */
export function useChangePassword() {
  return useMutation({
    mutationFn: (input: { current_password: string; new_password: string }) =>
      api.post<void>("/auth/password/change", { ...input }),
  });
}

/** Permanently delete the account after confirming the password. */
export function useDeleteAccount() {
  const queryClient = useQueryClient();
  const router = useRouter();
  return useMutation({
    mutationFn: (password: string) => api.delete<void>("/users/me", { body: { password } }),
    onSuccess: () => {
      queryClient.clear();
      router.replace("/login?account=deleted");
    },
  });
}

/** Browser timezone, used as the default at sign-up. */
export function detectTimezone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  } catch {
    return "UTC";
  }
}
