# JSON IR 契约（Claude → Adapter → Generator）

**版本**：v1.0
**位置**：`templates/ir_schema.json`（机器可读）/ `templates/IR_CONTRACT.md`（本文档）

## 为什么需要 IR

4 个 Generator（SVG / VSDX / PPTX）公开 API 风格不一致：

| 维度 | svg | visio_xml | visio_com | pptx |
|------|-----|-----------|-----------|------|
| 边参数 | Node 对象 | text 字符串 | 整数索引 | 整数索引 |
| 自动连 | `connect_all()` | `auto_connect()` | `auto_connect()` | `auto_connect()` |
| `with_arrows` 默认 | False | **True** | False | False |
| `node_positions` 支持 | ✓ | ✗ | ✓ | ✓ |

为统一 Claude 的输出契约，本 skill 定义一个 **JSON IR（Intermediate Representation）**，
由 `templates/ir_adapter.py` 抹平所有 API 差异后调用各 Generator 的 `from_spec()`。
**所有 Generator 源代码保持不变**。

## 数据流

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

## JSON 字段定义

```jsonc
{
  "meta": {                              // 图全局元数据（可省略，省略用默认值）
    "title": "string",                   // 图标题，默认 ""
    "diagram_type": "flowchart|architecture|mixed",   // 默认 flowchart
    "direction":    "vertical|horizontal",           // 默认 vertical
    "with_arrows":  false                             // 默认 false（对齐论文模板无箭头）
  },
  "nodes": [                             // 节点列表（按添加顺序）
    {
      "text":  "string",                 // 节点文字（必填，边引用基准）
      "kind":  "枚举",                   // 见下方 kind 表（必填）
      "phase": "data|preprocess|analysis|check|verify|result|''",   // 阶段（可选）
      "position": {                      // 可选：手动指定位置 + 尺寸（英寸）
        "x": 1.0, "y": 8.0, "w": 0.9, "h": 0.35
      }
    }
  ],
  "edges": [                             // 连线列表
    {
      "src":         "string",           // 起点节点 text（必填）
      "dst":         "string",           // 终点节点 text（必填）
      "label":       "string",           // 标注（菱形分支建议填 是 / 否）
      "style":       "solid|dashed|dotted",     // 默认 solid
      "is_loopback": false               // 回环边（影响默认 style）
    }
  ]
}
```

### node.kind 枚举

| IR 值 | dsl_spec 常量 | 含义 | 4 个 Generator 是否都支持 |
|-------|-------------|------|--------------------------|
| `terminal_start` | `NODE_KIND_START` | 开始 | ✓ |
| `terminal_end` | `NODE_KIND_END` | 结束 | ✓ |
| `process` | `NODE_KIND_PROCESS` | 处理（矩形） | ✓ |
| `decision` | `NODE_KIND_DECISION` | 判断（菱形） | ✓ |
| `io_input` | `NODE_KIND_IO_INPUT` | 输入（平行四边形） | svg/visio_com/pptx ✓<br>visio_xml 降级为 process |
| `io_output` | `NODE_KIND_IO_OUTPUT` | 输出（平行四边形） | 同上降级 |
| `subprocess` | `NODE_KIND_SUBPROCESS` | 子流程（双线矩形） | svg/visio_com/pptx ✓<br>visio_xml 降级为 process |
| `database` | `NODE_KIND_DATABASE` | 数据库（圆柱） | 同上降级 |
| `annotation` | `NODE_KIND_ANNOTATION` | 注释（小矩形） | ✓ |

**降级说明**：`visio_xml.py` 是纯 Python XML 直写，不依赖 Visio master 形状库，
因此 IO/Subprocess/Database 的特殊形状无法渲染。Adapter 自动把它们降级为
`process` 矩形。架构图分层布局（用 `position` 覆盖）由 Adapter 在
`to_vsdx_xml` 内手动设 `XNode.x/y/w/h` 实现，**绕过** `from_spec`（后者
不支持 `node_positions` kwarg）。

## 最小示例：用户登录流程

```json
{
  "meta": { "title": "用户登录流程", "with_arrows": false },
  "nodes": [
    { "text": "开始",         "kind": "terminal_start" },
    { "text": "输入用户名密码", "kind": "io_input", "phase": "data" },
    { "text": "校验信息",     "kind": "process", "phase": "check" },
    { "text": "提示错误",     "kind": "process" },
    { "text": "进入首页",     "kind": "process", "phase": "result" },
    { "text": "结束",         "kind": "terminal_end" }
  ],
  "edges": [
    { "src": "开始",          "dst": "输入用户名密码" },
    { "src": "输入用户名密码", "dst": "校验信息" },
    { "src": "校验信息",      "dst": "进入首页",  "label": "是" },
    { "src": "校验信息",      "dst": "提示错误",  "label": "否" },
    { "src": "提示错误",      "dst": "校验信息",  "style": "dashed", "is_loopback": true },
    { "src": "进入首页",      "dst": "结束" }
  ]
}
```

## 架构图示例（含 position 覆盖）

```json
{
  "meta": { "title": "图书借阅管理系统架构图", "with_arrows": false },
  "nodes": [
    { "text": "读者",       "kind": "terminal_start",
      "position": {"x": 1.0, "y": 8.0, "w": 0.9, "h": 0.35} },
    { "text": "Web 前端",   "kind": "process",
      "position": {"x": 3.0, "y": 8.0, "w": 0.9, "h": 0.35} },
    { "text": "业务服务器", "kind": "process",
      "position": {"x": 3.0, "y": 5.5, "w": 0.9, "h": 0.35} },
    { "text": "管理员",     "kind": "terminal_start",
      "position": {"x": 5.0, "y": 5.5, "w": 0.9, "h": 0.35} },
    { "text": "图书数据库", "kind": "database",
      "position": {"x": 5.0, "y": 3.5, "w": 0.9, "h": 0.35} }
  ],
  "edges": [
    { "src": "读者",       "dst": "Web 前端",   "label": "图书查询" },
    { "src": "Web 前端",   "dst": "业务服务器", "label": "业务请求" },
    { "src": "业务服务器", "dst": "图书数据库", "label": "读写" },
    { "src": "管理员",     "dst": "Web 前端",   "label": "图书管理" }
  ]
}
```

## Adapter 用法

```python
from templates.ir_adapter import to_svg, to_vsdx, to_vsdx_xml, to_vsdx_com, to_pptx

# 推荐：统一 IR → 4 种产物
to_svg(ir,   "out.svg").save()
to_vsdx(ir,  "out.vsdx").save()   # 默认走 visio_com（论文模板保真度最高）
to_pptx(ir,  "out.pptx").save()

# 也可显式调用：
to_vsdx_xml(ir, "out_xml.vsdx").save()   # 纯 Python XML 直写，跨平台
to_vsdx_com(ir, "out_com.vsdx").save()   # Visio COM 自动化，要 Visio 启动慢

# 也支持 DiagramSpec 输入（已生成的内存对象）
from templates.ir_adapter import _ir_to_spec
spec = _ir_to_spec(ir)
to_svg(ir, "out.svg")  # 走 IR 路径
```

### 后端路径选择指南

| 入口 | 后端路径 | 优势 | 代价 |
|------|---------|------|------|
| `to_vsdx(ir, path)`（默认） | **visio_com** | 直接调用 Visio 模板 Master（`Start/End` 圆角起止、`Process`、`Decision` 菱形、`Data` 平行四边形、`Database` 圆柱等），与 `default_template.vsdx` 严格对齐；中轴线对齐 + 紧凑布局由 Visio 自动路由保证 | 需 Windows + Visio + pywin32；启动 Visio 进程（~5s） |
| `to_vsdx_xml(ir, path)` | **visio_xml** | 跨平台、纯 Python、无需 Visio；启动快 | `decision` 自画 4 顶点菱形；`io_input` / `io_output` / `subprocess` / `database` 自动降级为 `process` 矩形 |
| `to_vsdx_com(ir, path)` | **visio_com** | 同 `to_vsdx` | 同 `to_vsdx` |

> **visio_com 论文模板基底**：`visio_com._init_visio()` 优先 `Visio.Documents.OpenEx(default_template.vsdx, 1)`（visOpenRO），清空 page1 自带的示例形状（保留页面主题、母版、StyleSheet），再同时打开 `BASFLO_M.vssx` 模具取 Decision / Data / Subprocess / Stored Data 等论文模板里没有的 master。
