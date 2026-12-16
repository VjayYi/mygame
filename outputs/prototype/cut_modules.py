"""抠图：生成器把“透明底”烘焙成了两色棋盘格。
做法：从四边统计两种主色（棋盘色），再按颜色距离删除；只保留与删除区域不连通的主体像素也会被清理。
"""
import glob, os
import numpy as np
from PIL import Image
from collections import Counter
from collections import deque
from PIL import ImageFilter


def label(mask):
    """4 邻域连通域标注（纯 numpy + BFS，不依赖 scipy）。返回 (lab, n)，背景为 0。"""
    h, w = mask.shape
    lab = np.zeros((h, w), dtype=np.int32)
    n = 0
    for y in range(h):
        for x in range(w):
            if mask[y, x] and lab[y, x] == 0:
                n += 1
                lab[y, x] = n
                q = deque([(y, x)])
                while q:
                    cy, cx = q.popleft()
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and lab[ny, nx] == 0:
                            lab[ny, nx] = n
                            q.append((ny, nx))
    return lab, n

SRC = "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype/modules_gen"
DST = "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype/modules_cut"
NAMES = ["快速装填", "瞄准镜", "连打连锁", "余烬", "墓土召回", "战术速写", "脉冲刃格", "轰炸强化",
         "撕咬印", "点射强化", "火种引信", "格挡反击", "战意", "三连发", "连剑连携"]

def checker_colors(a):
    border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    q = (border // 8).astype(int)
    keys = Counter(map(tuple, q))
    top = [k for k, _ in keys.most_common(6)]
    cols = []
    for k in top:
        m = np.all(q == np.array(k), axis=1)
        c = border[m].mean(axis=0)
        if all(np.abs(c - o).max() > 18 for o in cols):
            cols.append(c)
        if len(cols) == 2:
            break
    return cols

os.makedirs(DST, exist_ok=True)
fs = sorted(glob.glob(os.path.join(SRC, "*.png")))
assert len(fs) == 15 == len(NAMES)
for f, name in zip(fs, NAMES):
    a = np.array(Image.open(f).convert("RGB")).astype(float)
    cols = checker_colors(a.astype(np.uint8))
    d = np.min([np.abs(a - c).max(axis=2) for c in cols], axis=0)
    bg = d < 16
    # 只删与画面边界连通的背景，避免误删主体内部同色区域
    lab, n = label(bg)
    edge_labels = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    removed = np.isin(lab, list(edge_labels))
    # 主体内部被包围的棋盘残留（如环的中心）也删：小连通块直接删
    counts = np.bincount(lab.ravel(), minlength=n + 1)
    small = [i for i in range(1, n + 1) if counts[i] < 6000]
    removed |= np.isin(lab, small)
    # 边缘羽化一个像素，去掉锯齿
    alpha = np.where(removed, 0, 255).astype(np.uint8)
    alpha = np.array(Image.fromarray(alpha).filter(ImageFilter.MinFilter(3)))
    out = np.dstack([a.astype(np.uint8), alpha])
    im = Image.fromarray(out, "RGBA")
    bb = im.getbbox()
    if bb: im = im.crop(bb)
    im.save(os.path.join(DST, name + ".png"))
    print(name, "checker", len(cols), "alpha>0 %.0f%%" % (100 * (alpha > 0).mean()), im.size)
