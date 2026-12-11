import { MAX_CHUNK_SIZE_BYTES } from "@/features/recordings/upload";

export const ALLOWED_PROXY_METHODS = new Set([
  "GET",
  "POST",
  "PUT",
  "PATCH",
  "DELETE",
]);

/**
 * Explicitly allowed backend API v1 prefixes exposed through the generic BFF proxy.
 * Auth (/auth/*) and SSE (/events/*) routes are intentionally excluded and must go
 * through dedicated BFF handlers.
 */
export const ALLOWED_PROXY_PREFIXES = new Set([
  "ai",
  "analytics",
  "audit-events",
  "crm",
  "organizations",
  "recordings",
  "support-access-grants",
]);

const CHUNK_UPLOAD_PATH_RE =
  /^recordings\/upload-sessions\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\/chunks\/\d+$/i;

export function validateProxySegments(
  segments: string[]
): { ok: true; normalizedPath: string; isChunkUpload: boolean } | { ok: false; message: string } {
  if (!Array.isArray(segments) || segments.length === 0) {
    return { ok: false, message: "Missing target API path." };
  }

  const cleaned: string[] = [];
  for (const rawSeg of segments) {
    if (!rawSeg || typeof rawSeg !== "string") {
      return { ok: false, message: "Empty path segment is not permitted." };
    }
    if (rawSeg.includes("\\") || rawSeg.includes("\0") || rawSeg.includes("@")) {
      return { ok: false, message: "Invalid characters in proxy path." };
    }

    let decoded = rawSeg;
    try {
      decoded = decodeURIComponent(rawSeg);
    } catch {
      return { ok: false, message: "Malformed percent-encoding in proxy path." };
    }

    if (
      decoded === "." ||
      decoded === ".." ||
      decoded.includes("..") ||
      decoded.includes("/") ||
      decoded.includes("\\") ||
      decoded.includes("\0") ||
      /[\x00-\x1f\x7f]/.test(decoded)
    ) {
      return { ok: false, message: "Path traversal or control character rejected." };
    }

    cleaned.push(encodeURIComponent(decoded));
  }

  const prefix = cleaned[0];
  if (!ALLOWED_PROXY_PREFIXES.has(prefix)) {
    return {
      ok: false,
      message: `API prefix '${prefix}' is not permitted via the generic BFF proxy.`,
    };
  }

  const normalizedPath = cleaned.join("/");
  return {
    ok: true,
    normalizedPath,
    isChunkUpload: CHUNK_UPLOAD_PATH_RE.test(normalizedPath),
  };
}

export async function readBoundedChunkBuffer(
  request: Request,
  maxBytes = MAX_CHUNK_SIZE_BYTES
): Promise<{ ok: true; buffer: ArrayBuffer } | { ok: false; status: number; message: string }> {
  const contentLengthHeader = request.headers.get("content-length");
  if (contentLengthHeader !== null) {
    const declared = Number(contentLengthHeader);
    if (!Number.isFinite(declared) || declared < 0) {
      return { ok: false, status: 400, message: "Invalid Content-Length header." };
    }
    if (declared > maxBytes) {
      return {
        ok: false,
        status: 413,
        message: `Chunk payload exceeds maximum permitted size of ${maxBytes} bytes.`,
      };
    }
  }

  if (!request.body) {
    return { ok: false, status: 400, message: "Missing binary chunk payload." };
  }

  const reader = request.body.getReader();
  const chunks: Uint8Array[] = [];
  let totalBytes = 0;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    if (!value) continue;
    totalBytes += value.byteLength;
    if (totalBytes > maxBytes) {
      await reader.cancel().catch(() => {});
      return {
        ok: false,
        status: 413,
        message: `Chunk payload exceeds maximum permitted size of ${maxBytes} bytes.`,
      };
    }
    chunks.push(value);
  }

  if (totalBytes === 0) {
    return { ok: false, status: 400, message: "Chunk payload cannot be empty." };
  }

  const merged = new Uint8Array(totalBytes);
  let offset = 0;
  for (const part of chunks) {
    merged.set(part, offset);
    offset += part.byteLength;
  }

  return { ok: true, buffer: merged.buffer };
}
