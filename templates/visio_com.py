#!/usr/bin/env python3
r"""
Visio COM 自动化流程图生成器（与论文.vsdx 模板样式对齐）
需要: Windows + Microsoft Visio 已安装 + pip install pywin32

【行为基准准则】v3.4 起
唯一权威基准：Microsoft Visio 手工绘制的标准流程图。

【Connector 端点规则】
  - Begin/End 必须 Glue 到节点的 Connection Point（Section 7），
    不得退化为指向 PinX/PinY（形状中心）。
  - 所有 connector 一律两点直线（端点直连），不写自定义折线 Geometry。

样式规范（来自论文模板 vsdx）：
  - 西文字体: Times New Roman
  - 中文字体: SimSun（宋体）
  - 字号: 10pt 节点正文, 14pt 标题
  - 节点形状: 矩形（Process），白底黑边
  - 节点尺寸（英寸）: 主流程 1.496×0.46, 子流程 1.378×0.2
  - 连接线: Dynamic connector, EndArrow=0 (无箭头), 端点直连（v3.0 起不再使用折线路由）
  - Connector 端点：Glue 到 Shape 的 Connection Point（Section 7），
    不退化为指向 PinX/PinY（中心）
  - 边框: 黑色 1pt
  - 填充: 白色为主（依赖 Visio 主题）

用法:
    from visio_com import VisioFlowchart
    vf = VisioFlowchart("output.vsdx", title="实验流程")
    vf.add_process("数据采集", phase="data")
    vf.save()
"""

try:
    import win32com.client
    import pythoncom
    HAS_COM = True
except ImportError:
    HAS_COM = False

import os
import logging
from typing import Optional, Dict

# v2.0：连接点定位统一走 connection_point 抽象层
from connection_point import (
    get_connection_point,
    BACKEND_VISIO_COM,
    ConnectionPoint,
)

# v1.6.3 起：模块级 logger，论文模板基底加载状态用 logging.info 输出
logger = logging.getLogger(__name__)


# v3.0：折线绘制逻辑已删除，连接器一律走端点直连（BeginX/BeginY → EndX/EndY）。


def _post_process_fonts(vsdx_path: str, latin_font: str = None,
                        asian_font: str = None) -> None:
    if latin_font is None:
        latin_font = FONT_LATIN
    if asian_font is None:
        asian_font = FONT_ASIAN
    """修正 Visio COM 保存后的 vsdx 字体声明。

    背景：Visio COM `CellsU("Char.Font").FormulaU = 'Times New Roman'`（带双引号）
    虽然成功写入 F 字段，但 Visio 求值器对字符串字面量记 E='#VALUE!'，导致：
      1) page1.xml 里 Shape 的 Font cell V 字段回退到默认 SimSun；
      2) document.xml 的 FaceNames 段被 Visio SaveAs 重写为只含 SimSun。

    本函数：
      1) 重写 page1.xml：把所有 Shape Character Section 里的 Font / ComplexScriptFont /
         AsianFont cell 改为 V 字面量形式（去掉 F / E 字段），与 default_template.vsdx
         的 page1.xml 格式对齐。
      2) 补齐 document.xml FaceNames 段缺失的字体声明，确保 latin_font / asian_font
         至少存在一次（不重复添加已存在的）。
    """
    import re
    import zipfile
    import shutil
    import tempfile

    with zipfile.ZipFile(vsdx_path, "r") as zf:
        members = {n: zf.read(n) for n in zf.namelist()}

    page1_path = "visio/pages/page1.xml"
    doc_path = "visio/document.xml"
    if page1_path not in members:
        return

    page1 = members[page1_path].decode("utf-8")
    cell_pattern = re.compile(
        r"<Cell\s+N='(Font|ComplexScriptFont|AsianFont)'\s+[^/]*?/>"
    )

    def _rewrite_cell(m: "re.Match[str]") -> str:
        name = m.group(1)
        v = latin_font if name == "Font" else asian_font
        return f"<Cell N='{name}' V='{v}'/>"

    members[page1_path] = cell_pattern.sub(_rewrite_cell, page1).encode("utf-8")

    if doc_path in members:
        doc_xml = members[doc_path].decode("utf-8")
        for face_name in (latin_font, asian_font):
            if f"NameU='{face_name}'" not in doc_xml:
                insertion = (
                    f"<FaceName NameU='{face_name}' "
                    f"UnicodeRanges='0 0 0 0' CharSets='0 0' Panose='0 0 0 0 0 0 0 0 0 0' "
                    f"Flags='325'/>"
                )
                doc_xml = doc_xml.replace("</FaceNames>", insertion + "</FaceNames>", 1)
        members[doc_path] = doc_xml.encode("utf-8")

    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".vsdx")
    os.close(tmp_fd)
    try:
        with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for name, data in members.items():
                zf.writestr(name, data)
        shutil.move(tmp_path, vsdx_path)
    except Exception:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


def _apply_connection_point(connector, x_cell_name: str, y_cell_name: str,
                            cp: ConnectionPoint) -> bool:
    """把 ConnectionPoint 应用到 connector 的 BeginX/BeginY 或 EndX/EndY。

    优先 GlueTo（保留原生 Glue 语义），兜底写 FormulaU。
    Returns: True = GlueTo 成功；False = fallback 到 FormulaU
    """
    if cp.glue_handle is not None:
        try:
            connector.CellsU(x_cell_name).GlueTo(cp.glue_handle)
            return True
        except Exception:
            pass
    # fallback：写 FormulaU
    try:
        connector.CellsU(x_cell_name).FormulaU = f"{cp.x} in"
        connector.CellsU(y_cell_name).FormulaU = f"{cp.y} in"
    except Exception:
        logger.warning("Connector %s/%s 写 FormulaU 失败", x_cell_name, y_cell_name)
    return False


# ── 样式常量（与论文.vsdx 模板对齐） ──────────────

# 字体
FONT_LATIN = "Times New Roman"
FONT_ASIAN = "SimSun"

# 字号（pt）
FONT_SIZE_NODE = 10.0      # 节点正文
FONT_SIZE_TITLE = 14.0     # 标题
FONT_SIZE_LABEL = 9.0      # 连线标签

# 文字颜色（黑色）
TEXT_COLOR_RGB = (0, 0, 0)

# 边框/连线颜色（黑色）
STROKE_COLOR_RGB = (0, 0, 0)

# 节点尺寸（英寸，1 in = 72 pt，对应模板原值）
#
# v1.6.6：统一主流程节点（terminal / process / io / database）尺寸，
# 让同一张流程图视觉一致；decision 仍保留更大尺寸（菱形需要），
# annotation / subprocess 保留小尺寸（辅助元素）。
SIZE_MAIN_W = 1.5          # 主流程宽度（v1.6.6 统一：1.496 → 1.5）
SIZE_MAIN_H = 0.5          # 主流程高度（v1.6.6 统一：0.46 → 0.5）
SIZE_SUB_W = 1.378         # 子流程宽度（模板原值 1.37795...，保留）
SIZE_SUB_H = 0.200         # 子流程高度（模板原值 0.20039...，保留）
SIZE_TERMINAL_W = 1.5      # 起止宽度（与主流程统一）
SIZE_TERMINAL_H = 0.5      # 起止高度（与主流程统一，v1.6.6：0.4 → 0.5）
SIZE_DECISION_W = 2.0      # 判断节点宽度（菱形需要更大，保留）
SIZE_DECISION_H = 0.8      # 判断节点高度（菱形需要更大，保留）
SIZE_ANNOTATION_W = 1.0    # 注释宽度（保留小尺寸）
SIZE_ANNOTATION_H = 0.2    # 注释高度（保留小尺寸）

# 边线粗细（与论文模板 StyleSheet 8/9 原值对齐：0.003333 in ≈ 0.24 pt）
# 原值 1.0 pt 偏粗 4 倍，已修复。
LINE_WEIGHT_IN = 0.003333333333333333  # 单位：英寸

# 连接线箭头（与论文模板 StyleSheet 9 对齐：EndArrow=4 标准三角箭头）
# 原值 0（无箭头）是有意偏离，已修复为 4。
# 用户可通过 with_arrows=False 在生成时强制无箭头。
END_ARROW = 4              # 4 = 标准三角箭头；0 = 无箭头


# ── VisioFlowchart 主类 ─────────────────────────

class VisioFlowchart:
    """
    通过 COM 接口直接操控 Microsoft Visio 生成流程图。

    需要:
    - Windows 系统
    - Microsoft Visio 已安装（桌面版）
    - pip install pywin32
    """

    # Visio 形状主控形状名（来自 EPC Flowchart 模板）。
    # 注：起止 master 在中文版 BASFLO_M.VSSX 里是 "Start/End"，
    # 在英文版是 "Terminator"；二者都保留作候选名兜底。
    SHAPES = {
        "terminal":   ("Start/End", "Terminator"),
        "process":    "Process",
        "decision":   "Decision",
        "io":         "Data",
        "subprocess": "Subprocess",
        "database":   "Stored Data",
        "document":   "Document",
    }

    # 连接器 master 名（v1.5.1 新增；新 Visio 没有 DrawConnector，需 Drop master）
    CONNECTOR_MASTER = "Dynamic connector"

    def __init__(self, filepath: str, title: str = "",
                 direction: str = "vertical",
                 page_width: float = 8.5, page_height: float = 11.0,
                 with_arrows: bool = False):
        """
        Args:
            filepath: 输出 .vsdx 文件路径
            title: 流程图标题
            direction: vertical (自上而下) 或 horizontal (自左而右)
            page_width: 页面宽度（英寸，默认 Letter 8.5）
            page_height: 页面高度（英寸，默认 Letter 11.0）
            with_arrows: 连线是否带箭头（默认 False，对齐模板 EndArrow=0）
        """
        if not HAS_COM:
            raise ImportError("需要安装 pywin32: pip install pywin32")

        self.filepath = os.path.abspath(filepath)
        self.title = title
        self.direction = direction
        self.page_w = page_width
        self.page_h = page_height
        self.with_arrows = with_arrows

        self.visio = None
        self.doc = None
        self.page = None
        self.stencil = None
        self.shapes = []
        self._shape_ids = []
        self._initialized = False

    def _init_visio(self):
        """初始化 Visio COM 连接。

        优先用论文模板（templates/default_template.vsdx）作为文档基底，
        继承其页面主题、StyleSheet、母版默认 Process / Dynamic connector。
        若论文模板缺失则 fallback 到 Visio 自带 BASFLO_M.VSTX。
        """
        if self._initialized:
            return

        pythoncom.CoInitialize()
        self.visio = win32com.client.Dispatch("Visio.Application")
        try:
            self.visio.Visible = False  # 后台运行
        except Exception:
            pass  # 部分 Visio 状态禁止设 Visible，忽略

        # 兼容新旧 Visio API：
        #   老版本用 GetSetting(7) 拿模板根目录；
        #   Visio 2016+ 用 Path 属性 + Visio Content 子目录。
        office_dir = ""
        try:
            office_dir = self.visio.Path or ""
        except Exception:
            pass

        def _try_template(paths):
            for p in paths:
                if p and os.path.exists(p):
                    return p
            return None

        # 优先尝试老路径（GetSetting(7)）
        legacy_root = ""
        try:
            legacy_root = self.visio.GetSetting(7) or ""
        except Exception:
            pass

        # 论文模板基底：default_template.vsdx 与本模块同目录，
        # 包含 Master='2' Process / Master='4' Dynamic connector，
        # 继承其 StyleSheet + FaceNames。
        paper_template = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "default_template.vsdx",
        )
        paper_loaded = False
        if os.path.exists(paper_template):
            logger.info("尝试加载论文模板: %s", paper_template)
            try:
                self.doc = self.visio.Documents.OpenEx(paper_template, 1)  # visOpenRO
                # 清空 page1 上论文模板自带的示例形状（保留页面主题 + 母版）
                page1 = self.doc.Pages(1)
                shapes_to_delete = list(page1.Shapes)
                logger.info("清空论文模板 page1 上的 %d 个示例形状",
                            len(shapes_to_delete))
                for s in shapes_to_delete:
                    try:
                        s.Delete()
                    except Exception:
                        pass
                paper_loaded = True
                logger.info("论文模板基底加载成功（v1.6.3）")
            except Exception as e:
                logger.warning("论文模板加载失败，fallback 到 Visio 默认模板: %s", e)
                paper_loaded = False

        if not paper_loaded:
            template = _try_template([
                os.path.join(legacy_root, "Flowchart", "Basic Flowchart.vstx"),
                os.path.join(legacy_root, "2052", "EPC_M.VSTX"),
                # 新 Visio 路径：Office\Office16\Visio Content\<lang>\BASFLO_M.VSTX
                os.path.join(office_dir, "Visio Content", "2052", "BASFLO_M.VSTX"),
                os.path.join(office_dir, "Visio Content", "1033", "BASFLO_M.VSTX"),
            ])
            if template:
                self.doc = self.visio.Documents.Add(template)
            else:
                self.doc = self.visio.Documents.Add("")

        self.page = self.visio.ActivePage
        # 仅在 fallback 模板（非论文模板）时强制覆盖页面尺寸，
        # 论文模板已自带 A4 页面尺寸（210 × 297 mm）。
        if not paper_loaded:
            self.page.PageSheet.CellsU("PageWidth").FormulaU = f"{self.page_w} in"
            self.page.PageSheet.CellsU("PageHeight").FormulaU = f"{self.page_h} in"

        # 尝试打开流程图模具（兼容新老路径）
        # 即使论文模板加载成功，仍打开 BASFLO_M.vssx 用于 Decision/Data/Subprocess/Stored Data
        # 这些 master 在论文模板中不存在。
        try:
            stencil_path = _try_template([
                os.path.join(legacy_root, "Flowchart", "BASFLO_M.vssx"),
                os.path.join(office_dir, "Visio Content", "2052", "BASFLO_M.VSSX"),
                os.path.join(office_dir, "Visio Content", "1033", "BASFLO_M.VSSX"),
            ])
            if stencil_path:
                self.stencil = self.visio.Documents.OpenEx(
                    stencil_path, 4  # visOpenDocked
                )
        except Exception:
            pass

        # 添加标题（模板风格）
        if self.title:
            # Visio 2016+ 没有 DrawText，用 DrawRectangle + Text
            try:
                title_shape = self.page.DrawText(
                    self.title, 1, self.page_h - 0.5, 10, self.page_h - 0.2
                )
            except Exception:
                title_shape = self.page.DrawRectangle(
                    1, self.page_h - 0.5, 10, self.page_h - 0.2
                )
                title_shape.Text = self.title
            # 模板风格标题：Times New Roman + SimSun, 14pt 加粗
            title_shape.CellsU("Char.Size").FormulaU = f"{FONT_SIZE_TITLE}pt"
            title_shape.CellsU("Char.Style").FormulaU = "1"  # bold
            self._set_asian_font(title_shape, FONT_ASIAN)
            self._set_latin_font(title_shape, FONT_LATIN)

        self._initialized = True
        # _next_x = -1 表示未对齐过首节点；第一个节点按 page_w / 2 居中。
        # 后续垂直方向节点继续沿用首节点的 cx（保证所有同列节点共享同一中轴线）；
        # 水平方向按 w 累加右移（保持原布局）。
        self._next_x = -1
        self._next_y = self.page_h - 1.5
        self._column_cx = None  # 垂直方向下的统一中轴 cx（首节点确定后锁定）

    # ── 字体辅助 ──────────────────────────────

    def _set_latin_font(self, shape, font_name: str):
        """设置西文字体（Char.Font — Visio 2016+ 仅承载西文字符）。

        Visio 中字符串字段（如 Char.Font）的 FormulaU 必须传带双引号的字符串字面量
        （例如 '"Times New Roman"'）；裸字符串会被 Visio 当作 CellName 引用，抛
        '#NAME?' 错误被 except 吞掉，导致 Char.Font 始终保持 THEMEVAL()（theme index）。

        当前 Visio 求值器对字符串字面量会写 F 字段但记 E='#VALUE!'，导致 page1.xml
        中 V 字段仍为默认 SimSun。该问题在 save() 中通过 post-process 修正：
        把 page1.xml 中所有 Shape 的 Font cell 改为 V='Times New Roman' 字面量形式，
        并在 document.xml FaceNames 段补 Times New Roman。
        """
        try:
            shape.CellsU("Char.Font").FormulaU = f'"{font_name}"'
        except Exception:
            pass

    def _set_asian_font(self, shape, font_name: str):
        """设置中文字体（Char.ComplexScriptFont — 非西文字符的回退字体）。

        Char.Font 管西文，Char.ComplexScriptFont 管中文/日文/韩文等非西文字符。
        与 _set_latin_font 同理：用带双引号的字符串字面量，避免 except 吞错。
        """
        try:
            shape.CellsU("Char.ComplexScriptFont").FormulaU = f'"{font_name}"'
        except Exception:
            pass

    def _apply_font(self, shape):
        """对形状应用统一的 Times New Roman（西文）+ SimSun（中文）字体设置。

        顺序很重要：先设中文（ComplexScriptFont）作为回退，再设西文（Char.Font）。
        这样西文字符用 Times New Roman，中文字符 fallback 到 SimSun。
        """
        self._set_asian_font(shape, FONT_ASIAN)
        self._set_latin_font(shape, FONT_LATIN)

    # ── 形状获取 ──────────────────────────────

    def _get_stencil_shape(self, shape_type: str):
        """从模具获取形状。

        v1.6.3 优先级：
          1) 文档自带 master（论文模板 default_template.vsdx 的 Process / Dynamic connector，
             完全继承论文 StyleSheet + FaceNames）
          2) 已打开的 BASFLO_M.vssx 模具（Decision / Data / Subprocess / Stored Data 等
             论文模板里没有的形状）
          3) 所有已打开文档遍历兜底

        v1.6.6：SHAPES["terminal"] 是 ("Start/End", "Terminator") 元组，
        中文版用 Start/End，英文版用 Terminator，依次尝试。
        """
        names = self.SHAPES.get(shape_type, "Process")
        if isinstance(names, str):
            names = (names,)

        # 1) 论文模板自带 master（首选）
        if self.doc is not None:
            for n in names:
                try:
                    return self.doc.Masters.ItemU(n)
                except Exception:
                    continue

        # 2) BASFLO_M.vssx 模具（特殊形状）
        if self.stencil:
            for n in names:
                try:
                    return self.stencil.Masters.ItemU(n)
                except Exception:
                    continue

        # 3) 兜底：所有已打开文档
        for doc in self.visio.Documents:
            for n in names:
                try:
                    return doc.Masters.ItemU(n)
                except Exception:
                    continue

        return None

    # ── 形状添加 ──────────────────────────────

    def _add_shape(self, text: str, shape_type: str = "process",
                   phase: str = "", x: float = None, y: float = None,
                   w: float = SIZE_MAIN_W, h: float = SIZE_MAIN_H) -> object:
        """添加形状到页面"""
        self._init_visio()

        if x is None:
            if self.direction == "vertical":
                # 垂直模式：所有节点共享同一中轴 cx = page_w/2，
                # 不同宽度的菱形 / 矩形 / 起止圆角都视觉居中于同一轴线。
                if self._column_cx is None:
                    self._column_cx = self.page_w / 2  # 首节点确定 cx 并锁定
                x = self._column_cx - w / 2  # 左上角 = 中轴 - w/2
            else:
                # 水平模式：保持原累加行为
                if self._next_x < 0:
                    self._next_x = self.page_w / 2 - w / 2
                x = self._next_x
        if y is None:
            y = self._next_y

        # 尝试从模具获取形状
        master = self._get_stencil_shape(shape_type)

        if master:
            shape = self.page.Drop(master, x + w/2, y - h/2)
            shape.CellsU("Width").FormulaU = f"{w} in"
            shape.CellsU("Height").FormulaU = f"{h} in"
        else:
            # 兜底：DrawRectangle（单 shape，不会污染页面）。
            # 视觉上不是圆角，但保证 PinX/Width 干净、后续测试可识别。
            # 一般不会走到这里 —— BASFLO_M.VSSX 的 Start/End / Terminator 总在。
            shape = self.page.DrawRectangle(x, y - h, x + w, y)

        # 设置文字
        shape.Text = text
        shape.CellsU("Para.HorzAlign").FormulaU = "1"  # 居中

        # 字体设置：Times New Roman + SimSun（与模板对齐）
        self._apply_font(shape)

        # 字号（10pt 默认，模板标准）
        shape.CellsU("Char.Size").FormulaU = f"{FONT_SIZE_NODE}pt"

        # 文字颜色：黑色
        try:
            shape.CellsU("Char.Color").FormulaU = (
                f"RGB({TEXT_COLOR_RGB[0]},{TEXT_COLOR_RGB[1]},{TEXT_COLOR_RGB[2]})"
            )
        except Exception:
            pass

        # 边框样式：黑色细线
        try:
            shape.CellsU("LineColor").FormulaU = (
                f"RGB({STROKE_COLOR_RGB[0]},{STROKE_COLOR_RGB[1]},{STROKE_COLOR_RGB[2]})"
            )
            shape.CellsU("LineWeight").FormulaU = f"{LINE_WEIGHT_IN} in"
        except Exception:
            pass

        self.shapes.append(shape)
        self._shape_ids.append(shape.ID)

        # 更新下一个位置
        if self.direction == "vertical":
            self._next_y = y - h - 0.25
            # _next_x 在垂直模式下不再累加（_column_x 锁定）
        else:
            self._next_x = x + w + 0.3

        return shape

    # ── 公开 API ──────────────────────────────

    def add_start(self, text: str = "开始") -> object:
        return self._add_shape(text, "terminal",
                               w=SIZE_TERMINAL_W, h=SIZE_TERMINAL_H)

    def add_end(self, text: str = "结束") -> object:
        return self._add_shape(text, "terminal",
                               w=SIZE_TERMINAL_W, h=SIZE_TERMINAL_H)

    def add_process(self, text: str, phase: str = "analysis") -> object:
        return self._add_shape(text, "process", phase=phase,
                               w=SIZE_MAIN_W, h=SIZE_MAIN_H)

    def add_decision(self, text: str, phase: str = "check") -> object:
        return self._add_shape(text, "decision", phase=phase,
                               w=SIZE_DECISION_W, h=SIZE_DECISION_H)

    def add_io(self, text: str, phase: str = "data") -> object:
        return self._add_shape(text, "io", phase=phase,
                               w=SIZE_MAIN_W, h=SIZE_MAIN_H)

    def add_subprocess(self, text: str, phase: str = "analysis") -> object:
        return self._add_shape(text, "subprocess", phase=phase,
                               w=SIZE_SUB_W, h=SIZE_SUB_H)

    def add_database(self, text: str, phase: str = "data") -> object:
        """v1.6.6：圆柱数据库节点与主流程节点同宽（h 也统一为 SIZE_MAIN_H）。"""
        return self._add_shape(text, "database", phase=phase,
                               w=SIZE_MAIN_W, h=SIZE_MAIN_H)

    def add_annotation(self, text: str) -> object:
        """添加注释（与模板 ID=7/8 一致：小矩形细线）"""
        return self._add_shape(text, "annotation",
                               w=SIZE_ANNOTATION_W, h=SIZE_ANNOTATION_H)

    # ── 连线 ──────────────────────────────────

    def connect_shapes(self, src_idx: int, dst_idx: int,
                       src_vertex: Optional[str] = None,
                       dst_vertex: Optional[str] = None,
                       label: str = "", with_arrow: bool = None,
                       style: str = "solid"):
        """连接两个形状（按添加顺序的索引）

        v2.0：连接点定位统一走 connection_point 抽象层。
        - src_vertex / dst_vertex 仍接受显式 'Top'/'Bottom'/'Left'/'Right'，
          传 None 时由 VisioComResolver 自动按位置推断。
        - 默认无箭头（与模板 EndArrow=0 对齐），通过 with_arrow=True 可启用。
        - style 可选 "solid" / "dashed" / "dotted"（v1.5.0 新增）。

        v1.6.4 历史：曾通过模块级 _infer_vertex(src, dst) 推断端点侧；
        v2.0 架构清理后该函数已删除，由 resolver 内部单一实现。

        v3.0 起：所有 connector 统一两点直线（端点直连）。
        is_loopback 只保留"默认虚线"语义，不再触发绕行几何。
        """
        self._init_visio()
        if src_idx >= len(self.shapes) or dst_idx >= len(self.shapes):
            raise IndexError("形状索引越界")

        src = self.shapes[src_idx]
        dst = self.shapes[dst_idx]

        # v2.0：端点定位统一调 get_connection_point（auto / explicit 都可）
        # resolver 内部推断"self 朝 other 的边"——无需额外 _infer_vertex 步骤
        src_cp = get_connection_point(
            src, src_vertex or "auto", backend=BACKEND_VISIO_COM, other=dst,
        )
        dst_cp = get_connection_point(
            dst, dst_vertex or "auto", backend=BACKEND_VISIO_COM, other=src,
        )

        use_arrow = self.with_arrows if with_arrow is None else with_arrow
        arrow_value = 5 if use_arrow else END_ARROW  # 5 = 实心箭头

        # 使用 Visio 的 Connector 连接（v3.0：端点直连，不使用 rectilinear routing）
        connector = None
        # v1.6.3：优先从论文模板自带 master 取 Dynamic connector（继承论文 StyleSheet），
        # 找不到再从 BASFLO_M.vssx 模具取。
        try:
            if self.doc is not None:
                try:
                    connector_master = self.doc.Masters.ItemU(self.CONNECTOR_MASTER)
                    connector = self.page.Drop(connector_master, 0, 0)
                except Exception:
                    connector = None
            if connector is None and self.stencil:
                connector_master = self.stencil.Masters.ItemU(
                    self.CONNECTOR_MASTER
                )
                connector = self.page.Drop(connector_master, 0, 0)
        except Exception:
            connector = None

        if connector is None:
            # 降级：用 DrawLine（兜底，会产生斜线）
            connector = self.page.DrawLine(0, 0, 1, 1)

        # 所有 connector 一律走端点直连（BeginX/BeginY → EndX/EndY），
        # 优先 GlueTo，兜底 FormulaU。
        _apply_connection_point(connector, "BeginX", "BeginY", src_cp)
        _apply_connection_point(connector, "EndX", "EndY", dst_cp)

        # 端点箭头（默认无箭头）
        connector.CellsU("EndArrow").FormulaU = str(arrow_value)

        # 线色与线宽（与模板对齐）
        try:
            connector.CellsU("LineColor").FormulaU = (
                f"RGB({STROKE_COLOR_RGB[0]},"
                f"{STROKE_COLOR_RGB[1]},"
                f"{STROKE_COLOR_RGB[2]})"
            )
            connector.CellsU("LineWeight").FormulaU = f"{LINE_WEIGHT_IN} in"
        except Exception:
            pass

        # 线型（v1.5.0 新增）：dashed / dotted
        if style and style != "solid":
            # Visio LinePattern: 1=solid, 2=dashed, 3=dotted
            pattern = {"dashed": 2, "dotted": 3}.get(style, 1)
            try:
                connector.CellsU("LinePattern").FormulaU = str(pattern)
            except Exception:
                pass

        # 标签（v3.0：简化版，label 居中放在 connector 中点，不再做方向性偏移）
        if label:
            connector.Text = label
            try:
                connector.CellsU("Char.Size").FormulaU = f"{FONT_SIZE_LABEL}pt"
                self._apply_font(connector)
            except Exception:
                pass

    def auto_connect(self):
        """按添加顺序自动连接所有形状（默认无箭头）"""
        for i in range(len(self.shapes) - 1):
            self.connect_shapes(i, i + 1)

    # ── 从 DiagramSpec 构建（v1.5.0 新增） ───────

    @classmethod
    def from_spec(cls, spec, filepath: str, **kwargs):
        """
        从 DiagramSpec 构建 Visio 流程图（数据驱动入口）。

        用法：
            from natural_language_parser import parse
            spec = parse("开始 → 输入 → 校验 → 首页 → 结束")
            VisioFlowchart.from_spec(spec, "out.vsdx").save()

        可选参数：
            node_positions: Dict[str, tuple] —— 指定节点 (x, y, w, h)，
                单位英寸；用于架构图分层布局。例：
                {"Web前端": (3.5, 7.0, 1.5, 0.5), ...}
        """
        # 延迟导入避免循环依赖
        from dsl_spec import (
            NODE_KIND_START, NODE_KIND_END, NODE_KIND_PROCESS,
            NODE_KIND_DECISION, NODE_KIND_IO_INPUT, NODE_KIND_IO_OUTPUT,
            NODE_KIND_SUBPROCESS, NODE_KIND_DATABASE, NODE_KIND_ANNOTATION,
        )

        # 触发一致性校验并保留 warnings
        for w in spec.validate():
            spec.warnings.append(w)

        # 先 pop 出专用参数，剩下的透传给 __init__
        node_positions = kwargs.pop("node_positions", None) or {}

        vf = cls(
            filepath,
            title=spec.title,
            direction=spec.direction,
            with_arrows=spec.with_arrows,
            **kwargs,
        )

        # 节点 text → 整数索引（用于 connect_shapes）
        text_to_idx: Dict[str, int] = {}

        for ns in spec.nodes:
            kind = ns.kind
            phase = ns.phase or "analysis"
            # 在 add 前捕获索引（add_* 返回 Shape 对象，connect_shapes 期望 int）
            idx = len(vf.shapes)
            pos = node_positions.get(ns.text)
            if pos is not None:
                x, y, w, h = pos
                # 直接调用 _add_shape 传位置
                if kind == NODE_KIND_START:
                    vf.add_start(ns.text)
                elif kind == NODE_KIND_END:
                    vf.add_end(ns.text)
                elif kind == NODE_KIND_DECISION:
                    vf.add_decision(ns.text, phase=phase)
                elif kind in (NODE_KIND_IO_INPUT, NODE_KIND_IO_OUTPUT):
                    vf.add_io(ns.text, phase=phase)
                elif kind == NODE_KIND_SUBPROCESS:
                    vf.add_subprocess(ns.text, phase=phase)
                elif kind == NODE_KIND_DATABASE:
                    vf.add_database(ns.text, phase=phase)
                elif kind == NODE_KIND_ANNOTATION:
                    vf.add_annotation(ns.text)
                else:
                    vf.add_process(ns.text, phase=phase)
                # 移动到指定位置 + 改尺寸
                shape = vf.shapes[-1]
                shape.CellsU("PinX").FormulaU = f"{x + w/2} in"
                shape.CellsU("PinY").FormulaU = f"{y + h/2} in"
                shape.CellsU("Width").FormulaU = f"{w} in"
                shape.CellsU("Height").FormulaU = f"{h} in"
            else:
                if kind == NODE_KIND_START:
                    vf.add_start(ns.text)
                elif kind == NODE_KIND_END:
                    vf.add_end(ns.text)
                elif kind == NODE_KIND_DECISION:
                    vf.add_decision(ns.text, phase=phase)
                elif kind in (NODE_KIND_IO_INPUT, NODE_KIND_IO_OUTPUT):
                    vf.add_io(ns.text, phase=phase)
                elif kind == NODE_KIND_SUBPROCESS:
                    vf.add_subprocess(ns.text, phase=phase)
                elif kind == NODE_KIND_DATABASE:
                    vf.add_database(ns.text, phase=phase)
                elif kind == NODE_KIND_ANNOTATION:
                    vf.add_annotation(ns.text)
                else:
                    vf.add_process(ns.text, phase=phase)
            text_to_idx[ns.text] = idx

        # 边
        for es in spec.edges:
            src_idx = text_to_idx.get(es.src_text)
            dst_idx = text_to_idx.get(es.dst_text)
            if src_idx is None or dst_idx is None:
                spec.warnings.append(
                    f"边引用未定义节点: {es.src_text!r}→{es.dst_text!r}（已跳过）"
                )
                continue
            vf.connect_shapes(
                src_idx, dst_idx,
                label=es.label,
                style=es.style,
            )

        return vf

    # ── 保存 ──────────────────────────────────

    def save(self):
        """保存 Visio 文件。

        流程：
          1) Visio COM SaveAs 生成 vsdx
          2) 退出 Visio COM
        """
        self._init_visio()

        save_path = self.filepath
        if not save_path.endswith('.vsdx'):
            save_path += '.vsdx'

        # v4.0：先保存，再 Close 文档释放句柄，最后 post-process 修正字体丢失。
        # （Visio COM 的字符串字段 Char.Font FormulaU='Times New Roman' 时 Visio
        #   记 E='#VALUE!'，导致 page1.xml 的 Font cell V 字段回退默认、
        #   document.xml FaceNames 段丢 Times New Roman；详见 _post_process_fonts）
        import tempfile
        fd, tmp_path = tempfile.mkstemp(suffix=".vsdx")
        os.close(fd)
        try:
            self.doc.SaveAs(tmp_path)
            # 先 Close 文档 + Quit Visio，让 Windows 释放文件句柄
            try:
                self.doc.Close()
            except Exception:
                pass
            _post_process_fonts(tmp_path)
            import shutil
            shutil.move(tmp_path, save_path)
            print(f"✅ Visio 文件已生成: {save_path}")
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
            try:
                self.visio.Quit()
            except Exception:
                pass
            pythoncom.CoUninitialize()
            self._initialized = False


# ── 演示 ─────────────────────────────────────────

def demo():
    """演示：生成与论文.vsdx 模板一致的 Visio 流程图"""
    vf = VisioFlowchart(
        "示例_深度学习流程.vsdx",
        title="基于深度学习的图像分类研究流程",
        with_arrows=False,  # 模板无箭头
    )

    vf.add_start("开始")
    vf.add_process("数据采集", phase="data")
    vf.add_process("数据预处理", phase="preprocess")
    vf.add_decision("数据质量检查？", phase="check")
    vf.add_process("模型训练", phase="analysis")
    vf.add_subprocess("交叉验证", phase="verify")
    vf.add_io("实验报告", phase="result")
    vf.add_end("结束")

    vf.auto_connect()
    vf.save()


if __name__ == "__main__":
    demo()