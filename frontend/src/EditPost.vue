<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import RichTextEditor from './lazyRichEditor.js'
import { trimmedRichValue } from './richText.js'

const props = defineProps({ postId: { type: Number, required: true }, api: { type: Function, required: true }, imageUrl: { type: Function, required: true }, t: { type: Object, required: true }, canSave: Boolean, privatePostsAvailable: Boolean, richTextAvailable: Boolean })
const emit = defineEmits(['cancel', 'saved', 'auth-error'])
const state = ref('loading'), busy = ref(false), notice = ref(''), revision = ref('')
const title = ref(''), body = ref(''), bodyFormat = ref([]), originalHasFormat = ref(false), photos = ref([])
const phone = ref(''), whatsapp = ref(''), telegram = ref(''), includeContacts = ref(false)
const isProduct = ref(false), price = ref(''), currency = ref('CNY'), visibility = ref('public'), originalVisibility = ref('public')
const sheet = ref(null), sheetKind = ref(null)
let trigger = null, oldOverflow = null
const hasContact = computed(() => [phone.value, whatsapp.value, telegram.value].some(value => value.trim()))

async function load() {
  state.value = 'loading'; notice.value = ''
  try {
    const result = await props.api(`/posts/${props.postId}/edit`)
    const post = result.post
    revision.value = result.revision; title.value = post.title; body.value = post.body
    bodyFormat.value = Array.isArray(post.body_format) ? post.body_format : []; originalHasFormat.value = bodyFormat.value.length > 0
    phone.value = post.phone || ''; whatsapp.value = post.whatsapp || ''; telegram.value = post.telegram || ''
    includeContacts.value = !!post.has_contacts; isProduct.value = post.kind === 'secondhand'
    price.value = post.price == null ? '' : String(post.price); currency.value = post.currency || 'CNY'
    originalVisibility.value = visibility.value = post.visibility
    photos.value = (post.images || []).map(image => ({ id: image.id, preview: props.imageUrl(image.url) }))
    state.value = 'ready'
  } catch (error) {
    state.value = 'error'
    if (error.status === 401) emit('auth-error')
  }
}
function addPhotos(event) {
  const files = Array.from(event.target.files || []); event.target.value = ''
  if (files.some(file => !['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || !file.size)) { notice.value = 'invalidPhoto'; return }
  notice.value = ''
  photos.value.push(...files.map(file => ({ file, preview: URL.createObjectURL(file) })))
}
function removePhoto(index) {
  if (photos.value[index].file) URL.revokeObjectURL(photos.value[index].preview)
  photos.value.splice(index, 1)
}
async function openSheet(kind, event) {
  trigger = event.currentTarget; sheetKind.value = kind
  oldOverflow = [document.documentElement.style.overflow, document.body.style.overflow]
  document.documentElement.style.overflow = document.body.style.overflow = 'hidden'
  await nextTick(); sheet.value?.showModal()
}
function closeSheet() { sheet.value?.close() }
function sheetClosed() {
  sheetKind.value = null
  if (oldOverflow) { [document.documentElement.style.overflow, document.body.style.overflow] = oldOverflow; oldOverflow = null }
  trigger?.focus(); trigger = null
}
function backdrop(event) { if (event.target === sheet.value) closeSheet() }
onUnmounted(() => { photos.value.forEach(photo => { if (photo.file) URL.revokeObjectURL(photo.preview) }); if (oldOverflow) { [document.documentElement.style.overflow, document.body.style.overflow] = oldOverflow } })
onMounted(load)
async function save() {
  notice.value = ''
  if (!props.canSave || busy.value) return
  const formatted = trimmedRichValue(body.value, bodyFormat.value)
  if (!title.value.trim() || !formatted.body) { notice.value = 'publishMissing'; return }
  if (Array.from(formatted.body).length > 10000 || formatted.format.length > 256) { notice.value = 'richLimit'; return }
  if (!props.richTextAvailable && (formatted.format.length || originalHasFormat.value)) { notice.value = 'richUnavailable'; return }
  if (includeContacts.value && !hasContact.value) { notice.value = 'contactRequired'; document.getElementById('edit-phone')?.focus(); return }
  if (isProduct.value && !price.value.trim()) { notice.value = 'priceRequired'; document.getElementById('edit-price')?.focus(); return }
  if (isProduct.value && !/^\d{1,10}(?:\.\d{1,2})?$/.test(price.value.trim())) { notice.value = 'invalidPrice'; document.getElementById('edit-price')?.focus(); return }
  if (visibility.value === 'private' && originalVisibility.value !== 'private' && !props.privatePostsAvailable) { notice.value = 'privateUnavailable'; return }
  const data = new FormData()
  const payload = {title: title.value.trim(), body: formatted.body, kind: isProduct.value ? 'secondhand' : 'post', price: isProduct.value ? price.value.trim() : null, currency: isProduct.value ? currency.value : null, phone: includeContacts.value ? phone.value.trim() || null : null, whatsapp: includeContacts.value ? whatsapp.value.trim() || null : null, telegram: includeContacts.value ? telegram.value.trim() || null : null, visibility: visibility.value}
  if (props.richTextAvailable) payload.body_format = formatted.format
  data.append('post', JSON.stringify(payload))
  data.append('keep_images', JSON.stringify(photos.value.filter(photo => photo.id).map(photo => photo.id)))
  data.append('revision', revision.value)
  photos.value.filter(photo => photo.file).forEach(photo => data.append('images', photo.file))
  const headers = { 'X-Requested-With': 'XMLHttpRequest' }
  if (includeContacts.value) headers['X-Benote-Contacts-Enabled'] = '1'
  if (props.richTextAvailable) headers['X-Benote-Text-Format-Version'] = '2'
  busy.value = true
  try { emit('saved', await props.api(`/posts/${props.postId}/edit`, {method: 'POST', headers, body: data})) }
  catch (error) {
    if (error.status === 401) { emit('auth-error'); notice.value = 'errorAuth' }
    else if (error.status === 409) notice.value = 'editConflict'
    else if (error.code === 'CONTACT_REQUIRED') notice.value = 'contactRequired'
    else if (error.code === 'PRICE_REQUIRED') notice.value = 'priceRequired'
    else if (['INVALID_IMAGE', 'IMAGE_TOO_LARGE', 'TOO_MANY_IMAGES'].includes(error.code)) notice.value = 'invalidPhoto'
    else if (['PRIVATE_POSTS_UNAVAILABLE', 'PRIVATE_STORAGE_UNAVAILABLE'].includes(error.code)) notice.value = 'privateUnavailable'
    else if (error.code === 'POST_EDIT_UNAVAILABLE') notice.value = 'editUnavailable'
    else notice.value = 'editError'
  } finally { busy.value = false }
}
</script>

<template>
  <div class="page inner-page editor-page">
    <header class="editor-header"><button type="button" class="icon-button editor-back" :aria-label="t.back" @click="emit('cancel')"><svg aria-hidden="true"><use href="#i-arrow"/></svg></button><h1 class="edit-heading">{{ t.editPost }}</h1><span class="edit-header-spacer"></span></header>
    <main class="compose-main editor-main">
      <p v-if="state === 'loading'" class="status-text" role="status">{{ t.loading }}</p>
      <p v-else-if="state === 'error'" class="status-text" role="alert">{{ t.editLoadError }} <button class="text-button" @click="load">{{ t.retry }}</button></p>
      <form v-else @submit.prevent="save">
        <section class="editor-photos" :aria-label="t.photos"><div class="photo-picker">
          <div v-for="(photo, index) in photos" :key="photo.preview" class="photo-preview"><img :src="photo.preview" :alt="`${t.photoAlt} ${index + 1}`"><button type="button" :disabled="busy" :aria-label="`${t.removePhoto} ${index + 1}`" @click="removePhoto(index)">×</button></div>
          <label class="upload-tile"><svg aria-hidden="true"><use href="#i-plus"/></svg><span class="visually-hidden">{{ t.addPhoto }}</span><input class="visually-hidden" type="file" accept="image/jpeg,image/png,image/webp" multiple :disabled="busy" :aria-label="t.addPhoto" @change="addPhotos"></label>
        </div></section>
        <section class="editor-writing"><label class="visually-hidden" for="edit-title">{{ t.titleLabel }}</label><input id="edit-title" v-model="title" :placeholder="t.editorTitlePlaceholder" maxlength="80" required><RichTextEditor v-model="body" v-model:body-format="bodyFormat" input-id="edit-body" :t="t" /></section>
        <section v-if="includeContacts" class="component-details"><div class="component-heading"><h2>{{ t.contact }}</h2><button type="button" class="component-remove" @click="includeContacts = false">{{ t.removeComponent }}</button></div><p class="contact-explanation">{{ visibility === 'private' ? t.privateContactHelp : t.contactPrivate }}</p><p class="contact-explanation">{{ t.contactRequired }}</p>
          <label for="edit-phone">{{ t.phone }}</label><input id="edit-phone" v-model="phone" type="tel" :placeholder="t.phoneHint" maxlength="100" autocomplete="tel"><label for="edit-whatsapp">{{ t.whatsapp }}</label><input id="edit-whatsapp" v-model="whatsapp" type="tel" :placeholder="t.whatsappHint" maxlength="100"><label for="edit-telegram">{{ t.telegram }}</label><input id="edit-telegram" v-model="telegram" :placeholder="t.telegramHint" maxlength="100">
        </section>
        <section v-if="isProduct" class="component-details"><div class="component-heading"><h2>{{ t.addProduct }}</h2><button type="button" class="component-remove" @click="isProduct = false">{{ t.removeComponent }}</button></div><p class="contact-explanation">{{ visibility === 'private' ? t.privateProductHelp : t.productHint }}</p><label for="edit-price">{{ t.price }}</label><div class="price-fields"><input id="edit-price" v-model="price" type="text" inputmode="decimal" maxlength="13"><label class="visually-hidden" for="edit-currency">{{ t.currency }}</label><div class="currency-select"><select id="edit-currency" v-model="currency"><option v-if="!['CNY','USD','EUR'].includes(currency)" :value="currency">{{ currency }}</option><option value="CNY">CNY</option><option value="USD">USD</option><option value="EUR">EUR</option></select><svg aria-hidden="true"><use href="#i-arrow"/></svg></div></div><p class="contact-explanation price-help">{{ t.priceHelp }}</p></section>
        <section class="visibility-picker"><button type="button" class="component-trigger" aria-haspopup="dialog" @click="openSheet('visibility', $event)"><svg aria-hidden="true"><use :href="visibility === 'public' ? '#i-globe' : '#i-user'"/></svg><span>{{ visibility === 'public' ? t.publicVisibility : t.privateVisibility }}</span><svg class="component-chevron" aria-hidden="true"><use href="#i-arrow"/></svg></button></section>
        <section class="component-picker"><button type="button" class="component-trigger" aria-haspopup="dialog" @click="openSheet('components', $event)"><svg aria-hidden="true"><use href="#i-plus"/></svg><span>{{ t.addComponents }}</span><svg class="component-chevron" aria-hidden="true"><use href="#i-arrow"/></svg></button></section>
        <div class="compose-footer"><p v-if="!canSave" class="edit-preview-notice" role="status">{{ t.editPreview }}</p><button class="primary-button" type="submit" :disabled="busy || !canSave">{{ busy ? t.editSaving : t.editSave }}</button><p v-if="notice" class="form-result" role="alert">{{ t[notice] }}</p></div>
      </form>
    </main>
    <Teleport to="body"><dialog ref="sheet" class="editor-sheet" aria-modal="true" aria-labelledby="edit-sheet-title" @close="sheetClosed" @click="backdrop"><div v-if="sheetKind" class="editor-sheet-content"><header class="editor-sheet-header"><h2 id="edit-sheet-title">{{ sheetKind === 'visibility' ? t.visibilityLabel : t.addComponents }}</h2><button type="button" class="sheet-close" :aria-label="t.close" @click="closeSheet"><svg aria-hidden="true"><use href="#i-plus"/></svg></button></header>
      <fieldset v-if="sheetKind === 'visibility'" class="sheet-options"><legend class="visually-hidden">{{ t.visibilityLabel }}</legend><label class="sheet-option"><span>{{ t.publicVisibility }}</span><input v-model="visibility" type="radio" name="edit-visibility" value="public"></label><label class="sheet-option"><span>{{ t.privateVisibility }}</span><input v-model="visibility" type="radio" name="edit-visibility" value="private"></label></fieldset>
      <div v-else class="sheet-options"><label class="sheet-option"><span>{{ t.addContacts }}</span><input v-model="includeContacts" type="checkbox"></label><label class="sheet-option"><span>{{ t.addProduct }}</span><input v-model="isProduct" type="checkbox"></label></div><p v-if="sheetKind === 'visibility' && visibility === 'private' && originalVisibility !== 'private' && !privatePostsAvailable" class="visibility-notice">{{ t.privateUnavailable }}</p><button type="button" class="sheet-done" @click="closeSheet">{{ t.sheetDone }}</button></div></dialog></Teleport>
  </div>
</template>
