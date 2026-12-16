"""v0.31 品类收敛：9 品类 -> 3 近战 + 3 远程，每类仍保留 改装/均衡/强攻 三种拼装大小。

保留：近战 刀/剑/斧；远程 步枪/炮筒/手枪。去掉：爪、拳套、弓。
被去掉品类的 39 个专属模块，按“三去向”处理：
- 删除：与该品类已有通用/专属机制重复，或纯数值件（22 个）
- 升为通用：机制独特且通用池没有，两类武器都能用（5 个）
- 并入保留品类的专属：特色贴到主题最接近的品类（12 个）

输出 modules_v031.json（218 个模块）与 weapons_v031.json（18 把）供后续脚本与 Unity 卡池使用。
"""
# ruff: noqa: E501
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_MODS = os.path.join(HERE, "modules_v031.json")
OUT_WEAPONS = os.path.join(HERE, "weapons_v031.json")

MELEE = ("刀", "剑", "斧")
RANGED = ("步枪", "炮筒", "手枪")
CATS = MELEE + RANGED
FORMS = ("改装", "均衡", "强攻")
VOL_FIX = {"刀": 0, "剑": 1, "斧": -2, "步枪": 0, "炮筒": -2, "手枪": 1}
FORM_VOL = {"改装": 26, "均衡": 18, "强攻": 12}

# 删除：与现有机制重复或纯数值，不再单独占位
DELETE = {
    # 爪：流血/中毒流已被通用《倒钩》《毒刃》《割裂》覆盖，纯数值与低血条件与《断肢》《处刑重斩》重复
    "龙爪裂空", "倒刺垦", "撕咬印", "麻痹腺", "猎息", "撕裂反射", "噬魂爪", "狂猎本能",
    # 拳套：加速/复刻/击晕/纯数值与通用件重复
    "护拳垫", "疾风步", "寸拳", "碎岩拳", "破势拳", "崩拳",
    # 拳套：本回合每次攻击 +1 与《连爪撕裂》（升通用）完全重复
    "连击拳", "连环拳",
    # 弓：辅助/标记/穿透数值/散射与通用件重复
    "轻量弓臂", "穿透箭头", "猎杀标记", "多重箭", "瞬息步", "连珠箭雨",
    "破风箭",  # 低血 +2 与手枪《处决弹》《狙杀之箭》重复，穿透与步枪《穿刺箭》重复
}
# 升为通用（limit 改为 —，保留原大类）
PROMOTE = {
    "连爪撕裂": "近战",  # 本回合每次攻击 +1（可叠加）：拳套的“连击势”，近战都该有
    "连打连锁": "近战",  # 每打出攻击牌回 1 能源：节奏引擎，不限品类
    "千锤拳意": "近战",  # 每张攻击让下一张 -1：费用递减引擎
    "崩岳连拳": "近战",  # 分 3 段结算：多段模板
    "游猎步伐": "远程",  # 护盾 + 下回合首次攻击：远程防御模板
}
# 并入保留品类的专属（原品类 -> 新品类），特色贴到主题最接近的品类
MOVE = {
    # 爪的异常状态流 -> 刀（刀本来就是流血主题）
    "血契爪痕": "刀", "猛兽突袭": "刀", "撕裂涟漪": "刀", "蚀骨连击": "刀",
    # 拳套的“效果复刻” -> 剑（剑是防御-反击-共鸣主题，复刻防御节奏最贴）
    "拳意回响": "剑",
    # 拳套的“额外结算一段” -> 斧（斧是多段/范围重击）
    "狂拳连击": "斧",
    # 弓的穿透/远距暴击 -> 步枪
    "穿刺箭": "步枪", "百步穿杨": "步枪",
    # 弓的蓄力/散射 -> 炮筒
    "蓄力拉弦": "炮筒",
    # 弓的低血处决 -> 手枪（手枪是破盾/斩杀主题）
    "贯日箭": "手枪", "狙杀之箭": "手枪",
}

# 改名备注：并入新品类后，卡面里的“拳套/弓/爪”字样要换成新品类
RENAME_NOTE = {
    "拳意回响": "本回合首张近战攻击牌效果再结算 50%",
    "狂拳连击": "本卡额外结算 1 段",
    "连爪撕裂": "本回合每次攻击 +1（可叠加）",
    "连打连锁": "每打出 1 张攻击牌回复 1 能源（本回合上限 1）；抽 1 张；护盾 +1",
    "千锤拳意": "每打出 1 张攻击牌，下一张费用 -1（可叠加，最低 0）；护盾 +9",
    "崩岳连拳": "伤害 +14，分 3 段结算",
    "游猎步伐": "护盾 +8，下回合首次攻击 +2",
    "血契爪痕": "本回合你的攻击命中异常状态目标时回复 2 生命；护盾 +6",
    "猛兽突袭": "伤害 +14；异常状态目标额外 +3",
    "撕裂涟漪": "附加流血 6，中毒 1",
    "蚀骨连击": "伤害 +6；每层流血/中毒额外 +1（上限 +3）",
    "穿刺箭": "伤害 +7；穿透，身后一名敌人受到 +2",
    "百步穿杨": "伤害 +14；若目标距离 3 以上，必定暴击（+50%）",
    "蓄力拉弦": "下一张炮筒牌伤害 +7",
    "贯日箭": "伤害 +16；生命低于 30% 目标击杀判定，溢出伤害转移",
    "狙杀之箭": "伤害 +12；生命低于 50% 目标额外 +4",
}


# v0.28 候选卡用的是 text/value/ult，审核表用的是 new_text/v1/new_ult；这里统一字段，下游只读一套
FIELD_ALIAS = {"text": "new_text", "value": "v1", "ult": "new_ult"}


def normalize(m, src):
    r = dict(m)
    for a, b in FIELD_ALIAS.items():
        if b not in r and a in r:
            r[b] = r[a]
    if "up_text" not in r:
        r["up_text"] = r.get("new_text", "")
    if "up_cost" not in r:
        r["up_cost"] = r.get("cost", 0)
    if "new_cost" not in r:
        r["new_cost"] = r.get("cost", 0)
    if "supply_tier" not in r:
        r["supply_tier"] = r.get("tier", "")
    if "A" not in r:
        r["A"] = 0
    if "D" not in r:
        r["D"] = 0
    r["_src"] = src
    return r


# 卡面文字替换：迁移后“拳套牌 / 弓牌”不再成立，按新归属改写（base 与升级文本都替换）
TEXT_FIX = {
    "拳意回响": [("首张拳套攻击牌", "首张近战攻击牌")],
    "连打连锁": [("每打出1张拳套攻击牌", "每打出1张攻击牌")],
    "千锤拳意": [("每打出1张拳套攻击牌", "每打出1张攻击牌")],
    "狂拳连击": [("伤害 +13，本卡额外结算1段", "伤害 +14，本卡额外结算1段"),
                 ("伤害 +18，本卡额外结算1段", "伤害 +19，本卡额外结算1段")],
    "连爪撕裂": [("伤害 +7；本回合每次攻击 +1", "伤害 +7；本回合每次攻击 +1")],
    "游猎步伐": [("护盾+8，下回合首次攻击+2", "护盾 +8，下回合首次攻击 +2"),
                 ("护盾+8，接下来 2 回合每回合首次攻击 +2", "护盾 +8，接下来 2 回合每回合首次攻击 +2")],
    "蓄力拉弦": [("下一张弓牌伤害+7", "下一张炮筒牌伤害 +7"),
                 ("接下来 2 张弓牌伤害各 +7", "接下来 2 张炮筒牌伤害各 +7")],
}

# 终极卡文字替换（同一套品类词问题）
ULT_FIX = {
    "千锤拳意": [("本回合下一张拳套攻击牌费用为0", "本回合下一张攻击牌费用为 0")],
}


def fix_text(m):
    for key in ("new_text", "up_text"):
        t = m.get(key) or ""
        for a, b in TEXT_FIX.get(m.get("name"), []):
            t = t.replace(a, b)
        if t:
            m[key] = t
    u = m.get("new_ult") or ""
    for a, b in ULT_FIX.get(m.get("name"), []):
        u = u.replace(a, b)
    if u:
        m["new_ult"] = u
    return m


def load_all():
    audit = json.load(open(os.path.join(HERE, "module_audit_v0.26.json"), encoding="utf-8"))
    new = json.load(open(os.path.join(HERE, "new_cards_v028.json"), encoding="utf-8"))["mods"]
    rows = [fix_text(normalize(m, "audit")) for m in audit] + [fix_text(normalize(m, "new")) for m in new]
    return rows


def converge(rows):
    out = []
    for m in rows:
        name, limit = m["name"], m.get("limit", "—")
        if name in DELETE:
            continue
        if limit in CATS:
            out.append(m)
            continue
        if limit == "—":
            out.append(m)
            continue
        # 以下是 爪/拳套/弓 的专属
        if name in PROMOTE:
            m = dict(m, limit="—", major=PROMOTE[name], _moved="通用")
            m["_note"] = RENAME_NOTE.get(name, "")
            out.append(m)
        elif name in MOVE:
            m = dict(m, limit=MOVE[name], _moved="并入" + MOVE[name])
            m["_note"] = RENAME_NOTE.get(name, "")
            out.append(m)
        else:
            # 被删品类的专属模块必须显式归类，否则静默丢数据
            raise AssertionError("未归类的被删品类专属模块：" + name + "（" + limit + "）")
    return out


def check(rows):
    from collections import Counter
    by_limit = Counter(m.get("limit", "—") for m in rows)
    by_major = Counter(m["major"] for m in rows)
    assert all(k in CATS or k == "—" for k in by_limit), by_limit
    # 大类与品类必须一致
    for m in rows:
        if m.get("limit", "—") in CATS:
            assert m["major"] == ("近战" if m["limit"] in MELEE else "远程"), (m["name"], m["major"], m["limit"])
    return by_limit, by_major


def main():
    rows = load_all()
    before = len(rows)
    conv = converge(rows)
    by_limit, by_major = check(conv)
    for m in conv:
        m.pop("_src", None)
    json.dump(conv, open(OUT_MODS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    weapons = {}
    for cat in CATS:
        for form in FORMS:
            weapons[f"{cat}|{form}"] = dict(cat=cat, form=form, major="近战" if cat in MELEE else "远程",
                                            volume=FORM_VOL[form] + VOL_FIX[cat])
    json.dump(weapons, open(OUT_WEAPONS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("模块 %d -> %d（删除 %d）" % (before, len(conv), before - len(conv)))
    print("专属于各类：", {k: by_limit[k] for k in CATS})
    print("通用：", by_limit["—"], "| 大类：", dict(by_major))
    print("武器：", len(weapons), "把", sorted({v["cat"] for v in weapons.values()}))
    moved = [m for m in conv if m.get("_moved")]
    print("迁移 %d 个：" % len(moved))
    for m in moved:
        print("   %-8s %s  %s" % (m["name"], m.get("_moved"), (m.get("_note") or "")[:40]))


if __name__ == "__main__":
    main()
