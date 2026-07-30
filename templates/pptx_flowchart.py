#!/usr/bin/env python3
r"""
PowerPoint 科研流程图生成器（与论文.vsdx 模板样式对齐）
使用 python-pptx 在 PPTX 中绘制可编辑的流程图。

依赖: pip install python-pptx

样式规范（来自论文模板 vsdx）：
  - 西文字体: Times New Roman
  - 中文字体: SimSun（宋体）
  - 字号: 10pt 节点正文 / 14pt 标题
  - 节点形状: 矩形（白底黑边）
  - 节点尺寸（英寸）: 主流程 1.496×0.46, 子流程 1.378×0.2
  - 连接线: 端点直连两点直线，无箭头（与模板 EndArrow=0 一致）
  - 边框: 黑色 1pt

用法:
    from pptx_flowchart import PptxFlowchart
    fc = PptxFlowchart("output.pptx", title="实验流程")
    fc.add_process("数据采集", phase="data")
    fc.save()
"""

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.dml.color import RGBColor
from typing import Optional, Tuple, Dict

# v2.0：连接点定位统一走 connection_point 抽象层
from connection_point import (
    get_connection_point,
    BACKEND_PPTX,
)


# ── 样式常量（与论文.vsdx 模板对齐） ──────────────

# 字体
FONT_LATIN = "Times New Roman"
FONT_ASIAN = "SimSun"

# 字号（pt）
FONT_SIZE_NODE = 10.0
FONT_SIZE_TITLE = 14.0
FONT_SIZE_LABEL = 9.0

# 文字颜色（黑色，对齐模板）
TEXT_COLOR = RGBColor(0x00, 0x00, 0x00)

# 边框颜色（黑色）
STROKE_COLOR = RGBColor(0x00, 0x00, 0x00)
ARROW_COLOR = RGBColor(0x00, 0x00, 0x00)  # 即便无箭头，也保持黑色一致

# 填充色（白底，对齐模板）
FILL_COLOR = RGBColor(0xFF, 0xFF, 0xFF)

# 节点尺寸（英寸，与模板原值一致）
SIZE_MAIN_W = 1.496
SIZE_MAIN_H = 0.460
SIZE_SUB_W = 1.378
SIZE_SUB_H = 0.200
SIZE_TERMINAL_W = 1.5
SIZE_TERMINAL_H = 0.4
SIZE_DECISION_W = 2.0
SIZE_DECISION_H = 0.8
SIZE_ANNOTATION_W = 1.0
SIZE_ANNOTATION_H = 0.2

# 边线粗细（pt）
LINE_WEIGHT_PT = 1.0


# ── PptxFlowchart 主类 ─────────────────────────

class PptxFlowchart:
    """PowerPoint 流程图生成器（与论文.vsdx 模板对齐）。"""

    def __init__(self, filepath: str, title: str = "",
                 direction: str = "vertical",
                 slide_width: float = 10.0, slide_height: float = 11.5,
                 with_arrows: bool = False):
        """
        Args:
            filepath: 输出 .pptx 文件路径
            title: 流程图标题
            direction: vertical 或 horizontal
            slide_width: 幻灯片宽度（英寸）
            slide_height: 幻灯片高度（英寸）
            with_arrows: 是否带箭头（默认 False 对齐模板）
        """
        self.filepath = filepath
        self.title = title
        self.direction = direction
        self.slide_w = slide_width
        self.slide_h = slide_height
        self.with_arrows = with_arrows

        self.prs = Presentation()
        self.prs.slide_width = Inches(slide_width)
        self.prs.slide_height = Inches(slide_height)

        layout = self.prs.slide_layouts[6]  # blank layout
        self.slide = self.prs.slides.add_slide(layout)

        self.shapes = []
        self._node_w = SIZE_MAIN_W
        self._node_h = SIZE_MAIN_H
        self._h_gap = 0.3
        self._v_gap = 0.2
        self._next_x = 0.0
        self._next_y = 0.0
        self._center_x = slide_width / 2

        # 标题（Times New Roman + SimSun, 14pt 加粗）
        if title:
            tx = Inches(0.5)
            ty = Inches(0.2)
            tw = Inches(slide_width - 1)
            th = Inches(0.5)
            title_box = self.slide.shapes.add_textbox(tx, ty, tw, th)
            tf = title_box.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = title
            p.font.name = FONT_LATIN
            p.font.size = Pt(FONT_SIZE_TITLE)
            p.font.bold = True
            p.font.color.rgb = TEXT_COLOR
            # 设置中文（Asian）字体
            self._set_eastasian_font(p, FONT_ASIAN)
            p.alignment = PP_ALIGN.CENTER
            self._next_y = 1.0
            # 垂直模式下，_next_x 不再使用；每个节点按当前 w 重新居中
            self._next_x = 0  # 占位，实际 _add_shape 会忽略

    def _set_eastasian_font(self, paragraph, font_name: str):
        """设置段落的中文字体（python-pptx 通过 XML 直接写入）"""
        from pptx.oxml.ns import qn
        rPr = paragraph._pPr if paragraph._pPr is not None else paragraph._p.get_or_add_pPr()
        # 添加或更新 eastAsia 字体
        for run in paragraph.runs:
            rPr = run._r.get_or_add_rPr()
            # 删除已有 eastAsia
            for ea in rPr.findall(qn('a:ea')):
                rPr.remove(ea)
            ea = rPr.makeelement(qn('a:ea'), {'typeface': font_name})
            rPr.append(ea)

    def _apply_font(self, shape):
        """对形状内文字应用 Times New Roman + SimSun 字体"""
        tf = shape.text_frame
        for para in tf.paragraphs:
            for run in para.runs:
                run.font.name = FONT_LATIN
                run.font.size = Pt(FONT_SIZE_NODE)
                run.font.color.rgb = TEXT_COLOR
                # 设置中文 Asian 字体
                from pptx.oxml.ns import qn
                rPr = run._r.get_or_add_rPr()
                for ea in rPr.findall(qn('a:ea')):
                    rPr.remove(ea)
                ea = rPr.makeelement(qn('a:ea'), {'typeface': FONT_ASIAN})
                rPr.append(ea)

    def _add_shape(self, text: str, shape_type: str = "process",
                   phase: str = "", w: float = None, h: float = None,
                   x: float = None, y: float = None):
        """添加流程图形状（白底黑边矩形，对齐模板）"""
        w = w or self._node_w
        h = h or self._node_h
        # 垂直模式：所有节点按当前 w 重新居中（保证菱形/矩形/起止统一中轴线）
        if self.direction == "vertical" and x is None:
            x = self._center_x - w / 2
        else:
            x = x if x is not None else self._next_x
        y = y if y is not None else self._next_y

        # 形状类型映射（模板统一为矩形，决策用菱形）
        shape_map = {
            "process":    MSO_SHAPE.RECTANGLE,        # 模板直角矩形
            "decision":   MSO_SHAPE.DIAMOND,          # ISO 5807 菱形
            "terminal":   MSO_SHAPE.RECTANGLE,        # 模板起止为矩形
            "io":         MSO_SHAPE.PARALLELOGRAM,    # ISO 5807 平行四边形
            "subprocess": MSO_SHAPE.RECTANGLE,       # 双线矩形
            "database":   MSO_SHAPE.CAN,              # 圆柱体
            "annotation": MSO_SHAPE.RECTANGLE,        # 注释小矩形
        }
        mso_shape = shape_map.get(shape_type, MSO_SHAPE.RECTANGLE)

        left = Inches(x)
        top = Inches(y)
        width = Inches(w)
        height = Inches(h)

        shape = self.slide.shapes.add_shape(mso_shape, left, top, width, height)

        # 填充：白色（与模板对齐）
        shape.fill.solid()
        shape.fill.fore_color.rgb = FILL_COLOR

        # 边框：黑色 1pt
        shape.line.color.rgb = STROKE_COLOR
        shape.line.width = Pt(LINE_WEIGHT_PT)

        # 文字
        tf = shape.text_frame
        tf.word_wrap = True
        tf.auto_size = None
        tf.paragraphs[0].text = text
        tf.paragraphs[0].font.size = Pt(FONT_SIZE_NODE)
        tf.paragraphs[0].font.color.rgb = TEXT_COLOR
        tf.paragraphs[0].alignment = PP_ALIGN.CENTER
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE

        # 应用 Times New Roman + SimSun
        self._apply_font(shape)

        # 子流程双边框（添加内矩形）
        if shape_type == "subprocess":
            inner = self.slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE,
                Inches(x + 0.04), Inches(y + 0.04),
                Inches(w - 0.08), Inches(h - 0.08)
            )
            inner.fill.background()
            inner.line.color.rgb = STROKE_COLOR
            inner.line.width = Pt(LINE_WEIGHT_PT)

        self.shapes.append(shape)

        # 更新位置
        if self.direction == "vertical":
            self._next_y = y + h + self._v_gap
        else:
            self._next_x = x + w + self._h_gap

        return shape

    # ── 公开 API ──────────────────────────────

    def add_start(self, text: str = "开始"):
        return self._add_shape(text, "terminal",
                               w=SIZE_TERMINAL_W, h=SIZE_TERMINAL_H)

    def add_end(self, text: str = "结束"):
        return self._add_shape(text, "terminal",
                               w=SIZE_TERMINAL_W, h=SIZE_TERMINAL_H)

    def add_process(self, text: str, phase: str = "analysis"):
        return self._add_shape(text, "process", phase=phase,
                               w=SIZE_MAIN_W, h=SIZE_MAIN_H)

    def add_decision(self, text: str, phase: str = "check"):
        return self._add_shape(text, "decision", phase=phase,
                               w=SIZE_DECISION_W, h=SIZE_DECISION_H)

    def add_io(self, text: str, phase: str = "data"):
        return self._add_shape(text, "io", phase=phase,
                               w=SIZE_MAIN_W, h=SIZE_MAIN_H)

    def add_subprocess(self, text: str, phase: str = "analysis"):
        return self._add_shape(text, "subprocess", phase=phase,
                               w=SIZE_SUB_W, h=SIZE_SUB_H)

    def add_database(self, text: str, phase: str = "data"):
        return self._add_shape(text, "database", phase=phase,
                               w=SIZE_MAIN_W, h=SIZE_MAIN_H + 0.1)

    def add_annotation(self, text: str):
        """注释节点（与模板 ID=7/8 一致：小矩形细线）"""
        return self._add_shape(text, "annotation",
                               w=SIZE_ANNOTATION_W, h=SIZE_ANNOTATION_H)

    # ── 连线 ──────────────────────────────────

    def connect(self, src_idx: int, dst_idx: int, label: str = "",
                with_arrow: bool = None, style: str = "solid"):
        """连接两个形状（默认无箭头，与模板 EndArrow=0 对齐）

        style 可选 "solid" / "dashed" / "dotted"（v1.5.0 新增）。
        """
        if src_idx >= len(self.shapes) or dst_idx >= len(self.shapes):
            raise IndexError("形状索引越界")

        src = self.shapes[src_idx]
        dst = self.shapes[dst_idx]

        use_arrow = self.with_arrows if with_arrow is None else with_arrow

        # v2.0：通过 connection_point 抽象层取连接点（不再硬编码 src 底中→dst 顶中）
        # 支持横向、菱形顶点；src/dst 可任意相对位置
        src_cp = get_connection_point(src, "auto", backend=BACKEND_PPTX, other=dst)
        dst_cp = get_connection_point(dst, "auto", backend=BACKEND_PPTX, other=src)

        # 添加连接线（MSO_CONNECTOR.STRAIGHT，端点直连）
        connector = self.slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            int(src_cp.x), int(src_cp.y),
            int(dst_cp.x), int(dst_cp.y),
        )
        connector.line.color.rgb = ARROW_COLOR
        connector.line.width = Pt(LINE_WEIGHT_PT)

        # 端点箭头
        if use_arrow:
            connector.line.end_marker_style = 2  # triangle arrow
        else:
            connector.line.end_marker_style = 0  # 无箭头（与模板一致）

        # 线型（v1.5.0 新增）：dashed / dotted
        if style and style != "solid":
            from pptx.enum.dml import MSO_LINE_DASH_STYLE
            dash_map = {
                "dashed": MSO_LINE_DASH_STYLE.DASH,        # 值 4
                "dotted": MSO_LINE_DASH_STYLE.ROUND_DOT,  # 值 3
            }
            if style in dash_map:
                try:
                    connector.line.dash_style = dash_map[style]
                except Exception:
                    pass

        # 标签
        if label:
            lx = int((src.left + dst.left) / 2) + Inches(0.3)
            ly = int((src.top + src.height + dst.top) / 2)
            tb = self.slide.shapes.add_textbox(lx, ly, Inches(0.6), Inches(0.3))
            tf = tb.text_frame
            tf.paragraphs[0].text = label
            tf.paragraphs[0].font.size = Pt(FONT_SIZE_LABEL)
            tf.paragraphs[0].font.color.rgb = TEXT_COLOR
            # 中文字体
            from pptx.oxml.ns import qn
            for run in tf.paragraphs[0].runs:
                run.font.name = FONT_LATIN
                rPr = run._r.get_or_add_rPr()
                for ea in rPr.findall(qn('a:ea')):
                    rPr.remove(ea)
                ea = rPr.makeelement(qn('a:ea'), {'typeface': FONT_ASIAN})
                rPr.append(ea)

    def auto_connect(self):
        """按添加顺序自动连接所有形状"""
        for i in range(len(self.shapes) - 1):
            self.connect(i, i + 1)

    # ── 从 DiagramSpec 构建（v1.5.0 新增） ───────

    @classmethod
    def from_spec(cls, spec, filepath: str, **kwargs):
        """
        从 DiagramSpec 构建 PPTX 流程图（数据驱动入口）。

        用法：
            from natural_language_parser import parse
            spec = parse("开始 → 输入 → 校验 → 首页 → 结束")
            PptxFlowchart.from_spec(spec, "out.pptx").save()

        可选参数：
            node_positions: Dict[str, tuple] —— 指定节点 (x, y, w, h)，
                单位英寸；用于架构图分层布局。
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

        pf = cls(
            filepath,
            title=spec.title,
            direction=spec.direction,
            with_arrows=spec.with_arrows,
            **kwargs,
        )

        # 节点 text → 整数索引（用于 connect）
        text_to_idx: Dict[str, int] = {}

        for ns in spec.nodes:
            kind = ns.kind
            phase = ns.phase or "analysis"
            # 在 add 前捕获索引（add_* 返回 Shape 对象，connect 期望 int）
            idx = len(pf.shapes)
            pos = node_positions.get(ns.text)
            if pos is not None:
                x, y, w, h = pos
                if kind == NODE_KIND_START:
                    pf.add_start(ns.text)
                elif kind == NODE_KIND_END:
                    pf.add_end(ns.text)
                elif kind == NODE_KIND_DECISION:
                    pf.add_decision(ns.text, phase=phase)
                elif kind in (NODE_KIND_IO_INPUT, NODE_KIND_IO_OUTPUT):
                    pf.add_io(ns.text, phase=phase)
                elif kind == NODE_KIND_SUBPROCESS:
                    pf.add_subprocess(ns.text, phase=phase)
                elif kind == NODE_KIND_DATABASE:
                    pf.add_database(ns.text, phase=phase)
                elif kind == NODE_KIND_ANNOTATION:
                    pf.add_annotation(ns.text)
                else:
                    pf.add_process(ns.text, phase=phase)
                shape = pf.shapes[-1]
                shape.left = Inches(x)
                shape.top = Inches(y)
                shape.width = Inches(w)
                shape.height = Inches(h)
            else:
                if kind == NODE_KIND_START:
                    pf.add_start(ns.text)
                elif kind == NODE_KIND_END:
                    pf.add_end(ns.text)
                elif kind == NODE_KIND_DECISION:
                    pf.add_decision(ns.text, phase=phase)
                elif kind in (NODE_KIND_IO_INPUT, NODE_KIND_IO_OUTPUT):
                    pf.add_io(ns.text, phase=phase)
                elif kind == NODE_KIND_SUBPROCESS:
                    pf.add_subprocess(ns.text, phase=phase)
                elif kind == NODE_KIND_DATABASE:
                    pf.add_database(ns.text, phase=phase)
                elif kind == NODE_KIND_ANNOTATION:
                    pf.add_annotation(ns.text)
                else:
                    pf.add_process(ns.text, phase=phase)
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
            pf.connect(
                src_idx, dst_idx,
                label=es.label,
                style=es.style,
            )

        return pf

    def save(self):
        """保存 PPTX 文件"""
        self.prs.save(self.filepath)
        print(f"✅ PPTX 流程图已生成: {self.filepath}")


# ── 演示 ─────────────────────────────────────────

def demo():
    fc = PptxFlowchart(
        "示例_深度学习流程.pptx",
        title="基于深度学习的图像分类研究流程",
        with_arrows=False,  # 模板无箭头
    )

    fc.add_start("开始")
    fc.add_io("CIFAR-10 数据集", phase="data")
    fc.add_process("数据增强与预处理", phase="data")
    fc.add_process("ResNet-50 模型构建", phase="analysis")
    fc.add_process("模型训练 (Adam)", phase="analysis")
    fc.add_decision("准确率 ≥ 90%？", phase="check")
    fc.add_subprocess("交叉验证", phase="verify")
    fc.add_io("实验报告", phase="result")
    fc.add_end("结束")

    fc.auto_connect()
    fc.save()


if __name__ == "__main__":
    demo()