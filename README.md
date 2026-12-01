# BeNote

手机优先的中英文信息交流平台，使用 Vue、FastAPI 和 MySQL。支持图文发布、联系方式保护、互动和内容管理。

- [Ubuntu 部署指南](deploy/README.md)：连接已有 MySQL，并通过现有 Nginx 提供服务；[主域名根路径部署](deploy/ROOT-DOMAIN.md)另有说明。
- [邮箱验证与密码找回部署](deploy/EMAIL.md)：配置 SMTP 并安全升级已有数据库。
- [正式站点功能测试清单](deploy/TESTING-ROOT.md)：逐项检查根路径网站的功能、权限和数据持久化；子路径部署可参考[通用清单](deploy/TESTING.md)。
- [后端开发说明](backend/README.md)
- [前端开发说明](frontend/README.md)

部署时请使用独立的数据库及数据库账号；正式环境应使用 HTTPS、私密保存凭据，并同时备份数据库和图片。现有预览中的 SQLite 数据与服务器 MySQL 是独立的，不会自动迁移。
