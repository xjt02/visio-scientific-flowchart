#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
端到端 demo：自然语言 → 流程图 SVG

演示三种风格的描述都被解析器 + 生成器正确处理。
"""

import sys
import os

# 让 import 能找到 templates/
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "templates"))

from natural_language_parser import parse
from svg_flowchart import FlowchartBuilder


# ── Demo 1：箭头链式（一行串起来）────────────────────────
DEMO_ARROW = """
用户登录流程：
开始 → 输入用户名密码 → 校验信息 →[是] 进入首页 → 结束
"""

# ── Demo 2：编号列表（每行一个步骤，最常用）────────────────
DEMO_NUMBERED = """
1. 开始
2. 数据采集
3. 数据预处理
4. 特征工程
5. 特征是否充分，是：进入模型训练；否：返回特征工程
6. 模型训练
7. 模型评估
8. 性能是否达标，是：输出结果；否：返回模型训练
9. 输出结果
10. 结束
"""

# ── Demo 3：YAML/缩进风格（结构最清晰）───────────────────
DEMO_YAML = """
研究流程:
  开始:
    数据采集:
      数据预处理:
        数据质量是否合格:
          是: 模型训练
          否: 重新采集
        模型训练:
          模型评估:
            性能是否达标:
              是: 输出结果
              否: 重新训练
"""


def run_demo(name: str, description: str, output: str):
    print(f"\n========== {name} ==========")
    spec = parse(description)
    print(spec.pretty())
    print(f"\n[生成] → {output}")
    FlowchartBuilder.from_spec(spec, output).save()


if __name__ == "__main__":
    run_demo("箭头链式 demo",   DEMO_ARROW,   "demo_arrow.svg")
    run_demo("编号列表 demo",   DEMO_NUMBERED, "demo_numbered.svg")
    run_demo("YAML 缩进 demo",  DEMO_YAML,    "demo_yaml.svg")
    print("\n✅ 三个 demo SVG 已生成在 skill 根目录")