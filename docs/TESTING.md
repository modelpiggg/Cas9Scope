# 测试指南

## 可运行检查

在项目根目录，先创建并激活 Python 虚拟环境，安装 backend/requirements.txt；测试还需要安装 pytest（当前仓库未提供 pinned Python dev-requirements 或 Python lockfile）。

命令：python -m pip install pytest
命令：python -m pytest

前端命令在 frontend/：

命令：npm ci
命令：npm run typecheck
命令：npm run build
命令：npm run test:e2e

Playwright 配置使用 Microsoft Edge (channel: msedge)。E2E 需要本机 Edge、Python API 和 Vite；配置会启动 API 并通过 Vite /api proxy 访问。请保留测试原有断言和 timeout。

## 历史验收记录

以下是 2026-12-06 历史验收记录，不是对本候选包重新执行的测试结果：

- Python pytest：148 passed，230 subtests passed。
- Schema/Pydantic：5 passed，3 subtests passed。
- Playwright：30 passed、0 failed、0 skipped；四结构专项连续三次通过。
- TypeScript 检查和无测试 hooks 的正式 Vite production build：通过。

候选包需要在独立环境中重新执行验收；结果和环境应单独记录。
