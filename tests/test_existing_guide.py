"""Integration checks for opt-in project guides with the shared doc gate."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

GATE = Path(__file__).resolve().parents[1] / "hooks/doc-gate.sh"


class GuideTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.docs = self.root / "docs"
        (self.docs / "product").mkdir(parents=True)
        self.guide = self.docs / "product" / "reference.md"
        self.guide.write_text("Guide")
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)

    def check_gate(self, guide):
        config = {"layout": "embedded", "guide": guide}
        (self.docs / ".archivist.json").write_text(json.dumps(config))
        subprocess.run(["git", "add", "docs"], cwd=self.root, check=True)
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=t@example.org",
                        "commit", "-qm", "docs"], cwd=self.root, check=True)
        (self.root / "app.ts").write_text("export {}")
        env = dict(os.environ, ARCHIVIST_CWD=str(self.root), TMPDIR=str(self.root),
                   ARCHIVIST_STOP_ACTIVE="0", ARCHIVIST_SESSION_ID="test")
        result = subprocess.run(["bash", str(GATE)], cwd=self.root, env=env,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 3, result)
        self.assertNotIn("04-modules", result.stdout)
        return result.stdout

    def test_existing(self):
        self.assertIn("product/reference.md", self.check_gate("product/reference.md"))

    def test_absent(self):
        self.assertIn("invalid or missing", self.check_gate("product/missing.md"))

    def test_external(self):
        (self.root / "private.md").write_text("Outside")
        self.assertIn("invalid or missing", self.check_gate("../private.md"))

    def test_symlink_escape(self):
        (self.root / "private.md").write_text("Outside")
        (self.docs / "outside.md").symlink_to(self.root / "private.md")
        self.assertIn("invalid or missing", self.check_gate("outside.md"))
