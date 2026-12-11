# -*- coding: utf-8 -*-
"""zh_patch.py — 把 gk_menu.h 的英文串换成 ZH_* 宏（对应 zh.h，可开关）"""
import json, os, re, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = os.path.join(REPO, "source", "mihawk", "gk_menu.h")
MAP = json.load(open(os.path.join(REPO, "zh_map.json"), encoding="utf-8"))

def macro_name(en):
    n = "ZH_" + "".join(c if c.isalnum() else "_" for c in en).upper()
    while "__" in n:
        n = n.replace("__", "_")
    return n.strip("_")

src = open(H, encoding="utf-8").read()
orig = src

if '#include "zh.h"' not in src:
    lines = src.split("\n")
    last = max(i for i, l in enumerate(lines) if l.startswith("#include"))
    lines.insert(last + 1, '#include "zh.h"   /* menu text: ZH_CN = Simplified Chinese, otherwise English */')
    src = "\n".join(lines)
    print('已加 #include "zh.h"')

# 页头 / 署名 / 底部
specials = [
    ('"  GTA VI  ·  2X LSFG  ·  " LPZ_VERSION',
     '"  GTA VI  ·  2X LSFG  ·  " LPZ_VERSION ZH_AUTHOR_SUFFIX'),
    ('"    PROSPERO-SK-LSFG"',
     '"    PROSPERO-SK-LSFG" ZH_AUTHOR_SUFFIX'),
    ('"  PICTURE  ·  APPLIES AT ONCE"',
     '"  " ' + macro_name("PICTURE  ·  APPLIES AT ONCE")),
    ('"  GAME PATCHES  ·  NEXT LAUNCH"',
     '"  " ' + macro_name("GAME PATCHES  ·  NEXT LAUNCH")),
    ('"  XML PATCHES (%d)  ·  %s"',
     '"  " ' + macro_name("XML PATCHES (%d)  ·  %s")),
    ('g_msg[0] ? g_msg : ""', 'g_msg[0] ? g_msg : ZH_CREDIT'),
]
for old, new in specials:
    if old not in src:
        print(f"  [跳过] {old[:50]}")
        continue
    src = src.replace(old, new)
    print(f"  [页头] {old[:46]}")

# 普通串：长的先换
items = sorted(MAP["macros"].items(), key=lambda kv: -len(kv[0]))
missing = []
for en, macro in items:
    lit = '"%s"' % en
    if lit not in src:
        missing.append(en)
        continue
    n = src.count(lit)
    src = src.replace(lit, macro)
    print(f"  {en[:40]:<42} x{n}")

if missing:
    print("  未出现: " + ", ".join(missing))

open(H, "w", encoding="utf-8", newline="\n").write(src)
print(f"\n写回 gk_menu.h（{len(orig)} -> {len(src)} 字节）")

left = [l for l in src.split("\n")
        if re.search(r'"(Frame generation|Save and close|Sharpness|Colour|Back|Motion blur|Weather|Performance|XML patches|Status bar|FPS lock|Character fix|Picture|Game patches)', l)]
print("剩余英文菜单串：" + (", ".join(l.strip()[:60] for l in left[:6]) if left else "无 ✓"))
