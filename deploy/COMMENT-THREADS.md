# 评论回复与删除：部署和回滚

评论回复关系和删除标记分别保存在 `comment_replies`、`comment_deletions` 表中。原有评论继续使用 `comments` 表；已有评论默认是顶级评论。删除时清空该评论的正文并保留删除标记和评论记录，使其他人的回复不会被一并删除。

## 上线顺序

1. 在隔离数据库验证回复、删除、权限和私密帖访问。只有用户明确确认本次部署后，才可修改正式数据库；本机预览连接正式库，不能用真实评论做测试。
2. 停止所有能写入正式库的 BeNote 进程，包括本机预览及其他后端实例。以同一时间点备份并验证正式数据库、上传图片、当前代码、前端资源及服务配置；不要覆盖现有数据库、图片目录或生产密钥。
3. 确认连接指向正式 BeNote 数据库，并确认 `comments` 使用 InnoDB。使用新版代码和迁移账号只创建 `comment_replies` 与 `comment_deletions` 两张表，不要重建或清空现有表；确认两张新表也使用 InnoDB，且外键均指向 `comments`。MySQL DDL 可能自动提交，若中断应检查实际表结构后再处理，不要当作事务回滚。
4. 升级全部提供评论读写的后端，在每个正式后端设置 `COMMENT_THREADS_ENFORCED=true`，确保旧后端已停止且没有其他旧版写入进程。重启后验证 `/api/capabilities` 返回 `comment_threads: true`，再发布匹配的前端并恢复服务。上线后由用户自行确认是否需要发布测试评论，不要擅自向正式库写入测试内容。

例如，在已备份、已停写并确认新版代码路径及生产数据库后，可由 systemd 读取受保护的环境文件运行单表迁移。示例路径需先按服务器实际部署核对，迁移账号还需有 `CREATE`、`REFERENCES` 等必要权限：

```bash
sudo systemd-run --wait --pipe --uid=benote \
  --property=EnvironmentFile=/etc/benote/benote.env \
  --working-directory=/srv/benote/app/backend \
  /srv/benote/app/backend/.venv/bin/python -c \
  'from app import CommentReply, CommentDeletion, engine; CommentReply.__table__.create(engine, checkfirst=True); CommentDeletion.__table__.create(engine, checkfirst=True)'
```

## 运行与回滚

- 旧后端不认识回复关系和删除标记：回滚后，回复可能显示为顶级评论，已删除评论可能显示为空白，且不同版本并行运行会造成显示不一致。不要直接回滚到旧后端；优先使用继续识别这两张表的兼容版本。
- 正式环境启用后应持续保留 `COMMENT_THREADS_ENFORCED=true`。缺表或三张评论表不再使用事务引擎时，新后端会拒绝评论请求，避免静默丢失删除标记或回复关系。
- 不要删除或清空两张新表。丢失回复表会破坏回复关系；丢失删除标记会改变已删除评论的显示。恢复前应明确数据库、图片及代码版本的一致性，并评估恢复后覆盖的新数据。
- 删除会清空当前数据库中的评论正文，但部署前的备份可能仍包含原文；备份须按既有权限与保留策略保护，不要把备份或凭据提交到 Git。
