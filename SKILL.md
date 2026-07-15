---
name: visio-scientific-flowchart
description: "Use when generating scientific research flowcharts, block diagrams, or architecture diagrams for Visio. Produces SVG (universal), VSDX (via COM automation on Windows with Visio), or PPTX (PowerPoint fallback). Supports ISO 5807 symbols, auto-layout, research-phase color schemes, LaTeX-style math labels, **natural-language diagram parsing (节点语义识别 + 箭头方向识别 + 分支/回环推断)**, **markdown intermediate format (双向编辑)**, and auto-detection of diagram type (flowchart vs hardware architecture). Includes flowchart-logic correction (branch/loopback/auto yes-no labels), unified symbol/size/whitespace/arrow-length specs, and pre-generation verification. Output styles (fonts, sizes, borders, fills, connectors) are aligned with the paper template C:\Users\27031\Desktop\论文.vsdx."
version: 1.5.1
author: Dynamic-braking9
license: MIT
metadata:
  hermes:
    tags: [visio, flowchart, scientific, research, svg, pptx, diagram, ISO-5807, architecture, block-diagram, hardware, natural-language, nlp, parsing, verification, markdown, round-trip, elbow-connector, polyline]
    related_skills: [excalidraw, architecture-diagram, document-generation, powerpoint]
---

## 📋 v1.5.1 更新说明（斜线 → 直角折线连接）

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

## 📋 v1.5.0 更新说明（Markdown 中间产物 + 双向编辑）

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

完整规范见下方「🆕 Markdown 中间产物（v1.5.0）」章节。

**完全保留 v1.4.0 的所有规范**：字体、字号、颜色、边框、填充、ISO 5807 符号、缩小版架构图、标签零遮挡、`with_arrows=False` 默认配置等全部不动。

---

## 📋 v1.4.0 更新说明（缩小版架构图 + 标签零遮挡）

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

**完全保留 v1.3.0 的所有规范**：自然语言解析器、ISO 5807 符号、Times New Roman + SimSun、10pt 节点、9pt 标签、14pt 标题、1pt 黑色细线、纯白填充、`with_arrows=False` 默认配置、输出校验函数等全部不动。

---

## 📋 v1.3.0 更新说明（核心：自然语言解析器从伪代码变成真实可用）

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

**完全保留 v1.2.0 的所有规范**：字体、字号、颜色、边框、填充、ISO 5807 符号、`with_arrows=False` 默认配置等全部不动。

详细用法见下方「🆕 自然语言解析（v1.3.0）」章节。

---

## 📋 v1.2.0 更新说明

本次扩展**不改动**现有格式要求（论文模板路径、字体 Times New Roman / SimSun、10pt 节点字号、9pt 连线标签、14pt 标题、1pt 黑色细线、纯白填充、无加粗彩色样式、ISO 5807 符号、三类输出底层、`with_arrows=False` 默认配置等全部保留），仅**新增**以下能力：

1. 流程图逻辑自动识别与纠错（"否"分支回流、强制自上而下、是/否标注、虚线回环）
2. 图纸类型自动识别（流程图 vs 硬件架构图 vs 左右分区混合）
3. 统一图形符号强制适配（按图纸类型选择 ISO 5807 vs 纯 Process 架构模式）
4. 全局尺寸/留白/比例标准化校验（文字 0 留白完全对齐论文模板、节点尺寸基准、对齐排布、全局线宽）
5. 自然语言解析器（接口与数据结构，本版本定义为伪代码 + 示例数据；v1.3.0 落地为真实可用实现）
6. 输出校验自检函数（生成前自动校验字体/符号/标注/虚线/留白/尺寸/中文渲染）

详细规范见下方「🎯 流程图 / 框图 / 架构图绘制规范」章节。

---

# 科研流程图生成器 (Visio Scientific Flowchart)

生成符合科研规范的流程图，**输出样式（字体、字号、边框、底色、箭头连接、标注格式）与论文模板 `C:\Users\27031\Desktop\论文.vsdx` 完全对齐**。支持三种输出格式：SVG（通用）、VSDX（Visio COM 自动化）、PPTX（PowerPoint 备选）。

## Overview

科研论文、项目申报书、结题报告中常需流程图来展示研究方法和实验步骤。本 skill 提供完整的 Python 工具链，输出与论文模板一致的样式：

1. **SVG 输出**（默认/推荐）— 所有平台可用，可直接插入 Word/Visio/LaTeX
2. **VSDX 输出**（高级）— 通过 COM 接口直接操控 Visio，需要 Windows + Visio 已安装
3. **PPTX 输出**（备选）— 通过 python-pptx 生成 PowerPoint 流程图

## 模板样式规范（论文.vsdx 对齐）

所有输出都遵循以下统一规范，从 `C:\Users\27031\Desktop\论文.vsdx` 提取（即本 skill 内置的 `templates/default_template.vsdx`）：

| 属性 | 值 | 说明 |
|------|-----|------|
| 西文字体 | **Times New Roman** | 模板 `Char.Font` |
| 中文字体 | **SimSun（宋体）** | 模板 `Char.Font` 中文字段 |
| 节点字号 | **10pt** | 模板 `Char.Size=0.13888...in` × 72 |
| 节点 Master | **Master="2"**（Process） | 继承模板标准流程图样式 |
| 连接 Master | **Master="4"**（Dynamic connector） | 标准动态连接线 |
| 强调字号 | 10.5pt | 部分节点使用 |
| 标题字号 | 14pt | 流程图主标题 |
| 标签字号 | 9pt | 连线标签 |
| 文字颜色 | **#000000 黑色** | 模板 `Char.Color` |
| 边框颜色 | **#000000 黑色** | 细线 1pt |
| 填充色 | **白色 #FFFFFF** | 模板节点默认无填充/白填充 |
| 主流程节点尺寸 | **1.496 × 0.46 in**（约 108×33 px@72dpi） | 模板 ID=1/2/3 原值 |
| 子流程节点尺寸 | **1.378 × 0.2 in**（约 99×14 px） | 模板 ID=9-18 原值 |
| 注释节点尺寸 | 0.6-0.9 × 0.2 in | 模板 ID=7/8（5G通信、以太网连接） |
| 起止节点尺寸 | 1.5 × 0.4 in | 默认配置 |
| 判断节点尺寸 | 2.0 × 0.8 in | ISO 5807 菱形 |
| 连接线样式 | **Dynamic connector** | Visio 默认连接器 |
| **箭头** | **无箭头**（EndArrow=0） | **与模板严格对齐** |
| 线宽 | 1pt | 模板 `LineWeight` |

### ISO 5807 标准符号（仍支持）

| 符号 | 形状 | Python 方法 | 用途 |
|------|------|------------|------|
| 处理 (Process) | 直角矩形 | `process()` | 一般处理步骤（默认） |
| 判断 (Decision) | 菱形 | `decision()` | 条件判断、分支 |
| 输入/输出 (I/O) | 平行四边形 | `io_input()` / `io_output()` | 数据输入输出 |
| 起止 (Terminal) | 直角矩形 | `start()` / `end()` | 流程开始和结束 |
| 子流程 (Subprocess) | 双边框矩形 | `subprocess()` | 调用子程序/子流程 |
| 注释 (Annotation) | 小矩形 | `annotation()` | 补充说明（如 5G通信） |
| 数据库 (Database) | 圆柱体 | `database()` | 数据存储 |

> **注**：模板中几乎只用直角矩形（Process / Annotation），未使用菱形/平行四边形。如需严格的论文模板风格，建议全部使用 `process()` + `annotation()`。

## 🎯 流程图 / 框图 / 架构图绘制规范（v1.2.0 新增）

本章节定义本 skill 对**流程图、框图、架构图**三类图纸的统一绘制规范与自动识别能力。所有规范**严格继承**前文「模板样式规范」中的字体、字号、颜色、边框、填充、连线、尺寸基准——本章节仅补充图纸类型识别、符号强制适配、逻辑纠错、留白比例、自然语言解析、生成前自检六大能力。

### 一、图纸类型自动识别（diagrams_type 决策）

通过用户输入关键词自动识别图纸类型，决定符号系统与排布规则：

| 用户输入关键词 | 识别类型 | 符号规则 |
|---------------|---------|---------|
| 流程图 / 登录流程 / 实验流程 / 算法流程 / 业务流程 | **flowchart** | ISO 5807 全套（Terminal / Process / Decision / IO / Subprocess / Annotation） |
| 架构 / 硬件 / 分层 / 设备 / 系统结构 / 网络拓扑 / 部署图 | **architecture** | 纯 Process 矩形 + Annotation 标注通信链路 |
| （默认，未命中） | **flowchart** | 默认按 flowchart 处理 |

**混合图纸**（左右分区）：用户描述同时含「架构 + 流程」关键词时，自动按 `architecture + flowchart` 混合处理——左侧硬件分层、右侧算法流程，独立排布互不干扰。

实现入口（伪代码）：

```python
def detect_diagram_type(text: str) -> str:
    kw_flow = {"流程图", "登录流程", "实验流程", "算法流程", "业务流程"}
    kw_arch = {"架构", "硬件", "分层", "设备", "系统结构", "网络拓扑", "部署图"}
    has_flow = any(k in text for k in kw_flow)
    has_arch = any(k in text for k in kw_arch)
    if has_arch and has_flow:
        return "mixed"           # 左右分区混合
    if has_arch:
        return "architecture"   # 硬件架构
    return "flowchart"           # 默认流程图
```

### 二、流程图标准逻辑自动识别与纠错

针对 flowchart 类型，自动校验并修正以下逻辑错误：

1. **「否」分支回流规则**：判定节点（Decision 菱形）的「否」分支若涉及循环，**强制回流至输入步骤节点**（如数据采集、登录输入），不得直接跳到验证或结果节点。
2. **主流程方向**：强制自上而下（top-to-bottom）排布，自动修正任何反向向上箭头、错乱布局。
3. **终止逻辑分离**：
   - 成功分支 → 首页/输出 → 结束
   - 失败分支 → 提示信息 → 重新输入 → 回流输入节点
   - 自动生成规范闭环
4. **是/否标注自动补全**：菱形判断节点两条分支**必须**带「是/否」文字标注；标注**固定放在连线右侧居中**位置，不遮挡图形。
5. **回环连线虚线**：回环连线自动应用 `style="dashed"`；主线流程统一实线。

```python
def fix_flow_logic(nodes, edges):
    """自动修正流程图逻辑错误"""
    for edge in edges:
        if edge.get("is_loopback"):
            edge["style"] = "dashed"               # 回环虚线
        if edge.get("from_decision"):
            edge["label"] = edge.get("label", "否" if edge["target_is_loop"] else "是")
            edge["label_position"] = "right-mid"    # 连线右侧居中
```

### 三、统一图形符号强制适配逻辑

**flowchart 类型**符号规则：

| 元素 | 符号 | 方法 |
|------|------|------|
| 开始 / 结束 | Terminal 起止框 | `start()` / `end()` |
| 步骤处理 | 直角 Process 矩形 | `process()` |
| 条件分支 | 菱形 Decision | `decision()` |
| 输入 / 输出 | 平行四边形 IO | `io_input()` / `io_output()` |
| 子流程 | 双边框矩形 | `subprocess()` |
| 数据存储 | 圆柱 Database | `database()` |
| 注释 | 小矩形 | `annotation()` |
| 连线箭头 | **可选**实心箭头，**三段均分 0.2H，总长 0.6H** | `proc_arrow_shape()` |

> flowchart 类型默认按现有 ISO 5807 实施；当 `with_arrows=True` 时启用三段式箭头规范。

**architecture 类型**符号规则：

| 元素 | 符号 | 规则 |
|------|------|------|
| 设备 / 模块 | 直角 Process 矩形 | **全部**使用，不引入菱形 / 平行四边形 |
| 通信链路 | Annotation 小矩形 | 标注「5G 通信」「以太网连接」等 |
| 设备间连线 | 垂直实线 | **固定垂直连接线总长 = 0.8 倍框高**（`CONN_LEN = 0.8 * NODE_H`） |
| 箭头 | **无箭头**（与论文模板一致） | 默认 `with_arrows=False` |

**mixed 类型**（左右分区混合）：

- 左半区：按 architecture 规则绘制硬件分层
- 右半区：按 flowchart 规则绘制算法流程
- 两区域独立排布、互不干扰，中间留 1 倍框高间隔

### 四、全局尺寸、留白、比例标准化内置校验

所有生成器**强制继承**以下标准化参数：

#### 4.1 框内文本留白（与论文模板一致）

| 项 | 比例 | 说明 |
|----|----|----|
| 水平留白（左/右） | **0W** | 文字块宽 = 1.00W（占满） |
| 垂直留白（上/下） | **0H** | 文字块高 = 1.00H（占满） |
| 文字位置 | **正中心** | TxtPin = 形状 Pin |
| 占框面积 | **100%（1.00 × 1.00）** | 留白 = 0% |

写入 XML 文字锚点：

```xml
<!-- 统一文字居中+0 留白逻辑（完全对齐论文模板） -->
<Cell N="TxtPinX" V="Width*0.5"/>
<Cell N="TxtPinY" V="Height*0.5"/>
<!-- 水平0留白，文字宽1.0W -->
<Cell N="TxtWidth" V="Width*1.0"/>
<!-- 垂直0留白，文字高1.0H -->
<Cell N="TxtHeight" V="Height*1.0"/>
<Cell N="TxtLocPinX" V="TxtWidth*0.5"/>
<Cell N="TxtLocPinY" V="TxtHeight*0.5"/>
```

#### 4.2 节点尺寸基准（继承模板）

| 类型 | 尺寸（in） | 说明 |
|------|-----------|------|
| 主流程节点 | **1.496 × 0.46** | 论文模板 ID=1/2/3 原值 |
| 子流程节点 | **1.378 × 0.2** | 论文模板 ID=9-18 原值 |
| 注释节点 | **0.6-0.9 × 0.2** | 论文模板 ID=7/8 原值 |
| 起止节点 | 1.5 × 0.4 | 默认配置 |
| 菱形判断节点 | **2.0 × 0.8** | ISO 5807 菱形 |
| **架构图缩小版节点（v1.4.0）** | **0.9 × 0.35** | 整体减半（详见 4.5） |

> 生成前**自动校验尺寸**，异常自动修正到基准值。

#### 4.3 自动对齐排布

- **竖向流程**：节点垂直等距对齐，垂直间距固定
- **左右分区架构图**：固定横向间隔 = **1 倍框高**（`HSPACE = 1.0 * NODE_H`）
- 消除排版疏密失衡、箭头指向错位

#### 4.4 全局统一线宽

所有边框、连接线、箭头三角形**共用同一线宽常量**（与论文模板 StyleSheet 8/9 对齐）：

```python
LINE_WEIGHT_PT = 0.003333333333333333  # 0.24 pt
```

> 全图无粗/细线区分。

#### 4.5 缩小版架构图规范（v1.4.0 新增）

针对**节点密集、连线较多**的系统架构图（如三层架构 B/S 模型），可在标准尺寸基础上**整体减半**，三条规范强制绑定生效：

| 项目 | 标准版 | 缩小版（v1.4.0 起） |
|------|-------|-------------------|
| 节点宽 | 1.8 in | **0.9 in**（减半） |
| 节点高 | 0.7 in | **0.35 in**（减半） |
| 水平连线长度 | 0.9 in | **0.45 in**（减半） |
| 垂直连线长度 | 2.8 in | **1.4 in**（减半） |
| 斜线连线长度 | ≈ 1.97 in | **≈ 0.98 in**（减半） |
| 标签宽 × 高 | 1.2 × 0.25 in | **1.0 × 0.22 in** |

> **绑定规则**：节点尺寸、连线长度必须**同步减半**——只改节点不改连线会让节点挤在一起；只改连线不改节点会让连线视觉上消失一半。两者必须同时按比例调整。

```python
# 缩小版架构图常量（v1.4.0）
NODE_W_HALF = 0.9       # 原 1.8 in / 2
NODE_H_HALF = 0.35      # 原 0.7 in / 2
LABEL_W_HALF = 1.0      # 标签宽度
LABEL_H_HALF = 0.22     # 标签高度
```

#### 4.6 标签透明不遮挡线段规范（v1.4.0 新增）

所有标签（Label / Annotation）必须设置为**完全透明**——既不填充颜色，也不显示边框——确保**标签矩形对箭头、连接线等线段零遮挡**：

| 几何属性 | 值 | 说明 |
|---------|----|----|
| `NoFill` | **1** | 不填充矩形内部 → 不遮挡下方任何图形 |
| `NoLine` | **1** | 不绘制矩形边框 → 不与线段相交形成视觉干扰 |
| `FillForegnd` | （可省略） | NoFill=1 时此值无效 |
| `LineColor` / `LineWeight` | （可省略） | NoLine=1 时此值无效 |

写入 Geometry Section：

```xml
<Section N="Geometry" IX="0">
    <Cell N="NoFill" V="1"/>   <!-- 关键：不填充，矩形对线段零遮挡 -->
    <Cell N="NoLine" V="1"/>   <!-- 关键：不显示边框 -->
    ...
</Section>
```

**反例（v1.4.0 之前）**：标签使用 `FillForegnd=#ffffff` + `LineColor=#ffffff`，看似"白填充无边框"，实际 Geometry Section 中 `NoFill=0` 仍然填充白色矩形，会遮挡下方的连线/箭头。

**标签放置规则（与透明叠加使用）**：
- 标签中心与连线中心的距离 ≥ **0.3 in**（垂直于连线方向偏移）
- 标签矩形四角不与任何线段相交
- 即使标签透明，也避免文字压在连线/箭头中心

```python
def label_shape(sid, cx, cy, w, h, text):
    """v1.4.0 起：标签 NoFill=1 + NoLine=1，真正零遮挡"""
    geo = (
        '<Section N="Geometry" IX="0">'
        '<Cell N="NoFill" V="1"/>'   # 关键 1：不填充
        '<Cell N="NoLine" V="1"/>'   # 关键 2：不显示边框
        ...
    )
    ...
```

### 五、多类型图纸统一解析能力（自然语言解析器）

> **v1.3.0 更新**：v1.2.0 中本节只有伪代码示例，**v1.3.0 已落地为真实可用实现**。详细接口、用法、三种描述风格示例见下方「🆕 自然语言解析（v1.3.0）」章节。

入口函数：`templates/natural_language_parser.py` 中的 `parse(text, title="", ...) -> DiagramSpec`

- 自动拆分：起止节点、处理节点、判断节点、注释标签、流向关系
- 支持中英文混合描述
- 支持分支标注（如「是/否」「Y/N」「yes/no」「是：X；否：Y」内联）
- 支持回环标记（如「重新输入（回流到输入）」「回到步骤2」）
- 三种描述风格自动识别：箭头链式 / 编号列表 / YAML 缩进

**最小示例**：

```python
from natural_language_parser import parse
spec = parse("开始 → 输入用户名密码 → 校验 →[是] 首页 → 结束")
# → spec.nodes / spec.edges / spec.warnings
```

### 六、输出校验自检逻辑（生成前 Verification）

每次生成 SVG/VSDX/PPTX 前**自动执行**以下校验，校验不通过**自动调整参数**并输出日志提示：

| 校验项 | 规则 | 失败处理 |
|-------|------|---------|
| 字体 | 西文 Times New Roman、中文 SimSun | 不匹配 → 强制覆盖 |
| 字号 | 节点 10pt / 标签 9pt / 标题 14pt | 不匹配 → 强制覆盖 |
| 颜色 | 文字 #000000、边框 #000000、填充 #FFFFFF | 不匹配 → 强制覆盖 |
| 边框线宽 | 1pt | 不匹配 → 强制覆盖 |
| 图形符号匹配 | flowchart 类型必须含 Decision；architecture 类型不得含 Decision/IO | 不匹配 → 强制修正符号 |
| 分支标注 | 菱形判断两条分支必须标注「是/否」，位置在连线右侧居中 | 缺失 → 自动补全 |
| 回环连线 | 涉及循环的连线必须 `style="dashed"` | 不符 → 强制虚线 |
| 文本留白 | 0W / 0H，文字占框 100%（完全对齐论文模板） | 不符 → 自动重写 TxtPin |
| 节点尺寸 | 主流程 1.496×0.46 in、注释 0.6-0.9×0.2 in、菱形 2.0×0.8 in | 异常 → 强制改写 |
| 节点尺寸（缩小版）| 缩小版架构图必须 0.9×0.35 in，且连线长度同步减半 | 异常 → 强制改写 |
| 连线长度 | 垂直连接 = 0.8H；三段箭头均分 0.2H | 异常 → 强制调整 |
| 连线长度（缩小版）| 缩小版水平 = 0.45 in、垂直 = 1.4 in | 异常 → 强制调整 |
| 标签透明 | 标签 NoFill=1 + NoLine=1，对线段零遮挡 | 不符 → 强制改 Geometry Section |
| 标签位置 | 标签中心距连线 ≥ 0.3 in | 违反 → 自动偏移 |
| 排布对齐 | 竖向垂直等距 / 横向 1×H 间隔 | 错位 → 自动重排 |
| 全局线宽 | 全部使用 LINE_WEIGHT_PT | 不符 → 强制统一 |
| 中文字体渲染 | 检测系统是否安装 SimSun / 宋体 | 未安装 → 输出警告，建议改用系统已有中文字体（Microsoft YaHei / Noto Sans CJK SC） |

**自动校验函数（伪代码）**：

```python
def verify_before_generate(spec: DiagramSpec) -> List[str]:
    """生成前自动校验，返回修正日志"""
    logs = []
    # 字体 / 字号 / 颜色 / 线宽
    if spec.font_west != "Times New Roman":
        spec.font_west = "Times New Roman"; logs.append("⚠ 字体强制覆盖为 Times New Roman")
    if spec.font_size_node != 10.0:
        spec.font_size_node = 10.0; logs.append("⚠ 节点字号强制为 10pt")
    # ... 其他校验
    # 分支标注
    for edge in spec.edges:
        if edge.from_decision and not edge.label:
            edge.label = "是" if edge.target == "success_path" else "否"
            logs.append(f"⚠ 自动补充分支标注: {edge.label}")
    # 回环虚线
    for edge in spec.edges:
        if edge.is_loopback and edge.style != "dashed":
            edge.style = "dashed"; logs.append(f"⚠ 回环连线强制虚线: {edge.from_} → {edge.to_}")
    return logs
```

### 七、示例代码索引（v1.2.0 新增 2 组示例）

| 编号 | 名称 | 演示能力 |
|------|------|---------|
| 例 1 | 带分支回环的登录认证流程图 | flowchart 类型、Decision 分支自动标注、否分支回流、虚线回环 |
| 例 2 | 左右分区硬件 + 算法混合架构图 | mixed 类型、左 architecture / 右 flowchart、独立排布 |

> 示例代码位于 `templates/examples/` 目录下，复用现有 `FlowchartBuilder` / `VisioFlowchart` / `PptxFlowchart` 三类生成器，无需新增底层依赖。

---

## When to Use

- 科研论文中的研究方法流程图
- 实验步骤示意图
- 项目申报书中的技术路线图
- 论文答辩 PPT 中的流程说明
- 系统架构或数据流示意图

Don't use for: 纯软件架构图（用 `architecture-diagram`）、手绘风格图（用 `excalidraw`）、平面建筑图。

## 输出格式选择

| 场景 | 推荐格式 | 原因 |
|------|----------|------|
| 论文投稿（Word） | SVG | 矢量无损，Word 直接插入 |
| 论文投稿（LaTeX） | SVG | 直接用 `\includesvg` 或转 PDF |
| 需要在 Visio 编辑 | VSDX | 原生格式，可继续修改 |
| 答辩 PPT | PPTX | 直接复制到演示文稿 |
| 通用分享 | SVG | 浏览器直接打开，无依赖 |

## 快速开始

### 安装依赖

```bash
# SVG 输出（无额外依赖，纯 Python 标准库即可）

# PPTX 输出
pip install python-pptx

# VSDX 输出（需要 Windows + Visio 已安装）
pip install pywin32
```

### 基本用法（SVG，对齐论文模板）

```python
from templates.svg_flowchart import FlowchartBuilder

fc = FlowchartBuilder("research_flow.svg", title="深度学习图像分类研究流程")

# 添加节点
fc.start("开始")
fc.process("数据采集", phase="data")
fc.process("数据预处理", phase="data")
fc.decision("数据质量检查", phase="check")
fc.process("模型训练", phase="analysis")
fc.process("模型评估", phase="analysis")
fc.io_output("结果输出", phase="result")
fc.end("结束")

# 连接节点（默认无箭头，与论文模板一致）
fc.connect_all()

# 生成文件
fc.save()
print(f"✅ 流程图已生成: research_flow.svg")
```

### 高级用法（带分支和回环）

```python
from templates.svg_flowchart import FlowchartBuilder

fc = FlowchartBuilder("complex_flow.svg", title="机器学习实验流程")

n1 = fc.start("开始")
n2 = fc.io_input("数据集加载", phase="data")
n3 = fc.process("训练集/验证集划分", phase="data")
n4 = fc.process("特征工程", phase="preprocess")
n5 = fc.decision("特征是否充分？", phase="check")
n6 = fc.process("模型选择\n(CNN/Transformer)", phase="analysis")
n7 = fc.process("超参数调优", phase="analysis")
n8 = fc.decision("性能达标？", phase="check")
n9 = fc.subprocess("交叉验证", phase="verify")
n10 = fc.io_output("实验报告", phase="result")
n11 = fc.end("结束")

# 自定义连线（默认无箭头；style="dashed" 表示回环）
fc.connect(n1, n2)
fc.connect(n2, n3)
fc.connect(n3, n4)
fc.connect(n4, n5)
fc.connect(n5, n6, label="是")
fc.connect(n5, n4, label="否", style="dashed")  # 回环
fc.connect(n6, n7)
fc.connect(n7, n8)
fc.connect(n8, n9, label="否")
fc.connect(n8, n10, label="是")
fc.connect(n9, n7, label="调整", style="dashed")
fc.connect(n10, n11)

fc.save()
```

### VSDX 输出（Visio COM）

```python
from templates.visio_com import VisioFlowchart

# with_arrows=False 与论文模板对齐（无箭头）
vf = VisioFlowchart("research_flow.vsdx",
                    title="实验流程",
                    with_arrows=False)

vf.add_start("开始")
vf.add_process("数据采集", phase="data")
vf.add_process("模型训练", phase="analysis")
vf.add_decision("结果验证", phase="check")
vf.add_end("结束")

vf.auto_connect()
vf.save()
```

### PPTX 输出（PowerPoint 备选）

```python
from templates.pptx_flowchart import PptxFlowchart

fc = PptxFlowchart("research_flow.pptx",
                   title="实验流程",
                   with_arrows=False)  # 模板无箭头

fc.add_start("开始")
fc.add_process("数据采集", phase="data")
fc.add_process("模型训练", phase="analysis")
fc.add_end("结束")

fc.auto_connect()
fc.save()
```

## 字体与字号细节

模板使用 **Times New Roman** 作为西文字体、**SimSun（宋体）** 作为中文字体。所有生成器通过以下方式设置：

### SVG
```python
FONT_FAMILY = "'Times New Roman', 'SimSun', '宋体', serif"
```

### Visio COM
```python
shape.CellsU("Char.Font").FormulaU = '"Times New Roman"'   # 西文
shape.CellsU("Char.Font").FormulaU = '"SimSun"'            # 中文
shape.CellsU("Char.Size").FormulaU = "10pt"
```

### PPTX
通过 XML 直接写入 `eastAsia` 字体：
```xml
<a:rPr>
  <a:latin typeface="Times New Roman"/>
  <a:ea typeface="SimSun"/>
</a:rPr>
```

## 默认模板（VSDX 输出）

所有 vsdx 输出默认基于论文模板：

```
templates/default_template.vsdx
```

该模板复制自 `C:\Users\27031\.claude\skills\visio-scientific-flowchart\论文.vsdx`，包含完整部件：

- `visio/masters/masters.xml` + `master1.xml` + `master2.xml`（Process 流程 / Dynamic connector 动态连接线）
- `visio/document.xml`（DocumentSettings + StyleSheets + Colors + FaceNames）
- `visio/pages/pages.xml` + `page1.xml`（A4 纵向 8.27 × 11.69 in）
- `docProps/{app,core,custom}.xml` + `thumbnail.emf`

**生成策略**：复制整个 zip，仅替换 `visio/pages/page1.xml` 的 Shapes 内容。新 Shape 引用 `Master="2"`（Process）继承模板样式。

### 用法（基于默认模板的精简写法）

```python
import os, zipfile

TPL = os.path.join(os.path.dirname(__file__), "templates", "default_template.vsdx")
OUT = "output.vsdx"

# 构造新的 page1.xml（参考 gen_xuzhou_arch.py）
new_page1 = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' \
            '<PageContents xmlns="http://schemas.microsoft.com/office/visio/2012/main" ' \
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" ' \
            'xml:space="preserve"><Shapes>' \
            '<Shape ID="1" NameU="Process" Name="流程" Type="Shape" Master="2">' \
            '<Cell N="PinX" V="4.13"/><Cell N="PinY" V="9.5"/>' \
            '<Cell N="Width" V="3.0"/><Cell N="Height" V="0.46"/>' \
            '<Cell N="LocPinX" V="1.5" F="Inh"/><Cell N="LocPinY" V="0.23" F="Inh"/>' \
            '<Cell N="LayerMember" V="0"/>' \
            '<Cell N="TxtPinX" V="1.5" F="Inh"/><Cell N="TxtPinY" V="0.23" F="Inh"/>' \
            '<Cell N="TxtWidth" V="3.0" F="Inh"/><Cell N="TxtHeight" V="0.46" F="Inh"/>' \
            '<Cell N="TxtLocPinX" V="1.5" F="Inh"/><Cell N="TxtLocPinY" V="0.23" F="Inh"/>' \
            '<Section N="Character"><Row IX="0">' \
            '<Cell N="Font" V="Times New Roman"/>' \
            '<Cell N="Size" V="0.1388888888888889" U="PT"/>' \
            '<Cell N="ComplexScriptFont" V="Times New Roman"/>' \
            '</Row></Section>' \
            '<Text><cp IX="0"/>开始</Text>' \
            '</Shape>' \
            '</Shapes><Connects/></PageContents>'

tmp = OUT + ".tmp"
with zipfile.ZipFile(TPL, "r") as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
    for item in zin.infolist():
        data = new_page1 if item.filename == "visio/pages/page1.xml" else zin.read(item.filename)
        zout.writestr(item, data)
os.replace(tmp, OUT)
```

### 模板来源

`论文.vsdx` 是用户论文项目中的标准模板，含 Process / Dynamic connector 两种 master。修改默认模板后，所有后续 vsdx 输出自动继承新样式。

## 连接线（无箭头）

**论文.vsdx 模板的所有连接线 `EndArrow=0`，即不带箭头。** 这是与模板严格对齐的关键点。

如需在某些图（如软件流程图）中带箭头，可在创建生成器时设置：

```python
fc = FlowchartBuilder("flow.svg", with_arrows=True)
vf = VisioFlowchart("flow.vsdx", with_arrows=True)
fc = PptxFlowchart("flow.pptx", with_arrows=True)
```

或在单条连线级别：
```python
fc.connect(n1, n2, with_arrow=True)
```

## 统一布局规范（vsdx 严格标准）

所有 vsdx 输出（基于 `gen_xuzhou_arch.py` 类生成器）必须遵循以下四大规范：

### 规范 1：边框文本内边距

| 项 | 比例 | 说明 |
|----|----|----|
| 水平留白（左/右） | **0W** | 文字块宽 = 1.00W（占满） |
| 垂直留白（上/下） | **0H** | 文字块高 = 1.00H（占满） |
| 文字位置 | **正中心** | TxtPin = 形状 Pin，文字块锚点居中 |
| 占框面积 | **100%（1.00 × 1.00）** | 留白 = 0% |

实现：
```xml
<!-- 统一文字居中+自适应留白逻辑 -->
<Cell N="TxtPinX" V="Width*0.5"/>
<Cell N="TxtPinY" V="Height*0.5"/>
<!-- 水平0留白，文字宽1.0W -->
<Cell N="TxtWidth" V="Width*1.0"/>
<!-- 垂直0留白，文字高1.0H -->
<Cell N="TxtHeight" V="Height*1.0"/>
<Cell N="TxtLocPinX" V="TxtWidth*0.5"/>
<Cell N="TxtLocPinY" V="TxtHeight*0.5"/>
```

### 规范 2：垂直连接线长度（硬件架构）

上下两个矩形框之间的垂直直线距离（线段端点距离）= **0.8H**（固定值）

```python
CONN_LEN = 0.8 * NODE_H  # 对 NODE_H=0.6 的方框，连接线 = 0.48 in
```

### 规范 3：流程箭头长度（算法流程图）

相邻两个算法矩形之间，箭头总长度 = **0.6H**，**均分三段 0.2H**：

```
┌──────────┐
│   上矩形 │  ← NODE_H
└──┬───────┘
   │ ← 0.2H 短线
   ▼
  ▲▲▲        ← 0.2H 实心三角
   ▼
   │ ← 0.2H 短线
   ┴
┌──────────┐
│   下矩形 │
└──────────┘
```

实现见 `proc_arrow_shape()` 函数：两段短线 + 一个填充三角形，三段均分 0.2H 长度。

### 规范 4：全局统一线宽

全图所有矩形边框、连接线、箭头轮廓使用**同一线宽**。当前对齐论文模板 StyleSheet 8/9：

```python
LINE_WEIGHT_PT = 0.003333333333333333  # 0.24 pt
```

流程方框、连接段、流程箭头三角形全部使用此值，全图无粗/细线区分。

## 节点尺寸与间距

| 参数 | 默认值 | 说明 |
|------|--------|------|
| 主流程节点 | 108 × 33 px（1.496×0.46 in） | 论文模板原值 |
| 子流程节点 | 99 × 14 px（1.378×0.2 in） | 论文模板原值 |
| 注释节点 | 70 × 14 px（0.6-0.9×0.2 in） | 论文模板原值 |
| 起止节点 | 90 × 28 px | 默认配置 |
| 判断节点 | 100 × 60 px | ISO 5807 菱形 |
| 水平间距 | 30 px | 节点之间 |
| 垂直间距 | 18 px | 紧凑，匹配模板 |
| 节点字号 | 10pt | 模板默认 |
| 标题字号 | 14pt | 模板默认 |

## Common Pitfalls

1. **SVG 中文显示问题**：确保目标系统有中文字体（SimSun/宋体）。SVG 使用 `font-family: 'Times New Roman', 'SimSun', '宋体', serif`。

2. **VSDX 需要 Visio 已安装**：COM 自动化需要 Visio 桌面版。Office 365 网页版不支持。如未安装 Visio，使用 SVG 或 PPTX 输出。

3. **菱形判断节点文字溢出**：判断节点文字建议不超过 8 个汉字。过长会导致文字溢出菱形边界。用换行符 `\n` 分行。

4. **回环连线布局**：从下方节点连回上方节点时，SVG 需要手动调整路径。使用 `style="dashed"` 区分回环连线。

5. **论文投稿分辨率**：SVG 是矢量格式，无分辨率问题。但如果期刊要求位图，用浏览器截图或 Inkscape 导出 300dpi PNG。

6. **Word 中插入 SVG**：Word 2016+ 支持直接插入 SVG。如果期刊要求 EMF/WMF，用 Inkscape 转换。

7. **PPTX 流程图编辑性**：python-pptx 生成的是形状（shapes），不是 SmartArt。在 PowerPoint 中可以手动移动和修改。

8. **中文字体显示为方框**：如果打开生成的 SVG/PPTX 发现中文显示为方框，说明系统未安装 SimSun 字体。可安装 SimSun 或在 SVG 中将字体改为系统中已有的中文字体（如 `Microsoft YaHei`、`Noto Sans CJK SC`）。

## Verification Checklist

- [ ] 所有节点都有明确的文字标签
- [ ] 字体使用 Times New Roman + SimSun（中文）
- [ ] 节点字号为 10pt
- [ ] 判断节点有"是/否"分支标签
- [ ] 连线方向一致（自上而下或自左而右）
- [ ] 回环连线使用虚线区分
- [ ] **连接线无箭头**（与论文模板对齐）
- [ ] 节点边框为细黑线（1pt）
- [ ] 节点填充为白色
- [ ] 流程图有标题（14pt 加粗）
- [ ] SVG 在浏览器中打开正常显示
- [ ] 中文字符正常渲染（无方框）
- [ ] 节点文字不溢出边界

---

## 🆕 自然语言解析（v1.3.0）

> 解决用户原话反馈："理解不了箭头指向、visio 图基本元素对应的含义，没办法把自然语言自动转化为符合标准的流程图"。

### 三步上手

```python
# 第 1 步：导入（注意路径）
import sys; sys.path.insert(0, "<skill 根目录>/templates")
from natural_language_parser import parse
from svg_flowchart import FlowchartBuilder

# 第 2 步：把自然语言描述丢给 parse()
spec = parse("""
用户登录流程：
开始 → 输入用户名密码 → 校验信息 →[是] 进入首页 → 结束
""")

# 第 3 步：spec 直接喂给生成器（无需手动逐节点连线）
FlowchartBuilder.from_spec(spec, "登录流程.svg").save()
```

或一站式（更短）：

```python
FlowchartBuilder.from_description(
    "开始 → 输入 → 校验 →[否] 提示 → 重新输入（回流到输入）",
    "登录流程.svg",
).save()
```

### 解析器三大能力（对应用户痛点）

#### ① 节点语义识别（解决「visio 图基本元素对应的含义」）

根据节点文字里的关键词，自动判定它该用哪种 ISO 5807 符号：

| 节点文字含… | 自动判定为 | 渲染符号 |
|-----------|----------|---------|
| 开始 / 启动 / Start / 入口 | `terminal_start` | 起止矩形 |
| 结束 / 终止 / End | `terminal_end` | 起止矩形 |
| 判断 / 是否 / 检查 / 验证 / IF / Decision | `decision` | 菱形 |
| 输入 / 读取 / 采集 / 加载 / Input | `io_input` | 平行四边形 |
| 输出 / 导出 / 打印 / 输出 / Result | `io_output` | 平行四边形 |
| 数据库 / 存储 / 保存 / DB | `database` | 圆柱体 |
| 子流程 / 调用 / Subprocess | `subprocess` | 双线矩形 |
| 其它 | `process`（默认） | 直角矩形 |

#### ② 箭头方向识别（解决「理解不了箭头指向」）

支持多种箭头写法：

```python
# 箭头符号
"开始 → 输入 → 校验 → 首页"
"开始 -> 输入 -> 校验 -> 首页"
"开始 => 输入 => 校验 => 首页"
"开始 >> 输入 >> 校验 >> 首页"

# 中文连接词
"开始 然后 输入 接着 校验 之后 首页"
"开始 流向 输入 到 校验 再 首页"

# 内联分支
"校验 是：通过；否：提示错误"
```

#### ③ 分支标注 + 回环识别

```python
# 分支标注（自动转边 label）
"校验 →[是] 通过 → 结束"
"校验 →(否) 提示错误 → 重新输入"
"校验 →Y/N: 通过/重试"

# 回环（自动转 style=dashed + is_loopback=True）
"提示错误 → 重新输入（回流到输入）"
"校验失败 → 重新校验"
"性能不达标 → 重新训练（回流到模型训练）"
```

### 三种描述风格（自动识别，无需手动指定）

#### 风格 A：箭头链式（一行串起来）

```
用户登录流程：
开始 → 输入用户名密码 → 校验信息 →[是] 进入首页 → 结束
```

#### 风格 B：编号列表（最常用，逐行写）

```
1. 开始
2. 数据采集
3. 数据预处理
4. 特征工程
5. 特征是否充分，是：进入模型训练；否：返回特征工程
6. 模型训练
7. 模型评估
8. 性能是否达标，是：输出结果；否：返回模型训练
9. 输出结果
10. 结束
```

#### 风格 C：YAML 缩进（结构最清晰）

```
研究流程:
  开始:
    数据采集:
      数据预处理:
        数据质量是否合格:
          是: 模型训练
          否: 重新采集
        模型训练:
          模型评估:
            性能是否达标:
              是: 输出结果
              否: 重新训练
```

### 数据结构（解析器↔生成器契约）

`templates/dsl_spec.py` 定义三个 dataclass：

```python
from dsl_spec import DiagramSpec, NodeSpec, EdgeSpec

@dataclass
class NodeSpec:
    text: str                       # 节点显示文字（兼做身份标识）
    kind: str = "process"           # 节点类型（自动推断）
    phase: str = ""                 # 阶段标签（自动推断）
    note: str = ""

@dataclass
class EdgeSpec:
    src_text: str                   # 起点节点文字
    dst_text: str                   # 终点节点文字
    label: str = ""                 # 分支标注：是/否/Y/N
    style: str = "solid"            # solid | dashed | dotted
    is_loopback: bool = False       # 是否为回环（自动推断）

@dataclass
class DiagramSpec:
    title: str = ""
    diagram_type: str = "flowchart" # flowchart | architecture | mixed
    direction: str = "vertical"
    with_arrows: bool = False       # 默认 False，对齐论文模板
    nodes: List[NodeSpec]
    edges: List[EdgeSpec]
    warnings: List[str]

    def pretty(self) -> str:        # 人类可读摘要
    def validate(self) -> List[str] # 一致性校验（节点缺失等）
    def to_dict(self) -> dict       # 序列化
```

### 端到端 demo

`gen_from_natural_language.py` 一键跑通三种风格：

```bash
cd <skill 根目录>
python gen_from_natural_language.py
# 生成：demo_arrow.svg / demo_numbered.svg / demo_yaml.svg
```

每个 demo 都会先打印 `spec.pretty()` 让你看清解析结果，再生成 SVG。

### 高级用法

```python
spec = parse(text)

# 检查解析结果
print(spec.pretty())
print("警告:", spec.validate())

# 自定义渲染参数
FlowchartBuilder.from_spec(
    spec, "out.svg",
    direction="horizontal",   # 横向排布
    node_width=120,           # 节点宽 120px
    v_gap=30,                 # 垂直间距
).save()
```

### 局限与避坑

1. **YAML 风格依赖缩进表达层级**：缩进层级与"流程主线"不完全等价时，可能产生额外连线。建议先用风格 B（编号列表）描述主干，再用 `connect()` 单独画分支。
2. **同名节点自动合并**：「重新输入」出现多次会被视为同一节点，回环边直接指向它。
3. **未识别关键词的节点**：默认当 `process` 处理。如需特殊形状，直接构造 `NodeSpec(kind="database", ...)` 后传给 `from_spec()`。
4. **解析器会自动补齐缺失的"开始/结束"节点**：若你的输入没有起止，会自动加上（并在 warnings 里说明）。

---

## 🆕 Markdown 中间产物（v1.5.0）

> 解决用户原话："先根据语义生成内容，内容是中间产物，可用 md 格式；再根据内容生成 visio"。

### 三步上手

```python
# 第 1 步：自然语言 → DiagramSpec → .md（持久化中间产物）
from natural_language_parser import parse
spec = parse("开始 → 输入 → 校验 → 首页 → 结束")
with open("流程.md", "w", encoding="utf-8") as f:
    f.write(spec.to_markdown())

# 第 2 步：人手编辑 .md（修改节点、加分支、改类型…）
# （直接用编辑器打开修改，或 git diff 评审）

# 第 3 步：从 .md 一键生成三种格式
from markdown_parser import load_markdown
from svg_flowchart import FlowchartBuilder
from visio_com import VisioFlowchart      # Windows + Visio
from pptx_flowchart import PptxFlowchart

spec2 = load_markdown("流程.md")
FlowchartBuilder.from_spec(spec2, "流程.svg").save()
VisioFlowchart.from_spec(spec2, "流程.vsdx").save()
PptxFlowchart.from_spec(spec2, "流程.pptx").save()
```

### Markdown 格式契约（v1.5.0）

```markdown
# 流程图标题

> 类型: flowchart | architecture | mixed
> 方向: vertical | horizontal
> 箭头: true | false

## 节点

| 文字 | 类型 | 阶段 | 备注 |
| --- | --- | --- | --- |
| 开始 | 开始 |   |   |
| 输入用户名密码 | 输入 | data |   |
| 校验信息 | 判断 | check |   |
| 提示错误 | 处理 |   |   |
| 结束 | 结束 |   |   |

## 连线

- 开始 → 输入用户名密码
- 输入用户名密码 → 校验信息
- 校验信息 → 结束 `[是]`
- 校验信息 → 提示错误 `[否, style=dashed, loopback=true]`
```

**字段规则**：

| 字段 | 缺省行为 |
|------|----------|
| 类型 / 阶段 留空 | 调用 `_infer_node_kind` / `_infer_phase` 推断 |
| 连线反引号缺省 | 无 label / style=solid / loopback=false |
| 节点按 `text` 去重 | 同 text 取首次并 warning |
| 边 src/dst 不存在 | 跳过该边并 warning（不重建起止） |

**类型别名（写入用中文、读取双向兼容）**：

| 中文 | 英文 | → NODE_KIND_* |
|------|------|----------------|
| 开始 | start / begin | `terminal_start` |
| 结束 | end / exit | `terminal_end` |
| 处理 | process / step | `process` |
| 判断 | decision / check | `decision` |
| 输入 | input / read | `io_input` |
| 输出 | output / result | `io_output` |
| 子流程 | subprocess | `subprocess` |
| 数据库 | database / db | `database` |
| 注释 | annotation / note | `annotation` |

**连线反引号语法**：

```markdown
- A → B                     # 最简
- A → B `[是]`               # 仅 label
- A → B `[否, style=dashed]` # label + style
- A → B `[style=dashed, loopback=true]`  # 回环虚线
```

### 公开 API

| 函数 | 位置 | 作用 |
|------|------|------|
| `DiagramSpec.to_markdown() -> str` | `templates/dsl_spec.py` | spec → md 文本 |
| `parse_markdown(text: str) -> DiagramSpec` | `templates/markdown_parser.py` | md 文本 → spec |
| `load_markdown(path: str) -> DiagramSpec` | `templates/markdown_parser.py` | md 文件 → spec |
| `FlowchartBuilder.from_markdown(path, filepath)` | `templates/svg_flowchart.py` | md → SVG |
| `VisioFlowchart.from_spec(spec, filepath)` | `templates/visio_com.py` | spec → VSDX |
| `PptxFlowchart.from_spec(spec, filepath)` | `templates/pptx_flowchart.py` | spec → PPTX |

### 端到端 demo

```bash
cd C:\Users\27031\.claude\skills\visio-scientific-flowchart
python gen_from_markdown.py
```

输出 4 份文件 + 控制台打印 round-trip 一致性报告：
- `demo_login.md`（中间产物，可人手编辑）
- `demo_login.svg`（一站式生成）
- `demo_login.vsdx`（仅 Windows + Visio 环境）
- `demo_login.pptx`（依赖 python-pptx）

### 局限与避坑

1. **md 解析不补起止**：`parse()` 会自动补"开始/结束"，但 `parse_markdown()` 不补（尊重用户删减的意图）。
2. **同名节点去重**：md 写两行同名节点 → 取首次 + warning。
3. **回环判断**：md 里要写显式 `loopback=true` 或让解析器自动识别"重新/回流到"等关键词。
4. **连线属性顺序**：反引号内属性顺序不影响解析，但建议 `label, style, loopback` 习惯顺序。
5. **不写 warnings 到 md**：`to_markdown()` 不输出 warnings 段（避免 round-trip 噪声叠加）。
6. **to_markdown() 类型名归一为中文**：与 NODE_KIND_KEYWORDS 对齐，读时双向兼容中英文别名。