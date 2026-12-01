import { documentsApi } from "@/api/documents";
import { useResource } from "@/hooks/useResource";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader } from "@/components/layout/PageHeader";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState, ResourceBoundary } from "@/components/ui/States";
import { DocumentTable } from "@/components/legal/Lists";

export default function DocumentsIndexPage() {
  const docs = useResource((signal) => documentsApi.listAcrossCases({ pageSize: 50 }, signal), [], { subject: "your documents" });

  return (
    <ContentContainer>
      <PageHeader
        eyebrow="Documents"
        title="Every document, across your cases."
        description="Documents belong to cases. Open a case to upload; use this view to find and check processing across all of them."
        actions={
          <ButtonLink to="/cases" size="sm" variant="secondary">
            Open a case
          </ButtonLink>
        }
      />
      <div className="mt-6">
        <ResourceBoundary
          resource={docs}
          loadingLabel="Loading documents"
          isEmpty={(items) => items.length === 0}
          empty={
            <EmptyState
              title="No documents yet"
              description="Upload a judgment, order, contract or notice inside a case to begin."
              action={
                <ButtonLink to="/cases" size="sm">
                  Go to cases
                </ButtonLink>
              }
            />
          }
        >
          {(items) => <DocumentTable documents={items} showCase />}
        </ResourceBoundary>
      </div>
    </ContentContainer>
  );
}
