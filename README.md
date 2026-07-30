# Scientific Research Flowchart Generator (visio-scientific-flowchart)

Generate publication-quality scientific flowcharts with one command. Output to SVG / VSDX / PPTX, with styles strictly aligned to the research paper template.

> **[中文版 → README.zh.md](README.zh.md)**

---

## Features

| Feature | Description |
|---------|-------------|
| 📊 ISO 5807 Symbols | Process, Decision, I/O, Terminal, Subprocess, Database, Annotation |
| 🎨 Research Phase Colors | 6 semantic color schemes (data/preprocess/analysis/check/verify/result) |
| 📐 Auto Layout | Vertical (top-to-bottom) and horizontal (left-to-right) |
| 🔀 Branch Labels | Decision nodes with Yes/No labels, dashed loop-back arrows |
| 📝 Multi-format Output | SVG (universal), VSDX (Visio), PPTX (PowerPoint) |
| 🌏 CJK Support | Chinese/Japanese/Korean text in all output formats |

---

## Demo

All demo outputs are in `output/`:

| Demo | Capability | Output Files |
|------|-----------|--------------|
| `login` | Markdown bidirectional round-trip | `demo_login.{md,svg}` |
| `natural-language` | NL parser (3 styles: arrow/numbered/YAML) | `demo_nl_{arrow,numbered,yaml}.svg` |
| `library-arch` | Compact architecture diagram | `demo_library_arch.svg` |
| `student-course-arch` | Compact + dense layout (B/S 3-tier) | `demo_student_course_arch.svg` |

Run all demos:

```bash
python gen_demo.py all --format svg
```

---

## Quick Start

### SVG Output (Zero dependencies)

```bash
python templates/svg_flowchart.py
```

### PPTX Output

```bash
pip install python-pptx
python templates/pptx_flowchart.py
```

### VSDX Output (Requires Visio)

```bash
pip install pywin32   # Windows only
python templates/visio_com.py
```

---

## Installation

### Option 1: Install as Hermes Agent Skill (Recommended)

```bash
git clone https://github.com/Dynamic-braking9/visio-scientific-flowchart.git \
  ~/.hermes/skills/creative/visio-scientific-flowchart
```

### Option 2: Standalone Use

```bash
pip install python-pptx        # PPTX output
pip install pywin32            # VSDX output (Windows + Visio only)
```

---

## Usage

### Basic Usage

```python
from templates.svg_flowchart import FlowchartBuilder

fc = FlowchartBuilder("my_flow.svg", title="ML Research Pipeline")

fc.start("Start")
fc.io_input("Load Dataset", phase="data")
fc.process("Feature Engineering", phase="preprocess")
fc.decision("Quality Check?", phase="check")
fc.process("Model Training", phase="analysis")
fc.subprocess("Cross Validation", phase="verify")
fc.io_output("Report Results", phase="result")
fc.end("End")

fc.connect_all()   # Auto-connect by order
fc.save()
```

### Advanced: Custom Connections with Branch Labels

```python
n1 = fc.start("Start")
n2 = fc.decision("Accuracy ≥ 90%?", phase="check")
n3 = fc.io_output("Output Report", phase="result")
n4 = fc.process("Retrain", phase="analysis")

fc.connect(n1, n2)
fc.connect(n2, n3, label="Yes")          # Yes → output
fc.connect(n2, n4, label="No")           # No → retrain
fc.connect(n4, n2, style="dashed")        # Dashed loopback
```

### Research Phase Color Schemes

| Phase | Color | Use For |
|-------|-------|---------|
| `data` | 🔵 Blue | Data loading, cleaning, preprocessing |
| `preprocess` | 🟣 Purple | Feature engineering, dimensionality reduction |
| `analysis` | 🟢 Green | Model training, parameter optimization |
| `check` | 🟡 Yellow | Quality checks, hypothesis testing |
| `verify` | 🟠 Orange | Cross-validation, robustness checks |
| `result` | 🩷 Pink | Conclusions, reports, publications |

### ISO 5807 Flowchart Symbols

| Symbol | Shape | Method | Purpose |
|--------|-------|--------|---------|
| Process | Rectangle | `process()` | General processing step |
| Decision | Diamond | `decision()` | Conditional branch |
| Input/Output | Parallelogram | `io_input()` / `io_output()` | Data I/O |
| Terminal | Rounded rect | `start()` / `end()` | Flow start/end |
| Subprocess | Double-border rect | `subprocess()` | Sub-procedure |
| Database | Cylinder | `database()` | Data storage |
| Annotation | Folded corner | `annotation()` | Notes |

### Output Format Comparison

| Format | Editable | Dependencies | Best For |
|--------|----------|-------------|----------|
| **SVG** | ✏️ Inkscape / Browser | None (stdlib only) | Papers (Word/LaTeX), universal sharing |
| **VSDX** | ✏️ In Visio | Visio + pywin32 (Windows only) | Editing in Visio |
| **PPTX** | ✏️ In PowerPoint | python-pptx | Presentations, defense slides |

---

## Project Architecture

```
User Description ──→ JSON IR (Intermediate Representation)
                        │
                        ├── to_svg()       → SVG Generator (pure Python)
                        ├── to_vsdx_xml()  → Visio XML Direct Write (cross-platform)
                        ├── to_vsdx_com()  → Visio COM Automation (requires Visio)
                        └── to_pptx()      → PowerPoint Generator
```

**Core Design Principles**:

- All 4 Generators' source code is **never modified** — `ir_adapter.py` handles all API differences
- Single source of truth: Microsoft Visio hand-drawn flowchart behavior
- All VSDX output uses the unified template (`default_template.vsdx`)

---

## Project Structure

```
visio-scientific-flowchart/
├── SKILL.md                          # Skill definition file
├── README.md / README.zh.md          # Bilingual documentation
├── LICENSE                           # MIT + AI-assisted development notice
├── requirements.txt                   # Python dependencies
├── gen_demo.py                       # Unified demo CLI
├── templates/
│   ├── ir_adapter.py                 # IR → 4-format unified entry
│   ├── ir_schema.json                # JSON IR machine-readable schema
│   ├── IR_CONTRACT.md                # JSON IR human-readable contract
│   ├── dsl_spec.py                   # DiagramSpec / NodeSpec / EdgeSpec
│   ├── connection_point.py            # Connection point abstraction (4 Resolvers)
│   ├── svg_flowchart.py              # SVG Generator (zero dependency)
│   ├── visio_xml.py                  # VSDX XML Direct Write (cross-platform)
│   ├── visio_com.py                  # Visio COM Automation (Windows only)
│   ├── pptx_flowchart.py             # PowerPoint Generator
│   ├── natural_language_parser.py    # Natural language parser
│   ├── markdown_parser.py            # Markdown ↔ DiagramSpec bidirectional
│   └── default_template.vsdx         # Paper template base (VSDX output baseline)
├── output/                           # Demo outputs directory
│   ├── demo_login.{md,svg}
│   ├── demo_nl_{arrow,numbered,yaml}.svg
│   ├── demo_library_arch.svg
│   └── demo_student_course_arch.svg
└── test_*.py                        # Regression tests
```

---

## Roadmap

- [ ] More node types (Data Flow, Document symbols, etc.)
- [ ] Auto layout algorithm improvements (avoid edge crossings)
- [ ] visio_com support for Linux/macOS (via Playwright/Wine)
- [ ] LaTeX formula node support
- [ ] More template styles (different journal formats)

---

## Limitations

| Limitation | Description |
|------------|-------------|
| VSDX requires Visio | `visio_com` path only works on Windows + Microsoft Visio |
| CJK font depends on OS | Requires SimSun on Windows; Linux/Mac needs `fonts-noto-cjk` or switch to `Microsoft YaHei` |
| Cross-platform VSDX | Use `to_vsdx_xml()` for cross-platform (pure Python), but special shapes degrade to rectangles |
| Arrow style inconsistency | `visito_xml` defaults to arrows (`EndArrow=4`), different from other paths — unified in Adapter layer |
| Layout manual tuning | Auto layout only supports vertical/horizontal; complex topologies need manual position adjustment |

---

## License

MIT — see [LICENSE](LICENSE)
