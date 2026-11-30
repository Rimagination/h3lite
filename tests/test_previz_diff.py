import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "qoder-plugin" / "skills" / "h3-whitemodel" / "scripts"
sys.path.insert(0, str(SCRIPTS))


def _shot(shot_id="s01", *, location=(0.0, -4.0, 1.5), lens=35.0, sha="a" * 64):
    return {
        "shot_id": shot_id,
        "frames": 120,
        "fps": 24.0,
        "resolution": [1344, 768],
        "spec": {"shot_size": "medium", "angle": "front", "movement": "static", "lens_mm": lens},
        "camera": {
            "rig_id": f"medium_front_{shot_id}",
            "lens_mm": lens,
            "fov_deg": 54.4,
            "roll_deg": 0.0,
            "distance_m": 4.0,
            "azimuth_deg": 0.0,
            "elevation_deg": 8.0,
            "samples": [{"t": 0.0, "location": list(location), "target": [0.0, 0.0, 1.2]}],
        },
        "outputs": {"proxy": {"path": "proxy.mp4", "sha256": sha}},
    }


def _manifest(*shots):
    return {"schema_version": 1, "scene_id": "fixture", "shots": list(shots)}


class PrevizDiffTests(unittest.TestCase):
    def test_identical_manifest_has_no_changes(self):
        from previz_diff import compare_manifests

        report = compare_manifests(_manifest(_shot()), _manifest(_shot()))
        self.assertEqual(report["changed"], [])
        self.assertEqual(report["added"], [])
        self.assertEqual(report["removed"], [])

    def test_camera_lens_and_proxy_changes_are_reported(self):
        from previz_diff import compare_manifests

        old = _manifest(_shot(location=(0.0, -4.0, 1.5), lens=35.0, sha="a" * 64))
        new = _manifest(_shot(location=(1.0, -4.0, 1.5), lens=50.0, sha="b" * 64))
        report = compare_manifests(old, new)
        self.assertIn("s01", report["changed"])
        reasons = report["shots"]["s01"]["reasons"]
        self.assertTrue(any("lens_mm" in reason for reason in reasons))
        self.assertTrue(any("proxy sha" in reason for reason in reasons))
        self.assertTrue(any("location delta" in reason for reason in reasons))

    def test_added_and_removed_shots(self):
        from previz_diff import compare_manifests

        old = _manifest(_shot("s01"), _shot("s02"))
        new = _manifest(_shot("s01"), _shot("s03"))
        report = compare_manifests(old, new)
        self.assertEqual(report["added"], ["s03"])
        self.assertEqual(report["removed"], ["s02"])

    def test_cli_fail_on_change(self):
        import previz_diff

        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            old_path = base / "old.json"
            new_path = base / "new.json"
            old_path.write_text(json.dumps(_manifest(_shot(lens=35.0))), encoding="utf-8")
            new_path.write_text(json.dumps(_manifest(_shot(lens=50.0))), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(previz_diff.main(["--old", str(old_path), "--new", str(new_path)]), 0)
                self.assertEqual(
                    previz_diff.main(["--old", str(old_path), "--new", str(new_path), "--fail-on-change"]),
                    2,
                )


if __name__ == "__main__":
    unittest.main()
