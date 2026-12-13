# -*- coding: utf-8 -*-
"""把 zh_msg() 接到三个 notify() 里"""
import io, os, re

ROOT = r"C:\Users\lzq18\Documents\deepseek-harness\default-workspace\prospero-sk-lsfg\source"
FILES = {
    "auto/main.c":   '../shared/zh_notify.h',
    "mihawk/main.c": '../shared/zh_notify.h',
    "boot3/main.c":  '../shared/zh_notify.h',
}

for rel, inc in FILES.items():
    p = os.path.join(ROOT, rel.replace("/", os.sep))
    s = io.open(p, encoding="utf-8").read()
    changed = []

    # 1) 加 include（放在 brand.h 之后，或 <string.h> 之后）
    if "zh_notify.h" not in s:
        if '#include "../shared/brand.h"' in s:
            s = s.replace('#include "../shared/brand.h"',
                          '#include "../shared/brand.h"\n#include "%s"' % inc, 1)
        elif "#include <string.h>" in s:
            s = s.replace("#include <string.h>",
                          "#include <string.h>\n#include \"%s\"" % inc, 1)
        changed.append("include")

    # 2) notify() 里先走 zh_msg
    old = '''static void notify(const char *msg) {
  char buf[1280], named[256];
  msg = brand_msg(msg, named, sizeof named);'''
    new = '''static void notify(const char *msg) {
  char buf[1280], named[256];
  msg = zh_msg(msg);
  msg = brand_msg(msg, named, sizeof named);'''
    if old in s:
        s = s.replace(old, new, 1)
        changed.append("notify")
    else:
        # 缩进可能不同，用正则兜底
        m = re.search(r"(static void notify\(const char \*msg\) \{\s*\n\s*char buf\[1280\], named\[256\];\s*\n)(\s*)(msg = brand_msg\()", s)
        if m:
            s = s[:m.end(1)] + m.group(2) + "msg = zh_msg(msg);\n" + m.group(2) + m.group(3) + s[m.end(2) + len("msg = brand_msg(") - len("msg = brand_msg("):]
            changed.append("notify(regex)")
        else:
            changed.append("NOTIFY-MISS")

    io.open(p, "w", encoding="utf-8", newline="\n").write(s)
    print(rel, "->", ", ".join(changed))
