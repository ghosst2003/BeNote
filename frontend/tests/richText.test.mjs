import test from 'node:test'
import assert from 'node:assert/strict'
import { richSegments, richToDocument, richFromDocument, trimmedRichValue } from '../src/richText.js'

test('formatted text uses Unicode code point offsets across emoji and paragraphs', () => {
  const body = '书📚本\nhello'
  const format = [{ start: 1, end: 3, color: 'red', size: 'large' }, { start: 4, end: 9, color: 'blue' }]
  assert.deepEqual(richFromDocument(richToDocument(body, format)), { body, format })
})

test('trimming a draft adjusts formatting without shifting emoji selections', () => {
  const value = trimmedRichValue('  📚abc \n', [{ start: 1, end: 4, color: 'green' }, { start: 4, end: 7, size: 'small' }])
  assert.deepEqual(value, { body: '📚abc', format: [{ start: 0, end: 2, color: 'green' }, { start: 2, end: 4, size: 'small' }] })
})

test('unknown styles are ignored and rendered text remains plain data', () => {
  const body = '<img src=x onerror=alert(1)> is text'
  const segments = richSegments(body, [{ start: 0, end: 4, color: 'red; background:url(x)' }, { start: 4, end: 8, size: 'large' }])
  assert.equal(segments.map(item => item.text).join(''), body)
  assert.equal(segments[0].color, undefined)
  assert.equal(segments[1].size, 'large')
})

test('bold and italic coexist with colors and sizes across emoji and paragraphs', () => {
  const body = '书📚本\nhello'
  const format = [{ start: 0, end: 3, bold: true, color: 'red' }, { start: 4, end: 9, italic: true, size: 'large' }]
  assert.deepEqual(richFromDocument(richToDocument(body, format)), { body, format })
})

test('emphasis distinguishes adjacent runs and accepts only boolean true', () => {
  const body = 'A📚BC'
  const format = [{ start: 0, end: 1, bold: true }, { start: 1, end: 2, bold: true, italic: true }, { start: 2, end: 3, italic: true }, { start: 3, end: 4, bold: 'true', italic: false }]
  assert.deepEqual(richSegments(body, format), [
    { text: 'A', bold: true }, { text: '📚', bold: true, italic: true }, { text: 'B', italic: true }, { text: 'C' },
  ])
  assert.deepEqual(richFromDocument(richToDocument(body, format)), { body, format: format.slice(0, 3) })
})
