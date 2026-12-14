import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import mitv_toolkit as tk


class ValidationTest(unittest.TestCase):
    def test_host_adds_default_port(self):
        self.assertEqual(tk.validate_host("192.168.1.50"), "192.168.1.50:5555")

    def test_host_rejects_garbage(self):
        with self.assertRaises(tk.ToolkitError):
            tk.validate_host("192.168.1.50; rm -rf /")

    def test_package_validation(self):
        self.assertEqual(tk.validate_package("com.mitv.tvhome"), "com.mitv.tvhome")
        with self.assertRaises(tk.ToolkitError):
            tk.validate_package("not a package")

    def test_apk_dot_one_suffix_is_explained(self):
        with self.assertRaises(tk.ToolkitError) as ctx:
            tk.validate_apk("GlassTV.apk.1")
        self.assertIn(".1", str(ctx.exception))


class SafetyTest(unittest.TestCase):
    def setUp(self):
        self.adb = tk.Adb("192.168.1.50", dry_run=True)

    def test_debloat_refuses_stock_launcher(self):
        with self.assertRaises(tk.ToolkitError):
            tk.cmd_debloat(self.adb, ["com.mitv.tvhome"])

    def test_debloat_never_uninstalls(self):
        tk.cmd_debloat(self.adb)
        flat = [" ".join(c) for c in self.adb.executed]
        self.assertTrue(all("uninstall" not in c for c in flat))
        self.assertTrue(any("disable-user" in c for c in flat))

    def test_disable_stock_home_needs_risk_ack(self):
        with self.assertRaises(tk.ToolkitError):
            tk.cmd_disable_stock_home(self.adb, "com.example.home/.MainActivity", False)

    def test_rescue_home_enables_stock_launcher(self):
        tk.cmd_rescue_home(self.adb)
        flat = [" ".join(c) for c in self.adb.executed]
        self.assertTrue(any("pm enable com.mitv.tvhome" in c for c in flat))

    def test_dry_run_is_default_in_cli(self):
        rc = tk.main(["--host", "192.168.1.50", "debloat"])
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
