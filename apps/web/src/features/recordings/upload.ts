import type { InitiateUploadRequest } from "@/types/api";

export const MAX_RECORDING_SIZE_BYTES = 104_857_600; // 100 MiB (backend settings.max_recording_size_bytes)
export const DEFAULT_CHUNK_SIZE_BYTES = 1_048_576; // 1 MiB (backend InitiateUploadRequest default)
export const MAX_CHUNK_SIZE_BYTES = 10_485_760; // 10 MiB (backend settings.max_chunk_size_bytes)
export const MAX_RECORDING_DURATION_MS = 7_200_000; // 2 hours (backend settings.max_recording_duration_ms)

/**
 * Authoritative mapping matching backend RecordingService.ALLOWED_AUDIO_MIME_EXTENSIONS.
 */
export const ALLOWED_AUDIO_MIME_EXTENSIONS: Record<string, readonly string[]> = {
  "audio/mpeg": [".mp3"],
  "audio/mp3": [".mp3"],
  "audio/wav": [".wav"],
  "audio/x-wav": [".wav"],
  "audio/wave": [".wav"],
  "audio/mp4": [".m4a", ".mp4"],
  "audio/m4a": [".m4a"],
  "audio/x-m4a": [".m4a"],
  "audio/aac": [".aac", ".m4a"],
  "audio/ogg": [".ogg", ".opus"],
  "audio/webm": [".webm"],
  "audio/flac": [".flac"],
};

export const EXTENSION_TO_CANONICAL_MIME: Record<string, string> = {
  ".mp3": "audio/mpeg",
  ".wav": "audio/wav",
  ".m4a": "audio/mp4",
  ".mp4": "audio/mp4",
  ".aac": "audio/aac",
  ".ogg": "audio/ogg",
  ".opus": "audio/ogg",
  ".webm": "audio/webm",
  ".flac": "audio/flac",
};

const SHA256_K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
]);

/**
 * Pure incremental SHA-256 hasher (FIPS 180-4) so files up to 100 MiB can be hashed in
 * 1 MiB slices without allocating the full recording into a contiguous ArrayBuffer.
 */
export function createIncrementalSha256() {
  const h = new Uint32Array([
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
    0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
  ]);
  const w = new Uint32Array(64);
  const block = new Uint8Array(64);
  let blockLen = 0;
  let totalBytes = 0;

  const compressBlock = (buf: Uint8Array, offset: number) => {
    for (let i = 0; i < 16; i += 1) {
      const idx = offset + i * 4;
      w[i] =
        ((buf[idx] << 24) | (buf[idx + 1] << 16) | (buf[idx + 2] << 8) | buf[idx + 3]) >>> 0;
    }
    for (let i = 16; i < 64; i += 1) {
      const s0 =
        ((w[i - 15] >>> 7) | (w[i - 15] << 25)) ^
        ((w[i - 15] >>> 18) | (w[i - 15] << 14)) ^
        (w[i - 15] >>> 3);
      const s1 =
        ((w[i - 2] >>> 17) | (w[i - 2] << 15)) ^
        ((w[i - 2] >>> 19) | (w[i - 2] << 13)) ^
        (w[i - 2] >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
    }

    let a = h[0], b = h[1], c = h[2], d = h[3];
    let e = h[4], f = h[5], g = h[6], k = h[7];

    for (let i = 0; i < 64; i += 1) {
      const S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
      const ch = (e & f) ^ (~e & g);
      const temp1 = (k + S1 + ch + SHA256_K[i] + w[i]) >>> 0;
      const S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const temp2 = (S0 + maj) >>> 0;

      k = g; g = f; f = e; e = (d + temp1) >>> 0;
      d = c; c = b; b = a; a = (temp1 + temp2) >>> 0;
    }

    h[0] = (h[0] + a) >>> 0;
    h[1] = (h[1] + b) >>> 0;
    h[2] = (h[2] + c) >>> 0;
    h[3] = (h[3] + d) >>> 0;
    h[4] = (h[4] + e) >>> 0;
    h[5] = (h[5] + f) >>> 0;
    h[6] = (h[6] + g) >>> 0;
    h[7] = (h[7] + k) >>> 0;
  };

  return {
    update(chunk: Uint8Array) {
      totalBytes += chunk.byteLength;
      let offset = 0;
      if (blockLen > 0) {
        const take = Math.min(64 - blockLen, chunk.byteLength);
        block.set(chunk.subarray(0, take), blockLen);
        blockLen += take;
        offset += take;
        if (blockLen === 64) {
          compressBlock(block, 0);
          blockLen = 0;
        }
      }
      while (offset + 64 <= chunk.byteLength) {
        compressBlock(chunk, offset);
        offset += 64;
      }
      if (offset < chunk.byteLength) {
        block.set(chunk.subarray(offset), 0);
        blockLen = chunk.byteLength - offset;
      }
    },
    digestHex(): string {
      const hSnap = new Uint32Array(h);
      const blockSnap = new Uint8Array(block);
      const wSnap = new Uint32Array(64);
      let snapLen = blockLen;
      const bitLenHi = Math.floor((totalBytes * 8) / 0x1_0000_0000);
      const bitLenLo = (totalBytes * 8) >>> 0;

      const compressSnap = () => {
        for (let i = 0; i < 16; i += 1) {
          const idx = i * 4;
          wSnap[i] =
            ((blockSnap[idx] << 24) |
              (blockSnap[idx + 1] << 16) |
              (blockSnap[idx + 2] << 8) |
              blockSnap[idx + 3]) >>>
            0;
        }
        for (let i = 16; i < 64; i += 1) {
          const s0 =
            ((wSnap[i - 15] >>> 7) | (wSnap[i - 15] << 25)) ^
            ((wSnap[i - 15] >>> 18) | (wSnap[i - 15] << 14)) ^
            (wSnap[i - 15] >>> 3);
          const s1 =
            ((wSnap[i - 2] >>> 17) | (wSnap[i - 2] << 15)) ^
            ((wSnap[i - 2] >>> 19) | (wSnap[i - 2] << 13)) ^
            (wSnap[i - 2] >>> 10);
          wSnap[i] = (wSnap[i - 16] + s0 + wSnap[i - 7] + s1) >>> 0;
        }
        let a = hSnap[0], b = hSnap[1], c = hSnap[2], d = hSnap[3];
        let e = hSnap[4], f = hSnap[5], g = hSnap[6], k = hSnap[7];
        for (let i = 0; i < 64; i += 1) {
          const S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
          const ch = (e & f) ^ (~e & g);
          const temp1 = (k + S1 + ch + SHA256_K[i] + wSnap[i]) >>> 0;
          const S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
          const maj = (a & b) ^ (a & c) ^ (b & c);
          const temp2 = (S0 + maj) >>> 0;
          k = g; g = f; f = e; e = (d + temp1) >>> 0;
          d = c; c = b; b = a; a = (temp1 + temp2) >>> 0;
        }
        hSnap[0] = (hSnap[0] + a) >>> 0;
        hSnap[1] = (hSnap[1] + b) >>> 0;
        hSnap[2] = (hSnap[2] + c) >>> 0;
        hSnap[3] = (hSnap[3] + d) >>> 0;
        hSnap[4] = (hSnap[4] + e) >>> 0;
        hSnap[5] = (hSnap[5] + f) >>> 0;
        hSnap[6] = (hSnap[6] + g) >>> 0;
        hSnap[7] = (hSnap[7] + k) >>> 0;
      };

      blockSnap[snapLen++] = 0x80;
      if (snapLen > 56) {
        blockSnap.fill(0, snapLen, 64);
        compressSnap();
        snapLen = 0;
      }
      blockSnap.fill(0, snapLen, 56);
      const view = new DataView(blockSnap.buffer);
      view.setUint32(56, bitLenHi, false);
      view.setUint32(60, bitLenLo, false);
      compressSnap();

      let hex = "";
      for (let i = 0; i < 8; i += 1) {
        hex += hSnap[i].toString(16).padStart(8, "0");
      }
      return hex;
    },
  };
}

export async function computeBytesSha256Hex(bytes: Uint8Array): Promise<string> {
  const hasher = createIncrementalSha256();
  hasher.update(bytes);
  return hasher.digestHex();
}

export async function readBlobSliceAsArrayBuffer(slice: Blob): Promise<ArrayBuffer> {
  if (typeof slice.arrayBuffer === "function") {
    return slice.arrayBuffer();
  }
  if (typeof FileReader !== "undefined") {
    return new Promise<ArrayBuffer>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => {
        if (reader.result instanceof ArrayBuffer) {
          resolve(reader.result);
        } else {
          reject(new Error("Failed to read audio chunk as ArrayBuffer."));
        }
      };
      reader.onerror = () => reject(reader.error ?? new Error("Failed to read audio slice."));
      reader.readAsArrayBuffer(slice);
    });
  }
  return new Response(slice).arrayBuffer();
}

export async function computeBlobSha256Hex(
  blob: Blob,
  sliceBytes = DEFAULT_CHUNK_SIZE_BYTES,
  signal?: AbortSignal
): Promise<string> {
  const hasher = createIncrementalSha256();
  for (let offset = 0; offset < blob.size; offset += sliceBytes) {
    if (signal?.aborted) {
      throw new DOMException("Upload aborted", "AbortError");
    }
    const end = Math.min(blob.size, offset + sliceBytes);
    const sliceBuf = await readBlobSliceAsArrayBuffer(blob.slice(offset, end));
    hasher.update(new Uint8Array(sliceBuf));
  }
  return hasher.digestHex();
}

export function extractFileExtension(filename: string): string {
  const clean = filename.trim();
  const dotIdx = clean.lastIndexOf(".");
  if (dotIdx <= 0 || dotIdx === clean.length - 1) return "";
  return clean.slice(dotIdx).toLowerCase();
}

export function resolveAudioMimeType(filename: string, browserMime?: string | null): string {
  const ext = extractFileExtension(filename);
  const canonicalForExt = EXTENSION_TO_CANONICAL_MIME[ext];
  if (!canonicalForExt) {
    throw new Error(
      "Unsupported audio file format. Allowed formats: .mp3, .wav, .m4a, .mp4, .aac, .ogg, .opus, .webm, .flac."
    );
  }

  const cleanMime = (browserMime ?? "").trim().toLowerCase().split(";")[0]?.trim() ?? "";
  if (cleanMime) {
    const allowedExts = ALLOWED_AUDIO_MIME_EXTENSIONS[cleanMime];
    if (allowedExts && allowedExts.includes(ext)) {
      return cleanMime;
    }
    // Browsers sometimes report empty or generic MIME (e.g. application/octet-stream) for valid audio extensions;
    // reject explicitly non-audio MIME types such as video/* (except .mp4/.webm audio containers) or text/*.
    if (
      cleanMime !== "application/octet-stream" &&
      !cleanMime.startsWith("audio/") &&
      !(cleanMime === "video/mp4" && ext === ".mp4") &&
      !(cleanMime === "video/webm" && ext === ".webm")
    ) {
      throw new Error(
        `File MIME type '${cleanMime}' is not a supported audio format for '${ext}'.`
      );
    }
  }

  return canonicalForExt;
}

export function parseValidatedDurationMs(rawDuration: string): number | null {
  const trimmed = rawDuration.trim();
  if (!trimmed) return null;
  const parsed = Number(trimmed);
  if (!Number.isFinite(parsed) || !Number.isInteger(parsed) || parsed < 1) {
    throw new Error("Duration must be a positive whole number of milliseconds (at least 1).");
  }
  if (parsed > MAX_RECORDING_DURATION_MS) {
    throw new Error(
      `Duration exceeds the maximum allowed limit of ${MAX_RECORDING_DURATION_MS} ms (2 hours).`
    );
  }
  return parsed;
}

export function createUploadAttemptToken(): string {
  if (typeof globalThis.crypto?.randomUUID === "function") {
    return globalThis.crypto.randomUUID().replace(/-/g, "").slice(0, 12);
  }
  return `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`.slice(0, 12);
}

/**
 * Generates a client_upload_id scoped to (orgId, fileSha256, attemptId).
 * - Retrying/resuming the same interrupted attempt reuses the same attemptId.
 * - Intentionally starting a new upload (or re-uploading after deletion/expiry) uses a fresh attemptId.
 */
export function buildClientUploadId(
  sha256Checksum: string,
  orgId?: string | null,
  attemptToken?: string | null
): string {
  const cleanOrg = (orgId ?? "org").replace(/[^a-zA-Z0-9]/g, "").slice(0, 8) || "org";
  const cleanSha = sha256Checksum.trim().toLowerCase().slice(0, 24);
  const cleanAttempt =
    (attemptToken ?? "").replace(/[^a-zA-Z0-9]/g, "").slice(0, 16) ||
    createUploadAttemptToken();
  return `web-${cleanOrg}-${cleanSha}-${cleanAttempt}`;
}

export interface UploadAttemptState {
  attemptId: string;
  orgId: string;
  fileSignature: string;
  sessionId?: string;
  chunkSizeBytes?: number;
  totalChunks?: number;
  uploadedChunks: number[];
  expiresAt?: string;
}

const inMemoryAttempts = new Map<string, UploadAttemptState>();

export function buildUploadFileSignature(
  file: Pick<File, "name" | "size" | "lastModified">
): string {
  return `${file.name}:${file.size}:${file.lastModified ?? 0}`;
}

function attemptStorageKey(orgId: string, fileSignature: string): string {
  return `callsync.upload_attempt.v1:${orgId}:${fileSignature}`;
}

export function loadUploadAttempt(
  orgId: string,
  fileSignature: string
): UploadAttemptState | null {
  const key = attemptStorageKey(orgId, fileSignature);
  let state: UploadAttemptState | null = inMemoryAttempts.get(key) ?? null;

  if (!state && typeof window !== "undefined") {
    try {
      const raw = window.sessionStorage.getItem(key);
      if (raw) {
        state = JSON.parse(raw) as UploadAttemptState;
      }
    } catch {
      state = null;
    }
  }

  if (!state) return null;
  if (state.expiresAt && Date.parse(state.expiresAt) <= Date.now()) {
    clearUploadAttempt(orgId, fileSignature);
    return null;
  }
  return state;
}

export function saveUploadAttempt(state: UploadAttemptState): void {
  const key = attemptStorageKey(state.orgId, state.fileSignature);
  inMemoryAttempts.set(key, state);
  if (typeof window !== "undefined") {
    try {
      window.sessionStorage.setItem(key, JSON.stringify(state));
    } catch {
      // Ignore storage quota or restricted browsing mode errors
    }
  }
}

export function clearUploadAttempt(orgId: string, fileSignature: string): void {
  const key = attemptStorageKey(orgId, fileSignature);
  inMemoryAttempts.delete(key);
  if (typeof window !== "undefined") {
    try {
      window.sessionStorage.removeItem(key);
    } catch {
      // Ignore storage errors
    }
  }
}

export function getOrCreateUploadAttempt(
  orgId: string,
  fileSignature: string
): UploadAttemptState {
  const existing = loadUploadAttempt(orgId, fileSignature);
  if (existing) return existing;
  const fresh: UploadAttemptState = {
    attemptId: createUploadAttemptToken(),
    orgId,
    fileSignature,
    uploadedChunks: [],
  };
  saveUploadAttempt(fresh);
  return fresh;
}

export function classifyUploadConflict(message: string): {
  kind: "duplicate_recording" | "stale_session" | "conflict";
  userMessage: string;
} {
  const lower = message.toLowerCase();
  if (lower.includes("duplicate recording")) {
    return {
      kind: "duplicate_recording",
      userMessage:
        "This audio file already exists as an active recording in this organization (SHA-256 deduplication).",
    };
  }
  if (
    lower.includes("expired") ||
    lower.includes("completed") ||
    lower.includes("no active session") ||
    lower.includes("abandoned")
  ) {
    return {
      kind: "stale_session",
      userMessage:
        "The prior upload session expired or closed. A fresh upload attempt has been prepared — click Start Manual Import to retry.",
    };
  }
  return { kind: "conflict", userMessage: message || "Recording upload conflict (409)." };
}

export function buildInitiateUploadPayload(input: {
  filename: string;
  browserMime?: string | null;
  fileSizeBytes: number;
  sha256Checksum: string;
  durationInput?: string;
  organizationId?: string | null;
  attemptToken?: string | null;
}): InitiateUploadRequest {
  const cleanName = input.filename.trim();
  if (cleanName.length < 3 || cleanName.length > 255) {
    throw new Error("Audio filename must be between 3 and 255 characters.");
  }
  if (!Number.isInteger(input.fileSizeBytes) || input.fileSizeBytes < 1) {
    throw new Error("Selected audio file is empty.");
  }
  if (input.fileSizeBytes > MAX_RECORDING_SIZE_BYTES) {
    throw new Error("Audio file exceeds the 100 MiB maximum upload size.");
  }
  if (!/^[0-9a-f]{64}$/.test(input.sha256Checksum)) {
    throw new Error("Invalid SHA-256 checksum computed for audio file.");
  }

  const mimeType = resolveAudioMimeType(cleanName, input.browserMime);
  const durationMs = parseValidatedDurationMs(input.durationInput ?? "");

  return {
    client_upload_id: buildClientUploadId(
      input.sha256Checksum,
      input.organizationId,
      input.attemptToken
    ),
    filename: cleanName,
    mime_type: mimeType,
    file_size_bytes: input.fileSizeBytes,
    sha256_checksum: input.sha256Checksum,
    duration_ms: durationMs,
    chunk_size_bytes: DEFAULT_CHUNK_SIZE_BYTES,
    source_type: "manual_web_import",
  };
}
