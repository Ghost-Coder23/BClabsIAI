import { NextRequest } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

async function proxy(request: NextRequest) {
  const configuredBase = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (!configuredBase) {
    return Response.json(
      { detail: "Backend API URL is not configured on the frontend service." },
      { status: 503 },
    );
  }

  const incoming = new URL(request.url);
  let apiPath = incoming.pathname.replace(/^\/api\/?/, "");
  // Django routes use APPEND_SLASH; normalize before forwarding so POSTs never
  // depend on a 301/302 redirect that could change the request method.
  if (apiPath && !apiPath.endsWith("/")) apiPath += "/";
  const target = `${configuredBase.replace(/\/+$/, "")}/${apiPath}${incoming.search}`;

  const headers = new Headers(request.headers);
  headers.delete("host");
  headers.delete("connection");
  headers.delete("content-length");

  const init: RequestInit = {
    method: request.method,
    headers,
    redirect: "manual",
    cache: "no-store",
  };

  if (request.method !== "GET" && request.method !== "HEAD") {
    init.body = await request.arrayBuffer();
  }

  try {
    const upstream = await fetch(target, init);
    const responseHeaders = new Headers(upstream.headers);
    responseHeaders.delete("transfer-encoding");
    responseHeaders.delete("connection");
    return new Response(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers: responseHeaders,
    });
  } catch (error) {
    console.error("API proxy request failed", error);
    return Response.json(
      { detail: "The frontend could not reach the backend API." },
      { status: 502 },
    );
  }
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
export const OPTIONS = proxy;
