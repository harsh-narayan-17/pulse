import { LogoMark } from "@/components/pulse/logo";

export default function AuthLayout({ children }: LayoutProps<"/">) {
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center px-4 py-8">
      <div className="flex w-full max-w-sm flex-col gap-6">
        <div className="flex flex-col items-center gap-2 text-center">
          <LogoMark size="lg" />
          <span className="text-headline-md text-on-surface">Pulse</span>
        </div>
        {children}
      </div>
    </main>
  );
}
