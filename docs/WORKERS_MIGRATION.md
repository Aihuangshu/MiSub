# MiSub Worker / 上游同步架构

本仓库是 `imzyb/MiSub` 的 fork。为了降低长期维护量：

- 不修改 `src/`、`functions/` 中的上游业务源码。
- `main` 每日镜像 `imzyb/MiSub/main`。
- Worker 适配层存放在 `workers-overlay` 分支。
- 镜像完成后自动把 overlay 重新叠加到 `main`。
- Worker 部署在同步成功后自动执行。

## 路由

MiSub 只占：

- `nua.qzz.io/misub`
- `nua.qzz.io/misub/*`

未来根项目可以占：

- `nua.qzz.io/*`

CF-Workers-SUB 独立占：

- `nua.qzz.io/dy`
- `nua.qzz.io/dy/*`

不再需要 Gateway Worker。

## Cloudflare 资源

当前生产 Worker 必须复用原 Pages 项目的：

- `MISUB_KV`

当前旧 Pages 生产项目实测没有配置 `MISUB_DB`，因此 Worker **不绑定 D1**，以保持与旧 Pages 完全一致的存储选择逻辑。

不要新建或误绑定另一套 KV，否则原业务数据不会自动出现。

MiSub 当前代码已经支持把管理员密码和 Cookie Secret 持久化在 KV，因此不需要为了这两项额外新增 Worker Secret。

## GitHub 配置

Repository Secrets：

- `CLOUDFLARE_API_TOKEN`
- `CLOUDFLARE_ACCOUNT_ID`
- `SYNC_PAT`（已有则继续使用；没有时使用 GitHub Actions 自带 token）

不再需要 `CF_ACCOUNT_ID`、`MISUB_ROUTE_HOST`、`MISUB_ZONE_NAME`、`MISUB_KV_NAMESPACE_ID`、`MISUB_D1_DATABASE_ID` 这些 GitHub Variables/Secrets；域名、Route、KV ID 已固定在 `worker-runtime/wrangler.toml` 中。

部署工作流会读取旧 Pages 项目的生产 KV/D1 配置并与 Worker 配置交叉校验；旧 Pages 被删除后会自动跳过该兼容性检查。

## 回滚

原 Pages 项目先不要删除。

正式切换前验证：

- `/misub/`
- 登录/退出
- API
- 订阅生成
- profile 公开链接
- Cookie
- 自定义登录路径
- 备份/恢复

确认稳定后再停用旧 Pages 项目。

## 构建脚本锚点维护（2026-11-29）

`scripts/build-misub-worker.sh` 通过字符串替换给上游代码打 `/misub` 子路径补丁。
上游改动会让锚点失配，使整个部署在 `Build MiSub Worker bundle` 步骤直接失败。

历史事件：run #88（2026-11-28）失败，报 `patch anchor not found: index.html`。
原因是上游 `dcd8bd4` 把 favicon 从 `/logo.png` 改到 `/src/assets/logo.png`，
而脚本仍按旧字面量匹配。

现行做法：

- `index.html` 补丁改为锚定 `<link rel="icon" ...>` 标签本身，不再依赖具体 href 值；
- 已存在 `<base>` 时显式报错，避免重复注入；
- 找不到 icon 标签时显式失败，不做静默跳过；
- 新增 `tests/scripts/test_worker_overlay_anchor.py` 覆盖新旧两种 favicon 写法。

上游改版后若仍报 `patch anchor not found: <file>`，按同样思路把字面量锚点
改成结构性匹配，并同步更新 `workers-overlay` 分支（该文件在 Fork Sync 的
`OVERLAY_FILES` 白名单内，只改 `main` 会被次日覆盖）。
