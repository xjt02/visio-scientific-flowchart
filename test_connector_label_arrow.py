#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
v1.6.4 连线 label + 决策顶点粘接验证。

用法：
    cd C:\\Users\\27031\\.claude\\skills\\visio-scientific-flowchart
    python test_connector_label_arrow.py

校验项（与 v2.0 连接点抽象层 + v3.0 端点直连规范对齐）：
    1. visio_xml：菱形（decision）dst 的连线终点 = 菱形上/下/左/右顶点（绝对坐标）
    2. visio_xml：矩形（process/terminal）dst 的连线终点 = 矩形边中点
    3. visio_com：连接点自动推断 4 个方向（src 朝 dst 出射）
    4. visio_com：connect_shapes 新签名接受 src_vertex / dst_vertex 参数
    5. 登录验证流程图（5 节点 + 5 边，含 1 个 decision）走 visio_com 路径能正常生成 vsdx
    6. 中轴线对齐：垂直流程图所有节点 cx = page_w/2
    7. loopback 边 LinePattern=2（虚线）
    8. 主流程节点尺寸统一 1.5 × 0.5 in（decision 例外 2.0 × 0.8）
"""

import os
import re
import sys
import zipfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "templates"))


# ── 辅助函数 ──────────────────────────────────────

def _make_node(text, kind, cx, cy, w, h):
    """构造一个 visio_xml.XNode，参数为中心坐标 (cx, cy) + 尺寸 (w, h)。"""
    from visio_xml import XNode
    return XNode(text=text, kind=kind, phase="",
                 x=cx - w / 2, y=cy - h / 2, w=w, h=h)


# ── 测试用例 ──────────────────────────────────────

class TestVisioXmlDecisionEndpoint(unittest.TestCase):
    """v1.6.4：visio_xml 路径的菱形顶点粘接。"""

    def setUp(self):
        from visio_xml import _connector_path
        self._cp = _connector_path

    def test_decision_top_vertex(self):
        """src 在 dst 上方（src.cy > dst.cy）→ src 出 Bottom，dst 入 Top 顶点。
        Decision dst: cx=4, cy=8, w=1.6, h=0.9 → 上顶点 = (4, 8.45)
        箭头从 src 底边 (9.3) 向下指向 dst 顶顶点 → 终点 = dst 顶边 + ARROW_GAP_IN = 8.47
        """
        src = _make_node("s", "process",  4.0,  9.5, 1.5, 0.4)
        dst = _make_node("d", "decision", 4.0,  8.0, 1.6, 0.9)
        pts, pin_x, pin_y, w, h = self._cp(
            src.x+src.w/2, src.y+src.h/2, src.w, src.h, src.kind,
            dst.x+dst.w/2, dst.y+dst.h/2, dst.w, dst.h, dst.kind,
        )
        end_x = pin_x - w/2 + pts[-1][0]
        end_y = pin_y - h/2 + pts[-1][1]
        self.assertAlmostEqual(end_x, 4.0, places=3,
            msg=f"end_x 应 = 4.0 (dst cx)，实际 {end_x}")
        self.assertAlmostEqual(end_y, 8.47, places=3,
            msg=f"end_y 应 = 8.47 (dst 上顶点 8.45 + ARROW_GAP_IN 0.02)，实际 {end_y}")

    def test_decision_bottom_vertex(self):
        """src 在 dst 下方（src.cy < dst.cy）→ src 出 Top，dst 入 Bottom 顶点。
        Decision dst: cx=4, cy=8, w=1.6, h=0.9 → 下顶点 = (4, 7.55)
        箭头从 src 顶边 (6.7) 向上指向 dst 下顶点 → 终点 = dst 下边 - ARROW_GAP_IN = 7.53
        """
        src = _make_node("s", "process",  4.0,  6.5, 1.5, 0.4)
        dst = _make_node("d", "decision", 4.0,  8.0, 1.6, 0.9)
        pts, pin_x, pin_y, w, h = self._cp(
            src.x+src.w/2, src.y+src.h/2, src.w, src.h, src.kind,
            dst.x+dst.w/2, dst.y+dst.h/2, dst.w, dst.h, dst.kind,
        )
        end_x = pin_x - w/2 + pts[-1][0]
        end_y = pin_y - h/2 + pts[-1][1]
        self.assertAlmostEqual(end_x, 4.0, places=3)
        self.assertAlmostEqual(end_y, 7.53, places=3,
            msg=f"end_y 应 = 7.53 (dst 下顶点 7.55 - ARROW_GAP_IN 0.02)，实际 {end_y}")

    def test_decision_left_vertex(self):
        """src 在 dst 右侧（src.cx > dst.cx 且 |dx| > |dy|）→ src 出 Left，dst 入 Right 顶点。
        Decision dst: cx=4, cy=8, w=1.6, h=0.9 → 右顶点 = (4.8, 8.0)
        箭头从 src 左边向右指向 dst 右顶点 → 终点 = dst 右 + ARROW_GAP_IN = 4.82
        """
        src = _make_node("s", "process",  6.0,  8.0, 1.0, 0.4)
        dst = _make_node("d", "decision", 4.0,  8.0, 1.6, 0.9)
        pts, pin_x, pin_y, w, h = self._cp(
            src.x+src.w/2, src.y+src.h/2, src.w, src.h, src.kind,
            dst.x+dst.w/2, dst.y+dst.h/2, dst.w, dst.h, dst.kind,
        )
        end_x = pin_x - w/2 + pts[-1][0]
        end_y = pin_y - h/2 + pts[-1][1]
        self.assertAlmostEqual(end_x, 4.82, places=3,
            msg=f"end_x 应 = 4.82 (dst 右顶点 4.8 + ARROW_GAP_IN 0.02)，实际 {end_x}")
        self.assertAlmostEqual(end_y, 8.0, places=3)

    def test_decision_right_vertex(self):
        """src 在 dst 左侧（src.cx < dst.cx 且 |dx| > |dy|）→ src 出 Right，dst 入 Left 顶点。
        Decision dst: cx=4, cy=8, w=1.6, h=0.9 → 左顶点 = (3.2, 8.0)
        箭头从 src 右边向左指向 dst 左顶点 → 终点 = dst 左 - ARROW_GAP_IN = 3.18
        """
        src = _make_node("s", "process",  2.0,  8.0, 1.0, 0.4)
        dst = _make_node("d", "decision", 4.0,  8.0, 1.6, 0.9)
        pts, pin_x, pin_y, w, h = self._cp(
            src.x+src.w/2, src.y+src.h/2, src.w, src.h, src.kind,
            dst.x+dst.w/2, dst.y+dst.h/2, dst.w, dst.h, dst.kind,
        )
        end_x = pin_x - w/2 + pts[-1][0]
        end_y = pin_y - h/2 + pts[-1][1]
        self.assertAlmostEqual(end_x, 3.18, places=3,
            msg=f"end_x 应 = 3.18 (dst 左顶点 3.2 - ARROW_GAP_IN 0.02)，实际 {end_x}")
        self.assertAlmostEqual(end_y, 8.0, places=3)

    def test_process_endpoint_remains_edge_midpoint(self):
        """矩形 dst 仍走边中点（非菱形顶点）→ 兼容 v1.6.3 之前的矩形连线行为。
        Process src: cx=4, cy=8.7, h=0.4 → 底边中点 = (4, 8.5)
        Process dst: cx=4, cy=8, w=1.5, h=0.4 → 顶边中点 = (4, 8.2)
        箭头从 src 底边 (8.5) 向下指向 dst 顶边 → 终点 = dst 顶 + ARROW_GAP_IN = 8.22
        """
        src = _make_node("s", "process", 4.0, 8.7, 1.5, 0.4)
        dst = _make_node("d", "process", 4.0, 8.0, 1.5, 0.4)
        pts, pin_x, pin_y, w, h = self._cp(
            src.x+src.w/2, src.y+src.h/2, src.w, src.h, src.kind,
            dst.x+dst.w/2, dst.y+dst.h/2, dst.w, dst.h, dst.kind,
        )
        end_x = pin_x - w/2 + pts[-1][0]
        end_y = pin_y - h/2 + pts[-1][1]
        self.assertAlmostEqual(end_y, 8.22, places=3,
            msg=f"矩形顶边中点连线：end_y 应 = 8.22 (dst 顶 8.2 + ARROW_GAP_IN 0.02)，实际 {end_y}")


class TestVisioComInferVertex(unittest.TestCase):
    """v2.0 架构 cleanup：visio_com 模块级 _infer_vertex 已删除。
    顶点推断逻辑统一在 VisioComResolver._infer_vertex 内单一实现。

    本类保留作为 Visio COM 后端"端点推断"行为的端到端集成测试：
    直接走 get_connection_point(src, "auto", other=dst)，验证：
      - src 端 = src 形状上朝 dst 的边
      - dst 端 = dst 形状上朝 src 的边（=src cp.side 的对偶）
    与 test_connection_point.py 中的 TestVisioComResolver 单测互补。
    """

    def setUp(self):
        from connection_point import (
            get_connection_point, BACKEND_VISIO_COM,
        )
        self._resolve = get_connection_point
        self._backend = BACKEND_VISIO_COM

    def _mock(self, cx, cy):
        """构造一个支持 .CellsU('PinX'/'PinY').ResultIU 的 mock Shape。"""
        class C:
            def __init__(self, v): self.v = v
            @property
            def ResultIU(self): return self.v
        class S:
            def __init__(self, cx, cy):
                self.cx, self.cy = cx, cy
            def CellsU(self, name):
                if name == "PinX": return C(self.cx)
                if name == "PinY": return C(self.cy)
                if name == "Width": return C(1.5)
                if name == "Height": return C(0.5)
                return C(0)
            # VisioComResolver 还查 MasterID / Section / CellsSRC；
            # 给最小占位避免异常分支
            @property
            def MasterID(self):
                class M: pass
                m = M(); m.MasterID = 1; return m
            def Section(self, idx):
                sec = type("Sec", (), {})()
                sec.Count = 0
                return sec
            def CellsSRC(self, *a, **kw):
                c = C(0); return c
        return S(cx, cy)

    def _cp_pair(self, src, dst):
        """返回 (src_side, dst_side)。"""
        src_cp = self._resolve(src, "auto", backend=self._backend, other=dst)
        dst_cp = self._resolve(dst, "auto", backend=self._backend, other=src)
        return src_cp.side, dst_cp.side

    def test_src_below_dst(self):
        """dst 在 src 上方（dst.cy > src.cy，dy > 0）→ src 出 Top 朝 dst。"""
        src = self._mock(4.0, 8.0); dst = self._mock(4.0, 10.0)
        self.assertEqual(self._cp_pair(src, dst), ("Top", "Bottom"))

    def test_src_above_dst(self):
        """dst 在 src 下方（dst.cy < src.cy，dy < 0）→ src 出 Bottom 朝 dst。"""
        src = self._mock(4.0, 10.0); dst = self._mock(4.0, 8.0)
        self.assertEqual(self._cp_pair(src, dst), ("Bottom", "Top"))

    def test_src_left_of_dst(self):
        """src 在 dst 左侧（src.cx < dst.cx，dx > 0）→ src 出 Right 朝 dst。"""
        src = self._mock(3.0, 8.0); dst = self._mock(5.0, 8.0)
        self.assertEqual(self._cp_pair(src, dst), ("Right", "Left"))

    def test_src_right_of_dst(self):
        """src 在 dst 右侧（src.cx > dst.cx，dx < 0）→ src 出 Left 朝 dst。"""
        src = self._mock(5.0, 8.0); dst = self._mock(3.0, 8.0)
        self.assertEqual(self._cp_pair(src, dst), ("Left", "Right"))


class TestVisioComConnectShapesSignature(unittest.TestCase):
    """v1.6.4：connect_shapes 新签名接受 src_vertex / dst_vertex 参数。"""

    def test_signature_has_vertex_params(self):
        """connect_shapes 接受 src_vertex / dst_vertex 默认 None。"""
        import inspect
        from visio_com import VisioFlowchart
        sig = inspect.signature(VisioFlowchart.connect_shapes)
        self.assertIn("src_vertex", sig.parameters)
        self.assertIn("dst_vertex", sig.parameters)
        self.assertIsNone(sig.parameters["src_vertex"].default)
        self.assertIsNone(sig.parameters["dst_vertex"].default)


class TestLoginFlowVsdxGeneration(unittest.TestCase):
    """v1.6.4：登录验证流程图（5 节点 + 5 边 + 1 decision）能正常生成 vsdx。"""

    OUTPUT = os.path.join(HERE, "output", "login_verification_flow.vsdx")

    # 内嵌 IR（v1.6.5 起不再依赖外部 json 文件，跑测试就是单一入口）
    IR = {
        "meta": {"title": "登录验证流程", "with_arrows": False,
                 "direction": "vertical", "spacing": "compact"},
        "nodes": [
            {"text": "开始",         "kind": "terminal_start"},
            {"text": "输入账号密码", "kind": "io_input"},
            {"text": "验证成功？",   "kind": "decision"},
            {"text": "进入系统",     "kind": "process"},
            {"text": "结束",         "kind": "terminal_end"},
        ],
        "edges": [
            {"src": "开始",         "dst": "输入账号密码"},
            {"src": "输入账号密码", "dst": "验证成功？"},
            {"src": "验证成功？",   "dst": "进入系统",     "label": "是"},
            {"src": "进入系统",     "dst": "结束"},
            {"src": "验证成功？",   "dst": "输入账号密码", "label": "否",
             "style": "dashed", "is_loopback": True},
        ],
    }

    @classmethod
    def setUpClass(cls):
        from ir_adapter import to_vsdx
        # visio_com 输出后 Visio 进程可能短暂持有文件句柄，删除可能 PermissionError
        # 后续 to_vsdx.save() 会覆盖写入，所以删除失败可安全忽略
        try:
            if os.path.exists(cls.OUTPUT):
                os.remove(cls.OUTPUT)
        except PermissionError:
            pass
        # v3.1 起统一走 visio_com 路线（论文模板基底 + 中轴线对齐规范）
        to_vsdx(cls.IR, cls.OUTPUT).save()

    def test_vsdx_exists(self):
        self.assertTrue(os.path.exists(self.OUTPUT),
                        f"登录验证流程图 vsdx 未生成: {self.OUTPUT}")

    def test_vsdx_structure_intact(self):
        with zipfile.ZipFile(self.OUTPUT) as z:
            names = z.namelist()
            self.assertIn("visio/document.xml", names)
            self.assertIn("visio/pages/page1.xml", names)
            self.assertIn("visio/pages/pages.xml", names)

    def test_decision_endpoints_at_vertices(self):
        """v3.0 起所有连接器走端点直连（两点直线）。

        登录流程图：5 条连线全部垂直（同列 BeginX ≈ EndX）。
        """
        import zipfile, re
        with zipfile.ZipFile(self.OUTPUT) as z:
            page1 = z.read("visio/pages/page1.xml").decode("utf-8")

        shape_pat = re.compile(
            r'<Shape\b[^>]*?Master=["\']4["\'][^>]*>(.*?)</Shape>',
            re.DOTALL,
        )
        connectors = shape_pat.findall(page1)
        self.assertEqual(len(connectors), 5,
                         f"应有 5 条连线（Master='4'），实际 {len(connectors)}")

        # v3.0 端点直连：所有连线 BeginX ≈ EndX（5 节点同列布局）
        for i, body in enumerate(connectors, 1):
            bx_m = re.search(r"<Cell\s+N=['\"]BeginX['\"]\s+V=['\"]([\d.\-]+)['\"]", body)
            ex_m = re.search(r"<Cell\s+N=['\"]EndX['\"]\s+V=['\"]([\d.\-]+)['\"]", body)
            self.assertTrue(bx_m and ex_m,
                f"第 {i} 条连线缺 BeginX/EndX")
            bx = float(bx_m.group(1))
            ex = float(ex_m.group(1))
            self.assertAlmostEqual(bx, ex, places=2,
                msg=f"第 {i} 条连线端点直连：BeginX={bx} ≠ EndX={ex}")


class TestVisioComNodeCenterlineAlignment(unittest.TestCase):
    """visio_com 垂直布局下所有节点 cx 必须等于 page_w/2（中轴线对齐）。

    复用 TestLoginFlowVsdxGeneration 生成的 output/login_verification_flow.vsdx
    （同一 5 节点登录流程 IR），不再单独 setUp。
    """

    OUTPUT = os.path.join(HERE, "output", "login_verification_flow.vsdx")

    def test_all_nodes_share_center_axis(self):
        """登录流程图 5 节点（terminal / io / decision / process / terminal）
        的 cx 应该全部相等（同一中轴）。

        用 Master 属性过滤 connector（Master='4' 即 Dynamic connector），
        不依赖 NameU，避免 COM 输出漏 NameU 时混入。
        """
        import os, zipfile, xml.etree.ElementTree as ET

        if not os.path.exists(self.OUTPUT):
            self.skipTest(f"vsdx 未生成：先跑 TestLoginFlowVsdxGeneration")
            return

        self.assertTrue(os.path.exists(self.OUTPUT),
                        f"vsdx 未生成: {self.OUTPUT}")

        # 解析 page1.xml，提取每个非 connector Shape 的 PinX（绝对中心 X）
        ns = "{http://schemas.microsoft.com/office/visio/2012/main}"
        with zipfile.ZipFile(self.OUTPUT) as z:
            page1 = z.read("visio/pages/page1.xml").decode("utf-8")
        root = ET.fromstring(page1)
        all_cx = []
        for s in root.findall(f".//{ns}Shape"):
            name = s.get("NameU", "")
            master = s.get("Master", "")
            # 跳过 connector（按 Master 兜底，COM 可能漏 NameU）
            if name == "Dynamic connector" or master == "4":
                continue
            pinx = s.find(f'{ns}Cell[@N="PinX"]')
            w = s.find(f'{ns}Cell[@N="Width"]')
            if pinx is not None and w is not None:
                wv = float(w.get("V"))
                # 排除：标题（w ≥ 5）、空名小碎片（w < 0.3）
                if wv < 0.3 or wv >= 5:
                    continue
                all_cx.append((name, float(pinx.get("V"))))

        # 至少 5 个主流程节点（不计标题/标签/connector）
        self.assertGreaterEqual(len(all_cx), 5,
            f"应有 ≥5 个主流程节点，实际 {len(all_cx)} 个: {all_cx}")

        # 所有节点 cx 应全部一致
        base_name, base_cx = all_cx[0]
        for i, (name, cx) in enumerate(all_cx[1:], 1):
            self.assertAlmostEqual(cx, base_cx, places=3,
                msg=f"第 {i+1} 个节点 {name} cx={cx:.4f} ≠ 基准 {base_name} cx={base_cx:.4f}，"
                    f"所有节点应共享同一中轴线")


class TestVisioComLoopbackDashed(unittest.TestCase):
    """loopback 连线 LinePattern=2（虚线）以区分循环链路。"""

    OUTPUT = os.path.join(HERE, "output", "login_verification_flow.vsdx")

    def test_loopback_has_dashed_line_pattern(self):
        """5 条连线中恰好 1 条 LinePattern=2（dashed），即 loopback 边。"""
        import zipfile, re
        with zipfile.ZipFile(self.OUTPUT) as z:
            page1 = z.read("visio/pages/page1.xml").decode("utf-8")

        shape_pat = re.compile(
            r'<Shape\b[^>]*?Master=["\']4["\'][^>]*>(.*?)</Shape>',
            re.DOTALL,
        )
        connectors = shape_pat.findall(page1)
        self.assertEqual(len(connectors), 5)

        dashed_count = 0
        for body in connectors:
            # LinePattern cell: V="2" 表示 dashed
            lp_m = re.search(
                r"<Cell\s+N=['\"]LinePattern['\"]\s+V=['\"]([\d.\-]+)['\"]",
                body,
            )
            if lp_m and lp_m.group(1) == "2":
                dashed_count += 1

        self.assertEqual(dashed_count, 1,
            f"应恰好 1 条虚线（loopback），实际 {dashed_count} 条")


class TestVisioComUnifiedSizes(unittest.TestCase):
    """同图主流程节点统一长宽 1.5 × 0.5 in（decision 例外 2.0 × 0.8）。"""

    OUTPUT = os.path.join(HERE, "output", "login_verification_flow.vsdx")

    def test_main_nodes_share_size(self):
        """登录流程图 5 主节点（terminal/io/decision/process/terminal）
        的 Width/Height 应当统一（decision 例外：2.0 × 0.8）。

        用 NameU 区分节点类型（Master ID 在 BASFLO_M.vssx 增减时会漂移）：
          - Decision → 2.0 × 0.8
          - 其他主节点（Start/End / Data / Process） → 1.5 × 0.5
        """
        import zipfile, re
        if not os.path.exists(self.OUTPUT):
            self.skipTest("vsdx 未生成")

        with zipfile.ZipFile(self.OUTPUT) as z:
            page1 = z.read("visio/pages/page1.xml").decode("utf-8")

        main_sizes = []
        decision_sizes = []
        shape_pat = re.compile(r'<Shape\b[^>]*>(.*?)</Shape>', re.DOTALL)
        for m in shape_pat.finditer(page1):
            body = m.group(1)
            # 跳过 connector（按 NameU 兜底）
            name_m = re.search(r"\bNameU=['\"]([^'\"]*)['\"]", body[:300])
            if name_m and name_m.group(1) == "Dynamic connector":
                continue
            w_m = re.search(r"<Cell\s+N=['\"]Width['\"]\s+V=['\"]([\d.\-]+)['\"]", body)
            h_m = re.search(r"<Cell\s+N=['\"]Height['\"]\s+V=['\"]([\d.\-]+)['\"]", body)
            if not (w_m and h_m):
                continue
            w = float(w_m.group(1))
            h = float(h_m.group(1))
            kind_name = name_m.group(1) if name_m else ""
            if kind_name == "Decision":
                decision_sizes.append((w, h))
            elif kind_name in ("Start/End", "Data", "Process"):
                main_sizes.append((w, h))
            else:
                # 无 NameU 兜底：若像主流程尺寸则归为 main
                if 1.3 < w < 1.7 and 0.4 < h < 0.6:
                    main_sizes.append((w, h))
                elif 1.8 < w < 2.2 and 0.7 < h < 0.9:
                    decision_sizes.append((w, h))

        # 至少 4 个主流程节点
        self.assertGreaterEqual(len(main_sizes), 4,
            f"应 ≥4 个主流程节点，实际 {len(main_sizes)} 个")

        # 所有主流程节点应统一（1.5 × 0.5）
        for i, (w, h) in enumerate(main_sizes, 1):
            self.assertAlmostEqual(w, 1.5, places=2,
                msg=f"主流程节点 #{i} 宽度 {w:.3f} ≠ 1.5")
            self.assertAlmostEqual(h, 0.5, places=2,
                msg=f"主流程节点 #{i} 高度 {h:.3f} ≠ 0.5")

        # Decision 应是 2.0 × 0.8
        self.assertEqual(len(decision_sizes), 1, "应恰好 1 个 Decision 节点")
        dw, dh = decision_sizes[0]
        self.assertAlmostEqual(dw, 2.0, places=2)
        self.assertAlmostEqual(dh, 0.8, places=2)


# ── 入口 ──────────────────────────────────────

if __name__ == "__main__":
    unittest.main(verbosity=2)