# DJI Goggles N3 (`zv300`) 移植检查清单

本分支（`feat/n3-zv300`）用于将 `tinkerglass` 运行时与已完成汉化的眼镜端 UI 框架（含思源黑体子集 `.tgf` 字库）移植到 **DJI Goggles N3（`zv300`）**。

## 硬件与架构对照（已确认）

| 项目 | DJI Goggles 3 (`zv902`) | DJI Goggles N3 (`zv300`) | 迁移影响 |
|---|---|---|---|
| USB VID / PID | `2CA3 / 0020` | `2CA3 / 0020`（实机已确认） | 完全一致 |
| 屏幕分辨率 | 1920×1080（双 Micro-OLED） | 1920×1080（单 3.5" LCD 60Hz） | 中文 `.tgf` 字库与 `core.settings` 布局直接复用 |
| 佩戴检测传感器 | 有（红外距离传感器） | **无** | `keep_awake` 模组无需移植 |
| 开启 ADB 方式 | DUML `0x64`（`tg adb`） | 不同（`0x64` 在 N3 `01.00.0600` 无响应） | 需先具备 ADB 调试环境 |

## 连上 ADB 后的 5 项必测参数

当 N3 已进入 ADB 调试模式后，直接运行只读采集脚本：

```powershell
.\tools\n3_probe.ps1
```

脚本将只读采集以下 5 项信息并输出到终端（不修改 `/system`、不运行任何自检脚本）：
1. **固件与构建号**：`ro.dji.build.version`、`ro.build.display.id`、`uname -a`
2. **分区与挂载状态**：`/vendor`、`/data`、`/cache/upgrade_test`、`getenforce`
3. **按键输入设备**：`/proc/bus/input/devices`（随后用 `getevent -l` 记录 `BACK/OK/UP/DOWN/LEFT/RIGHT`）
4. **`dji_glasses` 关键符号检查**：`MxBindableAbstractMenu_Reload`、`EwNewStringUtf8`、`buzzer_play`、`duss_hal_display_push_frame`
5. **原厂资源路径核对**：主屏背景图、OSD 字体图集路径

## 移植步骤

1. 将 `n3_probe.ps1` 采集结果填入 `contract/platforms/zv300.json` 与 `contract/device.json` / `contract/firmware.json`。
2. 使用 Android NDK 编译最小核心（`tgd` + `core.display` + `core.menu` + 汉化版 `core.settings`）。
3. 通过 `.\tg.cmd dev push` 进行**纯内存无损启动验证**（重启即恢复原厂）。
4. 逐个验证 `background`、`osd_fonts`、`sounds` 模组，确认稳定后再启用持久化安装。
