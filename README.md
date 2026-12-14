# MiTV Toolkit — 小米/HyperOS 电视安全 ADB 工具

给小米电视去广告、换桌面、黑屏救援用的小工具。核心原则：**先 dry-run、只禁用不卸载、每一步可逆**。

## 为什么做这个

网上去广告脚本大多一上来就禁用原桌面。实测 HyperOS 上这一步可能让电视重启后黑屏，
Home 键还会被系统锁回原桌面，第三方桌面的守护进程抢不回来。这个工具把顺序和护栏写死：

1. 先备份包列表，再禁用广告/统计/推送包（`pm disable-user`，可恢复，绝不卸载）。
2. 原桌面在保护名单里，通用 debloat 拒绝碰它。
3. 禁用原桌面是单独的高风险命令，必须显式加风险确认参数。
4. 黑屏救援是一条命令：重新启用原桌面，先救活再说，别急着恢复出厂。
5. 所有命令默认 dry-run，只打印将要执行的 adb 命令；加 `--yes` 才真正执行。

## 用法

前置：电视开 ADB 调试（设置 → 账号与安全 → ADB 调试），电脑装好 platform-tools，
电视和电脑在同一 Wi-Fi。

```bash
# 检查连接（dry-run）
python3 mitv_toolkit.py --host 192.168.1.50 check

# 备份包列表
python3 mitv_toolkit.py --host 192.168.1.50 --yes backup

# 去广告（先看 dry-run 输出，确认后再加 --yes）
python3 mitv_toolkit.py --host 192.168.1.50 debloat
python3 mitv_toolkit.py --host 192.168.1.50 --yes debloat

# 恢复
python3 mitv_toolkit.py --host 192.168.1.50 --yes restore

# 装 APK（文件和工具放同一文件夹；.apk.1 后缀会被拦下并提示改名）
python3 mitv_toolkit.py --host 192.168.1.50 --yes install SomeLauncher.apk

# 设默认桌面（先按 Home 验证，再重启验证）
python3 mitv_toolkit.py --host 192.168.1.50 --yes set-home com.example.home/.MainActivity

# 重启黑屏救援
python3 mitv_toolkit.py --host 192.168.1.50 --yes rescue-home
```

用完记得在电视设置里**关掉 ADB 调试**——5555 是明文端口。

## 踩坑记录

见 [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)：脚本放错文件夹、APK 被改名 `.apk.1`、
电视未授权、Home 键被锁、重启黑屏，都有对应的判断和处理。

## 测试

```bash
python3 -m unittest discover -s tests -v
```

## 许可

MIT。去广告包列表来自公开的 MiTV debloat 经验，不同型号/系统版本包名可能不同，
不存在的包会被跳过报错提示；欢迎提 issue 补充你的型号和包名。
