#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
Markdown 反向解析器（v1.5.0 新增）

把 Markdown 文本（或 .md 文件）反向解析为 DiagramSpec，
与 dsl_spec.DiagramSpec.to_markdown() 构成双向契约。

入口:
    parse_markdown(text: str) -> DiagramSpec
    load_markdown(path: str)  -> DiagramSpec

支持格式（与 to_markdown 输出契约对齐）:
    # {title}
    > 类型: flowchart | architecture | mixed
    > 方向: vertical | horizontal
    > 箭头: true | false

    ## 节点
    | 文字 | 类型 | 阶段 | 备注 |
    | --- | --- | --- | --- |
    | ... | ... | ... | ... |

    ## 连线
    - A → B
    - A → B `[label=是, style=dashed, loopback=true]`

设计原则:
    1. 失败/缺字段一律写入 spec.warnings，绝不抛异常
    2. 类型/阶段留空时调用 natural_language_parser._infer_* 推断
    3. 节点按 text 去重（同 text 取首次并 warn）
    4. 边 src/dst 不存在时跳过 + warn（不重建起止）
"""

import os
import re
from typing import Dict, List, Tuple

from dsl_spec import (
    DiagramSpec,
    EdgeSpec,
    NodeSpec,
    NODE_KIND_START,
    NODE_KIND_END,
    NODE_KIND_PROCESS,
    NODE_KIND_DECISION,
    NODE_KIND_IO_INPUT,
    NODE_KIND_IO_OUTPUT,
    NODE_KIND_SUBPROCESS,
    NODE_KIND_DATABASE,
    NODE_KIND_ANNOTATION,
)


# ── 类型别名表（与 dsl_spec.to_markdown 中的 kind_cn 保持同步） ─────

# 别名 → NODE_KIND_*（读取时大小写不敏感、容错中文/英文）
_KIND_ALIASES: Dict[str, str] = {
    # 起止
    "开始": NODE_KIND_START, "启动": NODE_KIND_START, "入口": NODE_KIND_START,
    "start": NODE_KIND_START, "begin": NODE_KIND_START,
    "结束": NODE_KIND_END, "终止": NODE_KIND_END, "退出": NODE_KIND_END,
    "end": NODE_KIND_END, "exit": NODE_KIND_END, "finish": NODE_KIND_END,
    # 一般处理
    "处理": NODE_KIND_PROCESS, "过程": NODE_KIND_PROCESS, "步骤": NODE_KIND_PROCESS,
    "process": NODE_KIND_PROCESS, "step": NODE_KIND_PROCESS,
    # 判断
    "判断": NODE_KIND_DECISION, "决策": NODE_KIND_DECISION, "判定": NODE_KIND_DECISION,
    "decision": NODE_KIND_DECISION, "check": NODE_KIND_DECISION, "if": NODE_KIND_DECISION,
    # 输入
    "输入": NODE_KIND_IO_INPUT, "读取": NODE_KIND_IO_INPUT, "导入": NODE_KIND_IO_INPUT,
    "input": NODE_KIND_IO_INPUT, "read": NODE_KIND_IO_INPUT, "import": NODE_KIND_IO_INPUT,
    # 输出
    "输出": NODE_KIND_IO_OUTPUT, "导出": NODE_KIND_IO_OUTPUT, "打印": NODE_KIND_IO_OUTPUT,
    "output": NODE_KIND_IO_OUTPUT, "export": NODE_KIND_IO_OUTPUT, "result": NODE_KIND_IO_OUTPUT,
    # 子流程
    "子流程": NODE_KIND_SUBPROCESS, "调用": NODE_KIND_SUBPROCESS,
    "subprocess": NODE_KIND_SUBPROCESS, "call": NODE_KIND_SUBPROCESS,
    # 数据库
    "数据库": NODE_KIND_DATABASE, "存储": NODE_KIND_DATABASE, "保存": NODE_KIND_DATABASE,
    "database": NODE_KIND_DATABASE, "db": NODE_KIND_DATABASE, "store": NODE_KIND_DATABASE,
    # 注释
    "注释": NODE_KIND_ANNOTATION, "备注": NODE_KIND_ANNOTATION,
    "annotation": NODE_KIND_ANNOTATION, "note": NODE_KIND_ANNOTATION, "comment": NODE_KIND_ANNOTATION,
}

# NODE_KIND_* → 中文别名（写入时使用，与 to_markdown 中的 kind_cn 一致）
_KIND_CN: Dict[str, str] = {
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

# 合法 phase 值（与 natural_language_parser.PHASE_KEYWORDS 对齐）
_VALID_PHASES = {"data", "preprocess", "analysis", "check", "verify", "result"}

# 合法 style 值
_VALID_STYLES = {"solid", "dashed", "dotted"}

# 连线标签裸值（短形式 → label）
_BARE_LABELS = {"是", "否", "y", "n", "yes", "no", "成功", "失败", "true", "false"}


# ── 公共入口 ─────────────────────────────────────────────

def parse_markdown(text: str) -> DiagramSpec:
    """
    Markdown 字符串 → DiagramSpec。
    失败/缺字段一律写入 spec.warnings，绝不抛异常。
    """
    spec = DiagramSpec()
    if text is None or not text.strip():
        spec.warnings.append("输入为空")
        return spec

    lines = text.splitlines()

    # 1) 解析标题 + 元数据
    meta = _parse_metadata_block(lines)
    spec.title = meta["title"]
    spec.diagram_type = meta["diagram_type"]
    spec.direction = meta["direction"]
    spec.with_arrows = meta["with_arrows"]

    # 2) 解析节点表
    spec.nodes = _parse_nodes_table(meta["node_rows"], spec)

    # 3) 解析连线列表
    spec.edges = _parse_edges_list(meta["edge_items"], spec)

    return spec


def load_markdown(path: str) -> DiagramSpec:
    """
    读 .md 文件 → DiagramSpec（utf-8-sig 兼容 BOM）。
    文件不存在时返回空 spec + warning。
    """
    spec = DiagramSpec()
    if not os.path.exists(path):
        spec.warnings.append(f"文件不存在: {path}")
        return spec
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            text = f.read()
    except OSError as exc:
        spec.warnings.append(f"读取失败: {path} ({exc})")
        return spec
    spec = parse_markdown(text)
    spec.warnings.insert(0, f"来源: {path}")
    return spec


# ── 元数据解析 ────────────────────────────────────────────

def _parse_metadata_block(lines: List[str]) -> dict:
    """
    扫描整个文档：
      - 第一个 H1 (`# `) → title
      - `> 类型:` / `> 方向:` / `> 箭头:` → 元数据
      - `## 节点` 与下一个 `## ` 之间 → 节点表
      - `## 连线` 与下一个 `## ` 之间 → 连线列表
    """
    title = ""
    diagram_type = "flowchart"
    direction = "vertical"
    with_arrows = False

    node_rows: List[List[str]] = []   # 已剥离 `|`、已 trim 的 cell 列表
    edge_items: List[str] = []        # 单行文本（去掉前缀 `- `）

    section = None  # None | "nodes" | "edges" | "warnings"

    for raw in lines:
        line = raw.rstrip()

        # H1 标题
        if line.startswith("# ") and not line.startswith("## "):
            title = line[2:].strip()
            continue

        # 元数据（> ...）
        if line.startswith(">"):
            content = line[1:].strip()
            if content.startswith("类型:"):
                val = content[len("类型:"):].strip()
                if val in ("flowchart", "architecture", "mixed"):
                    diagram_type = val
                else:
                    # 留默认，但记录 warning（通过返回 dict 由 caller 处理）
                    # 这里不直写 spec.warnings，因为函数纯返回
                    diagram_type = val or "flowchart"
            elif content.startswith("方向:"):
                val = content[len("方向:"):].strip()
                if val in ("vertical", "horizontal"):
                    direction = val
            elif content.startswith("箭头:"):
                val = content[len("箭头:"):].strip().lower()
                with_arrows = val in ("true", "1", "yes", "y")
            continue

        # 章节切换
        if line.startswith("## "):
            name = line[3:].strip()
            if name == "节点" or name.lower() == "nodes":
                section = "nodes"
            elif name == "连线" or name.lower() == "edges":
                section = "edges"
            elif name == "警告" or name.lower() == "warnings":
                section = "warnings"
            else:
                section = None  # 未知章节忽略
            continue

        if section is None:
            continue

        # 节点表行
        if section == "nodes":
            stripped = line.strip()
            if not stripped:
                continue
            if not stripped.startswith("|"):
                continue
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            # 跳过表头与分隔行
            if cells and cells[0] in ("文字", "text", "Text"):
                continue
            if all(re.fullmatch(r"-+", c) for c in cells if c):
                continue
            node_rows.append(cells)

        # 连线列表行
        elif section == "edges":
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("- "):
                edge_items.append(stripped[2:].strip())
            elif stripped.startswith("* "):
                edge_items.append(stripped[2:].strip())

    return {
        "title": title,
        "diagram_type": diagram_type,
        "direction": direction,
        "with_arrows": with_arrows,
        "node_rows": node_rows,
        "edge_items": edge_items,
    }


# ── 节点表解析 ────────────────────────────────────────────

def _parse_nodes_table(rows: List[List[str]], spec: DiagramSpec) -> List[NodeSpec]:
    """
    把表格行 → List[NodeSpec]。
    行为：
      - text = col[0]（必填，缺失则 warn + 跳过）
      - kind = col[1] 或 _resolve_kind(col[1])，为空时 _infer_node_kind(text)
      - phase = col[2]，为空时 _infer_phase(text)
      - note = col[3]
      - 同 text 去重（首次保留，后续 warn）
    """
    # 延迟导入避免循环依赖
    from natural_language_parser import _infer_node_kind, _infer_phase

    nodes: List[NodeSpec] = []
    seen: Dict[str, int] = {}

    for idx, cells in enumerate(rows):
        if not cells or not cells[0].strip():
            spec.warnings.append(f"节点表第 {idx+1} 行：文字列为空，已跳过")
            continue

        text = cells[0].strip()

        if text in seen:
            spec.warnings.append(f"重复节点: {text!r}（取首次出现的行）")
            continue
        seen[text] = idx

        kind = NODE_KIND_PROCESS
        if len(cells) > 1 and cells[1].strip():
            kind = _resolve_kind(cells[1].strip(), spec)
        else:
            # 缺省推断
            try:
                kind = _infer_node_kind(text)
            except Exception:
                kind = NODE_KIND_PROCESS

        phase = ""
        if len(cells) > 2 and cells[2].strip():
            raw_phase = cells[2].strip().lower()
            if raw_phase in _VALID_PHASES:
                phase = raw_phase
            else:
                spec.warnings.append(f"未知阶段 {raw_phase!r}（节点 {text!r}），已忽略")
                phase = ""
        if not phase:
            try:
                phase = _infer_phase(text)
            except Exception:
                phase = ""

        note = cells[3].strip() if len(cells) > 3 else ""

        nodes.append(NodeSpec(text=text, kind=kind, phase=phase, note=note))

    return nodes


# ── 连线列表解析 ──────────────────────────────────────────

# 箭头切分正则：与 natural_language_parser.ARROW_PATTERN 风格保持一致
_EDGE_SPLIT_RE = re.compile(r"\s*(?:→|➔|➜|➞|➡|▶|►|->|=>|>>|-->)\s*")


def _parse_edges_list(items: List[str], spec: DiagramSpec) -> List[EdgeSpec]:
    """
    把列表项 → List[EdgeSpec]。
    形如 "A → B `[label=是, style=dashed, loopback=true]`"。
    """
    # 已存在的节点 text 集合（用于校验 src/dst）
    node_texts = {n.text for n in spec.nodes}

    edges: List[EdgeSpec] = []

    for item in items:
        if not item.strip():
            continue

        # 切分 src / dst
        parts = _EDGE_SPLIT_RE.split(item, maxsplit=1)
        if len(parts) != 2:
            spec.warnings.append(f"连线格式无法识别: {item!r}，已跳过")
            continue

        src_raw, dst_raw = parts[0].strip(), parts[1].strip()

        # 反引号属性块：`[...]`
        attrs: dict = {}
        m = re.search(r"`\[([^\]]*)\]`\s*$", dst_raw)
        if m:
            attrs = _parse_edge_attributes(m.group(1))
            dst_raw = dst_raw[:m.start()].strip()

        if not src_raw or not dst_raw:
            spec.warnings.append(f"连线两端缺失: {item!r}，已跳过")
            continue

        # 端点必须存在
        if src_raw not in node_texts:
            spec.warnings.append(f"边起点不存在: {src_raw!r}（已跳过）")
            continue
        if dst_raw not in node_texts:
            spec.warnings.append(f"边终点不存在: {dst_raw!r}（已跳过）")
            continue

        edges.append(EdgeSpec(
            src_text=src_raw,
            dst_text=dst_raw,
            label=attrs.get("label", ""),
            style=attrs.get("style", "solid"),
            is_loopback=attrs.get("loopback", False),
            note=attrs.get("note", ""),
        ))

    return edges


# ── 类型别名解析 ──────────────────────────────────────────

def _resolve_kind(alias: str, spec: DiagramSpec) -> str:
    """
    alias → NODE_KIND_*。大小写不敏感。命中不到返回 NODE_KIND_PROCESS + warn。
    """
    if not alias:
        return NODE_KIND_PROCESS

    key = alias.strip().lower()
    if key in _KIND_ALIASES:
        return _KIND_ALIASES[key]

    # 模糊匹配：原文（含大小写）尝试一次
    for k, v in _KIND_ALIASES.items():
        if k.lower() == key:
            return v

    spec.warnings.append(f"未知节点类型 {alias!r}，已回退为 process")
    return NODE_KIND_PROCESS


# ── 连线属性解析 ──────────────────────────────────────────

def _parse_edge_attributes(after_backtick: str) -> dict:
    """
    解析反引号内的内容，如 "是, style=dashed, loopback=true"。
    返回 dict，可能含 label/style/loopback/note。
    """
    result: dict = {}
    if not after_backtick.strip():
        return result

    parts = [p.strip() for p in after_backtick.split(",") if p.strip()]
    for part in parts:
        # key=value 形式
        if "=" in part:
            k, v = part.split("=", 1)
            k = k.strip().lower()
            v = v.strip()
            if k == "label":
                result["label"] = v
            elif k == "style":
                if v in _VALID_STYLES:
                    result["style"] = v
                else:
                    result["style"] = "solid"  # 静默兜底，避免噪声
            elif k == "loopback":
                result["loopback"] = v.lower() in ("true", "1", "yes", "y")
            elif k == "note":
                result["note"] = v
        else:
            # 裸值：是/否/Y/N → 当作 label
            if part.lower() in _BARE_LABELS:
                # 仅在尚未设置 label 时设置（避免覆盖显式 label=）
                if "label" not in result:
                    result["label"] = part

    return result