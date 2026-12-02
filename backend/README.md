# BeNote API

支持邮箱验证注册、找回密码、登录、退出及语言偏好；公开浏览帖子和图片；登录后发布、删除本人帖子、点赞、评论、举报和查看联系方式。管理接口支持处理举报、隐藏或恢复帖子、禁用或恢复普通账号、查看操作记录。公开帖子的标题、正文和图片对所有人可见，任何登录用户均可查看专用联系方式字段。

## 发布时的联系方式

发布界面选中联系方式组件时，在 `POST /api/posts` 或 `POST /api/posts/with-images` 中发送 `X-Benote-Contacts-Enabled: 1`。后端会去除联系方式前后空白，若电话、WhatsApp 和 Telegram 均为空则返回 `422` 和 `CONTACT_REQUIRED`，不会创建帖子或保存图片。至少一项非空时可继续发布；未选择组件时不发送该请求头。

为兼容旧客户端，省略请求头时仍允许发布不含联系方式的帖子；这个标记由客户端声明，不应被视为不可绕过的安全边界。旧版正式后端尚不执行此校验，本机预览的发布请求代理到旧后端时由本机前端阻止空联系方式，服务端校验需要在确认部署新版后才生效。

## 帖子可见范围

发布接口可设置 `visibility` 为 `public`（默认）或 `private`。私密帖子及其图片、评论和联系方式仅发布者可见，其他普通用户和管理员均无法查看。创建私密帖子需要数据库已有 `post_privacy` 表，并显式设置 `PRIVATE_POSTS_ENABLED=true`；表存在时即使该开关关闭，既有私密帖的访问限制仍然生效。`PRIVATE_POSTS_ENFORCED` 默认开启，缺表时拒绝帖子访问；只有已确认没有任何私密帖的旧库本机预览才能明确关闭该强制保护，以继续查看和发布公开帖子，不能创建私密帖子。正式环境可能存在私密帖后必须永久保持强制保护开启。`GET /api/capabilities` 返回 `private_posts`，表示当前进程是否允许创建私密帖子。数据库模式检测失败时接口会报错，不应将错误处理为允许创建私密帖子。

正式环境的升级、迁移及回滚顺序见[私密帖子部署说明](../deploy/PRIVATE-POSTS.md)。在全部对外后端完成升级前不要开启私密发布；一旦存在私密数据，不要回滚到不支持隐私过滤的旧后端，也不要删除隐私表。预览连接正式库时，未经确认不得迁移正式库。

## 本地运行

准备独立的 MySQL 数据库和只对该数据库有权限的用户，字符集使用 `utf8mb4`。数据库密码请自行设置，不要提交到版本控制。

```sql
CREATE DATABASE benote CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL='mysql+pymysql://benote:YOUR_PASSWORD@127.0.0.1:3306/benote?charset=utf8mb4'
python init_db.py
uvicorn app:app --host 127.0.0.1 --port 8000
```

数据库 URL 的用户名、密码中如有特殊字符，需先进行 URL 编码。PyMySQL 的 RSA 依赖包含在 requirements 中，以支持 MySQL 8 常见的 `caching_sha2_password` 认证方式。远程数据库应按服务器安全设置启用加密和访问控制。

注册及找回密码需要配置 SMTP 和 `PUBLIC_BASE_URL`，具体变量及安全配置见[邮箱部署说明](../deploy/EMAIL.md)。未配置 SMTP 时，新注册和邮件申请会提示邮件服务不可用；自动化测试使用模拟发信，不会发送真实邮件。

`init_db.py` 创建缺失表，也会为旧版 `users` 和 `posts` 表增添功能所需字段，不删除旧数据。脚本可重复运行或在中断后重新运行，但不要并发执行。升级已有数据库前先备份数据库及图片，并在副本上演练；该脚本不代替未来任意数据库变更所需的版本化迁移。

前端开发服务器通过 `/api` 代理访问后端，同源 Cookie 用于登录。接口文档：<http://127.0.0.1:8000/docs>。服务器的子路径部署和 Nginx 配置见 [部署说明](../deploy/README.md)。反向代理需传递原始 `Host`，后端会校验浏览器发送的 Origin。

## 管理员

先通过客户页面注册一个账号并验证邮箱，再在可信服务器上运行：

```bash
cd backend
source .venv/bin/activate
# 使用与服务相同的 DATABASE_URL
python set_admin.py
```

按提示输入该账号的邮箱。脚本只提升已有账号，不要求或暴露密码；不要向不可信的人提供服务器权限。普通用户无法调用管理接口，管理员账号不能通过管理接口禁用。禁用普通用户会立即清除其登录会话，恢复后需重新登录。

## 测试

```bash
python -m pytest tests -q
```

默认测试创建隔离的临时 SQLite 数据库。如需测试 MySQL，请将 `DATABASE_URL` 指向专门的测试库；不要使用正式数据库。

## 图片和上线注意事项

图片默认保存在 `backend/uploads/`，可通过 `UPLOAD_DIR` 指定持久化目录（必须可写）。支持 JPEG、PNG 和 WebP，不设置应用级图片张数或文件大小业务上限；Pillow 会拒绝解压炸弹图片，实际上传也受设备、网络、代理、服务器和存储容量约束。备份和恢复数据库时需同时处理图片文件，隐藏、删除或用户禁用后图片不再对普通用户公开，管理员仍可查看以调查举报。图片中的元数据可能含位置信息，请用户注意。

生产环境应使用 HTTPS 并设置 `COOKIE_SECURE=true`，做好上传容量控制、日志与异地备份。邮件请求有单进程的基础限速，尚无分布式限速和自动内容审核；公开运营前需要补齐防滥用措施与当地法律要求。已删除内容为软删除，图片等数据仍需按运营与隐私政策安排清理。
