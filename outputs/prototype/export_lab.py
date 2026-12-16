"""导出拼装实验数据：1 把武器（剑，改装容积 27 格）+ 15 个候选模块（与 weapon_module_proto.py 同种子）。

输出 Unity 可读的 Resources/AssemblyLab/lab.json（格子用 "r,c r,c" 字符串，避免 JsonUtility 不支持二维数组）。
"""
import json
import os
import sys

sys.path.insert(0, "/Users/vjayyi/WeChatProjects/mygame/outputs/balance")
sys.path.insert(0, "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype")

import gsim_grid as G  # noqa: E402
import weapon_shapes as W  # noqa: E402
from weapon_module_proto import SEED, pick_modules  # noqa: E402

OUT = "/Users/vjayyi/WeChatProjects/mygame/unity/ProbabilityEdge/Assets/ProbabilityEdge/Resources/AssemblyLab/lab.json"


def enc(cells):
    return " ".join(f"{r},{c}" for r, c in sorted(cells))


def main():
    wcells, _ = W.build("剑", 27)
    mods = pick_modules(SEED["剑"], 15)
    data = {
        "weapon": {"name": "剑", "volume": 27, "form": "改装", "cells": enc(wcells)},
        "modules": [
            {"id": i, "name": name, "type": m["type"], "size": m["size"], "shape": m["shape"],
             "cells": enc(G.SHAPE_CELLS[m["shape"]])}
            for i, (name, m) in enumerate(mods)
        ],
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("written", OUT, "modules", len(data["modules"]), "weapon cells", len(wcells))


if __name__ == "__main__":
    main()
