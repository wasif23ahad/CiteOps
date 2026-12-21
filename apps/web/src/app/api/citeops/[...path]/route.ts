import { NextRequest, NextResponse } from "next/server";

import { getServerConfig } from "@/lib/server-env";

export const dynamic = "force-dynamic";
export const maxDuration = 120;

const UPSTREAM_TIMEOUT_MS = 110_000;
const MAX_JSON_BODY_BYTES = 128 * 1024; // 128 KB
const MAX_INGEST_BODY_BYTES = process.env.VERCEL
  ? 4 * 1024 * 1024 // Stay cleanly beneath Vercel Functions' 4.5 MB request body ceiling
  : 26 * 1024 * 1024; // 26 MB (25 MB file + multipart overhead) locally / Docker

const UUID_SEGMENT_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const SAFE_REQUEST_ID_RE = /^[A-Za-z0-9._-]{1,64}$/;
const MUTATING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

function getAllowedOrigins(request: NextRequest): Set<string> {
  const allowed = new Set<string>([request.nextUrl.origin]);
  const forwardedHost = request.headers.get("x-forwarded-host")?.split(",")[0]?.trim();
  const forwardedProto =
    request.headers.get("x-forwarded-proto")?.split(",")[0]?.trim() || "https";
  if (forwardedHost) {
    allowed.add(`${forwardedProto}://${forwardedHost}`);
  }
  const host = request.headers.get("host")?.trim();
  if (host) {
    allowed.add(`${request.nextUrl.protocol}//${host}`);
  }
  return allowed;
}

function isSameOriginAllowed(request: NextRequest): boolean {
  if (!MUTATING_METHODS.has(request.method)) {
    return true;
  }
  // Reject cross-site browser requests (including CORS-safelisted multipart form CSRF)
  const fetchSite = request.headers.get("sec-fetch-site")?.toLowerCase();
  if (fetchSite && fetchSite !== "same-origin" && fetchSite !== "none") {
    return false;
  }

  const allowedOrigins = getAllowedOrigins(request);
  const originHeader = request.headers.get("origin");
  if (originHeader) {
    return allowedOrigins.has(originHeader);
  }
  const refererHeader = request.headers.get("referer");
  if (refererHeader) {
    try {
      return allowedOrigins.has(new URL(refererHeader).origin);
    } catch {
      return false;
    }
  }
  return true;
}

async function readBoundedBody(
  request: NextRequest,
  maxBytes: number
): Promise<Uint8Array | null> {
  if (!request.body) {
    return new Uint8Array(0);
  }
  const reader = request.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      if (!value) continue;
      total += value.byteLength;
      if (total > maxBytes) {
        await reader.cancel();
        return null;
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }

  const merged = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    merged.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return merged;
}

function isAllowedUpstreamRoute(method: string, segments: string[]): boolean {
  if (
    segments.length === 0 ||
    segments.some((seg) => !seg || seg === "." || seg === ".." || /[\\/?#@]/.test(seg))
  ) {
    return false;
  }

  const joined = segments.join("/");
  if (method === "GET") {
    return (
      joined === "v1/health" ||
      joined === "v1/documents" ||
      joined === "v1/metrics/summary"
    );
  }
  if (method === "POST") {
    return joined === "v1/query" || joined === "v1/ingest";
  }
  if (method === "DELETE") {
    return (
      segments.length === 3 &&
      segments[0] === "v1" &&
      segments[1] === "documents" &&
      UUID_SEGMENT_RE.test(segments[2])
    );
  }
  return false;
}

async function proxyRequest(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  if (!isSameOriginAllowed(request)) {
    return NextResponse.json(
      { detail: "Cross-origin mutating request rejected." },
      { status: 403, headers: { "Cache-Control": "no-store" } }
    );
  }

  const { path: pathSegments } = await context.params;
  if (!isAllowedUpstreamRoute(request.method, pathSegments)) {
    return NextResponse.json(
      { detail: "Route not permitted on CiteOps BFF proxy." },
      { status: 404, headers: { "Cache-Control": "no-store" } }
    );
  }

  const { apiUrl, internalApiKey } = getServerConfig();
  const upstreamPath = pathSegments.map(encodeURIComponent).join("/");
  const search = request.nextUrl.search;
  const targetUrl = `${apiUrl}/${upstreamPath}${search}`;

  const isIngest = pathSegments.join("/") === "v1/ingest";
  const maxBytes = isIngest ? MAX_INGEST_BODY_BYTES : MAX_JSON_BODY_BYTES;

  const contentLengthHeader = request.headers.get("content-length");
  if (contentLengthHeader) {
    const declaredLength = Number.parseInt(contentLengthHeader, 10);
    if (Number.isFinite(declaredLength) && declaredLength > maxBytes) {
      return NextResponse.json(
        { detail: "Request payload exceeds maximum permitted size." },
        { status: 413, headers: { "Cache-Control": "no-store" } }
      );
    }
  }

  const headers = new Headers();
  const contentType = request.headers.get("content-type");
  if (contentType) {
    headers.set("content-type", contentType);
  }
  const reqId = request.headers.get("x-request-id");
  if (reqId && SAFE_REQUEST_ID_RE.test(reqId)) {
    headers.set("x-request-id", reqId);
  }
  if (internalApiKey) {
    headers.set("X-Internal-API-Key", internalApiKey);
  }

  const hasBody = request.method !== "GET" && request.method !== "HEAD";
  let body: BodyInit | undefined;
  if (hasBody) {
    const bounded = await readBoundedBody(request, maxBytes);
    if (bounded === null) {
      return NextResponse.json(
        { detail: "Request payload exceeds maximum permitted size." },
        { status: 413, headers: { "Cache-Control": "no-store" } }
      );
    }
    body = bounded.buffer.slice(
      bounded.byteOffset,
      bounded.byteOffset + bounded.byteLength
    ) as ArrayBuffer;
  }

  try {
    const upstream = await fetch(targetUrl, {
      method: request.method,
      headers,
      body,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(UPSTREAM_TIMEOUT_MS),
    });

    const responseBuffer = await upstream.arrayBuffer();
    const outHeaders = new Headers({ "Cache-Control": "no-store" });
    const respType = upstream.headers.get("content-type");
    if (respType) outHeaders.set("content-type", respType);
    const respReqId = upstream.headers.get("x-request-id");
    if (respReqId && SAFE_REQUEST_ID_RE.test(respReqId)) {
      outHeaders.set("x-request-id", respReqId);
    }
    const retryAfter = upstream.headers.get("retry-after");
    if (retryAfter) outHeaders.set("retry-after", retryAfter);

    return new NextResponse(responseBuffer, {
      status: upstream.status,
      headers: outHeaders,
    });
  } catch (err) {
    console.error("[citeops-bff] upstream request failed", {
      method: request.method,
      path: upstreamPath,
      error: err instanceof Error ? err.message : String(err),
    });
    return NextResponse.json(
      { detail: "CiteOps API backend is temporarily unreachable." },
      { status: 502, headers: { "Cache-Control": "no-store" } }
    );
  }
}

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  return proxyRequest(request, context);
}

export async function POST(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  return proxyRequest(request, context);
}

export async function DELETE(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  return proxyRequest(request, context);
}
