#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
端到端 demo（v1.5.0 新增）：自然语言 → .md → SVG/VSDX/PPTX

演示 Markdown 中间产物的双向编辑能力：
  1) parse()         从自然语言生成 DiagramSpec
  2) to_markdown()   把 DiagramSpec 序列化为 .md 文件
  3) load_markdown() 读 .md 文件回 DiagramSpec
  4) from_spec()/from_markdown() 把 DiagramSpec 渲染为三种格式

运行：
    python gen_from_markdown.py
"""

import os
import sys

# 让脚本能直接运行（无需安装包）
SKILL_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(SKILL_DIR, "templates"))

from natural_language_parser import parse
from markdown_parser import load_markdown
from svg_flowchart import FlowchartBuilder
from dsl_spec import DiagramSpec


# ── Demo 输入 ──────────────────────────────────────────

DEMO_TEXT = """用户登录流程：
开始 → 输入用户名密码 → 校验信息 →[是] 进入首页 → 结束
校验信息 →[否] 提示错误 → 重新输入（回流到校验信息）"""

MD_PATH = os.path.join(SKILL_DIR, "demo_login.md")
SVG_PATH = os.path.join(SKILL_DIR, "demo_login.svg")
VSDX_PATH = os.path.join(SKILL_DIR, "demo_login.vsdx")
PPTX_PATH = os.path.join(SKILL_DIR, "demo_login.pptx")


def banner(title: str):
    print()
    print("=" * 60)
    print(f"  {title}")
    print("=" * 60)


def main():
    # ── Round 1: 自然语言 → DiagramSpec ──────────
    banner("Round 1: parse()  从自然语言生成 DiagramSpec")
    spec = parse(DEMO_TEXT, title="用户登录流程")
    print(spec.pretty())
    warns = spec.validate()
    if warns:
        print("\nvalidate() warnings:", warns)

    # ── Round 2: DiagramSpec → .md（中间产物）────
    banner(f"Round 2: to_markdown()  →  {os.path.basename(MD_PATH)}")
    md_text = spec.to_markdown()
    with open(MD_PATH, "w", encoding="utf-8") as f:
        f.write(md_text)
    print(md_text)
    print(f"\n[写入] {MD_PATH} ({os.path.getsize(MD_PATH)} bytes)")

    # ── Round 3: .md → DiagramSpec（round-trip）──
    banner("Round 3: load_markdown()  从 .md 反向加载")
    spec2 = load_markdown(MD_PATH)
    print(spec2.pretty())
    warns = spec2.validate()
    if warns:
        print("\nvalidate() warnings:", warns)

    # ── Round-trip 一致性校验 ────────────────────
    banner("Round-trip 一致性")
    node_texts_eq = [n.text for n in spec.nodes] == [n.text for n in spec2.nodes]
    edge_count_eq = len(spec.edges) == len(spec2.edges)
    edge_tuples_eq = (
        [(e.src_text, e.dst_text) for e in spec.edges]
        == [(e.src_text, e.dst_text) for e in spec2.edges]
    )
    title_eq = spec.title == spec2.title
    print(f"  节点文字序列一致:    {node_texts_eq}")
    print(f"  边数一致:           {edge_count_eq}")
    print(f"  边 (src,dst) 一致:  {edge_tuples_eq}")
    print(f"  标题一致:           {title_eq}")
    if not all([node_texts_eq, edge_count_eq, edge_tuples_eq, title_eq]):
        print("❌ round-trip 不一致，请检查 markdown_parser 实现")
    else:
        print("✅ round-trip 完全一致")

    # ── Round 4: .md → SVG（一站式）────────────
    banner(f"Round 4: FlowchartBuilder.from_markdown()  →  {os.path.basename(SVG_PATH)}")
    FlowchartBuilder.from_markdown(MD_PATH, SVG_PATH).save()

    # ── Round 5: spec → VSDX（可选）────────────
    banner(f"Round 5: VisioFlowchart.from_spec()  →  {os.path.basename(VSDX_PATH)}")
    try:
        from visio_com import VisioFlowchart
        vf = VisioFlowchart.from_spec(spec2, VSDX_PATH)
        vf.save()
        print(f"  ✅ VSDX 已生成: {VSDX_PATH}")
    except ImportError as e:
        print(f"  ⏭ 跳过 VSDX（{e}）")
    except Exception as e:
        print(f"  ⚠ VSDX 生成失败: {type(e).__name__}: {e}")

    # ── Round 6: spec → PPTX（可选）────────────
    banner(f"Round 6: PptxFlowchart.from_spec()  →  {os.path.basename(PPTX_PATH)}")
    try:
        from pptx_flowchart import PptxFlowchart
        pf = PptxFlowchart.from_spec(spec2, PPTX_PATH)
        pf.save()
        # 验证节点数
        from pptx import Presentation
        prs = Presentation(PPTX_PATH)
        n = len(prs.slides[0].shapes)
        print(f"  ✅ PPTX 已生成: {PPTX_PATH} (slide 0 含 {n} 个 shape)")
    except ImportError as e:
        print(f"  ⏭ 跳过 PPTX（{e}）")
    except Exception as e:
        print(f"  ⚠ PPTX 生成失败: {type(e).__name__}: {e}")

    banner("全部完成")
    for p in (MD_PATH, SVG_PATH, VSDX_PATH, PPTX_PATH):
        if os.path.exists(p):
            print(f"  📄 {os.path.basename(p)}  ({os.path.getsize(p)} bytes)")


if __name__ == "__main__":
    main()