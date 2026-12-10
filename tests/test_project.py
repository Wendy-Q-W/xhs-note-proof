"""Repository distribution checks; does not contact GitHub or a model."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from common import VERSION

def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded

PROJECT = module(ROOT / "tools/project.py", "note_proof_project")
REPLAY = module(ROOT / "examples/replay_recorded_workflow.py", "note_proof_replay")

class ProjectDelivery(unittest.TestCase):
    def test_project_sources_and_document_links(self):
        self.assertEqual(PROJECT.check(), [])

    def test_version_from_cli_outside_repository(self):
        with tempfile.TemporaryDirectory(prefix="note-proof-version-") as temp:
            run = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts/note_proof.py"), "--version"], cwd=temp, capture_output=True, text=True, encoding="utf-8", timeout=30)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(run.stdout.strip(), "xhs-note-proof " + VERSION)

    def test_python_module_entrypoint(self):
        run = subprocess.run([sys.executable, "-X", "utf8", "-m", "scripts.note_proof", "--version"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn(VERSION, run.stdout)

    def test_recorded_workflow_reproduces_protected_content(self):
        with tempfile.TemporaryDirectory(prefix="note-proof-replay-") as temp:
            result = REPLAY.replay(Path(temp))
            self.assertEqual(result["execution_mode"], "recorded_review_replay")
            self.assertEqual(result["rewrite"]["recheck"]["status"], "passed")
            self.assertEqual(result["rewrite"]["revised"]["body"], "品牌合作｜我花了128元买的甲牌精华，质地清爽，也能保湿。")
            self.assertTrue((Path(temp) / "report.md").is_file())

    def test_bundle_runs_after_extraction(self):
        with tempfile.TemporaryDirectory(prefix="note-proof-bundle-") as temp:
            base = Path(temp).resolve()
            archive, manifest = PROJECT.bundle(base / "export")
            with zipfile.ZipFile(archive) as z:
                self.assertLessEqual(len(z.namelist()), 30)
                self.assertIn("xhs-note-proof/SKILL.md", z.namelist())
                self.assertIn("xhs-note-proof/LICENSE", z.namelist())
                self.assertFalse(any(".github" in n or "local.json" in n for n in z.namelist()))
                for name in z.namelist():
                    self.assertTrue((base / "unpacked" / name).resolve().is_relative_to(base))
                z.extractall(base / "unpacked")
            run = subprocess.run([sys.executable, "-X", "utf8", str(base / "unpacked/xhs-note-proof/scripts/note_proof.py"), "demo"], cwd=base, capture_output=True, text=True, encoding="utf-8", timeout=30)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("种草有据", run.stdout)
            self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), manifest["archive_sha256"])

    def test_bundle_is_reproducible(self):
        with tempfile.TemporaryDirectory(prefix="note-proof-repeat-") as temp:
            a, _ = PROJECT.bundle(Path(temp) / "a")
            b, _ = PROJECT.bundle(Path(temp) / "b")
            self.assertEqual(a.read_bytes(), b.read_bytes())

    def test_export_readme_uses_only_bundled_files(self):
        members = PROJECT.skill_members()
        self.assertEqual(members["README.md"], ROOT / "docs/skill-readme.md")
        self.assertTrue(all(p.is_file() for p in members.values()))
        self.assertIn("docs/validation/host-workflow-2026-11-29.json", members)

    def test_repository_license_and_metadata(self):
        self.assertIn("MIT License", (ROOT / "LICENSE").read_text(encoding="utf-8"))
        data = json.loads((ROOT / "project.json").read_text(encoding="utf-8"))
        self.assertEqual(data["license"], "MIT")
        self.assertEqual(data["runtime_dependencies"], [])

if __name__ == "__main__":
    unittest.main(verbosity=2)
