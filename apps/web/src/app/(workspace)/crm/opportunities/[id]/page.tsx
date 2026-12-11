import { OpportunityDetailClient } from "@/features/crm/opportunity-detail-client";

export default async function OpportunityDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <OpportunityDetailClient opportunityId={id} />;
}
