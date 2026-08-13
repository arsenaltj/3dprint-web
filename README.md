# 3dprint.beer

面向中文用户的 OrcaSlicer 开发进度与 3D 打印知识库，采用 Flask、SQLite、Gunicorn 和 Caddy。

## 本地开发

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
$env:COOKIE_SECURE="0"
$env:ADMIN_PASSWORD="replace-with-a-long-password"
.venv\Scripts\python -m flask --app wsgi:app seed
.venv\Scripts\python -m flask --app wsgi:app run
```

测试：

```powershell
.venv\Scripts\python -m pytest -q
```

## 协作方式

- 功能和内容模板修改通过分支与 Pull Request 提交，GitHub Actions 自动运行测试。
- `AGENTS.md` 是 Codex 的仓库工作规范；同事在自己的 Codex 中打开本仓库即可按同一规则工作。
- 后台 `publisher` 可以直接维护文章、路线图和图片，但不能管理账号或查看审计日志。
- `.github/workflows/`、`deploy/`、认证和数据库结构由仓库 owner 审核。
- 受限生产部署需要 owner 单独配置后才会启用；启用后也只有合并到 `main` 的已审核代码能够触发，部署账号没有普通交互式 SSH 权限。

## 生产边界

- 协作工作区：`/home/web/3dprint-web`
- 生产应用：`/srv/3dprint-beer`
- 数据：`/srv/3dprint-beer/data`
- 备份：`/srv/3dprint-beer/backups`
- 内部监听：`127.0.0.1:8787`
- 环境文件：`/etc/3dprint-beer.env`（root `0600`）

`web` 是站点专用账号，不属于 sudo 组。它只能通过 root 安装的 `3dprint-webctl` 重启或查看本站服务，不能修改 Caddy、SSH、防火墙或其他服务。

在服务器修改后运行 `~/bin/deploy-3dprint-beer`：脚本会先测试、备份、创建不可变 release、切换并健康检查；失败时自动回滚。
