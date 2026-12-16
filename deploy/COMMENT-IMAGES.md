# 评论图片：部署与回滚

评论图片元数据保存在 `comment_images` 表，文件与现有帖子图片共用服务器上传目录。评论可只包含图片，也可包含文字和图片；每条评论最多 9 张 JPG、PNG 或 WebP 图片。删除评论会禁止图片访问并尝试删除对应文件，图片记录保留以便排查未能清理的文件。

## 上线顺序

1. 在隔离数据库和上传目录测试，再等待用户明确确认部署。本机预览连接正式数据库，不得用于上传或删除测试数据。
2. 停止所有连接正式库的旧版读写进程，包括本机预览；同时备份数据库、图片、代码和配置，并验证备份。
3. 确认正式库的 `comments` 为 InnoDB，使用新版代码和迁移账号**只创建** `comment_images` 表，并确认该表也为 InnoDB。不要覆盖现有数据库或图片目录。
4. 确保全部后端均已升级后，设置 `COMMENT_IMAGES_ENFORCED=true` 和 `COMMENT_IMAGES_ENABLED=true`，保留已有隐私、评论和文字格式设置，重启服务并检查 `/api/capabilities` 中 `comment_images` 为 `true`。再发布匹配前端。不要自行写入正式测试评论。

例如，在确认代码路径和数据库后，可由 systemd 读取受保护配置，仅执行单表迁移：

```bash
sudo systemd-run --wait --pipe --uid=benote \
  --property=EnvironmentFile=/etc/benote/benote.env \
  --working-directory=/srv/benote/app/backend \
  /srv/benote/app/backend/.venv/bin/python -c \
  'from app import CommentImage, engine; CommentImage.__table__.create(engine, checkfirst=True)'
```

## 运行与回滚

- 一旦可能存在评论图片，始终保留 `COMMENT_IMAGES_ENFORCED=true`；暂停新增图片可设 `COMMENT_IMAGES_ENABLED=false`，但继续使用能够读取和保护评论图片的后端。
- 不要直接回滚到不认识评论图片的旧后端，也不要删除图片表。旧版无法显示纯图片评论，删除评论时也无法清理图片。
- 数据库、图片与兼容代码应作为一致的备份恢复；恢复会覆盖之后的数据，需事先确认范围。删除评论时如果文件清理失败，后台会记录警告；图片记录仍在，供管理员排查。
