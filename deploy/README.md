# BeNote：部署到已有 MySQL 和 Nginx 的 Ubuntu

此方案将 BeNote 安装在现有网站的 **`https://你的域名/benote/`** 下，使用现有 MySQL 8 和现有 HTTPS 证书。BeNote 后端只监听服务器本机端口；用户通过现有 Nginx 访问。不会新建 MySQL、Nginx 容器或覆盖现有网站的 `/api/`。需要有服务器 sudo 权限，且域名证书已有效。

第一次先用测试账号和测试内容验收，清单见 [逐项功能测试](TESTING.md)。下文使用 `/benote/`、`benote` 数据库和本机 8000 端口作为示例。如果本地预览数据需要迁移，请先确认迁移方案，**不要用下面的新库初始化代替数据迁移**；数据库与图片须配套迁移。本地预览地址 `127.0.0.1` 上的 SQLite 及图片不会自动进入服务器。

## 一、确认现有环境

1. 确认现有网址可以通过 HTTPS 访问，证书覆盖该域名，且打算使用的 `/benote/`、`/benote/api/` 路径未被现有网站使用。如果已有同名 location 或其他反向代理规则，先解决冲突，不要直接叠加。
2. 检查可用端口、服务和磁盘：

   ```bash
   sudo systemctl status mysql nginx --no-pager
   sudo ss -ltn '( sport = :8000 )'
   df -h
   python3 --version
   ```

   `8000` 已被占用时，在 [benote.service](benote.service) 的 `--port` 和 [nginx-locations.conf.example](nginx-locations.conf.example) 的上游地址中**同时**替换成同一个空闲端口。无需对外开放该端口。Nginx 的 80/443 沿用现有监听，不要添加相同域名的新 server 块。配置和数据位置只建议用于本应用，勿与现有应用共用。

3. Ubuntu 需要 Python 3.10 或更新版本、venv 和 pip；没有时通过系统包管理器安装。例如 Ubuntu 的 `python3-venv`，并保证服务器能安装 `backend/requirements.txt` 中的依赖。数据库位于其他机器时，需要修改连接地址、仅允许服务器访问，并按 MySQL 服务端要求配置加密；下面的连接示例假设 MySQL 与应用在同一服务器。

## 二、准备独立数据库

使用 MySQL 的管理账号进入 MySQL（例如本机 `sudo env MYSQL_HISTFILE=/dev/null mysql`，避免把含密码的语句写入 MySQL 客户端历史），根据已有数据库命名情况，在 MySQL 提示符中执行。为避免改变已有账号，选择未使用过的账号名和一个新密码，示例仅作为模板：

```sql
CREATE DATABASE IF NOT EXISTS benote CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'benote'@'localhost' IDENTIFIED BY '在服务器本地替换为强密码';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES ON benote.* TO 'benote'@'localhost';
```

若 `benote` 数据库或账号已存在，先确认其用途、权限和数据，切勿覆盖其他系统。退出 MySQL 后，在服务器验证专用账号可以连接：

```bash
mysql --protocol=TCP -h 127.0.0.1 -u benote -p benote
```

密码在提示时输入，不要输入到命令行参数、发送到聊天或提交到代码仓库。`CREATE USER` 出现账号已存在时，请检查并更换账号名，而不是重置已有账号密码。

## 三、打包并传到服务器

在**本项目所在电脑**的项目根目录执行。构建时的子路径必须和 Nginx 一致；`npm ci` 使用项目现有锁文件：

```bash
cd frontend
npm ci
VITE_BASE_PATH=/benote/ npm run build
cd ..
COPYFILE_DISABLE=1 tar --exclude='backend/.venv' --exclude='backend/uploads' --exclude='backend/__pycache__' --exclude='backend/tests/__pycache__' -czf /tmp/benote-release.tgz backend frontend/dist deploy
scp /tmp/benote-release.tgz 你的服务器用户@你的服务器地址:/tmp/benote-release.tgz
```

压缩包包含应用代码和静态文件，不包含本地数据库、用户上传图片或生产密码。`scp` 地址按你的现有 SSH 登录方式替换；不要公开压缩包下载链接。

## 四、安装后端

以下命令在 **Ubuntu 服务器**执行。假设本应用尚未安装；若目录或 `benote` 系统账号已存在，先确认它们专属于本应用，不要覆盖其他程序。

```bash
id benote || sudo useradd --system --user-group --home-dir /nonexistent --shell /usr/sbin/nologin benote
sudo install -d -o benote -g benote -m 755 /srv/benote/app /srv/benote/www
sudo install -d -o benote -g benote -m 750 /var/lib/benote/uploads
sudo -u benote tar -xzf /tmp/benote-release.tgz -C /srv/benote/app
sudo -u benote python3 -m venv /srv/benote/app/backend/.venv
sudo -u benote /srv/benote/app/backend/.venv/bin/pip install -r /srv/benote/app/backend/requirements.txt
sudo ln -s /srv/benote/app/frontend/dist /srv/benote/www/benote
sudo chmod -R a+rX /srv/benote/app/frontend/dist
```

应用源代码和前端静态目录与 `/var/lib/benote/uploads` 分开，升级时不要覆盖上传目录。软链接如已存在，先检查其指向；不要盲目覆盖。系统账户是运行服务用的，不是网站用户。

创建配置文件，只在服务器本地编辑：

```bash
sudo install -d -m 700 /etc/benote
sudo install -m 600 /srv/benote/app/deploy/benote.env.example /etc/benote/benote.env
sudo nano /etc/benote/benote.env
```

将 `DATABASE_URL` 中的用户名、密码、地址及库名改为实际值，保留 `UPLOAD_DIR='/var/lib/benote/uploads'` 和 HTTPS 所需的 `COOKIE_SECURE='true'`。如果用户名或密码包含 `@`、`:`、`/`、`%` 等特殊字符，**先对用户名/密码分别做 URL 编码**，不要对整条 URL 编码；例如密码中的 `@` 写成 `%40`。避免把真实密码放在 shell 命令行或聊天中。此文件被 systemd 读取，权限保持 600。注册邮箱验证及密码找回还需要配置 SMTP，见[邮箱部署说明](EMAIL.md)。

初始化新库或升级已有 BeNote 库前，先确认 `DATABASE_URL` 所指的库。已有数据时必须先按第七节备份数据库和图片。初始化脚本只补建表、增加缺少的列，不删除已有帖子；不要并发执行。MySQL DDL 可能逐条自动提交，异常中断后修复原因并重试，不能当作事务整体回滚。下面使用 [systemd-run](https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html) 以服务账号运行，并由 systemd 读取环境文件，避免 shell 展开凭据。

```bash
sudo systemd-run --wait --pipe --uid=benote --property=EnvironmentFile=/etc/benote/benote.env --working-directory=/srv/benote/app/backend /srv/benote/app/backend/.venv/bin/python init_db.py
```

初始化完成后，可用 MySQL 管理账号收回日常运行不需要的结构修改权限，只保留 `SELECT`、`INSERT`、`UPDATE`、`DELETE`：

```sql
REVOKE CREATE, ALTER, INDEX, REFERENCES ON benote.* FROM 'benote'@'localhost';
```

下次版本升级前，备份并在停服后临时重新授予上述四项权限；升级脚本成功后再次收回。也可以使用权限分离的迁移专用账号，但务必让迁移命令连接到正确数据库。

复制并启动 systemd 配置：

```bash
sudo cp /srv/benote/app/deploy/benote.service /etc/systemd/system/benote.service
sudo systemctl daemon-reload
sudo systemctl enable --now benote
sudo systemctl status benote --no-pager
curl -fsS http://127.0.0.1:8000/api/posts
```

最后一条应返回 JSON 数组；新库通常是 `[]`。如果替换过服务端口，这里也需同步替换。失败时查看 `sudo journalctl -u benote -n 100 --no-pager`，优先检查数据库地址、账号权限及密码编码；发布日志前遮盖密钥。

## 五、在现有 Nginx 站点中增加子路径

1. 先备份**将要编辑的已有站点配置文件**，在服务器检查配置及现有 `server {}`、`location`，确认 `/benote/` 不冲突。不要更改其他站点或默认站点，不要为同一个域名再建 server，也不要在 HTTP 和 HTTPS 中重复写 SSL 证书。
2. 复制本项目的 Nginx 片段：

   ```bash
   sudo install -d /etc/nginx/snippets
   sudo cp /srv/benote/app/deploy/nginx-locations.conf.example /etc/nginx/snippets/benote-locations.conf
   ```

   如果后端使用了其他端口，编辑该片段的 `proxy_pass`。片段中有精确 `/benote` 重定向、`/benote/api/` 到后端 `/api/` 的映射，以及 `/benote/` 前端静态路径和分享链接回退。路径和结尾的 `/` 请保持一致；请求头保留 `$http_host` 以兼容带端口的域名。
3. 在**现有 HTTPS 站点对应的 `server { ... }` 内**加入这一行（不要粘贴在 `http {}` 或 `server {}` 外面）：

   ```nginx
   include /etc/nginx/snippets/benote-locations.conf;
   ```

   HTTPS 已有证书和监听继续沿用；如 HTTP 已重定向到 HTTPS，应保留原有规则并确保路径和查询参数保留。
4. 验证成功后再重新加载；如检查失败，按错误信息修正或恢复备份，**不要 reload 失败配置**：

   ```bash
   sudo nginx -t
   sudo systemctl reload nginx
   ```

   测试：

   ```bash
   curl -I 'https://你的域名/benote?post=7'
   curl -fsS 'https://你的域名/benote/api/posts'
   ```

   第一条应重定向到保留 `?post=7` 的 `/benote/`；第二条返回 JSON。手机访问 `https://你的域名/benote/`；原网站及原 `/api/` 同时应保持正常。

片段对 BeNote 的 API 路径设置 `client_max_body_size 0`，避免 Nginx 对发布图片设置固定总大小上限，满足当前不限张数的要求；文件总大小仍受设备内存、磁盘、处理时间及前置代理/CDN 限制。如还有上游网关，检查其请求大小限制和超时；不要修改其他站点的全局限制。无上限也可能耗尽资源，公开给陌生用户前应结合实际容量设计限速和上传策略。

## 六、创建管理员

先从网站界面注册一个由你自己控制的账号，并完成邮件验证。然后在服务器上运行下面命令，按提示输入该账号的**邮箱**；脚本只给已有账号授权，不创建默认密码，不需要输入密码：

```bash
sudo systemd-run --wait --pty --uid=benote --property=EnvironmentFile=/etc/benote/benote.env --working-directory=/srv/benote/app/backend /srv/benote/app/backend/.venv/bin/python set_admin.py
```

授权后用该账号登录，从“我的”进入管理后台。生产管理员账号应由可信人员持有；在测试清单中使用单独的普通账号验证权限隔离。

## 七、备份、升级和恢复演练

数据库和上传图片要**同时**备份。以下示例使用 Ubuntu 上能通过本地套接字访问 MySQL 的管理员；如果 MySQL 管理员的认证方式不同，请用该环境对应的安全方式提供凭据。此操作短暂停止 BeNote 以获得相互对应的数据库和图片快照，其他网站不受影响。实际库名不是 `benote` 时修改命令：

```bash
backup_dir="/var/backups/benote/$(date +%Y%m%d-%H%M%S)"
sudo install -d -m 700 "$backup_dir"
sudo systemctl stop benote
sudo sh -c 'umask 077; mysqldump --single-transaction --quick --no-tablespaces benote > "$1/database.sql"' sh "$backup_dir"
sudo sh -c 'umask 077; tar -C /var/lib/benote -czf "$1/uploads.tar.gz" uploads' sh "$backup_dir"
sudo systemctl start benote
sudo systemctl status benote --no-pager
```

两条备份命令都必须成功；如果失败，先重启服务、排查并重新备份，不要继续升级。将完整备份加密保存到服务器之外，并按需要配置定时备份、保留期限、监控与恢复演练。示例不会自动创建定时任务。

升级时：先完整备份；停止服务；另外保存当前代码和前端产物；将新包解压到新的发布目录并为该版本创建虚拟环境、安装依赖；确认数据库配置并临时授予迁移所需权限后执行新版本 `init_db.py` 一次；迁移成功后收回结构修改权限；切换应用路径与前端静态目录到新版本；启动并按测试清单检查。不要覆盖 `/etc/benote/benote.env`、`/var/lib/benote/uploads` 或其他网站配置。迁移前后的代码可能不兼容；回滚前确认数据库结构兼容，必要时把**同一时间点**的数据库、图片和代码一起恢复。恢复会覆盖或丢失备份之后的新数据，正式环境执行前先确认恢复范围。

恢复演练应使用独立测试数据库和目录，而非现有生产库。以下示例会创建一个名为 `benote_restore_check` 的新库；如果已存在，命令会报错并停止，请先检查，不要覆盖它。将第一行改成某次完整备份目录：

```bash
backup_dir="/var/backups/benote/替换成备份目录名"
restore_dir="/var/backups/benote/restore-check-$(date +%Y%m%d-%H%M%S)"
sudo mysql -e 'CREATE DATABASE benote_restore_check CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci'
sudo sh -c 'mysql benote_restore_check < "$1/database.sql"' sh "$backup_dir"
sudo install -d -m 700 "$restore_dir"
sudo tar -xzf "$backup_dir/uploads.tar.gz" -C "$restore_dir"
sudo mysql benote_restore_check -e 'SHOW TABLES; SELECT COUNT(*) FROM posts;'
sudo find "$restore_dir/uploads" -maxdepth 1 -type f | head
```

再以测试配置连接测试库及测试图片目录，核验帖子及图片。演练完成后遵循你自己的数据保留要求处理测试副本，勿对生产目录执行清空或覆盖命令。

## 八、当前上线边界

当前版本可用于小范围部署和逐项验收；邮箱验证与密码找回需要正确配置 SMTP，管理端提供基础内容与账号审核，备份不会自动运行。对外开放前，请结合实际流量增加登录及注册网关限速、告警、资源配额，配置并验证数据库和图片的定期备份，并评估内容审核、隐私政策、服务条款以及必要的安全加固。系统没有承诺防止用户在正文或图片中自行公开联系方式。流量上升后，还需要结合实际负载评估分页、容量和扩容。
