import type { Metadata } from "next";
import { Suspense } from "react";

import { AuthModeSwitcher } from "@/features/auth/auth-card";
import { LoginForm } from "@/features/auth/auth-forms";

export const metadata: Metadata = { title: "Sign in" };

export default function Page() {
  return (
    <>
      <AuthModeSwitcher active="login" />
      <Suspense>
        <LoginForm />
      </Suspense>
    </>
  );
}
