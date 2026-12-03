// Stored values may come from older clients, so accept only full, safe inputs.
function cleanPhone(value) {
  if (typeof value !== 'string') return null
  const text = value.trim()
  if (!text || !/^\+?[0-9 ().\-\t]+$/.test(text) || /\(\s*0\s*\)/.test(text)) return null
  const compact = text.replace(/[ ().\-\t]/g, '')
  return /^\+?\d{3,17}$/.test(compact) ? compact : null
}

function internationalDigits(value) {
  const phone = cleanPhone(value)
  if (!phone) return null
  // Require an explicit international prefix; do not guess a local country code.
  const digits = phone.startsWith('+') ? phone.slice(1) : phone.startsWith('00') ? phone.slice(2) : null
  return digits && /^[1-9]\d{6,14}$/.test(digits) ? digits : null
}

export function phoneLink(value) {
  const phone = cleanPhone(value)
  return phone ? `tel:${phone}` : null
}

export function whatsappLink(value) {
  const digits = internationalDigits(value)
  return digits ? `https://wa.me/${digits}` : null
}

export function telegramLink(value) {
  const digits = internationalDigits(value)
  if (digits) return `https://t.me/+${digits}`
  if (typeof value !== 'string') return null
  const text = value.trim()
  // Telegram usernames use only ASCII letters, numbers and underscores.
  if (!/^@?[A-Za-z][A-Za-z0-9_]{3,31}$/.test(text)) return null
  const username = text.replace(/^@/, '')
  const reserved = new Set(['share', 'login', 'joinchat', 'addstickers', 'addemoji', 'addlist', 'addtheme', 'addstyle', 'auth', 'boost', 'call', 'confirmphone', 'contact', 'giftcode', 'invoice', 'nft', 'proxy', 'setlanguage', 'socks', 'web'])
  return reserved.has(username.toLowerCase()) ? null : `https://t.me/${username}`
}
