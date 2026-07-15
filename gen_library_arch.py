#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图书借阅管理系统架构图 vsdx 生成器（基于论文.vsdx 模板样式）

图纸类型：architecture（系统架构图）
节点：读者、Web前端、业务服务器、图书数据库、管理员（5 个）
连线：4 条 Dynamic connector（含方向箭头，符合架构图语义）
标签：借阅申请 / 图书查询 / 数据库读写 / 后台管理（透明 Annotation）

样式规范（与论文模板对齐）：
  - 西文字体：Times New Roman
  - 中文字体：SimSun（宋体）
  - 节点字号：10pt
  - 边框：黑色细线（0.24pt）
  - 填充：白色
  - 全局统一线宽：0.24pt
  - 文字留白：0W / 0H（占框 100%，正中心对齐）
"""
import os
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TPL = os.path.join(HERE, "templates", "default_template.vsdx")
OUT = os.path.join(os.path.expanduser("~"), "Desktop", "图书借阅管理系统架构图.vsdx")

# A4 纵向（沿用论文模板页面尺寸，英寸）
PAGE_W = 8.26771653543307
PAGE_H = 11.69291338582677

# ── 统一规范常量 ─────────────────────────────
# 节点尺寸（缩小一半，与连线长度减半匹配：1.8×0.7 in → 0.9×0.35 in）
NODE_W = 0.9             # 节点宽度（in，原 1.8 in 减半）
NODE_H = 0.35            # 节点高度（in，原 0.7 in 减半）
LABEL_W = 1.0            # 标签宽度（in）
LABEL_H = 0.22           # 标签高度（in）
LINE_WEIGHT_PT = 0.003333333333333333  # 全局统一线宽（0.24pt，对齐模板 StyleSheet 8/9）

# ── 节点中心坐标（cx, cy，单位 inch） ─────────
# 布局：左侧用户层（读者上/管理员下）、中间系统层（Web前端上/业务服务器下）、右侧数据层
# 连线长度 = 旧版一半：水平 0.45 in / 垂直 1.4 in / 斜线 ≈ 0.98 in
READER_CX,  READER_CY  = 1.5, 9.5     # 读者（左上）
WEB_CX,     WEB_CY     = 2.85, 9.5    # Web 前端（中上，距读者中心 1.35 in）
SERVER_CX,  SERVER_CY  = 2.85, 7.75   # 业务服务器（中下，距 Web 前端垂直中心 1.75 in）
ADMIN_CX,   ADMIN_CY   = 1.5, 7.75    # 管理员（左下）
DB_CX,      DB_CY      = 4.2, 8.625   # 图书数据库（右侧居中，距业务服务器中心 sqrt(1.35²+0.875²)）

# 节点边界（用于连线精确落点）
def node_edge(name):
    """根据节点名称返回四个边界中点坐标"""
    nodes = {
        "reader":  (READER_CX,  READER_CY),
        "web":     (WEB_CX,     WEB_CY),
        "server":  (SERVER_CX,  SERVER_CY),
        "admin":   (ADMIN_CX,   ADMIN_CY),
        "db":      (DB_CX,      DB_CY),
    }
    cx, cy = nodes[name]
    return {
        "L":  (cx - NODE_W / 2, cy),  # 左中
        "R":  (cx + NODE_W / 2, cy),  # 右中
        "T":  (cx, cy + NODE_H / 2),  # 上中
        "B":  (cx, cy - NODE_H / 2),  # 下中
        "C":  (cx, cy),
    }


def proc_shape(sid, cx, cy, w, h, text, name="Process"):
    """流程方框：白底黑边细线（0.24pt），10pt 居中，0 留白（文字占满框 1.0W×1.0H）"""
    geo = (
        '<Section N="Geometry" IX="0">'
        '<Cell N="NoFill" V="0"/><Cell N="NoLine" V="0"/>'
        '<Cell N="NoShow" V="0"/><Cell N="NoSnap" V="0"/><Cell N="NoQuickDrag" V="0"/>'
        '<Row T="MoveTo" IX="1"><Cell N="X" V="0" F="Width*0"/><Cell N="Y" V="0" F="Height*0"/></Row>'
        f'<Row T="LineTo" IX="2"><Cell N="X" V="{w}" F="Width*1"/><Cell N="Y" V="0" F="Height*0"/></Row>'
        f'<Row T="LineTo" IX="3"><Cell N="X" V="{w}" F="Width*1"/><Cell N="Y" V="{h}" F="Height*1"/></Row>'
        f'<Row T="LineTo" IX="4"><Cell N="X" V="0" F="Width*0"/><Cell N="Y" V="{h}" F="Height*1"/></Row>'
        '<Row T="LineTo" IX="5"><Cell N="X" V="0" F="Geometry1.X1"/><Cell N="Y" V="0" F="Geometry1.Y1"/></Row>'
        '</Section>'
    )
    return (
        f'<Shape ID="{sid}" NameU="{name}" Name="流程" Type="Shape">'
        f'<Cell N="PinX" V="{cx}"/><Cell N="PinY" V="{cy}"/>'
        f'<Cell N="Width" V="{w}"/><Cell N="Height" V="{h}"/>'
        f'<Cell N="LocPinX" V="{w/2}" F="Width*0.5"/>'
        f'<Cell N="LocPinY" V="{h/2}" F="Height*0.5"/>'
        # 文字块 0 留白：宽 = 1.0W，高 = 1.0H，文字中心 = 形状中心
        f'<Cell N="TxtPinX" V="{w/2}" F="Width*0.5"/>'
        f'<Cell N="TxtPinY" V="{h/2}" F="Height*0.5"/>'
        f'<Cell N="TxtWidth" V="{w}" F="Width*1.0"/>'
        f'<Cell N="TxtHeight" V="{h}" F="Height*1.0"/>'
        f'<Cell N="TxtLocPinX" V="{w/2}" F="TxtWidth*0.5"/>'
        f'<Cell N="TxtLocPinY" V="{h/2}" F="TxtHeight*0.5"/>'
        '<Cell N="FillForegnd" V="#ffffff"/>'
        '<Cell N="LineColor" V="#000000"/>'
        f'<Cell N="LineWeight" V="{LINE_WEIGHT_PT}" U="PT"/>'
        '<Cell N="LinePattern" V="1"/>'
        '<Cell N="BeginArrow" V="0"/><Cell N="EndArrow" V="0"/>'
        '<Section N="Character"><Row IX="0">'
        '<Cell N="Font" V="Times New Roman"/>'
        f'<Cell N="Size" V="{10/72}" U="PT"/>'
        '<Cell N="ComplexScriptFont" V="Times New Roman"/>'
        '<Cell N="AsianFont" V="SimSun"/>'
        '</Row></Section>'
        '<Section N="Paragraph"><Row IX="0"><Cell N="HorzAlign" V="1"/></Row></Section>'
        f'{geo}'
        f'<Text><cp IX="0"/>{text}</Text></Shape>'
    )


def label_shape(sid, cx, cy, w, h, text, name="Label"):
    """透明文字标签：完全透明（NoFill=1 + NoLine=1），不遮挡下方任何线段（节点 / 连线 / 箭头）。
    仅显示文字，文字 10pt 居中。规范要求：标签矩形对箭头、连接线等线段零遮挡。"""
    geo = (
        '<Section N="Geometry" IX="0">'
        '<Cell N="NoFill" V="1"/><Cell N="NoLine" V="1"/>'  # 关键：NoFill=1 不填充 → 不遮挡线段
        '<Cell N="NoShow" V="0"/><Cell N="NoSnap" V="0"/><Cell N="NoQuickDrag" V="0"/>'
        '<Row T="MoveTo" IX="1"><Cell N="X" V="0" F="Width*0"/><Cell N="Y" V="0" F="Height*0"/></Row>'
        f'<Row T="LineTo" IX="2"><Cell N="X" V="{w}" F="Width*1"/><Cell N="Y" V="0" F="Height*0"/></Row>'
        f'<Row T="LineTo" IX="3"><Cell N="X" V="{w}" F="Width*1"/><Cell N="Y" V="{h}" F="Height*1"/></Row>'
        f'<Row T="LineTo" IX="4"><Cell N="X" V="0" F="Width*0"/><Cell N="Y" V="{h}" F="Height*1"/></Row>'
        '<Row T="LineTo" IX="5"><Cell N="X" V="0" F="Geometry1.X1"/><Cell N="Y" V="0" F="Geometry1.Y1"/></Row>'
        '</Section>'
    )
    return (
        f'<Shape ID="{sid}" NameU="{name}" Name="标签" Type="Shape">'
        f'<Cell N="PinX" V="{cx}"/><Cell N="PinY" V="{cy}"/>'
        f'<Cell N="Width" V="{w}"/><Cell N="Height" V="{h}"/>'
        f'<Cell N="LocPinX" V="{w/2}" F="Width*0.5"/>'
        f'<Cell N="LocPinY" V="{h/2}" F="Height*0.5"/>'
        f'<Cell N="TxtPinX" V="{w/2}" F="Width*0.5"/>'
        f'<Cell N="TxtPinY" V="{h/2}" F="Height*0.5"/>'
        f'<Cell N="TxtWidth" V="{w}" F="Width*1.0"/>'
        f'<Cell N="TxtHeight" V="{h}" F="Height*1.0"/>'
        f'<Cell N="TxtLocPinX" V="{w/2}" F="TxtWidth*0.5"/>'
        f'<Cell N="TxtLocPinY" V="{h/2}" F="TxtHeight*0.5"/>'
        '<Cell N="FillForegnd" V="#ffffff"/>'
        '<Cell N="LineColor" V="#ffffff"/>'
        '<Cell N="LineWeight" V="0" U="PT"/>'
        '<Section N="Character"><Row IX="0">'
        '<Cell N="Font" V="Times New Roman"/>'
        f'<Cell N="Size" V="{10/72}" U="PT"/>'
        '<Cell N="AsianFont" V="SimSun"/>'
        '<Cell N="ComplexScriptFont" V="Times New Roman"/>'
        '</Row></Section>'
        '<Section N="Paragraph"><Row IX="0"><Cell N="HorzAlign" V="1"/></Row></Section>'
        f'{geo}'
        f'<Text><cp IX="0"/>{text}</Text></Shape>'
    )


def connector_shape(sid, x1, y1, x2, y2, name="Dynamic connector", with_arrow=True):
    """连接段（Dynamic connector，EndArrow=4 标准三角箭头，起点无箭头）。
    起点/终点落在流程方框的边界上，保证箭头视觉上从方框出发。"""
    w = abs(x2 - x1)
    h = abs(y2 - y1)
    pinx = (x1 + x2) / 2
    piny = (y1 + y2) / 2
    geo = (
        '<Section N="Geometry" IX="0">'
        '<Cell N="NoFill" V="1"/><Cell N="NoLine" V="0"/>'
        '<Cell N="NoShow" V="0"/><Cell N="NoSnap" V="0"/><Cell N="NoQuickDrag" V="0"/>'
        '<Row T="MoveTo" IX="1"><Cell N="X" V="0"/><Cell N="Y" V="0"/></Row>'
        f'<Row T="LineTo" IX="2"><Cell N="X" V="{w}"/><Cell N="Y" V="{h}"/></Row>'
        '</Section>'
    )
    end_arrow = '4' if with_arrow else '0'
    return (
        f'<Shape ID="{sid}" NameU="{name}" Name="动态连接线" Type="Shape">'
        f'<Cell N="PinX" V="{pinx}"/><Cell N="PinY" V="{piny}"/>'
        f'<Cell N="Width" V="{w}"/><Cell N="Height" V="{h}"/>'
        f'<Cell N="LocPinX" V="{w/2}" F="Width*0.5"/>'
        f'<Cell N="LocPinY" V="{h/2}" F="Height*0.5"/>'
        '<Cell N="LineColor" V="#000000"/>'
        f'<Cell N="LineWeight" V="{LINE_WEIGHT_PT}" U="PT"/>'
        '<Cell N="LinePattern" V="1"/>'
        f'<Cell N="BeginArrow" V="0"/><Cell N="EndArrow" V="{end_arrow}"/>'
        '<Cell N="EndArrowSize" V="2"/>'
        f'{geo}'
        '</Shape>'
    )


def build_page1():
    s = []
    sid = 1

    # ── 5 个主节点（Process 矩形）── sid 严格递增，保证 ID 全局唯一
    s.append(proc_shape(sid, READER_CX, READER_CY, NODE_W, NODE_H, "读者"));       sid += 1
    s.append(proc_shape(sid, WEB_CX,    WEB_CY,    NODE_W, NODE_H, "Web 前端"));   sid += 1
    s.append(proc_shape(sid, SERVER_CX, SERVER_CY, NODE_W, NODE_H, "业务服务器"));  sid += 1
    s.append(proc_shape(sid, ADMIN_CX,  ADMIN_CY,  NODE_W, NODE_H, "管理员"));     sid += 1
    s.append(proc_shape(sid, DB_CX,     DB_CY,     NODE_W, NODE_H, "图书数据库")); sid += 1

    # ── 4 条 Dynamic connector（带方向箭头，架构图需表达数据流向） ──
    # 边点：从源节点边界出发，到目标节点边界结束
    e = node_edge

    # 1. 读者 → Web 前端（水平向右）
    s.append(connector_shape(sid,
        e("reader")["R"][0], e("reader")["R"][1],
        e("web")["L"][0],    e("web")["L"][1],
        name="Dynamic connector")); sid += 1

    # 2. Web 前端 → 业务服务器（垂直向下）
    s.append(connector_shape(sid,
        e("web")["B"][0],    e("web")["B"][1],
        e("server")["T"][0], e("server")["T"][1],
        name="Dynamic connector.2")); sid += 1

    # 3. 业务服务器 → 图书数据库（右上斜线，从服务器右上角 → 数据库左下角）
    s.append(connector_shape(sid,
        e("server")["R"][0], e("server")["R"][1],
        e("db")["L"][0],     e("db")["L"][1],
        name="Dynamic connector.3")); sid += 1

    # 4. 管理员 → 业务服务器（水平向右）
    s.append(connector_shape(sid,
        e("admin")["R"][0], e("admin")["R"][1],
        e("server")["L"][0], e("server")["L"][1],
        name="Dynamic connector.4")); sid += 1

    # ── 4 个标签（NoFill=1 真正透明，标注通信/操作语义，不遮挡任何线段） ──
    # 标签位置策略：放置在连线一侧（垂直连线方向偏移 0.3 in），确保标签矩形不与连线相交
    # "借阅申请" - 读者→Web前端 连线上方 0.3 in
    s.append(label_shape(sid,
        (READER_CX + WEB_CX) / 2, READER_CY + 0.3,
        LABEL_W, LABEL_H, "借阅申请")); sid += 1

    # "图书查询" - 读者→Web前端 连线下方 0.3 in
    s.append(label_shape(sid,
        (READER_CX + WEB_CX) / 2, READER_CY - 0.3,
        LABEL_W, LABEL_H, "图书查询")); sid += 1

    # "数据库读写" - 业务服务器→图书数据库 斜线左上方（数据库左上角附近），
    # 标签矩形与斜线完全不相交，文字不压在连线上
    s.append(label_shape(sid,
        DB_CX - 0.35, DB_CY + 0.275,
        LABEL_W, LABEL_H, "数据库读写")); sid += 1

    # "后台管理" - 管理员→业务服务器 连线上方 0.3 in
    s.append(label_shape(sid,
        (ADMIN_CX + SERVER_CX) / 2, ADMIN_CY + 0.3,
        LABEL_W, LABEL_H, "后台管理")); sid += 1

    # ── 标题（顶部居中，14pt） ──
    TITLE_W, TITLE_H = 5.0, 0.4
    title_geo = (
        '<Section N="Geometry" IX="0">'
        '<Cell N="NoFill" V="0"/><Cell N="NoLine" V="1"/>'
        '<Cell N="NoShow" V="0"/><Cell N="NoSnap" V="0"/><Cell N="NoQuickDrag" V="0"/>'
        '<Row T="MoveTo" IX="1"><Cell N="X" V="0" F="Width*0"/><Cell N="Y" V="0" F="Height*0"/></Row>'
        f'<Row T="LineTo" IX="2"><Cell N="X" V="{TITLE_W}" F="Width*1"/><Cell N="Y" V="0" F="Height*0"/></Row>'
        f'<Row T="LineTo" IX="3"><Cell N="X" V="{TITLE_W}" F="Width*1"/><Cell N="Y" V="{TITLE_H}" F="Height*1"/></Row>'
        f'<Row T="LineTo" IX="4"><Cell N="X" V="0" F="Width*0"/><Cell N="Y" V="{TITLE_H}" F="Height*1"/></Row>'
        '<Row T="LineTo" IX="5"><Cell N="X" V="0" F="Geometry1.X1"/><Cell N="Y" V="0" F="Geometry1.Y1"/></Row>'
        '</Section>'
    )
    s.append(
        f'<Shape ID="{sid}" NameU="Title" Name="标题" Type="Shape">'
        f'<Cell N="PinX" V="{PAGE_W/2}"/><Cell N="PinY" V="10.85"/>'
        f'<Cell N="Width" V="{TITLE_W}"/><Cell N="Height" V="{TITLE_H}"/>'
        f'<Cell N="LocPinX" V="{TITLE_W/2}" F="Width*0.5"/>'
        f'<Cell N="LocPinY" V="{TITLE_H/2}" F="Height*0.5"/>'
        f'<Cell N="TxtPinX" V="{TITLE_W/2}" F="Width*0.5"/>'
        f'<Cell N="TxtPinY" V="{TITLE_H/2}" F="Height*0.5"/>'
        f'<Cell N="TxtWidth" V="{TITLE_W}" F="Width*1.0"/>'
        f'<Cell N="TxtHeight" V="{TITLE_H}" F="Height*1.0"/>'
        f'<Cell N="TxtLocPinX" V="{TITLE_W/2}" F="TxtWidth*0.5"/>'
        f'<Cell N="TxtLocPinY" V="{TITLE_H/2}" F="TxtHeight*0.5"/>'
        '<Cell N="FillForegnd" V="#ffffff"/>'
        '<Cell N="LineColor" V="#ffffff"/>'
        '<Cell N="LineWeight" V="0" U="PT"/>'
        '<Section N="Character"><Row IX="0">'
        '<Cell N="Font" V="Times New Roman"/>'
        f'<Cell N="Size" V="{14/72}" U="PT"/>'
        '<Cell N="AsianFont" V="SimSun"/>'
        '<Cell N="ComplexScriptFont" V="Times New Roman"/>'
        '<Cell N="Style" V="1"/>'  # 加粗
        '</Row></Section>'
        '<Section N="Paragraph"><Row IX="0"><Cell N="HorzAlign" V="1"/></Row></Section>'
        f'{title_geo}'
        f'<Text><cp IX="0"/>图书借阅管理系统架构图</Text></Shape>'
    )

    return (
        '<?xml version=\'1.0\' encoding=\'UTF-8\' standalone=\'yes\'?>\n'
        '<PageContents xmlns=\'http://schemas.microsoft.com/office/visio/2012/main\' '
        'xmlns:r=\'http://schemas.openxmlformats.org/officeDocument/2006/relationships\' '
        'xml:space=\'preserve\'>'
        '<Shapes>' + ''.join(s) + '</Shapes>'
        '<Connects/></PageContents>'
    )


def main():
    new_page1 = build_page1()
    tmp = OUT + '.tmp'
    with zipfile.ZipFile(TPL, 'r') as zin, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = new_page1 if item.filename == 'visio/pages/page1.xml' else zin.read(item.filename)
            zout.writestr(item, data)
    os.replace(tmp, OUT)
    print(f'OK vsdx 已生成: {OUT}')


if __name__ == '__main__':
    main()