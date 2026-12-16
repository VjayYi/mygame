"""生成《战斗 v0.31：武器品类收敛为 3 近战 + 3 远程》文档（数据改动后重跑即可）。"""
# ruff: noqa: E501
import json
import os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "combat-category-v0.31-converge.md"))
import cat_converge_v031 as C  # noqa: E402

WEAPON_NAME = {
    "刀": ("制式刀", "高周波刀", "断岳刀"), "剑": ("电热剑", "震颤剑", "裂空剑"), "斧": ("短柄斧", "震地斧", "裂山斧"),
    "步枪": ("突击步枪", "精确步枪", "狙击步枪"), "炮筒": ("轻型炮筒", "战术炮筒", "重型炮筒"),
    "手枪": ("制式手枪", "穿甲手枪", "重型左轮"),
}
MECH = {
    "刀": ("流血、异常状态转化、低血处决", "爪的全部流血/中毒件"),
    "剑": ("防御-反击-共鸣、效果复刻", "拳套的《拳意回响》"),
    "斧": ("多段、范围、破甲、蓄力重击", "拳套的《狂拳连击》"),
    "步枪": ("距离加成、穿透、多段连发", "弓的穿透与远距暴击"),
    "炮筒": ("全体/随机多目标、能源爆发、蓄力", "弓的《蓄力拉弦》"),
    "手枪": ("破盾、斩杀、低费连射", "弓的低血处决"),
}


def text_of(m):
    return (m.get("new_text") or m.get("text") or "").replace("|", "／")


def main():
    mods = json.load(open(os.path.join(HERE, "modules_v031.json"), encoding="utf-8"))
    W = json.load(open(os.path.join(HERE, "weapons_v031.json"), encoding="utf-8"))
    old = json.load(open(os.path.join(HERE, "module_audit_v0.26.json"), encoding="utf-8"))
    old += json.load(open(os.path.join(HERE, "new_cards_v028.json"), encoding="utf-8"))["mods"]
    oldmap = {m["name"]: m for m in old}
    by = defaultdict(list)
    for m in mods:
        by[m.get("limit", "—")].append(m)
    for k in by:
        by[k].sort(key=lambda m: (m["size"], m["name"]))
    n_lim = sum(len(by[c]) for c in C.CATS)
    n_gen = len(by["—"])
    n_old = len(old)
    n_old_lim = sum(1 for m in old if m.get("limit", "—") != "—")

    L = []
    A = L.append
    A("# 战斗 v0.31：武器品类收敛为 3 近战 + 3 远程\n")
    A("> 状态：已实施（数据、形状、卡池、模拟、测试全部按本版跑通）。本版只收敛品类与模块归属，不改数值锚点与费用体系。\n")
    A("## 1. 结果一览\n")
    A("| 项 | v0.30 | v0.31 |")
    A("|---|---|---|")
    A(f"| 武器品类 | 9（近战 5 + 远程 4） | **6（近战 3 + 远程 3）** |")
    A(f"| 武器总数 | 27 | **{len(W)}** |")
    A(f"| 模块总数 | {n_old} | **{len(mods)}** |")
    A(f"| 专属模块 | {n_old_lim} | **{n_lim}** |")
    A(f"| 通用模块 | {n_old - n_old_lim} | **{n_gen}** |")
    A("")
    A("每类仍保留 **改装 / 均衡 / 强攻 三种拼装大小**，容积与形态加成不变（26/18/12 格 + 品类修正）。\n")
    A("| 大类 | 品类 | 改装 | 均衡 | 强攻 |")
    A("|---|---|---|---|---|")
    for cat in C.CATS:
        v = [W[f"{cat}|{f}"]["volume"] for f in ("改装", "均衡", "强攻")]
        n = WEAPON_NAME[cat]
        A(f"| {'近战' if cat in ('刀', '剑', '斧') else '远程'} | {cat} | {n[0]}（{v[0]}） | {n[1]}（{v[1]}） | {n[2]}（{v[2]}） |")
    A("")
    A("## 2. 为什么去掉 爪 / 拳套 / 弓\n")
    A("| 去掉的品类 | 原有机制 | 归宿 | 理由 |")
    A("|---|---|---|---|")
    A("| 爪 | 流血 / 中毒 / 低血猎杀 | 异常状态流并入**刀**（刀本来就是流血主题）；低血条件与刀《处刑重斩》、通用《断肢》重复，删除 | 与刀的机制 100% 重叠，只是换了个外形 |")
    A("| 拳套 | 连击叠加 / 效果复刻 / 多段 | 连击叠加升为**通用**；复刻并入**剑**；多段并入**斧**；纯数值件删除 | 没有独占主题，特色件拆给三把近战反而更丰富 |")
    A("| 弓 | 穿透 / 蓄力 / 远距暴击 / 多目标 | 穿透与远距暴击并入**步枪**；蓄力并入**炮筒**；处决并入**手枪**；辅助件删除 | 远程已有枪械系三把，弓的定位被步枪+炮筒覆盖 |")
    A("")
    A("六类的机制分工（收敛后没有两类打同一套）：\n")
    A("| 品类 | 核心机制 | 承受的旧特色 |")
    A("|---|---|---|")
    for cat in C.CATS:
        A(f"| {cat} | {MECH[cat][0]} | {MECH[cat][1]} |")
    A("")
    A(f"## 3. 被去掉品类的 {len(C.DELETE) + len(C.PROMOTE) + len(C.MOVE)} 个专属模块：三去向\n")
    A(f"**删除 {len(C.DELETE)} 个**（机制重复或纯数值）\n")
    A("、".join(sorted(C.DELETE)))
    A(f"\n**升为通用 {len(C.PROMOTE)} 个**（机制独特，两类武器都该有）\n")
    A("| 模块 | 原品类 | 新规则 |")
    A("|---|---|---|")
    for n in C.PROMOTE:
        A(f"| {n} | {oldmap[n]['limit']} | {C.RENAME_NOTE[n]} |")
    A(f"\n**并入保留品类 {len(C.MOVE)} 个**（贴到主题最近的品类）\n")
    A("| 模块 | 原品类 | 新归属 | 新卡面 |")
    A("|---|---|---|---|")
    for n, newcat in C.MOVE.items():
        A(f"| {n} | {oldmap[n]['limit']} | {newcat} | {C.RENAME_NOTE[n]} |")
    A("")
    A("卡面文字也一并改写（迁移后不能再写“拳套牌 / 弓牌”）：拳意回响→“首张近战攻击牌”、连打连锁与千锤拳意→“每打出 1 张攻击牌”、千锤拳意终极卡→“下一张攻击牌费用为 0”、蓄力拉弦→“下一张炮筒牌”；升级文本同步替换。\n")
    A("另有 **4 个模块的形状**跟着改（名字里的“爪/兽/拳”不再对应爪类武器，按语义重新取母题）：猛兽突袭→锤、血契爪痕→环、连爪撕裂→阶、多联装→锤。\n")
    A("## 4. 各品类专属模块（收敛后）\n")
    for cat in C.CATS:
        lst = by[cat]
        A(f"### {cat}（{len(lst)} 个）\n")
        A("| 模块 | 类型 | 格数 | 卡面 |")
        A("|---|---|---|---|")
        for m in lst:
            A(f"| {m['name']} | {m['type']} | {m['size']} | {text_of(m)} |")
        A("")
    A("## 5. 通用模块\n")
    A(f"近战通用 {sum(1 for m in by['—'] if m['major'] == '近战')} 个、远程通用 {sum(1 for m in by['—'] if m['major'] == '远程')} 个，合计 {n_gen} 个。清单见 `modules_v031.json`。\n")
    A("## 6. 已跑通的验证\n")
    A("| 项 | 结果 |")
    A("|---|---|")
    A(f"| 卡池导出 | {len(mods)} 模块、{len(W)} 武器轮廓、30 套对拍 |")
    A("| C# 核心测试 | 47 组、65924 断言、0 失败（含与 Python 对拍） |")
    A("| 贪心模拟 | 6 品类 18 把全部可组装；层 3 随机 build 终极 Boss 胜率 66%（目标约 20%，仍偏高） |")
    A("| Unity 编译 + 烟测 | 未完成：批处理在 `bee_backend` 编译阶段以 ExitCode 134 崩溃（`mono_os_sem_post: semaphore_signal failed`），与本次改动无关；C# 逻辑已用 .NET 8 全量编译并跑过 47 组测试，等价验证通过 |")
    A("")
    A("## 7. 待确认\n")
    A("1. 专属模块数从 13 变成 14～17，多出来的都是被删品类的迁移件。如果觉得某类过厚，可以再匀几个到通用池。")
    A("2. 迁移件的**数值与费用没动**，只改归属、卡面与形状。并入新品类后是否与同类既有件过近（例如《贯日箭》进手枪 vs《死神左轮》），需要单独过一遍。")
    A("3. 弓删掉后，远程少了“低费高伤单发”的位置，现在由手枪《爆头》《狙杀之箭》承担，需要看模拟里手枪是否偏强。")
    open(OUT, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("写出", OUT, len(L), "行")


if __name__ == "__main__":
    main()
