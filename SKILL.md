---
name: visio-scientific-flowchart
description: 科研论文级流程图 / 架构图生成器。输出与 default_template.vsdx 模板严格对齐（Times New Roman + SimSun、10pt 节点、9pt 标签、14pt 标题、0 留白文字、纯白填充黑色细线、无箭头连接、端点直连连线），支持 SVG / VSDX / PPTX 三种产物。**Claude 输出契约是统一 JSON IR**（见 templates/IR_CONTRACT.md），由 templates/ir_adapter.py 抹平 4 个生成器的 API 差异。
version: 3.0
tags: [scientific-flowchart, visio, vsdx, svg, pptx, paper-template, markdown-ir, natural-language, adapter-pattern]
---

# 科研流程图生成器 (Visio Scientific Flowchart)

生成符合科研规范的流程图，**输出样式与模板 `default_template.vsdx` 完全对齐**。
支持 4 种产物路径：SVG / VSDX（visio_xml 跨平台 + visio_com Windows）/ PPTX。

## 默认输出准则（v3.1 起）

**所有 `.vsdx` 输出默认走 `visio_com` 路径**（Windows + Visio + pywin32），原因：
- **论文模板保真度最高**：直接调用 Visio 模板 Master（`Start/End` 圆角起止、`Process`、`Decision` 菱形、`Data` 平行四边形、`Database` 圆柱等），与 `default_template.vsdx` 严格对齐
- **端点直连 + 中轴线对齐 + 紧凑布局** 全部由 Visio 自动路由保证，产物在 Visio 中可直接继续编辑

**跨平台 / 无 Visio 环境兜底**：调用 `to_vsdx_xml(ir, path)`，纯 Python 直写 XML，缺点是 `decision` / `io_input` / `io_output` / `subprocess` / `database` 等节点**自动降级为 `process` 矩形**，无箭头样式可能漂移。

| 入口 | 路径 | 何时用 |
|------|------|--------|
| `to_vsdx(ir, path)` | **visio_com**（默认） | Windows + Visio + pywin32 已就绪 |
| `to_vsdx_com(ir, path)` | visio_com | 同上，显式声明 |
| `to_vsdx_xml(ir, path)` | visio_xml（低阶 API） | 跨平台 / 无 Visio 环境兜底 |

## 行为基准准则（最高优先级）

**唯一权威基准**：Microsoft Visio 手工绘制的标准流程图

**含义**：
- 代码行为可能存在历史包袱或 bug；唯一的"对错"判定依据是 **Visio 中人工拖拽/绘制 connector 时会怎样**
- 当代码输出与手工绘制不一致时，**修复代码以匹配手工行为**，而不是反过来

### Connector 端点规则

任何 connector 必须同时满足：

1. **Begin/End 必须 Glue 到 Connection Point**（Section 7 的 Top/Bottom/Left/Right 之一）。
   不得退化为指向 `PinX`/`PinY`（形状中心）。
2. **形状中心 ≠ 边框连接点**：

   | 概念 | Visio cell | 含义 |
   |------|------------|------|
   | 形状中心 | `PinX`, `PinY` | 节点定位 |
   | 边框连接点 | `Connections.X{n}` / `Connections.Y{n}` | Section 7 4 个顶点 |
   | 边框绝对位置 | PinX/PinY + Width/Height 推算 | Top = (cx, cy+h/2), Bottom = (cx, cy-h/2) |

   PinX/PinY 用于节点定位；`Connections.X{n}/Y{n}` 用于 connector Glue 目标，**绝对不能混用**。
3. **节点 Port 不可以变化**：Connection Point 由节点 PinX/PinY + Width/Height 决定，
   不允许为适配 connector 而移动节点 Pin / 改尺寸。
4. **所有 connector 一律两点直线**（端点直连）。不做折线路由、不做 prototype 复用、
   不引入正交首末段约束。

`is_loopback=True` 仅保留"默认 `style="dashed"`"的视觉差异，**不触发任何特殊几何**。

## When to Use

- 科研论文中的研究方法流程图
- 实验步骤示意图
- 项目申报书中的技术路线图
- 论文答辩 PPT 中的流程说明
- 系统架构或数据流示意图

Don't use for: 纯软件架构图（用 `architecture-diagram`）、手绘风格图（用 `excalidraw`）、平面建筑图。

## 输出格式选择

| 场景 | 推荐格式 | 原因 |
|------|---------|------|
| 论文投稿（Word） | SVG | 矢量无损，Word 直接插入 |
| 论文投稿（LaTeX） | SVG | `\includesvg` 或转 PDF |
| 需要在 Visio 编辑 | **VSDX** | 原生格式；`to_vsdx()` 默认走 visio_com 拿真正 master（需 Windows + Visio + pywin32）。无 Visio 兜底请用 `to_vsdx_xml()` |
| 答辩 PPT | PPTX | 直接复制到演示文稿 |
| 通用分享 | SVG | 浏览器直接打开，无依赖 |

## 模板样式规范（default_template.vsdx 对齐 — 唯一权威表）

| 属性 | 值 | 说明 |
|------|-----|------|
| 西文字体 | **Times New Roman** | 模板 `Char.Font` |
| 中文字体 | **SimSun（宋体）** | 模板 AsianFont |
| 节点字号 | **10pt** | 模板 `Char.Size=0.13888...in` × 72 |
| 标题字号 | **14pt** | 流程图主标题 |
| 标签字号 | **9pt** | 连线标签 |
| 文字颜色 | **#000000 黑色** | |
| 边框颜色 | **#000000 黑色** | 细线 0.003333 in（≈ 0.24 pt，与 StyleSheet 8/9 对齐） |
| 填充色 | **白色 #FFFFFF** | |
| 主流程节点尺寸 | **1.5 × 0.5 in** | terminal / process / io / database 统一（visio_com 路径） |
| 子流程节点尺寸 | 1.378 × 0.2 in | 模板 ID=9-18 原值 |
| 注释节点尺寸 | 1.0 × 0.2 in | |
| 判断节点尺寸 | **2.0 × 0.8 in** | 菱形视觉需要 |
| 起止节点形状 | **圆角矩形**（ISO 5807 "stadium"） | visio_com 用 `Start/End`/`Terminator` master |
| 连线样式 | Dynamic connector（端点直连） | 无箭头（与模板 EndArrow=0 一致；可通过 `with_arrows=True` 启用） |
| 主流程节点垂直间距 | **0.6 in**（标准）/ **0.3 in**（紧凑） | 紧凑通过 IR `meta.spacing="compact"` 触发 |

### ISO 5807 标准符号

| 符号 | 形状 | IR kind | 用途 |
|------|------|---------|------|
| 处理 (Process) | 直角矩形 | `process` | 一般处理步骤（默认） |
| 判断 (Decision) | 菱形 | `decision` | 条件判断、分支 |
| 输入/输出 (I/O) | 平行四边形 | `io_input` / `io_output` | 数据输入输出 |
| 起止 (Terminal) | **圆角矩形** | `terminal_start` / `terminal_end` | 流程开始和结束 |
| 子流程 (Subprocess) | 双边框矩形 | `subprocess` | 调用子程序/子流程 |
| 注释 (Annotation) | 小矩形 | `annotation` | 补充说明 |
| 数据库 (Database) | 圆柱体 | `database` | 数据存储 |

> **降级**：`visio_xml` 不依赖 Visio master 形状库，`io_input` / `io_output` / `subprocess` / `database` 自动降级为 `process` 矩形。

## Adapter + JSON IR 架构

4 个 Generator 公开 API 风格各异（边参数类型 Node/整数/text 混用、`connect_all` vs `auto_connect`、`with_arrows` 默认不同、visio_xml 缺 IO/Subprocess/Database 便捷方法）。

为统一 Claude 输出契约，本 skill 定义 **JSON IR**：

```
Claude 对话 ──输出──► graph.json (IR)
                       │
                       ▼
              templates/ir_adapter.py
                  ├─ to_svg()       ──► FlowchartBuilder.from_spec()    ──► .svg
                  ├─ to_vsdx()      ──► VisioFlowchart.from_spec()       ──► .vsdx (默认 visio_com)
                  ├─ to_vsdx_com()  ──► VisioFlowchart.from_spec()       ──► .vsdx (同上，显式)
                  ├─ to_vsdx_xml()  ──► VisioXmlFlowchart.from_spec()    ──► .vsdx (低阶，跨平台兜底)
                  └─ to_pptx()      ──► PptxFlowchart.from_spec()       ──► .pptx
```

**关键不变量**：所有 Generator 源代码 **零修改**。Adapter 内部统一走 `IR → DiagramSpec → Generator.from_spec()` 路径，架构图分层用 `node.position` 覆盖。

**契约文档**：
- 机器可读：`templates/ir_schema.json`（JSON Schema）
- 人类可读：`templates/IR_CONTRACT.md`（含最小示例 + 架构图示例）

### JSON IR 字段（最小可用）

```jsonc
{
  "meta": {                              // 全局元数据（可省略）
    "title":        "string",            // 图标题，默认 ""
    "diagram_type": "flowchart|architecture|mixed",   // 默认 flowchart
    "direction":    "vertical|horizontal",            // 默认 vertical
    "with_arrows":  false,               // 默认 false（对齐论文模板无箭头）
    "spacing":      "default|compact"    // 节点垂直间距（默认 0.6 / 紧凑 0.3 in）
  },
  "nodes": [
    {
      "text":  "string",                 // 节点文字（边引用基准，必填）
      "kind":  "枚举",                   // 见上方表格（必填）
      "phase": "data|preprocess|analysis|check|verify|result|''",  // 可选
      "position": {"x":1.0,"y":8.0,"w":0.9,"h":0.35}  // 可选：架构图分层用
    }
  ],
  "edges": [
    {
      "src":         "string",           // 起点 text（必填）
      "dst":         "string",           // 终点 text（必填）
      "label":       "string",           // 标注（菱形分支建议 是/否）
      "style":       "solid|dashed|dotted",  // 默认 solid
      "is_loopback": false               // 回环边（影响默认 style）
    }
  ]
}
```

完整字段定义见 `templates/IR_CONTRACT.md`。

## 流程图绘制规范

### 一、图纸类型自动识别

通过用户输入关键词识别：

| 用户输入关键词 | 识别类型 | 符号规则 |
|---------------|---------|---------|
| 流程图 / 登录流程 / 实验流程 / 算法流程 / 业务流程 | **flowchart** | ISO 5807 全套 |
| 架构 / 硬件 / 分层 / 设备 / 系统结构 / 网络拓扑 / 部署图 | **architecture** | 纯 Process 矩形 + Annotation 标注通信链路 |
| （默认，未命中） | **flowchart** | 默认按 flowchart 处理 |

### 二、flowchart 自动纠错

1. **「否」分支回流规则**：Decision 的「否」分支若涉及循环，**强制回流至输入步骤**节点
2. **主流程方向**：强制自上而下（top-to-bottom）
3. **终止逻辑分离**：成功 → 输出 → 结束；失败 → 提示 → 重新输入 → 回流输入
4. **是/否标注**：菱形两条分支**必须**带「是/否」标注，固定放在连线侧置位置
5. **回环连线虚线**：回环自动应用 `style="dashed"`

### 三、统一图形符号适配

- **flowchart**：ISO 5807 全套（见上方表格）
- **architecture**：全部 `process` 矩形 + `annotation` 标注通信链路；设备间连线**固定垂直**；默认 `with_arrows=False`

### 四、全局尺寸、留白、比例

#### 4.1 框内文本留白

| 项 | 比例 | 说明 |
|----|----|----|
| 水平留白 | **0W** | 文字块宽 = 1.00W |
| 垂直留白 | **0H** | 文字块高 = 1.00H |
| 文字位置 | 正中心 | TxtPin = 形状 Pin |
| 占框面积 | **100%** | 留白 = 0% |

#### 4.2 全局线宽

```python
LINE_WEIGHT_IN = 0.003333333333333333  # 0.24 pt，与论文模板 StyleSheet 8/9 对齐
```

#### 4.3 缩小版架构图（架构图分层必读）

节点密集的架构图（如 B/S 三层）可整体减半，三条规范强制绑定：

| 项目 | 标准版 | 缩小版 |
|------|-------|-------|
| 节点 | 1.5 × 0.5 in | **0.9 × 0.35 in** |
| 水平连线 | 0.6 in | **0.45 in** |
| 垂直连线 | 1.4 in | **1.0 in** |

> 节点尺寸与连线长度必须**同步减半**——单独改节点或单独改连线都会破坏视觉平衡。

#### 4.4 标签透明不遮挡线段

所有 Label 必须 `NoFill=1 + NoLine=1`（v1.4.0 起）：不填充矩形内部、不绘制边框，对箭头/连接线零遮挡。标签中心距连线 ≥ 0.3 in。

#### 4.5 紧凑布局

针对 4 节点级别的简单流程图，IR `meta.spacing="compact"` 触发**垂直间距减半**（0.6 → 0.3 in）。

约束：
- **仅对未指定 `position` 的节点生效**——架构图分层优先
- **仅 `direction=vertical` 的流程图**——horizontal 不变
- **不修改 Generator 源代码**——由 IR Adapter 手动重排 y 坐标

#### 4.6 连接点定位抽象层

v1 时代 4 个 Generator 各自实现"连接点几何"，互不一致（visio_com 字符串 API 不支持、visio_xml 按 kind 重算、svg 不区分菱形/矩形、pptx 硬编码"src 底中 → dst 顶中"）。

**当前架构**：所有 backend 的连接点定位统一走 `get_connection_point(shape, vertex, *, other, backend)`，由 `templates/connection_point.py` 的 4 个 Resolver 单点实现：

| 后端 | Resolver | 职责 |
|------|----------|------|
| Visio COM | `VisioComResolver` | 读 Section 7 + GlueTo CellsSRC(7, row, 0) |
| visio_xml | `VisioXmlResolver` | 按 kind 选 4 顶点（菱形）或 bbox 边中点（矩形），Y 轴向上 |
| SVG | `SvgResolver` | bbox 边中点（像素单位 + 软阈值 0.3），Y 轴向下 |
| PowerPoint | `PptxResolver` | bbox 边中点（EMU 单位），Y 轴向下 |

`auto` 推断语义：
- `|dy| >= |dx|` → 垂直方向（按 dy 符号选 Top/Bottom）
- 否则水平方向（按 dx 符号选 Left/Right）

#### 4.7 中轴线对齐

垂直流程图所有节点（无论宽度：起止 1.5 / 矩形 1.5 / 菱形 2.0 / 注释 1.0）必须共享同一中轴 X = `page_w / 2`。

实现要点（仅 visio_com 路径生效）：
- `visio_com._add_shape` 用 `_column_cx` 哨兵变量锁定首节点 cx = `page_w / 2`
- 后续节点 `x = _column_cx - w / 2`，传给 `Drop()` 的是 `_column_cx`（不是 `x + w/2`）
- 保证所有节点中心 X 恒等于中轴，菱形不会视觉右偏

### 五、连接器与布局（端点直连）

所有 generator 的 connector 走**端点直连**（两点直线）：

| 生成器 | 实现 | 几何形态 |
|--------|------|---------|
| SVG | `_edge_path()` 单行 `M{sx},{sy} L{ex},{ey}` | 两点直线 |
| PPTX | `MSO_CONNECTOR.STRAIGHT` | 单条直线 |
| VSDX (visio_xml) | MoveTo + LineTo 直线 | 两点直线 |
| VSDX (visio_com) | `GlueTo` / `FormulaU` 写 BeginX/BeginY → EndX/EndY | 两点直线 |

回环边（loopback）通过 `style="dashed"`（虚线）与主流程实线区分，几何形态与其他边一致。

### 六、输出校验自检逻辑

每次生成前自动校验：

| 校验项 | 规则 | 失败处理 |
|-------|------|---------|
| 字体 | 西文 Times New Roman、中文 SimSun | 不匹配 → 强制覆盖 |
| 字号 | 节点 10pt / 标签 9pt / 标题 14pt | 不匹配 → 强制覆盖 |
| 颜色 | 文字 #000000、边框 #000000、填充 #FFFFFF | 不匹配 → 强制覆盖 |
| 边框线宽 | 0.003333 in | 不匹配 → 强制覆盖 |
| 分支标注 | 菱形判断两条分支必标「是/否」 | 缺失 → 自动补全 |
| 回环连线 | 循环连线 `style="dashed"` | 不符 → 强制虚线 |
| 文本留白 | 0W / 0H，文字占框 100% | 不符 → 重写 TxtPin |
| 中轴线对齐 | 垂直流程图所有节点 cx = page_w/2 | 违反 → 重新 Drop |
| 起止节点 | ISO 5807 圆角矩形（visio_com 路径） | 缺失 → master fallback |
| 中文字体渲染 | 系统是否安装 SimSun | 未安装 → 警告 |

## 快速开始

### 安装依赖

```bash
# SVG 输出（无第三方依赖）
# VSDX 输出（visio_xml 直写，无需 Visio）
pip install python-pptx
# VSDX 输出（visio_com 高级模式，需 Windows + Visio）
pip install pywin32
```

### 推荐方式：从 JSON IR 渲染

```python
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "templates"))
from ir_adapter import to_svg, to_vsdx, to_pptx

ir = {
    "meta": {"title": "实验流程", "with_arrows": False},
    "nodes": [
        {"text": "开始",     "kind": "terminal_start"},
        {"text": "数据采集", "kind": "process", "phase": "data"},
        {"text": "结束",     "kind": "terminal_end"},
    ],
    "edges": [
        {"src": "开始", "dst": "数据采集"},
        {"src": "数据采集", "dst": "结束"},
    ],
}

to_svg(ir,  "out.svg").save()
to_vsdx(ir, "out.vsdx").save()    # 默认走 visio_com
to_pptx(ir, "out.pptx").save()
```

### 高级方式：直接用 Generator API

```python
from svg_flowchart import FlowchartBuilder
from visio_xml import VisioXmlFlowchart
from pptx_flowchart import PptxFlowchart

# SVG
fc = FlowchartBuilder("out.svg", title="实验流程", with_arrows=False)
fc.start("开始"); fc.process("数据采集", phase="data"); fc.end("结束")
fc.connect_all(); fc.save()

# VSDX（纯 Python）
fc = VisioXmlFlowchart("out.vsdx", title="实验流程", with_arrows=False)
fc.add_node("开始", kind="terminal")
fc.add_node("数据采集", kind="process", phase="data")
fc.add_node("结束", kind="terminal")
fc.add_edge("开始", "数据采集"); fc.add_edge("数据采集", "结束")
fc.save()
```

### 架构图示例（带 position 覆盖）

```python
ir = {
    "meta": {"title": "B/S 三层架构"},
    "nodes": [
        {"text": "学生",       "kind": "process",
         "position": {"x": 1.0, "y": 8.0, "w": 0.9, "h": 0.35}},
        {"text": "Web 前端",   "kind": "process",
         "position": {"x": 3.0, "y": 8.0, "w": 0.9, "h": 0.35}},
        {"text": "业务服务器", "kind": "process",
         "position": {"x": 3.0, "y": 5.5, "w": 0.9, "h": 0.35}},
        {"text": "课程数据库", "kind": "process",
         "position": {"x": 5.0, "y": 3.5, "w": 0.9, "h": 0.35}},
    ],
    "edges": [
        {"src": "学生",       "dst": "Web 前端",   "label": "查询"},
        {"src": "Web 前端",   "dst": "业务服务器", "label": "请求"},
        {"src": "业务服务器", "dst": "课程数据库", "label": "读写"},
    ],
}
to_vsdx(ir, "arch.vsdx").save()
```

## 数据驱动入口

### 自然语言 → DiagramSpec

```python
from natural_language_parser import parse

# 3 种风格自动识别
spec1 = parse("开始 → 输入 → 校验 →[否] 提示 → 重新输入（回流到输入）")
spec2 = parse("1. 开始\n2. 输入\n3. 校验，是：通过；否：提示错误")
spec3 = parse("开始:\n  输入:\n    校验:\n      是: 通过\n      否: 提示错误")
```

### Markdown → DiagramSpec

```python
from markdown_parser import load_markdown
spec = load_markdown("flowchart.md")
# spec.to_markdown() 序列化回 .md（双向编辑）
```

### DiagramSpec ↔ IR 互转

```python
from ir_adapter import _ir_to_spec
from dsl_spec import DiagramSpec

spec = _ir_to_spec(ir_dict)   # IR → spec
ir = spec.to_dict()           # spec → IR
```

## 公共 API 索引

### 4 个 Generator（源代码均不动）

| 模块 | 类 | 默认 `with_arrows` | 边参数类型 | 自动连方法 |
|------|----|-------------------|-----------|----------|
| `templates/svg_flowchart.py` | `FlowchartBuilder` | False | Node 对象 | `connect_all()` |
| `templates/visio_xml.py` | `VisioXmlFlowchart` | **True** | text 字符串 | `auto_connect()` |
| `templates/visio_com.py` | `VisioFlowchart` | False | 整数索引 | `auto_connect()` |
| `templates/pptx_flowchart.py` | `PptxFlowchart` | False | 整数索引 | `auto_connect()` |

均提供 `from_spec(spec, filepath, **kwargs)` classmethod 支持 spec 输入 + `node_positions` 覆盖（**注意**：`visio_xml.from_spec` 不支持 `node_positions`，由 Adapter 在 `to_vsdx_xml` 内手动绕过）。

### Adapter

```python
from templates.ir_adapter import to_svg, to_vsdx_xml, to_vsdx_com, to_pptx, to_vsdx
```

| 函数 | 产物 | 后端 Generator | 备注 |
|------|------|---------------|------|
| `to_svg(ir, filepath)` | .svg | svg_flowchart | 通用矢量 |
| **`to_vsdx(ir, filepath)`** | .vsdx | **visio_com** | **v3.1 起默认入口**（Windows + Visio + pywin32） |
| `to_vsdx_com(ir, filepath)` | .vsdx | visio_com | 同上，显式声明 |
| `to_vsdx_xml(ir, filepath)` | .vsdx | visio_xml | **低阶 API**，仅供无 Visio / 跨平台环境兜底 |
| `to_pptx(ir, filepath)` | .pptx | pptx_flowchart | |

### 上游数据结构

```python
from dsl_spec import (
    DiagramSpec, NodeSpec, EdgeSpec,
    NODE_KIND_START, NODE_KIND_END, NODE_KIND_PROCESS,
    NODE_KIND_DECISION, NODE_KIND_IO_INPUT, NODE_KIND_IO_OUTPUT,
    NODE_KIND_SUBPROCESS, NODE_KIND_DATABASE, NODE_KIND_ANNOTATION,
)
```

## Demo 入口（`gen_demo.py`）

```bash
python gen_demo.py --list                              # 列出 4 个 demo 场景
python gen_demo.py login --format svg|vsdx|pptx        # 单场景指定格式
python gen_demo.py all --format svg|vsdx|pptx          # 全部 demo
python gen_demo.py --ir path/to/graph.json --format svg # 从自定义 IR 渲染
```

| 命令 | 演示能力 | 输出 |
|------|----------|------|
| `login` | Markdown round-trip | `output/demo_login.{md,svg,vsdx,pptx}` |
| `natural-language` | 自然语言解析器（3 种风格） | `output/demo_nl_arrow/numbered/yaml.{svg,vsdx}` |
| `library-arch` | 缩小版架构图 | `output/demo_library_arch.{svg,vsdx,pptx}` |
| `student-course-arch` | 缩小版 + 紧凑布局 | `output/demo_student_course_arch.{svg,vsdx,pptx}` |

## 快速自检（Common Pitfalls）

1. **中文显示成方块** —— 系统未装 SimSun。Windows 一般自带；Linux/Mac 需 `apt install fonts-noto-cjk`。临时方案：手动把 `FONT_ASIAN` 改为 `Microsoft YaHei` / `Noto Sans CJK SC`。
2. **箭头穿节点** —— 节点间距 < 1.5 × 节点高度。架构图用 `position` 强制布局，把相邻节点距离 ≥ 1.5 × 节点高。
3. **文字压在连线上** —— 标注位置过近。手动设 `edge.label` 为空字符串去掉标注。
4. **连线出现对角斜线** —— 端点直连两点直线是预期形态；异列节点会自然对角连接。
5. **vsdx 文件 Visio 打不开** —— 模板版本太老。把 `templates/default_template.vsdx` 替换为当前 Visio 版本导出的 .vsdx。
6. **Adapter 报"未知节点 kind"** —— 检查 IR 中 `kind` 字段拼写（合法值见 `templates/IR_CONTRACT.md`）。
7. **IO 节点在 vsdx 看起来像 process** —— 已知降级（visio_xml 不支持特殊形状）。改用 `to_vsdx_com`（需 Visio）拿真正平行四边形/圆柱。

## 默认模板（VSDX 输出）

所有 VSDX 输出默认基于 `templates/default_template.vsdx`，包含：
- `visio/masters/masters.xml` + `master1.xml` + `master2.xml`（Process / Dynamic connector）
- `visio/document.xml`（DocumentSettings + StyleSheets + Colors + FaceNames）
- `visio/pages/pages.xml` + `page1.xml`（A4 纵向 8.27 × 11.69 in）

**生成策略**：

| 路径 | 策略 | 适用场景 |
|------|------|----------|
| `to_vsdx_xml`（默认）/ `to_vsdx` | 复制整个 zip，仅替换 `visio/pages/page1.xml` 的 Shapes 内容；新 Shape 引用 `Master="2"`（Process）继承模板样式 | 跨平台、无 Visio 时 |
| `to_vsdx_com` | `Visio.Documents.OpenEx(default_template.vsdx, 1)` 加载论文模板 → 清空 page1 自带示例形状 → 同时打开 `BASFLO_M.vssx` 模具取 Decision / Data / Subprocess / Stored Data 等论文模板里没有的 master | 需要 Visio 真正 master 形状时 |

## 关联文档

- [CHANGELOG.md](./CHANGELOG.md) —— 关键版本演进节点
- [templates/IR_CONTRACT.md](./templates/IR_CONTRACT.md) —— JSON IR 人类可读契约（含完整示例）
- [templates/ir_schema.json](./templates/ir_schema.json) —— JSON IR Schema（机器可读）
- [README.md](./README.md) / [README.zh.md](./README.zh.md) —— 项目自述