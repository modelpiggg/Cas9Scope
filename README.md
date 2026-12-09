# Cas9Scope

Cas9Scope 是面向 CRISPR–Cas9 研究的序列与三维结构联动分析工作台。它将核酸序列分析、参考结构映射、Guide–Target duplex 分析和 PDB 残基投影放在一个可追溯的中文界面中。

> 本项目提供计算分析与参考结构浏览工具，不提供实验活性或切割效率预测。结构投影表示序列位置与参考 PDB 残基之间的映射，不证明输入分子已出现在该实验结构中。

## 项目展示

以下为仓库内保存的浏览器验收截图。四个 Cas9 结构截图来自 2026-12-06 的最终真实结构验收记录；1JWC 是独立的 RNA NMR 结构浏览示例。

| 首页 | Guide–Target 分析 |
|---|---|
| ![Cas9Scope 首页](artifacts/cas9scope-c1-3-3/home-desktop.png) | ![Guide–Target duplex 工作流](<artifacts/molstar-c1-2/full-playwright-prod-verified/molstar-workbench-纯序列-Duplex-工作流保留反平行原始位置并展示关系与证据边界/guide-target-duplex-workflow.png>) |

| Projection 映射详情 | 结构浏览器：1JWC |
|---|---|
| ![7S4U Guide–Target 双侧投影](artifacts/molstar-c1-1/closure/7S4U-duplex-bilateral-selection.png) | ![1JWC RNA 结构浏览器](artifacts/cas9scope-c1-3-5/structure-browser-1jwc-initial-camera.png) |

### 四份 Cas9 参考结构

| 7S4U | 7S4V | 7S4X | 5F9R |
|---|---|---|---|
| ![7S4U](artifacts/release-quality-final-20261206/structures/7S4U.png) | ![7S4V](artifacts/release-quality-final-20261206/structures/7S4V.png) | ![7S4X](artifacts/release-quality-final-20261206/structures/7S4X.png) | ![5F9R](artifacts/release-quality-final-20261206/structures/5F9R.png) |

上述 Cas9 视图由 Cas9Scope 使用 Mol* 呈现 RCSB PDB archive 坐标；7S4U、7S4V、7S4X 和 5F9R 的条目作者与原始论文分别列于下方。1JWC 视图是独立的 RNA NMR 参考结构。Mol* 可视化方法引用：Sehnal D, et al. *Mol* Viewer: modern web app for 3D visualization and analysis of large biomolecular structures*. Nucleic Acids Research. 2021;49:W431–W437. [DOI: 10.1093/nar/gkab314](https://doi.org/10.1093/nar/gkab314)。

## 功能概览

| 功能 | 输入与输出 | 能做什么 | 当前边界 |
|---|---|---|---|
| Mapping | 查询核酸序列或可信实验 oligo、参考结构和链角色；返回逐位映射、候选及残基身份 | 将输入序列位置映射到参考结构链和残基，可呈现方向、歧义和坐标覆盖状态 | 映射成立不代表输入序列就是实验结构中使用的 oligo；部分或歧义候选不会被升级为唯一证据 |
| Duplex | 完整 Guide spacer、明确方向的 Target TS 及其区间；返回反平行全局比对、逐列关系、错配和 gap/bulge 候选 | 分类确定 Watson–Crick 兼容、确定错配、模糊关系和候选 gap | 不扫描长靶 DNA，不识别 PAM，不推断实验活性；工程评分不是生物学最优评分 |
| Projection | Duplex 分析候选与 Guide/Target 两侧独立映射来源；返回对齐列到物理 PDB 残基的引用 | 将两侧输入位置分别投影到参考结构，支持坐标状态和 Mol* 双侧联动 | 有坐标不等于输入分子在该实验中被验证；无坐标位置不产生真实结构选择；putative bulge 不等于观察到的结构 bulge |
| 三维结构浏览 | 四份 Cas9 参考 mmCIF、1JWC RNA 示例或用户本地 PDB/mmCIF | Mol* 5.13.1 结构旋转、缩放、选择和视角切换 | 1JWC 不是 Cas9 结构；用户文件仅在浏览器本地加载，不进入 Mapping/Duplex/Projection |
| 首页 RNA 示意 | 页面内 SVG | 以交互式发卡示意呈现项目序列—结构工作流 | SVG 是设计示意，不是 PDB 原子坐标重建 |

工作台当前入口为 `/dev/molstar`；独立结构浏览为 `/structure-browser`。首页导航可进入这些页面。

## 技术架构

```mermaid
flowchart LR
  UI[React + TypeScript 工作台]
  API[FastAPI API]
  MAP[cas9scope_mapping 映射引擎]
  DUP[Duplex 全局比对]
  PROJ[Projection 投影逻辑]
  CIF[本地 mmCIF、manifest、crosswalk]
  MOL[Mol* 5.13.1 Viewer]
  UI -->|/api 请求| API
  API --> MAP
  API --> DUP
  API --> PROJ
  MAP --> CIF
  PROJ --> CIF
  UI --> MOL
```

前端位于 `frontend/`，FastAPI 应用为 `backend.main:app`，Mapping/duplex/projection 计算代码位于 `cas9scope_mapping/`。Pydantic 模型在 `backend/schemas.py`，契约文件位于 `schemas/`。本地结构、manifest 和来源证据位于 `data/`。

## 环境要求

项目依赖锁定见 `frontend/package-lock.json` 和 `backend/requirements.txt`。Phase 6.2.3 最终验收在 Windows、Python 3.13.5、Node.js 26.14.0、npm 11.21.3、Microsoft Edge 158.0.4370.45 和 Playwright 1.58.2 环境完成。当前仓库没有声明跨平台支持范围或最低 Python/Node 版本；其他环境尚需自行验证。

## 安装与启动

详细步骤、PowerShell 命令和测试方式见[安装指南](docs/INSTALLATION.md)。简要开发启动方式如下。在项目根目录启动后端：

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

另开终端启动前端：

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

默认开发页面为 `http://127.0.0.1:5173/`；API 健康检查为 `http://127.0.0.1:8000/api/health`。Vite 将 `/api` 代理到本地 FastAPI。请从项目根目录启动后端，以便应用按仓库路径读取本地数据。

运行时的实验结构和 1JWC Demo 文件均保存在仓库内，因此浏览这些结构不需要从 RCSB 在线下载。外链用于引用来源；首次安装仍需通过 npm 和 Python 包索引获取依赖。

## 测试与历史验收

可运行的项目脚本：

```powershell
# 前端类型检查与正式构建（在 frontend/）
npm run typecheck
npm run build
npm run test:e2e

# Python 全量测试（项目根目录；pytest 当前未列入 backend/requirements.txt）
python -m pytest
```

**历史验收记录（2026-12-06，不是本次文档工作的测试结果）**：Python 148 passed、230 subtests；Schema/Pydantic 定向 5 passed、3 subtests；Playwright 30 passed、0 failed、0 skipped；TypeScript 和正式 Vite production build 通过。详见[测试方法和历史验收](docs/TESTING.md)。

## 数据来源与科学边界

- 7S4U、7S4V、7S4X、5F9R 是 RCSB PDB 中的实验结构记录。数据来源、方法、论文和本项目已知映射限制见[数据溯源](docs/DATA_PROVENANCE.md)。
- 原开发仓库另有人工简化合成 PDB 示意 fixture；其授权未确认，因此本候选包未包含该 fixture。结构浏览默认使用本地 1JWC，不把合成坐标当实验结构。
- PDB deposited polymer sequence 与经核验的实验 oligo 是不同来源。5F9R 当前只支持 PDB 登记序列来源，不把它冒充成已核验的 Jiang 实验 oligo。
- 7S4X 的 C/auth C 与 D/auth c 是两个独立物理 TS 链；来源区间相邻不证明两链共价连续。
- 无坐标残基保留序列映射状态，但不会生成实际 Mol* 选择。
- Duplex 的 mismatch、ambiguous relation 和 putative bulge 按序列分析定义给出；不能据此声称观察到物理配对、结构 bulge 或实验切割活性。
- PAM 近端/远端编号在 PAM 未核验时保持未解析。
- 1JWC 是 RNA 溶液 NMR hairpin 参考结构，用于结构浏览演示，不是 Cas9 结构。其实体登记长度、文献序列长度和实际有坐标范围有区别。

## 目录结构

```text
backend/                 FastAPI 应用、Pydantic 模型、Python 依赖
cas9scope_mapping/       Mapping、Duplex、Projection 计算模块
data/                    本地结构、demo、manifest、审计报告
docs/                    科学规范、溯源、安装、测试和用户文档
frontend/                React、TypeScript、Vite、Playwright
schemas/                 JSON Schema 与 API 契约
scripts/                 辅助脚本
tests/                   Python/API/Schema 测试
artifacts/               经过白名单筛选的项目展示截图
```

## 后续计划

截至本 README 编写时，没有在本文件中追加未核实的功能路线。当前 PAM scanner、PAM-relative numbering 和实验活性预测不属于已实现功能。

## 引用与致谢

- [RCSB Protein Data Bank](https://www.rcsb.org/)：结构数据来源与 PDB 使用政策。
- Bravo JPK, et al. *Structural basis for mismatch surveillance by CRISPR-Cas9*. Nature. 2022;603:343–347. [DOI: 10.1038/s41586-022-04470-1](https://doi.org/10.1038/s41586-022-04470-1)。关联 7S4U、7S4V、7S4X。
- Jiang F, et al. *Structures of a CRISPR-Cas9 R-loop complex primed for DNA cleavage*. Science. 2016;351:867–871. [DOI: 10.1126/science.aad8282](https://doi.org/10.1126/science.aad8282)。关联 5F9R。
- DeJong ES, Marzluff WF, Nikonowicz EP. *NMR structure and dynamics of the RNA-binding site for the histone mRNA stem-loop binding protein*. RNA. 2002;8:83–96. [DOI: 10.1017/S1355838202013869](https://doi.org/10.1017/S1355838202013869)。关联 1JWC。
- 软件依赖与第三方内容的许可证盘点见[第三方许可证审查](docs/THIRD_PARTY_LICENSE_AUDIT.md)。

## 许可证与第三方材料

Cas9Scope 原创代码、原创技术文档和项目原创截图采用 [MIT License](LICENSE)，版权声明为 `Copyright (c) 2026 Cas9Scope contributors`。MIT 仅覆盖有权授权的 Cas9Scope 自有内容，不改变第三方软件、数据或材料各自适用的许可证。

本地 RCSB PDB archive 坐标文件按 wwPDB/RCSB 对 archive data files 公布的 CC0 1.0 政策处理，并保留 PDB 条目、原作者及论文引用。该政策不自动覆盖论文、网页文章、第三方图片或其他非 PDB archive 材料。第三方依赖版本、许可证文本与归属索引见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 和 [THIRD_PARTY_LICENSES/](THIRD_PARTY_LICENSES/)；数据来源及科学证据边界见[数据溯源](docs/DATA_PROVENANCE.md)。

构建依赖 `caniuse-lite` 的浏览器兼容数据按 CC BY 4.0 处理，来源为 caniuse.com；逐包声明和完整许可文本见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

维护者已确认 Cas9Scope 有权授权的项目原创科学计算结果、人工注释、映射、crosswalk、alignment 与 coverage 整理内容采用 [CC BY 4.0](docs/PROJECT_DATA_LICENSE.md)。该许可不覆盖第三方数据。PDB archive 坐标/登记字段按适用的 CC0 1.0 政策处理；Bravo et al. 2022 Extended Data Table 1 序列依该文章 CC BY 4.0 提供作者、论文、DOI、许可链接及规范化修改说明；5F9R 的 PDB 登记序列不标作已验证的 Jiang 实验合成 oligo。混合来源运行数据按字段分别标明，详见[数据溯源](docs/DATA_PROVENANCE.md)与[第三方材料声明](THIRD_PARTY_NOTICES.md)。用户上传文件仍属于用户提供的数据，本项目不授予其许可。

普通用户可依照[Windows 本地安装指南](docs/INSTALLATION.md)在自己的电脑启动 FastAPI 和 Vite；无需公网部署、云服务或维护者本机代理。首次安装依赖需要访问 Python/npm 包索引。



