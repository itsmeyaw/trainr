import { Suspense } from "react";
import { AppHeader } from "@/components/app-header";
import { CaseJobView } from "@/components/case-job-view";

export default function Page({ params }: PageProps<"/cases/jobs/[id]">) {
  return (
    <Suspense
      fallback={
        <>
          <AppHeader tab="generate" />
          <p className="px-6 py-8 text-muted-foreground">Loading…</p>
        </>
      }
    >
      {params.then(({ id }) => (
        <CaseJobView id={id} />
      ))}
    </Suspense>
  );
}
