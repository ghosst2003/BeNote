import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// Build with VITE_BASE_PATH=/benote/ when mounted below an existing site.
const base = process.env.VITE_BASE_PATH || '/'
if (!/^\/(?:[A-Za-z0-9_-]+\/)*$/.test(base)) throw new Error('VITE_BASE_PATH must be an absolute path ending in /, for example /benote/')

// Opt-in local preview only. Production owns the image files: use its existing
// API for image reads, multipart publication, and editing, but keep other APIs local.
// Capabilities must also come from the live writer: the local database may be
// upgraded before the production write endpoints support a new feature.
// A preview cookie is intentionally distinct from the ordinary local cookie.
const remoteOrigin = process.env.BENOTE_REMOTE_IMAGE_ORIGIN
const remotePrefix = `${base}__benote_remote_images__`
let remoteTarget
if (remoteOrigin) {
  const parsed = new URL(remoteOrigin)
  if (parsed.protocol !== 'https:' || parsed.username || parsed.password || parsed.pathname !== '/' || parsed.search || parsed.hash) {
    throw new Error('BENOTE_REMOTE_IMAGE_ORIGIN must be an HTTPS origin without a path, credentials, query, or fragment')
  }
  remoteTarget = parsed.origin
}

const previewRemoteImages = {
  name: 'benote-preview-remote-images',
  apply: 'serve',
  configureServer(server) {
    if (!remoteTarget) return
    server.middlewares.use((req, res, next) => {
      const url = req.url || ''
      // Only the middleware may direct a request into the private proxy route.
      if (url.startsWith(remotePrefix)) { res.statusCode = 404; res.end(); return }
      const path = url.split('?', 1)[0]
      const imagePrefix = `${base}api/images/`
      const imageId = path.startsWith(imagePrefix) ? path.slice(imagePrefix.length) : ''
      const commentImagePrefix = `${base}api/comment-images/`
      const commentImageId = path.startsWith(commentImagePrefix) ? path.slice(commentImagePrefix.length) : ''
      const isImage = req.method === 'GET' && (/^\d+$/.test(imageId) || /^\d+$/.test(commentImageId))
      const isCapabilities = req.method === 'GET' && path === `${base}api/capabilities`
      const isUpload = req.method === 'POST' && path === `${base}api/posts/with-images`
      const postPrefix = `${base}api/posts/`
      const editId = path.startsWith(postPrefix) && path.endsWith('/edit') ? path.slice(postPrefix.length, -'/edit'.length) : ''
      const isEdit = req.method === 'POST' && /^\d+$/.test(editId)
      const commentUploadId = path.startsWith(postPrefix) && path.endsWith('/comments/with-images') ? path.slice(postPrefix.length, -'/comments/with-images'.length) : ''
      const isCommentUpload = req.method === 'POST' && /^\d+$/.test(commentUploadId)
      const isCommentDelete = req.method === 'DELETE' && /^\d+\/comments\/\d+$/.test(path.startsWith(postPrefix) ? path.slice(postPrefix.length) : '')
      if (!isImage && !isUpload && !isEdit && !isCommentUpload && !isCommentDelete && !isCapabilities) return next()
      if (isCapabilities) req.benotePublicCapabilities = true
      if (isUpload || isEdit || isCommentUpload || isCommentDelete) {
        // Never translate an arbitrary cross-site Origin into a trusted origin.
        // Preview is intentionally limited to an HTTP loopback host.
        const host = req.headers.host || ''
        if (!/^(?:127\.0\.0\.1|localhost|\[::1\]):\d+$/i.test(host) || req.headers.origin !== `http://${host}`) {
          res.statusCode = 403; res.end(); return
        }
        req.benoteTrustedPreviewUpload = true
      }
      req.url = remotePrefix + url.slice(base.length)
      next()
    })
  },
}

const proxy = {}
if (remoteTarget) {
  proxy[remotePrefix] = {
    target: remoteTarget,
    changeOrigin: true,
    rewrite: path => '/' + path.slice(remotePrefix.length),
    configure(proxyServer) {
      proxyServer.on('proxyReq', (proxyReq, req) => {
        // Forward only the preview session, renamed for the production API.
        const previewCookie = !req.benotePublicCapabilities && (req.headers.cookie || '').split(';').map(part => part.trim()).find(part => part.startsWith('benote_preview_session='))
        if (previewCookie) proxyReq.setHeader('cookie', `benote_session=${previewCookie.slice('benote_preview_session='.length)}`)
        else proxyReq.removeHeader('cookie')
        if (req.benoteTrustedPreviewUpload) proxyReq.setHeader('origin', remoteTarget)
      })
      // These endpoints do not need to mutate preview cookies.
      proxyServer.on('proxyRes', proxyRes => { delete proxyRes.headers['set-cookie'] })
    },
  }
}
proxy[`${base}api`] = {
  target: process.env.BENOTE_API_PROXY || 'http://127.0.0.1:8000',
  rewrite: path => path.replace(new RegExp(`^${base}api`), '/api'),
}

export default defineConfig({
  base,
  plugins: [vue(), previewRemoteImages],
  server: { proxy },
})
