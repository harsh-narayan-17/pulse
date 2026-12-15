import type { Metadata } from "next";
import { Suspense } from "react";

import { AuthModeSwitcher } from "@/features/auth/auth-card";
import { SignupForm } from "@/features/auth/auth-forms";

export const metadata: Metadata = { title: "Create account" };

export default function Page() {
  return (
    <>
      <AuthModeSwitcher active="signup" />
      <Suspense>
        <SignupForm />
      </Suspense>
    </>
  );
}
