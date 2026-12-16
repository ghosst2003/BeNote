import { test } from 'node:test'
import assert from 'node:assert/strict'
import { postShareUrl, socialShareLinks } from '../src/share.js'

const token = 'e4e291c0baac4ccab44845bb35ca6312'
test('public share links use a stable opaque identifier and configured origin', () => {
  assert.equal(postShareUrl(token, '/', 'https://example.test/', 'http://127.0.0.1:5204'), `https://example.test/api/share/${token}`)
  assert.equal(postShareUrl(token, '/benote/', '', 'https://example.test'), `https://example.test/benote/api/share/${token}`)
  assert.throws(() => postShareUrl(42, '/', '', 'https://example.test'))
  assert.throws(() => postShareUrl('1&private=1', '/', '', 'https://example.test'))
})

test('social destinations encode a public title and opaque link accurately', () => {
  const url = `https://example.test/api/share/${token}`, title = '书 & Books'
  const links = socialShareLinks(url, title)
  assert.equal(new URL(links.facebook).searchParams.get('u'), url)
  assert.equal(new URL(links.whatsapp).searchParams.get('text'), `${title}\n${url}`)
  assert.equal(new URL(links.telegram).searchParams.get('url'), url)
  assert.equal(new URL(links.telegram).searchParams.get('text'), title)
})
