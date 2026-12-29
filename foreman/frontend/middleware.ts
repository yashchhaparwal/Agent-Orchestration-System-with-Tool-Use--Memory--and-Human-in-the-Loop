// Vercel Routing Middleware: used only in the deployed app (local dev uses the proxy in
// vite.config.ts). It asks for a password on every request, then forwards /api/* to the backend and
// adds the API key there, so the key never reaches the browser.
//
// Vercel environment variables:
//   APP_PASSWORD  password for the web app (at least 12 characters; any user name)
//   BACKEND_URL   the API's address, e.g. https://your-service.onrender.com
//   API_KEY       the same value as the backend's API_KEY
//   DEMO_MODE     "true" for the recorded demo (build it with VITE_DEMO_MODE=true): no password, no
//                 backend and no key; every /api/* call is refused, so nothing private is reachable
// the /middleware entry point has no Node.js dependencies, so it runs in this runtime
import { next, rewrite } from '@vercel/functions/middleware'

declare const process: { env: Record<string, string | undefined> }

const MIN_PASSWORD = 12

const reply = (status: number, detail: string, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify({ status, detail }), {
    status,
    headers: { 'content-type': 'application/problem+json', 'cache-control': 'no-store', ...headers },
  })

async function digest(text: string): Promise<Uint8Array> {
  return new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text)))
}

/** Compares hashes byte by byte, so the time taken says nothing about the password. */
async function samePassword(given: string, expected: string): Promise<boolean> {
  const [a, b] = await Promise.all([digest(given), digest(expected)])
  return a.reduce((diff, byte, i) => diff | (byte ^ b[i]), 0) === 0
}

/** The password part of an HTTP Basic header, or null. */
function basicPassword(header: string | null): string | null {
  if (!header?.startsWith('Basic ')) return null
  try {
    const bytes = Uint8Array.from(atob(header.slice(6)), (c) => c.charCodeAt(0))
    const pair = new TextDecoder().decode(bytes)
    const colon = pair.indexOf(':')
    return colon < 0 ? null : pair.slice(colon + 1)
  } catch {
    return null
  }
}

export default async function middleware(request: Request): Promise<Response> {
  const { APP_PASSWORD, BACKEND_URL, API_KEY, DEMO_MODE } = process.env

  if (DEMO_MODE === 'true') {
    const { pathname } = new URL(request.url)
    return pathname.startsWith('/api/') ? reply(404, 'Recorded demo: there is no backend.') : next()
  }

  // Fail closed: without a proper password nothing is served.
  if (!APP_PASSWORD || APP_PASSWORD.length < MIN_PASSWORD) {
    return reply(503, `Set APP_PASSWORD (at least ${MIN_PASSWORD} characters) in Vercel, then redeploy.`)
  }
  const given = basicPassword(request.headers.get('authorization'))
  if (given === null || !(await samePassword(given, APP_PASSWORD))) {
    return reply(401, 'Password required.', {
      'www-authenticate': 'Basic realm="Foreman", charset="UTF-8"',
    })
  }

  const url = new URL(request.url)
  if (!url.pathname.startsWith('/api/')) return next()

  // The browser sends the saved password by itself, so refuse requests started by other sites.
  const site = request.headers.get('sec-fetch-site')
  const origin = request.headers.get('origin')
  if ((site && site !== 'same-origin' && site !== 'none') || (origin && origin !== url.origin)) {
    return reply(403, 'Cross-site requests are not allowed.')
  }

  const path = url.pathname.slice('/api'.length)
  if (path !== '/health' && !path.startsWith('/v1/')) return reply(404, 'Unknown API path.')
  if (!BACKEND_URL || !API_KEY) {
    return reply(503, 'Set BACKEND_URL and API_KEY in Vercel, then redeploy.')
  }

  const headers = new Headers(request.headers)
  headers.delete('authorization') // the web password is not the backend's business
  headers.delete('cookie')
  headers.set('x-api-key', API_KEY)
  return rewrite(new URL(path + url.search, BACKEND_URL), { request: { headers } })
}
