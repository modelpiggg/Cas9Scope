# Cas9Scope Mol* 集成规范

版本：1.0（第四阶段映射接口兼容）  
状态：第五阶段工作台实现基线；不是最终产品 UI。

## 1. 目标和边界

本工作台直接展示本地第一阶段归档的 RCSB mmCIF，并调用第四阶段 `cas9scope_mapping` 接口完成序列位置映射。原始 CIF、metadata、manifests、映射规范和映射算法均只读。工作台不从浏览器向 RCSB 下载结构，不生成替代分子模型。

## 2. 目录和运行组件

- `backend/main.py`：FastAPI 只读结构/元数据接口与映射接口。
- `frontend/`：React、TypeScript、Vite 与 Mol* 5.13.1 开发工作台。
- `cas9scope_mapping/`：第四阶段 adapter 和映射引擎；API 启动后共享一个 `DataAdapter` 实例。
- `data/structures/`：原始 mmCIF 和阶段一 metadata，保持不变。
- `frontend/e2e/`：Microsoft Edge + Playwright 浏览器验收。

Python 依赖单独列在 `backend/requirements.txt`；未修改仓库原有根目录 `requirements.txt`。npm 精确版本在 `frontend/package.json` 和 `frontend/package-lock.json` 锁定。

## 3. HTTP 数据接口

所有结构端点只接受白名单 ID `7S4U`、`7S4V`、`7S4X`、`5F9R`。路径由服务端固定生成，不接收文件路径参数。

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/api/health` | 本地 API 状态 |
| GET | `/api/structures` | 四结构 metadata、链、登记序列、逐登记残基及坐标状态 |
| GET | `/api/structures/{pdb_id}/metadata` | 原始 metadata/provenance |
| GET | `/api/structures/{pdb_id}/cif` | 对应原始本地 `.cif`，格式为 mmCIF |
| GET | `/api/oligos` | 第三阶段核验的实验 oligo 及来源状态 |
| POST | `/api/mappings/sequence` | 调用 `map_sequence` 映射用户输入序列 |
| POST | `/api/mappings/oligo` | 调用 `map_experimental_oligo` 查询已核验实验 oligo 对应关系 |

前端仅收到 adapter 规范化后的对象；不读取 CSV/manifest 的原始字段名。实验 oligo 和 PDB 登记序列由不同来源模式呈现。5F9R 无原始实验 oligo 可用时，页面提供 PDB polymer 序列映射，不伪称实验 oligo。

## 4. 加载和生命周期

`MolstarViewer.tsx` 仅在结构 ID 变化时创建新的 `PluginUIContext`。加载顺序为：白名单 CIF API → 文本 mmCIF → `builders.data.rawData` → `parseTrajectory(..., 'mmcif')` → Mol* 默认结构 representation preset。加载阶段、异常和恢复按钮由组件呈现。取消标记和请求代次防止快速切换时旧请求覆盖新结构；React effect 清理时取消交互订阅并 `dispose()` 插件。Mol* 视口跟随容器尺寸变化。

生产构建按 Mol* 5.13.1 API 和类型检查。WebGL 不可用或解析失败时显示错误状态；不会退化成图片/简化模型。

## 5. 结构角色颜色

Mol* `chain-id` 颜色主题按 mmCIF `label_asym_id` 分链。调色板从 adapter 的链清单按链顺序生成：protein 使用中性蓝灰，gRNA 薰衣草紫，TS 雾霾蓝，NTS 柔和玫瑰色。7S4X C、D 保持两个 label chain，二者可因同为 TS 使用相同颜色，但仍有各自独立的链选择与编号。未知角色使用中性色。GTP 化学身份不通过颜色推断；保留 `component_id=GTP` 并在序列格和详情中标记。

序列对比中的 substitution 只在用户输入比对结果提供该列时用玫瑰色提示为“输入与参考序列比对差异”；它不宣称是经论文核验的实验错配位置。

## 6. 正向选择规则

点击核苷酸时，页面取 mapping result 对应的 `input_position`，沿结果位置记录找到 `reference_position` 与 chain 身份；7S4X 实验 oligo 映射依据 mapping segment 的 label chain 定位，因此 7–22 指向 C、23–42 指向 D。目标残基再由完整 adapter chain inventory 取得坐标状态。

Mol* 选择仅使用：当前 PDB、当前已载入 model、`label_asym_id`、`label_seq_id`。auth 字段只用于详情展示与审计。前端不得从 input index 推导 PDB 编号，也不把 auth 编号当 label 编号。

无坐标登记位置仍可在序列中点击并显示映射身份，但坐标选择对象为空，详情显示未观测状态。ambiguous/unresolved/no-sequence-match 均不随意选择首个候选。

## 7. 反向选择规则

订阅 `plugin.behaviors.interaction.click`。仅当 click loci 是结构元素时读取 Mol* location 上的 `label_asym_id`、`label_seq_id` 和模型信息，并用 adapter 链 inventory 查回角色、auth 编号及 component ID。反向查询按 `(pdb_id, model_id, label_asym_id, label_seq_id)` 找映射结果中的所有 input positions；auth 编号不参与查找。不存在唯一序列位置时只展示 PDB 残基身份，不猜测输入序列位置。

## 8. 位置和模型约束

- mmCIF 登记残基和模型由原文件解析，不创建虚拟残基。
- 四份当前结构均为单模型；API 返回登记的 model count，Mol* 选择对象为 model index 0 / model ID 1。
- `StructureElement.Loci.fromSchema` 的 schema 只接收 mmCIF label chain 与 label residue ID。
- `Loci.isEmpty` 为真时不调用选择/聚焦。
- 坐标缺失和序列匹配状态分开处理。
- 7S4X 逻辑 TS 的多个 mapping segments 可共享序列位置空间，但 CIF chain 不合并、不加共价键。

## 9. 验收与限制

后端接口测试验证白名单、文件哈希、字段保存、7S4X 分片和 5F9R GTP；Playwright 在真实 Microsoft Edge 上加载四份真实 CIF，检查 7S4X C/D 正向选择、viewport 点击反向事件、5F9R 无坐标状态，并留存工作台截图。分辨率/实验条件由 RCSB metadata 原文展示；不引入其他未经核验描述。

当前模型交互使用 Mol* 默认相机/representation 控件和页面自有序列/详情 UI。尚未实现 mismatch 的实验注释叠加、表面/配体开关、任意模型多模型选择器或最终产品级链过滤器。
