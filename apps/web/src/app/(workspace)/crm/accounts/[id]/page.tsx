import { CrmDetailView } from "@/features/crm/entity-detail-view";

export default async function AccountDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <CrmDetailView entityKey="account" recordId={id} />;
}
