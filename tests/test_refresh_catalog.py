"""Exercise catalog updates without publishing or signing a release."""
import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import refresh_catalog as publisher


class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.old = self.asset("old", "old.pkg")
        self.removed = self.asset("current", "removed.pkg")
        self.current = self.asset("current", "current.pkg")
        self.releases = [
            dict(tag_name="old", assets=[self.old]),
            dict(tag_name="current", assets=[self.removed, self.current]),
        ]

    def asset(self, tag, name):
        return dict(name=name, package_code="SSTtest", pstamp="build", digest="sha256:" + "a"*64,
                    browser_download_url=f"https://github.com/Sunstorm-Project/test/releases/download/{tag}/{name}")

    def refresh(self, status):
        catalog = dict(repositories={"test": self.releases})
        record = dict(sha="base", content=base64.b64encode(json.dumps(catalog).encode()).decode())
        inventory = [dict(name="test", archived=False)]
        published = [dict(draft=True, tag_name="old", assets=[self.old]),
                     dict(draft=False, tag_name="current", assets=[self.current])]
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(publisher, "verify"), \
                patch.object(publisher, "pages", side_effect=[inventory, published]), \
                patch.object(publisher.subprocess, "check_output",
                             side_effect=[json.dumps(record).encode(), status, status]):
            pending = Path(tmp) / "pending"
            publisher.refresh(False, pending)
            if pending.exists():
                return json.loads(pending.read_text())["catalog"]["repositories"]["test"]
            return self.releases

    def test_draft_and_removed_asset(self):
        self.assertEqual(self.refresh(b"404"), [dict(tag_name="current", assets=[self.current])])

    def test_incomplete_listing(self):
        self.assertEqual(self.refresh(b"200"), self.releases)

    def test_keep_only_copy(self):
        self.old["package_code"] = "SSTother"
        self.assertEqual(self.refresh(b"410"), [self.releases[0], dict(tag_name="current", assets=[self.current])])

    def test_transient_failure(self):
        with self.assertRaises(ValueError):
            self.refresh(b"503")
