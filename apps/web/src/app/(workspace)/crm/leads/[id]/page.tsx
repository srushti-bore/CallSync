import { CrmDetailView } from "@/features/crm/entity-detail-view";

export default async function LeadDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <CrmDetailView entityKey="lead" recordId={id} />;
}
