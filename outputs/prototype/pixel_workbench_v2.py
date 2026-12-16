"""像素改装台 v2：模块 = 托架（武器材质的框）+ 凹槽窗口 + 窗口里一个真实物品图。

和 v1 的区别：v1 是整块类型色 + 7px 符号；v2 的模块是“物品装进形状里”：
- 15 个物品都是单独画的像素图（瞄准镜、盾牌、炸弹……），不是色块。
- 形状只当托架：钢框 + 类型色细条，里面是暗色凹槽，物品放在凹槽里并带投影。
- 物品大小取形状的最大内切方块，大形状里的物品更大。
- 托架与武器之间照旧有铆钉、卡扣、托架，整体共用一条外轮廓和一个投影。
Unity 对应：物品图是 48x48 的 Texture2D，按内切方块缩放后逐像素画进窗口即可。
"""
import json
import os
import sys
from collections import deque

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype")
sys.path.insert(0, "/Users/vjayyi/WeChatProjects/mygame/outputs/balance")
import gsim_grid as G  # noqa: E402
from weapon_module_proto import pack  # noqa: E402

LAB = "/Users/vjayyi/WeChatProjects/mygame/unity/ProbabilityEdge/Assets/ProbabilityEdge/Resources/AssemblyLab/lab.json"
OUT = "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype/pixel_workbench_v2.png"
C, M, UP = 36, 10, 3
OUTSIDE, BASE = -1, -2
DARK = (11, 13, 19)
WHITE = (255, 255, 255)
STEEL_BASE = (122, 135, 153)
TYPE_COL = {"伤害": (201, 70, 61), "防御": (47, 111, 176), "能源": (201, 154, 30), "过牌": (46, 138, 88),
            "控制": (122, 79, 181), "状态": (23, 133, 127), "节奏": (197, 101, 42), "加速": (160, 82, 45),
            "回复": (200, 80, 127), "辅助": (95, 127, 150), "特殊": (123, 111, 154)}


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def mul(a, k):
    return tuple(max(0, min(255, int(v * k))) for v in a)


def ramp(base):
    return {"ol": mul(base, 0.2), "dk": mul(base, 0.55), "md": base, "lt": mix(base, WHITE, 0.3), "hi": mix(base, WHITE, 0.62)}


STEEL, GOLD, LEATHER = ramp(STEEL_BASE), ramp((201, 160, 60)), ramp((120, 78, 50))

# ---------------------------------------------------------------- 物品图（48x48，程序画的占位物品）
ST_L, ST_D = (170, 180, 195), (92, 100, 114)
RED, BLUE, CYAN, ORANGE, YELLOW, GREEN, BROWN, STONE, GOLDC = (
    (215, 70, 60), (70, 120, 200), (150, 225, 255), (240, 130, 40), (255, 225, 90), (100, 230, 150),
    (130, 90, 60), (125, 125, 115), (230, 190, 70))


def ic_pulse(d):
    d.line([(10, 40), (36, 12)], fill=CYAN, width=8)
    d.line([(10, 40), (36, 12)], fill=(235, 250, 255), width=3)
    d.line([(10, 32), (20, 42)], fill=GOLDC, width=5)
    d.polygon([(34, 4), (41, 4), (38, 10), (43, 10), (32, 21), (35, 13), (31, 13)], fill=YELLOW)


def ic_scope(d):
    d.rectangle([8, 18, 40, 30], fill=ST_D)
    d.rectangle([8, 18, 40, 22], fill=ST_L)
    d.rectangle([4, 15, 10, 33], fill=(60, 66, 80))
    d.ellipse([36, 13, 46, 35], fill=(40, 60, 110))
    d.ellipse([38, 17, 43, 24], fill=(150, 200, 255))
    d.rectangle([16, 30, 20, 38], fill=ST_D)
    d.rectangle([28, 30, 32, 38], fill=ST_D)
    d.rectangle([12, 38, 36, 41], fill=ST_L)
    d.line([(22, 18), (22, 30)], fill=(60, 66, 80), width=2)


def ic_claw(d):
    for x in (10, 20, 30):
        pts = [(x, 6), (x + 8, 24), (x + 6, 44)]
        d.line(pts, fill=RED, width=5, joint="curve")
        d.line(pts, fill=(255, 170, 150), width=2, joint="curve")


def ic_mag(d):
    d.polygon([(14, 16), (34, 16), (36, 44), (12, 44)], fill=ST_D)
    d.polygon([(14, 16), (20, 16), (18, 44), (12, 44)], fill=ST_L)
    for y in (24, 31, 38):
        d.line([(14, y), (35, y)], fill=(50, 56, 68), width=1)
    for x in (15, 23, 31):
        d.rectangle([x, 8, x + 6, 16], fill=GOLDC)
        d.polygon([(x, 8), (x + 3, 3), (x + 6, 8)], fill=(235, 235, 240))


def ic_shield(d):
    d.polygon([(24, 4), (42, 10), (40, 28), (24, 44), (8, 28), (6, 10)], fill=BLUE)
    d.polygon([(24, 4), (24, 44), (8, 28), (6, 10)], fill=(95, 150, 225))
    d.line([(24, 12), (24, 34)], fill=(235, 240, 250), width=3)
    d.line([(15, 20), (33, 20)], fill=(235, 240, 250), width=3)


def ic_ember(d):
    d.polygon([(24, 4), (36, 16), (32, 42), (16, 42), (12, 16)], fill=(200, 60, 40))
    d.polygon([(24, 4), (24, 42), (16, 42), (12, 16)], fill=(235, 100, 50))
    d.polygon([(24, 14), (30, 24), (27, 36), (21, 36), (18, 24)], fill=YELLOW)
    d.rectangle([39, 8, 41, 10], fill=ORANGE)
    d.rectangle([6, 22, 8, 24], fill=ORANGE)


def ic_tomb(d):
    d.polygon([(10, 44), (10, 16), (17, 6), (31, 6), (38, 16), (38, 44)], fill=STONE)
    d.polygon([(10, 44), (10, 16), (17, 6), (22, 6), (18, 44)], fill=(160, 160, 148))
    d.line([(28, 8), (24, 18), (30, 26)], fill=(70, 70, 64), width=2)
    d.line([(24, 22), (24, 36)], fill=GREEN, width=3)
    d.line([(18, 28), (30, 28)], fill=GREEN, width=3)
    d.ellipse([4, 38, 44, 48], fill=BROWN)


def ic_shot(d):
    d.rectangle([4, 20, 34, 30], fill=(70, 76, 90))
    d.rectangle([4, 20, 34, 23], fill=(130, 140, 155))
    d.rectangle([28, 15, 32, 20], fill=(70, 76, 90))
    d.rectangle([12, 30, 18, 40], fill=(70, 76, 90))
    d.polygon([(34, 25), (40, 16), (40, 22), (46, 25), (40, 28), (40, 34)], fill=YELLOW)


def ic_flag(d):
    d.line([(10, 4), (10, 44)], fill=BROWN, width=4)
    d.polygon([(12, 6), (42, 10), (34, 17), (42, 25), (12, 23)], fill=RED)
    d.polygon([(12, 6), (42, 10), (40, 13), (12, 13)], fill=(240, 110, 95))
    d.line([(16, 18), (34, 18)], fill=(250, 230, 200), width=2)


def ic_swords(d):
    for x2, y2 in ((8, 10), (24, 4), (40, 10)):
        d.line([(24, 42), (x2, y2)], fill=(190, 200, 215), width=5)
        d.line([(24, 42), (x2, y2)], fill=(240, 245, 255), width=2)
    d.rectangle([19, 34, 29, 38], fill=GOLDC)
    d.rectangle([22, 38, 26, 46], fill=BROWN)


def ic_bomb(d):
    d.ellipse([8, 16, 40, 46], fill=(45, 50, 62))
    d.ellipse([12, 20, 22, 30], fill=(95, 105, 125))
    d.rectangle([20, 10, 28, 17], fill=(90, 96, 110))
    d.line([(24, 10), (30, 7), (36, 7)], fill=(210, 180, 120), width=3)
    d.polygon([(38, 2), (40, 6), (45, 6), (41, 9), (43, 13), (38, 10), (34, 13), (36, 9), (32, 6), (37, 6)], fill=YELLOW)


def ic_notebook(d):
    d.rectangle([12, 6, 38, 44], fill=(125, 88, 60))
    d.rectangle([12, 6, 17, 44], fill=(95, 65, 45))
    for y in range(10, 42, 7):
        d.ellipse([9, y, 15, y + 4], fill=(225, 225, 230))
    d.rectangle([20, 12, 34, 38], fill=(235, 225, 200))
    for y in (18, 24, 30):
        d.line([(22, y), (32, y)], fill=(150, 140, 120), width=1)
    d.line([(30, 40), (43, 20)], fill=YELLOW, width=4)


def ic_fuse(d):
    pts = [(6, 44), (14, 34), (22, 38), (30, 26), (34, 20)]
    d.line(pts, fill=(205, 175, 120), width=4, joint="curve")
    d.polygon([(34, 20), (28, 12), (34, 4), (37, 12), (42, 8), (40, 18)], fill=ORANGE)
    d.polygon([(34, 18), (32, 12), (35, 8), (37, 13)], fill=YELLOW)


def ic_chain(d):
    d.ellipse([2, 16, 22, 32], outline=(165, 175, 190), width=4)
    d.ellipse([16, 6, 30, 42], outline=(135, 145, 160), width=4)
    d.ellipse([24, 16, 44, 32], outline=(165, 175, 190), width=4)
    d.line([(20, 20), (24, 14), (22, 24), (26, 30)], fill=CYAN, width=2)


def ic_triple(d):
    for x in (6, 19, 32):
        d.rectangle([x, 24, x + 9, 44], fill=GOLDC)
        d.rectangle([x, 24, x + 3, 44], fill=(250, 215, 120))
        d.polygon([(x, 24), (x + 4, 8), (x + 9, 24)], fill=(190, 200, 215))
        d.rectangle([x, 40, x + 9, 44], fill=(180, 140, 50))


ICONS = {"脉冲刃格": ic_pulse, "瞄准镜": ic_scope, "撕咬印": ic_claw, "快速装填": ic_mag, "格挡反击": ic_shield,
         "余烬": ic_ember, "墓土召回": ic_tomb, "点射强化": ic_shot, "战意": ic_flag, "连剑连携": ic_swords,
         "轰炸强化": ic_bomb, "战术速写": ic_notebook, "火种引信": ic_fuse, "连打连锁": ic_chain, "三连发": ic_triple}
_icon_cache = {}


def make_icon(name, size):
    key = (name, size)
    if key in _icon_cache:
        return _icon_cache[key]
    img = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
    ICONS[name](ImageDraw.Draw(img))
    alpha = img.split()[3].point(lambda v: 255 if v > 0 else 0)
    outline = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
    outline.paste((22, 24, 34, 255), mask=alpha.filter(ImageFilter.MaxFilter(5)))
    outline.alpha_composite(img)
    out = outline.resize((size, size), Image.BOX)
    r, g, b, a = out.split()
    out = Image.merge("RGBA", (r, g, b, a.point(lambda v: 255 if v > 110 else 0)))
    _icon_cache[key] = out
    return out


# ---------------------------------------------------------------- 渲染
def chassis_role(r, c):
    return "grip" if c <= 2 else ("guard" if c == 3 else "blade")


def render(weapon, placed, names, types):
    rows = max(r for r, _ in weapon) + 1
    cols = max(c for _, c in weapon) + 1
    W, H = cols * C + 2 * M, rows * C + 2 * M
    cell_owner = {cell: BASE for cell in weapon}
    for i, (_, cells) in enumerate(placed):
        for cell in cells:
            cell_owner[cell] = i
    owner = [[OUTSIDE] * W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            lx, ly = x - M, y - M
            if lx < 0 or ly < 0:
                continue
            cell = (ly // C, lx // C)
            if cell not in cell_owner:
                continue
            r, c = cell
            cut = False
            for dr in (-1, 1):
                for dc in (-1, 1):
                    if (r + dr, c) in weapon or (r, c + dc) in weapon:
                        continue
                    px_ = lx % C if dc < 0 else C - 1 - lx % C
                    py_ = ly % C if dr < 0 else C - 1 - ly % C
                    if px_ + py_ < (12 if (c == cols - 1 and dc > 0) else 4):
                        cut = True
            if not cut:
                owner[y][x] = cell_owner[cell]
    nb4 = ((1, 0), (-1, 0), (0, 1), (0, -1))

    def edge_out(x, y):
        return any(not (0 <= x + dx < W and 0 <= y + dy < H) or owner[y + dy][x + dx] == OUTSIDE for dx, dy in nb4)

    # 外缘 3px 保留武器本体（护手/握把/刃口）
    dout = [[-1] * W for _ in range(H)]
    q = deque()
    for y in range(H):
        for x in range(W):
            if owner[y][x] != OUTSIDE and edge_out(x, y):
                dout[y][x] = 1
                q.append((x, y))
    while q:
        x, y = q.popleft()
        if dout[y][x] >= 3:
            continue
        for dx, dy in nb4:
            nx, ny = x + dx, y + dy
            if 0 <= nx < W and 0 <= ny < H and owner[ny][nx] != OUTSIDE and dout[ny][nx] == -1:
                dout[ny][nx] = dout[y][x] + 1
                q.append((nx, ny))
    for y in range(H):
        for x in range(W):
            if owner[y][x] >= 0 and dout[y][x] != -1:
                owner[y][x] = BASE

    CAP = 90
    dist = [[-1] * W for _ in range(H)]
    q = deque()
    for y in range(H):
        for x in range(W):
            if owner[y][x] == OUTSIDE:
                continue
            for dx, dy in nb4:
                nx, ny = x + dx, y + dy
                if not (0 <= nx < W and 0 <= ny < H) or owner[ny][nx] != owner[y][x]:
                    dist[y][x] = 1
                    q.append((x, y))
                    break
    while q:
        x, y = q.popleft()
        if dist[y][x] >= CAP:
            continue
        for dx, dy in nb4:
            nx, ny = x + dx, y + dy
            if 0 <= nx < W and 0 <= ny < H and dist[ny][nx] == -1 and owner[ny][nx] == owner[y][x]:
                dist[ny][nx] = dist[y][x] + 1
                q.append((nx, ny))

    frames = [ramp(mix(STEEL_BASE, TYPE_COL.get(t, (123, 111, 154)), 0.42)) for t in types]
    img = Image.new("RGBA", (W, H), (20, 26, 40, 255))
    px = img.load()
    for y in range(H):
        for x in range(W):
            if owner[y][x] != OUTSIDE:
                sx, sy = x + 2, y + 3
                if 0 <= sx < W and 0 <= sy < H and owner[sy][sx] == OUTSIDE:
                    px[sx, sy] = (6, 8, 14, 255)

    for y in range(H):
        for x in range(W):
            o = owner[y][x]
            if o == OUTSIDE:
                continue
            lx, ly = x - M, y - M
            r, c = ly // C, lx // C
            d = dist[y][x]
            if o == BASE:
                role = chassis_role(r, c)
                if role == "grip":
                    R = LEATHER
                    col = R["dk"] if ((x + y) // 3) % 2 == 0 else R["md"]
                elif role == "guard":
                    R, col = GOLD, GOLD["md"]
                else:
                    R = STEEL
                    row = ly // C
                    col = R["lt"] if row == 1 else (R["md"] if row == 2 else mix(R["md"], R["dk"], 0.55))
                    if row == 2 and ly % C in (17, 18):
                        col = R["hi"]
                if d == 1:
                    col = DARK if edge_out(x, y) else R["ol"]
                elif d == 2:
                    if dist[y - 1][x] == 1 or dist[y][x - 1] == 1:
                        col = R["lt"]
                    elif dist[y + 1][x] == 1 or dist[y][x + 1] == 1:
                        col = R["dk"]
            else:
                R = frames[o]
                tc = TYPE_COL.get(types[o], (123, 111, 154))
                if d <= 3:      # 托架框
                    col = R["md"]
                    if d == 1:
                        col = R["ol"]
                    elif d == 2:
                        col = R["lt"] if (dist[y - 1][x] == 1 or dist[y][x - 1] == 1) else R["dk"]
                    else:
                        col = mix(R["md"], tc, 0.35)
                else:           # 凹槽窗口
                    wc = mul(mix((26, 30, 42), tc, 0.22), 1.0)
                    if d == 4:
                        col = (6, 8, 14) if (dist[y - 1][x] == 3 or dist[y][x - 1] == 3) else mix(wc, R["lt"], 0.28)
                    else:
                        col = mul(wc, 1.12) if (x + y) % 2 == 0 else wc
            px[x, y] = col + (255,)

    # 物品图：放在每个模块最大内切方块里，带投影
    for i, (name, cells) in enumerate(placed):
        pts = [(x, y) for y in range(H) for x in range(W) if owner[y][x] == i]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        best = max(pts, key=lambda p: (dist[p[1]][p[0]], -((p[0] - cx) ** 2 + (p[1] - cy) ** 2)))
        dmax = dist[best[1]][best[0]]
        s = max(10, min(60, 2 * (dmax - 4)))
        ic = make_icon(name, s)
        ox, oy = best[0] - s // 2, best[1] - s // 2
        ip = ic.load()
        for sh, tint in ((1, True), (0, False)):
            for yy in range(s):
                for xx in range(s):
                    r_, g_, b_, a_ = ip[xx, yy]
                    if a_ == 0:
                        continue
                    X, Y = ox + xx + sh, oy + yy + sh
                    if 0 <= X < W and 0 <= Y < H and owner[Y][X] == i and dist[Y][X] >= 4:
                        px[X, Y] = ((3, 4, 8, 255) if tint else (r_, g_, b_, 255))

    # 铆钉（模块凸角）
    for i, (_, cells) in enumerate(placed):
        cs = set(cells)
        R = frames[i]
        for (r, c) in cells:
            for dr in (-1, 1):
                for dc in (-1, 1):
                    if (r + dr, c) in cs or (r, c + dc) in cs:
                        continue
                    x0 = M + c * C + (3 if dc < 0 else C - 5)
                    y0 = M + r * C + (3 if dr < 0 else C - 5)
                    if all(owner[y0 + b][x0 + a] == i for a in (0, 1) for b in (0, 1)):
                        px[x0, y0], px[x0 + 1, y0] = R["hi"] + (255,), R["lt"] + (255,)
                        px[x0, y0 + 1], px[x0 + 1, y0 + 1] = R["md"] + (255,), R["ol"] + (255,)

    # 卡扣 / 托架
    edges = {}
    for (r, c), a in cell_owner.items():
        for dr, dc in ((0, 1), (1, 0)):
            b = cell_owner.get((r + dr, c + dc))
            if b is None or b == a:
                continue
            edges.setdefault((min(a, b), max(a, b)), []).append((r, c, dr, dc))
    for (a, b), lst in edges.items():
        r, c, dr, dc = lst[len(lst) // 2]
        fill = STEEL["lt"] if (a >= 0 and b >= 0) else STEEL["dk"]
        if dc == 1:
            X, Y = M + (c + 1) * C, M + r * C + C // 2
            box = (X - 2, Y - 4, X + 1, Y + 3)
        else:
            X, Y = M + c * C + C // 2, M + (r + 1) * C
            box = (X - 4, Y - 2, X + 3, Y + 1)
        for yy in range(box[1], box[3] + 1):
            for xx in range(box[0], box[2] + 1):
                e = xx in (box[0], box[2]) or yy in (box[1], box[3])
                px[xx, yy] = (DARK if e else fill) + (255,)
        px[(box[0] + box[2]) // 2, (box[1] + box[3]) // 2] = STEEL["hi"] + (255,)
    return img


def font(sz):
    for p in ("/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/STHeiti Medium.ttc"):
        if os.path.exists(p):
            return ImageFont.truetype(p, sz)
    return None


def gallery(mods):
    cell = 120
    cols = 5
    rows = (len(mods) + cols - 1) // cols
    g = Image.new("RGB", (cols * cell, rows * cell + 36), (20, 26, 40))
    dr = ImageDraw.Draw(g)
    dr.text((10, 6), "物品图（15 个，程序画的占位）", fill=(230, 235, 245), font=font(20))
    f = font(15)
    for k, m in enumerate(mods):
        ic = make_icon(m["name"], 48).resize((72, 72), Image.NEAREST)
        x, y = (k % cols) * cell + 24, (k // cols) * cell + 40
        g.paste(ic, (x, y), ic)
        dr.text((x - 6, y + 76), m["name"], fill=(200, 210, 225), font=f)
    return g


def main():
    data = json.load(open(LAB, encoding="utf-8"))
    weapon = {tuple(map(int, t.split(","))) for t in data["weapon"]["cells"].split()}
    mods = data["modules"]
    ordered = sorted(mods, key=lambda m: (m["size"], m["id"]))
    sol = pack(weapon, [(m["name"], len(m["cells"].split()), G.ORI[m["shape"]]) for m in ordered])
    by = {m["name"]: m for m in mods}
    names = [n for n, _ in sol]
    types = [by[n]["type"] for n in names]
    im = render(weapon, sol, names, types)
    big = im.resize((im.width * UP, im.height * UP), Image.NEAREST).convert("RGB")
    gal = gallery(mods)
    title_h = 36
    sheet = Image.new("RGB", (max(big.width, gal.width), gal.height + title_h + big.height), (20, 26, 40))
    sheet.paste(gal, (0, 0))
    ImageDraw.Draw(sheet).text((10, gal.height + 6), "装入 %d 个模块，占 %d/%d 格" % (
        len(sol), sum(len(c) for _, c in sol), len(weapon)), fill=(230, 235, 245), font=font(20))
    sheet.paste(big, (0, gal.height + title_h))
    sheet.save(OUT)
    print("saved", OUT, sheet.size, names)


if __name__ == "__main__":
    main()
