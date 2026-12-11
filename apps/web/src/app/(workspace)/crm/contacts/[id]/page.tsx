import { CrmDetailView } from "@/features/crm/entity-detail-view";

export default async function ContactDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <CrmDetailView entityKey="contact" recordId={id} />;
}
