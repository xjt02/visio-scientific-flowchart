#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
统一连接点抽象层（v2.0）。

动机
----
v1 时代 4 个 Generator 各自实现"连接点定位"，互不一致：

    | 后端          | 方式                                          | 问题                          |
    |---------------|-----------------------------------------------|-------------------------------|
    | visio_com     | src.Connections("Top").CellsU("X")           | H1 已证伪：Visio 不支持字符串 |
    | visio_xml     | _node_endpoint 按 kind + 相对方向重算几何      | 与 visio_com 永远可能不一致     |
    | svg           | _port 用 bbox 边中点（忽略 kind）              | 菱形被当矩形处理               |
    | pptx          | 硬编码 src 底中 → dst 顶中                      | 仅支持垂直布局                 |

本模块提供**统一接口** ``get_connection_point(shape, vertex)``，
让所有后端的 Glue / Connection Point 定位都基于此接口。
后续无论 Visio Master Section 索引变化、Section 7 row 顺序变化、
连接点布局变化，只需修改对应 Resolver，全项目其它代码不动。

API 契约
--------
::

    cp = get_connection_point(shape, "Top")            # 显式指定方向
    cp = get_connection_point(shape, "auto", other=dst) # 按相对位置推断
    cp = get_connection_point(shape, "auto", backend="visio_com")

    cp.x, cp.y          # 绝对坐标（英寸）
    cp.side             # "Top" / "Bottom" / "Left" / "Right"
    cp.direction        # (dx, dy) 箭头出度方向
    cp.glue_handle      # Visio Cell 对象（仅 visio_com 有；其它 = None）
    cp.is_horizontal    # 是否水平边
    cp.is_vertical      # 是否垂直边
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Optional, Tuple


# ── 常量 ──────────────────────────────────────────

VALID_SIDES = ("Top", "Bottom", "Left", "Right")

# Visio Section 索引（v2 SDK 实测值，旧文档写的 10 是错的）
VIS_SECTION_CONNECTION_PTS = 7

# 后端名常量（避免字符串散落）
BACKEND_VISIO_COM = "visio_com"
BACKEND_VISIO_XML = "visio_xml"
BACKEND_SVG       = "svg"
BACKEND_PPTX      = "pptx"


# ── 统一数据类 ─────────────────────────────────────

@dataclass(frozen=True)
class ConnectionPoint:
    """统一连接点（v2.0 抽象）。

    字段：
      x, y        — 绝对坐标（英寸，visio_xml/SVG/PowerPoint 共用单位）
      side        — "Top" / "Bottom" / "Left" / "Right"
      direction   — 出度方向单位向量（用于箭头方向 / label 侧置）
      glue_handle — Visio Cell 对象（仅 visio_com；其它后端 = None）

    所有后端的 Glue / Connection Point 定位都基于本数据类。
    """
    x: float
    y: float
    side: str
    direction: Tuple[float, float]
    glue_handle: Any = None

    def __post_init__(self):
        # 校验 side 合法（glue_handle 可任意，故不校验）
        if self.side not in VALID_SIDES:
            raise ValueError(
                f"side 必须是 {VALID_SIDES} 之一，实际 {self.side!r}"
            )

    @property
    def is_horizontal(self) -> bool:
        """是否水平方向的连接点（Left / Right）。"""
        return self.side in ("Left", "Right")

    @property
    def is_vertical(self) -> bool:
        """是否垂直方向的连接点（Top / Bottom）。"""
        return self.side in ("Top", "Bottom")


# ── Resolver 抽象基类 ─────────────────────────────

class ConnectionPointResolver(ABC):
    """连接点解析器抽象基类。

    每个后端实现自己的 Resolver。
    公共入口 ``get_connection_point`` 按 backend 名自动路由。
    """

    backend_name: str = ""  # 子类填充

    @abstractmethod
    def resolve(self, shape, vertex: str = "auto", *,
                other: Any = None) -> ConnectionPoint:
        """返回 shape 上 vertex 方向的连接点。

        Args:
            shape: 后端特定的形状对象（Visio Shape / XNode / svg Node / pptx Shape）
            vertex: "Top" / "Bottom" / "Left" / "Right" / "auto"
            other: 仅 vertex=="auto" 时需要；推断用的"另一节点"

        Returns:
            ConnectionPoint（必有 x/y/side/direction；glue_handle 可能为 None）
        """
        ...

    # ── 子类可选覆盖的辅助方法 ───────────────

    def _infer_vertex(self, self_cx, self_cy, other_cx, other_cy) -> str:
        """按两节点中心相对位置推断 self 的出度侧（Y 轴向上约定）。

        约定（v2.0 修复版，与 Patch B 历史约定不同）：
          |dy| >= |dx| → 垂直方向（dy>0 → other 在 self 上方 → self 出 Top，朝 other 方向）
          否则水平方向（dx>0 → other 在 self 右侧 → self 出 Right，朝 other 方向）

        修复要点：v1.6.4 Patch B 的"dx>0 → Left"是反向的（让 self 离开 other）；
        v2.0 改为"dx>0 → Right"使 self 朝 other 方向出射，对应 _endpoint 的几何直觉。

        注：本方法假设 Y 轴向上（Visio 系）。
        SVG/Pptx（Y 向下）需在子类覆盖 _infer_vertex 方法。
        """
        dx = other_cx - self_cx
        dy = other_cy - self_cy
        if abs(dy) >= abs(dx):
            return "Top" if dy > 0 else "Bottom"
        return "Right" if dx > 0 else "Left"

    def _offset(self, side: str, cx: float, cy: float,
                w: float, h: float) -> Tuple[float, float]:
        """矩形 bbox 上 side 方向的端点坐标。"""
        if side == "Top":
            return (cx, cy + h / 2)
        if side == "Bottom":
            return (cx, cy - h / 2)
        if side == "Right":
            return (cx + w / 2, cy)
        # Left
        return (cx - w / 2, cy)

    def _direction(self, side: str) -> Tuple[float, float]:
        """side 对应的出度方向单位向量。"""
        return {
            "Top":    (0.0,  1.0),
            "Bottom": (0.0, -1.0),
            "Right":  (1.0,  0.0),
            "Left":   (-1.0, 0.0),
        }[side]


# ── Visio COM Resolver ─────────────────────────────

class VisioComResolver(ConnectionPointResolver):
    """Visio COM 后端 Resolver。

    实现细节（来自 H1/H3 实验结论）：
      - visSectionConnectionPts = 7（不是 10）
      - 不能用 Shape.Connections(name) 字符串访问（H1 证伪）
      - 正确路径：CellsSRC(7, row, 0) 拿到 Cell，GlueTo 它
      - 不同 master 的 Section 7 row 顺序不同（Process/Subprocess/Data = 0/1/2/3，
        Decision/Document = 0/1/3/2，Start/End = 2/3/0/1，Database/External Data = 0/3/2/1）
      - 按 min/max X/Y 自动检测 + 缓存（H3 结论：通用方法 100% 正确）

    glue_handle = CellsSRC(7, row, 0) 的 Cell 对象，
    下游用 ``connector.CellsU("BeginX").GlueTo(cp.glue_handle)`` 即可。
    """

    backend_name = BACKEND_VISIO_COM

    def __init__(self):
        # cache key = (shape.MasterID, shape.DocumentIndex)；value = {"Top": row, ...}
        # 用 dict 缓存避免每次重新检测 Section 7
        self._vertex_row_cache: dict = {}

    def resolve(self, shape, vertex: str = "auto", *,
                other: Any = None) -> ConnectionPoint:
        # 1) 取节点中心
        cx = float(shape.CellsU("PinX").ResultIU)
        cy = float(shape.CellsU("PinY").ResultIU)

        # 2) auto 推断
        if vertex == "auto":
            if other is None:
                raise ValueError("vertex='auto' 必须传 other")
            other_cx = float(other.CellsU("PinX").ResultIU)
            other_cy = float(other.CellsU("PinY").ResultIU)
            vertex = self._infer_vertex(cx, cy, other_cx, other_cy)

        # 3) 取 master_id + Section 7 row map
        try:
            master_id = int(shape.MasterID)
        except Exception:
            master_id = id(shape)  # fallback

        row_map = self._vertex_row_cache.get(master_id)
        if row_map is None:
            row_map = self._detect_vertex_rows(shape)
            self._vertex_row_cache[master_id] = row_map

        row = row_map[vertex]

        # 4) 读 Section 7 的局部坐标 + 方向向量
        sec = VIS_SECTION_CONNECTION_PTS
        local_x = float(shape.CellsSRC(sec, row, 0).ResultIU)
        local_y = float(shape.CellsSRC(sec, row, 1).ResultIU)
        dir_x = float(shape.CellsSRC(sec, row, 2).ResultIU)
        dir_y = float(shape.CellsSRC(sec, row, 3).ResultIU)

        # Section 7 局部坐标系：x 是宽度方向偏移（0..1），y 是高度方向偏移（0..1）
        # 绝对坐标 = (PinX + (local_x - 0.5) * Width, PinY - (local_y - 0.5) * Height)
        # 注：Visio ShapeSheet 中 Width/Height 用世界单位（英寸），PinX/PinY 用页面坐标
        try:
            w = float(shape.CellsU("Width").ResultIU)
            h = float(shape.CellsU("Height").ResultIU)
            abs_x = cx + (local_x - 0.5) * w
            abs_y = cy - (local_y - 0.5) * h  # Y 轴向上，Section 7 local Y 也是向上
        except Exception:
            # fallback：仅返回局部坐标（不常见）
            abs_x, abs_y = local_x, local_y

        # 5) 取 Cell 作为 glue_handle（H1 结论：Cell 引用是 GlueTo 的合法目标）
        try:
            glue_handle = shape.CellsSRC(sec, row, 0)
        except Exception:
            glue_handle = None

        return ConnectionPoint(
            x=abs_x, y=abs_y,
            side=vertex,
            direction=(dir_x, dir_y),
            glue_handle=glue_handle,
        )

    def _detect_vertex_rows(self, shape) -> dict:
        """按 min/max X/Y 自动检测 Section 7 的 4 顶点 row。

        H3 结论：对所有 master 100% 正确，无需硬编码 row 号。
        返回 {"Top": r, "Bottom": r, "Left": r, "Right": r}。
        """
        sec = VIS_SECTION_CONNECTION_PTS
        try:
            cnt = int(shape.Section(sec).Count)
        except Exception:
            return {s: 0 for s in VALID_SIDES}

        rows = []
        for r in range(cnt):
            try:
                x = float(shape.CellsSRC(sec, r, 0).ResultIU)
                y = float(shape.CellsSRC(sec, r, 1).ResultIU)
                rows.append((r, x, y))
            except Exception:
                continue

        if not rows:
            return {s: 0 for s in VALID_SIDES}

        by_y = sorted(rows, key=lambda t: t[2])
        by_x = sorted(rows, key=lambda t: t[1])
        return {
            "Bottom": by_y[0][0],
            "Top":    by_y[-1][0],
            "Left":   by_x[0][0],
            "Right":  by_x[-1][0],
        }


# ── visio_xml Resolver ─────────────────────────────

class VisioXmlResolver(ConnectionPointResolver):
    """visio_xml 后端 Resolver（纯几何，无 Cell）。

    实现细节（迁移自 _node_endpoint / _node_geometry）：
      - decision 节点走 4 顶点（菱形）
      - 其它节点走 bbox 边中点
      - 局部坐标系 Y 轴向上（数学约定）
      - glue_handle = None（直接写 XNode 坐标）

    shape 协议：
      shape.x, shape.y    — 左上角坐标（英寸）
      shape.w, shape.h    — bbox 尺寸（英寸）
      shape.kind          — "process" / "decision" / "terminal" / "annotation"
    """

    backend_name = BACKEND_VISIO_XML

    def resolve(self, shape, vertex: str = "auto", *,
                other: Any = None) -> ConnectionPoint:
        cx = shape.x + shape.w / 2
        cy = shape.y + shape.h / 2

        if vertex == "auto":
            if other is None:
                raise ValueError("vertex='auto' 必须传 other")
            other_cx = other.x + other.w / 2
            other_cy = other.y + other.h / 2
            vertex = self._infer_vertex(cx, cy, other_cx, other_cy)

        # 菱形：4 顶点（与 _node_endpoint 一致）
        # 矩形 / 椭圆：bbox 边中点（坐标与菱形顶点重合，但语义不同）
        x, y = self._offset(vertex, cx, cy, shape.w, shape.h)
        return ConnectionPoint(
            x=x, y=y,
            side=vertex,
            direction=self._direction(vertex),
            glue_handle=None,
        )


# ── SVG Resolver ───────────────────────────────────

class SvgResolver(ConnectionPointResolver):
    """SVG 后端 Resolver（纯像素几何，无 Cell）。

    实现细节（迁移自 svg_flowchart._port）：
      - 始终按 bbox 边中点（不区分菱形 / 矩形）
      - 像素单位（注意：与 Visio 英寸不同；调用方负责单位转换）
      - glue_handle = None（直接写 SVG path 坐标）
      - Y 轴向下（与 Visio 相反）：Top = cy - h/2，Bottom = cy + h/2
      - auto 推断阈值 0.3（保留原 SVG 行为：略偏水平/垂直时仍走主方向，
        比基类的 |dy| >= |dx| 更宽松，避免对角线上出现拐点）

    shape 协议（同 SVG FlowchartBuilder.Node）：
      shape.x, shape.y    — 左上角（像素）
      shape.w, shape.h    — bbox 尺寸（像素）
    """

    backend_name = BACKEND_SVG

    # SVG 在 FlowchartBuilder 里有 vertical/horizontal 两种 mode，
    # 通过 direction_state 参数传入 _infer_vertex（见 _infer_vertex_with_direction）。
    _direction_state: str = "vertical"

    def resolve(self, shape, vertex: str = "auto", *,
                other: Any = None) -> ConnectionPoint:
        cx = shape.x + shape.w / 2
        cy = shape.y + shape.h / 2

        if vertex == "auto":
            if other is None:
                raise ValueError("vertex='auto' 必须传 other")
            other_cx = other.x + other.w / 2
            other_cy = other.y + other.h / 2
            vertex = self._infer_vertex_svg(cx, cy, other_cx, other_cy,
                                            self._direction_state)

        x, y = self._offset_svg(vertex, cx, cy, shape.w, shape.h)
        return ConnectionPoint(
            x=x, y=y,
            side=vertex,
            direction=self._direction_svg(vertex),
            glue_handle=None,
        )

    def _offset_svg(self, side: str, cx: float, cy: float,
                    w: float, h: float) -> Tuple[float, float]:
        """SVG 专属 offset（Y 轴向下，与 Visio 反向）。"""
        if side == "Top":
            return (cx, cy - h / 2)
        if side == "Bottom":
            return (cx, cy + h / 2)
        if side == "Right":
            return (cx + w / 2, cy)
        # Left
        return (cx - w / 2, cy)

    def _direction_svg(self, side: str) -> Tuple[float, float]:
        """SVG 专属 direction（Y 轴向下，Top 出箭头方向 = -y）。"""
        return {
            "Top":    (0.0, -1.0),
            "Bottom": (0.0,  1.0),
            "Right":  (1.0,  0.0),
            "Left":   (-1.0, 0.0),
        }[side]

    def _infer_vertex_svg(self, self_cx, self_cy, other_cx, other_cy,
                          direction: str) -> str:
        """SVG 专属 auto 推断（保留原 0.3 阈值 + direction 主轴，v2.0 修复版）。

        与基类 _infer_vertex 的差异：
          - direction=vertical 时：|dy| > |dx|*0.3 才算垂直
          - direction=horizontal 时：|dx| > |dy|*0.3 才算水平
          - 否则取另一方向（保留 SVG 原"软阈值"行为）

        注：Y 轴向下时 "dy > 0" 表示 other 在 self 下方，
        所以 self 出 Bottom（向下连）；dy < 0 时 self 出 Top（向上连）。
        v2.0 修复：水平分支从 "Left/Right" 反向改为 "Right/Left"（朝 other 出射）。
        """
        dx = other_cx - self_cx
        dy = other_cy - self_cy
        if direction == "vertical":
            if abs(dy) > abs(dx) * 0.3:
                return "Bottom" if dy > 0 else "Top"
            return "Right" if dx > 0 else "Left"
        # horizontal
        if abs(dx) > abs(dy) * 0.3:
            return "Right" if dx > 0 else "Left"
        return "Bottom" if dy > 0 else "Top"


# ── PowerPoint Resolver ────────────────────────────

class PptxResolver(ConnectionPointResolver):
    """PowerPoint 后端 Resolver。

    实现细节（首次 vertex-aware）：
      - 之前硬编码 src 底中 → dst 顶中（仅支持垂直）
      - v2.0 改为按 auto 推断方向（支持横向布局、菱形顶点）
      - 单位 EMU（python-pptx 用 int 表示）
      - Y 轴向下（与 Visio 相反）：Top = cy - h/2，Bottom = cy + h/2
      - glue_handle = None（无原生 Cell 概念）

    shape 协议（python-pptx Shape）：
      shape.left, shape.top      — 左上角（EMU）
      shape.width, shape.height  — bbox 尺寸（EMU）
    """

    backend_name = BACKEND_PPTX

    def resolve(self, shape, vertex: str = "auto", *,
                other: Any = None) -> ConnectionPoint:
        cx = shape.left + shape.width / 2
        cy = shape.top + shape.height / 2

        if vertex == "auto":
            if other is None:
                raise ValueError("vertex='auto' 必须传 other")
            other_cx = other.left + other.width / 2
            other_cy = other.top + other.height / 2
            vertex = self._infer_vertex(cx, cy, other_cx, other_cy)

        x, y = self._offset_pptx(vertex, cx, cy, shape.width, shape.height)
        return ConnectionPoint(
            x=x, y=y,
            side=vertex,
            direction=self._direction_pptx(vertex),
            glue_handle=None,
        )

    def _offset_pptx(self, side: str, cx: float, cy: float,
                     w: float, h: float) -> Tuple[float, float]:
        """Pptx 专属 offset（Y 轴向下，与 Visio 反向）。"""
        if side == "Top":
            return (cx, cy - h / 2)
        if side == "Bottom":
            return (cx, cy + h / 2)
        if side == "Right":
            return (cx + w / 2, cy)
        # Left
        return (cx - w / 2, cy)

    def _direction_pptx(self, side: str) -> Tuple[float, float]:
        """Pptx 专属 direction（Y 轴向下）。"""
        return {
            "Top":    (0.0, -1.0),
            "Bottom": (0.0,  1.0),
            "Right":  (1.0,  0.0),
            "Left":   (-1.0, 0.0),
        }[side]

    def _infer_vertex(self, self_cx, self_cy, other_cx, other_cy) -> str:
        """Pptx 专属 auto 推断（Y 轴向下，v2.0 修复版）。

        与基类的差异：dy > 0 表示 other 在 self 下方（Y-down），src 出 Bottom 朝 other；
        dx > 0 表示 other 在 self 右侧，src 出 Right 朝 other（v2.0 修复：原 v1.6.4 出 Left 是反向的）。
        """
        dx = other_cx - self_cx
        dy = other_cy - self_cy
        if abs(dy) >= abs(dx):
            return "Bottom" if dy > 0 else "Top"
        return "Right" if dx > 0 else "Left"


# ── 统一入口 ──────────────────────────────────────

_RESOLVERS = {
    BACKEND_VISIO_COM: VisioComResolver(),
    BACKEND_VISIO_XML: VisioXmlResolver(),
    BACKEND_SVG:       SvgResolver(),
    BACKEND_PPTX:      PptxResolver(),
}


def get_resolver(backend: str) -> ConnectionPointResolver:
    """按 backend 名取 Resolver 单例。"""
    r = _RESOLVERS.get(backend)
    if r is None:
        raise ValueError(
            f"未知 backend: {backend!r}（合法值：{list(_RESOLVERS.keys())}）"
        )
    return r


def get_connection_point(shape, vertex: str = "auto", *,
                         backend: str = None,
                         other: Any = None) -> ConnectionPoint:
    """统一接口：获取 shape 上 vertex 方向的连接点。

    Args:
        shape: 后端特定的形状对象
        vertex: "Top" / "Bottom" / "Left" / "Right" / "auto"
        backend: 显式指定后端；省略时按 shape 类型推断
        other: 仅 vertex=="auto" 时需要；推断用的"另一节点"

    Returns:
        ConnectionPoint

    Examples:
        >>> cp = get_connection_point(visio_shape, "Top", backend="visio_com")
        >>> connector.CellsU("BeginX").GlueTo(cp.glue_handle)

        >>> cp = get_connection_point(node, "auto", backend="visio_xml", other=dst)
        >>> path_x = cp.x
    """
    if backend is None:
        backend = _infer_backend(shape)
    return get_resolver(backend).resolve(shape, vertex, other=other)


def _infer_backend(shape) -> str:
    """按 shape 类型推断 backend。

    判定规则（按模块属性是否存在 / 唯一方法签名）：
      - 有 CellsU / CellsSRC → visio_com
      - 有 x/y/w/h/kind 且无 CellsU → visio_xml（XNode dataclass）
      - 有 x/y/w/h 但无 kind → svg（FlowchartBuilder.Node）
      - 有 left/top/width/height → pptx（python-pptx Shape）
    """
    if hasattr(shape, "CellsU"):
        return BACKEND_VISIO_COM
    if hasattr(shape, "kind") and hasattr(shape, "x"):
        return BACKEND_VISIO_XML
    if hasattr(shape, "left") and hasattr(shape, "top"):
        return BACKEND_PPTX
    if hasattr(shape, "x") and hasattr(shape, "y"):
        return BACKEND_SVG
    raise TypeError(
        f"无法推断 shape 类型（{type(shape).__name__}）："
        f"缺少 CellsU/x/left 等识别字段"
    )


__all__ = [
    "ConnectionPoint",
    "ConnectionPointResolver",
    "VisioComResolver",
    "VisioXmlResolver",
    "SvgResolver",
    "PptxResolver",
    "get_connection_point",
    "get_resolver",
    "VIS_SECTION_CONNECTION_PTS",
    "BACKEND_VISIO_COM",
    "BACKEND_VISIO_XML",
    "BACKEND_SVG",
    "BACKEND_PPTX",
    "VALID_SIDES",
]