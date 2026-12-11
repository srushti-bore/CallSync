export class ApiClientError extends Error {
  status: number;
  code?: string;
  correlationId?: string;
  details?: unknown;

  constructor(
    message: string,
    status: number,
    options?: { code?: string; correlationId?: string; details?: unknown }
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = options?.code;
    this.correlationId = options?.correlationId;
    this.details = options?.details;
  }
}

async function parseErrorResponse(res: Response): Promise<ApiClientError> {
  let message = `Request failed (${res.status})`;
  let code: string | undefined;
  let correlationId: string | undefined;
  let details: unknown;

  try {
    const json = (await res.json()) as Record<string, unknown>;
    if (json.error && typeof json.error === "object") {
      const err = json.error as Record<string, unknown>;
      if (typeof err.message === "string") message = err.message;
      if (typeof err.code === "string") code = err.code;
      if (typeof err.correlation_id === "string") correlationId = err.correlation_id;
      details = err.details;
    } else if (typeof json.message === "string") {
      message = json.message;
    } else if (typeof json.detail === "string") {
      message = json.detail;
    }
  } catch {
    // Non-JSON response fallback
  }

  return new ApiClientError(message, res.status, {
    code,
    correlationId,
    details,
  });
}

export type BinaryBody = ArrayBuffer | Uint8Array | Blob;

export async function bffFetch<TResponse, TBody = never>(
  path: string,
  options: {
    method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
    body?: [TBody] extends [never] ? BinaryBody : TBody | BinaryBody;
    headers?: Record<string, string>;
    signal?: AbortSignal;
    isAuthRoute?: boolean;
  } = {}
): Promise<TResponse> {
  const {
    method = "GET",
    body,
    headers: customHeaders = {},
    signal,
    isAuthRoute = false,
  } = options;

  const clean = path.startsWith("/") ? path.slice(1) : path;
  const targetUrl = isAuthRoute ? `/api/auth/${clean}` : `/api/proxy/${clean}`;

  const headers: Record<string, string> = { ...customHeaders };
  let requestBody: BodyInit | undefined;

  if (body instanceof ArrayBuffer || body instanceof Uint8Array || body instanceof Blob) {
    requestBody = body as BodyInit;
  } else if (body !== undefined) {
    headers["Content-Type"] = headers["Content-Type"] ?? "application/json";
    requestBody = JSON.stringify(body);
  }

  const res = await fetch(targetUrl, {
    method,
    headers,
    body: requestBody,
    signal,
    credentials: "same-origin",
    cache: "no-store",
  });

  if (!res.ok) {
    throw await parseErrorResponse(res);
  }

  if (res.status === 204) {
    return undefined as TResponse;
  }

  const text = await res.text();
  if (!text) return undefined as TResponse;
  return JSON.parse(text) as TResponse;
}
