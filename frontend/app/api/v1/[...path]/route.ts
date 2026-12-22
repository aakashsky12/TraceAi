import { NextRequest } from "next/server";
export const runtime = "nodejs";
export const dynamic = "force-dynamic";

async function proxy(req: NextRequest, { params }: { params: Promise<{path: string[]}> }) {
  const {path} = await params;
  if (path.some(p => !/^[a-zA-Z0-9_-]+$/.test(p))) return new Response("Invalid path", {status: 400});
  const origin = process.env.BACKEND_URL || "http://127.0.0.1:8000";
  const headers = new Headers();
  for (const key of ["cookie", "content-type", "x-traceai-request", "sec-fetch-site"]) {
    const value = req.headers.get(key);
    if (value) headers.set(key, value);
  }
  try {
    let body: Uint8Array | undefined;
    if (req.method !== "GET" && req.body) {
      const reader = req.body.getReader(); const chunks: Uint8Array[] = []; let size = 0;
      while (true) { const {done,value} = await reader.read(); if (done) break; size += value.byteLength; if (size > 2500000) { await reader.cancel(); return Response.json({detail:"Request exceeds 2.5 MB"},{status:413}); } chunks.push(value); }
      body = new Uint8Array(size); let at = 0; for (const chunk of chunks) {body.set(chunk,at); at += chunk.byteLength;}
    }
    const upstream = await fetch(origin + "/api/v1/" + path.join("/") + req.nextUrl.search, {
      method: req.method, headers, body: body ? new Blob([body.buffer as ArrayBuffer]) : undefined, cache: "no-store", redirect: "manual"
    });
    const out = new Headers({"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"});
    const type = upstream.headers.get("content-type");
    if (type) out.set("content-type",type);
    for (const cookie of upstream.headers.getSetCookie()) out.append("set-cookie",cookie);
    return new Response(upstream.body, {status: upstream.status, headers: out});
  } catch {
    return Response.json({detail:"Backend unavailable"}, {status:503});
  }
}
export {proxy as GET, proxy as POST};
