# DJI Goggles N3 (`zv300`) 实机核验与移植状态

本分支（`feat/n3-zv300`）已在 **DJI Goggles N3（`e3t_zv300`）** 实机上通过 ADB Root 完成全部只读硬件、分区、输入设备与动态库符号核验，并完成了代码适配与 ARM64 NDK 交叉编译。

## 一、实机只读核验结果（全部通过）

| 核验项 | N3 实机结果 | 与 G3 (`zv902`) 兼容性 |
|---|---|---|
| 产品与固件 | `e3t_zv300` / `01.00.09.00`（`ro.dji.build.version=10.00.59.41`） | 已写入 `contract/firmware.json` |
| 内核版本 | `Linux 5.4.123-rt59-g9f5c230d0af7-ab29024 aarch64` | ARM64 Bionic ABI 一致 |
| 分区与挂载 | `/vendor` (`mmcblk0p16`, 138MB ro)、`/data` (`mmcblk0p22`, 488MB rw)、`/cache/upgrade_test` 存在 | 100% 一致 |
| 按键输入设备 | `event0` (`gpio_keys`)、`event3` (`omc_keys`) | 100% 一致 |
| 显示与 UI 渲染符号 | `duss_hal_display_push_frame`、`duss_hal_display_plane_blending_set`、`duss_hal_attach_disp`、`duss_hal_attach_ion_mem`、`CoreRoot__DoesNeedUpdate`、`EwProcessSignals` | 100% 匹配 |
| 原生菜单注入符号 | `MxBindableAbstractMenu_Reload`、`__vmt_DuThemedControlsMoreMenu`、`MxBindableAbstractMenu_AddItemFromData`、`MxBindableAbstractMenu_Postreload`、`EwNewStringUtf8` | 100% 匹配（原生支持中文菜单） |
| 主屏背景模组差异 | 原厂文件为 `/system/etc/extern_bitmap/background_disconnect_bright.jpg`，获取函数为 `ZV300Resources_GetBackgroundExternalBitmap` | **已在 `mods/background/background.c` 同时兼容 G3 与 N3** |
| OSD 字体与按键音效 | `MxDisplayPort{BF,INAV}{Auto,HD}Font`、`EwLoadResource`、`EwFntLoadGlyph`、`buzzer_play`、`BuzzerManager` | 100% 匹配 |

## 二、已完成的构建产物

```powershell
$env:ANDROID_NDK_HOME = 'd:\android-env\sdk\ndk\28.2.13676358'
.\tg.cmd dev build --only=core.display,core.hub,core.link,core.menu,core.settings,background,osd_fonts,sounds
```

* 本地构建产物：`out/tinkerglass-0.3.0-zv300.zip`（8 个模块，39 个文件，代码体积 **2628 KB**，零报错、零警告，包含完整简体中文字库与汉化控制台）。

## 三、刷机前置条件（SELinux 状态说明）

* 当前 N3 通过 ADB 连接后处于 `uid=0(root)` (`u:r:su:s0`)，但内核 **SELinux 仍处于 `Enforcing` 模式**（`getenforce` 返回 `Permission denied`）。
* `tinkerglass` 的会话启动与安装（`requirePermissive`）要求内核处于 **SELinux `Permissive`** 状态（否则 `su` 域无法 `runcon` 切入 `u:r:dji_services:s0` 或挂载 `/vendor`），而 `contract/firmware.json` 中原有的两个 `selinux_state` 物理地址仅适用于 G3 内核。
* 当 N3 已处于 SELinux `Permissive`（`getenforce` 输出 `Permissive` 或 `/sys/fs/selinux/enforce` 为 `0`）后，即可直接执行纯内存无损验证：

```powershell
$env:PATH = "d:\android-env\sdk\platform-tools;$env:PATH"
.\tg.cmd dev push --bundle=out\tinkerglass-0.3.0-zv300.zip background osd_fonts sounds
```
