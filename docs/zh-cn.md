# 简体中文菜单 / Simplified Chinese menu

**汉化：余温 · <https://github.com/lzq960605>**

菜单、状态栏、页面标题和启动通知的简体中文版本。默认构建不受影响：只有加了
`-DZH_CN` 才会变成中文。

## 怎么构建

```bash
ZH=1 PS5_PAYLOAD_SDK=/path/to/ps5-payload-sdk bash build_prospero_sk_lsfg.sh
```

`ZH=1` 会做两件事：

1. 给编译命令加 `-DZH_CN`，`source/mihawk/zh.h` 里的 `ZH_*` 宏就展开成中文；
2. 让 `build.sh` 用 `source/menu/font_zh.bin` 代替 `source/menu/font.bin`。

不加 `ZH=1` 时，`zh.h` 里每个 `ZH_*` 宏都是原来的英文原文，二进制和平常一样。

## 中文是怎么画出来的（不改着色器）

菜单文字是 `gk/menu_gk.comp` 用一个位图字体画的，字形按字节值寻址：

```glsl
if (ch >= 32u && ch < 128u)      gi = ch - 32;         // 槽 0..95   ASCII
else if (ch >= 160u)             gi = ch - 160 + 96;   // 槽 96..191 原拉丁扩展
```

每个槽 16×32 像素、8 位灰度，缓冲区内固定 4096 字节处开始，所以一共 192 个槽。
菜单里没有用到拉丁扩展字符（ç、ã 之类只在开发日志里出现），于是 **槽 96..191
被拿来放汉字**：每个汉字一个字节（`0xA0 + 编号`），在 16×32 的格子里画成 16×16
的方块、垂直居中，屏幕上放大 2 倍后是 32×32，够清楚。

因此：

- **不用重编着色器**（`*.bin` / `*.spv` 保持原样，单元格尺寸 `GW=16, GH=32`、
  列宽 `CW=28` 都没动）；
- 一个汉字占一列（28 px），和英文一个字母一样宽，排版代码不用改；
- 需要的中文不重复字共 86 个，在 96 个槽位以内。

## 怎么改文案

1. 改 `tools/zh_build.py` 里的 `T` 表（英文原文 → 中文）；
2. 跑一次：

```bash
python tools/zh_build.py     # 重新生成 source/menu/font_zh.bin 和 source/mihawk/zh.h
```

如果新增的汉字让总数超过 96，脚本会直接报错——这时要么合并用词，要么把
`font.bin` 的槽位扩到 192 个之外（那就要改着色器，另说）。

`tools/zh_patch.py` 是把 `gk_menu.h` 里的英文字面量换成 `ZH_*` 宏的一次性脚本；
换了文案不需要重跑，改 `T` 表就够了。

## 覆盖范围

| 位置 | 中文 |
| --- | --- |
| 主页面 | 帧生成、帧率 真实/显示、帧率锁定、状态栏、角色修复、图像 >、游戏补丁 >、保存并关闭 |
| 图像页 | 锐化、色彩、HUD用真实帧、镜头切换、返回 |
| 游戏补丁页 | 关闭动态模糊、天气变化修复、性能画质、XML补丁、你的XML补丁 > |
| 取值 | 开 / 关 / 应用 / 忽略 / 不可用 / 低 / 中 / 高 / 淡 / 鲜艳 / 电影 |
| 页面标题 | 图像 · 立即生效 / 游戏补丁 · 下次启动 / XML补丁(n) · %s |
| 标题行 | PROSPERO-SK-LSFG · 余温汉化 |
| 底部 | 汉化 余温 · github.com/lzq960605 |
| 启动通知 | Prospero-SK-LSFG v0.1.11 余温汉化: 等待 GTA VI (按住 L1+R1+触控板 开菜单) |

长描述句（例如「One generated frame per real frame.」）保留英文：96 个槽位放不下
这些句子里用到的字。

## 字模来源

- ASCII 部分：`Consolas` 21 px，和原来的 `mkfont.ps1` 一致；
- 汉字：`Microsoft YaHei` 16 px。

两者都是 Windows 自带字体，只在生成 `font_zh.bin` 时用到，不需要随仓库分发。
