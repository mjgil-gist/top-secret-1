"""Self-checks for the observation-intake gate (positive and negative cases).

The positive case runs the gate over the repository's own intake directory.
Negative cases copy the intake into a temporary directory, introduce one
deliberate defect, and assert the gate reports it.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import check_observations  # noqa: E402

INTAKE = "corpus/observations"
MANIFEST = f"{INTAKE}/MANIFEST.json"
SCHEMA_DOC = "docs/observation-schemas.md"


class IntakeWorkspace:
    """Temporary copy of the intake directory plus its schema documentation."""

    def __init__(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "repo"
        shutil.copytree(ROOT / INTAKE, self.root / INTAKE)
        target = self.root / SCHEMA_DOC
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / SCHEMA_DOC, target)

    def close(self) -> None:
        self._tmp.cleanup()

    def manifest(self) -> dict:
        return json.loads((self.root / MANIFEST).read_text(encoding="utf-8"))

    def write_manifest(self, data: dict) -> None:
        (self.root / MANIFEST).write_text(json.dumps(data), encoding="utf-8")

    def write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def replace_artifact(self, rel: str, content: dict) -> None:
        """Rewrite one artifact and re-pin its size and hash in the manifest."""
        path = self.root / INTAKE / rel
        text = json.dumps(content)
        path.write_text(text, encoding="utf-8")
        data = self.manifest()
        for entry in data["artifacts"]:
            if entry["path"] == rel:
                entry["size"] = len(text.encode("utf-8"))
                entry["sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
        self.write_manifest(data)


class RepoIntake(unittest.TestCase):
    def test_repository_intake_passes(self) -> None:
        self.assertEqual(check_observations.check(ROOT), [])

    def test_cli_exits_zero_on_repository(self) -> None:
        self.assertEqual(check_observations.main(["--root", str(ROOT)]), 0)

    def test_manifest_pins_every_artifact(self) -> None:
        data = json.loads((ROOT / MANIFEST).read_text(encoding="utf-8"))
        self.assertEqual(data["schema"], check_observations.INTAKE_SCHEMA)
        self.assertEqual(data["artifact_count"], len(data["artifacts"]))
        self.assertGreater(data["artifact_count"], 0)


class IntakeDefects(unittest.TestCase):
    def setUp(self) -> None:
        self.workspace = IntakeWorkspace()

    def tearDown(self) -> None:
        self.workspace.close()

    def _first_json(self) -> str:
        data = self.workspace.manifest()
        for entry in data["artifacts"]:
            if entry["path"].endswith(".json"):
                return entry["path"]
        raise AssertionError("no json artifact in the intake manifest")

    def test_tampered_artifact_hash_is_reported(self) -> None:
        rel = self._first_json()
        path = self.workspace.root / INTAKE / rel
        text = path.read_text(encoding="utf-8")
        path.write_text(text + " ", encoding="utf-8")
        findings = check_observations.check(self.workspace.root)
        self.assertTrue(any("sha256" in item for item in findings), findings)

    def test_missing_artifact_is_reported(self) -> None:
        rel = self._first_json()
        (self.workspace.root / INTAKE / rel).unlink()
        findings = check_observations.check(self.workspace.root)
        self.assertTrue(any("listed but missing" in item for item in findings), findings)

    def test_unlisted_file_is_reported(self) -> None:
        self.workspace.write(f"{INTAKE}/stray.json", "{}")
        findings = check_observations.check(self.workspace.root)
        self.assertTrue(any("present but not listed" in item for item in findings), findings)

    def test_path_escape_is_reported(self) -> None:
        data = self.workspace.manifest()
        data["artifacts"].append({"path": "../outside.json", "sha256": "0" * 64,
                                  "size": 0, "schema": None})
        data["artifact_count"] = len(data["artifacts"])
        self.workspace.write_manifest(data)
        findings = check_observations.check(self.workspace.root)
        self.assertTrue(any("unsafe artifact path" in item for item in findings), findings)

    def test_artifact_count_mismatch_is_reported(self) -> None:
        data = self.workspace.manifest()
        data["artifact_count"] += 1
        self.workspace.write_manifest(data)
        findings = check_observations.check(self.workspace.root)
        self.assertTrue(any("artifact_count" in item for item in findings), findings)

    def test_disagreement_flag_is_reported(self) -> None:
        rel = self._first_json()
        path = self.workspace.root / INTAKE / rel
        content = json.loads(path.read_text(encoding="utf-8"))
        content["all_agree"] = False
        self.workspace.replace_artifact(rel, content)
        findings = check_observations.check(self.workspace.root)
        self.assertTrue(any("all_agree" in item for item in findings), findings)

    def test_undocumented_schema_id_is_reported(self) -> None:
        rel = self._first_json()
        path = self.workspace.root / INTAKE / rel
        content = json.loads(path.read_text(encoding="utf-8"))
        content["schema"] = "ntfs-not-a-real-schema/9"
        self.workspace.replace_artifact(rel, content)
        data = self.workspace.manifest()
        for entry in data["artifacts"]:
            if entry["path"] == rel:
                entry["schema"] = "ntfs-not-a-real-schema/9"
        self.workspace.write_manifest(data)
        findings = check_observations.check(self.workspace.root)
        self.assertTrue(any("not documented" in item for item in findings), findings)

    def test_schema_mismatch_between_manifest_and_record_is_reported(self) -> None:
        rel = self._first_json()
        data = self.workspace.manifest()
        for entry in data["artifacts"]:
            if entry["path"] == rel:
                entry["schema"] = "ntfs-other-schema/1"
        self.workspace.write_manifest(data)
        findings = check_observations.check(self.workspace.root)
        self.assertTrue(any("does not match the manifest schema" in item
                            for item in findings), findings)

    def test_fixture_count_mismatch_is_reported(self) -> None:
        rel = self._first_json()
        path = self.workspace.root / INTAKE / rel
        content = json.loads(path.read_text(encoding="utf-8"))
        content["fixture_count"] = 7
        content["fixtures"] = [{}]
        self.workspace.replace_artifact(rel, content)
        findings = check_observations.check(self.workspace.root)
        self.assertTrue(any("fixture_count" in item for item in findings), findings)

    def test_absolute_generator_path_is_reported(self) -> None:
        rel = self._first_json()
        path = self.workspace.root / INTAKE / rel
        content = json.loads(path.read_text(encoding="utf-8"))
        content["generated_by"] = "/" + "private" + "/generator.py"
        self.workspace.replace_artifact(rel, content)
        findings = check_observations.check(self.workspace.root)
        self.assertTrue(any("generated_by" in item for item in findings), findings)

    def test_missing_manifest_is_reported(self) -> None:
        (self.workspace.root / MANIFEST).unlink()
        findings = check_observations.check(self.workspace.root)
        self.assertTrue(any("missing" in item for item in findings), findings)

    def test_cli_exits_non_zero_on_a_defect(self) -> None:
        rel = self._first_json()
        (self.workspace.root / INTAKE / rel).unlink()
        self.assertEqual(check_observations.main(["--root", str(self.workspace.root)]), 1)


if __name__ == "__main__":
    unittest.main()
