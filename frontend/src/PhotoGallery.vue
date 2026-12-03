<script setup>
import { nextTick, onMounted, onUnmounted, ref, watch } from 'vue'

const props = defineProps({
  images: { type: Array, required: true },
  title: { type: String, required: true },
  imageUrl: { type: Function, required: true },
  t: { type: Object, required: true },
})
const gallery = ref(null), dots = ref(null), current = ref(0)
let observer

function updateCurrent() {
  const element = gallery.value
  if (!element || !element.clientWidth) return
  current.value = Math.max(0, Math.min(props.images.length - 1, Math.round(element.scrollLeft / element.clientWidth)))
}
function showPhoto(index) {
  const element = gallery.value
  if (!element || !element.clientWidth || index < 0 || index >= props.images.length) return
  const reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  element.scrollTo({ left: index * element.clientWidth, behavior: reducedMotion ? 'auto' : 'smooth' })
}
function onKeydown(event) {
  if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return
  event.preventDefault()
  showPhoto(current.value + (event.key === 'ArrowRight' ? 1 : -1))
}
watch(current, async index => {
  await nextTick()
  const container = dots.value
  const button = container?.querySelectorAll('button')[index]
  if (!container || !button) return
  const outer = container.getBoundingClientRect(), inner = button.getBoundingClientRect()
  if (inner.left < outer.left) container.scrollLeft -= outer.left - inner.left
  else if (inner.right > outer.right) container.scrollLeft += inner.right - outer.right
})
onMounted(() => {
  if (typeof ResizeObserver === 'undefined' || !gallery.value) return
  observer = new ResizeObserver(() => {
    const element = gallery.value
    if (element && element.clientWidth) element.scrollTo({ left: current.value * element.clientWidth, behavior: 'auto' })
  })
  observer.observe(gallery.value)
})
onUnmounted(() => observer?.disconnect())
</script>

<template>
  <div class="gallery-wrap">
    <div ref="gallery" class="detail-gallery" tabindex="0" :aria-label="t.swipePhotos" @scroll.passive="updateCurrent" @keydown="onKeydown">
      <img v-for="(image, index) in images" :key="image.id" :src="imageUrl(image.url)" :alt="`${title} · ${t.photoAlt} ${index + 1}`">
    </div>
    <div v-if="images.length > 1" ref="dots" class="gallery-dots-scroll" :aria-label="t.photoNavigation">
      <div class="gallery-dots-track">
        <button v-for="(_, index) in images" :key="images[index].id" type="button" class="gallery-dot" :class="{ active: current === index }" :aria-label="`${t.photoAlt} ${index + 1} / ${images.length}`" :aria-current="current === index ? 'true' : undefined" @click="showPhoto(index)"><span aria-hidden="true"></span></button>
      </div>
    </div>
  </div>
</template>
