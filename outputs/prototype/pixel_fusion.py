"""像素风融合预览：把剑和模块都压到“格子像素”上，统一调色板，硬边描边。

思路（Unity 可直接照做）：
- 每个格子 = 4x4 个小像素（在 1/4 缩放的底图上，一格约 6px）。
- 底图降采样 + 颜色量化（统一调色板）。
- 模块图标按模块包围盒降采样，只画在格子内；颜色向类型色偏移，统一风格。
- 模块外缘画 1px 深色描边；模块与模块之间画深色缝，模块与底板之间画亮色卡槽点。
"""
import os
import sys

from PIL import Image

sys.path.insert(0, "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype")
import fusion_preview as F  # noqa: E402  复用格子与自动拼结果（会顺带重写 fusion_preview.png，无副作用）

OUT = "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype/pixel_fusion.png"
DIV = 4          # 原图缩放倍数
CELL = 6         # 每个格子的像素边长（缩放后）
UP = 4           # 最终输出放大倍数（只为看清）

TYPE_RGB = {"伤害": (201, 70, 61), "防御": (47, 111, 176), "能源": (201, 154, 30), "过牌": (46, 138, 88),
            "控制": (122, 79, 181), "节奏": (197, 101, 42), "辅助": (95, 127, 150), "特殊": (91, 95, 102)}

base = F.base.convert("RGB")
W, H = base.size[0] // DIV, base.size[1] // DIV
small = base.resize((W, H), Image.LANCZOS)
# 统一调色板：量化到 24 色，再压暗一档，像素感更强
small = small.quantize(colors=24, method=Image.MEDIANCUT).convert("RGB")
small = Image.eval(small, lambda v: int(v * 0.85))
canvas = small.copy()
px = canvas.load()


def to_small(x, y):
    return (x / DIV, y / DIV)


def cell_box(i, j):
    """格子在缩放图上的像素矩形 (x0, y0, x1, y1)。"""
    q = F.quad(i, j)
    xs = [to_small(*p)[0] for p in q]
    ys = [to_small(*p)[1] for p in q]
    return int(min(xs)), int(min(ys)), int(max(xs)) + 1, int(max(ys)) + 1


# 格子 -> 缩放图上的中心，用于把图标放进格子
owner = F.owner
cells = F.cells
placed = F.placed
icon_cache = {}

for mid, (name, absc) in placed.items():
    icon = Image.open(os.path.join(F.CUT, name + ".png")).convert("RGBA")
    # 图标缩到“模块包围盒的像素”大小，保持比例
    xs = []
    ys = []
    for i, j in absc:
        b = cell_box(i, j)
        xs += [b[0], b[2]]
        ys += [b[1], b[3]]
    bx0, by0, bx1, by1 = min(xs), min(ys), max(xs), max(ys)
    bw, bh = bx1 - bx0, by1 - by0
    icon.thumbnail((bw, bh), Image.LANCZOS)
    ic = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    ic.paste(icon, ((bw - icon.width) // 2, (bh - icon.height) // 2), icon)
    ic = ic.quantize(colors=12).convert("RGBA")
    tint = TYPE_RGB.get(F.mods[mid]["type"] if hasattr(F, "mods") else "特殊", (91, 95, 102))
    icon_px = ic.load()

    # 格子掩码 + 图标像素：只在格子内画图标；格子内每个像素做类型色偏移
    for i, j in absc:
        x0, y0, x1, y1 = cell_box(i, j)
        for y in range(y0, y1):
            for x in range(x0, x1):
                if not (0 <= x < W and 0 <= y < H):
                    continue
                ix, iy = x - bx0, y - by0
                if not (0 <= ix < bw and 0 <= iy < bh):
                    continue
                r, g, b, a = icon_px[ix, iy]
                if a < 128:
                    # 透明处保留底板，但格子内给一层类型色底，显得是“模块底”
                    r, g, b = tint
                else:
                    r = (r + tint[0]) // 2
                    g = (g + tint[1]) // 2
                    b = (b + tint[2]) // 2
                px[x, y] = (r, g, b)

# 描边：模块外缘 1px 深色；模块之间深缝；模块与底板之间亮色卡槽点
DARK = (12, 14, 20)
LIGHT = (235, 238, 244)
for (i, j), oid in owner.items():
    x0, y0, x1, y1 = cell_box(i, j)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ni, nj = i + dy, j + dx
        other = owner.get((ni, nj))
        if other == oid:
            continue
        # 画在格子边缘的 1px 线
        if dx == 1:
            seg = [(x1 - 1, y) for y in range(y0, y1)]
        elif dx == -1:
            seg = [(x0, y) for y in range(y0, y1)]
        elif dy == 1:
            seg = [(x, y1 - 1) for x in range(x0, x1)]
        else:
            seg = [(x, y0) for x in range(x0, x1)]
        col = DARK
        for x, y in seg:
            if 0 <= x < W and 0 <= y < H:
                px[x, y] = col
        # 卡槽点：只在模块与底板之间、且只画在格子中部
        if other is None and (ni, nj) in cells:
            mx = (x0 + x1) // 2
            my = (y0 + y1) // 2
            for k in (-1, 0, 1):
                x = mx + (k if dx == 0 else 0)
                y = my + (k if dy == 0 else 0)
                if 0 <= x < W and 0 <= y < H:
                    px[x, y] = LIGHT

out = canvas.resize((W * UP, H * UP), Image.NEAREST)
out.save(OUT)
print("saved", OUT, "size", out.size)
