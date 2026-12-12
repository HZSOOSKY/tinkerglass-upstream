# 眼镜端简体中文汉化说明（DJI Goggles 3）

本分支对 `tinkerglass` 眼镜端应用界面进行了简体中文汉化（保持 Web 管理端与底层配置键值 100% 兼容）。

![DJI Goggles 3 实机中文设置界面](images/settings-on-goggles-zh.png)

## 改动内容

1. **中文字库子集化生成（`device/lib/ui/font/gen_font.py`）**
   - 保留原版 Atkinson Hyperlegible 拉丁/数字/符号字形；
   - 自动扫描眼镜端源码与模组清单，提取全部中文字符及标点（当前 208 个 CJK 字形），使用思源黑体（`NotoSansSC-VF.ttf`，回退微软雅黑/系统 Noto Sans CJK）按基线对齐生成 `body.tgf`、`strong.tgf`、`small.tgf`、`title.tgf`（`mono.tgf` 保持纯拉丁以控制 3 MB 代码体积预算）；
   - 码点按升序排列以支持二分查找。

2. **UI 渲染引擎与原生菜单适配**
   - `device/lib/ui/draw.c`：`glyph()` 升级为 O(log N) 二分查找；修复 `wrap_lines()` 无空格中文自动换行时的 UTF-8 字符截断问题；汉化开关（开/关）、实时、错误、确定/取消及底部操作提示。
   - `device/core/menu/menu.c`：动态解析 `EwNewStringUtf8`（缺失时自动回退 `EwNewStringAnsi`），支持大疆原生“更多”菜单中文副标题渲染。

3. **眼镜端控制台与模组文案汉化**
   - `device/core/settings/settings.c`：汉化全部标签页（主页/应用/设置/日志/系统）、运行时间与存储显示、日志筛选与详情、系统确认弹窗与退出状态页；新增 `opt_label()` 枚举选项中文显示映射，**底层 `config/*.conf` 仍读写原版英文键值**。
   - `mods/keep_awake/`（新增**防息屏**模组）：拦截 `ProximityManager::setAway` 与 `gls_sysmode_{get,push}_proximity`，开启后不戴眼镜也不会息屏，支持在眼镜设置页实时开关（不修改大疆持久化配置库）。
   - `mods/pcdisplay/bridge/pcdisplay_bridge.c`：汉化电脑投屏实时状态文本。
   - 汉化 `device/core/display/mod.json`、`device/core/settings/mod.json`、`mods/background/mod.json`、`mods/keep_awake/mod.json`、`mods/osd_fonts/mod.json`、`mods/pcdisplay/mod.json`、`mods/sounds/mod.json` 中的眼镜端名称、菜单标题/副标题、设置项标签与主页空闲提示。

## 重新生成字库与构建刷写（Windows）

环境要求：Node.js ≥ 24、Python 3 + Pillow、Android NDK r25+、Android platform-tools（`adb`）。

```powershell
# 1. 如修改了中文文案，先重新生成 .tgf 子集字库
python device/lib/ui/font/gen_font.py

# 2. 使用 Android NDK 编译眼镜端 ARM64 二进制与离线包
$env:ANDROID_NDK_HOME = 'd:\android-env\sdk\ndk\28.2.13676358'
$env:PATH = "d:\android-env\sdk\platform-tools;$env:PATH"
.\tg.cmd dev build

# 3. 连接 DJI Goggles 3（固件 01.00.1600），可选纯内存试用或正式安装
.\tg.cmd dev push
.\tg.cmd install --bundle=out\tinkerglass-0.3.0.zip --mods=background,keep_awake,osd_fonts,pcdisplay,sounds
```

## 硬件实测验证

- 设备：DJI Goggles 3（固件 `01.00.1600`）
- 构建产物：`out/tinkerglass-0.3.0.zip`（9 个模块，41 个文件，代码体积 3053 KB，在 3 MB 预算内）
- 实机状态：`v0.3.0-a8da424a` 安装后 5/5 模块加载通过 35 秒健康检查，设置面板中文渲染清晰无缺字。
