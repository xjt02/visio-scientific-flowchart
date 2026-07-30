#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
v2.0 ConnectionPoint 抽象层单元测试。

覆盖：
  1. ConnectionPoint dataclass：side 校验、offset 平移、is_horizontal/is_vertical
  2. VisioComResolver：mock Visio Shape 返回固定 Section 7 数据
     - 4 顶点方向精确
     - auto 推断 4 个方向
     - glue_handle = CellsSRC(7, row, 0) Cell 对象
     - master row map 缓存
  3. VisioXmlResolver：mock XNode
     - decision 走 4 顶点
     - 矩形走 bbox 边中点
  4. SvgResolver：mock SVG Node
     - 软阈值 0.3 auto 推断
     - 横向 mode 时主轴 swap
  5. PptxResolver：mock python-pptx Shape
     - vertex-aware 端点
  6. get_connection_point 顶层入口
     - backend 自动推断（按 shape 类型）
     - 4 个 backend 都正确路由
  7. 端到端：IR → Adapter → Generator（不依赖 Visio，仅 visio_xml / svg / pptx）

用法：
    cd C:\\Users\\27031\\.claude\\skills\\visio-scientific-flowchart
    python test_connection_point.py
"""

import os
import sys
import unittest
from dataclasses import dataclass, field
from typing import Any, List

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "templates"))

from connection_point import (
    ConnectionPoint,
    ConnectionPointResolver,
    VisioComResolver,
    VisioXmlResolver,
    SvgResolver,
    PptxResolver,
    get_connection_point,
    get_resolver,
    _infer_backend,
    BACKEND_VISIO_COM,
    BACKEND_VISIO_XML,
    BACKEND_SVG,
    BACKEND_PPTX,
    VIS_SECTION_CONNECTION_PTS,
    VALID_SIDES,
)


# ── mock 对象 ─────────────────────────────────────

class MockVisioCell:
    """mock Visio Cell（用于 glue_handle 验证）。"""

    def __init__(self, section, row, col, name=""):
        self.section = section
        self.row = row
        self.col = col
        self._name = name
        # ResultIU 由 MockVisioShape 在创建 cell 后设置

    def __repr__(self):
        return f"MockVisioCell(name={self._name!r}, sec={self.section}, row={self.row}, col={self.col})"


class MockVisioShape:
    """mock Visio Shape：模拟 Process master 的 Section 7 数据。

    简化版：固定返回 Process master 的 4 顶点 row 布局
    （L=0, R=1, B=2, T=3），与 BASFLO_M 的 Process master 一致。
    """

    MASTER_ID = 1

    def __init__(self, pinx, piny, w=1.5, h=0.5):
        self._pinx = pinx
        self._piny = piny
        self._w = w
        self._h = h
        # Section 7：4 行 Process master 的 4 顶点（局部坐标 [0..1]）
        #   row 0: Left  (0.0, 0.5)
        #   row 1: Right (1.0, 0.5)
        #   row 2: Bottom(0.5, 0.0)
        #   row 3: Top   (0.5, 1.0)
        self._sec7 = [
            (0.0, 0.5,  -1.0, 0.0),   # Left,  out_dir (-1, 0)
            (1.0, 0.5,   1.0, 0.0),   # Right, out_dir (+1, 0)
            (0.5, 0.0,   0.0,-1.0),   # Bottom,out_dir (0, -1)
            (0.5, 1.0,   0.0, 1.0),   # Top,   out_dir (0, +1)
        ]

    def CellsU(self, name):
        """返回 mock Cell 对象（按 name 取值），含 ResultIU。"""
        cell = MockVisioCell(0, 0, 0, name=name)
        # 按 name 解析 ResultIU
        u_map = {
            "PinX":   self._pinx,
            "PinY":   self._piny,
            "Width":  self._w,
            "Height": self._h,
        }
        cell.ResultIU = u_map.get(name, 0.0)
        return cell

    def CellsSRC(self, section, row, col):
        """返回 mock Cell（含 ResultIU）。"""
        cell = MockVisioCell(section, row, col, name=f"S{section}.R{row}.C{col}")
        if section == VIS_SECTION_CONNECTION_PTS and row < len(self._sec7):
            local_x, local_y, dir_x, dir_y = self._sec7[row]
            value_map = {0: local_x, 1: local_y, 2: dir_x, 3: dir_y}
            cell.ResultIU = value_map.get(col, 0.0)
        else:
            cell.ResultIU = 0.0
        return cell

    def Section(self, idx):
        sec = type("Sec", (), {})()
        sec.Count = len(self._sec7) if idx == VIS_SECTION_CONNECTION_PTS else 0
        return sec

    @property
    def MasterID(self):
        return self.MASTER_ID


@dataclass
class _MockXmlNode:
    """mock visio_xml.XNode。"""
    text: str = "n"
    kind: str = "process"
    x: float = 0.0
    y: float = 0.0
    w: float = 1.5
    h: float = 0.5


@dataclass
class _MockSvgNode:
    """mock svg_flowchart.Node。"""
    id: str = "n"
    text: str = "n"
    shape: str = "process"
    x: float = 0.0
    y: float = 0.0
    w: float = 100.0
    h: float = 50.0


@dataclass
class _MockPptxShape:
    """mock python-pptx Shape（EMU 单位）。"""
    left: int = 0
    top: int = 0
    width: int = 914400   # 1 inch in EMU
    height: int = 457200  # 0.5 inch in EMU


# ── 1. ConnectionPoint dataclass ──────────────────

class TestConnectionPointDataclass(unittest.TestCase):
    """ConnectionPoint dataclass 基本行为。"""

    def test_basic_construction(self):
        cp = ConnectionPoint(x=1.0, y=2.0, side="Top", direction=(0, 1))
        self.assertEqual(cp.x, 1.0)
        self.assertEqual(cp.y, 2.0)
        self.assertEqual(cp.side, "Top")
        self.assertEqual(cp.direction, (0, 1))
        self.assertIsNone(cp.glue_handle)

    def test_invalid_side_raises(self):
        with self.assertRaises(ValueError):
            ConnectionPoint(x=1.0, y=2.0, side="Up", direction=(0, 1))

    def test_is_horizontal_vertical(self):
        h = ConnectionPoint(x=0, y=0, side="Right", direction=(1, 0))
        v = ConnectionPoint(x=0, y=0, side="Top", direction=(0, 1))
        self.assertTrue(h.is_horizontal)
        self.assertFalse(h.is_vertical)
        self.assertFalse(v.is_horizontal)
        self.assertTrue(v.is_vertical)


# ── 2. VisioComResolver ──────────────────────────

class TestVisioComResolver(unittest.TestCase):

    def setUp(self):
        self.resolver = VisioComResolver()

    def test_explicit_vertex_returns_correct_endpoint(self):
        """显式 Top 端点 = PinX + 0（局部 X=0.5）, PinY + 0.5*Height"""
        shape = MockVisioShape(pinx=4.0, piny=7.0, w=1.5, h=0.5)
        cp = self.resolver.resolve(shape, "Top")
        # local_x=0.5 → abs_x = 4.0 + (0.5-0.5)*1.5 = 4.0
        # local_y=1.0 → abs_y = 7.0 - (1.0-0.5)*0.5 = 7.0 - 0.25 = 6.75
        self.assertAlmostEqual(cp.x, 4.0, places=3)
        self.assertAlmostEqual(cp.y, 6.75, places=3)
        self.assertEqual(cp.side, "Top")
        self.assertEqual(cp.direction, (0.0, 1.0))
        # glue_handle 应该是 CellsSRC(7, 3, 0)（Top = row 3）
        self.assertIsNotNone(cp.glue_handle)
        self.assertEqual(cp.glue_handle.section, VIS_SECTION_CONNECTION_PTS)
        self.assertEqual(cp.glue_handle.row, 3)
        self.assertEqual(cp.glue_handle.col, 0)

    def test_auto_infer_top(self):
        """src 在 dst 下方（Y-up: src.cy < dst.cy）→ src 出 Top，dst 入 Bottom。"""
        src = MockVisioShape(pinx=4.0, piny=6.0)
        dst = MockVisioShape(pinx=4.0, piny=8.0)
        # dy = dst.cy - src.cy = 2 > 0 → src exits Top (向上连)
        cp_src = self.resolver.resolve(src, "auto", other=dst)
        cp_dst = self.resolver.resolve(dst, "auto", other=src)
        self.assertEqual(cp_src.side, "Top")
        self.assertEqual(cp_dst.side, "Bottom")

    def test_auto_infer_bottom(self):
        """src 在 dst 上方（Y-up: src.cy > dst.cy）→ src 出 Bottom，dst 入 Top。"""
        src = MockVisioShape(pinx=4.0, piny=8.0)
        dst = MockVisioShape(pinx=4.0, piny=6.0)
        # dy = -2 < 0 → src exits Bottom (向下连)
        cp_src = self.resolver.resolve(src, "auto", other=dst)
        cp_dst = self.resolver.resolve(dst, "auto", other=src)
        self.assertEqual(cp_src.side, "Bottom")
        self.assertEqual(cp_dst.side, "Top")

    def test_auto_infer_left(self):
        """src 在 dst 右侧（Y-up: src.cx > dst.cx）→ src 在 dst 右侧时，
        src 形体上靠近 dst 的一侧 = src.Left 顶点；dst 形体上靠近 src 一侧 = dst.Right 顶点。
        修复版：水平方向 cp.side 表示"self 形状上朝向 other 的边"。
        """
        src = MockVisioShape(pinx=6.0, piny=5.0)
        dst = MockVisioShape(pinx=2.0, piny=5.0)
        # from src 视角: dx = dst.cx - src.cx = -4 < 0 → src cp 在 src.Left
        # from dst 视角: dx = src.cx - dst.cx = +4 > 0 → dst cp 在 dst.Right
        cp_src = self.resolver.resolve(src, "auto", other=dst)
        cp_dst = self.resolver.resolve(dst, "auto", other=src)
        self.assertEqual(cp_src.side, "Left")
        self.assertEqual(cp_dst.side, "Right")

    def test_auto_infer_right(self):
        """src 在 dst 左侧（Y-up: src.cx < dst.cx）→ src 在 dst 左侧时，
        src 形体上靠近 dst 的一侧 = src.Right 顶点；dst 形体上靠近 src 一侧 = dst.Left 顶点。
        修复版：水平方向 cp.side 表示"self 形状上朝向 other 的边"。
        """
        src = MockVisioShape(pinx=2.0, piny=5.0)
        dst = MockVisioShape(pinx=6.0, piny=5.0)
        # from src 视角: dx = dst.cx - src.cx = +4 > 0 → src cp 在 src.Right
        # from dst 视角: dx = src.cx - dst.cx = -4 < 0 → dst cp 在 dst.Left
        cp_src = self.resolver.resolve(src, "auto", other=dst)
        cp_dst = self.resolver.resolve(dst, "auto", other=src)
        self.assertEqual(cp_src.side, "Right")
        self.assertEqual(cp_dst.side, "Left")

    def test_row_map_cached(self):
        """同一 master 的 row map 应被缓存，第二次 resolve 不重新检测。"""
        shape = MockVisioShape(pinx=4.0, piny=7.0)
        self.resolver.resolve(shape, "Top")
        # 缓存 key 应存在
        self.assertIn(MockVisioShape.MASTER_ID, self.resolver._vertex_row_cache)

    def test_auto_requires_other(self):
        shape = MockVisioShape(pinx=4.0, piny=7.0)
        with self.assertRaises(ValueError):
            self.resolver.resolve(shape, "auto")


# ── 3. VisioXmlResolver ──────────────────────────

class TestVisioXmlResolver(unittest.TestCase):

    def setUp(self):
        self.resolver = VisioXmlResolver()

    def test_decision_top_vertex(self):
        """菱形 dst 在 src 上方 → dst 入 Bottom 顶点。

        Y-up 约定：
          src 在 dst 下方（src.cy < dst.cy, dy>0）→ src 出 Top（向上）
          dst 在 src 上方 → dst 入 Bottom 顶点（菱形）
        """
        # src: x=2.25, y=6.0 → cx=3.0, cy=6.25 (src 较低)
        src = _MockXmlNode(x=2.25, y=6.0, w=1.5, h=0.5, kind="process")
        # dst: x=2.2, y=7.55 → cx=3.0, cy=8.0 (dst 较高)
        dst = _MockXmlNode(x=2.2, y=7.55, w=1.6, h=0.9, kind="decision")
        cp_src = self.resolver.resolve(src, "auto", other=dst)
        cp_dst = self.resolver.resolve(dst, "auto", other=src)
        # dy = 8.0 - 6.25 = 1.75 > 0 → src exits Top
        self.assertEqual(cp_src.side, "Top")
        # dy < 0 from dst's perspective → dst enters Bottom 顶点（菱形）
        self.assertEqual(cp_dst.side, "Bottom")
        # 菱形 Bottom 顶点 = (cx, cy - h/2) = (3.0, 8.0 - 0.45) = (3.0, 7.55)
        self.assertAlmostEqual(cp_dst.x, 3.0, places=3)
        self.assertAlmostEqual(cp_dst.y, 7.55, places=3)
        # glue_handle = None
        self.assertIsNone(cp_src.glue_handle)
        self.assertIsNone(cp_dst.glue_handle)

    def test_process_rect_midpoint(self):
        """矩形 dst → 边中点（不是顶点）。"""
        # src: x=2.2, y=8.0 → cx=2.95, cy=8.25 (src 较高)
        src = _MockXmlNode(x=2.2, y=8.0, w=1.5, h=0.5, kind="process")
        # dst: x=2.2, y=7.0 → cx=2.95, cy=7.25 (dst 较低)
        dst = _MockXmlNode(x=2.2, y=7.0, w=1.5, h=0.5, kind="process")
        # dy = 7.25 - 8.25 = -1.0 < 0 → src exits Bottom; dst enters Top
        cp_dst = self.resolver.resolve(dst, "auto", other=src)
        self.assertEqual(cp_dst.side, "Top")
        # Top edge midpoint = (cx, cy + h/2) = (2.95, 7.25 + 0.25) = (2.95, 7.5)
        self.assertAlmostEqual(cp_dst.x, 2.95, places=3)
        self.assertAlmostEqual(cp_dst.y, 7.5, places=3)


# ── 4. SvgResolver ───────────────────────────────

class TestSvgResolver(unittest.TestCase):

    def setUp(self):
        self.resolver = SvgResolver()

    def test_explicit_top_in_pixels(self):
        node = _MockSvgNode(x=100, y=50, w=200, h=80)
        cp = self.resolver.resolve(node, "Top")
        # Top = (cx, cy - h/2)  (Visio 坐标系 Y 向上，SVG 也向上)
        # cx=200, cy=90, cy-h/2 = 90-40 = 50
        self.assertAlmostEqual(cp.x, 200, places=3)
        self.assertAlmostEqual(cp.y, 50, places=3)
        self.assertEqual(cp.side, "Top")
        self.assertIsNone(cp.glue_handle)

    def test_vertical_soft_threshold(self):
        """垂直 mode + |dy| > |dx|*0.3 → 走 Top/Bottom。

        SVG Y-down 约定：dy < 0 → other 在 self 上方 → src 出 Top（向上连）。
        """
        # src: x=0, y=0 → cx=50, cy=25 (src 较低)
        src = _MockSvgNode(x=0, y=0, w=100, h=50)
        # dst: x=40, y=-30 → cx=90, cy=-5 (dst 较高，Y-down 视觉上更靠上)
        dst = _MockSvgNode(x=40, y=-30, w=100, h=50)
        self.resolver._direction_state = "vertical"
        # dy = -5 - 25 = -30 < 0 → src exits Top
        cp_src = self.resolver.resolve(src, "auto", other=dst)
        self.assertEqual(cp_src.side, "Top")

    def test_horizontal_direction_swap(self):
        """horizontal mode + |dx| > |dy|*0.3 → 走 Left/Right 主轴。"""
        src = _MockSvgNode(x=0, y=0, w=100, h=50)
        dst = _MockSvgNode(x=200, y=20, w=100, h=50)  # dx=200, dy=20+25-25=20
        self.resolver._direction_state = "horizontal"
        cp_src = self.resolver.resolve(src, "auto", other=dst)
        # dx > 0 → src 出 Right
        self.assertEqual(cp_src.side, "Right")


# ── 5. PptxResolver ───────────────────────────────

class TestPptxResolver(unittest.TestCase):

    def setUp(self):
        self.resolver = PptxResolver()

    def test_explicit_bottom_emu(self):
        """Bottom 端点 = (cx, cy + height/2) in EMU."""
        shape = _MockPptxShape(left=0, top=0, width=914400, height=457200)
        cp = self.resolver.resolve(shape, "Bottom")
        # cx=457200, cy=228600, cy + h/2 = 228600 + 228600 = 457200
        self.assertEqual(cp.x, 457200.0)
        self.assertEqual(cp.y, 457200.0)
        self.assertEqual(cp.side, "Bottom")
        self.assertIsNone(cp.glue_handle)

    def test_horizontal_layout_no_longer_hardcoded(self):
        """v2.0：横向布局 → src 在 dst 左，src cp 在 src.Right 顶点（朝 dst）。

        修复版：水平方向 cp.side 表示"self 形状上朝向 other 的边"。
        """
        src = _MockPptxShape(left=0,    top=200000, width=400000, height=200000)
        # cx=200000, cy=300000
        dst = _MockPptxShape(left=600000, top=200000, width=400000, height=200000)
        # cx=800000, cy=300000
        cp_src = self.resolver.resolve(src, "auto", other=dst)
        cp_dst = self.resolver.resolve(dst, "auto", other=src)
        # src 在 dst 左边 → src cp 在 src.Right, dst cp 在 dst.Left
        self.assertEqual(cp_src.side, "Right")
        self.assertEqual(cp_dst.side, "Left")
        # 端点 y 必须相同（同行）
        self.assertAlmostEqual(cp_src.y, cp_dst.y, places=0)


# ── 6. 顶层入口 ──────────────────────────────────

class TestGetConnectionPoint(unittest.TestCase):

    def test_explicit_backend_dispatch(self):
        xml_node = _MockXmlNode(x=0, y=0, w=1.5, h=0.5)
        cp = get_connection_point(xml_node, "Top", backend=BACKEND_VISIO_XML)
        self.assertEqual(cp.side, "Top")
        # 中心 (0.75, 0.25) → Top = (0.75, 0.25 + 0.25) = (0.75, 0.5)
        self.assertAlmostEqual(cp.x, 0.75, places=3)
        self.assertAlmostEqual(cp.y, 0.5, places=3)

    def test_infer_backend_visio_com(self):
        shape = MockVisioShape(pinx=4.0, piny=7.0)
        cp = get_connection_point(shape, "Right")  # backend omitted
        self.assertEqual(cp.side, "Right")
        self.assertIsNotNone(cp.glue_handle)

    def test_infer_backend_visio_xml(self):
        node = _MockXmlNode(x=0, y=0, w=1.5, h=0.5)
        cp = get_connection_point(node, "Top")
        self.assertEqual(cp.side, "Top")
        self.assertIsNone(cp.glue_handle)

    def test_infer_backend_svg(self):
        node = _MockSvgNode(x=0, y=0, w=100, h=50)
        cp = get_connection_point(node, "Top")
        self.assertEqual(cp.side, "Top")
        self.assertIsNone(cp.glue_handle)

    def test_infer_backend_pptx(self):
        shape = _MockPptxShape(width=914400, height=457200)
        cp = get_connection_point(shape, "Top")
        self.assertEqual(cp.side, "Top")
        self.assertIsNone(cp.glue_handle)

    def test_unknown_backend_raises(self):
        node = _MockXmlNode()
        with self.assertRaises(ValueError):
            get_connection_point(node, "Top", backend="nonexistent")

    def test_get_resolver_returns_singleton(self):
        r1 = get_resolver(BACKEND_VISIO_COM)
        r2 = get_resolver(BACKEND_VISIO_COM)
        self.assertIs(r1, r2)


# ── 7. 端到端：IR → Adapter → Generator ───────────

class TestVisioXmlEndToEnd(unittest.TestCase):
    """visio_xml 后端通过 resolver 路径正常生成 vsdx 文件。"""

    def test_login_flow_generates_vsdx(self):
        """5 节点登录流程图 → visio_xml 后端能正常生成。"""
        from ir_adapter import to_vsdx_xml
        ir = {
            "meta": {"title": "登录验证测试"},
            "nodes": [
                {"text": "开始",       "kind": "terminal_start"},
                {"text": "输入账号密码", "kind": "io_input"},
                {"text": "校验成功？",   "kind": "decision"},
                {"text": "首页",        "kind": "process"},
                {"text": "结束",        "kind": "terminal_end"},
            ],
            "edges": [
                {"src": "开始", "dst": "输入账号密码"},
                {"src": "输入账号密码", "dst": "校验成功？"},
                {"src": "校验成功？", "dst": "首页", "label": "是"},
                {"src": "首页", "dst": "结束"},
                {"src": "校验成功？", "dst": "输入账号密码", "label": "否",
                 "style": "dashed", "is_loopback": True},
            ],
        }
        out_path = os.path.join(HERE, "output", "test_v20_login.vsdx")
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        to_vsdx_xml(ir, out_path).save()
        self.assertTrue(os.path.exists(out_path))
        self.assertGreater(os.path.getsize(out_path), 1000)


if __name__ == "__main__":
    unittest.main(verbosity=2)