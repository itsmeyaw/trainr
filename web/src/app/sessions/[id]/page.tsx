import { Suspense } from "react";
import { SessionView } from "@/components/session-view";

export default function Page({ params }: PageProps<"/sessions/[id]">) {
  return (
    <Suspense fallback={<p className="text-muted-foreground">Loading…</p>}>
      {params.then(({ id }) => (
        <SessionView id={id} />
      ))}
    </Suspense>
  );
}
