import { defineAsyncComponent, defineComponent, h } from 'vue'

const LoadFailure = defineComponent({
  setup: () => () => h('p', { class: 'form-result', role: 'alert' }, '文字编辑器加载失败，请检查网络后重新打开页面。 / The editor could not load. Check your connection and reopen this page.'),
})

export default defineAsyncComponent({
  loader: () => import('./RichTextEditor.vue'),
  errorComponent: LoadFailure,
  timeout: 15000,
  onError(_error, retry, fail, attempts) { if (attempts < 3) retry(); else fail() },
})
