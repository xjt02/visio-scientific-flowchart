#!/usr/bin/env python3
r"""
科研流程图 SVG 生成器（与论文.vsdx 模板样式对齐）
纯 Python 标准库实现，无第三方依赖。
支持 ISO 5807 标准符号、自动布局。

样式规范（来自论文模板 vsdx）：
  - 西文字体: Times New Roman
  - 中文字体: SimSun（宋体）
  - 字号: 10pt（节点正文）/ 10.5pt（强调文本）
  - 节点形状: 矩形（process）/ 双线矩形（subprocess）
  - 节点尺寸（英寸）: 主流程 1.496×0.46, 子流程 1.378×0.2, 注释 0.6-0.9×0.2
  - 边框: 细黑线 1pt
  - 填充: 白色为主（terminal 浅灰、子流程浅黄、IO 浅青）
  - 连接线: 直角折线, 无箭头（与模板 EndArrow=0 一致）
  - 字体颜色: 黑色 #000000

用法:
    from svg_flowchart import FlowchartBuilder
    fc = FlowchartBuilder("output.svg", title="研究流程")
    fc.start("开始")
    fc.process("数据采集", phase="data")
    fc.save()
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Tuple
from xml.sax.saxutils import escape
import os


# ── 配色方案（与论文.vsdx 模板对齐） ──────────────

# 阶段配色（柔和、用于子流程强调）
PHASE_COLORS = {
    "data":       {"fill": "#FFFFFF", "stroke": "#000000", "label": "数据"},
    "preprocess": {"fill": "#FFFFFF", "stroke": "#000000", "label": "预处理"},
    "analysis":   {"fill": "#FFFFFF", "stroke": "#000000", "label": "分析"},
    "check":      {"fill": "#FFFFFF", "stroke": "#000000", "label": "判断"},
    "verify":     {"fill": "#FFFFFF", "stroke": "#000000", "label": "验证"},
    "result":     {"fill": "#FFFFFF", "stroke": "#000000", "label": "结果"},
}

# 特殊节点颜色
TERMINAL_COLORS = {"fill": "#FFFFFF", "stroke": "#000000"}
IO_COLORS        = {"fill": "#FFFFFF", "stroke": "#000000"}
SUBPROC_COLORS   = {"fill": "#FFFFFF", "stroke": "#000000"}

# 字体（Times New Roman + SimSun 严格对齐模板）
FONT_FAMILY = "'Times New Roman', 'SimSun', '宋体', serif"

# 默认颜色（黑色文字，与模板一致）
TEXT_COLOR = "#000000"
STROKE_COLOR = "#000000"

# 字号（pt）— 模板默认值
NODE_FONT_SIZE_PT = 10.0       # 节点正文
TITLE_FONT_SIZE_PT = 14.0      # 流程图标题
LABEL_FONT_SIZE_PT = 9.0       # 连线标签
LEGEND_FONT_SIZE_PT = 9.0      # 图例

# 节点尺寸（像素，按 72 dpi 换算：1 in = 72 px）
# 模板实际值:
#   主流程 1.496 × 0.46 in  → 约 108 × 33 px
#   子流程 1.378 × 0.2 in   → 约 99 × 14 px
#   注释   0.6-0.9 × 0.2 in → 约 50 × 14 px
DEFAULT_NODE_W = 108           # 默认主流程宽度（px）
DEFAULT_NODE_H = 33            # 默认主流程高度（px）
SUBPROC_W = 99                 # 子流程宽度
SUBPROC_H = 14                 # 子流程高度
TERMINAL_W = 90                # 起止节点宽度
TERMINAL_H = 28                # 起止节点高度
ANNOTATION_W = 70              # 注释节点宽度
ANNOTATION_H = 14              # 注释节点高度
DECISION_W = 100               # 判断节点宽度
DECISION_H = 60                # 判断节点高度

# 连线规格（无箭头，与模板 EndArrow=0 一致）
EDGE_STROKE_WIDTH = 1.0        # 边线 1pt
EDGE_COLOR = "#000000"         # 黑色边线


# ── 节点数据结构 ────────────────────────────────

@dataclass
class Node:
    id: str
    text: str
    shape: str          # process | decision | io | terminal | subprocess | database | annotation
    phase: str = ""
    x: float = 0
    y: float = 0
    w: float = DEFAULT_NODE_W
    h: float = DEFAULT_NODE_H
    direction: str = "input"  # for io shape


@dataclass
class Edge:
    src: str
    dst: str
    label: str = ""
    style: str = "solid"   # solid | dashed | dotted
    has_arrow: bool = False  # 默认无箭头（对齐模板）


# ── SVG 生成器 ───────────────────────────────────

class FlowchartBuilder:
    """科研流程图构建器，输出 SVG 矢量图。"""

    def __init__(self, filepath: str, title: str = "",
                 direction: str = "vertical",
                 node_width: float = DEFAULT_NODE_W,
                 node_height: float = DEFAULT_NODE_H,
                 h_gap: float = 40, v_gap: float = 24,
                 font_size: float = NODE_FONT_SIZE_PT,
                 title_font_size: float = TITLE_FONT_SIZE_PT,
                 layout: str = "auto",
                 with_arrows: bool = False):
        """
        Args:
            filepath: 输出 .svg 路径
            title: 流程图标题
            direction: vertical | horizontal
            node_width: 节点默认宽度（px）
            node_height: 节点默认高度（px）
            h_gap: 水平间距（px）
            v_gap: 垂直间距（px）
            font_size: 节点字号（pt）
            title_font_size: 标题字号（pt）
            with_arrows: 是否在连线上绘制箭头（默认 False，对齐模板）
        """
        self.filepath = filepath
        self.title = title
        self.direction = direction
        self.node_w = node_width
        self.node_h = node_height
        self.h_gap = h_gap
        self.v_gap = v_gap
        self.font_size = font_size
        self.title_fs = title_font_size
        self.layout_type = layout
        self.with_arrows = with_arrows  # 模板无箭头

        self.nodes: List[Node] = []
        self.edges: List[Edge] = []
        self._id_counter = 0
        self._node_map: Dict[str, Node] = {}

    # ── ID 生成 ──────────────────────────────

    def _next_id(self, prefix: str = "n") -> str:
        self._id_counter += 1
        return f"{prefix}{self._id_counter}"

    # ── 节点添加 ──────────────────────────────

    def _add_node(self, text: str, shape: str, phase: str = "",
                  w: float = None, h: float = None, **kwargs) -> Node:
        nid = self._next_id()
        node = Node(
            id=nid, text=text, shape=shape, phase=phase,
            w=w or self.node_w, h=h or self.node_h, **kwargs
        )
        self.nodes.append(node)
        self._node_map[nid] = node
        return node

    def start(self, text: str = "开始") -> Node:
        return self._add_node(text, "terminal", w=TERMINAL_W, h=TERMINAL_H)

    def end(self, text: str = "结束") -> Node:
        return self._add_node(text, "terminal", w=TERMINAL_W, h=TERMINAL_H)

    def process(self, text: str, phase: str = "analysis") -> Node:
        return self._add_node(text, "process", phase=phase,
                              w=self.node_w, h=self.node_h)

    def decision(self, text: str, phase: str = "check") -> Node:
        return self._add_node(text, "decision", phase=phase,
                              w=DECISION_W, h=DECISION_H)

    def io_input(self, text: str, phase: str = "data") -> Node:
        return self._add_node(text, "io", phase=phase, direction="input",
                              w=self.node_w, h=self.node_h)

    def io_output(self, text: str, phase: str = "result") -> Node:
        return self._add_node(text, "io", phase=phase, direction="output",
                              w=self.node_w, h=self.node_h)

    def subprocess(self, text: str, phase: str = "analysis") -> Node:
        return self._add_node(text, "subprocess", phase=phase,
                              w=SUBPROC_W, h=SUBPROC_H)

    def database(self, text: str, phase: str = "data") -> Node:
        return self._add_node(text, "database", phase=phase,
                              w=self.node_w, h=self.node_h + 10)

    def annotation(self, text: str) -> Node:
        """注释节点（与模板 ID=7/8 一致：白底细线小矩形）"""
        return self._add_node(text, "annotation",
                              w=ANNOTATION_W, h=ANNOTATION_H)

    # ── 连线 ──────────────────────────────────

    def connect(self, src: Node, dst: Node, label: str = "",
                style: str = "solid", with_arrow: bool = None) -> Edge:
        """连线（默认无箭头，与模板 EndArrow=0 对齐）"""
        has_arrow = self.with_arrows if with_arrow is None else with_arrow
        edge = Edge(src=src.id, dst=dst.id, label=label,
                    style=style, has_arrow=has_arrow)
        self.edges.append(edge)
        return edge

    def connect_all(self):
        """按节点添加顺序自动连线（跳过已手动连接的节点对）"""
        existing = {(e.src, e.dst) for e in self.edges}
        for i in range(len(self.nodes) - 1):
            pair = (self.nodes[i].id, self.nodes[i + 1].id)
            if pair not in existing:
                self.edges.append(Edge(src=pair[0], dst=pair[1],
                                       has_arrow=self.with_arrows))

    # ── 自然语言解析入口 ───────────────────────

    @classmethod
    def from_spec(cls, spec, filepath: str = None, **kwargs):
        """
        从 DiagramSpec 构建流程图（解析器输出 → 渲染）。

        用法：
            from natural_language_parser import parse
            spec = parse("开始 → 输入 → 校验 →[否] 提示 → 重新输入（回流到输入）")
            FlowchartBuilder.from_spec(spec, "out.svg").save()

        可选参数：
            node_positions: Dict[str, tuple] —— 指定节点 (x, y, w, h)，
                单位 px（72 px/in）；用于架构图分层布局。
        """
        # 延迟导入避免循环依赖
        from dsl_spec import (
            NODE_KIND_START, NODE_KIND_END, NODE_KIND_PROCESS,
            NODE_KIND_DECISION, NODE_KIND_IO_INPUT, NODE_KIND_IO_OUTPUT,
            NODE_KIND_SUBPROCESS, NODE_KIND_DATABASE, NODE_KIND_ANNOTATION,
        )

        if filepath is None:
            filepath = "flowchart.svg"

        builder = cls(
            filepath,
            title=spec.title,
            direction=spec.direction,
            with_arrows=spec.with_arrows,
            **{k: v for k, v in kwargs.items()
               if k in ("node_width", "node_height", "h_gap", "v_gap",
                        "font_size", "title_font_size")},
        )

        # 节点位置覆盖（v1.5.1 新增）：架构图分层布局
        node_positions = kwargs.get("node_positions") or {}
        if node_positions:
            # 跳过自动布局（用户已指定坐标）
            builder._auto_layout = lambda: None

        # 节点映射：NodeSpec.text → builder 内部 Node
        text_to_node = {}

        for ns in spec.nodes:
            node = None
            if ns.kind == NODE_KIND_START:
                node = builder.start(ns.text)
            elif ns.kind == NODE_KIND_END:
                node = builder.end(ns.text)
            elif ns.kind == NODE_KIND_DECISION:
                node = builder.decision(ns.text, phase=ns.phase or "check")
            elif ns.kind == NODE_KIND_IO_INPUT:
                node = builder.io_input(ns.text, phase=ns.phase or "data")
            elif ns.kind == NODE_KIND_IO_OUTPUT:
                node = builder.io_output(ns.text, phase=ns.phase or "result")
            elif ns.kind == NODE_KIND_SUBPROCESS:
                node = builder.subprocess(ns.text, phase=ns.phase or "analysis")
            elif ns.kind == NODE_KIND_DATABASE:
                node = builder.database(ns.text, phase=ns.phase or "data")
            elif ns.kind == NODE_KIND_ANNOTATION:
                node = builder.annotation(ns.text)
            else:
                node = builder.process(ns.text, phase=ns.phase or "analysis")
            # 应用 node_positions 覆盖（v1.5.1 新增）
            pos = node_positions.get(ns.text)
            if pos is not None:
                x, y, w, h = pos
                node.x, node.y, node.w, node.h = x, y, w, h
            text_to_node[ns.text] = node

        # 连线（依赖 text_to_node 索引）
        for es in spec.edges:
            src = text_to_node.get(es.src_text)
            dst = text_to_node.get(es.dst_text)
            if src is None or dst is None:
                # 节点缺失（解析器警告过），跳过
                continue
            builder.connect(
                src, dst,
                label=es.label,
                style=es.style,
            )

        return builder

    @classmethod
    def from_description(cls, text: str, filepath: str = None,
                         title: str = "", **kwargs):
        """
        一站式入口：自然语言/DSL 文本 → 流程图 SVG。

        用法：
            FlowchartBuilder.from_description(
                "开始 → 输入 → 校验 →[否] 提示 → 重新输入（回流到输入）",
                "out.svg",
            ).save()
        """
        from natural_language_parser import parse as _parse
        spec = _parse(text, title=title)
        return cls.from_spec(spec, filepath, **kwargs)

    @classmethod
    def from_markdown(cls, path: str, filepath: str = None, **kwargs):
        """
        一站式入口：.md 文件 → 流程图 SVG（v1.5.0 新增）。

        用法：
            FlowchartBuilder.from_markdown("flow.md", "flow.svg").save()
            # filepath 缺省时输出到 md 同目录、扩展名替换为 .svg
        """
        from markdown_parser import load_markdown
        spec = load_markdown(path)
        if filepath is None:
            base, _ = os.path.splitext(path)
            filepath = base + ".svg"
        return cls.from_spec(spec, filepath, **kwargs)

    # ── 布局计算 ──────────────────────────────

    def _auto_layout(self):
        """自动计算节点坐标"""
        if not self.nodes:
            return

        title_offset = 50 if self.title else 20

        if self.direction == "vertical":
            cx = 400  # 水平居中
            y = title_offset
            for node in self.nodes:
                node.x = cx - node.w / 2
                node.y = y
                y += node.h + self.v_gap
        else:  # horizontal
            cy = 200
            x = 80
            for node in self.nodes:
                node.x = x
                node.y = cy - node.h / 2
                x += node.w + self.h_gap

    # ── SVG 图形绘制 ──────────────────────────

    def _get_colors(self, node: Node) -> dict:
        if node.shape == "terminal":
            return TERMINAL_COLORS
        if node.shape == "io":
            return IO_COLORS
        if node.shape == "subprocess":
            return SUBPROC_COLORS
        if node.phase and node.phase in PHASE_COLORS:
            return PHASE_COLORS[node.phase]
        return {"fill": "#FFFFFF", "stroke": STROKE_COLOR}

    def _draw_node_svg(self, node: Node) -> str:
        """生成单个节点的 SVG 元素（与模板矩形样式对齐）"""
        colors = self._get_colors(node)
        fill = colors["fill"]
        stroke = colors["stroke"]
        x, y, w, h = node.x, node.y, node.w, node.h
        text_lines = node.text.split("\n")
        line_count = len(text_lines)
        # 行高：1.1 倍字号（紧凑，接近模板）
        line_h = self.font_size * 1.1
        text_block_h = line_count * line_h

        parts = []

        if node.shape == "terminal":
            # 起止：直角矩形（模板风格，无圆角或极小圆角）
            parts.append(
                f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="{EDGE_STROKE_WIDTH}"/>'
            )

        elif node.shape == "decision":
            # 判断：菱形（ISO 5807 标准，与模板兼容）
            cx, cy = x + w / 2, y + h / 2
            points = f"{cx},{y} {x + w},{cy} {cx},{y + h} {x},{cy}"
            parts.append(
                f'<polygon points="{points}" fill="{fill}" '
                f'stroke="{stroke}" stroke-width="{EDGE_STROKE_WIDTH}"/>'
            )

        elif node.shape == "io":
            # I/O：平行四边形
            skew = min(15, h)
            if node.direction == "input":
                points = (f"{x + skew},{y} {x + w},{y} "
                          f"{x + w - skew},{y + h} {x},{y + h}")
            else:
                points = (f"{x},{y} {x + w - skew},{y} "
                          f"{x + w},{y + h} {x + skew},{y + h}")
            parts.append(
                f'<polygon points="{points}" fill="{fill}" '
                f'stroke="{stroke}" stroke-width="{EDGE_STROKE_WIDTH}"/>'
            )

        elif node.shape == "subprocess":
            # 子流程：双边框矩形（外细内细，模板风格）
            parts.append(
                f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="{EDGE_STROKE_WIDTH}"/>'
            )
            m = 3
            parts.append(
                f'<rect x="{x + m}" y="{y + m}" '
                f'width="{w - 2*m}" height="{h - 2*m}" '
                f'fill="none" stroke="{stroke}" stroke-width="{EDGE_STROKE_WIDTH}"/>'
            )

        elif node.shape == "database":
            # 数据库：圆柱体
            eh = 10
            parts.append(
                f'<rect x="{x}" y="{y + eh/2}" width="{w}" height="{h - eh}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="{EDGE_STROKE_WIDTH}"/>'
            )
            parts.append(
                f'<ellipse cx="{x + w/2}" cy="{y + eh/2}" '
                f'rx="{w/2}" ry="{eh/2}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="{EDGE_STROKE_WIDTH}"/>'
            )
            parts.append(
                f'<ellipse cx="{x + w/2}" cy="{y + h - eh/2}" '
                f'rx="{w/2}" ry="{eh/2}" '
                f'fill="none" stroke="{stroke}" stroke-width="{EDGE_STROKE_WIDTH}" '
                f'stroke-dasharray="3,2" opacity="0.6"/>'
            )

        elif node.shape == "annotation":
            # 注释：白底细线矩形（与模板 ID=7/8 一致）
            parts.append(
                f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="{EDGE_STROKE_WIDTH}"/>'
            )

        else:  # process (default) - 直角矩形，模板风格
            parts.append(
                f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="{EDGE_STROKE_WIDTH}"/>'
            )

        # 绘制文字（Times New Roman + SimSun）
        text_cx = x + w / 2
        # 居中计算（垂直）
        text_start_y = y + (h - text_block_h) / 2 + self.font_size * 0.85
        for i, line in enumerate(text_lines):
            ty = text_start_y + i * line_h
            parts.append(
                f'<text x="{text_cx}" y="{ty}" '
                f'text-anchor="middle" dominant-baseline="middle" '
                f'font-family="{FONT_FAMILY}" font-size="{self.font_size}" '
                f'fill="{TEXT_COLOR}">{escape(line)}</text>'
            )

        return "\n  ".join(parts)

    def _draw_edge_svg(self, edge: Edge) -> str:
        """生成连线的 SVG 元素（无箭头默认，与模板 EndArrow=0 一致）"""
        src = self._node_map[edge.src]
        dst = self._node_map[edge.dst]

        sx, sy = self._port(src, dst)
        ex, ey = self._port(dst, src)

        dash = ""
        if edge.style == "dashed":
            dash = ' stroke-dasharray="6,4"'
        elif edge.style == "dotted":
            dash = ' stroke-dasharray="3,3"'

        path_d = self._edge_path(sx, sy, ex, ey, src, dst)

        parts = []

        # 连线主体
        arrow_attr = ""
        if edge.has_arrow:
            arrow_attr = ' marker-end="url(#arrowhead)"'

        parts.append(
            f'<path d="{path_d}" fill="none" '
            f'stroke="{EDGE_COLOR}" stroke-width="{EDGE_STROKE_WIDTH}"'
            f'{dash}{arrow_attr}/>'
        )

        # 连线标签（居中背景框）
        if edge.label:
            label = edge.label
            # 标签宽度估算
            char_w = self.font_size * 1.0 if any('一' <= c <= '鿿' for c in label) else self.font_size * 0.55
            label_w = max(len(label) * char_w + 8, 24)
            label_h = self.font_size * 1.4
            mx = (sx + ex) / 2
            my = (sy + ey) / 2
            # 偏移标签避免与线重叠
            if abs(sx - ex) < 5:  # 垂直线
                mx += label_w / 2 + 4
            else:
                my -= label_h / 2 + 2
            parts.append(
                f'<rect x="{mx - label_w/2}" y="{my - label_h/2}" '
                f'width="{label_w}" height="{label_h}" '
                f'fill="white" stroke="{STROKE_COLOR}" stroke-width="0.5"/>'
            )
            parts.append(
                f'<text x="{mx}" y="{my + LABEL_FONT_SIZE_PT * 0.35}" '
                f'text-anchor="middle" '
                f'font-family="{FONT_FAMILY}" font-size="{LABEL_FONT_SIZE_PT}" '
                f'fill="{TEXT_COLOR}">{escape(edge.label)}</text>'
            )

        return "\n  ".join(parts)

    def _port(self, node_from: Node, node_to: Node) -> tuple:
        """计算从 node_from 到 node_to 方向的边界交点"""
        cx = node_from.x + node_from.w / 2
        cy = node_from.y + node_from.h / 2
        tx = node_to.x + node_to.w / 2
        ty = node_to.y + node_to.h / 2

        dx = tx - cx
        dy = ty - cy

        if abs(dx) < 1 and abs(dy) < 1:
            return cx, cy

        if self.direction == "vertical":
            if abs(dy) > abs(dx) * 0.3:
                if dy > 0:
                    return cx, node_from.y + node_from.h
                else:
                    return cx, node_from.y
            else:
                if dx > 0:
                    return node_from.x + node_from.w, cy
                else:
                    return node_from.x, cy
        else:
            if abs(dx) > abs(dy) * 0.3:
                if dx > 0:
                    return node_from.x + node_from.w, cy
                else:
                    return node_from.x, cy
            else:
                if dy > 0:
                    return cx, node_from.y + node_from.h
                else:
                    return cx, node_from.y

    def _is_loopback(self, src_node: Node, dst_node: Node) -> bool:
        if self.direction == "vertical":
            return dst_node.y < src_node.y
        else:
            return dst_node.x < src_node.x

    def _edge_path(self, sx, sy, ex, ey, src_node, dst_node) -> str:
        """生成连线路径，直角折线（与模板动态连接线一致）"""
        is_loop = self._is_loopback(src_node, dst_node)

        if self.direction == "vertical":
            if is_loop:
                offset = max(src_node.w, dst_node.w) / 2 + 30
                rx = max(src_node.x + src_node.w, dst_node.x + dst_node.w) + offset
                loop_sx = src_node.x + src_node.w
                loop_sy = src_node.y + src_node.h / 2
                loop_ex = dst_node.x + dst_node.w
                loop_ey = dst_node.y + dst_node.h / 2
                return (f"M{loop_sx},{loop_sy} "
                        f"L{rx},{loop_sy} "
                        f"L{rx},{loop_ey} "
                        f"L{loop_ex},{loop_ey}")
            else:
                if abs(sx - ex) < 5:
                    return f"M{sx},{sy} L{ex},{ey}"
                else:
                    mid_y = (sy + ey) / 2
                    return f"M{sx},{sy} L{sx},{mid_y} L{ex},{mid_y} L{ex},{ey}"
        else:
            if is_loop:
                offset = max(src_node.h, dst_node.h) / 2 + 30
                ry = max(src_node.y + src_node.h, dst_node.y + dst_node.h) + offset
                loop_sy = src_node.y + src_node.h
                loop_sx = src_node.x + src_node.w / 2
                loop_ey = dst_node.y + dst_node.h
                loop_ex = dst_node.x + dst_node.w / 2
                return (f"M{loop_sx},{loop_sy} "
                        f"L{loop_sx},{ry} "
                        f"L{loop_ex},{ry} "
                        f"L{loop_ex},{loop_ey}")
            else:
                if abs(sy - ey) < 5:
                    return f"M{sx},{sy} L{ex},{ey}"
                else:
                    mid_x = (sx + ex) / 2
                    return f"M{sx},{sy} L{mid_x},{sy} L{mid_x},{ey} L{ex},{ey}"

    # ── 生成完整 SVG ──────────────────────────

    def _calc_canvas_size(self) -> tuple:
        if not self.nodes:
            return 800, 600
        max_x = max(n.x + n.w for n in self.nodes) + 60
        max_y = max(n.y + n.h for n in self.nodes) + 60
        return int(max(max_x, 400)), int(max(max_y, 300))

    def _draw_legend(self, canvas_w: float) -> str:
        """绘制图例（颜色-阶段对照）"""
        used_phases = {n.phase for n in self.nodes if n.phase and n.phase in PHASE_COLORS}
        if not used_phases:
            return ""

        legend_y = max(n.y + n.h for n in self.nodes) + 40
        parts = []
        x = 30

        for phase in sorted(used_phases):
            c = PHASE_COLORS[phase]
            parts.append(
                f'<rect x="{x}" y="{legend_y}" width="14" height="14" '
                f'fill="{c["fill"]}" stroke="{c["stroke"]}" '
                f'stroke-width="{EDGE_STROKE_WIDTH}"/>'
            )
            parts.append(
                f'<text x="{x + 20}" y="{legend_y + 11}" '
                f'font-family="{FONT_FAMILY}" font-size="{LEGEND_FONT_SIZE_PT}" '
                f'fill="{TEXT_COLOR}">{c["label"]}</text>'
            )
            x += 70

        return "\n  ".join(parts)

    def save(self):
        """生成并保存 SVG 文件"""
        self._auto_layout()
        cw, ch = self._calc_canvas_size()

        legend_y = max(n.y + n.h for n in self.nodes) + 50 if self.nodes else 0
        ch = max(ch, legend_y + 30)

        parts = []
        parts.append(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{cw}" height="{ch}" '
            f'viewBox="0 0 {cw} {ch}">'
        )

        # 箭头标记（仅在 with_arrows=True 时引用）
        if self.with_arrows:
            parts.append(f'''  <defs>
    <marker id="arrowhead" markerWidth="8" markerHeight="6"
            refX="7" refY="3" orient="auto" fill="{EDGE_COLOR}">
      <polygon points="0 0, 8 3, 0 6"/>
    </marker>
  </defs>''')

        # 白色背景
        parts.append(f'  <rect width="{cw}" height="{ch}" fill="white"/>')

        # 标题
        if self.title:
            parts.append(
                f'  <text x="{cw/2}" y="28" text-anchor="middle" '
                f'font-family="{FONT_FAMILY}" font-size="{self.title_fs}" '
                f'font-weight="bold" fill="{TEXT_COLOR}">'
                f'{escape(self.title)}</text>'
            )

        # 绘制连线（在节点下方）
        for edge in self.edges:
            parts.append(f"  {self._draw_edge_svg(edge)}")

        # 绘制节点
        for node in self.nodes:
            parts.append(f"  {self._draw_node_svg(node)}")

        # 图例
        legend = self._draw_legend(cw)
        if legend:
            parts.append(f"  {legend}")

        parts.append("</svg>")

        svg_content = "\n".join(parts)
        with open(self.filepath, "w", encoding="utf-8") as f:
            f.write(svg_content)
        print(f"✅ 流程图已生成: {self.filepath}")


# ── 演示 ─────────────────────────────────────────

def demo():
    """演示：生成与论文.vsdx 模板一致的流程图"""
    fc = FlowchartBuilder(
        "示例_深度学习流程.svg",
        title="基于深度学习的图像分类研究流程",
        direction="vertical",
        with_arrows=False,  # 模板无箭头
    )

    n1 = fc.start("开始")
    n2 = fc.process("数据采集", phase="data")
    n3 = fc.process("数据预处理", phase="data")
    n4 = fc.process("特征工程", phase="preprocess")
    n5 = fc.decision("数据质量检查？", phase="check")
    n6 = fc.process("模型训练", phase="analysis")
    n7 = fc.process("模型评估", phase="verify")
    n8 = fc.io_output("结果输出", phase="result")
    n9 = fc.end("结束")

    fc.connect_all()
    fc.save()


if __name__ == "__main__":
    demo()