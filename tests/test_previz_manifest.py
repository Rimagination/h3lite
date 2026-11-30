import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "qoder-plugin" / "skills" / "h3-whitemodel" / "scripts"
sys.path.insert(0, str(SCRIPTS))


class PrevizManifestTests(unittest.TestCase):
    def _manifest(self, directory: Path):
        import previz_manifest
        import shot_spec

        plan = shot_spec.resolve_shot(
            {
                "shot_id": "s01",
                "shot_size": "medium",
                "angle": "front",
                "movement": "static",
                "frames": 48,
                "fps": 24,
                "resolution": "672x384",
                "target_point": [0, 0, 1],
                "subject_height": 1.7,
            }
        )
        master = directory / "master.mp4"
        proxy = directory / "proxy.mp4"
        contact = directory / "contact.jpg"
        master.write_bytes(b"master")
        proxy.write_bytes(b"proxy")
        contact.write_bytes(b"contact")
        entry = previz_manifest.build_shot_entry(
            plan,
            {"master": master, "proxy": proxy, "contact_sheet": contact},
            with_probe=False,
        )
        manifest = previz_manifest.build_manifest(
            scene_id="fixture",
            fps=24,
            resolution=(672, 384),
            shots=[entry],
        )
        path = directory / "previz_manifest.json"
        previz_manifest.write_manifest(path, manifest)
        return path

    def test_build_and_verify_without_probe(self):
        import previz_manifest

        with tempfile.TemporaryDirectory() as directory:
            path = self._manifest(Path(directory))
            report = previz_manifest.verify_manifest(path, check_probe=False)
            self.assertTrue(report["ok"], report["errors"])
            self.assertEqual(report["shots"][0]["shot_id"], "s01")

    def test_sha_mismatch_fails(self):
        import previz_manifest

        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            path = self._manifest(base)
            (base / "master.mp4").write_bytes(b"tampered")
            report = previz_manifest.verify_manifest(path, check_probe=False)
            self.assertFalse(report["ok"])
            self.assertTrue(any("sha256" in error for error in report["errors"]))

    def test_missing_output_fails(self):
        import previz_manifest

        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            path = self._manifest(base)
            (base / "proxy.mp4").unlink()
            report = previz_manifest.verify_manifest(path, check_probe=False)
            self.assertFalse(report["ok"])
            self.assertTrue(any("proxy" in error and "missing" in error for error in report["errors"]))


if __name__ == "__main__":
    unittest.main()
