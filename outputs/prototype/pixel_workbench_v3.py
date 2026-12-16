"""像素改装台 v3：按“四邻居类型”逐格处理（= autotile 规则），模块之间、模块与武器之间真正相融。

每个模块格子的四条边各有类型：
  SAME   同一模块  -> 不画框，内部连成整片，管线直接连通
  MODULE 别的模块  -> 不画双层框；一道共享焊缝 + 两侧窗口颜色渐变 + 一根桥接管线（每对模块一处）
  BASE   武器本体  -> 框带武器本段材质（握把皮革 / 护手金 / 剑身钢），一根线缆接进武器（每个模块一处）
  OUT    武器外   -> 武器外缘保留 3px 本体材质，整体共一条外轮廓
物品窗口底纹沿形状长边走；管线沿格子中心连成骨架；剑身中脊的高光会透过窗口延续。
这套规则每条都是“看四邻居决定画法”，Unity 里可原样做成逐像素着色，或做成美术手绘的 16/47 块拼块表。
"""
import json
import os
import sys
from collections import deque

from PIL import Image, ImageDraw

sys.path.insert(0, "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype")
sys.path.insert(0, "/Users/vjayyi/WeChatProjects/mygame/outputs/balance")
import gsim_grid as G  # noqa: E402
import pixel_workbench_v2 as V2  # noqa: E402
from pixel_workbench_v2 import (BASE, C, DARK, GOLD, LEATHER, M, OUTSIDE, STEEL, STEEL_BASE, TYPE_COL, WHITE,  # noqa: E402
                                font, make_icon, mix, mul, ramp)
from weapon_module_proto import pack  # noqa: E402

LAB = V2.LAB
OUT = "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype/pixel_workbench_v3.png"
NB4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
INK = (4, 5, 10)


def role_of(c):
    return "grip" if c <= 2 else ("guard" if c == 3 else "blade")


def render(weapon, placed, names, types):
    rows = max(r for r, _ in weapon) + 1
    cols = max(c for _, c in weapon) + 1
    W, H = cols * C + 2 * M, rows * C + 2 * M
    cell_owner = {cell: BASE for cell in weapon}
    for i, (_, cells) in enumerate(placed):
        for cell in cells:
            cell_owner[cell] = i

    # ---- 像素归属图（轮廓凸角切角，剑尖更尖）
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

    def touches_out(x, y):
        return any(owner[y + dy][x + dx] == OUTSIDE for dx, dy in NB4)

    # 外缘 3px 还给武器本体
    dout = [[-1] * W for _ in range(H)]
    q = deque()
    for y in range(H):
        for x in range(W):
            if owner[y][x] != OUTSIDE and touches_out(x, y):
                dout[y][x] = 1
                q.append((x, y))
    while q:
        x, y = q.popleft()
        if dout[y][x] >= 3:
            continue
        for dx, dy in NB4:
            nx, ny = x + dx, y + dy
            if owner[ny][nx] != OUTSIDE and dout[ny][nx] == -1:
                dout[ny][nx] = dout[y][x] + 1
                q.append((nx, ny))
    for y in range(H):
        for x in range(W):
            if owner[y][x] >= 0 and dout[y][x] != -1:
                owner[y][x] = BASE

    CAP = 90

    def field(seed_fn):
        """通用距离场：seed_fn(x,y)->邻居归属或 None；返回 (dist, foreign)。"""
        dist = [[-1] * W for _ in range(H)]
        foreign = [[None] * W for _ in range(H)]
        q = deque()
        for y in range(H):
            for x in range(W):
                if owner[y][x] == OUTSIDE:
                    continue
                f = seed_fn(x, y)
                if f is not None:
                    dist[y][x] = 1
                    foreign[y][x] = f
                    q.append((x, y))
        while q:
            x, y = q.popleft()
            if dist[y][x] >= CAP:
                continue
            for dx, dy in NB4:
                nx, ny = x + dx, y + dy
                if dist[ny][nx] == -1 and owner[ny][nx] == owner[y][x]:
                    dist[ny][nx] = dist[y][x] + 1
                    foreign[ny][nx] = foreign[y][x]
                    q.append((nx, ny))
        return dist, foreign

    def seed_any(x, y):
        for dx, dy in NB4:
            if owner[y + dy][x + dx] != owner[y][x]:
                return owner[y + dy][x + dx]
        return None

    def seed_frame(x, y):
        # 只有武器本体 / 武器外的邻居才产生“框”；模块之间不产生框
        if owner[y][x] < 0:
            return None
        for dx, dy in NB4:
            if owner[y + dy][x + dx] in (BASE, OUTSIDE):
                return owner[y + dy][x + dx]
        return None

    d_any, foreign = field(seed_any)
    d_fr, _ = field(seed_frame)
    BIG = 999

    def dfr(x, y):
        return BIG if d_fr[y][x] == -1 else d_fr[y][x]

    tc_of = [TYPE_COL.get(t, (123, 111, 154)) for t in types]
    frames = [ramp(mix(STEEL_BASE, tc, 0.42)) for tc in tc_of]
    win_col = [mix((26, 30, 42), tc, 0.24) for tc in tc_of]

    # 每个模块的长边方向（用于窗口底纹）
    horiz = []
    for _, cells in placed:
        rs = [r for r, _ in cells]
        cs = [c for _, c in cells]
        horiz.append((max(cs) - min(cs)) >= (max(rs) - min(rs)))

    img = Image.new("RGBA", (W, H), (20, 26, 40, 255))
    px = img.load()
    for y in range(H):
        for x in range(W):
            if owner[y][x] != OUTSIDE:
                sx, sy = x + 2, y + 3
                if 0 <= sx < W and 0 <= sy < H and owner[sy][sx] == OUTSIDE:
                    px[sx, sy] = (6, 8, 14, 255)

    # ---- 逐像素着色
    for y in range(H):
        for x in range(W):
            o = owner[y][x]
            if o == OUTSIDE:
                continue
            lx, ly = x - M, y - M
            r, c = ly // C, lx // C
            if o == BASE:
                role = role_of(c)
                if role == "grip":
                    R = LEATHER
                    col = R["dk"] if ((x + y) // 3) % 2 == 0 else R["md"]
                elif role == "guard":
                    R, col = GOLD, GOLD["md"]
                else:
                    R = STEEL
                    col = R["lt"] if r == 1 else (R["md"] if r == 2 else mix(R["md"], R["dk"], 0.55))
                    if r == 2 and ly % C in (17, 18):
                        col = R["hi"]
                d = d_any[y][x]
                if d == 1:
                    col = DARK if touches_out(x, y) else R["ol"]
                elif d == 2:
                    if d_any[y - 1][x] == 1 or d_any[y][x - 1] == 1:
                        col = R["lt"]
                    elif d_any[y + 1][x] == 1 or d_any[y][x + 1] == 1:
                        col = R["dk"]
                px[x, y] = col + (255,)
                continue

            # ---- 模块像素
            R = frames[o]
            f = dfr(x, y)
            if f <= 3:                               # 框：只存在于武器本体 / 武器外一侧
                role = role_of(c)
                base_frame = R["md"]
                if role == "grip":
                    base_frame = mix(base_frame, LEATHER["md"], 0.45)
                elif role == "guard":
                    base_frame = mix(base_frame, GOLD["md"], 0.5)
                if f == 1:
                    col = R["ol"]
                elif f == 2:
                    col = R["lt"] if (dfr(x, y - 1) == 1 or dfr(x - 1, y) == 1) else R["dk"]
                else:
                    col = mix(base_frame, tc_of[o], 0.3)
                px[x, y] = col + (255,)
                continue

            # 窗口：沿长边的底纹
            wc = win_col[o]
            stripe = (y // 3 if horiz[o] else x // 3) % 2
            col = mul(wc, 1.12) if stripe == 0 else wc
            # 剑身中脊透过窗口延续
            if r == 2 and c >= 4 and ly % C in (17, 18):
                col = mix(col, STEEL["hi"], 0.2)
            # 模块之间：焊缝 + 渐变相融
            fo = foreign[y][x]
            d = d_any[y][x]
            if fo is not None and fo >= 0:
                if d == 1:
                    col = INK
                elif d == 2:
                    col = mix(col, STEEL["lt"], 0.55) if (d_any[y - 1][x] == 1 or d_any[y][x - 1] == 1) else mul(col, 0.55)
                elif d <= 8:
                    col = mix(col, win_col[fo], 0.5 * (1 - (d - 3) / 6.0))
            px[x, y] = col + (255,)

    # ---- 管线骨架：沿模块格子中心连成一片，跨模块只在每对模块一处桥接，每个模块一处接进武器
    dr_ = ImageDraw.Draw(img)

    def pipe(p, q, tc, width=7):
        dr_.line([p, q], fill=INK, width=width)
        dr_.line([p, q], fill=mul(tc, 0.5), width=width - 2)
        dr_.line([p, q], fill=mix(tc, WHITE, 0.15), width=width - 4)
        dr_.line([p, q], fill=mix(tc, WHITE, 0.7), width=1)

    def ctr(r, c):
        return (M + c * C + C // 2, M + r * C + C // 2)

    def mid(r, c, dr, dc):
        return (M + c * C + C // 2 + dc * C // 2, M + r * C + C // 2 + dr * C // 2)

    pair_edges, port_edges = {}, {}
    for (r, c), a in cell_owner.items():
        if a < 0:
            continue
        for dr, dc in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            b = cell_owner.get((r + dr, c + dc))
            if b is None:
                continue
            if b == a and (dr, dc) in ((0, 1), (1, 0)):
                pipe(ctr(r, c), ctr(r + dr, c + dc), tc_of[a])
            elif b >= 0 and b != a:
                pair_edges.setdefault((min(a, b), max(a, b)), []).append((a, r, c, dr, dc))
            elif b == BASE:
                port_edges.setdefault(a, []).append((r, c, dr, dc))
    nodes = []
    for (pa, pb), lst in pair_edges.items():
        # 取这一对模块的“中位”共享边：两侧各画半根管线，接点处一个节点
        sel = [e for e in lst if e[0] == pa]
        a, r, c, dr, dc = sel[len(sel) // 2]
        b = cell_owner[(r + dr, c + dc)]
        m = mid(r, c, dr, dc)
        pipe(ctr(r, c), m, tc_of[a])
        pipe(m, ctr(r + dr, c + dc), tc_of[b])
        nodes.append((m, tc_of[a], tc_of[b]))
    ports = []
    for a, lst in port_edges.items():
        r, c, dr, dc = lst[len(lst) // 2]
        ports.append((a, ctr(r, c), mid(r, c, dr, dc), (dc, dr), (r, c)))

    # ---- 物品图：放在每个模块最大内切方块里（尽量大），带投影
    for i, (name, cells) in enumerate(placed):
        pts = [(x, y) for y in range(H) for x in range(W) if owner[y][x] == i]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        best = max(pts, key=lambda p: (d_any[p[1]][p[0]], -((p[0] - cx) ** 2 + (p[1] - cy) ** 2)))
        s = max(10, min(62, 2 * (d_any[best[1]][best[0]] - 4)))
        ic = make_icon(name, s)
        ox, oy = best[0] - s // 2, best[1] - s // 2
        ip = ic.load()
        for sh, shadow in ((1, True), (0, False)):
            for yy in range(s):
                for xx in range(s):
                    r_, g_, b_, a_ = ip[xx, yy]
                    if a_ == 0:
                        continue
                    X, Y = ox + xx + sh, oy + yy + sh
                    if owner[Y][X] == i and dfr(X, Y) > 3:
                        px[X, Y] = ((3, 4, 8, 255) if shadow else (r_, g_, b_, 255))

    # ---- 节点 / 接口：模块之间的节点；模块接进武器的线缆与卡口
    for (m, ca, cb) in nodes:
        x0, y0 = m[0] - 3, m[1] - 3
        for yy in range(7):
            for xx in range(7):
                edge = xx in (0, 6) or yy in (0, 6)
                col = INK if edge else (mix(ca, cb, 0.5) if (xx, yy) != (3, 3) else WHITE)
                if not edge and xx + yy < 5:
                    col = mix(col, WHITE, 0.3)
                px[x0 + xx, y0 + yy] = col + (255,)
    for a, c0, e, (ddx, ddy), (r, c) in ports:
        x2, y2 = e[0] + ddx * 12, e[1] + ddy * 12
        dr_.line([e, (x2, y2)], fill=INK, width=7)
        dr_.line([e, (x2, y2)], fill=STEEL["dk"], width=5)
        dr_.line([e, (x2, y2)], fill=STEEL["lt"], width=1)
        dr_.ellipse([x2 - 3, y2 - 3, x2 + 3, y2 + 3], fill=GOLD["md"], outline=INK)
        px[x2, y2] = WHITE + (255,)
        # 框上的卡口
        x0, y0 = e[0] - 3, e[1] - 3
        for yy in range(7):
            for xx in range(7):
                edge = xx in (0, 6) or yy in (0, 6)
                px[x0 + xx, y0 + yy] = (INK if edge else STEEL["lt"]) + (255,)

    # ---- 铆钉（模块凸角，落在框上）
    for i, (_, cells) in enumerate(placed):
        cs = set(cells)
        R = frames[i]
        for (r, c) in cells:
            for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
                if cell_owner.get((r + dr, c)) == BASE or cell_owner.get((r, c + dc)) == BASE:
                    x0 = M + c * C + (3 if dc < 0 else C - 5)
                    y0 = M + r * C + (3 if dr < 0 else C - 5)
                    if (r + dr, c) in cs or (r, c + dc) in cs:
                        continue
                    if all(owner[y0 + b][x0 + a] == i for a in (0, 1) for b in (0, 1)):
                        px[x0, y0], px[x0 + 1, y0] = R["hi"] + (255,), R["lt"] + (255,)
                        px[x0, y0 + 1], px[x0 + 1, y0 + 1] = R["md"] + (255,), R["ol"] + (255,)

    seams = []
    for (pa, pb), _l in pair_edges.items():
        seams.append(nodes[len(seams)][0])
    return img, seams


def main():
    data = json.load(open(LAB, encoding="utf-8"))
    weapon = {tuple(map(int, t.split(","))) for t in data["weapon"]["cells"].split()}
    mods = data["modules"]
    ordered = sorted(mods, key=lambda m: (m["size"], m["id"]))
    sol = pack(weapon, [(m["name"], len(m["cells"].split()), G.ORI[m["shape"]]) for m in ordered])
    by = {m["name"]: m for m in mods}
    names = [n for n, _ in sol]
    types = [by[n]["type"] for n in names]

    new, seams = render(weapon, sol, names, types)
    old = V2.render(weapon, sol, names, types)
    UP = 3
    big = new.resize((new.width * UP, new.height * UP), Image.NEAREST).convert("RGB")

    # 放大对比：同一处接缝，v2（旧）与 v3（新）
    zoom_w, zoom_h, Z = 150, 110, 4
    crops = []
    centre = seams[0] if seams else (new.width // 2, new.height // 2)
    box = (max(0, centre[0] - zoom_w // 2), max(0, centre[1] - zoom_h // 2))
    box = (box[0], box[1], min(new.width, box[0] + zoom_w), min(new.height, box[1] + zoom_h))
    for im in (old, new):
        crops.append(im.crop(box).resize(((box[2] - box[0]) * Z, (box[3] - box[1]) * Z), Image.NEAREST).convert("RGB"))

    f_big, f_small = font(22), font(18)
    title_h = 36
    sheet_w = max(big.width, crops[0].width * 2 + 30)
    sheet = Image.new("RGB", (sheet_w, title_h + big.height + title_h + crops[0].height + 12), (20, 26, 40))
    d = ImageDraw.Draw(sheet)
    d.text((10, 6), "v3：按四邻居类型逐格处理（装入 %d 个模块，占 %d/%d 格）" % (
        len(sol), sum(len(c) for _, c in sol), len(weapon)), fill=(230, 235, 245), font=f_big)
    sheet.paste(big, (0, title_h))
    y0 = title_h + big.height
    d.text((10, y0 + 6), "同一处接缝放大：左 = v2 旧做法（各画各的框）    右 = v3 新做法（共用焊缝+渐变+管线桥接）",
           fill=(230, 235, 245), font=f_small)
    sheet.paste(crops[0], (0, y0 + title_h))
    sheet.paste(crops[1], (crops[0].width + 30, y0 + title_h))
    sheet.save(OUT)
    print("saved", OUT, sheet.size, names)


if __name__ == "__main__":
    main()
