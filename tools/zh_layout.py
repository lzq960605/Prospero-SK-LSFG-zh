# -*- coding: utf-8 -*-
"""三项排版修正：数值留位、隐藏英文说明、补回 GK_DEG"""
import io, re

ROOT = r"C:\Users\lzq18\Documents\deepseek-harness\default-workspace\prospero-sk-lsfg\source"
G = ROOT + r"\mihawk\gk_menu.h"
Z = ROOT + r"\mihawk\zh.h"

# ---- 1) zh.h 补 GK_DEG（会被 zh_build.py 覆盖） ----
z = io.open(Z, encoding="utf-8").read()
if "GK_DEG" not in z:
    z = z.rstrip() + """
/* 中文版字体没有度数符号槽位，直接省略 */
#ifdef ZH_CN
#define GK_DEG ""
#else
#define GK_DEG "\\xb0"
#endif
"""
    io.open(Z, "w", encoding="utf-8", newline="\n").write(z)
    print("zh.h: GK_DEG 已补")

# ---- 2) gk_item：数值少于 3 列时补空格，给尖括号留位置 ----
g = io.open(G, encoding="utf-8").read()

old_head = """  char l[2 * MH_UI_COLS + 8];
  const int vv = (int)strlen(value);"""
new_head = """  char l[2 * MH_UI_COLS + 8];
  char val[32];
  snprintf(val, sizeof val, "%s", value);
#ifdef ZH_CN
  { int vlen = (int)strlen(val); while (vlen < 3 && vlen < (int)sizeof val - 2) { val[vlen++] = ' '; } val[vlen] = 0; }
#endif
  const char *vtext = val;
  const int vv = (int)strlen(vtext);"""
if old_head in g:
    g = g.replace(old_head, new_head, 1)
    print("gk_item: 已加数值补位")
else:
    print("gk_item: 头部未匹配")

# 后续把使用 value 的地方换成 vtext
g = g.replace('snprintf(l + n, sizeof l - n, "%s", value);', 'snprintf(l + n, sizeof l - n, "%s", vtext);', 1)

# ---- 3) gk_desc：中文版不画英文说明 ----
m = re.search(r"(static void gk_desc\(int row, const char \*s\) \{\r?\n)", g)
if m and "中文版不显示英文说明" not in g:
    ins = ("#ifdef ZH_CN\n"
           "  (void)s; ui_line(row, 6, \"\"); return;   /* 中文版不显示英文说明 */\n"
           "#endif\n")
    g = g[:m.end(1)] + ins + g[m.end(1):]
    print("gk_desc: 已隐藏英文说明")
else:
    print("gk_desc: 跳过")

io.open(G, "w", encoding="utf-8", newline="\n").write(g)
