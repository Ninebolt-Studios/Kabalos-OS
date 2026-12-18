// Bundles website/ into one Worker script (no asset upload needed) and
// serves ISO downloads from the site itself (/download/...), streamed from
// the "iso" GitHub release.
// Usage: node cloudflare/build-worker.mjs && npx wrangler deploy --config cloudflare/wrangler.jsonc
import { readFileSync, writeFileSync } from "node:fs";
const dir = new URL("../website/", import.meta.url);
const html = readFileSync(new URL("index.html", dir), "utf8");
const svg = readFileSync(new URL("favicon.svg", dir), "utf8");
const hub = readFileSync(new URL("hub.webp", dir)).toString("base64");
const src = `const HTML = ${JSON.stringify(html)};
const SVG = ${JSON.stringify(svg)};
const HUB = Uint8Array.from(atob(${JSON.stringify(hub)}), (c) => c.charCodeAt(0));
const RELEASE = "https://github.com/Ninebolt-Studios/Kabalos-OS/releases/download/iso/";
const FILES = { "kabalos-latest-x86_64.iso": "application/octet-stream", "SHA256SUMS": "text/plain; charset=utf-8" };
const sec = {
  "x-content-type-options": "nosniff",
  "referrer-policy": "strict-origin-when-cross-origin",
  "strict-transport-security": "max-age=31536000",
};
const notReady = \`<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Download - Kabalos OS</title><link rel="icon" href="/favicon.svg">
<body style="margin:0;min-height:100vh;display:grid;place-items:center;background:#07110f;color:#cfe9e4;font:16px/1.5 system-ui,sans-serif;text-align:center;padding:24px">
<div><h1 style="color:#3ef2c8">The ISO isn't ready yet</h1><p>A new Kabalos OS ISO is being built. Please check back in a little while.</p>
<p><a style="color:#3ef2c8" href="/">Back to the home page</a></p></div>\`;

async function download(req, name) {
  const headers = {};
  const range = req.headers.get("range");
  if (range) headers.range = range;
  const up = await fetch(RELEASE + name, { method: req.method === "HEAD" ? "HEAD" : "GET", headers, redirect: "follow" });
  if (up.status !== 200 && up.status !== 206)
    return new Response(notReady, { status: 503, headers: { ...sec, "content-type": "text/html; charset=utf-8", "retry-after": "600", "cache-control": "no-store" } });
  const h = new Headers(sec);
  h.set("content-type", FILES[name]);
  for (const k of ["content-length", "content-range", "etag", "last-modified"]) { const v = up.headers.get(k); if (v) h.set(k, v); }
  h.set("accept-ranges", "bytes");
  h.set("cache-control", "no-cache");
  if (name.endsWith(".iso")) h.set("content-disposition", 'attachment; filename="' + name + '"');
  return new Response(req.method === "HEAD" ? null : up.body, { status: up.status, headers: h });
}

export default {
  fetch(req) {
    const { pathname } = new URL(req.url);
    if (pathname === "/download" || pathname === "/download/")
      return Response.redirect(new URL("/download/kabalos-latest-x86_64.iso", req.url).toString(), 302);
    if (pathname.startsWith("/download/")) {
      const name = pathname.slice(10);
      if (Object.hasOwn(FILES, name) && (req.method === "GET" || req.method === "HEAD")) return download(req, name);
    }
    if (pathname === "/favicon.svg" || pathname === "/favicon.ico")
      return new Response(SVG, { headers: { ...sec, "content-type": "image/svg+xml", "cache-control": "public, max-age=86400" } });
    if (pathname === "/hub.webp")
      return new Response(HUB, { headers: { ...sec, "content-type": "image/webp", "cache-control": "public, max-age=86400" } });
    if (pathname === "/" || pathname === "/index.html")
      return new Response(HTML, { headers: { ...sec, "content-type": "text/html; charset=utf-8", "cache-control": "public, max-age=60" } });
    return Response.redirect(new URL("/", req.url).toString(), 302);
  },
};
`;
writeFileSync(new URL("worker.js", import.meta.url), src);
console.log("wrote cloudflare/worker.js", src.length, "bytes");
