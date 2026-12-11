import { RecordingDetailClient } from "@/features/recordings/recording-detail-client";

export default async function RecordingDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <RecordingDetailClient recordingId={id} />;
}
