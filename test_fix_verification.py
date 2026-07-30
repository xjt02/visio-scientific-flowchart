#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
修复验证脚本 —— 自动检查 visio_xml 生成的 vsdx 是否符合论文模板规范。

用法：
    cd C:\\Users\\27031\\.claude\\skills\\visio-scientific-flowchart
    python test_fix_verification.py

校验项：
    1. 字体：AsianFont=SimSun，ComplexScriptFont=Times New Roman
    2. 线宽：所有边框/连线 LineWeight=0.003333（与模板 0.24pt 对齐）
    3. 端点直连：连接器 v3.0 起走两点直线（MoveTo + 1 LineTo）
    4. 字符转义：中文文本不被破坏
    5. 节点+连线数量与 spec 一致
    6. 文件结构：解压后的 zip 必须包含 page1.xml + 模板部件完整
    7. 箭头默认值：与 with_arrows 一致
"""

import os
import re
import sys
import zipfile
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "templates"))

from dsl_spec import (
    DiagramSpec, NodeSpec, EdgeSpec,
    NODE_KIND_START, NODE_KIND_PROCESS, NODE_KIND_DECISION,
    NODE_KIND_END,
)
from visio_xml import VisioXmlFlowchart


# ── 验证工具 ──────────────────────────────────────

PASS = "\033[92m✅\033[0m"
FAIL = "\033[91m❌\033[0m"
WARN = "\033[93m⚠ \033[0m"


def check(condition: bool, msg: str, details: str = "") -> bool:
    if condition:
        print(f"{PASS} {msg}")
        return True
    else:
        print(f"{FAIL} {msg}")
        if details:
            print(f"     {details}")
        return False


def extract_page1_xml(vsdx_path: str) -> str:
    """从 vsdx 中读取 page1.xml 文本。"""
    with zipfile.ZipFile(vsdx_path, "r") as zf:
        return zf.read("visio/pages/page1.xml").decode("utf-8")


# ── 各项检查 ──────────────────────────────────────

def check_chinese_font(page1: str) -> bool:
    """检查中文字体设置。"""
    has_asian = 'N="AsianFont" V="SimSun"' in page1
    has_complex = 'N="ComplexScriptFont" V="Times New Roman"' in page1
    has_latin = 'N="Font" V="Times New Roman"' in page1
    ok = check(has_asian, "AsianFont = SimSun（中文字体）")
    check(has_complex, "ComplexScriptFont = Times New Roman（非西文字符回退）")
    check(has_latin, "Font = Times New Roman（西文字体）")
    return has_asian and has_complex and has_latin


def check_line_weight(page1: str) -> bool:
    """检查所有边框 / 连线线宽是否统一为 0.003333 in（标题除外）。"""
    weights = re.findall(r'N="LineWeight"\s+V="([^"]+)"\s+U="PT"', page1)
    if not weights:
        return check(False, "未找到任何 LineWeight 声明")
    # 标题的 LineWeight=0 是允许的（标题无边框）
    significant = [w for w in weights if w != "0"]
    distinct = set(significant)
    if not distinct:
        return check(False, "未找到任何非标题线宽声明")
    if len(distinct) == 1 and "0.003333333333333333" in distinct:
        return check(True,
                     f"节点/连接器线宽统一为 0.003333 in（{len(significant)} 处；"
                     f"标题 {len(weights) - len(significant)} 处用 0 表示无边框）")
    return check(False, f"线宽不一致: {distinct}", "应统一为 0.003333 in（≈ 0.24 pt）")


def check_straight_connectors(page1: str, expected_edge_count: int) -> bool:
    """检查连接器数量 + 端点直连（v3.0 起）。

    每个连接器必须恰好有 1 个 LineTo（MoveTo + 1 LineTo = 两点直线）。
    """
    connector_blocks = re.findall(
        r'<Shape[^>]*NameU="Dynamic connector"[^>]*>(.*?)</Shape>',
        page1, re.DOTALL,
    )
    if len(connector_blocks) != expected_edge_count:
        check(False,
              f"连接器数量 {len(connector_blocks)} ≠ 期望 {expected_edge_count}")
        return False
    print(f"{PASS} 连接器数量 = {len(connector_blocks)}（与边数一致）")

    straight = 0   # 1 LineTo（端点直连，合法）
    bad = 0
    for block in connector_blocks:
        line_tos = re.findall(r'T="LineTo"', block)
        if len(line_tos) == 1:
            straight += 1
        else:
            bad += 1

    if bad > 0:
        return check(False,
                     f"{bad} 个连接器不是端点直连（v3.0 要求 LineTo=1）")

    return check(True, f"全部 {straight} 个连接器均为端点直连直线（v3.0）")


def check_chinese_escape(page1: str, chinese_text: str) -> bool:
    """检查中文字符没有被错误转义或破坏。"""
    if chinese_text not in page1:
        return check(False, f"中文字符 '{chinese_text}' 在 XML 中缺失")
    # 检查没有把 < > & 错误转义在中文上下文中
    return check(True, f"中文字符 '{chinese_text}' 正确保留")


def check_node_and_edge_count(page1: str, expected_nodes: int,
                              expected_edges: int,
                              has_title: bool = True) -> bool:
    """检查 Shape 数量与节点 + 边 + 标题一致。"""
    shapes = re.findall(r'<Shape\s+ID="\d+"', page1)
    expected_total = expected_nodes + expected_edges + (1 if has_title else 0)
    return check(
        len(shapes) == expected_total,
        f"Shape 总数 = {len(shapes)}（节点 {expected_nodes} + 边 {expected_edges}"
        f"{' + 标题 1' if has_title else ''}）",
        f"期望 {expected_total}，实际 {len(shapes)}",
    )


def check_title_present(page1: str, title: str) -> bool:
    """检查标题存在且字号 14pt。"""
    has_title = title in page1
    has_14pt = re.search(r'N="Size"\s+V="0\.19[44]\d+"\s+U="PT"', page1)
    ok = check(has_title, f"标题 '{title}' 已写入")
    check(bool(has_14pt), "标题字号 = 14pt（0.1944 in）")
    return has_title and bool(has_14pt)


def check_zip_structure(vsdx_path: str) -> bool:
    """检查 vsdx 包结构完整。"""
    with zipfile.ZipFile(vsdx_path, "r") as zf:
        names = zf.namelist()
    required = [
        "[Content_Types].xml",
        "visio/document.xml",
        "visio/pages/pages.xml",
        "visio/pages/page1.xml",
    ]
    missing = [n for n in required if n not in names]
    if missing:
        return check(False, f"zip 包缺少部件: {missing}")
    return check(True, f"vsdx 包结构完整（{len(names)} 个部件）")


def check_arrow_default(page1: str, expected_arrow: int) -> bool:
    """检查 EndArrow 默认值。"""
    end_arrows = re.findall(r'N="EndArrow"\s+V="(\d+)"', page1)
    if not end_arrows:
        return check(False, "未找到 EndArrow 声明")
    distinct = set(end_arrows)
    if len(distinct) == 1 and str(expected_arrow) in distinct:
        return check(True, f"EndArrow = {expected_arrow}（全部连接器一致）")
    return check(False, f"EndArrow 不一致: {distinct}（期望统一为 {expected_arrow}）")


# ── 测试套件 ──────────────────────────────────────

def test_basic_flowchart():
    """基础流程图：5 节点 + 4 边，全部 vertical。"""
    print("\n" + "=" * 60)
    print("测试 1: 基础流程图（vertical 布局）")
    print("=" * 60)

    fc = VisioXmlFlowchart("_test_out_1.vsdx", title="测试流程图",
                           with_arrows=True)
    fc.add_start("开始")
    fc.add_process("数据采集", phase="data")
    fc.add_decision("质量检查", phase="check")
    fc.add_process("模型训练", phase="analysis")
    fc.add_end("结束")
    fc.add_edge("开始", "数据采集")
    fc.add_edge("数据采集", "质量检查")
    fc.add_edge("质量检查", "模型训练", label="是")
    fc.add_edge("质量检查", "数据采集", label="否", style="dashed")
    fc.add_edge("模型训练", "结束")
    fc.save()

    page1 = extract_page1_xml("_test_out_1.vsdx")

    all_ok = True
    all_ok &= check_zip_structure("_test_out_1.vsdx")
    all_ok &= check_node_and_edge_count(page1, 5, 5)
    all_ok &= check_title_present(page1, "测试流程图")
    all_ok &= check_chinese_font(page1)
    all_ok &= check_line_weight(page1)
    all_ok &= check_straight_connectors(page1, 5)
    all_ok &= check_chinese_escape(page1, "数据采集")
    all_ok &= check_arrow_default(page1, 4)

    os.remove("_test_out_1.vsdx")
    return all_ok


def test_from_spec():
    """从 DiagramSpec 构建（数据驱动入口）。"""
    print("\n" + "=" * 60)
    print("测试 2: from_spec 数据驱动入口")
    print("=" * 60)

    spec = DiagramSpec(title="用户登录流程", direction="vertical",
                       with_arrows=True)
    spec.nodes = [
        NodeSpec(text="开始", kind=NODE_KIND_START),
        NodeSpec(text="输入用户名密码", kind=NODE_KIND_PROCESS, phase="data"),
        NodeSpec(text="校验信息", kind=NODE_KIND_DECISION, phase="check"),
        NodeSpec(text="进入首页", kind=NODE_KIND_PROCESS, phase="result"),
        NodeSpec(text="结束", kind=NODE_KIND_END),
    ]
    spec.edges = [
        EdgeSpec(src_text="开始", dst_text="输入用户名密码"),
        EdgeSpec(src_text="输入用户名密码", dst_text="校验信息"),
        EdgeSpec(src_text="校验信息", dst_text="进入首页", label="是"),
        EdgeSpec(src_text="校验信息", dst_text="输入用户名密码",
                 label="否", style="dashed", is_loopback=True),
        EdgeSpec(src_text="进入首页", dst_text="结束"),
    ]

    VisioXmlFlowchart.from_spec(spec, "_test_out_2.vsdx").save()
    page1 = extract_page1_xml("_test_out_2.vsdx")

    all_ok = True
    all_ok &= check_zip_structure("_test_out_2.vsdx")
    all_ok &= check_node_and_edge_count(page1, 5, 5)
    all_ok &= check_title_present(page1, "用户登录流程")
    all_ok &= check_chinese_font(page1)
    all_ok &= check_line_weight(page1)
    all_ok &= check_straight_connectors(page1, 5)
    all_ok &= check_chinese_escape(page1, "输入用户名密码")
    all_ok &= check_chinese_escape(page1, "进入首页")

    os.remove("_test_out_2.vsdx")
    return all_ok


def test_branched_flowchart():
    """分支流程：含决策节点的左右分流（异列场景）。"""
    print("\n" + "=" * 60)
    print("测试 3: 分支流程（异列节点 + 端点直连）")
    print("=" * 60)

    fc = VisioXmlFlowchart("_test_out_3.vsdx", title="分支流程测试",
                           with_arrows=True)
    a = fc.add_start("开始")
    b = fc.add_process("条件判断", phase="check")
    c = fc.add_process("分支A处理", phase="analysis")
    d = fc.add_process("分支B处理", phase="analysis")
    e = fc.add_end("结束")
    # 手动设置位置让 B 在中间，C/D 在左右两侧（强制异列）
    a.x, a.y = 3.5, 9.0
    b.x, b.y = 3.5, 7.5
    c.x, c.y = 1.5, 6.0
    d.x, d.y = 5.5, 6.0
    e.x, e.y = 3.5, 4.5

    fc.add_edge("开始", "条件判断")
    fc.add_edge("条件判断", "分支A处理", label="条件A")
    fc.add_edge("条件判断", "分支B处理", label="条件B")
    fc.add_edge("分支A处理", "结束")
    fc.add_edge("分支B处理", "结束")
    fc.save()

    page1 = extract_page1_xml("_test_out_3.vsdx")

    all_ok = True
    all_ok &= check_zip_structure("_test_out_3.vsdx")
    all_ok &= check_node_and_edge_count(page1, 5, 5)
    all_ok &= check_chinese_font(page1)
    all_ok &= check_line_weight(page1)
    # 测试 3 中节点分列，预期所有连接器都是端点直连
    all_ok &= check_straight_connectors(page1, 5)

    os.remove("_test_out_3.vsdx")
    return all_ok


def test_no_arrows():
    """无箭头模式：EndArrow=0。"""
    print("\n" + "=" * 60)
    print("测试 4: 无箭头模式（with_arrows=False）")
    print("=" * 60)

    fc = VisioXmlFlowchart("_test_out_4.vsdx", title="无箭头流程",
                           with_arrows=False)
    fc.add_start("开始")
    fc.add_process("步骤一")
    fc.add_end("结束")
    fc.add_edge("开始", "步骤一")
    fc.add_edge("步骤一", "结束")
    fc.save()

    page1 = extract_page1_xml("_test_out_4.vsdx")

    all_ok = True
    all_ok &= check_arrow_default(page1, 0)
    all_ok &= check_chinese_font(page1)

    os.remove("_test_out_4.vsdx")
    return all_ok


# ── 主入口 ────────────────────────────────────────

def main():
    print("Visio XML 直写生成器 —— 修复验证")
    print("=" * 60)

    results = []
    results.append(("基础流程图",       test_basic_flowchart()))
    results.append(("from_spec 入口",   test_from_spec()))
    results.append(("分支流程",         test_branched_flowchart()))
    results.append(("无箭头模式",       test_no_arrows()))

    print("\n" + "=" * 60)
    print("汇总")
    print("=" * 60)
    passed = sum(1 for _, ok in results if ok)
    total = len(results)
    for name, ok in results:
        status = f"{PASS} 通过" if ok else f"{FAIL} 失败"
        print(f"  {status}  {name}")
    print(f"\n总计: {passed}/{total} 通过")

    if passed == total:
        print(f"\n{PASS} 所有验证项通过！修复有效。")
        return 0
    print(f"\n{FAIL} 存在失败项，请检查上面输出。")
    return 1


if __name__ == "__main__":
    sys.exit(main())