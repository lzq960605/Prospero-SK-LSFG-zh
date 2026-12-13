# -*- coding: utf-8 -*-
"""ui_line: 中文模式直通字节"""
import io, re

P = r"C:\Users\lzq18\Documents\deepseek-harness\default-workspace\prospero-sk-lsfg\source\mihawk\menu_logic.h"
s = io.open(P, encoding="utf-8").read()

if "#ifdef ZH_CN" in s and "中文模式" in s:
    print("已经改过")
    raise SystemExit

# 找到 ui_line 函数体里的那个 for 循环
m = re.search(r"(void ui_line\(int row, int style, const char \*utf8\) \{\r?\n(?:.*\r?\n){0,6}?)(\s*)(for \(const uint8_t \*s = \(const uint8_t \*\)utf8; \*s && c < MH_UI_COLS; s\+\+\) \{\r?\n(?:.*\r?\n)*?\s*\}\r?\n)", s)
if not m:
    print("没找到 for 循环")
    raise SystemExit

indent = m.group(2)
loop = m.group(3)
zh_loop = (indent + "#ifdef ZH_CN\n"
           + indent + "  /* 中文模式：每个汉字就是单字节（0xA0 + 槽位），原样写进文字缓冲 */\n"
           + indent + "  for (const uint8_t *s = (const uint8_t *)utf8; *s && c < MH_UI_COLS; s++) t[c++] = *s;\n"
           + indent + "#else\n"
           + "".join(indent + "  " + ln.lstrip() + "\n" if ln.strip() else "\n" for ln in loop.split("\n") if ln is not None)
           + indent + "#endif\n")

# 上面拼装容易出错，改成直接字符串替换
old = loop
new = (indent + "#ifdef ZH_CN\n"
       + indent + "  /* 中文模式：每个汉字就是单字节（0xA0 + 槽位），原样写进文字缓冲 */\n"
       + indent + "  for (const uint8_t *s = (const uint8_t *)utf8; *s && c < MH_UI_COLS; s++) t[c++] = *s;\n"
       + indent + "#else\n"
       + indent + "  " + loop.strip() + "\n"
       + indent + "#endif\n")
s = s[:m.start(2)] + new + s[m.end(3):]
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("已插入 ZH_CN 直通")
