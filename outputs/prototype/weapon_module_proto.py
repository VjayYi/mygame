"""武器 × 模块拼装原型（方案C：武器剪影底板 + 模块统一材质 + 相邻处自动接口件）。

- 武器：剑、爪，容积取改装形态（最大容积）。
- 每把武器从模块池随机抽 15 个候选，回溯搜索在容积内尽量多装（旋转 4 向 + 镜像）。
- 装不下的模块放在"待装托盘"里显示。
- 输出 HTML：可切换"显示/隐藏接口件"，对比拼接效果。
"""
import html
import json
import os
import random
import sys

BAL = "/Users/vjayyi/WeChatProjects/mygame/outputs/balance"
sys.path.insert(0, BAL)

import gsim_grid as G  # noqa: E402
import module_shapes as MS  # noqa: E402
import weapon_shapes as W  # noqa: E402

OUT = "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype/weapon_module_preview.html"
S = 44  # 单格边长 px
PAD = 22
SEED = {"剑": 7, "爪": 11}
WEAPONS = [("剑", 27), ("爪", 25)]  # 容积取改装形态（最大）

TYPE_COLOR = {
    "伤害": "#c9463d", "防御": "#2f6fb0", "能源": "#c99a1e", "过牌": "#2e8a58",
    "控制": "#7a4fb5", "状态": "#17857f", "节奏": "#c5652a", "加速": "#a0522d",
    "回复": "#c8507f", "辅助": "#5f7f96", "距离": "#41608f", "献祭": "#6e2a2a",
    "复刻": "#56703a", "保留": "#776b8a", "标记": "#9a5a2e", "陷阱": "#4f6b2b",
    "特殊": "#5b5f66",
}
TYPE_CHAR = {"伤害": "伤", "防御": "防", "能源": "能", "过牌": "牌", "控制": "控", "状态": "状",
             "节奏": "节", "加速": "速", "回复": "复", "辅助": "辅", "距离": "距", "献祭": "祭",
             "复刻": "刻", "保留": "留", "标记": "标", "陷阱": "陷", "特殊": "特"}


def shade(hex_color, k):
    """k<1 变暗，k>1 变亮。"""
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    f = lambda x: max(0, min(255, int(x * k if k < 1 else x + (255 - x) * (k - 1))))  # noqa: E731
    return "#%02x%02x%02x" % (f(r), f(g), f(b))


def pack(container, mods):
    """回溯：尽量多装。mods=[(name, size, orients)]，按大到小排好。返回 [(name, cells)]。"""
    best = {"n": -1, "sol": []}
    occ = set()
    placed = []
    nodes = [0]
    LIMIT = 400000

    def dfs(i):
        nodes[0] += 1
        if nodes[0] > LIMIT:
            return
        if len(placed) > best["n"]:
            best["n"] = len(placed)
            best["sol"] = list(placed)
        if i == len(mods) or len(placed) + (len(mods) - i) <= best["n"]:
            return
        name, size, ors = mods[i]
        seen = set()
        for ori in ors:
            a0 = ori[0]
            for anchor in container:
                dr, dc = anchor[0] - a0[0], anchor[1] - a0[1]
                cells = frozenset((r + dr, c + dc) for r, c in ori)
                if cells in seen or not cells <= container or cells & occ:
                    continue
                seen.add(cells)
                occ.update(cells)
                placed.append((name, cells))
                dfs(i + 1)
                placed.pop()
                occ.difference_update(cells)
        dfs(i + 1)  # 跳过该模块

    dfs(0)
    return best["sol"]


def pick_modules(seed, n=15):
    rnd = random.Random(seed)
    meta = json.load(open(os.path.join(BAL, "module_shapes_v0.30.json"), encoding="utf-8"))
    pool = [k for k in meta if meta[k]["shape"] in G.SHAPE_CELLS]
    chosen = rnd.sample(pool, n)
    return [(k, meta[k]) for k in chosen]


def svg_for(weapon_cells, placements, joints=True):
    rmax = max(r for r, _ in weapon_cells) + 1
    cmax = max(c for _, c in weapon_cells) + 1
    W_ = cmax * S + PAD * 2
    H_ = rmax * S + PAD * 2
    X = lambda c: PAD + c * S  # noqa: E731
    Y = lambda r: PAD + r * S  # noqa: E731
    out = []
    out.append(f'<svg viewBox="0 0 {W_} {H_}" width="{W_}" height="{H_}" xmlns="http://www.w3.org/2000/svg">')
    out.append('<defs>'
               '<linearGradient id="wbase" x1="0" y1="0" x2="0" y2="1">'
               '<stop offset="0" stop-color="#5a6070"/><stop offset="1" stop-color="#3c414f"/></linearGradient>'
               '<filter id="sh" x="-20%" y="-20%" width="140%" height="150%">'
               '<feDropShadow dx="1.5" dy="2.5" stdDeviation="2" flood-color="#000" flood-opacity="0.35"/></filter>'
               '</defs>')
    # 武器底板：外描边 -> 填充（全格填充无缝，只留外轮廓）
    out.append('<g id="weapon">')
    for r, c in weapon_cells:
        out.append(f'<rect x="{X(c)-3}" y="{Y(r)-3}" width="{S+6}" height="{S+6}" rx="9" fill="#1c1f27"/>')
    for r, c in weapon_cells:
        out.append(f'<rect x="{X(c)}" y="{Y(r)}" width="{S}" height="{S}" fill="url(#wbase)"/>')
    # 改装舱刻线：只画格子之间的内部细线，表示可装位置
    for r, c in weapon_cells:
        if (r, c + 1) in weapon_cells:
            out.append(f'<line x1="{X(c+1)}" y1="{Y(r)+6}" x2="{X(c+1)}" y2="{Y(r)+S-6}" stroke="#ffffff" stroke-opacity="0.10" stroke-dasharray="3 3"/>')
        if (r + 1, c) in weapon_cells:
            out.append(f'<line x1="{X(c)+6}" y1="{Y(r+1)}" x2="{X(c)+S-6}" y2="{Y(r+1)}" stroke="#ffffff" stroke-opacity="0.10" stroke-dasharray="3 3"/>')
    out.append('</g>')

    owner = {}
    for w_idx, (name, cells) in enumerate(placements):
        for cell in cells:
            owner[cell] = w_idx

    # 模块：每块一个统一渐变（按自身包围盒），外描边 2px，填充无缝
    out.append('<g id="modules">')
    for idx, (name, cells) in enumerate(placements):
        meta = PLACED_META[idx]
        col = TYPE_COLOR.get(meta["type"], "#666")
        mr = [r for r, _ in cells]
        mc = [c for _, c in cells]
        x0, y0 = X(min(mc)), Y(min(mr))
        x1, y1 = X(max(mc) + 1), Y(max(mr) + 1)
        gid = f"m{idx}"
        out.append(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="0" y1="{y0}" x2="0" y2="{y1}">'
                   f'<stop offset="0" stop-color="{shade(col, 1.25)}"/><stop offset="1" stop-color="{shade(col, 0.8)}"/></linearGradient>')
        out.append(f'<g filter="url(#sh)" data-m="{idx}">')
        for r, c in cells:
            out.append(f'<rect x="{X(c)-2}" y="{Y(r)-2}" width="{S+4}" height="{S+4}" rx="8" fill="{shade(col, 0.45)}"/>')
        for r, c in cells:
            out.append(f'<rect x="{X(c)}" y="{Y(r)}" width="{S}" height="{S}" fill="url(#{gid})"/>')
        # 中心徽记 + 名称
        cr = sum(mr) / len(mr)
        cc = sum(mc) / len(mc)
        cx, cy = X(cc) + S / 2, Y(cr) + S / 2
        out.append(f'<circle cx="{cx:.1f}" cy="{cy-4:.1f}" r="9" fill="#ffffff" fill-opacity="0.22"/>')
        out.append(f'<text x="{cx:.1f}" y="{cy-0.5:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="#fff">{TYPE_CHAR.get(meta["type"], "?")}</text>')
        out.append(f'<text x="{cx:.1f}" y="{cy+12:.1f}" text-anchor="middle" font-size="10" fill="#fff" fill-opacity="0.95">{html.escape(name)}</text>')
        out.append('</g>')
    out.append('</g>')

    # 接口件：只画在相邻格的共享边上
    # 模块与模块之间 -> 亮色卡扣（每对只画一次）；模块与底板之间 -> 深色卡槽
    if joints:
        out.append('<g id="joints">')
        owner_of = {}
        for idx, (name, cells) in enumerate(placements):
            for cell in cells:
                owner_of[cell] = idx
        for (r, c), idx in owner_of.items():
            for dr, dc, kind in ((0, 1, "v"), (1, 0, "h")):
                nb = (r + dr, c + dc)
                if nb in owner_of:
                    if owner_of[nb] == idx or nb < (r, c):
                        continue
                    fill = "#eef1f6"
                elif nb in weapon_cells:
                    fill = "#2a2e38"
                else:
                    continue
                x = X(c) + S if kind == "v" else X(c) + S / 2
                y = Y(r) + S / 2 if kind == "v" else Y(r) + S
                w_, h_ = (7, 18) if kind == "v" else (18, 7)
                out.append(f'<rect x="{x-w_/2:.1f}" y="{y-h_/2:.1f}" width="{w_}" height="{h_}" rx="2.5" fill="{fill}" stroke="#15171c" stroke-width="1"/>')
                out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.6" fill="#15171c"/>')
        out.append('</g>')
    # 武器外轮廓高亮描边：即使格子被模块盖满，剪影仍可辨认
    out.append('<g id="silhouette" fill="none" stroke="#f2d27a" stroke-width="2.4" stroke-linecap="round" opacity="0.95">')
    for r, c in weapon_cells:
        if (r - 1, c) not in weapon_cells:
            out.append(f'<line x1="{X(c)}" y1="{Y(r)}" x2="{X(c)+S}" y2="{Y(r)}"/>')
        if (r + 1, c) not in weapon_cells:
            out.append(f'<line x1="{X(c)}" y1="{Y(r)+S}" x2="{X(c)+S}" y2="{Y(r)+S}"/>')
        if (r, c - 1) not in weapon_cells:
            out.append(f'<line x1="{X(c)}" y1="{Y(r)}" x2="{X(c)}" y2="{Y(r)+S}"/>')
        if (r, c + 1) not in weapon_cells:
            out.append(f'<line x1="{X(c)+S}" y1="{Y(r)}" x2="{X(c)+S}" y2="{Y(r)+S}"/>')
    out.append('</g>')
    out.append('</svg>')
    return "".join(out), W_, H_


PLACED_META = []


def build_all():
    sections = []
    summary = []
    for wname, vol in WEAPONS:
        wcells, _ = W.build(wname, vol)
        mods = pick_modules(SEED[wname], 15)
        packable = []
        for name, meta in mods:
            ors = G.ORI[meta["shape"]]
            packable.append((name, len(G.SHAPE_CELLS[meta["shape"]]), ors, meta))
        packable.sort(key=lambda t: -t[1])
        solve_in = [(n, s, o) for n, s, o, _m in packable]
        sol = pack(set(wcells), solve_in)
        placed_names = {n for n, _ in sol}
        tray = [(n, m) for n, _s, _o, m in packable if n not in placed_names]
        global PLACED_META
        PLACED_META = [next(m for n2, _s, _o, m in packable if n2 == n) for n, _ in sol]
        used = sum(len(c) for _, c in sol)
        summary.append((wname, vol, len(sol), used, tray, mods))
        svg, Wd, Hd = svg_for(wcells, sol, joints=True)
        svg_plain, _, _ = svg_for(wcells, sol, joints=False)
        sections.append((wname, vol, sol, tray, svg, svg_plain, used, len(mods)))
    return sections, summary


def chip(name, meta):
    col = TYPE_COLOR.get(meta["type"], "#666")
    return (f'<span class="chip" style="background:{col}">{html.escape(name)} '
            f'<small>{meta["size"]}格·{meta["type"]}</small></span>')


def main():
    sections, summary = build_all()
    body = []
    for wname, vol, sol, tray, svg, svg_plain, used, nmod in sections:
        body.append(f'''
<section>
  <h2>{wname} <small>容积 {vol} 格（改装形态）</small></h2>
  <p class="meta">候选模块 {nmod} 个 · 装入 {len(sol)} 个 · 占用 {used}/{vol} 格 · 未装入 {len(tray)} 个</p>
  <div class="toggle">
    <label><input type="checkbox" checked onchange="toggleJoints(this,'{wname}')"> 显示接口件</label>
  </div>
  <div class="stage" id="stage-{wname}">
    <div class="jon">{svg}</div>
    <div class="joff" style="display:none">{svg_plain}</div>
  </div>
  <p class="tray-title">未装入（装不下，需要换小模块或加容积）：</p>
  <div>{"".join(chip(n, m) for n, m in tray) or "无"}</div>
</section>''')
    doc = f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>武器 × 模块拼装原型</title>
<style>
body{{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;background:#f4f5f8;color:#222;margin:24px;}}
h1{{font-size:20px;margin:0 0 4px;}}
h2{{font-size:17px;margin:0 0 6px;}} h2 small{{font-weight:400;color:#777;font-size:13px;}}
section{{background:#fff;border-radius:10px;padding:16px 18px;margin-bottom:18px;box-shadow:0 1px 3px rgba(0,0,0,.06);}}
.meta{{color:#555;font-size:13px;margin:4px 0 8px;}}
.stage{{background:#e9ebf0;border-radius:8px;padding:12px;display:inline-block;}}
.chip{{display:inline-block;color:#fff;border-radius:12px;padding:3px 9px;margin:3px 4px 3px 0;font-size:12px;}}
.chip small{{opacity:.85;}}
.tray-title{{font-size:13px;color:#555;margin:12px 0 4px;}}
.note{{font-size:13px;color:#444;line-height:1.7;}}
</style></head><body>
<h1>武器 × 模块拼装原型（方案C）</h1>
<p class="note">底板：武器剪影，格子用虚线标出可装位置。模块：统一渐变与投影，颜色表示类型，中心徽记为类型字。
接口件只画在相邻格的共享边上：模块之间为亮色卡扣，模块与底板之间为深色卡槽。切换"显示接口件"可对比效果。</p>
{"".join(body)}
<script>
function toggleJoints(el, w){{
  var st=document.getElementById('stage-'+w);
  st.querySelector('.jon').style.display=el.checked?'':'none';
  st.querySelector('.joff').style.display=el.checked?'none':'';
}}
</script>
</body></html>'''
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(doc)
    for wname, vol, nplaced, used, tray, mods in summary:
        print(f"{wname} 容积{vol}: 装入 {nplaced} 个, 占用 {used}, 未装入 {len(tray)}")
        for n, m in mods:
            print(f"   {n:8s} {m['shape']:6s} {m['type']}")
    print("written", OUT)


if __name__ == "__main__":
    main()
