# Cas9Scope 数据与映射测试规范（TEST_SPEC）

版本：1.0（2026-12-01）  
用途：后续数据解析、序列映射、Mol* selection 的验收计划。本文规定预期行为；不是宣称尚未实现的映射引擎已通过测试。

每个 case 应保存 fixture/input hash、实现版本、预期结果和实际结果。科学角色/序列测试须来源可追溯；不能以 JSON 文件存在作为通过标准。

| ID | 测试类别 | 输入 / fixture | 预期输出 | 失败条件 |
|---|---|---|---|---|
| T01 | 数据完整性 | 四个原始 CIF、metadata、chains JSON、residue inventory | ID、哈希、序列长度、scheme 长度、链数相符；来源原件只读 | CIF hash 变化未审计；登记残基丢失；字段无来源 |
| T02 | 序列方向 | 5F9R 已核验 RNA 与 TS 序列；分别正向/反向互补候选 | RNA 5′→3′保存；RNA-DNA 反向互补候选方向明确 | 直接同向字符串比较代替方向判断；误改 U/T |
| T03 | 链角色 | phase 2 role manifest + RCSB/论文 evidence | 角色逐链有证据；未确认链为 unknown/unresolved | 由长度/链 ID 推断 TS/NTS；无证据 high |
| T04 | 精确唯一映射 | 7S4U chain C 对 12–14MM TS oligo | PDB C1–36 ↔ oligo3–38，forward_5_to_3，单连续 block | 范围无依据改变、编号混用、漏掉源重复位置 |
| T05 | 重复与同分比对 | 合成片段 AAAAA 对参考 AAAAAA；含重叠命中；多链同序列 fixture | 枚举全部 overlapping starts 0/1；多个候选 ambiguous | 只返回第一次命中或 aligner 第一条 traceback |
| T06 | 方向/连续性 | 输入及其 reverse-complement 均出现的 fixture；带一个 gap 的 fixture | 每方向单独记录；gap columns 保留；block 边界和方向明确 | 反向结果伪报 forward；gap 后位置偏移；块被伪合并 |
| T07 | 缺失坐标 | 7S4U C/D、7S4V D、5F9R B/C/D 的全部登记位点 | sequence mapping 与 coordinate_status 独立；未观察位点不返回 viewer selection | 删除无坐标聚合物位置；把 no_coordinate 记成 no_sequence_match 或 exact 3D selection |
| T08 | 特殊/模糊碱基 | 7S4V D N 区、7S4X E 的 N12–20、IUPAC fixture | N 保留且兼容但不确定；不填推断碱基；原始组分保留 | N 当任意确定 exact；静默换 A/C/G/T |
| T09 | 7S4X 多片段 | C、D/auth c 及已核验 18–20MM TS 来源区间 | logical TS 有 segment1/2；独立 label/auth chain selections；来源区间相邻可表达 | CIF chain 合并、segment identity 丢失、以距离直接建共价键 |
| T10 | 5F9R GTP | CIF `_entity_poly`、scheme、chem_comp、atom_site | label B pos1/auth A seq1 mon_id GTP、坐标原子保留；117/118 无坐标 | 仅按标准字母转成普通 G、HETATM 分类导致漏残基 |
| T11 | label/auth 编号 | 5F9R label A/B 与 auth B/A；7S4X label D/auth c | 两套编号同时准确返回；主键只用 label+model | auth_seq_id 覆写 label_seq_id；大小写链名折叠 |
| T12 | Mol* selection | observed/unobserved/special component residue response | 包含 pdb/model/label chain/label seq；仅 observed 返回 atom/residue selection | 前端需猜 auth 编号、无坐标仍输出选择 |
| T13 | 双向往返 | 无 gap、含 gap、重复区、多片段 mapping fixture | position→column→reference→PDB→反向恢复原 input position；未映射列说明例外 | 往返静默偏一位，或丢失一对多 alternatives |
| T14 | JSON/CSV schema | 全 manifest、summary、per-structure JSON、逐残基 CSV | JSON parse；必需键/类型合法；未知有状态值 | JSON 不可读、null 被 0 代替、CSV 位置缺编号 |
| T15 | 回归 | 每阶段已核验序列和区间锁定 fixture | 7S4U C/D、7S4X C/D source interval 不变；旧数据可追溯 | 无科学证据导致 exact 区间变化、原始文件改变 |
| T16 | 来源状态 | 18 nt guide prefix、5F9R 未取回 oligo | partial/unresolved 保留，不能生成假完整序列 | 从 PDB 反推并标注原始合成序列 |

## 当前阶段实际执行范围

第三阶段只修复 reconciliation 数据生成中的 protein coordinate 源范围和精确重叠匹配枚举，并更新其测试；此次执行项目现有 chain-role 和 oligo reconciliation tests。T01–T16 是未来引擎与 schema 的验收计划；未实现的映射算法 case 不可报告为已通过。具体测试结果见 `DATA_CONSISTENCY_AUDIT.md` 和最终汇报。

## Phase 6.2.2 逐位映射回归

Phase 6.2.2 另以 `tests/test_alignment_v12.py` 的定向 case 验证下列行为；每项比较实际位置值及操作关系，不以字段存在作为唯一断言：

| Case | 输入 / fixture | 预期 | 失败条件 |
|---|---|---|---|
| P622-01 Forward | AACG → AACG，direction=5_to_3 | 原始/方向位置 1..4 一一对应，reference 1..4 | 任意偏移或重复消费 |
| P622-02 Reverse complement | CGTT → AACG，Reverse Complement | oriented 1..4 对应原始 4..1；反向公式可还原 | 输入序列被覆盖或方向列丢失 |
| P622-03 用户方向 3_to_5 | GCAA → AACG | Forward 视图位置映回原始 4..1 | 将规范方向位置误作原始位置 |
| P622-04 组合方向 | GCAA → CGTT，3_to_5 + Reverse Complement | oriented 1..4 映回原始 1..4，两个变换分别记录 | 两个反向操作被抵消/重复应用 |
| P622-05 Query insertion | Global query ATCG / reference ACG | 插入列消费 query 一次且 reference 为空；其余 reference 编号不偏移 | 给插入列伪造 PDB 残基 |
| P622-06 Reference deletion | Global query ACG / reference ATCG | deletion 列只消费 reference，保留该参考编号 | 生成虚假 query 位置 |
| P622-07 terminal overhang | Semi-global query ACG / reference TACGAA | 左右 reference overhang 分列并保留 reference 编号；Query 全长参与 | overhang 被归为 Query insertion 或遗漏 |
| P622-08 block split | 含 query gap 的配对路径 | gap 前后为不同 mapping block；gap 本身无残基身份 | block 跨 gap 错误合并 |
| P622-09 IUPAC | Exact R/R 与对齐 R/A、N/A | symbol exact 不升级 base certainty；ambiguous 始终非 definite | 把相同模糊符号当确定碱基 |
| P622-10 physical identity | 7S4X label C/auth C 与 label D/auth c | 每个 candidate/block 和 residue identity 保留独立 label chain | 只按局部编号或 auth 编号合并 |
| P622-11 missing coordinate/component | 7S4U 未观察位点、5F9R GTP | 未观察位置保留但无 selection；GTP 保留 component_id 与 special_component，并独立记录 observed | 坐标缺失删除序列位点或把 GTP 标成普通 G |
| P622-12 invariants | 人工构造缺位置/重复位置/身份不一致列 | 抛 `DataIntegrityError`，无静默修复 | 返回看似完整的逐位结果 |
| P622-13 API schema | 四个结构真实 v1.2 response | `AnalysisResponseV12` 和 JSON Schema 可解析并保留逐位身份字段 | Pydantic/API 字段丢失或 v1.1 envelope 改变 |

## Phase 6.2.3-B 纯序列 Duplex 自动化测试

新增实现测试见 `tests/test_duplex.py`、`tests/test_duplex_api.py`，浏览器工作流见 `frontend/e2e/molstar-workbench.spec.ts` 中的 Duplex case。该 suite 使用明确标记的 synthetic inputs，不把它们写入真实实验数据。覆盖范围包括 4 种 singleton RNA/DNA Watson–Crick 关系、IUPAC ambiguity 分类、DNA/RNA 字母表、非法字符位置、空输入、partial/unknown 方向拒绝、Target interval 边界与原始坐标往返、反平行递减遍历、双侧 coverage 与 relation 分离、mismatch/gap/bulge、terminal gap、候选 overflow、PAM null、版本和未知字段错误、Pydantic/JSON Schema 一致性，以及独立短序列 exhaustive oracle 对全部最优路径 signature 的比对。PAM scanner、PDB projection、Mol* duplex selection 和活性推断仍属未实现/不在本批次。

以上以独立期望位置和真实 CIF inventory 验证；不新增 Guide–Target duplex、mismatch、bulge 或 PAM 算法测试，也不代表这些功能已实现。
