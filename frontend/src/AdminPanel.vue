<script setup>
import { computed, ref, watch } from 'vue'
const props = defineProps({ language: { type: String, required: true }, api: { type: Function, required: true }, currentUser: { type: Object, required: true }, imageUrl: { type: Function, required: true } })
const emit = defineEmits(['close'])
const words = {
  zh: { title:'管理后台', back:'返回我的', reports:'举报', posts:'内容', users:'账号', actions:'操作记录', loading:'正在加载…', error:'操作失败，请检查权限或网络后重试。', retry:'重试', empty:'暂无记录', reason:'举报原因', post:'内容', reporter:'举报用户', pending:'待处理', resolved:'已处理', resolve:'标记已处理', reopen:'重新打开', hidden:'已隐藏', visible:'显示中', deleted:'已删除', hide:'隐藏', restore:'恢复', disabled:'已禁用', enabled:'正常', disable:'禁用', enable:'恢复', admin:'管理员', account:'账号', action:'操作', target:'对象 ID', view:'查看内容', closeView:'收起内容', confirm:'确定执行此操作吗？', unchangeable:'管理员账号不能在这里禁用。' },
  en: { title:'Administration', back:'Back to profile', reports:'Reports', posts:'Posts', users:'Accounts', actions:'Activity log', loading:'Loading…', error:'Could not complete the request. Check your permissions and connection.', retry:'Try again', empty:'No records', reason:'Reason', post:'Post', reporter:'Reporter', pending:'Open', resolved:'Resolved', resolve:'Mark resolved', reopen:'Reopen', hidden:'Hidden', visible:'Visible', deleted:'Deleted', hide:'Hide', restore:'Restore', disabled:'Disabled', enabled:'Active', disable:'Disable', enable:'Restore', admin:'Administrator', account:'Account', action:'Action', target:'Target ID', view:'View post', closeView:'Close post', confirm:'Are you sure you want to make this change?', unchangeable:'Administrator accounts cannot be disabled here.' },
}
const t = computed(() => words[props.language])
const tab = ref('reports'), rows = ref([]), state = ref('loading'), busy = ref(false), expanded = ref(null)
let request = 0
async function load() {
  const current = ++request
  state.value = 'loading'
  try {
    const data = await props.api(`/admin/${tab.value}`)
    if (current === request) { rows.value = data; state.value = 'ready' }
  } catch { if (current === request) state.value = 'error' }
}
async function viewPost(id) {
  if (expanded.value?.id === id) { expanded.value = null; return }
  busy.value = true
  try { expanded.value = await props.api(`/admin/posts/${id}`) }
  catch { state.value = 'error' }
  finally { busy.value = false }
}
async function change(resource, row, value) {
  if (busy.value || !window.confirm(t.value.confirm)) return
  busy.value = true
  try { await props.api(`/admin/${resource}/${row.id}`, { method:'PATCH', body:JSON.stringify({ value }) }); expanded.value = null; await load() }
  catch { state.value = 'error' }
  finally { busy.value = false }
}
watch(tab, load, { immediate:true })
</script>
<template>
  <div class="page inner-page admin-page">
    <header class="page-header"><h1>{{ t.title }}</h1><button class="text-button" @click="emit('close')">{{ t.back }}</button></header>
    <main class="admin-main">
      <div class="categories admin-tabs"><button v-for="name in ['reports','posts','users','actions']" :key="name" :class="{active: tab === name}" @click="tab = name">{{ t[name] }}</button></div>
      <p v-if="state === 'loading'" class="status-text" role="status">{{ t.loading }}</p>
      <div v-else-if="state === 'error'" class="status-text" role="alert">{{ t.error }} <button class="text-button" @click="load">{{ t.retry }}</button></div>
      <p v-else-if="!rows.length" class="status-text">{{ t.empty }}</p>
      <div v-else class="admin-list">
        <article v-for="row in rows" :key="row.id" class="admin-card">
          <template v-if="tab === 'reports'">
            <strong>#{{ row.id }} · {{ row.status === 'resolved' ? t.resolved : t.pending }}</strong>
            <p>{{ t.post }} #{{ row.post_id }} · {{ t.reporter }} #{{ row.user_id }}</p><p>{{ t.reason }}: {{ row.reason }}</p>
            <button :disabled="busy" @click="change('reports', row, row.status !== 'resolved')">{{ row.status === 'resolved' ? t.reopen : t.resolve }}</button> <button :disabled="busy" @click="viewPost(row.post_id)">{{ expanded?.id === row.post_id ? t.closeView : t.view }}</button><div v-if="expanded?.id === row.post_id" class="admin-post-body"><strong>{{ expanded.title }}</strong><p>{{ expanded.body }}</p><img v-for="image in expanded.images" :key="image.id" :src="imageUrl(image.url)" :alt="expanded.title" loading="lazy"><button v-if="!expanded.is_deleted" :disabled="busy" @click="change('posts', {id:row.post_id}, !expanded.is_hidden)">{{ expanded.is_hidden ? t.restore : t.hide }}</button></div>
          </template>
          <template v-else-if="tab === 'posts'">
            <strong>#{{ row.id }} · {{ row.title }}</strong><p>{{ row.author_name }} · {{ row.is_deleted ? t.deleted : row.is_hidden ? t.hidden : t.visible }}</p>
            <button :disabled="busy" @click="viewPost(row.id)">{{ expanded?.id === row.id ? t.closeView : t.view }}</button><div v-if="expanded?.id === row.id" class="admin-post-body"><p>{{ expanded.body }}</p><img v-for="image in expanded.images" :key="image.id" :src="imageUrl(image.url)" :alt="expanded.title" loading="lazy"></div> <button v-if="!row.is_deleted" :disabled="busy" @click="change('posts', row, !row.is_hidden)">{{ row.is_hidden ? t.restore : t.hide }}</button>
          </template>
          <template v-else-if="tab === 'users'">
            <strong>{{ row.display_name }} · #{{ row.id }}</strong><p>{{ row.email }} · {{ row.is_admin ? t.admin : row.is_disabled ? t.disabled : t.enabled }}</p>
            <button v-if="!row.is_admin && row.id !== currentUser.id" :disabled="busy" @click="change('users', row, !row.is_disabled)">{{ row.is_disabled ? t.enable : t.disable }}</button><small v-else>{{ t.unchangeable }}</small>
          </template>
          <template v-else><strong>{{ t.action }}: {{ row.action }}</strong><p>{{ t.admin }} #{{ row.admin_id }} · {{ t.target }} #{{ row.target_id }}</p><small>{{ row.created_at }}</small></template>
        </article>
      </div>
    </main>
  </div>
</template>
