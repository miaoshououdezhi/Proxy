"""Offline safeguards for the Loon DNS publisher."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import update_china_alidns as dns


class PluginTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.roots = {
            dns.LITE: dns.BASE,
            dns.COMPACT: dns.BASE | {f"site{i}.com" for i in range(2200)},
            dns.GLOBAL: dns.INTERNATIONAL,
        }
        for name, roots in self.roots.items():
            (self.root / name).write_bytes(dns.render(name, roots))
        self.before = self.snapshot()

    def snapshot(self):
        return {p.name: p.read_bytes() for p in self.root.iterdir()}

    def test_clean_candidates(self):
        for site in ("*.cn", "co.uk", "com.cn", "x.local", "home.arpa", "foo.example",
                     "evil.test", "cloudflare-dns.com", "alidns.com", "x.com\n[Rule]",
                     "aliexpress.com", "umeng.com", "bytedance-boe.net", "byte-test.com"):
            self.assertFalse(dns.allowed(site), site)
        self.assertTrue(dns.allowed("boe.com"))

    def test_idempotent(self):
        with patch.object(dns, "select", return_value=self.roots):
            self.assertEqual(dns.build(self.root, self.root, True), set())
        self.assertEqual(self.before, self.snapshot())

    def test_daily_preserves_cf(self):
        self.roots[dns.COMPACT] = self.roots[dns.COMPACT] | {"newsite.com"}
        with patch.object(dns, "select", return_value=self.roots):
            self.assertEqual(dns.build(self.root, self.root, False), {dns.COMPACT})
        self.assertEqual(self.before[dns.GLOBAL], self.snapshot()[dns.GLOBAL])

    def test_bad_last_file_cannot_overwrite_first(self):
        self.roots[dns.LITE] = dns.BASE | {"newsite.com"}
        self.roots[dns.GLOBAL] = {"github.com"}
        with patch.object(dns, "select", return_value=self.roots), self.assertRaises(ValueError):
            dns.build(self.root, self.root, True)
        self.assertEqual(self.before, self.snapshot())

    def test_oversize_and_corrupt_rows(self):
        roots = self.roots[dns.COMPACT]
        data = self.before[dns.COMPACT]
        for corrupt in (data + b" " * 500001, data + data, data.replace(b"alidns", b"invalid")):
            with self.assertRaises(ValueError):
                dns.validate(dns.COMPACT, roots, corrupt, roots)
        huge = {f"{i:060}.com" for i in range(3000)}
        with self.assertRaises(ValueError):
            dns.validate(dns.COMPACT, huge, dns.render(dns.COMPACT, huge), huge)

    def test_bad_download(self):
        with patch("subprocess.run", side_effect=subprocess.CalledProcessError(22, "curl")), \
             patch("sys.argv", ["build", "--target", str(self.root)]), \
             self.assertRaises(subprocess.CalledProcessError):
            dns.main()
        self.assertEqual(self.before, self.snapshot())

    def test_bad_source_and_churn(self):
        with self.assertRaises(ValueError):
            dns.domestic(self.root / dns.LITE)
        roots = {f"new{i}.com" for i in range(2400)}
        with self.assertRaises(ValueError):
            dns.validate(dns.COMPACT, roots, dns.render(dns.COMPACT, roots), self.roots[dns.COMPACT])

    def test_international_takes_priority(self):
        core = dns.BASE | {"github.com", "sample.com", "ad.example.com", "track.com"}
        cats = (core, {"sample.com"}, {"track.com"}, set(), set())
        with patch.object(dns, "domestic", return_value=core), \
             patch.object(dns, "categories", return_value=cats), \
             patch.object(dns, "ranking", return_value=core):
            selected = dns.select(self.root, self.root, False)
        self.assertFalse(selected[dns.COMPACT] & {"github.com", "sample.com", "track.com"})
        self.assertIn("github.com", selected[dns.GLOBAL])


if __name__ == "__main__":
    unittest.main()
