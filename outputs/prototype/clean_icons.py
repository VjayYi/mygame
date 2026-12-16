"""清理物品图 v2：从原始生成图出发，按“平整的棋盘格色”去除背景。
1) 从四边统计两种棋盘色；
2) 颜色接近棋盘色且周围 11x11 邻域几乎全是棋盘色 = 背景（主体有纹理，不会被误判）；
3) 背景沿“棋盘色像素”向主体边缘生长几步，吃掉抗锯齿的灰边；
4) 腐蚀后只保留最大连通块，再膨胀回来。
"""
import glob
import os
from collections import Counter, deque

import numpy as np
from PIL import Image, ImageFilter

SRC = "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype/modules_gen"
DST = "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype/modules_clean"
NAMES = ["快速装填", "瞄准镜", "连打连锁", "余烬", "墓土召回", "战术速写", "脉冲刃格", "轰炸强化",
         "撕咬印", "点射强化", "火种引信", "格挡反击", "战意", "三连发", "连剑连携"]


def checker_colors(a):
    border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    q = (border // 8).astype(int)
    cols = []
    for k, _ in Counter(map(tuple, q)).most_common(8):
        c = border[np.all(q == np.array(k), axis=1)].mean(axis=0)
        if all(np.abs(c - o).max() > 18 for o in cols):
            cols.append(c)
        if len(cols) == 2:
            break
    return cols


def mask_img(m):
    return Image.fromarray((m * 255).astype(np.uint8))


def largest_component(mask):
    h, w = mask.shape
    lab = np.zeros((h, w), np.int32)
    sizes = [0]
    n = 0
    for y in range(h):
        for x in range(w):
            if mask[y, x] and lab[y, x] == 0:
                n += 1
                lab[y, x] = n
                cnt = 1
                q = deque([(y, x)])
                while q:
                    cy, cx = q.popleft()
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and lab[ny, nx] == 0:
                            lab[ny, nx] = n
                            cnt += 1
                            q.append((ny, nx))
                sizes.append(cnt)
    return lab == (int(np.argmax(sizes[1:])) + 1)


def process(path):
    rgb = np.array(Image.open(path).convert("RGB"))
    cols = checker_colors(rgb)
    d = np.min([np.abs(rgb.astype(float) - c).max(axis=2) for c in cols], axis=0)
    near = d < 20
    frac = np.array(mask_img(near).filter(ImageFilter.BoxBlur(5))) / 255.0
    bg = near & (frac > 0.9)
    for _ in range(8):  # 沿棋盘色向主体边缘生长，吃掉灰边
        grown = np.array(mask_img(bg).filter(ImageFilter.MaxFilter(3))) > 0
        bg = bg | (grown & near)
    keep = ~bg
    sc = 256.0 / max(rgb.shape[:2])
    sw, sh = int(rgb.shape[1] * sc), int(rgb.shape[0] * sc)
    m = mask_img(keep).resize((sw, sh), Image.BOX).point(lambda v: 255 if v > 127 else 0).filter(ImageFilter.MinFilter(5))
    lc = largest_component(np.array(m) > 0)
    lm = mask_img(lc).filter(ImageFilter.MaxFilter(7)).resize(rgb.shape[1::-1], Image.BILINEAR)
    keep = keep & (np.array(lm) > 100)
    out = np.dstack([rgb, np.where(keep, 255, 0).astype(np.uint8)])
    im = Image.fromarray(out, "RGBA")
    bb = im.getbbox()
    return (im.crop(bb) if bb else im), keep.mean()


def main():
    os.makedirs(DST, exist_ok=True)
    fs = sorted(glob.glob(os.path.join(SRC, "*.png")))
    assert len(fs) == len(NAMES) == 15
    for f, name in zip(fs, NAMES):
        im, frac = process(f)
        im.save(os.path.join(DST, name + ".png"))
        print(name, "kept %.0f%%" % (100 * frac), im.size)


if __name__ == "__main__":
    main()
