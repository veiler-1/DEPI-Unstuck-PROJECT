
// Cloudflare Pages advanced-mode worker.
// - /api/*     -> proxied to env.BACKEND_URL (hosted FastAPI), same-origin for the browser
// - /webhook/* -> proxied to env.N8N_URL when n8n is hosted; otherwise a clear 503
//                 so the CV page falls back to the direct FastAPI upload.
// - everything else -> static assets, with SPA fallback to /index.html.
const SECURITY_HEADERS = {
  'x-content-type-options': 'nosniff',
  'referrer-policy': 'strict-origin-when-cross-origin',
  'x-frame-options': 'DENY',
  'permissions-policy': 'camera=(), microphone=(), geolocation=()'
};

function jsonError(status, error, message) {
  return new Response(JSON.stringify({ success: false, error, message }), {
    status, headers: { 'content-type': 'application/json; charset=utf-8', ...SECURITY_HEADERS }
  });
}

async function proxy(request, env, base, stripPrefix) {
  if (!base) return null;
  const url = new URL(request.url);
  const target = base.replace(/\/+$/, '') + url.pathname.slice(stripPrefix.length) + url.search;
  const headers = new Headers(request.headers);
  headers.delete('host');
  headers.set('x-forwarded-host', url.host);
  headers.set('x-forwarded-proto', 'https');
  const init = { method: request.method, headers, redirect: 'manual' };
  if (!['GET', 'HEAD'].includes(request.method)) init.body = request.body;
  try {
    const res = await fetch(target, init);
    const out = new Response(res.body, res);
    for (const [k, v] of Object.entries(SECURITY_HEADERS)) out.headers.set(k, v);
    return out;
  } catch (e) {
    return jsonError(502, 'BACKEND_UNREACHABLE', 'The Unstuck backend is unreachable right now. Please try again shortly.');
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname.startsWith('/api/')) {
      if (!env.BACKEND_URL) {
        return jsonError(503, 'BACKEND_NOT_CONFIGURED',
          'Frontend is live on Cloudflare Pages, but BACKEND_URL is not set yet. Deploy the FastAPI backend and set BACKEND_URL in Pages environment variables.');
      }
      return proxy(request, env, env.BACKEND_URL, '');
    }
    if (url.pathname.startsWith('/webhook/') || url.pathname.startsWith('/webhook-test/')) {
      if (!env.N8N_URL) return jsonError(503, 'N8N_NOT_CONFIGURED', 'n8n is not hosted yet; use the direct FastAPI CV upload.');
      return proxy(request, env, env.N8N_URL, '');
    }
    const assetRes = await env.ASSETS.fetch(request);
    if (assetRes.status === 404 && (request.headers.get('accept') || '').includes('text/html')) {
      const indexRes = await env.ASSETS.fetch(new URL('/index.html', url));
      const out = new Response(indexRes.body, indexRes);
      for (const [k, v] of Object.entries(SECURITY_HEADERS)) out.headers.set(k, v);
      return out;
    }
    const out = new Response(assetRes.body, assetRes);
    for (const [k, v] of Object.entries(SECURITY_HEADERS)) out.headers.set(k, v);
    if (url.pathname.startsWith('/assets/')) out.headers.set('cache-control', 'public, max-age=31536000, immutable');
    return out;
  }
};
