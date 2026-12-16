"""融合对比 v4：武器按格子切片，模块放上去就把这几格的图换掉。
A = 只替换（贴图）
B = 替换 + 四招：1 统一调色/质感  2 槽框压在最上层（共享凹槽）  3 整体描边+投影  4 统一光照

Unity 对应：
  - 模块图在“包围盒”里画，运行时按格子 mask 采样（本脚本的逆映射 = 片元着色器里算 (a,b) 再采样）
  - 1/4 都是全屏后处理（颜色变换、乘性渐变），2 是按“相邻格归属是否不同”算到格边距离，3 是对轮廓 mask 做膨胀
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype"
sys.path.insert(0, HERE)
sys.path.insert(0, "/Users/vjayyi/WeChatProjects/mygame/outputs/balance")
import build_sword_lab as B  # noqa: E402
import gsim_grid as G  # noqa: E402
from pixel_workbench_v2 import TYPE_COL, font, mix  # noqa: E402

SWORD = os.path.join(HERE, "assets", "sword.jpg")
ICONS = os.path.join(HERE, "modules_clean")
UP = 2
K = int(B.S * UP)  # 模块图每格像素
OUT_SHEET = os.path.join(HERE, "fusion_v4_compare.png")
OUT_A = os.path.join(HERE, "fusion_v4_A_replace.png")
OUT_B = os.path.join(HERE, "fusion_v4_B_tricks.png")


# ------------------------------------------------------------------ 布局：沿用格子 + 贪心自动拼
def layout():
    poly = B.sword_polygon()
    lat = B.lattice(poly)
    cells = {(c["i"], c["j"]) for c in lat["cells"]}
    anchors = sorted(cells)
    owner, placed = {}, {}
    import json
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
                    placed[m["id"]] = (m["name"], m["type"], absc)
                    done = True
                    break
            if done:
                break
    return poly, lat, cells, owner, placed


# ------------------------------------------------------------------ 模块图：在包围盒里画（模拟美术交付）
def make_art(name, typ, nI, nJ):
    Wt, Ht = nI * K, nJ * K
    tc = TYPE_COL.get(typ, (123, 111, 154))
    base = np.array(mix((104, 122, 150), tc, 0.30), dtype=np.float32)
    yy = np.linspace(0, 1, Ht, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, Wt, dtype=np.float32)[None, :]
    g = 1.18 - 0.5 * (0.6 * yy + 0.4 * xx)
    rng = np.random.RandomState(sum(ord(c) for c in name))
    noise = rng.randn(Ht, 1).astype(np.float32) * 5 + rng.randn(Ht, Wt).astype(np.float32) * 2.2
    plate = base[None, None, :] * g[..., None] + noise[..., None]
    # 内嵌细框
    pad = max(4, K // 8)
    inner = np.zeros((Ht, Wt), bool)
    inner[pad:-pad, pad:-pad] = True
    ring = inner & ~np.pad(inner[1:-1, 1:-1], 1)
    plate[ring] = plate[ring] * 0.6
    art = Image.fromarray(np.clip(plate, 0, 255).astype(np.uint8)).convert("RGBA")
    # 物品：取最大内切正方形，带投影
    ic = Image.open(os.path.join(ICONS, name + ".png")).convert("RGBA")
    side = int(min(Wt, Ht) * 0.88)
    ic.thumbnail((side, side), Image.LANCZOS)
    sh = Image.new("RGBA", art.size, (0, 0, 0, 0))
    pos = ((Wt - ic.width) // 2, (Ht - ic.height) // 2)
    shadow = Image.new("RGBA", ic.size, (0, 0, 0, 160))
    shadow.putalpha(ic.split()[3].point(lambda v: v * 160 // 255))
    sh.paste(shadow, (pos[0] + 4, pos[1] + 5), shadow)
    sh = sh.filter(ImageFilter.GaussianBlur(3))
    art = Image.alpha_composite(art, sh)
    art.alpha_composite(ic, pos)
    return np.array(art).astype(np.float32)


def bilinear(tex, u, v):
    h, w = tex.shape[:2]
    u = np.clip(u, 0, w - 1.001)
    v = np.clip(v, 0, h - 1.001)
    u0, v0 = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = (u - u0)[:, None], (v - v0)[:, None]
    return (tex[v0, u0] * (1 - fu) * (1 - fv) + tex[v0, u0 + 1] * fu * (1 - fv)
            + tex[v0 + 1, u0] * (1 - fu) * fv + tex[v0 + 1, u0 + 1] * fu * fv)


def gray(m):  # bool -> L image
    return Image.fromarray((m * 255).astype(np.uint8))


# ------------------------------------------------------------------ 主流程
def main():
    poly, lat, cells, owner, placed = layout()
    S, O, U, V = lat["S"], lat["O"], lat["u"], lat["v"]
    sword = Image.open(SWORD).convert("RGB")
    W0, H0 = sword.size
    W, H = W0 * UP, H0 * UP
    base = np.array(sword.resize((W, H), Image.LANCZOS)).astype(np.float32)

    # 每个像素对应的格子坐标
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    px, py = (xs + 0.5) / UP - O[0], (ys + 0.5) / UP - O[1]
    a = (px * U[0] + py * U[1]) / S
    b = (px * V[0] + py * V[1]) / S
    ci, cj = np.floor(a).astype(np.int32), np.floor(b).astype(np.int32)
    fa, fb = a - ci, b - cj
    i0 = min(i for i, _ in cells) - 3
    j0 = min(j for _, j in cells) - 3
    i1 = max(i for i, _ in cells) + 3
    j1 = max(j for _, j in cells) + 3
    OWN = np.full((i1 - i0 + 1, j1 - j0 + 1), -3, np.int32)  # -3 格子外
    for c in cells:
        OWN[c[0] - i0, c[1] - j0] = -2                       # -2 空格（武器本体）
    for c, mid in owner.items():
        OWN[c[0] - i0, c[1] - j0] = mid

    def own_at(di, dj):
        ii = np.clip(ci + di - i0, 0, OWN.shape[0] - 1)
        jj = np.clip(cj + dj - j0, 0, OWN.shape[1] - 1)
        return OWN[ii, jj]

    own = own_at(0, 0)

    # ---- A：只替换
    A = base.copy()
    cover = np.zeros((H, W), np.float32)
    for mid, (name, typ, absc) in placed.items():
        imin, jmin = min(i for i, _ in absc), min(j for _, j in absc)
        nI, nJ = max(i for i, _ in absc) - imin + 1, max(j for _, j in absc) - jmin + 1
        art = make_art(name, typ, nI, nJ)
        sel = own == mid
        idx = np.nonzero(sel)
        u = (a[idx] - imin) * K
        v = (b[idx] - jmin) * K
        col = bilinear(art, u, v)
        A[idx] = col[:, :3] * col[:, 3:4] / 255.0 + A[idx] * (1 - col[:, 3:4] / 255.0)
        cover[idx] = 1.0
    # 边缘抗锯齿：覆盖度略微模糊后重新混合
    mod_alpha = np.array(gray(cover > 0.5).filter(ImageFilter.GaussianBlur(0.8))).astype(np.float32) / 255.0
    Araw = A.copy()
    A = base * (1 - mod_alpha[..., None]) + Araw * mod_alpha[..., None]
    Image.fromarray(np.clip(A, 0, 255).astype(np.uint8)).save(OUT_A)

    # ---- B：替换 + 四招
    Bimg = A.copy()
    M = mod_alpha > 0.5

    # 剑的轮廓（亮度 + 多边形约束）：用于整体描边与光照范围
    pm = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(pm)
    pp = [(x * UP, y * UP) for x, y in poly]
    d.polygon(pp, fill=255)
    d.line(pp + [pp[0]], fill=255, width=26)
    lum = base.mean(axis=2)
    sword_mask = (np.array(pm) > 0) & (lum > 105)
    sword_mask = np.array(gray(sword_mask).filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(7))) > 0
    S_all = sword_mask | M

    # 1) 统一调色/质感：把模块的颜色分布向剑身靠拢 + 轻微蓝调 + 同一颗粒
    sw_pix = base[sword_mask & ~M]
    mu_s, sd_s = sw_pix.mean(axis=0), sw_pix.std(axis=0) + 1e-3
    mp = Bimg[M]
    mu_m, sd_m = mp.mean(axis=0), mp.std(axis=0) + 1e-3
    tr = (mp - mu_m) / sd_m * sd_s * 0.9 + mu_s
    mp = mp * 0.5 + tr * 0.5
    mp = mp * np.array([0.93, 0.98, 1.08], np.float32)
    Bimg[M] = mp
    rng = np.random.RandomState(3)
    grain = rng.randn(H, W).astype(np.float32) * 3.0
    Bimg[S_all] += grain[S_all][:, None]
    soft = np.array(Image.fromarray(np.clip(Bimg, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))).astype(np.float32)
    Bimg[M] = soft[M]

    # 2) 槽框压在最上层：按“相邻格归属是否不同”算到格边的距离，画共享凹槽
    Lx, Ly = -0.5, -0.6
    ink = np.zeros((H, W), np.float32)
    hi = np.zeros((H, W), np.float32)
    sh = np.zeros((H, W), np.float32)
    dirs = ((1, 0, U, (1 - fa)), (-1, 0, (-U[0], -U[1]), fa), (0, 1, V, (1 - fb)), (0, -1, (-V[0], -V[1]), fb))
    for di, dj, n, frac in dirs:
        nb = own_at(di, dj)
        diff = (nb != own) & ((own >= 0) | (nb >= 0))
        dist = frac * S * UP
        ink = np.maximum(ink, np.where(diff, np.clip((2.2 - dist) / 1.0, 0, 1), 0))
        band = diff & (dist >= 2.4) & (dist < 6.5)
        if n[0] * Lx + n[1] * Ly > 0:
            hi = np.maximum(hi, np.where(band & (own >= 0), 1 - (dist - 2.4) / 4.1, 0))
        else:
            sh = np.maximum(sh, np.where(band & (own >= 0), 1 - (dist - 2.4) / 4.1, 0))
        sh = np.maximum(sh, np.where(band & (own < 0), 0.4 * (1 - (dist - 2.4) / 4.1), 0))
    Bimg = Bimg * (1 - sh[..., None] * 0.5)
    Bimg = Bimg + (255 - Bimg) * hi[..., None] * 0.45
    Bimg = Bimg * (1 - 0.85 * ink[..., None]) + np.array([8, 14, 30], np.float32) * 0.85 * ink[..., None]

    # 4) 统一光照：左上亮、右下暗的渐变，只作用于武器+模块
    t = ((xs / W) + (ys / H)) / 2.0
    light = 1.12 - 0.34 * t
    lf = np.array(gray(S_all).filter(ImageFilter.GaussianBlur(2))).astype(np.float32) / 255.0
    Bimg = Bimg * (1 + (light[..., None] - 1) * lf[..., None])

    # 3) 整体描边 + 投影：武器与模块共用一条外轮廓
    # 剑轮廓是我从亮度粗抠的，描出来会毛糙；这里只描“模块并集”的外缘（正式版用武器的 alpha 通道即可描整体）
    dil = np.array(gray(M).filter(ImageFilter.MaxFilter(7))) > 0
    ring = dil & ~M
    shadow_src = np.roll(np.roll(M, 5, axis=0), 4, axis=1)
    shadow = np.array(gray(shadow_src).filter(ImageFilter.GaussianBlur(5))).astype(np.float32) / 255.0
    Bimg = Bimg * (1 - 0.4 * shadow[..., None] * (~M)[..., None])
    ring_a = np.array(gray(ring).filter(ImageFilter.GaussianBlur(0.7))).astype(np.float32) / 255.0
    Bimg = Bimg * (1 - 0.9 * ring_a[..., None]) + np.array([4, 8, 18], np.float32) * 0.9 * ring_a[..., None]

    Bimg = np.clip(Bimg, 0, 255).astype(np.uint8)
    Image.fromarray(Bimg).save(OUT_B)

    # ---- 对比图：整图 + 两处放大
    A8 = np.clip(A, 0, 255).astype(np.uint8)
    f_big, f_sm = font(24), font(18)

    def crop(arr, cx, cy, w=520, h=380):
        x0, y0 = max(0, min(W - w, int(cx - w / 2))), max(0, min(H - h, int(cy - h / 2)))
        return Image.fromarray(arr[y0:y0 + h, x0:x0 + w])

    # 放大点：模块最多的格子的邻接处
    pts = np.argwhere(M)
    cy0, cx0 = pts.mean(axis=0)
    mid_pt = (cx0, cy0)
    sheet_w = W0 * 2 + 30
    full_a = Image.fromarray(A8).resize((W0, H0), Image.LANCZOS)
    full_b = Image.fromarray(Bimg).resize((W0, H0), Image.LANCZOS)
    za, zb = crop(A8, *mid_pt, 520, 380), crop(Bimg, *mid_pt, 520, 380)
    sheet = Image.new("RGB", (sheet_w, 40 + H0 + 40 + 380 + 10), (20, 26, 40))
    d = ImageDraw.Draw(sheet)
    d.text((10, 8), "A：只替换（%d 个模块按格子贴上去）" % len(placed), fill=(235, 240, 250), font=f_big)
    d.text((W0 + 40, 8), "B：替换 + 统一调色 / 槽框凹槽 / 整体描边投影 / 统一光照", fill=(235, 240, 250), font=f_big)
    sheet.paste(full_a, (0, 40))
    sheet.paste(full_b, (W0 + 30, 40))
    d.text((10, 40 + H0 + 8), "同一处放大（2x 渲染）", fill=(235, 240, 250), font=f_sm)
    sheet.paste(za, (0, 40 + H0 + 40))
    sheet.paste(zb, (W0 + 30, 40 + H0 + 40))
    sheet.save(OUT_SHEET)
    print("saved", OUT_SHEET, sheet.size, "placed", len(placed))


if __name__ == "__main__":
    main()
