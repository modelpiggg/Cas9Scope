# Cas9Scope Mol* 开发工作台

此目录提供 `/dev/molstar` 结构联动核验页。它展示 `data/structures/` 中的真实 mmCIF，并调用项目的 `cas9scope_mapping`。

## 启动

在项目根目录打开两个 PowerShell 终端。

终端一启动本地只读 API：

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

终端二启动前端：

```powershell
Set-Location frontend
npm ci
npm run dev
```

打开 <http://127.0.0.1:5173/dev/molstar>。服务只从项目本地 CIF 读取结构；PDB ID 受白名单限制。

## 检查

```powershell
npm run typecheck
npm run build
npm run test:e2e
```

浏览器端测试配置使用 Playwright `msedge` channel，需要本机已安装 Microsoft Edge。后端接口和结构回归测试在项目根目录运行：

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_structure_api tests.test_chain_role_audit tests.test_oligo_reconciliation tests.test_mapping_engine -v
```
