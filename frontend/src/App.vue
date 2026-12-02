<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import AdminPanel from './AdminPanel.vue'

const messages = {
  zh: {
    tagline:'记录生活，分享信息', home:'首页', create:'发布', me:'我的', language:'界面语言', discover:'发现', navigation:'主导航',
    heroEyebrow:'分享 · 发现 · 连接', introTitle:'让闲置流动，\n让分享发生。', introText:'发现身边的好物与生活故事。', explore:'浏览内容', feedEyebrow:'社区新鲜事', moments:'最新发布', all:'全部', post:'分享', secondhand:'二手商品',
    loading:'正在加载…', loadError:'加载失败，请检查服务连接后重试。', retry:'重试', empty:'还没有内容，来发布第一条吧。', back:'返回', contact:'联系方式', contactHint:'登录后查看发布者的联系方式。', loginToSee:'登录查看', noContact:'发布者没有提供联系方式。', phone:'手机号码', whatsapp:'WhatsApp 号码', telegram:'Telegram 号码或用户名', price:'价格', currency:'币种',
    createEyebrow:'分享你的信息', composeTitle:'发布内容', composeIntro:'分享生活、闲置好物或其他信息。', typeLabel:'发布类型', titleLabel:'标题', titlePlaceholder:'给内容起个标题', contentLabel:'正文', contentPlaceholder:'描述你想分享的内容', contactLabel:'联系方式（选填）', addContacts:'添加联系方式', addProduct:'发布商品', productHint:'勾选后将显示在商品栏目。', priceHelp:'请输入非负金额，最多两位小数。', contactPrivate:'联系方式仅登录用户可查看。标题、正文和图片对所有访客公开，请只在下方填写联系方式。', phoneHint:'例如 +86 138 0000 0000', whatsappHint:'例如 +44 7700 900000', telegramHint:'例如 @username 或 +44 7700 900000', photos:'添加图片', photoHelp:'支持 JPG、PNG、WebP 图片，可选择多张。', addPhoto:'选择图片', removePhoto:'移除图片', invalidPhoto:'图片无效，请选择 JPG、PNG 或 WebP 图片。', photoAlt:'图片', swipePhotos:'左右滑动查看全部图片', publish:'发布', publishing:'正在发布…', publishMissing:'请填写标题和正文。', invalidPrice:'请输入有效的非负价格。', publishError:'发布失败，请检查输入或稍后重试。',
    profileEyebrow:'你的空间', profileTitle:'我的', welcome:'欢迎来到 BeNote', welcomeText:'登录后发布内容并查看联系方式。', login:'登录', register:'注册', logout:'退出登录', email:'邮箱', password:'密码', passwordHint:'注册密码至少 8 个字符。', displayName:'昵称', authLogin:'登录账号', authRegister:'创建账号', authError:'操作失败，请检查输入或稍后重试。', invalidCredentials:'邮箱或密码不正确。', emailTaken:'这个邮箱已经注册。', validationError:'请检查输入内容是否符合要求。', loginRequired:'请先登录后发布。', settings:'偏好设置', languageHint:'选择你喜欢的语言', about:'关于 BeNote', aboutText:'在这里分享信息，发现生活中的好物。',
    confirmPassword:'再次输入密码', passwordMismatch:'两次输入的密码不一致，请重新输入。', forgotPassword:'忘记密码？', resetRequestTitle:'找回密码', resetRequestHelp:'填写注册邮箱，我们会发送重置密码的链接。', sendReset:'发送重置链接', resetSent:'如果邮箱已注册，重置邮件将发送到该邮箱。请检查收件箱和垃圾邮件。', resetTitle:'设置新密码', resetHelp:'请输入新密码，完成后请重新登录。', newPassword:'新密码', resetSubmit:'重置密码', resetSuccess:'密码已重置，请使用新密码登录。', invalidToken:'链接无效或已过期，请重新申请。', verifyTitle:'验证邮箱', verifyHelp:'请确认你要验证这个邮箱。', verifyButton:'确认验证邮箱', verifySuccess:'邮箱验证成功，现在可以登录。', verifyPendingTitle:'请验证你的邮箱', verifyPending:'验证邮件已发送，请点击邮件中的链接完成验证后再登录。', emailNotVerified:'该邮箱尚未验证，请查看验证邮件。', resendVerification:'重新发送验证邮件', resendSent:'如果该邮箱需要验证，验证邮件将发送到该邮箱。请检查收件箱和垃圾邮件。', mailUnavailable:'邮件服务暂不可用，请稍后重试。', backToLogin:'返回登录', sending:'正在处理…', rateLimited:'请求过于频繁，请稍后再试。',
    like:'点赞', unlike:'取消点赞', comments:'评论', commentPlaceholder:'写下你的评论', commentSubmit:'发表评论', noComments:'还没有评论，来留下第一条吧。', report:'举报', reportReason:'请填写举报原因', reportSubmit:'提交举报', reportSent:'举报已提交。', deletePost:'删除', confirmDelete:'确定删除这条内容吗？删除后无法恢复。', actionError:'操作失败，请检查网络后重试。', languageError:'语言设置保存失败，请重试。', adminPanel:'管理后台', hiddenPost:'已被管理员隐藏',
    share:'分享', shareCopied:'链接已复制，可以分享给朋友。', shareManual:'复制下方链接分享给朋友：', myPosts:'我的发布', myPostsEmpty:'你还没有发布内容，来分享第一条吧。', myPostsLogin:'登录后查看你发布的内容。', myPostsError:'无法加载你的发布，请检查服务连接后重试。', createFirst:'去发布', noPrice:'价格面议', errorAuth:'登录已失效，请重新登录。', details:'查看详情', close:'关闭', author:'发布者', optional:'选填',
  },
  en: {
    tagline:'Moments and information, shared', home:'Home', create:'Create', me:'Me', language:'Language', discover:'Discover', navigation:'Main navigation',
    heroEyebrow:'SHARE · DISCOVER · CONNECT', introTitle:'Give things a new life.\nShare your story.', introText:'Discover useful finds and stories around you.', explore:'Explore posts', feedEyebrow:'FROM THE COMMUNITY', moments:'Latest posts', all:'All', post:'Story', secondhand:'Second-hand',
    loading:'Loading…', loadError:'Could not load posts. Check your connection and try again.', retry:'Try again', empty:'No posts yet. Be the first to share.', back:'Back', contact:'Contact details', contactHint:'Log in to see the author’s contact details.', loginToSee:'Log in to view', noContact:'The author has not provided contact details.', phone:'Phone number', whatsapp:'WhatsApp number', telegram:'Telegram number or username', price:'Price', currency:'Currency',
    createEyebrow:'SHARE WITH THE COMMUNITY', composeTitle:'Create a post', composeIntro:'Share a story, a pre-loved item, or other information.', typeLabel:'Post type', titleLabel:'Title', titlePlaceholder:'Give your post a title', contentLabel:'Description', contentPlaceholder:'Describe what you want to share', contactLabel:'Contact details (optional)', addContacts:'Add contact details', addProduct:'List as a product', productHint:'Listed products also appear in the Products section.', priceHelp:'Enter a non-negative amount with up to two decimal places.', contactPrivate:'Only logged-in users can see these contact details. Your title, description and photos are public, so enter contact details only in the fields below.', phoneHint:'For example +44 7700 900000', whatsappHint:'For example +44 7700 900000', telegramHint:'For example @username or +44 7700 900000', photos:'Add photos', photoHelp:'Choose JPG, PNG or WebP images. You can select multiple photos.', addPhoto:'Choose photos', removePhoto:'Remove photo', invalidPhoto:'Invalid photo. Please choose JPG, PNG or WebP images.', photoAlt:'Photo', swipePhotos:'Swipe to see all photos', publish:'Publish', publishing:'Publishing…', publishMissing:'Please add a title and description.', invalidPrice:'Enter a valid non-negative price.', publishError:'Could not publish. Check your input or try again.',
    profileEyebrow:'YOUR SPACE', profileTitle:'Me', welcome:'Welcome to BeNote', welcomeText:'Log in to post and view contact details.', login:'Log in', register:'Sign up', logout:'Log out', email:'Email', password:'Password', passwordHint:'Use at least 8 characters when signing up.', displayName:'Display name', authLogin:'Log in', authRegister:'Create an account', authError:'Could not complete the request. Check your details or try again.', invalidCredentials:'Incorrect email or password.', emailTaken:'This email is already registered.', validationError:'Please check that your input meets the requirements.', loginRequired:'Please log in to publish.', settings:'Preferences', languageHint:'Choose your preferred language', about:'About BeNote', aboutText:'Share information and discover useful things here.',
    confirmPassword:'Confirm password', passwordMismatch:'The passwords do not match. Please try again.', forgotPassword:'Forgot password?', resetRequestTitle:'Reset your password', resetRequestHelp:'Enter your account email and we will send a password reset link.', sendReset:'Send reset link', resetSent:'If the email is registered, a reset link will be sent. Check your inbox and spam folder.', resetTitle:'Choose a new password', resetHelp:'Enter a new password, then log in again.', newPassword:'New password', resetSubmit:'Reset password', resetSuccess:'Your password has been reset. Please log in with the new password.', invalidToken:'This link is invalid or has expired. Please request a new one.', verifyTitle:'Verify your email', verifyHelp:'Confirm that you want to verify this email address.', verifyButton:'Verify email', verifySuccess:'Your email is verified. You can now log in.', verifyPendingTitle:'Check your email', verifyPending:'We sent a verification email. Follow its link to verify your email before logging in.', emailNotVerified:'This email has not been verified. Please check your verification email.', resendVerification:'Resend verification email', resendSent:'If this email needs verification, a message will be sent. Check your inbox and spam folder.', mailUnavailable:'The email service is temporarily unavailable. Please try again later.', backToLogin:'Back to login', sending:'Please wait…', rateLimited:'Too many requests. Please try again later.',
    like:'Like', unlike:'Unlike', comments:'Comments', commentPlaceholder:'Write a comment', commentSubmit:'Post comment', noComments:'No comments yet. Be the first to comment.', report:'Report', reportReason:'Why are you reporting this post?', reportSubmit:'Submit report', reportSent:'Report submitted.', deletePost:'Delete', confirmDelete:'Delete this post? This cannot be undone.', actionError:'The request failed. Check your connection and try again.', languageError:'Could not save your language. Please try again.', adminPanel:'Administration', hiddenPost:'Hidden by an administrator',
    share:'Share', shareCopied:'Link copied. Share it with a friend.', shareManual:'Copy this link to share:', myPosts:'My posts', myPostsEmpty:'You haven’t posted anything yet. Share your first post.', myPostsLogin:'Log in to see your posts.', myPostsError:'Could not load your posts. Check your connection and try again.', createFirst:'Create a post', noPrice:'Price on request', errorAuth:'Your session has expired. Please log in again.', details:'View details', close:'Close', author:'Author', optional:'Optional',
  },
}
messages.zh.editorTitlePlaceholder = '添加标题'
messages.zh.editorBodyPlaceholder = '添加正文'
messages.en.editorTitlePlaceholder = 'Add a title'
messages.en.editorBodyPlaceholder = 'Add your text'
messages.zh.addComponents = '添加组件'
messages.zh.removeComponent = '移除'
messages.en.addComponents = 'Add components'
messages.en.removeComponent = 'Remove'
messages.zh.publicVisibility = '公开可见'
messages.zh.privateVisibility = '仅自己可见'
messages.zh.visibilityLabel = '谁可以看到'
messages.zh.privateUnavailable = '仅自己可见功能尚未启用，暂不能发布私密内容。'
messages.en.publicVisibility = 'Public'
messages.en.privateVisibility = 'Only me'
messages.en.visibilityLabel = 'Who can see this'
messages.en.privateUnavailable = 'Private posting is not enabled yet. You cannot publish a private post right now.'
messages.zh.contactRequired = '请至少填写一项联系方式。'
messages.en.contactRequired = 'Please provide at least one contact method.'
messages.zh.priceRequired = '请填写商品价格。'
messages.en.priceRequired = 'Please enter a price.'
messages.zh.priceHelp = '价格为必填项，请输入非负金额，最多两位小数。'
messages.en.priceHelp = 'Price is required. Enter a non-negative amount with up to two decimal places.'
messages.zh.privateContactHelp = '此内容仅你自己可见，联系方式也不会向其他用户展示。'
messages.en.privateContactHelp = 'Only you can see this post and its contact details.'
messages.zh.privateProductHelp = '仅自己可见的商品不会出现在公开商品栏目。'
messages.en.privateProductHelp = 'Private products do not appear in the public Products section.'
messages.zh.sheetDone = '完成'
messages.en.sheetDone = 'Done'
messages.zh.products = '商品'
messages.zh.feedFilters = '内容分类'
messages.zh.emptyProducts = '暂时没有商品，来发布第一件吧。'
messages.en.products = 'Products'
messages.en.feedFilters = 'Post categories'
messages.en.emptyProducts = 'No products yet. Be the first to list one.'
let initialLanguage = 'zh'
try { initialLanguage = localStorage.getItem('benote-language') || 'zh' } catch { /* storage can be disabled */ }
const language = ref(['zh', 'en'].includes(initialLanguage) ? initialLanguage : 'zh')
const t = computed(() => messages[language.value])
watch(language, value => {
  document.documentElement.lang = value === 'zh' ? 'zh-CN' : 'en'
  document.title = value === 'zh' ? 'BeNote — 分享与发现' : 'BeNote — Share and discover'
  try { localStorage.setItem('benote-language', value) } catch { /* still usable without storage */ }
}, { immediate: true })

const initialUrl = new URL(location.href)
const actionParams = new URLSearchParams(initialUrl.hash.slice(1))
const initialVerifyToken = actionParams.get('verify_email')
const initialResetToken = actionParams.get('reset_password')
const initialAction = actionParams.has('verify_email') ? 'verify' : actionParams.has('reset_password') ? 'reset' : null
// Keep mail tokens out of the visible URL, browser history and share links.
if (initialAction) { initialUrl.hash = ''; history.replaceState(history.state, '', initialUrl.pathname + initialUrl.search) }
const initialPostId = initialUrl.searchParams.get('post')
const deepLinkId = /^\d+$/.test(initialPostId || '') ? initialPostId : null
const view = ref(initialAction ? 'auth' : deepLinkId ? 'detail' : import.meta.env.DEV && initialUrl.hash === '#preview-create' ? 'create' : 'home'), selected = ref(null), posts = ref([])
const detailState = ref('loading'), shareMessage = ref(''), shareLink = ref('')
let detailRequest = 0
let navigationDepth = 0
const user = ref(null), authReady = ref(false), busy = ref(false), feedState = ref('loading'), notice = ref('')
const feedKind = ref('all')
let feedRequest = 0
const myPosts = ref([]), myPostsState = ref('loading')
let myPostsRequest = 0
const authMode = ref(initialAction || 'login'), returnView = ref('me'), email = ref(''), password = ref(''), passwordConfirm = ref(''), displayName = ref('')
const actionToken = ref(initialVerifyToken || initialResetToken || '')
if (initialAction && !actionToken.value) notice.value = 'invalidToken'
const title = ref(''), body = ref(''), photos = ref([])
const phone = ref(''), whatsapp = ref(''), telegram = ref('')
const includeContacts = ref(false), isProduct = ref(false), price = ref(''), currency = ref('CNY')
watch([phone, whatsapp, telegram, includeContacts], ([phoneValue, whatsappValue, telegramValue, enabled]) => {
  if (notice.value === 'contactRequired' && (!enabled || [phoneValue, whatsappValue, telegramValue].some(value => value.trim()))) notice.value = ''
}, { flush: 'sync' })
watch([price, isProduct], ([value, enabled]) => {
  if (['priceRequired', 'invalidPrice'].includes(notice.value) && (!enabled || value.trim())) notice.value = ''
}, { flush: 'sync' })
const visibility = ref('public'), privatePostsAvailable = ref(false)
const sheetKind = ref(null), editorSheet = ref(null), sheetCloseButton = ref(null)
let sheetTrigger = null, savedSheetOverflow = null
const comments = ref([]), commentsState = ref('loading'), commentBody = ref(''), reportReason = ref(''), showReport = ref(false), actionBusy = ref(false), languageBusy = ref(false)
let commentRequest = 0
const base = import.meta.env.BASE_URL
function imageUrl(url) { return url?.startsWith('/api/') ? `${base}${url.slice(1)}` : url }

function restoreSheetScroll() {
  if (!savedSheetOverflow) return
  document.documentElement.style.overflow = savedSheetOverflow.html
  document.body.style.overflow = savedSheetOverflow.body
  savedSheetOverflow = null
}
async function openEditorSheet(kind, event) {
  if (sheetKind.value) return
  sheetTrigger = event.currentTarget
  sheetKind.value = kind
  savedSheetOverflow = { html: document.documentElement.style.overflow, body: document.body.style.overflow }
  document.documentElement.style.overflow = 'hidden'
  document.body.style.overflow = 'hidden'
  await nextTick()
  if (!editorSheet.value || sheetKind.value !== kind || view.value !== 'create' || !user.value) {
    finishEditorSheet()
    return
  }
  editorSheet.value.showModal()
  sheetCloseButton.value?.focus({ preventScroll: true })
}
function finishEditorSheet() {
  restoreSheetScroll()
  sheetKind.value = null
  if (sheetTrigger?.isConnected && view.value === 'create' && user.value) sheetTrigger.focus({ preventScroll: true })
  sheetTrigger = null
}
function closeEditorSheet() {
  if (editorSheet.value?.open) editorSheet.value.close()
  else finishEditorSheet()
}
function trapEditorSheetFocus(event) {
  if (event.key !== 'Tab' || !editorSheet.value?.open) return
  const controls = Array.from(editorSheet.value.querySelectorAll('button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])'))
    .filter(element => element.getClientRects().length > 0)
  if (!controls.length) { event.preventDefault(); return }
  const first = controls[0], last = controls[controls.length - 1], active = document.activeElement
  if (event.shiftKey && (active === first || !editorSheet.value.contains(active))) { event.preventDefault(); last.focus() }
  else if (!event.shiftKey && (active === last || !editorSheet.value.contains(active))) { event.preventDefault(); first.focus() }
}
function handleEditorBackdrop(event) {
  if (event.target !== editorSheet.value) return
  const bounds = editorSheet.value.getBoundingClientRect()
  if (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom) closeEditorSheet()
}
watch([view, user], ([destination, account]) => {
  if (sheetKind.value && (destination !== 'create' || !account)) closeEditorSheet()
})

async function api(path, options = {}) {
  const response = await fetch(`${base}api${path}`, { credentials: 'same-origin', ...options, headers: { ...(options.body && !(options.body instanceof FormData) ? { 'Content-Type': 'application/json' } : {}), ...options.headers } })
  if (!response.ok) { const error = new Error('Request failed'); error.status = response.status; try { error.code = (await response.json()).detail?.code } catch { /* response may not be JSON */ } throw error }
  return response.status === 204 ? null : response.json()
}
async function loadCapabilities() {
  try { const capabilities = await api('/capabilities'); privatePostsAvailable.value = capabilities.private_posts === true }
  catch { privatePostsAvailable.value = false }
}
async function loadPosts() {
  const request = ++feedRequest
  feedState.value = 'loading'
  try {
    const result = await api(feedKind.value === 'secondhand' ? '/posts?kind=secondhand' : '/posts')
    if (request === feedRequest) { posts.value = result; feedState.value = 'ready' }
  } catch { if (request === feedRequest) feedState.value = 'error' }
}
watch(feedKind, loadPosts)
async function loadMyPosts() {
  if (!user.value || view.value !== 'me') return
  const request = ++myPostsRequest
  const userId = user.value.id
  myPosts.value = []; myPostsState.value = 'loading'
  try {
    const result = await api('/me/posts')
    if (request === myPostsRequest && view.value === 'me' && user.value?.id === userId) {
      myPosts.value = result; myPostsState.value = 'ready'
    }
  } catch (error) {
    if (request !== myPostsRequest || view.value !== 'me' || user.value?.id !== userId) return
    if (error.status === 401) { user.value = null; notice.value = 'errorAuth' }
    else myPostsState.value = 'error'
  }
}
// Clear the previous account's data immediately and ignore in-flight responses after navigation.
watch([view, () => user.value?.id], ([destination, userId]) => {
  ++myPostsRequest
  myPosts.value = []
  myPostsState.value = 'loading'
  if (destination === 'me' && userId != null) loadMyPosts()
}, { flush: 'sync' })
function applyAccountLanguage(account) {
  if (['zh', 'en'].includes(account?.language)) language.value = account.language
}
async function setLanguage(value) {
  if (value === language.value || languageBusy.value) return
  if (!user.value) { language.value = value; return }
  languageBusy.value = true; notice.value = ''
  try { const updated = await api('/auth/me', { method:'PATCH', body:JSON.stringify({language:value}) }); user.value = updated; language.value = value }
  catch (error) { if (error.status === 401) { user.value = null; notice.value = 'errorAuth' } else notice.value = 'languageError' }
  finally { languageBusy.value = false }
}
async function refreshUser() {
  try {
    user.value = await api('/auth/me')
    if (user.value.language) applyAccountLanguage(user.value)
    else { try { user.value = await api('/auth/me', {method:'PATCH',body:JSON.stringify({language:language.value})}) } catch { notice.value = 'languageError' } }
  } catch { user.value = null } finally { authReady.value = true }
}
function urlFor(destination, postId) {
  const url = new URL(location.href)
  if (destination === 'detail' && postId) url.searchParams.set('post', postId)
  else url.searchParams.delete('post')
  return url.pathname + url.search + url.hash
}
async function openPost(post, push = true) {
  const request = ++detailRequest
  selected.value = post
  detailState.value = 'loading'
  shareMessage.value = ''; shareLink.value = ''; comments.value = []; commentsState.value = 'loading'; commentBody.value = ''; reportReason.value = ''; showReport.value = false
  if (push) navigate('detail')
  try {
    const result = await api(`/posts/${post.id}`)
    if (request === detailRequest && view.value === 'detail') { selected.value = result; detailState.value = 'ready'; loadComments(result.id) }
  } catch {
    if (request === detailRequest && view.value === 'detail') detailState.value = 'error'
  }
}
function navigate(destination) {
  if (destination !== view.value) {
    navigationDepth += 1
    history.pushState({ view: destination, postId: selected.value?.id, depth: navigationDepth }, '', urlFor(destination, selected.value?.id))
  }
  view.value = destination; notice.value = ''; shareMessage.value = ''; shareLink.value = ''; window.scrollTo({ top: 0 })
}
function handleBack(event) {
  const state = event.state || { view: 'home', depth: 0 }
  navigationDepth = state.depth || 0
  view.value = state.view || 'home'; notice.value = ''; shareMessage.value = ''; shareLink.value = ''
  if (view.value === 'detail' && state.postId) openPost({ id: state.postId }, false)
  else ++detailRequest
  window.scrollTo({ top: 0 })
}
function handleAuthFragment() {
  const url = new URL(location.href), params = new URLSearchParams(url.hash.slice(1))
  const mode = params.has('verify_email') ? 'verify' : params.has('reset_password') ? 'reset' : null
  if (!mode) return
  actionToken.value = params.get(mode === 'verify' ? 'verify_email' : 'reset_password') || ''
  url.hash = ''
  navigationDepth = 0
  history.replaceState({view:'auth', depth:0}, '', url.pathname + url.search)
  setAuthMode(mode); returnView.value = 'me'; view.value = 'auth'
  if (!actionToken.value) notice.value = 'invalidToken'
  window.scrollTo({top:0})
}
async function sharePost() {
  if (!selected.value?.id) return
  const url = new URL(urlFor('detail', selected.value.id), location.origin).href
  shareMessage.value = ''; shareLink.value = ''
  if (navigator.share) {
    try { await navigator.share({ title: selected.value.title, url }); return }
    catch (error) { if (error.name === 'AbortError') return }
  }
  try {
    if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable')
    await navigator.clipboard.writeText(url)
    shareMessage.value = 'shareCopied'
  } catch {
    shareLink.value = url
  }
}
function setAuthMode(mode) { authMode.value = mode; notice.value = ''; password.value = ''; passwordConfirm.value = '' }
function goAuth(from) { returnView.value = from; setAuthMode('login'); navigate('auth') }
function authFailure(error) {
  return ({ INVALID_CREDENTIALS:'invalidCredentials', EMAIL_TAKEN:'emailTaken', EMAIL_NOT_VERIFIED:'emailNotVerified', INVALID_TOKEN:'invalidToken', PASSWORD_MISMATCH:'passwordMismatch', VALIDATION_ERROR:'validationError', MAIL_UNAVAILABLE:'mailUnavailable', RATE_LIMITED:'rateLimited' })[error.code] || (error.status === 429 ? 'rateLimited' : 'authError')
}
async function submitAuth() {
  if (busy.value) return
  notice.value = ''
  if (authMode.value === 'register' && password.value !== passwordConfirm.value) { notice.value = 'passwordMismatch'; return }
  busy.value = true
  try {
    const data = { email: email.value.trim(), password: password.value }
    if (authMode.value === 'register') {
      data.display_name = displayName.value.trim(); data.password_confirm = passwordConfirm.value; data.language = language.value
      const result = await api('/auth/register', { method:'POST', body:JSON.stringify(data) })
      if (!result?.verification_required) throw new Error('Unexpected registration response')
      setAuthMode('pending'); return
    }
    user.value = await api('/auth/login', { method: 'POST', body: JSON.stringify(data) })
    let languageFailed = false
    if (!user.value.language) {
      // Accounts without a preference inherit this device's language.
      try { user.value = await api('/auth/me', { method:'PATCH', body:JSON.stringify({language:language.value}) }) } catch { languageFailed = true }
    } else applyAccountLanguage(user.value)
    password.value = ''; passwordConfirm.value = ''
    const destination = returnView.value
    navigate(destination)
    if (languageFailed) notice.value = 'languageError'
    if (destination === 'detail' && selected.value) await openPost(selected.value, false)
    await loadPosts()
  } catch (error) { notice.value = authFailure(error) } finally { busy.value = false }
}
async function sendEmailLink(kind) {
  if (busy.value) return
  notice.value = ''; busy.value = true
  try {
    await api(`/auth/${kind === 'reset' ? 'forgot-password' : 'resend-verification'}`, { method:'POST', body:JSON.stringify({ email:email.value.trim(), language:language.value }) })
    notice.value = kind === 'reset' ? 'resetSent' : 'resendSent'
  } catch (error) { notice.value = authFailure(error) } finally { busy.value = false }
}
async function verifyEmail() {
  if (busy.value || !actionToken.value) return
  notice.value = ''; busy.value = true
  try {
    await api('/auth/verify-email', { method:'POST', body:JSON.stringify({token:actionToken.value}) })
    actionToken.value = ''; setAuthMode('login'); notice.value = 'verifySuccess'
  } catch (error) { notice.value = authFailure(error) } finally { busy.value = false }
}
async function resetPassword() {
  if (busy.value || !actionToken.value) return
  notice.value = ''
  if (password.value !== passwordConfirm.value) { notice.value = 'passwordMismatch'; return }
  busy.value = true
  try {
    await api('/auth/reset-password', { method:'POST', body:JSON.stringify({token:actionToken.value,password:password.value,password_confirm:passwordConfirm.value}) })
    actionToken.value = ''; setAuthMode('login'); notice.value = 'resetSuccess'
    // Resetting a password may revoke the current browser's session.
    await refreshUser()
  } catch (error) { notice.value = authFailure(error) } finally { busy.value = false }
}
async function logout() {
  busy.value = true; notice.value = ''
  try {
    await api('/auth/logout', { method: 'POST' }); user.value = null
    // Discard any data retrieved in an authenticated response before rendering again.
    selected.value = null; await loadPosts()
  } catch { notice.value = 'authError' } finally { busy.value = false }
}
async function loadComments(postId = selected.value?.id) {
  if (!postId) return
  const request = ++commentRequest
  commentsState.value = 'loading'
  try { const result = await api(`/posts/${postId}/comments`); if (request === commentRequest && view.value === 'detail' && selected.value?.id === postId) { comments.value = result; commentsState.value = 'ready' } }
  catch { if (request === commentRequest && view.value === 'detail') commentsState.value = 'error' }
}
function requireLogin() {
  if (user.value) return true
  goAuth('detail'); return false
}
function actionFailure(error) {
  if (error.status === 401) { user.value = null; notice.value = 'errorAuth' }
  else notice.value = 'actionError'
}
async function toggleLike() {
  if (!requireLogin() || actionBusy.value) return
  actionBusy.value = true; notice.value = ''
  try { const value = await api(`/posts/${selected.value.id}/like`, selected.value.liked ? {method:'DELETE'} : {method:'POST',body:'{}'}); selected.value.liked = value.liked; selected.value.like_count = value.like_count }
  catch (error) { actionFailure(error) } finally { actionBusy.value = false }
}
async function addComment() {
  if (!requireLogin() || actionBusy.value || !commentBody.value.trim()) return
  actionBusy.value = true; notice.value = ''
  try { await api(`/posts/${selected.value.id}/comments`, {method:'POST',body:JSON.stringify({body:commentBody.value.trim()})}); commentBody.value = ''; await loadComments() }
  catch (error) { actionFailure(error) } finally { actionBusy.value = false }
}
async function submitReport() {
  if (!requireLogin() || actionBusy.value || !reportReason.value.trim()) return
  actionBusy.value = true; notice.value = ''
  try { await api(`/posts/${selected.value.id}/reports`, {method:'POST',body:JSON.stringify({reason:reportReason.value.trim()})}); reportReason.value = ''; showReport.value = false; notice.value = 'reportSent' }
  catch (error) { actionFailure(error) } finally { actionBusy.value = false }
}
async function deletePost(post) {
  if (!user.value || actionBusy.value || !window.confirm(t.value.confirmDelete)) return
  actionBusy.value = true; notice.value = ''
  try {
    await api(`/posts/${post.id}`, {method:'DELETE'})
    if (view.value === 'detail') { selected.value = null; navigate('me') }
    else await loadMyPosts()
    await loadPosts()
  } catch (error) { actionFailure(error) } finally { actionBusy.value = false }
}
function clearPhotos() {
  photos.value.forEach(photo => URL.revokeObjectURL(photo.preview))
  photos.value = []
}
function selectPhotos(event) {
  const files = Array.from(event.target.files || [])
  event.target.value = ''
  if (!files.length) return
  if (files.some(file => !['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || file.size === 0)) {
    notice.value = 'invalidPhoto'
    return
  }
  notice.value = ''
  photos.value.push(...files.map(file => ({ file, preview: URL.createObjectURL(file) })))
}
function removePhoto(index) {
  URL.revokeObjectURL(photos.value[index].preview)
  photos.value.splice(index, 1)
}
async function publish() {
  notice.value = ''
  if (!user.value) { goAuth('create'); return }
  if (!title.value.trim() || !body.value.trim()) { notice.value = 'publishMissing'; return }
  if (includeContacts.value && ![phone.value, whatsapp.value, telegram.value].some(value => value.trim())) { notice.value = 'contactRequired'; document.getElementById('phone')?.focus(); return }
  if (visibility.value === 'private' && !privatePostsAvailable.value) { notice.value = 'privateUnavailable'; return }
  if (isProduct.value && !price.value.trim()) { notice.value = 'priceRequired'; document.getElementById('post-price')?.focus(); return }
  if (isProduct.value && !/^\d{1,10}(?:\.\d{1,2})?$/.test(price.value.trim())) { notice.value = 'invalidPrice'; document.getElementById('post-price')?.focus(); return }
  busy.value = true
  try {
    const data = new FormData()
    const payload = { title: title.value.trim(), body: body.value.trim(), kind: isProduct.value ? 'secondhand' : 'post', price: isProduct.value ? price.value.trim() : null, currency: isProduct.value ? currency.value : null, phone: includeContacts.value ? phone.value.trim() || null : null, whatsapp: includeContacts.value ? whatsapp.value.trim() || null : null, telegram: includeContacts.value ? telegram.value.trim() || null : null }
    if (visibility.value === 'private') payload.visibility = 'private'
    data.append('post', JSON.stringify(payload))
    photos.value.forEach(photo => data.append('images', photo.file))
    const headers = { 'X-Requested-With': 'XMLHttpRequest' }
    if (includeContacts.value) headers['X-Benote-Contacts-Enabled'] = '1'
    const created = await api('/posts/with-images', { method: 'POST', headers, body: data })
    title.value = ''; body.value = ''; phone.value = ''; whatsapp.value = ''; telegram.value = ''; includeContacts.value = false; isProduct.value = false; price.value = ''; currency.value = 'CNY'; visibility.value = 'public'; clearPhotos()
    await loadPosts(); await openPost(created)
  } catch (error) {
    if (error.status === 401) { user.value = null; notice.value = 'errorAuth' }
    else if (['PRIVATE_POSTS_UNAVAILABLE', 'PRIVATE_STORAGE_UNAVAILABLE'].includes(error.code)) { privatePostsAvailable.value = false; notice.value = 'privateUnavailable' }
    else if (error.code === 'CONTACT_REQUIRED') { notice.value = 'contactRequired'; document.getElementById('phone')?.focus() }
    else if (error.code === 'PRICE_REQUIRED') { notice.value = 'priceRequired'; document.getElementById('post-price')?.focus() }
    else if (['INVALID_IMAGE', 'IMAGE_TOO_LARGE', 'TOO_MANY_IMAGES'].includes(error.code)) notice.value = 'invalidPhoto'
    else notice.value = 'publishError'
  } finally { busy.value = false }
}
function formatPrice(post) {
  if (post.price == null) return t.value.noPrice
  try { return new Intl.NumberFormat(language.value === 'zh' ? 'zh-CN' : 'en', { style: 'currency', currency: post.currency || 'CNY' }).format(Number(post.price)) } catch { return `${post.currency || ''} ${post.price}` }
}
function formatDate(value) { if (!value) return ''; const date = new Date(value); return Number.isNaN(date.getTime()) ? '' : new Intl.DateTimeFormat(language.value === 'zh' ? 'zh-CN' : 'en', { dateStyle: 'medium' }).format(date) }
function historyBack() {
  if (navigationDepth > 0) history.back()
  else navigate('home')
}
history.replaceState({ view: view.value, postId: deepLinkId, depth: 0 }, '')
window.addEventListener('popstate', handleBack)
window.addEventListener('hashchange', handleAuthFragment)
onMounted(async () => { loadCapabilities(); await refreshUser(); if (deepLinkId && view.value === 'detail') openPost({ id: deepLinkId }, false); await loadPosts() })
onUnmounted(() => { window.removeEventListener('popstate', handleBack); window.removeEventListener('hashchange', handleAuthFragment); if (editorSheet.value?.open) editorSheet.value.close(); restoreSheetScroll(); clearPhotos() })
</script>

<template>
  <svg class="icon-defs" xmlns="http://www.w3.org/2000/svg" aria-hidden="true"><symbol id="i-home" viewBox="0 0 24 24"><path d="m3 10 9-7 9 7v9a2 2 0 0 1-2 2h-5v-7h-4v7H5a2 2 0 0 1-2-2z"/></symbol><symbol id="i-plus" viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></symbol><symbol id="i-user" viewBox="0 0 24 24"><circle cx="12" cy="8" r="4"/><path d="M4.5 21a7.5 7.5 0 0 1 15 0"/></symbol><symbol id="i-arrow" viewBox="0 0 24 24"><path d="m15 18-6-6 6-6"/></symbol><symbol id="i-share" viewBox="0 0 24 24"><path d="M12 16V3m-5 5 5-5 5 5M5 14v5a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-5"/></symbol><symbol id="i-globe" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18 14 14 0 0 1 0-18"/></symbol></svg>
  <div class="app-shell">
    <div v-if="view === 'home'" class="page home-page">
      <header class="main-header"><button class="brand" @click="navigate('home')" :aria-label="`BeNote · ${t.home}`"><span class="brand-mark">b<span>.</span></span><strong>BeNote</strong></button><span class="header-title">{{ t.discover }}</span><button class="language-pill" @click="setLanguage(language === 'zh' ? 'en' : 'zh')" :disabled="languageBusy" :aria-label="t.language"><svg><use href="#i-globe"/></svg>{{ language === 'zh' ? 'EN' : '中' }}</button></header>
      <main><p v-if="notice === 'languageError' || notice === 'errorAuth'" class="form-result" role="alert">{{ t[notice] }}</p><section id="feed" class="feed"><div class="feed-heading"><div><p class="feed-eyebrow">{{ t.feedEyebrow }}</p><h2 class="feed-title">{{ t.moments }}</h2><p class="feed-subtitle">{{ t.introText }}</p></div></div>
          <div class="feed-categories" role="group" :aria-label="t.feedFilters"><button type="button" :class="{ active: feedKind === 'all' }" :aria-pressed="feedKind === 'all'" @click="feedKind = 'all'">{{ t.all }}</button><button type="button" :class="{ active: feedKind === 'secondhand' }" :aria-pressed="feedKind === 'secondhand'" @click="feedKind = 'secondhand'">{{ t.products }}</button></div>
          <p v-if="feedState === 'loading'" class="status-text" role="status">{{ t.loading }}</p><div v-else-if="feedState === 'error'" class="status-text" role="alert">{{ t.loadError }} <button class="text-button" @click="loadPosts">{{ t.retry }}</button></div><div v-else-if="!posts.length" class="feed-empty"><p>{{ feedKind === 'secondhand' ? t.emptyProducts : t.empty }}</p><button type="button" @click="navigate('create')">{{ t.createFirst }}</button></div>
          <div v-else class="post-grid"><article v-for="item in posts" :key="item.id" class="post-card"><button class="card-open" @click="openPost(item)"><div v-if="item.images?.length" class="card-image"><img :src="imageUrl(item.images[0].url)" :alt="`${item.title} · ${t.photoAlt}`" loading="lazy"></div><div v-else class="card-placeholder"><p class="card-preview">{{ item.body }}</p></div><div class="card-info"><h3>{{ item.title }}</h3><strong v-if="item.price != null" class="card-price">{{ formatPrice(item) }}</strong><div class="card-meta"><span class="avatar sage">{{ (item.author_name || '?').slice(0, 1) }}</span><span class="author-name">{{ item.author_name }}</span></div></div></button></article></div></section></main>
    </div>
    <div v-else-if="view === 'detail'" class="page detail-page"><header class="sub-header"><button class="icon-button" @click="historyBack" :aria-label="t.back"><svg><use href="#i-arrow"/></svg></button><div v-if="detailState === 'ready'" class="detail-author"><span class="avatar sage">{{ (selected.author_name || '?').slice(0, 1) }}</span><span><strong>{{ selected.author_name }}</strong><small>{{ formatDate(selected.created_at) }}</small></span></div><button v-if="detailState === 'ready' && selected.visibility !== 'private'" class="icon-button share-button" @click="sharePost" :aria-label="t.share"><svg><use href="#i-share"/></svg><span>{{ t.share }}</span></button></header><main><p v-if="detailState === 'loading'" class="status-text" role="status">{{ t.loading }}</p><div v-else-if="detailState === 'error'" class="status-text" role="alert">{{ t.loadError }} <button class="text-button" @click="openPost(selected, false)">{{ t.retry }}</button></div><template v-else><div v-if="selected.images?.length" class="gallery-wrap"><div class="detail-gallery" tabindex="0" :aria-label="t.swipePhotos"><img v-for="image in selected.images" :key="image.id" :src="imageUrl(image.url)" :alt="`${selected.title} · ${t.photoAlt}`"></div><span v-if="selected.images.length > 1" class="gallery-hint">{{ t.swipePhotos }} · {{ selected.images.length }}</span></div><article class="detail-copy"><p v-if="shareMessage" class="form-result" role="status">{{ t[shareMessage] }}</p><div v-if="shareLink" class="share-manual"><label for="share-url">{{ t.shareManual }}</label><input id="share-url" :value="shareLink" readonly @focus="$event.target.select()" @click="$event.target.select()"></div><h1>{{ selected.title }}</h1><span v-if="selected.visibility === 'private'" class="private-indicator">{{ t.privateVisibility }}</span><p class="post-body">{{ selected.body }}</p><p v-if="selected.price != null" class="detail-price">{{ formatPrice(selected) }}</p><span class="post-date">{{ formatDate(selected.created_at) }}</span><section v-if="selected.has_contacts" class="contact-card"><h2>{{ t.contact }}</h2><template v-if="!authReady"><p>{{ t.loading }}</p></template><template v-else-if="!user"><p>{{ t.contactHint }}</p><button class="contact-login" @click="goAuth('detail')">{{ t.loginToSee }} ↗</button></template><template v-else><dl><template v-if="selected.phone"><dt>{{ t.phone }}</dt><dd>{{ selected.phone }}</dd></template><template v-if="selected.whatsapp"><dt>{{ t.whatsapp }}</dt><dd>{{ selected.whatsapp }}</dd></template><template v-if="selected.telegram"><dt>{{ t.telegram }}</dt><dd>{{ selected.telegram }}</dd></template></dl></template></section><div class="detail-actions"><button :class="{'is-liked': selected.liked}" :disabled="actionBusy" @click="toggleLike" :aria-label="selected.liked ? t.unlike : t.like">{{ selected.liked ? '♥' : '♡' }} {{ selected.like_count || 0 }} · {{ selected.liked ? t.unlike : t.like }}</button><button v-if="user?.id === selected.author_id" :disabled="actionBusy" @click="deletePost(selected)">{{ t.deletePost }}</button><button v-else @click="user ? showReport = !showReport : goAuth('detail')">{{ t.report }}</button></div><form v-if="showReport" class="community-form" @submit.prevent="submitReport"><label for="report-reason">{{ t.reportReason }}</label><textarea id="report-reason" v-model="reportReason" required maxlength="1000" rows="3"></textarea><button class="community-submit" :disabled="actionBusy">{{ t.reportSubmit }}</button></form><p v-if="notice" class="form-result" role="status">{{ t[notice] }}</p><section class="comment-area"><h2>{{ t.comments }} <span v-if="commentsState === 'ready'">{{ comments.length }}</span></h2><p v-if="commentsState === 'loading'">{{ t.loading }}</p><p v-else-if="commentsState === 'error'" role="alert">{{ t.loadError }} <button class="text-button" @click="loadComments()">{{ t.retry }}</button></p><p v-else-if="!comments.length">{{ t.noComments }}</p><div v-else class="comment-list"><article v-for="comment in comments" :key="comment.id" class="comment"><strong>{{ comment.author_name }}</strong><small>{{ formatDate(comment.created_at) }}</small><p>{{ comment.body }}</p></article></div><form v-if="user" class="community-form" @submit.prevent="addComment"><label for="comment-body">{{ t.commentPlaceholder }}</label><textarea id="comment-body" v-model="commentBody" required maxlength="2000" rows="3" :placeholder="t.commentPlaceholder"></textarea><button class="community-submit" :disabled="actionBusy">{{ t.commentSubmit }}</button></form><button v-else class="text-button" @click="goAuth('detail')">{{ t.login }} · {{ t.commentPlaceholder }}</button></section></article></template></main></div>
    <div v-else-if="view === 'create'" class="page inner-page editor-page" :class="{ 'editor-page-guest': !authReady || !user }">
      <main v-if="!authReady" class="editor-auth-gate"><p class="status-text" role="status">{{ t.loading }}</p></main>
      <main v-else-if="!user" class="editor-auth-gate">
        <div class="inline-notice editor-login-gate"><span>{{ t.loginRequired }}</span><button type="button" class="text-button" @click="goAuth('create')">{{ t.login }} ↗</button></div>
      </main>
      <template v-else>
      <header class="editor-header">
        <button type="button" class="icon-button editor-back" @click="historyBack" :aria-label="t.back"><svg aria-hidden="true"><use href="#i-arrow"/></svg></button>
        <h1 class="visually-hidden">{{ t.composeTitle }}</h1>
      </header>
      <main class="compose-main editor-main">
        <form id="compose-form" @submit.prevent="publish">
          <section class="editor-photos" :aria-label="t.photos">
            <div class="photo-picker">
              <div v-for="(photo, index) in photos" :key="photo.preview" class="photo-preview"><img :src="photo.preview" :alt="`${t.photoAlt} ${index + 1}`"><button type="button" :disabled="busy" :aria-label="`${t.removePhoto} ${index + 1}`" @click="removePhoto(index)">×</button></div>
              <label class="upload-tile"><svg aria-hidden="true"><use href="#i-plus"/></svg><span class="visually-hidden">{{ t.addPhoto }}</span><input class="visually-hidden" type="file" accept="image/jpeg,image/png,image/webp" multiple :disabled="busy" :aria-label="t.addPhoto" aria-describedby="photo-help" @change="selectPhotos"></label>
            </div>
            <p id="photo-help" class="visually-hidden">{{ t.photoHelp }}</p>
            <p v-if="notice === 'invalidPhoto'" class="form-result" role="alert">{{ t.invalidPhoto }}</p>
          </section>
          <section class="editor-writing">
            <label class="visually-hidden" for="post-title">{{ t.titleLabel }}</label>
            <input id="post-title" v-model="title" :placeholder="t.editorTitlePlaceholder" maxlength="80" required>
            <label class="visually-hidden" for="post-content">{{ t.contentLabel }}</label>
            <textarea id="post-content" v-model="body" :placeholder="t.editorBodyPlaceholder" rows="7" maxlength="10000" required></textarea>
          </section>
          <section v-if="includeContacts" id="contact-fields" class="component-details">
            <div class="component-heading"><h2>{{ t.contact }}</h2><button type="button" class="component-remove" :aria-label="`${t.removeComponent} ${t.contact}`" @click="includeContacts = false">{{ t.removeComponent }}</button></div>
            <p class="contact-explanation">{{ visibility === 'private' ? t.privateContactHelp : t.contactPrivate }}</p><p id="contact-required-hint" class="contact-explanation contact-required-hint" :class="{ 'form-result': notice === 'contactRequired' }" :role="notice === 'contactRequired' ? 'alert' : undefined">{{ t.contactRequired }}</p><label for="phone">{{ t.phone }}</label><input id="phone" v-model="phone" type="tel" aria-describedby="contact-required-hint" :aria-invalid="notice === 'contactRequired' ? 'true' : undefined" :placeholder="t.phoneHint" maxlength="100" autocomplete="tel"><label for="whatsapp">{{ t.whatsapp }}</label><input id="whatsapp" v-model="whatsapp" type="tel" aria-describedby="contact-required-hint" :aria-invalid="notice === 'contactRequired' ? 'true' : undefined" :placeholder="t.whatsappHint" maxlength="100"><label for="telegram">{{ t.telegram }}</label><input id="telegram" v-model="telegram" type="text" aria-describedby="contact-required-hint" :aria-invalid="notice === 'contactRequired' ? 'true' : undefined" :placeholder="t.telegramHint" maxlength="100">
          </section>
          <section v-if="isProduct" id="product-fields" class="component-details">
            <div class="component-heading"><h2>{{ t.addProduct }}</h2><button type="button" class="component-remove" :aria-label="`${t.removeComponent} ${t.addProduct}`" @click="isProduct = false">{{ t.removeComponent }}</button></div>
            <p class="contact-explanation">{{ visibility === 'private' ? t.privateProductHelp : t.productHint }}</p><label for="post-price">{{ t.price }}</label><div class="price-fields"><input id="post-price" v-model="price" type="text" inputmode="decimal" required maxlength="13" :aria-invalid="['priceRequired', 'invalidPrice'].includes(notice) ? 'true' : undefined" :aria-describedby="['priceRequired', 'invalidPrice'].includes(notice) ? 'price-help price-error' : 'price-help'" @invalid.prevent="notice = 'priceRequired'; $event.target.focus()"><label for="post-currency" class="visually-hidden">{{ t.currency }}</label><div class="currency-select"><select id="post-currency" v-model="currency"><option value="CNY">CNY</option><option value="USD">USD</option><option value="EUR">EUR</option></select><svg aria-hidden="true"><use href="#i-arrow"/></svg></div></div><p id="price-help" class="contact-explanation price-help">{{ t.priceHelp }}</p><p v-if="notice === 'invalidPrice' || notice === 'priceRequired'" id="price-error" class="form-result" role="alert">{{ t[notice] }}</p>
          </section>
          <section class="visibility-picker">
            <button type="button" class="component-trigger" aria-haspopup="dialog" :aria-expanded="sheetKind === 'visibility'" aria-controls="editor-bottom-sheet" @click="openEditorSheet('visibility', $event)">
              <svg aria-hidden="true"><use :href="visibility === 'public' ? '#i-globe' : '#i-user'"/></svg><span>{{ visibility === 'public' ? t.publicVisibility : t.privateVisibility }}</span><svg class="component-chevron" aria-hidden="true"><use href="#i-arrow"/></svg>
            </button>
            <p v-if="visibility === 'private' && !privatePostsAvailable" class="visibility-notice" role="status">{{ t.privateUnavailable }}</p>
          </section>
          <section class="component-picker">
            <button type="button" class="component-trigger" aria-haspopup="dialog" :aria-expanded="sheetKind === 'components'" aria-controls="editor-bottom-sheet" @click="openEditorSheet('components', $event)">
              <svg aria-hidden="true"><use href="#i-plus"/></svg><span>{{ t.addComponents }}</span><svg class="component-chevron" aria-hidden="true"><use href="#i-arrow"/></svg>
            </button>
          </section>
          <div class="compose-footer"><button class="primary-button" type="submit" :disabled="busy || !authReady">{{ busy ? t.publishing : t.publish }}</button><p v-if="notice && notice !== 'invalidPhoto' && notice !== 'invalidPrice' && notice !== 'priceRequired' && notice !== 'contactRequired'" class="form-result" role="alert">{{ t[notice] }}</p></div>
        </form>
      </main>
      </template>
    </div>
    <div v-else-if="view === 'auth'" class="page inner-page">
      <header class="page-header"><div><p class="eyebrow">{{ t.profileEyebrow }}</p><h1>{{ ({login:t.authLogin, register:t.authRegister, pending:t.verifyPendingTitle, resend:t.verifyTitle, forgot:t.resetRequestTitle, verify:t.verifyTitle, reset:t.resetTitle})[authMode] }}</h1></div></header>
      <main class="compose-main auth-main">
        <div v-if="authMode === 'login' || authMode === 'register'" class="categories auth-tabs"><button :class="{active: authMode === 'login'}" :disabled="busy" @click="setAuthMode('login')">{{ t.login }}</button><button :class="{active: authMode === 'register'}" :disabled="busy" @click="setAuthMode('register')">{{ t.register }}</button></div>
        <form v-if="authMode === 'login' || authMode === 'register'" @submit.prevent="submitAuth">
          <template v-if="authMode === 'register'"><label for="display-name">{{ t.displayName }}</label><input id="display-name" v-model="displayName" autocomplete="nickname" maxlength="80" required></template>
          <label for="email">{{ t.email }}</label><input id="email" v-model="email" type="email" autocomplete="email" maxlength="254" required>
          <label for="password">{{ t.password }}</label><input id="password" v-model="password" type="password" :autocomplete="authMode === 'login' ? 'current-password' : 'new-password'" :minlength="authMode === 'register' ? 8 : undefined" maxlength="128" required>
          <template v-if="authMode === 'register'"><p class="field-hint">{{ t.passwordHint }}</p><label for="confirm-password">{{ t.confirmPassword }}</label><input id="confirm-password" v-model="passwordConfirm" type="password" autocomplete="new-password" minlength="8" maxlength="128" required></template>
          <button v-if="authMode === 'login'" type="button" class="text-button auth-forgot" :disabled="busy" @click="setAuthMode('forgot')">{{ t.forgotPassword }}</button>
          <button class="primary-button" :disabled="busy" type="submit">{{ busy ? t.sending : authMode === 'login' ? t.login : t.register }}</button>
          <button v-if="notice === 'emailNotVerified'" type="button" class="text-button" :disabled="busy" @click="sendEmailLink('verify')">{{ t.resendVerification }}</button>
        </form>
        <section v-else-if="authMode === 'pending'" class="auth-message"><p>{{ t.verifyPending }}</p><p class="auth-email">{{ email }}</p><button class="primary-button" :disabled="busy" @click="sendEmailLink('verify')">{{ busy ? t.sending : t.resendVerification }}</button><button class="text-button" :disabled="busy" @click="setAuthMode('login')">{{ t.backToLogin }}</button></section>
        <form v-else-if="authMode === 'forgot' || authMode === 'resend'" @submit.prevent="sendEmailLink(authMode === 'forgot' ? 'reset' : 'verify')"><p class="auth-intro">{{ authMode === 'forgot' ? t.resetRequestHelp : t.verifyPending }}</p><label for="recovery-email">{{ t.email }}</label><input id="recovery-email" v-model="email" type="email" autocomplete="email" maxlength="254" required><button class="primary-button" :disabled="busy" type="submit">{{ busy ? t.sending : authMode === 'forgot' ? t.sendReset : t.resendVerification }}</button><button type="button" class="text-button" :disabled="busy" @click="setAuthMode('login')">{{ t.backToLogin }}</button></form>
        <section v-else-if="authMode === 'verify'" class="auth-message"><p>{{ t.verifyHelp }}</p><button class="primary-button" :disabled="busy || !actionToken" @click="verifyEmail">{{ busy ? t.sending : t.verifyButton }}</button><button class="text-button" :disabled="busy" @click="setAuthMode('resend')">{{ t.resendVerification }}</button><button class="text-button" :disabled="busy" @click="setAuthMode('login')">{{ t.backToLogin }}</button></section>
        <form v-else-if="authMode === 'reset'" @submit.prevent="resetPassword"><p class="auth-intro">{{ t.resetHelp }}</p><label for="new-password">{{ t.newPassword }}</label><input id="new-password" v-model="password" type="password" autocomplete="new-password" minlength="8" maxlength="128" required><label for="reset-confirm">{{ t.confirmPassword }}</label><input id="reset-confirm" v-model="passwordConfirm" type="password" autocomplete="new-password" minlength="8" maxlength="128" required><button class="primary-button" :disabled="busy || !actionToken" type="submit">{{ busy ? t.sending : t.resetSubmit }}</button><button type="button" class="text-button" :disabled="busy" @click="setAuthMode('forgot')">{{ t.forgotPassword }}</button></form>
        <p v-if="notice" class="form-result" :role="['verifySuccess','resetSuccess','resetSent','resendSent'].includes(notice) ? 'status' : 'alert'">{{ t[notice] }}</p>
      </main>
    </div>
    <AdminPanel v-else-if="view === 'admin' && user?.is_admin" :language="language" :api="api" :current-user="user" :image-url="imageUrl" @close="navigate('me')" />
    <div v-else class="page inner-page"><header class="page-header compact-header"><h1>{{ t.profileTitle }}</h1></header><main class="profile-main"><section class="welcome-card"><div class="profile-avatar">{{ user ? (user.display_name || '?').slice(0, 1) : 'b' }}<span v-if="!user">.</span></div><div class="profile-identity"><h2>{{ user ? user.display_name : t.welcome }}</h2><p>{{ user ? user.email : t.welcomeText }}</p><button v-if="!user" @click="goAuth('me')">{{ t.login }} / {{ t.register }}</button><button v-else @click="logout" :disabled="busy">{{ t.logout }}</button><small v-if="notice" role="alert">{{ t[notice] }}</small></div><div v-if="user && myPostsState === 'ready'" class="profile-post-count"><strong>{{ myPosts.length }}</strong><span>{{ t.myPosts }}</span></div></section><section class="profile-section my-posts-section" aria-labelledby="my-posts-title"><h2 id="my-posts-title" class="profile-label">{{ t.myPosts }}</h2><p v-if="!authReady" class="status-text" role="status">{{ t.loading }}</p><div v-else-if="!user" class="my-posts-message"><p>{{ t.myPostsLogin }}</p><button class="text-button" @click="goAuth('me')">{{ t.login }}</button></div><p v-else-if="myPostsState === 'loading'" class="status-text" role="status">{{ t.loading }}</p><div v-else-if="myPostsState === 'error'" class="my-posts-message" role="alert"><p>{{ t.myPostsError }}</p><button class="text-button" @click="loadMyPosts">{{ t.retry }}</button></div><div v-else-if="!myPosts.length" class="my-posts-message"><p>{{ t.myPostsEmpty }}</p><button class="text-button" @click="navigate('create')">{{ t.createFirst }}</button></div><div v-else class="post-grid"><article v-for="item in myPosts" :key="item.id" class="post-card"><button class="card-open" :disabled="item.is_hidden" @click="openPost(item)"><div v-if="item.images?.length && !item.is_hidden" class="card-image"><img :src="imageUrl(item.images[0].url)" :alt="`${item.title} · ${t.photoAlt}`" loading="lazy"></div><div v-else class="card-placeholder"><p class="card-preview">{{ item.body }}</p></div><div class="card-info"><h3>{{ item.title }}</h3><strong v-if="item.price != null" class="card-price">{{ formatPrice(item) }}</strong><div class="card-meta"><span>{{ formatDate(item.created_at) }}</span></div><small v-if="item.visibility === 'private'" class="private-indicator">{{ t.privateVisibility }}</small><small v-if="item.is_hidden">{{ t.hiddenPost }}</small></div></button><button class="delete-card" :disabled="actionBusy" @click="deletePost(item)">{{ t.deletePost }}</button></article></div></section><section class="profile-section"><p class="profile-label">{{ t.settings }}</p><div class="language-setting"><span class="menu-icon"><svg><use href="#i-globe"/></svg></span><div><strong>{{ t.language }}</strong><small>{{ t.languageHint }}</small></div><div class="language-toggle" :aria-label="t.language"><button :class="{ active: language === 'zh' }" :aria-pressed="language === 'zh'" @click="setLanguage('zh')" :disabled="languageBusy">中文</button><button :class="{ active: language === 'en' }" :aria-pressed="language === 'en'" @click="setLanguage('en')" :disabled="languageBusy">EN</button></div></div></section><p v-if="notice === 'languageError' || notice === 'errorAuth' || notice === 'actionError'" class="form-result" role="alert">{{ t[notice] }}</p><button v-if="user?.is_admin" class="menu-row admin-link" @click="navigate('admin')">{{ t.adminPanel }} →</button><section class="about"><strong>{{ t.about }}</strong><p>{{ t.aboutText }}</p></section></main></div>
    <nav class="bottom-nav" :aria-label="t.navigation"><button type="button" @click="navigate('home')" :class="{active: view === 'home' || view === 'detail'}" :aria-current="view === 'home' || view === 'detail' ? 'page' : undefined"><span class="nav-icon"><svg aria-hidden="true"><use href="#i-home"/></svg></span><span>{{ t.home }}</span></button><button type="button" @click="navigate('create')" :class="{active: view === 'create'}" :aria-current="view === 'create' ? 'page' : undefined"><span class="nav-create"><svg aria-hidden="true"><use href="#i-plus"/></svg></span><span>{{ t.create }}</span></button><button type="button" @click="navigate('me')" :class="{active: view === 'me' || view === 'auth' || view === 'admin'}" :aria-current="view === 'me' || view === 'auth' || view === 'admin' ? 'page' : undefined"><span class="nav-icon"><svg aria-hidden="true"><use href="#i-user"/></svg></span><span>{{ t.me }}</span></button></nav>
  </div>
  <Teleport to="body">
    <dialog id="editor-bottom-sheet" ref="editorSheet" class="editor-sheet" aria-modal="true" aria-labelledby="editor-sheet-title" @close="finishEditorSheet" @click="handleEditorBackdrop" @keydown="trapEditorSheetFocus">
      <div v-if="sheetKind" class="editor-sheet-content">
        <header class="editor-sheet-header">
          <h2 id="editor-sheet-title">{{ sheetKind === 'visibility' ? t.visibilityLabel : t.addComponents }}</h2>
          <button ref="sheetCloseButton" type="button" class="sheet-close" :aria-label="t.close" @click="closeEditorSheet"><svg aria-hidden="true"><use href="#i-plus"/></svg></button>
        </header>
        <fieldset v-if="sheetKind === 'visibility'" class="sheet-options">
          <legend class="visually-hidden">{{ t.visibilityLabel }}</legend>
          <label class="sheet-option"><span>{{ t.publicVisibility }}</span><input v-model="visibility" name="post-visibility" type="radio" value="public" @change="notice = ''"></label>
          <label class="sheet-option"><span>{{ t.privateVisibility }}</span><input v-model="visibility" name="post-visibility" type="radio" value="private" @change="notice = ''"></label>
        </fieldset>
        <div v-else class="sheet-options">
          <label class="sheet-option"><span>{{ t.addContacts }}</span><input v-model="includeContacts" type="checkbox"></label>
          <label class="sheet-option"><span>{{ t.addProduct }}</span><input v-model="isProduct" type="checkbox"></label>
        </div>
        <p v-if="sheetKind === 'visibility' && visibility === 'private' && !privatePostsAvailable" class="visibility-notice sheet-notice" role="status">{{ t.privateUnavailable }}</p>
        <button type="button" class="sheet-done" @click="closeEditorSheet">{{ t.sheetDone }}</button>
      </div>
    </dialog>
  </Teleport>
</template>
