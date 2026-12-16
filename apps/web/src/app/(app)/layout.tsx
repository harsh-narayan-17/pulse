import { AppShell } from "@/components/layout/app-shell";
import { DemoStoreProvider } from "@/features/demo/store";

export default function AppLayout({ children }: LayoutProps<"/">) {
  return (
    <AppShell>
      <DemoStoreProvider>{children}</DemoStoreProvider>
    </AppShell>
  );
}
