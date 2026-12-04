<script setup>
import { Mark, mergeAttributes } from '@tiptap/core'
import StarterKit from '@tiptap/starter-kit'
import { EditorContent, useEditor } from '@tiptap/vue-3'
import { ref, watch } from 'vue'
import { richColors, richSizes, richToDocument, richFromDocument } from './richText.js'

const props = defineProps({ modelValue: { type: String, default: '' }, bodyFormat: { type: Array, default: () => [] }, t: { type: Object, required: true }, inputId: { type: String, required: true } })
const emit = defineEmits(['update:modelValue', 'update:bodyFormat'])
const selectionPresent = ref(false), selectedColor = ref(''), selectedSize = ref(''), selectedBold = ref(false), selectedItalic = ref(false), hint = ref('')
let lastValue = props.modelValue, lastFormat = JSON.stringify(props.bodyFormat)

// Render only fixed classes from a whitelist; never trust HTML or CSS supplied by a post.
const RichStyle = Mark.create({
  name: 'richStyle',
  addAttributes() { return { color: { default: null }, size: { default: null }, bold: { default: null }, italic: { default: null } } },
  parseHTML() { return [{ tag: 'span[data-rich-style]' }] },
  renderHTML({ mark }) {
    const color = richColors.includes(mark.attrs.color) ? `rich-color-${mark.attrs.color}` : ''
    const size = richSizes.includes(mark.attrs.size) ? `rich-size-${mark.attrs.size}` : ''
    const bold = mark.attrs.bold === true ? 'rich-bold' : ''
    const italic = mark.attrs.italic === true ? 'rich-italic' : ''
    return ['span', mergeAttributes({ 'data-rich-style': '', class: [color, size, bold, italic].filter(Boolean).join(' ') }), 0]
  },
})

function updateSelection(editor) {
  selectionPresent.value = !editor.state.selection.empty
  const attrs = editor.getAttributes('richStyle')
  selectedColor.value = richColors.includes(attrs.color) ? attrs.color : ''
  selectedSize.value = richSizes.includes(attrs.size) ? attrs.size : ''
  selectedBold.value = editor.isActive('richStyle', { bold: true })
  selectedItalic.value = editor.isActive('richStyle', { italic: true })
}
const editor = useEditor({
  extensions: [StarterKit.configure({ bold: false, italic: false, strike: false, code: false, codeBlock: false, heading: false, blockquote: false, bulletList: false, orderedList: false, listItem: false, horizontalRule: false, link: false, underline: false }), RichStyle],
  content: richToDocument(props.modelValue, props.bodyFormat),
  editorProps: {
    attributes: { id: props.inputId, role: 'textbox', 'aria-multiline': 'true', 'aria-label': props.t.contentLabel, class: 'rich-editor-input' },
    handlePaste(view, event) {
      const text = event.clipboardData?.getData('text/plain')
      if (text == null) return false
      event.preventDefault()
      if (text) view.dispatch(view.state.tr.insertText(text.replace(/\r\n?/g, '\n')))
      return true
    },
  },
  onUpdate({ editor: instance }) {
    const value = richFromDocument(instance.getJSON())
    lastValue = value.body; lastFormat = JSON.stringify(value.format)
    emit('update:modelValue', value.body); emit('update:bodyFormat', value.format)
  },
  onSelectionUpdate({ editor: instance }) { updateSelection(instance) },
})

watch(() => [props.modelValue, props.bodyFormat], ([body, format]) => {
  if (!editor.value || (body === lastValue && JSON.stringify(format) === lastFormat)) return
  lastValue = body; lastFormat = JSON.stringify(format)
  editor.value.commands.setContent(richToDocument(body, format), { emitUpdate: false })
}, { deep: true })
watch(() => props.t.contentLabel, value => {
  if (editor.value) editor.value.view.dom.setAttribute('aria-label', value)
})

function setFormat(attribute, event) {
  if (!editor.value || editor.value.state.selection.empty) { hint.value = 'richSelectText'; event.target.value = ''; return }
  const value = event.target.value
  if (value && !(attribute === 'color' ? richColors : richSizes).includes(value)) return
  editor.value.chain().focus().setMark('richStyle', { [attribute]: value || null }).run()
  hint.value = ''
  updateSelection(editor.value)
}
function toggleEmphasis(attribute) {
  if (!editor.value || editor.value.state.selection.empty) { hint.value = 'richSelectText'; return }
  const active = editor.value.isActive('richStyle', { [attribute]: true })
  editor.value.chain().focus().setMark('richStyle', { [attribute]: active ? null : true }).run()
  hint.value = ''
  updateSelection(editor.value)
}
</script>

<template>
  <div class="rich-editor">
    <div class="rich-editor-field">
      <span v-if="!modelValue" class="rich-editor-placeholder" aria-hidden="true">{{ t.editorBodyPlaceholder }}</span>
      <EditorContent :editor="editor" />
    </div>
    <div class="rich-toolbar" role="group" :aria-label="t.richFormatting">
      <span class="rich-toolbar-label">{{ t.richFormatting }}</span>
      <label class="rich-toolbar-control"><span class="visually-hidden">{{ t.richColor }}</span><select :value="selectedColor" :aria-label="t.richColor" @change="setFormat('color', $event)"><option value="">{{ t.richColorDefault }}</option><option value="red">{{ t.richRed }}</option><option value="orange">{{ t.richOrange }}</option><option value="green">{{ t.richGreen }}</option><option value="blue">{{ t.richBlue }}</option><option value="purple">{{ t.richPurple }}</option></select></label>
      <label class="rich-toolbar-control"><span class="visually-hidden">{{ t.richSize }}</span><select :value="selectedSize" :aria-label="t.richSize" @change="setFormat('size', $event)"><option value="">{{ t.richSizeNormal }}</option><option value="small">{{ t.richSizeSmall }}</option><option value="large">{{ t.richSizeLarge }}</option></select></label>
      <div class="rich-emphasis-controls"><button type="button" class="rich-emphasis-button" :class="{ active: selectedBold }" :aria-label="t.richBold" :title="t.richBold" :aria-pressed="selectedBold" @mousedown.prevent @click="toggleEmphasis('bold')"><strong aria-hidden="true">B</strong></button><button type="button" class="rich-emphasis-button" :class="{ active: selectedItalic }" :aria-label="t.richItalic" :title="t.richItalic" :aria-pressed="selectedItalic" @mousedown.prevent @click="toggleEmphasis('italic')"><em aria-hidden="true">I</em></button></div>
    </div>
    <p class="rich-editor-help" :role="hint ? 'status' : undefined">{{ t[hint || 'richHelp'] }}</p>
  </div>
</template>
