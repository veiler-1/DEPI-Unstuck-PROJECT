// Local dev: FastAPI on :8000. Production (Cloudflare Pages): same-origin /api,
// proxied by public/_worker.js to the BACKEND_URL environment variable.
export const API_BASE = import.meta.env.VITE_API_URL || (import.meta.env.PROD ? '' : 'http://localhost:8000');
export const N8N_URL = import.meta.env.VITE_N8N_URL || (import.meta.env.PROD ? '' : 'http://localhost:5678');
export default API_BASE;
