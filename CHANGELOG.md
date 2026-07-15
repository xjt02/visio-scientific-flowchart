# Changelog

所有版本演进记录在此。完整规范见 [SKILL.md](./SKILL.md)。
每个版本块遵循「不变项 + 新增项」格式——「完全保留 X 全部规范」字样表示对前版本的兼容性承诺。

---

## v1.2.0（2026-07-08）流程图 / 框图 / 架构图绘制规范

本次扩展**不改动**现有格式要求（论文模板路径、字体 Times New Roman / SimSun、10pt 节点字号、9pt 连线标签、14pt 标题、1pt 黑色细线、纯白填充、无加粗彩色样式、ISO 5807 符号、三类输出底层、`with_arrows=False` 默认配置等全部保留），仅**新增**以下能力：

1. 流程图逻辑自动识别与纠错（"否"分支回流、强制自上而下、是/否标注、虚线回环）
2. 图纸类型自动识别（流程图 vs 硬件架构图 vs 左右分区混合）
3. 统一图形符号强制适配（按图纸类型选择 ISO 5807 vs 纯 Process 架构模式）
4. 全局尺寸/留白/比例标准化校验（文字 0 留白完全对齐论文模板、节点尺寸基准、对齐排布、全局线宽）
5. 自然语言解析器（接口与数据结构，本版本定义为伪代码 + 示例数据；v1.3.0 落地为真实可用实现）
6. 输出校验自检函数（生成前自动校验字体/符号/标注/虚线/留白/尺寸/中文渲染）

完全保留 baseline 全部规范。

---

## v1.3.0（2026-07-09）自然语言解析器从伪代码变成真实可用

**问题**：v1.2.0 虽然在 SKILL.md 写了"自然语言解析器"，但只有伪代码示例，实际并不能把"自然语言"自动转化为流程图。用户原话反馈："理解不了箭头指向、visio 图基本元素对应的含义，没办法把自然语言自动转化为符合标准的流程图"。

**本次修复**：

1. **新增 `templates/dsl_spec.py`** —— 定义 `DiagramSpec` / `NodeSpec` / `EdgeSpec` 数据结构（解析器↔生成器之间的契约），含节点类型常量、序列化和 `validate()`。
2. **新增 `templates/natural_language_parser.py`** —— **真正可用的**自然语言解析器，实现三大核心能力：
   - **节点语义识别**：根据关键词自动判定节点类型（开始/结束 → terminal_start/end；判断/检查/是否 → decision 菱形；输入/读取/采集 → io_input 平行四边形；输出/导出 → io_output；数据库/存储 → database 圆柱；子流程 → subprocess 双线矩形）。
   - **箭头方向识别**：支持 `→` `->` `=>` `>>` 等箭头符号，加上「流向/然后/接着/之后/再」等中文连接词；内联分支"是：X；否：Y"自动拆成决策节点 + 两条分支边。
   - **分支标注与回环识别**：`[是]/[否]/(Y)/(N)/是：/否：` 自动转成边 label；"重新/重试/回到/回流（回流到X）" 自动识别为回环边（虚线 style=dashed）。
3. **支持三种描述风格**（自动识别，无需用户标注）：
   - **箭头链式**（一行串起来）：`开始 → 输入 → 校验 →[否] 提示 → 重新输入（回流到输入）`
   - **编号列表**（每行一个步骤）：`1. 开始\n2. 输入\n3. 校验，是：通过；否：提示错误`
   - **YAML 缩进**（结构化最清晰）：`开始:\n  输入:\n    校验:\n      是: 通过\n      否: 提示错误`
4. **新增 SVG 生成器入口**：
   - `FlowchartBuilder.from_spec(spec, filepath)` —— 把解析器输出渲染成 SVG
   - `FlowchartBuilder.from_description(text, filepath)` —— 一站式"自然语言 → SVG"
5. **新增端到端 demo**：`gen_from_natural_language.py` 三种风格一键生成 SVG 验证。

完全保留 v1.2.0 全部规范。

---

## v1.4.0（2026-07-09）缩小版架构图 + 标签零遮挡

**问题**：v1.3.0 默认节点尺寸 1.8×0.7 in，连线长度较大，对节点密集的 B/S 三层架构图（如图书借阅管理系统：5 节点 + 4 连线 + 4 标签）显得过空；同时默认 Label 用 `FillForegnd=#ffffff + LineColor=#ffffff`，但 Geometry Section 中 `NoFill=0`，实际仍填充白色矩形，**遮挡下方连线/箭头**。

**本次修复**：

1. **新增缩小版架构图规范（章节 4.5）** —— 节点尺寸、连线长度同步减半：
   | 项目 | 原 | 缩小版 |
   |------|-----|-------|
   | 节点 | 1.8×0.7 in | **0.9×0.35 in** |
   | 水平连线 | 0.9 in | **0.45 in** |
   | 垂直连线 | 2.8 in | **1.4 in** |
   | 斜线连线 | ≈ 1.97 in | **≈ 0.98 in** |
   | 标签 | 1.2×0.25 in | **1.0×0.22 in** |
   **绑定规则**：节点尺寸和连线长度**必须同步减半**，不可单独修改。

2. **新增标签零遮挡规范（章节 4.6）** —— 标签必须 `NoFill=1 + NoLine=1`，真正完全透明（不填充、不显示边框），对箭头 / 连接线 / 节点等线段零遮挡。同时规定标签中心距连线 ≥ 0.3 in（即使透明，文字也不压在连线上）。

3. **自检逻辑新增 3 项校验**（章节 六）：
   - 节点尺寸（缩小版）= 0.9×0.35 in
   - 连线长度（缩小版）水平 0.45 in、垂直 1.4 in
   - 标签透明 NoFill=1 + NoLine=1，对线段零遮挡

4. **`gen_library_arch.py` 已落地实施** —— 图书借阅管理系统架构图即采用 v1.4.0 缩小版规范，可直接参考作为模板。

完全保留 v1.3.0 全部规范。

---

## v1.5.0（2026-07-13）Markdown 中间产物 + 双向编辑

**问题**：v1.4.0 之前 `DiagramSpec` 只活在内存里，用户无法持久化审阅、编辑、版本化或交接。`pretty()` 仅供控制台一次性打印，非稳定契约。

**本次新增**：

1. **`DiagramSpec.to_markdown()`** —— 把内存规约序列化为 Markdown（`#` 标题 + `>` 元数据块 + 节点表 + 连线列表），可 git diff、可手动编辑。
2. **新模块 `templates/markdown_parser.py`** —— `parse_markdown(text)` / `load_markdown(path)` 把 Markdown 反向解析为 `DiagramSpec`，含 9 种节点类型中英文别名表 + 6 种 phase 别名。
3. **三个数据驱动入口**：
   - `FlowchartBuilder.from_markdown(path, filepath)` —— md → SVG
   - `VisioFlowchart.from_spec(spec, filepath)` —— spec → VSDX
   - `PptxFlowchart.from_spec(spec, filepath)` —— spec → PPTX
4. **`connect_shapes` / `connect` 加 `style` 参数** —— dashed / dotted 回环连线原生支持（向后兼容，默认 `solid`）。
5. **新 demo `gen_from_markdown.py`** —— 端到端验证 round-trip 一致性。

完全保留 v1.4.0 全部规范。

---

## v1.5.1（2026-07-13）斜线 → 直角折线连接

**问题**：v1.5.0 中 PPTX / VSDX 生成器使用 `straightConnector`（直线连接器），当源/目标节点在不同列或不同行时，连接线退化为**对角斜线**，穿过流程图空白区域，既不美观也容易与其它节点/连线交叉。SVG 生成器已用 4 段折线，但 PPTX/VSDX 不一致。

**本次修复**：

1. **PPTX：`add_connector(MSO_CONNECTOR.STRAIGHT, ...)` → `add_connector(MSO_CONNECTOR.ELBOW, ...)`** —— PowerPoint 的 ELBOW connector 自动按最短直角折线走线，存储为 `bentConnector3` 形状（4 段折线：begin → bend1 → bend2 → end）。
2. **VSDX：`DrawConnector(1, ...)` → `DrawConnector(2, ...)`** —— Visio 的 `visConnectorTypeRightAngle` 直角折线 connector，配合 `ShapeRouteStyle=16` (`visLORouteRectilinear`) 强制 ortho 路由。
3. **SVG 无需改动** —— `_edge_path()` 早已实现：同列 → 垂直直线；异列 → 4 段折线；loopback → 4 段折线绕行。

**视觉差异**（以 A 在中央顶部、B 在左下、C 在右下为例）：

| 版本 | 连线 A→B / A→C 的几何 |
|------|----------------------|
| v1.5.0 之前 | 斜对角直线（穿过图） |
| **v1.5.1 起** | **直角折线**（先水平后垂直 / 先垂直后水平） |

**完全保留 v1.5.0 的所有规范**：Markdown 中间产物、双向编辑、ISO 5807 符号、缩小版架构图、标签零遮挡、`with_arrows=False` 默认配置等全部不动。

---

## v1.6.0（2026-07-15）架构整理 + Adapter Pattern

**问题**：4 个 Generator（svg / visio_xml / visio_com / pptx）公开 API 风格不一致（边参数类型 Node/整数/text 混用、`connect_all` vs `auto_connect`、`visio_xml.with_arrows` 默认 `True` 与其他相反、visio_xml 缺 IO/Subprocess/Database 便捷方法）；6 个 `gen_*.py` demo 输出位置分裂；SKILL.md 1126 行、5 个版本 changelog 堆在顶部、字体字号 / 节点尺寸重复 4 次。

**本次重构**（**Generator 源代码零修改**，仅新增/删除/移动文件）：

1. **新增 Adapter Pattern + JSON IR** —— Claude 输出统一 JSON IR（Intermediate Representation），由 `templates/ir_adapter.py` 抹平 4 个 Generator 的 API 差异：
   - 4 个公开入口：`to_svg()` / `to_vsdx_xml()` / `to_vsdx_com()` / `to_pptx()`
   - 别名 `to_vsdx` 默认指向 `to_vsdx_xml`（跨平台，无需 Visio）
   - 内部统一走 `_ir_to_spec()` → Generator `from_spec()`，架构图分层用 `position` 字段
2. **新增 `templates/ir_schema.json`** + **`templates/IR_CONTRACT.md`** —— Claude 输出契约（机器可读 + 人类可读）
3. **新增统一 demo 入口 `gen_demo.py`** —— CLI：`python gen_demo.py <场景> --format svg|vsdx|pptx`，4 个代表性 demo 场景（login / natural-language / library-arch / student-course-arch），全部输出到 `skill/output/`
4. **SKILL.md 瘦身** 1126 → ~600 行（-47%）：5 个版本 changelog 整块移到 `CHANGELOG.md`；字体字号 / 节点尺寸 / 线宽 / TxtPin 等 6 处重复内容合并；「字体与字号细节」「节点尺寸与间距」两个冗余章节删除；新增「Adapter + JSON IR 架构」「统一 Demo 入口」两个章节
5. **删除 11 个旧 `gen_*.py`** + 8 个临时/锁文件 + 2 个 `__pycache__/`
6. **修复内部矛盾**：节点尺寸选定唯一基准 1.496×0.46 in（论文模板原值）；菱形判断节点尺寸统一为 2.0×0.8 in；连线长度表达统一为「0.8H」

完全保留 v1.5.1 全部规范：所有 Generator API、DiagramSpec、Markdown 中间产物、缩小版架构图、标签零遮挡、直角折线连接等核心能力全部不动。
