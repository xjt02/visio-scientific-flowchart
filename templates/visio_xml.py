#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
Visio XML 直写生成器（不依赖 Visio COM，跨平台可用）。

策略：复制 ``default_template.vsdx`` 作为基础 zip 包，仅替换 ``visio/pages/page1.xml``。
所有节点 / 连线用**自定义 Geometry Section** 绘制，不依赖模板的 master 形状库
——即使模板缺少某种 master 也能正确渲染。

样式规范（与论文.vsdx 模板严格对齐）：
  - 西文字体 Times New Roman；中文字体 SimSun（AsianFont）
  - 节点字号 10pt；标题 14pt；连线标签 9pt
  - 边框 / 连线线宽 0.003333 in（≈ 0.24 pt，与模板 StyleSheet 8/9 原值一致）
  - 填充 白色 #FFFFFF，边框 黑色 #000000
  - 文字 0 留白（占满整个框 1.0W × 1.0H，完全对齐论文模板）
  - 默认带箭头 EndArrow=4（标准三角箭头，与模板 StyleSheet 9 对齐）；
    通过 with_arrows=False 可关闭。
  - v3.0：连接器简化为**两点直线**。

用法:
    from visio_xml import VisioXmlFlowchart

    fc = VisioXmlFlowchart("out.vsdx", title="实验流程")
    fc.add_node("开始", kind="terminal")
    fc.add_node("数据采集", kind="process")
    fc.add_node("数据质量检查", kind="decision")
    fc.add_node("结束", kind="terminal")
    fc.add_edge("开始", "数据采集")
    fc.add_edge("数据采集", "数据质量检查")
    fc.add_edge("数据质量检查", "结束", label="是")
    fc.save()
"""

import os
import zipfile
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional

# v2.0：连接点定位统一走 connection_point 抽象层
from connection_point import (
    get_connection_point,
    get_resolver,
    BACKEND_VISIO_XML,
)


_SENTINEL = None  # x/y 用 None 表示"未设置，等待 auto_layout 分配"


# ── 样式常量（与论文模板对齐） ──────────────────────────

FONT_LATIN = "Times New Roman"
FONT_ASIAN = "SimSun"

FONT_SIZE_NODE_PT = 10.0
FONT_SIZE_TITLE_PT = 14.0
FONT_SIZE_LABEL_PT = 9.0

# 线宽（英寸，与模板 StyleSheet 8/9 原值一致：0.003333 in ≈ 0.24 pt）
LINE_WEIGHT_IN = 0.003333333333333333

# 箭头缓冲：让 LineTo 终点停在矩形边界外 0.02 in（约 1.5 pt），
# 防止标准三角箭头（EndArrowSize=2）本体溢出进入矩形内部。
ARROW_GAP_IN = 0.02

# A4 纵向页面尺寸（英寸）
PAGE_W = 8.26771653543307
PAGE_H = 11.69291338582677

# 默认节点尺寸（英寸，与论文模板原值对齐）
SIZE_MAIN_W = 1.496
SIZE_MAIN_H = 0.460
SIZE_TERMINAL_W = 1.5
SIZE_TERMINAL_H = 0.4
SIZE_DECISION_W = 1.6
SIZE_DECISION_H = 0.9
SIZE_ANNOTATION_W = 1.0
SIZE_ANNOTATION_H = 0.2

# 节点垂直间距
NODE_V_GAP = 0.6
# 节点水平间距
NODE_H_GAP = 0.6
# 页面边距
PAGE_MARGIN = 0.6


# ── 节点 / 边数据结构 ─────────────────────────────

@dataclass
class XNode:
    """节点位置 + 样式。

    x / y 用 None 表示"未设置，等待 auto_layout 自动分配"。
    用户手动 set x / y 后该节点会跳过自动布局。
    """
    text: str
    kind: str = "process"          # process | decision | terminal | annotation
    phase: str = ""
    x: Optional[float] = _SENTINEL
    y: Optional[float] = _SENTINEL
    w: float = SIZE_MAIN_W
    h: float = SIZE_MAIN_H


@dataclass
class XEdge:
    src_text: str
    dst_text: str
    label: str = ""                 # 分支标注：是 / 否 / Y / N
    style: str = "solid"            # solid | dashed | dotted


# ── XML 工具 ────────────────────────────────────────

def _xml_escape(s: str) -> str:
    """XML 字符转义。"""
    return (s.replace("&", "&amp;")
             .replace("<", "&lt;")
             .replace(">", "&gt;"))


def _character_section(size_pt: float) -> str:
    """通用字体设置：Times New Roman（西文）+ SimSun（中文）。"""
    return (
        '<Section N="Character"><Row IX="0">'
        f'<Cell N="Font" V="{FONT_LATIN}"/>'
        f'<Cell N="Size" V="{size_pt / 72}" U="PT"/>'
        f'<Cell N="ComplexScriptFont" V="{FONT_LATIN}"/>'
        f'<Cell N="AsianFont" V="{FONT_ASIAN}"/>'
        '</Row></Section>'
        '<Section N="Paragraph"><Row IX="0"><Cell N="HorzAlign" V="1"/></Row></Section>'
    )


def _node_geometry(kind: str, w: float, h: float) -> str:
    """节点 Geometry Section —— 不依赖模板 master。"""
    if kind == "decision":
        # 菱形（4 顶点）：上 → 右 → 下 → 左 → 闭合
        return (
            '<Section N="Geometry" IX="0">'
            '<Cell N="NoFill" V="0"/><Cell N="NoLine" V="0"/>'
            f'<Row T="MoveTo" IX="1"><Cell N="X" V="{w/2}" F="Width*0.5"/><Cell N="Y" V="0" F="Height*0"/></Row>'
            f'<Row T="LineTo" IX="2"><Cell N="X" V="{w}" F="Width*1"/><Cell N="Y" V="{h/2}" F="Height*0.5"/></Row>'
            f'<Row T="LineTo" IX="3"><Cell N="X" V="{w/2}" F="Width*0.5"/><Cell N="Y" V="{h}" F="Height*1"/></Row>'
            f'<Row T="LineTo" IX="4"><Cell N="X" V="0" F="Width*0"/><Cell N="Y" V="{h/2}" F="Height*0.5"/></Row>'
            '<Row T="LineTo" IX="5"><Cell N="X" V="Geometry1.X1"/><Cell N="Y" V="Geometry1.Y1"/></Row>'
            '</Section>'
        )
    if kind == "annotation":
        # 小矩形（透明填充，无边框）—— 用于连线标签
        return (
            '<Section N="Geometry" IX="0">'
            '<Cell N="NoFill" V="1"/><Cell N="NoLine" V="1"/>'
            '<Row T="MoveTo" IX="1"><Cell N="X" V="0"/><Cell N="Y" V="0"/></Row>'
            f'<Row T="LineTo" IX="2"><Cell N="X" V="{w}"/><Cell N="Y" V="0"/></Row>'
            f'<Row T="LineTo" IX="3"><Cell N="X" V="{w}"/><Cell N="Y" V="{h}"/></Row>'
            f'<Row T="LineTo" IX="4"><Cell N="X" V="0"/><Cell N="Y" V="{h}"/></Row>'
            '<Row T="LineTo" IX="5"><Cell N="X" V="0"/><Cell N="Y" V="0"/></Row>'
            '</Section>'
        )
    # process / terminal / 默认矩形
    return (
        '<Section N="Geometry" IX="0">'
        '<Cell N="NoFill" V="0"/><Cell N="NoLine" V="0"/>'
        f'<Row T="MoveTo" IX="1"><Cell N="X" V="0" F="Width*0"/><Cell N="Y" V="0" F="Height*0"/></Row>'
        f'<Row T="LineTo" IX="2"><Cell N="X" V="{w}" F="Width*1"/><Cell N="Y" V="0" F="Height*0"/></Row>'
        f'<Row T="LineTo" IX="3"><Cell N="X" V="{w}" F="Width*1"/><Cell N="Y" V="{h}" F="Height*1"/></Row>'
        f'<Row T="LineTo" IX="4"><Cell N="X" V="0" F="Width*0"/><Cell N="Y" V="{h}" F="Height*1"/></Row>'
        '<Row T="LineTo" IX="5"><Cell N="X" V="Geometry1.X1"/><Cell N="Y" V="Geometry1.Y1"/></Row>'
        '</Section>'
    )


def _node_shape_xml(sid: int, node: "XNode") -> str:
    """构造节点 Shape XML 段。"""
    cx = node.x + node.w / 2
    cy = node.y + node.h / 2
    geo = _node_geometry(node.kind, node.w, node.h)
    name_map = {"process": "Process", "decision": "Decision",
                "terminal": "Terminator", "annotation": "Annotation"}
    return (
        f'<Shape ID="{sid}" NameU="{name_map.get(node.kind, "Process")}" '
        f'Name="{_xml_escape(node.text)}" Type="Shape">'
        f'<Cell N="PinX" V="{cx}"/><Cell N="PinY" V="{cy}"/>'
        f'<Cell N="Width" V="{node.w}"/><Cell N="Height" V="{node.h}"/>'
        f'<Cell N="LocPinX" V="{node.w/2}" F="Width*0.5"/>'
        f'<Cell N="LocPinY" V="{node.h/2}" F="Height*0.5"/>'
        # 文字 0 留白占满（与论文模板对齐）
        f'<Cell N="TxtPinX" V="{node.w/2}" F="Width*0.5"/>'
        f'<Cell N="TxtPinY" V="{node.h/2}" F="Height*0.5"/>'
        f'<Cell N="TxtWidth" V="{node.w}" F="Width*1.0"/>'
        f'<Cell N="TxtHeight" V="{node.h}" F="Height*1.0"/>'
        f'<Cell N="TxtLocPinX" V="{node.w/2}" F="TxtWidth*0.5"/>'
        f'<Cell N="TxtLocPinY" V="{node.h/2}" F="TxtHeight*0.5"/>'
        '<Cell N="FillForegnd" V="#ffffff"/>'
        '<Cell N="LineColor" V="#000000"/>'
        f'<Cell N="LineWeight" V="{LINE_WEIGHT_IN}" U="PT"/>'
        '<Cell N="LinePattern" V="1"/>'
        f'{_character_section(FONT_SIZE_NODE_PT)}'
        f'{geo}'
        f'<Text><cp IX="0"/>{_xml_escape(node.text)}</Text>'
        '</Shape>'
    )


def _label_xml(
    pts: List[Tuple[float, float]], label: str,
) -> Tuple[str, str]:
    """label 居中放在连线中点。

    pts 是相对坐标（已平移到 bbox 原点）。
    返回 (char_and_txt_props_xml, label_text_xml)
    """
    if not label:
        return "", ""
    bx = min(p[0] for p in pts)
    by = min(p[1] for p in pts)
    bw = max(p[0] for p in pts) - bx
    bh = max(p[1] for p in pts) - by

    # 标签尺寸：9pt 字号 ≈ 0.125 in 高；中文字符宽度 ≈ 0.12 in
    text_h = 0.18
    text_w = max(0.5, len(label) * 0.12 + 0.05)

    # label 居中放在连线 bbox 中心
    cx, cy = bw / 2, bh / 2

    pin_cx = bx + bw / 2
    pin_cy = by + bh / 2
    tx = cx - pin_cx
    ty = cy - pin_cy

    char_section = (
        '<Section N="Character"><Row IX="0">'
        f'<Cell N="Font" V="{FONT_LATIN}"/>'
        f'<Cell N="Size" V="{FONT_SIZE_LABEL_PT/72}" U="PT"/>'
        f'<Cell N="ComplexScriptFont" V="{FONT_LATIN}"/>'
        f'<Cell N="AsianFont" V="{FONT_ASIAN}"/>'
        '</Row></Section>'
    )
    txt_props = (
        f'<Cell N="TxtPinX" V="{tx}"/>'
        f'<Cell N="TxtPinY" V="{ty}"/>'
        f'<Cell N="TxtWidth" V="{text_w}"/>'
        f'<Cell N="TxtHeight" V="{text_h}"/>'
        f'<Cell N="TxtLocPinX" V="{text_w/2}"/>'
        f'<Cell N="TxtLocPinY" V="{text_h/2}"/>'
    )
    return char_section + txt_props, f'<Text><cp IX="0"/>{_xml_escape(label)}</Text>'


# ── 端点直连路径（两点直线，BeginX/EndX） ────

# v2.0：内部轻量 node-like 容器，仅用于把分散的 (cx, cy, w, h, kind)
# 参数打包喂给 connection_point resolver。XNode 自身也满足此协议。
class _NodeLike:
    __slots__ = ("x", "y", "w", "h", "kind")

    def __init__(self, cx: float, cy: float, w: float, h: float, kind: str):
        # 居中坐标 → 左上角坐标
        self.x = cx - w / 2
        self.y = cy - h / 2
        self.w = w
        self.h = h
        self.kind = kind


def _connector_path(
    src_cx: float, src_cy: float, src_w: float, src_h: float, src_kind: str,
    dst_cx: float, dst_cy: float, dst_w: float, dst_h: float, dst_kind: str,
) -> Tuple[List[Tuple[float, float]], float, float, float, float]:
    """构造两点直线连接。

    端点按 VisioXmlResolver 智能选择：
      - src 端（出度端）：按 src 中心 → dst 中心方向选 src 出边
      - dst 端（入度端）：按 dst 中心 → src 中心方向选 dst 入边
    """
    src_node = _NodeLike(src_cx, src_cy, src_w, src_h, src_kind)
    dst_node = _NodeLike(dst_cx, dst_cy, dst_w, dst_h, dst_kind)
    src_cp = get_connection_point(
        src_node, "auto", backend=BACKEND_VISIO_XML, other=dst_node,
    )
    dst_cp = get_connection_point(
        dst_node, "auto", backend=BACKEND_VISIO_XML, other=src_node,
    )
    begin_x, begin_y = src_cp.x, src_cp.y
    end_x, end_y = dst_cp.x, dst_cp.y

    # 箭头缓冲：线段两端向内 ARROW_GAP_IN
    if abs(begin_x - end_x) < 0.01:
        if end_y > begin_y:
            pts = [(begin_x, begin_y + ARROW_GAP_IN),
                   (end_x,   end_y   - ARROW_GAP_IN)]
        else:
            pts = [(begin_x, begin_y - ARROW_GAP_IN),
                   (end_x,   end_y   + ARROW_GAP_IN)]
    elif abs(begin_y - end_y) < 0.01:
        if end_x > begin_x:
            pts = [(begin_x + ARROW_GAP_IN, begin_y),
                   (end_x   - ARROW_GAP_IN, end_y)]
        else:
            pts = [(begin_x - ARROW_GAP_IN, begin_y),
                   (end_x   + ARROW_GAP_IN, end_y)]
    else:
        # 异列：直接对角连接（不画折线）
        pts = [(begin_x, begin_y), (end_x, end_y)]

    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    bx = min(xs)
    by = min(ys)
    w = max(xs) - bx or 0.001
    h = max(ys) - by or 0.001

    rel_pts = [(x - bx, y - by) for (x, y) in pts]
    pin_x = bx + w / 2
    pin_y = by + h / 2
    return rel_pts, pin_x, pin_y, w, h


def _connector_shape_xml(
    sid: int, src: XNode, dst: XNode,
    label: str = "", style: str = "solid", with_arrow: bool = True,
) -> str:
    """构造连接器 Shape XML 段（两点直线几何）。"""
    pts, pin_x, pin_y, w, h = _connector_path(
        src.x + src.w / 2, src.y + src.h / 2, src.w, src.h, src.kind,
        dst.x + dst.w / 2, dst.y + dst.h / 2, dst.w, dst.h, dst.kind,
    )
    line_pattern = {"solid": 1, "dashed": 2, "dotted": 3}.get(style, 1)
    end_arrow = 4 if with_arrow else 0

    geo = '<Section N="Geometry" IX="0"><Cell N="NoFill" V="1"/><Cell N="NoLine" V="0"/>'
    geo += f'<Row T="MoveTo" IX="1"><Cell N="X" V="{pts[0][0]}"/><Cell N="Y" V="{pts[0][1]}"/></Row>'
    for i, (x, y) in enumerate(pts[1:], 2):
        geo += f'<Row T="LineTo" IX="{i}"><Cell N="X" V="{x}"/><Cell N="Y" V="{y}"/></Row>'
    geo += '</Section>'

    label_section, label_text = _label_xml(pts, label)

    return (
        f'<Shape ID="{sid}" NameU="Dynamic connector" Name="连接线" Type="Shape">'
        f'<Cell N="PinX" V="{pin_x}"/><Cell N="PinY" V="{pin_y}"/>'
        f'<Cell N="Width" V="{w}"/><Cell N="Height" V="{h}"/>'
        f'<Cell N="LocPinX" V="{w/2}" F="Width*0.5"/>'
        f'<Cell N="LocPinY" V="{h/2}" F="Height*0.5"/>'
        '<Cell N="LineColor" V="#000000"/>'
        f'<Cell N="LineWeight" V="{LINE_WEIGHT_IN}" U="PT"/>'
        f'<Cell N="LinePattern" V="{line_pattern}"/>'
        '<Cell N="BeginArrow" V="0"/>'
        f'<Cell N="EndArrow" V="{end_arrow}"/>'
        '<Cell N="EndArrowSize" V="2"/>'
        f'{geo}'
        f'{label_section}'
        f'{label_text}'
        '</Shape>'
    )


def _title_shape_xml(sid: int, title: str) -> str:
    """标题（页面顶部居中）。"""
    title_w = PAGE_W - 1.0
    title_h = 0.4
    pin_x = PAGE_W / 2
    pin_y = PAGE_H - 0.4
    geo = (
        '<Section N="Geometry" IX="0">'
        '<Cell N="NoFill" V="1"/><Cell N="NoLine" V="1"/>'
        '<Row T="MoveTo" IX="1"><Cell N="X" V="0"/><Cell N="Y" V="0"/></Row>'
        '<Row T="LineTo" IX="2"><Cell N="X" V="1"/><Cell N="Y" V="0"/></Row>'
        '<Row T="LineTo" IX="3"><Cell N="X" V="1"/><Cell N="Y" V="1"/></Row>'
        '<Row T="LineTo" IX="4"><Cell N="X" V="0"/><Cell N="Y" V="1"/></Row>'
        '<Row T="LineTo" IX="5"><Cell N="X" V="0"/><Cell N="Y" V="0"/></Row>'
        '</Section>'
    )
    return (
        f'<Shape ID="{sid}" NameU="Title" Name="标题" Type="Shape">'
        f'<Cell N="PinX" V="{pin_x}"/><Cell N="PinY" V="{pin_y}"/>'
        f'<Cell N="Width" V="{title_w}"/><Cell N="Height" V="{title_h}"/>'
        f'<Cell N="LocPinX" V="{title_w/2}" F="Width*0.5"/>'
        f'<Cell N="LocPinY" V="{title_h/2}" F="Height*0.5"/>'
        '<Cell N="FillForegnd" V="#ffffff"/>'
        '<Cell N="LineColor" V="#ffffff"/>'
        '<Cell N="LineWeight" V="0" U="PT"/>'
        '<Section N="Character"><Row IX="0">'
        f'<Cell N="Font" V="{FONT_LATIN}"/>'
        f'<Cell N="Size" V="{FONT_SIZE_TITLE_PT/72}" U="PT"/>'
        f'<Cell N="ComplexScriptFont" V="{FONT_LATIN}"/>'
        f'<Cell N="AsianFont" V="{FONT_ASIAN}"/>'
        '<Cell N="Style" V="1"/>'
        '</Row></Section>'
        '<Section N="Paragraph"><Row IX="0"><Cell N="HorzAlign" V="1"/></Row></Section>'
        f'{geo}'
        f'<Text><cp IX="0"/>{_xml_escape(title)}</Text>'
        '</Shape>'
    )


# ── 主类 ──────────────────────────────────────────

class VisioXmlFlowchart:
    """通过 XML 直写生成 vsdx 文件（不依赖 Visio COM）。

    节点按添加顺序自动垂直布局；决策节点默认同列居中，
    若希望左右分流，可手动设置节点的 x/y。
    """

    def __init__(
        self, filepath: str, title: str = "",
        direction: str = "vertical",
        with_arrows: bool = True,
        template_path: Optional[str] = None,
    ):
        """
        Args:
            filepath: 输出 .vsdx 路径
            title: 流程图标题
            direction: vertical（自上而下）/ horizontal（自左而右）
            with_arrows: 是否带箭头（默认 True，与论文模板 EndArrow=4 对齐）
            template_path: 模板路径，默认用 ``templates/default_template.vsdx``
        """
        self.filepath = os.path.abspath(filepath)
        self.title = title
        self.direction = direction
        self.with_arrows = with_arrows

        if template_path is None:
            template_path = os.path.join(
                os.path.dirname(__file__), "default_template.vsdx"
            )
        self.template_path = template_path

        self.nodes: List[XNode] = []
        self.edges: List[XEdge] = []

    # ── 节点添加 ──

    def add_node(
        self, text: str, kind: str = "process", phase: str = "",
        w: Optional[float] = None, h: Optional[float] = None,
    ) -> XNode:
        """添加节点（不指定坐标则由 auto_layout 自动分配）。"""
        size_map = {
            "process":    (SIZE_MAIN_W,      SIZE_MAIN_H),
            "terminal":   (SIZE_TERMINAL_W,  SIZE_TERMINAL_H),
            "decision":   (SIZE_DECISION_W,  SIZE_DECISION_H),
            "annotation": (SIZE_ANNOTATION_W, SIZE_ANNOTATION_H),
        }
        default_w, default_h = size_map.get(kind, (SIZE_MAIN_W, SIZE_MAIN_H))
        node = XNode(
            text=text, kind=kind, phase=phase,
            w=w if w is not None else default_w,
            h=h if h is not None else default_h,
        )
        self.nodes.append(node)
        return node

    def add_start(self, text: str = "开始", **kw) -> XNode:
        return self.add_node(text, kind="terminal", **kw)

    def add_end(self, text: str = "结束", **kw) -> XNode:
        return self.add_node(text, kind="terminal", **kw)

    def add_process(self, text: str, phase: str = "analysis", **kw) -> XNode:
        return self.add_node(text, kind="process", phase=phase, **kw)

    def add_decision(self, text: str, phase: str = "check", **kw) -> XNode:
        return self.add_node(text, kind="decision", phase=phase, **kw)

    def add_annotation(self, text: str, **kw) -> XNode:
        return self.add_node(text, kind="annotation", **kw)

    # ── 边添加 ──

    def add_edge(
        self, src_text: str, dst_text: str,
        label: str = "", style: str = "solid",
    ) -> XEdge:
        """添加一条连线。

        Args:
            src_text / dst_text: 起点 / 终点节点文字
            label: 分支标注（如 "是" / "否"）
            style: solid / dashed / dotted
        """
        edge = XEdge(src_text=src_text, dst_text=dst_text,
                     label=label, style=style)
        self.edges.append(edge)
        return edge

    def auto_connect(self):
        """按节点添加顺序自动连接所有相邻节点。"""
        for i in range(len(self.nodes) - 1):
            self.add_edge(self.nodes[i].text, self.nodes[i + 1].text)

    # ── 自动布局 ──

    def auto_layout(self):
        """根据 direction 自动计算未设置坐标节点的 x/y。

        已手动设过坐标（x / y 非 None）的节点保持不变——用户可混合使用：
        - 全部自动：什么都不设，调用 save() 时自动布局
        - 全部手动：每个节点都设好 x / y
        - 混合：部分节点手动设，部分由自动布局按添加顺序补齐
        """
        if self.direction == "vertical":
            self._layout_vertical()
        else:
            self._layout_horizontal()

    def _layout_vertical(self):
        x_center = PAGE_W / 2
        y_cursor = PAGE_H - PAGE_MARGIN - 0.5  # 留出标题区
        for node in self.nodes:
            if node.x is None or node.y is None:
                node.x = x_center - node.w / 2
                node.y = y_cursor - node.h
            y_cursor -= node.h + NODE_V_GAP

    def _layout_horizontal(self):
        y_center = PAGE_H / 2
        x_cursor = PAGE_MARGIN
        for node in self.nodes:
            if node.x is None or node.y is None:
                node.x = x_cursor
                node.y = y_center - node.h / 2
                x_cursor += node.w + NODE_H_GAP

    # ── page1.xml 构造 ──

    def build_page1(self) -> str:
        """构造 ``visio/pages/page1.xml`` 的完整 XML 字符串。"""
        shapes_xml: List[str] = []
        sid = 1

        if self.title:
            shapes_xml.append(_title_shape_xml(sid, self.title))
            sid += 1

        node_index: Dict[str, XNode] = {n.text: n for n in self.nodes}
        for node in self.nodes:
            shapes_xml.append(_node_shape_xml(sid, node))
            sid += 1

        for edge in self.edges:
            src = node_index.get(edge.src_text)
            dst = node_index.get(edge.dst_text)
            if src is None or dst is None:
                continue
            shapes_xml.append(_connector_shape_xml(
                sid, src, dst,
                label=edge.label, style=edge.style,
                with_arrow=self.with_arrows,
            ))
            sid += 1

        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<PageContents xmlns="http://schemas.microsoft.com/office/visio/2012/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xml:space="preserve">'
            '<Shapes>' + ''.join(shapes_xml) + '</Shapes>'
            '<Connects/></PageContents>'
        )

    # ── 保存 ──

    def save(self) -> str:
        """保存 vsdx 文件（基于 default_template.vsdx 复制 + 替换 page1.xml）。"""
        if not os.path.exists(self.template_path):
            raise FileNotFoundError(f"模板不存在: {self.template_path}")
        if not self.nodes:
            raise ValueError("没有节点可生成")

        self.auto_layout()
        new_page1 = self.build_page1()
        save_path = self.filepath
        if not save_path.endswith(".vsdx"):
            save_path += ".vsdx"

        tmp = save_path + ".tmp"
        with zipfile.ZipFile(self.template_path, "r") as zin, \
             zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = (new_page1.encode("utf-8")
                        if item.filename == "visio/pages/page1.xml"
                        else zin.read(item.filename))
                zout.writestr(item, data)
        os.replace(tmp, save_path)
        print(f"✅ vsdx 生成: {save_path}")
        return save_path

    # ── 数据驱动入口 ──

    @classmethod
    def from_spec(cls, spec, filepath: str, **kwargs) -> "VisioXmlFlowchart":
        """从 DiagramSpec 构建 vsdx（与 VisioFlowchart.from_spec API 一致）。

        用法:
            from dsl_spec import DiagramSpec
            from visio_xml import VisioXmlFlowchart

            spec = DiagramSpec(...)
            VisioXmlFlowchart.from_spec(spec, "out.vsdx").save()
        """
        from dsl_spec import (
            NODE_KIND_START, NODE_KIND_END, NODE_KIND_PROCESS,
            NODE_KIND_DECISION, NODE_KIND_IO_INPUT, NODE_KIND_IO_OUTPUT,
            NODE_KIND_SUBPROCESS, NODE_KIND_DATABASE, NODE_KIND_ANNOTATION,
        )

        # 校验
        for w in spec.validate():
            spec.warnings.append(w)

        # with_arrows 反向：spec 默认 False（无箭头），
        # 但 visio_xml 默认 True（与论文模板对齐）。这里尊重 spec 设置。
        with_arrows = kwargs.pop("with_arrows", spec.with_arrows)
        vf = cls(
            filepath,
            title=spec.title,
            direction=spec.direction,
            with_arrows=with_arrows,
            **kwargs,
        )

        kind_map = {
            NODE_KIND_START: "terminal",
            NODE_KIND_END: "terminal",
            NODE_KIND_PROCESS: "process",
            NODE_KIND_DECISION: "decision",
            NODE_KIND_IO_INPUT: "process",
            NODE_KIND_IO_OUTPUT: "process",
            NODE_KIND_SUBPROCESS: "process",
            NODE_KIND_DATABASE: "process",
            NODE_KIND_ANNOTATION: "annotation",
        }

        for ns in spec.nodes:
            vf.add_node(
                text=ns.text,
                kind=kind_map.get(ns.kind, "process"),
                phase=ns.phase,
            )

        for es in spec.edges:
            vf.add_edge(
                src_text=es.src_text, dst_text=es.dst_text,
                label=es.label, style=es.style,
            )

        return vf


# ── 演示 ──────────────────────────────────────────

def demo():
    """演示：生成与论文模板样式一致的 vsdx 流程图（XML 直写，无 Visio 依赖）。"""
    fc = VisioXmlFlowchart(
        "示例_XML直写流程.vsdx",
        title="基于深度学习的图像分类研究流程",
        with_arrows=True,  # 与论文模板 EndArrow=4 对齐
    )
    fc.add_start("开始")
    fc.add_process("数据采集", phase="data")
    fc.add_process("数据预处理", phase="preprocess")
    fc.add_decision("数据质量检查", phase="check")
    fc.add_process("模型训练", phase="analysis")
    fc.add_process("模型评估", phase="analysis")
    fc.add_decision("性能达标？", phase="check")
    fc.add_process("实验报告", phase="result")
    fc.add_end("结束")

    # 主线连接
    fc.add_edge("开始", "数据采集")
    fc.add_edge("数据采集", "数据预处理")
    fc.add_edge("数据预处理", "数据质量检查")
    fc.add_edge("数据质量检查", "模型训练", label="是")
    fc.add_edge("数据质量检查", "数据采集", label="否", style="dashed")
    fc.add_edge("模型训练", "模型评估")
    fc.add_edge("模型评估", "性能达标？")
    fc.add_edge("性能达标？", "实验报告", label="是")
    fc.add_edge("性能达标？", "模型训练", label="否", style="dashed")
    fc.add_edge("实验报告", "结束")

    fc.save()


if __name__ == "__main__":
    demo()