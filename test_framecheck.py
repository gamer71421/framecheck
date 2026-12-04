import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("framecheck.py")

class FrameCheckCLI(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.src = self.root / "source"
        self.dst = self.root / "copy"
        self.manifest = self.root / "frames.json"
        self.src.mkdir()
        for i in (1, 3, 5):
            (self.src / f"shot_{i:04}.exr").write_bytes(bytes([i]) * 1024)

    def cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str,args)], text=True, capture_output=True)

    def capture(self):
        return self.cli("capture", self.src, "--start", 1, "--end", 5, "--step", 2,
                        "--prefix", "shot_", "--extension", "exr")

    def handoff(self):
        p = self.capture()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.manifest.write_text(p.stdout, encoding="utf-8")
        shutil.copytree(self.src, self.dst)

    def test_clean_copy_and_step(self):
        self.handoff()
        p = self.cli("verify", self.dst, self.manifest)
        self.assertEqual((p.returncode, p.stdout.strip()), (0, "PASS: 3 frame(s) match"))

    def test_missing_blocks_capture(self):
        (self.src / "shot_0003.exr").unlink()
        p = self.capture()
        self.assertEqual((p.returncode, p.stdout), (1, ""))
        self.assertIn("shot_0003.exr", p.stderr)

    def test_zero_byte_placeholder(self):
        (self.src / "shot_0005.exr").write_bytes(b"")
        p = self.capture()
        self.assertEqual(p.returncode, 1)
        self.assertIn("empty file", p.stderr)

    def test_same_size_wrong_bytes(self):
        self.handoff()
        (self.dst / "shot_0003.exr").write_bytes(b"x" * 1024)
        p = self.cli("verify", self.dst, self.manifest)
        self.assertEqual(p.returncode, 1)
        self.assertIn("shot_0003.exr: changed", p.stderr)

    def test_missing_destination_frame(self):
        self.handoff()
        (self.dst / "shot_0001.exr").unlink()
        self.assertEqual(self.cli("verify", self.dst, self.manifest).returncode, 1)

    def test_manifest_cant_hide_frame(self):
        self.handoff()
        manifest = json.loads(self.manifest.read_text())
        del manifest["frames"]["shot_0003.exr"]
        self.manifest.write_text(json.dumps(manifest))
        self.assertEqual(self.cli("verify", self.dst, self.manifest).returncode, 2)

    def test_path_separators_not_allowed(self):
        p = self.cli("capture", self.src, "--start", 1, "--end", 1, "--prefix=../")
        self.assertEqual(p.returncode, 2)

    def test_symlinks_rejected(self):
        p = self.src / "shot_0003.exr"
        p.unlink()
        try:
            p.symlink_to(self.src / "shot_0005.exr")
        except OSError:
            self.skipTest("symlinks unavailable")
        self.assertEqual(self.capture().returncode, 1)

if __name__ == "__main__":
    unittest.main()
