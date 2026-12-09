# Windows 本地安装、启动与停止

本指南根据仓库当前依赖文件和 Vite 配置编写。Phase 6.2.3 验收环境是 Windows、Python 3.13.5、Node.js 26.14.0 和 npm 11.21.3；仓库没有声明其他平台的最低版本，其他组合尚未在正式验收中确认。公开 GitHub 地址尚未建立，因此克隆命令中的地址需替换为维护者发布的项目地址。

## 获取代码

公开仓库发布后，用户可以在 GitHub 下载 Release ZIP 并解压到本地；也可以使用下面的克隆方式。当前还没有正式公开仓库 URL，不能直接从 GitHub 下载。


仓库当前没有配置 Git remote，因此本项目尚无可填写的正式克隆 URL。维护者建立公开仓库后，可使用其公布地址：

```powershell
git clone <维护者公布的仓库地址>
cd Cas9Scope
```

## 环境要求

已验收的 Windows 组合为 Python 3.13.5、Node.js 26.14.0、npm 11.21.3；其他版本及 Linux/macOS 尚未在本发行验收中确认。安装依赖需要访问 PyPI 和 npm registry；仓库内的结构浏览数据无需从 RCSB 在线下载。

## Python 后端

在解压后的项目根目录打开 PowerShell。若 `py -3.13` 找不到 Python，请安装 Python 3.13 并重新打开终端。创建环境并安装后端依赖：

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

依赖文件锁定 FastAPI、Uvicorn 和 HTTPX 的版本。当前仓库没有 Python lock file，也没有独立的测试依赖清单；因此上述安装可复现直接声明依赖版本，但不能保证所有 Python 传递依赖的逐字节锁定。运行测试需要另行安装 pytest，仓库没有为它声明固定版本。

服务健康地址：<http://127.0.0.1:8000/api/health>。

## React 前端

另开一个 PowerShell 窗口，在项目根目录进入前端并启动：

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Vite 开发服务默认为 `http://127.0.0.1:5173/`。`frontend/vite.config.ts` 将 `/api` 转发到 `http://127.0.0.1:8000`；可通过 `CAS9SCOPE_API_PORT` 或 `CAS9SCOPE_API_TARGET` 调整后端目标。生产预览也使用相同的本地 API 代理配置。

## 本地生产模式（推荐日常使用）

生产模式先构建静态前端，再用 Vite preview 在本机提供页面；FastAPI 仍在本机运行，preview 代理 `/api` 到 `127.0.0.1:8000`。这不是公网部署，也不需要维护者的代理或服务器。首次安装依赖需要联网。

终端 A：在项目根目录激活已安装依赖的 Python 环境并启动 API：

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

确认 `http://127.0.0.1:8000/api/health` 返回健康响应后，终端 B：

```powershell
cd frontend
npm ci
npm run build
npx vite preview --host 127.0.0.1 --port 4173 --strictPort
```

访问 `http://127.0.0.1:4173/`、`/structure-browser` 或 `/dev/molstar`。按 `Ctrl+C` 分别停止两个终端中的服务。若端口占用，先确认并关闭本机占用程序；不要运行会批量结束所有 Node/Python 进程的命令。生产构建不启用 E2E test hooks。

本仓库的浏览器 E2E 配置有自己的服务管理方式。生产模式步骤适用于本地用户浏览；运行 Playwright 时按下文测试配置启动服务。
## 页面入口

- 首页：<http://127.0.0.1:5173/>
- 结构浏览：<http://127.0.0.1:5173/structure-browser>
- 分析工作台：<http://127.0.0.1:5173/dev/molstar>
- API 健康检查：<http://127.0.0.1:8000/api/health>

## 停止服务和端口占用

分别切换到运行后端、前端的 PowerShell 窗口，按 `Ctrl+C` 停止对应进程。默认端口为后端 `8000`、Vite `5173`。若端口已占用，先关闭占用它的本地程序；Vite 可用 `npm run dev -- --host 127.0.0.1 --port 5174 --strictPort` 指定其他空闲端口。后端端口可用 `CAS9SCOPE_API_PORT` / `CAS9SCOPE_API_TARGET` 调整；修改后须保证 Vite API proxy 指向实际 FastAPI 端口。不要使用会结束所有 Python/Node 进程的命令。

## 首次使用

- 结构浏览器默认载入仓库内的 1JWC RNA NMR 参考结构；另可浏览 7S4U、7S4V、7S4X、5F9R。
- 从首页导航进入 `/dev/molstar`。按界面选择结构、链角色和查询序列运行 Mapping；输入 Guide spacer 与 Target TS 运行 Duplex；具备可用两侧映射时运行 Projection。按界面显示理解 partial、ambiguous、unresolved、缺坐标和候选状态。
- `data/` 内的结构和 manifest 随项目提供。PDB deposited sequence 不自动等于实验 oligo。

## 检查与构建

在 `frontend/`：

```powershell
npm run typecheck
npm run build
npm run test:e2e
```

测试依赖未列在运行依赖文件中。在项目根目录按需安装固定的 pytest 版本并运行 Python 测试：

```powershell
python -m pip install pytest==9.2.0
python -m pytest
```

Playwright 配置使用 Chromium channel `msedge`。E2E 运行还需要可用的 Microsoft Edge、API 服务和 Vite 服务；环境变量与 webServer 生命周期见 `frontend/playwright.config.ts`。

## 离线范围

结构浏览运行所需的四份 Cas9 结构与 1JWC Demo 均随仓库保存在 `data/`，正常本地展示无需浏览器访问 RCSB。依赖安装需要 npm/Python 包索引；RCSB 和 DOI 链接用于查看来源与文献，不是 Demo 加载的运行时要求。用户本地上传的结构文件在浏览器端使用，不会被发送到后端。

## 版本和可复现性说明

- 前端直接依赖与开发依赖版本固定在 `frontend/package.json`，完整 npm 依赖树记录于 `frontend/package-lock.json`。
- 后端直接依赖固定于 `backend/requirements.txt`；没有 Python 全依赖锁文件。
- 项目未声明最低 Python/Node 版本或 Linux/macOS 支持矩阵。
- 2026-12-06 的历史验收环境和结果见[测试方法与历史验收](TESTING.md)。这些是历史验收，不是本指南编写期间重新运行的结果。



