import zipfile, re

with zipfile.ZipFile(r'C:\Users\27031\Desktop\用户登录认证流程图.vsdx', 'r') as z:
    xml = z.read('visio/pages/page1.xml').decode('utf-8')

# 提取所有 shape
shapes = re.findall(
    r'<Shape ID="(\d+)"[^>]*Name="([^"]*)"[^>]*Type="([^"]*)">(.*?)</Shape>',
    xml, re.DOTALL
)
print(f"{'ID':>3}  {'Name':18}  {'Type':10}  {'PinX':>6}  {'PinY':>6}  {'Width':>5}  {'Height':>5}  bbox")
for sid, name, typ, body in shapes:
    pinx = re.search(r'Cell N="PinX" V="([^"]+)"', body)
    piny = re.search(r'Cell N="PinY" V="([^"]+)"', body)
    w = re.search(r'Cell N="Width" V="([^"]+)"', body)
    h = re.search(r'Cell N="Height" V="([^"]+)"', body)
    px = float(pinx.group(1)) if pinx else 0
    py = float(piny.group(1)) if piny else 0
    wd = float(w.group(1)) if w else 0
    hd = float(h.group(1)) if h else 0
    x1, x2 = px - wd/2, px + wd/2
    y1, y2 = py - hd/2, py + hd/2
    print(f"{sid:>3}  {name:18}  {typ:10}  {px:6.3f}  {py:6.3f}  {wd:5.2f}  {hd:5.2f}  [{x1:.2f},{y1:.2f}]→[{x2:.2f},{y2:.2f}]")