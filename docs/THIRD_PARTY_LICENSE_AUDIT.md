# 第三方许可证与材料审查

**审查日期：2026-12-07。** 本文是基于仓库清单、锁文件、已安装包元数据及官方来源的工程审查，不构成法律意见，也不替维护者选择 Cas9Scope 自有代码许可证。

## 项目自有代码状态

仓库当前没有根目录 `LICENSE` 文件，也没有声明 Cas9Scope 源码许可证。项目代码和文档尚未被本仓库明确授权为可自由再利用的软件。建立公开仓库前需由维护者确认著作权人和许可证。不能将依赖的 MIT 等许可证推定为 Cas9Scope 自有代码的许可证。

## Python 直接依赖

来源：`backend/requirements.txt`。版本和许可证按各项目官方仓库/发行元数据核对。

| 包 | 固定版本 | 许可证 | 官方来源 | 备注 |
|---|---:|---|---|---|
| FastAPI | 0.135.1 | MIT | [FastAPI License](https://github.com/fastapi/fastapi/blob/master/LICENSE) | 保留许可文本与版权声明 |
| Uvicorn | 0.42.0 | BSD-3-Clause | [Uvicorn License](https://github.com/Kludex/uvicorn/blob/main/LICENSE.md) | 保留版权、条件与免责声明 |
| HTTPX | 0.28.1 | BSD-3-Clause | [HTTPX License](https://github.com/encode/httpx/blob/master/LICENSE.md) | 保留版权、条件与免责声明 |
| Biopython | 1.88 | Biopython License Agreement；部分文件另有 BSD-3-Clause 双许可 | [Biopython LICENSE](https://github.com/biopython/biopython/blob/master/LICENSE.rst) | 候选包直接运行依赖；需按随包模块及分发形式复核许可文本 |

Python 没有 lock file，`requirements.txt` 只锁定直接依赖。已安装环境中可识别到的运行依赖还包含 Starlette、Pydantic、AnyIO、httpcore、certifi 等多个许可证类型；该环境快照不是完整、可复现的解析锁，故不将它表述为完备传递依赖清单。`pytest` 是测试工具，未列入运行依赖清单；本候选新增 `pytest` 的开发安装说明仍待维护者决定是否单独锁定。原始代码在 `cas9scope_mapping/alignment.py` 与 `semiglobal.py` 导入 Biopython，因此本候选将已验收环境中的 1.88 加入运行依赖。

## npm 依赖

`frontend/package.json` 固定直接依赖和开发依赖，`frontend/package-lock.json` 锁定依赖树。直接包的 `license` 字段与上游许可证核对如下：

| 包 | 版本 | 许可证 | 官方来源 |
|---|---:|---|---|
| React / React DOM | 19.2.4 | MIT | [React License](https://github.com/facebook/react/blob/main/LICENSE) |
| Mol* (`molstar`) | 5.13.1 | MIT | [Mol* repository](https://github.com/molstar/molstar) |
| Vite | 7.3.1 | MIT | [Vite License](https://github.com/vitejs/vite/blob/main/packages/vite/LICENSE.md) |
| `@vitejs/plugin-react` | 5.2.0 | MIT | [Vite plugin repository](https://github.com/vitejs/vite-plugin-react) |
| Sass | 1.97.3 | MIT | [Sass repository](https://github.com/sass/sass) |
| TypeScript | 5.9.3 | Apache-2.0 | [TypeScript repository](https://github.com/microsoft/TypeScript) |
| `@playwright/test` | 1.58.2 | Apache-2.0 | [Playwright repository](https://github.com/microsoft/playwright) |

本机已安装的 278 个 npm lockfile 包的 package metadata license 字段统计为：253 MIT、10 ISC、9 Apache-2.0、2 BSD-3-Clause、1 Python-2.0、1 CC-BY-4.0、1 0BSD、无缺失字段。该统计是元数据字段分类，不是每个包所有 NOTICE/再分发义务的法律结论。值得单独复核的包包括 `argparse`（Python-2.0）和 `caniuse-lite`（CC-BY-4.0）；若重新分发打包后的第三方代码/数据，应确认 notices 与适用归属随产物保留。

当前前端正式产物包含 Mol* 大型 bundle，因而公开二进制构建时也需复查其传递依赖 notices。仓库当前没有自动生成第三方 NOTICE 汇总流程。

## RCSB PDB 与论文/图像材料

RCSB 官方使用政策说明，wwPDB archive 中的数据文件适用 CC0 1.0，并鼓励标注原始结构作者；RCSB 网站文字、Molecule of the Month 插图和其他网页素材有单独条款。仓库内结构文件是 PDB coordinate data，不应把网页文章、论文 PDF、RCSB 品牌素材或他人图片一并推定为 CC0。参见 [RCSB PDB Usage Policies](https://www.rcsb.org/pages/policies) 和 [wwPDB CC0 policy](https://www.wwpdb.org/about/usage-policy)。访问日期：2026-12-07。

论文的引用信息可以用于学术归属；这并不意味着可以复制论文图表或全文。当前文档链接 DOI/RCSB，不嵌入论文图像。

## 其他材料状态

| 材料 | 初步判断 | 发布处理建议 |
|---|---|---|
| 7S4U、7S4V、7S4X、5F9R PDB coordinate files | RCSB 页面指向 wwPDB PDB data CC0 1.0 | 保留 PDB ID、论文与原始作者归属；不要把相关论文版权混同 |
| 1JWC Demo CIF | RCSB PDB coordinate data；项目 metadata 记录来源 | 保留 RCSB、PDB DOI、作者和论文信息 |
| 用户本地上传文件 | 用户提供的数据，不随仓库分发 | UI 已在本地浏览流程使用；项目不得宣称拥有用户文件权利 |
| 首页 SVG/项目代码/文档/应用截图 | Cas9Scope 自有或项目生成内容；当前根目录 MIT License 明确适用范围 | 按 MIT License（仅有权授权的项目原创内容） |
| 原开发仓库的 data/demo/rna-hairpin-synthetic.pdb（本候选包未包含） | metadata 明确为人工简化示意坐标，不是实验结构；来源标为 Cas9Scope local demo fixture，且说明未模拟真实化学几何 | 作为项目自建材料，其代码/数据授权受项目许可证未决影响；维护者确认授权后再随项目公开 |
| 历史 Playwright 截图、trace 或日志 | 项目生成，但可能包括失败状态、机器环境和页面/网络信息 | 只选择必要验收材料公开；审查 `artifacts/` 报告后再发布 |
| RCSB 页面截图、论文图表、外部字体/模型 | 未发现本 README 依赖这些材料；如仓库中另有实例需按原授权逐个核验 | `License status unresolved`，不要从来源网站的 PDB 数据政策外推 |

本机扫描未发现远程字体/CDN 依赖。此结论不覆盖未来新增的资源，也不自动解决项目代码、截图或任何本地生成模型的权利归属。

## 自有代码许可证选项比较

这部分是决策支持，不是替维护者做决定。

| 选项 | 商业使用/再分发 | 专利条款 | 衍生作品 | 适用考虑 |
|---|---|---|---|---|
| [MIT](https://opensource.org/license/mit) | 允许，条件主要是保留版权与许可声明 | 不含 Apache-2.0 式明确专利授权条款 | 可采用不同许可证再分发 | 条文短、采用简单；适合希望低摩擦复用的代码，但不提供明确的专利授权框架 |
| [Apache-2.0](https://opensource.org/license/Apache-2.0) | 允许，需保留许可/NOTICE、修改说明等适用条款 | 含明确的贡献者专利授权和终止条款 | 可对衍生作品采用不同许可，需满足通知条件 | 条款更长、合规材料更多；适合希望明确专利条款的项目 |
| [GPL-3.0](https://opensource.org/license/gpl-3.0) | 允许商业使用和再分发，但分发衍生作品有 copyleft 源码提供要求 | 含专利相关条款 | 分发衍生作品通常需要按 GPL 条件提供源码 | 适合维护者希望衍生分发继续保持相同自由软件条件的定位 |

官方文本：[OSI MIT](https://opensource.org/license/mit)、[OSI Apache-2.0](https://opensource.org/license/Apache-2.0)、[OSI GPL-3.0](https://opensource.org/license/gpl-3.0)。选择应基于所有权、合作机构政策、预期使用与专利/衍生作品目标；未取得维护者决定前不创建 `LICENSE` 文件。

## 发布前应补齐

1. 维护者确认代码和文档的权利人及许可证，新增准确的 `LICENSE` 和必要版权声明。
2. 生成或人工整理包含 Python 与 npm 传递依赖的第三方 NOTICE/许可证材料。
3. 确认 `argparse`、`caniuse-lite` 等特别许可证包的归属材料在分发形式中如何保留。
4. 逐文件确认本地生成/历史 artifacts 和合成 Demo 的公开授权及隐私边界。
5. 对正式构建中实际分发的依赖 bundle 进行 notices 复查。

## Phase 6.2.6-B.1 许可证分类复核（2026-12-07）

本节补充并更正上一节中的历史候选审计，不删除历史记录。最终逐项清单及其实际许可证文本 SHA-256 见内部发布审查材料；公开发行包中的文本和归属索引位于 `THIRD_PARTY_LICENSES/` 与 `THIRD_PARTY_NOTICES.md`。

- **Biopython 1.88**：发行级为 Biopython License Agreement（Custom Permissive / Non-SPDX），不是 OSI 批准或 SPDX 列表内许可证的声明。官方版本文本允许使用、复制、修改和分发，且不收费；条件是保留版权/许可声明，并且未经特定许可不得将贡献者或版权持有人姓名用于广告或宣传。`Bio.__init__`、`Bio.Align.__init__` 和 `Bio.PDB.MMCIF2Dict` 的 1.88 模块头均提供 Biopython License Agreement 或 BSD-3-Clause 双许可。Cas9Scope 实际导入 `Bio.__version__` 和 `Bio.Align.PairwiseAligner`，测试另用 `Bio.PDB.MMCIF2Dict`；对这些具体双许可模块选择 BSD-3-Clause，并保留发行包中完整的两份许可文本。状态为 **Verified with Conditions**，不将发行包整体归为 BSD。
- **caniuse-lite 1.0.30001829**：分类为 **Content / Data License**，许可为 CC BY 4.0，而非软件许可证类别。上游说明来源归属可注明 caniuse.com；本项目未修改该数据，并随发行材料保留完整 LICENSE。由于 B1.1 候选 `npm ci` 未完成，未对候选最终 bundle 是否含该数据重新作结论。
- 许可证统计按 `Permissive Software License`、`Weak Copyleft`、`Strong Copyleft`、`Custom Permissive / Non-SPDX`、`Content / Data License`、`Proprietary / Custom`、`Unknown` 分开；逐行分类见 `review/phase-6.2.6-b1-1/FINAL_DEPENDENCY_LICENSE_AUDIT.csv`。该统计中的 npm 树为已安装源环境的 277 个 Windows 平台包版本参考，不是新候选 clean-install 证据。

数据权利仍然独立于软件许可证：31 项 science manifests/reports 已逐项列入内部权属矩阵。五项被运行时读取，其中实验 oligo 清单、分子类型证据和 oligo–PDB crosswalk 包含论文/实验来源信息。PDB CC0 仅覆盖适用的 PDB archive data files；维护者对项目科学审计输出和实验来源整理的公开授权范围仍需逐项决策。B1.1 保持 BLOCKED，不将这些数据默认为 MIT 或 CC0。




## Phase 6.2.6-B 最终决策与本轮核验（2026-12-07）

维护者已决定 Cas9Scope 原创代码、原创技术文档及项目原创截图采用 MIT License，版权行采用 `Copyright (c) 2026 Cas9Scope contributors`。标准许可证全文位于根目录 `LICENSE`。MIT 不覆盖任何第三方软件或科学数据。

RCSB 官方 policy 将 PDB archive data files 置于 CC0 1.0，并鼓励引用原始作者；不将该政策扩展到论文、网页文本、图像或非 archive 材料。五个结构的条目与论文记录仍见 [DATA_PROVENANCE.md](DATA_PROVENANCE.md)。

本轮在隔离候选 Python 环境中安装 requirements 和 pytest，按 30 个已安装发行包读取 `.dist-info` 的 METADATA 及实际 `licenses/` 原文。`colorama` 元数据没有许可字段，但发行包的 BSD 条款文本已核对；Biopython 1.88 的发行包采用 Biopython License Agreement（自定义/非 SPDX 标识），须由维护者确认其是否满足预期再分发方式。证据、发行包路径和 SHA-256 位于同级 `review/` 清单。

候选 `npm ci` 在本轮环境未能形成可用的候选 `node_modules`。联网执行启动后无 npm 子进程输出/完成状态；离线重试明确以 `ENOTCACHED` 失败（缺少 `zwitch` registry 缓存）。因此本轮没有把源仓库 node_modules 的扫描冒充候选安装审计或候选前端回归。内部参考扫描读取了源仓库已安装目录，并与候选 lockfile 对照：候选 lockfile 340 个 package records，已安装平台需安装记录 278 个（含根包），版本均匹配；该参考扫描不是候选 `npm ci` 的替代验收。npm 逐包材料详见内部 CSV 与报告。

项目生成的科学审计报告、manifest、实验 oligo 来源序列与 crosswalk 不在本轮明确获授权采用 MIT 的三类自有内容之内，也不能据 PDB CC0 自动推导其许可；其再分发授权仍需单独确认。故公开候选的法律/数据授权审查状态仍为 `BLOCKED`。

## Phase 6.2.6-C 补充审查（2026-12-08）

（本段为 2026-12-07 的阶段结论，项目数据许可状态已由本文件末尾的 2026-12-08 最终决策更新。）当时维护者已确认原创数据授权权利，具体许可证仍待决定。

Bravo et al. 2022 文章明确声明 CC BY 4.0，并将第三方排除限定为在 credit line 中单独标出的材料。Extended Data Table 1 列出序列及 IDT/Synthego 来源列；当前表格未检出逐条第三方排除 credit。保留该表格内容时须署名 Bravo 等作者、文章题名、DOI，并链接 CC BY 4.0；本项目还须标明碱基大小写/空格/修饰标签规范化和映射等更改。来源列只记录论文事实，不表示供应商对其他内容作出许可。

本项目没有核验到 Jiang et al. 2016 的 exact synthesized oligo sequence；5F9R 相关序列字段只允许描述为 PDB deposited sequence（archive CC0）。不得称其为已验证 Jiang 实验 oligo。五项 Mapping/Projection 运行文件须按字段拆分许可，不能把 JSON/CSV 文件整体标记成 CC0 或将论文序列一并标记为项目原创。详细字段范围见 `docs/DATA_PROVENANCE.md`。

对其余 26 项审计数据，区分了普通用户运行、正式测试/回归、可由公开输入重新生成及可作为研究补充材料的用途；为保留科学复现性，本次没有删减。PDB 原始部分可按 CC0；项目脚本生成的结构审计与 reconciliation 输出属于项目原创计算/整理的拟许可范围；论文来源序列按对应文章 CC BY 归属。公开 payload 纳入前应在清单中逐项标出这些分层及 NOTICE。

## Phase 6.2.6 最终数据许可决定（2026-12-08）

本节更新并取代本文件此前“项目原创科学数据许可待定”的状态描述；此前各阶段的核验记录保留为历史记录。维护者正式确认：其有权授权的 Cas9Scope 项目原创科学计算、人工注释、映射、crosswalk、alignment、coverage 及整理内容采用 Creative Commons Attribution 4.0 International（CC BY 4.0）。正式说明位于 [`PROJECT_DATA_LICENSE.md`](PROJECT_DATA_LICENSE.md)，字段边界位于 [`DATA_PROVENANCE.md`](DATA_PROVENANCE.md)。

这项授权不改变第三方来源字段：PDB archive 数据按适用的 CC0 1.0 政策；Bravo et al. 2022 Extended Data Table 1 序列按原文 CC BY 4.0 并履行作者/来源/DOI/许可链接及变更说明；Jiang et al. 2016 仅引用书目事实和 5F9R deposited 数据，不将其称为已核验实验合成 oligo。第三方依赖继续按 `THIRD_PARTY_NOTICES.md` 与随包上游许可证/NOTICE 原文处理。没有新增依赖或第三方材料。

CC BY 4.0 官方文本与摘要：<https://creativecommons.org/licenses/by/4.0/legalcode>、<https://creativecommons.org/licenses/by/4.0/>。许可要求适当署名、许可链接和变更说明；本项目原创数据署名采用 `Cas9Scope contributors`，不增加未经确认的个人或机构权利人。


