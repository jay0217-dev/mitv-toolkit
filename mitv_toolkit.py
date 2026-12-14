#!/usr/bin/env python3
"""Safe ADB helper for Xiaomi / HyperOS TVs.

Design rules learned the hard way:
- Dry-run by default. Mutating commands need an explicit --yes.
- Never uninstall. Debloat only uses `pm disable-user`, which is reversible.
- The stock home launcher is protected: disabling it can leave some
  HyperOS TVs on a black screen after reboot, so it sits behind a
  separate command with an explicit risk flag.
- Preflight checks catch the boring failures first: adb missing,
  APK files renamed to `.apk.1` by chat apps, malformed package names.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

# Ad / analytics / push packages commonly present on MiTV (HyperOS).
# Disabling is per-user and reversible with `restore`.
DEBLOAT_PACKAGES = [
    "com.miui.tv.analytics",
    "com.xiaomi.statistic",
    "com.xm.webcontent",
    "com.mitv.shoplugin",
    "com.mitv.cloudcontrol",
    "com.xiaomi.mitv.tvpush.tvpushservice",
    "com.xiaomi.mitv.tvmanager",
    "com.xiaomi.mitv.healthdiagnosis",
    "com.xiaomi.mitv.karaoke.service",
    "com.xiaomi.gamecenter.sdk.service.mibox",
]

# Never touch these through the generic debloat path.
PROTECTED_PACKAGES = {
    "com.mitv.tvhome",  # stock launcher; disabling can black-screen on reboot
    "com.android.systemui",
    "com.android.settings",
}

PACKAGE_RE = re.compile(r"^[a-zA-Z][\w]*(\.[a-zA-Z][\w]*)+$")
HOST_RE = re.compile(r"^[A-Za-z0-9.\-]+(:\d{1,5})?$")


class ToolkitError(Exception):
    pass


def validate_package(name: str) -> str:
    if not PACKAGE_RE.match(name):
        raise ToolkitError(f"包名格式不对: {name!r}（应形如 com.example.app）")
    return name


def validate_host(host: str) -> str:
    if not HOST_RE.match(host):
        raise ToolkitError(f"电视地址格式不对: {host!r}（应形如 192.168.1.50 或 192.168.1.50:5555）")
    return host if ":" in host else f"{host}:5555"


def validate_apk(path: str) -> Path:
    p = Path(path)
    if p.suffix == ".1" or p.name.endswith(".apk.1"):
        raise ToolkitError(
            f"{p.name} 带 .1 后缀，多半是聊天软件改的名。先改回 .apk 再装。"
        )
    if p.suffix.lower() != ".apk":
        raise ToolkitError(f"不是 APK 文件: {p.name}")
    if not p.is_file():
        raise ToolkitError(f"文件不存在: {p}（脚本和 APK 要放在同一个文件夹里）")
    return p


class Adb:
    """Thin adb wrapper. In dry-run mode it prints instead of executing."""

    def __init__(self, host: str, adb_path: str = "adb", dry_run: bool = True, runner=None):
        self.host = validate_host(host)
        self.adb_path = adb_path
        self.dry_run = dry_run
        self._runner = runner or subprocess.run
        self.executed: list[list[str]] = []

    def _cmd(self, *args: str) -> list[str]:
        return [self.adb_path, "-s", self.host, *args]

    def run(self, *args: str, capture: bool = False) -> str:
        cmd = self._cmd(*args)
        self.executed.append(cmd)
        if self.dry_run:
            print("[dry-run]", " ".join(cmd))
            return ""
        result = self._runner(cmd, capture_output=True, text=True)
        out = (result.stdout or "") + (result.stderr or "")
        if result.returncode != 0:
            raise ToolkitError(f"命令失败: {' '.join(cmd)}\n{out.strip()}")
        if capture:
            return result.stdout or ""
        if out.strip():
            print(out.strip())
        return out

    def connect(self) -> None:
        cmd = [self.adb_path, "connect", self.host]
        self.executed.append(cmd)
        if self.dry_run:
            print("[dry-run]", " ".join(cmd))
            return
        result = self._runner(cmd, capture_output=True, text=True)
        out = ((result.stdout or "") + (result.stderr or "")).strip()
        print(out)
        if "unauthorized" in out:
            raise ToolkitError("电视还没授权：看电视屏幕，点允许 USB/ADB 调试后重试。")
        if "unable" in out.lower() or "failed" in out.lower():
            raise ToolkitError("连不上电视：确认电视已开 ADB 调试、和电脑在同一 Wi-Fi。")


def cmd_check(adb: Adb) -> None:
    if not adb.dry_run and shutil.which(adb.adb_path) is None and not Path(adb.adb_path).is_file():
        raise ToolkitError("找不到 adb。把 platform-tools 文件夹和本工具放一起，或用 --adb 指定路径。")
    adb.connect()
    adb.run("shell", "getprop", "ro.product.model")
    adb.run("shell", "getprop", "ro.build.version.release")
    print("检查完成。用完记得在电视设置里关掉 ADB 调试（5555 是明文端口）。")


def cmd_backup(adb: Adb, out: str) -> None:
    adb.connect()
    listing = adb.run("shell", "pm", "list", "packages", capture=True)
    if not adb.dry_run:
        Path(out).write_text(listing, encoding="utf-8")
        print(f"包列表已备份到 {out}（{listing.count('package:')} 个包）")


def cmd_debloat(adb: Adb, packages: list[str] | None = None) -> None:
    targets = packages or DEBLOAT_PACKAGES
    for pkg in targets:
        validate_package(pkg)
        if pkg in PROTECTED_PACKAGES:
            raise ToolkitError(f"{pkg} 在保护名单里，拒绝禁用。原桌面黑屏风险见 docs/TROUBLESHOOTING.md")
    adb.connect()
    for pkg in targets:
        print(f"禁用 {pkg}")
        # disable-user is reversible; never uninstall.
        adb.run("shell", "pm", "disable-user", "--user", "0", pkg)


def cmd_restore(adb: Adb, packages: list[str] | None = None) -> None:
    targets = packages or DEBLOAT_PACKAGES
    for pkg in targets:
        validate_package(pkg)
    adb.connect()
    for pkg in targets:
        print(f"恢复 {pkg}")
        adb.run("shell", "pm", "enable", pkg)


def cmd_install(adb: Adb, apks: list[str]) -> None:
    paths = [validate_apk(a) for a in apks]
    adb.connect()
    for p in paths:
        adb.run("install", "-r", str(p))


def cmd_set_home(adb: Adb, component: str) -> None:
    if "/" not in component:
        raise ToolkitError("桌面组件应形如 com.example.home/.MainActivity")
    validate_package(component.split("/", 1)[0])
    adb.connect()
    adb.run("shell", "cmd", "package", "set-home-activity", "--user", "0", component)
    print("已设为默认桌面。注意：部分 HyperOS 会锁 Home 键，先按 Home 验证，再重启验证。")


def cmd_rescue_home(adb: Adb) -> None:
    """Re-enable the stock launcher. First move when reboot = black screen."""
    adb.connect()
    adb.run("shell", "pm", "enable", "com.mitv.tvhome")
    print("原桌面已重新启用。按 Home 键或重启电视验证；还不行再考虑恢复出厂。")


def cmd_disable_stock_home(adb: Adb, launcher_component: str, risk_ack: bool) -> None:
    if not risk_ack:
        raise ToolkitError(
            "禁用原桌面可能导致重启黑屏。确认已准备好救援脚本、且新桌面能正常打开后，"
            "加 --i-understand-black-screen-risk 再跑。"
        )
    cmd_set_home(adb, launcher_component)
    adb.run("shell", "pm", "disable-user", "--user", "0", "com.mitv.tvhome")
    print("原桌面已禁用。先别重启：按 Home 确认进新桌面，再重启验证。")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="小米/HyperOS 电视安全 ADB 工具（默认 dry-run）")
    p.add_argument("--host", required=True, help="电视 IP，如 192.168.1.50")
    p.add_argument("--adb", default="adb", help="adb 路径（默认从 PATH 找）")
    p.add_argument("--yes", action="store_true", help="真正执行。没有它只打印将要跑的命令。")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="连接并查看型号/系统版本")
    b = sub.add_parser("backup", help="备份包列表")
    b.add_argument("--out", default="tv-packages-backup.txt")
    sub.add_parser("debloat", help="禁用广告/统计/推送包（可逆，不卸载）")
    sub.add_parser("restore", help="恢复 debloat 禁用的包")
    i = sub.add_parser("install", help="安装 APK（可多个）")
    i.add_argument("apks", nargs="+")
    s = sub.add_parser("set-home", help="设置默认桌面组件")
    s.add_argument("component")
    sub.add_parser("rescue-home", help="黑屏救援：重新启用原桌面")
    d = sub.add_parser("disable-stock-home", help="禁用原桌面（高风险，单独命令）")
    d.add_argument("component", help="新桌面组件，如 com.example.home/.MainActivity")
    d.add_argument("--i-understand-black-screen-risk", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    adb = Adb(args.host, adb_path=args.adb, dry_run=not args.yes)
    try:
        if args.command == "check":
            cmd_check(adb)
        elif args.command == "backup":
            cmd_backup(adb, args.out)
        elif args.command == "debloat":
            cmd_debloat(adb)
        elif args.command == "restore":
            cmd_restore(adb)
        elif args.command == "install":
            cmd_install(adb, args.apks)
        elif args.command == "set-home":
            cmd_set_home(adb, args.component)
        elif args.command == "rescue-home":
            cmd_rescue_home(adb)
        elif args.command == "disable-stock-home":
            cmd_disable_stock_home(adb, args.component, args.i_understand_black_screen_risk)
    except ToolkitError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 1
    if adb.dry_run:
        print("\n这是 dry-run，没真正执行。确认无误后加 --yes 再跑。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
