# 三国·史域：管理后台

`frontend/` 是当前 React、TypeScript、Vite 管理后台，包含史料审核发布和 AI 问史页面。未来 uni-app 移动客户端尚未包含在此目录。

开发依赖、单窗口启动、日志查看和环境变量说明见[`docs/development.md`](../docs/development.md)。

在仓库根目录运行 `npm run dev -- web` 可只启动前端。构建页面：

```powershell
npm run build --workspace frontend
```

构建产物由业务 API 提供。后端 API 有变化时，从仓库根目录运行项目脚本更新 `frontend/src/client/` 生成的 API 客户端。
