import { IntelligenceWorkspace } from "@/features/intelligence/intelligence-workspace";

export default async function RecordingIntelligencePage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <IntelligenceWorkspace recordingId={id} />;
}
