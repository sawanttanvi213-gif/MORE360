import { Suspense } from "react";
import { Shell } from "@/components/shell";
import { Loading } from "@/components/ui/layout";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return <Shell><Suspense fallback={<Loading />}>{children}</Suspense></Shell>;
}
