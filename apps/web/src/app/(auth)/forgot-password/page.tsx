import type { Metadata } from "next";
import { Suspense } from "react";

import { AuthModeSwitcher } from "@/features/auth/auth-card";
import { ForgotPasswordForm } from "@/features/auth/auth-forms";

export const metadata: Metadata = { title: "Reset password" };

export default function Page() {
  return (
    <>
      <AuthModeSwitcher active="forgot" />
      <Suspense>
        <ForgotPasswordForm />
      </Suspense>
    </>
  );
}
