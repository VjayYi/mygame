"""像素改装台预览：武器不是一张图，而是“底盘格 + 模块板”拼成的整体。

逐像素规则（Unity 用 Texture2D 逐像素算，逻辑完全一样）：
1) 归属图：每个像素属于 外部 / 底盘 / 某个模块；轮廓凸角切角，剑尖更尖。
2) 距离场：到“异属像素”的距离 d。d==1 描边，d==2 左上高光/右下阴影（统一光源）。
3) 色带：每种材质一条 5 阶色带（Tinkers 式灰度->调色板）；模块色带向钢色混 22%，同属一族。
4) 底盘按角色画：握把（皮革缠绕）、护手（金）、剑身（钢，中脊）。
5) 相邻处自动生成：模块凸角铆钉；模块与模块之间卡扣；模块与底盘之间托架。
6) 整体：外轮廓统一深色，外加投影。
"""
import json
import os
import sys
from collections import deque

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype")
sys.path.insert(0, "/Users/vjayyi/WeChatProjects/mygame/outputs/balance")
import gsim_grid as G  # noqa: E402
from weapon_module_proto import pack  # noqa: E402

LAB = "/Users/vjayyi/WeChatProjects/mygame/unity/ProbabilityEdge/Assets/ProbabilityEdge/Resources/AssemblyLab/lab.json"
OUT = "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype/pixel_workbench.png"
C = 16        # 每格像素
M = 8         # 画布边距（像素）
UP = 4        # 输出放大倍数
OUTSIDE, BASE = -1, -2

DARK = (11, 13, 19)
WHITE = (255, 255, 255)
TYPE_COL = {"伤害": "#c9463d", "防御": "#2f6fb0", "能源": "#c99a1e", "过牌": "#2e8a58", "控制": "#7a4fb5",
            "状态": "#17857f", "节奏": "#c5652a", "加速": "#a0522d", "回复": "#c8507f", "辅助": "#5f7f96",
            "特殊": "#7b6f9a"}


def hx(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def mul(a, k):
    return tuple(max(0, min(255, int(v * k))) for v in a)


def make_ramp(base, steel_mix=0.0):
    b = mix(base, STEEL_BASE, steel_mix)
    return {"ol": mul(b, 0.2), "dk": mul(b, 0.55), "md": b, "lt": mix(b, WHITE, 0.3), "hi": mix(b, WHITE, 0.62)}


STEEL_BASE = (122, 135, 153)
STEEL = make_ramp(STEEL_BASE)
GOLD = make_ramp((201, 160, 60))
LEATHER = make_ramp((120, 78, 50))

GLYPH = {
    "dmg": ["...#...", "..###..", "..###..", "..###..", ".#####.", "...#...", "...#..."],
    "shield": [".#####.", ".#####.", ".#####.", ".#####.", "..###..", "..###..", "...#..."],
    "bolt": ["...###.", "..###..", ".###...", ".#####.", "...###.", "..##...", "..#...."],
    "cards": ["..#####", "..#...#", "#####.#", "#...#.#", "#...###", "#...#..", "#####.."],
    "cross": ["..###..", "..###..", "#######", "#######", "#######", "..###..", "..###.."],
    "diamond": ["...#...", "..###..", ".#####.", "#######", ".#####.", "..###..", "...#..."],
    "star": ["...#...", "...#...", "#######", ".#####.", "..###..", ".##.##.", ".#...#."],
    "ring": [".#####.", "#.....#", "#.....#", "#.....#", "#.....#", "#.....#", ".#####."],
}
TYPE_GLYPH = {"伤害": "dmg", "防御": "shield", "能源": "bolt", "过牌": "cards", "辅助": "cross", "回复": "cross",
              "控制": "diamond", "特殊": "star", "节奏": "star", "加速": "bolt"}


def chassis_role(r, c):
    # 剑：0-2 列握把，3 列护手，其余剑身（含剑尖）。真实游戏里每把武器给每个格子标角色。
    if c <= 2:
        return "grip"
    if c == 3:
        return "guard"
    return "blade"


def render(weapon, placed, types):
    rows = max(r for r, _ in weapon) + 1
    cols = max(c for _, c in weapon) + 1
    W, H = cols * C + 2 * M, rows * C + 2 * M
    cell_owner = {cell: BASE for cell in weapon}
    for i, (_, cells) in enumerate(placed):
        for cell in cells:
            cell_owner[cell] = i

    # 1) 归属图 + 轮廓凸角切角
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
            cutout = False
            for dr in (-1, 1):
                for dc in (-1, 1):
                    if (r + dr, c) in weapon or (r, c + dc) in weapon:
                        continue
                    px = lx % C if dc < 0 else C - 1 - lx % C
                    py = ly % C if dr < 0 else C - 1 - ly % C
                    k = 9 if (c == cols - 1 and dc > 0) else 3
                    if px + py < k:
                        cutout = True
            if not cutout:
                owner[y][x] = cell_owner[cell]

    nb4 = ((1, 0), (-1, 0), (0, 1), (0, -1))

    # 1b) 外缘保留底盘材质：模块板内缩 3 像素，护手/握把/刃口的边缘仍露出来，
    #     模块像“装在武器上”而不是“替换了武器”。把外缘 3px 内的模块像素重标为底盘，后面的描边流程自动处理。
    dout = [[-1] * W for _ in range(H)]
    q = deque()
    for y in range(H):
        for x in range(W):
            if owner[y][x] == OUTSIDE:
                continue
            if any(not (0 <= x + dx < W and 0 <= y + dy < H) or owner[y + dy][x + dx] == OUTSIDE for dx, dy in nb4):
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

    # 2) 到异属像素的距离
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
        if dist[y][x] >= 6:
            continue
        for dx, dy in nb4:
            nx, ny = x + dx, y + dy
            if 0 <= nx < W and 0 <= ny < H and dist[ny][nx] == -1 and owner[ny][nx] == owner[y][x]:
                dist[ny][nx] = dist[y][x] + 1
                q.append((nx, ny))

    # 同类型相邻的模块靠明度错开：每个模块在同色基础上 ±8%
    ramps = [make_ramp(mul(hx(TYPE_COL.get(t, "#7b6f9a")), (0.9, 1.0, 1.1)[i % 3]), 0.22) for i, t in enumerate(types)]
    img = Image.new("RGBA", (W, H), (20, 26, 40, 255))
    px = img.load()

    # 投影
    for y in range(H):
        for x in range(W):
            if owner[y][x] != OUTSIDE:
                sx, sy = x + 2, y + 3
                if 0 <= sx < W and 0 <= sy < H and owner[sy][sx] == OUTSIDE:
                    px[sx, sy] = (6, 8, 14, 255)

    # 3) 着色
    for y in range(H):
        for x in range(W):
            o = owner[y][x]
            if o == OUTSIDE:
                continue
            lx, ly = x - M, y - M
            r, c = ly // C, lx // C
            if o == BASE:
                role = chassis_role(r, c)
                if role == "grip":
                    R = LEATHER
                    col = R["dk"] if ((x + y) // 3) % 2 == 0 else R["md"]
                elif role == "guard":
                    R = GOLD
                    col = R["md"]
                else:
                    R = STEEL
                    if r == 1:
                        col = R["lt"]
                    elif r == 2:
                        col = R["md"]
                        if ly % C in (7, 8):
                            col = R["hi"]
                    else:
                        col = mix(R["md"], R["dk"], 0.55)
            else:
                R = ramps[o]
                col = R["md"]
                if (x - y) % 6 == 0:
                    col = mix(R["md"], R["lt"], 0.35)
            d = dist[y][x]
            if d == 1:
                edge_out = any(
                    not (0 <= x + dx < W and 0 <= y + dy < H) or owner[y + dy][x + dx] == OUTSIDE for dx, dy in nb4)
                col = DARK if edge_out else R["ol"]
            elif d == 2:
                if dist[y - 1][x] == 1 or dist[y][x - 1] == 1:
                    col = R["lt"]
                elif dist[y + 1][x] == 1 or dist[y][x + 1] == 1:
                    col = R["dk"]
            px[x, y] = col + (255,)

    # 4) 模块凸角铆钉 + 类型图标
    for i, (_, cells) in enumerate(placed):
        cs = set(cells)
        R = ramps[i]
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
        cr = sum(r for r, _ in cells) / len(cells)
        cc = sum(c for _, c in cells) / len(cells)
        center = min(cells, key=lambda p: (p[0] - cr) ** 2 + (p[1] - cc) ** 2)
        g = GLYPH[TYPE_GLYPH.get(types[i], "ring")]
        gx, gy = M + center[1] * C + (C - 7) // 2, M + center[0] * C + (C - 7) // 2
        for sh, color in ((1, R["ol"]), (0, R["hi"])):
            for yy, row in enumerate(g):
                for xx, ch in enumerate(row):
                    if ch == "#" and owner[gy + yy + sh][gx + xx + sh] == i:
                        px[gx + xx + sh, gy + yy + sh] = color + (255,)

    # 5) 接口件：每对相邻归属取中位的一条边画一个卡扣/托架
    edges = {}
    for (r, c), a in cell_owner.items():
        for dr, dc in ((0, 1), (1, 0)):
            b = cell_owner.get((r + dr, c + dc))
            if b is None or b == a:
                continue
            edges.setdefault((min(a, b), max(a, b)), []).append((r, c, dr, dc))
    for (a, b), lst in edges.items():
        r, c, dr, dc = lst[len(lst) // 2]
        both_mod = a >= 0 and b >= 0
        fill = STEEL["lt"] if both_mod else STEEL["dk"]
        if dc == 1:   # 竖边
            X, Y = M + (c + 1) * C, M + r * C + C // 2
            box = (X - 2, Y - 3, X + 1, Y + 2)
        else:         # 横边
            X, Y = M + c * C + C // 2, M + (r + 1) * C
            box = (X - 3, Y - 2, X + 2, Y + 1)
        for yy in range(box[1], box[3] + 1):
            for xx in range(box[0], box[2] + 1):
                edge = xx in (box[0], box[2]) or yy in (box[1], box[3])
                px[xx, yy] = (DARK if edge else fill) + (255,)
        px[(box[0] + box[2]) // 2, (box[1] + box[3]) // 2] = STEEL["hi"] + (255,)
    return img


def main():
    data = json.load(open(LAB, encoding="utf-8"))
    weapon = {tuple(map(int, t.split(","))) for t in data["weapon"]["cells"].split()}
    mods = data["modules"]
    ordered = sorted(mods, key=lambda m: -m["size"])
    solve = [(m["name"], len(m["cells"].split()), G.ORI[m["shape"]]) for m in ordered]
    sol = pack(weapon, solve)
    by_name = {m["name"]: m for m in mods}
    types = [by_name[n]["type"] for n, _ in sol]
    states = [("1  空底盘（剑本体）", [], []),
              ("2  装 3 个模块", sol[:3], types[:3]),
              ("3  装满（%d 个，占 %d/%d 格）" % (len(sol), sum(len(c) for _, c in sol), len(weapon)), sol, types)]
    font = None
    for path in ("/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/STHeiti Medium.ttc",
                 "/Library/Fonts/Arial Unicode.ttf"):
        if os.path.exists(path):
            font = ImageFont.truetype(path, 22)
            break
    panels = []
    for title, placed, ts in states:
        im = render(weapon, placed, ts).resize(((max(c for _, c in weapon) + 1) * C * UP + 2 * M * UP,
                                                 (max(r for r, _ in weapon) + 1) * C * UP + 2 * M * UP), Image.NEAREST)
        panel = Image.new("RGB", (im.width, im.height + 34), (20, 26, 40))
        panel.paste(im.convert("RGB"), (0, 34))
        ImageDraw.Draw(panel).text((10, 4), title, fill=(230, 235, 245), font=font)
        panels.append(panel)
    sheet = Image.new("RGB", (panels[0].width, sum(p.height for p in panels)), (20, 26, 40))
    y = 0
    for p in panels:
        sheet.paste(p, (0, y))
        y += p.height
    sheet.save(OUT)
    print("saved", OUT, sheet.size, "modules", [(n, t) for (n, _), t in zip(sol, types)])


if __name__ == "__main__":
    main()
