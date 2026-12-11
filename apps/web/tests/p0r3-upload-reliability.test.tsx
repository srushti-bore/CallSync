import { createHash } from "node:crypto";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import RecordingsListPage from "@/app/(workspace)/calls/recordings/page";
import {
  classifyUploadConflict,
  clearUploadAttempt,
  computeBlobSha256Hex,
  getOrCreateUploadAttempt,
  saveUploadAttempt,
} from "@/features/recordings/upload";
import { OrganizationSessionProvider } from "@/lib/organization-context/provider";
import type { MeResponse } from "@/types/api";

vi.mock("next/navigation", () => ({
  usePathname: () => "/calls/recordings",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
}));

const uploadUser: MeResponse = {
  user_id: "user-1",
  email: "rep@acme.in",
  full_name: "Rep User",
  active_organization_id: "11111111-1111-1111-1111-111111111111",
  active_role: "admin",
  active_scope: "organization",
  permissions: ["recordings:read", "recordings:upload"],
  memberships: [
    {
      organization_id: "11111111-1111-1111-1111-111111111111",
      organization_name: "Org Alpha",
      organization_slug: "org-alpha",
      role_name: "admin",
      scope: "organization",
      status: "active",
    },
    {
      organization_id: "22222222-2222-2222-2222-222222222222",
      organization_name: "Org Beta",
      organization_slug: "org-beta",
      role_name: "admin",
      scope: "organization",
      status: "active",
    },
  ],
};

function makeAudioFile(sizeBytes: number, name = "call-sample.mp3", lastModified = 1700000000000) {
  const bytes = new Uint8Array(sizeBytes);
  for (let i = 0; i < sizeBytes; i += 1) bytes[i] = (i * 31) % 256;
  return new File([bytes], name, { type: "audio/mpeg", lastModified });
}

describe("P0-R3 Stage D (F-04): Recording Upload Idempotency, Resume & Re-Upload", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
    clearUploadAttempt("11111111-1111-1111-1111-111111111111", "call-sample.mp3:1500000:1700000000000");
    clearUploadAttempt("11111111-1111-1111-1111-111111111111", "call-sample.mp3:2048:1700000000000");
    clearUploadAttempt("22222222-2222-2222-2222-222222222222", "call-sample.mp3:2048:1700000000000");
    vi.restoreAllMocks();
  });

  it("computes bit-exact SHA-256 incrementally via Blob.slice without allocating full contiguous ArrayBuffer", async () => {
    const rawBytes = new Uint8Array(1_500_000);
    for (let i = 0; i < rawBytes.length; i += 1) rawBytes[i] = (i * 31) % 256;
    const file = new File([rawBytes], "call-sample.mp3", {
      type: "audio/mpeg",
      lastModified: 1700000000000,
    });
    const sliceSpy = vi.spyOn(file, "slice");
    const expected = createHash("sha256").update(rawBytes).digest("hex");

    const actual = await computeBlobSha256Hex(file, 1_048_576);
    expect(actual).toBe(expected);
    expect(sliceSpy).toHaveBeenCalledTimes(2);
    expect(sliceSpy).toHaveBeenNthCalledWith(1, 0, 1_048_576);
    expect(sliceSpy).toHaveBeenNthCalledWith(2, 1_048_576, 1_500_000);
  });

  it("F-04 #1 & #7: same interrupted attempt reuses client_upload_id and resumes from unconfirmed chunk", async () => {
    const file = makeAudioFile(1_500_000); // 2 chunks at 1 MiB
    const seenClientIds: string[] = [];
    const uploadedChunkIndexes: number[] = [];
    let failSecondChunkOnce = true;

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url === "/api/proxy/recordings?limit=50&offset=0") {
          return new Response("[]", { status: 200 });
        }
        if (url === "/api/proxy/recordings/upload-sessions") {
          const body = JSON.parse(String(init?.body ?? "{}")) as { client_upload_id: string };
          seenClientIds.push(body.client_upload_id);
          return new Response(
            JSON.stringify({
              session_id: "sess-1",
              recording_id: "rec-1",
              chunk_size_bytes: 1_048_576,
              total_chunks: 2,
              lifecycle_state: "uploading",
              expires_at: new Date(Date.now() + 3_600_000).toISOString(),
            }),
            { status: 200 }
          );
        }
        if (url.includes("/chunks/")) {
          const idx = Number(url.split("/chunks/")[1]);
          uploadedChunkIndexes.push(idx);
          if (idx === 1 && failSecondChunkOnce) {
            failSecondChunkOnce = false;
            return new Response(
              JSON.stringify({ error: { message: "Temporary gateway drop" } }),
              { status: 503 }
            );
          }
          return new Response(JSON.stringify({ chunk_index: idx }), { status: 200 });
        }
        if (url.endsWith("/complete")) {
          return new Response(JSON.stringify({ recording_id: "rec-1", job_run_id: "job-1" }), {
            status: 200,
          });
        }
        return new Response("{}", { status: 404 });
      })
    );

    render(
      <OrganizationSessionProvider initialUser={uploadUser}>
        <RecordingsListPage />
      </OrganizationSessionProvider>
    );

    fireEvent.click(screen.getByRole("button", { name: /Manual Audio Import/i }));
    const fileInput = screen.getByLabelText(/Audio File/i) as HTMLInputElement;
    fireEvent.change(fileInput, { target: { files: [file] } });
    fireEvent.submit(fileInput.closest("form")!);

    expect((await screen.findAllByText(/Temporary gateway drop/i)).length).toBeGreaterThanOrEqual(1);
    expect(uploadedChunkIndexes).toEqual([0, 1]);

    // Retry same attempt -> MUST reuse identical client_upload_id AND skip already-confirmed chunk 0
    fireEvent.submit(fileInput.closest("form")!);
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());

    expect(seenClientIds).toHaveLength(2);
    expect(seenClientIds[0]).toBe(seenClientIds[1]);
    expect(uploadedChunkIndexes).toEqual([0, 1, 1]); // chunk 0 skipped on resume!
  });

  it("F-04 #2, #3 & #5: intentional re-upload after completion or deletion uses a distinct client_upload_id", async () => {
    const file = makeAudioFile(2048);
    const seenClientIds: string[] = [];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url === "/api/proxy/recordings?limit=50&offset=0") {
          return new Response("[]", { status: 200 });
        }
        if (url === "/api/proxy/recordings/upload-sessions") {
          const body = JSON.parse(String(init?.body ?? "{}")) as { client_upload_id: string };
          seenClientIds.push(body.client_upload_id);
          return new Response(
            JSON.stringify({
              session_id: `sess-${seenClientIds.length}`,
              recording_id: `rec-${seenClientIds.length}`,
              chunk_size_bytes: 1_048_576,
              total_chunks: 1,
              lifecycle_state: "uploading",
              expires_at: new Date(Date.now() + 3_600_000).toISOString(),
            }),
            { status: 200 }
          );
        }
        if (url.includes("/chunks/") || url.endsWith("/complete")) {
          return new Response("{}", { status: 200 });
        }
        return new Response("{}", { status: 404 });
      })
    );

    render(
      <OrganizationSessionProvider initialUser={uploadUser}>
        <RecordingsListPage />
      </OrganizationSessionProvider>
    );

    // 1st upload completes cleanly
    fireEvent.click(screen.getByRole("button", { name: /Manual Audio Import/i }));
    fireEvent.change(screen.getByLabelText(/Audio File/i), { target: { files: [file] } });
    fireEvent.submit(screen.getByLabelText(/Audio File/i).closest("form")!);
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());

    // Simulate prior recording deleted or intentionally re-uploading identical file -> NEW client_upload_id
    fireEvent.click(screen.getByRole("button", { name: /Manual Audio Import/i }));
    fireEvent.change(screen.getByLabelText(/Audio File/i), { target: { files: [file] } });
    fireEvent.submit(screen.getByLabelText(/Audio File/i).closest("form")!);
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());

    expect(seenClientIds).toHaveLength(2);
    expect(seenClientIds[0]).not.toBe(seenClientIds[1]);
  });

  it("F-04 #4, #6 & #8: discards expired attempt tokens, surfaces 409 conflicts clearly, and isolates attempt state per org", async () => {
    const sig = "call-sample.mp3:2048:1700000000000";
    // Expired attempt in storage must be discarded automatically
    saveUploadAttempt({
      attemptId: "expired0001",
      orgId: "11111111-1111-1111-1111-111111111111",
      fileSignature: sig,
      sessionId: "old-sess",
      uploadedChunks: [0],
      expiresAt: new Date(Date.now() - 10_000).toISOString(),
    });
    const freshAttempt = getOrCreateUploadAttempt("11111111-1111-1111-1111-111111111111", sig);
    expect(freshAttempt.attemptId).not.toBe("expired0001");
    expect(freshAttempt.uploadedChunks).toEqual([]);

    // Different organization gets an isolated attempt token
    const orgBAttempt = getOrCreateUploadAttempt("22222222-2222-2222-2222-222222222222", sig);
    expect(orgBAttempt.attemptId).not.toBe(freshAttempt.attemptId);

    // 409 conflict classifier separates duplicate active recording vs stale/expired session
    expect(classifyUploadConflict("Upload session is 'expired'.").kind).toBe("stale_session");
    expect(classifyUploadConflict("Duplicate recording detected by SHA-256 checksum.").kind).toBe(
      "duplicate_recording"
    );

    // Clear duplicate SHA-256 409 conflict surfacing + stale session reset
    const file = makeAudioFile(2048);
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url === "/api/proxy/recordings?limit=50&offset=0") {
          return new Response("[]", { status: 200 });
        }
        if (url === "/api/proxy/recordings/upload-sessions") {
          return new Response(
            JSON.stringify({
              error: { message: "Duplicate recording detected by SHA-256 checksum." },
            }),
            { status: 409 }
          );
        }
        return new Response("{}", { status: 404 });
      })
    );

    render(
      <OrganizationSessionProvider initialUser={uploadUser}>
        <RecordingsListPage />
      </OrganizationSessionProvider>
    );

    fireEvent.click(screen.getByRole("button", { name: /Manual Audio Import/i }));
    const fileInput = screen.getByLabelText(/Audio File/i);
    fireEvent.change(fileInput, { target: { files: [file] } });
    fireEvent.submit(fileInput.closest("form")!);

    expect(
      (
        await screen.findAllByText(
          /already exists as an active recording in this organization/i
        )
      ).length
    ).toBeGreaterThanOrEqual(1);
  });
});
