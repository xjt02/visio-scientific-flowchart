#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统一 demo 入口 —— 演示 visio-scientific-flowchart 的 4 大能力。

用法：
    python gen_demo.py --list                              # 列出所有 demo
    python gen_demo.py <demo_id> --format svg|vsdx|pptx    # 单场景指定格式
    python gen_demo.py all                                 # 所有 demo 跑一遍
    python gen_demo.py --ir path/to/graph.json --format svg   # 从自定义 IR 渲染

4 个 demo 场景：
    login              v1.5.0 Markdown 中间产物 round-trip
    natural-language   v1.3.0 自然语言解析器（3 种描述风格）
    library-arch       v1.4.0 缩小版架构图
    student-course-arch v1.4.0 + v5 紧凑布局（B/S 三层）

所有产物统一写到 skill/output/。
"""

import argparse
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "templates"))

# 让 IR_CONTRACT.md / ir_schema.json 文档里的输出和这里一致
OUTPUT_DIR = os.path.join(HERE, "output")


# ── 4 个 demo 场景的 IR 定义（Claude 也应输出这种 JSON 风格） ─────────

IR_LOGIN = {
    "meta": {"title": "用户登录流程", "with_arrows": False},
    "nodes": [
        {"text": "开始",         "kind": "terminal_start"},
        {"text": "输入用户名密码", "kind": "io_input", "phase": "data"},
        {"text": "校验信息",     "kind": "process", "phase": "check"},
        {"text": "提示错误",     "kind": "process"},
        {"text": "重新输入",     "kind": "io_input", "phase": "data"},
        {"text": "进入首页",     "kind": "process", "phase": "result"},
        {"text": "结束",         "kind": "terminal_end"},
    ],
    "edges": [
        {"src": "开始",          "dst": "输入用户名密码"},
        {"src": "输入用户名密码", "dst": "校验信息"},
        {"src": "校验信息",      "dst": "进入首页",  "label": "是"},
        {"src": "校验信息",      "dst": "提示错误",  "label": "否"},
        {"src": "提示错误",      "dst": "重新输入"},
        {"src": "重新输入",      "dst": "校验信息",  "style": "dashed", "is_loopback": True},
        {"src": "进入首页",      "dst": "结束"},
    ],
}

IR_LIBRARY_ARCH = {
    "meta": {"title": "图书借阅管理系统架构图", "with_arrows": False},
    "nodes": [
        {"text": "读者",       "kind": "process", "phase": "client",
         "position": {"x": 1.0, "y": 8.0, "w": 0.9, "h": 0.35}},
        {"text": "Web 前端",   "kind": "process", "phase": "server",
         "position": {"x": 3.0, "y": 8.0, "w": 0.9, "h": 0.35}},
        {"text": "业务服务器", "kind": "process", "phase": "server",
         "position": {"x": 3.0, "y": 5.5, "w": 0.9, "h": 0.35}},
        {"text": "管理员",     "kind": "process", "phase": "client",
         "position": {"x": 1.0, "y": 5.5, "w": 0.9, "h": 0.35}},
        {"text": "图书数据库", "kind": "process", "phase": "data",
         "position": {"x": 5.0, "y": 6.75, "w": 0.9, "h": 0.35}},
    ],
    "edges": [
        {"src": "读者",       "dst": "Web 前端",   "label": "图书查询"},
        {"src": "Web 前端",   "dst": "业务服务器", "label": "业务请求"},
        {"src": "业务服务器", "dst": "图书数据库", "label": "读写"},
        {"src": "管理员",     "dst": "Web 前端",   "label": "图书管理"},
    ],
}

IR_STUDENT_COURSE_ARCH = {
    "meta": {"title": "学生选课管理系统架构图", "with_arrows": False},
    "nodes": [
        {"text": "学生",       "kind": "process", "phase": "client",
         "position": {"x": 1.0, "y": 8.0, "w": 0.9, "h": 0.35}},
        {"text": "教师",       "kind": "process", "phase": "client",
         "position": {"x": 5.0, "y": 5.5, "w": 0.9, "h": 0.35}},
        {"text": "Web 前端",   "kind": "process", "phase": "server",
         "position": {"x": 3.0, "y": 8.0, "w": 0.9, "h": 0.35}},
        {"text": "业务服务器", "kind": "process", "phase": "server",
         "position": {"x": 3.0, "y": 5.5, "w": 0.9, "h": 0.35}},
        {"text": "课程数据库", "kind": "process", "phase": "data",
         "position": {"x": 5.0, "y": 3.5, "w": 0.9, "h": 0.35}},
    ],
    "edges": [
        {"src": "学生",       "dst": "Web 前端",   "label": "课程查询、选课"},
        {"src": "教师",       "dst": "Web 前端",   "label": "课程管理"},
        {"src": "Web 前端",   "dst": "业务服务器", "label": "业务请求"},
        {"src": "业务服务器", "dst": "课程数据库", "label": "课程信息读写"},
        {"src": "业务服务器", "dst": "教师",       "label": "成绩提交"},
    ],
}


# ── natural-language demo 用自然语言描述（走解析器） ─────────

NL_DESCRIPTIONS = {
    "arrow": "用户登录流程：开始 → 输入用户名密码 → 校验信息 →[是] 进入首页 → 结束",
    "numbered": (
        "1. 开始\n"
        "2. 数据采集\n"
        "3. 数据预处理\n"
        "4. 特征工程\n"
        "5. 特征是否充分，是：进入模型训练；否：返回特征工程\n"
        "6. 模型训练\n"
        "7. 模型评估\n"
        "8. 性能是否达标，是：输出结果；否：返回模型训练\n"
        "9. 输出结果\n"
        "10. 结束"
    ),
    "yaml": (
        "研究流程:\n"
        "  开始:\n"
        "    数据采集:\n"
        "      数据预处理:\n"
        "        数据质量是否合格:\n"
        "          是: 模型训练\n"
        "          否: 重新采集\n"
        "        模型训练:\n"
        "          模型评估:\n"
        "            性能是否达标:\n"
        "              是: 输出结果\n"
        "              否: 重新训练"
    ),
}


# ── Adapter 入口按 format 路由 ───────────────────────────────

def render(ir: dict, fmt: str, out_path: str):
    """统一入口：IR → fmt 产物。fmt = 'svg' | 'vsdx' | 'pptx'。

    v3.1 起：fmt='vsdx' 默认走 visio_com（论文模板保真度最高）。
    无 Visio 环境请改调 `to_vsdx_xml()`。
    """
    if fmt == "svg":
        from ir_adapter import to_svg
        to_svg(ir, out_path).save()
    elif fmt == "vsdx":
        # 默认走 visio_com（论文模板保真度最高；需 Windows + Visio + pywin32）
        from ir_adapter import to_vsdx_com
        to_vsdx_com(ir, out_path).save()
    elif fmt == "pptx":
        from ir_adapter import to_pptx
        to_pptx(ir, out_path).save()
    else:
        raise ValueError(f"未知 format: {fmt}（合法值：svg/vsdx/pptx）")


# ── 4 个 demo 场景的执行逻辑 ───────────────────────────────

def demo_login(fmt: str) -> list:
    """v1.5.0 Markdown 中间产物 round-trip。先把 IR 写成 .md（人类可读中间产物），
    再用 markdown_parser 读回 DiagramSpec，最后渲染为指定格式。"""
    from ir_adapter import _ir_to_spec
    from markdown_parser import load_markdown

    # Round 1: IR → DiagramSpec
    spec = _ir_to_spec(IR_LOGIN)

    # Round 2: DiagramSpec → .md（中间产物）
    md_text = spec.to_markdown()
    md_path = os.path.join(OUTPUT_DIR, "demo_login.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_text)

    # Round 3: .md → DiagramSpec（验证 round-trip）
    spec2 = load_markdown(md_path)

    # Round 4: 用 IR 渲染（不走 round-trip 结果，直接用原始 IR）
    out = os.path.join(OUTPUT_DIR, f"demo_login.{fmt}")
    render(IR_LOGIN, fmt, out)
    return [md_path, out]


def demo_natural_language(fmt: str) -> list:
    """v1.3.0 自然语言解析器（3 种风格）。"""
    from natural_language_parser import parse

    outs = []
    for style, desc in NL_DESCRIPTIONS.items():
        spec = parse(desc)
        out = os.path.join(OUTPUT_DIR, f"demo_nl_{style}.{fmt}")
        # 用 IR 中转（spec 已经是 DiagramSpec，但走 ir_adapter 保持接口一致）
        from ir_adapter import _ir_to_spec as _ir
        # IR 中转需要 nodes/edges 的字典形式 —— 从 spec.to_dict() 直接构造 IR
        d = spec.to_dict()
        ir = {"meta": {k: d[k] for k in ("title", "diagram_type", "direction", "with_arrows")},
              "nodes": [{"text": n["text"], "kind": n["kind"], "phase": n.get("phase", "")}
                        for n in d["nodes"]],
              "edges": [{"src": e["src"], "dst": e["dst"], "label": e.get("label", ""),
                         "style": e.get("style", "solid"), "is_loopback": e.get("is_loopback", False)}
                        for e in d["edges"]]}
        render(ir, fmt, out)
        outs.append(out)
    return outs


def demo_library_arch(fmt: str) -> list:
    """v1.4.0 缩小版架构图。"""
    out = os.path.join(OUTPUT_DIR, f"demo_library_arch.{fmt}")
    render(IR_LIBRARY_ARCH, fmt, out)
    return [out]


def demo_student_course_arch(fmt: str) -> list:
    """v1.4.0 缩小版 + v5 紧凑布局（B/S 三层 5 节点架构图）。"""
    out = os.path.join(OUTPUT_DIR, f"demo_student_course_arch.{fmt}")
    render(IR_STUDENT_COURSE_ARCH, fmt, out)
    return [out]


DEMOS = {
    "login":               ("v1.5.0 Markdown round-trip",                       demo_login),
    "natural-language":    ("v1.3.0 自然语言解析器（3 种风格，3 个产物）",        demo_natural_language),
    "library-arch":        ("v1.4.0 缩小版架构图（5 节点 4 边）",                demo_library_arch),
    "student-course-arch": ("v1.4.0 + v5 紧凑布局（B/S 三层 5 节点 5 边）",       demo_student_course_arch),
}


# ── CLI 入口 ─────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="统一 demo 入口 —— 演示 visio-scientific-flowchart 的 4 大能力",
    )
    parser.add_argument(
        "demo_id", nargs="?",
        choices=list(DEMOS.keys()) + ["all"],
        help="demo 场景 ID（或 'all' 跑全部）",
    )
    parser.add_argument(
        "--format", "-f", dest="fmt", default="svg",
        choices=["svg", "vsdx", "pptx"],
        help="输出格式（默认 svg）",
    )
    parser.add_argument(
        "--ir", dest="ir_path", default=None,
        help="从自定义 JSON IR 文件渲染（指定此选项时 demo_id 忽略）",
    )
    parser.add_argument(
        "--list", action="store_true",
        help="列出所有 demo 场景",
    )

    args = parser.parse_args()
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    if args.list:
        print("可用 demo 场景：")
        print("-" * 60)
        for did, (desc, _) in DEMOS.items():
            print(f"  {did:<22}  {desc}")
        print(f"\n输出目录：{OUTPUT_DIR}")
        return 0

    if args.ir_path:
        import json
        with open(args.ir_path, "r", encoding="utf-8") as f:
            ir = json.load(f)
        out = os.path.join(OUTPUT_DIR, f"custom.{args.fmt}")
        print(f"从 IR {args.ir_path} 渲染 → {out}")
        render(ir, args.fmt, out)
        print(f"✅ 已生成：{out}")
        return 0

    if not args.demo_id:
        parser.print_help()
        return 1

    # 跑指定 demo（或全部）
    targets = list(DEMOS.keys()) if args.demo_id == "all" else [args.demo_id]
    failed = []
    for did in targets:
        desc, fn = DEMOS[did]
        print(f"\n=== {did}: {desc} ===")
        try:
            outs = fn(args.fmt)
            for o in outs:
                print(f"  ✅ {o}")
        except Exception as e:
            print(f"  ❌ 失败：{e}")
            traceback.print_exc()
            failed.append(did)

    if failed:
        print(f"\n⚠ 以下 demo 失败：{failed}")
        return 1
    print(f"\n🎉 全部完成。产物在 {OUTPUT_DIR}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
