#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
IR Adapter —— JSON 中间表示 ↔ 4 个 Generator（SVG / VSDX / PPTX）。

设计动机
--------
4 个 Generator（svg_flowchart / visio_xml / visio_com / pptx_flowchart）的
公开 API 风格各异：

  - 边参数：SVG 用 Node 对象；visio_xml 用 text 字符串；
           visio_com / pptx 用整数索引。
  - 自动连：SVG 是 connect_all()，其他三个是 auto_connect()。
  - with_arrows 默认：visio_xml 是 True（与论文模板对齐），
                      其他三个是 False。

为统一 Claude 的输出契约，本模块提供 **统一 JSON IR** 作为唯一输入，
内部把 IR 转换为 DiagramSpec 后调用 Generator 的 `from_spec()` classmethod。
这样 4 个 Generator 的源代码 **一行不动**，所有 API 差异由 Adapter 抹平。

JSON IR 契约见 IR_CONTRACT.md（人类可读）和 ir_schema.json（机器可读）。
最小示例见模块底部 __main__。

用法
----
    from templates.ir_adapter import to_svg, to_vsdx, to_pptx

    ir = {
        "meta": {"title": "示例", "with_arrows": False},
        "nodes": [
            {"text": "开始", "kind": "terminal_start"},
            {"text": "处理", "kind": "process"},
            {"text": "结束", "kind": "terminal_end"},
        ],
        "edges": [
            {"src": "开始", "dst": "处理"},
            {"src": "处理", "dst": "结束"},
        ],
    }

    to_svg(ir, "out.svg").save()
    to_vsdx(ir, "out.vsdx").save()      # 默认走 visio_xml（纯 Python，跨平台）
    to_pptx(ir, "out.pptx").save()
"""

from typing import Any, Dict, List

from dsl_spec import (
    DiagramSpec, NodeSpec, EdgeSpec,
    NODE_KIND_START, NODE_KIND_END, NODE_KIND_PROCESS,
    NODE_KIND_DECISION, NODE_KIND_IO_INPUT, NODE_KIND_IO_OUTPUT,
    NODE_KIND_SUBPROCESS, NODE_KIND_DATABASE, NODE_KIND_ANNOTATION,
)


# ── IR 节点 kind → dsl_spec.NODE_KIND_* 映射表 ──────────────
# 与 ir_schema.json 中 node.kind 枚举严格对齐（机器可读契约）
_IR_KIND_TO_DSL = {
    "terminal_start": NODE_KIND_START,
    "terminal_end":   NODE_KIND_END,
    "process":        NODE_KIND_PROCESS,
    "decision":       NODE_KIND_DECISION,
    "io_input":       NODE_KIND_IO_INPUT,
    "io_output":      NODE_KIND_IO_OUTPUT,
    "subprocess":     NODE_KIND_SUBPROCESS,
    "database":       NODE_KIND_DATABASE,
    "annotation":     NODE_KIND_ANNOTATION,
}


def _ir_to_spec(ir: Dict[str, Any]) -> DiagramSpec:
    """把 JSON IR（dict）转换为 DiagramSpec。"""
    meta = ir.get("meta", {}) or {}
    spec = DiagramSpec(
        title=meta.get("title", ""),
        diagram_type=meta.get("diagram_type", "flowchart"),
        direction=meta.get("direction", "vertical"),
        with_arrows=meta.get("with_arrows", False),
    )

    # 节点
    for n in ir.get("nodes", []):
        kind_dsl = _IR_KIND_TO_DSL.get(n.get("kind"))
        if kind_dsl is None:
            raise ValueError(
                f"未知节点 kind={n.get('kind')!r}（合法值见 ir_schema.json）"
            )
        spec.nodes.append(NodeSpec(
            text=n["text"],
            kind=kind_dsl,
            phase=n.get("phase", "") or "",
            note=str(n.get("position", "")) if "position" in n else "",
        ))

    # 边
    for e in ir.get("edges", []):
        is_loop = bool(e.get("is_loopback", False))
        # 回环默认虚线（如未显式给 style）
        style = e.get("style") or ("dashed" if is_loop else "solid")
        spec.edges.append(EdgeSpec(
            src_text=e["src"],
            dst_text=e["dst"],
            label=e.get("label", "") or "",
            style=style,
            is_loopback=is_loop,
        ))

    return spec


def _node_positions(ir: Dict[str, Any]) -> Dict[str, tuple]:
    """提取 IR 中所有带 position 的节点 → {text: (x, y, w, h)} 英寸。
    供 visio_xml / svg 的 from_spec 走 node_positions 覆盖默认布局（架构图分层用）。"""
    out: Dict[str, tuple] = {}
    for n in ir.get("nodes", []):
        pos = n.get("position")
        if pos and all(k in pos for k in ("x", "y", "w", "h")):
            out[n["text"]] = (pos["x"], pos["y"], pos["w"], pos["h"])
    return out


# ── 4 个公开入口（to_svg / to_vsdx_xml / to_vsdx_com / to_pptx） ──────

def to_svg(ir: Dict[str, Any], filepath: str):
    """IR → SVG（推荐首选）。无第三方依赖。"""
    from svg_flowchart import FlowchartBuilder
    spec = _ir_to_spec(ir)
    positions = _node_positions(ir)
    return FlowchartBuilder.from_spec(
        spec, filepath,
        node_positions=positions or None,
    )


def to_vsdx_xml(ir: Dict[str, Any], filepath: str):
    """IR → vsdx（纯 Python XML 直写，跨平台，无需 Visio）。
    这是默认推荐的 vsdx 入口（无需 pywin32 / Visio 安装）。

    注：VisioXmlFlowchart.from_spec 不支持 node_positions kwarg（与 svg/visio_com/pptx 不一致），
    因此本入口直接走 add_node + 手动设 XNode.x/y/w/h 来覆盖默认布局（架构图分层）。"""
    from visio_xml import VisioXmlFlowchart
    spec = _ir_to_spec(ir)
    fc = VisioXmlFlowchart.from_spec(spec, filepath)

    # 应用 IR 中声明的 position 覆盖（架构图分层布局）
    positions = _node_positions(ir)
    if positions:
        for node in fc.nodes:
            pos = positions.get(node.text)
            if pos:
                node.x, node.y, node.w, node.h = pos
    return fc


def to_vsdx_com(ir: Dict[str, Any], filepath: str):
    """IR → vsdx（Visio COM 自动化）。需要 Windows + Visio + pywin32。

    仅在需要「用 Visio 主题 / 模板 master」时使用；否则请用 to_vsdx_xml。
    若环境不具备依赖，函数体 import 阶段会抛 ImportError。"""
    from visio_com import VisioFlowchart
    spec = _ir_to_spec(ir)
    positions = _node_positions(ir)
    return VisioFlowchart.from_spec(
        spec, filepath,
        node_positions=positions or None,
    )


def to_pptx(ir: Dict[str, Any], filepath: str):
    """IR → PowerPoint。"""
    from pptx_flowchart import PptxFlowchart
    spec = _ir_to_spec(ir)
    positions = _node_positions(ir)
    return PptxFlowchart.from_spec(
        spec, filepath,
        node_positions=positions or None,
    )


# ── 便捷别名（更短更常用） ──────────────────────────────

# 大多数用户不需要区分 visio_xml 和 visio_com —— 默认走 XML 直写（跨平台）。
to_vsdx = to_vsdx_xml


# ── 自检 ─────────────────────────────────────────

if __name__ == "__main__":
    # 最小示例：3 节点 + 2 边的流程图
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    parent = os.path.dirname(here)

    _ir = {
        "meta": {"title": "Adapter 自检示例", "direction": "vertical"},
        "nodes": [
            {"text": "开始", "kind": "terminal_start"},
            {"text": "处理", "kind": "process", "phase": "analysis"},
            {"text": "结束", "kind": "terminal_end"},
        ],
        "edges": [
            {"src": "开始", "dst": "处理"},
            {"src": "处理", "dst": "结束"},
        ],
    }

    spec = _ir_to_spec(_ir)
    print("✅ IR → DiagramSpec 转换成功：")
    print(spec.pretty())
    print()
    print("✅ IR node_positions 提取：", _node_positions(_ir) or "(空)")
    print()
    print("模块级入口：to_svg / to_vsdx_xml / to_vsdx_com / to_pptx")
