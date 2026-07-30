# 科研流程图生成器 (visio-scientific-flowchart)

生成符合科研出版规范的流程图，一键输出 SVG / VSDX / PPTX 三种格式，样式与论文模板严格对齐。

> **[English Version → README.md](README.md)**

---

## Features

| 功能 | 说明 |
|------|------|
| 📊 ISO 5807 符号 | 处理、判断、输入输出、起止、子流程、数据库、注释 |
| 🎨 研究阶段配色 | 6 种语义颜色（数据/预处理/分析/判断/验证/结果） |
| 📐 自动布局 | 垂直（自上而下）和水平（自左而右） |
| 🔀 分支标注 | 判断节点自动带"是/否"标签，虚线回环连线 |
| 📝 多格式输出 | SVG（通用）、VSDX（Visio）、PPTX（PowerPoint） |
| 🌏 中日韩支持 | 所有格式均支持中文文字 |

---

## Demo

全部 demo 产物位于 `output/` 目录：

| Demo | 能力 | 输出文件 |
|------|------|---------|
| `login` | Markdown 双向编辑 round-trip | `demo_login.{md,svg}` |
| `natural-language` | 自然语言解析器（3 种风格：箭头/编号/YAML） | `demo_nl_{arrow,numbered,yaml}.svg` |
| `library-arch` | 缩小版架构图（节点密集场景） | `demo_library_arch.svg` |
| `student-course-arch` | 缩小版 + 紧凑布局（B/S 三层） | `demo_student_course_arch.svg` |

运行全部 demo：

```bash
python gen_demo.py all --format svg
```

---

## Quick Start

### SVG 输出（零依赖）

```bash
python templates/svg_flowchart.py
```

### PPTX 输出

```bash
pip install python-pptx
python templates/pptx_flowchart.py
```

### VSDX 输出（需要 Visio）

```bash
pip install pywin32   # 仅 Windows
python templates/visio_com.py
```

---

## Installation

### 方式一：作为 Hermes Agent Skill 安装（推荐）

```bash
git clone https://github.com/Dynamic-braking9/visio-scientific-flowchart.git \
  ~/.hermes/skills/creative/visio-scientific-flowchart
```

### 方式二：独立使用

```bash
pip install python-pptx        # PPTX 输出所需
pip install pywin32            # VSDX 输出所需（仅 Windows + Visio）
```

---

## Usage

### 基础用法

```python
from templates.svg_flowchart import FlowchartBuilder

fc = FlowchartBuilder("my_flow.svg", title="机器学习研究流程")

fc.start("开始")
fc.io_input("加载数据集", phase="data")
fc.process("特征工程", phase="preprocess")
fc.decision("质量检查？", phase="check")
fc.process("模型训练", phase="analysis")
fc.subprocess("交叉验证", phase="verify")
fc.io_output("输出报告", phase="result")
fc.end("结束")

fc.connect_all()   # 按添加顺序自动连线
fc.save()
```

### 高级用法：自定义连线与分支标签

```python
n1 = fc.start("开始")
n2 = fc.decision("准确率 ≥ 90%？", phase="check")
n3 = fc.io_output("输出报告", phase="result")
n4 = fc.process("调参重训", phase="analysis")

fc.connect(n1, n2)
fc.connect(n2, n3, label="是")           # 是 → 输出
fc.connect(n2, n4, label="否")           # 否 → 重训
fc.connect(n4, n2, style="dashed")        # 虚线回环
```

### 研究阶段配色方案

| 阶段 | 颜色 | 适用场景 |
|------|------|----------|
| `data` | 🔵 蓝 | 数据加载、清洗、预处理 |
| `preprocess` | 🟣 紫 | 特征工程、降维 |
| `analysis` | 🟢 绿 | 模型训练、参数优化 |
| `check` | 🟡 黄 | 质量检查、假设检验 |
| `verify` | 🟠 橙 | 交叉验证、鲁棒性检验 |
| `result` | 🩷 粉 | 结论、报告、发表 |

### ISO 5807 流程图符号

| 符号 | 形状 | 方法 | 用途 |
|------|------|------|------|
| 处理 | 矩形 | `process()` | 一般处理步骤 |
| 判断 | 菱形 | `decision()` | 条件分支 |
| 输入/输出 | 平行四边形 | `io_input()` / `io_output()` | 数据输入输出 |
| 起止 | 圆角矩形 | `start()` / `end()` | 流程开始和结束 |
| 子流程 | 双边框矩形 | `subprocess()` | 子程序/子流程 |
| 数据库 | 圆柱体 | `database()` | 数据存储 |
| 注释 | 折角矩形 | `annotation()` | 补充说明 |

### 输出格式对比

| 格式 | 可编辑 | 依赖 | 最佳用途 |
|------|--------|------|----------|
| **SVG** | Inkscape / 浏览器 | 无（纯标准库） | 论文（Word/LaTeX）、通用分享 |
| **VSDX** | Visio | Visio + pywin32（仅 Windows） | 需要在 Visio 中继续编辑 |
| **PPTX** | PowerPoint | python-pptx | 答辩 PPT、演示文稿 |

---

## Project Architecture

```
用户描述流程 ──→ JSON IR（中间表示）
                    │
                    ├── to_svg()       → SVG 生成器（纯 Python）
                    ├── to_vsdx_xml()  → Visio XML 直写（跨平台）
                    ├── to_vsdx_com()  → Visio COM 自动化（需 Visio）
                    └── to_pptx()      → PowerPoint 生成器
```

**核心设计原则**：

- 4 个 Generator 源代码**零修改**，由 `ir_adapter.py` 抹平 API 差异
- 唯一权威基准：Microsoft Visio 手工绘制的标准流程图
- 所有 VSDX 输出基于统一模板（`default_template.vsdx`），样式与论文模板对齐

---

## Project Structure

```
visio-scientific-flowchart/
├── SKILL.md                          # Skill 定义文件
├── README.md / README.zh.md          # 中英文文档
├── LICENSE                           # MIT + AI 辅助开发声明
├── requirements.txt                   # Python 依赖
├── gen_demo.py                       # 统一 demo 入口 CLI
├── templates/
│   ├── ir_adapter.py                 # IR → 4 种格式的统一入口
│   ├── ir_schema.json                # JSON IR 机器可读 Schema
│   ├── IR_CONTRACT.md                # JSON IR 人类可读契约
│   ├── dsl_spec.py                   # DiagramSpec / NodeSpec / EdgeSpec
│   ├── connection_point.py            # 连接点抽象层（4 个后端 Resolver）
│   ├── svg_flowchart.py              # SVG 生成器（零依赖）
│   ├── visio_xml.py                  # VSDX XML 直写（跨平台）
│   ├── visio_com.py                  # Visio COM 自动化（仅 Windows）
│   ├── pptx_flowchart.py             # PowerPoint 生成器
│   ├── natural_language_parser.py    # 自然语言解析器
│   ├── markdown_parser.py            # Markdown ↔ DiagramSpec 双向转换
│   └── default_template.vsdx         # 论文模板基底（VSDX 输出基准）
├── output/                           # demo 产物目录
│   ├── demo_login.{md,svg}
│   ├── demo_nl_{arrow,numbered,yaml}.svg
│   ├── demo_library_arch.svg
│   └── demo_student_course_arch.svg
└── test_*.py                        # 回归测试
```

---

## Roadmap

- [ ] 支持更多节点类型（数据流符号、文档符号等）
- [ ] 自动布局算法优化（避免连线交叉）
- [ ] visio_com 支持 Linux/macOS（通过 Playwright/Wine）
- [ ] LaTeX 公式节点支持
- [ ] 更多模板样式（不同期刊格式）

---

## Limitations

| 限制 | 说明 |
|------|------|
| VSDX 需要 Visio | `visio_com` 路径仅支持 Windows + Microsoft Visio |
| 中文字体依赖系统 | 需要系统安装 SimSun（Windows 自带）；Linux/Mac 需手动安装 `fonts-noto-cjk` 或改用 `Microsoft YaHei` |
| VSDX 跨平台 | 跨平台环境请使用 `to_vsdx_xml()`（纯 Python XML 直写），但特殊形状会降级为矩形 |
| 箭头样式 | `visio_xml` 默认带箭头（`EndArrow=4`），与其他路径默认值不一致，已在 Adapter 层统一 |
| Layout 手动调整 | 自动布局仅支持垂直/水平两种方向，复杂拓扑需手动调整节点位置 |

---

## License

MIT — 见 [LICENSE](LICENSE)
