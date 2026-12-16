"""生成“剑底图 × 格子 × 模块占位图”交互原型（单个 HTML，图片内嵌，离线可开）。

- 底图：剑的插画（内嵌 base64，避免 canvas 被污染，才能导出合成图）。
- 格子：沿剑身方向的旋转格子，中心线 + 半宽描出剑轮廓，只保留中心落在轮廓内的格子。
- 模块：读取 Unity 工程里 lab.json 的 15 个模块（形状、类型、名称）；占位图由 JS 程序绘制。
- 保存：把底图 + 已装模块按格子合成为一张 PNG，并在页面下方显示、可下载。
"""
import base64
import json
import math
import os

IMG = "/Users/vjayyi/.workbuddy/clipboard-images/clipboard-2026-11-19T02-18-46-121Z-218df37f.jpg"
LAB = "/Users/vjayyi/WeChatProjects/mygame/unity/ProbabilityEdge/Assets/ProbabilityEdge/Resources/AssemblyLab/lab.json"
OUT = "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype/sword_lab.html"
TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sword_lab_template.html")

S = 24.0  # 格子边长（图片像素）；剑身很窄，太大的格子会让剑身上没有可装位置

# 剑的中心线：(x, y, 半宽)，从剑柄末端到剑尖。坐标对应 947x838 插画。
CENTER = [
    (60, 835, 16), (150, 745, 17), (250, 640, 20), (300, 590, 26), (340, 545, 40),
    (380, 500, 44), (430, 445, 40), (500, 380, 30), (600, 280, 26), (700, 185, 24),
    (800, 95, 16), (870, 25, 8), (890, 8, 4),
]


def sword_polygon():
    pts = []
    n = len(CENTER)
    for k, (x, y, hw) in enumerate(CENTER):
        a = CENTER[max(0, k - 1)]
        b = CENTER[min(n - 1, k + 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        L = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / L, tx / L
        pts.append((x + nx * hw, y + ny * hw, x - nx * hw, y - ny * hw))
    left = [(p[0], p[1]) for p in pts]
    right = [(p[2], p[3]) for p in reversed(pts)]
    return left + right


def point_in_poly(x, y, poly):
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def lattice(poly):
    ox, oy = CENTER[0][0], CENTER[0][1]
    ex, ey = CENTER[-1][0], CENTER[-1][1]
    L = math.hypot(ex - ox, ey - oy)
    u = ((ex - ox) / L, (ey - oy) / L)
    v = (-u[1], u[0])

    def pt(i, j):
        return (ox + i * S * u[0] + j * S * v[0], oy + i * S * u[1] + j * S * v[1])

    cells = []
    for i in range(-2, int(L / S) + 3):
        for j in range(-8, 9):
            cx, cy = pt(i + 0.5, j + 0.5)
            if point_in_poly(cx, cy, poly):
                q = [pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)]
                cells.append({"i": i, "j": j, "c": [round(cx, 1), round(cy, 1)],
                              "q": [[round(a, 1), round(b, 1)] for a, b in q]})
    return {"S": S, "O": [ox, oy], "u": [u[0], u[1]], "v": [v[0], v[1]], "cells": cells}


def modules():
    data = json.load(open(LAB, encoding="utf-8"))
    return [{"id": m["id"], "name": m["name"], "type": m["type"], "size": m["size"],
             "shape": m["shape"], "cells": m["cells"]} for m in data["modules"]]


def main():
    poly = sword_polygon()
    lat = lattice(poly)
    lat["sword"] = [[round(x, 1), round(y, 1)] for x, y in poly]
    data = {"lattice": lat, "modules": modules()}
    img_b64 = base64.b64encode(open(IMG, "rb").read()).decode("ascii")
    tpl = open(TEMPLATE, encoding="utf-8").read()
    html = tpl.replace("__DATA__", json.dumps(data, ensure_ascii=False)).replace("__IMG__", "data:image/jpeg;base64," + img_b64)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(html)
    print("cells", len(lat["cells"]), "modules", len(data["modules"]), "written", OUT)


if __name__ == "__main__":
    main()
