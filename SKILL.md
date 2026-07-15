---
name: visio-scientific-flowchart
description: 科研论文级流程图 / 架构图生成器。输出与论文.vsdx 模板严格对齐（Times New Roman + SimSun、10pt 节点、9pt 标签、14pt 标题、0 留白文字、纯白填充黑色细线、无箭头连接），支持 SVG / VSDX / PPTX 三种产物。包含 v1.3.0 自然语言解析器、v1.5.0 Markdown 中间产物、v1.5.1 直角折线连接、v1.4.0 缩小版架构图 + 标签零遮挡等核心能力。**Claude 输出契约是统一 JSON IR**（见 templates/IR_CONTRACT.md），由 templates/ir_adapter.py 抹平 4 个生成器的 API 差异。
version: 1.6.0
tags: [scientific-flowchart, visio, vsdx, svg, pptx, paper-template, markdown-ir, natural-language, adapter-pattern]
---

# 科研流程图生成器 (Visio Scientific Flowchart)

生成符合科研规范的流程图，**输出样式与论文模板 `论文.vsdx` 完全对齐**。支持 4 种产物路径：SVG（通用）、VSDX（纯 Python 直写 / Visio COM）、PPTX（PowerPoint）。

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
| 论文投稿（LaTeX） | SVG | 直接用 `\includesvg` 或转 PDF |
| 需要在 Visio 编辑 | VSDX | 原生格式，可继续修改（推荐 `to_vsdx_xml`，跨平台无需 Visio 安装） |
| 答辩 PPT | PPTX | 直接复制到演示文稿 |
| 通用分享 | SVG | 浏览器直接打开，无依赖 |

## 模板样式规范（论文.vsdx 对齐 — 唯一权威表）

所有输出统一遵循以下规范，从内置 `templates/default_template.vsdx` 提取（该模板复制自用户论文项目 `论文.vsdx`）：

| 属性 | 值 | 说明 |
|------|-----|------|
| 西文字体 | **Times New Roman** | 模板 `Char.Font` |
| 中文字体 | **SimSun（宋体）** | 模板 `Char.Font` 中文字段 |
| 节点字号 | **10pt** | 模板 `Char.Size=0.13888...in` × 72 |
| 节点 Master | **Master="2"**（Process） | 继承模板标准流程图样式 |
| 连接 Master | **Master="4"**（Dynamic connector） | 标准动态连接线 |
| 强调字号 | 10.5pt | 部分节点使用 |
| 标题字号 | **14pt** | 流程图主标题 |
| 标签字号 | **9pt** | 连线标签 |
| 文字颜色 | **#000000 黑色** | 模板 `Char.Color` |
| 边框颜色 | **#000000 黑色** | 细线 1pt |
| 填充色 | **白色 #FFFFFF** | 模板节点默认白填充 |
| **主流程节点尺寸** | **1.496 × 0.46 in**（108×33 px@72dpi） | 模板 ID=1/2/3 原值（唯一基准） |
| 子流程节点尺寸 | 1.378 × 0.2 in（99×14 px） | 模板 ID=9-18 原值 |
| 注释节点尺寸 | 0.6-0.9 × 0.2 in | 模板 ID=7/8（5G通信、以太网连接） |
| 起止节点尺寸 | 1.5 × 0.4 in | 默认配置 |
| 判断节点尺寸 | **2.0 × 0.8 in** | ISO 5807 菱形 |
| **架构图缩小版** | **0.9 × 0.35 in** | v1.4.0 新增（架构图分层） |
| 连接线样式 | **Dynamic connector** | Visio 默认连接器 |
| **箭头** | **无箭头**（EndArrow=0） | **与模板严格对齐**（可通过 `with_arrows=True` 启用） |
| 线宽 | **0.003333 in**（≈ 0.24 pt） | 模板 `LineWeight`，与 StyleSheet 8/9 原值一致 |

### ISO 5807 标准符号

| 符号 | 形状 | IR kind | 用途 |
|------|------|---------|------|
| 处理 (Process) | 直角矩形 | `process` | 一般处理步骤（默认） |
| 判断 (Decision) | 菱形 | `decision` | 条件判断、分支 |
| 输入/输出 (I/O) | 平行四边形 | `io_input` / `io_output` | 数据输入输出 |
| 起止 (Terminal) | 直角矩形 | `terminal_start` / `terminal_end` | 流程开始和结束 |
| 子流程 (Subprocess) | 双边框矩形 | `subprocess` | 调用子程序/子流程 |
| 注释 (Annotation) | 小矩形 | `annotation` | 补充说明（如 5G通信） |
| 数据库 (Database) | 圆柱体 | `database` | 数据存储 |

> **注**：模板中几乎只用直角矩形（Process / Annotation），未使用菱形/平行四边形。如需严格的论文模板风格，建议全部使用 `process` + `annotation`。
> **降级说明**：`visio_xml` 生成器是纯 Python XML 直写，不依赖 Visio master 形状库，`io_input` / `io_output` / `subprocess` / `database` 自动降级为 `process` 矩形。

## Adapter + JSON IR 架构（v1.6.0 新增）

4 个生成器（svg / visio_xml / visio_com / pptx）公开 API 风格各异（边参数类型 Node/整数/text 混用、`connect_all` vs `auto_connect`、`visio_xml.with_arrows` 默认 `True` 与其他相反、visio_xml 缺 IO/Subprocess/Database 便捷方法）。

为统一 Claude 的输出契约，本 skill 定义 **JSON IR（Intermediate Representation）**：

```
Claude 对话 ──输出──► graph.json (IR)
                       │
                       ▼
              templates/ir_adapter.py
                  ├─ to_svg()       ──► FlowchartBuilder.from_spec()    ──► .svg
                  ├─ to_vsdx_xml()  ──► VisioXmlFlowchart.from_spec()    ──► .vsdx (跨平台)
                  ├─ to_vsdx_com()  ──► VisioFlowchart.from_spec()       ──► .vsdx (需 Visio)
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
    "with_arrows":  false                // 默认 false（对齐论文模板无箭头）
  },
  "nodes": [
    {
      "text":  "string",                 // 节点文字（边引用基准，必填）
      "kind":  "枚举",                   // 见下方（必填）
      "phase": "data|preprocess|analysis|check|verify|result|''",  // 可选
      "position": {"x":1.0,"y":8.0,"w":0.9,"h":0.35}  // 可选：覆盖默认布局（架构图必填）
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

### 一、图纸类型自动识别（diagrams_type 决策）

通过用户输入关键词自动识别图纸类型，决定符号系统与排布规则：

| 用户输入关键词 | 识别类型 | 符号规则 |
|---------------|---------|---------|
| 流程图 / 登录流程 / 实验流程 / 算法流程 / 业务流程 | **flowchart** | ISO 5807 全套（Terminal / Process / Decision / IO / Subprocess / Annotation） |
| 架构 / 硬件 / 分层 / 设备 / 系统结构 / 网络拓扑 / 部署图 | **architecture** | 纯 Process 矩形 + Annotation 标注通信链路 |
| （默认，未命中） | **flowchart** | 默认按 flowchart 处理 |

**混合图纸**（左右分区）：用户描述同时含「架构 + 流程」关键词时，自动按 `architecture + flowchart` 混合处理——左侧硬件分层、右侧算法流程，独立排布互不干扰。

### 二、流程图标准逻辑自动识别与纠错

针对 flowchart 类型，自动校验并修正以下逻辑错误：

1. **「否」分支回流规则**：判定节点（Decision 菱形）的「否」分支若涉及循环，**强制回流至输入步骤节点**（如数据采集、登录输入），不得直接跳到验证或结果节点。
2. **主流程方向**：强制自上而下（top-to-bottom）排布，自动修正任何反向向上箭头、错乱布局。
3. **终止逻辑分离**：
   - 成功分支 → 首页/输出 → 结束
   - 失败分支 → 提示信息 → 重新输入 → 回流输入节点
4. **是/否标注自动补全**：菱形判断节点两条分支**必须**带「是/否」文字标注；标注**固定放在连线右侧居中**位置，不遮挡图形。
5. **回环连线虚线**：回环连线自动应用 `style="dashed"`；主线流程统一实线。

### 三、统一图形符号强制适配逻辑

**flowchart 类型**：ISO 5807 全套符号（见上方表格）。

**architecture 类型**：全部使用 `process` 矩形 + `annotation` 标注通信链路；设备间连线**固定垂直**；默认 `with_arrows=False`（与论文模板一致）。

**mixed 类型**（左右分区混合）：左侧 hardware 分层 + 右侧 algorithm 流程，独立排布、互不干扰。

### 四、全局尺寸、留白、比例标准化

#### 4.1 框内文本留白（与论文模板一致）

| 项 | 比例 | 说明 |
|----|----|----|
| 水平留白（左/右） | **0W** | 文字块宽 = 1.00W（占满） |
| 垂直留白（上/下） | **0H** | 文字块高 = 1.00H（占满） |
| 文字位置 | **正中心** | TxtPin = 形状 Pin |
| 占框面积 | **100%（1.00 × 1.00）** | 留白 = 0% |

写入 XML 文字锚点：

```xml
<Cell N="TxtPinX" V="Width*0.5"/>
<Cell N="TxtPinY" V="Height*0.5"/>
<Cell N="TxtWidth" V="Width*1.0"/>
<Cell N="TxtHeight" V="Height*1.0"/>
<Cell N="TxtLocPinX" V="TxtWidth*0.5"/>
<Cell N="TxtLocPinY" V="TxtHeight*0.5"/>
```

#### 4.2 全局线宽

所有边框、连接线、箭头三角形**共用同一线宽常量**（与论文模板 StyleSheet 8/9 对齐）：

```python
LINE_WEIGHT_PT = 0.003333333333333333  # 0.24 pt
```

#### 4.3 缩小版架构图规范（v1.4.0）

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

#### 4.4 标签透明不遮挡线段规范（v1.4.0）

所有标签（Label / Annotation）必须设置为**完全透明**——既不填充颜色，也不显示边框——确保**标签矩形对箭头、连接线等线段零遮挡**：

| 几何属性 | 值 | 说明 |
|---------|----|----|
| `NoFill` | **1** | 不填充矩形内部 → 不遮挡下方任何图形 |
| `NoLine` | **1** | 不绘制矩形边框 → 不与线段相交形成视觉干扰 |

**标签放置规则（与透明叠加使用）**：
- 标签中心与连线中心的距离 ≥ **0.3 in**（垂直于连线方向偏移）
- 标签矩形四角不与任何线段相交
- 即使标签透明，也避免文字压在连线/箭头中心

### 五、连接器与布局（v1.5.1 直角折线）

异列连接器**禁止对角斜线**，统一为**直角折线**：

| 生成器 | 实现 | 4 段折线 |
|--------|------|---------|
| SVG | `_edge_path()` MoveTo→LineTo→LineTo→LineTo | 同列垂直 / 异列 L 形 / loopback 绕行 |
| PPTX | `MSO_CONNECTOR.ELBOW`（bentConnector3） | PowerPoint 自动正交路由 |
| VSDX (visio_xml) | 自定义 MoveTo→LineTo×3 Geometry | 4 段折线，旁路 Visio 自动路由 |
| VSDX (visio_com) | `DrawConnector(2, ...)` + `ShapeRouteStyle=16` | Visio `visLORouteRectilinear` 强制正交 |

### 六、输出校验自检逻辑

每次生成 SVG/VSDX/PPTX 前**自动执行**以下校验：

| 校验项 | 规则 | 失败处理 |
|-------|------|---------|
| 字体 | 西文 Times New Roman、中文 SimSun | 不匹配 → 强制覆盖 |
| 字号 | 节点 10pt / 标签 9pt / 标题 14pt | 不匹配 → 强制覆盖 |
| 颜色 | 文字 #000000、边框 #000000、填充 #FFFFFF | 不匹配 → 强制覆盖 |
| 边框线宽 | 0.003333 in | 不匹配 → 强制覆盖 |
| 图形符号匹配 | flowchart 含 Decision；architecture 无 Decision/IO | 不匹配 → 强制修正 |
| 分支标注 | 菱形判断两条分支必标「是/否」 | 缺失 → 自动补全 |
| 回环连线 | 循环连线 `style="dashed"` | 不符 → 强制虚线 |
| 文本留白 | 0W / 0H，文字占框 100% | 不符 → 重写 TxtPin |
| 节点尺寸 | 主流程 1.496×0.46 / 注释 0.6-0.9×0.2 / 菱形 2.0×0.8 | 异常 → 强制改写 |
| 缩小版尺寸 | 0.9×0.35 in + 连线减半绑定 | 异常 → 强制改写 |
| 标签透明 | `NoFill=1 + NoLine=1` | 不符 → 强制改 Geometry |
| 标签位置 | 标签中心距连线 ≥ 0.3 in | 违反 → 自动偏移 |
| 直角折线 | 异列连接器相邻段 X 或 Y 必有一为 0 | 不符 → 强制改 Path |
| 中文字体渲染 | 系统是否安装 SimSun | 未安装 → 警告（建议改用 Microsoft YaHei） |

## 快速开始

### 安装依赖

```bash
# SVG 输出（无第三方依赖）
# VSDX 输出（visio_xml 直写，无需 Visio）
# PPTX 输出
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
to_vsdx(ir, "out.vsdx").save()    # 默认走 visio_xml（跨平台）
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

# spec → 任意产物
to_svg(spec, "out.svg").save() if False else to_svg(...)
```

### Markdown → DiagramSpec（v1.5.0）

```python
from markdown_parser import load_markdown

spec = load_markdown("flowchart.md")
# 也可 spec.to_markdown() 序列化回 .md（双向编辑）
```

### DiagramSpec ↔ IR 互转

```python
from ir_adapter import _ir_to_spec
from dsl_spec import DiagramSpec

# IR → spec
spec = _ir_to_spec(ir_dict)
# spec → IR：spec.to_dict() 直接就是 IR 兼容格式
ir = spec.to_dict()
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

### Adapter（v1.6.0 新增）

```python
from templates.ir_adapter import to_svg, to_vsdx_xml, to_vsdx_com, to_pptx, to_vsdx
```

| 函数 | 产物 | 后端 Generator | 备注 |
|------|------|---------------|------|
| `to_svg(ir, filepath)` | .svg | svg_flowchart | 默认推荐 |
| `to_vsdx_xml(ir, filepath)` | .vsdx | visio_xml | 默认 vsdx（跨平台） |
| `to_vsdx_com(ir, filepath)` | .vsdx | visio_com | 需 Windows + Visio + pywin32 |
| `to_pptx(ir, filepath)` | .pptx | pptx_flowchart | |
| `to_vsdx(ir, filepath)` | .vsdx | visio_xml | `to_vsdx_xml` 的别名 |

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

统一 demo 入口，输出全部到 `skill/output/`：

```bash
python gen_demo.py --list                              # 列出 4 个 demo 场景
python gen_demo.py login --format svg|vsdx|pptx        # 单场景指定格式
python gen_demo.py all --format svg|vsdx|pptx          # 全部 demo
python gen_demo.py --ir path/to/graph.json --format svg # 从自定义 IR 渲染
```

| 命令 | 演示能力 | 输出 |
|------|----------|------|
| `login` | v1.5.0 Markdown round-trip | `output/demo_login.{md,svg,vsdx,pptx}` |
| `natural-language` | v1.3.0 3 种描述风格 | `output/demo_nl_arrow/numbered/yaml.{svg,vsdx}` |
| `library-arch` | v1.4.0 缩小版架构图 | `output/demo_library_arch.{svg,vsdx,pptx}` |
| `student-course-arch` | v1.4.0 + v5 紧凑布局 | `output/demo_student_course_arch.{svg,vsdx,pptx}` |

## 快速自检（Common Pitfalls）

1. **中文显示成方块** —— 系统未装 SimSun。Windows 一般自带；Linux/Mac 需 `apt install fonts-noto-cjk` 或 `brew install --cask font-noto-sans-cjk`。临时方案：手动把 `FONT_ASIAN` 改为 `Microsoft YaHei` / `Noto Sans CJK SC`。
2. **箭头穿节点** —— 节点间距 < 1.5 × 节点高度。架构图用 `position` 强制布局，把相邻节点距离 ≥ 1.5 × 节点高。
3. **文字压在连线上** —— 标注位置过近。Adapter 已自动偏移 0.2-0.3 in；如仍压线，手动设 `edge.label` 为空字符串去掉标注。
4. **连线出现对角斜线** —— visio_com 路由失败。检查 `ShapeRouteStyle=16` 是否写入（Adapter 已自动设）。
5. **vsdx 文件 Visio 打不开** —— 模板版本太老。把 `templates/default_template.vsdx` 替换为当前 Visio 版本导出的 .vsdx。
6. **Adapter 报"未知节点 kind"** —— 检查 IR 中 `kind` 字段拼写（合法值见 `templates/IR_CONTRACT.md`）。
7. **IO 节点在 vsdx 看起来像 process** —— 已知降级（visio_xml 不支持特殊形状）。如需平行四边形/圆柱，改用 `to_vsdx_com`（需 Visio）。

## 默认模板（VSDX 输出）

所有 VSDX 输出默认基于 `templates/default_template.vsdx`，包含：
- `visio/masters/masters.xml` + `master1.xml` + `master2.xml`（Process / Dynamic connector）
- `visio/document.xml`（DocumentSettings + StyleSheets + Colors + FaceNames）
- `visio/pages/pages.xml` + `page1.xml`（A4 纵向 8.27 × 11.69 in）

**生成策略**：`visio_xml` 复制整个 zip，仅替换 `visio/pages/page1.xml` 的 Shapes 内容；新 Shape 引用 `Master="2"`（Process）继承模板样式。

## 关联文档

- [CHANGELOG.md](./CHANGELOG.md) —— v1.2.0 → v1.6.0 完整版本演进记录
- [templates/IR_CONTRACT.md](./templates/IR_CONTRACT.md) —— JSON IR 人类可读契约（含完整示例）
- [templates/ir_schema.json](./templates/ir_schema.json) —— JSON IR Schema（机器可读）
- [README.md](./README.md) / [README.zh.md](./README.zh.md) —— 项目自述
