#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
流程图统一数据结构（DSL 规约）

这是"自然语言解析器"与"流程图生成器"之间的契约。
解析器把自然语言/DSL 文本解析为 DiagramSpec，
生成器（svg/vsdx/pptx）把 DiagramSpec 渲染为最终图形。

设计原则：
  1. 字段名稳定，向后兼容
  2. 节点用 text 作为身份标识（去重），便于自然语言引用同名节点
  3. 边用 src_text/dst_text 引用，便于解析器处理"用户可能写错位置"
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional


# ── 节点类型常量（与 svg_flowchart.Node.shape 对齐） ──────────────

NODE_KIND_START = "terminal_start"   # 开始（起）
NODE_KIND_END   = "terminal_end"     # 结束（止）
NODE_KIND_PROCESS     = "process"    # 一般处理
NODE_KIND_DECISION    = "decision"   # 判断（菱形）
NODE_KIND_IO_INPUT    = "io_input"   # 输入（平行四边形）
NODE_KIND_IO_OUTPUT   = "io_output"  # 输出（平行四边形）
NODE_KIND_SUBPROCESS  = "subprocess" # 子流程（双线矩形）
NODE_KIND_DATABASE    = "database"   # 数据库（圆柱）
NODE_KIND_ANNOTATION  = "annotation" # 注释（小矩形）


# ── 数据结构 ──────────────────────────────────────────────

@dataclass
class NodeSpec:
    """单个节点的规约。"""
    text: str                       # 节点显示文字（兼做身份标识）
    kind: str = NODE_KIND_PROCESS   # 节点类型，见上方常量
    phase: str = ""                 # 阶段标签：data/preprocess/analysis/check/verify/result
    note: str = ""                  # 备注/注释（解析器自动推断时填）

    def to_dict(self) -> dict:
        return {"text": self.text, "kind": self.kind, "phase": self.phase, "note": self.note}


@dataclass
class EdgeSpec:
    """单条连线的规约。"""
    src_text: str                       # 起点节点文字
    dst_text: str                       # 终点节点文字
    label: str = ""                     # 分支标注：是/否/Y/N
    style: str = "solid"                # solid | dashed | dotted
    is_loopback: bool = False           # 是否为回环（解析器推断；保留虚线语义）
    note: str = ""

    def to_dict(self) -> dict:
        return {
            "src": self.src_text, "dst": self.dst_text,
            "label": self.label, "style": self.style,
            "is_loopback": self.is_loopback, "note": self.note,
        }


@dataclass
class DiagramSpec:
    """一张流程图的完整规约（解析器输出 / 生成器输入）。"""
    title: str = ""                     # 流程图标题
    diagram_type: str = "flowchart"     # flowchart | architecture | mixed
    direction: str = "vertical"         # vertical | horizontal
    with_arrows: bool = False           # 是否带箭头（默认 False，对齐论文模板）
    nodes: List[NodeSpec] = field(default_factory=list)
    edges: List[EdgeSpec] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)   # 解析过程中的警告（如"否分支缺失标注"）

    # ── 索引 ──
    def node_index(self) -> Dict[str, NodeSpec]:
        """按 text 反向索引，同名节点取首次出现的。"""
        idx: Dict[str, NodeSpec] = {}
        for n in self.nodes:
            if n.text not in idx:
                idx[n.text] = n
        return idx

    # ── 校验 ──
    def validate(self) -> List[str]:
        """轻量级一致性校验，返回警告列表（不抛异常）。"""
        warns: List[str] = []
        idx = self.node_index()
        # 1. 边的两端必须存在
        for e in self.edges:
            if e.src_text not in idx:
                warns.append(f"边起点不存在: {e.src_text}")
            if e.dst_text not in idx:
                warns.append(f"边终点不存在: {e.dst_text}")
        # 2. decision 节点的两条分支必须有标注（用户没写则解析器会补，不报）
        # 3. 起止节点至少各一个
        kinds = {n.kind for n in self.nodes}
        if NODE_KIND_START not in kinds:
            warns.append("未识别到开始节点（将自动补一个'开始'）")
        if NODE_KIND_END not in kinds:
            warns.append("未识别到结束节点（将自动补一个'结束'）")
        return warns

    # ── 序列化 ──
    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "diagram_type": self.diagram_type,
            "direction": self.direction,
            "with_arrows": self.with_arrows,
            "nodes": [n.to_dict() for n in self.nodes],
            "edges": [e.to_dict() for e in self.edges],
            "warnings": list(self.warnings),
        }

    def pretty(self) -> str:
        """人类可读的紧凑摘要。"""
        lines = [f"# {self.title or '(未命名流程图)'}  type={self.diagram_type}"]
        lines.append(f"# 节点 ({len(self.nodes)}):")
        for n in self.nodes:
            lines.append(f"  - [{n.kind}] {n.text}" + (f"  phase={n.phase}" if n.phase else ""))
        lines.append(f"# 连线 ({len(self.edges)}):")
        for e in self.edges:
            extra = []
            if e.label:
                extra.append(f"label={e.label}")
            if e.style != "solid":
                extra.append(f"style={e.style}")
            if e.is_loopback:
                extra.append("loopback")
            tag = "  ".join(f"[{x}]" for x in extra)
            lines.append(f"  - {e.src_text}  →  {e.dst_text}  {tag}".rstrip())
        if self.warnings:
            lines.append("# 警告:")
            for w in self.warnings:
                lines.append(f"  ! {w}")
        return "\n".join(lines)

    # ── Markdown 序列化（v1.5.0 新增） ───────────
    def to_markdown(self) -> str:
        """
        序列化为 Markdown 字符串（人类可读、可 git diff、可手动编辑）。

        格式（v1.5.0 契约）：
            # {title}
            > 类型: flowchart | architecture | mixed
            > 方向: vertical | horizontal
            > 箭头: true | false

            ## 节点
            | 文字 | 类型 | 阶段 | 备注 |
            | --- | --- | --- | --- |
            | ... | ... | ... | ... |

            ## 连线
            - {src} → {dst} `[label=是, style=dashed, loopback=true]`
            ...

        注意：不回写 warnings（避免 round-trip 噪声叠加）。
        类型名归一为中文（与 NODE_KIND_KEYWORDS 对齐）。
        """
        # 类型反向映射：NODE_KIND_* → 中文别名（与 markdown_parser._KIND_CN 一致）
        # 在此模块内定义避免循环依赖；与 markdown_parser.py 保持同步。
        kind_cn = {
            NODE_KIND_START: "开始",
            NODE_KIND_END: "结束",
            NODE_KIND_PROCESS: "处理",
            NODE_KIND_DECISION: "判断",
            NODE_KIND_IO_INPUT: "输入",
            NODE_KIND_IO_OUTPUT: "输出",
            NODE_KIND_SUBPROCESS: "子流程",
            NODE_KIND_DATABASE: "数据库",
            NODE_KIND_ANNOTATION: "注释",
        }

        lines: List[str] = []

        # 标题
        lines.append(f"# {self.title or ''}".rstrip())
        lines.append("")

        # 元数据
        lines.append(f"> 类型: {self.diagram_type}")
        lines.append(f"> 方向: {self.direction}")
        lines.append(f"> 箭头: {'true' if self.with_arrows else 'false'}")
        lines.append("")

        # 节点表
        lines.append("## 节点")
        lines.append("")
        lines.append("| 文字 | 类型 | 阶段 | 备注 |")
        lines.append("| --- | --- | --- | --- |")
        for n in self.nodes:
            kind_label = kind_cn.get(n.kind, n.kind)
            phase_label = n.phase if n.phase else " "
            note_label = n.note if n.note else " "
            lines.append(f"| {n.text} | {kind_label} | {phase_label} | {note_label} |")
        lines.append("")

        # 连线列表
        lines.append("## 连线")
        lines.append("")
        for e in self.edges:
            extras: List[str] = []
            # label 用裸值（短）或显式 label=（多属性时仍可读）
            if e.label:
                extras.append(e.label)
            if e.style != "solid":
                extras.append(f"style={e.style}")
            if e.is_loopback:
                extras.append("loopback=true")
            tag = f" `[{', '.join(extras)}]`" if extras else ""
            lines.append(f"- {e.src_text} → {e.dst_text}{tag}")

        return "\n".join(lines).rstrip() + "\n"