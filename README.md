# BeNote

手机优先的中英文信息交流平台，使用 Vue、FastAPI 和 MySQL。支持图文发布、联系方式保护、互动和内容管理。

- [Ubuntu 部署指南](deploy/README.md)：连接已有 MySQL，并通过现有 Nginx 网站的 `/benote/` 子路径提供服务。
- [部署后功能测试清单](deploy/TESTING.md)：按照步骤逐项检查功能、权限和数据持久化。
- [后端开发说明](backend/README.md)
- [前端开发说明](frontend/README.md)

部署时请使用独立的数据库及数据库账号；正式环境应使用 HTTPS、私密保存凭据，并同时备份数据库和图片。现有预览中的 SQLite 数据与服务器 MySQL 是独立的，不会自动迁移。
