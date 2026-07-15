#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用户登录认证流程 vsdx 生成器（应用本 skill 统一规范）。

布局（左-中-右三列）：
  主干（中）：开始 → 输入用户名和密码 → 身份验证 → 判断
  "是" 分支（右）：进入系统首页 → 结束
  "否" 分支（左）：提示登录失败 → 重新输入 → 虚线折线回环到身份验证

规范：
  - 文字内边距：0 留白，文字占满整个框（1.0W × 1.0H），居中（完全对齐论文模板）
  - 垂直连接线 = 0.8H = 0.48 in
  - 全局统一线宽 0.24 pt
  - 箭头 EndArrow=4 标准三角（论文模板对齐）
  - 回环连线 LinePattern=2 虚线
"""
import os, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TPL = os.path.join(HERE, "templates", "default_template.vsdx")
OUT = os.path.join(os.path.expanduser("~"), "Desktop", "用户登录认证流程图.vsdx")

# A4 纵向（与论文模板一致）
PAGE_W = 8.26771653543307
PAGE_H = 11.69291338582677

# 统一规范常量
NODE_W = 2.5
NODE_H = 0.6
DECISION_W = 1.6
DECISION_H = 0.9
CONN_LEN = 0.8 * NODE_H
PAD_H_FRAC = 0.0
PAD_V_FRAC = 0.0
LINE_WEIGHT_PT = 0.003333333333333333  # 0.24 pt

# 三列布局：左 X_L = 1.55 / 中 CX = 4.13 / 右 X_R = 6.71
CX = PAGE_W / 2.0
X_L = 1.55
X_R = 6.71

# 主干节点 Y 坐标（自上而下，连接线固定 0.8H = 0.48）
Y_START = 10.0
Y_INPUT = Y_START - NODE_H - CONN_LEN
Y_AUTH = Y_INPUT - NODE_H - CONN_LEN
Y_JUDGE = Y_AUTH - NODE_H - CONN_LEN
Y_SIDE = Y_JUDGE       # 进入系统首页 / 提示登录失败，与判断同 Y
Y_DOWN = Y_SIDE - NODE_H - CONN_LEN   # 重新输入 / 结束


def _txt_block(w, h):
    """统一文字居中+0 留白逻辑（完全对齐论文模板：文字占满整个框 1.0W × 1.0H）。"""
    return (
        f'<Cell N="TxtPinX" V="{w/2}" F="Width*0.5"/>'
        f'<Cell N="TxtPinY" V="{h/2}" F="Height*0.5"/>'
        # 水平 0 留白，文字宽 1.0W（占满）
        f'<Cell N="TxtWidth" V="{w}" F="Width*1.0"/>'
        # 垂直 0 留白，文字高 1.0H（占满）
        f'<Cell N="TxtHeight" V="{h}" F="Height*1.0"/>'
        f'<Cell N="TxtLocPinX" V="{w/2}" F="TxtWidth*0.5"/>'
        f'<Cell N="TxtLocPinY" V="{h/2}" F="TxtHeight*0.5"/>'
    )


def proc_shape(sid, cx, cy, w, h, text, name="Process"):
    """流程方框（白底黑边 0.24pt，10pt 居中）。"""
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
        + _txt_block(w, h) +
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
        '<Section N="Paragraph"><Row IX="0">'
        '<Cell N="HorzAlign" V="1"/>'
        '<Cell N="VerticalAlign" V="1"/>'
        '</Row></Section>'
        f'{geo}'
        f'<Text><cp IX="0"/>{text}</Text></Shape>'
    )


def decision_shape(sid, cx, cy, w, h, text, name="Decision"):
    """判断节点（菱形，10pt 居中，0.24pt 边框）。"""
    geo = (
        '<Section N="Geometry" IX="0">'
        '<Cell N="NoFill" V="0"/><Cell N="NoLine" V="0"/>'
        '<Cell N="NoShow" V="0"/><Cell N="NoSnap" V="0"/><Cell N="NoQuickDrag" V="0"/>'
        f'<Row T="MoveTo" IX="1"><Cell N="X" V="{w/2}" F="Width*0.5"/><Cell N="Y" V="0" F="Height*0"/></Row>'
        f'<Row T="LineTo" IX="2"><Cell N="X" V="{w}" F="Width*1"/><Cell N="Y" V="{h/2}" F="Height*0.5"/></Row>'
        f'<Row T="LineTo" IX="3"><Cell N="X" V="{w/2}" F="Width*0.5"/><Cell N="Y" V="{h}" F="Height*1"/></Row>'
        f'<Row T="LineTo" IX="4"><Cell N="X" V="0" F="Width*0"/><Cell N="Y" V="{h/2}" F="Height*0.5"/></Row>'
        '</Section>'
    )
    return (
        f'<Shape ID="{sid}" NameU="{name}" Name="判断" Type="Shape">'
        f'<Cell N="PinX" V="{cx}"/><Cell N="PinY" V="{cy}"/>'
        f'<Cell N="Width" V="{w}"/><Cell N="Height" V="{h}"/>'
        f'<Cell N="LocPinX" V="{w/2}" F="Width*0.5"/>'
        f'<Cell N="LocPinY" V="{h/2}" F="Height*0.5"/>'
        + _txt_block(w, h) +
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
        '<Section N="Paragraph"><Row IX="0">'
        '<Cell N="HorzAlign" V="1"/>'
        '<Cell N="VerticalAlign" V="1"/>'
        '</Row></Section>'
        f'{geo}'
        f'<Text><cp IX="0"/>{text}</Text></Shape>'
    )


def label_shape(sid, cx, cy, w, h, text, name="Label"):
    """透明文字标签（无边框矩形，仅文字）。"""
    geo = (
        '<Section N="Geometry" IX="0">'
        '<Cell N="NoFill" V="0"/><Cell N="NoLine" V="1"/>'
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
        + _txt_block(w, h) +
        '<Cell N="FillForegnd" V="#ffffff"/>'
        '<Cell N="LineColor" V="#ffffff"/>'
        '<Cell N="LineWeight" V="0" U="PT"/>'
        '<Section N="Character">'
        '<Row IX="0">'
        '<Cell N="Font" V="Times New Roman"/>'
        f'<Cell N="Size" V="{10/72}" U="PT"/>'
        '<Cell N="AsianFont" V="SimSun"/>'
        '<Cell N="ComplexScriptFont" V="Times New Roman"/>'
        '</Row>'
        '</Section>'
        '<Section N="Paragraph">'
        '<Row IX="0">'
        '<Cell N="HorzAlign" V="1"/>'
        '</Row>'
        '</Section>'
        f'{geo}'
        f'<Text><cp IX="0"/>{text}</Text>'
        '</Shape>'
    )


def connector_shape(sid, x1, y1, x2, y2, name="Dynamic connector", dashed=False):
    """直线连接器，EndArrow=4 标准三角，dashed=True 时 LinePattern=2 虚线。"""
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
    return (
        f'<Shape ID="{sid}" NameU="{name}" Name="动态连接线" Type="Shape">'
        f'<Cell N="PinX" V="{pinx}"/><Cell N="PinY" V="{piny}"/>'
        f'<Cell N="Width" V="{w}"/><Cell N="Height" V="{h}"/>'
        f'<Cell N="LocPinX" V="{w/2}" F="Width*0.5"/>'
        f'<Cell N="LocPinY" V="{h/2}" F="Height*0.5"/>'
        '<Cell N="LineColor" V="#000000"/>'
        f'<Cell N="LineWeight" V="{LINE_WEIGHT_PT}" U="PT"/>'
        f'<Cell N="LinePattern" V="{2 if dashed else 1}"/>'
        '<Cell N="BeginArrow" V="0"/><Cell N="EndArrow" V="4"/>'
        '<Cell N="EndArrowSize" V="2"/>'
        f'{geo}'
        '</Shape>'
    )


def polyline_connector_shape(sid, points, name="Dynamic connector", dashed=False):
    """折线连接器，points 为起点→终点的拐点列表 [(x,y), ...]。"""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    w = xmax - xmin
    h = ymax - ymin
    pinx = (xmin + xmax) / 2
    piny = (ymin + ymax) / 2

    rows = []
    for i, (x, y) in enumerate(points):
        rx = x - xmin
        ry = y - ymin
        tag = "MoveTo" if i == 0 else "LineTo"
        rows.append(f'<Row T="{tag}" IX="{i+1}"><Cell N="X" V="{rx}"/><Cell N="Y" V="{ry}"/></Row>')

    return (
        f'<Shape ID="{sid}" NameU="{name}" Name="动态连接线" Type="Shape">'
        f'<Cell N="PinX" V="{pinx}"/><Cell N="PinY" V="{piny}"/>'
        f'<Cell N="Width" V="{w}"/><Cell N="Height" V="{h}"/>'
        f'<Cell N="LocPinX" V="{w/2}" F="Width*0.5"/>'
        f'<Cell N="LocPinY" V="{h/2}" F="Height*0.5"/>'
        '<Cell N="LineColor" V="#000000"/>'
        f'<Cell N="LineWeight" V="{LINE_WEIGHT_PT}" U="PT"/>'
        f'<Cell N="LinePattern" V="{2 if dashed else 1}"/>'
        '<Cell N="BeginArrow" V="0"/><Cell N="EndArrow" V="4"/>'
        '<Cell N="EndArrowSize" V="2"/>'
        '<Section N="Geometry" IX="0">'
        '<Cell N="NoFill" V="1"/><Cell N="NoLine" V="0"/>'
        '<Cell N="NoShow" V="0"/><Cell N="NoSnap" V="0"/><Cell N="NoQuickDrag" V="0"/>'
        + ''.join(rows) +
        '</Section>'
        '</Shape>'
    )


def build_page1():
    s = []
    sid = 1

    # ── 节点 ──────────────────────────────
    # 主干（中列）
    s.append(proc_shape(sid, CX, Y_START, NODE_W, NODE_H, "开始")); sid += 1
    s.append(proc_shape(sid, CX, Y_INPUT, NODE_W, NODE_H, "输入用户名和密码")); sid += 1
    s.append(proc_shape(sid, CX, Y_AUTH, NODE_W, NODE_H, "身份验证")); sid += 1
    s.append(decision_shape(sid, CX, Y_JUDGE, DECISION_W, DECISION_H, "验证是否成功")); sid += 1
    # "是" 分支（右列）
    s.append(proc_shape(sid, X_R, Y_SIDE, NODE_W, NODE_H, "进入系统首页")); sid += 1
    s.append(proc_shape(sid, X_R, Y_DOWN, NODE_W, NODE_H, "结束")); sid += 1
    # "否" 分支（左列）
    s.append(proc_shape(sid, X_L, Y_SIDE, NODE_W, NODE_H, "提示登录失败")); sid += 1
    s.append(proc_shape(sid, X_L, Y_DOWN, NODE_W, NODE_H, "重新输入")); sid += 1

    # ── 连线 ──────────────────────────────
    # 主干垂直：开始 → 输入 → 身份验证 → 判断（判断接顶部顶点）
    s.append(connector_shape(sid, CX, Y_START - NODE_H/2, CX, Y_INPUT + NODE_H/2)); sid += 1
    s.append(connector_shape(sid, CX, Y_INPUT - NODE_H/2, CX, Y_AUTH + NODE_H/2)); sid += 1
    s.append(connector_shape(sid, CX, Y_AUTH - NODE_H/2, CX, Y_JUDGE - DECISION_H/2)); sid += 1
    # "是" 分支：判断 → 进入系统首页 → 结束
    s.append(connector_shape(sid, CX + DECISION_W/2, Y_JUDGE, X_R - NODE_W/2, Y_SIDE)); sid += 1
    s.append(connector_shape(sid, X_R, Y_SIDE - NODE_H/2, X_R, Y_DOWN + NODE_H/2)); sid += 1
    # "否" 分支：判断 → 提示登录失败 → 重新输入
    s.append(connector_shape(sid, CX - DECISION_W/2, Y_JUDGE, X_L + NODE_W/2, Y_SIDE)); sid += 1
    s.append(connector_shape(sid, X_L, Y_SIDE - NODE_H/2, X_L, Y_DOWN + NODE_H/2)); sid += 1
    # 重新输入 → 身份验证（虚线折线回环，从左侧绕行后回到身份验证左下）
    fail_left_x = X_L - NODE_W/2
    auth_bot_y = Y_AUTH - NODE_H/2
    auth_left_x = CX - NODE_W/2
    pts = [
        (fail_left_x, Y_DOWN),                       # 重新输入左边中
        (fail_left_x, auth_bot_y - 0.05),            # 向上到身份验证底边略下方
        (auth_left_x - 0.05, auth_bot_y - 0.05),     # 右到身份验证左下角外
    ]
    s.append(polyline_connector_shape(sid, pts, dashed=True)); sid += 1

    # ── 文字标注 ──────────────────────────
    # "是" 标签：判断 → 进入系统首页 连线下方（避免遮挡菱形）
    yes_x = (CX + DECISION_W/2 + X_R - NODE_W/2) / 2
    s.append(label_shape(sid, yes_x, Y_JUDGE - 0.18, 0.4, 0.22, "是")); sid += 1
    # "否" 标签：判断 → 提示登录失败 连线下方
    no_x = (CX - DECISION_W/2 + X_L + NODE_W/2) / 2
    s.append(label_shape(sid, no_x, Y_JUDGE - 0.18, 0.4, 0.22, "否")); sid += 1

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
    print(f'OK vsdx generated: {OUT}')


if __name__ == '__main__':
    main()