// Build a clean public link. A local preview may supply its public HTTPS origin.
export function postShareUrl(id, basePath, publicBase, currentOrigin) {
  if (!/^[a-f0-9]{32}$/.test(String(id))) throw new Error('Invalid public post identifier')
  const url = new URL(basePath, publicBase || currentOrigin)
  if (!['http:', 'https:'].includes(url.protocol)) throw new Error('Invalid share origin')
  url.pathname = `${url.pathname.replace(/\/+$/, '')}/api/share/${String(id)}`
  url.search = ''; url.hash = ''
  return url.href
}

export function socialShareLinks(url, title) {
  const facebook = new URL('https://www.facebook.com/sharer/sharer.php')
  facebook.searchParams.set('u', url)
  const whatsapp = new URL('https://wa.me/')
  whatsapp.searchParams.set('text', `${title}\n${url}`)
  const telegram = new URL('https://t.me/share/url')
  telegram.searchParams.set('url', url)
  telegram.searchParams.set('text', title)
  return { facebook: facebook.href, whatsapp: whatsapp.href, telegram: telegram.href }
}
