# 科学数据来源与溯源

**核验日期：2026-12-06。** 本文将 PDB 登记信息、项目本地 manifest、逐位映射审计和论文内容分开陈述。引用链接指向 RCSB PDB 或原始论文。结构坐标属于参考数据；其存在不等于本项目实验来源已核验。

## 结构清单

| PDB | 结构类型/方法 | 分辨率或实验信息 | 本地路径 | 主要用途 |
|---|---|---|---|---|
| [7S4U](https://www.rcsb.org/structure/7S4U) | *Streptococcus pyogenes* Cas9–核酸复合物；单颗粒电子显微镜 | 3.56 Å；12–14MM DNA substrate，5 min time point | `data/structures/7S4U.cif`、`.cif.gz`；`data/structures/7S4U.metadata.json` | Cas9 参考结构及序列/结构联动 |
| [7S4V](https://www.rcsb.org/structure/7S4V) | Cas9–核酸复合物；单颗粒电子显微镜 | 3.28 Å；12–14MM DNA，60 min time point，kinked conformation | `data/structures/7S4V.cif`、`.cif.gz`；metadata 同目录 | Cas9 参考结构；支持经核验片段的映射 |
| [7S4X](https://www.rcsb.org/structure/7S4X) | Cas9:gRNA–DNA 复合物；单颗粒电子显微镜 | 2.76 Å；18–20MM DNA，1 min time point，kinked active conformation | `data/structures/7S4X.cif`、`.cif.gz`；metadata 同目录 | Cas9 参考结构，包含两个独立 TS 物理链 |
| [5F9R](https://www.rcsb.org/structure/5F9R) | Cas9–sgRNA–dsDNA 复合物；X-ray diffraction | 3.40 Å | `data/structures/5F9R.cif`、`.cif.gz`；metadata 同目录 | PDB 登记序列来源的参考结构；保留 GTP 特殊 component |
| [1JWC](https://www.rcsb.org/structure/1JWC) | RNA hairpin NMR 溶液结构；一个提交的 conformer | Solution NMR；分辨率不适用 | `data/demo/rna-hairpin-1jwc.cif`；metadata 在 `data/demo/rna-hairpin-1jwc.metadata.json`，离线副本在 `frontend/public/demo/` | 结构浏览器默认 RNA 示例，不是 Cas9 结构 |

## 论文来源

- 7S4U、7S4V、7S4X：Bravo JPK, Liu MS, Hibshman GN, et al. “Structural basis for mismatch surveillance by CRISPR-Cas9.” *Nature*. 2022;603:343–347. [DOI 10.1038/s41586-022-04470-1](https://doi.org/10.1038/s41586-022-04470-1)。RCSB 将这三个条目列为该论文的 primary citation related structures。
- 5F9R：Jiang F, et al. “Structures of a CRISPR-Cas9 R-loop complex primed for DNA cleavage.” *Science*. 2016;351:867–871. [DOI 10.1126/science.aad8282](https://doi.org/10.1126/science.aad8282)。条目标题和论文描述的是预备 DNA cleavage 的复合物；Cas9Scope 不据此推断用户样本的活性。
- 1JWC：DeJong ES, Marzluff WF, Nikonowicz EP. “NMR structure and dynamics of the RNA-binding site for the histone mRNA stem-loop binding protein.” *RNA*. 2002;8:83–96. [DOI 10.1017/S1355838202013869](https://doi.org/10.1017/S1355838202013869)。RCSB 说明该研究描述 26 nt sequence，并报告一个包含保守 6-bp stem 与 4 nt loop 的 16 nt stem-loop motif。

## 项目中的链角色与证据边界

主要来源文件：

- `data/manifests/chain_role_manifest.json`
- `data/manifests/experimental_oligo_manifest.json`
- `data/manifests/oligo_molecule_type_evidence.v1.json`
- `data/reports/chain_sequence_audit.csv`
- `data/reports/coordinate_coverage_by_chain.csv`
- `data/reports/oligo_pdb_alignment.csv`
- `data/reports/sequence_reconciliation_summary.json`
- `data/reports/mapping_engine/`

manifest 的 label chain 与 auth chain 字段是不同身份维度。项目在输出物理残基身份时保留 PDB/model/label 链与残基，并在可用时保留 auth 编号、insertion code、component 与坐标状态。

### 7S4U

已核验链角色 manifest：label/auth A 为 Cas9 protein，B 为 gRNA，C 为 TS，D 为 NTS。实验 TS oligo 来源位置 3–38 对应 C label 1–36；NTS oligo 来源位置 37–53 对应 D label 1–17。RCSB 记录为 12–14MM substrate 的 5 分钟冷冻电镜时间点。论文公开 guide 序列与 PDB deposited guide 之间存在已记录差异，因此不得把两者默认为同一来源序列。结构坐标未覆盖的登记位置仍显示为无坐标，不产生真实 Mol* selection。

### 7S4V

角色为 A Cas9、B gRNA、C TS、D NTS。项目可信 crosswalk 仅支持已审计 TS oligo 17–42 到 C label 8–33 的位置关系；C label 1–7 不得补作该实验 oligo 的已核验映射。NTS 的模糊 N 区域及缺坐标部分必须保持各自的不确定状态。

### 7S4X

manifest 标注 label B/auth B 为 gRNA；label C/auth C 与 label D/auth c 分别是 `TS_segment_C`、`TS_segment_D` 两条独立 TS 物理链；label E/auth D 为 NTS。项目 crosswalk 中来源 oligo 位置 7–22 映射到 label C/auth C block，位置 23–42 映射到 label D/auth c block。来源位置相邻不构成跨链共价连接证据；不得拼接为一个连续 PDB label 序号或一个连续物理链。

### 5F9R

角色 manifest 标注 label B/auth A 为 gRNA，label C/auth C 为 TS，label D/auth D 为 NTS，label A/auth B 为 protein。gRNA 中的 GTP 保持 `component_id=GTP` 与 special component 身份；label 117、118 等无坐标位置保留登记身份但不产生 selection。Cas9Scope 当前未取得已核验的 Jiang 原始实验 oligo，5F9R 仅支持 PDB deposited sequence 来源；PDB 登记序列不得冒充实验合成 oligo。

### 1JWC

本地 metadata 将其标为 `experimental_structure`、SOLUTION NMR，entity 1、label/auth chain A。RCSB 登记聚合物序列长 28 nt；项目 metadata 记录实际观察坐标为 label 8–23（16 residues），对应 auth 1–16。未观测登记位置 label 1–7、24–28 没有原子坐标。RCSB 所引论文摘要称研究对象为 26 nt sequence，并描述 16 nt hairpin motif。项目 Demo 展示有坐标的 16 nt 核心；不得将 28 nt entity、26 nt 论文对象和 16 nt 坐标覆盖混为一项。首页 SVG 是经过设计的说明图，不是 1JWC 坐标的精确重建。

## 未纳入候选包的合成示意 fixture

原开发仓库中的 `data/demo/rna-hairpin-synthetic.pdb` 与 `data/demo/rna-hairpin-synthetic.metadata.json`（本候选包未包含）是 16 nt 的人工简化原子坐标 fixture，metadata 标注 `synthetic_illustration`、`experimental_structure=false`，并明确说明其未模拟真实化学键长、键角、氢键或构象能量。它不是实验结构或科学分析输入。该 PDB 由项目本地 demo fixture 生成；公开分发范围仍与项目自有代码许可证未决相关，需维护者确认。

## 数据文件许可与引用

RCSB 对 wwPDB archive 中的 PDB 数据文件说明采用 CC0 1.0；RCSB 鼓励在可行时注明结构原作者。该政策不等于网页文章、图片、论文全文或所有第三方数据都适用 CC0。公开分发结构数据时应保留 PDB ID、原作者和论文引用。具体授权审查见[第三方许可证审查](THIRD_PARTY_LICENSE_AUDIT.md)。

本文件中 PDB 条目和方法/分辨率信息以 RCSB 页面核对，项目内链身份和位置限制以当前 manifest、metadata 与审计报告核对。外部页面查阅日期为 2026-12-06。

## Phase 6.2.6-B.1 权属边界补充

PDB archive 数据的 CC0 归属不自动覆盖项目整理的实验 oligo 来源、分子类型证据、crosswalk 或混合来源序列协调结果。相关文件的逐项来源、生成脚本、运行依赖和字段权利边界列于内部发布候选审计矩阵。维护者已确认有权授权项目原创计算/注释/映射/整理成果按 CC BY 4.0 授权；许可范围及署名条件见 [项目原创科学数据许可](PROJECT_DATA_LICENSE.md)。不因 JSON/CSV 格式自动适用 MIT 或 PDB CC0。

本项目实验来源记录引用 Bravo et al. 2022 的主文/Extended Data；Jiang et al. 2016 的精确实验 oligo 序列在现有记录中未恢复，且数据材料还记载 IDT/Synthego 来源。引用和序列转录事实应与 PDB deposited polymer sequence 分开；在取得相应再分发权利确认前，不把此类内容标为 CC0 或 MIT。RCSB 对 PDB archive 文件适用的 CC0 政策及归属建议见 [RCSB PDB policies](https://www.rcsb.org/pages/policies)。


## 许可与再分发边界（Phase 6.2.6-B）

维护者已为 Cas9Scope 原创代码、原创技术文档及项目原创截图选择 MIT License；标准文本位于仓库根目录 `LICENSE`。本许可不改变第三方依赖的原许可。RCSB 官方政策说明 wwPDB archive data files 适用 CC0 1.0；本项目仍保留各 PDB ID、结构作者和对应论文引用。CC0 不延伸至论文全文、论文图表、网页文章或第三方图片。

PDB 坐标、论文/实验来源信息、项目生成的结构审计表、实验 oligo manifest 与 crosswalk 是不同来源类型。实验序列及逐位来源 crosswalk 不应仅因其出现在项目目录、由项目整理，或与公开结构有关联，就自动视为项目自有内容或 PDB CC0 内容。这些混合文件不得统一套用单一许可；项目原创字段已按 CC BY 4.0 授权，PDB archive 与论文来源字段继续分别遵循 CC0 和论文 CC BY 4.0。字段范围见本文和项目数据许可说明。完整依赖文本和材料边界见 [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) 与 [THIRD_PARTY_LICENSE_AUDIT.md](THIRD_PARTY_LICENSE_AUDIT.md)。查阅日期：2026-12-07。

## Phase 6.2.6-C：字段级许可与维护者授权记录

核验来源：RCSB PDB 官方政策说明 PDB archive data files 适用 CC0 1.0，并鼓励在可行时注明原结构作者；Bravo et al. 2022 文章声明采用 CC BY 4.0，且第三方材料若被 credit line 排除则不在许可范围。Extended Data Table 1 记录所用核苷酸序列，并列出 Source（IDT/Synthego）。当前表格未见逐项第三方排除标记。来源：[RCSB PDB policies](https://www.rcsb.org/pages/policies)、[Bravo et al. 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC8907077/)、[CC BY 4.0 legal code](https://creativecommons.org/licenses/by/4.0/legalcode)。

维护者于 2026-12-08 确认 Cas9Scope 有权授权的项目原创科学计算结果、人工注释、映射与整理成果采用 CC BY 4.0。该决定仅覆盖项目原创部分，不扩大到第三方材料。适当署名应给出材料/贡献者、来源链接和 CC BY 4.0 链接，并说明规范化、重排或计算变更；明确排除 PDB CC0 数据及其他第三方许可材料。

### 五项运行文件的字段分层

| 文件与字段范围 | 来源与拟处置 |
|---|---|
| `chain_role_manifest.json`：PDB ID、label/auth chain、entity、PDB 登记序列/坐标覆盖基础字段 | PDB archive 数据按 CC0 1.0，保留 PDB ID、沉积作者与论文归属。 |
| 同文件：`role`、`logical_strand_id`、`segment_id`、`sequence_direction`、`role_evidence`、`confidence`、`notes`、核验日期/来源解释 | 项目原创的链角色判定、证据组织和注释；维护者授权公开，按项目数据 CC BY 4.0 授权。来源链接/标题作为来源指针，不转授权所链接文章正文。 |
| `experimental_oligo_manifest.json`：12 条 Bravo TS/NTS 与 sgRNA 表格记录中的表格原始序列 | Bravo et al. 2022 Extended Data Table 1，文章 CC BY 4.0。发布时按作者/DOI/许可署名，并说明去空格、碱基大小写、修饰标签处理及字段规范化。Source 列中的供应商名称是论文事实，不代表供应商另行授权或限制。 |
| 同文件：项目 `oligo_id`、规范化序列、条件/链角色映射、验证状态、差异说明、结构关系 | 项目整理和计算结果按项目数据 CC BY 4.0 授权；输入论文序列仍单独标记 Bravo CC BY 来源。已记录的序列长度/转录差异保持显式，不自动校正原始记录。 |
| `oligo_molecule_type_evidence.v1.json`：`source_sequence_as_printed`、表格行和来源定位 | 对应 Bravo 表格的内容按文章 CC BY 4.0 归属。 |
| 同文件：`molecule_type` 判定、match status、discrepancy note、verification status、项目 source summary/classification rule | 项目核验、摘要和计算字段；获维护者授权，按项目数据 CC BY 4.0 授权。不得将类型分类表述为论文未支持的实验结论。 |
| `oligo_pdb_alignment.csv`：PDB ID、label/auth 链/残基、PDB base、坐标可用性 | 来自 PDB archive 的登记/坐标字段按 CC0 1.0。 |
| 同文件：Bravo oligo base/id、对齐方向/状态/方法、block、confidence 和证据说明 | 输入序列依 Bravo 文章 CC BY 4.0 署名；映射算法结果、残基关联及解释属于项目原创计算，按项目数据 CC BY 4.0 授权。不得给整张混合 CSV 套单一来源标记。 |
| `residue_coordinate_inventory.csv`：链/实体/残基 ID、component、原始编号和坐标字段 | 从四份 PDB archive CIF 读取的内容按 CC0 1.0。 |
| 同文件：覆盖率、原子计数汇总、坐标模型 inventory、解析状态 | 由项目脚本从 CC0 坐标计算生成，属项目原创计算结果；按 CC BY 4.0 授权并同时标明输入 PDB ID。 |

Jiang 2016：本项目没有找到可核验的精确实验合成 oligo 序列。5F9R 的 entity/polymer sequence、component identity、残基/坐标可按 PDB archive CC0 来源使用；作者、题名、期刊、年份、DOI 是必要书目事实。只保留来源链接、书目字段和项目自行撰写的“尚未核验 exact experimental oligo”状态，不复制 Jiang 论文正文或补充材料，不将 PDB deposited sequence 标成经验证实验 oligo。商业供应商条目在论文中被提及，不足以证明其拥有或限制此处逐字记载的文章表格内容。

5 项运行文件继续完整保留，确保 Mapping/Projection 不受影响。发布材料在字段/记录层区分 `PDB_CC0`、`BRAVO_ARTICLE_CC_BY_4.0` 与 `CAS9SCOPE_ORIGINAL_DATA_CC_BY_4.0`，避免为混合文件整体贴单一许可。

### 其他 26 项审计数据的发布用途

- **回归测试必需并随测试复现有价值**：`chain_inventory.csv`、`chain_role_audit.json`、`chain_role_audit_checks.json`、`chain_sequence_audit.csv`、`coordinate_coverage_by_chain.csv`、`unobserved_residues.csv`、`mapping_engine/*.json`、`sequence_alignment/{pdb}/alignment.{json,txt}`、`sequence_reconciliation/{pdb}/reconciliation.json`、`sequence_reconciliation_summary.json`、`structure_summary.json`。其 PDB 派生字段按 CC0，项目生成的统计/判定/注释按项目数据 CC BY 4.0；Bravo 源序列按论文 CC BY 4.0 归属。
- 这些报表不是一般页面运行时的直接读取依赖，但会被审计、生成脚本或测试用于回归和复核；本轮将其纳入内部全功能包，未删除或替换 fixture。公开 payload 随包保留来源记录和生成脚本，并按 PDB CC0、论文 CC BY 4.0 与项目数据 CC BY 4.0 字段来源分层标注。
- `data/reports/mapping_engine/5F9R_PDB_deposited_RNA.json` 只代表 PDB 登记 RNA 数据及项目解析输出，不能描述成 Jiang 实验 oligo 数据。

逐项文件、大小、SHA-256、生成脚本和运行/测试用途见内部 `SCIENTIFIC_DATA_FINAL_DISPOSITION.csv` 与 `SCIENTIFIC_DATA_TEST_DEPENDENCY_MAP.csv`；本轮未更改科学数据。





## 当前生效许可摘要（2026-12-08）

- 项目原创科学计算、人工注释、映射、crosswalk、alignment、coverage 与整理字段：CC BY 4.0，署名 `Cas9Scope contributors`；使用时需附许可链接并说明变更。见 [PROJECT_DATA_LICENSE.md](PROJECT_DATA_LICENSE.md)。
- PDB archive 坐标/登记字段：适用 CC0 1.0；保留 PDB ID、作者及相关论文归属。RCSB 将 PDB archive data files 标为 CC0 1.0，参见 <https://www.rcsb.org/pages/policies>。
- Bravo et al. 2022 Extended Data Table 1 序列：来源文章明确 CC BY 4.0；Cas9Scope 的序列规范化/字段映射须注明为修改并保留来源署名、DOI 与许可链接。文章许可及 credit-line 例外见 <https://pmc.ncbi.nlm.nih.gov/articles/PMC8907077/>。
- Jiang et al. 2016：本项目只使用 5F9R deposited PDB 数据和书目事实；未验证其论文中的 exact synthesized oligo，不把 PDB deposited sequence 描述为实验合成 oligo。

上述分层适用于混合数据文件中的相应字段，不构成对整份文件统一来源或统一许可的声明。网页来源核对日期：2026-12-08。
