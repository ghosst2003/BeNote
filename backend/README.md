# BeNote API

支持邮箱验证注册、找回密码、登录、退出及语言偏好；公开浏览帖子和图片；登录后发布、删除本人帖子、点赞、评论、举报和查看联系方式。管理接口支持处理举报、隐藏或恢复帖子、禁用或恢复普通账号、查看操作记录。用户标题、正文和图片公开，请勿在其中写入需要隐藏的联系方式。任何登录用户均可查看专用联系方式字段。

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
