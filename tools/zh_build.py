# -*- coding: utf-8 -*-
"""
zh_build.py — 生成中文字模和中英文双版本字符串头文件（余温汉化）

原理（已从源码确认）：
  着色器字形寻址：ch 32..127 -> 槽 0..95（ASCII）；ch >= 160 -> 槽 96..191（原拉丁扩展）
  每槽 16x32 像素灰度，共 192*512 = 98304 字节。
  汉字画在 16x16 方框内、在 16x32 格子里垂直居中（屏幕上渲染成 32x32）。

产物：
  source/menu/font_zh.bin   中文字模（ASCII 部分同原版，槽 96..191 换成汉字）
  source/mihawk/zh.h        ZH_* 宏：定义 ZH_CN 时是中文，否则是原英文
"""
import os, sys, json, re
from PIL import Image, ImageDraw, ImageFont

GW, GH = 16, 32
SLOTS = 123

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_ASCII = r"C:\Windows\Fonts\consola.ttf"
FONT_CJK   = r"C:\Windows\Fonts\simsun.ttc"

# 英文原文 -> 简体中文。英文原文同时用作不开 ZH_CN 时的回退。
T = {
    "Frame generation":           "帧生成",
    "Frame rate (real / shown)":  "帧率 真实/显示",
    "FPS lock":                   "帧率锁定",
    "Status bar":                 "状态栏",
    "Character fix":              "角色修复",
    "Picture  >":                 "图像 >",
    "Game patches  >":            "游戏补丁 >",
    "Save and close":             "保存并关闭",
    "Sharpness":                  "锐化",
    "Colour":                     "色彩",
    "HUD from the real frame":    "HUD用真实帧",
    "Camera cuts":                "镜头切换",
    "Back":                       "返回",
    "Motion blur off":            "关闭动态模糊",
    "Weather variation fix":      "天气变化修复",
    "Performance graphics":       "性能画质",
    "XML patches":                "XML补丁",
    "Your XML patches (%d)  >":   "你的XML补丁(%d) >",
    "On":                         "开",
    "Off":                        "关",
    "Apply":                      "应用",
    "Ignore":                     "忽略",
    "N/A":                        "不可用",
    "Low":                        "低",
    "Medium":                     "中",
    "High":                       "高",
    "Subtle":                     "淡",
    "Vivid":                      "鲜艳",
    "Cinema":                     "电影",
    "PICTURE  ·  APPLIES AT ONCE":  "图像 · 立即生效",
    "GAME PATCHES  ·  NEXT LAUNCH": "游戏补丁 · 下次启动",
    "XML PATCHES (%d)  ·  %s":      "XML补丁(%d) · %s",
    "NEXT LAUNCH":                  "下次启动",
    "SET TO IGNORE":                "已设为忽略",
    # ---- v0.1.11 玻璃菜单补漏 ----
    "Quick on/off: %s":             "快捷键: %s",
    "No FPS lock at 40 / 80":       "40/80 无法锁帧",
}

# 主菜单说明行（gk_menu.h 的 d 串），中文模板
DESC = {
    "ZH_DESC_FG":     ("每真实帧生成一帧",
                       "One generated frame per real frame."),
    "ZH_DESC_RATE_NEW": ("下次启动生效 · 本次 %s 帧",
                       "Next launch. This session: %s FPS."),
    "ZH_DESC_RATE":   ("游戏目标 · 下次启动生效",
                       "Game target. Applies at the next launch."),
    "ZH_DESC_LOCK_NO": ("40 以上不锁帧",
                       "No lock at 40: the game runs at 40+."),
    "ZH_DESC_LOCK_ON": ("锁 %d 帧 · 显示 %d 帧",
                       "Holds the game at %d FPS (%d shown)."),
    "ZH_DESC_LOCK_OFF": ("关 · 游戏可超 %d 帧",
                       "Off: the game may run past %d FPS."),
    "ZH_DESC_FPS":    ("顶部显示 FPS CPU GPU RAM",
                       "FPS, CPU, GPU and RAM at the top."),
    "ZH_DESC_CF":     ("角色用真实帧 · 无镜头切换",
                       "Player from the real frame (no cuts)."),
    "ZH_DESC_PIC":    ("锐化 色彩 HUD 镜头切换",
                       "Sharpness, colour, HUD and camera cuts."),
    "ZH_DESC_XML":    ("找到 %d 个XML · 已开 %d 个",
                       "%d XML entr%s found, %d switched on"),
    "ZH_DESC_CLOSE":  ("保存设置并关闭",
                       "Saves the settings and closes."),
}

# 需要原样保留控制字节（按钮图标）的串：{I1}{I2}{I3} 会被换成图标字节
EXTRA_RAW = {
    "ZH_HDR_FG":        ("    %d 真实  |   %d 显示  |   %s",
                         "    %d REAL  |   %d SHOWN  |   %s", ()),
    "ZH_HDR_NOFG":      ("    %d 真实  |   帧生成关  |   %s",
                         "    %d REAL  |   FRAME GEN OFF  |   %s", ()),
    "ZH_SEL_CHG_BACK":  ("    {I1}  选择     {I2}  切换     {I3}  返回",
                         "    \xc2\x84  Select     \xc2\x80  Change     \xc2\x81  Back",
                         ("\xc2\x84", "\xc2\x80", "\xc2\x81")),
    "ZH_SEL_CHG_CLOSE": ("    {I1}  选择     {I2}  切换     {I3}  关闭",
                         "    \xc2\x84  Select     \xc2\x80  Change     \xc2\x81  Close",
                         ("\xc2\x84", "\xc2\x80", "\xc2\x81")),
    "ZH_APPLIES_COLD":  ("  下次启动生效 · 冷启动",
                         "  Applies at the next launch (cold reboot)", ()),
}


EXTRA = {
    "ZH_AUTHOR_SUFFIX": ("  ·  余温汉化", ""),
    "ZH_CREDIT":        ("汉化 余温 · github.com/lzq960605", ""),
    "ZH_NOTIFY_READY":  ("%s %s 余温汉化: 等待 GTA VI (按住 L1+R1+触控板 开菜单)",
                         "%s %s: waiting for GTA VI (menu: hold L1+R1+Touchpad)"),
}

# ---- 唯一汉字 -> 槽位
chars, seen = [], set()
_raw_texts = []
for zh, _en, _ic in EXTRA_RAW.values():
    _raw_texts.append(zh.replace("{I1}", "").replace("{I2}", "").replace("{I3}", ""))
for zh in list(T.values()) + [v[0] for v in EXTRA.values()] + [v[0] for v in DESC.values()] + _raw_texts:
    for ch in zh:
        if ord(ch) > 127 and ch not in seen:
            seen.add(ch); chars.append(ch)
if len(chars) > SLOTS:
    sys.exit(f"需要 {len(chars)} 个汉字，超过 {SLOTS} 个槽位")
print(f"汉字 {len(chars)} 个（上限 {SLOTS}）")

CMAP = {ch: (0xA0 + i if i < 96 else 0x85 + (i - 96)) for i, ch in enumerate(chars)}

def cstr(zh):
    out = []
    for ch in zh:
        if ord(ch) < 128:
            out.append('"%s"' % ch.replace('\\', '\\\\').replace('"', '\\"'))
        else:
            out.append('"\\x%02X"' % CMAP[ch])
    return " ".join(out)

def macro_name(en):
    if en.startswith("__"):
        return "ZH_" + en.strip("_")
    n = "ZH_" + "".join(c if c.isalnum() else "_" for c in en).upper()
    while "__" in n:
        n = n.replace("__", "_")
    return n.strip("_")

# ---- 字模
def build_font():
    atlas = bytearray((96 + SLOTS) * GW * GH)

    font = ImageFont.truetype(FONT_ASCII, 21)
    img = Image.new("L", (GW, GH), 0)
    d = ImageDraw.Draw(img)
    for i, code in enumerate(range(32, 128)):
        d.rectangle([0, 0, GW - 1, GH - 1], fill=0)
        sx, sy, ex, ey = d.textbbox((0, 0), chr(code), font=font)
        d.text(((GW - (ex - sx)) // 2 - sx, 4 - sy), chr(code), font=font, fill=255)
        base = i * GW * GH
        atlas[base:base + GW * GH] = img.tobytes()

    cjk = ImageFont.truetype(FONT_CJK, 14)
    for i, ch in enumerate(chars):
        d.rectangle([0, 0, GW - 1, GH - 1], fill=0)
        sx, sy, ex, ey = d.textbbox((0, 0), ch, font=cjk)
        d.text(((GW - (ex - sx)) // 2 - sx, (GH - (ey - sy)) // 2 - sy), ch, font=cjk, fill=255)
        base = (96 + i) * GW * GH
        atlas[base:base + GW * GH] = img.tobytes()
    return bytes(atlas)

font_path = os.path.join(REPO, "source", "menu", "font_zh.bin")
open(font_path, "wb").write(build_font())
print(f"font_zh.bin {os.path.getsize(font_path)} 字节")

# ---- zh.h
L = ["/* 简体中文（余温汉化 · github.com/lzq960605）",
     " * Build with -DZH_CN to get the Chinese menu; without it every ZH_* macro is",
     " * the original English text, so a normal build is unchanged.",
     " * One CJK character is one byte (0xA0 + slot); the font lives in font_zh.bin. */",
     "#pragma once", "", "#ifdef ZH_CN", ""]
for en, zh in T.items():
    L.append(f'#define {macro_name(en):<34} {cstr(zh)}')
for name, (zh, en) in EXTRA.items():
    L.append(f'#define {name:<34} {cstr(zh)}')
for name, (zh, en, icons) in EXTRA_RAW.items():
    zt = zh
    for i, ic in enumerate(icons, 1):
        zt = zt.replace("{I%d}" % i, "\x00RAW%d\x00" % i)
    parts = []
    for seg in zt.split("\x00"):
        if not seg:
            continue
        m = re.fullmatch(r"RAW(\d)", seg)
        if m:
            parts.append('"%s"' % "".join("\\x%02X" % b for b in icons[int(m.group(1)) - 1].encode("latin-1")))
        else:
            parts.append(cstr(seg))
    L.append(f'#define {name:<34} {" ".join(parts)}')
for name, (zh, en) in DESC.items():
    L.append(f'#define {name:<34} {cstr(zh)}')
L += ["", "#else", ""]
for en in T:
    L.append(f'#define {macro_name(en):<34} "{en}"')
for name, (zh, en) in EXTRA.items():
    L.append(f'#define {name:<34} "{en}"')
for name, (zh, en) in DESC.items():
    L.append(f'#define {name:<34} "{en}"')
for name, (zh, en, icons) in EXTRA_RAW.items():
    out = []
    for b in en.encode("latin-1"):
        ch = chr(b)
        if b >= 128:
            out.append('"\\x%02X"' % b)
        elif ch == '"':
            out.append('"\\""')
        elif ch == "\\":
            out.append('"\\\\"')
        else:
            out.append('"%s"' % ch)
    L.append(f'#define {name:<34} {" ".join(out)}')
L += ["", "#endif", "", "/* 中文版字体没有度数符号槽位，直接省略 */",
      "#ifdef ZH_CN", "#define GK_DEG \"\"", "#else", "#define GK_DEG \"\\xb0\"", "#endif", ""]
zh_h = os.path.join(REPO, "source", "mihawk", "zh.h")
open(zh_h, "w", encoding="utf-8", newline="\n").write("\n".join(L))
print(f"zh.h -> {zh_h}")

json.dump({"macros": {en: macro_name(en) for en in T}, "chars": "".join(chars)},
          open(os.path.join(REPO, "zh_map.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("zh_map.json 更新")
