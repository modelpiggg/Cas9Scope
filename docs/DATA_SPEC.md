# Cas9Scope 数据规范（DATA_SPEC）

版本：1.0-draft-freeze（2026-12-01）  
状态：本阶段规范基线；已知阶段数据差异列于 `DATA_CONSISTENCY_AUDIT.md`，不得为符合规范而改写来源数据。

## 1. 数据层与来源边界

| 数据层 | 规范名称 | 权威来源 | 含义 |
|---|---|---|---|
| 原始结构 | `source_mmcif` | RCSB 官方 mmCIF 原件 | 不可变来源文件；保留下载 URL、时间、字节数、SHA-256 |
| 实验寡核苷酸 | `experimental_oligo` | 论文表格、补充材料、供应商原始记录 | 实验合成/订购序列；不得由 PDB 序列反推填充 |
| PDB 聚合物序列 | `polymer_sequence` | `_entity_poly`、`_entity_poly_seq`、`_pdbx_poly_seq_scheme` | 登记序列；包括未建模位置和不确定碱基 |
| 实际建模残基 | `coordinate_residue` | `_atom_site` | 有原子坐标的残基；须与登记聚合物位置关联并保留原始 component |
| 用户输入序列 | `input_sequence` | 用户会话/请求 | 独立于前三类，含用户输入原文、分子类型、方向及标准化记录 |

任何序列都必须携带 `sequence_kind`、`source_reference`、`verification_status`。字段 `sequence` 不得在没有来源类型时单独使用。引用标准序列并不代表该序列是实验 oligo。

## 2. 通用元数据、来源与版本

每个持久化对象建议包含：`schema_version`、`record_id`、`created_at`（ISO-8601 UTC）、`generator`（工具名、版本、代码提交或脚本 SHA-256）、`source_references[]`、`verification_status`、`notes[]`。状态取值：`verified`、`partially_verified`、`unresolved`、`not_assessed`、`disputed`。

来源引用至少含 `source_id`、`title`、`url`、`source_type`、`accessed_at`、`location`（页、表、图、CIF category/tag 或条目字段）。数据转换另记录 `transformation`、`input_hashes[]` 和 `output_hash`。原始来源、解析派生数据、人工核验数据、算法推断数据必须分别标注，不得互相覆盖。

## 3. Structure 对象

```json
{
  "schema_version": "1.0",
  "pdb_id": "7S4U",
  "title": "原始条目标题",
  "experimental_method": ["ELECTRON MICROSCOPY"],
  "resolution_angstrom": 3.56,
  "source_url": "https://www.rcsb.org/structure/7S4U",
  "file": {"format":"mmCIF","url":"https://files.rcsb.org/download/7S4U.cif","path":"data/structures/7S4U.cif","size_bytes":1338428,"sha256":"...","retrieved_at":"..."},
  "model_count": 1,
  "chains": [],
  "source_references": [],
  "verification_status": "verified"
}
```

`resolution_angstrom` 对未报告或多值条目允许 `null` 或原始 values 数组；不得把缺值写成 0。结构模型数依据原始文件 model ID。文件哈希针对具体字节内容；压缩原件与解压 CIF 分开记录哈希。

## 4. Chain 对象

每条链用 `label_asym_id` 作为结构内部主键的一部分，并同时保留 `auth_asym_id` 与 `entity_id`。三者不可互换。建议字段：

`pdb_id`、`label_asym_id`、`auth_asym_id`、`entity_id`、`polymer_type`（`protein`/`RNA`/`DNA`/`other_polymer`）、`biological_role`（`protein`/`gRNA`/`TS`/`NTS`/`unknown`）、`logical_strand_id`、`segment_id`、`sequence_raw`、`sequence_5_to_3`、`sequence_length`、`coordinate_residue_count`、`coordinate_coverage`、`role_evidence[]`、`confidence`。

同一 entity 可对应多个 asym chain；链实例仍须分别存储。`logical_strand_id` 表达经证据支持的逻辑序列关系，不取代结构链身份。置信度为 `high`/`medium`/`low`，必须由可追溯证据支持；未知角色必须用 `unknown`。

## 5. Residue 对象与编号

每个登记聚合物位置一条记录，至少字段：

`pdb_id`、`label_asym_id`、`auth_asym_id`、`entity_id`、`label_seq_id`、`auth_seq_id`、`insertion_code`、`mon_id`、`auth_mon_id`、`canonical_base` 或 `amino_acid`、`component_id`、`atom_count_by_model`、`model_id[]`、`coordinate_status`、`component_kind`。

主外键使用 `(pdb_id, model_id, label_asym_id, label_seq_id)`；原子选择使用此键结合 atom name/altloc。`auth_seq_id` 可为非整数、缺失或重复，必须以原始文本保存，不能用于替代 `label_seq_id`。同时保留 mmCIF insertion code、auth component、原始 component ID。`atom_count` 应定义为该残基在指定模型的 `_atom_site` 记录数；多模型汇总必须逐模型列示。

## 6. 序列、字母表与标准化

- 储存方向统一为 5′→3′，并记录 `sequence_direction`。原始方向不可被标准化步骤覆盖。
- RNA 标准字母为 A/C/G/U；DNA 标准字母为 A/C/G/T。跨类型比较可建立临时比较串（如 RNA U→DNA T），必须同时保留原串和转换记录。
- `N` 表示未知碱基，不是可与任意碱基视为 exact 的通配匹配。它不能替换为推断出的碱基。
- 支持 IUPAC DNA/RNA 模糊码 `R,Y,S,W,K,M,B,D,H,V,N`；仅按对应集合参与兼容性比较，原字符保留。U/T 仅在显式 DNA/RNA 配对比较层允许配对转换，不应改写源序列。
- 非字母字符仅在经 schema 明确识别时可作为分隔/格式移除；其他不支持字符必须产生验证错误并保留 raw sequence，不得静默删除。
- 特殊组分（例如 GTP）保留 `component_id=GTP`、`mon_id`、chem_comp 名称/类别和规范字母视图。规范字母 `G` 不取代化学身份。
- sequence length 是标准化后聚合物位置数；不因缺坐标剪除位置。raw sequence length 可另存。

## 7. 坐标状态与映射状态分离

`coordinate_status` 只表示坐标覆盖：`observed`（该 model 有实际原子坐标）、`unobserved`（登记位置无坐标）、`not_assessed`。化学身份独立存入 `component_kind`：核苷酸取 `standard_nucleotide` 或 `special_component`，并保留真实 `component_id`。例如 GTP 可以同时是 `component_kind=special_component` 与 `coordinate_status=observed`，不能用化学身份替代坐标状态。  
映射状态独立字段 `mapping_status`：`exact_unique`、`partial`、`ambiguous`、`unresolved`、`no_sequence_match`、`not_assessed`。

对于需要交换的映射数据，`coordinate_status`、`component_kind` 和 `mapping_status` 是独立字段；不能用一个枚举互相覆盖。匹配但无坐标是有效序列对应、不可 3D 定位，需保留其 sequence mapping 状态并输出 `coordinate_status=unobserved`（前提映射唯一）。

## 8. ExperimentalOligo 对象

字段：`oligo_id`、`condition`、`strand_role`、`raw_sequence`、`normalized_sequence`、`sequence_length`、`sequence_direction`、`source_reference`、`source_location`、`verification_status`、`normalization_steps[]`、`notes[]`。`strand_role` 可为 TS/NTS/gRNA/unknown。文献未披露完整序列时，`normalized_sequence` 可为空并保存片段/描述，`completeness=partial`。不得根据 PDB 补齐原始 oligo。

## 9. 多结构片段与 7S4X

一个逻辑 strand 可由多个独立结构链片段组成。7S4X 使用 `logical_strand_id="TS"`，label C 为 `segment_id="1"`，label D/auth c 为 `segment_id="2"`；各自保留独立 `(pdb_id,label_asym_id,entity_id)` 和残基编号。实验序列支持的逻辑顺序可用 `logical_order`/`source_interval` 记录，并附证据。禁止合并 CIF asym chain 或伪造连续共价键。N 模糊段仍保存为独立区间，不能为其填确定碱基。

## 10. 数据文件组织建议

```text
data/
  structures/<PDB_ID>.cif[.gz]       # 原始来源，不可变
  structures/<PDB_ID>.metadata.json  # 条目/下载 provenance
  structures/<PDB_ID>.chains.json    # 解析派生链清单
  manifests/                         # 人工核验或冻结的来源/角色清单
  reports/                           # 可重生成派生审计结果
```

生成报告须记录脚本、输入文件哈希、版本与生成时间。人工修正必须追加审计记录，不得覆盖原始 CIF 或源论文序列。

## 11. 当前数据的规范边界

阶段一 CIF 与残基 inventory 保留原始编号和坐标状态；阶段二 role manifest 将证据与角色分开；实验 oligo manifest 标明来源及部分/unresolved 状态。阶段二映射报告旧版本缺少 mapping orientation/method/block 字段，第三阶段脚本已补充。现存原始报告中的已知方法/表格序列长度差异、PDB guide 差异、5F9R GTP 与多链片段解释均保留为核验状态，不因本规范而自动“修复”。详见 `DATA_CONSISTENCY_AUDIT.md`。
