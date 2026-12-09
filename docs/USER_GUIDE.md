# Cas9Scope 用户指南

本指南依据当前首页、结构浏览页和 `/dev/molstar` 分析工作台编写。界面是中文科研分析界面，结构来源、输入来源和坐标状态会分别展示。

## 1. 选择入口

- 首页 `/`：查看平台定位与发卡结构示意，并进入分析工作台或结构浏览器。
- 结构浏览 `/structure-browser`：默认载入本地 1JWC RNA NMR 结构，可切换整体/核酸聚焦视角，或在浏览器中选择本地 PDB/mmCIF 文件。
- 分析工作台 `/dev/molstar`：选择参考 Cas9 结构，输入序列并执行 Mapping、Duplex 或 Projection 分析。

首页 SVG 是说明性示意图，不是原子坐标渲染。1JWC 是 histone mRNA stem-loop binding protein 相关的 RNA NMR 结构，不是 Cas9 结构，也不是用户实验数据。

## 2. 使用 Mapping

1. 在工作台选择参考 PDB 结构。
2. 选择核酸序列来源和分子类型，输入原始序列；若来源于项目的实验 oligo 记录，使用相应的受信记录入口。
3. 明确序列方向、链角色约束与比对选项；未确认的方向不会被程序升级成已核验来源事实。
4. 运行分析并查看位置、匹配状态、候选和坐标覆盖。
5. 点击具备唯一映射且有坐标的位置可定位 Mol* 残基；无坐标、歧义和 unresolved 位置不会伪造选择。

Mapping 的目标是输入序列到参考结构的对应，不是 Guide–Target duplex 比对。`label_asym_id`/`label_seq_id` 与 author chain/residue 编号是不同字段，查看结果时不要混为一谈。

## 3. 使用 Guide–Target Duplex

Duplex 输入要求完整 Guide spacer、明确分子类型和 5′→3′方向，以及明确的 Target TS DNA 原始序列和区间。Target interval 是完整 Target TS 原始 5′→3′序列上的 1-based inclusive 坐标。应用会按反平行关系遍历 Target，不要求用户额外反向互补序列。

结果中可查看所有策略内最优 alignment 候选、逐列 relation、确定错配、ambiguous 配对、gap run 和 putative bulge candidate。工程评分参数用于可复现的算法排序，不是实验概率或生物学最优评分。PAM 未核验时不生成 PAM-proximal/distal 位置；本版本不做长 DNA 自动搜索或实验活性预测。

## 4. 使用结构 Projection

先完成 Duplex 分析，再分别指定 Guide 与 Target TS 的来源、结构和映射条件。服务端将两侧独立映射到参考结构，再使用 Duplex alignment column 关联这两侧映射。请在右侧详情核对：

- PDB 与 model；
- label/auth 链与残基编号；
- component 身份；
- mapping 方法、方向和来源状态；
- coordinate availability；
- projection、selection 和物理拓扑状态。

Projection 表示输入序列位置与参考 PDB deposited polymer 或来源 crosswalk 的序列参考关系。它不证明输入 oligo 真实存在于该实验结构，不证明 mismatch 在结构中发生，也不证明 cleavage/activity。7S4X 的两条 TS 物理链 C/auth C 和 D/auth c 始终分别保留。

只有存在真实坐标的物理残基才能进入 Mol* selection。partial candidate 需要用户显式预览；ambiguous/unresolved 不会自动变成已核验选择。

## 5. 结构浏览与本地文件

结构浏览页的默认 1JWC 是本地内置参考结构。右侧信息显示登记实体长度与实际观测范围；页面不把未观测残基绘制成真实原子。选择本地 `.pdb` 或 `.cif/.mmcif` 后，浏览器加载该文件；恢复 Demo 可回到 1JWC。此页面本地文件浏览不会将文件提交到 Mapping、Duplex 或 Projection API。

## 6. 四个 Cas9 参考结构

工作台随仓库提供 7S4U、7S4V、7S4X 和 5F9R。链角色、结构方法、论文引用、实验 oligo 与 deposited sequence 的区别，以及各结构已知限制见[数据溯源文档](DATA_PROVENANCE.md)。特别注意：5F9R 的原始 Jiang 实验 oligo 尚未在项目中核验；7S4X 的 C 与 D 是分开的物理链。

## 7. 常见状态解释

| 状态/概念 | 含义 |
|---|---|
| ambiguous | 有多个映射或序列解释，不能自动挑选为唯一结果 |
| unresolved | 当前来源/方向/位置证据不足以作确定映射 |
| no coordinate | 序列位置存在或可映射，但参考结构中没有对应原子坐标 |
| ambiguous_pair | IUPAC 集合中存在 canonical 配对可能；并非确定物理配对 |
| definite_mismatch | 双方碱基确定且不互补的序列关系 |
| putative bulge | 由 alignment gap 和 anchor 规则提出的候选，不是结构观察 |
| structural projection | 输入位置映射到参考结构身份；不等同于实验来源验证 |

更完整的规范见 `docs/DATA_SPEC.md`、`docs/MAPPING_SPEC.md`、`docs/API_SCHEMA_SPEC.md` 和 `docs/MOLSTAR_INTEGRATION_SPEC.md`。

