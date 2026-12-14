# 踩坑记录（实测）

## 脚本/APK 放错文件夹
现象：`adb` 找不到、APK 装不上。
处理：工具、adb（platform-tools）、APK 放在同一个文件夹里再跑。先跑 `check`。

## APK 变成 .apk.1
现象：从聊天软件传到电脑的 APK 文件名多一个 `.1` 后缀，安装失败。
处理：改回 `.apk`。本工具的 `install` 会直接拦下并提示。

## device unauthorized
现象：连接后报未授权。
处理：看电视屏幕，点允许 ADB/USB 调试，再重试。没点授权之前什么命令都跑不了。

## 按 Home 回到原桌面
现象：第三方桌面装好了，按 Home 还是原桌面，重启也一样。
原因：部分 HyperOS 锁定 Home 键，第三方桌面的无障碍守护抢不回来；
`set-home-activity` 显示成功也不代表 Home 键会去新桌面。
处理：先接受手动点进新桌面；要不要禁用原桌面，看下一条的风险再决定。

## 禁用原桌面后重启黑屏
现象：禁用 `com.mitv.tvhome` 后重启，黑屏进不了桌面。
处理顺序：
1. 先等 1 分钟，有些机器只是慢。
2. 跑救援：`python3 mitv_toolkit.py --host <电视IP> --yes rescue-home`
   通过 ADB 重新启用原桌面。注意恢复 debloat 包的 `restore` 救不了桌面。
3. 还不行再拔电源等 10 秒重开。
4. 最后手段才是恢复出厂。

所以禁用原桌面在本工具里是单独命令，要加
`--i-understand-black-screen-risk`，且禁用后先按 Home 验证、再重启验证。

## 用完关 ADB
5555 端口是明文的，同一局域网谁都能连。折腾完在电视设置里关掉 ADB 调试。
