#!/usr/bin/env python3
r"""
Visio COM 自动化流程图生成器（与论文.vsdx 模板样式对齐）
需要: Windows + Microsoft Visio 已安装 + pip install pywin32

样式规范（来自论文模板 vsdx）：
  - 西文字体: Times New Roman
  - 中文字体: SimSun（宋体）
  - 字号: 10pt 节点正文, 14pt 标题
  - 节点形状: 矩形（Process），白底黑边
  - 节点尺寸（英寸）: 主流程 1.496×0.46, 子流程 1.378×0.2
  - 连接线: Dynamic connector, EndArrow=0 (无箭头), 直角折线
  - 边框: 黑色 1pt
  - 填充: 白色为主（依赖 Visio 主题）

用法:
    from visio_com import VisioFlowchart
    vf = VisioFlowchart("output.vsdx", title="实验流程")
    vf.add_process("数据采集", phase="data")
    vf.save()
"""

try:
    import win32com.client
    import pythoncom
    HAS_COM = True
except ImportError:
    HAS_COM = False

import os
from typing import Optional, Dict


# ── 样式常量（与论文.vsdx 模板对齐） ──────────────

# 字体
FONT_LATIN = "Times New Roman"
FONT_ASIAN = "SimSun"

# 字号（pt）
FONT_SIZE_NODE = 10.0      # 节点正文
FONT_SIZE_TITLE = 14.0     # 标题
FONT_SIZE_LABEL = 9.0      # 连线标签

# 文字颜色（黑色）
TEXT_COLOR_RGB = (0, 0, 0)

# 边框/连线颜色（黑色）
STROKE_COLOR_RGB = (0, 0, 0)

# 节点尺寸（英寸，1 in = 72 pt，对应模板原值）
SIZE_MAIN_W = 1.496        # 主流程宽度（模板原值 1.4960629...）
SIZE_MAIN_H = 0.460        # 主流程高度（模板原值 0.4603...）
SIZE_SUB_W = 1.378         # 子流程宽度（模板原值 1.37795...）
SIZE_SUB_H = 0.200         # 子流程高度（模板原值 0.20039...）
SIZE_TERMINAL_W = 1.5      # 起止宽度
SIZE_TERMINAL_H = 0.4      # 起止高度
SIZE_DECISION_W = 2.0      # 判断节点宽度
SIZE_DECISION_H = 0.8      # 判断节点高度
SIZE_ANNOTATION_W = 1.0    # 注释宽度
SIZE_ANNOTATION_H = 0.2    # 注释高度

# 边线粗细（与论文模板 StyleSheet 8/9 原值对齐：0.003333 in ≈ 0.24 pt）
# 原值 1.0 pt 偏粗 4 倍，已修复。
LINE_WEIGHT_IN = 0.003333333333333333  # 单位：英寸

# 连接线箭头（与论文模板 StyleSheet 9 对齐：EndArrow=4 标准三角箭头）
# 原值 0（无箭头）是有意偏离，已修复为 4。
# 用户可通过 with_arrows=False 在生成时强制无箭头。
END_ARROW = 4              # 4 = 标准三角箭头；0 = 无箭头


# ── VisioFlowchart 主类 ─────────────────────────

class VisioFlowchart:
    """
    通过 COM 接口直接操控 Microsoft Visio 生成流程图。

    需要:
    - Windows 系统
    - Microsoft Visio 已安装（桌面版）
    - pip install pywin32
    """

    # Visio 形状主控形状名（来自 EPC Flowchart 模板）
    SHAPES = {
        "terminal":   "Terminator",
        "process":    "Process",
        "decision":   "Decision",
        "io":         "Data",
        "subprocess": "Subprocess",
        "database":   "Stored Data",
        "document":   "Document",
    }

    # 连接器 master 名（v1.5.1 新增；新 Visio 没有 DrawConnector，需 Drop master）
    CONNECTOR_MASTER = "Dynamic connector"

    def __init__(self, filepath: str, title: str = "",
                 direction: str = "vertical",
                 page_width: float = 8.5, page_height: float = 11.0,
                 with_arrows: bool = False):
        """
        Args:
            filepath: 输出 .vsdx 文件路径
            title: 流程图标题
            direction: vertical (自上而下) 或 horizontal (自左而右)
            page_width: 页面宽度（英寸，默认 Letter 8.5）
            page_height: 页面高度（英寸，默认 Letter 11.0）
            with_arrows: 连线是否带箭头（默认 False，对齐模板 EndArrow=0）
        """
        if not HAS_COM:
            raise ImportError("需要安装 pywin32: pip install pywin32")

        self.filepath = os.path.abspath(filepath)
        self.title = title
        self.direction = direction
        self.page_w = page_width
        self.page_h = page_height
        self.with_arrows = with_arrows

        self.visio = None
        self.doc = None
        self.page = None
        self.stencil = None
        self.shapes = []
        self._shape_ids = []
        self._initialized = False

    def _init_visio(self):
        """初始化 Visio COM 连接"""
        if self._initialized:
            return

        pythoncom.CoInitialize()
        self.visio = win32com.client.Dispatch("Visio.Application")
        self.visio.Visible = False  # 后台运行

        # 兼容新旧 Visio API：
        #   老版本用 GetSetting(7) 拿模板根目录；
        #   Visio 2016+ 用 Path 属性 + Visio Content 子目录。
        office_dir = ""
        try:
            office_dir = self.visio.Path or ""
        except Exception:
            pass

        def _try_template(paths):
            for p in paths:
                if p and os.path.exists(p):
                    return p
            return None

        # 优先尝试老路径（GetSetting(7)）
        legacy_root = ""
        try:
            legacy_root = self.visio.GetSetting(7) or ""
        except Exception:
            pass

        template = _try_template([
            os.path.join(legacy_root, "Flowchart", "Basic Flowchart.vstx"),
            os.path.join(legacy_root, "2052", "EPC_M.VSTX"),
            # 新 Visio 路径：Office\Office16\Visio Content\<lang>\BASFLO_M.VSTX
            os.path.join(office_dir, "Visio Content", "2052", "BASFLO_M.VSTX"),
            os.path.join(office_dir, "Visio Content", "1033", "BASFLO_M.VSTX"),
        ])
        if template:
            self.doc = self.visio.Documents.Add(template)
        else:
            self.doc = self.visio.Documents.Add("")

        self.page = self.visio.ActivePage
        self.page.PageSheet.CellsU("PageWidth").FormulaU = f"{self.page_w} in"
        self.page.PageSheet.CellsU("PageHeight").FormulaU = f"{self.page_h} in"

        # 尝试打开流程图模具（兼容新老路径）
        try:
            stencil_path = _try_template([
                os.path.join(legacy_root, "Flowchart", "BASFLO_M.vssx"),
                os.path.join(office_dir, "Visio Content", "2052", "BASFLO_M.VSSX"),
                os.path.join(office_dir, "Visio Content", "1033", "BASFLO_M.VSSX"),
            ])
            if stencil_path:
                self.stencil = self.visio.Documents.OpenEx(
                    stencil_path, 4  # visOpenDocked
                )
        except Exception:
            pass

        # 添加标题（模板风格）
        if self.title:
            # Visio 2016+ 没有 DrawText，用 DrawRectangle + Text
            try:
                title_shape = self.page.DrawText(
                    self.title, 1, self.page_h - 0.5, 10, self.page_h - 0.2
                )
            except Exception:
                title_shape = self.page.DrawRectangle(
                    1, self.page_h - 0.5, 10, self.page_h - 0.2
                )
                title_shape.Text = self.title
            # 模板风格标题：Times New Roman + SimSun, 14pt 加粗
            title_shape.CellsU("Char.Size").FormulaU = f"{FONT_SIZE_TITLE}pt"
            title_shape.CellsU("Char.Style").FormulaU = "1"  # bold
            self._set_asian_font(title_shape, FONT_ASIAN)
            self._set_latin_font(title_shape, FONT_LATIN)

        self._initialized = True
        self._next_x = 1.0
        self._next_y = self.page_h - 1.5

    # ── 字体辅助 ──────────────────────────────

    def _set_latin_font(self, shape, font_name: str):
        """设置西文字体（Char.Font — Visio 2016+ 仅承载西文字符）"""
        try:
            shape.CellsU("Char.Font").FormulaU = f'"{font_name}"'
        except Exception:
            pass

    def _set_asian_font(self, shape, font_name: str):
        """设置中文字体（Char.ComplexScriptFont — 承载中文/日文/韩文等非西文字符的回退字体）。

        原实现的 bug：把 FONT_ASIAN 写到 Char.Font 会覆盖西文字体设置，
        且 Visio 2016+ 的 Char.Font 不再用于中文，导致中文走默认字体（Calibri/空）。
        正确做法：Char.Font 管西文，Char.ComplexScriptFont 管非西文。
        """
        try:
            shape.CellsU("Char.ComplexScriptFont").FormulaU = f'"{font_name}"'
        except Exception:
            pass

    def _apply_font(self, shape):
        """对形状应用统一的 Times New Roman（西文）+ SimSun（中文）字体设置。

        顺序很重要：先设中文（ComplexScriptFont）作为回退，再设西文（Char.Font）。
        这样西文字符用 Times New Roman，中文字符 fallback 到 SimSun。
        """
        self._set_asian_font(shape, FONT_ASIAN)
        self._set_latin_font(shape, FONT_LATIN)

    # ── 形状获取 ──────────────────────────────

    def _get_stencil_shape(self, shape_type: str):
        """从模具获取形状"""
        master_name = self.SHAPES.get(shape_type, "Process")

        if self.stencil:
            try:
                return self.stencil.Masters.ItemU(master_name)
            except Exception:
                pass

        for doc in self.visio.Documents:
            try:
                return doc.Masters.ItemU(master_name)
            except Exception:
                continue

        return None

    # ── 形状添加 ──────────────────────────────

    def _add_shape(self, text: str, shape_type: str = "process",
                   phase: str = "", x: float = None, y: float = None,
                   w: float = SIZE_MAIN_W, h: float = SIZE_MAIN_H) -> object:
        """添加形状到页面"""
        self._init_visio()

        if x is None:
            x = self._next_x
        if y is None:
            y = self._next_y

        # 尝试从模具获取形状
        master = self._get_stencil_shape(shape_type)

        if master:
            shape = self.page.Drop(master, x + w/2, y - h/2)
            shape.CellsU("Width").FormulaU = f"{w} in"
            shape.CellsU("Height").FormulaU = f"{h} in"
        else:
            # 降级：用 DrawRectangle 绘制矩形
            shape = self.page.DrawRectangle(x, y - h, x + w, y)

        # 设置文字
        shape.Text = text
        shape.CellsU("Para.HorzAlign").FormulaU = "1"  # 居中

        # 字体设置：Times New Roman + SimSun（与模板对齐）
        self._apply_font(shape)

        # 字号（10pt 默认，模板标准）
        shape.CellsU("Char.Size").FormulaU = f"{FONT_SIZE_NODE}pt"

        # 文字颜色：黑色
        try:
            shape.CellsU("Char.Color").FormulaU = (
                f"RGB({TEXT_COLOR_RGB[0]},{TEXT_COLOR_RGB[1]},{TEXT_COLOR_RGB[2]})"
            )
        except Exception:
            pass

        # 边框样式：黑色细线
        try:
            shape.CellsU("LineColor").FormulaU = (
                f"RGB({STROKE_COLOR_RGB[0]},{STROKE_COLOR_RGB[1]},{STROKE_COLOR_RGB[2]})"
            )
            shape.CellsU("LineWeight").FormulaU = f"{LINE_WEIGHT_IN} in"
        except Exception:
            pass

        self.shapes.append(shape)
        self._shape_ids.append(shape.ID)

        # 更新下一个位置
        if self.direction == "vertical":
            self._next_y = y - h - 0.25
        else:
            self._next_x = x + w + 0.3

        return shape

    # ── 公开 API ──────────────────────────────

    def add_start(self, text: str = "开始") -> object:
        return self._add_shape(text, "terminal",
                               w=SIZE_TERMINAL_W, h=SIZE_TERMINAL_H)

    def add_end(self, text: str = "结束") -> object:
        return self._add_shape(text, "terminal",
                               w=SIZE_TERMINAL_W, h=SIZE_TERMINAL_H)

    def add_process(self, text: str, phase: str = "analysis") -> object:
        return self._add_shape(text, "process", phase=phase,
                               w=SIZE_MAIN_W, h=SIZE_MAIN_H)

    def add_decision(self, text: str, phase: str = "check") -> object:
        return self._add_shape(text, "decision", phase=phase,
                               w=SIZE_DECISION_W, h=SIZE_DECISION_H)

    def add_io(self, text: str, phase: str = "data") -> object:
        return self._add_shape(text, "io", phase=phase,
                               w=SIZE_MAIN_W, h=SIZE_MAIN_H)

    def add_subprocess(self, text: str, phase: str = "analysis") -> object:
        return self._add_shape(text, "subprocess", phase=phase,
                               w=SIZE_SUB_W, h=SIZE_SUB_H)

    def add_database(self, text: str, phase: str = "data") -> object:
        return self._add_shape(text, "database", phase=phase,
                               w=SIZE_MAIN_W, h=SIZE_MAIN_H + 0.1)

    def add_annotation(self, text: str) -> object:
        """添加注释（与模板 ID=7/8 一致：小矩形细线）"""
        return self._add_shape(text, "annotation",
                               w=SIZE_ANNOTATION_W, h=SIZE_ANNOTATION_H)

    # ── 连线 ──────────────────────────────────

    def connect_shapes(self, src_idx: int, dst_idx: int,
                       label: str = "", with_arrow: bool = None,
                       style: str = "solid"):
        """连接两个形状（按添加顺序的索引）

        默认无箭头（与模板 EndArrow=0 对齐），
        通过 with_arrow=True 可单独启用箭头。
        style 可选 "solid" / "dashed" / "dotted"（v1.5.0 新增）。
        """
        self._init_visio()
        if src_idx >= len(self.shapes) or dst_idx >= len(self.shapes):
            raise IndexError("形状索引越界")

        src = self.shapes[src_idx]
        dst = self.shapes[dst_idx]

        use_arrow = self.with_arrows if with_arrow is None else with_arrow
        arrow_value = 5 if use_arrow else END_ARROW  # 5 = 实心箭头

        # 使用 Visio 的 Connector 连接（v1.5.1：Page.Drop(connector_master) + rectilinear routing）
        connector = None
        # 优先：从已打开的模具 Drop Dynamic connector master
        try:
            if self.stencil:
                connector_master = self.stencil.Masters.ItemU(
                    self.CONNECTOR_MASTER
                )
                connector = self.page.Drop(connector_master, 0, 0)
        except Exception:
            pass

        if connector is None:
            # 降级：用 DrawLine（兜底，会产生斜线）
            connector = self.page.DrawLine(0, 0, 1, 1)

        # GlueTo 源/目标（粘到中心点）
        try:
            connector.CellsU("BeginX").GlueTo(src.CellsU("PinX"))
            connector.CellsU("EndX").GlueTo(dst.CellsU("PinX"))
        except Exception:
            pass

        # 强制 rectilinear 路由（v1.5.1：防止 Visio 退化为对角线）
        try:
            connector.CellsU("ShapeRouteStyle").FormulaU = "16"  # visLORouteRectilinear
        except Exception:
            pass

        # 端点箭头（默认无箭头）
        connector.CellsU("EndArrow").FormulaU = str(arrow_value)

        # 线色与线宽（与模板对齐）
        try:
            connector.CellsU("LineColor").FormulaU = (
                f"RGB({STROKE_COLOR_RGB[0]},"
                f"{STROKE_COLOR_RGB[1]},"
                f"{STROKE_COLOR_RGB[2]})"
            )
            connector.CellsU("LineWeight").FormulaU = f"{LINE_WEIGHT_IN} in"
        except Exception:
            pass

        # 线型（v1.5.0 新增）：dashed / dotted
        if style and style != "solid":
            # Visio LinePattern: 1=solid, 2=dashed, 3=dotted
            pattern = {"dashed": 2, "dotted": 3}.get(style, 1)
            try:
                connector.CellsU("LinePattern").FormulaU = str(pattern)
            except Exception:
                pass

        # 标签
        if label:
            connector.Text = label
            try:
                connector.CellsU("Char.Size").FormulaU = f"{FONT_SIZE_LABEL}pt"
                self._apply_font(connector)
            except Exception:
                pass

    def auto_connect(self):
        """按添加顺序自动连接所有形状（默认无箭头）"""
        for i in range(len(self.shapes) - 1):
            self.connect_shapes(i, i + 1)

    # ── 从 DiagramSpec 构建（v1.5.0 新增） ───────

    @classmethod
    def from_spec(cls, spec, filepath: str, **kwargs):
        """
        从 DiagramSpec 构建 Visio 流程图（数据驱动入口）。

        用法：
            from natural_language_parser import parse
            spec = parse("开始 → 输入 → 校验 → 首页 → 结束")
            VisioFlowchart.from_spec(spec, "out.vsdx").save()

        可选参数：
            node_positions: Dict[str, tuple] —— 指定节点 (x, y, w, h)，
                单位英寸；用于架构图分层布局。例：
                {"Web前端": (3.5, 7.0, 1.5, 0.5), ...}
        """
        # 延迟导入避免循环依赖
        from dsl_spec import (
            NODE_KIND_START, NODE_KIND_END, NODE_KIND_PROCESS,
            NODE_KIND_DECISION, NODE_KIND_IO_INPUT, NODE_KIND_IO_OUTPUT,
            NODE_KIND_SUBPROCESS, NODE_KIND_DATABASE, NODE_KIND_ANNOTATION,
        )

        # 触发一致性校验并保留 warnings
        for w in spec.validate():
            spec.warnings.append(w)

        # 先 pop 出专用参数，剩下的透传给 __init__
        node_positions = kwargs.pop("node_positions", None) or {}

        vf = cls(
            filepath,
            title=spec.title,
            direction=spec.direction,
            with_arrows=spec.with_arrows,
            **kwargs,
        )

        # 节点 text → 整数索引（用于 connect_shapes）
        text_to_idx: Dict[str, int] = {}

        for ns in spec.nodes:
            kind = ns.kind
            phase = ns.phase or "analysis"
            # 在 add 前捕获索引（add_* 返回 Shape 对象，connect_shapes 期望 int）
            idx = len(vf.shapes)
            pos = node_positions.get(ns.text)
            if pos is not None:
                x, y, w, h = pos
                # 直接调用 _add_shape 传位置
                if kind == NODE_KIND_START:
                    vf.add_start(ns.text)
                elif kind == NODE_KIND_END:
                    vf.add_end(ns.text)
                elif kind == NODE_KIND_DECISION:
                    vf.add_decision(ns.text, phase=phase)
                elif kind in (NODE_KIND_IO_INPUT, NODE_KIND_IO_OUTPUT):
                    vf.add_io(ns.text, phase=phase)
                elif kind == NODE_KIND_SUBPROCESS:
                    vf.add_subprocess(ns.text, phase=phase)
                elif kind == NODE_KIND_DATABASE:
                    vf.add_database(ns.text, phase=phase)
                elif kind == NODE_KIND_ANNOTATION:
                    vf.add_annotation(ns.text)
                else:
                    vf.add_process(ns.text, phase=phase)
                # 移动到指定位置 + 改尺寸
                shape = vf.shapes[-1]
                shape.CellsU("PinX").FormulaU = f"{x + w/2} in"
                shape.CellsU("PinY").FormulaU = f"{y + h/2} in"
                shape.CellsU("Width").FormulaU = f"{w} in"
                shape.CellsU("Height").FormulaU = f"{h} in"
            else:
                if kind == NODE_KIND_START:
                    vf.add_start(ns.text)
                elif kind == NODE_KIND_END:
                    vf.add_end(ns.text)
                elif kind == NODE_KIND_DECISION:
                    vf.add_decision(ns.text, phase=phase)
                elif kind in (NODE_KIND_IO_INPUT, NODE_KIND_IO_OUTPUT):
                    vf.add_io(ns.text, phase=phase)
                elif kind == NODE_KIND_SUBPROCESS:
                    vf.add_subprocess(ns.text, phase=phase)
                elif kind == NODE_KIND_DATABASE:
                    vf.add_database(ns.text, phase=phase)
                elif kind == NODE_KIND_ANNOTATION:
                    vf.add_annotation(ns.text)
                else:
                    vf.add_process(ns.text, phase=phase)
            text_to_idx[ns.text] = idx

        # 边
        for es in spec.edges:
            src_idx = text_to_idx.get(es.src_text)
            dst_idx = text_to_idx.get(es.dst_text)
            if src_idx is None or dst_idx is None:
                spec.warnings.append(
                    f"边引用未定义节点: {es.src_text!r}→{es.dst_text!r}（已跳过）"
                )
                continue
            vf.connect_shapes(
                src_idx, dst_idx,
                label=es.label,
                style=es.style,
            )

        return vf

    # ── 保存 ──────────────────────────────────

    def save(self):
        """保存 Visio 文件"""
        self._init_visio()

        save_path = self.filepath
        if not save_path.endswith('.vsdx'):
            save_path += '.vsdx'

        try:
            self.doc.SaveAs(save_path)
            print(f"✅ Visio 文件已生成: {save_path}")
        finally:
            try:
                self.visio.Quit()
            except Exception:
                pass
            pythoncom.CoUninitialize()
            self._initialized = False


# ── 演示 ─────────────────────────────────────────

def demo():
    """演示：生成与论文.vsdx 模板一致的 Visio 流程图"""
    vf = VisioFlowchart(
        "示例_深度学习流程.vsdx",
        title="基于深度学习的图像分类研究流程",
        with_arrows=False,  # 模板无箭头
    )

    vf.add_start("开始")
    vf.add_process("数据采集", phase="data")
    vf.add_process("数据预处理", phase="preprocess")
    vf.add_decision("数据质量检查？", phase="check")
    vf.add_process("模型训练", phase="analysis")
    vf.add_subprocess("交叉验证", phase="verify")
    vf.add_io("实验报告", phase="result")
    vf.add_end("结束")

    vf.auto_connect()
    vf.save()


if __name__ == "__main__":
    demo()