export const richColors = ['red', 'orange', 'green', 'blue', 'purple']
export const richSizes = ['small', 'large']

function safeStyle(item) {
  const style = {}
  if (richColors.includes(item?.color)) style.color = item.color
  if (richSizes.includes(item?.size)) style.size = item.size
  if (item?.bold === true) style.bold = true
  if (item?.italic === true) style.italic = true
  return style
}
function sameStyle(a, b) { return a.color === b.color && a.size === b.size && a.bold === b.bold && a.italic === b.italic }

// Positions in the API are Unicode code points, not UTF-16 code units.
export function richSegments(body, ranges) {
  const chars = Array.from(body || '')
  const valid = Array.isArray(ranges) ? ranges.filter(r => Number.isInteger(r?.start) && Number.isInteger(r?.end) && r.start >= 0 && r.end > r.start && r.end <= chars.length && Object.keys(safeStyle(r)).length) : []
  const segments = []
  let index = 0
  for (const range of valid) {
    if (range.start < index) continue
    if (range.start > index) segments.push({ text: chars.slice(index, range.start).join('') })
    segments.push({ text: chars.slice(range.start, range.end).join(''), ...safeStyle(range) })
    index = range.end
  }
  if (index < chars.length) segments.push({ text: chars.slice(index).join('') })
  return segments
}

export function richToDocument(body, ranges) {
  const paragraphs = [{ type: 'paragraph', content: [] }]
  for (const segment of richSegments(body, ranges)) {
    const pieces = segment.text.split('\n')
    pieces.forEach((text, index) => {
      if (index) paragraphs.push({ type: 'paragraph', content: [] })
      if (!text) return
      const style = safeStyle(segment)
      const node = { type: 'text', text }
      if (Object.keys(style).length) node.marks = [{ type: 'richStyle', attrs: { color: style.color || null, size: style.size || null, bold: style.bold || null, italic: style.italic || null } }]
      paragraphs.at(-1).content.push(node)
    })
  }
  return { type: 'doc', content: paragraphs }
}

export function richFromDocument(document) {
  let body = '', position = 0
  const format = []
  const blocks = document?.content || []
  blocks.forEach((block, blockIndex) => {
    if (blockIndex) { body += '\n'; position++ }
    for (const node of block.content || []) {
      const text = node.type === 'hardBreak' ? '\n' : (node.type === 'text' ? node.text || '' : '')
      const length = Array.from(text).length
      if (!length) continue
      const mark = (node.marks || []).find(item => item.type === 'richStyle')
      const style = safeStyle(mark?.attrs)
      if (Object.keys(style).length) {
        const previous = format.at(-1)
        if (previous && previous.end === position && sameStyle(previous, style)) previous.end += length
        else format.push({ start: position, end: position + length, ...style })
      }
      body += text; position += length
    }
  })
  return { body, format }
}

export function trimmedRichValue(body, ranges) {
  // Python's str.strip includes U+001C–U+001F and U+0085, which JS \s omits.
  const leading = body.match(/^[\s\u001c-\u001f\u0085]*/u)?.[0] || ''
  const text = body.replace(/^[\s\u001c-\u001f\u0085]+|[\s\u001c-\u001f\u0085]+$/gu, '')
  const start = Array.from(leading).length, end = start + Array.from(text).length
  return { body: text, format: (ranges || []).map(range => ({ ...range, start: Math.max(range.start, start) - start, end: Math.min(range.end, end) - start })).filter(range => range.end > range.start) }
}
