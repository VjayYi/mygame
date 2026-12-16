"""粗略融合预览：剑底图 + 贪心自动拼出的模块 -> 按格子掩码裁剪 -> 合成一张图。

只用于看效果，逻辑对应 Unity 里的做法：每个模块的图按其格子 mask 裁剪，
相邻格子之间画拼缝（模块之间深线，模块与底板之间边线）。
"""
import json
import math
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype")
sys.path.insert(0, "/Users/vjayyi/WeChatProjects/mygame/outputs/balance")
import build_sword_lab as B  # noqa: E402
import gsim_grid as G  # noqa: E402

CUT = "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype/modules_cut"
OUT = "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype/fusion_preview.png"

poly = B.sword_polygon()
lat = B.lattice(poly)
S, O, U, V = lat["S"], lat["O"], lat["u"], lat["v"]
cells = {(c["i"], c["j"]) for c in lat["cells"]}
anchors = sorted(cells)


def pt(i, j):
    return (O[0] + i * S * U[0] + j * S * V[0], O[1] + i * S * U[1] + j * S * V[1])


def quad(i, j):
    return [pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)]


# 贪心自动拼：大模块优先，取第一个能放的朝向与位置
owner = {}
placed = {}
mods = json.load(open(B.LAB, encoding="utf-8"))["modules"]
for m in sorted(mods, key=lambda x: (-x["size"], x["id"])):
    done = False
    for ori in G.ORI[m["shape"]]:
        for a in anchors:
            di, dj = a[0] - ori[0][0], a[1] - ori[0][1]
            absc = [(r + di, c + dj) for r, c in ori]
            if all(x in cells and x not in owner for x in absc):
                for x in absc:
                    owner[x] = m["id"]
                placed[m["id"]] = (m["name"], absc)
                done = True
                break
        if done:
            break

base = Image.open(B.IMG).convert("RGBA")
W, H = base.size
out = base.copy()
sword_axis = math.degrees(math.atan2(U[1], U[0]))

# 每个模块：按格子 mask 裁剪图标，贴到格子质心
for mid, (name, absc) in placed.items():
    icon = Image.open(os.path.join(CUT, name + ".png")).convert("RGBA")
    centers = [pt(i + 0.5, j + 0.5) for i, j in absc]
    cx = sum(p[0] for p in centers) / len(centers)
    cy = sum(p[1] for p in centers) / len(centers)
    radius = max(math.hypot(p[0] - cx, p[1] - cy) for p in centers)
    side = int(2 * radius * 1.35 + S)
    icon.thumbnail((side, side))

    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    for i, j in absc:
        d.polygon(quad(i, j), fill=255)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ox = int(cx - icon.width / 2)
    oy = int(cy - icon.height / 2)
    layer.paste(icon, (ox, oy), icon)
    # 掩码与图标 alpha 相乘：格子外的图案被裁掉
    a = Image.composite(layer.split()[3], Image.new("L", (W, H), 0), mask)
    layer.putalpha(a)
    out = Image.alpha_composite(out, layer)

# 拼缝：相邻格子归属不同则画线（模块之间深线；模块与底板之间淡线）
seam = ImageDraw.Draw(out)
for (i, j), oid in owner.items():
    for ni, nj, (p, q) in (
        (i, j + 1, (pt(i, j + 1), pt(i + 1, j + 1))),
        (i + 1, j, (pt(i + 1, j), pt(i + 1, j + 1))),
    ):
        if (ni, nj) not in cells:
            continue
        other = owner.get((ni, nj))
        if other == oid:
            continue
        col = (10, 12, 18, 230) if other is not None else (240, 242, 246, 200)
        seam.line([p, q], fill=col, width=3)

out.convert("RGB").save(OUT)
print("placed", len(placed), "of", len(mods), "->", OUT)
print("unplaced:", [m["name"] for m in mods if m["id"] not in placed])
