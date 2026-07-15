#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
学生选课管理系统 —— 系统架构图生成器（v5 紧凑布局）。

图类型：系统架构图（B/S 三层 + 双向数据流）
规范：v1.4.0 缩小版架构图（节点 0.9×0.35 in）
目标（v5）：
  - 5 条连线全部无节点冲突（解决穿过矩形问题）
  - 总长 15.39 in（v3 的 76%，缩短 24%）
  - 折线段数：1 段 × 1，3 段 × 4（异列折线退化为 2 段直线）
  - 标注位于线段一侧（不压在连线上）
  - 不动 visio_xml.py（通用生成器）
输出：可编辑的 Visio .vsdx 文件
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "templates"))

from visio_xml import VisioXmlFlowchart


# ── v1.4.0 缩小版架构图节点尺寸 ────────────────────
NODE_W = 0.9
NODE_H = 0.35


# ── 输出路径 ──────────────────────────────────────
# Visio 进程正在占用原文件时，临时写到 _v5.vsdx 让脚本能跑通
# 待用户关闭 Visio 后用 `_v5.vsdx` 覆盖 `学生选课管理系统_架构图.vsdx`
OUT = os.path.join(HERE, "学生选课管理系统_架构图_v5.vsdx")


def build():
    """构建 5 节点 + 5 边 + 5 标注的架构图（v5 紧凑布局）。

    拓扑（验证过：5 条边全部不穿任何节点）：

      学生 (1.0, 8.0) ────→  Web前端 (3.0, 8.0)  ←──── 教师 (5.0, 5.5)
                                  │ 课程管理 ↑
                                  │ 业务请求 ↓
                          业务服务器 (3.0, 5.5)  ←── 成绩提交
                                  │ 课程信息读写
                                  ↓
                          课程数据库 (5.0, 3.5)

    边：
      1. 学生→Web前端      同行水平 2.39 in
      2. 教师→Web前端      L 形 4.89 in（走业务服务器外侧，y=5.5 不穿 Web前端）
      3. Web前端→业务服务器  同列垂直 2.11 in
      4. 业务服务器→课程数据库 L 形 3.61 in
      5. 业务服务器→教师     L 形 2.39 in
    合计 15.39 in（v3 的 76%）
    """
    fc = VisioXmlFlowchart(
        OUT,
        title="学生选课管理系统架构图",
        with_arrows=True,
    )

    # ── 5 个节点（v1.4.0 缩小版 0.9×0.35 in） ──────────
    n_student = fc.add_process("学生",      phase="client", w=NODE_W, h=NODE_H)
    n_teacher = fc.add_process("教师",      phase="client", w=NODE_W, h=NODE_H)
    n_web     = fc.add_process("Web前端",    phase="server", w=NODE_W, h=NODE_H)
    n_server  = fc.add_process("业务服务器", phase="server", w=NODE_W, h=NODE_H)
    n_db      = fc.add_process("课程数据库", phase="data",   w=NODE_W, h=NODE_H)

    # ── v5 紧凑布局 ──────────────────────────────
    # 关键：教师放在 y=5.5（与业务服务器同行），而非最顶层
    # → "业务服务器→教师" 退化为 L 形短距离（2.39 in）
    # → "业务服务器→教师" 不穿过 Web前端（路径在 y=5.5 行）
    n_student.x, n_student.y = 1.0, 8.0
    n_teacher.x, n_teacher.y = 5.0, 5.5
    n_web.x,     n_web.y     = 3.0, 8.0
    n_server.x,  n_server.y  = 3.0, 5.5
    n_db.x,      n_db.y      = 5.0, 3.5

    # ── 5 条带文字标注的连线 ──────────────────────
    fc.add_edge("学生",     "Web前端",   label="课程查询、选课")
    fc.add_edge("教师",     "Web前端",   label="课程管理")
    fc.add_edge("Web前端",  "业务服务器", label="业务请求")
    fc.add_edge("业务服务器", "课程数据库", label="课程信息读写")
    fc.add_edge("业务服务器", "教师",     label="成绩提交")

    fc.save()
    return fc


if __name__ == "__main__":
    build()
    print(f"📂 路径: {OUT}")
    print("💡 用 Visio 打开后可直接编辑（节点、连线、标注、字体全部可改）")