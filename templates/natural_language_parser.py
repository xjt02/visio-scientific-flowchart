#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
自然语言 → 流程图规约 解析器

把人类写的"自然语言描述"或"DSL 描述"解析为 DiagramSpec，
供 svg_flowchart / visio_com / pptx_flowchart 渲染。

════════════════════════════════════════════════════════════════════
解决的三大核心问题：
════════════════════════════════════════════════════════════════════

1) 节点语义识别（解决"理解不了 visio 图基本元素对应的含义"）
   ─────────────────────────────────────────────────────
   根据关键词识别节点应使用哪个形状：
     开始/启动/入口/Start  → terminal_start（圆角矩形）
     结束/终止/退出/End    → terminal_end（圆角矩形）
     判断/是否/检查/验证/Decision/IF → decision（菱形）
     输入/读取/采集/加载/Input/Read → io_input（平行四边形）
     输出/导出/打印/Output/Result/Result → io_output（平行四边形）
     数据库/存储/保存/DB/Store → database（圆柱）
     子流程/调用/Subprocess/Call → subprocess（双线矩形）

2) 箭头方向识别（解决"理解不了箭头指向"）
   ─────────────────────────────────────────────────────
   支持的箭头语法：
     →  （Unicode 右箭头，最自然）
     -> （ASCII 单字符箭头）
     => （ASCII 双字符箭头）
     ▶ ► >>  （视觉箭头）
     中文连接词：流向/到/然后/接着/之后/再/再流向/再到达
     英文连接词：to/then/next/and/then go to/flow to

3) 分支标注 + 回环识别
   ─────────────────────────────────────────────────────
   分支标注：识别 [是]/[否]、(是)/(否)、是:/否:、Y/N、yes/no
   回环：节点文字含"重新/重试/回到/回流/循环/再次/retry"，
         自动设为 is_loopback=True，连线变虚线。

════════════════════════════════════════════════════════════════════
支持的三种描述风格（自动识别）：
════════════════════════════════════════════════════════════════════

风格 A：箭头链式（一行串起来，最自然）
  开始 → 输入用户名密码 → 校验信息 →[是] 进入首页 → 结束
  开始 → 输入 → 校验 →[否] 提示错误 → 重新输入（回流到输入） → 校验

风格 B：编号列表（每行一个步骤，最常用）
  1. 开始
  2. 输入用户名密码
  3. 校验信息，是：进入首页；否：提示错误 → 重新输入

风格 C：缩进/YAML 风格（结构最清晰）
  开始:
    输入用户名密码:
      校验信息:
        是: 进入首页
        否: 提示错误

════════════════════════════════════════════════════════════════════
公开 API：
════════════════════════════════════════════════════════════════════

  from natural_language_parser import parse
  spec = parse("开始 → 输入 → 校验 →[是] 首页 → 结束")
  spec.pretty()      # 看解析结果
  spec.validate()    # 校验

  # 一键生成 SVG
  from svg_flowchart import FlowchartBuilder
  FlowchartBuilder.from_spec(spec, "out.svg").save()
"""

import re
from typing import List, Tuple, Optional

from dsl_spec import (
    DiagramSpec, NodeSpec, EdgeSpec,
    NODE_KIND_START, NODE_KIND_END,
    NODE_KIND_PROCESS, NODE_KIND_DECISION,
    NODE_KIND_IO_INPUT, NODE_KIND_IO_OUTPUT,
    NODE_KIND_SUBPROCESS, NODE_KIND_DATABASE, NODE_KIND_ANNOTATION,
)


# ═════════════════════════════════════════════════════════════════════
# 1. 节点语义词典
# ═════════════════════════════════════════════════════════════════════

# 按"匹配优先级"排序的关键词 → 节点类型 映射
# 注意：判断的关键词必须排在"输入/读取"等通用动词之前，避免误判
NODE_KIND_KEYWORDS = [
    # ─ 起止 ─
    (NODE_KIND_START, [
        "开始", "启动", "入口", "起点", "初始化", "init",
        "start", "begin", "entry",
    ]),
    (NODE_KIND_END, [
        "结束", "终止", "退出", "完成", "终止", "结束运行",
        "end", "finish", "stop", "exit",
    ]),
    # ─ 判断（菱形）── 必须放在 io_input 之前，因为"检查"等词也包含"读" ─
    (NODE_KIND_DECISION, [
        "判断", "是否", "检查", "验证", "判定", "审核", "审批",
        "决策", "分支", "条件",
        "decision", "check", "verify", "judge", "if",
        "?", "？",
    ]),
    # ─ 输入/输出 ─
    (NODE_KIND_IO_INPUT, [
        "输入", "读取", "采集", "加载", "导入", "接收", "录入", "扫码",
        "input", "read", "load", "import", "acquire", "scan",
    ]),
    (NODE_KIND_IO_OUTPUT, [
        "输出", "导出", "打印", "显示", "呈现", "展示", "下发", "回写",
        "结果", "报告",
        "output", "export", "print", "show", "render", "result", "report",
    ]),
    # ─ 数据库 ─
    (NODE_KIND_DATABASE, [
        "数据库", "存储", "保存", "持久化", "写入", "落库",
        "db", "database", "store", "save", "persist",
    ]),
    # ─ 子流程 ─
    (NODE_KIND_SUBPROCESS, [
        "子流程", "调用", "执行子流程", "转交", "跳转",
        "subprocess", "call", "invoke",
    ]),
    # ─ 注释 ─
    (NODE_KIND_ANNOTATION, [
        "注释", "说明", "备注", "注解",
        "note", "annotation", "comment", "remark",
    ]),
    # 注意：其余未命中关键词的，默认就是 process（一般处理）
]

# 阶段标签关键词 → phase 名（用于彩色分组）
PHASE_KEYWORDS = [
    ("data",       ["数据", "采集", "加载", "dataset", "data"]),
    ("preprocess", ["预处理", "特征", "preprocess", "feature"]),
    ("analysis",   ["训练", "推理", "分析", "模型", "train", "model"]),
    ("check",      ["判断", "校验", "验证", "check", "verify"]),
    ("verify",     ["评估", "验证", "测试", "evaluate", "test"]),
    ("result",     ["结果", "输出", "报告", "result", "output"]),
]


# ═════════════════════════════════════════════════════════════════════
# 2. 箭头语法识别（核心：解决"理解不了箭头指向"）
# ═════════════════════════════════════════════════════════════════════

# 真实"箭头"符号（必须是真正的方向符号）
ARROW_PATTERN = re.compile(
    r"(?:→|➔|➜|➞|➡|▶|►|"
    r"->|=>|>>|->>|"
    r"-->)"
)

# 中文/英文连接词（自然语言描述里的"流向"动词）
VERB_CONNECTORS = [
    "然后", "接着", "之后", "再", "再流向", "再到达", "再进入",
    "流向", "流入", "流向", "送到", "传到", "传到", "进入",
    "到", "至",
    "then", "to", "next", "and then", "go to", "flow to", "leads to",
]

# 任意一种箭头（含连接词）的统一正则
# 用捕获组分隔：A <分隔符> B
def _split_by_arrows(text: str) -> List[Tuple[str, str]]:
    """
    按箭头/连接词把一段文本切成 [(节点A, 分支标注), (节点B, ...), ...] 序列。
    分支标注可能附在节点文字之后，如 "校验信息[是]" 表示此节点出边标"是"。

    返回：节点文字列表 + 每个节点附带的后缀标注字典
    """
    # 第一步：把所有连接词/箭头替换成统一哨兵 "<<<ARROW>>>"
    # 然后按哨兵拆分
    sentinel = "<<<ARROW>>>"
    work = text

    # 把箭头替换为哨兵
    work = ARROW_PATTERN.sub(sentinel, work)

    # 把连接词替换为哨兵（注意：连接词必须不在节点文字里，比如"之后"作为节点名是合法的）
    # 为避免误伤，我们要求连接词前后必须是空格或哨兵
    # 简化策略：只处理"独立"的连接词
    for verb in VERB_CONNECTORS:
        # 使用前后空格边界，避免误伤"之后"作为节点名的情况
        pattern = re.compile(r"(?:^|(?<=\s))" + re.escape(verb) + r"(?=\s|$)")
        work = pattern.sub(sentinel, work)

    # 按哨兵拆分
    parts = [p.strip() for p in work.split(sentinel) if p.strip()]
    return parts


# ═════════════════════════════════════════════════════════════════════
# 3. 分支标注与回环识别
# ═════════════════════════════════════════════════════════════════════

# 分支标注：识别 "是" "否" "Y" "N" "yes" "no" 等
LABEL_PATTERN = re.compile(
    r"(?P<prefix>.*?)"                      # 节点主体
    r"[\[【\(（]\s*"
    r"(?P<label>是|否|Y|N|yes|no|YES|NO|Y\/N|成功|失败|通过|不通过|正确|错误|达标|不达标)"
    r"\s*[\]】\)）]"
    r"(?P<suffix>.*)$"
)

LOOPBACK_KEYWORDS = [
    "重新", "重试", "回到", "回流", "循环", "再次", "再来", "重新输入",
    "retry", "loop", "loopback", "again", "redo",
]


def _extract_label(node_text: str) -> Tuple[str, str]:
    """
    从节点文字中提取分支标注。
    返回 (清理后的节点文字, 标注文字)  ;  标注为空表示无标注。
    """
    m = LABEL_PATTERN.match(node_text.strip())
    if m:
        text = (m.group("prefix") + m.group("suffix")).strip()
        label = m.group("label").strip()
        # 标准化
        if label.upper() in ("Y", "YES"):
            label = "是"
        elif label.upper() in ("N", "NO"):
            label = "否"
        return text, label
    return node_text, ""


def _is_loopback_text(text: str) -> bool:
    t = text.lower()
    return any(kw.lower() in t for kw in LOOPBACK_KEYWORDS)


def _extract_loop_target(text: str) -> Tuple[str, Optional[str]]:
    """
    从节点文字里抽取"回流到 X"中的目标 X，并把括号内容从节点文字里去掉。
    返回: (清理后的节点文字, 目标文字 or None)

    例: "重新输入（回流到输入用户名）" → ("重新输入", "输入用户名")
        "重新输入" → ("重新输入", None)
    """
    # 匹配 ...（回流到 X） 或 ...(回流到 X)
    m = re.search(r"[\(（\[【](?P<inner>回流到|回到|返回到|循环回到|loopback to|back to)\s*[「]?\s*(?P<target>[^）」\]】]+)[\)）\]】]", text)
    if m:
        target = m.group("target").strip()
        # 从原文中把整个括号块删掉
        cleaned = (text[:m.start()] + text[m.end():]).strip()
        # 顺手去掉尾部残留的中英文标点
        cleaned = re.sub(r"[\s,，.。;；]+$", "", cleaned)
        return cleaned, target
    return text, None


def _strip_brackets(text: str) -> str:
    """去掉节点文字尾部可能残留的（...）注释，保持显示文字干净。"""
    return re.sub(r"[\(（\[【][^\(\)（）\[\]【】]*[\)）\]】]\s*$", "", text).strip()


# ═════════════════════════════════════════════════════════════════════
# 4. 节点类型推断
# ═════════════════════════════════════════════════════════════════════

def _infer_node_kind(text: str, explicit_kind: str = "") -> str:
    """
    根据节点文字推断节点类型。
    explicit_kind 非空时优先使用（用户在 DSL 里写死的）。
    """
    if explicit_kind:
        return explicit_kind

    t = text.strip()
    tl = t.lower()

    for kind, kws in NODE_KIND_KEYWORDS:
        for kw in kws:
            kw_l = kw.lower()
            # 完整词匹配优先（避免"开始"误命中"开"）
            if kw in t or kw_l in tl:
                # 排除"判断"被"判断题"这种特例误判（保留即可，词典里就是判断）
                return kind
    # 默认 process
    return NODE_KIND_PROCESS


def _infer_phase(text: str) -> str:
    t = text.lower()
    for phase, kws in PHASE_KEYWORDS:
        for kw in kws:
            if kw.lower() in t:
                return phase
    return ""


# ═════════════════════════════════════════════════════════════════════
# 5. 输入风格自动检测 + 主解析入口
# ═════════════════════════════════════════════════════════════════════

def _detect_style(text: str) -> str:
    """
    自动检测输入描述的风格：
      arrow  : 箭头链式（一行串起来，含 → 或 ->
      numbered : 编号列表（多行，以 数字. 开头）
      yaml : 缩进/YAML 风格（多行，末位冒号 + 缩进）
    """
    text = text.strip()
    if not text:
        return "empty"

    # 有显式箭头 → 箭头风格
    if ARROW_PATTERN.search(text):
        return "arrow"

    # 多行文本优先判定 numbered / yaml
    lines = [l for l in text.splitlines() if l.strip()]
    if len(lines) >= 2:
        # 编号列表：≥2 行以"数字." 开头
        num_lines = sum(1 for l in lines if re.match(r"^\s*\d+[\.、]", l))
        if num_lines >= 2:
            return "numbered"

        # YAML 风格：末位冒号 + 缩进
        if any(re.match(r"^\S.*[:：]\s*$", l) for l in lines):
            return "yaml"

    # 默认：箭头（兜底，再走一次连接词拆分）
    return "arrow"


# ── 5.1 箭头风格解析 ──────────────────────────────────────

def _parse_arrow_style(text: str, spec: DiagramSpec) -> None:
    """
    箭头链式风格：
      开始 → 输入 → 校验 →[是] 首页 → 结束
      开始 → 输入 → 校验 →[否] 提示错误 → 重新输入（回流到输入） → 校验

    多行处理：第一行若不含 →，视为标题说明，从后续行开始解析。
    """
    # 多行处理：按行拆分，去掉不含 → 的标题行
    raw_lines = [l.strip() for l in text.splitlines() if l.strip()]
    arrow_lines = [l for l in raw_lines if ARROW_PATTERN.search(l) or any(v in l for v in VERB_CONNECTORS)]
    if not arrow_lines:
        # 退化：把整段当一行
        arrow_lines = raw_lines

    # 处理"标题：xxx"格式：第一行可能形如"用户登录流程：开始 → ..."，
    # 此时 "用户登录流程：" 应作为 title 前缀而非节点
    prefix_title = ""
    if arrow_lines:
        first = arrow_lines[0]
        m_title = re.match(r"^(?P<title>[^：:→\-\n]+?)\s*[:：]\s*(?P<rest>.+)$", first)
        if m_title and not ARROW_PATTERN.search(m_title.group("title")):
            # 标题里不含箭头/箭头符号，且其后跟 ":" 才视为标题+节点
            # 但要求 title 长度 < 20 字（避免误把"开始"作为标题）
            if len(m_title.group("title")) <= 20:
                prefix_title = m_title.group("title").strip()
                arrow_lines[0] = m_title.group("rest").strip()

    parts: List[str] = []
    for line in arrow_lines:
        parts.extend(_split_by_arrows(line))
    # parts 现在是若干个"节点文字"

    # 如果 spec.title 为空但 prefix_title 非空，附到 title 后
    if prefix_title and not spec.title:
        spec.title = prefix_title
    elif prefix_title:
        spec.title = prefix_title

    # 节点可能含分支标注（[是] [否]）和回环标记（重新xxx（回流到X））
    node_texts: List[str] = []
    node_labels: List[str] = []     # 每个节点对应的"出边标注"
    node_loop_target: List[Optional[str]] = []

    for raw in parts:
        # 处理"是：A；否：B"内联分支：先把这种子句切掉（递归用）
        # 例: "校验信息 是：进入首页；否：提示错误"
        m = re.match(r"^(?P<head>.+?)\s*是\s*[:：]\s*(?P<y>.+?)\s*[；;]\s*否\s*[:：]\s*(?P<n>.+?)\s*$", raw)
        if m:
            head, y_branch, n_branch = m.group("head").strip(), m.group("y").strip(), m.group("n").strip()
            # 把 head 作为决策节点，y_branch/n_branch 作为后续节点
            node_texts.append(head); node_labels.append(""); node_loop_target.append(None)
            # y_branch 标记"是"分支
            node_texts.append(y_branch); node_labels.append("是"); node_loop_target.append(None)
            # n_branch 标记"否"分支
            node_texts.append(n_branch); node_labels.append("否"); node_loop_target.append(None)
        else:
            # 先去分支标注，再抽回流目标
            text_clean, label = _extract_label(raw)
            text_clean, loop_target = _extract_loop_target(text_clean)
            text_clean = _strip_brackets(text_clean)
            node_texts.append(text_clean)
            node_labels.append(label)
            node_loop_target.append(loop_target)

    # ── 节点入库（按 text 去重）──
    def _ensure_node(text: str) -> NodeSpec:
        for n in spec.nodes:
            if n.text == text:
                return n
        kind = _infer_node_kind(text)
        node = NodeSpec(text=text, kind=kind, phase=_infer_phase(text))
        spec.nodes.append(node)
        return node

    # 起止修正：如果用户没写开始/结束，补齐
    # （validate 阶段会警告）

    # 上一节点指针
    prev_text: Optional[str] = None
    prev_label: str = ""

    for i, text in enumerate(node_texts):
        label = node_labels[i]
        loop_target = node_loop_target[i]

        # 清理节点文字（去掉尾部残留括号注释）
        text = _strip_brackets(text)

        # 1) 入库节点
        _ensure_node(text)

        # 2) 与上一个节点连边（如果有）
        if prev_text is not None and prev_text != text:
            edge_label = prev_label   # 上一节点的出边标注
            # 回环判断：当前节点文字含回环关键词 → 此边为回环
            is_loop = (label.lower() == "loop" or _is_loopback_text(text))
            edge_style = "dashed" if is_loop else "solid"

            spec.edges.append(EdgeSpec(
                src_text=prev_text,
                dst_text=text,
                label=edge_label,
                style=edge_style,
                is_loopback=is_loop,
            ))

        # 3) 处理"回流到 X"语义：再加一条虚线回环边
        if loop_target:
            # 找目标节点（按文字精确匹配，找不到则按文字包含匹配）
            target = None
            for n in spec.nodes:
                if n.text == loop_target:
                    target = n.text; break
            if target is None:
                # 退化匹配：包含 loop_target
                for n in spec.nodes:
                    if loop_target in n.text:
                        target = n.text; break
            if target and target != text:
                spec.edges.append(EdgeSpec(
                    src_text=text,
                    dst_text=target,
                    style="dashed",
                    is_loopback=True,
                    note="回流",
                ))

        prev_text = text
        prev_label = label  # 下一条边用本节点的标注？


# ── 5.2 编号风格解析 ──────────────────────────────────────

def _parse_numbered_style(text: str, spec: DiagramSpec) -> None:
    """
    编号列表风格：
      1. 开始
      2. 输入用户名密码
      3. 校验信息，是：进入首页；否：提示错误
      4. 提示错误 → 重新输入（回流到步骤2）

    每行解析为 (序号, 节点文字, 该节点指向的下一个节点列表/标注)
    """
    lines = [l for l in text.splitlines() if l.strip()]
    # 提取每行
    parsed_lines: List[Tuple[int, str, str]] = []   # (序号, 节点名, 行尾"→" 之后的路径)
    for line in lines:
        m = re.match(r"^\s*(?P<num>\d+)\s*[\.、]\s*(?P<body>.+?)\s*$", line)
        if not m:
            # 不是编号行，跳过（或作为自由文本附加）
            continue
        num = int(m.group("num"))
        body = m.group("body").strip()
        # body 可能含 → 表示"该节点的下一个节点"
        if "→" in body or "->" in body:
            head, _, tail = re.split(r"\s*(?:→|->)\s*", body, maxsplit=1)
            parsed_lines.append((num, head.strip(), tail.strip()))
        else:
            parsed_lines.append((num, body, ""))

    if not parsed_lines:
        spec.warnings.append("编号风格未识别到任何编号行，回退为箭头风格")
        return _parse_arrow_style(text, spec)

    # 节点入库
    def _ensure_node(text: str) -> NodeSpec:
        for n in spec.nodes:
            if n.text == text:
                return n
        kind = _infer_node_kind(text)
        node = NodeSpec(text=text, kind=kind, phase=_infer_phase(text))
        spec.nodes.append(node)
        return node

    for num, head, tail in parsed_lines:
        # head 也可能含分支标注：是：A；否：B
        m = re.match(r"^(?P<head>.+?)\s*[,，]\s*是\s*[:：]\s*(?P<y>.+?)\s*[；;]\s*否\s*[:：]\s*(?P<n>.+?)\s*$", head)
        if m:
            head_main = m.group("head").strip()
            y_branch = m.group("y").strip()
            n_branch = m.group("n").strip()
            _ensure_node(head_main)
            _ensure_node(y_branch)
            _ensure_node(n_branch)
            spec.edges.append(EdgeSpec(src_text=head_main, dst_text=y_branch, label="是"))
            spec.edges.append(EdgeSpec(src_text=head_main, dst_text=n_branch, label="否"))
        else:
            text_clean, label = _extract_label(head)
            _ensure_node(text_clean)
            # 标注附在出边上 → 留到下面与下一节点连时使用
            # 这里先存到 _last_label（如果当前 head 是上一节点的"target"则无效）
            if tail:
                # tail 是 "下一个节点（可能带回流标记）"
                # 可能含 → 进一步拆分（递归处理）
                sub_parts = _split_by_arrows(tail)
                prev = text_clean
                prev_label = label
                for sub in sub_parts:
                    sub_clean, sub_label = _extract_label(sub)
                    loop_target = _extract_loop_target(sub_clean)
                    _ensure_node(sub_clean)
                    is_loop = _is_loopback_text(sub_clean)
                    spec.edges.append(EdgeSpec(
                        src_text=prev, dst_text=sub_clean,
                        label=prev_label,
                        style="dashed" if is_loop else "solid",
                        is_loopback=is_loop,
                    ))
                    if loop_target:
                        target = None
                        for n in spec.nodes:
                            if n.text == loop_target:
                                target = n.text; break
                        if target is None:
                            for n in spec.nodes:
                                if loop_target in n.text:
                                    target = n.text; break
                        if target and target != sub_clean:
                            spec.edges.append(EdgeSpec(
                                src_text=sub_clean, dst_text=target,
                                style="dashed", is_loopback=True, note="回流",
                            ))
                    prev = sub_clean
                    prev_label = sub_label
            # 不在尾部 → 则按编号顺序连下一行
            # 后续处理

    # 按编号顺序串成主干：每条编号行 head → 下一编号行 head
    def _split_inline_branch(t: str) -> str:
        m = re.match(r"^(?P<head>.+?)\s*[,，]\s*是\s*[:：]\s*.+?\s*[；;]\s*否\s*[:：]\s*.+?\s*$", t)
        return m.group("head").strip() if m else t

    for i in range(len(parsed_lines) - 1):
        a_text, _ = _extract_label(parsed_lines[i][1])
        b_text, _ = _extract_label(parsed_lines[i + 1][1])
        a_text = _split_inline_branch(a_text)
        b_text = _split_inline_branch(b_text)
        # 已存在则不重复
        exists = any(e.src_text == a_text and e.dst_text == b_text for e in spec.edges)
        if not exists and a_text != b_text:
            spec.edges.append(EdgeSpec(src_text=a_text, dst_text=b_text))


# ── 5.3 YAML 风格解析 ──────────────────────────────────────

def _parse_yaml_style(text: str, spec: DiagramSpec) -> None:
    """
    YAML 风格：
      开始:
        输入用户名密码:
          校验信息:
            是: 进入首页
            否: 提示错误 → 重新输入

    解析策略：缩进层级表示父子（顺序）关系，同级用 → 表示序列。
    """
    lines = [l for l in text.splitlines() if l.strip()]

    # 解析为 (缩进, 节点名, 分支标注) 序列
    # 分支标注：把 "是: 模型训练" 拆成 label="是", text="模型训练"
    items: List[Tuple[int, str, str]] = []   # (indent, text, label)
    for line in lines:
        m = re.match(r"^(?P<indent>\s*)(?P<rest>.+?)\s*$", line)
        if not m:
            continue
        indent = len(m.group("indent"))
        rest = m.group("rest").rstrip(":").strip()  # 去掉末尾冒号
        if not rest:
            continue
        # 拆分 "是: 模型训练" / "否：模型训练" 这种"label: target"
        m2 = re.match(r"^(?P<label>是|否|Y|N|yes|no)\s*[:：]\s*(?P<target>.+?)\s*$", rest, re.IGNORECASE)
        if m2:
            label = m2.group("label").strip()
            if label.upper() in ("Y", "YES"):
                label = "是"
            elif label.upper() in ("N", "NO"):
                label = "否"
            target_text = m2.group("target").strip()
            # 清理 target_text 中可能的（回流到X）括号
            target_text, _ = _extract_loop_target(target_text)
            target_text = _strip_brackets(target_text)
            items.append((indent, target_text, label))
        else:
            text_clean, _ = _extract_label(rest)
            text_clean, _ = _extract_loop_target(text_clean)
            text_clean = _strip_brackets(text_clean)
            items.append((indent, text_clean, ""))

    # 节点入库
    def _ensure_node(t: str) -> NodeSpec:
        for n in spec.nodes:
            if n.text == t:
                return n
        kind = _infer_node_kind(t)
        node = NodeSpec(text=t, kind=kind, phase=_infer_phase(t))
        spec.nodes.append(node)
        return node

    # 节点入库（去重）
    for _, t, _ in items:
        _ensure_node(t)

    # 父子关系 → 同级相邻连线 + 跨级串连
    # 简化算法：
    #   1) 相邻缩进差 = 0：表示同级延续 → 用 → 连接
    #   2) 缩进差 > 0：进入子层级
    #   3) 缩进差 < 0：返回父层级
    stack: List[Tuple[int, str]] = []   # (缩进, 节点名)

    def _add_edge(src: str, dst: str, label: str = "", style: str = "solid", loop: bool = False):
        if src == dst:
            return
        exists = any(e.src_text == src and e.dst_text == dst for e in spec.edges)
        if not exists:
            spec.edges.append(EdgeSpec(
                src_text=src, dst_text=dst, label=label,
                style="dashed" if loop else style,
                is_loopback=loop,
            ))

    # 跳过孤立的外层节点：第一个缩进为 0 且 stack 为空时，不连边直接压栈
    first_skipped = False
    for indent, t, label in items:
        # 弹栈直到栈顶 indent < 当前 indent
        while stack and stack[-1][0] >= indent:
            stack.pop()
        if not stack:
            # 没有父节点 —— 如果是首个且是顶层标题，跳过它
            if not first_skipped and indent == 0:
                first_skipped = True
                stack.append((indent, t))
                continue
            # 否则它没有"上一节点"，只能让它进栈等待后续连接
            stack.append((indent, t))
            continue
        parent_indent, parent_t = stack[-1]
        # 当前节点是父节点的下一级
        _add_edge(parent_t, t, label=label)
        stack.append((indent, t))


# ═════════════════════════════════════════════════════════════════════
# 6. 主入口
# ═════════════════════════════════════════════════════════════════════

def parse(text: str, title: str = "", diagram_type: str = "auto",
          direction: str = "vertical", with_arrows: bool = False) -> DiagramSpec:
    """
    主入口：把自然语言/DSL 文本解析为 DiagramSpec。

    Args:
        text: 自然语言/DSL 描述
        title: 流程图标题（可选；不传则从 text 第一行抽取）
        diagram_type: "flowchart" | "architecture" | "mixed" | "auto"
                      auto 时根据关键词自动识别
        direction: vertical | horizontal
        with_arrows: 是否带箭头

    Returns:
        DiagramSpec，可直接传给 svg_flowchart.FlowchartBuilder.from_spec()
    """
    text = text.strip()
    if not text:
        raise ValueError("输入文本为空")

    # 1) 抽取标题（取第一行非空文本作为标题）
    if not title:
        first_line = next((l.strip() for l in text.splitlines() if l.strip()), "")
        # 去掉编号前缀 "1. "
        title = re.sub(r"^\d+[\.、]\s*", "", first_line)
        if len(title) > 30:
            title = title[:30] + "…"

    # 2) 自动检测图纸类型
    if diagram_type == "auto":
        diagram_type = _detect_diagram_type(text)

    spec = DiagramSpec(
        title=title,
        diagram_type=diagram_type,
        direction=direction,
        with_arrows=with_arrows,
    )

    # 3) 按风格分派
    style = _detect_style(text)
    spec.warnings.append(f"[parser] 识别输入风格: {style}")

    if style == "arrow":
        _parse_arrow_style(text, spec)
    elif style == "numbered":
        _parse_numbered_style(text, spec)
    elif style == "yaml":
        _parse_yaml_style(text, spec)
    else:
        # 空输入
        spec.warnings.append("输入为空，未解析出任何节点")

    # 4) 自动补齐开始/结束节点
    kinds = {n.kind for n in spec.nodes}
    has_start = NODE_KIND_START in kinds
    has_end = NODE_KIND_END in kinds

    if has_start and has_end:
        # 都齐，什么都不做
        pass
    elif has_start and not has_end:
        # 缺结束：找末端节点，把"结束"挂上去
        target = _find_tail(spec)
        if target:
            spec.nodes.append(NodeSpec(text="结束", kind=NODE_KIND_END))
            spec.edges.append(EdgeSpec(src_text=target, dst_text="结束"))
    elif has_end and not has_start:
        target = _find_head(spec)
        if target:
            spec.nodes.append(NodeSpec(text="开始", kind=NODE_KIND_START))
            spec.edges.append(EdgeSpec(src_text="开始", dst_text=target))
    else:
        # 都缺：补齐头尾并相连（兜底）
        if spec.nodes:
            head_text = spec.nodes[0].text
            tail_text = spec.nodes[-1].text
            spec.nodes.insert(0, NodeSpec(text="开始", kind=NODE_KIND_START))
            spec.edges.insert(0, EdgeSpec(src_text="开始", dst_text=head_text))
            spec.nodes.append(NodeSpec(text="结束", kind=NODE_KIND_END))
            spec.edges.append(EdgeSpec(src_text=tail_text, dst_text="结束"))

    return spec


def _find_head(spec: DiagramSpec) -> Optional[str]:
    """找入度为 0 的节点（流程头）。"""
    targets = {e.dst_text for e in spec.edges}
    for n in spec.nodes:
        if n.text not in targets:
            return n.text
    return None


def _find_tail(spec: DiagramSpec) -> Optional[str]:
    """找出度为 0 的节点（流程尾）。"""
    sources = {e.src_text for e in spec.edges}
    for n in spec.nodes:
        if n.text not in sources:
            return n.text
    return None


def _detect_diagram_type(text: str) -> str:
    """根据关键词判定图纸类型（auto 模式）。"""
    kw_flow = {"流程", "流程图", "登录", "实验", "算法", "业务", "步骤"}
    kw_arch = {"架构", "硬件", "分层", "设备", "系统结构", "网络拓扑", "部署"}
    has_flow = any(k in text for k in kw_flow)
    has_arch = any(k in text for k in kw_arch)
    if has_arch and has_flow:
        return "mixed"
    if has_arch:
        return "architecture"
    return "flowchart"


# ═════════════════════════════════════════════════════════════════════
# 7. 演示（自检）
# ═════════════════════════════════════════════════════════════════════

def _demo_arrow():
    text = (
        "用户登录流程：开始 → 输入用户名密码 → 校验信息 →[是] 进入首页 → 结束\n"
        "开始 → 输入用户名密码 → 校验信息 →[否] 提示错误 → 重新输入（回流到输入用户名密码）"
    )
    spec = parse(text, title="用户登录流程")
    print("─── 箭头风格 demo ───")
    print(spec.pretty())


def _demo_numbered():
    text = """1. 开始
2. 数据采集
3. 数据预处理
4. 特征工程
5. 特征是否充分，是：进入模型训练；否：返回特征工程
6. 模型训练
7. 模型评估
8. 性能是否达标，是：输出结果；否：返回模型训练
9. 输出结果
10. 结束"""
    spec = parse(text, title="机器学习实验流程")
    print("─── 编号风格 demo ───")
    print(spec.pretty())


def _demo_yaml():
    text = """研究流程:
  开始:
    数据采集:
      数据预处理:
        数据质量是否合格:
          是: 模型训练
          否: 重新采集（回流到数据采集）
        模型训练:
          模型评估:
            性能是否达标:
              是: 输出结果
              否: 重新训练"""
    spec = parse(text, title="深度学习研究流程")
    print("─── YAML 风格 demo ───")
    print(spec.pretty())


if __name__ == "__main__":
    _demo_arrow()
    print()
    _demo_numbered()
    print()
    _demo_yaml()