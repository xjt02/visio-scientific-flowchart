#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
徐州段三层架构 vsdx 生成器（对齐论文模板样式规范）

模板：templates/default_template.vsdx（即论文.vsdx）
样式基准（从模板 StyleSheet 提取）：
  - StyleSheet 8（Process 节点）：
      LineWeight=0.003333in(0.24pt) LineColor=#000000
      EndArrow=0 FillForegnd=#ffffff Char.Size=10pt
  - StyleSheet 9（Dynamic connector 连接线）：
      LineWeight=0.003333in(0.24pt) LineColor=#000000
      EndArrow=4 EndArrowSize=2（标准三角箭头）
      BeginArrow=0（起点无箭头）

策略：复制整个 zip，仅替换 page1.xml。
  - 流程方框：Master="2"（Process），10pt，居中
  - 连接段：Master="4"（Dynamic connector），自动带 EndArrow=4 箭头
  - 标注：透明矩形，10pt，紧贴连接段（距方框右边缘 0.15 inch）
  - 箭头起点/终点在流程方框的边界上
"""
import os, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TPL = os.path.join(HERE, "templates", "default_template.vsdx")
OUT = os.path.join(os.path.expanduser("~"), "Desktop", "徐州段三层架构图.vsdx")

# 论文模板是 A4 纵向（210mm × 297mm = 8.2677 × 11.6929 inch）
PAGE_W = 8.26771653543307
PAGE_H = 11.69291338582677

# ── 统一规范常量 ─────────────────────────────
NODE_W = 3.0            # 流程方框宽度（in）
NODE_H = 0.6            # 流程方框高度（in）
CONN_LEN = 0.8 * NODE_H # 上下两方框之间垂直连接线长度 = 0.8H（规范3固定值）
ARROW_LEN = 0.6 * NODE_H # 流程箭头总长度 = 0.6H（分三段 0.2H）

# 文字内边距规范（统一文字居中+0 留白：完全对齐论文模板，文字占满整个框 1.0W × 1.0H）
PAD_H_FRAC = 0.0        # 水平 0 留白 → 文字块宽 = 1.0W
PAD_V_FRAC = 0.0        # 垂直 0 留白 → 文字块高 = 1.0H

# 全局统一线宽（与论文模板 StyleSheet 8/9 一致：0.24 pt）
LINE_WEIGHT_PT = 0.003333333333333333

CX = PAGE_W / 2.0
# 三个节点紧密排列：连接线长度 = 0.8H = 0.48 in
Y_TOP = 9.0  # 顶端留 9.0+0.3=9.3 in 给标题留出空间
Y_MID = Y_TOP - NODE_H - CONN_LEN   # 9.0 - 0.6 - 0.48 = 7.92
Y_BOT = Y_MID - NODE_H - CONN_LEN   # 7.92 - 0.6 - 0.48 = 6.84
# 节点 Y 边界（用于连接线起点/终点精确落在方框边沿）
TOP_BOT_Y = Y_TOP - NODE_H / 2      # 9.2
MID_TOP_Y = Y_MID + NODE_H / 2      # 8.72
MID_BOT_Y = Y_MID - NODE_H / 2      # 8.12
BOT_TOP_Y = Y_BOT + NODE_H / 2      # 7.64


def proc_shape(sid, cx, cy, w, h, text, name="Process"):
    """流程方框（直接绘制，避免 Master 几何缩放问题）。
    样式对齐论文 StyleSheet 8：白底黑边细线（0.24pt），10pt 居中。
    文字内边距：0 留白，文字占满整个框（1.0W × 1.0H），正中心对齐（完全对齐论文模板）。"""
    # 文字块尺寸：0 留白，文字区域 = 1.0W × 1.0H（与论文模板一致）
    txt_w = w * (1 - 2 * PAD_H_FRAC)
    txt_h = h * (1 - 2 * PAD_V_FRAC)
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
        # 文字块定位：TxtPin = 形状中心，文字块自身锚点 = 文字中心 → 自然居中
        f'<Cell N="TxtPinX" V="{w/2}" F="Width*0.5"/>'
        f'<Cell N="TxtPinY" V="{h/2}" F="Height*0.5"/>'
        f'<Cell N="TxtWidth" V="{txt_w}" F="Width*1.0"/>'
        f'<Cell N="TxtHeight" V="{txt_h}" F="Height*1.0"/>'
        f'<Cell N="TxtLocPinX" V="{txt_w/2}" F="TxtWidth*0.5"/>'
        f'<Cell N="TxtLocPinY" V="{txt_h/2}" F="TxtHeight*0.5"/>'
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
    """构造一个透明文字标签（无边框矩形，仅文字）。
    文字内边距规范：0 留白，文字占满整个框（1.0W × 1.0H），中心对齐（完全对齐论文模板）。"""
    txt_w = w * (1 - 2 * PAD_H_FRAC)
    txt_h = h * (1 - 2 * PAD_V_FRAC)
    return (
        f'<Shape ID="{sid}" NameU="{name}" Name="标签" Type="Shape">'
        f'<Cell N="PinX" V="{cx}"/>'
        f'<Cell N="PinY" V="{cy}"/>'
        f'<Cell N="Width" V="{w}"/>'
        f'<Cell N="Height" V="{h}"/>'
        f'<Cell N="LocPinX" V="{w/2}" F="Width*0.5"/>'
        f'<Cell N="LocPinY" V="{h/2}" F="Height*0.5"/>'
        f'<Cell N="TxtPinX" V="{w/2}" F="Width*0.5"/>'
        f'<Cell N="TxtPinY" V="{h/2}" F="Height*0.5"/>'
        f'<Cell N="TxtWidth" V="{txt_w}" F="Width*1.0"/>'
        f'<Cell N="TxtHeight" V="{txt_h}" F="Height*1.0"/>'
        f'<Cell N="TxtLocPinX" V="{txt_w/2}" F="TxtWidth*0.5"/>'
        f'<Cell N="TxtLocPinY" V="{txt_h/2}" F="TxtHeight*0.5"/>'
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
        '<Section N="Geometry" IX="0">'
        '<Cell N="NoFill" V="0"/>'
        '<Cell N="NoLine" V="1"/>'
        '<Cell N="NoShow" V="0"/><Cell N="NoSnap" V="0"/><Cell N="NoQuickDrag" V="0"/>'
        f'<Row T="MoveTo" IX="1"><Cell N="X" V="0" F="Width*0"/><Cell N="Y" V="0" F="Height*0"/></Row>'
        f'<Row T="LineTo" IX="2"><Cell N="X" V="{w}" F="Width*1"/><Cell N="Y" V="0" F="Height*0"/></Row>'
        f'<Row T="LineTo" IX="3"><Cell N="X" V="{w}" F="Width*1"/><Cell N="Y" V="{h}" F="Height*1"/></Row>'
        f'<Row T="LineTo" IX="4"><Cell N="X" V="0" F="Width*0"/><Cell N="Y" V="{h}" F="Height*1"/></Row>'
        '<Row T="LineTo" IX="5"><Cell N="X" V="0" F="Geometry1.X1"/><Cell N="Y" V="0" F="Geometry1.Y1"/></Row>'
        '</Section>'
        f'<Text><cp IX="0"/>{text}</Text>'
        '</Shape>'
    )


def connector_shape(sid, x1, y1, x2, y2, name="Dynamic connector"):
    """连接段（直接绘制，对齐论文 StyleSheet 9：EndArrow=4 标准三角箭头，EndArrowSize=2，起点无箭头）。
    起点/终点落在流程方框的边界上（Y_TOP-Node_H/2 等），保证箭头视觉上从方框出发。
    默认线宽与流程方框一致（全局统一线宽规范）。"""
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
        '<Cell N="LinePattern" V="1"/>'
        '<Cell N="BeginArrow" V="0"/><Cell N="EndArrow" V="4"/>'
        '<Cell N="EndArrowSize" V="2"/>'
        f'{geo}'
        '</Shape>'
    )


def proc_arrow_shape(sid, x1, y1, x2, y2, name="Process arrow"):
    """流程箭头（算法流程图专用，规范3）。
    总长度 = 0.6H，均分三段 0.2H：
      ① 上方矩形底边 → 箭头顶端短线 0.2H
      ② 箭头主体（实心三角）0.2H
      ③ 箭头底端短线 → 下方矩形顶边 0.2H
    用三段直线 + 一个填充三角形组合而成。"""
    seg = 0.2 * NODE_H  # 0.12 in
    h1 = y1 - seg       # 上短线终点 y
    h2 = y1 - 2 * seg   # 三角形顶部 y
    h3 = y1 - 3 * seg   # 三角形底部 y（= y2）
    half = seg / 2      # 三角形半宽
    # 三段几何 + 一个填充三角形
    # 注：本函数返回多个 Shape 拼接的字符串
    shapes = []
    sid_cursor = [sid]
    # 上方短线
    shapes.append(connector_shape(sid_cursor[0], x1, y1, x1, h1, name=f"{name}.line1")); sid_cursor[0] += 1
    # 中间三角形（实心填充箭头）
    triangle_w = seg
    triangle_h = seg
    tri_pin_x = x1
    tri_pin_y = (h2 + h3) / 2
    tri_geo = (
        '<Section N="Geometry" IX="0">'
        '<Cell N="NoFill" V="0"/><Cell N="NoLine" V="1"/>'
        '<Cell N="NoShow" V="0"/><Cell N="NoSnap" V="0"/><Cell N="NoQuickDrag" V="0"/>'
        # 三角形顶点：上部尖点 → 右下 → 左下
        f'<Row T="MoveTo" IX="1"><Cell N="X" V="{half}" F="Width*0.5"/><Cell N="Y" V="0" F="Height*0"/></Row>'
        f'<Row T="LineTo" IX="2"><Cell N="X" V="{triangle_w}" F="Width*1"/><Cell N="Y" V="{triangle_h}" F="Height*1"/></Row>'
        f'<Row T="LineTo" IX="3"><Cell N="X" V="0" F="Width*0"/><Cell N="Y" V="{triangle_h}" F="Height*1"/></Row>'
        '<Row T="LineTo" IX="4"><Cell N="X" V="0" F="Geometry1.X1"/><Cell N="Y" V="0" F="Geometry1.Y1"/></Row>'
        '</Section>'
    )
    shapes.append(
        f'<Shape ID="{sid_cursor[0]}" NameU="{name}.triangle" Name="流程箭头" Type="Shape">'
        f'<Cell N="PinX" V="{tri_pin_x}"/><Cell N="PinY" V="{tri_pin_y}"/>'
        f'<Cell N="Width" V="{triangle_w}"/><Cell N="Height" V="{triangle_h}"/>'
        f'<Cell N="LocPinX" V="{triangle_w/2}" F="Width*0.5"/>'
        f'<Cell N="LocPinY" V="{triangle_h/2}" F="Height*0.5"/>'
        '<Cell N="FillForegnd" V="#000000"/>'
        '<Cell N="LineColor" V="#000000"/>'
        f'<Cell N="LineWeight" V="{LINE_WEIGHT_PT}" U="PT"/>'
        f'{tri_geo}'
        '</Shape>'
    ); sid_cursor[0] += 1
    # 下方短线
    shapes.append(connector_shape(sid_cursor[0], x2, h3, x2, y2, name=f"{name}.line2")); sid_cursor[0] += 1
    return ''.join(shapes), sid_cursor[0] - sid  # 占用 3 个 sid


def build_page1():
    s = []
    sid = 1
    # 三个主节点（引用 Master="2" Process，10pt 居中）
    s.append(proc_shape(sid, CX, Y_TOP, NODE_W, NODE_H, "徐州段数据汇聚中心")); sid += 1
    s.append(proc_shape(sid, CX, Y_MID, NODE_W, NODE_H, "边缘端 Jetson Xavier NX", name="Process.2")); sid += 1
    s.append(proc_shape(sid, CX, Y_BOT, NODE_W, NODE_H, "自研 RS-CAM200 型工业相机", name="Process.3")); sid += 1
    # 两条 Dynamic connector（Master="4"），起点/终点落在方框边界上
    s.append(connector_shape(sid, CX, TOP_BOT_Y, CX, MID_TOP_Y, name="Dynamic connector")); sid += 1
    s.append(connector_shape(sid, CX, MID_BOT_Y, CX, BOT_TOP_Y, name="Dynamic connector.2")); sid += 1
    # 两个标注（10pt，紧贴连接段右侧；宽 1.4 in 容纳 4 汉字不换行）
    LABEL_W, LABEL_H = 1.4, 0.25
    LABEL_OFFSET = NODE_W / 2 + 0.15
    s.append(label_shape(sid, CX + LABEL_OFFSET, (Y_TOP + Y_MID) / 2, LABEL_W, LABEL_H, "5G 通信")); sid += 1
    s.append(label_shape(sid, CX + LABEL_OFFSET, (Y_MID + Y_BOT) / 2, LABEL_W, LABEL_H, "以太网连接")); sid += 1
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
