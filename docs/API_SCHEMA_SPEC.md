# Cas9Scope API 数据契约规范

版本：1.2（Phase 6.2.1；1.1 兼容保留）  
状态：v1.1 继续提供历史行为；v1.2 为 opt-in 版本，新增 exact/global/semi_global mapping contract。其余既有结构查询接口仍沿用当前响应模型。

## 1. 契约文件

- 请求：[`schemas/analysis-request-v1.1.schema.json`](../schemas/analysis-request-v1.1.schema.json)
- 响应：[`schemas/analysis-response-v1.1.schema.json`](../schemas/analysis-response-v1.1.schema.json)
- 错误：[`schemas/api-error-v1.1.schema.json`](../schemas/api-error-v1.1.schema.json)
- v1.2 请求：[`schemas/analysis-request-v1.2.schema.json`](../schemas/analysis-request-v1.2.schema.json)
- v1.2 响应：[`schemas/analysis-response-v1.2.schema.json`](../schemas/analysis-response-v1.2.schema.json)
- v1.2 错误：[`schemas/api-error-v1.2.schema.json`](../schemas/api-error-v1.2.schema.json)
- Pydantic 实现：`backend/schemas.py`

当前映射端点为 `POST /api/mappings/sequence`。请求额外字段禁止 (`extra=forbid`)；旧字段 `sequence`、`direction`、`method`、`allow_reverse_complement` 仅作为明确的兼容别名接受，内部字段始终统一为 v1.1 命名。新客户端应发送规范字段。响应保留既有 `candidates`/`segments` 以兼容工作台，同时提供 v1.1 扁平 envelope；不得将扁平字段误认为新的生物学推断。

请求体分派规则：缺少 `schema_version` 或显式为 `1.1` 时，由分派层消费版本字段后使用原 `AnalysisRequest`，确保旧 `extra=forbid` 行为和旧响应 envelope 保持。显式 `1.2` 才使用独立 v1.2 Pydantic 模型；未知版本、未知方法和不支持的参数组合返回明确 `unsupported_parameter`，不会静默回退。Guide–Target duplex API 不在本版本实现。

## 2. Request Schema

| 字段 | 必需 | 语义与校验 |
|---|---:|---|
| `request_id` | 否 | 客户端请求标识；缺省由服务端生成。 |
| `sequence_source` | 否 | `custom`、`experimental_oligo`、`pdb_polymer`；缺省 `custom`。来源类型决定服务端校验规则。 |
| `sequence_raw` | 是 | 1–5000 字符；保留请求中的原始字串。DNA/RNA 字母校验在序列预处理阶段完成。 |
| `molecule_type` | 是 | `DNA` / `RNA`。不自动互换 T/U。 |
| `sequence_orientation` | 否 | `5_to_3`、`3_to_5`、`unknown`；缺省 `5_to_3`。输入方向与标准化方向分别回传。 |
| `role` | 否 | `gRNA`、`TS`、`NTS`、`unknown` 或 null。null 表示不按角色筛选，不代表生物学角色已知。 |
| `pdb_id` | 是 | 固定白名单 7S4U、7S4V、7S4X、5F9R。 |
| `label_asym_id` | 否 | 物理链过滤字段；按 label 链精确匹配，大小写敏感。不存在时为 `chain_not_found`。 |
| `alignment_method` | 否 | `auto`、`exact`、`global`、`local`；缺省 `auto`。未实现的半全局策略不在枚举中。 |
| `reverse_complement` | 否 | 是否枚举反向互补候选；缺省 true。不是生物学角色判定。 |
| `pairing_mode` | 否 | `same_type`（缺省）或显式 `rna_dna_pairing`。后者只控制现有算法定义的跨类型比较，不改源序列。 |
| `experimental_condition` | 否 | 当前接受 null；非 null 会返回 `unsupported_parameter`，直到条件筛选有经过验证的语义。不能静默忽略。 |
| `source_reference` | 否 | custom 可 null；实验 oligo 必须含 `oligo_id`；PDB polymer 必须能提供目标 `label_asym_id`。服务端对数据库/manifest 来源重新核对，不信任客户端自报的验证状态。 |

### 来源约束

- `custom`：返回 `source_reference.verification_status=user_asserted_unverified`（若有引用），仅将其视为用户声明。
- `experimental_oligo`：`source_reference.oligo_id` 必须在 manifest 中；提交规范化序列必须与该条目登记序列一致，分子类型和角色必须一致。manifest 未声明完整度的 oligo 仍保持 `unknown`，只输出已有核验区间并标记 `partial`，不称为全长 exact。partial guide/scaffold 不会由 PDB 补齐。
- `pdb_polymer`：必须指定存在、方向已核验的结构链，输入标准化序列必须与该链登记序列相同；响应来源明确为 PDB deposited polymer，不是实验 oligo。

## 3. Response Schema

主要字段：

- `schema_version`、`request_id`、`sequence_raw`、`normalized_sequence`、`molecule_type`。
- `input_orientation`、`normalized_orientation`、`normalization_steps`：方向变换和空白/大小写处理可审计；不包括碱基纠错。
- `sequence_source`、`source_reference`、`provenance`：区别 custom、实验 oligo 与 PDB 登记序列，并携带 adapter/算法/文件哈希来源。
- `alignment_parameters`、`alignment_candidates`、`alignment_columns`：每个候选、算法列、操作类型、符号、位置和评分参数。配对模式分数不是概率。
- `position_mappings`：输入位置、alignment column、reference position、`label_seq_id`、`auth_seq_id`、mapping/coordinate 状态、方向、方法、block 和来源；gap 不对应结构残基。
- `physical_residue_identity`：每个实际参考残基的复合身份 `(pdb_id, model_id, label_asym_id, label_seq_id)`，并保留 `auth_asym_id`、`auth_seq_id`。不得只用编号作键。
- `molstar_selections`、`highlight_ranges`：仅有实际坐标的物理残基产生 selection；无坐标位置仍在位置映射中保留。
- `coordinate_status`：顶层计数是所有候选位置行的状态汇总；解释具体残基时以 `position_mappings[].coordinate_status` 为准。候选重复时顶层计数可能重复计行，不可当作 unique residue count。
- `warnings`、`unresolved`、`confidence_factors`：完整度/证据限制单独表达；可信度 factors 含 `not_a_probability=true`，禁止解释为概率。

`mapping_status` 与 `coordinate_status` 是独立轴。`ambiguous` 和 `no_sequence_match` 是映射计算结果状态，通常仍为 HTTP 200，以保留所有候选/检查范围；它们不会被压成 API 传输错误。化学身份由原 `component_id` 与独立 `component_kind` 保留（例如 GTP），不得将特殊组分身份编码进坐标状态。

对于实验 oligo 的来源区间核验，alignment engine 不会重新生成比对列：`alignment_candidates` / `alignment_columns` 留空或按实际算法输出，原有 `segments` 保留独立物理链块和来源映射。7S4X C、D 两段不会合并。

## 4. Error Schema

所有 JSON 错误包含 `schema_version=1.1`、`request_id`（若请求已解析）、机器字段 `error_code`、中文 `message_zh` 和 `details`。请求校验错误不回显用户原始序列。

| error_code | HTTP | 用途 |
|---|---:|---|
| `invalid_input` | 422 / 404（缺 oligo ID） | 非法 IUPAC、来源序列不一致、manifest ID 不存在等。 |
| `unsupported_parameter` | 422 | 当前不支持的参数语义，例如非空实验条件过滤。 |
| `structure_not_found` | 404 | 结构不在白名单或资源不存在。 |
| `chain_not_found` | 404 | 指定 label 链不在对应结构。 |
| `candidate_limit_exceeded` | 422 | 超过 10,000 最优候选枚举上限；不会当作 no match，也不截断后宣称唯一。 |
| `data_integrity_error` | 500 | CIF 哈希、登记长度或 source/normalized 不一致；停止分析。 |
| `internal_error` | 500 | 未预期服务器错误，仅返回异常类别，不返回原始序列。 |
| `no_sequence_match`、`ambiguous` | 映射结果状态 | 当前映射端点在成功计算响应中表示这些状态，而非传输失败；Error Schema 保留代码供未来显式要求唯一结果的 API 使用。 |

## 5. 状态和物理残基语义

逐位 mapping 状态来自既有 MAPPING_SPEC。新的 v1.1/v1.2 映射结果均将 `coordinate_status` 限于 `observed`、`unobserved`、`not_assessed`，化学组分另由 `component_kind` (`standard_nucleotide`/`special_component`) 和 `component_id` 表达（例如 GTP 可同时为 `special_component` 与 `observed`）。selection 必须有 PDB/model/label chain/label residue 和坐标可用性。`auth_*` 仅用于展示/追溯，不替代 `label_*`。

## 6. 当前未纳入的契约能力

- 实验条件筛选参数有字段，但在其语义被核实前明确拒绝非空值。
- 多模型选择目前返回实际 model_id 列表；reverse mapping 引擎的多模型筛选仍待单独验证。
- 现有 API 没有持久化分析任务、结果历史或导出文件接口。
- v1.1 `auto` 永久保持 exact-then-local。v1.2 `auto`/`local` 不支持，semi-global 显式使用 `semi_global_v1`；v1.2 不会改动 v1.1 的打分和候选语义。
- 其他 GET 结构/oligo 接口开始暴露 raw/normalized/orientation/component fields，但尚未全部改成强类型 response models。

上述未实现项必须在后续版本推进，不能以字段存在或 TypeScript 类型声明宣称已具备相应科学能力。

## 7. v1.2 Request Schema 与校验

v1.2 canonical request 必须显式给出 `schema_version="1.2"`、`sequence_raw`、`molecule_type`、`sequence_orientation`、`pdb_id`；可选字段包括 `sequence_source`、`role`、`label_asym_id`、`pdb_ids`、`alignment_method`、`reverse_complement`、`pairing_mode`、`alignment_config_version`、`source_reference`、`experimental_condition`。`pdb_ids` 适用于用户/实验序列跨结构搜索，最多四个唯一白名单 ID，必须包括主 `pdb_id`；PDB deposited polymer 来源限定单一结构。

`alignment_method` 仅支持 `exact`、`global`、`semi_global`。缺省为 `semi_global`，profile 缺省 `semi_global_v1`。`semi_global` 与 `semi_global_v1` 必须成对出现；`legacy_v1_1` 可在 exact/global 对照中显式使用，不能让 v1.1 请求采用新版端部策略。`sequence_orientation=unknown` 要求 `reverse_complement=true`，两个方向分别枚举；关闭时拒绝，不把只搜索 forward 伪装成未知方向处理。

分子类型字母表由服务端校验。`same_type` 不混同 DNA/RNA；显式 `rna_dna_pairing` 只在跨 DNA/RNA comparison view 中作 U/T 临时等价，不改源字符串。来源证据、来源序列核验状态、方向声明和方向来源证据分开返回。用户声明不会提升原始来源的核验级别。

## 9. 独立 Guide–Target Duplex API v1.0

纯序列 duplex 使用独立路由 `POST /api/analysis/guide-target`；请求版本字段为 `duplex_schema_version="1.0"`。它不经过 `/api/mappings/sequence` 版本分派，不改变 Mapping v1.1/v1.2 的模型、评分、状态或错误 envelope。规范文件：

- [`guide-target-request-v1.0.schema.json`](../schemas/guide-target-request-v1.0.schema.json)
- [`guide-target-response-v1.0.schema.json`](../schemas/guide-target-response-v1.0.schema.json)
- [`guide-target-error-v1.0.schema.json`](../schemas/guide-target-error-v1.0.schema.json)

请求显式携带完整 RNA spacer、方向、来源及完整度，及 DNA TS、方向、角色、来源及完整度；第一版只接受 `user_supplied` 且方向为 `5_to_3`。Guide completeness 非 complete 时拒绝。Target interval 坐标必须为完整 TS 原始 5′→3′序列上的 `target_ts_5_to_3_1_based_inclusive`，内部片段按 `[start−1:end]` 语义定位、按 Target 原位置递减遍历。输入非法字符会在错误 `details.invalid_characters` 中给出原始文本偏移和去空白后序列位置；不会静默替换字符。

响应逐列给出两个原始碱基、其 1-based 原始位置、alignment operation、pair relation、certainty，并在候选级提供两侧 position↔alignment-column 索引、连续 definite mismatch runs、algorithmic gap runs 和 putative bulge candidates。`two_sided_alignment_coverage_status` 与 `alignment_consumption_status` 分开。PAM 状态固定为 unknown，近端/远端位置为 null；结构证据不属于该接口。

profile `guide_target_global/1.0.0` 使用 match +2、definite mismatch −3、gap open −5、gap extend −1，affine cost 为 `open+(k−1)×extend`。IUPAC 的潜在 canonical 配对得 0 分并标记 ambiguous；无潜在 canonical 配对得 −3 但不计确定 mismatch。以上仅为工程评分。所有同分最优 traceback 返回；超过 10,000 候选时返回专属 `candidate_limit_exceeded` 错误，不提供部分候选列表。该 endpoint 不扫描 PAM、不找长序列候选、不进行 PDB/Mol* 投影，也不推断实验活性。

Duplex response 的 `analysis_id` 是完整分析身份：由算法版本、profile ID/version、评分参数、terminal policy 和不含 request_id 的规范化请求内容共同生成。`optimal_traceback_signature` 仍只表示一条有序 alignment path，不包含算法/profile 配置；`candidate_id` 则在完整 analysis_id 下命名该 path。相同输入与配置（即使 request_id 不同）产生稳定的 analysis_id/candidate_id。

Duplex interval 的 `start`/`end` 在 Pydantic 请求入口采用严格整数语义：仅 JSON integer 通过；boolean、数字字符串、浮点数和 null 均作为 `invalid_input` 拒绝，不执行类型 coercion。候选预算按本接口单请求、单 interval、单 scoring profile 的不同最优 traceback signature 计数；DP predecessor 构造使路径状态序列与 operation/position signature 一一对应。第 10,001 条会触发 overflow，overflow 前置计数后不构造或返回部分 alignment/bulge 数据。

## 8. v1.2 Response 与候选身份

v1.2 response 额外包含：`oriented_sequence_5_to_3`、`analysis_evidence_source`、`source_sequence_status`、`orientation_status`、完整 `alignment_candidates`、逐列 `alignment_columns`、`position_mappings`、`candidate_ambiguity`、`molstar_selections`、`highlight_ranges`、`warnings`、`unresolved` 和非概率 `confidence_factors`。候选同时记录 query raw/normalized/oriented/comparison base、操作类别、分数、traceback signature、模型、PDB 与物理链身份、label/auth 残基号、坐标状态、component ID/kind 和来源。

Phase 6.2.2 的 `alignment_columns` 和 `position_mappings` 进一步分别暴露 `query_id`、`query_position_original`、`query_position_oriented`、`alignment_id` 和 `mapping_block_id`。兼容字段 `input_position` 始终等于 `query_position_original`。逐位记录保存原始/规范化/候选方向/比较视图碱基；reference identity 包括 PDB、model、label/auth chain、label/auth residue、insertion code、component ID/kind 与 coordinate status。`query_insertion` 的 reference 字段为空；`reference_deletion` 和 reference overhang 的 Query 字段为空。`mapping_block_id` 只标识同一 alignment candidate 内连续 paired run，gap 和 terminal overhang 不会被伪装为有坐标的匹配位置。v1.1 请求、响应结构和 `auto` 语义不变；这些字段只属于显式 v1.2。

候选单位是不同的完整 mapping hypothesis，身份为 `(pdb_id, model_id, label_asym_id, mapping_orientation, reference_region_start, reference_region_end, optimal_traceback_signature)`。候选上限跨单请求所有 pdb_ids、models、物理链、方向、region 和 traceback，总计 10,000。发现第 10,001 个时响应 `candidate_limit_exceeded`，details 固定包含 `overflow=true`、`candidate_limit`、`candidate_count_lower_bound`、`candidate_count_exact`、`count_unit`、`counting_scope`、`search_complete`、`returned_candidates_complete`、`mapping_status=not_assessed`。超限响应不包含可被误认为完整的候选集或 Mol* selection。

多候选时顶层状态为 `ambiguous`，所有候选身份保留，但 Mol* selection 列表为空。v1.1 与 v1.2 response 都显式声明 `viewer_selection_policy`；v1.1 每个候选也显式声明策略及 `preview_residue_identities`。候选唯一性、mapping status、coordinate status、source status 和用户预览操作相互独立：`exact_unique` 只有唯一物理残基主键且 observed 才允许默认 selection；`partial` 默认 selection 为空，可包含经坐标核实的 `preview_residue_identities` 供用户主动预览，预览不会改变来源核验状态或方向证据；`ambiguous`、`unresolved`、overflow 均不提供可执行 selection。v1.2 `mapping_status`、方向、base certainty、role evidence、source status、coordinate status 与 component kind 保持独立。v1.2 不返回 guide-target pairing/mismatch/PAM 结论。
