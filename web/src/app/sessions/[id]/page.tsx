import { Suspense } from "react";
import { AppHeader } from "@/components/app-header";
import { SessionView } from "@/components/session-view";

export default function Page({ params }: PageProps<"/sessions/[id]">) {
  return (
    <Suspense
      fallback={
        <>
          <AppHeader />
          <p className="px-6 py-8 text-muted-foreground">Loading…</p>
        </>
      }
    >
      {params.then(({ id }) => (
        <SessionView key={id} id={id} />
      ))}
    </Suspense>
  );
}
