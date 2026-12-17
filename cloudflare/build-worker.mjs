// Bundles website/ into one Worker script (no asset upload needed).
// Usage: node cloudflare/build-worker.mjs && npx wrangler deploy --config cloudflare/wrangler.jsonc
import { readFileSync, writeFileSync } from "node:fs";
const dir = new URL("../website/", import.meta.url);
const html = readFileSync(new URL("index.html", dir), "utf8");
const svg = readFileSync(new URL("favicon.svg", dir), "utf8");
const src = `const HTML = ${JSON.stringify(html)};
const SVG = ${JSON.stringify(svg)};
const sec = {
  "x-content-type-options": "nosniff",
  "referrer-policy": "strict-origin-when-cross-origin",
  "strict-transport-security": "max-age=31536000",
};
export default {
  fetch(req) {
    const { pathname } = new URL(req.url);
    if (pathname === "/favicon.svg" || pathname === "/favicon.ico")
      return new Response(SVG, { headers: { ...sec, "content-type": "image/svg+xml", "cache-control": "public, max-age=86400" } });
    if (pathname === "/" || pathname === "/index.html")
      return new Response(HTML, { headers: { ...sec, "content-type": "text/html; charset=utf-8", "cache-control": "public, max-age=300" } });
    return Response.redirect(new URL("/", req.url).toString(), 302);
  },
};
`;
writeFileSync(new URL("worker.js", import.meta.url), src);
console.log("wrote cloudflare/worker.js", src.length, "bytes");
