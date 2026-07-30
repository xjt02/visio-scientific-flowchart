#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
论文模板基底验证 —— 验证 visio_com 生成的 vsdx 严格继承论文模板。

用法：
    cd C:\\Users\\27031\\.claude\\skills\\visio-scientific-flowchart
    python test_paper_template_base.py

校验项（与 v1.6.3 设计目标一一对应）：
    1. Master 映射：Master='2'=Process / Master='4'=Dynamic connector
       （来自论文模板 default_template.vsdx，而非 Visio 默认 Basic Flowchart）
    2. Master 映射：Master='7'=Data / Master='8'=Decision
       （来自 BASFLO_M.vssx 模具，因为论文模板里没有这些特殊形状）
    3. 页面尺寸：A4（8.27 × 11.69 in，即 210 × 297 mm）
       （旧版是 Letter 8.5 × 11 in）
    4. StyleSheet 包含论文模板特征 ID='7' NameU='Basic'
       （Visio 默认模板没有这个 StyleSheet）
    5. 形状引用正确的 Master ID：Process 节点 → Master='2'；
       Decision 节点 → Master='8'；连线 → Master='4' / Master='6' Dynamic connector
    6. 输出文件能正常被 zipfile 打开（结构完整性）
"""

import os
import re
import sys
import zipfile
import logging
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "templates"))

from ir_adapter import to_vsdx_com


# ── 辅助函数 ──────────────────────────────────────

def _unzip_first(path: str):
    """打开 .vsdx，返回 zipfile.ZipFile。"""
    if not os.path.exists(path):
        raise FileNotFoundError(f"找不到生成的 vsdx: {path}")
    return zipfile.ZipFile(path)


def _read(z: zipfile.ZipFile, name: str) -> str:
    return z.read(name).decode("utf-8")


def _extract_masters(z: zipfile.ZipFile) -> dict:
    """返回 {master_id_str: NameU} 字典。"""
    masters_xml = _read(z, "visio/masters/masters.xml")
    return {mid: name for mid, name in
            re.findall(r"<Master\s[^>]*?ID='(\d+)'[^>]*?NameU='([^']+)'", masters_xml)}


def _extract_page_size_mm(z: zipfile.ZipFile) -> tuple:
    """返回 (PageWidth_mm, PageHeight_mm)。"""
    pages = _read(z, "visio/pages/pages.xml")
    pw = re.search(r"PageWidth'[^>]*?V='([\d.]+)'", pages)
    ph = re.search(r"PageHeight'[^>]*?V='([\d.]+)'", pages)
    return float(pw.group(1)), float(ph.group(1))


def _extract_stylesheets(z: zipfile.ZipFile) -> set:
    """返回 {StyleSheet NameU} 集合。"""
    doc = _read(z, "visio/document.xml")
    return set(re.findall(r"<StyleSheet\s[^>]*?NameU='([^']+)'", doc))


def _extract_shape_masters(z: zipfile.ZipFile) -> list:
    """返回 [(shape_id, NameU, Master_id_str), ...]

    实现：先匹配每个 <Shape ...> 整段标签，再从标签字符串里分别抽 NameU / Master。
    避免在同一条正则里用 optional + lazy [^>]*? 导致整组 optional 直接成功（捕获空串）的坑。
    """
    page1 = _read(z, "visio/pages/page1.xml")
    out = []
    # 匹配每个 <Shape ... > 完整标签
    for m in re.finditer(r"<Shape\b[^>]*>", page1):
        tag = m.group(0)
        sid_m = re.search(r"\bID='(\d+)'", tag)
        name_m = re.search(r"\bNameU='([^']*)'", tag)
        master_m = re.search(r"\bMaster='(\d+)'", tag)
        if sid_m:
            out.append((
                sid_m.group(1),
                name_m.group(1) if name_m else "",
                master_m.group(1) if master_m else "",
            ))
    return out


# ── 测试用例 ──────────────────────────────────────

class TestPaperTemplateBase(unittest.TestCase):
    """v1.6.3：visio_com 走论文模板基底的回归测试。

    一次生成登录验证流程（5 节点 + 5 边）vsdx，覆盖：
    - Process (主流程矩形)
    - Decision (菱形)
    - IO (平行四边形)
    - Terminal (起止)
    - Dynamic connector (连线)
    - Loopback dashed (回环虚线)
    """

    OUTPUT = os.path.join(HERE, "output", "login_verification_flow.vsdx")

    @classmethod
    def setUpClass(cls):
        """生成测试 vsdx（走 visio_com 论文模板基底路径）。"""
        # 配置 logging 看 visio_com 输出
        logging.basicConfig(level=logging.INFO, format="%(name)s - %(levelname)s - %(message)s")

        ir = {
            "meta": {"title": "v1.6.3 论文模板基底验证", "with_arrows": False,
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

        os.makedirs(os.path.dirname(cls.OUTPUT), exist_ok=True)
        # 删旧文件避免覆盖检查误判
        if os.path.exists(cls.OUTPUT):
            os.remove(cls.OUTPUT)

        to_vsdx_com(ir, cls.OUTPUT).save()
        cls.z = _unzip_first(cls.OUTPUT)

    @classmethod
    def tearDownClass(cls):
        cls.z.close()

    # ── 校验 1：Master 映射来自论文模板 ──────────

    def test_master_2_is_process(self):
        """Master='2' 必须是 Process（论文模板特征；旧版是 Data）。"""
        masters = _extract_masters(self.z)
        self.assertIn("2", masters, "Master='2' 不存在")
        self.assertEqual(
            masters["2"], "Process",
            f"Master='2' 应该是 Process（论文模板），实际是 {masters['2']!r}"
        )

    def test_master_4_is_dynamic_connector(self):
        """Master='4' 必须是 Dynamic connector（论文模板特征；旧版是 Decision）。"""
        masters = _extract_masters(self.z)
        self.assertIn("4", masters, "Master='4' 不存在")
        self.assertEqual(
            masters["4"], "Dynamic connector",
            f"Master='4' 应该是 Dynamic connector，实际是 {masters['4']!r}"
        )

    def test_master_7_is_data(self):
        """v1.6.6：BASFLO_M.vssx 模具必须含 Data master（具体 ID 会随添加顺序漂移）。

        注：v1.6.6 起 start/end Terminal 也从 BASFLO_M.vssx 加载，会让 Data/Decision
        的 master ID 整体 +1。原"Master='7'=Data"硬编码已不准确。
        这里改为按 NameU 验证。
        """
        masters = _extract_masters(self.z)
        names = set(masters.values())
        self.assertIn(
            "Data", names,
            f"BASFLO_M.vssx 模具应包含 Data master，实际 masters: {masters}",
        )

    def test_master_8_is_decision(self):
        """v1.6.6：BASFLO_M.vssx 模具必须含 Decision master（按 NameU 验证）。"""
        masters = _extract_masters(self.z)
        names = set(masters.values())
        self.assertIn(
            "Decision", names,
            f"BASFLO_M.vssx 模具应包含 Decision master，实际 masters: {masters}",
        )

    # ── 校验 2：页面尺寸 = A4 ──────────

    def test_page_size_is_a4(self):
        """页面尺寸必须是 A4（8.27 × 11.69 in ≈ 210 × 297 mm）。

        注：Visio 内部 V 值单位是 in（虽然 XML 里标 U='MM'，但 V 是 in 值）。
        8.2677165 in × 25.4 = 210 mm = A4 宽度。
        """
        pw_in, ph_in = _extract_page_size_mm(self.z)
        # A4 = 8.27 in × 11.69 in
        self.assertAlmostEqual(
            pw_in, 8.27, delta=0.05,
            msg=f"PageWidth 应该是 8.27 in（A4），实际 {pw_in} in（旧版是 8.5 in Letter）",
        )
        self.assertAlmostEqual(
            ph_in, 11.69, delta=0.05,
            msg=f"PageHeight 应该是 11.69 in（A4），实际 {ph_in} in（旧版是 11 in Letter）",
        )

    # ── 校验 3：StyleSheet 包含论文模板特征 ──────────

    def test_stylesheet_has_basic(self):
        """StyleSheet 集合必须包含 'Basic'（论文模板 ID=7，Visio 默认模板没有）。"""
        sheets = _extract_stylesheets(self.z)
        self.assertIn(
            "Basic", sheets,
            f"StyleSheet 应该包含 'Basic'（论文模板特征），实际集合: {sheets}"
        )

    # ── 校验 4：形状引用正确的 Master ──────────

    def test_shape_master_refs_correct(self):
        """v1.6.6：形状必须正确引用 master。

        用 NameU 检测形状类型（Master ID 在 BASFLO_M.vssx 增减时会漂移）：
          - Process → master '2'
          - Decision → BASFLO_M.vssx master
          - Data → BASFLO_M.vssx master
          - Dynamic connector → master '4'
        """
        shapes = _extract_shape_masters(self.z)
        # 找各形状类型
        text_to_master = {}
        for sid, name, master in shapes:
            if name in text_to_master:
                continue
            text_to_master[name] = master

        # Process 节点 → Master='2'（论文模板自带，ID 稳定）
        self.assertEqual(
            text_to_master.get("Process"), "2",
            f"Process 节点应该引用 Master='2'，实际 {text_to_master.get('Process')!r}"
        )
        # Decision 节点引用某个 BASFLO_M.vssx master（按 NameU 找）
        self.assertTrue(
            text_to_master.get("Decision"),
            f"Decision 节点应引用某个 master，实际 {text_to_master.get('Decision')!r}"
        )
        # Data 节点引用某个 BASFLO_M.vssx master
        self.assertTrue(
            text_to_master.get("Data"),
            f"Data 节点应引用某个 master，实际 {text_to_master.get('Data')!r}"
        )
        # Start/End 节点引用某个 BASFLO_M.vssx master（v1.6.6 新增）
        self.assertTrue(
            text_to_master.get("Start/End"),
            f"Start/End 节点应引用某个 master（v1.6.6 ISO 5807 圆角起止），实际 {text_to_master.get('Start/End')!r}"
        )
        # 连线 → Master='4'
        self.assertEqual(
            text_to_master.get("Dynamic connector"), "4",
            f"Dynamic connector 应该引用 Master='4'，实际 {text_to_master.get('Dynamic connector')!r}"
        )

    # ── 校验 5：vsdx 结构完整性 ──────────

    def test_vsdx_structure_intact(self):
        """vsdx zip 必须包含关键部件：masters / pages / document。"""
        names = self.z.namelist()
        for required in (
            "visio/document.xml",
            "visio/masters/masters.xml",
            "visio/pages/pages.xml",
            "visio/pages/page1.xml",
            "[Content_Types].xml",
        ):
            self.assertIn(required, names, f"vsdx 缺少必要部件: {required}")


# ── 入口 ──────────────────────────────────────

if __name__ == "__main__":
    # 配置 logging 让 visio_com 的 logger.info / warning 可见
    logging.basicConfig(
        level=logging.INFO,
        format="%(name)s - %(levelname)s - %(message)s",
    )

    # 跑测试
    unittest.main(verbosity=2)