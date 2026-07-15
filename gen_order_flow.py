#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""在线购物订单处理流程 vsdx 生成器（flowchart 类型）

图纸类型：flowchart（含菱形判断节点 + 起止 + 处理 + 是/否分支）
节点 8 个：
  主干（中）：开始 → 提交订单 → 库存检查 → 判断"库存是否充足"
  "是"分支（左）：支付 → 发货 → 结束
  "否"分支（右）：通知缺货 → 结束

规范（v1.4.0）：
  - Times New Roman + SimSun
  - 节点 10pt / 标签 10pt / 标题 14pt
  - 0.24pt 统一线宽
  - 文字 0 留白（占满 1.0W × 1.0H）
  - 是/否分支标签 NoFill=1 + NoLine=1（对线段零遮挡）
  - Decision 菱形 + Process 矩形 + 起止矩形
"""
import os, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TPL = os.path.join(HERE, "templates", "default_template.vsdx")
OUT = os.path.join(os.path.expanduser("~"), "Desktop", "在线购物订单处理流程图.vsdx")

# A4 纵向（与论文模板一致）
PAGE_W = 8.26771653543307
PAGE_H = 11.69291338582677

# ── 统一规范常量 ─────────────────────────────
NODE_W = 1.6           # Process 节点宽
NODE_H = 0.5           # Process 节点高
DECISION_W = 1.8       # 判断节点宽（菱形）
DECISION_H = 1.0       # 判断节点高（菱形）
LABEL_W = 0.4          # 分支标签宽（容纳 1-2 个汉字）
LABEL_H = 0.22         # 分支标签高
CONN_LEN = 0.8 * NODE_H # 垂直连接线固定 0.8H = 0.4 in
LINE_WEIGHT_PT = 0.003333333333333333  # 全局统一线宽（0.24pt）

# ── 三列布局坐标 ─────────────────────────────
CX = PAGE_W / 2.0  # 主干中列
X_L = 2.2          # "是"分支左列
X_R = 6.0          # "否"分支右列

# 节点 Y 坐标（自上而下，间距 0.5+0.4=0.9）
Y_START       = 10.2
Y_SUBMIT      = Y_START - NODE_H - CONN_LEN      # 9.3
Y_STOCK_CHECK = Y_SUBMIT - NODE_H - CONN_LEN      # 8.4
Y_DECISION    = Y_STOCK_CHECK - NODE_H - CONN_LEN # 7.5
Y_BRANCH_L    = Y_DECISION - DECISION_H/2 - CONN_LEN  # "是"分支首节点（支付）y = 6.6
Y_BRANCH_R    = Y_BRANCH_L                            # "否"分支首节点（通知缺货）同 Y
Y_PAY2SHIP    = Y_BRANCH_L - NODE_H - CONN_LEN    # 发货 y = 5.7
Y_NOTIFY2END  = Y_BRANCH_R - NODE_H - CONN_LEN    # 通知缺货后的"结束" y = 5.7
Y_SHIP2END    = Y_PAY2SHIP - NODE_H - CONN_LEN    # 发货后的"结束" y = 4.8


def _txt_block(w, h):
    """统一文字 0 留白（文字占满整个框 1.0W × 1.0H），居中（对齐论文模板）"""
    return (
        f'<Cell N="TxtPinX" V="{w/2}" F="Width*0.5"/>'
        f'<Cell N="TxtPinY" V="{h/2}" F="Height*0.5"/>'
        f'<Cell N="TxtWidth" V="{w}" F="Width*1.0"/>'
        f'<Cell N="TxtHeight" V="{h}" F="Height*1.0"/>'
        f'<Cell N="TxtLocPinX" V="{w/2}" F="TxtWidth*0.5"/>'
        f'<Cell N="TxtLocPinY" V="{h/2}" F="TxtHeight*0.5"/>'
    )


def proc_shape(sid, cx, cy, w, h, text, name="Process"):
    """流程方框：白底黑边 0.24pt，10pt 居中（Process / 起止复用）"""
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
    """判断节点（菱形，10pt 居中，0.24pt 边框）"""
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
    """透明文字标签：NoFill=1 + NoLine=1（v1.4.0 规范：标签对线段零遮挡）"""
    geo = (
        '<Section N="Geometry" IX="0">'
        '<Cell N="NoFill" V="1"/><Cell N="NoLine" V="1"/>'  # 关键：完全透明，零遮挡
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
        '<Section N="Character"><Row IX="0">'
        '<Cell N="Font" V="Times New Roman"/>'
        f'<Cell N="Size" V="{10/72}" U="PT"/>'
        '<Cell N="AsianFont" V="SimSun"/>'
        '<Cell N="ComplexScriptFont" V="Times New Roman"/>'
        '</Row></Section>'
        '<Section N="Paragraph"><Row IX="0">'
        '<Cell N="HorzAlign" V="1"/>'
        '<Cell N="VerticalAlign" V="1"/>'
        '</Row></Section>'
        f'{geo}'
        f'<Text><cp IX="0"/>{text}</Text></Shape>'
    )


def connector_shape(sid, x1, y1, x2, y2, name="Dynamic connector", dashed=False):
    """直线连接器，EndArrow=4 标准三角，dashed=True 时 LinePattern=2 虚线"""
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


def build_page1():
    s = []
    sid = 1

    # ── 节点 ──────────────────────────────
    # 主干（中列）
    s.append(proc_shape(sid, CX, Y_START, NODE_W, NODE_H, "开始"));         sid += 1
    s.append(proc_shape(sid, CX, Y_SUBMIT, NODE_W, NODE_H, "提交订单"));    sid += 1
    s.append(proc_shape(sid, CX, Y_STOCK_CHECK, NODE_W, NODE_H, "库存检查")); sid += 1
    s.append(decision_shape(sid, CX, Y_DECISION, DECISION_W, DECISION_H, "库存是否充足")); sid += 1
    # "是" 分支（左列）：支付 → 发货 → 结束
    s.append(proc_shape(sid, X_L, Y_BRANCH_L, NODE_W, NODE_H, "支付"));      sid += 1
    s.append(proc_shape(sid, X_L, Y_PAY2SHIP, NODE_W, NODE_H, "发货"));      sid += 1
    s.append(proc_shape(sid, X_L, Y_SHIP2END, NODE_W, NODE_H, "结束"));      sid += 1
    # "否" 分支（右列）：通知缺货 → 结束
    s.append(proc_shape(sid, X_R, Y_BRANCH_R, NODE_W, NODE_H, "通知缺货"));  sid += 1

    # ── 连线 ──────────────────────────────
    # 主干垂直：开始 → 提交订单 → 库存检查 → 判断
    s.append(connector_shape(sid, CX, Y_START - NODE_H/2, CX, Y_SUBMIT + NODE_H/2)); sid += 1
    s.append(connector_shape(sid, CX, Y_SUBMIT - NODE_H/2, CX, Y_STOCK_CHECK + NODE_H/2)); sid += 1
    s.append(connector_shape(sid, CX, Y_STOCK_CHECK - NODE_H/2, CX, Y_DECISION - DECISION_H/2)); sid += 1

    # "是" 分支：判断 → 支付 → 发货 → 结束（水平+垂直）
    s.append(connector_shape(sid, CX - DECISION_W/2, Y_DECISION, X_L + NODE_W/2, Y_BRANCH_L)); sid += 1
    s.append(connector_shape(sid, X_L, Y_BRANCH_L - NODE_H/2, X_L, Y_PAY2SHIP + NODE_H/2)); sid += 1
    s.append(connector_shape(sid, X_L, Y_PAY2SHIP - NODE_H/2, X_L, Y_SHIP2END + NODE_H/2)); sid += 1

    # "否" 分支：判断 → 通知缺货 → 结束（水平+垂直）
    s.append(connector_shape(sid, CX + DECISION_W/2, Y_DECISION, X_R - NODE_W/2, Y_BRANCH_R)); sid += 1
    s.append(connector_shape(sid, X_R, Y_BRANCH_R - NODE_H/2, X_R, Y_NOTIFY2END + NODE_H/2)); sid += 1

    # ── 分支文字标签（v1.4.0 透明标签） ─────
    # "是" 标签：判断 → 支付 连线下方（连线在 Y_DECISION 附近，斜下方）
    # 起点 (CX-DECISION_W/2, Y_DECISION) = (3.23, 7.5)
    # 终点 (X_L+NODE_W/2, Y_BRANCH_L) = (3.0, 6.6)
    # 标签放在连线中点偏下，与连线错开
    yes_mid_x = (CX - DECISION_W/2 + X_L + NODE_W/2) / 2
    yes_mid_y = (Y_DECISION + Y_BRANCH_L) / 2
    s.append(label_shape(sid, yes_mid_x + 0.15, yes_mid_y - 0.15, LABEL_W, LABEL_H, "是")); sid += 1
    # "否" 标签：判断 → 通知缺货 连线下方
    no_mid_x = (CX + DECISION_W/2 + X_R - NODE_W/2) / 2
    no_mid_y = (Y_DECISION + Y_BRANCH_R) / 2
    s.append(label_shape(sid, no_mid_x + 0.15, no_mid_y - 0.15, LABEL_W, LABEL_H, "否")); sid += 1

    # ── 标题 ──────────────────────────────
    TITLE_W, TITLE_H = 5.5, 0.4
    title_geo = (
        '<Section N="Geometry" IX="0">'
        '<Cell N="NoFill" V="1"/><Cell N="NoLine" V="1"/>'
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
        f'<Cell N="PinX" V="{PAGE_W/2}"/><Cell N="PinY" V="11.05"/>'
        f'<Cell N="Width" V="{TITLE_W}"/><Cell N="Height" V="{TITLE_H}"/>'
        f'<Cell N="LocPinX" V="{TITLE_W/2}" F="Width*0.5"/>'
        f'<Cell N="LocPinY" V="{TITLE_H/2}" F="Height*0.5"/>'
        + _txt_block(TITLE_W, TITLE_H) +
        '<Cell N="FillForegnd" V="#ffffff"/>'
        '<Cell N="LineColor" V="#ffffff"/>'
        '<Cell N="LineWeight" V="0" U="PT"/>'
        '<Section N="Character"><Row IX="0">'
        '<Cell N="Font" V="Times New Roman"/>'
        f'<Cell N="Size" V="{14/72}" U="PT"/>'
        '<Cell N="AsianFont" V="SimSun"/>'
        '<Cell N="ComplexScriptFont" V="Times New Roman"/>'
        '<Cell N="Style" V="1"/>'
        '</Row></Section>'
        '<Section N="Paragraph"><Row IX="0">'
        '<Cell N="HorzAlign" V="1"/>'
        '<Cell N="VerticalAlign" V="1"/>'
        '</Row></Section>'
        f'{title_geo}'
        f'<Text><cp IX="0"/>在线购物订单处理流程</Text></Shape>'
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