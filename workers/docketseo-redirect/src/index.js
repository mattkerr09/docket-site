import { OLD_PATHS } from './old_urls.js'
export const MODE = 'redirect'
const DESTINATION_HOST = 'checkengineseo.com'
const RAW_ORIGIN = 'https://raw.githubusercontent.com/mattkerr09/docket-site/gh-pages'
const PASSTHROUGH = ['/updater.json', '/offer.json', '/data/knowledge.json', '/bot', '/bot/', '/assets/docket-sample-report.pdf']
const PREFIXES = ['/updates/', '/bot/']

const FORWARDED_HEADERS = ['Range', 'If-Range', 'If-None-Match', 'If-Modified-Since', 'If-Match', 'If-Unmodified-Since', 'Accept']
const CONTENT_TYPES = { json: 'application/json; charset=utf-8', pdf: 'application/pdf', html: 'text/html; charset=utf-8', gz: 'application/gzip', tgz: 'application/gzip', exe: 'application/octet-stream' }
const MOVING = 'Check Engine SEO (formerly Docket SEO) is moving to https://checkengineseo.com. Please try again in a few minutes.'

function passthrough(request) {
  return fetch(request)
}

function isAppPath(path) {
  return PASSTHROUGH.includes(path) || PREFIXES.some((prefix) => path.startsWith(prefix))
}

async function proxy(request, destination, fallbackPath) {
  const servedBy = fallbackPath ? 'docketseo-redirect-fallback' : 'docketseo-redirect'
  const headers = new Headers()
  for (const name of FORWARDED_HEADERS) {
    if (request.headers.has(name)) headers.set(name, request.headers.get(name))
  }

  try {
    const origin = await fetch(destination, { method: request.method, headers, redirect: 'follow' })
    // Follow origin redirects inside the Worker. Never send an updater away.
    if (origin.status >= 500 || (origin.status >= 300 && origin.status < 400 && origin.status !== 304)) {
      if (origin.body) await origin.body.cancel()
      throw new Error('Origin unavailable')
    }
    const responseHeaders = new Headers(origin.headers)
    responseHeaders.set('X-Served-By', servedBy)
    if (fallbackPath) {
      const extension = fallbackPath.split('.').pop().toLowerCase()
      responseHeaders.set('Content-Type', Object.hasOwn(CONTENT_TYPES, extension) ? CONTENT_TYPES[extension] : 'application/octet-stream')
      responseHeaders.set('Cache-Control', 'public, max-age=300')
      responseHeaders.delete('Location')
    }
    return new Response(request.method === 'HEAD' ? null : origin.body, {
      status: origin.status,
      statusText: origin.statusText,
      headers: responseHeaders,
    })
  } catch {
    return new Response(request.method === 'HEAD' ? null : 'Origin unavailable\n', {
      status: 502,
      headers: {
        'Content-Type': 'text/plain; charset=utf-8',
        'Cache-Control': 'no-store',
        'X-Served-By': servedBy,
      },
    })
  }
}

function fallback(request, url) {
  if (!isAppPath(url.pathname)) {
    return new Response(request.method === 'HEAD' ? null : MOVING, {
      status: 503,
      headers: { 'Retry-After': '300', 'Cache-Control': 'no-store', 'Content-Type': 'text/plain; charset=utf-8' },
    })
  }
  let path = url.pathname === '/bot' ? '/bot/' : url.pathname
  if (path.endsWith('/')) path += 'index.html'
  // Keep the original query suffix, including escapes and an empty query.
  const query = request.url.includes('?') ? request.url.slice(request.url.indexOf('?')) : ''
  return proxy(request, `${RAW_ORIGIN}${path}${query}`, path)
}

function isRangedInstaller(request, url) {
  return request.headers.has('Range') && url.pathname.startsWith('/updates/') && url.pathname.toLowerCase().endsWith('.exe')
}

// Bing fix plan, action 1 (20 Nov 2026): Bing never re-read docketseo.app after the 301s, so it still holds the old pages. These two
// answers, and only these two, are served 200 on the apex so Bing can find the old URL list and read each page's 301.
// Everything else keeps its 301 to the same path on checkengineseo.com. No lastmod: the old build dated nearly every page one day.
const OLD_ROBOTS = 'User-agent: *\nAllow: /\nSitemap: https://docketseo.app/sitemap-old.xml\n'
function oldSitemap() {
  const urls = OLD_PATHS.map((path) => `  <url><loc>https://docketseo.app${path}</loc></url>`).join('\n')
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls}\n</urlset>\n`
}
function oldAddressFile(request, url) {
  if (url.hostname !== 'docketseo.app') return null
  const type = url.pathname === '/robots.txt' ? 'text/plain; charset=utf-8'
    : url.pathname === '/sitemap-old.xml' ? 'application/xml; charset=utf-8' : null
  if (!type) return null
  const body = url.pathname === '/robots.txt' ? OLD_ROBOTS : oldSitemap()
  return new Response(request.method === 'HEAD' ? null : body, {
    status: 200,
    headers: { 'Content-Type': type, 'Cache-Control': 'public, max-age=3600', 'X-Served-By': 'docketseo-redirect-old-address' },
  })
}

// IndexNow reads the key file on the host whose addresses are sent, and refuses one that answers with a redirect.
// So the apex hands over the new site's own key file (a public file named after its 32-character key).
const KEY_FILE = /^\/[0-9a-f]{32}\.txt$/

function redirect(request, url) {
  const oldFile = oldAddressFile(request, url)
  if (oldFile) return oldFile
  if (url.hostname === 'docketseo.app' && KEY_FILE.test(url.pathname)) return proxy(request, `https://${DESTINATION_HOST}${url.pathname}`)
  // Use the original suffix to retain escapes, query order and an empty query.
  const destination = request.url.replace(/^https?:\/\/[^/]+/, `https://${DESTINATION_HOST}`)
  if (!isAppPath(url.pathname)) return new Response(null, { status: 301, headers: { Location: destination } })
  // Cloudflare adds gzip to a Worker's subrequest and GitHub gzips the installer, so a Range over that copy comes back
  // with the compressed total and an empty body. A ranged installer request goes to the file's own host instead;
  // clients that resume follow the redirect and keep their Range header. A plain GET is still proxied, never redirected.
  if (isRangedInstaller(request, url)) {
    return new Response(null, { status: 302, headers: { Location: destination, 'Cache-Control': 'no-store' } })
  }
  return proxy(request, destination)
}

export function makeHandler(mode) {
  return {
    async fetch(request) {
      if (mode === 'passthrough') return passthrough(request)
      if (mode !== 'fallback' && mode !== 'redirect') {
        return new Response(request.method === 'HEAD' ? null : 'bad MODE', {
          status: 500,
          headers: { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' },
        })
      }
      const url = new URL(request.url)
      const allowed = url.pathname === '/__redirect-health' ? 'GET' : 'GET, HEAD'
      if (!allowed.split(', ').includes(request.method)) {
        return new Response(request.method === 'HEAD' ? null : 'Method not allowed\n', {
          status: 405,
          headers: { Allow: allowed, 'Content-Type': 'text/plain; charset=utf-8' },
        })
      }
      if (url.pathname === '/__redirect-health') {
        return new Response('ok', {
          headers: { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store', 'X-Mode': mode },
        })
      }
      return mode === 'fallback' ? fallback(request, url) : redirect(request, url)
    },
  }
}

export default makeHandler(MODE)
