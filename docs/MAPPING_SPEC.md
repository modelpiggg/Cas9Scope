# Cas9Scope 序列—结构映射规范（MAPPING_SPEC）

版本：1.1（Phase 6.2.1 增补）  
状态：v1.1 旧行为与 v1.2 query-to-polymer mapping 策略并存；Guide–Target duplex 采用独立的 `duplex_schema_version=1.0` 纯序列接口，不改变本规范中的既有映射 API 语义。既有 unresolved 关系不会因 duplex 输出而自动升级。

## 1. 目标与语义

前向：用户输入序列 → 参考聚合物序列 → alignment columns → PDB 残基 → 原子坐标 → Mol* selection。反向：Mol* selection → model/label chain/label residue → alignment column → reference position → input position。

每一映射边均须保存来源和状态。用户位置、实验 oligo 位置、论文 duplex position、PDB label_seq_id、auth_seq_id、Mol* 内部索引互不等同。结构主键为 (pdb_id, model_id, label_asym_id, label_seq_id)；auth 编号仅并列保存。缺坐标不等于没有序列匹配。

## 2. 请求输入

```json
{
  "input_sequence":{"raw":"...","molecule_type":"DNA","direction":"5_to_3","allow_reverse_complement":true},
  "reference":{"pdb_id":"7S4U","chain_role":"TS","label_asym_id":null},
  "condition":{"id":"12-14MM","source":"optional user selection"},
  "alignment_policy":"auto",
  "include_unobserved_positions":true
}
```

支持 DNA/RNA、5_to_3/3_to_5/unknown 方向。方向 unknown 时正向和反向互补均生成候选，不能自动作生物学方向判定。可按 PDB、已核验角色、label chain、实验条件筛选。不得依链长推断角色。用户原串必须保留；非法字符报错，IUPAC 模糊碱基按集合语义处理。

## 3. 方向候选与序列比对

- 保留输入原文和标准化步骤。正向和反向互补作为不同候选；RNA/DNA 配对比较可以临时按 U/T 互补规则比较，原始字母不改写。
- v1.1 的 `auto` 永久保持 Exact 优先、Local 回退及旧评分，不受 v1.2 算法更新影响；v1.2 不接受 `auto` 或 `local`。
- v1.2 `exact` 只接受原始 IUPAC 符号逐字符相同的 substring（含重叠）；例如 `R/R` 可构成 exact 候选但其碱基确定性仍为 ambiguous，`R/A` 和 `N/A` 不构成 exact 命中。只有显式 `pairing_mode=rna_dna_pairing` 且两侧 molecule type 不同，才可在不改写 raw base 的前提下建立 U/T 比较视图；该显式跨分子转换也适用于 Exact 的比较视图。
- v1.2 `global` 两端均收费；`semi_global` 要求 Query 全长参与，Reference 左右 terminal overhang 免费，内部 query/reference gap 使用 affine penalty。reference 端部 overhang 不表示 query 未覆盖；无 gap、无替换、无 ambiguity、单一候选且全 query 有对应时可为 `exact_unique`。所有 terminal/internal gap 均以不同 operation 列输出。
- v1.2 不提供 `local`；不得用 local 替代 semi-global。
- 全部同分最优 traceback 必须保留（或用可遍历 DAG/等价紧凑表示）。不能只取 aligner 返回的第一项。
- substitution、insertion、deletion、terminal overhang 均写入 alignment columns；N/IUPAC ambiguity 不计作确定 exact 字母。
- 每次记录算法名、版本、打分参数、方向候选和参考序列哈希。

## 4. 逐位位置转换

Alignment column 示例：

```json
{"column":1,"input_position":1,"reference_position":12,"operation":"match","input_symbol":"A","reference_symbol":"A","base_relation":"compatible"}
```

分别维护 input_position（用户输入 1-based）、alignment_column、reference_position、label_seq_id、auth_seq_id、insertion_code、coordinate_residue_key。实验 oligo 位置和论文 duplex position 只有在独立来源映射验证后填写。gap 列不挤压后续位置；重复序列造成的一对多/多对一均返回候选集合。

## 5. 状态定义

Mapping 状态：

- exact_unique：全输入覆盖，明确字母，唯一链/方向/连续区间，无 gap。
- partial：可确定局部区间，但有 gap、overhang 或输入/参考未全覆盖。
- ambiguous：多个同分 alignment、重复位置、方向或链候选无法依据证据消歧。
- unresolved：需要外部链角色或原始实验来源证据；计算分数无法解决。
- no_sequence_match：全部声明候选不满足策略门槛，需说明检查范围及原因。
- not_assessed：尚未执行。

坐标状态独立取 `observed`、`unobserved`、`not_assessed`；化学身份另用 `component_kind=standard_nucleotide|special_component` 表达，并保留 `component_id`。序列匹配但没有坐标时，可为 mapping_status=exact_unique 且 coordinate_status=unobserved；Mol* selection 为空并附原因。`no_coordinate` 不得替代 `no_sequence_match`。

## 6. 返回结构

```json
{
  "schema_version":"1.0",
  "mapping_id":"generated-id",
  "input":{"raw_sequence":"ACGT","normalized_sequence":"ACGT","molecule_type":"DNA","direction":"5_to_3"},
  "reference":{"pdb_id":"EXAMPLE","label_asym_id":"X","auth_asym_id":"A","entity_id":"1","role":"unknown","sequence_source":"PDB_deposited_polymer"},
  "alignment":{"method":"exact_substring","orientation":"forward_5_to_3","score":null,"coverage_fraction":1.0,"identity_fraction":1.0,"gap_count":0,"mismatch_count":0,"optimal_alignment_count":1,"columns":[]},
  "positions":[],"viewer_selections":[],
  "confidence":{"level":"high","evidence_factors":[],"not_a_probability":true},
  "provenance":{"reference_file_sha256":"...","algorithm_version":"...","generated_at":"..."}
}
```

同分方案较多时 optimal_alignment_count 可为字符串 many，并附 alternatives DAG。分数可以为空；可信度不是概率。

## 7. Mol* Selection 接口

```json
{"pdb_id":"7S4U","model_id":"1","model_index":0,"label_asym_id":"C","label_seq_id":"29","auth_asym_id":"C","auth_seq_id":"29","insertion_code":"","residue_selection":true,"atom_names":[],"coordinate_status":"observed"}
```

selection 至少含结构、model、label_asym_id、label_seq_id、坐标状态；auth 编号作为 provenance/display。model_index 是 viewer adapter 字段，须可映射回 mmCIF model_id。高亮范围仅能在同一 model 和 label asym 链内使用经过验证的连续 label_seq_id 集合。未观察位置无 viewer selection。前端不得只凭 auth_seq_id 猜测链或残基。

## 8. 当前四结构约束

- 7S4U：已核验 TS/NTS oligo 区间可以作为来源比对证据；PDB guide 与来源部分 guide 序列差异 unresolved。无坐标位置不返回 3D selection。
- 7S4V：TS 仅部分来源映射；未核验位置与 NTS 不补齐。
- 7S4X：C、D 保持独立 asym chain，可共用经证据支持的 logical_strand_id=TS 并分别输出 selection；NTS 中 N 不作为确定 exact 碱基。
- 5F9R：GTP 保留 component_id；原始 oligo 不可得时只称 PDB-deposited sequence mapping；117/118 不可 3D 选择。

## 9. Schema 示例（仅示意，不是实验数据）

### 9.1 唯一 exact 且有坐标

```json
{"example_kind":"schema_illustration","mapping_status":"exact_unique","input_position":1,"alignment_column":1,"reference_position":1,"pdb_residue":{"pdb_id":"EXAMPLE","model_id":"1","label_asym_id":"A","label_seq_id":"1","auth_asym_id":"X","auth_seq_id":"5","insertion_code":""},"coordinate_status":"observed","viewer_selection":{"model_index":0,"label_asym_id":"A","label_seq_id":"1"}}
```

### 9.2 序列匹配但无坐标

```json
{"example_kind":"schema_illustration","mapping_status":"exact_unique","input_position":4,"reference_position":4,"pdb_residue":{"pdb_id":"EXAMPLE","label_asym_id":"B","label_seq_id":"4","auth_seq_id":"?"},"coordinate_status":"unobserved","viewer_selection":null,"reason":"registered polymer position has no atom_site coordinates"}
```

### 9.3 N 导致不确定

```json
{"example_kind":"schema_illustration","mapping_status":"ambiguous","input_symbol":"A","reference_symbol":"N","base_relation":"compatible_but_indeterminate","coordinate_status":"unobserved","viewer_selection":null}
```

### 9.4 7S4X 多片段逻辑链

```json
{"example_kind":"schema_illustration","logical_strand_id":"TS","segments":[{"segment_id":"1","pdb_id":"7S4X","label_asym_id":"C","label_seq_id_start":"1","label_seq_id_end":"16","source_interval":{"oligo_id":"verified-source-id","start":7,"end":22}},{"segment_id":"2","pdb_id":"7S4X","label_asym_id":"D","auth_asym_id":"c","label_seq_id_start":"1","label_seq_id_end":"20","source_interval":{"oligo_id":"verified-source-id","start":23,"end":42}}],"physical_chain_merge":false,"viewer_selections":[{"label_asym_id":"C","label_seq_ids":["1","16"]},{"label_asym_id":"D","label_seq_ids":["1","20"]}]}
```

EXAMPLE 和占位 oligo ID 不可作为实验记录导入。每项仅表示 schema illustration。

## 10. 可信度与验收

输出 level（high/medium/low/unresolved）与解释因素，至少考察输入覆盖、alignment length、匹配兼容度、替换、gap 数与位置、方向唯一性、同分方案数、模糊字符、重复区域、链角色证据、来源核验状态、坐标可用性。坐标可用性决定 viewer 能否显示，不抹掉 sequence mapping。不能把单一分数包装成生物学概率。

## 11. Phase 6.2.1 v1.2 实现约束

### 11.1 策略与评分 profile

新版在 `cas9scope_mapping/semiglobal.py` 中独立实现，不复用或改写 v1.1 评分路径。profile：

| `alignment_config_version` | Match | mismatch | gap open | gap extend | 说明 |
|---|---:|---:|---:|---:|---|
| `legacy_v1_1` | +2 | −1 | −3 | −0.25 | 仅供 v1.2 exact/global 对照；v1.1 仍走其原有实现 |
| `semi_global_v1` | +2 | −3 | −5 | −1 | 新 semi-global 配置；gap 长度 k 的代价为 open + (k−1)×extend |

Global/Semi-global 的确定碱基同一 +2；确定不相容 −3；IUPAC 集合相交但不能确定具体碱基为 0 并标 `base_certainty=ambiguous`；集合不相交为 −3。N 不作为确定匹配通配符。该集合兼容评分不改变 Exact 的字面符号规则。仅 `pairing_mode=rna_dna_pairing` 且输入/参考确为不同 molecule type 时，比较视图可将 U 视为 T；原始字母、raw 序列和来源文件不变。该模式不是 Guide–Target 互补分析。

输出记录 `alignment_config_version`、各评分参数、affine 公式、terminal policy、method、Biopython 版本。实现通过显式最优路径 DAG 回溯枚举全部同分 traceback；不依赖 PairwiseAligner 隐式返回顺序。

### 11.2 方向、候选与预算

`sequence_orientation` 表示输入声明；`orientation_status` 表示来源方向证据（verified/unknown/unresolved），两者不可互相替代。来源 unresolved 时不运行自动方向搜索。方向 unknown 时必须分开搜索 forward 与 reverse-complement，分别返回方向内全部最优候选，不跨方向比 score 决定实验方向；若用户关闭 reverse-complement，则该组合明确拒绝。即使序列为回文，两个方向仍是不同候选身份。

候选身份包括 PDB、model、物理 label chain、orientation、reference interval 和完整 traceback signature。API v1.2 可用 `pdb_ids` 搜索多结构；请求级 10,000 上限覆盖所有这些身份维度。第 10,001 个不同候选触发 `candidate_limit_exceeded`，不截断返回 candidates、不输出 Mol* selections、不判 no match 或唯一。详见 API_SCHEMA_SPEC v1.2 overflow envelope。

### 11.3 alignment column operation

v1.2 列明确采用：`aligned_pair`、`substitution`、`ambiguous_pair`、`query_insertion`、`reference_deletion`、`reference_left_overhang`、`reference_right_overhang`。所有列保留 Query 输入位置（若有）、reference position（若有）、raw/normalized/oriented/comparison base、certainty、comparison relation、label/auth 编号、坐标状态、component ID/kind 和物理残基身份。Reference terminal overhang 不进入 query 的 position mapping；query insertion 无参考残基；reference deletion 无输入位置。

### 11.4 v1.2 映射状态

`mapping_status` 描述 Query 到 polymer 的序列映射；`candidate_ambiguity`、`orientation_status`、`base_certainty`、`role_evidence_status`、`coordinate_status`、`component_kind` 和 `source_sequence_status` 分轴保留。多个最优 traceback、region、model、PDB、物理链或方向时顶层为 ambiguous，保留所有候选且不生成选择对象。单一候选有 gap、确定替换或不确定碱基时为 partial；唯一、全 Query 逐位明确匹配时为 exact_unique。坐标缺失不改变 sequence mapping 状态。

### 11.5 Phase 6.2.2 逐位来源与 invariant

v1.2 每个 alignment column 保留 `query_position_original`（与用户原始序列 1-based 位置一致）和 `query_position_oriented`（该候选计算方向中的 1-based 位置）；旧字段 `input_position` 保持兼容，并与 `query_position_original` 相同。`raw_base` 保留原输入字符大小写，`normalized_base` 表示仅移除空白并大写后的用户序列，`oriented_base` 表示方向变换后的碱基，`comparison_base` 仅在明确的跨 DNA/RNA pairing 模式下进行临时比较视图转换。输入字符串和来源记录不被覆盖。

位置换算规则：对于候选方向为 Forward，oriented position 映回规范化输入位置为自身；Reverse Complement 时为 `N - query_position_oriented + 1`。若用户输入方向为 `3_to_5`，原始输入位置再按 `N - normalized_position + 1` 还原。两步分别保留，不能将候选方向证据与用户方向声明合并。`unknown` 的方向候选各自保留；`unresolved` 来源方向不生成确定映射。

`alignment_id` 唯一标识本候选路径，包含候选物理身份及完整 traceback。`mapping_block_id` 标识同一候选内连续且同向递增的 paired run；gap 与 terminal overhang 不映射为残基，并终止当前 block。Query insertion 仍保留 Query 位点，但 reference identity、PDB 编号和 block 均为 null。Reference deletion 只保留 reference 身份，不制造 query 位置。连续 gap 每列分别保留。每个 reference-consuming column 的物理身份以 `(pdb_id, model_id, label_asym_id, label_seq_id)` 为准，auth 编号、insertion code、component ID/kind 和坐标状态并列保留。

逐候选生成时必须验证并在失败时抛数据完整性错误：完整 Query 的原始位置与 oriented 位置各消费一次；方向转换符合上述可逆公式；paired operation 同时有 Query 和 Reference；query insertion 只消费 Query；reference deletion 与 reference overhang 只消费 Reference；reference position 不重复消费；semi-global/global reference 全长通过对齐列或 terminal overhang 恰消费一次；候选物理身份与列中的 PDB/model/label/auth 字段一致。坐标状态保持独立，`unobserved` 位点保留序列映射但不得进入 Mol* selection。任何状态不通过静默修复来满足 invariant。

`exact` 的 IUPAC 字符逐字符相等仅确定 exact symbol hit；它不等同于确定碱基身份或唯一 positional mapping。比如 R/R 保持 `base_certainty=ambiguous`、`operation=ambiguous_pair`，候选整体不得因此升级为 `exact_unique`。Query insertion 内的 IUPAC 碱基同样不能被标成 definite。

### 6.2.1 closure：候选与 Viewer selection 分离

算法候选、候选唯一性、序列关系质量、可预览性和用户主动预览是独立状态。`exact_unique` 仅在候选身份唯一（物理残基主键为 `(pdb_id, model_id, label_asym_id, label_seq_id)`）时自动提供 selection；无坐标残基永不出现在 selection 中。`partial` 默认不产生 Mol* selection，但可返回仅包含 observed 物理残基的 `preview_residue_identities`，由用户使用“预览此算法候选”主动查看。该动作不改变 `source_sequence_status`、来源方向证据或完整度，且界面必须显示：“当前显示的是算法候选位置，尚未获得实验来源核验，不代表已确认的生物学映射。” `ambiguous`、`unresolved`、overflow 均不可自动或主动从不完整候选集生成 selection。用户预览不得命名为确认映射。

本阶段仅实现 query-to-polymer mapping。Guide–Target antiparallel duplex、mismatch/bulge 生物学分类、PAM 编号和错配三维投影均不属于 v1.2 本次结果；不得由 `pairing_mode` 或 alignment substitution 推导这些结论。

算法实现须满足 TEST_SPEC.md 全套验收；从输入、文件哈希、manifest 版本、打分参数和程序版本可重建结果；重复、缺口与反向互补下双向转换往返一致，未映射列明确例外。未经科学审查，不自动解决已有 unresolved 项。

## 7. 独立 Guide–Target Duplex 分析（Phase 6.2.3-B）

纯序列 duplex 使用独立端点 `POST /api/analysis/guide-target` 和 `duplex_schema_version="1.0"`。它要求完整 RNA guide spacer 与明确 5′→3′方向的 DNA Target Strand（TS），并要求 Target TS 原始 5′→3′序列上的 1-based inclusive interval。Guide 按原位置递增，Target TS 在 alignment 中按原位置递减遍历；Target 不先做 reverse-complement 后再应用互补规则。该功能不做 PAM scanner、PDB 投影、结构选择或活性预测。

Duplex Global DP 的三状态为 paired、guide-only gap、target-only gap；terminal gap 与 internal gap 同样按 `gap_open + (k−1)×gap_extend` 收费，禁止 opposite-side gap 直接切换。工程 profile `guide_target_global/1.0.0` 参数为 +2/−3/−5/−1，不表示生物学最优或概率。IUPAC 可能 WC 组合记为 `ambiguous_pair`、0 分；只有双方 singleton 且不互补才计 `definite_mismatch`。双侧 alignment column 只代表算法列对应，不表示物理碱基配对。全部同分最优路径均保留；超过 10,000 条时以 `candidate_limit_exceeded` 返回，不附部分路径。内部 gap 只有在两侧各有可追溯的双侧列 anchor 时才成为 putative bulge；terminal gap 只作末端未配对 run。PAM-relative 编号始终为 null。字段细节见随仓库提供的 Duplex Request、Response 和 Error JSON Schema。测试方法与历史验收状态见 [TESTING.md](TESTING.md)。

