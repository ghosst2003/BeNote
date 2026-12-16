"""Exercise preview routing and credential isolation without network requests."""
import subprocess
from pathlib import Path


def test_edit_proxy_is_exact_and_requires_trusted_preview_origin():
    frontend = Path(__file__).resolve().parents[2] / 'frontend'
    script = r"""
import assert from 'node:assert/strict'
process.env.BENOTE_REMOTE_IMAGE_ORIGIN = 'https://example.test'
process.env.VITE_BASE_PATH = '/'
const {default: config} = await import('./vite.config.js')
const plugin = config.plugins.find(p => p.name === 'benote-preview-remote-images')
let middleware
plugin.configureServer({middlewares: {use(fn) { middleware = fn }}})
function route(method, url, headers = {host: '127.0.0.1:5204', origin: 'http://127.0.0.1:5204'}) {
  const req = {method, url, headers}
  const res = {statusCode: 200, ended: false, end() { this.ended = true }}
  let next = false
  middleware(req, res, () => { next = true })
  return {req, res, next}
}
const edit = route('POST', '/api/posts/123/edit?x=1')
assert.equal(edit.req.url, '/__benote_remote_images__api/posts/123/edit?x=1')
assert.equal(edit.req.benoteTrustedPreviewUpload, true)
assert.equal(edit.next, true)
for (const [method, path] of [
  ['GET', '/api/posts/123/edit'], ['POST', '/api/posts/x/edit'],
  ['POST', '/api/posts/123/edit/'], ['POST', '/api/posts/123/edit/extra'],
  ['PUT', '/api/posts/123/edit'],
]) {
  const result = route(method, path)
  assert.equal(result.req.url, path)
  assert.equal(result.next, true)
  assert.equal(result.req.benoteTrustedPreviewUpload, undefined)
}
for (const headers of [
  {host: '127.0.0.1:5204'},
  {host: '127.0.0.1:5204', origin: 'https://evil.test'},
  {host: 'evil.test:5204', origin: 'http://evil.test:5204'},
]) {
  const result = route('POST', '/api/posts/123/edit', headers)
  assert.equal(result.res.statusCode, 403)
  assert.equal(result.res.ended, true)
  assert.equal(result.next, false)
}
assert.equal(route('POST', '/api/posts/with-images').req.benoteTrustedPreviewUpload, true)
assert.equal(route('GET', '/api/images/5').req.url, '/__benote_remote_images__api/images/5')
assert.equal(route('GET', '/api/comment-images/5').req.url, '/__benote_remote_images__api/comment-images/5')
const commentUpload = route('POST', '/api/posts/123/comments/with-images?x=1')
assert.equal(commentUpload.req.url, '/__benote_remote_images__api/posts/123/comments/with-images?x=1')
assert.equal(commentUpload.req.benoteTrustedPreviewUpload, true)
assert.equal(route('POST', '/api/posts/123/comments/with-images', {host: '127.0.0.1:5204', origin: 'https://evil.test'}).res.statusCode, 403)
const commentDelete = route('DELETE', '/api/posts/123/comments/456')
assert.equal(commentDelete.req.url, '/__benote_remote_images__api/posts/123/comments/456')
assert.equal(commentDelete.req.benoteTrustedPreviewUpload, true)
assert.equal(route('DELETE', '/api/posts/123/comments/456', {host: '127.0.0.1:5204', origin: 'https://evil.test'}).res.statusCode, 403)
assert.equal(route('DELETE', '/api/posts/x/comments/456').req.url, '/api/posts/x/comments/456')
assert.equal(route('GET', '/api/posts/123/comments/456').req.url, '/api/posts/123/comments/456')
for (const path of ['/api/comment-images/x', '/api/comment-images/5/extra', '/api/posts/x/comments/with-images', '/api/posts/123/comments/with-images/extra']) {
  const method = path.includes('comment-images') ? 'GET' : 'POST'
  assert.equal(route(method, path).req.url, path)
}
const capabilities = route('GET', '/api/capabilities?refresh=1')
assert.equal(capabilities.req.url, '/__benote_remote_images__api/capabilities?refresh=1')
assert.equal(capabilities.req.benotePublicCapabilities, true)
assert.equal(route('POST', '/api/capabilities').req.url, '/api/capabilities')
assert.equal(route('GET', '/api/capabilities/extra').req.url, '/api/capabilities/extra')
assert.equal(route('POST', '/__benote_remote_images__/api/posts/123/edit').res.statusCode, 404)

const handlers = {}
config.server.proxy['/__benote_remote_images__'].configure({on(event, fn) { handlers[event] = fn }})
function forwarded(req) {
  const headers = {}
  handlers.proxyReq({setHeader(k, v) { headers[k] = v }, removeHeader(k) { delete headers[k] }}, req)
  return headers
}
edit.req.headers.cookie = 'benote_session=ordinary; benote_preview_session=preview-token; other=private'
assert.deepEqual(forwarded(edit.req), {cookie: 'benote_session=preview-token', origin: 'https://example.test'})
edit.req.headers.cookie = 'benote_session=ordinary; other=private'
assert.deepEqual(forwarded(edit.req), {origin: 'https://example.test'})
capabilities.req.headers.cookie = 'benote_preview_session=preview-token'
assert.deepEqual(forwarded(capabilities.req), {})
const response = {headers: {'set-cookie': 'benote_session=changed', 'content-type': 'application/json'}}
handlers.proxyRes(response)
assert.deepEqual(response.headers, {'content-type': 'application/json'})
"""
    result = subprocess.run(['node', '--input-type=module', '-e', script], cwd=frontend, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_remote_proxy_is_disabled_without_remote_origin():
    frontend = Path(__file__).resolve().parents[2] / 'frontend'
    script = r"""
import assert from 'node:assert/strict'
delete process.env.BENOTE_REMOTE_IMAGE_ORIGIN
const {default: config} = await import('./vite.config.js')
let registered = false
config.plugins.find(p => p.name === 'benote-preview-remote-images')
  .configureServer({middlewares: {use() { registered = true }}})
assert.equal(registered, false)
assert.ok(!Object.keys(config.server.proxy).some(key => key.includes('__benote_remote_images__')))
"""
    result = subprocess.run(['node', '--input-type=module', '-e', script], cwd=frontend, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
