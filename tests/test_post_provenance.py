import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "qoder-plugin" / "skills" / "h3-post" / "scripts"
sys.path.insert(0, str(SCRIPTS))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _project(directory: Path):
    (directory / "s01.txt").write_text("test prompt", encoding="utf-8")
    (directory / "white.png").write_bytes(b"white")
    proxy = directory / "proxy.mp4"
    output = directory / "out.mp4"
    proxy.write_bytes(b"proxy")
    output.write_bytes(b"output")
    previz = {
        "schema_version": 1,
        "scene_id": "fixture",
        "shots": [
            {
                "shot_id": "s01",
                "spec": {"shot_size": "medium", "angle": "front", "movement": "static", "lens_mm": 35},
                "camera": {
                    "rig_id": "medium_front_static",
                    "shot_size": "medium",
                    "angle": "front",
                    "movement": "static",
                    "lens_mm": 35,
                },
                "outputs": {"proxy": {"path": "proxy.mp4", "sha256": _sha(proxy)}},
            }
        ],
    }
    (directory / "previz_manifest.json").write_text(json.dumps(previz), encoding="utf-8")
    show = {
        "schema_version": 1,
        "project": "provenance_test",
        "deliverable": {"duration_seconds": 5.0, "aspect": "16:9", "resolution": "1344x768", "fps": 24},
        "previz_manifest": "previz_manifest.json",
        "shots": [
            {
                "id": "s01",
                "prompt": "s01.txt",
                "mode": "ref2va",
                "template": "h3_c_ref2va768",
                "previz_shot": "s01",
                "white_model": {"source": "white.png", "proxy": "proxy.mp4", "version": "v1"},
            }
        ],
    }
    (directory / "show.json").write_text(json.dumps(show), encoding="utf-8")
    show_manifest = {
        "schema_version": 1,
        "project": "provenance_test",
        "shots": {
            "s01": {
                "id": "s01",
                "state": "completed",
                "ok": True,
                "prompt_id": "prompt-1",
                "outputs": [
                    {
                        "path": str(output),
                        "exists": True,
                        "verified": True,
                        "duration_seconds": 5.0,
                        "frame_count": 124,
                        "fps": 24.0,
                    }
                ],
            }
        },
    }
    (directory / "show_manifest.json").write_text(json.dumps(show_manifest), encoding="utf-8")
    return directory / "show.json", proxy, output


class ProvenanceTests(unittest.TestCase):
    def test_clean_delivery_is_ok(self):
        import h3_post_provenance

        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            spec, _, output = _project(base)
            report = h3_post_provenance.build_report(spec)
            self.assertEqual(report["summary"], {"shots": 1, "ok": 1, "warn": 0, "fail": 0})
            shot = report["shots"]["s01"]
            self.assertEqual(shot["status"], "ok")
            self.assertEqual(shot["previz"]["shot_id"], "s01")
            self.assertEqual(shot["output"]["sha256"], _sha(output))
            self.assertIn("previz proxy sha256 verified", shot["checks"])

    def test_missing_version_warns(self):
        import h3_post_provenance

        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            spec, _, _ = _project(base)
            show = json.loads(spec.read_text(encoding="utf-8"))
            show["shots"][0]["white_model"].pop("version")
            spec.write_text(json.dumps(show), encoding="utf-8")
            report = h3_post_provenance.build_report(spec)
            self.assertEqual(report["shots"]["s01"]["status"], "warn")
            self.assertTrue(any("version" in warning for warning in report["shots"]["s01"]["warnings"]))

    def test_missing_output_fails(self):
        import h3_post_provenance

        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            spec, _, output = _project(base)
            output.unlink()
            report = h3_post_provenance.build_report(spec)
            self.assertEqual(report["shots"]["s01"]["status"], "fail")
            self.assertEqual(report["summary"]["fail"], 1)

    def test_previz_sha_mismatch_fails(self):
        import h3_post_provenance

        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            spec, proxy, _ = _project(base)
            proxy.write_bytes(b"changed")
            report = h3_post_provenance.build_report(spec)
            self.assertEqual(report["shots"]["s01"]["status"], "fail")
            self.assertTrue(any("sha256 mismatch" in warning for warning in report["shots"]["s01"]["warnings"]))


if __name__ == "__main__":
    unittest.main()
