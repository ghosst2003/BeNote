<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import AdminPanel from './AdminPanel.vue'
import PasswordInput from './PasswordInput.vue'
import EditPost from './EditPost.vue'
import RichTextEditor from './lazyRichEditor.js'
import { richSegments, trimmedRichValue } from './richText.js'
import PhotoGallery from './PhotoGallery.vue'
import { postShareUrl, socialShareLinks } from './share.js'
import { phoneLink, whatsappLink, telegramLink } from './contactLinks.js'
import { PhHeart, PhChatCircle, PhPencilSimple, PhDotsThree, PhFlag, PhSmiley, PhImageSquare } from '@phosphor-icons/vue'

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
Object.assign(messages.zh, { editPost: '编辑帖子', editSave: '保存修改', editSaving: '正在保存…', editLoadError: '无法加载帖子，请重试。', editError: '保存失败，请检查输入或稍后重试。', editConflict: '帖子已在其他地方修改，请返回后重新打开编辑，避免覆盖新的内容。', editUnavailable: '编辑暂不可用，请稍后重试。', editPreview: '本机预览：当前可查看和调整编辑页面，服务器更新后才能保存。' })
Object.assign(messages.en, { editPost: 'Edit post', editSave: 'Save changes', editSaving: 'Saving…', editLoadError: 'Could not load this post. Please try again.', editError: 'Could not save your changes. Check your input or try again.', editConflict: 'This post has changed elsewhere. Go back and reopen it to avoid overwriting newer changes.', editUnavailable: 'Editing is temporarily unavailable. Please try again later.', editPreview: 'Local preview: you can try the editor; saving will be available after the server is updated.' })
Object.assign(messages.zh, { callPhone: '拨打电话', openWhatsApp: '打开 WhatsApp 聊天', openTelegram: '打开 Telegram 聊天', phoneLinkHint: '请复制号码后拨打。', whatsappLinkHint: '填写带国际区号的号码（如 +86）即可打开聊天。', telegramLinkHint: '请填写带国际区号的号码或 Telegram 用户名。' })
Object.assign(messages.en, { callPhone: 'Call phone number', openWhatsApp: 'Open WhatsApp chat', openTelegram: 'Open Telegram chat', phoneLinkHint: 'Copy the number to call it.', whatsappLinkHint: 'Use a number with its international prefix (such as +44) to open a chat.', telegramLinkHint: 'Use a number with its international prefix or a Telegram username.' })
Object.assign(messages.zh, { writeSomething: '说点什么…', commentCount: '条评论', morePostActions: '更多帖子操作', replyLogin: '登录后发表评论' })
Object.assign(messages.en, { writeSomething: 'Write a comment…', commentCount: 'comments', morePostActions: 'More post options', replyLogin: 'Log in to comment' })
Object.assign(messages.zh, { richFormatting:'文字格式', richColor:'文字颜色', richColorDefault:'默认颜色', richRed:'红色', richOrange:'橙色', richGreen:'绿色', richBlue:'蓝色', richPurple:'紫色', richSize:'文字大小', richSizeNormal:'标准大小', richSizeSmall:'小', richSizeLarge:'大', richHelp:'选中文字后设置颜色或大小。', richSelectText:'请先选中要设置的文字。', richUnavailable:'当前只能预览文字格式，服务器更新后才能保存带格式的内容。', richLimit:'正文最多 10000 个字符，格式片段最多 256 段。', richLoadError:'文字编辑器加载失败，请检查网络后重新打开发布页。' })
Object.assign(messages.en, { richFormatting:'Text formatting', richColor:'Text color', richColorDefault:'Default color', richRed:'Red', richOrange:'Orange', richGreen:'Green', richBlue:'Blue', richPurple:'Purple', richSize:'Text size', richSizeNormal:'Normal size', richSizeSmall:'Small', richSizeLarge:'Large', richHelp:'Select text to change its color or size.', richSelectText:'Select the text you want to format first.', richUnavailable:'Formatting is available to preview; saving formatted text requires a server update.', richLimit:'Use up to 10,000 characters and 256 formatted sections.', richLoadError:'The editor could not load. Check your connection and reopen this page.' })
Object.assign(messages.zh, { richBold:'粗体', richItalic:'斜体', richHelp:'选中文字后设置颜色、大小、粗体或斜体。' })
Object.assign(messages.en, { richBold:'Bold', richItalic:'Italic', richHelp:'Select text to change its color, size, bold or italic style.' })
Object.assign(messages.zh, { richColorDefault:'颜色', richSizeNormal:'字号' })
Object.assign(messages.en, { richColorDefault:'Color', richSizeNormal:'Size' })
Object.assign(messages.zh, { sendComment: '发送', commentEmoji: '常用表情', insertEmoji: '插入表情' })
Object.assign(messages.en, { sendComment: 'Send', commentEmoji: 'Common emoji', insertEmoji: 'Insert emoji' })
Object.assign(messages.zh, { replyComment: '回复', deleteComment: '删除', confirmDeleteComment: '确定删除这条评论吗？已有回复会保留。', commentDeleted: '评论已删除', replyingTo: '回复', commentThreadUnavailable: '评论回复和删除功能将在服务器更新后可用。', commentActionError: '操作失败，请稍后重试。' })
Object.assign(messages.en, { replyComment: 'Reply', deleteComment: 'Delete', confirmDeleteComment: 'Delete this comment? Existing replies will remain.', commentDeleted: 'Comment deleted', replyingTo: 'Replying to', commentThreadUnavailable: 'Comment replies and deletion will be available after the server is updated.', commentActionError: 'Could not complete the action. Please try again.' })
Object.assign(messages.zh, { commentAddImages:'添加图片', commentRemoveImage:'移除图片', commentImageUnavailable:'评论图片将在服务器更新后可发送。', commentImageInvalid:'请选择 JPG、PNG 或 WebP 图片，最多 9 张。', commentImageAlt:'评论图片' })
Object.assign(messages.en, { commentAddImages:'Add photos', commentRemoveImage:'Remove photo', commentImageUnavailable:'Comment photos can be sent after the server is updated.', commentImageInvalid:'Choose up to 9 JPG, PNG or WebP images.', commentImageAlt:'Comment photo' })
messages.zh.photoNavigation = '选择图片'
messages.en.photoNavigation = 'Choose photo'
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
messages.zh.privateProductHelp = '这个商品帖子仅你自己可见。'
messages.en.privateProductHelp = 'Only you can see this product post.'
messages.zh.productHint = '发布后，帖子会显示商品价格。'
messages.en.productHint = 'The price will appear on your post.'
Object.assign(messages.zh, { shareTo: '分享到', copyLink: '复制链接', linkCopied: '链接已复制', shareSystem: '系统分享', shareWechatCopied: '链接已复制，请打开微信粘贴分享。', shareInstagramCopied: '链接已复制，请在 Instagram 支持链接的位置粘贴。', shareSelectCopy: '复制下面的链接分享：', shareWechatManual: '请复制下面的链接，打开微信粘贴分享：', shareInstagramManual: '请复制下面的链接，在 Instagram 支持链接的位置粘贴：', wechat: '微信' })
Object.assign(messages.en, { shareTo: 'Share to', copyLink: 'Copy link', linkCopied: 'Link copied', shareSystem: 'System share', shareWechatCopied: 'Link copied. Open WeChat to paste and share it.', shareInstagramCopied: 'Link copied. Paste it where Instagram supports links.', shareSelectCopy: 'Copy this link to share:', shareWechatManual: 'Copy this link, then paste it in WeChat:', shareInstagramManual: 'Copy this link, then paste it where Instagram supports links:', wechat: 'WeChat' })
messages.zh.shareLinkUnavailable = '新版分享链接暂不可用，待系统升级后可使用。'
messages.en.shareLinkUnavailable = 'The new sharing link will be available after the system is updated.'
messages.zh.postActions = '帖子操作'
messages.en.postActions = 'Post options'
messages.zh.sheetDone = '完成'
messages.en.sheetDone = 'Done'
messages.zh.searchPosts = '搜索帖子'
messages.zh.searchAction = '搜索'
messages.zh.searchPlaceholder = '搜索帖子、商品或关键词'
messages.zh.clearSearch = '清空搜索'
messages.zh.searchEmpty = '没有找到相关内容，换个关键词试试。'
messages.zh.searchPrompt = '输入关键词，搜索帖子和商品。'
messages.zh.searchError = '搜索失败，请重试。'
messages.en.searchPosts = 'Search posts'
messages.en.searchAction = 'Search'
messages.en.searchPlaceholder = 'Search posts, products or keywords'
messages.en.clearSearch = 'Clear search'
messages.en.searchEmpty = 'No results found. Try a different keyword.'
messages.en.searchPrompt = 'Enter a keyword to search posts and products.'
messages.en.searchError = 'Search failed. Please try again.'
messages.zh.showPassword = '显示'
messages.zh.hidePassword = '隐藏'
messages.en.showPassword = 'Show'
messages.en.hidePassword = 'Hide'
messages.zh.loadMore = '加载更多'
messages.en.loadMore = 'Load more'
messages.zh.loadingMore = '正在加载…'
messages.en.loadingMore = 'Loading…'
messages.zh.loadMoreError = '加载更多失败，请重试。'
messages.en.loadMoreError = 'Could not load more posts. Please try again.'
messages.zh.feedChanged = '列表已更新，请刷新后继续浏览。'
messages.en.feedChanged = 'The feed has changed. Refresh it to continue.'
messages.zh.refreshFeed = '刷新列表'
messages.en.refreshFeed = 'Refresh feed'
let initialLanguage = 'zh'
try { initialLanguage = localStorage.getItem('benote-language') || 'zh' } catch { /* storage can be disabled */ }
const language = ref(['zh', 'en'].includes(initialLanguage) ? initialLanguage : 'zh')
const documentPostTitle = ref('')
function refreshDocumentTitle() {
  document.title = documentPostTitle.value
    ? `${documentPostTitle.value} — BeNote`
    : (language.value === 'zh' ? 'BeNote — 分享与发现' : 'BeNote — Share and discover')
}
const t = computed(() => messages[language.value])
watch(language, value => {
  document.documentElement.lang = value === 'zh' ? 'zh-CN' : 'en'
  refreshDocumentTitle()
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
const deepLinkId = /^(?:\d{1,20}|[a-f0-9]{32})$/.test(initialPostId || '') ? initialPostId : null
const initialPublicPostId = /^[a-f0-9]{32}$/.test(deepLinkId || '') ? deepLinkId : null
const initialLegacyPostId = !initialPublicPostId && /^\d{1,20}$/.test(deepLinkId || '') ? deepLinkId : null
// Remove legacy numeric URLs immediately; restore a canonical public link after loading.
if (initialLegacyPostId) { initialUrl.searchParams.delete('post'); history.replaceState(history.state, '', initialUrl.pathname + initialUrl.search + initialUrl.hash) }
const view = ref(initialAction ? 'auth' : deepLinkId ? 'detail' : import.meta.env.DEV && initialUrl.hash === '#preview-create' ? 'create' : 'home'), selected = ref(null), posts = ref([])
const detailState = ref('loading'), shareMessage = ref(''), shareLink = ref('')
let detailRequest = 0
let navigationDepth = 0
const user = ref(null), authReady = ref(false), busy = ref(false), feedState = ref('loading'), notice = ref('')
const searchQuery = ref(''), searchTerm = ref(''), searchResults = ref([]), searchState = ref('idle')
const searchMoreAvailable = ref(false), searchMoreState = ref('idle')
let searchRequest = 0
function resetSearchResults() {
  ++searchRequest
  searchTerm.value = ''; searchResults.value = []; searchState.value = 'idle'
  searchMoreAvailable.value = false; searchMoreState.value = 'idle'
}
function clearSearch() { searchQuery.value = ''; resetSearchResults(); document.getElementById('home-search')?.focus() }
watch(searchQuery, value => { if (value.trim() !== searchTerm.value) resetSearchResults() })
watch(() => user.value?.id, resetSearchResults)
let feedRequest = 0
const morePostsAvailable = ref(false), morePostsState = ref('idle')
const myPosts = ref([]), myPostsState = ref('loading')
let myPostsRequest = 0
const authMode = ref(initialAction || 'login'), returnView = ref('me'), email = ref(''), password = ref(''), passwordConfirm = ref(''), displayName = ref('')
const authFormVersion = ref(0)
const actionToken = ref(initialVerifyToken || initialResetToken || '')
if (initialAction && !actionToken.value) notice.value = 'invalidToken'
const title = ref(''), body = ref(''), bodyFormat = ref([]), photos = ref([])
const phone = ref(''), whatsapp = ref(''), telegram = ref('')
const includeContacts = ref(false), isProduct = ref(false), price = ref(''), currency = ref('CNY')
watch([phone, whatsapp, telegram, includeContacts], ([phoneValue, whatsappValue, telegramValue, enabled]) => {
  if (notice.value === 'contactRequired' && (!enabled || [phoneValue, whatsappValue, telegramValue].some(value => value.trim()))) notice.value = ''
}, { flush: 'sync' })
watch([price, isProduct], ([value, enabled]) => {
  if (['priceRequired', 'invalidPrice'].includes(notice.value) && (!enabled || value.trim())) notice.value = ''
}, { flush: 'sync' })
const visibility = ref('public'), privatePostsAvailable = ref(false), postEditAvailable = ref(false), richTextAvailable = ref(false), commentThreadsAvailable = ref(false), commentImagesAvailable = ref(false)
const sheetKind = ref(null), editorSheet = ref(null), sheetCloseButton = ref(null)
let sheetTrigger = null, savedSheetOverflow = null
const postActionsSheet = ref(null), postActionsItem = ref(null), postShareNotice = ref(''), postShareManual = ref('')
let postActionsTrigger = null, postActionsOverflow = null
const comments = ref([]), commentsState = ref('loading'), commentBody = ref(''), commentSheet = ref(null), commentSheetOpen = ref(false), commentError = ref(''), reportReason = ref(''), showReport = ref(false), actionBusy = ref(false), languageBusy = ref(false)
const commentTarget = ref(null), commentActionNotice = ref('')
const commentImages = ref([]), commentImageInput = ref(null)
function clearCommentImages() { for (const image of commentImages.value) URL.revokeObjectURL(image.url); commentImages.value = [] }
function removeCommentImage(index) { URL.revokeObjectURL(commentImages.value[index].url); commentImages.value.splice(index, 1); commentError.value = '' }
function chooseCommentImages(event) {
  const files = Array.from(event.target.files || []); event.target.value = ''
  if (!files.length) return
  if (files.length + commentImages.value.length > 9 || files.some(file => !['image/jpeg','image/png','image/webp'].includes(file.type))) { commentError.value = 'commentImageInvalid'; return }
  commentImages.value.push(...files.map(file => ({file, url: URL.createObjectURL(file)})))
  commentError.value = ''
}
const visibleCommentCount = computed(() => comments.value.filter(comment => !comment.is_deleted).length)
// Flatten threads into a single indented reply level so long conversations stay
// readable on narrow screens while retaining the actual reply target.
const commentRows = computed(() => {
  const all = comments.value, byId = new Map(all.map(comment => [comment.id, comment])), children = new Map(), roots = []
  for (const comment of all) {
    if (comment.parent_id != null && byId.has(comment.parent_id) && comment.parent_id !== comment.id) {
      if (!children.has(comment.parent_id)) children.set(comment.parent_id, [])
      children.get(comment.parent_id).push(comment)
    } else roots.push(comment)
  }
  const rows = [], seen = new Set()
  function append(root) {
    const stack = [{ comment: root, parent: null }]
    while (stack.length) {
      const row = stack.pop()
      if (seen.has(row.comment.id)) continue
      seen.add(row.comment.id); rows.push(row)
      const replies = children.get(row.comment.id) || []
      for (let i = replies.length - 1; i >= 0; i--) stack.push({ comment: replies[i], parent: row.comment })
    }
  }
  roots.forEach(append)
  all.forEach(comment => { if (!seen.has(comment.id)) append(comment) })
  return rows
})
const commentField = ref(null)
const commentEmojiOpen = ref(false)
// Twemoji graphics © Twitter, Inc. and contributors, CC BY 4.0:
// https://github.com/jdecked/twemoji · https://creativecommons.org/licenses/by/4.0/
const emojiArtwork = import.meta.glob('./assets/emoji/*.svg', { eager: true, query: '?url', import: 'default' })
function emojiImage(value) {
  const codepoints = Array.from(value).map(char => char.codePointAt(0)).filter(codepoint => codepoint !== 0xfe0f)
  return emojiArtwork[`./assets/emoji/${codepoints.map(codepoint => codepoint.toString(16)).join('-')}.svg`]
}
const commentEmojis = [
  { value: '😊', zh: '微笑', en: 'smile' }, { value: '😂', zh: '笑哭', en: 'laugh' },
  { value: '🥰', zh: '喜欢', en: 'love' }, { value: '😍', zh: '心动', en: 'heart eyes' },
  { value: '👍', zh: '赞', en: 'thumbs up' }, { value: '❤️', zh: '爱心', en: 'heart' },
  { value: '👏', zh: '鼓掌', en: 'applause' }, { value: '🎉', zh: '庆祝', en: 'celebration' },
  { value: '😁', zh: '咧嘴笑', en: 'grin' }, { value: '😄', zh: '开心', en: 'happy' },
  { value: '😆', zh: '大笑', en: 'big laugh' }, { value: '🤣', zh: '笑得打滚', en: 'rolling laughter' },
  { value: '😉', zh: '眨眼', en: 'wink' }, { value: '😎', zh: '酷', en: 'cool' },
  { value: '🤗', zh: '拥抱', en: 'hug' }, { value: '😘', zh: '亲吻', en: 'kiss' },
  { value: '🤔', zh: '思考', en: 'thinking' }, { value: '😮', zh: '惊讶', en: 'surprised' },
  { value: '😢', zh: '难过', en: 'sad' }, { value: '😭', zh: '大哭', en: 'crying' },
  { value: '😅', zh: '汗', en: 'sweat smile' }, { value: '🙈', zh: '害羞', en: 'shy' },
  { value: '🙌', zh: '举手', en: 'raised hands' }, { value: '🙏', zh: '感谢', en: 'thank you' },
  { value: '💪', zh: '加油', en: 'strong' }, { value: '👌', zh: '好的', en: 'okay' },
  { value: '👋', zh: '挥手', en: 'wave' }, { value: '🤝', zh: '握手', en: 'handshake' },
  { value: '💕', zh: '两颗心', en: 'two hearts' }, { value: '💖', zh: '闪亮的心', en: 'sparkling heart' },
  { value: '💚', zh: '绿心', en: 'green heart' }, { value: '🌷', zh: '郁金香', en: 'tulip' },
  { value: '🌸', zh: '樱花', en: 'cherry blossom' }, { value: '🌟', zh: '星星', en: 'star' },
  { value: '✨', zh: '闪亮', en: 'sparkles' }, { value: '🔥', zh: '火', en: 'fire' },
  { value: '🎁', zh: '礼物', en: 'gift' }, { value: '🎂', zh: '蛋糕', en: 'cake' },
  { value: '☕', zh: '咖啡', en: 'coffee' }, { value: '🌈', zh: '彩虹', en: 'rainbow' },
]
let commentSheetTrigger = null, commentSheetOverflow = null, commentViewportHeight = 0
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

async function openPostActions(item, event) {
  if (postActionsItem.value || actionBusy.value) return
  postActionsItem.value = item
  postShareNotice.value = ''; postShareManual.value = ''
  postActionsTrigger = event.currentTarget
  postActionsOverflow = { html: document.documentElement.style.overflow, body: document.body.style.overflow }
  document.documentElement.style.overflow = document.body.style.overflow = 'hidden'
  await nextTick()
  if (!postActionsSheet.value || !((view.value === 'me' && user.value) || view.value === 'detail')) { finishPostActions(); return }
  postActionsSheet.value.showModal()
}
function finishPostActions() {
  if (postActionsOverflow) {
    document.documentElement.style.overflow = postActionsOverflow.html
    document.body.style.overflow = postActionsOverflow.body
    postActionsOverflow = null
  }
  postActionsItem.value = null
  postShareNotice.value = ''; postShareManual.value = ''
  if (postActionsTrigger?.isConnected && ((view.value === 'me' && user.value) || view.value === 'detail')) postActionsTrigger.focus({ preventScroll: true })
  postActionsTrigger = null
}
function closePostActions() {
  if (postActionsSheet.value?.open) postActionsSheet.value.close()
  else finishPostActions()
}
function cleanShareUrl(post) {
  return postShareUrl(post.public_id, base, import.meta.env.VITE_PUBLIC_SHARE_BASE, location.origin)
}
const postSocialLinks = computed(() => {
  const post = postActionsItem.value
  if (!post || post.is_hidden || post.visibility !== 'public' || !/^[a-f0-9]{32}$/.test(post.public_id || '')) return null
  return socialShareLinks(cleanShareUrl(post), post.title)
})
async function copyPostLink(kind = '') {
  const post = postActionsItem.value
  if (!post || post.is_hidden || post.visibility !== 'public' || !/^[a-f0-9]{32}$/.test(post.public_id || '')) return
  const url = cleanShareUrl(post)
  postShareNotice.value = ''; postShareManual.value = ''
  try {
    if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable')
    await navigator.clipboard.writeText(url)
    postShareNotice.value = kind === 'wechat' ? 'shareWechatCopied' : kind === 'instagram' ? 'shareInstagramCopied' : 'linkCopied'
  } catch {
    postShareNotice.value = kind === 'wechat' ? 'shareWechatManual' : kind === 'instagram' ? 'shareInstagramManual' : 'shareSelectCopy'
    postShareManual.value = url
    await nextTick()
    document.getElementById('post-actions-share-url')?.focus()
    document.getElementById('post-actions-share-url')?.select()
  }
}
async function shareViaSystem(kind) {
  const post = postActionsItem.value
  if (!post || post.is_hidden || post.visibility !== 'public' || !/^[a-f0-9]{32}$/.test(post.public_id || '')) return
  postShareNotice.value = ''; postShareManual.value = ''
  if (navigator.share) {
    try { await navigator.share({ title: post.title, url: cleanShareUrl(post) }); return }
    catch (error) { if (error.name === 'AbortError') return }
  }
  await copyPostLink(kind)
}
function postActionsBackdrop(event) {
  if (event.target !== postActionsSheet.value) return
  const bounds = postActionsSheet.value.getBoundingClientRect()
  if (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom) closePostActions()
}
function selectPostAction(action) {
  const item = postActionsItem.value
  if (!item) return
  closePostActions()
  if (action === 'edit' && !item.is_hidden && user.value?.id === item.author_id) editPost(item)
  else if (action === 'delete' && user.value?.id === item.author_id) deletePost(item)
  else if (action === 'report' && user.value?.id !== item.author_id) {
    if (!user.value) goAuth('detail')
    else { showReport.value = true; nextTick(() => document.getElementById('report-reason')?.focus()) }
  }
}
watch([view, user], ([destination, account]) => {
  if (postActionsItem.value && !((destination === 'me' && account) || destination === 'detail')) closePostActions()
})

async function api(path, options = {}) {
  const response = await fetch(`${base}api${path}`, { credentials: 'same-origin', ...options, headers: { ...(options.body && !(options.body instanceof FormData) ? { 'Content-Type': 'application/json' } : {}), ...options.headers } })
  if (!response.ok) { const error = new Error('Request failed'); error.status = response.status; try { error.code = (await response.json()).detail?.code } catch { /* response may not be JSON */ } throw error }
  return response.status === 204 ? null : response.json()
}
function searchPath(term, beforeId) {
  const params = new URLSearchParams({ q: term })
  if (beforeId != null) params.set('before_id', String(beforeId))
  return `/posts?${params}`
}
async function submitSearch() {
  const term = searchQuery.value.trim()
  if (!term) { resetSearchResults(); return }
  const request = ++searchRequest
  searchTerm.value = term; searchResults.value = []; searchState.value = 'loading'
  searchMoreAvailable.value = false; searchMoreState.value = 'idle'
  try {
    const result = await api(searchPath(term))
    if (request === searchRequest) { searchResults.value = result; searchMoreAvailable.value = result.length === 100; searchState.value = 'ready' }
  } catch { if (request === searchRequest) searchState.value = 'error' }
}
async function loadMoreSearch() {
  if (searchMoreState.value === 'loading' || !searchResults.value.length) return
  const request = searchRequest, term = searchTerm.value
  const lastId = searchResults.value[searchResults.value.length - 1].id
  searchMoreState.value = 'loading'
  try {
    const result = await api(searchPath(term, lastId))
    if (request !== searchRequest) return
    const existing = new Set(searchResults.value.map(post => post.id))
    const fresh = result.filter(post => !existing.has(post.id))
    searchResults.value.push(...fresh)
    searchMoreAvailable.value = result.length === 100 && fresh.length > 0
    searchMoreState.value = 'idle'
  } catch (error) { if (request === searchRequest) searchMoreState.value = error.status === 404 ? 'stale' : 'error' }
}
async function loadCapabilities() {
  try { const capabilities = await api('/capabilities'); privatePostsAvailable.value = capabilities.private_posts === true; postEditAvailable.value = capabilities.post_edit === true; richTextAvailable.value = capabilities.rich_text === true; commentThreadsAvailable.value = capabilities.comment_threads === true; commentImagesAvailable.value = capabilities.comment_images === true }
  catch { privatePostsAvailable.value = false; postEditAvailable.value = false; richTextAvailable.value = false; commentThreadsAvailable.value = false; commentImagesAvailable.value = false }
}
async function loadPosts() {
  const request = ++feedRequest
  feedState.value = 'loading'
  morePostsState.value = 'idle'; morePostsAvailable.value = false
  try {
    const result = await api('/posts')
    if (request === feedRequest) { posts.value = result; morePostsAvailable.value = result.length === 100; feedState.value = 'ready' }
  } catch { if (request === feedRequest) feedState.value = 'error' }
}
async function loadMorePosts() {
  if (morePostsState.value === 'loading' || !posts.value.length) return
  const request = feedRequest
  const lastId = posts.value[posts.value.length - 1].id
  morePostsState.value = 'loading'
  try {
    const result = await api(`/posts?before_id=${encodeURIComponent(lastId)}`)
    if (request !== feedRequest) return
    const existing = new Set(posts.value.map(post => post.id))
    const fresh = result.filter(post => !existing.has(post.id))
    posts.value.push(...fresh)
    morePostsAvailable.value = result.length === 100 && fresh.length > 0
    morePostsState.value = 'idle'
  } catch (error) { if (request === feedRequest) morePostsState.value = error.status === 404 ? 'stale' : 'error' }
}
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
function urlFor(destination, publicId) {
  const url = new URL(location.href)
  if (destination === 'detail' && /^[a-f0-9]{32}$/.test(publicId || '')) url.searchParams.set('post', publicId)
  else url.searchParams.delete('post')
  return url.pathname + url.search + url.hash
}
async function openPost(post, push = true) {
  if (commentSheetOpen.value) closeCommentSheet()
  clearCommentImages()
  const request = ++detailRequest
  selected.value = post
  documentPostTitle.value = post.title || ''
  refreshDocumentTitle()
  detailState.value = 'loading'
  shareMessage.value = ''; shareLink.value = ''; comments.value = []; commentsState.value = 'loading'; commentBody.value = ''; commentTarget.value = null; commentActionNotice.value = ''; reportReason.value = ''; showReport.value = false
  if (push) navigate('detail')
  try {
    const path = post.id ? `/posts/${post.id}` : `/public-posts/${post.public_id}`
    const result = await api(path)
    if (request === detailRequest && view.value === 'detail') {
      selected.value = result; documentPostTitle.value = result.title || documentPostTitle.value; refreshDocumentTitle(); detailState.value = 'ready'
      history.replaceState({ ...history.state, view: 'detail', postId: result.id, postPublicId: result.public_id, depth: navigationDepth }, '', urlFor('detail', result.public_id))
      loadComments(result.id)
    }
  } catch {
    if (request === detailRequest && view.value === 'detail') detailState.value = 'error'
  }
}
function editPost(post) { selected.value = post; navigate('edit') }
async function editSaved(post) { await loadPosts(); await openPost(post) }
function navigate(destination) {
  if (destination !== view.value) {
    navigationDepth += 1
    history.pushState({ view: destination, postId: selected.value?.id, postPublicId: selected.value?.public_id, depth: navigationDepth }, '', urlFor(destination, selected.value?.public_id))
  }
  view.value = destination
  if (destination !== 'detail') { documentPostTitle.value = ''; refreshDocumentTitle() }
  notice.value = ''; shareMessage.value = ''; shareLink.value = ''; window.scrollTo({ top: 0 })
}
function handleBack(event) {
  const state = event.state || { view: 'home', depth: 0 }
  navigationDepth = state.depth || 0
  view.value = state.view || 'home'
  if (view.value !== 'detail') { documentPostTitle.value = ''; refreshDocumentTitle() }
  notice.value = ''; shareMessage.value = ''; shareLink.value = ''
  if (view.value === 'detail' && (state.postId || state.postPublicId)) openPost({ id: state.postId, public_id: state.postPublicId }, false)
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
  if (!selected.value?.id || !/^[a-f0-9]{32}$/.test(selected.value.public_id || '')) return
  const url = cleanShareUrl(selected.value)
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
function setAuthMode(mode) { authMode.value = mode; notice.value = ''; password.value = ''; passwordConfirm.value = ''; authFormVersion.value++ }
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
function showComments() {
  document.getElementById('post-comments')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}
function updateCommentKeyboard() {
  const viewport = window.visualViewport
  if (!viewport || !commentSheet.value) return
  const offset = Math.max(0, window.innerHeight - viewport.height - viewport.offsetTop)
  const viewportShrink = Math.max(0, commentViewportHeight - viewport.height)
  commentSheet.value.style.setProperty('--comment-keyboard-offset', `${offset}px`)
  if (offset > 80 || viewportShrink > 80) commentSheet.value.style.setProperty('--comment-safe-bottom', '0px')
  else commentSheet.value.style.removeProperty('--comment-safe-bottom')
}
function finishCommentSheet() {
  window.removeEventListener('resize', updateCommentKeyboard)
  window.visualViewport?.removeEventListener('resize', updateCommentKeyboard)
  window.visualViewport?.removeEventListener('scroll', updateCommentKeyboard)
  commentSheet.value?.style.removeProperty('--comment-keyboard-offset')
  commentSheet.value?.style.removeProperty('--comment-safe-bottom')
  commentViewportHeight = 0
  if (commentSheetOverflow) {
    document.documentElement.style.overflow = commentSheetOverflow.html
    document.body.style.overflow = commentSheetOverflow.body
    commentSheetOverflow = null
  }
  commentSheetOpen.value = false
  if (commentSheetTrigger?.isConnected && view.value === 'detail') commentSheetTrigger.focus({ preventScroll: true })
  commentSheetTrigger = null
}
function closeCommentSheet() {
  if (commentSheet.value?.open) commentSheet.value.close()
  else finishCommentSheet()
}
function commentSheetBackdrop(event) {
  if (event.target !== commentSheet.value) return
  const bounds = commentSheet.value.getBoundingClientRect()
  if (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom) closeCommentSheet()
}
function insertCommentEmoji(emoji) {
  const field = commentField.value
  if (!field) return
  const start = field.selectionStart ?? commentBody.value.length
  const end = field.selectionEnd ?? start
  const next = commentBody.value.slice(0, start) + emoji + commentBody.value.slice(end)
  if (next.length > 2000) return
  commentBody.value = next
  commentError.value = ''
  nextTick(() => {
    field.focus({ preventScroll: true })
    field.setSelectionRange(start + emoji.length, start + emoji.length)
  })
}
function startComment(event, target = null) {
  if (!user.value) { goAuth('detail'); return }
  if (target && !commentThreadsAvailable.value) { commentActionNotice.value = 'commentThreadUnavailable'; return }
  if (!commentSheet.value) return
  // Reply can be tapped while the composer is already open (for example after
  // scrolling the comment list behind it). Retarget the same bottom sheet
  // instead of silently ignoring the action.
  if (commentSheetOpen.value) {
    commentTarget.value = target
    commentBody.value = ''
    clearCommentImages()
    commentError.value = ''
    commentActionNotice.value = ''
    nextTick(() => document.getElementById('comment-body')?.focus({ preventScroll: true }))
    return
  }
  if (commentTarget.value?.id !== target?.id) { commentBody.value = ''; clearCommentImages() }
  commentTarget.value = target
  commentActionNotice.value = ''
  commentSheetTrigger = event.currentTarget
  commentError.value = ''
  commentViewportHeight = window.visualViewport?.height || window.innerHeight
  commentSheetOverflow = { html: document.documentElement.style.overflow, body: document.body.style.overflow }
  document.documentElement.style.overflow = document.body.style.overflow = 'hidden'
  commentSheetOpen.value = true
  commentSheet.value.showModal()
  window.addEventListener('resize', updateCommentKeyboard)
  window.visualViewport?.addEventListener('resize', updateCommentKeyboard)
  window.visualViewport?.addEventListener('scroll', updateCommentKeyboard)
  updateCommentKeyboard()
  document.getElementById('comment-body')?.focus({ preventScroll: true })
}
watch([view, user], ([destination, account], [, previousAccount]) => {
  if (commentSheetOpen.value && (destination !== 'detail' || !account || (previousAccount && previousAccount.id !== account.id))) closeCommentSheet()
  if (destination !== 'detail' || !account || (previousAccount && previousAccount.id !== account.id)) {
    commentTarget.value = null; commentBody.value = ''; commentError.value = ''; commentActionNotice.value = ''; clearCommentImages()
  }
  if (destination === 'detail' && previousAccount?.id !== account?.id && selected.value?.id) loadComments(selected.value.id)
})
async function toggleLike() {
  if (!requireLogin() || actionBusy.value) return
  actionBusy.value = true; notice.value = ''
  try { const value = await api(`/posts/${selected.value.id}/like`, selected.value.liked ? {method:'DELETE'} : {method:'POST',body:'{}'}); selected.value.liked = value.liked; selected.value.like_count = value.like_count }
  catch (error) { actionFailure(error) } finally { actionBusy.value = false }
}
async function addComment() {
  if (!requireLogin() || actionBusy.value || (!commentBody.value.trim() && !commentImages.value.length)) return
  if (commentTarget.value && !commentThreadsAvailable.value) { commentError.value = 'commentThreadUnavailable'; return }
  if (commentImages.value.length && !commentImagesAvailable.value) { commentError.value = 'commentImageUnavailable'; return }
  const postId = selected.value.id
  actionBusy.value = true; commentError.value = ''; notice.value = ''
  try {
    const payload = { body: commentBody.value.trim() }
    if (commentTarget.value) payload.parent_id = commentTarget.value.id
    if (commentImages.value.length) {
      const form = new FormData(); form.append('comment', JSON.stringify(payload))
      for (const image of commentImages.value) form.append('images', image.file)
      await api(`/posts/${postId}/comments/with-images`, {method:'POST',body:form,headers:{'X-Requested-With':'XMLHttpRequest'}})
    } else await api(`/posts/${postId}/comments`, {method:'POST',body:JSON.stringify(payload)})
    if (view.value === 'detail' && selected.value?.id === postId) { commentBody.value = ''; commentTarget.value = null; clearCommentImages(); closeCommentSheet(); await loadComments(postId) }
  } catch (error) {
    if (error.status === 401) { actionFailure(error); goAuth('detail') }
    else commentError.value = 'actionError'
  } finally { actionBusy.value = false }
}
async function deleteComment(comment) {
  if (!requireLogin() || actionBusy.value || !comment.is_owner) return
  if (!commentThreadsAvailable.value) { commentActionNotice.value = 'commentThreadUnavailable'; return }
  if (!window.confirm(t.value.confirmDeleteComment)) return
  const postId = selected.value.id
  actionBusy.value = true; commentActionNotice.value = ''
  try {
    await api(`/posts/${postId}/comments/${comment.id}`, {method:'DELETE'})
    if (view.value === 'detail' && selected.value?.id === postId) await loadComments(postId)
  } catch (error) {
    if (error.status === 401) { actionFailure(error); goAuth('detail') }
    else commentActionNotice.value = 'commentActionError'
  } finally { actionBusy.value = false }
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
  const formatted = trimmedRichValue(body.value, bodyFormat.value)
  if (!title.value.trim() || !formatted.body) { notice.value = 'publishMissing'; return }
  if (Array.from(formatted.body).length > 10000 || formatted.format.length > 256) { notice.value = 'richLimit'; return }
  if (formatted.format.length && !richTextAvailable.value) { notice.value = 'richUnavailable'; return }
  if (includeContacts.value && ![phone.value, whatsapp.value, telegram.value].some(value => value.trim())) { notice.value = 'contactRequired'; document.getElementById('phone')?.focus(); return }
  if (visibility.value === 'private' && !privatePostsAvailable.value) { notice.value = 'privateUnavailable'; return }
  if (isProduct.value && !price.value.trim()) { notice.value = 'priceRequired'; document.getElementById('post-price')?.focus(); return }
  if (isProduct.value && !/^\d{1,10}(?:\.\d{1,2})?$/.test(price.value.trim())) { notice.value = 'invalidPrice'; document.getElementById('post-price')?.focus(); return }
  busy.value = true
  try {
    const data = new FormData()
    const payload = { title: title.value.trim(), body: formatted.body, kind: isProduct.value ? 'secondhand' : 'post', price: isProduct.value ? price.value.trim() : null, currency: isProduct.value ? currency.value : null, phone: includeContacts.value ? phone.value.trim() || null : null, whatsapp: includeContacts.value ? whatsapp.value.trim() || null : null, telegram: includeContacts.value ? telegram.value.trim() || null : null }
    if (formatted.format.length) payload.body_format = formatted.format
    if (visibility.value === 'private') payload.visibility = 'private'
    data.append('post', JSON.stringify(payload))
    photos.value.forEach(photo => data.append('images', photo.file))
    const headers = { 'X-Requested-With': 'XMLHttpRequest' }
    if (includeContacts.value) headers['X-Benote-Contacts-Enabled'] = '1'
    const created = await api('/posts/with-images', { method: 'POST', headers, body: data })
    title.value = ''; body.value = ''; bodyFormat.value = []; phone.value = ''; whatsapp.value = ''; telegram.value = ''; includeContacts.value = false; isProduct.value = false; price.value = ''; currency.value = 'CNY'; visibility.value = 'public'; clearPhotos()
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
history.replaceState({ view: view.value, postId: initialLegacyPostId, postPublicId: initialPublicPostId, depth: 0 }, '')
window.addEventListener('popstate', handleBack)
window.addEventListener('hashchange', handleAuthFragment)
onMounted(async () => { loadCapabilities(); await refreshUser(); if (deepLinkId && view.value === 'detail') openPost({ id: initialLegacyPostId, public_id: initialPublicPostId }, false); await loadPosts() })
onUnmounted(() => { window.removeEventListener('popstate', handleBack); window.removeEventListener('hashchange', handleAuthFragment); if (editorSheet.value?.open) editorSheet.value.close(); if (postActionsSheet.value?.open) postActionsSheet.value.close(); if (commentSheet.value?.open) commentSheet.value.close(); finishCommentSheet(); finishPostActions(); restoreSheetScroll(); clearPhotos(); clearCommentImages() })
</script>

<template>
  <svg class="icon-defs" xmlns="http://www.w3.org/2000/svg" aria-hidden="true"><symbol id="i-home" viewBox="0 0 24 24"><path d="m3 10 9-7 9 7v9a2 2 0 0 1-2 2h-5v-7h-4v7H5a2 2 0 0 1-2-2z"/></symbol><symbol id="i-plus" viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></symbol><symbol id="i-user" viewBox="0 0 24 24"><circle cx="12" cy="8" r="4"/><path d="M4.5 21a7.5 7.5 0 0 1 15 0"/></symbol><symbol id="i-arrow" viewBox="0 0 24 24"><path d="m15 18-6-6 6-6"/></symbol><symbol id="i-share" viewBox="0 0 24 24"><path d="M12 16V3m-5 5 5-5 5 5M5 14v5a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-5"/></symbol><symbol id="i-search" viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="m16.2 16.2 4.1 4.1"/></symbol><symbol id="i-globe" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18 14 14 0 0 1 0-18"/></symbol></svg>
  <div class="app-shell" :class="{ 'app-shell-search': view === 'search', 'app-shell-detail': view === 'detail' }">
    <div v-if="view === 'home'" class="page home-page">
      <header class="main-header"><button class="brand" @click="navigate('home')" :aria-label="`BeNote · ${t.home}`"><span class="brand-mark">b<span>.</span></span><strong>BeNote</strong></button><span class="header-title">{{ t.discover }}</span><button type="button" class="header-search icon-button" @click="navigate('search')" :aria-label="t.searchPosts"><svg aria-hidden="true"><use href="#i-search"/></svg></button></header>
      <main><p v-if="notice === 'languageError' || notice === 'errorAuth'" class="form-result" role="alert">{{ t[notice] }}</p><section id="feed" class="feed">
          <p v-if="feedState === 'loading'" class="status-text" role="status">{{ t.loading }}</p><div v-else-if="feedState === 'error'" class="status-text" role="alert">{{ t.loadError }} <button class="text-button" @click="loadPosts">{{ t.retry }}</button></div><div v-else-if="!posts.length" class="feed-empty"><p>{{ t.empty }}</p><button type="button" @click="navigate('create')">{{ t.createFirst }}</button></div>
          <div v-else class="post-grid"><article v-for="item in posts" :key="item.id" class="post-card"><button class="card-open" @click="openPost(item)"><div v-if="item.images?.length" class="card-image"><img :src="imageUrl(item.images[0].url)" :alt="`${item.title} · ${t.photoAlt}`" loading="lazy"></div><div v-else class="card-placeholder"><p class="card-preview">{{ item.body }}</p></div><div class="card-info"><h3>{{ item.title }}</h3><strong v-if="item.price != null" class="card-price">{{ formatPrice(item) }}</strong><div class="card-meta"><span class="avatar sage">{{ (item.author_name || '?').slice(0, 1) }}</span><span class="author-name">{{ item.author_name }}</span></div></div></button></article></div><div v-if="feedState === 'ready' && morePostsAvailable" class="feed-more"><button type="button" class="feed-more-button" :disabled="morePostsState === 'loading'" @click="morePostsState === 'stale' ? loadPosts() : loadMorePosts()">{{ morePostsState === 'loading' ? t.loadingMore : morePostsState === 'stale' ? t.refreshFeed : t.loadMore }}</button><p v-if="morePostsState === 'error' || morePostsState === 'stale'" role="alert">{{ morePostsState === 'stale' ? t.feedChanged : t.loadMoreError }}</p></div></section></main>
    </div>
    <div v-else-if="view === 'search'" class="page search-page">
      <header class="search-header">
        <button type="button" class="icon-button search-back" @click="historyBack" :aria-label="t.back"><svg aria-hidden="true"><use href="#i-arrow"/></svg></button>
        <form class="home-search" role="search" @submit.prevent="submitSearch">
          <label class="visually-hidden" for="home-search">{{ t.searchPosts }}</label>
          <svg class="home-search-icon" aria-hidden="true"><use href="#i-search"/></svg>
          <input id="home-search" v-model="searchQuery" type="search" :placeholder="t.searchPlaceholder" maxlength="100" autocomplete="off" @keydown.esc="clearSearch">
          <button v-if="searchQuery" class="home-search-clear" type="button" :aria-label="t.clearSearch" @click="clearSearch">×</button>
          <button class="home-search-submit" type="submit">{{ t.searchAction }}</button>
        </form>
      </header>
      <main class="search-main">
        <p v-if="searchState === 'idle'" class="search-message">{{ t.searchPrompt }}</p>
        <p v-else-if="searchState === 'loading'" class="status-text" role="status">{{ t.loading }}</p>
        <div v-else-if="searchState === 'error'" class="search-message" role="alert">{{ t.searchError }} <button type="button" class="text-button" @click="submitSearch">{{ t.retry }}</button></div>
        <p v-else-if="!searchResults.length" class="search-message" role="status">{{ t.searchEmpty }}</p>
        <template v-else>
          <div class="post-grid"><article v-for="item in searchResults" :key="item.id" class="post-card"><button class="card-open" @click="openPost(item)"><div v-if="item.images?.length" class="card-image"><img :src="imageUrl(item.images[0].url)" :alt="`${item.title} · ${t.photoAlt}`" loading="lazy"></div><div v-else class="card-placeholder"><p class="card-preview">{{ item.body }}</p></div><div class="card-info"><h3>{{ item.title }}</h3><strong v-if="item.price != null" class="card-price">{{ formatPrice(item) }}</strong><div class="card-meta"><span class="avatar sage">{{ (item.author_name || '?').slice(0, 1) }}</span><span class="author-name">{{ item.author_name }}</span></div></div></button></article></div>
          <div v-if="searchMoreAvailable" class="feed-more"><button type="button" class="feed-more-button" :disabled="searchMoreState === 'loading'" @click="searchMoreState === 'stale' ? submitSearch() : loadMoreSearch()">{{ searchMoreState === 'loading' ? t.loadingMore : searchMoreState === 'stale' ? t.refreshFeed : t.loadMore }}</button><p v-if="searchMoreState === 'error' || searchMoreState === 'stale'" role="alert">{{ searchMoreState === 'stale' ? t.feedChanged : t.loadMoreError }}</p></div>
        </template>
      </main>
    </div>
    <EditPost v-else-if="view === 'edit' && selected?.id" :post-id="selected.id" :api="api" :image-url="imageUrl" :t="t" :can-save="postEditAvailable" :rich-text-available="richTextAvailable" :private-posts-available="privatePostsAvailable" @cancel="historyBack" @saved="editSaved" @auth-error="user = null"/>
    <div v-else-if="view === 'detail'" class="page detail-page">
      <header class="sub-header">
        <button class="icon-button" @click="historyBack" :aria-label="t.back"><svg aria-hidden="true"><use href="#i-arrow"/></svg></button>
        <div v-if="detailState === 'ready'" class="detail-author"><span class="avatar sage">{{ (selected.author_name || '?').slice(0, 1) }}</span><strong>{{ selected.author_name }}</strong></div>
        <template v-if="detailState === 'ready'">
          <button v-if="selected.visibility !== 'private' && selected.public_id" class="icon-button detail-share" @click="sharePost" :aria-label="t.share"><svg aria-hidden="true"><use href="#i-share"/></svg></button>
          <button class="icon-button detail-more" type="button" aria-haspopup="dialog" aria-controls="post-actions-sheet" :aria-expanded="postActionsItem?.id === selected.id" :aria-label="t.morePostActions" @click="openPostActions(selected, $event)"><PhDotsThree :size="24" weight="bold" aria-hidden="true"/></button>
        </template>
      </header>
      <main>
        <p v-if="detailState === 'loading'" class="status-text" role="status">{{ t.loading }}</p>
        <div v-else-if="detailState === 'error'" class="status-text" role="alert">{{ t.loadError }} <button class="text-button" @click="openPost(selected, false)">{{ t.retry }}</button></div>
        <template v-else>
          <PhotoGallery v-if="selected.images?.length" :key="selected.id" :images="selected.images" :title="selected.title" :image-url="imageUrl" :t="t"/>
          <article class="detail-copy">
            <p v-if="shareMessage" class="form-result" role="status">{{ t[shareMessage] }}</p>
            <div v-if="shareLink" class="share-manual"><label for="share-url">{{ t.shareManual }}</label><input id="share-url" :value="shareLink" readonly @focus="$event.target.select()" @click="$event.target.select()"></div>
            <h1>{{ selected.title }}</h1>
            <span v-if="selected.visibility === 'private'" class="private-indicator">{{ t.privateVisibility }}</span>
            <p class="post-body"><span v-for="(segment, index) in richSegments(selected.body, selected.body_format)" :key="index" :class="[segment.color && `rich-color-${segment.color}`, segment.size && `rich-size-${segment.size}`, segment.bold && 'rich-bold', segment.italic && 'rich-italic']">{{ segment.text }}</span></p>
            <p v-if="selected.price != null" class="detail-price">{{ formatPrice(selected) }}</p>
            <span class="post-date">{{ formatDate(selected.created_at) }}</span>
            <section v-if="selected.has_contacts" class="contact-card">
              <h2>{{ t.contact }}</h2>
              <template v-if="!authReady"><p>{{ t.loading }}</p></template>
              <template v-else-if="!user"><p>{{ t.contactHint }}</p><button class="contact-login" @click="goAuth('detail')">{{ t.loginToSee }} ↗</button></template>
              <template v-else><dl>
                <template v-if="selected.phone"><dt>{{ t.phone }}</dt><dd><a v-if="phoneLink(selected.phone)" class="contact-link" :href="phoneLink(selected.phone)" :aria-label="`${t.callPhone}: ${selected.phone}`">{{ selected.phone }} <span aria-hidden="true">↗</span></a><template v-else>{{ selected.phone }}<small class="contact-link-hint">{{ t.phoneLinkHint }}</small></template></dd></template>
                <template v-if="selected.whatsapp"><dt>{{ t.whatsapp }}</dt><dd><a v-if="whatsappLink(selected.whatsapp)" class="contact-link" :href="whatsappLink(selected.whatsapp)" target="_blank" rel="noopener noreferrer" :aria-label="`${t.openWhatsApp}: ${selected.whatsapp}`">{{ selected.whatsapp }} <span aria-hidden="true">↗</span></a><template v-else>{{ selected.whatsapp }}<small class="contact-link-hint">{{ t.whatsappLinkHint }}</small></template></dd></template>
                <template v-if="selected.telegram"><dt>{{ t.telegram }}</dt><dd><a v-if="telegramLink(selected.telegram)" class="contact-link" :href="telegramLink(selected.telegram)" target="_blank" rel="noopener noreferrer" :aria-label="`${t.openTelegram}: ${selected.telegram}`">{{ selected.telegram }} <span aria-hidden="true">↗</span></a><template v-else>{{ selected.telegram }}<small class="contact-link-hint">{{ t.telegramLinkHint }}</small></template></dd></template>
              </dl></template>
            </section>
            <form v-if="showReport" class="community-form detail-report" @submit.prevent="submitReport"><label for="report-reason">{{ t.reportReason }}</label><textarea id="report-reason" v-model="reportReason" required maxlength="1000" rows="3"></textarea><button class="community-submit" :disabled="actionBusy">{{ t.reportSubmit }}</button></form>
            <p v-if="notice" class="form-result" role="status">{{ t[notice] }}</p>
          </article>
          <section id="post-comments" class="comment-area detail-comments">
            <h2>{{ t.comments }} <span v-if="commentsState === 'ready'">{{ visibleCommentCount }}</span></h2>
            <div class="comment-compose-row">
              <span class="avatar sage comment-avatar" aria-hidden="true">{{ user ? (user.display_name || '?').slice(0, 1) : 'b' }}</span>
              <button type="button" class="comment-login-prompt" aria-haspopup="dialog" aria-controls="comment-sheet" :aria-expanded="commentSheetOpen" @click="startComment">{{ user ? t.writeSomething : t.replyLogin }}</button>
            </div>
            <p v-if="commentsState === 'loading'">{{ t.loading }}</p>
            <p v-else-if="commentsState === 'error'" role="alert">{{ t.loadError }} <button class="text-button" @click="loadComments()">{{ t.retry }}</button></p>
            <p v-else-if="!comments.length">{{ t.noComments }}</p>
            <p v-if="commentActionNotice" class="comment-action-notice" role="status">{{ t[commentActionNotice] }}</p>
            <div v-if="commentsState === 'ready' && commentRows.length" class="comment-list">
              <article v-for="row in commentRows" :key="row.comment.id" class="comment detail-comment" :class="{ 'comment-reply': row.parent }">
                <span class="avatar sage comment-avatar" aria-hidden="true">{{ (row.comment.author_name || '?').slice(0, 1) }}</span>
                <div class="comment-content">
                  <template v-if="row.comment.is_deleted"><p class="comment-deleted">{{ t.commentDeleted }}</p></template>
                  <template v-else>
                    <strong>{{ row.comment.author_name }}</strong>
                    <p v-if="row.comment.body || (row.parent && !row.parent.is_deleted)"><span v-if="row.parent && !row.parent.is_deleted" class="comment-reply-to">@{{ row.parent.author_name }} </span>{{ row.comment.body }}</p>
                    <div v-if="row.comment.images?.length" class="comment-images"><a v-for="(image, index) in row.comment.images" :key="image.id" :href="imageUrl(image.url)" target="_blank" rel="noopener noreferrer" :aria-label="`${t.commentImageAlt} ${index + 1}`"><img :src="imageUrl(image.url)" :alt="`${t.commentImageAlt} ${index + 1}`" loading="lazy"></a></div>
                    <div class="comment-meta"><small>{{ formatDate(row.comment.created_at) }}</small><button type="button" class="comment-action" :aria-label="`${t.replyComment} ${row.comment.author_name}`" @click="startComment($event, row.comment)">{{ t.replyComment }}</button><button v-if="user && row.comment.is_owner" type="button" class="comment-action" :aria-label="`${t.deleteComment}: ${row.comment.body}`" :disabled="actionBusy" @click="deleteComment(row.comment)">{{ t.deleteComment }}</button></div>
                  </template>
                </div>
              </article>
            </div>
          </section>
        </template>
      </main>
      <nav v-if="detailState === 'ready'" class="detail-action-bar" :aria-label="t.postActions">
        <button type="button" class="detail-comment-prompt" aria-haspopup="dialog" aria-controls="comment-sheet" :aria-expanded="commentSheetOpen" @click="startComment"><PhPencilSimple :size="19" aria-hidden="true"/><span>{{ t.writeSomething }}</span></button>
        <button type="button" class="detail-action-button" :class="{ 'is-liked': selected.liked }" :disabled="actionBusy" :aria-label="selected.liked ? t.unlike : t.like" :aria-pressed="!!selected.liked" @click="toggleLike"><PhHeart :size="24" :weight="selected.liked ? 'fill' : 'regular'" aria-hidden="true"/><span>{{ selected.like_count || 0 }}</span></button>
        <button type="button" class="detail-action-button" :aria-label="t.comments" @click="showComments"><PhChatCircle :size="24" aria-hidden="true"/><span>{{ commentsState === 'ready' ? visibleCommentCount : '–' }}</span></button>
      </nav>
    </div>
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
            <RichTextEditor v-model="body" v-model:body-format="bodyFormat" input-id="post-content" :t="t" />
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
        <form v-if="authMode === 'login' || authMode === 'register'" :key="authFormVersion" @submit.prevent="submitAuth">
          <template v-if="authMode === 'register'"><label for="display-name">{{ t.displayName }}</label><input id="display-name" v-model="displayName" autocomplete="nickname" maxlength="80" required></template>
          <label for="email">{{ t.email }}</label><input id="email" v-model="email" type="email" autocomplete="email" maxlength="254" required>
          <label for="password">{{ t.password }}</label><PasswordInput :key="authMode" id="password" v-model="password" :autocomplete="authMode === 'login' ? 'current-password' : 'new-password'" :minlength="authMode === 'register' ? 8 : undefined" :field-label="t.password" :show-label="t.showPassword" :hide-label="t.hidePassword" :disabled="busy" />
          <template v-if="authMode === 'register'"><p class="field-hint">{{ t.passwordHint }}</p><label for="confirm-password">{{ t.confirmPassword }}</label><PasswordInput id="confirm-password" v-model="passwordConfirm" autocomplete="new-password" :minlength="8" :field-label="t.confirmPassword" :show-label="t.showPassword" :hide-label="t.hidePassword" :disabled="busy" /></template>
          <button v-if="authMode === 'login'" type="button" class="text-button auth-forgot" :disabled="busy" @click="setAuthMode('forgot')">{{ t.forgotPassword }}</button>
          <button class="primary-button" :disabled="busy" type="submit">{{ busy ? t.sending : authMode === 'login' ? t.login : t.register }}</button>
          <button v-if="notice === 'emailNotVerified'" type="button" class="text-button" :disabled="busy" @click="sendEmailLink('verify')">{{ t.resendVerification }}</button>
        </form>
        <section v-else-if="authMode === 'pending'" class="auth-message"><p>{{ t.verifyPending }}</p><p class="auth-email">{{ email }}</p><button class="primary-button" :disabled="busy" @click="sendEmailLink('verify')">{{ busy ? t.sending : t.resendVerification }}</button><button class="text-button" :disabled="busy" @click="setAuthMode('login')">{{ t.backToLogin }}</button></section>
        <form v-else-if="authMode === 'forgot' || authMode === 'resend'" @submit.prevent="sendEmailLink(authMode === 'forgot' ? 'reset' : 'verify')"><p class="auth-intro">{{ authMode === 'forgot' ? t.resetRequestHelp : t.verifyPending }}</p><label for="recovery-email">{{ t.email }}</label><input id="recovery-email" v-model="email" type="email" autocomplete="email" maxlength="254" required><button class="primary-button" :disabled="busy" type="submit">{{ busy ? t.sending : authMode === 'forgot' ? t.sendReset : t.resendVerification }}</button><button type="button" class="text-button" :disabled="busy" @click="setAuthMode('login')">{{ t.backToLogin }}</button></form>
        <section v-else-if="authMode === 'verify'" class="auth-message"><p>{{ t.verifyHelp }}</p><button class="primary-button" :disabled="busy || !actionToken" @click="verifyEmail">{{ busy ? t.sending : t.verifyButton }}</button><button class="text-button" :disabled="busy" @click="setAuthMode('resend')">{{ t.resendVerification }}</button><button class="text-button" :disabled="busy" @click="setAuthMode('login')">{{ t.backToLogin }}</button></section>
        <form v-else-if="authMode === 'reset'" @submit.prevent="resetPassword"><p class="auth-intro">{{ t.resetHelp }}</p><label for="new-password">{{ t.newPassword }}</label><PasswordInput id="new-password" v-model="password" autocomplete="new-password" :minlength="8" :field-label="t.newPassword" :show-label="t.showPassword" :hide-label="t.hidePassword" :disabled="busy" /><label for="reset-confirm">{{ t.confirmPassword }}</label><PasswordInput id="reset-confirm" v-model="passwordConfirm" autocomplete="new-password" :minlength="8" :field-label="t.confirmPassword" :show-label="t.showPassword" :hide-label="t.hidePassword" :disabled="busy" /><button class="primary-button" :disabled="busy || !actionToken" type="submit">{{ busy ? t.sending : t.resetSubmit }}</button><button type="button" class="text-button" :disabled="busy" @click="setAuthMode('forgot')">{{ t.forgotPassword }}</button></form>
        <p v-if="notice" class="form-result" :role="['verifySuccess','resetSuccess','resetSent','resendSent'].includes(notice) ? 'status' : 'alert'">{{ t[notice] }}</p>
      </main>
    </div>
    <AdminPanel v-else-if="view === 'admin' && user?.is_admin" :language="language" :api="api" :current-user="user" :image-url="imageUrl" @close="navigate('me')" />
    <div v-else class="page inner-page"><header class="page-header compact-header"><h1>{{ t.profileTitle }}</h1></header><main class="profile-main"><section class="welcome-card"><div class="profile-avatar">{{ user ? (user.display_name || '?').slice(0, 1) : 'b' }}<span v-if="!user">.</span></div><div class="profile-identity"><h2>{{ user ? user.display_name : t.welcome }}</h2><p>{{ user ? user.email : t.welcomeText }}</p><button v-if="!user" @click="goAuth('me')">{{ t.login }} / {{ t.register }}</button><button v-else @click="logout" :disabled="busy">{{ t.logout }}</button><small v-if="notice" role="alert">{{ t[notice] }}</small></div><div v-if="user && myPostsState === 'ready'" class="profile-post-count"><strong>{{ myPosts.length }}</strong><span>{{ t.myPosts }}</span></div></section><section class="profile-section my-posts-section" aria-labelledby="my-posts-title"><h2 id="my-posts-title" class="profile-label">{{ t.myPosts }}</h2><p v-if="!authReady" class="status-text" role="status">{{ t.loading }}</p><div v-else-if="!user" class="my-posts-message"><p>{{ t.myPostsLogin }}</p><button class="text-button" @click="goAuth('me')">{{ t.login }}</button></div><p v-else-if="myPostsState === 'loading'" class="status-text" role="status">{{ t.loading }}</p><div v-else-if="myPostsState === 'error'" class="my-posts-message" role="alert"><p>{{ t.myPostsError }}</p><button class="text-button" @click="loadMyPosts">{{ t.retry }}</button></div><div v-else-if="!myPosts.length" class="my-posts-message"><p>{{ t.myPostsEmpty }}</p><button class="text-button" @click="navigate('create')">{{ t.createFirst }}</button></div><div v-else class="post-grid"><article v-for="item in myPosts" :key="item.id" class="post-card"><button class="card-open" :disabled="item.is_hidden" @click="openPost(item)"><div v-if="item.images?.length && !item.is_hidden" class="card-image"><img :src="imageUrl(item.images[0].url)" :alt="`${item.title} · ${t.photoAlt}`" loading="lazy"></div><div v-else class="card-placeholder"><p class="card-preview">{{ item.body }}</p></div><div class="card-info"><h3>{{ item.title }}</h3><strong v-if="item.price != null" class="card-price">{{ formatPrice(item) }}</strong><div class="card-meta"><span>{{ formatDate(item.created_at) }}</span></div><small v-if="item.visibility === 'private'" class="private-indicator">{{ t.privateVisibility }}</small><small v-if="item.is_hidden">{{ t.hiddenPost }}</small></div></button><button type="button" class="my-post-more" :disabled="actionBusy" :aria-label="`${t.postActions}: ${item.title}`" aria-haspopup="dialog" :aria-expanded="postActionsItem?.id === item.id" aria-controls="post-actions-sheet" @click="openPostActions(item, $event)"><span aria-hidden="true">•••</span></button></article></div></section><section class="profile-section"><p class="profile-label">{{ t.settings }}</p><div class="language-setting"><span class="menu-icon"><svg><use href="#i-globe"/></svg></span><div><strong>{{ t.language }}</strong><small>{{ t.languageHint }}</small></div><div class="language-toggle" :aria-label="t.language"><button :class="{ active: language === 'zh' }" :aria-pressed="language === 'zh'" @click="setLanguage('zh')" :disabled="languageBusy">中文</button><button :class="{ active: language === 'en' }" :aria-pressed="language === 'en'" @click="setLanguage('en')" :disabled="languageBusy">EN</button></div></div></section><p v-if="notice === 'languageError' || notice === 'errorAuth' || notice === 'actionError'" class="form-result" role="alert">{{ t[notice] }}</p><button v-if="user?.is_admin" class="menu-row admin-link" @click="navigate('admin')">{{ t.adminPanel }} →</button><section class="about"><strong>{{ t.about }}</strong><p>{{ t.aboutText }}</p></section></main></div>
    <nav v-if="view !== 'search' && view !== 'detail'" class="bottom-nav" :aria-label="t.navigation"><button type="button" @click="navigate('home')" :class="{active: view === 'home' || view === 'detail'}" :aria-current="view === 'home' || view === 'detail' ? 'page' : undefined"><span class="nav-icon"><svg aria-hidden="true"><use href="#i-home"/></svg></span><span>{{ t.home }}</span></button><button type="button" @click="navigate('create')" :class="{active: view === 'create'}" :aria-current="view === 'create' ? 'page' : undefined"><span class="nav-create"><svg aria-hidden="true"><use href="#i-plus"/></svg></span><span>{{ t.create }}</span></button><button type="button" @click="navigate('me')" :class="{active: view === 'me' || view === 'auth' || view === 'admin'}" :aria-current="view === 'me' || view === 'auth' || view === 'admin' ? 'page' : undefined"><span class="nav-icon"><svg aria-hidden="true"><use href="#i-user"/></svg></span><span>{{ t.me }}</span></button></nav>
  </div>
  <Teleport to="body">
    <dialog id="comment-sheet" ref="commentSheet" class="editor-sheet comment-sheet" aria-modal="true" aria-labelledby="comment-sheet-title" @close="finishCommentSheet" @click="commentSheetBackdrop">
      <div class="comment-sheet-content">
        <h2 id="comment-sheet-title" class="visually-hidden">{{ commentTarget ? `${t.replyingTo} ${commentTarget.author_name}` : t.commentPlaceholder }}</h2>
        <form class="community-form comment-sheet-form" @submit.prevent="addComment">
          <p v-if="commentTarget" class="comment-sheet-reply">{{ t.replyingTo }} <strong>{{ commentTarget.author_name }}</strong></p>
          <label class="visually-hidden" for="comment-body">{{ t.commentPlaceholder }}</label>
          <div class="comment-sheet-input"><textarea id="comment-body" ref="commentField" v-model="commentBody" maxlength="2000" rows="3" :placeholder="t.writeSomething" @input="commentError = ''"></textarea><button type="button" class="comment-sheet-close" :aria-label="t.close" @click="closeCommentSheet"><svg aria-hidden="true"><use href="#i-plus"/></svg></button></div>
          <div v-if="commentImages.length" class="comment-image-previews"><div v-for="(image, index) in commentImages" :key="image.url" class="comment-image-preview"><img :src="image.url" :alt="`${t.commentImageAlt} ${index + 1}`"><button type="button" :aria-label="`${t.commentRemoveImage} ${index + 1}`" @click="removeCommentImage(index)">×</button></div></div>
          <p v-if="commentError" class="comment-sheet-error" role="alert">{{ t[commentError] }}</p>
          <div class="comment-sheet-toolbar"><div class="comment-tools"><button type="button" class="comment-emoji-toggle" :aria-label="t.commentEmoji" aria-controls="comment-emoji-list" :aria-expanded="commentEmojiOpen" @mousedown.prevent @click="commentEmojiOpen = !commentEmojiOpen"><PhSmiley :size="24" aria-hidden="true"/></button><button type="button" class="comment-image-add" :aria-label="t.commentAddImages" @click="commentImageInput?.click()"><PhImageSquare :size="23" aria-hidden="true"/></button><input ref="commentImageInput" class="visually-hidden" type="file" accept="image/jpeg,image/png,image/webp" multiple tabindex="-1" aria-hidden="true" @change="chooseCommentImages"></div><button type="submit" class="comment-send" :disabled="actionBusy || (!commentBody.trim() && !commentImages.length)">{{ t.sendComment }}</button></div>
          <div class="comment-emoji-quick" role="group" :aria-label="t.commentEmoji"><button v-for="emoji in commentEmojis.slice(0, 6)" :key="emoji.value" type="button" :aria-label="`${t.insertEmoji}: ${emoji[language]}`" @mousedown.prevent @click="insertCommentEmoji(emoji.value)"><img :src="emojiImage(emoji.value)" alt="" aria-hidden="true"></button></div>
          <div v-show="commentEmojiOpen" id="comment-emoji-list" class="comment-emoji-list" role="group" :aria-label="t.commentEmoji"><button v-for="emoji in commentEmojis.slice(6)" :key="emoji.value" type="button" :aria-label="`${t.insertEmoji}: ${emoji[language]}`" @mousedown.prevent @click="insertCommentEmoji(emoji.value)"><img :src="emojiImage(emoji.value)" alt="" aria-hidden="true"></button><small class="emoji-attribution"><a href="https://github.com/jdecked/twemoji" target="_blank" rel="noopener noreferrer">Twemoji by Twitter, Inc. and contributors</a> · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a></small></div>
        </form>
      </div>
    </dialog>
    <dialog id="post-actions-sheet" ref="postActionsSheet" class="editor-sheet post-actions-sheet" aria-modal="true" aria-labelledby="post-actions-title" @close="finishPostActions" @click="postActionsBackdrop">
      <div v-if="postActionsItem" class="editor-sheet-content">
        <header class="editor-sheet-header"><h2 id="post-actions-title">{{ t.postActions }}</h2><button type="button" class="sheet-close" :aria-label="t.close" @click="closePostActions"><svg aria-hidden="true"><use href="#i-plus"/></svg></button></header>
        <p v-if="!postSocialLinks && !postActionsItem.is_hidden && postActionsItem.visibility === 'public'" class="post-share-notice" role="status">{{ t.shareLinkUnavailable }}</p>
        <section v-if="postSocialLinks" class="post-share-section" :aria-label="t.shareTo">
          <p class="post-share-title">{{ t.shareTo }}</p>
          <div class="post-share-grid">
            <a :href="postSocialLinks.facebook" target="_blank" rel="noopener noreferrer" aria-label="Facebook"><span class="post-share-icon share-facebook" aria-hidden="true">f</span><span>Facebook</span></a>
            <a :href="postSocialLinks.whatsapp" target="_blank" rel="noopener noreferrer" aria-label="WhatsApp"><span class="post-share-icon" aria-hidden="true">W</span><span>WhatsApp</span></a>
            <a :href="postSocialLinks.telegram" target="_blank" rel="noopener noreferrer" aria-label="Telegram"><span class="post-share-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M3 11.5 21 4l-4.5 16-4-6-4 3 .5-5.5L21 4"/></svg></span><span>Telegram</span></a>
            <button type="button" :aria-label="`${t.wechat} · ${t.shareSystem}`" @click="shareViaSystem('wechat')"><span class="post-share-icon share-wechat" aria-hidden="true">微</span><span>{{ t.wechat }}</span><small>{{ t.shareSystem }}</small></button>
            <button type="button" :aria-label="`Instagram · ${t.shareSystem}`" @click="shareViaSystem('instagram')"><span class="post-share-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="5"/><circle cx="12" cy="12" r="3.5"/><circle cx="17" cy="7" r=".6"/></svg></span><span>Instagram</span><small>{{ t.shareSystem }}</small></button>
            <button type="button" @click="copyPostLink()"><span class="post-share-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M10 13.5a4 4 0 0 0 5.7 0l2.8-2.8A4 4 0 0 0 12.8 5L11 6.8M14 10.5a4 4 0 0 0-5.7 0l-2.8 2.8a4 4 0 0 0 5.7 5.7l1.8-1.8"/></svg></span><span>{{ t.copyLink }}</span></button>
          </div>
          <p v-if="postShareNotice" class="post-share-notice" role="status">{{ t[postShareNotice] }}</p>
          <input v-if="postShareManual" id="post-actions-share-url" class="post-share-url" :value="postShareManual" readonly :aria-label="t.shareSelectCopy" @focus="$event.target.select()" @click="$event.target.select()">
        </section>
        <div class="post-share-grid post-actions-grid">
          <button v-if="!postActionsItem.is_hidden && user?.id === postActionsItem.author_id" type="button" @click="selectPostAction('edit')"><span class="post-share-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="m4 20 4.2-.8L19 8.4a2.1 2.1 0 0 0-3-3L5.2 16.2 4 20ZM14.5 6.9l2.6 2.6"/></svg></span><span>{{ t.editPost }}</span></button>
          <button v-if="user?.id === postActionsItem.author_id" type="button" @click="selectPostAction('delete')"><span class="post-share-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M4 7h16M9 7V5h6v2m3 0-1 12H7L6 7m4 4v5m4-5v5"/></svg></span><span>{{ t.deletePost }}</span></button>
          <button v-if="view === 'detail' && user?.id !== postActionsItem.author_id" type="button" @click="selectPostAction('report')"><span class="post-share-icon" aria-hidden="true"><PhFlag :size="21"/></span><span>{{ t.report }}</span></button>
        </div>
      </div>
    </dialog>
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
