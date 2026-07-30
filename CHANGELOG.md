# Changelog

仅记录关键版本演进节点；完整规范见 [SKILL.md](./SKILL.md)。

---

## v4.0（2026-07-22）折线 / prototype 全面移除 + 项目精简

### 核心变更：移除全部折线路由

**任何 connector 一律两点直线**，不再有折线几何、prototype 复用、Z 形外延、XML 后处理重写。

### 修复：visio_com 英文字体丢失

**根因**：`CellsU("Char.Font").FormulaU = "Times New Roman"`（裸字符串）会被 Visio
解释为 **CellName 引用**，抛 `#NAME?` 错误被 `except` 吞掉，Char.Font 始终保持
`THEMEVAL()`（theme index 5.0）。改用带双引号字符串字面量 `'"Times New Roman"'`
能写入 F 字段，但 Visio 求值器记 `E='#VALUE!'`，导致 page1.xml 的 Font cell V
字段回退默认 SimSun、document.xml FaceNames 段丢 Times New Roman。

**修复**：
- `visio_com._set_latin_font` / `_set_asian_font` —— 改用 `FormulaU = '"font_name"'`
  （带双引号字符串字面量），让 Visio 写入 F 字段。
- `visio_com._post_process_fonts` —— 新增 post-process 函数（`save()` 中调用）：
  1) 重写 `page1.xml` 中所有 Shape Character Section 的 Font / ComplexScriptFont /
     AsianFont cell 为 `V='Times New Roman' / 'SimSun'` 字面量形式（去掉 F / E 字段）；
  2) 补齐 `document.xml` FaceNames 段缺失的字体声明。
- `visio_com.save()` —— 改为先 SaveAs 到临时路径 → `doc.Close()` 释放句柄 →
  post-process → `shutil.move` 到最终路径。

### 删除

| 项 | 路径 | 删除原因 |
|----|------|---------|
| `LoopbackPrototypeLibrary` | `templates/loopback_prototype.py` | Z 形 prototype 资产已不需要 |
| `LoopbackXmlRewriter` | `templates/loopback_xml_rewriter.py` | Z 形 Geometry 注入已不需要 |
| 4 个 prototype VSDX + 模具目录 | `templates/loopback_protos/` | 同上 |
| `_connect_loopback_via_prototype` | `templates/visio_com.py` | 折线特殊路径 |
| `_is_same_column` | `templates/visio_com.py` | 折线方向判定 |
| `_loopback_lib` / `_loopback_specs` | `templates/visio_com.py` | prototype 资源池 |
| `ConnectionPoint.offset()` | `templates/connection_point.py` | 折线外延专用 |
| `EdgeSpec.src_connection` / `dst_connection` / `route_type` / `branch` | `templates/dsl_spec.py` | V2 IR 折线扩展字段，无 Generator 消费 |
| `BEHAVIOR_REFERENCE.md` | `templates/BEHAVIOR_REFERENCE.md` | 大量失效的折线/不变式历史 |
| `V2_ARCHITECTURE_REVIEW.md` | `docs/V2_ARCHITECTURE_REVIEW.md` | V2 路由抽象评审，含折线历史 |
| `loopback_debug.md` | `plans/loopback_debug.md` | 折线调试方案 |
| 一次性调试脚本与产物 | `output/_gen_login_auth.py`、`_gen_login_verify.py`、`_inspect_visio_com.py`、`_verify_login_auth.py`、`_test_e2e_v34.py`、`_smoke_visio_com.vsdx` 等 | 调试/验证产物 |

### 精简

- **`SKILL.md`** —— 5 条 Connector 不变式 + 正交约束章节压缩为 4 条端点规则；
  删除"复用 prototype" / Self-Check 5 条 / Glue 几何细节子章节。
- **`IR_CONTRACT.md`** —— 删除已过时的 `to_vsdx(prefer_com=...)` 文档，
  改为"后端路径选择指南"。
- **4 个 Generator 注释** —— 删除残留的"v3.0 删除折线" / "loopback 绕行" /
  "ELBOW 直角折线" / "Z 形 prototype"等历史字眼。
- **Adapter / DSL** —— `_ir_to_spec()` 不再读 V2 IR `connection` / `route` / `semantic` 字段；
  `EdgeSpec` 不再携带折线字段；公开 JSON Schema 已经是精简形式，未被破坏。

### 保留

- **`is_loopback`** —— 仍然作为回流语义：未显式指定 `style` 时默认为 `dashed`，
  仅此而已，**不触发任何特殊几何**。
- **基础两点直线 connector** —— `MoveTo + 1 LineTo` / `MSO_CONNECTOR.STRAIGHT` /
  `GlueTo + FormulaU`。
- **Connection Point Glue** —— 4 个后端 Resolver + `get_connection_point` 入口。
- **`solid` / `dashed` / `dotted`** —— 线型全部保留。
- **节点轮廓多 LineTo** —— 矩形 / 菱形等节点轮廓的多个 `LineTo` 保留
  （不属于"连接线折线"）。

### 已知保留问题（不在本次范围）

- `visio_com.connect_shapes` 中 `arrow_value = 5 if use_arrow else END_ARROW`
  当 `with_arrows=False` 时仍写 `EndArrow=4`（END_ARROW=4）—— 历史 bug，与本次精简无关。
- `_set_latin_font` 偶发回退 SimSun —— 与本次精简无关。

---

## v3.4（2026-07-21）Connector 不变式 + 正交约束

### 核心变更：Connector 5 条不变式（最高优先级硬约束）

任何 connector —— **普通连线、Loopback、Branch** —— 必须同时满足：

1. **`Begin ∈ Source ConnectionPoint`**（Begin Glue 在 src CP 上）
2. **`End ∈ Destination ConnectionPoint`**（End Glue 在 dst CP 上）
3. **Geometry 可以变化**（折线形态可调，但不凭空写新坐标——只能从 prototype 库选）
4. **Port 不可以变化**（CP 位置由节点 PinX/PinY + Width/Height 决定；不允许为适配 connector 而移动节点 Pin / 改尺寸 / 偏移 CP）
5. **正交第一段 / 正交最后一段**（第一段与 src 边框法线一致；最后一段对 dst 同理）

### 禁止形态

- ❌ 起点从 Shape 内部开始（违反不变式 1）
- ❌ 终点停留在 Shape 外部（违反不变式 2 + 5）
- ❌ 端点连接到 Pin（形状中心）（违反不变式 1/2/4）

### 落地

- `SKILL.md` —— 行为基准准则章节新增「Connector 不变式」表 + 「正交约束」子章节
- `templates/BEHAVIOR_REFERENCE.md` —— 新增 §2.6 不变式 + §2.7 正交实现保障；Self-Check 清单拆分为 §3.1 不变式 + §3.2 几何细节
- `templates/loopback_xml_rewriter.py` / `templates/visio_com.py` —— docstring 重申不变式 + 正交首末段

### 不变量保留

- v3.3 的 Glue 保留 / Pin 在边框 / LocPin=0 / 边框到边框 vertical_span —— 全部保留
- IR 契约 / 字体 / 字号 / 颜色 / 中轴线对齐 / 端点直连 / 4 个 Resolver —— 全部保留
- `loopback_protos/*.vsdx` 仍为 Z 形几何的 reference implementation

---

## v3.3（2026-07-21）行为基准准则 + 边框 Glue 修复

### 核心变更：行为基准准则

**唯一权威基准**：Microsoft Visio 手工绘制的标准流程图。
代码行为可能存在历史包袱或 bug；唯一的"对错"判定依据是 Visio 中人工
绘制 connector 的行为。当代码输出与手工绘制不一致时，修复代码以匹配
手工行为，而不是反过来。

- `templates/BEHAVIOR_REFERENCE.md` — 新建行为基准文档（最高优先级规范）
- `SKILL.md` — 新增"行为基准准则（v3.3 起）"章节
- `loopback_xml_rewriter.py` / `visio_com.py` — docstring 重申准则

### 修复：v3.2 loopback 箭头起终点在形状内部

**根因**：`LoopbackXmlRewriter._inject_zshape_into_connector` 把 connector
的 `BeginX/Y/EndX/Y` 改写成 `PAR(PNT(Sheet.{ID}!PinX,PinY))`，指向形状**中心**，
覆盖了 Visio COM 设的边框 Glue 关系（`Connections.X{n}/Y{n}`）。

**修复**：
- rewriter **不再重写** Begin/End cell —— 保留 Visio COM Glue 公式
- `PinX/PinY` 改为 src 边框连接点（不是形状中心）
- `vertical_span = dst_cp.y - src_cp.y`（边框到边框，不是中心到中心）
- `visio_com._connect_loopback_via_prototype` spec 增加 `src_cp_xy` / `dst_cp_xy`

**验证**（`output/_test_e2e_v33.py`）：
- PinX/PinY = src 边框连接点 ✓
- Begin/End Glue 公式保留 ✓
- Z 形终点 = dst 边框连接点 ✓

### 不变量保留

- IR 契约 / 字体 / 字号 / 颜色 / 中轴线对齐 / 端点直连 —— 全部保留
- `loopback_protos/*.vsdx` 仍为 Z 形几何的 reference implementation
- `connection_point.py` 4 个 Resolver 不变

---

## v3.1（2026-07-20）默认输出改走 visio_com

### 默认输出准则变更

- **`templates/ir_adapter.py::to_vsdx`** —— 默认从 `visio_xml` 改为 `visio_com`，保证产物继承论文模板 Master 形状（`Start/End` 圆角起止、`Process`、`Decision` 菱形、`Data` 平行四边形、`Database` 圆柱等），无需 Visio 自绘降级
- **`templates/ir_adapter.py::to_vsdx_xml`** —— 降级为低阶 API，标注"仅供无 Visio / 跨平台环境兜底"
- **`ir_adapter.py::prefer_com`** —— 删除（v1.6.2 引入的智能入口已不再需要）
- **`gen_demo.py::render`** —— `fmt="vsdx"` 改走 `to_vsdx_com`

### 不变量保留

`to_svg` / `to_pptx` / 4 个 Generator 源代码 / IR 契约 / 字体字号 / 端点直连 / 中轴线对齐 / 紧凑布局 / Connection Point 抽象层 —— 全部保留。

---

## v3.0（2026-07-20）折线绘制清理 + 全面瘦身

### 折线 cleanup（4 个 generator 同步精简）

- **`visio_com._route_loopback_l_shape`** —— 已删除（v1.6.6 引入的 loopback L 形折线路由）
- **`visio_com.ShapeRouteStyle = 16`** —— 已删除（rectilinear 强制设置）
- **`visio_xml._connector_path`** —— 异列由 4 段折线改为两点直线
- **`visio_xml._label_xml`** —— 删除折线方向分支，label 居中放在 bbox 中心
- **`svg_flowchart._edge_path`** —— 简化为单行 `M… L…`
- **`svg_flowchart._is_loopback`** —— 已删除
- **`pptx_flowchart`** —— `MSO_CONNECTOR.ELBOW` → `MSO_CONNECTOR.STRAIGHT`

### 不变量保留

节点创建 / 字体（Times New Roman + SimSun）/ 字号（节点 10pt · 标签 9pt · 标题 14pt）/ 颜色（黑色 #000000 + 白色 #FFFFFF）/ IR 抽象层 / 连接点定位抽象层（4 个 Resolver）/ 模板基底 / `style="dashed"` 线型区分 —— 全部保留。

---

## v2.0（2026-07-17）连接点抽象层 + 架构 cleanup

### 新增

- **`templates/connection_point.py`**：连接点抽象层（`ConnectionPoint` 数据类 + 4 个 Resolver + `get_connection_point` 统一入口）
- **V2 IR 字段**：`EdgeSpec` 新增 `src_connection` / `dst_connection` / `route_type` / `branch`

### 修复

v1.6.4 Patch B 的水平分支 bug：`VisioComResolver._infer_vertex` 水平分支之前 `dx > 0 → "Left"`（让 self 离开 other），v2.0 改为 `"Right"`（self 朝 other 出射）。同步修复基类 / PptxResolver / SvgResolver 三处。

### 架构 cleanup

- **`visio_xml._node_endpoint`** —— 已删除（孤儿 + 实现有 bug）
- **`visio_com._infer_vertex`**（模块级）—— 已删除（已 100% 委托给 VisioComResolver）

### 测试

`test_connection_point.py` 28/28 通过。

---

## v1.6（2026-07-08 → 2026-07-16）核心能力集成

主要能力（按子版本集成）：

| 子版本 | 能力 |
|--------|------|
| v1.2 | 流程图 / 框图 / 架构图绘制规范；自然语言解析器接口定义；输出校验自检 |
| v1.3 | 自然语言解析器从伪代码落地为真实可用（3 种描述风格） |
| v1.4 | 缩小版架构图 + 标签零遮挡（`NoFill=1 + NoLine=1`） |
| v1.5 | Markdown 中间产物 + 双向编辑（`to_markdown()` / `load_markdown()`） |
| v1.6 | Adapter Pattern + JSON IR；4 个生成器公开入口 `to_svg / to_vsdx / to_pptx` |

**关键能力**（v1.6 集成）：
- 4 个 Generator 源代码**零修改**，由 `templates/ir_adapter.py` 抹平 API 差异
- IR 契约：`templates/ir_schema.json`（机器可读）+ `templates/IR_CONTRACT.md`（人类可读）
- 统一 demo 入口 `gen_demo.py`（login / natural-language / library-arch / student-course-arch）
- ISO 5807 圆角起止（`Start/End` / `Terminator` master）
- 中轴线对齐（visio_com `_column_cx` 哨兵变量）
- 端点直连连线（两点直线）
- 紧凑布局（`meta.spacing="compact"`）